//! Contract-Driven Mathematical Fidelity Gate (`fidelity_gate.py` exact parity port).

use std::collections::{BTreeMap, BTreeSet, HashMap, HashSet};

use serde::Deserialize;
use serde_json::{json, Value};

use crate::manifest::sha256_hex;
use crate::scene::{apply_affine_box, index_svg_world, normalize_hex, Affine2D, WorldPrimitive};

#[derive(Debug, Deserialize)]
pub struct VerifyViewReq {
    pub asset_map: Value,
    #[serde(default)]
    pub leaves: Vec<Value>,
    #[serde(default)]
    pub elements: Vec<Value>,
    pub orig_svg: String,
    pub derived_svg: String,
    #[serde(default)]
    pub authorized_gates: Vec<String>,
    #[serde(default = "default_tol_pt")]
    pub tol_pt: f64,
    #[serde(default = "default_true")]
    pub allow_label_move: bool,
    #[serde(default)]
    pub view_id: Option<String>,
    #[serde(default)]
    pub derived_path_name: Option<String>,
    #[serde(default)]
    pub parent_manifest_sha256: Option<String>,
    #[serde(default)]
    pub operations: Vec<Value>,
}

fn default_tol_pt() -> f64 {
    0.05
}
fn default_true() -> bool {
    true
}

fn round_dp(v: f64, dp: i32) -> f64 {
    let f = 10f64.powi(dp);
    (v * f).round() / f
}

fn norm_ws(s: &str) -> String {
    s.split_whitespace().collect::<Vec<_>>().join(" ")
}

fn val_str<'a>(v: &'a Value, key: &str) -> &'a str {
    v.get(key).and_then(|x| x.as_str()).unwrap_or("")
}

fn fit_panel_frame_affine(
    panel_id: &str,
    lineage: &[Value],
    leaves_meta: &HashMap<String, &Value>,
    orig_leaves: &BTreeMap<String, Vec<WorldPrimitive>>,
    der_leaves: &BTreeMap<String, Vec<WorldPrimitive>>,
) -> (f64, f64, f64, f64) {
    let mut pairs_x: Vec<(f64, f64)> = Vec::new();
    let mut pairs_y: Vec<(f64, f64)> = Vec::new();

    for lin in lineage {
        let lid = val_str(lin, "leaf_id");
        if lid.is_empty() || !orig_leaves.contains_key(lid) || !der_leaves.contains_key(lid) {
            continue;
        }
        let lmeta = leaves_meta.get(lid).copied();
        let role = lin
            .get("semantic_role")
            .and_then(|v| v.as_str())
            .or_else(|| lmeta.and_then(|m| m.get("semantic_role")).and_then(|v| v.as_str()))
            .unwrap_or("");
        let pid = val_str(lin, "panel_id");
        let att = lin
            .get("attached_to")
            .filter(|v| v.is_object())
            .or_else(|| lmeta.and_then(|m| m.get("attached_to")).filter(|v| v.is_object()));
        let att_has_pid = att
            .and_then(|a| a.get("panel_ids"))
            .and_then(|v| v.as_array())
            .map(|arr| arr.iter().any(|x| x.as_str() == Some(panel_id)))
            .unwrap_or(false);
        let belongs = pid == panel_id || att_has_pid;
        if !belongs || !matches!(role, "panel_frame" | "axis_line" | "panel_grid") {
            continue;
        }
        let o_list = &orig_leaves[lid];
        let d_list = &der_leaves[lid];
        if o_list.len() != d_list.len() {
            continue;
        }
        for (op, dp) in o_list.iter().zip(d_list.iter()) {
            if !matches!(op.tag.as_str(), "rect" | "line" | "polyline" | "path" | "polygon") {
                continue;
            }
            if let (Some(ob), Some(db)) = (op.bbox, dp.bbox) {
                pairs_x.push((ob[0], db[0]));
                pairs_x.push((ob[2], db[2]));
                pairs_y.push((ob[1], db[1]));
                pairs_y.push((ob[3], db[3]));
            }
        }
    }

    fn solve_1d(pairs: &[(f64, f64)]) -> (f64, f64) {
        if pairs.len() < 2 {
            return (1.0, 0.0);
        }
        let u_min = pairs
            .iter()
            .copied()
            .min_by(|a, b| a.0.total_cmp(&b.0))
            .unwrap();
        let u_max = pairs
            .iter()
            .copied()
            .max_by(|a, b| a.0.total_cmp(&b.0))
            .unwrap();
        let span = u_max.0 - u_min.0;
        if span < 1.0 {
            return (1.0, 0.0);
        }
        let s = (u_max.1 - u_min.1) / span;
        if !s.is_finite() || s <= 0.0 {
            return (1.0, 0.0);
        }
        let o = u_min.1 - s * u_min.0;
        (s, o)
    }

    let (sx, ox) = solve_1d(&pairs_x);
    let (sy, oy) = solve_1d(&pairs_y);
    (sx, ox, sy, oy)
}

