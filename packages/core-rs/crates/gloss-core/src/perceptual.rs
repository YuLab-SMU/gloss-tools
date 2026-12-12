//! Deterministic Points-of-View Perceptual & Visual Honesty Gate (`perceptual_gate.py` exact parity port).
//! Implements Machado (2009) CVD matrices, CIELAB, exact CIEDE2000 (Sharma 2005), WCAG 2.1 contrast,
//! O(N log N) sweep-line bbox overplotting occlusion, and full in-memory PoV audit.

use std::collections::{BTreeMap, BTreeSet, HashMap, HashSet};

use roxmltree::Document;
use serde::{Deserialize, Serialize};
use serde_json::{json, Value};

use crate::scene::{get_style_prop, normalize_hex, parse_float_opt};
use crate::tabular::quantile_r7_sorted;

const CVD_PROTAN: [[f64; 3]; 3] = [
    [0.152286, 1.052583, -0.204868],
    [0.114503, 0.786281, 0.099216],
    [-0.003882, -0.048116, 1.051998],
];
const CVD_DEUTAN: [[f64; 3]; 3] = [
    [0.367322, 0.860646, -0.227968],
    [0.280085, 0.672501, 0.047413],
    [-0.011820, 0.042940, 0.968881],
];
const CVD_TRITAN: [[f64; 3]; 3] = [
    [1.255528, -0.076749, -0.178779],
    [-0.078411, 0.930809, 0.147602],
    [0.004733, 0.691367, 0.303900],
];

fn round_dp(v: f64, dp: i32) -> f64 {
    let f = 10f64.powi(dp);
    (v * f).round() / f
}

pub fn hex_to_srgb01(hex_color: Option<&str>) -> Option<[f64; 3]> {
    let nh = normalize_hex(hex_color)?;
    let b = nh.as_bytes();
    if b.len() != 7 || b[0] != b'#' {
        return None;
    }
    let r = u8::from_str_radix(&nh[1..3], 16).ok()? as f64 / 255.0;
    let g = u8::from_str_radix(&nh[3..5], 16).ok()? as f64 / 255.0;
    let bl = u8::from_str_radix(&nh[5..7], 16).ok()? as f64 / 255.0;
    Some([r, g, bl])
}

#[inline]
fn srgb_to_linear(c: f64) -> f64 {
    if c <= 0.04045 {
        c / 12.92
    } else {
        ((c + 0.055) / 1.055).powf(2.4)
    }
}

#[inline]
fn linear_to_srgb(c: f64) -> f64 {
    let cc = c.clamp(0.0, 1.0);
    if cc <= 0.0031308 {
        12.92 * cc
    } else {
        1.055 * cc.powf(1.0 / 2.4) - 0.055
    }
}

pub fn simulate_cvd_rgb(srgb: [f64; 3], deficiency: &str) -> [f64; 3] {
    let mat = match deficiency {
        "protanopia" => &CVD_PROTAN,
        "deuteranopia" => &CVD_DEUTAN,
        "tritanopia" => &CVD_TRITAN,
        _ => return srgb,
    };
    let lr = srgb_to_linear(srgb[0]);
    let lg = srgb_to_linear(srgb[1]);
    let lb = srgb_to_linear(srgb[2]);
    let sr = mat[0][0] * lr + mat[0][1] * lg + mat[0][2] * lb;
    let sg = mat[1][0] * lr + mat[1][1] * lg + mat[1][2] * lb;
    let sb = mat[2][0] * lr + mat[2][1] * lg + mat[2][2] * lb;
    [linear_to_srgb(sr), linear_to_srgb(sg), linear_to_srgb(sb)]
}

pub fn srgb_to_lab(srgb: [f64; 3]) -> [f64; 3] {
    let r = srgb_to_linear(srgb[0]);
    let g = srgb_to_linear(srgb[1]);
    let b = srgb_to_linear(srgb[2]);
    let x = (0.4124564 * r + 0.3575761 * g + 0.1804375 * b) / 0.95047;
    let y = (0.2126729 * r + 0.7151522 * g + 0.0721750 * b) / 1.00000;
    let z = (0.0193339 * r + 0.1191920 * g + 0.9503041 * b) / 1.08883;
    let f = |t: f64| -> f64 {
        if t > 0.008856 {
            t.cbrt()
        } else {
            7.787 * t + 16.0 / 116.0
        }
    };
    let (fx, fy, fz) = (f(x), f(y), f(z));
    [116.0 * fy - 16.0, 500.0 * (fx - fy), 200.0 * (fy - fz)]
}

