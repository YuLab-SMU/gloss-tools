"""Contract-Driven Mathematical Fidelity Gate & Receipt Verifier (Module 02)."""

from __future__ import annotations

from collections import Counter
from datetime import datetime, timezone
import json
import math
from pathlib import Path
import re
from typing import Any
import xml.etree.ElementTree as ET

from . import _core_bridge
from .audit import verify_manifest_integrity
from .bundle import GlossBundle, load_bundle, sha256_bytes
from .scene_graph import (
    Affine2D,
    IDENTITY_AFFINE,
    PRIM_TAGS,
    SKIP_CONTAINERS,
    apply_affine_box,
    apply_affine_point,
    compose_affine,
    get_style_prop,
    leader_label_end,
    leader_points,
    local_tag,
    normalize_hex,
    parse_svg_num,
    parse_transform_matrix,
    primitive_local_bbox,
)


def _index_svg_world(svg_bytes: bytes) -> dict[str, list[dict[str, Any]]]:
    rs_idx = _core_bridge.index_svg_world_fast(svg_bytes)
    if rs_idx is not None:
        out: dict[str, list[dict[str, Any]]] = {}
        for lid, plist in rs_idx.items():
            conv: list[dict[str, Any]] = []
            for p in plist:
                bb = p.get("bbox")
                anc = p.get("anchor")
                conv.append(
                    {
                        "el_id": p.get("el_id"),
                        "tag": p.get("tag"),
                        "bbox": tuple(bb) if isinstance(bb, list) and len(bb) == 4 else None,
                        "anchor": tuple(anc) if isinstance(anc, list) and len(anc) == 2 else None,
                        "text": p.get("text", ""),
                        "fill": p.get("fill"),
                        "stroke": p.get("stroke"),
                        "href": p.get("href"),
                    }
                )
            out[lid] = conv
        return out

    root = ET.fromstring(svg_bytes.decode("utf-8"))
    leaves: dict[str, list[dict[str, Any]]] = {}

    def walk(node: ET.Element, cur_leaf: str | None, in_skip: bool, ctm: Affine2D) -> None:
        tg = local_tag(node)
        if tg in SKIP_CONTAINERS or node.attrib.get("data-gloss-overlay") == "true" or node.attrib.get("data-gloss-callout") == "true":
            in_skip = True

        next_ctm = compose_affine(ctm, parse_transform_matrix(node.attrib.get("transform")))

        lid = node.attrib.get("data-gloss-leaf")
        if lid is None and tg == "g":
            gid = node.attrib.get("id", "")
            if re.match(r"^L\d+$", gid):
                lid = gid
        if lid is not None and not in_skip:
            cur_leaf = lid
            leaves.setdefault(lid, [])

        if not in_skip and cur_leaf is not None and tg in PRIM_TAGS:
            # Skip dynamically added leader lines inside movable data_label leaves
            if node.attrib.get("data-gloss-leader") == "true":
                return
            raw_box = primitive_local_bbox(node, tg)
            world_box = apply_affine_box(raw_box, next_ctm)
            href_val = (
                node.attrib.get("{http://www.w3.org/1999/xlink}href")
                or node.attrib.get("href")
                or None
            )
            anchor_pt = None
            if tg == "text":
                tx = parse_svg_num(node.attrib.get("x"), 0.0)
                ty = parse_svg_num(node.attrib.get("y"), 0.0)
                a, b_m, c, d_m, e, f = next_ctm
                anchor_pt = (a * tx + c * ty + e, b_m * tx + d_m * ty + f)
            leaves[cur_leaf].append(
                {
                    "el_id": node.attrib.get("data-gloss-el"),
                    "tag": tg,
                    "bbox": world_box,
                    "anchor": anchor_pt,
                    "text": "".join(node.itertext()),
                    "fill": normalize_hex(get_style_prop(node, "fill")),
                    "stroke": normalize_hex(get_style_prop(node, "stroke")),
                    "href": href_val,
                }
            )

        for ch in node:
            walk(ch, cur_leaf, in_skip, next_ctm)

    walk(root, None, False, IDENTITY_AFFINE)
    return leaves


