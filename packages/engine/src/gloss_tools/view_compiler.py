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

from . import _core_bridge
from .bundle import GlossBundle, load_bundle, parse_float
from .fidelity_gate import verify_view
from .scene_graph import (
    NUM_RE,
    SVG_NS,
    SemanticSceneGraph,
    apply_affine_box,
    get_style_prop,
    leader_label_end,
    leader_points,
    local_tag,
    normalize_hex,
    panel_rendered_to_px,
    parse_svg_num,
    parse_transform_matrix,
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
    "rdbu-safe": ["#2166AC", "#67A9CF", "#D1E5F0", "#F7F7F7", "#FDDBC7", "#EF8A62", "#B2182B"],
    "blues": ["#F7FBFF", "#C6DBEF", "#6BAED6", "#2171B5", "#08306B"],
    "reds": ["#FFF5F0", "#FCBBA1", "#FB6A4A", "#CB181D", "#67000D"],
}

_RICH_TOK_RE = re.compile(r"(\*\*([^*]+)\*\*|\*([^*]+)\*|\^([^^]+)\^|_([^_\s][^_]*)_)")


def _has_rich_markup(text: str) -> bool:
    return ("\n" in text) or bool(_RICH_TOK_RE.search(text))


def _set_rich_svg_text(el: ET.Element, raw_text: str, *, x_attr: str | None = None) -> None:
    """Render scientific rich text (*italic*, **bold**, ^sup^, _sub_, multiline) as standard SVG <tspan>."""
    s = str(raw_text or "")
    for ch in list(el):
        el.remove(ch)
    if not _has_rich_markup(s):
        el.text = s
        return
    el.text = None
    x_str = x_attr if x_attr is not None else str(el.attrib.get("x") or "0")
    lines = s.splitlines() or [""]
    for l_idx, line in enumerate(lines):
        tokens: list[tuple[str, str]] = []
        last = 0
        for m in _RICH_TOK_RE.finditer(line):
            if m.start() > last:
                tokens.append(("plain", line[last : m.start()]))
            if m.group(2) is not None:
                tokens.append(("bold", m.group(2)))
            elif m.group(3) is not None:
                tokens.append(("italic", m.group(3)))
            elif m.group(4) is not None:
                tokens.append(("sup", m.group(4)))
            elif m.group(5) is not None:
                tokens.append(("sub", m.group(5)))
            last = m.end()
        if last < len(line):
            tokens.append(("plain", line[last:]))
        if not tokens:
            tokens = [("plain", "")]
        pending_reset = 0.0
        for t_idx, (tkind, tval) in enumerate(tokens):
            attrs: dict[str, str] = {}
            if t_idx == 0:
                attrs["x"] = x_str
                if l_idx > 0:
                    attrs["dy"] = "1.24em"
            if tkind == "bold":
                if pending_reset != 0.0:
                    attrs["dy"] = f"{pending_reset:.2f}em"
                    pending_reset = 0.0
                attrs["font-weight"] = "700"
            elif tkind == "italic":
                if pending_reset != 0.0:
                    attrs["dy"] = f"{pending_reset:.2f}em"
                    pending_reset = 0.0
                attrs["font-style"] = "italic"
            elif tkind == "sup":
                attrs["font-size"] = "0.72em"
                attrs["dy"] = f"{pending_reset - 0.36:.2f}em"
                pending_reset = 0.36
            elif tkind == "sub":
                attrs["font-size"] = "0.72em"
                attrs["dy"] = f"{pending_reset + 0.26:.2f}em"
                pending_reset = -0.26
            else:
                if pending_reset != 0.0:
                    attrs["dy"] = f"{pending_reset:.2f}em"
                    pending_reset = 0.0
            sp = ET.SubElement(el, f"{{{SVG_NS}}}tspan", attrs)
            sp.text = tval
        if pending_reset != 0.0 and l_idx < len(lines) - 1:
            rst = ET.SubElement(el, f"{{{SVG_NS}}}tspan", {"dy": f"{pending_reset:.2f}em"})
            rst.text = ""


def _ensure_arrow_marker(svg_root: ET.Element, color: str = "#131822", side: str = "end") -> str:
    defs = svg_root.find(f"{{{SVG_NS}}}defs")
    if defs is None:
        defs = ET.Element(f"{{{SVG_NS}}}defs")
        svg_root.insert(0, defs)
    safe = re.sub(r"[^A-Za-z0-9]", "", color or "131822")
    mid = f"gloss-arr-{side}-{safe}"
    for child in defs:
        if child.attrib.get("id") == mid:
            return f"url(#{mid})"
    mk = ET.SubElement(
        defs,
        f"{{{SVG_NS}}}marker",
        {
            "id": mid,
            "viewBox": "0 0 10 10",
            "refX": "1.5" if side == "start" else "8.5",
            "refY": "5",
            "markerWidth": "6.5",
            "markerHeight": "6.5",
            "orient": "auto",
        },
    )
    ET.SubElement(
        mk,
        f"{{{SVG_NS}}}path",
        {"d": "M 9 1.5 L 1 5 L 9 8.5 z" if side == "start" else "M 1 1.5 L 9 5 L 1 8.5 z", "fill": color or "#131822"},
    )
    return f"url(#{mid})"


def _resolve_semantic_text_element(sg: SemanticSceneGraph, op: dict[str, Any]) -> str:
    """Resolve a text element by exact element_id first, then stably by (semantic_role, label_text/orig_text/entity) for v2 replay."""
    eid = str(op.get("element_id") or "")
    target_role = str(op.get("semantic_role") or "").strip()
    target_txt = str(op.get("label_text") or op.get("orig_text") or "").strip()
    target_ent = str(op.get("entity") or "").strip()

    if eid and eid in sg.el_by_id:
        # On v2 replay, guard against stale element_id accidentally pointing to a totally different text!
        el_c = sg.el_by_id[eid]
        if local_tag(el_c) == "text":
            cur_txt = "".join(el_c.itertext()).strip()
            lid_c = str(sg.el_meta_by_id.get(eid, {}).get("leaf_id") or "")
            role_c = str(sg.leaf_by_id.get(lid_c, {}).get("semantic_role") or "")
            if (not target_txt or cur_txt == target_txt) and (not target_role or role_c == target_role):
                return eid

    # Semantic fallback: match (semantic_role, label_text) first, then label_text/entity
    if target_txt or target_ent:
        for cand_id, cand_el in sg.el_by_id.items():
            if local_tag(cand_el) != "text":
                continue
            lid = str(sg.el_meta_by_id.get(cand_id, {}).get("leaf_id") or "")
            role = str(sg.leaf_by_id.get(lid, {}).get("semantic_role") or "")
            if target_role and role != target_role:
                continue
            ct = "".join(cand_el.itertext()).strip()
            if (target_txt and ct == target_txt) or (target_ent and ct == target_ent):
                return cand_id
        for cand_id, cand_el in sg.el_by_id.items():
            if local_tag(cand_el) != "text":
                continue
            ct = "".join(cand_el.itertext()).strip()
            if (target_txt and ct == target_txt) or (target_ent and ct == target_ent):
                return cand_id

    # Singleton role fallback (e.g. plot_title) when replaying edits across versions
    if target_role in ("plot_title", "plot_subtitle", "plot_caption"):
        role_cands = [
            cid
            for cid, cel in sg.el_by_id.items()
            if local_tag(cel) == "text"
            and str(sg.leaf_by_id.get(str(sg.el_meta_by_id.get(cid, {}).get("leaf_id") or ""), {}).get("semantic_role") or "") == target_role
        ]
        if len(role_cands) == 1:
            return role_cands[0]

    return eid if eid in sg.el_by_id else ""