pub fn ciede2000(lab1: [f64; 3], lab2: [f64; 3]) -> f64 {
    let [l1, a1, b1] = lab1;
    let [l2, a2, b2] = lab2;
    let c1 = a1.hypot(b1);
    let c2 = a2.hypot(b2);
    let c_bar = 0.5 * (c1 + c2);
    let c_bar7 = c_bar.powi(7);
    let p25_7 = 25.0f64.powi(7);
    let g = if c_bar > 0.0 {
        0.5 * (1.0 - (c_bar7 / (c_bar7 + p25_7)).sqrt())
    } else {
        0.0
    };
    let a1p = (1.0 + g) * a1;
    let a2p = (1.0 + g) * a2;
    let c1p = a1p.hypot(b1);
    let c2p = a2p.hypot(b2);
    let hp = |ap: f64, b: f64| -> f64 {
        if ap == 0.0 && b == 0.0 {
            0.0
        } else {
            let deg = b.atan2(ap).to_degrees();
            if deg < 0.0 { deg + 360.0 } else { deg }
        }
    };
    let h1p = hp(a1p, b1);
    let h2p = hp(a2p, b2);
    let dlp = l2 - l1;
    let dcp = c2p - c1p;
    let dhp = if c1p * c2p == 0.0 {
        0.0
    } else {
        let diff = h2p - h1p;
        if diff.abs() <= 180.0 {
            diff
        } else if diff > 180.0 {
            diff - 360.0
        } else {
            diff + 360.0
        }
    };
    let d_h_p = 2.0 * (c1p * c2p).sqrt() * (0.5 * dhp).to_radians().sin();
    let l_bar_p = 0.5 * (l1 + l2);
    let c_bar_p = 0.5 * (c1p + c2p);
    let h_bar_p = if c1p * c2p == 0.0 {
        h1p + h2p
    } else if (h1p - h2p).abs() <= 180.0 {
        0.5 * (h1p + h2p)
    } else if (h1p + h2p) < 360.0 {
        0.5 * (h1p + h2p + 360.0)
    } else {
        0.5 * (h1p + h2p - 360.0)
    };
    let t = 1.0
        - 0.17 * (h_bar_p - 30.0).to_radians().cos()
        + 0.24 * (2.0 * h_bar_p).to_radians().cos()
        + 0.32 * (3.0 * h_bar_p + 6.0).to_radians().cos()
        - 0.20 * (4.0 * h_bar_p - 63.0).to_radians().cos();
    let d_theta = 30.0 * (-(((h_bar_p - 275.0) / 25.0).powi(2))).exp();
    let c_bar_p7 = c_bar_p.powi(7);
    let r_c = if c_bar_p > 0.0 {
        2.0 * (c_bar_p7 / (c_bar_p7 + p25_7)).sqrt()
    } else {
        0.0
    };
    let l_term = (l_bar_p - 50.0).powi(2);
    let s_l = 1.0 + (0.015 * l_term) / (20.0 + l_term).sqrt();
    let s_c = 1.0 + 0.045 * c_bar_p;
    let s_h = 1.0 + 0.015 * c_bar_p * t;
    let r_t = -(2.0 * d_theta).to_radians().sin() * r_c;
    let dl_s = dlp / s_l;
    let dc_s = dcp / s_c;
    let dh_s = d_h_p / s_h;
    (dl_s * dl_s + dc_s * dc_s + dh_s * dh_s + r_t * dc_s * dh_s)
        .max(0.0)
        .sqrt()
}

pub fn color_delta_e(hex1: &str, hex2: &str, deficiency: Option<&str>) -> Option<f64> {
    let mut rgb1 = hex_to_srgb01(Some(hex1))?;
    let mut rgb2 = hex_to_srgb01(Some(hex2))?;
    if let Some(df) = deficiency {
        rgb1 = simulate_cvd_rgb(rgb1, df);
        rgb2 = simulate_cvd_rgb(rgb2, df);
    }
    Some(ciede2000(srgb_to_lab(rgb1), srgb_to_lab(rgb2)))
}

#[derive(Debug, Deserialize)]
pub struct MarkBoxInput {
    pub x0: f64,
    pub y0: f64,
    pub x1: f64,
    pub y1: f64,
    pub is_opaque: bool,
}

#[derive(Debug, Serialize)]
pub struct SweepOverplotRes {
    pub n_marks_checked: usize,
    pub overlap_fraction: f64,
    pub opaque_fraction: f64,
}

/// Fast sweep-line bbox overplotting detector matching `perceptual_gate.py`.
pub fn sweep_overplotting(marks_in: &[(f64, f64, f64, f64, bool)], cap_1500: bool) -> SweepOverplotRes {
    let mut marks: Vec<(f64, f64, f64, f64, bool)> = if cap_1500 && marks_in.len() > 1500 {
        let step = (marks_in.len() / 1500).max(1);
        marks_in.iter().step_by(step).copied().collect()
    } else {
        marks_in.to_vec()
    };
    let n = marks.len();
    if n == 0 {
        return SweepOverplotRes {
            n_marks_checked: 0,
            overlap_fraction: 0.0,
            opaque_fraction: 0.0,
        };
    }
    marks.sort_by(|a, b| a.0.total_cmp(&b.0));
    let mut overlapped = vec![false; n];
    for i in 0..n {
        let (ax0, ay0, ax1, ay1, _) = marks[i];
        let area_a = ((ax1 - ax0) * (ay1 - ay0)).max(1e-6);
        for j in (i + 1)..n {
            let (bx0, by0, bx1, by1, _) = marks[j];
            if bx0 >= ax1 {
                break;
            }
            let iy = ay1.min(by1) - ay0.max(by0);
            if iy <= 0.0 {
                continue;
            }
            let ix = ax1.min(bx1) - ax0.max(bx0);
            if ix <= 0.0 {
                continue;
            }
            let area_b = ((bx1 - bx0) * (by1 - by0)).max(1e-6);
            if (ix * iy) / area_a.min(area_b) >= 0.40 {
                overlapped[i] = true;
                overlapped[j] = true;
            }
        }
    }
    let overlap_frac = overlapped.iter().filter(|&&f| f).count() as f64 / (n as f64);
    let opaque_frac = marks.iter().filter(|m| m.4).count() as f64 / (n as f64);
    SweepOverplotRes {
        n_marks_checked: n,
        overlap_fraction: overlap_frac,
        opaque_fraction: opaque_frac,
    }
}

#[derive(Debug, Deserialize)]
pub struct AuditPerceptualReq {
    pub asset_map: Value,
    #[serde(default)]
    pub leaves: Vec<Value>,
    #[serde(default)]
    pub elements: Vec<Value>,
    pub svg: String,
    #[serde(default)]
    pub derived_svg: Option<String>,
    /// Optional pre-loaded tables: `{ table_id: { cols: [...], rows: [{...}] } }`
    #[serde(default)]
    pub tables: HashMap<String, Value>,
}

struct ElStyle {
    fill: Option<String>,
    stroke: Option<String>,
    fill_opacity: Option<String>,
    opacity: Option<String>,
    stroke_dasharray: Option<String>,
}

fn index_derived_svg_styles(svg: &str) -> (HashMap<String, ElStyle>, bool) {
    let mut map = HashMap::new();
    let mut has_direct_labels = false;
    if let Ok(doc) = Document::parse(svg) {
        for node in doc.descendants() {
            if !node.is_element() {
                continue;
            }
            if node.attribute("data-gloss-direct-labels") == Some("true") {
                has_direct_labels = true;
            }
            if let Some(eid) = node.attribute("data-gloss-el") {
                map.insert(
                    eid.to_string(),
                    ElStyle {
                        fill: get_style_prop(&node, "fill"),
                        stroke: get_style_prop(&node, "stroke"),
                        fill_opacity: get_style_prop(&node, "fill-opacity"),
                        opacity: get_style_prop(&node, "opacity"),
                        stroke_dasharray: get_style_prop(&node, "stroke-dasharray"),
                    },
                );
            }
        }
    }
    (map, has_direct_labels)
}