def _fit_panel_frame_affine(
    panel_id: str,
    lineage: list[dict[str, Any]],
    leaves_meta: dict[str, dict[str, Any]],
    orig_leaves: dict[str, list[dict[str, Any]]],
    der_leaves: dict[str, list[dict[str, Any]]],
) -> tuple[float, float, float, float]:
    """Fit `(sx, ox, sy, oy)` from panel_frame / attached axis_line anchors (never from data_marks!)."""
    frame_pairs_x: list[tuple[float, float]] = []
    frame_pairs_y: list[tuple[float, float]] = []

    for lin in lineage:
        lid = lin.get("leaf_id")
        if not lid or lid not in orig_leaves or lid not in der_leaves:
            continue
        role = str(lin.get("semantic_role") or leaves_meta.get(lid, {}).get("semantic_role") or "")
        pid = lin.get("panel_id")
        att = lin.get("attached_to") or leaves_meta.get(lid, {}).get("attached_to") or {}
        att_pids = att.get("panel_ids") or []
        belongs = (pid == panel_id) or (panel_id in att_pids)
        if not belongs or role not in ("panel_frame", "axis_line", "panel_grid"):
            continue

        o_list = orig_leaves[lid]
        d_list = der_leaves[lid]
        if len(o_list) != len(d_list):
            continue
        for op, dp in zip(o_list, d_list):
            if op.get("tag") not in ("rect", "line", "polyline", "path", "polygon"):
                continue
            ob, db = op["bbox"], dp["bbox"]
            if ob and db:
                frame_pairs_x.extend([(ob[0], db[0]), (ob[2], db[2])])
                frame_pairs_y.extend([(ob[1], db[1]), (ob[3], db[3])])

    def solve_1d(pairs: list[tuple[float, float]]) -> tuple[float, float]:
        if len(pairs) < 2:
            return (1.0, 0.0)
        u_min = min(pairs, key=lambda p: p[0])
        u_max = max(pairs, key=lambda p: p[0])
        span = u_max[0] - u_min[0]
        if span < 1.0:
            return (1.0, 0.0)
        s = (u_max[1] - u_min[1]) / span
        if not math.isfinite(s) or s <= 0:
            return (1.0, 0.0)
        o = u_min[1] - s * u_min[0]
        return (s, o)

    sx, ox = solve_1d(frame_pairs_x)
    sy, oy = solve_1d(frame_pairs_y)
    return (sx, ox, sy, oy)


def _norm_ws(s: str) -> str:
    return " ".join(s.split())


def _check_leader_anchors(
    scene: dict[str, Any], original: bytes, derived: bytes, tol: float, gates: set[str],
) -> list[dict[str, Any]]:
    """Movable line geometry is exempt from mark checks, but its target must stay put."""
    links = {str(link["leader_element_id"]): link for link in scene.get("label_links") or []
             if link.get("leader_element_id") and (link.get("target_anchor_pt") or link.get("anchor_pt"))}
    if not links:
        return []

    def endpoints(data: bytes) -> dict[str, list[tuple[float, float]]]:
        out = {}

        def visit(node: ET.Element, matrix: Affine2D) -> None:
            if local_tag(node) in SKIP_CONTAINERS or node.get("data-gloss-overlay") == "true":
                return
            if node.get("transform"):
                matrix = compose_affine(matrix, parse_transform_matrix(node.get("transform")))
            eid = node.get("data-gloss-el")
            if eid in links:
                points = leader_points(node)
                if points:
                    out[eid] = [apply_affine_point(*point, matrix) for point in (points[0], points[-1])]
            for child in node:
                visit(child, matrix)

        visit(ET.fromstring(data), IDENTITY_AFFINE)
        return out

    source, candidate = endpoints(original), endpoints(derived)
    issues = []
    for eid, pair in source.items():
        if eid not in candidate:
            if "leader_visibility" not in gates:
                issues.append({"kind": "missing_leader", "element_id": eid})
            continue
        link = links[eid]
        target = link.get("target_anchor_pt") or link.get("anchor_pt")
        fixed = 0 if leader_label_end(pair, (float(target[0]), float(target[1]))) == -1 else -1
        delta = math.dist(pair[fixed], candidate[eid][fixed])
        if not math.isfinite(delta) or delta > tol:
            issues.append({"kind": "leader_anchor_drift", "element_id": eid, "label_element_id": link.get("label_element_id"),
                           "max_delta_pt": round(delta, 4) if math.isfinite(delta) else None, "tol_pt": tol})
    return issues


