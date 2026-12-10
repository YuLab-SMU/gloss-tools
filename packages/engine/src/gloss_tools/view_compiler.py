"""Semantic View Compiler, Theme Profiles, Collision Solver & Cross-Version View Replay (Module 02)."""

from __future__ import annotations

import base64
import copy
from datetime import datetime, timezone
import json
import math
from pathlib import Path
import re
import struct
import textwrap
from typing import Any
import xml.etree.ElementTree as ET
import zlib

from .bundle import GlossBundle, load_bundle, parse_float
from .fidelity_gate import verify_view
from .scene_graph import (
    NUM_RE,
    SVG_NS,
    SemanticSceneGraph,
    get_style_prop,
    local_tag,
    normalize_hex,
    panel_rendered_to_px,
    parse_svg_num,
    primitive_local_bbox,
    set_style_prop,
)

PALETTES: dict[str, list[str]] = {
    "okabe-ito": ["#0072B2", "#D55E00", "#009E73", "#CC79A7", "#E69F00", "#56B4E9", "#F0E442", "#000000"],
    "nature-npg": ["#E64B35", "#4DBBD5", "#00A087", "#3C5488", "#F39B7F", "#8491B4", "#91D1C2", "#DC0000"],
    "science-aaas": ["#3B4992", "#EE0000", "#008B45", "#631879", "#008280", "#BB0021", "#5F559B", "#A20056"],
    "lancet": ["#00468B", "#ED0000", "#42B540", "#0099B4", "#925E9F", "#FDAF91", "#AD002A", "#ADB6B6"],
    "grayscale": ["#1A1A1A", "#525252", "#787878", "#9E9E9E", "#BDBDBD", "#D9D9D9"],
    "viridis": ["#440154", "#414487", "#2A788E", "#22A884", "#7AD151", "#FDE725"],
    "cividis": ["#00204C", "#31446B", "#666970", "#958F78", "#CBB967", "#FFE945"],
    "magma": ["#000004", "#3B0F70", "#8C2981", "#DE4968", "#FE9F6D", "#FCFDBF"],
    "puor-safe": ["#2D004B", "#542788", "#998EC3", "#F7F7F7", "#FDB863", "#E08214", "#B35806"],
}


def _hex_to_rgb(h: str) -> tuple[int, int, int] | None:
    nh = normalize_hex(h)
    if not nh or len(nh) != 7 or not nh.startswith("#"):
        return None
    try:
        return (int(nh[1:3], 16), int(nh[3:5], 16), int(nh[5:7], 16))
    except ValueError:
        return None


def _encode_vertical_ramp_png_data_uri(ramp: list[str], height: int = 256, reverse: bool = False) -> str:
    """Pure-Python zero-dependency 1xH vertical gradient PNG encoder for SVG raster colorbars."""
    raw = bytearray()
    for y in range(height):
        t = y / max(1, height - 1)
        if reverse:
            t = 1.0 - t
        rgb = _hex_to_rgb(_interp_hex_ramp(ramp, t)) or (128, 128, 128)
        raw.append(0)  # PNG filter type 0 (None)
        raw.extend(rgb)

    def _chunk(ctype: bytes, data: bytes) -> bytes:
        crc = zlib.crc32(ctype + data) & 0xFFFFFFFF
        return struct.pack(">I", len(data)) + ctype + data + struct.pack(">I", crc)

    ihdr = struct.pack(">IIBBBBB", 1, height, 8, 2, 0, 0, 0)
    idat = zlib.compress(bytes(raw), level=6)
    png = b"\x89PNG\r\n\x1a\n" + _chunk(b"IHDR", ihdr) + _chunk(b"IDAT", idat) + _chunk(b"IEND", b"")
    return "data:image/png;base64," + base64.b64encode(png).decode("ascii")


def _project_hex_along_stops(hex_color: str, stops: list[tuple[float, tuple[int, int, int]]]) -> float | None:
    """Project an observed RGB color onto the piecewise-linear RGB curve defined by `stops` -> t in [0,1]."""
    rgb = _hex_to_rgb(hex_color)
    if rgb is None or len(stops) < 2:
        return None
    best_dist = float("inf")
    best_t = 0.5
    rx, ry, rz = rgb
    for idx in range(len(stops) - 1):
        t0, c0 = stops[idx]
        t1, c1 = stops[idx + 1]
        vx, vy, vz = c1[0] - c0[0], c1[1] - c0[1], c1[2] - c0[2]
        vlen2 = vx * vx + vy * vy + vz * vz
        if vlen2 < 1e-6:
            u = 0.0
        else:
            u = ((rx - c0[0]) * vx + (ry - c0[1]) * vy + (rz - c0[2]) * vz) / vlen2
            u = max(0.0, min(1.0, u))
        px, py, pz = c0[0] + u * vx, c0[1] + u * vy, c0[2] + u * vz
        dist = (rx - px) ** 2 + (ry - py) ** 2 + (rz - pz) ** 2
        if dist < best_dist:
            best_dist = dist
            best_t = t0 + u * (t1 - t0)
    return max(0.0, min(1.0, best_t))

THEME_PROFILES: dict[str, dict[str, Any]] = {
    "nature-single": {
        "description": "Nature single-column (89 mm), Helvetica/Arial 7pt/6pt hierarchy, collision-solved labels",
        "operations": [
            {"op": "set_canvas_physical_size", "width_mm": 89.0},
            {"op": "set_typography", "font_family": "Arial, Helvetica, sans-serif", "target_physical_pt": {
                "plot_title": 7.5, "axis_title": 7.0, "strip_label": 6.5, "axis_tick": 6.0, "guide_label": 6.0, "data_label": 6.0
            }},
            {"op": "style_chrome", "axis_stroke_width": 0.6, "grid_opacity": 0.25},
            {"op": "wrap_text", "roles": ["plot_title", "strip_label"], "max_chars": 34},
            {"op": "avoid_label_collisions"},
        ],
    },
    "nature-double": {
        "description": "Nature double-column (183 mm), Helvetica/Arial 8pt/7pt hierarchy, Okabe-Ito colorblind-safe option",
        "operations": [
            {"op": "set_canvas_physical_size", "width_mm": 183.0},
            {"op": "set_typography", "font_family": "Arial, Helvetica, sans-serif", "target_physical_pt": {
                "plot_title": 8.5, "axis_title": 7.5, "strip_label": 7.0, "axis_tick": 6.5, "guide_label": 6.5, "data_label": 6.5
            }},
            {"op": "style_chrome", "axis_stroke_width": 0.65, "grid_opacity": 0.3},
            {"op": "wrap_text", "roles": ["plot_title", "strip_label"], "max_chars": 52},
            {"op": "avoid_label_collisions"},
        ],
    },
    "science-col": {
        "description": "Science single-column (90 mm) crisp publication layout",
        "operations": [
            {"op": "set_canvas_physical_size", "width_mm": 90.0},
            {"op": "set_typography", "font_family": "Helvetica, Arial, sans-serif", "target_physical_pt": {
                "plot_title": 7.5, "axis_title": 7.0, "strip_label": 6.5, "axis_tick": 6.0, "guide_label": 6.0, "data_label": 6.0
            }},
            {"op": "style_chrome", "axis_stroke_width": 0.6, "grid_opacity": 0.15},
            {"op": "avoid_label_collisions"},
        ],
    },
    "colorblind-safe": {
        "description": "Synchronized Okabe-Ito colorblind-safe remapping across all discrete colour/fill scales & legends",
        "operations": [
            {"op": "remap_palette", "aesthetic": "colour", "palette": "okabe-ito"},
            {"op": "remap_palette", "aesthetic": "fill", "palette": "okabe-ito"},
            {"op": "avoid_label_collisions"},
        ],
    },
    "slide-spotlight": {
        "description": "Keynote/group-meeting presentation theme: bold typography, enlarged marks, high contrast",
        "operations": [
            {"op": "set_typography", "font_family": "Inter, Helvetica Neue, Arial, sans-serif", "font_size_scale": 1.25},
            {"op": "resize_points", "scale": 1.25},
            {"op": "style_chrome", "axis_stroke_width": 1.1, "grid_opacity": 0.2},
            {"op": "avoid_label_collisions"},
        ],
    },
    "grayscale-print": {
        "description": "Print-safe perceptual grayscale remapping with crisp stroke outlines",
        "operations": [
            {"op": "remap_palette", "aesthetic": "colour", "palette": "grayscale"},
            {"op": "remap_palette", "aesthetic": "fill", "palette": "grayscale"},
            {"op": "style_chrome", "axis_stroke_width": 0.75, "grid_opacity": 0.2},
            {"op": "avoid_label_collisions"},
        ],
    },
    "supplement-annotated": {
        "description": "Supplementary detail variant: Okabe-Ito palette + automatic statistical outlier entity callouts",
        "operations": [
            {"op": "remap_palette", "aesthetic": "colour", "palette": "okabe-ito"},
            {"op": "annotate_outliers", "z_threshold": 1.8},
            {"op": "avoid_label_collisions"},
        ],
    },
}