fn val_to_f64(v: Option<&Value>) -> Option<f64> {
    let v = v?;
    if let Some(f) = v.as_f64() {
        return if f.is_finite() { Some(f) } else { None };
    }
    if let Some(s) = v.as_str() {
        return parse_float_opt(Some(s));
    }
    None
}

/// Full in-memory Points-of-View perceptual & visual honesty audit (runs natively in Rust AND browser WASM).
pub fn audit_perceptual_in_memory(req: &AuditPerceptualReq) -> Result<Value, String> {
    let am = &req.asset_map;
    let ir = am.get("ir");
    let mut findings: Vec<Value> = Vec::new();
    let mut rec_ops: Vec<Value> = Vec::new();
    let mut metrics = serde_json::Map::new();

    let derived_info = req.derived_svg.as_deref().map(index_derived_svg_styles);

    // --- 1. Color scales (CVD, grayscale collapse, overload, non-monotonic/diverging ramps) ---
    let scales = ir
        .and_then(|x| x.get("scales"))
        .and_then(|x| x.as_array())
        .map(|v| v.as_slice())
        .unwrap_or(&[]);
    let mut secondary_channels: HashSet<String> = scales
        .iter()
        .filter_map(|sc| sc.get("aesthetic").and_then(|v| v.as_str()))
        .map(|s| s.to_ascii_lowercase())
        .filter(|s| s == "shape" || s == "linetype")
        .collect();

    let mut derived_token_hex: HashMap<String, String> = HashMap::new();
    let mut derived_token_dash: HashMap<String, BTreeSet<String>> = HashMap::new();
    if let Some((ref el_styles, _)) = derived_info {
        for em in &req.elements {
            let Some(eid) = em.get("element_id").and_then(|v| v.as_str()) else { continue };
            let Some(dst) = el_styles.get(eid) else { continue };
            let fhex = normalize_hex(dst.fill.as_deref());
            let shex = normalize_hex(dst.stroke.as_deref());
            let dash = dst.stroke_dasharray.as_deref().unwrap_or("").trim();
            for (tok_opt, pref) in [
                (em.get("fill_token").and_then(|v| v.as_str()), fhex.as_ref().or(shex.as_ref())),
                (em.get("color_token").and_then(|v| v.as_str()), shex.as_ref().or(fhex.as_ref())),
            ] {
                if let Some(tok_k) = tok_opt {
                    if let Some(ph) = pref {
                        if !tok_k.ends_with("::continuous") {
                            derived_token_hex.insert(tok_k.to_string(), ph.clone());
                        }
                    }
                    if !dash.is_empty() && !dash.eq_ignore_ascii_case("none") {
                        let sid = tok_k.split("::").next().unwrap_or("");
                        derived_token_dash.entry(sid.to_string()).or_default().insert(dash.to_string());
                    }
                }
            }
        }
        if derived_token_dash.values().any(|s| s.len() >= 2) {
            secondary_channels.insert("linetype".to_string());
        }
    }

    let mut min_cvd_de: Option<f64> = None;
    let mut min_gray_dl: Option<f64> = None;
    let mut color_scales_checked = 0usize;

    for sc in scales {
        let aes = sc.get("aesthetic").and_then(|v| v.as_str()).unwrap_or("").to_ascii_lowercase();
        if !(aes.starts_with("colour") || aes.starts_with("color") || aes.starts_with("fill")) {
            continue;
        }
        let stype = sc.get("scale_type").and_then(|v| v.as_str()).unwrap_or("").to_ascii_lowercase();
        let sid = sc.get("scale_id").and_then(|v| v.as_str()).unwrap_or("");
        let field = sc.get("field").and_then(|v| v.as_str()).unwrap_or("");
        color_scales_checked += 1;

        if stype == "discrete" {
            let mut pairs: Vec<(String, String)> = Vec::new();
            let mut seen_dom: HashSet<String> = HashSet::new();
            if let Some(maps) = sc.get("map").and_then(|v| v.as_array()) {
                for ent in maps {
                    let dom = ent
                        .get("domain")
                        .or_else(|| ent.get("label"))
                        .and_then(|v| v.as_str())
                        .unwrap_or("")
                        .to_string();
                    let tok_key = format!("{sid}::{dom}");
                    let hx = derived_token_hex
                        .get(&tok_key)
                        .cloned()
                        .or_else(|| normalize_hex(ent.get("value").and_then(|v| v.as_str())));
                    if let Some(h) = hx {
                        if !dom.is_empty() && seen_dom.insert(dom.clone()) {
                            pairs.push((dom, h));
                        }
                    }
                }
            }
            if pairs.len() < 2 {
                continue;
            }
            if pairs.len() > 7 {
                findings.push(json!({
                    "code": "PERCEPTUAL_COLOR_OVERLOAD",
                    "severity": "ADVISORY",
                    "gate": "GateE_Perceptual",
                    "pov_reference": "Avoiding color (Jul 2011); Color coding (Aug 2010)",
                    "detail": {"scale_id": sid, "field": field, "n_levels": pairs.len(), "recommended_max": 7},
                    "remediation": format!("Scale '{sid}' encodes {} discrete categories with color alone (>7 exceeds rapid human hue discrimination).", pairs.len()),
                }));
            }
            let labs_norm: Vec<[f64; 3]> = pairs
                .iter()
                .map(|(_, h)| srgb_to_lab(hex_to_srgb01(Some(h)).unwrap_or([0.5, 0.5, 0.5])))
                .collect();
            let mut cvd_collisions = Vec::new();
            let mut gray_collisions = Vec::new();
            for i in 0..pairs.len() {
                for j in (i + 1)..pairs.len() {
                    let (d1, h1) = &pairs[i];
                    let (d2, h2) = &pairs[j];
                    let de_norm = color_delta_e(h1, h2, None).unwrap_or(0.0);
                    let de_prot = color_delta_e(h1, h2, Some("protanopia")).unwrap_or(0.0);
                    let de_deut = color_delta_e(h1, h2, Some("deuteranopia")).unwrap_or(0.0);
                    let de_trit = color_delta_e(h1, h2, Some("tritanopia")).unwrap_or(0.0);
                    let worst_rg = de_prot.min(de_deut);
                    let worst_all = worst_rg.min(de_trit);
                    min_cvd_de = Some(min_cvd_de.map_or(worst_all, |m| m.min(worst_all)));
                    if de_norm >= 12.0 && (worst_rg < 12.0 || de_trit < 9.5) {
                        let worst_type = if de_deut <= de_prot && de_deut <= de_trit {
                            "deuteranopia"
                        } else if de_prot <= de_trit {
                            "protanopia"
                        } else {
                            "tritanopia"
                        };
                        cvd_collisions.push(json!({
                            "pair": [d1, d2],
                            "hex_pair": [h1, h2],
                            "normal_delta_e": round_dp(de_norm, 2),
                            "deuteranopia_delta_e": round_dp(de_deut, 2),
                            "protanopia_delta_e": round_dp(de_prot, 2),
                            "tritanopia_delta_e": round_dp(de_trit, 2),
                            "worst_deficiency": worst_type,
                        }));
                    }
                    let dl = (labs_norm[i][0] - labs_norm[j][0]).abs();
                    min_gray_dl = Some(min_gray_dl.map_or(dl, |m| m.min(dl)));
                    if de_norm >= 12.0 && dl < 6.0 {
                        gray_collisions.push(json!({
                            "pair": [d1, d2],
                            "hex_pair": [h1, h2],
                            "delta_L": round_dp(dl, 2),
                        }));
                    }
                }
            }
            if !cvd_collisions.is_empty() {
                findings.push(json!({
                    "code": "PERCEPTUAL_CVD_COLLISION",
                    "severity": "WARN",
                    "gate": "GateE_Perceptual",
                    "pov_reference": "Color blindness (Jun 2011); Color coding (Aug 2010)",
                    "detail": {
                        "scale_id": sid,
                        "aesthetic": aes,
                        "field": field,
                        "n_colliding_pairs": cvd_collisions.len(),
                        "collisions": cvd_collisions.iter().take(6).cloned().collect::<Vec<_>>(),
                    },
                    "remediation": format!("Scale '{sid}' has {} category pair(s) that collapse under color vision deficiency. Remap to Okabe-Ito.", cvd_collisions.len()),
                }));
                rec_ops.push(json!({
                    "op": "remap_palette",
                    "scale_id": sid,
                    "aesthetic": if aes.starts_with("fill") { "fill" } else { "colour" },
                    "palette": "okabe-ito",
                    "reason": "Resolve CVD color collision",
                }));
            }
            if pairs.len() >= 3 && !gray_collisions.is_empty() && secondary_channels.is_empty() {
                findings.push(json!({
                    "code": "PERCEPTUAL_GRAYSCALE_COLLAPSE",
                    "severity": "ADVISORY",
                    "gate": "GateE_Perceptual",
                    "pov_reference": "Avoiding color (Jul 2011); Plotting symbols (Jun 2013)",
                    "detail": {
                        "scale_id": sid,
                        "aesthetic": aes,
                        "n_low_luminance_diff_pairs": gray_collisions.len(),
                        "pairs": gray_collisions.iter().take(4).cloned().collect::<Vec<_>>(),
                    },
                    "remediation": format!("Scale '{sid}' has category pairs with nearly identical luminance (ΔL* < 6). Consider encode_dual_channel."),
                }));
            }
        } else if stype == "continuous" {
            let stops_raw = sc
                .get("stops")
                .or_else(|| sc.get("map"))
                .and_then(|v| v.as_array())
                .map(|v| v.as_slice())
                .unwrap_or(&[]);
            let mut stops: Vec<(f64, String, [f64; 3])> = Vec::new();
            for (idx, st) in stops_raw.iter().enumerate() {
                let Some(hx) = normalize_hex(st.get("value").and_then(|v| v.as_str())) else { continue };
                let Some(rgb) = hex_to_srgb01(Some(&hx)) else { continue };
                let coord = val_to_f64(st.get("domain"))
                    .or_else(|| val_to_f64(st.get("pos")))
                    .unwrap_or(idx as f64);
                stops.push((coord, hx, srgb_to_lab(rgb)));
            }
            if stops.len() < 3 {
                continue;
            }
            stops.sort_by(|a, b| a.0.total_cmp(&b.0));
            let l_vals: Vec<f64> = stops.iter().map(|s| s.2[0]).collect();
            let c_vals: Vec<f64> = stops.iter().map(|s| s.2[1].hypot(s.2[2])).collect();
            let sc_dom: Vec<f64> = sc
                .get("domain")
                .or_else(|| sc.get("limits"))
                .and_then(|v| v.as_array())
                .map(|arr| arr.iter().filter_map(|x| val_to_f64(Some(x))).collect())
                .unwrap_or_default();
            let (d_lo, d_hi) = if sc_dom.len() >= 2 {
                (
                    sc_dom.iter().copied().fold(f64::INFINITY, f64::min),
                    sc_dom.iter().copied().fold(f64::NEG_INFINITY, f64::max),
                )
            } else {
                (stops.first().unwrap().0, stops.last().unwrap().0)
            };
            let d_span = d_hi - d_lo;
            let is_signed = d_span > 1e-9 && d_lo < 0.0 && d_hi > 0.0 && d_lo.abs().min(d_hi.abs()) >= 0.15 * d_span;
            let mut reversals = 0usize;
            let mut last_dir = 0i32;
            let mut anchor_l = l_vals[0];
            for &lv in &l_vals[1..] {
                let diff = lv - anchor_l;
                if diff.abs() >= 8.0 {
                    let cur_dir = if diff > 0.0 { 1 } else { -1 };
                    if last_dir != 0 && cur_dir != last_dir {
                        reversals += 1;
                    }
                    last_dir = cur_dir;
                    anchor_l = lv;
                }
            }
            if is_signed {
                let zero_frac = (0.0 - d_lo) / d_span;
                let (mid_idx, &mid_chroma) = c_vals
                    .iter()
                    .enumerate()
                    .min_by(|a, b| a.1.total_cmp(b.1))
                    .unwrap();
                let mid_frac = if d_span > 1e-9 { (stops[mid_idx].0 - d_lo) / d_span } else { 0.5 };
                let is_monotonic_seq = reversals == 0 && (l_vals.last().unwrap() - l_vals[0]).abs() >= 20.0;
                let is_rainbow_signed = reversals >= 2 && mid_chroma > 22.0;
                let midpoint_shifted = mid_chroma <= 22.0 && (mid_frac - zero_frac).abs() > 0.20;
                if is_monotonic_seq || is_rainbow_signed || midpoint_shifted {
                    let reason_tag = if is_rainbow_signed {
                        "rainbow_non_diverging"
                    } else if is_monotonic_seq {
                        "unidirectional_sequential_on_signed"
                    } else {
                        "off_zero_neutral_midpoint"
                    };
                    findings.push(json!({
                        "code": "PERCEPTUAL_DIVERGING_ASYMMETRY",
                        "severity": "WARN",
                        "gate": "GateE_Perceptual",
                        "pov_reference": "Mapping quantitative data to color (Aug 2012); Heat maps (Mar 2012)",
                        "detail": {
                            "scale_id": sid,
                            "field": field,
                            "domain": [round_dp(d_lo, 4), round_dp(d_hi, 4)],
                            "issue": reason_tag,
                            "luminance_reversals": reversals,
                            "zero_position_frac": round_dp(zero_frac, 3),
                            "neutral_stop_frac": round_dp(mid_frac, 3),
                            "min_stop_chroma": round_dp(mid_chroma, 2),
                        },
                        "remediation": format!("Signed quantitative scale '{sid}' uses a {reason_tag} palette. Use a zero-centered diverging colorblind-safe ramp (e.g. puor-safe)."),
                    }));
                    rec_ops.push(json!({
                        "op": "remap_palette",
                        "scale_id": sid,
                        "aesthetic": if aes.starts_with("fill") { "fill" } else { "colour" },
                        "palette": "puor-safe",
                        "reason": "Align signed continuous data to zero-centered diverging palette",
                    }));
                }
            } else if reversals >= 1 {
                findings.push(json!({
                    "code": "PERCEPTUAL_NON_MONOTONIC_RAMP",
                    "severity": if reversals >= 2 { "WARN" } else { "ADVISORY" },
                    "gate": "GateE_Perceptual",
                    "pov_reference": "Color coding (Aug 2010); Mapping quantitative data to color (Aug 2012)",
                    "detail": {
                        "scale_id": sid,
                        "field": field,
                        "luminance_reversals": reversals,
                        "luminance_profile": l_vals.iter().take(10).map(|&v| round_dp(v, 1)).collect::<Vec<_>>(),
                        "sample_stops": stops.iter().take(8).map(|s| s.1.clone()).collect::<Vec<_>>(),
                    },
                    "remediation": format!("Continuous scale '{sid}' shows {reversals} luminance reversal(s). Switch to viridis, cividis, or magma."),
                }));
                rec_ops.push(json!({
                    "op": "remap_palette",
                    "scale_id": sid,
                    "aesthetic": if aes.starts_with("fill") { "fill" } else { "colour" },
                    "palette": "viridis",
                    "reason": "Replace non-monotonic luminance ramp with perceptually uniform sequential palette",
                }));
            }
        }
    }
    metrics.insert("color_scales_checked".to_string(), json!(color_scales_checked));
    metrics.insert("min_cvd_delta_e".to_string(), match min_cvd_de { Some(v) => json!(round_dp(v, 2)), None => Value::Null });
    metrics.insert("min_grayscale_delta_L".to_string(), match min_gray_dl { Some(v) => json!(round_dp(v, 2)), None => Value::Null });

    // --- 2. Bar truncated baseline & heatmap range crush (from IR + optional preloaded tables) ---
    let layers = ir.and_then(|x| x.get("layers")).and_then(|x| x.as_array()).map(|v| v.as_slice()).unwrap_or(&[]);
    let panels = ir.and_then(|x| x.get("panels")).and_then(|x| x.as_array()).map(|v| v.as_slice()).unwrap_or(&[]);
    let trees = ir.and_then(|x| x.get("trees")).and_then(|x| x.as_array()).map(|v| v.as_slice()).unwrap_or(&[]);

    let bar_geoms: Vec<&str> = layers
        .iter()
        .filter_map(|l| l.get("geom").and_then(|v| v.as_str()))
        .filter(|g| matches!(*g, "GeomBar" | "GeomCol" | "GeomArea"))
        .collect();
    if !bar_geoms.is_empty() {
        let mut uniq: Vec<&str> = bar_geoms.clone();
        uniq.sort_unstable();
        uniq.dedup();
        for pan in panels {
            let flipped = pan.get("flipped").and_then(|v| v.as_bool()).unwrap_or(false);
            let trans = pan
                .get(if flipped { "x_trans" } else { "y_trans" })
                .and_then(|v| v.as_str())
                .unwrap_or("identity")
                .to_ascii_lowercase();
            if !matches!(trans.as_str(), "identity" | "" | "linear") {
                continue;
            }
            let dom = pan
                .get(if flipped { "x_data_domain" } else { "y_data_domain" })
                .or_else(|| pan.get(if flipped { "x_domain" } else { "y_domain" }))
                .and_then(|v| v.as_array());
            if let Some(arr) = dom {
                let nums: Vec<f64> = arr.iter().filter_map(|x| val_to_f64(Some(x))).collect();
                if nums.len() >= 2 {
                    let lo = nums.iter().copied().fold(f64::INFINITY, f64::min);
                    let hi = nums.iter().copied().fold(f64::NEG_INFINITY, f64::max);
                    let span = (hi - lo).max(1e-9);
                    if lo > 0.02 * span || hi < -0.02 * span {
                        findings.push(json!({
                            "code": "PERCEPTUAL_TRUNCATED_BAR_BASELINE",
                            "severity": "WARN",
                            "gate": "GateE_Perceptual",
                            "pov_reference": "Bar charts and box plots (Feb 2014); Design of data figures (Sep 2010)",
                            "detail": {
                                "panel_id": pan.get("panel_id"),
                                "axis": if flipped { "x" } else { "y" },
                                "domain": [round_dp(lo, 4), round_dp(hi, 4)],
                                "geoms": uniq,
                            },
                            "remediation": format!("Bar/area panel uses a non-zero baseline [{lo:.3}, {hi:.3}], distorting visual length ratios."),
                        }));
                    }
                }
            }
        }
    }

    // Heatmap range crush if tables provided
    for lyr in layers {
        let gname = lyr.get("geom").and_then(|v| v.as_str()).unwrap_or("");
        if !matches!(gname, "HeatmapBody" | "GeomTile" | "GeomRaster") {
            continue;
        }
        let rtid = lyr
            .get("raw_table")
            .or_else(|| lyr.get("built_table"))
            .and_then(|v| v.as_str())
            .unwrap_or("");
        if let Some(tbl) = req.tables.get(rtid) {
            let cols: Vec<&str> = tbl
                .get("cols")
                .and_then(|v| v.as_array())
                .map(|a| a.iter().filter_map(|x| x.as_str()).collect())
                .unwrap_or_default();
            let rows = tbl.get("rows").and_then(|v| v.as_array()).map(|v| v.as_slice()).unwrap_or(&[]);
            let fill_col = lyr.get("aes").and_then(|a| a.get("fill")).and_then(|v| v.as_str()).unwrap_or("");
            let mut vals: Vec<f64> = Vec::new();
            let mut n_matrix_cols = 0usize;
            if !fill_col.is_empty() && cols.contains(&fill_col) {
                for r in rows {
                    if let Some(v) = val_to_f64(r.get(fill_col)) {
                        vals.push(v);
                    }
                }
            } else {
                let num_cols: Vec<&str> = cols
                    .iter()
                    .copied()
                    .filter(|&c| c != "_row_id" && rows.iter().take(20).any(|r| val_to_f64(r.get(c)).is_some()))
                    .collect();
                n_matrix_cols = num_cols.len();
                for r in rows {
                    for &c in &num_cols {
                        if let Some(v) = val_to_f64(r.get(c)) {
                            vals.push(v);
                        }
                    }
                }
            }
            if vals.len() >= 20 {
                vals.sort_by(|a, b| a.total_cmp(b));
                let q025 = quantile_r7_sorted(&vals, 0.025);
                let q975 = quantile_r7_sorted(&vals, 0.975);
                let vmin = vals[0];
                let vmax = *vals.last().unwrap();
                let mut scale_span = vmax - vmin;
                if let Some(sref) = lyr.get("scale_refs").and_then(|s| s.get("fill")).and_then(|v| v.as_str()) {
                    for sc in scales {
                        if sc.get("scale_id").and_then(|v| v.as_str()) == Some(sref) {
                            if let Some(sd_arr) = sc.get("domain").and_then(|v| v.as_array()) {
                                let sd: Vec<f64> = sd_arr.iter().filter_map(|x| val_to_f64(Some(x))).collect();
                                if sd.len() >= 2 {
                                    let lo = sd.iter().copied().fold(f64::INFINITY, f64::min);
                                    let hi = sd.iter().copied().fold(f64::NEG_INFINITY, f64::max);
                                    scale_span = scale_span.max(hi - lo);
                                }
                            }
                        }
                    }
                }
                let core_ratio = (q975 - q025) / scale_span.max(1e-12);
                metrics.insert("heatmap_core_range_ratio".to_string(), json!(round_dp(core_ratio, 4)));
                if core_ratio < 0.22 {
                    findings.push(json!({
                        "code": "PERCEPTUAL_HEATMAP_RANGE_CRUSH",
                        "severity": "WARN",
                        "gate": "GateE_Perceptual",
                        "pov_reference": "Heat maps (Mar 2012); Mapping quantitative data to color (Aug 2012)",
                        "detail": {
                            "layer_id": lyr.get("layer_id"),
                            "table_id": rtid,
                            "n_cells": vals.len(),
                            "core_95pct_span": [round_dp(q025, 4), round_dp(q975, 4)],
                            "full_data_span": [round_dp(vmin, 4), round_dp(vmax, 4)],
                            "core_ratio_of_scale": round_dp(core_ratio, 4),
                        },
                        "remediation": format!("95% of heatmap values sit within {:.1}% of the color scale span due to extreme outliers.", core_ratio * 100.0),
                    }));
                }
            }
            if gname == "HeatmapBody" && trees.is_empty() && (rows.len() >= 10 || n_matrix_cols >= 10) {
                findings.push(json!({
                    "code": "PERCEPTUAL_HEATMAP_UNCLUSTERED",
                    "severity": "ADVISORY",
                    "gate": "GateE_Perceptual",
                    "pov_reference": "Heat maps (Mar 2012)",
                    "detail": {"layer_id": lyr.get("layer_id"), "n_rows": rows.len(), "n_cols": n_matrix_cols},
                    "remediation": "Large heatmap matrix has no recorded hierarchical clustering trees.",
                }));
            }
        }
    }

    // --- 3. Sweep-line scatter overplotting & chrome clutter ---
    let point_layer_ids: HashSet<i64> = layers
        .iter()
        .filter(|l| matches!(l.get("geom").and_then(|v| v.as_str()), Some("GeomPoint" | "GeomJitter")))
        .filter_map(|l| l.get("layer_id").and_then(|v| v.as_i64()))
        .collect();
    let point_leaf_ids: HashSet<&str> = am
        .get("lineage")
        .and_then(|v| v.as_array())
        .map(|arr| {
            arr.iter()
                .filter(|lin| lin.get("layer_id").and_then(|v| v.as_i64()).map(|id| point_layer_ids.contains(&id)).unwrap_or(false))
                .filter_map(|lin| lin.get("leaf_id").and_then(|v| v.as_str()))
                .collect()
        })
        .unwrap_or_default();

    if !point_leaf_ids.is_empty() && !req.elements.is_empty() {
        let mut marks: Vec<(f64, f64, f64, f64, bool)> = Vec::new();
        for em in &req.elements {
            let lid = em.get("leaf_id").and_then(|v| v.as_str()).unwrap_or("");
            if !point_leaf_ids.contains(lid) {
                continue;
            }
            let tag = em.get("tag").or_else(|| em.get("primitive")).and_then(|v| v.as_str()).unwrap_or("").to_ascii_lowercase();
            if !tag.is_empty() && !matches!(tag.as_str(), "circle" | "path" | "rect" | "polygon") {
                continue;
            }
            let bb_opt: Option<[f64; 4]> = em
                .get("bbox_pt")
                .or_else(|| em.get("bbox"))
                .and_then(|v| v.as_array())
                .filter(|a| a.len() == 4)
                .and_then(|a| {
                    Some([
                        val_to_f64(Some(&a[0]))?,
                        val_to_f64(Some(&a[1]))?,
                        val_to_f64(Some(&a[2]))?,
                        val_to_f64(Some(&a[3]))?,
                    ])
                })
                .or_else(|| {
                    Some([
                        val_to_f64(em.get("bbox_x0"))?,
                        val_to_f64(em.get("bbox_y0"))?,
                        val_to_f64(em.get("bbox_x1"))?,
                        val_to_f64(em.get("bbox_y1"))?,
                    ])
                });
            let Some([x0, y0, x1, y1]) = bb_opt else { continue };
            if x1 <= x0 || y1 <= y0 {
                continue;
            }
            let eid = em.get("element_id").and_then(|v| v.as_str()).unwrap_or("");
            let st = em.get("style");
            let (fill_v, fill_op, op_v) = if let Some((ref el_styles, _)) = derived_info {
                if let Some(dst) = el_styles.get(eid) {
                    (
                        normalize_hex(dst.fill.as_deref()),
                        parse_float_opt(dst.fill_opacity.as_deref()),
                        parse_float_opt(dst.opacity.as_deref()),
                    )
                } else {
                    (
                        normalize_hex(em.get("fill").or_else(|| st.and_then(|s| s.get("fill"))).and_then(|v| v.as_str())),
                        val_to_f64(em.get("fill_opacity").or_else(|| st.and_then(|s| s.get("fill-opacity")))),
                        val_to_f64(em.get("opacity").or_else(|| st.and_then(|s| s.get("opacity")))),
                    )
                }
            } else {
                (
                    normalize_hex(em.get("fill").or_else(|| st.and_then(|s| s.get("fill"))).and_then(|v| v.as_str())),
                    val_to_f64(em.get("fill_opacity").or_else(|| st.and_then(|s| s.get("fill-opacity")))),
                    val_to_f64(em.get("opacity").or_else(|| st.and_then(|s| s.get("opacity")))),
                )
            };
            let eff_op = fill_op.unwrap_or(1.0) * op_v.unwrap_or(1.0);
            let is_opaque = fill_v.is_some() && eff_op >= 0.80;
            marks.push((x0, y0, x1, y1, is_opaque));
        }
        if marks.len() >= 15 {
            let sw = sweep_overplotting(&marks, true);
            metrics.insert("scatter_overlap_fraction".to_string(), json!(round_dp(sw.overlap_fraction, 4)));
            metrics.insert("scatter_opaque_fraction".to_string(), json!(round_dp(sw.opaque_fraction, 4)));
            if sw.overlap_fraction >= 0.50 && sw.opaque_fraction >= 0.80 {
                findings.push(json!({
                    "code": "PERCEPTUAL_OPAQUE_OVERPLOTTING",
                    "severity": "ADVISORY",
                    "gate": "GateE_Perceptual",
                    "pov_reference": "Plotting symbols (Jun 2013)",
                    "detail": {
                        "n_marks_checked": sw.n_marks_checked,
                        "overlap_fraction": round_dp(sw.overlap_fraction, 3),
                        "opaque_fraction": round_dp(sw.opaque_fraction, 3),
                    },
                    "remediation": format!("{:.0}% of scatter marks overlap neighbors while {:.0}% use opaque solid fills.", sw.overlap_fraction * 100.0, sw.opaque_fraction * 100.0),
                }));
                rec_ops.push(json!({
                    "op": "encode_dual_channel",
                    "channels": ["hollow_marks"],
                    "reason": "Mitigate severe opaque scatter overplotting with open rings",
                }));
            }
        }
    }

    // Chrome clutter check
    let mut has_gray_panel_bg = false;
    let mut n_grid_lines = 0usize;
    let active_svg = req.derived_svg.as_deref().unwrap_or(&req.svg);
    if let Ok(doc) = Document::parse(active_svg) {
        let leaf_roles: HashMap<&str, &str> = req
            .leaves
            .iter()
            .filter_map(|lf| {
                Some((
                    lf.get("leaf_id")?.as_str()?,
                    lf.get("semantic_role").and_then(|v| v.as_str()).unwrap_or(""),
                ))
            })
            .collect();
        for node in doc.descendants() {
            if !node.is_element() {
                continue;
            }
            let lid = node.attribute("data-gloss-leaf").or_else(|| {
                if node.tag_name().name() == "g" { node.attribute("id") } else { None }
            });
            let Some(lid) = lid else { continue };
            let Some(&role) = leaf_roles.get(lid) else { continue };
            if matches!(role, "panel_bg" | "panel_background" | "panel_frame") {
                for ch in node.descendants() {
                    if ch.is_element() && ch.tag_name().name() == "rect" {
                        if let Some(fl) = normalize_hex(get_style_prop(&ch, "fill").as_deref()) {
                            let f_op = parse_float_opt(get_style_prop(&ch, "fill-opacity").as_deref());
                            if f_op.map(|v| v > 0.05).unwrap_or(true) {
                                if let Some(rgb) = hex_to_srgb01(Some(&fl)) {
                                    let [l, a_v, b_v] = srgb_to_lab(rgb);
                                    if (72.0..=95.5).contains(&l) && a_v.hypot(b_v) <= 5.0 {
                                        has_gray_panel_bg = true;
                                    }
                                }
                            }
                        }
                    }
                }
            } else if role == "panel_grid" {
                let g_op = parse_float_opt(node.attribute("opacity").or(get_style_prop(&node, "opacity").as_deref()));
                if g_op.map(|v| v <= 0.05).unwrap_or(false) {
                    continue;
                }
                for ch in node.descendants() {
                    if ch.is_element() && matches!(ch.tag_name().name(), "line" | "polyline" | "path") {
                        let op_s = parse_float_opt(get_style_prop(&ch, "stroke-opacity").as_deref());
                        let op_g = parse_float_opt(get_style_prop(&ch, "opacity").as_deref());
                        if op_s.map(|v| v > 0.05).unwrap_or(true) && op_g.map(|v| v > 0.05).unwrap_or(true) {
                            n_grid_lines += 1;
                        }
                    }
                }
            }
        }
    }
    metrics.insert("has_gray_panel_bg".to_string(), json!(has_gray_panel_bg));
    metrics.insert("visible_grid_primitives".to_string(), json!(n_grid_lines));

    let has_direct_labels = derived_info.as_ref().map(|(_, h)| *h).unwrap_or(false);
    metrics.insert("has_direct_labels".to_string(), json!(has_direct_labels));

    let vb = am
        .get("scene")
        .and_then(|s| s.get("coord"))
        .and_then(|c| c.get("viewBox"))
        .and_then(|v| v.as_array());
    let vb_w = vb.and_then(|a| a.get(2)).and_then(|v| v.as_f64()).unwrap_or(500.0).max(1.0);
    let vb_h = vb.and_then(|a| a.get(3)).and_then(|v| v.as_f64()).unwrap_or(350.0);
    let mut distant_legend_info: Option<Value> = None;
    if !panels.is_empty() && panels.len() <= 2 && !has_direct_labels {
        let p0 = panels[0].get("bbox_pt").and_then(|v| v.as_array());
        let pcx = if let Some(a) = p0.filter(|x| x.len() == 4) {
            0.5 * (a[0].as_f64().unwrap_or(0.0) + a[2].as_f64().unwrap_or(vb_w))
        } else {
            0.5 * vb_w
        };
        let _ = vb_h;
        if let Some(entries) = ir.and_then(|x| x.get("guides")).and_then(|g| g.get("entries")).and_then(|v| v.as_array()) {
            for gent in entries {
                if gent.get("kind").and_then(|v| v.as_str()) != Some("legend") {
                    continue;
                }
                let n_items = gent.get("items").and_then(|v| v.as_array()).map(|a| a.len()).unwrap_or(0);
                if let Some(gbb) = gent.get("bbox_pt").and_then(|v| v.as_array()).filter(|a| a.len() == 4) {
                    if (2..=5).contains(&n_items) {
                        let gcx = 0.5 * (gbb[0].as_f64().unwrap_or(0.0) + gbb[2].as_f64().unwrap_or(0.0));
                        let norm_dist = (gcx - pcx).abs() / vb_w;
                        if norm_dist > 0.42 {
                            distant_legend_info = Some(json!({
                                "guide_id": gent.get("guide_id"),
                                "scale_id": gent.get("scale_id"),
                                "n_items": n_items,
                                "normalized_eye_travel": round_dp(norm_dist, 3),
                            }));
                            break;
                        }
                    }
                }
            }
        }
    }

    if has_gray_panel_bg || distant_legend_info.is_some() {
        findings.push(json!({
            "code": "PERCEPTUAL_CHROME_AND_LEGEND_FRICTION",
            "severity": "ADVISORY",
            "gate": "GateE_Perceptual",
            "pov_reference": "Axes, ticks and grids (Mar 2013); Simplify to clarify (Aug 2011); Labels and callouts (Apr 2013)",
            "detail": {
                "has_gray_panel_bg": has_gray_panel_bg,
                "visible_grid_primitives": n_grid_lines,
                "distant_legend": distant_legend_info,
            },
            "remediation": "Reduce non-data ink (white panel background, L-axes, subtle/hidden minor grids) and consider direct group labeling.",
        }));
        if has_gray_panel_bg {
            rec_ops.push(json!({
                "op": "style_chrome",
                "panel_bg_fill": "#FFFFFF",
                "frame_mode": "l_axes",
                "minor_grid": "hide",
                "axis_color": "#334155",
                "grid_opacity": 0.2,
                "reason": "Remove gray panel ink and elevate data-to-chrome visual hierarchy",
            }));
        }
        if let Some(ref dli) = distant_legend_info {
            rec_ops.push(json!({
                "op": "direct_label_groups",
                "scale_id": dli.get("scale_id"),
                "align_rail": true,
                "reason": "Reduce plot-to-legend eye travel with color-synced direct labels",
            }));
        }
    }

    let n_warn = findings.iter().filter(|f| f.get("severity").and_then(|v| v.as_str()) == Some("WARN")).count();
    let n_adv = findings.iter().filter(|f| f.get("severity").and_then(|v| v.as_str()) == Some("ADVISORY")).count();
    let status = if n_warn > 0 {
        "WARN"
    } else if n_adv > 0 {
        "ADVISORY"
    } else {
        "PASS"
    };
    let mut dedup_ops: Vec<Value> = Vec::new();
    let mut seen_sigs: BTreeSet<(String, String)> = BTreeSet::new();
    for op in rec_ops {
        let sig = (
            op.get("op").and_then(|v| v.as_str()).unwrap_or("").to_string(),
            op.get("scale_id")
                .or_else(|| op.get("aesthetic"))
                .and_then(|v| v.as_str())
                .unwrap_or("")
                .to_string(),
        );
        if seen_sigs.insert(sig) {
            dedup_ops.push(op);
        }
    }
    let score = (100i64 - (n_warn as i64) * 20 - (n_adv as i64) * 8).max(0);
    let _ = BTreeMap::<String, usize>::new();

    Ok(json!({
        "ok": true,
        "perceptual_status": status,
        "score": score,
        "counts": {"warn": n_warn, "advisory": n_adv, "total": findings.len()},
        "metrics": Value::Object(metrics),
        "findings": findings,
        "recommended_view_ops": dedup_ops,
        "engine_backend": if cfg!(target_arch = "wasm32") { "wasm" } else { "rust" },
    }))
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn test_ciede2000_cvd() {
        let de = color_delta_e("#E64B35", "#00A087", None).unwrap();
        assert!(de > 40.0);
        let de_deut = color_delta_e("#FF0000", "#00AA00", Some("deuteranopia")).unwrap();
        assert!(de_deut < 20.0);
    }
}