def verify_view(
    bundle_or_path: GlossBundle | str | Path,
    derived_svg_path: str | Path,
    receipt_path: str | Path | None = None,
    write_receipt_path: str | Path | None = None,
    view_id: str | None = None,
    operations: list[dict[str, Any]] | None = None,
    authorized_gates: list[str] | None = None,
    tol_pt: float = 0.05,
    allow_label_move: bool = True,
) -> dict[str, Any]:
    """Verify mathematical data geometry conservation, text truth, and palette synchronization."""
    b = bundle_or_path if isinstance(bundle_or_path, GlossBundle) else load_bundle(bundle_or_path)
    d_path = Path(derived_svg_path).resolve()
    auth_gates = set(authorized_gates or [])
    violations: list[dict[str, Any]] = []

    if not d_path.is_file():
        return {
            "ok": False,
            "gate_status": "FAIL",
            "error_code": "MISSING_DERIVED_SVG",
            "violations": [{"kind": "missing_file", "path": str(d_path)}],
            "retry_guidance": "Ensure derived SVG file path exists before running verification.",
        }

    # 1. Source crystal immutability check
    src_integrity = verify_manifest_integrity(b)
    if not src_integrity["valid"]:
        violations.append(
            {
                "kind": "source_bundle_tampered",
                "mismatches": src_integrity["mismatches"],
            }
        )

    am = b.asset_map
    scene_svg_bytes = b.read_bytes("scene/scene.svg")
    actual_scene_sha = sha256_bytes(scene_svg_bytes)
    expected_scene_sha = ((am.get("scene") or {}).get("scene_svg") or {}).get("sha256")
    if expected_scene_sha and actual_scene_sha != expected_scene_sha:
        violations.append(
            {
                "kind": "source_scene_mutated",
                "expected_sha256": expected_scene_sha,
                "actual_sha256": actual_scene_sha,
            }
        )

    derived_bytes = d_path.read_bytes()
    violations.extend(_check_leader_anchors(am.get("scene") or {}, scene_svg_bytes, derived_bytes, tol_pt, auth_gates))
    derived_sha = sha256_bytes(derived_bytes)
    parent_manifest_sha = b.manifest_sha256()

    if _core_bridge.is_rust_active():
        rs_res = _core_bridge.verify_view_in_memory_fast(
            asset_map=am,
            leaves=b.leaves,
            elements=b.elements,
            orig_svg_utf8=scene_svg_bytes.decode("utf-8"),
            derived_svg_utf8=derived_bytes.decode("utf-8"),
            authorized_gates=sorted(auth_gates),
            tol_pt=tol_pt,
            allow_label_move=allow_label_move,
        )
        if rs_res is not None:
            rs_viols = list(violations) + [
                v for v in (rs_res.get("violations") or []) if v.get("kind") != "source_scene_mutated"
            ]
            if receipt_path is not None:
                rp = Path(receipt_path)
                if not rp.is_file():
                    rs_viols.append({"kind": "missing_receipt", "path": str(rp)})
                else:
                    rdoc = json.loads(rp.read_text(encoding="utf-8"))
                    if rdoc.get("parent_manifest_sha256") and rdoc.get("parent_manifest_sha256") != parent_manifest_sha:
                        rs_viols.append({"kind": "receipt_lineage_mismatch", "field": "parent_manifest_sha256"})
                    if (rdoc.get("derived_svg") or {}).get("sha256") != derived_sha:
                        rs_viols.append({"kind": "receipt_digest_mismatch", "field": "derived_svg.sha256"})
            ok = len(rs_viols) == 0
            receipt_payload = {
                "format": "gloss-view-receipt",
                "view_id": view_id or d_path.stem,
                "gate_status": "PASS" if ok else "FAIL",
                "schema_version": b.schema_version,
                "capture_id": b.capture_id,
                "parent_manifest_sha256": parent_manifest_sha,
                "parent_scene_sha256": actual_scene_sha,
                "derived_svg": {
                    "path": d_path.name,
                    "bytes": len(derived_bytes),
                    "sha256": derived_sha,
                },
                "checked_data_leaves": int(rs_res.get("checked_data_leaves") or 0),
                "checked_primitives": int(rs_res.get("checked_primitives") or 0),
                "checked_texts": int(rs_res.get("checked_texts") or 0),
                "max_affine_residual_pt": float(rs_res.get("max_affine_residual_pt") or 0.0),
                "tol_pt": tol_pt,
                "authorized_gates": sorted(auth_gates),
                "operations": operations or [],
                "violations": rs_viols,
                "verified_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
                "engine_backend": "rust",
            }
            if write_receipt_path is not None:
                wp = Path(write_receipt_path)
                wp.parent.mkdir(parents=True, exist_ok=True)
                wp.write_text(json.dumps(receipt_payload, indent=2) + "\n", encoding="utf-8")
            out_rs: dict[str, Any] = {"ok": ok, **receipt_payload}
            if not ok:
                out_rs["error_code"] = "FIDELITY_CONTRACT_VIOLATION"
                out_rs["retry_guidance"] = (
                    "Revert any direct coordinate transforms on locked data_mark leaves, keep axis tick strings intact, "
                    "and use remap_palette (with scale_id/semantic_key) so legend swatches update atomically with data marks."
                )
            return out_rs

    leaves_meta = {str(lf["leaf_id"]): lf for lf in b.leaves if lf.get("leaf_id")}
    elements_by_id = {str(em["element_id"]): em for em in b.elements if em.get("element_id")}
    elements_by_leaf: dict[str, list[dict[str, Any]]] = {}
    for em in b.elements:
        lid_em = em.get("leaf_id")
        if lid_em:
            elements_by_leaf.setdefault(str(lid_em), []).append(em)

    layers_by_id = {
        int(l["layer_id"]): l for l in ((am.get("ir") or {}).get("layers") or []) if l.get("layer_id") is not None
    }
    panels_by_id = {
        str(p["panel_id"]): p for p in ((am.get("ir") or {}).get("panels") or []) if p.get("panel_id")
    }
    role_contracts = (am.get("scene") or {}).get("role_contracts") or {}
    lineage = am.get("lineage") or []

    token_expected_hex: dict[str, str] = {}
    for sc in (am.get("ir") or {}).get("scales") or []:
        sid = sc.get("scale_id")
        if not sid:
            continue
        for m in sc.get("map") or []:
            dom = str(m.get("domain", ""))
            vh = normalize_hex(str(m.get("value", "")))
            if dom and vh:
                token_expected_hex[f"{sid}::{dom}"] = vh

    orig_leaves = _index_svg_world(scene_svg_bytes)
    der_leaves = _index_svg_world(derived_bytes)

    # Pre-fit panel-frame affine transforms (Identity unless an entire panel + frame + axes shifted/scaled together)
    panel_affines: dict[str, tuple[float, float, float, float]] = {}
    for pid, pan in panels_by_id.items():
        sx, ox, sy, oy = _fit_panel_frame_affine(pid, lineage, leaves_meta, orig_leaves, der_leaves)
        panel_affines[pid] = (sx, ox, sy, oy)
        if pan.get("resize_mode") == "proportional_only" and pan.get("aspect_lock") is not None:
            if abs(sx - sy) > 1e-3:
                violations.append(
                    {
                        "kind": "aspect_lock_violated",
                        "panel_id": pid,
                        "aspect_lock": pan.get("aspect_lock"),
                        "scale_x": round(sx, 5),
                        "scale_y": round(sy, 5),
                    }
                )

    checked_data_leaves = 0
    checked_primitives = 0
    checked_texts = 0
    max_affine_residual_pt = 0.0

    token_remaps: dict[str, set[str]] = {}
    raw_color_remaps: dict[str, set[str]] = {}
    cont_changed_sids: set[str] = set()
    unmapped_recolored: list[dict[str, Any]] = []
    tokenized_present = any(
        bool(em.get("color_token") or em.get("fill_token")) for em in elements_by_id.values()
    )

    for lin in lineage:
        lid = str(lin.get("leaf_id") or "")
        layer_id = lin.get("layer_id")
        slot = str(lin.get("layout_slot") or leaves_meta.get(lid, {}).get("layout_slot") or "")
        pid = str(lin.get("panel_id") or "")

        if layer_id is not None:
            geom = str(layers_by_id.get(int(layer_id), {}).get("geom", ""))
            sem_role = str(lin.get("semantic_role") or leaves_meta.get(lid, {}).get("semantic_role") or "")
            edit_pol = str(lin.get("edit_policy") or leaves_meta.get(lid, {}).get("edit_policy") or "")
            rc = role_contracts.get(sem_role, {})
            editable_props = set(rc.get("editable") or [])
            allow_point_resize = "point_size" in editable_props
            allow_font_resize = "font_size" in editable_props
            is_label_layer = sem_role in ("data_label", "leader_line") or edit_pol == "movable"

            if lid not in der_leaves:
                if "subset_visibility" not in auth_gates:
                    violations.append({"kind": "missing_data_leaf", "leaf_id": lid, "geom": geom})
                continue

            o_prims = orig_leaves.get(lid, [])
            d_prims = der_leaves.get(lid, [])
            meta_prims = elements_by_leaf.get(lid, [])

            if is_label_layer:
                if sem_role == "leader_line":
                    continue
                if allow_label_move and "label_text_override" not in auth_gates:
                    o_txts = Counter(_norm_ws(p["text"]) for p in o_prims if p["tag"] == "text" and p["text"].strip())
                    d_txts = Counter(_norm_ws(p["text"]) for p in d_prims if p["tag"] == "text" and p["text"].strip())
                    checked_texts += sum(o_txts.values())
                    # Also accept multi-line merged/wrapped text blocks whose concatenated tokens match
                    o_joined = _norm_ws(" ".join(p["text"] for p in o_prims if p["tag"] == "text"))
                    d_joined = _norm_ws(" ".join(p["text"] for p in d_prims if p["tag"] == "text"))
                    if o_txts != d_txts and o_joined != d_joined:
                        violations.append(
                            {
                                "kind": "text_mismatch",
                                "leaf_id": lid,
                                "role": "data_label",
                                "expected": dict(o_txts),
                                "observed": dict(d_txts),
                            }
                        )
                continue

            checked_data_leaves += 1
            if len(o_prims) != len(d_prims) and "subset_visibility" not in auth_gates:
                violations.append(
                    {
                        "kind": "primitive_count_mismatch",
                        "leaf_id": lid,
                        "expected": len(o_prims),
                        "observed": len(d_prims),
                    }
                )
                continue

            sx, ox, sy, oy = panel_affines.get(pid, (1.0, 0.0, 1.0, 0.0))
            panel_mat: Affine2D = (sx, 0.0, 0.0, sy, ox, oy)

            # Match by data-gloss-el when present on both sides, else ordinal
            d_by_eid = {p["el_id"]: p for p in d_prims if p.get("el_id")}
            for idx, op in enumerate(o_prims):
                eid = op.get("el_id")
                dp = d_by_eid.get(eid) if (eid and eid in d_by_eid) else (d_prims[idx] if idx < len(d_prims) else None)
                if dp is None:
                    violations.append({"kind": "missing_data_primitive", "leaf_id": lid, "element_id": eid})
                    continue

                checked_primitives += 1
                if op["tag"] != dp["tag"]:
                    violations.append(
                        {
                            "kind": "primitive_tag_mismatch",
                            "leaf_id": lid,
                            "element_id": eid,
                            "expected": op["tag"],
                            "observed": dp["tag"],
                        }
                    )
                    continue

                if op["tag"] == "text" and _norm_ws(op["text"]) != _norm_ws(dp["text"]):
                    violations.append(
                        {
                            "kind": "text_mismatch",
                            "leaf_id": lid,
                            "element_id": eid,
                            "expected": op["text"],
                            "observed": dp["text"],
                        }
                    )

                ob, db = op["bbox"], dp["bbox"]
                if ob is not None and db is not None:
                    exp_box = apply_affine_box(ob, panel_mat)
                    assert exp_box is not None
                    ecx, ecy = 0.5 * (exp_box[0] + exp_box[2]), 0.5 * (exp_box[1] + exp_box[3])
                    dcx, dcy = 0.5 * (db[0] + db[2]), 0.5 * (db[1] + db[3])
                    ew, eh = exp_box[2] - exp_box[0], exp_box[3] - exp_box[1]
                    dw, dh = db[2] - db[0], db[3] - db[1]

                    if op["tag"] == "circle" and allow_point_resize:
                        delta = max(abs(ecx - dcx), abs(ecy - dcy))
                    elif op["tag"] == "text" and allow_font_resize and op.get("anchor") and dp.get("anchor"):
                        oax, oay = op["anchor"]
                        eax = sx * oax + ox
                        eay = sy * oay + oy
                        dax, day = dp["anchor"]
                        delta = max(abs(eax - dax), abs(eay - day))
                    else:
                        delta = max(abs(ecx - dcx), abs(ecy - dcy), abs(ew - dw), abs(eh - dh))

                    max_affine_residual_pt = max(max_affine_residual_pt, delta)
                    if delta > tol_pt:
                        violations.append(
                            {
                                "kind": "geometry_drift",
                                "leaf_id": lid,
                                "element_id": eid,
                                "ordinal": idx + 1,
                                "tag": op["tag"],
                                "max_delta_pt": round(delta, 4),
                                "tol_pt": tol_pt,
                                "expected_bbox": [round(v, 3) for v in exp_box],
                                "observed_bbox": [round(v, 3) for v in db],
                            }
                        )

                emeta = elements_by_id.get(str(eid), {}) if eid else (meta_prims[idx] if idx < len(meta_prims) else {})
                ctok = emeta.get("color_token")
                ftok = emeta.get("fill_token")
                if ctok or ftok:
                    tokenized_present = True
                if op.get("tag") == "image" and ftok and str(ftok).endswith("::continuous") and op.get("href") != dp.get("href"):
                    cont_changed_sids.add(str(ftok).split("::", 1)[0])
                for prop in ("fill", "stroke"):
                    ov, dv = op.get(prop), dp.get(prop)
                    if ov and dv:
                        if prop == "fill":
                            tok = ftok or (ctok if (ctok and (str(ctok).endswith("::continuous") or ov == token_expected_hex.get(str(ctok)))) else None)
                        else:
                            tok = ctok if (ctok and (str(ctok).endswith("::continuous") or ov == token_expected_hex.get(str(ctok)))) else None
                        if tok:
                            token_remaps.setdefault(str(tok), set()).add(dv)
                            raw_color_remaps.setdefault(ov, set()).add(dv)
                            if str(tok).endswith("::continuous") and dv != ov:
                                cont_changed_sids.add(str(tok).split("::", 1)[0])
                        elif tokenized_present and not ctok and not ftok and dv != ov and "raw_color_override" not in auth_gates:
                            if len(unmapped_recolored) < 10:
                                unmapped_recolored.append(
                                    {
                                        "kind": "unmapped_mark_recolored",
                                        "leaf_id": lid,
                                        "element_id": eid,
                                        "property": prop,
                                        "original_color": ov,
                                        "observed_color": dv,
                                    }
                                )
                        elif not tokenized_present:
                            raw_color_remaps.setdefault(ov, set()).add(dv)

        elif slot.startswith("axis") or (leaves_meta.get(lid, {}).get("semantic_role") == "axis_tick"):
            o_prims = orig_leaves.get(lid, [])
            o_txts = Counter(_norm_ws(p["text"]) for p in o_prims if p["tag"] == "text" and p["text"].strip())
            if o_txts and "breaks_selection" not in auth_gates:
                if lid not in der_leaves:
                    violations.append({"kind": "missing_axis_text_leaf", "leaf_id": lid})
                else:
                    d_txts = Counter(
                        _norm_ws(p["text"]) for p in der_leaves[lid] if p["tag"] == "text" and p["text"].strip()
                    )
                    checked_texts += sum(o_txts.values())
                    if o_txts != d_txts:
                        violations.append(
                            {
                                "kind": "text_mismatch",
                                "leaf_id": lid,
                                "role": "axis_ticks",
                                "expected": dict(o_txts),
                                "observed": dict(d_txts),
                            }
                        )

    # 2. Check palette & legend synchronization via semantic tokens (and fallback raw colors)
    if tokenized_present:
        violations.extend(unmapped_recolored)
        for tok, dcs in token_remaps.items():
            if tok.endswith("::continuous"):
                continue
            if len(dcs) > 1:
                violations.append(
                    {
                        "kind": "inconsistent_scale_color",
                        "token": tok,
                        "observed_colors": sorted(dcs),
                    }
                )

        # Verify guide swatches & continuous colorbars carrying matching scale/token were also updated!
        guide_entries = ((am.get("ir") or {}).get("guides") or {}).get("entries") or []
        o_el_state: dict[str, dict[str, Any]] = {}
        for o_list in orig_leaves.values():
            for op in o_list:
                if op.get("el_id"):
                    o_el_state[str(op["el_id"])] = op
        d_el_state: dict[str, dict[str, Any]] = {}
        d_el_colors: dict[str, set[str]] = {}
        for d_list in der_leaves.values():
            for dp in d_list:
                if dp.get("el_id"):
                    eid_k = str(dp["el_id"])
                    d_el_state[eid_k] = dp
                    cols_here = {c for c in (dp.get("fill"), dp.get("stroke")) if c}
                    d_el_colors[eid_k] = cols_here

        for gent in guide_entries:
            sids = gent.get("scale_ids") or ([gent["scale_id"]] if gent.get("scale_id") else [])
            if gent.get("kind") == "colorbar":
                matched_cont = [s for s in sids if s in cont_changed_sids]
                if not matched_cont:
                    continue
                bar_eids = [
                    str(be)
                    for item in (gent.get("items") or [])
                    for be in (item.get("bar_elements") or [])
                ]
                if bar_eids:
                    bar_updated = False
                    for beid in bar_eids:
                        oe = o_el_state.get(beid)
                        de = d_el_state.get(beid)
                        if not oe or not de:
                            continue
                        if oe.get("tag") == "image":
                            if oe.get("href") != de.get("href"):
                                bar_updated = True
                                break
                        else:
                            if oe.get("fill") != de.get("fill") or oe.get("stroke") != de.get("stroke"):
                                bar_updated = True
                                break
                    if not bar_updated:
                        violations.append(
                            {
                                "kind": "stale_colorbar_guide",
                                "guide_id": gent.get("guide_id"),
                                "scale_ids": matched_cont,
                                "bar_elements": bar_eids[:4],
                            }
                        )
                continue
            for sid in sids:
                bound_layer_ids = {
                    int(l["layer_id"])
                    for l in ((am.get("ir") or {}).get("layers") or [])
                    if l.get("layer_id") is not None and sid in (l.get("scale_refs") or {}).values()
                }
                for item in gent.get("items") or []:
                    dom = str(item.get("domain") or "")
                    tok = f"{sid}::{dom}"
                    orig_hex = token_expected_hex.get(tok)
                    if tok not in token_remaps:
                        # Detect orphaned guide recolor: legend swatch changed color while bound data marks still hold orig_hex!
                        if orig_hex and bound_layer_ids:
                            sw_changed_to: set[str] = set()
                            for sw_id in item.get("swatch_elements") or []:
                                oe_sw = o_el_state.get(str(sw_id))
                                de_sw = d_el_state.get(str(sw_id))
                                if oe_sw and de_sw:
                                    oc_sw = {c for c in (oe_sw.get("fill"), oe_sw.get("stroke")) if c}
                                    dc_sw = {c for c in (de_sw.get("fill"), de_sw.get("stroke")) if c}
                                    if dc_sw and dc_sw != oc_sw:
                                        sw_changed_to.update(dc_sw)
                            if sw_changed_to:
                                stale_marks = 0
                                for lin in lineage:
                                    if lin.get("layer_id") not in bound_layer_ids:
                                        continue
                                    lid_m = str(lin.get("leaf_id") or "")
                                    for dp_m in der_leaves.get(lid_m, []):
                                        if dp_m.get("fill") == orig_hex or dp_m.get("stroke") == orig_hex:
                                            stale_marks += 1
                                if stale_marks > 0:
                                    violations.append(
                                        {
                                            "kind": "orphaned_guide_recolor",
                                            "guide_id": gent.get("guide_id"),
                                            "token": tok,
                                            "legend_colors": sorted(sw_changed_to),
                                            "unchanged_data_color": orig_hex,
                                            "unchanged_mark_count": stale_marks,
                                        }
                                    )
                        continue
                    expected_new = token_remaps[tok]
                    if not orig_hex or expected_new == {orig_hex}:
                        continue
                    for sw_id in item.get("swatch_elements") or []:
                        sw_cols = d_el_colors.get(str(sw_id), set())
                        if sw_cols and not sw_cols.intersection(expected_new):
                            violations.append(
                                {
                                    "kind": "stale_legend_color",
                                    "guide_id": gent.get("guide_id"),
                                    "token": tok,
                                    "swatch_element_id": sw_id,
                                    "observed_colors": sorted(sw_cols),
                                    "expected_remapped_color": sorted(expected_new),
                                }
                            )
    else:
        scale_colors = {
            normalize_hex(str(m.get("value", "")))
            for sc in ((am.get("ir") or {}).get("scales") or [])
            for m in (sc.get("map") or [])
        }
        scale_colors.discard(None)
        for oc, dcs in raw_color_remaps.items():
            if oc not in scale_colors:
                continue
            non_self = {c for c in dcs if c != oc}
            if not non_self:
                continue
            if len(dcs) > 1:
                violations.append({"kind": "inconsistent_scale_color", "original_color": oc, "observed_colors": sorted(dcs)})
            for lin in lineage:
                lid = str(lin.get("leaf_id") or "")
                slot = str(lin.get("layout_slot") or leaves_meta.get(lid, {}).get("layout_slot") or "")
                if slot.startswith("guide-box") and lid in der_leaves:
                    for dp in der_leaves[lid]:
                        for prop in ("fill", "stroke"):
                            if dp.get(prop) == oc:
                                violations.append(
                                    {
                                        "kind": "stale_legend_color",
                                        "leaf_id": lid,
                                        "stale_color": oc,
                                        "expected_remapped_color": sorted(non_self),
                                    }
                                )

    # 3. Validate or write receipt
    if receipt_path is not None:
        rp = Path(receipt_path)
        if not rp.is_file():
            violations.append({"kind": "missing_receipt", "path": str(rp)})
        else:
            rdoc = json.loads(rp.read_text(encoding="utf-8"))
            if rdoc.get("parent_manifest_sha256") and rdoc.get("parent_manifest_sha256") != parent_manifest_sha:
                violations.append({"kind": "receipt_lineage_mismatch", "field": "parent_manifest_sha256"})
            if (rdoc.get("derived_svg") or {}).get("sha256") != derived_sha:
                violations.append({"kind": "receipt_digest_mismatch", "field": "derived_svg.sha256"})

    ok = len(violations) == 0
    receipt_payload = {
        "format": "gloss-view-receipt",
        "view_id": view_id or d_path.stem,
        "gate_status": "PASS" if ok else "FAIL",
        "schema_version": b.schema_version,
        "capture_id": b.capture_id,
        "parent_manifest_sha256": parent_manifest_sha,
        "parent_scene_sha256": actual_scene_sha,
        "derived_svg": {
            "path": d_path.name,
            "bytes": len(derived_bytes),
            "sha256": derived_sha,
        },
        "checked_data_leaves": checked_data_leaves,
        "checked_primitives": checked_primitives,
        "checked_texts": checked_texts,
        "max_affine_residual_pt": round(max_affine_residual_pt, 6),
        "tol_pt": tol_pt,
        "authorized_gates": sorted(auth_gates),
        "operations": operations or [],
        "violations": violations,
        "verified_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
    }

    if write_receipt_path is not None:
        wp = Path(write_receipt_path)
        wp.parent.mkdir(parents=True, exist_ok=True)
        wp.write_text(json.dumps(receipt_payload, indent=2) + "\n", encoding="utf-8")

    out: dict[str, Any] = {
        "ok": ok,
        **receipt_payload,
    }
    if not ok:
        out["error_code"] = "FIDELITY_CONTRACT_VIOLATION"
        out["retry_guidance"] = (
            "Revert any direct coordinate transforms on locked data_mark leaves, keep axis tick strings intact, "
            "and use remap_palette (with scale_id/semantic_key) so legend swatches update atomically with data marks."
        )
    return out