GATED_OP_MAP = {
    "clip_axis_domain": "axis_domain_clip",
    "hide_subset": "subset_visibility",
    "override_label_text": "label_text_override",
}


def _interp_hex_ramp(stops: list[str], t: float) -> str:
    t = max(0.0, min(1.0, t))
    if len(stops) == 1:
        return stops[0]
    pos = t * (len(stops) - 1)
    i0 = int(math.floor(pos))
    i1 = min(len(stops) - 1, i0 + 1)
    f = pos - i0
    c0, c1 = stops[i0].lstrip("#"), stops[i1].lstrip("#")
    rgb0 = (int(c0[0:2], 16), int(c0[2:4], 16), int(c0[4:6], 16))
    rgb1 = (int(c1[0:2], 16), int(c1[2:4], 16), int(c1[4:6], 16))
    r = int(round(rgb0[0] + f * (rgb1[0] - rgb0[0])))
    g = int(round(rgb0[1] + f * (rgb1[1] - rgb0[1])))
    b = int(round(rgb0[2] + f * (rgb1[2] - rgb0[2])))
    return f"#{r:02X}{g:02X}{b:02X}"


def _translate_primitive(elem: ET.Element, dx: float, dy: float) -> None:
    tg = local_tag(elem)
    if tg == "text":
        tr = elem.attrib.get("transform", "")
        m = re.search(r"translate\(\s*([-+0-9.eE]+)[\s,]+([-+0-9.eE]+)\s*\)", tr)
        if m:
            nx = float(m.group(1)) + dx
            ny = float(m.group(2)) + dy
            elem.attrib["transform"] = tr[: m.start()] + f"translate({nx:.2f},{ny:.2f})" + tr[m.end() :]
            return
        x = parse_svg_num(elem.attrib.get("x")) + dx
        y = parse_svg_num(elem.attrib.get("y")) + dy
        elem.attrib["x"] = f"{x:.2f}"
        elem.attrib["y"] = f"{y:.2f}"
        for sp in elem.findall(f"{{{SVG_NS}}}tspan"):
            if "x" in sp.attrib:
                sp.attrib["x"] = f"{parse_svg_num(sp.attrib.get('x')) + dx:.2f}"
        return
    if tg in ("rect", "image"):
        elem.attrib["x"] = f"{parse_svg_num(elem.attrib.get('x')) + dx:.2f}"
        elem.attrib["y"] = f"{parse_svg_num(elem.attrib.get('y')) + dy:.2f}"
        return
    if tg in ("polygon", "polyline"):
        nums = [float(v) for v in NUM_RE.findall(elem.attrib.get("points", ""))]
        pairs = [f"{nums[i] + dx:.2f},{nums[i + 1] + dy:.2f}" for i in range(0, len(nums) - 1, 2)]
        elem.attrib["points"] = " ".join(pairs)
        return
    if tg == "line":
        for k, d in (("x1", dx), ("y1", dy), ("x2", dx), ("y2", dy)):
            elem.attrib[k] = f"{parse_svg_num(elem.attrib.get(k)) + d:.2f}"
        return
    prev = elem.attrib.get("transform", "").strip()
    elem.attrib["transform"] = f"translate({dx:.2f},{dy:.2f}) {prev}".strip()


def _update_or_create_leader(
    sg: SemanticSceneGraph,
    label_eid: str,
    dx: float,
    dy: float,
    new_label_center: tuple[float, float] | None = None,
) -> bool:
    lk = sg.label_links.get(label_eid)
    if not lk:
        return False
    tap = lk.get("target_anchor_pt") or lk.get("anchor_pt")
    if not tap or len(tap) != 2:
        return False
    ax, ay = float(tap[0]), float(tap[1])

    bid = lk.get("box_element_id")
    if bid and bid in sg.el_by_id:
        _translate_primitive(sg.el_by_id[bid], dx, dy)

    lid_leader = lk.get("leader_element_id")
    if lid_leader and lid_leader in sg.el_by_id:
        lel = sg.el_by_id[lid_leader]
        tg = local_tag(lel)
        if tg == "line":
            x1, y1 = parse_svg_num(lel.attrib.get("x1")), parse_svg_num(lel.attrib.get("y1"))
            x2, y2 = parse_svg_num(lel.attrib.get("x2")), parse_svg_num(lel.attrib.get("y2"))
            if math.hypot(x1 - ax, y1 - ay) <= math.hypot(x2 - ax, y2 - ay):
                lel.attrib["x2"] = f"{x2 + dx:.2f}"
                lel.attrib["y2"] = f"{y2 + dy:.2f}"
            else:
                lel.attrib["x1"] = f"{x1 + dx:.2f}"
                lel.attrib["y1"] = f"{y1 + dy:.2f}"
            return True
        if tg == "polyline":
            nums = [float(v) for v in NUM_RE.findall(lel.attrib.get("points", ""))]
            if len(nums) >= 4:
                if math.hypot(nums[0] - ax, nums[1] - ay) <= math.hypot(nums[-2] - ax, nums[-1] - ay):
                    nums[-2] += dx
                    nums[-1] += dy
                else:
                    nums[0] += dx
                    nums[1] += dy
                lel.attrib["points"] = " ".join(f"{nums[i]:.2f},{nums[i + 1]:.2f}" for i in range(0, len(nums) - 1, 2))
                return True
    elif new_label_center is not None:
        lx, ly = new_label_center
        if math.hypot(lx - ax, ly - ay) >= 9.0:
            em = sg.el_meta_by_id.get(label_eid, {})
            parent_leaf = sg.g_by_leaf.get(str(em.get("leaf_id") or ""))
            container = parent_leaf if parent_leaf is not None else sg.root
            line_el = ET.SubElement(
                container,
                f"{{{SVG_NS}}}line",
                {
                    "data-gloss-leader": "true",
                    "x1": f"{ax:.2f}",
                    "y1": f"{ay:.2f}",
                    "x2": f"{lx:.2f}",
                    "y2": f"{ly:.2f}",
                    "stroke": "#555555",
                    "stroke-width": "0.65",
                    "stroke-dasharray": "2,1.5",
                },
            )
            lk["leader_element_id"] = f"ELDR_{label_eid}"
            line_el.attrib["data-gloss-el"] = lk["leader_element_id"]
            sg.el_by_id[lk["leader_element_id"]] = line_el
            return True
    return False


def _boxes_overlap(a: tuple[float, float, float, float], b: tuple[float, float, float, float], pad: float = 1.5) -> float:
    ox = min(a[2] + pad, b[2] + pad) - max(a[0] - pad, b[0] - pad)
    oy = min(a[3] + pad, b[3] + pad) - max(a[1] - pad, b[1] - pad)
    if ox <= 0 or oy <= 0:
        return 0.0
    return ox * oy