def _normalize_aes_channel(aes_name: str | None) -> str:
    a = str(aes_name or "").strip().lower()
    if not a:
        return ""
    if re.match(r"^(colour|color)(_ggnewscale_\d+|_new.*)?$", a):
        return "colour"
    if re.match(r"^fill(_ggnewscale_\d+|_new.*)?$", a):
        return "fill"
    return a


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
        "description": "Nature single-column (89 mm), Helvetica/Arial 7pt/6pt hierarchy, clean white chrome, tabular numerals, collision-solved labels",
        "operations": [
            {"op": "set_canvas_physical_size", "width_mm": 89.0},
            {"op": "set_typography", "font_family": "Arial, Helvetica, sans-serif", "tabular_nums": True, "target_physical_pt": {
                "plot_title": 7.5, "axis_title": 7.0, "strip_label": 6.5, "axis_tick": 6.0, "guide_label": 6.0, "data_label": 6.0
            }},
            {"op": "style_chrome", "axis_stroke_width": 0.6, "grid_opacity": 0.2, "panel_bg_fill": "#FFFFFF", "minor_grid": "hide", "axis_color": "#334155"},
            {"op": "wrap_text", "roles": ["plot_title", "strip_label"], "max_chars": 34},
            {"op": "avoid_label_collisions"},
        ],
    },
    "nature-double": {
        "description": "Nature double-column (183 mm), Helvetica/Arial 8pt/7pt hierarchy, clean chrome & tabular numerals",
        "operations": [
            {"op": "set_canvas_physical_size", "width_mm": 183.0},
            {"op": "set_typography", "font_family": "Arial, Helvetica, sans-serif", "tabular_nums": True, "target_physical_pt": {
                "plot_title": 8.5, "axis_title": 7.5, "strip_label": 7.0, "axis_tick": 6.5, "guide_label": 6.5, "data_label": 6.5
            }},
            {"op": "style_chrome", "axis_stroke_width": 0.65, "grid_opacity": 0.22, "panel_bg_fill": "#FFFFFF", "minor_grid": "hide", "axis_color": "#334155"},
            {"op": "wrap_text", "roles": ["plot_title", "strip_label"], "max_chars": 52},
            {"op": "avoid_label_collisions"},
        ],
    },
    "science-col": {
        "description": "Science single-column (90 mm) crisp publication layout",
        "operations": [
            {"op": "set_canvas_physical_size", "width_mm": 90.0},
            {"op": "set_typography", "font_family": "Helvetica, Arial, sans-serif", "tabular_nums": True, "target_physical_pt": {
                "plot_title": 7.5, "axis_title": 7.0, "strip_label": 6.5, "axis_tick": 6.0, "guide_label": 6.0, "data_label": 6.0
            }},
            {"op": "style_chrome", "axis_stroke_width": 0.6, "grid_opacity": 0.15, "panel_bg_fill": "#FFFFFF", "minor_grid": "hide", "axis_color": "#334155"},
            {"op": "avoid_label_collisions"},
        ],
    },
    "pov-minimal": {
        "description": "Nature Methods Points-of-View high data-ink minimal profile: white canvas, L-axes, Okabe-Ito, direct group labels & rail callouts",
        "operations": [
            {"op": "style_chrome", "panel_bg_fill": "#FFFFFF", "frame_mode": "l_axes", "minor_grid": "hide", "axis_stroke_width": 0.65, "axis_color": "#334155", "grid_opacity": 0.16},
            {"op": "remap_palette", "aesthetic": "colour", "palette": "okabe-ito"},
            {"op": "remap_palette", "aesthetic": "fill", "palette": "okabe-ito"},
            {"op": "set_typography", "font_family": "Arial, Helvetica, sans-serif", "tabular_nums": True},
            {"op": "direct_label_groups", "align_rail": True},
            {"op": "avoid_label_collisions", "mode": "rail"},
        ],
    },
    "colorblind-safe": {
        "description": "Synchronized Okabe-Ito colorblind-safe remapping across all discrete colour/fill scales & legends",
        "operations": [
            {"op": "remap_palette", "aesthetic": "colour", "palette": "okabe-ito"},
            {"op": "remap_palette", "aesthetic": "fill", "palette": "okabe-ito"},
        ],
    },
    "slide-spotlight": {
        "description": "Keynote/group-meeting presentation theme: bold typography, enlarged marks, clean white backdrop & high contrast",
        "operations": [
            {"op": "set_typography", "font_family": "Inter, Helvetica Neue, Arial, sans-serif", "font_size_scale": 1.25, "tabular_nums": True},
            {"op": "resize_points", "scale": 1.25},
            {"op": "style_chrome", "axis_stroke_width": 1.1, "grid_opacity": 0.15, "panel_bg_fill": "#FFFFFF", "minor_grid": "hide"},
            {"op": "avoid_label_collisions"},
        ],
    },
    "grayscale-print": {
        "description": "Print-safe perceptual grayscale remapping with dual-channel dasharray & hollow-ring redundancy",
        "operations": [
            {"op": "remap_palette", "aesthetic": "colour", "palette": "grayscale"},
            {"op": "remap_palette", "aesthetic": "fill", "palette": "grayscale"},
            {"op": "encode_dual_channel", "channels": ["dasharray", "hollow_marks"]},
            {"op": "style_chrome", "axis_stroke_width": 0.75, "grid_opacity": 0.18, "panel_bg_fill": "#FFFFFF", "minor_grid": "hide"},
            {"op": "avoid_label_collisions"},
        ],
    },
    "supplement-annotated": {
        "description": "Supplementary detail variant: Okabe-Ito palette + automatic statistical outlier entity callouts",
        "operations": [
            {"op": "remap_palette", "aesthetic": "colour", "palette": "okabe-ito"},
            {"op": "annotate_outliers", "z_threshold": 1.8},
            {"op": "avoid_label_collisions", "mode": "rail"},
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


_LEADER_PROPERTIES = {"stroke": "stroke_color", "width": "stroke_width", "dash": "stroke_dasharray", "gap": "label_endpoint"}
_LEADER_DASHES = {"solid": "none", "dash": "4,2.5", "dot": "1,2"}


def _leader_editable(sg: SemanticSceneGraph, prop: str) -> bool:
    rule = sg.role_contracts.get("leader_line") or {}
    return (prop not in (rule.get("locked") or []) and prop not in (rule.get("gated") or [])
            and ("editable" not in rule or prop in rule["editable"]))


def _leader_attachment(
    anchor: tuple[float, float], box: tuple[float, float, float, float], gap: float,
) -> tuple[float, float]:
    """Intersect the last segment with the label bounds, leaving a small typographic gap."""
    cx, cy = (box[0] + box[2]) / 2, (box[1] + box[3]) / 2
    x, y = anchor[0] - cx, anchor[1] - cy
    t = min((box[2] - box[0]) / (2 * abs(x)) if x else math.inf,
            (box[3] - box[1]) / (2 * abs(y)) if y else math.inf)
    if t >= 1:
        return anchor
    t += min(gap / math.hypot(x, y), (1 - t) * 0.8)
    return cx + t * x, cy + t * y


def _style_leader(sg: SemanticSceneGraph, eid: str, style: dict[str, Any]) -> str | None:
    """Only a compiler binding may select the leader. No coordinate or visibility overrides."""
    link = sg.label_links.get(eid) or {}
    line_id = str(link.get("leader_element_id") or "")
    line = sg.el_by_id.get(line_id)
    if line is None or not leader_points(line):
        return "MISSING_LEADER"
    leaf = str(sg.el_meta_by_id.get(line_id, {}).get("leaf_id") or "")
    if line.get("data-gloss-leader") != "true" and sg.leaf_by_id.get(leaf, {}).get("semantic_role") != "leader_line":
        return "CONTRACT_LOCKED_VIOLATION"
    if not isinstance(style, dict) or not style or any(
        k not in _LEADER_PROPERTIES or not _leader_editable(sg, _LEADER_PROPERTIES[k]) for k in style
    ):
        return "CONTRACT_LOCKED_VIOLATION"
    if "stroke" in style:
        if not re.fullmatch(r"#[0-9a-fA-F]{6}", str(style["stroke"])):
            return "INVALID_LEADER_STYLE"
        set_style_prop(line, "stroke", str(style["stroke"]))
    if "dash" in style:
        dash = _LEADER_DASHES.get(str(style["dash"]))
        if not dash:
            return "INVALID_LEADER_STYLE"
        set_style_prop(line, "stroke-dasharray", dash)
    if "width" in style:
        width = parse_float(style["width"])
        if width is None or not 0.25 <= width <= 3:
            return "INVALID_LEADER_STYLE"
        set_style_prop(line, "stroke-width", f"{width:g}")
    if "gap" in style:
        gap = parse_float(style["gap"])
        if gap is None or not 0 <= gap <= 8:
            return "INVALID_LEADER_STYLE"
        link["_gap"] = gap
        if not _update_or_create_leader(sg, eid, 0, 0, new_label_bbox=_text_world_bbox(sg.el_by_id[eid])):
            return "MISSING_LEADER"
    return None


def _update_or_create_leader(
    sg: SemanticSceneGraph,
    label_eid: str,
    dx: float,
    dy: float,
    new_label_center: tuple[float, float] | None = None,
    new_label_bbox: tuple[float, float, float, float] | None = None,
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
        line = sg.el_by_id[lid_leader]
        points = leader_points(line)
        if not points or not _leader_editable(sg, "label_endpoint"):
            return False
        # Cache orientation before the first move, even if the label later crosses the mark.
        end = lk.setdefault("_label_end", leader_label_end(points, (ax, ay)))
        if new_label_bbox is not None:
            point = _leader_attachment(points[1 if end == 0 else -2], new_label_bbox, lk.get("_gap", 2.0))
        else:
            point = (points[end][0] + dx, points[end][1] + dy)
        if local_tag(line) == "line":
            suffix = "1" if end == 0 else "2"
            line.set("x" + suffix, f"{point[0]:.3f}")
            line.set("y" + suffix, f"{point[1]:.3f}")
        else:
            points[end] = point
            line.set("points", " ".join(f"{x},{y}" for x, y in points))
        return True
    elif not lid_leader and (new_label_bbox is not None or new_label_center is not None):
        if math.hypot(dx, dy) < 7.0 or not _leader_editable(sg, "label_endpoint"):
            return False
        if new_label_bbox is not None:
            end_x, end_y = _leader_attachment((ax, ay), new_label_bbox, 2.0)
        else:
            assert new_label_center is not None
            end_x, end_y = new_label_center
        if math.hypot(end_x - ax, end_y - ay) >= 3.0:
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
                    "x2": f"{end_x:.2f}",
                    "y2": f"{end_y:.2f}",
                    "stroke": "#64748B",
                    "stroke-width": "0.85",
                    "stroke-dasharray": "2.5,2",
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


def _text_world_bbox(el: ET.Element) -> tuple[float, float, float, float] | None:
    """Compute world-space bounding box of a <text> element, accounting for transform=translate/rotate."""
    local_bb = primitive_local_bbox(el, "text")
    if local_bb is None:
        return None
    tf = el.attrib.get("transform")
    if not tf:
        return local_bb
    mat = parse_transform_matrix(tf)
    return apply_affine_box(local_bb, mat)


def _ensure_desat_filter(svg_root: ET.Element, filter_id: str = "gloss-pov-desat") -> str:
    """Inject a contract-safe SVG <defs><filter> desaturation filter (preserves exact fill/stroke hex tokens)."""
    defs_tag = f"{{{SVG_NS}}}defs"
    defs_el = svg_root.find(defs_tag)
    if defs_el is None:
        defs_el = ET.Element(defs_tag)
        svg_root.insert(0, defs_el)
    for child in defs_el:
        if local_tag(child) == "filter" and child.attrib.get("id") == filter_id:
            return filter_id
    flt = ET.SubElement(defs_el, f"{{{SVG_NS}}}filter", {"id": filter_id})
    ET.SubElement(flt, f"{{{SVG_NS}}}feColorMatrix", {"type": "saturate", "values": "0.06"})
    return filter_id


def _relax_vertical_positions(ys: list[float], min_gap: float, y_lo: float, y_hi: float) -> list[float]:
    """Deterministic 1D non-overlapping vertical relaxation preserving original top-to-bottom order."""
    n = len(ys)
    if n <= 1:
        return [max(y_lo, min(y_hi, y)) for y in ys]
    order = sorted(range(n), key=lambda i: ys[i])
    pos = [max(y_lo, min(y_hi, ys[i])) for i in order]
    # Forward push-down pass + backward pull-up pass
    for _ in range(4):
        for k in range(1, n):
            if pos[k] - pos[k - 1] < min_gap:
                pos[k] = pos[k - 1] + min_gap
        if pos[-1] > y_hi:
            shift = pos[-1] - y_hi
            pos[-1] = y_hi
            for k in range(n - 2, -1, -1):
                if pos[k + 1] - pos[k] < min_gap:
                    pos[k] = pos[k + 1] - min_gap
                else:
                    pos[k] = max(y_lo, pos[k] - shift * 0.5)
        if pos[0] < y_lo:
            pos[0] = y_lo
            for k in range(1, n):
                if pos[k] - pos[k - 1] < min_gap:
                    pos[k] = min(y_hi, pos[k - 1] + min_gap)
    out = [0.0] * n
    for rank_idx, orig_idx in enumerate(order):
        out[orig_idx] = pos[rank_idx]
    return out


_DUAL_CHANNEL_DASHARRAYS: list[str] = [
    "none",
    "6,2.5",
    "2,2",
    "7,2.5,1.8,2.5",
    "10,3",
    "3,2,1,2",
]


def _solve_label_collisions(sg: SemanticSceneGraph, mode: str = "radial") -> dict[str, Any]:
    """Coordinate-aware multi-obstacle placement solver for movable data_label elements (`mode='radial'|'rail'`)."""
    am = sg.bundle.asset_map
    layer_by_id: dict[Any, dict[str, Any]] = {}
    for lyr in (am.get("ir") or {}).get("layers") or []:
        layer_by_id[lyr.get("layer_id")] = lyr
    lin_by_leaf = {str(ln.get("leaf_id") or ""): ln for ln in (am.get("lineage") or [])}

    # Group co-located `shadowtext` / `ggrepel` white halo clones sharing `(layer_id, built_row_id)`
    halo_clones: set[str] = set()
    halo_peers_by_master: dict[str, list[ET.Element]] = {}
    row_buckets: dict[tuple[Any, Any], list[tuple[str, ET.Element, tuple[float, float, float, float]]]] = {}
    for lid, lf in sg.leaf_by_id.items():
        if lf.get("semantic_role") != "data_label" or lf.get("edit_policy") == "geometry_locked":
            continue
        lin = lin_by_leaf.get(lid, {})
        for el in sg.els_by_leaf.get(lid, []):
            if local_tag(el) != "text":
                continue
            eid = el.attrib.get("data-gloss-el", "")
            em = sg.el_meta_by_id.get(eid, {})
            brid = em.get("built_row_id")
            bb = _text_world_bbox(el)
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
        if role in ("data_mark", "axis_tick", "scale_bar"):
            el = sg.el_by_id.get(eid)
            if el is not None:
                bb = _text_world_bbox(el) if local_tag(el) == "text" else primitive_local_bbox(el)
                if bb:
                    obstacles.append(bb)

    placed_labels_items: list[dict[str, Any]] = []
    has_ir_trees = bool((am.get("ir") or {}).get("trees"))
    moved_count = 0
    default_offsets = [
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
    rect_tree_offsets = [
        (0.0, 0.0),
        (0.0, -6.0),
        (0.0, 6.0),
        (8.0, 0.0),
        (8.0, -6.0),
        (8.0, 6.0),
        (16.0, -8.0),
        (16.0, 8.0),
        (24.0, 0.0),
    ]

    for lid, lf in sg.leaf_by_id.items():
        if lf.get("semantic_role") != "data_label" or lf.get("edit_policy") == "geometry_locked":
            continue
        lin = lin_by_leaf.get(lid, {})
        lyr_info = layer_by_id.get(lin.get("layer_id")) or {}
        geom_name = str(lyr_info.get("geom") or "")
        stat_name = str(lyr_info.get("stat") or "")
        if geom_name == "GeomTextRepel":
            continue
        pid = str(lin.get("panel_id") or "")
        pan = sg.panel_by_id.get(pid) or {}
        is_polar_panel = str(pan.get("coord") or "") == "CoordPolar"
        is_tree_lbl = (
            ("TreeLabel" in stat_name)
            or ("GGtree" in geom_name)
            or (has_ir_trees and geom_name in ("GeomText", "GeomLabel", ""))
        )
        pb = pan.get("bbox_pt") or [0.0, 0.0, sg.width_pt, sg.height_pt]
        pcx, pcy = 0.5 * (float(pb[0]) + float(pb[2])), 0.5 * (float(pb[1]) + float(pb[3]))
        cbox = lf.get("clip_bbox_pt") or [4.0, 4.0, sg.width_pt - 4.0, sg.height_pt - 4.0]

        for el in sg.els_by_leaf.get(lid, []):
            if local_tag(el) != "text":
                continue
            eid = el.attrib.get("data-gloss-el", "")
            if eid in halo_clones:
                continue
            em = sg.el_meta_by_id.get(eid, {})
            if em.get("clipped_out") is True:
                continue
            cur_bb = _text_world_bbox(el)
            if not cur_bb:
                continue
            placed_labels_items.append(
                {
                    "el": el,
                    "eid": eid,
                    "cur_bb": cur_bb,
                    "is_polar_panel": is_polar_panel,
                    "is_rotated": "rotate(" in el.attrib.get("transform", ""),
                    "is_tree_lbl": is_tree_lbl,
                    "pb": pb,
                    "pcx": pcx,
                    "pcy": pcy,
                    "cbox": cbox,
                }
            )

    if placed_labels_items and _core_bridge.is_rust_active():
        rs_solve = _core_bridge.solve_label_collisions_fast(
            {
                "mode": mode,
                "width_pt": float(sg.width_pt),
                "height_pt": float(sg.height_pt),
                "obstacles": [[float(v) for v in ob] for ob in obstacles],
                "labels": [
                    {
                        "eid": it["eid"],
                        "cur_bb": [float(v) for v in it["cur_bb"]],
                        "is_polar_panel": bool(it["is_polar_panel"]),
                        "is_rotated": bool(it["is_rotated"]),
                        "is_tree_lbl": bool(it["is_tree_lbl"]),
                        "pb": [float(v) for v in it["pb"]],
                        "cbox": [float(v) for v in it["cbox"]],
                    }
                    for it in placed_labels_items
                ],
            }
        )
        if rs_solve is not None:
            by_eid = {it["eid"]: it for it in placed_labels_items}
            for mv in rs_solve.get("moves") or []:
                eid = str(mv["eid"])
                it = by_eid.get(eid)
                if not it:
                    continue
                dx = float(mv["dx"])
                dy = float(mv["dy"])
                nbb = tuple(float(v) for v in mv["new_bb"])
                el = it["el"]
                _translate_primitive(el, dx, dy)
                for peer_el in halo_peers_by_master.get(eid, []):
                    _translate_primitive(peer_el, dx, dy)
                ncx = 0.5 * (nbb[0] + nbb[2])
                ncy = 0.5 * (nbb[1] + nbb[3])
                _update_or_create_leader(sg, eid, dx, dy, new_label_center=(ncx, ncy), new_label_bbox=nbb)
                moved_count += 1
            return {"op": "avoid_label_collisions", "mode": mode, "moved_labels": moved_count}

    live_bbs: list[tuple[float, float, float, float]] = [it["cur_bb"] for it in placed_labels_items]

    for idx, it in enumerate(placed_labels_items):
        el = it["el"]
        eid = it["eid"]
        cur_bb = live_bbs[idx]
        is_polar_panel = it["is_polar_panel"]
        is_rotated = it["is_rotated"]
        is_tree_lbl = it["is_tree_lbl"]
        pb = it["pb"]
        pcx, pcy = it["pcx"], it["pcy"]
        cbox = it["cbox"]

        # For tree labels (which sit immediately beside branch tips on a uniform vertical grid),
        # only collide against other labels without artificial inter-row padding, preventing spurious
        # displacements on clean rectangular phylogenies.
        obs_list = [] if is_tree_lbl else obstacles
        if is_tree_lbl and not (is_polar_panel or is_rotated):
            pad_lbl = 0.0
        elif is_polar_panel or is_rotated:
            pad_lbl = 0.8
        else:
            pad_lbl = 1.5

        other_bbs = [live_bbs[j] for j in range(len(live_bbs)) if j != idx]
        cur_pen = sum(_boxes_overlap(cur_bb, lb, pad=pad_lbl) * 4.0 for lb in other_bbs)
        cur_pen += sum(_boxes_overlap(cur_bb, ob, pad=1.0) for ob in obs_list)
        out_pen = 0.0
        if not is_tree_lbl and (cur_bb[0] < cbox[0] or cur_bb[1] < cbox[1] or cur_bb[2] > cbox[2] or cur_bb[3] > cbox[3]):
            out_pen = 500.0

        if cur_pen + out_pen <= 0.01:
            continue

        if is_polar_panel or is_rotated:
            # Outward radial + tiny tangential candidate offsets preserving rotation angle
            lcx, lcy = 0.5 * (cur_bb[0] + cur_bb[2]), 0.5 * (cur_bb[1] + cur_bb[3])
            rx, ry = lcx - pcx, lcy - pcy
            rnorm = math.hypot(rx, ry) or 1.0
            ux, uy = rx / rnorm, ry / rnorm
            tx, ty = -uy, ux
            cand_list = []
            for r_step in (6.0, 12.0, 18.0, 26.0, 36.0):
                for t_step in (0.0, 5.0, -5.0, 10.0, -10.0):
                    cand_list.append((r_step * ux + t_step * tx, r_step * uy + t_step * ty))
        elif is_tree_lbl:
            cand_list = rect_tree_offsets[1:]
        elif mode == "rail":
            # PoV Labels & Callouts: prefer crisp panel-edge vertical rail columns before radial fallback
            lcx = 0.5 * (cur_bb[0] + cur_bb[2])
            lbl_w = cur_bb[2] - cur_bb[0]
            right_rail_x = min(sg.width_pt - lbl_w - 4.0, float(pb[2]) - lbl_w - 4.0)
            left_rail_x = max(4.0, float(pb[0]) + 4.0)
            dx_right = right_rail_x - cur_bb[0]
            dx_left = left_rail_x - cur_bb[0]
            primary_dx = dx_right if lcx >= pcx else dx_left
            secondary_dx = dx_left if lcx >= pcx else dx_right
            rail_cands = [
                (primary_dx, dy) for dy in (0.0, -11.0, 11.0, -22.0, 22.0, -33.0, 33.0)
            ] + [
                (secondary_dx, dy) for dy in (0.0, -11.0, 11.0)
            ]
            cand_list = rail_cands + default_offsets[1:]
        else:
            cand_list = default_offsets[1:]

        best_dx, best_dy = 0.0, 0.0
        init_score = cur_pen + out_pen
        best_score = init_score
        best_bb = cur_bb

        for ox, oy in cand_list:
            cand = (cur_bb[0] + ox, cur_bb[1] + oy, cur_bb[2] + ox, cur_bb[3] + oy)
            score = sum(_boxes_overlap(cand, lb, pad=pad_lbl) * 4.0 for lb in other_bbs)
            score += sum(_boxes_overlap(cand, ob, pad=1.0) for ob in obs_list)
            if cand[0] < 2.0 or cand[1] < 2.0 or cand[2] > sg.width_pt - 2.0 or cand[3] > sg.height_pt - 2.0:
                score += 800.0
            elif not is_tree_lbl and (cand[0] < cbox[0] or cand[1] < cbox[1] or cand[2] > cbox[2] or cand[3] > cbox[3]):
                score += 120.0
            score += 0.04 * math.hypot(ox, oy)
            if score < best_score:
                best_score = score
                best_dx, best_dy = ox, oy
                best_bb = cand
                if score <= 1.2:
                    break

        if (abs(best_dx) > 0.1 or abs(best_dy) > 0.1) and best_score < init_score - 0.5:
            _translate_primitive(el, best_dx, best_dy)
            for peer_el in halo_peers_by_master.get(eid, []):
                _translate_primitive(peer_el, best_dx, best_dy)
            ncx = 0.5 * (best_bb[0] + best_bb[2])
            ncy = 0.5 * (best_bb[1] + best_bb[3])
            _update_or_create_leader(sg, eid, best_dx, best_dy, new_label_center=(ncx, ncy), new_label_bbox=best_bb)
            live_bbs[idx] = best_bb
            moved_count += 1

    return {"op": "avoid_label_collisions", "mode": mode, "moved_labels": moved_count}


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
        overrides = b.point_row_overrides(lyr)
        by_grp: dict[str, list[tuple[int, float]]] = {}
        for r in brows:
            yv = parse_float(r.get("y"))
            rr_s = overrides.get(r.get("_row_id", ""), r.get("_raw_row_id", ""))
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


def _polar_paths(p: dict[str, float]) -> tuple[str, str]:
    """Construct a sector and its rim in page coordinates, including full circles."""
    cx, cy = p["cx"], p["cy"]

    def arc(r: float, a: float, b: float, command: str) -> str:
        def point(angle: float) -> str:
            return f"{cx + r * math.cos(angle):.5f},{cy + r * math.sin(angle):.5f}"

        part = f" A{r:.5f} {r:.5f} 0 0 {int(b > a)} "
        return command + point(a) + part + point((a + b) / 2) + part + point(b)

    start, end = p["start"], p["end"]
    rim = arc(p["outer"], start, end, "M")
    back = arc(p["inner"], end, start, "L") if p["inner"] else f"L{cx},{cy}"
    return rim + back + "Z", rim


def _valid_polar_mark(op: dict[str, Any]) -> bool:
    p = op["polar"]
    if not isinstance(p, dict) or op.get("kind") not in ("line", "band", "arrow"):
        return False
    values = [p.get(k) for k in ("cx", "cy", "kx", "ky", "start", "end", "inner", "outer")]
    values.extend(op.get(k) for k in ("x", "y", "x2", "y2"))
    if op.get("label"):
        values.extend([op.get("labelX"), op.get("labelY")])
    if not all(type(v) in (int, float) and -1e8 < v < 1e8 for v in values):
        return False
    return 0 <= p["inner"] < p["outer"] and 0 < p["end"] - p["start"] <= math.tau + 1e-6


def _place_tree_background(sg: SemanticSceneGraph, anchor: dict[str, Any], rect: ET.Element) -> bool:
    """Insert a clade band under the branch layer so it cannot tint the sample colours."""
    eid = str(anchor.get("branch") or "")
    leaf_id = sg.el_meta_by_id.get(eid, {}).get("leaf_id")
    ref = sg.g_by_leaf.get(leaf_id, sg.el_by_id.get(eid))
    parent = next((g for g in sg.root.iter() if ref in g), None)
    if parent is None:
        return False
    rect.set("data-gloss-overlay", "true")
    rect.set("data-gloss-tree-band", str(anchor.get("key") or ""))
    set_style_prop(rect, "stroke", "none")
    set_style_prop(rect, "fill", rect.get("fill", "#1d4e89"))
    parent.insert(list(parent).index(ref), rect)
    return True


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
        if kind == "add_annotation_shape" and "treeAnchor" in op:
            anchor = op["treeAnchor"]
            # Vector coordinates belong to this capture. A new tree can
            # reuse both the node numbers and tip names in a different order.
            if not isinstance(anchor, dict) or not b.capture_id or anchor.get("captureId") != b.capture_id:
                return {
                    "ok": False,
                    "gate_status": "FAIL",
                    "error_code": "STALE_TREE_ANNOTATION",
                    "summary": "This tree annotation belongs to a different capture.",
                    "retry_guidance": "Select the fork or tip on the current tree and annotate it again.",
                }
            if "polar" in op and not _valid_polar_mark(op):
                return {
                    "ok": False, "gate_status": "FAIL", "error_code": "INVALID_TREE_ANNOTATION",
                    "summary": "The circular tree annotation has invalid radii, angles or coordinates.",
                    "retry_guidance": "Select a visible fork or track and export its annotation again.",
                }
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
            role_styles: dict[str, dict[str, Any]] = op.get("role_styles") or {}
            rot_deg = op.get("rotation")
            tabular_nums = bool(op.get("tabular_nums", False))
            italic_roles = {str(r).strip().lower() for r in (op.get("italicize_entities_by_role") or []) if str(r).strip()}
            italic_terms = {str(t).strip() for t in (op.get("italicize_terms") or []) if str(t).strip()}
            if italic_roles:
                for ent in b.asset_map.get("entities") or []:
                    erole = str(ent.get("entity_role") or ent.get("role") or "").strip().lower()
                    if erole in italic_roles:
                        tid_e = str(ent.get("table_id") or "")
                        col_e = str(ent.get("column") or "")
                        loaded_e = b.load_table(tid_e) if tid_e else None
                        if loaded_e and col_e in loaded_e[0]:
                            for row_e in loaded_e[1]:
                                val_e = str(row_e.get(col_e) or "").strip()
                                if val_e:
                                    italic_terms.add(val_e)
            n_changed = 0
            n_italicized = 0

            for eid, el in sg.el_by_id.items():
                if local_tag(el) != "text":
                    continue
                lid = str(sg.el_meta_by_id.get(eid, {}).get("leaf_id") or "")
                role = str(sg.leaf_by_id.get(lid, {}).get("semantic_role") or "")
                if roles:
                    if role not in roles:
                        continue
                elif role == "data_mark":
                    # Never resize geometric symbol glyphs drawn as <text> inside data_mark leaves
                    # (e.g., survminer censoring '+' ticks, ComplexHeatmap cell_fun '*' stars).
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
                if tabular_nums and role in ("axis_tick", "guide_label", "data_label"):
                    set_style_prop(el, "font-variant-numeric", "tabular-nums")
                if italic_terms:
                    txt_v = "".join(el.itertext()).strip()
                    if txt_v in italic_terms:
                        set_style_prop(el, "font-style", "italic")
                        n_italicized += 1
                if rot_deg is not None:
                    em = sg.el_meta_by_id.get(eid, {})
                    ax = em.get("anchor_x") if em.get("anchor_x") is not None else parse_svg_num(el.attrib.get("x"))
                    ay = em.get("anchor_y") if em.get("anchor_y") is not None else parse_svg_num(el.attrib.get("y"))
                    el.attrib["x"] = "0"
                    el.attrib["y"] = "0"
                    el.attrib["transform"] = f"translate({float(ax):.2f},{float(ay):.2f}) rotate({float(rot_deg):.1f})"
                    if float(rot_deg) < 0:
                        set_style_prop(el, "text-anchor", "end")
                r_ov = role_styles.get(role)
                if isinstance(r_ov, dict) and r_ov:
                    if r_ov.get("fontSize") is not None:
                        set_style_prop(el, "font-size", f"{float(r_ov['fontSize']):.2f}px")
                        el.attrib.pop("textLength", None)
                        el.attrib.pop("lengthAdjust", None)
                    if r_ov.get("fontWeight"):
                        set_style_prop(el, "font-weight", str(r_ov["fontWeight"]))
                    if r_ov.get("fontStyle"):
                        set_style_prop(el, "font-style", str(r_ov["fontStyle"]))
                    if r_ov.get("fontFamily"):
                        set_style_prop(el, "font-family", str(r_ov["fontFamily"]))
                    if r_ov.get("fill"):
                        set_style_prop(el, "fill", str(r_ov["fill"]))
                    if r_ov.get("rotation") is not None and abs(float(r_ov["rotation"])) > 0.1:
                        rdeg = float(r_ov["rotation"])
                        em_r = sg.el_meta_by_id.get(eid, {})
                        ax_r = em_r.get("anchor_x") if em_r.get("anchor_x") is not None else parse_svg_num(el.attrib.get("x"))
                        ay_r = em_r.get("anchor_y") if em_r.get("anchor_y") is not None else parse_svg_num(el.attrib.get("y"))
                        prev_tf = el.attrib.get("transform", "").strip()
                        el.attrib["transform"] = f"rotate({rdeg:.1f},{float(ax_r):.2f},{float(ay_r):.2f}) {prev_tf}".strip()
                        if role == "axis_tick" and rdeg < -5:
                            set_style_prop(el, "text-anchor", "end")
                n_changed += 1
            applied_log.append({"op": kind, "n_changed": n_changed, "n_italicized": n_italicized})

        elif kind == "style_chrome":
            ax_sw = op.get("axis_stroke_width")
            grid_op = op.get("grid_opacity")
            panel_bg_fill = op.get("panel_bg_fill")
            minor_grid = str(op.get("minor_grid") or "keep").lower()
            major_grid = str(op.get("major_grid") or "keep").lower()
            frame_mode = str(op.get("frame_mode") or "keep").lower()
            axis_color = op.get("axis_color")
            tick_color = op.get("tick_color")

            panels_with_axis_lines = {
                str(lf.get("panel_id") or "")
                for lf in sg.leaf_by_id.values()
                if lf.get("semantic_role") == "axis_line"
            }
            n_bg_cleaned = 0
            n_minor_hidden = 0
            n_l_axes = 0

            for lid, lf in sg.leaf_by_id.items():
                role = str(lf.get("semantic_role") or "")
                slot_name = str(lf.get("layout_slot") or lf.get("grob_path") or "").lower()
                if role in ("panel_bg", "panel_background") and panel_bg_fill:
                    eff_bg = "none" if str(panel_bg_fill).lower() == "transparent" else str(panel_bg_fill)
                    for el in sg.els_by_leaf.get(lid, []):
                        if local_tag(el) == "rect":
                            set_style_prop(el, "fill", eff_bg)
                            n_bg_cleaned += 1
                elif role == "panel_frame":
                    for el in sg.els_by_leaf.get(lid, []):
                        if ax_sw is not None:
                            set_style_prop(el, "stroke-width", f"{float(ax_sw):.2f}")
                        if axis_color and frame_mode == "keep":
                            set_style_prop(el, "stroke", str(axis_color))
                        if local_tag(el) == "rect":
                            if panel_bg_fill and normalize_hex(get_style_prop(el, "fill")):
                                set_style_prop(el, "fill", str(panel_bg_fill))
                                n_bg_cleaned += 1
                            if frame_mode in ("l_axes", "minimal"):
                                # Preserve <rect> geometry for fidelity_gate affine fitting while visually hiding top/right box borders
                                set_style_prop(el, "stroke-opacity", "0")
                                if frame_mode == "l_axes" and str(lf.get("panel_id") or "") not in panels_with_axis_lines:
                                    rbb = primitive_local_bbox(el, "rect")
                                    if rbb:
                                        x0, y0, x1, y1 = rbb
                                        st_col = str(axis_color or "#334155")
                                        st_w = f"{float(ax_sw or 0.65):.2f}"
                                        l_grp = ET.SubElement(overlay_group, f"{{{SVG_NS}}}g", {"data-gloss-l-axes": "true"})
                                        ET.SubElement(
                                            l_grp,
                                            f"{{{SVG_NS}}}line",
                                            {"x1": f"{x0:.2f}", "y1": f"{y0:.2f}", "x2": f"{x0:.2f}", "y2": f"{y1:.2f}", "stroke": st_col, "stroke-width": st_w},
                                        )
                                        ET.SubElement(
                                            l_grp,
                                            f"{{{SVG_NS}}}line",
                                            {"x1": f"{x0:.2f}", "y1": f"{y1:.2f}", "x2": f"{x1:.2f}", "y2": f"{y1:.2f}", "stroke": st_col, "stroke-width": st_w},
                                        )
                                        n_l_axes += 1
                elif role == "axis_line":
                    for el in sg.els_by_leaf.get(lid, []):
                        if ax_sw is not None:
                            set_style_prop(el, "stroke-width", f"{float(ax_sw):.2f}")
                        if axis_color:
                            set_style_prop(el, "stroke", str(axis_color))
                elif role == "axis_tick":
                    for el in sg.els_by_leaf.get(lid, []):
                        tg_t = local_tag(el)
                        if tg_t in ("line", "polyline", "path") and axis_color:
                            set_style_prop(el, "stroke", str(axis_color))
                        elif tg_t == "text" and tick_color:
                            set_style_prop(el, "fill", str(tick_color))
                elif role == "panel_grid":
                    gnode = sg.g_by_leaf.get(lid)
                    els_g = sg.els_by_leaf.get(lid, [])
                    is_minor_leaf = "minor" in slot_name
                    if major_grid == "hide":
                        if gnode is not None:
                            gnode.attrib["opacity"] = "0.00"
                        for el in els_g:
                            set_style_prop(el, "stroke-opacity", "0")
                            n_minor_hidden += 1
                    elif minor_grid == "hide" and is_minor_leaf:
                        if gnode is not None:
                            gnode.attrib["opacity"] = "0.00"
                        for el in els_g:
                            set_style_prop(el, "stroke-opacity", "0")
                            n_minor_hidden += 1
                    else:
                        if minor_grid == "hide" and els_g:
                            # Heuristic for combined grid leaves: hide thinner secondary grid strokes while preserving DOM count
                            sws = [parse_svg_num(get_style_prop(e, "stroke-width"), 0.5) for e in els_g]
                            if sws and max(sws) > min(sws) * 1.25:
                                thresh = 0.5 * (max(sws) + min(sws))
                                for el, sw_v in zip(els_g, sws):
                                    if sw_v < thresh:
                                        set_style_prop(el, "stroke-opacity", "0")
                                        n_minor_hidden += 1
                        if grid_op is not None and gnode is not None:
                            gnode.attrib["opacity"] = f"{float(grid_op):.2f}"
            applied_log.append(
                {
                    "op": kind,
                    "frame_mode": frame_mode,
                    "minor_grid": minor_grid,
                    "n_bg_cleaned": n_bg_cleaned,
                    "n_minor_hidden": n_minor_hidden,
                    "n_l_axes_added": n_l_axes,
                }
            )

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

            target_ch = _normalize_aes_channel(target_aes) if target_aes else ""
            matched_scales: list[dict[str, Any]] = []
            for sc in (b.asset_map.get("ir") or {}).get("scales") or []:
                if sc.get("aesthetic") in ("x", "y"):
                    continue
                if target_sid and sc.get("scale_id") == target_sid:
                    matched_scales.append(sc)
                elif target_skey and sc.get("semantic_key") == target_skey:
                    matched_scales.append(sc)
                elif not target_sid and not target_skey:
                    sc_ch = _normalize_aes_channel(sc.get("channel") or sc.get("aesthetic"))
                    if not target_ch or sc_ch == target_ch:
                        matched_scales.append(sc)

            n_data_upd = 0
            n_guide_upd = 0
            any_tokens_in_bundle = any(
                bool(em.get("color_token") or em.get("fill_token"))
                for em in sg.el_meta_by_id.values()
            )
            discrete_scale_idx = 0
            discrete_sig_offset: dict[tuple[str, tuple[str, ...]], int] = {}

            for sc in matched_scales:
                sid = str(sc.get("scale_id") or "")
                stype = sc.get("scale_type")
                sc_ch = _normalize_aes_channel(sc.get("channel") or sc.get("aesthetic"))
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
                    dom_sig = (
                        str(sc.get("field") or sc.get("name") or "").strip().lower(),
                        tuple(str(m.get("domain", "")) for m in entries_m),
                    )
                    if dom_sig in discrete_sig_offset:
                        pal_offset = discrete_sig_offset[dom_sig]
                    else:
                        pal_offset = (discrete_scale_idx * 2) % max(len(pal_colors), 1) if pal_colors else 0
                        discrete_sig_offset[dom_sig] = pal_offset
                        discrete_scale_idx += 1
                    for idx_m, m in enumerate(entries_m):
                        dom = str(m.get("domain", ""))
                        lbl = str(m.get("label", dom))
                        old_h = normalize_hex(str(m.get("value", "")))
                        new_h = explicit_map.get(dom) or explicit_map.get(lbl)
                        if not new_h and pal_colors:
                            new_h = pal_colors[(pal_offset + idx_m) % len(pal_colors)]
                        if new_h and dom:
                            if sid:
                                token_to_hex[f"{sid}::{dom}"] = new_h
                            if old_h:
                                old_to_new[old_h] = new_h

                    # Update tokenized elements (data marks AND guide swatches!)
                    # Require at least one non-guide data element token before skipping scoped fallback.
                    has_any_token = any(
                        sg.leaf_by_id.get(str(em.get("leaf_id") or ""), {}).get("semantic_role") != "guide_key"
                        and (
                            (em.get("color_token") or "").startswith(f"{sid}::")
                            or (em.get("fill_token") or "").startswith(f"{sid}::")
                        )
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
                        # Scoped fallback: restrict to layers whose scale_refs bind this scale_id (or all layers on legacy bundles)
                        bound_lids = {
                            lid
                            for lid, lin in sg.lineage_by_leaf.items()
                            if lin.get("layer_id") is not None
                            and (
                                not any_tokens_in_bundle
                                or sid in (sg.layer_by_id.get(int(lin["layer_id"]), {}).get("scale_refs") or {}).values()
                            )
                        }
                        for lid in bound_lids:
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
                    want_rev = bool(op["reverse"]) if "reverse" in op and op["reverse"] is not None else is_pval_log
                    if pal_name == "okabe-ito":
                        base_r = PALETTES["puor-safe"] if is_diverging else PALETTES["cividis"]
                        eff_ramp = list(reversed(base_r)) if want_rev else list(base_r)
                    else:
                        eff_ramp = list(reversed(pal_colors)) if want_rev else list(pal_colors)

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

                    # 1. Recolor continuous data marks strictly bound to this scale (never hijack unmapped or other-scale marks!)
                    aes_prop = "fill" if sc_ch == "fill" else "stroke"
                    cont_tok = f"{sid}::continuous"
                    has_cont_token = any(
                        em.get("fill_token") == cont_tok or em.get("color_token") == cont_tok
                        for em in sg.el_meta_by_id.values()
                    )
                    bound_cont_lids = {
                        lid
                        for lid, lin in sg.lineage_by_leaf.items()
                        if lin.get("layer_id") is not None
                        and sid in (sg.layer_by_id.get(int(lin["layer_id"]), {}).get("scale_refs") or {}).values()
                    }
                    if len(orig_stops) >= 2:
                        for eid, em in sg.el_meta_by_id.items():
                            lid_e = str(em.get("leaf_id") or "")
                            if sg.leaf_by_id.get(lid_e, {}).get("semantic_role") != "data_mark":
                                continue
                            ftok = str(em.get("fill_token") or "")
                            ctok = str(em.get("color_token") or "")
                            token_match = (ftok == cont_tok) or (ctok == cont_tok)
                            legacy_layer_match = (
                                not has_cont_token
                                and not ftok
                                and not ctok
                                and (lid_e in bound_cont_lids or (not any_tokens_in_bundle and not bound_cont_lids))
                            )
                            if token_match or legacy_layer_match:
                                el = sg.el_by_id.get(eid)
                                if el is None:
                                    continue
                                cur_h = normalize_hex(get_style_prop(el, aes_prop))
                                if not cur_h and aes_prop == "stroke":
                                    cur_h = normalize_hex(get_style_prop(el, "fill"))
                                if not cur_h:
                                    continue
                                t_proj = _project_hex_along_stops(cur_h, orig_stops)
                                if t_proj is not None:
                                    new_hex = _interp_hex_ramp(eff_ramp, t_proj)
                                    if aes_prop == "fill":
                                        set_style_prop(el, "fill", new_hex)
                                    else:
                                        cur_stroke = normalize_hex(get_style_prop(el, "stroke"))
                                        cur_fill = normalize_hex(get_style_prop(el, "fill"))
                                        if cur_stroke:
                                            set_style_prop(el, "stroke", new_hex)
                                        # Solid circles mapped via `colour` (e.g. geom_nodepoint) carry identical fill & stroke
                                        if cur_fill and not ftok and (not cur_stroke or cur_fill == cur_stroke):
                                            set_style_prop(el, "fill", new_hex)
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
            raw_eid = str(op.get("element_id") or "")
            dx = float(op.get("dx", 0.0))
            dy = float(op.get("dy", 0.0))
            has_sem_sel = bool(op.get("label_text") or op.get("semantic_role") or op.get("entity"))
            eid = _resolve_semantic_text_element(sg, op)
            if not eid:
                if has_sem_sel:
                    warnings.append({"code": "UNMATCHED_SEMANTIC_TEXT_REPLAY", "op": kind, "label_text": op.get("label_text"), "semantic_role": op.get("semantic_role")})
                    continue
                return {
                    "ok": False,
                    "gate_status": "FAIL",
                    "error_code": "UNKNOWN_ELEMENT_ID",
                    "summary": f"translate_label could not find element '{raw_eid}'.",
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
            orig_bb = _text_world_bbox(el)
            _translate_primitive(el, dx, dy)
            # Co-move any sibling shadowtext halo clones sharing (layer_id, built_row_id) within 4.5 pt
            t_brid = em.get("built_row_id")
            t_layer = sg.lineage_by_leaf.get(lid, {}).get("layer_id")
            if t_brid is not None and orig_bb is not None:
                mcx = 0.5 * (orig_bb[0] + orig_bb[2])
                mcy = 0.5 * (orig_bb[1] + orig_bb[3])
                for cand_id, cand_em in sg.el_meta_by_id.items():
                    if cand_id == eid or cand_em.get("built_row_id") != t_brid:
                        continue
                    c_lid = str(cand_em.get("leaf_id") or "")
                    if sg.lineage_by_leaf.get(c_lid, {}).get("layer_id") != t_layer:
                        continue
                    cand_el = sg.el_by_id.get(cand_id)
                    if cand_el is None or local_tag(cand_el) != "text":
                        continue
                    c_bb = _text_world_bbox(cand_el)
                    if c_bb is not None:
                        ccx, ccy = 0.5 * (c_bb[0] + c_bb[2]), 0.5 * (c_bb[1] + c_bb[3])
                        if math.hypot(ccx - mcx, ccy - mcy) < 4.5:
                            _translate_primitive(cand_el, dx, dy)
            bb = _text_world_bbox(el)
            ldr_upd = _update_or_create_leader(sg, eid, dx, dy, new_label_bbox=bb)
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

            hide_guide = bool(op.get("hidden", False))
            for lid in target_lids:
                gnode = sg.g_by_leaf.get(str(lid))
                if gnode is not None:
                    if hide_guide:
                        set_style_prop(gnode, "display", "none")
                    elif abs(dx) > 1e-4 or abs(dy) > 1e-4:
                        prev = gnode.attrib.get("transform", "").strip()
                        gnode.attrib["transform"] = f"translate({dx:.2f},{dy:.2f}) {prev}".strip()
            applied_log.append({"op": kind, "n_leaves": len(target_lids), "dx": round(dx, 2), "dy": round(dy, 2), "hidden": hide_guide})

        elif kind in ("spotlight_entities", "spotlight_groups"):
            bg_mode = str(op.get("background_mode") or "desaturate").lower()
            dim_op = float(op.get("dim_opacity", 0.42 if bg_mode == "desaturate" else 0.22))
            desat_id = _ensure_desat_filter(sg.root) if bg_mode == "desaturate" else None

            if kind == "spotlight_groups":
                target_groups = {str(v) for v in (op.get("groups") or []) if str(v).strip()}
                target_sid = op.get("scale_id")
                hit_eids: set[str] = set()
                hit_lids: set[str] = set()
                for eid, em in sg.el_meta_by_id.items():
                    lid = str(em.get("leaf_id") or "")
                    if sg.leaf_by_id.get(lid, {}).get("semantic_role") != "data_mark":
                        continue
                    toks = [str(em.get("color_token") or ""), str(em.get("fill_token") or "")]
                    matched = False
                    for tok in toks:
                        if "::" not in tok:
                            continue
                        sid_t, dom_t = tok.split("::", 1)
                        if target_sid and sid_t != str(target_sid):
                            continue
                        if dom_t in target_groups:
                            matched = True
                            break
                    if matched:
                        hit_eids.add(str(eid))
                        hit_lids.add(lid)
                for lid in hit_lids:
                    gnode = sg.g_by_leaf.get(lid)
                    promote: list[ET.Element] = []
                    for el in sg.els_by_leaf.get(lid, []):
                        eid = str(el.attrib.get("data-gloss-el") or "")
                        if eid not in hit_eids:
                            set_style_prop(el, "opacity", f"{dim_op:.2f}")
                            if desat_id:
                                el.attrib["filter"] = f"url(#{desat_id})"
                        elif gnode is not None and el in list(gnode):
                            promote.append(el)
                    for pel in promote:
                        gnode.remove(pel)
                        gnode.append(pel)
                applied_log.append(
                    {
                        "op": kind,
                        "groups": sorted(target_groups),
                        "background_mode": bg_mode,
                        "matched_marks": len(hit_eids),
                    }
                )
                continue

            ent_vals = [str(v) for v in (op.get("entities") or [])]
            mrca_vals = [str(v) for v in (op.get("mrca_entities") or [])]
            clade_sha = op.get("clade_sha256")
            tnid = op.get("tree_node_id")
            resolved_clade_info: dict[str, Any] | None = None
            if mrca_vals or clade_sha or tnid:
                from .focus import _resolve_tree_clade

                tr_m, nd_m = _resolve_tree_clade(
                    (b.asset_map.get("ir") or {}).get("trees") or [],
                    tree_id=op.get("tree_id"),
                    tree_node_id=str(tnid) if tnid is not None else None,
                    mrca_entities=mrca_vals or None,
                    clade_sha256=str(clade_sha) if clade_sha else None,
                )
                if tr_m and nd_m:
                    clade_mems = [str(m) for m in (nd_m.get("member_labels") or []) if str(m).strip()]
                    ent_vals = list(dict.fromkeys(ent_vals + clade_mems))
                    resolved_clade_info = {
                        "tree_id": tr_m.get("tree_id"),
                        "node_id": nd_m.get("node_id"),
                        "clade_sha256": nd_m.get("clade_sha256"),
                        "n_members": len(clade_mems),
                    }
            anchors = sg.resolve_entity_anchors(ent_vals, entity_role=op.get("entity_role"))
            if (ent_vals or mrca_vals or clade_sha or tnid) and not anchors:
                warnings.append(
                    {
                        "code": "UNMATCHED_SPOTLIGHT_ENTITIES",
                        "requested_entities": ent_vals[:20],
                        "mrca_entities": mrca_vals,
                        "tree_node_id": tnid,
                        "message": "spotlight_entities matched 0 rendered marks in target bundle.",
                    }
                )
            hit_eids = {a["element_id"] for a in anchors if a.get("element_id")}
            hit_lids = {a["leaf_id"] for a in anchors if a.get("leaf_id") and a.get("element_id")}
            for lid in hit_lids:
                gnode = sg.g_by_leaf.get(str(lid))
                promote_els: list[ET.Element] = []
                for el in sg.els_by_leaf.get(str(lid), []):
                    eid = el.attrib.get("data-gloss-el")
                    if eid not in hit_eids:
                        set_style_prop(el, "opacity", f"{dim_op:.2f}")
                        if desat_id:
                            el.attrib["filter"] = f"url(#{desat_id})"
                    elif gnode is not None and el in list(gnode):
                        promote_els.append(el)
                for pel in promote_els:
                    gnode.remove(pel)
                    gnode.append(pel)
            for a in anchors:
                sband = a.get("slice_band_pt")
                if sband and len(sband) == 4:
                    bx0, by0, bx1, by1 = [float(v) for v in sband]
                    ET.SubElement(
                        overlay_group,
                        f"{{{SVG_NS}}}rect",
                        {
                            "x": f"{bx0:.2f}",
                            "y": f"{by0:.2f}",
                            "width": f"{max(1.5, bx1 - bx0):.2f}",
                            "height": f"{max(1.5, by1 - by0):.2f}",
                            "fill": "#D55E00",
                            "fill-opacity": "0.14",
                            "stroke": "#D55E00",
                            "stroke-width": "1.20",
                        },
                    )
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
            log_ent: dict[str, Any] = {
                "op": kind,
                "background_mode": bg_mode,
                "matched_entities": [a["entity"] for a in anchors],
            }
            if resolved_clade_info:
                log_ent["resolved_clade"] = resolved_clade_info
            applied_log.append(log_ent)

        elif kind == "encode_dual_channel":
            channels = [str(c).strip().lower() for c in (op.get("channels") or ["dasharray", "hollow_marks"])]
            target_sid = op.get("scale_id")
            sw_ring = float(op.get("stroke_width", 1.2))
            ir_scales = (b.asset_map.get("ir") or {}).get("scales") or []
            ir_guides = ((b.asset_map.get("ir") or {}).get("guides") or {}).get("entries") or []

            # Build deterministic level index per discrete colour/fill scale
            level_idx_by_tok: dict[str, int] = {}
            for sc in ir_scales:
                sid = str(sc.get("scale_id") or "")
                if target_sid and sid != str(target_sid):
                    continue
                if str(sc.get("scale_type") or "").lower() != "discrete":
                    continue
                aes = _normalize_aes_channel(sc.get("aesthetic"))
                if aes not in ("colour", "fill"):
                    continue
                for idx_l, mp in enumerate(sc.get("map") or []):
                    dom = str(mp.get("domain") or "")
                    if dom:
                        level_idx_by_tok[f"{sid}::{dom}"] = idx_l

            n_dashed = 0
            n_hollow = 0
            n_guide_synced = 0
            hollow_tokens: set[str] = set()
            dashed_tokens: dict[str, str] = {}

            for eid, em in sg.el_meta_by_id.items():
                lid = str(em.get("leaf_id") or "")
                if sg.leaf_by_id.get(lid, {}).get("semantic_role") != "data_mark":
                    continue
                el = sg.el_by_id.get(eid)
                if el is None:
                    continue
                tg = local_tag(el)
                tok = str(em.get("color_token") or em.get("fill_token") or "")
                if target_sid and tok and not tok.startswith(f"{target_sid}::"):
                    continue

                if "dasharray" in channels and tg in ("path", "polyline", "line") and tok in level_idx_by_tok:
                    dash = _DUAL_CHANNEL_DASHARRAYS[level_idx_by_tok[tok] % len(_DUAL_CHANNEL_DASHARRAYS)]
                    set_style_prop(el, "stroke-dasharray", dash)
                    dashed_tokens[tok] = dash
                    n_dashed += 1

                if "hollow_marks" in channels and tg == "circle":
                    cur_col = normalize_hex(get_style_prop(el, "stroke")) or normalize_hex(get_style_prop(el, "fill"))
                    if cur_col:
                        set_style_prop(el, "fill", "none")
                        set_style_prop(el, "stroke", cur_col)
                        set_style_prop(el, "stroke-width", f"{sw_ring:.2f}")
                        if tok:
                            hollow_tokens.add(tok)
                        n_hollow += 1

            # Synchronize legend swatches atomically with dual-channel marks
            for gent in ir_guides:
                if gent.get("kind") != "legend":
                    continue
                sids = gent.get("scale_ids") or ([gent.get("scale_id")] if gent.get("scale_id") else [])
                for sid in sids:
                    for item in gent.get("items") or []:
                        dom = str(item.get("domain") or "")
                        tok = f"{sid}::{dom}"
                        for sw_id in item.get("swatch_elements") or []:
                            sw_el = sg.el_by_id.get(str(sw_id))
                            if sw_el is None:
                                continue
                            sw_tg = local_tag(sw_el)
                            if tok in dashed_tokens and sw_tg in ("line", "polyline", "path"):
                                set_style_prop(sw_el, "stroke-dasharray", dashed_tokens[tok])
                                n_guide_synced += 1
                            if tok in hollow_tokens and sw_tg == "circle":
                                sw_col = normalize_hex(get_style_prop(sw_el, "stroke")) or normalize_hex(get_style_prop(sw_el, "fill"))
                                if sw_col:
                                    set_style_prop(sw_el, "fill", "none")
                                    set_style_prop(sw_el, "stroke", sw_col)
                                    set_style_prop(sw_el, "stroke-width", f"{sw_ring:.2f}")
                                    n_guide_synced += 1

            applied_log.append(
                {
                    "op": kind,
                    "channels": channels,
                    "n_dashed_marks": n_dashed,
                    "n_hollow_marks": n_hollow,
                    "n_guide_swatches_synced": n_guide_synced,
                }
            )

        elif kind == "direct_label_groups":
            target_sid = op.get("scale_id")
            anchor_strategy = str(op.get("anchor_strategy") or "auto").lower()
            align_rail = bool(op.get("align_rail", True))
            lbl_fs = float(op.get("font_size", 8.5))
            hide_guide = bool(op.get("hide_redundant_guide", False))
            ir_scales = (b.asset_map.get("ir") or {}).get("scales") or []

            chosen_scale: dict[str, Any] | None = None
            for sc in ir_scales:
                if str(sc.get("scale_type") or "").lower() != "discrete":
                    continue
                aes = _normalize_aes_channel(sc.get("aesthetic"))
                if aes not in ("colour", "fill"):
                    continue
                if target_sid and str(sc.get("scale_id") or "") != str(target_sid):
                    continue
                mp = sc.get("map") or []
                if 2 <= len(mp) <= 6:
                    chosen_scale = sc
                    break

            n_direct_labels = 0
            labeled_domains: list[str] = []
            if chosen_scale is not None:
                csid = str(chosen_scale.get("scale_id") or "")
                dom_labels = {
                    str(m.get("domain") or ""): str(m.get("label") or m.get("domain") or "")
                    for m in (chosen_scale.get("map") or [])
                    if str(m.get("domain") or "")
                }
                dom_fallback_hex = {
                    str(m.get("domain") or ""): normalize_hex(str(m.get("value") or "")) or "#334155"
                    for m in (chosen_scale.get("map") or [])
                    if str(m.get("domain") or "")
                }
                lin_by_leaf = {str(ln.get("leaf_id") or ""): ln for ln in (b.asset_map.get("lineage") or [])}

                # Group rendered mark geometry & live rendered color by (panel_id, domain)
                grp_pts: dict[tuple[str, str], list[tuple[float, float, str, str]]] = {}
                for eid, em in sg.el_meta_by_id.items():
                    lid = str(em.get("leaf_id") or "")
                    if sg.leaf_by_id.get(lid, {}).get("semantic_role") != "data_mark":
                        continue
                    tok = None
                    for cand_tok in (em.get("color_token"), em.get("fill_token")):
                        if cand_tok and str(cand_tok).startswith(f"{csid}::"):
                            tok = str(cand_tok)
                            break
                    if not tok:
                        continue
                    dom = tok.split("::", 1)[1]
                    if dom not in dom_labels:
                        continue
                    el = sg.el_by_id.get(eid)
                    if el is None:
                        continue
                    tg = local_tag(el)
                    bb = primitive_local_bbox(el, tg)
                    if not bb:
                        continue
                    live_hex = normalize_hex(get_style_prop(el, "stroke")) or normalize_hex(get_style_prop(el, "fill")) or dom_fallback_hex.get(dom, "#334155")
                    pid = str(lin_by_leaf.get(lid, {}).get("panel_id") or (next(iter(sg.panel_by_id.keys()), "P1")))
                    if tg in ("path", "polyline", "line") and anchor_strategy in ("auto", "line_end"):
                        ax, ay = bb[2], 0.5 * (bb[1] + bb[3])
                    else:
                        ax, ay = 0.5 * (bb[0] + bb[2]), 0.5 * (bb[1] + bb[3])
                    grp_pts.setdefault((pid, dom), []).append((ax, ay, tg, live_hex))

                by_panel: dict[str, list[dict[str, Any]]] = {}
                for (pid, dom), pts in grp_pts.items():
                    if not pts:
                        continue
                    is_line_grp = any(p[2] in ("path", "polyline", "line") for p in pts)
                    if is_line_grp and anchor_strategy in ("auto", "line_end"):
                        best_p = max(pts, key=lambda p: p[0])
                        ax, ay = best_p[0], best_p[1]
                    else:
                        xs = sorted(p[0] for p in pts)
                        ys = sorted(p[1] for p in pts)
                        ax = xs[len(xs) // 2]
                        ay = ys[len(ys) // 2]
                    by_panel.setdefault(pid, []).append(
                        {
                            "domain": dom,
                            "label": dom_labels[dom],
                            "anchor": (ax, ay),
                            "color": pts[0][3],
                        }
                    )

                if by_panel:
                    dl_grp = ET.SubElement(
                        overlay_group,
                        f"{{{SVG_NS}}}g",
                        {"data-gloss-direct-labels": "true", "data-gloss-scale-id": csid},
                    )
                    for pid, items in by_panel.items():
                        pan = sg.panel_by_id.get(pid) or {}
                        pb = pan.get("bbox_pt") or [20.0, 20.0, sg.width_pt - 20.0, sg.height_pt - 20.0]
                        px0, py0, px1, py1 = [float(v) for v in pb]
                        raw_ys = [it["anchor"][1] for it in items]
                        relaxed_ys = _relax_vertical_positions(
                            raw_ys,
                            min_gap=max(11.0, lbl_fs * 1.4),
                            y_lo=py0 + lbl_fs + 2.0,
                            y_hi=py1 - 4.0,
                        )
                        # Place rail inside right edge if canvas margin is narrow, else just outside panel right edge
                        outside_room = sg.width_pt - px1
                        use_inside_right = outside_room < 44.0
                        rail_x = (px1 - 5.0) if use_inside_right else (px1 + 6.0)
                        t_anchor = "end" if use_inside_right else "start"

                        for it, ly in zip(items, relaxed_ys):
                            ax, ay = it["anchor"]
                            lx = rail_x if align_rail else min(px1 - 4.0, ax + 6.0)
                            # Subtle non-obtrusive leader line connecting cluster/endpoint to direct label
                            if math.hypot(lx - ax, ly - ay) >= 8.0:
                                ET.SubElement(
                                    dl_grp,
                                    f"{{{SVG_NS}}}line",
                                    {
                                        "x1": f"{ax:.2f}",
                                        "y1": f"{ay:.2f}",
                                        "x2": f"{(lx - 3.0 if use_inside_right else lx - 2.0):.2f}",
                                        "y2": f"{ly - 2.5:.2f}",
                                        "stroke": it["color"],
                                        "stroke-width": "0.65",
                                        "stroke-opacity": "0.55",
                                        "stroke-dasharray": "2,1.5",
                                    },
                                )
                            txt_el = ET.SubElement(
                                dl_grp,
                                f"{{{SVG_NS}}}text",
                                {
                                    "x": f"{lx:.2f}",
                                    "y": f"{ly:.2f}",
                                    "text-anchor": t_anchor if align_rail else "start",
                                    "style": (
                                        f"font-family: Arial, Helvetica, sans-serif; font-size: {lbl_fs:.1f}px; "
                                        f"font-weight: 700; fill: {it['color']}; paint-order: stroke; "
                                        "stroke: #FFFFFF; stroke-width: 2.2px; stroke-linejoin: round;"
                                    ),
                                },
                            )
                            txt_el.text = it["label"]
                            n_direct_labels += 1
                            if it["domain"] not in labeled_domains:
                                labeled_domains.append(it["domain"])

                    if hide_guide and n_direct_labels > 0:
                        for gent in ((b.asset_map.get("ir") or {}).get("guides") or {}).get("entries") or []:
                            sids = gent.get("scale_ids") or ([gent.get("scale_id")] if gent.get("scale_id") else [])
                            if csid in sids and gent.get("kind") == "legend":
                                for glid in gent.get("leaf_ids") or []:
                                    gnode = sg.g_by_leaf.get(str(glid))
                                    if gnode is not None:
                                        gnode.attrib["opacity"] = "0.00"

            applied_log.append(
                {
                    "op": kind,
                    "scale_id": chosen_scale.get("scale_id") if chosen_scale else None,
                    "n_labels": n_direct_labels,
                    "labeled_groups": labeled_domains,
                    "align_rail": align_rail,
                    "hide_redundant_guide": hide_guide,
                }
            )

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
                    overrides = b.point_row_overrides(lyr)
                    for br in brows:
                        if overrides.get(br.get("_row_id", ""), br.get("_raw_row_id", "")) == str(rr):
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
                co_col = str(op.get("color") or "#131822")
                co_fs = float(op.get("font_size") or 8.0)
                co_ls = str(op.get("line_style") or "straight").lower()
                co_ah = str(op.get("arrow_head") or ("dot" if kind == "add_callout" else "ring")).lower()

                if co_ah == "ring":
                    ET.SubElement(
                        cg,
                        f"{{{SVG_NS}}}circle",
                        {"cx": f"{ax:.2f}", "cy": f"{ay:.2f}", "r": "4.60", "fill": "none", "stroke": "#D55E00", "stroke-width": "1.20"},
                    )
                elif co_ah == "dot":
                    ET.SubElement(
                        cg,
                        f"{{{SVG_NS}}}circle",
                        {"cx": f"{ax:.2f}", "cy": f"{ay:.2f}", "r": "2.20", "fill": co_col},
                    )

                if co_ls == "elbow":
                    mid_x = ax + (tx - ax) * 0.55
                    p_d = f"M {tx:.2f} {ty - 2.0:.2f} L {mid_x:.2f} {ty - 2.0:.2f} L {ax:.2f} {ay:.2f}"
                elif co_ls == "curved":
                    qx, qy = 0.5 * (ax + tx), min(ay, ty) - max(10.0, abs(tx - ax) * 0.18)
                    p_d = f"M {tx:.2f} {ty - 2.0:.2f} Q {qx:.2f} {qy:.2f} {ax:.2f} {ay:.2f}"
                else:
                    p_d = f"M {tx:.2f} {ty - 2.0:.2f} L {ax:.2f} {ay:.2f}"

                p_attrs = {"d": p_d, "fill": "none", "stroke": co_col if kind == "add_callout" else "#444444", "stroke-width": "0.85"}
                if co_ah == "arrow":
                    p_attrs["marker-end"] = _ensure_arrow_marker(sg.root, co_col, "end")
                ET.SubElement(cg, f"{{{SVG_NS}}}path", p_attrs)

                t_node = ET.SubElement(
                    cg,
                    f"{{{SVG_NS}}}text",
                    {
                        "x": f"{tx:.2f}",
                        "y": f"{ty - 3.0:.2f}",
                        "fill": co_col if kind == "add_callout" else "#111111",
                        "font-family": "Arial, Helvetica, sans-serif",
                        "font-size": f"{co_fs:.1f}",
                        "font-weight": "bold",
                        "text-anchor": "end" if tx < ax else "start",
                    },
                )
                _set_rich_svg_text(t_node, lbl_txt, x_attr=f"{tx:.2f}")

            applied_log.append({"op": kind, "n_annotated": len(anchors_list), "entities": [a["entity"] for a in anchors_list]})

        elif kind == "add_inset_zoom":
            pid = str(op.get("panel_id", "P1"))
            pan = sg.panel_by_id.get(pid)
            dbox = op.get("data_box")  # [xmin, ymin, xmax, ymax] in rendered data space
            src_box_pt = op.get("src_box_pt")
            dst_box_pt = op.get("dst_box_pt")
            zoom = float(op.get("zoom", 2.2))

            sx0 = sy0 = sw = sh = ix0 = iy0 = iw = ih = None
            if src_box_pt and len(src_box_pt) == 4 and dst_box_pt and len(dst_box_pt) == 4:
                sx0, sy0 = min(float(src_box_pt[0]), float(src_box_pt[2])), min(float(src_box_pt[1]), float(src_box_pt[3]))
                sw, sh = max(6.0, abs(float(src_box_pt[2]) - float(src_box_pt[0]))), max(6.0, abs(float(src_box_pt[3]) - float(src_box_pt[1])))
                ix0, iy0 = min(float(dst_box_pt[0]), float(dst_box_pt[2])), min(float(dst_box_pt[1]), float(dst_box_pt[3]))
                iw, ih = max(24.0, abs(float(dst_box_pt[2]) - float(dst_box_pt[0]))), max(24.0, abs(float(dst_box_pt[3]) - float(dst_box_pt[1])))
            elif pan and dbox and len(dbox) == 4:
                p_lo = panel_rendered_to_px(pan, float(dbox[0]), float(dbox[1]))
                p_hi = panel_rendered_to_px(pan, float(dbox[2]), float(dbox[3]))
                pbb = [float(v) for v in pan["bbox_pt"]]
                if p_lo and p_hi:
                    sx0, sx1 = min(p_lo[0], p_hi[0]), max(p_lo[0], p_hi[0])
                    sy0, sy1 = min(p_lo[1], p_hi[1]), max(p_lo[1], p_hi[1])
                    sw, sh = max(sx1 - sx0, 8.0), max(sy1 - sy0, 8.0)
                    z_iso = max(1.2, min(zoom, (0.42 * (pbb[2] - pbb[0])) / sw, (0.42 * (pbb[3] - pbb[1])) / sh))
                    iw, ih = sw * z_iso, sh * z_iso
                    dock = str(op.get("dock", "top-right"))
                    ix0 = pbb[2] - iw - 8.0 if "right" in dock else pbb[0] + 8.0
                    iy0 = pbb[1] + 8.0 if "top" in dock else pbb[3] - ih - 8.0

            if sx0 is not None and sy0 is not None and sw is not None and sh is not None and ix0 is not None and iy0 is not None and iw is not None and ih is not None:
                bcol = str(op.get("border_color") or "#334155")
                ig = ET.SubElement(overlay_group, f"{{{SVG_NS}}}g", {"data-gloss-inset": "true"})
                ET.SubElement(
                    ig,
                    f"{{{SVG_NS}}}rect",
                    {"x": f"{sx0:.2f}", "y": f"{sy0:.2f}", "width": f"{sw:.2f}", "height": f"{sh:.2f}",
                     "fill": "none", "stroke": bcol, "stroke-width": "0.75", "stroke-dasharray": "3,2"},
                )
                if op.get("show_connectors", True):
                    cx1 = (sx0 + sw) if ix0 > sx0 + sw else (sx0 if ix0 + iw < sx0 else sx0 + 0.5 * sw)
                    cx2 = ix0 if ix0 > sx0 + sw else ((ix0 + iw) if ix0 + iw < sx0 else ix0 + 0.5 * iw)
                    ET.SubElement(
                        ig,
                        f"{{{SVG_NS}}}line",
                        {"x1": f"{cx1:.2f}", "y1": f"{sy0:.2f}", "x2": f"{cx2:.2f}", "y2": f"{iy0 + ih:.2f}",
                         "stroke": bcol, "stroke-width": "0.65", "stroke-dasharray": "2,2", "opacity": "0.75"},
                    )
                ET.SubElement(
                    ig,
                    f"{{{SVG_NS}}}rect",
                    {"x": f"{ix0:.2f}", "y": f"{iy0:.2f}", "width": f"{iw:.2f}", "height": f"{ih:.2f}",
                     "fill": "#FFFFFF", "stroke": bcol, "stroke-width": "0.90"},
                )
                defs = sg.root.find(f"{{{SVG_NS}}}defs")
                if defs is None:
                    defs = ET.Element(f"{{{SVG_NS}}}defs")
                    sg.root.insert(0, defs)
                clip_id = f"gloss-inset-clip-{len(applied_log)}"
                cp = ET.SubElement(defs, f"{{{SVG_NS}}}clipPath", {"id": clip_id})
                ET.SubElement(cp, f"{{{SVG_NS}}}rect", {"x": f"{ix0 + 0.5:.2f}", "y": f"{iy0 + 0.5:.2f}", "width": f"{max(1.0, iw - 1.0):.2f}", "height": f"{max(1.0, ih - 1.0):.2f}"})
                cwrap = ET.SubElement(ig, f"{{{SVG_NS}}}g", {"clip-path": f"url(#{clip_id})"})
                iso_scale = min(iw / sw, ih / sh)
                src_cx, src_cy = sx0 + 0.5 * sw, sy0 + 0.5 * sh
                dst_cx, dst_cy = ix0 + 0.5 * iw, iy0 + 0.5 * ih
                tfg = ET.SubElement(
                    cwrap,
                    f"{{{SVG_NS}}}g",
                    {"transform": f"translate({dst_cx:.2f},{dst_cy:.2f}) scale({iso_scale:.4f}) translate({-src_cx:.2f},{-src_cy:.2f})"},
                )
                for lid, lf in sg.leaf_by_id.items():
                    if lf.get("semantic_role") not in ("data_mark", "panel_grid"):
                        continue
                    gnode = sg.g_by_leaf.get(lid)
                    if gnode is None:
                        continue
                    cloned_g = copy.deepcopy(gnode)
                    cloned_g.attrib.pop("data-gloss-leaf", None)
                    cloned_g.attrib.pop("id", None)
                    for sub in cloned_g.iter():
                        sub.attrib.pop("data-gloss-leaf", None)
                        sub.attrib.pop("data-gloss-el", None)
                        sub.attrib.pop("id", None)
                    tfg.append(cloned_g)
                ET.SubElement(
                    ig,
                    f"{{{SVG_NS}}}rect",
                    {"x": f"{ix0:.2f}", "y": f"{iy0:.2f}", "width": f"{iw:.2f}", "height": f"{ih:.2f}",
                     "fill": "none", "stroke": bcol, "stroke-width": "0.90"},
                )
                applied_log.append({"op": kind, "panel_id": pid, "inset_bbox_pt": [round(ix0, 1), round(iy0, 1), round(ix0 + iw, 1), round(iy0 + ih, 1)]})

        elif kind == "style_marks":
            mk_op = op.get("opacity")
            mk_sw = op.get("stroke_width")
            n_m = 0
            for lid, lf in sg.leaf_by_id.items():
                if lf.get("semantic_role") != "data_mark":
                    continue
                for el in sg.els_by_leaf.get(lid, []):
                    if mk_op is not None:
                        set_style_prop(el, "opacity", f"{max(0.08, min(1.0, float(mk_op))):.2f}")
                    if mk_sw is not None and local_tag(el) != "text":
                        set_style_prop(el, "stroke-width", f"{max(0.2, float(mk_sw)):.2f}")
                    n_m += 1
            applied_log.append({"op": kind, "n_marks": n_m})

        elif kind == "style_leader":
            eid = _resolve_semantic_text_element(sg, op)
            label = sg.el_by_id.get(eid)
            expected = str(op.get("label_text") or "").strip()
            if label is None or local_tag(label) != "text" or (expected and "".join(label.itertext()).strip() != expected):
                error = "MISSING_LEADER"
            else:
                error = _style_leader(sg, eid, op.get("style") or {})
            if error:
                return {
                    "ok": False, "gate_status": "FAIL", "error_code": error,
                    "summary": f"Could not style the bound leader for label '{expected or eid}'.",
                    "retry_guidance": "Check scene.label_links and the editable leader_line properties. "
                                      "Use a hex stroke, width (0.25–3 pt), solid/dash/dot, or gap (0–8 pt).",
                }
            applied_log.append({"op": kind, "element_id": eid, "leader_element_id": sg.label_links[eid]["leader_element_id"]})

        elif kind == "style_text":
            eid = _resolve_semantic_text_element(sg, op)
            if not eid:
                warnings.append({"code": "UNMATCHED_SEMANTIC_TEXT_REPLAY", "op": kind, "label_text": op.get("label_text")})
                continue
            em = sg.el_meta_by_id.get(eid, {})
            lid = str(em.get("leaf_id") or "")
            lmeta = sg.leaf_by_id.get(lid, {})
            sem_role = str(lmeta.get("semantic_role") or "")
            is_locked_tick = lmeta.get("edit_policy") == "geometry_locked" or sem_role == "axis_tick"
            el = sg.el_by_id[eid]
            st = op.get("style") or {}
            if st.get("hidden") and not is_locked_tick:
                set_style_prop(el, "display", "none")
            if st.get("fontSize") is not None:
                set_style_prop(el, "font-size", f"{float(st['fontSize']):.2f}px")
                el.attrib.pop("textLength", None)
                el.attrib.pop("lengthAdjust", None)
            if st.get("fontWeight"):
                set_style_prop(el, "font-weight", str(st["fontWeight"]))
            if st.get("fontStyle"):
                set_style_prop(el, "font-style", str(st["fontStyle"]))
            if st.get("fontFamily"):
                set_style_prop(el, "font-family", str(st["fontFamily"]))
            if st.get("fill"):
                set_style_prop(el, "fill", str(st["fill"]))
            if st.get("textAnchor"):
                set_style_prop(el, "text-anchor", str(st["textAnchor"]))
            if st.get("halo"):
                set_style_prop(el, "paint-order", "stroke")
                set_style_prop(el, "stroke", "#FFFFFF")
                set_style_prop(el, "stroke-width", "2.6px")
                set_style_prop(el, "stroke-linejoin", "round")
            if st.get("rotation") is not None and abs(float(st["rotation"])) > 0.1:
                rdeg = float(st["rotation"])
                ax_r = em.get("anchor_x") if em.get("anchor_x") is not None else parse_svg_num(el.attrib.get("x"))
                ay_r = em.get("anchor_y") if em.get("anchor_y") is not None else parse_svg_num(el.attrib.get("y"))
                prev_tf = el.attrib.get("transform", "").strip()
                el.attrib["transform"] = f"rotate({rdeg:.1f},{float(ax_r):.2f},{float(ay_r):.2f}) {prev_tf}".strip()
                if is_locked_tick and rdeg < -5 and not st.get("textAnchor"):
                    set_style_prop(el, "text-anchor", "end")
            if eid in sg.label_links and any(k in st for k in ("fontSize", "fontWeight", "fontFamily", "rotation", "textAnchor")):
                _update_or_create_leader(sg, eid, 0, 0, new_label_bbox=_text_world_bbox(el))
            applied_log.append({"op": kind, "element_id": eid, "semantic_role": sem_role})

        elif kind == "edit_text_content":
            eid = _resolve_semantic_text_element(sg, op)
            if not eid:
                warnings.append({"code": "UNMATCHED_SEMANTIC_TEXT_REPLAY", "op": kind, "orig_text": op.get("orig_text")})
                continue
            em = sg.el_meta_by_id.get(eid, {})
            lid = str(em.get("leaf_id") or "")
            lmeta = sg.leaf_by_id.get(lid, {})
            sem_role = str(lmeta.get("semantic_role") or "")
            if lmeta.get("edit_policy") == "geometry_locked" or sem_role in ("data_mark", "axis_tick", "data_label"):
                return {
                    "ok": False,
                    "gate_status": "FAIL",
                    "error_code": "CONTRACT_LOCKED_VIOLATION",
                    "summary": f"Refused to edit text content on locked/data role '{sem_role}' ({eid}).",
                    "retry_guidance": "Only non-data presentation titles (plot_title, axis_title, guide_title, strip_label) may be edited freely.",
                }
            el = sg.el_by_id[eid]
            el.attrib.pop("textLength", None)
            el.attrib.pop("lengthAdjust", None)
            _set_rich_svg_text(el, str(op.get("text") or ""))
            applied_log.append({"op": kind, "element_id": eid, "semantic_role": sem_role})

        elif kind == "add_significance_bracket":
            x1, x2 = min(float(op.get("x1", 0)), float(op.get("x2", 40))), max(float(op.get("x1", 0)), float(op.get("x2", 40)))
            y = float(op.get("y", 20))
            st_mode = str(op.get("style") or "square")
            t1 = 0.0 if st_mode == "flat" else float(op.get("tip_h1", 6.0))
            t2 = 0.0 if st_mode == "flat" else float(op.get("tip_h2", 6.0))
            col = str(op.get("color") or "#131822")
            sw = float(op.get("stroke_width", 1.0))
            fs = float(op.get("font_size", 9.0))
            lbl = str(op.get("label") or "***")
            bg = ET.SubElement(overlay_group, f"{{{SVG_NS}}}g", {"data-gloss-bracket": "true"})
            p_attrs = {
                "d": f"M {x1:.2f} {y + t1:.2f} L {x1:.2f} {y:.2f} L {x2:.2f} {y:.2f} L {x2:.2f} {y + t2:.2f}",
                "fill": "none", "stroke": col, "stroke-width": f"{sw:.2f}", "stroke-linecap": "square",
            }
            if op.get("dashed"):
                p_attrs["stroke-dasharray"] = "3,2"
            ET.SubElement(bg, f"{{{SVG_NS}}}path", p_attrs)
            cx = 0.5 * (x1 + x2)
            tn = ET.SubElement(
                bg,
                f"{{{SVG_NS}}}text",
                {"x": f"{cx:.2f}", "y": f"{y - 3.5:.2f}", "text-anchor": "middle", "fill": col,
                 "font-family": "Arial, Helvetica, sans-serif", "font-size": f"{fs:.1f}", "font-weight": "700"},
            )
            _set_rich_svg_text(tn, lbl, x_attr=f"{cx:.2f}")
            applied_log.append({"op": kind, "label": lbl})

        elif kind == "add_annotation_shape":
            tree_anchor = op.get("treeAnchor")
            if tree_anchor and (
                str(tree_anchor.get("branch")) not in sg.el_by_id
                or (op.get("label") and any(parse_float(op.get(k)) is None for k in ("labelX", "labelY")))
            ):
                return {
                    "ok": False, "gate_status": "FAIL", "error_code": "INVALID_TREE_ANNOTATION",
                    "summary": "The source branch or label position is missing.",
                    "retry_guidance": "Select the fork or tip again and export the updated annotation.",
                }
            sk = str(op.get("kind") or "rect").lower()
            sx, sy = float(op.get("x", 10)), float(op.get("y", 10))
            sw_box, sh_box = max(4.0, abs(float(op.get("w", 40)))), max(4.0, abs(float(op.get("h", 24))))
            col_s = str(op.get("stroke") or "#1d4e89")
            col_f = str(op.get("fill") or "#1d4e89")
            fop = float(op.get("fillOpacity", 0.10))
            sw_l = float(op.get("strokeWidth", 1.2))
            shg = ET.SubElement(overlay_group, f"{{{SVG_NS}}}g", {"data-gloss-shape": sk})
            polar = op.get("polar") if tree_anchor else None
            if polar:
                if sk != "arrow":
                    band, rim = _polar_paths(polar)
                    if sk == "band":
                        sector = ET.Element(f"{{{SVG_NS}}}path", {
                            "d": band, "fill": col_f, "fill-opacity": f"{fop:.2f}", "stroke": "none",
                        })
                        if not _place_tree_background(sg, tree_anchor, sector):
                            return {
                                "ok": False, "gate_status": "FAIL", "error_code": "MISSING_BRANCH_LAYER",
                                "summary": "The source branch is no longer on the page.",
                                "retry_guidance": "Place the highlight on a visible branch in this view.",
                            }
                    ET.SubElement(shg, f"{{{SVG_NS}}}path", {
                        "d": rim, "fill": "none", "stroke": col_s, "stroke-width": f"{sw_l:.2f}",
                        "stroke-linecap": "round",
                    })
                if op.get("label") or sk == "arrow":
                    points = f"{sx},{sy} {polar['kx']},{polar['ky']} {op['x2']},{op['y2']}"
                    attrs = {"points": points, "fill": "none", "stroke-linejoin": "round", "stroke-linecap": "round"}
                    ET.SubElement(shg, f"{{{SVG_NS}}}polyline", {**attrs, "stroke": "white", "stroke-width": "3.2"})
                    leader = ET.SubElement(shg, f"{{{SVG_NS}}}polyline", {**attrs, "stroke": col_s, "stroke-width": "1.25"})
                    if sk == "arrow":
                        leader.set("marker-end", _ensure_arrow_marker(sg.root, col_s, "end"))
            elif sk == "ellipse":
                attrs = {"cx": f"{sx + sw_box / 2:.2f}", "cy": f"{sy + sh_box / 2:.2f}", "rx": f"{sw_box / 2:.2f}", "ry": f"{sh_box / 2:.2f}",
                         "fill": col_f, "fill-opacity": f"{fop:.2f}", "stroke": col_s, "stroke-width": f"{sw_l:.2f}"}
                if op.get("dashed"):
                    attrs["stroke-dasharray"] = "4,2.5"
                ET.SubElement(shg, f"{{{SVG_NS}}}ellipse", attrs)
            elif sk in ("arrow", "line"):
                x2_s = float(op.get("x2", sx + sw_box))
                y2_s = float(op.get("y2", sy))
                attrs = {"x1": f"{sx:.2f}", "y1": f"{sy:.2f}", "x2": f"{x2_s:.2f}", "y2": f"{y2_s:.2f}",
                         "stroke": col_s, "stroke-width": f"{sw_l:.2f}"}
                if op.get("dashed"):
                    attrs["stroke-dasharray"] = "4,2.5"
                if sk == "arrow" or op.get("arrowEnd"):
                    attrs["marker-end"] = _ensure_arrow_marker(sg.root, col_s, "end")
                if op.get("arrowStart"):
                    attrs["marker-start"] = _ensure_arrow_marker(sg.root, col_s, "start")
                ET.SubElement(shg, f"{{{SVG_NS}}}line", attrs)
            else:
                attrs = {"x": f"{sx:.2f}", "y": f"{sy:.2f}", "width": f"{sw_box:.2f}", "height": f"{sh_box:.2f}",
                         "fill": col_f, "fill-opacity": f"{fop:.2f}", "stroke": "none" if sk == "band" else col_s, "stroke-width": f"{sw_l:.2f}"}
                if op.get("rx"):
                    attrs["rx"] = str(op["rx"])
                if op.get("dashed"):
                    attrs["stroke-dasharray"] = "4,2.5"
                rect = ET.Element(f"{{{SVG_NS}}}rect", attrs)
                if tree_anchor and sk == "band":
                    if not _place_tree_background(sg, tree_anchor, rect):
                        return {
                            "ok": False, "gate_status": "FAIL", "error_code": "MISSING_BRANCH_LAYER",
                            "summary": "The source branch is no longer on the page.",
                            "retry_guidance": "Place the highlight on a visible branch in this view.",
                        }
                else:
                    shg.append(rect)
            if op.get("label"):
                lx_s = 0.5 * (sx + float(op.get("x2", sx + sw_box))) if sk in ("arrow", "line") else (sx + 0.5 * sw_box)
                ly_s = (min(sy, float(op.get("y2", sy))) - 5.0) if sk in ("arrow", "line") else (sy - 4.0)
                tl = ET.SubElement(shg, f"{{{SVG_NS}}}text", {"x": f"{lx_s:.2f}", "y": f"{ly_s:.2f}", "text-anchor": "middle", "fill": col_s, "font-family": "Arial, Helvetica, sans-serif", "font-size": f"{float(op.get('fontSize', 8.5)):.1f}", "font-weight": "600"})
                if tree_anchor:
                    tl.set("x", f"{float(op['labelX']):.2f}")
                    tl.set("y", f"{float(op['labelY']):.2f}")
                    tl.set("text-anchor", "middle" if polar else "start")
                    tl.text = str(op["label"])
                else:
                    _set_rich_svg_text(tl, str(op["label"]), x_attr=f"{lx_s:.2f}")
            applied_log.append({"op": kind, "kind": sk})

        elif kind == "add_free_text":
            fx, fy = float(op.get("x", 40)), float(op.get("y", 40))
            ftxt = str(op.get("text") or "")
            fcol = str(op.get("fill") or "#131822")
            ffs = float(op.get("fontSize", 9.5))
            fg = ET.SubElement(overlay_group, f"{{{SVG_NS}}}g", {"data-gloss-freetext": "true"})
            rot_f = float(op.get("rotation", 0.0))
            if abs(rot_f) > 0.1:
                fg.attrib["transform"] = f"rotate({rot_f:.1f},{fx:.2f},{fy:.2f})"
            t_attrs = {
                "x": f"{fx:.2f}", "y": f"{fy:.2f}", "text-anchor": str(op.get("textAnchor") or "start"),
                "fill": fcol, "font-size": f"{ffs:.1f}", "font-weight": str(op.get("fontWeight") or "600"),
                "font-style": str(op.get("fontStyle") or "normal"),
                "font-family": str(op.get("fontFamily") or "Arial, Helvetica, sans-serif"),
            }
            if op.get("halo"):
                t_attrs["paint-order"] = "stroke"
                t_attrs["stroke"] = "#FFFFFF"
                t_attrs["stroke-width"] = "2.6"
                t_attrs["stroke-linejoin"] = "round"
            tn = ET.SubElement(fg, f"{{{SVG_NS}}}text", t_attrs)
            _set_rich_svg_text(tn, ftxt, x_attr=f"{fx:.2f}")
            applied_log.append({"op": kind, "text": ftxt[:40]})

        elif kind == "avoid_label_collisions":
            col_mode = str(op.get("mode") or "radial").lower()
            res_col = _solve_label_collisions(sg, mode=col_mode)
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
        "written": True,
        "view_id": vid,
        "profile": profile,
        "spec_path": str(spec_path),
        "output_svg": str(svg_out_path),
        "receipt_path": str(receipt_out_path),
        "applied_operations": applied_log,
        "warnings": warnings,
        "tol_pt": tol_pt,
        "max_affine_residual_pt": final_receipt["max_affine_residual_pt"],
        "checked_primitives": final_receipt["checked_primitives"],
        "verification": {
            "ok": final_receipt["ok"],
            "gate_status": final_receipt["gate_status"],
            "max_affine_residual_pt": final_receipt["max_affine_residual_pt"],
            "tol_pt": tol_pt,
        },
    }


def preview_replay_view(
    spec_or_path: dict[str, Any] | str | Path,
    target_bundle: GlossBundle | str | Path,
    *,
    authorize_gates: list[str] | None = None,
) -> dict[str, Any]:
    """Preview how a saved `.gloss.view` spec matches a target `.gloss` bundle before replaying (T08 / D3)."""
    spec_doc = (
        json.loads(Path(spec_or_path).read_text(encoding="utf-8"))
        if isinstance(spec_or_path, (str, Path))
        else dict(spec_or_path)
    )
    b = target_bundle if isinstance(target_bundle, GlossBundle) else load_bundle(target_bundle)
    src_cap = spec_doc.get("source_capture_id")
    same_capture = bool(src_cap and src_cap == b.capture_id)
    confirmed_child = bool(src_cap and b.parent_capture_id == src_cap)

    profile = spec_doc.get("profile")
    raw_ops: list[dict[str, Any]] = []
    if profile and profile in THEME_PROFILES:
        raw_ops.extend(copy.deepcopy(THEME_PROFILES[profile]["operations"]))
    raw_ops.extend(copy.deepcopy(spec_doc.get("operations") or []))

    # Fresh authorization required whenever target capture differs from source capture!
    old_auth = list(spec_doc.get("authorized_gates") or [])
    fresh_auth = set(authorize_gates or [])
    effective_auth = (set(old_auth) | fresh_auth) if same_capture else fresh_auth
    stripped_old_auth = [] if same_capture else [g for g in old_auth if g not in fresh_auth]

    editable_ops: list[dict[str, Any]] = []
    gated_ops: list[dict[str, Any]] = []
    blocked_gated_ops: list[dict[str, Any]] = []

    sg = SemanticSceneGraph.from_bundle(b)
    entity_matches: list[dict[str, Any]] = []

    for op in raw_ops:
        kind = str(op.get("op") or op.get("kind") or "")
        if kind in GATED_OP_MAP:
            req_gate = GATED_OP_MAP[kind]
            is_auth = req_gate in effective_auth
            rec = {"op": kind, "required_gate": req_gate, "authorized_for_target": is_auth}
            gated_ops.append(rec)
            if not is_auth:
                blocked_gated_ops.append(rec)
        else:
            editable_ops.append({"op": kind})

        ents = op.get("entities")
        if isinstance(ents, list) and ents:
            anchors = sg.resolve_entity_anchors([str(e) for e in ents])
            found = sorted({str(a.get("entity")) for a in anchors})
            missing = sorted(set(str(e) for e in ents) - set(found))
            entity_matches.append({"op": kind, "matched_entities": found, "missing_entities": missing})

    return {
        "ok": len(blocked_gated_ops) == 0,
        "gate_status": "FAIL" if blocked_gated_ops else ("WARN" if (not same_capture and not confirmed_child) else "PASS"),
        "written": False,
        "preview_only": True,
        "source_capture_id": src_cap,
        "target_capture_id": b.capture_id,
        "lineage_match": "SAME_CAPTURE" if same_capture else ("CONFIRMED_CHILD" if confirmed_child else "UNCONFIRMED_TARGET"),
        "profile": profile,
        "editable_ops": editable_ops,
        "gated_ops": gated_ops,
        "blocked_gated_ops": blocked_gated_ops,
        "stripped_stale_authorized_gates": stripped_old_auth,
        "entity_matches": entity_matches,
    }


def replay_view(
    spec_or_path: dict[str, Any] | str | Path,
    target_bundle: GlossBundle | str | Path,
    out_dir: str | Path | None = None,
    view_id: str | None = None,
    *,
    authorize_gates: list[str] | None = None,
    preview_only: bool = False,
    tol_pt: float = 0.05,
) -> dict[str, Any]:
    """Safely replay a `.gloss.view/specs/*.json` onto an updated `.gloss/` crystal (T08 / §5 / D3).

    - Automatically carries only `editable` operations.
    - NEVER silently carries over old `authorized_gates` across different captures; gated ops
      require explicit fresh `authorize_gates` for the new target bundle.
    - Re-verifies mathematical fidelity after render and preserves any prior valid view on failure.
    """
    spec_doc = (
        json.loads(Path(spec_or_path).read_text(encoding="utf-8"))
        if isinstance(spec_or_path, (str, Path))
        else dict(spec_or_path)
    )
    b = target_bundle if isinstance(target_bundle, GlossBundle) else load_bundle(target_bundle)
    prev = preview_replay_view(spec_doc, b, authorize_gates=authorize_gates)
    if preview_only:
        return prev

    vid = view_id or str(spec_doc.get("view_id") or "replayed-view")
    if prev["blocked_gated_ops"]:
        req_gates = sorted({x["required_gate"] for x in prev["blocked_gated_ops"]})
        return {
            "ok": False,
            "gate_status": "FAIL",
            "written": False,
            "error_code": "CONTRACT_GATED_UNAUTHORIZED_ON_REPLAY",
            "view_id": vid,
            "replayed_from_capture_id": spec_doc.get("source_capture_id"),
            "target_capture_id": b.capture_id,
            "stripped_stale_authorized_gates": prev["stripped_stale_authorized_gates"],
            "blocked_gated_ops": prev["blocked_gated_ops"],
            "preview": prev,
            "summary": (
                f"Refused to silently carry over gated authorization(s) {req_gates} onto updated figure "
                f"({b.capture_id[:20]}…); fresh authorization is required."
            ),
            "retry_guidance": (
                f"Inspect preview and re-run with explicit authorize_gates={req_gates} after human approval for the new figure."
            ),
        }

    src_cap = spec_doc.get("source_capture_id")
    same_capture = bool(src_cap and src_cap == b.capture_id)
    eff_auth = (
        list(set(spec_doc.get("authorized_gates") or []) | set(authorize_gates or []))
        if same_capture
        else list(authorize_gates or [])
    )

    res = compile_view(
        bundle_or_path=b,
        view_id=vid,
        profile=spec_doc.get("profile"),
        operations=spec_doc.get("operations") or [],
        out_dir=out_dir,
        authorize_gates=eff_auth,
        tol_pt=tol_pt,
    )
    res["replayed_from_capture_id"] = src_cap
    res["target_capture_id"] = b.capture_id
    res["stripped_stale_authorized_gates"] = prev["stripped_stale_authorized_gates"]
    res["preview"] = prev
    # Persist replay lineage onto the saved view spec so Canvas Figure Diff Hub can surface it offline
    if res.get("ok") and res.get("spec_path"):
        sp = Path(res["spec_path"])
        if sp.is_file():
            try:
                saved_spec = json.loads(sp.read_text(encoding="utf-8"))
                saved_spec["replayed_from_capture_id"] = src_cap
                saved_spec["replayed_from_view_id"] = spec_doc.get("view_id")
                saved_spec["stripped_stale_authorized_gates"] = prev["stripped_stale_authorized_gates"]
                sp.write_text(json.dumps(saved_spec, indent=2) + "\n", encoding="utf-8")
            except Exception:
                pass
    return res


def canvas_edits_to_operations(bundle: GlossBundle, edit_doc: dict[str, Any]) -> list[dict[str, Any]]:
    """Translate a Canvas `editDoc` (`canvas_edits.json`) into replayable semantic `gloss-view-spec` operations."""
    ops: list[dict[str, Any]] = []
    if not isinstance(edit_doc, dict):
        return ops

    phys = edit_doc.get("physicalSize")
    if isinstance(phys, dict) and phys.get("width_mm"):
        ops.append({"op": "set_canvas_physical_size", "width_mm": float(phys["width_mm"])})

    ch = edit_doc.get("chrome") or {}
    if isinstance(ch, dict):
        ch_op: dict[str, Any] = {"op": "style_chrome"}
        if ch.get("panelBg"):
            ch_op["panel_bg_fill"] = ch["panelBg"]
        if ch.get("frameMode"):
            ch_op["frame_mode"] = ch["frameMode"]
        if ch.get("minorGrid"):
            ch_op["minor_grid"] = ch["minorGrid"]
        if ch.get("majorGrid"):
            ch_op["major_grid"] = ch["majorGrid"]
        if ch.get("gridOpacity") is not None:
            ch_op["grid_opacity"] = float(ch["gridOpacity"])
        if ch.get("axisStrokeWidth") is not None:
            ch_op["axis_stroke_width"] = float(ch["axisStrokeWidth"])
        if ch.get("axisColor"):
            ch_op["axis_color"] = ch["axisColor"]
        if len(ch_op) > 1:
            ops.append(ch_op)

    po = edit_doc.get("paletteOverrides") or {}
    if isinstance(po, dict):
        if po.get("preset"):
            ops.append({"op": "remap_palette", "aesthetic": "colour", "palette": po["preset"]})
            ops.append({"op": "remap_palette", "aesthetic": "fill", "palette": po["preset"]})
        scales_meta = {str(s.get("scale_id") or ""): s for s in ((bundle.asset_map.get("ir") or {}).get("scales") or [])}
        for sid, sc_ov in (po.get("scales") or {}).items():
            if sid == "__legacy_colors__" or not isinstance(sc_ov, dict):
                continue
            sm = scales_meta.get(str(sid)) or {}
            op_p: dict[str, Any] = {"op": "remap_palette", "scale_id": str(sid)}
            if sm.get("semantic_key"):
                op_p["semantic_key"] = sm["semantic_key"]
            if sc_ov.get("continuousRamp"):
                op_p["palette"] = sc_ov["continuousRamp"]
                if "reverse" in sc_ov:
                    op_p["reverse"] = bool(sc_ov["reverse"])
                ops.append(op_p)
            elif sc_ov.get("mapping"):
                op_p["mapping"] = dict(sc_ov["mapping"])
                ops.append(op_p)

    mk = edit_doc.get("marks") or {}
    if isinstance(mk, dict):
        ps = float(mk.get("pointScale") or 1.0)
        if abs(ps - 1.0) > 1e-3:
            ops.append({"op": "resize_points", "scale": ps})
        if mk.get("opacity") is not None or mk.get("strokeWidth") is not None:
            sm_op: dict[str, Any] = {"op": "style_marks"}
            if mk.get("opacity") is not None:
                sm_op["opacity"] = float(mk["opacity"])
            if mk.get("strokeWidth") is not None:
                sm_op["stroke_width"] = float(mk["strokeWidth"])
            ops.append(sm_op)
        if mk.get("hollowMarks") or mk.get("dualDash"):
            chans = []
            if mk.get("dualDash"):
                chans.append("dasharray")
            if mk.get("hollowMarks"):
                chans.append("hollow_marks")
            ops.append({"op": "encode_dual_channel", "channels": chans})
        if mk.get("spotlightGroups"):
            ops.append({"op": "spotlight_groups", "groups": [str(g) for g in mk["spotlightGroups"]], "background_mode": "desaturate"})

    lg = edit_doc.get("legend") or {}
    if isinstance(lg, dict):
        ldx, ldy = float(lg.get("dx") or 0.0), float(lg.get("dy") or 0.0)
        if abs(ldx) > 0.1 or abs(ldy) > 0.1 or lg.get("hidden"):
            ops.append({"op": "move_guide", "dx": ldx, "dy": ldy, "hidden": bool(lg.get("hidden"))})
        if lg.get("directLabels"):
            ops.append({"op": "direct_label_groups", "align_rail": True, "hide_redundant_guide": bool(lg.get("hidden"))})

    gt = edit_doc.get("globalTypography") or {}
    if isinstance(gt, dict):
        if gt.get("fontFamily") or gt.get("tabularNums") or gt.get("roleStyles"):
            ty_op: dict[str, Any] = {"op": "set_typography"}
            if gt.get("fontFamily"):
                ty_op["font_family"] = gt["fontFamily"]
            if gt.get("tabularNums"):
                ty_op["tabular_nums"] = True
            if gt.get("roleStyles"):
                ty_op["role_styles"] = dict(gt["roleStyles"])
            ops.append(ty_op)

    el_by_id = {str(e.get("element_id") or ""): e for e in bundle.elements}
    leaf_by_id = {str(lf.get("leaf_id") or ""): lf for lf in bundle.leaves}
    text_by_el = {str(t.get("element_id") or ""): t for t in bundle.texts}

    def _el_info(eid: str) -> tuple[str, str, str]:
        em = el_by_id.get(eid) or {}
        lf = leaf_by_id.get(str(em.get("leaf_id") or "")) or {}
        tx = text_by_el.get(eid) or {}
        role = str(tx.get("semantic_role") or lf.get("semantic_role") or "")
        pol = str(tx.get("edit_policy") or lf.get("edit_policy") or "")
        orig_t = str(tx.get("block_text") or tx.get("text") or em.get("text") or "")
        return role, pol, orig_t

    for eid, off in (edit_doc.get("textOffsets") or {}).items():
        if not isinstance(off, dict):
            continue
        dx, dy = float(off.get("dx") or 0.0), float(off.get("dy") or 0.0)
        if abs(dx) <= 0.05 and abs(dy) <= 0.05:
            continue
        role, pol, orig_t = _el_info(str(eid))
        if pol == "geometry_locked" or role == "axis_tick":
            continue
        ops.append({"op": "translate_label", "element_id": str(eid), "semantic_role": role, "label_text": orig_t, "dx": dx, "dy": dy})

    for eid, st in (edit_doc.get("textStyles") or {}).items():
        if not isinstance(st, dict) or not st:
            continue
        role, pol, orig_t = _el_info(str(eid))
        st_clean = dict(st)
        if pol == "geometry_locked" or role == "axis_tick":
            st_clean.pop("hidden", None)
            st_clean.pop("leader", None)
        if st_clean:
            ops.append({"op": "style_text", "element_id": str(eid), "semantic_role": role, "label_text": orig_t, "style": st_clean})

    for eid, style in (edit_doc.get("leaderStyles") or {}).items():
        role, _, orig_t = _el_info(str(eid))
        ops.append({"op": "style_leader", "element_id": str(eid), "semantic_role": role, "label_text": orig_t, "style": style})

    for eid, new_txt in (edit_doc.get("textOverrides") or {}).items():
        role, pol, orig_t = _el_info(str(eid))
        if pol == "geometry_locked" or role in ("axis_tick", "data_label", "data_mark"):
            continue
        ops.append({"op": "edit_text_content", "element_id": str(eid), "semantic_role": role, "orig_text": orig_t, "text": str(new_txt)})

    for co in edit_doc.get("callouts") or []:
        if not isinstance(co, dict):
            continue
        ax, ay = float(co.get("anchorX", 0)), float(co.get("anchorY", 0))
        lx, ly = float(co.get("labelX", ax + 20)), float(co.get("labelY", ay - 20))
        ops.append({
            "op": "add_callout",
            "anchor_pt": [ax, ay],
            "offset_pt": [round(lx - ax, 2), round(ly - ay, 2)],
            "text": str(co.get("text") or ""),
            "color": co.get("color") or "#131822",
            "font_size": float(co.get("fontSize") or 8.6),
            "line_style": co.get("lineStyle") or "straight",
            "arrow_head": co.get("arrowHead") or "dot",
        })

    for br in edit_doc.get("brackets") or []:
        if isinstance(br, dict):
            ops.append({
                "op": "add_significance_bracket",
                "x1": br.get("x1", 0), "x2": br.get("x2", 40), "y": br.get("y", 20),
                "tip_h1": br.get("tipH1", 6), "tip_h2": br.get("tipH2", 6),
                "label": br.get("label", "***"), "color": br.get("color", "#131822"),
                "stroke_width": br.get("strokeWidth", 1.0), "font_size": br.get("fontSize", 9.0),
                "style": br.get("style", "square"), "dashed": bool(br.get("dashed", False)),
            })

    for sh in edit_doc.get("shapes") or []:
        if isinstance(sh, dict):
            ops.append({"op": "add_annotation_shape", **sh})

    for ft in edit_doc.get("freeTexts") or []:
        if isinstance(ft, dict):
            ops.append({"op": "add_free_text", **ft})

    for ins in edit_doc.get("insets") or []:
        if isinstance(ins, dict) and ins.get("srcBox") and ins.get("dstBox"):
            ops.append({
                "op": "add_inset_zoom",
                "panel_id": ins.get("panelId", "P1"),
                "src_box_pt": ins["srcBox"],
                "dst_box_pt": ins["dstBox"],
                "border_color": ins.get("borderColor", "#334155"),
                "show_connectors": ins.get("showConnectors", True),
            })

    return ops


def promote_canvas_edits(
    bundle_or_path: GlossBundle | str | Path,
    *,
    edit_doc: dict[str, Any] | None = None,
    view_id: str = "studio-custom",
    out_dir: str | Path | None = None,
    tol_pt: float = 0.05,
) -> dict[str, Any]:
    """Promote `.gloss.work/canvas_edits.json` (or an explicit edit_doc) into a fidelity-verified `.gloss.view/`."""
    b = bundle_or_path if isinstance(bundle_or_path, GlossBundle) else load_bundle(bundle_or_path)
    doc = edit_doc
    if doc is None:
        edits_path = b.default_work_dir() / "canvas_edits.json"
        if not edits_path.is_file():
            return {
                "ok": False,
                "gate_status": "FAIL",
                "error_code": "NO_CANVAS_EDITS_FOUND",
                "summary": f"No canvas_edits.json found at {edits_path}.",
                "retry_guidance": "Edit the figure in Gloss Canvas first or pass --edits <canvas_edits.json>.",
            }
        raw_doc = json.loads(edits_path.read_text(encoding="utf-8"))
        doc = raw_doc.get("edit_doc") if isinstance(raw_doc, dict) and isinstance(raw_doc.get("edit_doc"), dict) else raw_doc
    elif isinstance(doc, dict) and isinstance(doc.get("edit_doc"), dict):
        doc = doc["edit_doc"]
    ops = canvas_edits_to_operations(b, doc)
    return compile_view(b, view_id=view_id, operations=ops, out_dir=out_dir, tol_pt=tol_pt)