fn counter_texts(prims: &[WorldPrimitive]) -> BTreeMap<String, usize> {
    let mut c = BTreeMap::new();
    for p in prims {
        if p.tag == "text" && !p.text.trim().is_empty() {
            *c.entry(norm_ws(&p.text)).or_insert(0) += 1;
        }
    }
    c
}

pub fn verify_view_in_memory(req: &VerifyViewReq) -> Result<Value, String> {
    let am = &req.asset_map;
    let auth_gates: BTreeSet<String> = req.authorized_gates.iter().cloned().collect();
    let mut violations: Vec<Value> = Vec::new();

    let actual_scene_sha = sha256_hex(req.orig_svg.as_bytes());
    let expected_scene_sha = am
        .get("scene")
        .and_then(|s| s.get("scene_svg"))
        .and_then(|s| s.get("sha256"))
        .and_then(|s| s.as_str());
    if let Some(exp) = expected_scene_sha {
        if !exp.is_empty() && exp != actual_scene_sha {
            violations.push(json!({
                "kind": "source_scene_mutated",
                "expected_sha256": exp,
                "actual_sha256": actual_scene_sha,
            }));
        }
    }
    let derived_sha = sha256_hex(req.derived_svg.as_bytes());

    let mut leaves_meta: HashMap<String, &Value> = HashMap::new();
    for lf in &req.leaves {
        if let Some(lid) = lf.get("leaf_id").and_then(|v| v.as_str()) {
            leaves_meta.insert(lid.to_string(), lf);
        }
    }
    let mut elements_by_id: HashMap<String, &Value> = HashMap::new();
    let mut elements_by_leaf: HashMap<String, Vec<&Value>> = HashMap::new();
    for em in &req.elements {
        if let Some(eid) = em.get("element_id").and_then(|v| v.as_str()) {
            elements_by_id.insert(eid.to_string(), em);
        }
        if let Some(lid) = em.get("leaf_id").and_then(|v| v.as_str()) {
            elements_by_leaf.entry(lid.to_string()).or_default().push(em);
        }
    }

    let ir = am.get("ir");
    let mut layers_by_id: HashMap<i64, &Value> = HashMap::new();
    if let Some(layers) = ir.and_then(|x| x.get("layers")).and_then(|x| x.as_array()) {
        for l in layers {
            if let Some(id) = l.get("layer_id").and_then(|v| v.as_i64()) {
                layers_by_id.insert(id, l);
            }
        }
    }
    let mut panels_by_id: HashMap<String, &Value> = HashMap::new();
    if let Some(panels) = ir.and_then(|x| x.get("panels")).and_then(|x| x.as_array()) {
        for p in panels {
            if let Some(pid) = p.get("panel_id").and_then(|v| v.as_str()) {
                panels_by_id.insert(pid.to_string(), p);
            }
        }
    }
    let role_contracts = am.get("scene").and_then(|s| s.get("role_contracts"));
    let lineage_slice: &[Value] = am
        .get("lineage")
        .and_then(|v| v.as_array())
        .map(|v| v.as_slice())
        .unwrap_or(&[]);

    let mut token_expected_hex: HashMap<String, String> = HashMap::new();
    if let Some(scales) = ir.and_then(|x| x.get("scales")).and_then(|x| x.as_array()) {
        for sc in scales {
            if let Some(sid) = sc.get("scale_id").and_then(|v| v.as_str()) {
                if let Some(maps) = sc.get("map").and_then(|v| v.as_array()) {
                    for m in maps {
                        let dom = m
                            .get("domain")
                            .map(|v| match v {
                                Value::String(s) => s.clone(),
                                _ => v.to_string(),
                            })
                            .unwrap_or_default();
                        let val_s = m.get("value").and_then(|v| v.as_str());
                        if let Some(vh) = normalize_hex(val_s) {
                            if !dom.is_empty() {
                                token_expected_hex.insert(format!("{sid}::{dom}"), vh);
                            }
                        }
                    }
                }
            }
        }
    }

    let orig_leaves = index_svg_world(&req.orig_svg)?;
    let der_leaves = index_svg_world(&req.derived_svg)?;

    let mut panel_affines: HashMap<String, (f64, f64, f64, f64)> = HashMap::new();
    for (pid, pan) in &panels_by_id {
        let (sx, ox, sy, oy) =
            fit_panel_frame_affine(pid, lineage_slice, &leaves_meta, &orig_leaves, &der_leaves);
        panel_affines.insert(pid.clone(), (sx, ox, sy, oy));
        if pan.get("resize_mode").and_then(|v| v.as_str()) == Some("proportional_only")
            && pan.get("aspect_lock").map(|v| !v.is_null()).unwrap_or(false)
            && (sx - sy).abs() > 1e-3
        {
            violations.push(json!({
                "kind": "aspect_lock_violated",
                "panel_id": pid,
                "aspect_lock": pan.get("aspect_lock"),
                "scale_x": round_dp(sx, 5),
                "scale_y": round_dp(sy, 5),
            }));
        }
    }

    let mut checked_data_leaves = 0usize;
    let mut checked_primitives = 0usize;
    let mut checked_texts = 0usize;
    let mut max_affine_residual_pt = 0.0f64;

    let mut token_remaps: BTreeMap<String, BTreeSet<String>> = BTreeMap::new();
    let mut raw_color_remaps: BTreeMap<String, BTreeSet<String>> = BTreeMap::new();
    let mut cont_changed_sids: BTreeSet<String> = BTreeSet::new();
    let mut unmapped_recolored: Vec<Value> = Vec::new();
    let mut tokenized_present = elements_by_id.values().any(|em| {
        em.get("color_token").and_then(|v| v.as_str()).map(|s| !s.is_empty()).unwrap_or(false)
            || em.get("fill_token").and_then(|v| v.as_str()).map(|s| !s.is_empty()).unwrap_or(false)
    });

    for lin in lineage_slice {
        let lid = val_str(lin, "leaf_id");
        let layer_id = lin.get("layer_id").and_then(|v| v.as_i64());
        let lmeta = leaves_meta.get(lid).copied();
        let slot = lin
            .get("layout_slot")
            .and_then(|v| v.as_str())
            .or_else(|| lmeta.and_then(|m| m.get("layout_slot")).and_then(|v| v.as_str()))
            .unwrap_or("");
        let pid = val_str(lin, "panel_id");

        if let Some(lyrid) = layer_id {
            let geom = layers_by_id
                .get(&lyrid)
                .and_then(|l| l.get("geom"))
                .and_then(|v| v.as_str())
                .unwrap_or("");
            let sem_role = lin
                .get("semantic_role")
                .and_then(|v| v.as_str())
                .or_else(|| lmeta.and_then(|m| m.get("semantic_role")).and_then(|v| v.as_str()))
                .unwrap_or("");
            let edit_pol = lin
                .get("edit_policy")
                .and_then(|v| v.as_str())
                .or_else(|| lmeta.and_then(|m| m.get("edit_policy")).and_then(|v| v.as_str()))
                .unwrap_or("");
            let editable_props: HashSet<&str> = role_contracts
                .and_then(|rc| rc.get(sem_role))
                .and_then(|r| r.get("editable"))
                .and_then(|v| v.as_array())
                .map(|arr| arr.iter().filter_map(|x| x.as_str()).collect())
                .unwrap_or_default();
            let allow_point_resize = editable_props.contains("point_size");
            let allow_font_resize = editable_props.contains("font_size");
            let is_label_layer =
                matches!(sem_role, "data_label" | "leader_line") || edit_pol == "movable";

            let Some(d_prims) = der_leaves.get(lid) else {
                if !auth_gates.contains("subset_visibility") {
                    violations.push(json!({
                        "kind": "missing_data_leaf",
                        "leaf_id": lid,
                        "geom": geom,
                    }));
                }
                continue;
            };
            let empty_vec = Vec::new();
            let o_prims = orig_leaves.get(lid).unwrap_or(&empty_vec);
            let meta_prims = elements_by_leaf.get(lid);

            if is_label_layer {
                if sem_role == "leader_line" {
                    continue;
                }
                if req.allow_label_move && !auth_gates.contains("label_text_override") {
                    let o_txts = counter_texts(o_prims);
                    let d_txts = counter_texts(d_prims);
                    checked_texts += o_txts.values().sum::<usize>();
                    let o_joined = norm_ws(
                        &o_prims
                            .iter()
                            .filter(|p| p.tag == "text")
                            .map(|p| p.text.as_str())
                            .collect::<Vec<_>>()
                            .join(" "),
                    );
                    let d_joined = norm_ws(
                        &d_prims
                            .iter()
                            .filter(|p| p.tag == "text")
                            .map(|p| p.text.as_str())
                            .collect::<Vec<_>>()
                            .join(" "),
                    );
                    if o_txts != d_txts && o_joined != d_joined {
                        violations.push(json!({
                            "kind": "text_mismatch",
                            "leaf_id": lid,
                            "role": "data_label",
                            "expected": o_txts,
                            "observed": d_txts,
                        }));
                    }
                }
                continue;
            }

            checked_data_leaves += 1;
            if o_prims.len() != d_prims.len() && !auth_gates.contains("subset_visibility") {
                violations.push(json!({
                    "kind": "primitive_count_mismatch",
                    "leaf_id": lid,
                    "expected": o_prims.len(),
                    "observed": d_prims.len(),
                }));
                continue;
            }

            let (sx, ox, sy, oy) = panel_affines.get(pid).copied().unwrap_or((1.0, 0.0, 1.0, 0.0));
            let panel_mat: Affine2D = [sx, 0.0, 0.0, sy, ox, oy];

            let mut d_by_eid: HashMap<&str, &WorldPrimitive> = HashMap::new();
            for dp in d_prims {
                if let Some(eid) = dp.el_id.as_deref() {
                    if !eid.is_empty() {
                        d_by_eid.insert(eid, dp);
                    }
                }
            }

            for (idx, op) in o_prims.iter().enumerate() {
                let eid = op.el_id.as_deref();
                let dp_opt = eid
                    .and_then(|e| d_by_eid.get(e).copied())
                    .or_else(|| d_prims.get(idx));
                let Some(dp) = dp_opt else {
                    violations.push(json!({
                        "kind": "missing_data_primitive",
                        "leaf_id": lid,
                        "element_id": eid,
                    }));
                    continue;
                };

                checked_primitives += 1;
                if op.tag != dp.tag {
                    violations.push(json!({
                        "kind": "primitive_tag_mismatch",
                        "leaf_id": lid,
                        "element_id": eid,
                        "expected": op.tag,
                        "observed": dp.tag,
                    }));
                    continue;
                }

                if op.tag == "text" && norm_ws(&op.text) != norm_ws(&dp.text) {
                    violations.push(json!({
                        "kind": "text_mismatch",
                        "leaf_id": lid,
                        "element_id": eid,
                        "expected": op.text,
                        "observed": dp.text,
                    }));
                }

                if let (Some(ob), Some(db)) = (op.bbox, dp.bbox) {
                    let exp_box = apply_affine_box(Some(ob), panel_mat).unwrap();
                    let ecx = 0.5 * (exp_box[0] + exp_box[2]);
                    let ecy = 0.5 * (exp_box[1] + exp_box[3]);
                    let dcx = 0.5 * (db[0] + db[2]);
                    let dcy = 0.5 * (db[1] + db[3]);
                    let ew = exp_box[2] - exp_box[0];
                    let eh = exp_box[3] - exp_box[1];
                    let dw = db[2] - db[0];
                    let dh = db[3] - db[1];

                    let delta = if op.tag == "circle" && allow_point_resize {
                        (ecx - dcx).abs().max((ecy - dcy).abs())
                    } else if op.tag == "text" && allow_font_resize {
                        if let (Some(oa), Some(da)) = (op.anchor, dp.anchor) {
                            let eax = sx * oa[0] + ox;
                            let eay = sy * oa[1] + oy;
                            (eax - da[0]).abs().max((eay - da[1]).abs())
                        } else {
                            (ecx - dcx)
                                .abs()
                                .max((ecy - dcy).abs())
                                .max((ew - dw).abs())
                                .max((eh - dh).abs())
                        }
                    } else {
                        (ecx - dcx)
                            .abs()
                            .max((ecy - dcy).abs())
                            .max((ew - dw).abs())
                            .max((eh - dh).abs())
                    };

                    if delta > max_affine_residual_pt {
                        max_affine_residual_pt = delta;
                    }
                    if delta > req.tol_pt {
                        violations.push(json!({
                            "kind": "geometry_drift",
                            "leaf_id": lid,
                            "element_id": eid,
                            "ordinal": idx + 1,
                            "tag": op.tag,
                            "max_delta_pt": round_dp(delta, 4),
                            "tol_pt": req.tol_pt,
                            "expected_bbox": [
                                round_dp(exp_box[0], 3),
                                round_dp(exp_box[1], 3),
                                round_dp(exp_box[2], 3),
                                round_dp(exp_box[3], 3)
                            ],
                            "observed_bbox": [
                                round_dp(db[0], 3),
                                round_dp(db[1], 3),
                                round_dp(db[2], 3),
                                round_dp(db[3], 3)
                            ],
                        }));
                    }
                }

                let emeta = eid
                    .and_then(|e| elements_by_id.get(e).copied())
                    .or_else(|| meta_prims.and_then(|v| v.get(idx).copied()));
                let ctok = emeta
                    .and_then(|m| m.get("color_token"))
                    .and_then(|v| v.as_str())
                    .filter(|s| !s.is_empty());
                let ftok = emeta
                    .and_then(|m| m.get("fill_token"))
                    .and_then(|v| v.as_str())
                    .filter(|s| !s.is_empty());
                if ctok.is_some() || ftok.is_some() {
                    tokenized_present = true;
                }
                if op.tag == "image" {
                    if let Some(ft) = ftok {
                        if ft.ends_with("::continuous") && op.href != dp.href {
                            if let Some((sid, _)) = ft.split_once("::") {
                                cont_changed_sids.insert(sid.to_string());
                            }
                        }
                    }
                }

                for prop in ["fill", "stroke"] {
                    let (ov, dv) = if prop == "fill" {
                        (op.fill.as_deref(), dp.fill.as_deref())
                    } else {
                        (op.stroke.as_deref(), dp.stroke.as_deref())
                    };
                    let (Some(ov), Some(dv)) = (ov, dv) else { continue };
                    let ctok_matches = ctok.map(|ct| {
                        ct.ends_with("::continuous")
                            || token_expected_hex.get(ct).map(|x| x.as_str()) == Some(ov)
                    }).unwrap_or(false);
                    let tok = if prop == "fill" {
                        ftok.or(if ctok_matches { ctok } else { None })
                    } else if ctok_matches {
                        ctok
                    } else {
                        None
                    };
                    if let Some(t) = tok {
                        token_remaps.entry(t.to_string()).or_default().insert(dv.to_string());
                        raw_color_remaps.entry(ov.to_string()).or_default().insert(dv.to_string());
                        if t.ends_with("::continuous") && dv != ov {
                            if let Some((sid, _)) = t.split_once("::") {
                                cont_changed_sids.insert(sid.to_string());
                            }
                        }
                    } else if tokenized_present
                        && ctok.is_none()
                        && ftok.is_none()
                        && dv != ov
                        && !auth_gates.contains("raw_color_override")
                    {
                        if unmapped_recolored.len() < 10 {
                            unmapped_recolored.push(json!({
                                "kind": "unmapped_mark_recolored",
                                "leaf_id": lid,
                                "element_id": eid,
                                "property": prop,
                                "original_color": ov,
                                "observed_color": dv,
                            }));
                        }
                    } else if !tokenized_present {
                        raw_color_remaps.entry(ov.to_string()).or_default().insert(dv.to_string());
                    }
                }
            }
        } else if slot.starts_with("axis")
            || lmeta.and_then(|m| m.get("semantic_role")).and_then(|v| v.as_str())
                == Some("axis_tick")
        {
            let empty_vec = Vec::new();
            let o_prims = orig_leaves.get(lid).unwrap_or(&empty_vec);
            let o_txts = counter_texts(o_prims);
            if !o_txts.is_empty() && !auth_gates.contains("breaks_selection") {
                if let Some(d_list) = der_leaves.get(lid) {
                    let d_txts = counter_texts(d_list);
                    checked_texts += o_txts.values().sum::<usize>();
                    if o_txts != d_txts {
                        violations.push(json!({
                            "kind": "text_mismatch",
                            "leaf_id": lid,
                            "role": "axis_ticks",
                            "expected": o_txts,
                            "observed": d_txts,
                        }));
                    }
                } else {
                    violations.push(json!({
                        "kind": "missing_axis_text_leaf",
                        "leaf_id": lid,
                    }));
                }
            }
        }
    }

    // 2. Palette & legend synchronization
    if tokenized_present {
        violations.extend(unmapped_recolored);
        for (tok, dcs) in &token_remaps {
            if tok.ends_with("::continuous") {
                continue;
            }
            if dcs.len() > 1 {
                violations.push(json!({
                    "kind": "inconsistent_scale_color",
                    "token": tok,
                    "observed_colors": dcs.iter().collect::<Vec<_>>(),
                }));
            }
        }

        let guide_entries = ir
            .and_then(|x| x.get("guides"))
            .and_then(|x| x.get("entries"))
            .and_then(|x| x.as_array())
            .map(|v| v.as_slice())
            .unwrap_or(&[]);

        let mut o_el_state: HashMap<&str, &WorldPrimitive> = HashMap::new();
        for list in orig_leaves.values() {
            for op in list {
                if let Some(eid) = op.el_id.as_deref() {
                    if !eid.is_empty() {
                        o_el_state.insert(eid, op);
                    }
                }
            }
        }
        let mut d_el_state: HashMap<&str, &WorldPrimitive> = HashMap::new();
        let mut d_el_colors: HashMap<&str, BTreeSet<String>> = HashMap::new();
        for list in der_leaves.values() {
            for dp in list {
                if let Some(eid) = dp.el_id.as_deref() {
                    if !eid.is_empty() {
                        d_el_state.insert(eid, dp);
                        let mut cols = BTreeSet::new();
                        if let Some(f) = &dp.fill {
                            cols.insert(f.clone());
                        }
                        if let Some(s) = &dp.stroke {
                            cols.insert(s.clone());
                        }
                        d_el_colors.insert(eid, cols);
                    }
                }
            }
        }

        for gent in guide_entries {
            let sids: Vec<String> = if let Some(arr) = gent.get("scale_ids").and_then(|v| v.as_array()) {
                arr.iter().filter_map(|v| v.as_str().map(|s| s.to_string())).collect()
            } else if let Some(s) = gent.get("scale_id").and_then(|v| v.as_str()) {
                vec![s.to_string()]
            } else {
                Vec::new()
            };

            if gent.get("kind").and_then(|v| v.as_str()) == Some("colorbar") {
                let matched_cont: Vec<String> = sids
                    .iter()
                    .filter(|s| cont_changed_sids.contains(*s))
                    .cloned()
                    .collect();
                if matched_cont.is_empty() {
                    continue;
                }
                let mut bar_eids: Vec<String> = Vec::new();
                if let Some(items) = gent.get("items").and_then(|v| v.as_array()) {
                    for it in items {
                        if let Some(bes) = it.get("bar_elements").and_then(|v| v.as_array()) {
                            for be in bes {
                                if let Some(s) = be.as_str() {
                                    bar_eids.push(s.to_string());
                                }
                            }
                        }
                    }
                }
                if !bar_eids.is_empty() {
                    let mut bar_updated = false;
                    for beid in &bar_eids {
                        if let (Some(oe), Some(de)) = (o_el_state.get(beid.as_str()), d_el_state.get(beid.as_str())) {
                            if oe.tag == "image" {
                                if oe.href != de.href {
                                    bar_updated = true;
                                    break;
                                }
                            } else if oe.fill != de.fill || oe.stroke != de.stroke {
                                bar_updated = true;
                                break;
                            }
                        }
                    }
                    if !bar_updated {
                        violations.push(json!({
                            "kind": "stale_colorbar_guide",
                            "guide_id": gent.get("guide_id"),
                            "scale_ids": matched_cont,
                            "bar_elements": bar_eids.iter().take(4).collect::<Vec<_>>(),
                        }));
                    }
                }
                continue;
            }

            for sid in &sids {
                let bound_layer_ids: HashSet<i64> = layers_by_id
                    .iter()
                    .filter(|(_, l)| {
                        l.get("scale_refs")
                            .and_then(|sr| sr.as_object())
                            .map(|obj| obj.values().any(|v| v.as_str() == Some(sid.as_str())))
                            .unwrap_or(false)
                    })
                    .map(|(&id, _)| id)
                    .collect();

                if let Some(items) = gent.get("items").and_then(|v| v.as_array()) {
                    for item in items {
                        let dom = item.get("domain").and_then(|v| v.as_str()).unwrap_or("");
                        let tok = format!("{sid}::{dom}");
                        let orig_hex = token_expected_hex.get(&tok);
                        let Some(expected_new) = token_remaps.get(&tok) else {
                            if let Some(oh) = orig_hex {
                                if !bound_layer_ids.is_empty() {
                                    let mut sw_changed_to: BTreeSet<String> = BTreeSet::new();
                                    if let Some(sws) = item.get("swatch_elements").and_then(|v| v.as_array()) {
                                        for sw_v in sws {
                                            if let Some(sw_id) = sw_v.as_str() {
                                                if let (Some(oe_sw), Some(de_sw)) =
                                                    (o_el_state.get(sw_id), d_el_state.get(sw_id))
                                                {
                                                    let mut oc_sw = BTreeSet::new();
                                                    if let Some(f) = &oe_sw.fill { oc_sw.insert(f.clone()); }
                                                    if let Some(s) = &oe_sw.stroke { oc_sw.insert(s.clone()); }
                                                    let mut dc_sw = BTreeSet::new();
                                                    if let Some(f) = &de_sw.fill { dc_sw.insert(f.clone()); }
                                                    if let Some(s) = &de_sw.stroke { dc_sw.insert(s.clone()); }
                                                    if !dc_sw.is_empty() && dc_sw != oc_sw {
                                                        sw_changed_to.extend(dc_sw);
                                                    }
                                                }
                                            }
                                        }
                                    }
                                    if !sw_changed_to.is_empty() {
                                        let mut stale_marks = 0usize;
                                        for lin in lineage_slice {
                                            if let Some(lyrid) = lin.get("layer_id").and_then(|v| v.as_i64()) {
                                                if !bound_layer_ids.contains(&lyrid) {
                                                    continue;
                                                }
                                                let lid_m = val_str(lin, "leaf_id");
                                                if let Some(d_list) = der_leaves.get(lid_m) {
                                                    for dp_m in d_list {
                                                        if dp_m.fill.as_deref() == Some(oh.as_str())
                                                            || dp_m.stroke.as_deref() == Some(oh.as_str())
                                                        {
                                                            stale_marks += 1;
                                                        }
                                                    }
                                                }
                                            }
                                        }
                                        if stale_marks > 0 {
                                            violations.push(json!({
                                                "kind": "orphaned_guide_recolor",
                                                "guide_id": gent.get("guide_id"),
                                                "token": tok,
                                                "legend_colors": sw_changed_to.iter().collect::<Vec<_>>(),
                                                "unchanged_data_color": oh,
                                                "unchanged_mark_count": stale_marks,
                                            }));
                                        }
                                    }
                                }
                            }
                            continue;
                        };
                        let Some(oh) = orig_hex else { continue };
                        if expected_new.len() == 1 && expected_new.contains(oh) {
                            continue;
                        }
                        if let Some(sws) = item.get("swatch_elements").and_then(|v| v.as_array()) {
                            for sw_v in sws {
                                if let Some(sw_id) = sw_v.as_str() {
                                    if let Some(sw_cols) = d_el_colors.get(sw_id) {
                                        if !sw_cols.is_empty() && sw_cols.is_disjoint(expected_new) {
                                            violations.push(json!({
                                                "kind": "stale_legend_color",
                                                "guide_id": gent.get("guide_id"),
                                                "token": tok,
                                                "swatch_element_id": sw_id,
                                                "observed_colors": sw_cols.iter().collect::<Vec<_>>(),
                                                "expected_remapped_color": expected_new.iter().collect::<Vec<_>>(),
                                            }));
                                        }
                                    }
                                }
                            }
                        }
                    }
                }
            }
        }
    } else {
        let mut scale_colors: HashSet<String> = HashSet::new();
        if let Some(scales) = ir.and_then(|x| x.get("scales")).and_then(|x| x.as_array()) {
            for sc in scales {
                if let Some(maps) = sc.get("map").and_then(|v| v.as_array()) {
                    for m in maps {
                        if let Some(h) = normalize_hex(m.get("value").and_then(|v| v.as_str())) {
                            scale_colors.insert(h);
                        }
                    }
                }
            }
        }
        for (oc, dcs) in &raw_color_remaps {
            if !scale_colors.contains(oc) {
                continue;
            }
            let non_self: Vec<&String> = dcs.iter().filter(|c| *c != oc).collect();
            if non_self.is_empty() {
                continue;
            }
            if dcs.len() > 1 {
                violations.push(json!({
                    "kind": "inconsistent_scale_color",
                    "original_color": oc,
                    "observed_colors": dcs.iter().collect::<Vec<_>>(),
                }));
            }
            for lin in lineage_slice {
                let lid = val_str(lin, "leaf_id");
                let lmeta = leaves_meta.get(lid).copied();
                let slot = lin
                    .get("layout_slot")
                    .and_then(|v| v.as_str())
                    .or_else(|| lmeta.and_then(|m| m.get("layout_slot")).and_then(|v| v.as_str()))
                    .unwrap_or("");
                if slot.starts_with("guide-box") {
                    if let Some(d_list) = der_leaves.get(lid) {
                        for dp in d_list {
                            if dp.fill.as_deref() == Some(oc.as_str()) {
                                violations.push(json!({
                                    "kind": "stale_legend_color",
                                    "leaf_id": lid,
                                    "stale_color": oc,
                                    "expected_remapped_color": non_self,
                                }));
                            }
                            if dp.stroke.as_deref() == Some(oc.as_str()) {
                                violations.push(json!({
                                    "kind": "stale_legend_color",
                                    "leaf_id": lid,
                                    "stale_color": oc,
                                    "expected_remapped_color": non_self,
                                }));
                            }
                        }
                    }
                }
            }
        }
    }

    let ok = violations.is_empty();
    let backend_tag = if cfg!(target_arch = "wasm32") {
        "wasm"
    } else {
        "rust"
    };
    let mut out = json!({
        "ok": ok,
        "format": "gloss-view-receipt",
        "view_id": req.view_id.as_deref().unwrap_or("derived"),
        "gate_status": if ok { "PASS" } else { "FAIL" },
        "schema_version": am.get("schema_version").and_then(|v| v.as_str()).unwrap_or("1.2.0"),
        "capture_id": am.get("capture_id"),
        "parent_manifest_sha256": req.parent_manifest_sha256,
        "parent_scene_sha256": actual_scene_sha,
        "derived_svg": {
            "path": req.derived_path_name.as_deref().unwrap_or("derived.svg"),
            "bytes": req.derived_svg.len(),
            "sha256": derived_sha,
        },
        "checked_data_leaves": checked_data_leaves,
        "checked_primitives": checked_primitives,
        "checked_texts": checked_texts,
        "max_affine_residual_pt": round_dp(max_affine_residual_pt, 6),
        "tol_pt": req.tol_pt,
        "authorized_gates": auth_gates.into_iter().collect::<Vec<_>>(),
        "operations": req.operations,
        "violations": violations,
        "engine_backend": backend_tag,
    });
    if !ok {
        out["error_code"] = json!("FIDELITY_CONTRACT_VIOLATION");
        out["retry_guidance"] = json!(
            "Revert any direct coordinate transforms on locked data_mark leaves, keep axis tick strings intact, and use remap_palette (with scale_id/semantic_key) so legend swatches update atomically with data marks."
        );
    }
    Ok(out)
}