def _solve_label_collisions(sg: SemanticSceneGraph) -> dict[str, Any]:
    """Deterministic multi-obstacle candidate placement solver for movable data_label elements."""
    am = sg.bundle.asset_map
    layer_geom_by_id: dict[Any, str] = {}
    for lyr in (am.get("ir") or {}).get("layers") or []:
        layer_geom_by_id[lyr.get("layer_id")] = str(lyr.get("geom") or "")
    lin_by_leaf = {str(ln.get("leaf_id") or ""): ln for ln in (am.get("lineage") or [])}

    # Group co-located `shadowtext` / `ggrepel` white halo clones sharing `(layer_id, built_row_id)`
    halo_clones: set[str] = set()
    halo_peers_by_master: dict[str, list[ET.Element]] = {}
    row_buckets: dict[tuple[Any, Any], list[tuple[str, ET.Element, tuple[float, float, float, float]]]] = {}
    for lid, lf in sg.leaf_by_id.items():
        if lf.get("semantic_role") != "data_label":
            continue
        lin = lin_by_leaf.get(lid, {})
        for el in sg.els_by_leaf.get(lid, []):
            if local_tag(el) != "text":
                continue
            eid = el.attrib.get("data-gloss-el", "")
            em = sg.el_meta_by_id.get(eid, {})
            brid = em.get("built_row_id")
            bb = primitive_local_bbox(el, "text")
            if brid is not None and bb is not None:
                row_buckets.setdefault((lin.get("layer_id"), brid), []).append((eid, el, bb))

    for grp in row_buckets.values():
        if len(grp) <= 1:
            continue
        m_eid, _, m_bb = grp[-1]
        mcx, mcy = 0.5 * (m_bb[0] + m_bb[2]), 0.5 * (m_bb[1] + m_bb[3])
        peers: list[ET.Element] = []
        for c_eid, c_el, c_bb in grp[:-1]:
            ccx, ccy = 0.5 * (c_bb[0] + c_bb[2]), 0.5 * (c_bb[1] + c_bb[3])
            if math.hypot(ccx - mcx, ccy - mcy) < 4.5:
                halo_clones.add(c_eid)
                peers.append(c_el)
        if peers:
            halo_peers_by_master[m_eid] = peers

    obstacles: list[tuple[float, float, float, float]] = []
    for eid, em in sg.el_meta_by_id.items():
        lid = str(em.get("leaf_id") or "")
        role = sg.leaf_by_id.get(lid, {}).get("semantic_role", "")
        if role in ("data_mark", "axis_tick"):
            el = sg.el_by_id.get(eid)
            if el is not None:
                bb = primitive_local_bbox(el)
                if bb:
                    obstacles.append(bb)

    placed_labels: list[tuple[float, float, float, float]] = []
    moved_count = 0
    candidate_offsets = [
        (0.0, 0.0),
        (10.0, -10.0),
        (-10.0, -10.0),
        (10.0, 12.0),
        (-10.0, 12.0),
        (0.0, -14.0),
        (0.0, 15.0),
        (18.0, -6.0),
        (-18.0, -6.0),
        (18.0, 14.0),
        (-18.0, 14.0),
        (0.0, -24.0),
        (26.0, -16.0),
        (-26.0, -16.0),
    ]

    for lid, lf in sg.leaf_by_id.items():
        if lf.get("semantic_role") != "data_label":
            continue
        lin = lin_by_leaf.get(lid, {})
        geom_name = layer_geom_by_id.get(lin.get("layer_id"), "")
        if geom_name == "GeomTextRepel" or "GGtree" in geom_name:
            continue
        cbox = lf.get("clip_bbox_pt") or [4.0, 4.0, sg.width_pt - 4.0, sg.height_pt - 4.0]
        for el in sg.els_by_leaf.get(lid, []):
            if local_tag(el) != "text":
                continue
            eid = el.attrib.get("data-gloss-el", "")
            if eid in halo_clones:
                continue
            cur_bb = primitive_local_bbox(el, "text")
            if not cur_bb:
                continue

            cur_pen = sum(_boxes_overlap(cur_bb, lb, pad=2.0) * 4.0 for lb in placed_labels)
            cur_pen += sum(_boxes_overlap(cur_bb, ob, pad=1.0) for ob in obstacles)
            out_pen = 0.0
            if cur_bb[0] < cbox[0] or cur_bb[1] < cbox[1] or cur_bb[2] > cbox[2] or cur_bb[3] > cbox[3]:
                out_pen = 500.0

            if cur_pen + out_pen <= 0.01:
                placed_labels.append(cur_bb)
                continue

            best_dx, best_dy = 0.0, 0.0
            best_score = cur_pen + out_pen
            best_bb = cur_bb

            for ox, oy in candidate_offsets[1:]:
                cand = (cur_bb[0] + ox, cur_bb[1] + oy, cur_bb[2] + ox, cur_bb[3] + oy)
                score = sum(_boxes_overlap(cand, lb, pad=2.0) * 4.0 for lb in placed_labels)
                score += sum(_boxes_overlap(cand, ob, pad=1.0) for ob in obstacles)
                if cand[0] < 2.0 or cand[1] < 2.0 or cand[2] > sg.width_pt - 2.0 or cand[3] > sg.height_pt - 2.0:
                    score += 800.0
                elif cand[0] < cbox[0] or cand[1] < cbox[1] or cand[2] > cbox[2] or cand[3] > cbox[3]:
                    score += 120.0
                score += 0.04 * math.hypot(ox, oy)
                if score < best_score:
                    best_score = score
                    best_dx, best_dy = ox, oy
                    best_bb = cand
                    if score <= 1.2:
                        break

            if abs(best_dx) > 0.1 or abs(best_dy) > 0.1:
                _translate_primitive(el, best_dx, best_dy)
                for peer_el in halo_peers_by_master.get(eid, []):
                    _translate_primitive(peer_el, best_dx, best_dy)
                ncx = 0.5 * (best_bb[0] + best_bb[2])
                ncy = 0.5 * (best_bb[1] + best_bb[3])
                _update_or_create_leader(sg, eid, best_dx, best_dy, new_label_center=(ncx, ncy))
                moved_count += 1

            placed_labels.append(best_bb)

    return {"op": "avoid_label_collisions", "moved_labels": moved_count}


def _find_outlier_entities(b: GlossBundle, z_threshold: float = 1.8) -> list[str]:
    """Scan rendered layers for statistical outlier entities exceeding `z_threshold`."""
    am = b.asset_map
    layers = (am.get("ir") or {}).get("layers") or []
    outliers: list[tuple[float, str]] = []

    for lyr in layers:
        btid = lyr.get("built_table")
        rtid = lyr.get("raw_table")
        if not btid or not rtid:
            continue
        loaded_b = b.load_table(btid)
        if not loaded_b:
            continue
        _, brows = loaded_b
        by_grp: dict[str, list[tuple[int, float]]] = {}
        for r in brows:
            yv = parse_float(r.get("y"))
            rr_s = r.get("_raw_row_id", "")
            if yv is None or not rr_s.isdigit():
                continue
            gk = r.get("_group_key") or r.get("PANEL") or "all"
            by_grp.setdefault(gk, []).append((int(rr_s), yv))

        for items in by_grp.values():
            if len(items) < 4:
                continue
            vals = [v for _, v in items]
            mean_v = sum(vals) / len(vals)
            sd_v = math.sqrt(sum((v - mean_v) ** 2 for v in vals) / (len(vals) - 1))
            if sd_v <= 0:
                continue
            for rr, v in items:
                z = abs(v - mean_v) / sd_v
                if z >= z_threshold:
                    ent_map = b.resolve_entities_for_rows({rtid: {rr}})
                    for e_info in ent_map.values():
                        for ev in e_info["values"]:
                            outliers.append((z, ev))
                            break
                    break

    outliers.sort(key=lambda t: t[0], reverse=True)
    seen: set[str] = set()
    res: list[str] = []
    for _, ev in outliers:
        if ev not in seen:
            seen.add(ev)
            res.append(ev)
        if len(res) >= 8:
            break
    return res


def compile_view(
    bundle_or_path: GlossBundle | str | Path,
    view_id: str | None = None,
    profile: str | None = None,
    operations: list[dict[str, Any]] | None = None,
    out_dir: str | Path | None = None,
    authorize_gates: list[str] | None = None,
    tol_pt: float = 0.05,
) -> dict[str, Any]:
    """Compile a declarative presentation spec or theme profile into `<fig>.gloss.view/` with fidelity gating."""
    b = bundle_or_path if isinstance(bundle_or_path, GlossBundle) else load_bundle(bundle_or_path)
    auth_gates = set(authorize_gates or [])

    resolved_ops: list[dict[str, Any]] = []
    if profile:
        if profile not in THEME_PROFILES:
            return {
                "ok": False,
                "gate_status": "FAIL",
                "error_code": "UNKNOWN_THEME_PROFILE",
                "summary": f"Unknown theme profile '{profile}'. Available: {sorted(THEME_PROFILES.keys())}",
                "retry_guidance": f"Choose one of {sorted(THEME_PROFILES.keys())} or supply custom operations[].",
            }
        resolved_ops.extend(copy.deepcopy(THEME_PROFILES[profile]["operations"]))

    if operations:
        resolved_ops.extend(copy.deepcopy(operations))

    vid = view_id or profile or "custom-view"

    # Pre-flight gated contract check
    for op in resolved_ops:
        kind = str(op.get("op") or op.get("kind") or "")
        if kind in GATED_OP_MAP and GATED_OP_MAP[kind] not in auth_gates:
            req_gate = GATED_OP_MAP[kind]
            return {
                "ok": False,
                "gate_status": "FAIL",
                "error_code": "CONTRACT_GATED_UNAUTHORIZED",
                "summary": f"Operation '{kind}' touches gated contract '{req_gate}' without explicit human authorization.",
                "violations": [{"op": kind, "required_gate": req_gate}],
                "retry_guidance": (
                    f"Use non-destructive alternatives (e.g., op='add_inset_zoom' or op='spotlight_entities') "
                    f"or ask the user for approval before passing authorize_gates=['{req_gate}']."
                ),
            }

    sg = SemanticSceneGraph.from_bundle(b)
    physical_scale_factor = 1.0  # viewBox_pt / physical_print_pt
    applied_log: list[dict[str, Any]] = []
    warnings: list[dict[str, Any]] = []

    overlay_group = ET.SubElement(
        sg.root,
        f"{{{SVG_NS}}}g",
        {"id": "gloss-semantic-overlays", "data-gloss-overlay": "true"},
    )

    for op in resolved_ops:
        kind = str(op.get("op") or op.get("kind") or "")

        if kind == "set_canvas_physical_size":
            w_mm = op.get("width_mm")
            w_in = op.get("width_in")
            if w_mm is not None:
                target_w_pt = float(w_mm) * 72.0 / 25.4
                aspect = sg.height_pt / sg.width_pt if sg.width_pt > 0 else 0.714
                h_mm = float(op.get("height_mm") or (float(w_mm) * aspect))
                sg.root.attrib["width"] = f"{float(w_mm):.2f}mm"
                sg.root.attrib["height"] = f"{h_mm:.2f}mm"
                sg.root.attrib["viewBox"] = f"0 0 {sg.width_pt:.2f} {sg.height_pt:.2f}"
                physical_scale_factor = sg.width_pt / target_w_pt if target_w_pt > 0 else 1.0
                applied_log.append({"op": kind, "width_mm": float(w_mm), "height_mm": round(h_mm, 2)})
            elif w_in is not None:
                target_w_pt = float(w_in) * 72.0
                aspect = sg.height_pt / sg.width_pt if sg.width_pt > 0 else 0.714
                h_in = float(op.get("height_in") or (float(w_in) * aspect))
                sg.root.attrib["width"] = f"{float(w_in):.2f}in"
                sg.root.attrib["height"] = f"{h_in:.2f}in"
                sg.root.attrib["viewBox"] = f"0 0 {sg.width_pt:.2f} {sg.height_pt:.2f}"
                physical_scale_factor = sg.width_pt / target_w_pt if target_w_pt > 0 else 1.0
                applied_log.append({"op": kind, "width_in": float(w_in), "height_in": round(h_in, 2)})

        elif kind == "set_typography":
            roles = set(op.get("roles") or [])
            ff = op.get("font_family")
            fs_abs = op.get("font_size")
            fs_scale = op.get("font_size_scale")
            phys_map: dict[str, float] = op.get("target_physical_pt") or {}
            rot_deg = op.get("rotation")
            n_changed = 0

            for eid, el in sg.el_by_id.items():
                if local_tag(el) != "text":
                    continue
                lid = str(sg.el_meta_by_id.get(eid, {}).get("leaf_id") or "")
                role = str(sg.leaf_by_id.get(lid, {}).get("semantic_role") or "")
                if roles and role not in roles:
                    continue
                if ff:
                    set_style_prop(el, "font-family", str(ff))
                    el.attrib.pop("textLength", None)
                    el.attrib.pop("lengthAdjust", None)
                if role in phys_map:
                    orig_fs = parse_svg_num(get_style_prop(el, "font-size"), 10.0)
                    vb_fs = float(phys_map[role]) * physical_scale_factor
                    # Guard against inflating text past its original svglite margin/slot (prevents clipping & collisions)
                    growth_cap = 1.02 if role == "axis_tick" else 1.08
                    max_safe_fs = max(orig_fs * growth_cap, float(phys_map[role]))
                    vb_fs = max(6.0, min(14.5, vb_fs, max_safe_fs))
                    set_style_prop(el, "font-size", f"{vb_fs:.2f}px")
                    el.attrib.pop("textLength", None)
                    el.attrib.pop("lengthAdjust", None)
                elif fs_abs is not None:
                    set_style_prop(el, "font-size", f"{float(fs_abs):.2f}px")
                    el.attrib.pop("textLength", None)
                    el.attrib.pop("lengthAdjust", None)
                elif fs_scale is not None:
                    cur_fs = parse_svg_num(get_style_prop(el, "font-size"), 10.0)
                    set_style_prop(el, "font-size", f"{cur_fs * float(fs_scale):.2f}px")
                    el.attrib.pop("textLength", None)
                    el.attrib.pop("lengthAdjust", None)
                if rot_deg is not None:
                    em = sg.el_meta_by_id.get(eid, {})
                    ax = em.get("anchor_x") if em.get("anchor_x") is not None else parse_svg_num(el.attrib.get("x"))
                    ay = em.get("anchor_y") if em.get("anchor_y") is not None else parse_svg_num(el.attrib.get("y"))
                    el.attrib["x"] = "0"
                    el.attrib["y"] = "0"
                    el.attrib["transform"] = f"translate({float(ax):.2f},{float(ay):.2f}) rotate({float(rot_deg):.1f})"
                    if float(rot_deg) < 0:
                        set_style_prop(el, "text-anchor", "end")
                n_changed += 1
            applied_log.append({"op": kind, "n_changed": n_changed})

        elif kind == "style_chrome":
            ax_sw = op.get("axis_stroke_width")
            grid_op = op.get("grid_opacity")
            for lid, lf in sg.leaf_by_id.items():
                role = lf.get("semantic_role")
                if role in ("axis_line", "panel_frame") and ax_sw is not None:
                    for el in sg.els_by_leaf.get(lid, []):
                        set_style_prop(el, "stroke-width", f"{float(ax_sw):.2f}")
                elif role == "panel_grid" and grid_op is not None:
                    gnode = sg.g_by_leaf.get(lid)
                    if gnode is not None:
                        gnode.attrib["opacity"] = f"{float(grid_op):.2f}"
            applied_log.append({"op": kind})

        elif kind == "resize_points":
            scale_r = float(op.get("scale", 1.0))
            abs_r = op.get("radius_pt")
            n_pts = 0
            for lid, lf in sg.leaf_by_id.items():
                if lf.get("semantic_role") != "data_mark":
                    continue
                rc = sg.role_contracts.get("data_mark") or {}
                if "point_size" not in (rc.get("editable") or []):
                    continue
                for el in sg.els_by_leaf.get(lid, []):
                    if local_tag(el) == "circle":
                        cur_r = parse_svg_num(el.attrib.get("r"), 2.5)
                        new_r = float(abs_r) if abs_r is not None else cur_r * scale_r
                        el.attrib["r"] = f"{max(0.5, new_r):.2f}"
                        n_pts += 1
            # Keep size-scale legend circles proportionally synchronized when scaling by ratio
            n_guide_pts = 0
            if abs_r is None and abs(scale_r - 1.0) > 1e-6:
                for gent in ((b.asset_map.get("ir") or {}).get("guides") or {}).get("entries") or []:
                    if "size" not in (gent.get("aesthetics") or []):
                        continue
                    for item in gent.get("items") or []:
                        for sw_id in item.get("swatch_elements") or []:
                            sw_el = sg.el_by_id.get(str(sw_id))
                            if sw_el is not None and local_tag(sw_el) == "circle":
                                cur_r = parse_svg_num(sw_el.attrib.get("r"), 2.5)
                                sw_el.attrib["r"] = f"{max(0.5, cur_r * scale_r):.2f}"
                                n_guide_pts += 1
            applied_log.append({"op": kind, "n_points": n_pts, "n_guide_points": n_guide_pts})

        elif kind in ("remap_palette", "remap_scale_palette"):
            target_sid = op.get("scale_id")
            target_skey = op.get("semantic_key")
            target_aes = op.get("aesthetic")
            pal_name = op.get("palette")
            explicit_map = {str(k): str(v).upper() for k, v in (op.get("mapping") or {}).items()}

            matched_scales: list[dict[str, Any]] = []
            for sc in (b.asset_map.get("ir") or {}).get("scales") or []:
                if sc.get("aesthetic") in ("x", "y"):
                    continue
                if target_sid and sc.get("scale_id") == target_sid:
                    matched_scales.append(sc)
                elif target_skey and sc.get("semantic_key") == target_skey:
                    matched_scales.append(sc)
                elif not target_sid and not target_skey:
                    if not target_aes or sc.get("aesthetic") == target_aes or (target_aes == "colour" and sc.get("aesthetic") == "color"):
                        matched_scales.append(sc)

            n_data_upd = 0
            n_guide_upd = 0

            for sc in matched_scales:
                sid = str(sc.get("scale_id") or "")
                stype = sc.get("scale_type")
                pal_colors = PALETTES.get(str(pal_name or ""), [])
                if pal_name and not pal_colors:
                    return {
                        "ok": False,
                        "gate_status": "FAIL",
                        "error_code": "UNKNOWN_PALETTE",
                        "summary": f"Unknown palette '{pal_name}'. Available: {sorted(PALETTES.keys())}",
                        "retry_guidance": f"Choose palette in {sorted(PALETTES.keys())} or pass explicit mapping dict.",
                    }

                token_to_hex: dict[str, str] = {}
                old_to_new: dict[str, str] = {}

                if stype == "discrete":
                    entries_m = sc.get("map") or []
                    for idx_m, m in enumerate(entries_m):
                        dom = str(m.get("domain", ""))
                        lbl = str(m.get("label", dom))
                        old_h = normalize_hex(str(m.get("value", "")))
                        new_h = explicit_map.get(dom) or explicit_map.get(lbl)
                        if not new_h and pal_colors:
                            new_h = pal_colors[idx_m % len(pal_colors)]
                        if new_h and dom:
                            if sid:
                                token_to_hex[f"{sid}::{dom}"] = new_h
                            if old_h:
                                old_to_new[old_h] = new_h

                    # Update tokenized elements (data marks AND guide swatches!)
                    has_any_token = any(
                        (em.get("color_token") or "").startswith(f"{sid}::") or (em.get("fill_token") or "").startswith(f"{sid}::")
                        for em in sg.el_meta_by_id.values()
                    )
                    if sid and has_any_token:
                        for eid, em in sg.el_meta_by_id.items():
                            el = sg.el_by_id.get(eid)
                            if el is None:
                                continue
                            ctok = str(em.get("color_token") or "")
                            ftok = str(em.get("fill_token") or "")
                            lid_e = str(em.get("leaf_id") or "")
                            is_guide = sg.leaf_by_id.get(lid_e, {}).get("semantic_role") == "guide_key"
                            if ftok in token_to_hex and normalize_hex(get_style_prop(el, "fill")):
                                set_style_prop(el, "fill", token_to_hex[ftok])
                                if is_guide:
                                    n_guide_upd += 1
                                else:
                                    n_data_upd += 1
                            if ctok in token_to_hex:
                                for prop in ("stroke", "fill"):
                                    cur_v = normalize_hex(get_style_prop(el, prop))
                                    if cur_v and (prop == "stroke" or not ftok):
                                        set_style_prop(el, prop, token_to_hex[ctok])
                                        if is_guide:
                                            n_guide_upd += 1
                                        else:
                                            n_data_upd += 1
                    else:
                        # Legacy untokenized bundle fallback
                        for lid, lin in sg.lineage_by_leaf.items():
                            if lin.get("layer_id") is not None:
                                for el in sg.els_by_leaf.get(lid, []):
                                    for prop in ("fill", "stroke"):
                                        cur_v = normalize_hex(get_style_prop(el, prop))
                                        if cur_v in old_to_new:
                                            set_style_prop(el, prop, old_to_new[cur_v])
                                            n_data_upd += 1

                    # Ensure ir.guides swatches are 100% synced even if untokenized
                    for gent in ((b.asset_map.get("ir") or {}).get("guides") or {}).get("entries") or []:
                        gsids = gent.get("scale_ids") or ([gent["scale_id"]] if gent.get("scale_id") else [])
                        if sid and gsids and sid not in gsids:
                            continue
                        for item in gent.get("items") or []:
                            dom = str(item.get("domain") or "")
                            new_h = token_to_hex.get(f"{sid}::{dom}") or explicit_map.get(dom)
                            if not new_h:
                                continue
                            for sw_id in item.get("swatch_elements") or []:
                                sw_el = sg.el_by_id.get(str(sw_id))
                                if sw_el is not None:
                                    for prop in ("fill", "stroke"):
                                        if normalize_hex(get_style_prop(sw_el, prop)):
                                            set_style_prop(sw_el, prop, new_h)
                                            n_guide_upd += 1

                elif stype in ("continuous", "binned") and pal_colors:
                    # Pick an appropriate perceptual continuous ramp when a discrete categorical palette is requested
                    dom_rng = sc.get("domain") or []
                    is_diverging = (
                        len(dom_rng) >= 2
                        and isinstance(dom_rng[0], (int, float))
                        and isinstance(dom_rng[1], (int, float))
                        and float(dom_rng[0]) < 0 < float(dom_rng[1])
                    )
                    is_pval_log = str(sc.get("trans") or "").startswith("log") or "p.adj" in str(sc.get("field") or "").lower()
                    if pal_name == "okabe-ito":
                        eff_ramp = PALETTES["puor-safe"] if is_diverging else list(reversed(PALETTES["cividis"])) if is_pval_log else PALETTES["cividis"]
                    else:
                        eff_ramp = list(reversed(pal_colors)) if is_pval_log else pal_colors

                    # Build original color stop curve for accurate t in [0,1] projection
                    orig_stops: list[tuple[float, tuple[int, int, int]]] = []
                    raw_stops = sc.get("stops") or []
                    if raw_stops:
                        for st_it in raw_stops:
                            rgb_s = _hex_to_rgb(str(st_it.get("value") or ""))
                            if rgb_s is not None and st_it.get("pos") is not None:
                                orig_stops.append((float(st_it["pos"]), rgb_s))
                    elif sc.get("map"):
                        m_list = sc["map"]
                        for mi, m_it in enumerate(m_list):
                            rgb_s = _hex_to_rgb(str(m_it.get("value") or ""))
                            if rgb_s is not None:
                                orig_stops.append((mi / max(1, len(m_list) - 1), rgb_s))

                    # 1. Recolor continuous data marks bound to this scale
                    aes_prop = "fill" if sc.get("aesthetic") == "fill" else "stroke"
                    cont_tok = f"{sid}::continuous"
                    if len(orig_stops) >= 2:
                        for eid, em in sg.el_meta_by_id.items():
                            lid_e = str(em.get("leaf_id") or "")
                            if sg.leaf_by_id.get(lid_e, {}).get("semantic_role") != "data_mark":
                                continue
                            ftok = str(em.get("fill_token") or "")
                            ctok = str(em.get("color_token") or "")
                            if (ftok and ftok == cont_tok) or (ctok and ctok == cont_tok) or (not ftok and not ctok):
                                el = sg.el_by_id.get(eid)
                                if el is None:
                                    continue
                                cur_h = normalize_hex(get_style_prop(el, aes_prop))
                                if not cur_h:
                                    continue
                                t_proj = _project_hex_along_stops(cur_h, orig_stops)
                                if t_proj is not None:
                                    set_style_prop(el, aes_prop, _interp_hex_ramp(eff_ramp, t_proj))
                                    n_data_upd += 1

                    # 2. Synchronize colorbar guide (<image> raster PNG OR vector <rect> stack)
                    xlink_href_k = "{http://www.w3.org/1999/xlink}href"
                    for gent in ((b.asset_map.get("ir") or {}).get("guides") or {}).get("entries") or []:
                        if gent.get("kind") == "colorbar" and gent.get("scale_id") == sid:
                            for item in gent.get("items") or []:
                                bars = item.get("bar_elements") or []
                                nb = max(len(bars) - 1, 1)
                                for bi, beid in enumerate(bars):
                                    bel = sg.el_by_id.get(str(beid))
                                    if bel is None:
                                        continue
                                    if local_tag(bel) == "image":
                                        # For log p-value (pos=0 at top, pos=1 at bottom), reverse=False renders eff_ramp[0] at top
                                        data_uri = _encode_vertical_ramp_png_data_uri(eff_ramp, height=256, reverse=(not is_pval_log))
                                        bel.attrib[xlink_href_k] = data_uri
                                        bel.attrib["href"] = data_uri
                                        n_guide_upd += 1
                                    else:
                                        cur_bf = normalize_hex(get_style_prop(bel, "fill"))
                                        cur_bs = normalize_hex(get_style_prop(bel, "stroke"))
                                        t_bar = (
                                            _project_hex_along_stops(cur_bf, orig_stops)
                                            if (cur_bf and len(orig_stops) >= 2)
                                            else (1.0 - bi / nb)
                                        )
                                        new_bc = _interp_hex_ramp(eff_ramp, t_bar if t_bar is not None else (1.0 - bi / nb))
                                        set_style_prop(bel, "fill", new_bc)
                                        if cur_bs and cur_bs == cur_bf:
                                            set_style_prop(bel, "stroke", new_bc)
                                        n_guide_upd += 1

            applied_log.append(
                {
                    "op": "remap_palette",
                    "palette": pal_name,
                    "n_data_updated": n_data_upd,
                    "n_guide_updated": n_guide_upd,
                }
            )

        elif kind == "wrap_text":
            roles = set(op.get("roles") or ["plot_title", "axis_title", "strip_label"])
            max_chars = int(op.get("max_chars", 36))
            panels = (b.asset_map.get("ir") or {}).get("panels") or []
            panel_top_pt = min(
                (float(p["bbox_pt"][1]) for p in panels if p.get("bbox_pt") and len(p["bbox_pt"]) >= 4),
                default=sg.height_pt,
            )
            title_ys = sorted(
                parse_svg_num(sg.el_by_id[teid].attrib.get("y"), 0.0)
                for teid in sg.el_by_id
                if local_tag(sg.el_by_id[teid]) == "text"
                and sg.leaf_by_id.get(str(sg.el_meta_by_id.get(teid, {}).get("leaf_id") or ""), {}).get("semantic_role") == "plot_title"
            )
            n_wrapped = 0
            for eid, el in sg.el_by_id.items():
                if local_tag(el) != "text" or list(el):
                    continue
                lid = str(sg.el_meta_by_id.get(eid, {}).get("leaf_id") or "")
                role = sg.leaf_by_id.get(lid, {}).get("semantic_role", "")
                if role not in roles:
                    continue
                raw_txt = (el.text or "").strip()
                fs = parse_svg_num(get_style_prop(el, "font-size"), 10.0)
                x_val = parse_svg_num(el.attrib.get("x"), 0.0)
                y_val = parse_svg_num(el.attrib.get("y"), 0.0)
                # Estimate real character capacity inside available SVG width so wide plots aren't prematurely wrapped
                avail_w = max(80.0, sg.width_pt - x_val - 12.0)
                eff_max_chars = max(max_chars, int(avail_w / max(4.5, fs * 0.56)))
                if len(raw_txt) <= eff_max_chars:
                    continue
                lines = textwrap.wrap(raw_txt, width=eff_max_chars, break_long_words=False)
                if len(lines) <= 1:
                    continue
                # Prevent wrapped plot_title lines from crashing into a lower subtitle or data panel
                if role == "plot_title":
                    next_barrier = panel_top_pt - 2.0
                    for ty in title_ys:
                        if ty > y_val + 2.0:
                            next_barrier = min(next_barrier, ty - fs * 0.85)
                            break
                    needed_h = (len(lines) - 1) * fs * 1.15
                    if y_val + needed_h > next_barrier:
                        continue
                x_str = el.attrib.get("x", "0")
                el.text = None
                el.attrib.pop("textLength", None)
                el.attrib.pop("lengthAdjust", None)
                for li_idx, ln_s in enumerate(lines):
                    sp = ET.SubElement(
                        el,
                        f"{{{SVG_NS}}}tspan",
                        {"x": x_str, "dy": "0" if li_idx == 0 else f"{fs * 1.15:.2f}"},
                    )
                    sp.text = ln_s
                n_wrapped += 1
            applied_log.append({"op": kind, "n_wrapped": n_wrapped})

        elif kind == "translate_label":
            eid = str(op.get("element_id") or "")
            dx = float(op.get("dx", 0.0))
            dy = float(op.get("dy", 0.0))
            if not eid and op.get("label_text"):
                target_t = str(op["label_text"]).strip()
                for cand_id, cand_el in sg.el_by_id.items():
                    if local_tag(cand_el) == "text" and "".join(cand_el.itertext()).strip() == target_t:
                        eid = cand_id
                        break
            if eid not in sg.el_by_id:
                return {
                    "ok": False,
                    "gate_status": "FAIL",
                    "error_code": "UNKNOWN_ELEMENT_ID",
                    "summary": f"translate_label could not find element '{eid}'.",
                    "retry_guidance": "Call gloss_inspect or check scene/texts.json for valid data_label element_ids.",
                }
            em = sg.el_meta_by_id.get(eid, {})
            lid = str(em.get("leaf_id") or "")
            lmeta = sg.leaf_by_id.get(lid, {})
            sem_role = str(lmeta.get("semantic_role") or "")
            if lmeta.get("edit_policy") == "geometry_locked" or sem_role in ("data_mark", "axis_tick", "reference_mark", "dendrogram"):
                return {
                    "ok": False,
                    "gate_status": "FAIL",
                    "error_code": "CONTRACT_LOCKED_VIOLATION",
                    "summary": f"Refused to translate '{eid}' in leaf '{lid}' (role='{sem_role}' is geometry-locked).",
                    "retry_guidance": "Only movable text/label roles (data_label, plot_title, axis_title, annotation) may be translated.",
                }
            el = sg.el_by_id[eid]
            _translate_primitive(el, dx, dy)
            bb = primitive_local_bbox(el, "text")
            nc = (0.5 * (bb[0] + bb[2]), 0.5 * (bb[1] + bb[3])) if bb else None
            ldr_upd = _update_or_create_leader(sg, eid, dx, dy, new_label_center=nc)
            applied_log.append({"op": kind, "element_id": eid, "dx": dx, "dy": dy, "leader_updated": ldr_upd})

        elif kind in ("move_guide", "dock_legend"):
            dx = float(op.get("dx", 0.0))
            dy = float(op.get("dy", 0.0))
            guides = (b.asset_map.get("ir") or {}).get("guides") or {}
            target_lids = list(op.get("leaf_ids") or [])
            gid = op.get("guide_id")
            if gid and not target_lids:
                for ent in guides.get("entries") or []:
                    if ent.get("guide_id") == gid:
                        target_lids = list(ent.get("leaf_ids") or [])
                        break
            if not target_lids:
                target_lids = list(guides.get("leaf_ids") or [])

            dock = op.get("position")
            if dock in ("top", "bottom") and guides.get("bbox_pt"):
                gb = [float(v) for v in guides["bbox_pt"]]
                dx = 0.5 * sg.width_pt - 0.5 * (gb[0] + gb[2])
                if dock == "top":
                    dy = 8.0 - gb[1]
                else:
                    dy = (sg.height_pt - 8.0) - gb[3]

            for lid in target_lids:
                gnode = sg.g_by_leaf.get(str(lid))
                if gnode is not None:
                    prev = gnode.attrib.get("transform", "").strip()
                    gnode.attrib["transform"] = f"translate({dx:.2f},{dy:.2f}) {prev}".strip()
            applied_log.append({"op": kind, "n_leaves": len(target_lids), "dx": round(dx, 2), "dy": round(dy, 2)})

        elif kind == "spotlight_entities":
            ent_vals = [str(v) for v in (op.get("entities") or [])]
            dim_op = float(op.get("dim_opacity", 0.22))
            anchors = sg.resolve_entity_anchors(ent_vals, entity_role=op.get("entity_role"))
            hit_eids = {a["element_id"] for a in anchors if a.get("element_id")}
            hit_lids = {a["leaf_id"] for a in anchors if a.get("leaf_id")}
            for lid in hit_lids:
                for el in sg.els_by_leaf.get(str(lid), []):
                    eid = el.attrib.get("data-gloss-el")
                    if eid not in hit_eids:
                        set_style_prop(el, "opacity", f"{dim_op:.2f}")
            for a in anchors:
                px, py = a["anchor_pt"]
                ET.SubElement(
                    overlay_group,
                    f"{{{SVG_NS}}}circle",
                    {
                        "cx": f"{px:.2f}",
                        "cy": f"{py:.2f}",
                        "r": "5.20",
                        "fill": "none",
                        "stroke": "#D55E00",
                        "stroke-width": "1.50",
                    },
                )
            applied_log.append({"op": kind, "matched_entities": [a["entity"] for a in anchors]})

        elif kind in ("annotate_entities", "annotate_outliers", "add_callout"):
            if kind == "annotate_outliers":
                ent_vals = _find_outlier_entities(b, z_threshold=float(op.get("z_threshold", 1.8)))
            else:
                ent_vals = [str(v) for v in (op.get("entities") or [])]

            anchors_list: list[dict[str, Any]] = []
            if ent_vals:
                anchors_list = sg.resolve_entity_anchors(ent_vals, entity_role=op.get("entity_role"))
            elif "anchor_pt" in op:
                anchors_list = [{"entity": str(op.get("text", "")), "anchor_pt": op["anchor_pt"], "panel_id": op.get("panel_id", "P1")}]
            elif "data_xy" in op:
                pan = sg.panel_by_id.get(str(op.get("panel_id", "P1")))
                if pan:
                    pxpy = panel_rendered_to_px(pan, float(op["data_xy"][0]), float(op["data_xy"][1]))
                    if pxpy:
                        anchors_list = [{"entity": str(op.get("text", "")), "anchor_pt": [pxpy[0], pxpy[1]], "panel_id": pan["panel_id"]}]
            elif "raw_row_id" in op:
                rr = int(op["raw_row_id"])
                pid = str(op.get("panel_id", "P1"))
                pan = sg.panel_by_id.get(pid)
                for lyr in sg.layer_by_id.values():
                    btid = lyr.get("built_table")
                    loaded_b = b.load_table(btid) if btid else None
                    if not loaded_b or not pan:
                        continue
                    _, brows = loaded_b
                    for br in brows:
                        if br.get("_raw_row_id", "") == str(rr):
                            xv, yv = parse_float(br.get("x")), parse_float(br.get("y"))
                            if xv is not None and yv is not None:
                                pxpy = panel_rendered_to_px(pan, xv, yv)
                                if pxpy:
                                    anchors_list = [{"entity": str(op.get("text", f"row_{rr}")), "anchor_pt": [pxpy[0], pxpy[1]], "panel_id": pid}]
                                    break
                    if anchors_list:
                        break

            placed_boxes: list[tuple[float, float, float, float]] = []
            for idx_a, anc in enumerate(anchors_list):
                ax, ay = float(anc["anchor_pt"][0]), float(anc["anchor_pt"][1])
                lbl_txt = str(op.get("text") or anc["entity"])
                off = op.get("offset_pt")
                if off and len(off) == 2:
                    dx_c, dy_c = float(off[0]), float(off[1])
                else:
                    # Auto-pick non-overlapping callout direction away from canvas edges
                    dx_c = -22.0 if ax > 0.72 * sg.width_pt else 22.0
                    dy_c = 18.0 if ay < 0.22 * sg.height_pt else (-18.0 - (idx_a % 3) * 9.0)
                tx = max(8.0, min(sg.width_pt - 8.0, ax + dx_c))
                ty = max(12.0, min(sg.height_pt - 6.0, ay + dy_c))
                w_est = max(len(lbl_txt) * 4.8, 18.0)
                cand_b = (tx - w_est if tx < ax else tx, ty - 8.0, tx if tx < ax else tx + w_est, ty + 2.0)
                for pb in placed_boxes:
                    if _boxes_overlap(cand_b, pb, pad=2.0) > 0:
                        ty = min(sg.height_pt - 6.0, ty + 11.0)
                placed_boxes.append((cand_b[0], ty - 8.0, cand_b[2], ty + 2.0))

                cg = ET.SubElement(overlay_group, f"{{{SVG_NS}}}g", {"data-gloss-callout": "true"})
                ET.SubElement(
                    cg,
                    f"{{{SVG_NS}}}circle",
                    {"cx": f"{ax:.2f}", "cy": f"{ay:.2f}", "r": "4.60", "fill": "none", "stroke": "#D55E00", "stroke-width": "1.20"},
                )
                ET.SubElement(
                    cg,
                    f"{{{SVG_NS}}}line",
                    {"x1": f"{ax:.2f}", "y1": f"{ay:.2f}", "x2": f"{tx:.2f}", "y2": f"{ty - 2.0:.2f}", "stroke": "#444444", "stroke-width": "0.75"},
                )
                t_node = ET.SubElement(
                    cg,
                    f"{{{SVG_NS}}}text",
                    {
                        "x": f"{tx:.2f}",
                        "y": f"{ty - 3.0:.2f}",
                        "fill": "#111111",
                        "font-family": "Arial, Helvetica, sans-serif",
                        "font-size": "8.0",
                        "font-weight": "bold",
                        "text-anchor": "end" if tx < ax else "start",
                    },
                )
                t_node.text = lbl_txt

            applied_log.append({"op": kind, "n_annotated": len(anchors_list), "entities": [a["entity"] for a in anchors_list]})

        elif kind == "add_inset_zoom":
            pid = str(op.get("panel_id", "P1"))
            pan = sg.panel_by_id.get(pid)
            dbox = op.get("data_box")  # [xmin, ymin, xmax, ymax] in rendered data space
            zoom = float(op.get("zoom", 2.2))
            if pan and dbox and len(dbox) == 4:
                p_lo = panel_rendered_to_px(pan, float(dbox[0]), float(dbox[1]))
                p_hi = panel_rendered_to_px(pan, float(dbox[2]), float(dbox[3]))
                pbb = [float(v) for v in pan["bbox_pt"]]
                if p_lo and p_hi:
                    sx0, sx1 = min(p_lo[0], p_hi[0]), max(p_lo[0], p_hi[0])
                    sy0, sy1 = min(p_lo[1], p_hi[1]), max(p_lo[1], p_hi[1])
                    sw, sh = max(sx1 - sx0, 8.0), max(sy1 - sy0, 8.0)
                    iw, ih = min(sw * zoom, 0.42 * (pbb[2] - pbb[0])), min(sh * zoom, 0.42 * (pbb[3] - pbb[1]))
                    dock = str(op.get("dock", "top-right"))
                    ix0 = pbb[2] - iw - 8.0 if "right" in dock else pbb[0] + 8.0
                    iy0 = pbb[1] + 8.0 if "top" in dock else pbb[3] - ih - 8.0

                    ig = ET.SubElement(overlay_group, f"{{{SVG_NS}}}g", {"data-gloss-inset": "true"})
                    # Source window dashed rectangle
                    ET.SubElement(
                        ig,
                        f"{{{SVG_NS}}}rect",
                        {"x": f"{sx0:.2f}", "y": f"{sy0:.2f}", "width": f"{sw:.2f}", "height": f"{sh:.2f}",
                         "fill": "none", "stroke": "#555555", "stroke-width": "0.7", "stroke-dasharray": "3,2"},
                    )
                    # Connector line
                    ET.SubElement(
                        ig,
                        f"{{{SVG_NS}}}line",
                        {"x1": f"{sx1:.2f}", "y1": f"{sy0:.2f}", "x2": f"{ix0:.2f}", "y2": f"{iy0 + ih:.2f}",
                         "stroke": "#777777", "stroke-width": "0.6", "stroke-dasharray": "2,2"},
                    )
                    # Inset background frame
                    ET.SubElement(
                        ig,
                        f"{{{SVG_NS}}}rect",
                        {"x": f"{ix0:.2f}", "y": f"{iy0:.2f}", "width": f"{iw:.2f}", "height": f"{ih:.2f}",
                         "fill": "#FFFFFF", "stroke": "#333333", "stroke-width": "0.85"},
                    )
                    # Clone circle marks inside source window into inset box
                    for lid, lin in sg.lineage_by_leaf.items():
                        if lin.get("panel_id") != pid or lin.get("layer_id") is None:
                            continue
                        if sg.leaf_by_id.get(lid, {}).get("semantic_role") != "data_mark":
                            continue
                        for el in sg.els_by_leaf.get(lid, []):
                            if local_tag(el) == "circle":
                                cx_m = parse_svg_num(el.attrib.get("cx"))
                                cy_m = parse_svg_num(el.attrib.get("cy"))
                                if sx0 <= cx_m <= sx1 and sy0 <= cy_m <= sy1:
                                    nx = ix0 + (cx_m - sx0) / sw * iw
                                    ny = iy0 + (cy_m - sy0) / sh * ih
                                    cloned = copy.deepcopy(el)
                                    cloned.attrib.pop("data-gloss-el", None)
                                    cloned.attrib["cx"] = f"{nx:.2f}"
                                    cloned.attrib["cy"] = f"{ny:.2f}"
                                    ig.append(cloned)
                    applied_log.append({"op": kind, "panel_id": pid, "inset_bbox_pt": [round(ix0, 1), round(iy0, 1), round(ix0 + iw, 1), round(iy0 + ih, 1)]})

        elif kind == "avoid_label_collisions":
            res_col = _solve_label_collisions(sg)
            applied_log.append(res_col)

        else:
            warnings.append({"code": "UNRECOGNIZED_OP_SKIPPED", "op": kind})

    # Clean empty overlay container if unused
    if len(overlay_group) == 0:
        sg.root.remove(overlay_group)

    vdir = Path(out_dir).resolve() if out_dir else b.default_view_dir()
    spec_path = vdir / "specs" / f"{vid}.json"
    svg_out_path = vdir / "outputs" / f"{vid}.svg"
    receipt_out_path = vdir / "receipts" / f"{vid}.receipt.json"

    for sub in (spec_path.parent, svg_out_path.parent, receipt_out_path.parent):
        sub.mkdir(parents=True, exist_ok=True)

    # Mirror xlink:href -> modern SVG2 href on <image> elements so HTML5 inline SVGs always render raster colorbars
    xlink_href_key = "{http://www.w3.org/1999/xlink}href"
    for img_el in sg.root.iter(f"{{{SVG_NS}}}image"):
        if xlink_href_key in img_el.attrib and "href" not in img_el.attrib:
            img_el.attrib["href"] = img_el.attrib[xlink_href_key]

    # Write candidate to a staging path first; promote only if fidelity gate PASSes!
    tmp_svg = svg_out_path.with_suffix(".staging.svg")
    sg.tree.write(tmp_svg, encoding="utf-8", xml_declaration=True)

    fidelity = verify_view(
        bundle_or_path=b,
        derived_svg_path=tmp_svg,
        view_id=vid,
        operations=applied_log,
        authorized_gates=list(auth_gates),
        tol_pt=tol_pt,
        allow_label_move=True,
    )

    if not fidelity["ok"]:
        tmp_svg.unlink(missing_ok=True)
        return {
            "ok": False,
            "gate_status": "FAIL",
            "error_code": fidelity.get("error_code", "FIDELITY_CONTRACT_VIOLATION"),
            "view_id": vid,
            "violations": fidelity.get("violations") or [],
            "retry_guidance": fidelity.get("retry_guidance"),
        }

    tmp_svg.replace(svg_out_path)

    spec_doc = {
        "format": "gloss-view-spec",
        "schema_version": b.schema_version,
        "view_id": vid,
        "source_capture_id": b.capture_id,
        "profile": profile,
        "operations": operations or [],
        "resolved_operations": resolved_ops,
        "authorized_gates": sorted(auth_gates),
        "created_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
    }
    spec_path.write_text(json.dumps(spec_doc, indent=2) + "\n", encoding="utf-8")

    # Finalize signed receipt pointing at final output filename
    final_receipt = verify_view(
        bundle_or_path=b,
        derived_svg_path=svg_out_path,
        write_receipt_path=receipt_out_path,
        view_id=vid,
        operations=applied_log,
        authorized_gates=list(auth_gates),
        tol_pt=tol_pt,
        allow_label_move=True,
    )

    gate_status = "WARN" if warnings else "PASS"
    return {
        "ok": True,
        "gate_status": gate_status,
        "view_id": vid,
        "profile": profile,
        "spec_path": str(spec_path),
        "output_svg": str(svg_out_path),
        "receipt_path": str(receipt_out_path),
        "applied_operations": applied_log,
        "warnings": warnings,
        "max_affine_residual_pt": final_receipt["max_affine_residual_pt"],
        "checked_primitives": final_receipt["checked_primitives"],
    }


def replay_view(
    spec_or_path: dict[str, Any] | str | Path,
    target_bundle: GlossBundle | str | Path,
    out_dir: str | Path | None = None,
    view_id: str | None = None,
) -> dict[str, Any]:
    """Replay a declarative `.gloss.view/specs/*.json` onto an updated `.gloss/` crystal."""
    spec_doc = (
        json.loads(Path(spec_or_path).read_text(encoding="utf-8"))
        if isinstance(spec_or_path, (str, Path))
        else dict(spec_or_path)
    )
    vid = view_id or str(spec_doc.get("view_id") or "replayed-view")
    res = compile_view(
        bundle_or_path=target_bundle,
        view_id=vid,
        profile=spec_doc.get("profile"),
        operations=spec_doc.get("operations") or [],
        out_dir=out_dir,
        authorize_gates=spec_doc.get("authorized_gates") or [],
    )
    res["replayed_from_capture_id"] = spec_doc.get("source_capture_id")
    return res
