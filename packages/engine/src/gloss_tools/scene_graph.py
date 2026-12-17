"""Semantic Scene Graph & 2D SVG/Affine Geometry Primitives (Module 02)."""

from __future__ import annotations

from dataclasses import dataclass, field
import math
import re
from typing import Any
import xml.etree.ElementTree as ET

from .bundle import GlossBundle, parse_float

SVG_NS = "http://www.w3.org/2000/svg"
XLINK_NS = "http://www.w3.org/1999/xlink"
ET.register_namespace("", SVG_NS)
ET.register_namespace("xlink", XLINK_NS)

PRIM_TAGS = {"circle", "rect", "line", "polyline", "polygon", "path", "text", "image"}
SKIP_CONTAINERS = {"defs", "clipPath", "mask", "pattern"}
STYLE_PROP_RE = re.compile(r"([A-Za-z-]+)\s*:\s*([^;]+)")
NUM_RE = re.compile(r"[-+]?(?:\d*\.\d+|\d+\.?)(?:[eE][-+]?\d+)?")
PATH_TOK_RE = re.compile(r"[A-Za-z]|[-+]?(?:\d*\.\d+|\d+\.?)(?:[eE][-+]?\d+)?")
TRANSFORM_OP_RE = re.compile(r"(matrix|translate|scale|rotate)\s*\(([^)]*)\)")

Affine2D = tuple[float, float, float, float, float, float]
IDENTITY_AFFINE: Affine2D = (1.0, 0.0, 0.0, 1.0, 0.0, 0.0)


def local_tag(elem: ET.Element) -> str:
    t = elem.tag
    return t.split("}", 1)[1] if "}" in t else t


def normalize_hex(val: str | None) -> str | None:
    if not val:
        return None
    s = val.strip().upper()
    if not s or s in ("NONE", "NA", "TRANSPARENT"):
        return None
    if re.match(r"^#[0-9A-F]{8}$", s):
        return s[:7]
    if re.match(r"^#[0-9A-F]{6}$", s):
        return s
    if re.match(r"^#[0-9A-F]{3}$", s):
        return "#" + "".join(ch * 2 for ch in s[1:])
    return s


def parse_style(raw: str | None) -> dict[str, str]:
    out: dict[str, str] = {}
    if not raw:
        return out
    for m in STYLE_PROP_RE.finditer(raw):
        out[m.group(1).strip()] = m.group(2).strip()
    return out


def format_style(style_map: dict[str, str]) -> str:
    if not style_map:
        return ""
    return "; ".join(f"{k}: {v}" for k, v in style_map.items()) + ";"


def get_style_prop(elem: ET.Element, prop: str) -> str | None:
    st = parse_style(elem.attrib.get("style"))
    if prop in st:
        return st[prop]
    return elem.attrib.get(prop)


def set_style_prop(elem: ET.Element, prop: str, value: str) -> None:
    st = parse_style(elem.attrib.get("style"))
    if prop in st or "style" in elem.attrib:
        st[prop] = value
        elem.attrib["style"] = format_style(st)
        if prop in elem.attrib:
            elem.attrib[prop] = value
    else:
        elem.attrib[prop] = value


def parse_svg_num(val: str | None, default: float = 0.0) -> float:
    if val is None:
        return default
    s = val.strip()
    for unit in ("px", "pt"):
        if s.endswith(unit):
            s = s[: -len(unit)]
    try:
        return float(s)
    except ValueError:
        return default


def compose_affine(m1: Affine2D, m2: Affine2D) -> Affine2D:
    a1, b1, c1, d1, e1, f1 = m1
    a2, b2, c2, d2, e2, f2 = m2
    return (
        a1 * a2 + c1 * b2,
        b1 * a2 + d1 * b2,
        a1 * c2 + c1 * d2,
        b1 * c2 + d1 * d2,
        a1 * e2 + c1 * f2 + e1,
        b1 * e2 + d1 * f2 + f1,
    )


def parse_transform_matrix(transform_str: str | None) -> Affine2D:
    """Parse SVG transform operations in exact left-to-right order."""
    if not transform_str:
        return IDENTITY_AFFINE
    cur = IDENTITY_AFFINE
    for m in TRANSFORM_OP_RE.finditer(transform_str):
        kind = m.group(1)
        nums = [float(v) for v in NUM_RE.findall(m.group(2))]
        if kind == "matrix" and len(nums) == 6:
            cur = compose_affine(cur, (nums[0], nums[1], nums[2], nums[3], nums[4], nums[5]))
        elif kind == "translate" and len(nums) >= 1:
            tx = nums[0]
            ty = nums[1] if len(nums) >= 2 else 0.0
            cur = compose_affine(cur, (1.0, 0.0, 0.0, 1.0, tx, ty))
        elif kind == "scale" and len(nums) >= 1:
            sx = nums[0]
            sy = nums[1] if len(nums) >= 2 else sx
            cur = compose_affine(cur, (sx, 0.0, 0.0, sy, 0.0, 0.0))
        elif kind == "rotate" and len(nums) >= 1:
            rad = math.radians(nums[0])
            cs, sn = math.cos(rad), math.sin(rad)
            if len(nums) >= 3:
                cx, cy = nums[1], nums[2]
                cur = compose_affine(cur, (1.0, 0.0, 0.0, 1.0, cx, cy))
                cur = compose_affine(cur, (cs, sn, -sn, cs, 0.0, 0.0))
                cur = compose_affine(cur, (1.0, 0.0, 0.0, 1.0, -cx, -cy))
            else:
                cur = compose_affine(cur, (cs, sn, -sn, cs, 0.0, 0.0))
    return cur


def apply_affine_point(x: float, y: float, mat: Affine2D) -> tuple[float, float]:
    a, b, c, d, e, f = mat
    return (a * x + c * y + e, b * x + d * y + f)


def leader_points(elem: ET.Element) -> list[tuple[float, float]]:
    """Return the source-ordered vertices of a label connector, in local SVG units."""
    if local_tag(elem) == "line":
        return [(parse_svg_num(elem.get("x" + k)), parse_svg_num(elem.get("y" + k))) for k in ("1", "2")]
    if local_tag(elem) == "polyline":
        nums = [float(v) for v in NUM_RE.findall(elem.get("points", ""))]
        if len(nums) >= 4 and len(nums) % 2 == 0:
            return list(zip(nums[::2], nums[1::2]))
    return []


def leader_label_end(points: list[tuple[float, float]], target: tuple[float, float]) -> int:
    """The far endpoint belongs to the text. The near endpoint includes the compiler's marker clearance."""
    return -1 if math.dist(points[0], target) <= math.dist(points[-1], target) else 0


def apply_affine_box(
    box: tuple[float, float, float, float] | None,
    mat: Affine2D,
) -> tuple[float, float, float, float] | None:
    if box is None:
        return None
    x0, y0, x1, y1 = box
    pts = [apply_affine_point(x, y, mat) for x, y in ((x0, y0), (x1, y0), (x1, y1), (x0, y1))]
    xs = [p[0] for p in pts]
    ys = [p[1] for p in pts]
    return (min(xs), min(ys), max(xs), max(ys))


def parse_path_bbox(d_attr: str | None) -> tuple[float, float, float, float] | None:
    if not d_attr:
        return None
    toks = PATH_TOK_RE.findall(d_attr)
    if not toks:
        return None
    is_cmd = [len(t) == 1 and t.isalpha() for t in toks]
    n = len(toks)
    cx = cy = sx = sy = 0.0
    xs: list[float] = []
    ys: list[float] = []
    cmd = ""
    i = 0

    def take(k: int) -> list[float] | None:
        if i + k > n or any(is_cmd[i : i + k]):
            return None
        return [float(toks[j]) for j in range(i, i + k)]

    while i < n:
        if is_cmd[i]:
            cmd = toks[i]
            i += 1
            if cmd in ("Z", "z"):
                cx, cy = sx, sy
                continue
        if not cmd or i >= n or is_cmd[i]:
            continue
        up = cmd.upper()
        rel = cmd != up
        if up in ("M", "L", "T"):
            v = take(2)
            if v is None:
                break
            i += 2
            cx = cx + v[0] if rel else v[0]
            cy = cy + v[1] if rel else v[1]
            xs.append(cx)
            ys.append(cy)
            if up == "M":
                sx, sy = cx, cy
                cmd = "l" if rel else "L"
        elif up == "H":
            v = take(1)
            if v is None:
                break
            i += 1
            cx = cx + v[0] if rel else v[0]
            xs.append(cx)
            ys.append(cy)
        elif up == "V":
            v = take(1)
            if v is None:
                break
            i += 1
            cy = cy + v[0] if rel else v[0]
            xs.append(cx)
            ys.append(cy)
        elif up == "C":
            v = take(6)
            if v is None:
                break
            i += 6
            px = [cx + v[k] if rel else v[k] for k in (0, 2, 4)]
            py = [cy + v[k] if rel else v[k] for k in (1, 3, 5)]
            xs.extend(px)
            ys.extend(py)
            cx, cy = px[2], py[2]
        elif up in ("S", "Q"):
            v = take(4)
            if v is None:
                break
            i += 4
            px = [cx + v[k] if rel else v[k] for k in (0, 2)]
            py = [cy + v[k] if rel else v[k] for k in (1, 3)]
            xs.extend(px)
            ys.extend(py)
            cx, cy = px[1], py[1]
        elif up == "A":
            v = take(7)
            if v is None:
                break
            i += 7
            cx = cx + v[5] if rel else v[5]
            cy = cy + v[6] if rel else v[6]
            xs.append(cx)
            ys.append(cy)
        else:
            i += 1

    if not xs or not ys:
        return None
    return (min(xs), min(ys), max(xs), max(ys))


def primitive_local_bbox(elem: ET.Element, tag: str | None = None) -> tuple[float, float, float, float] | None:
    tg = tag or local_tag(elem)
    if tg == "circle":
        cx = parse_svg_num(elem.attrib.get("cx"))
        cy = parse_svg_num(elem.attrib.get("cy"))
        r = parse_svg_num(elem.attrib.get("r"))
        return (cx - r, cy - r, cx + r, cy + r)
    if tg in ("rect", "image"):
        w_raw = elem.attrib.get("width", "0")
        if "%" in w_raw:
            return None
        x = parse_svg_num(elem.attrib.get("x"))
        y = parse_svg_num(elem.attrib.get("y"))
        w = parse_svg_num(w_raw)
        h = parse_svg_num(elem.attrib.get("height"))
        return (min(x, x + w), min(y, y + h), max(x, x + w), max(y, y + h))
    if tg == "line":
        x1 = parse_svg_num(elem.attrib.get("x1"))
        y1 = parse_svg_num(elem.attrib.get("y1"))
        x2 = parse_svg_num(elem.attrib.get("x2"))
        y2 = parse_svg_num(elem.attrib.get("y2"))
        return (min(x1, x2), min(y1, y2), max(x1, x2), max(y1, y2))
    if tg in ("polyline", "polygon"):
        nums = [float(v) for v in NUM_RE.findall(elem.attrib.get("points", ""))]
        if len(nums) < 2:
            return None
        xs, ys = nums[0::2], nums[1::2]
        return (min(xs), min(ys), max(xs), max(ys))
    if tg == "path":
        return parse_path_bbox(elem.attrib.get("d"))
    if tg == "text":
        x = parse_svg_num(elem.attrib.get("x"))
        y = parse_svg_num(elem.attrib.get("y"))
        fs = parse_svg_num(get_style_prop(elem, "font-size"), 10.0)
        txt = "".join(elem.itertext())
        tl = parse_svg_num(elem.attrib.get("textLength"), -1.0)
        w = tl if tl > 0 else max(len(txt.splitlines()[0]) if txt else 0, 1) * fs * 0.56
        anchor = (get_style_prop(elem, "text-anchor") or "start").strip()
        lx0 = -0.5 * w if anchor == "middle" else (-w if anchor == "end" else 0.0)
        return (x + lx0, y - 0.8 * fs, x + lx0 + w, y + 0.25 * fs)
    return None


def apply_axis_trans(val: float, trans: str | None) -> float | None:
    tr = (trans or "identity").strip().lower()
    if tr in ("identity", "linear", "discrete", "date", "time", ""):
        return val
    if tr in ("log-10", "log10"):
        return math.log10(val) if val > 0 else None
    if tr in ("log-2", "log2"):
        return math.log2(val) if val > 0 else None
    if tr in ("ln", "log", "log-e"):
        return math.log(val) if val > 0 else None
    if tr in ("sqrt", "square-root"):
        return math.sqrt(val) if val >= 0 else None
    if tr in ("reverse", "rev"):
        return -val
    return val


def panel_rendered_to_px(panel: dict[str, Any], x_ren: float, y_ren: float) -> tuple[float, float] | None:
    bb = panel.get("bbox_pt")
    xd = panel.get("x_domain")
    yd = panel.get("y_domain")
    if not bb or not xd or not yd or len(bb) != 4 or len(xd) != 2 or len(yd) != 2:
        return None
    x0, y0, x1, y1 = [float(v) for v in bb]
    xd0, xd1 = float(xd[0]), float(xd[1])
    yd0, yd1 = float(yd[0]), float(yd[1])
    if xd1 == xd0 or yd1 == yd0:
        return None
    vx, vy = (y_ren, x_ren) if panel.get("flipped") else (x_ren, y_ren)
    px = x0 + (vx - xd0) / (xd1 - xd0) * (x1 - x0)
    py = y1 - (vy - yd0) / (yd1 - yd0) * (y1 - y0)
    return (px, py)


def panel_px_to_rendered(panel: dict[str, Any], px: float, py: float) -> tuple[float, float] | None:
    bb = panel.get("bbox_pt")
    xd = panel.get("x_domain")
    yd = panel.get("y_domain")
    if not bb or not xd or not yd or len(bb) != 4 or len(xd) != 2 or len(yd) != 2:
        return None
    x0, y0, x1, y1 = [float(v) for v in bb]
    xd0, xd1 = float(xd[0]), float(xd[1])
    yd0, yd1 = float(yd[0]), float(yd[1])
    if x1 == x0 or y1 == y0:
        return None
    vx = xd0 + (px - x0) / (x1 - x0) * (xd1 - xd0)
    vy = yd0 + (y1 - py) / (y1 - y0) * (yd1 - yd0)
    return (vy, vx) if panel.get("flipped") else (vx, vy)


@dataclass
class SemanticSceneGraph:
    """In-memory typed scene graph uniting SVG DOM, Engine IR, and Safe Edit Contracts."""

    bundle: GlossBundle
    tree: ET.ElementTree
    root: ET.Element
    width_pt: float
    height_pt: float
    el_by_id: dict[str, ET.Element] = field(default_factory=dict)
    g_by_leaf: dict[str, ET.Element] = field(default_factory=dict)
    els_by_leaf: dict[str, list[ET.Element]] = field(default_factory=dict)
    el_meta_by_id: dict[str, dict[str, Any]] = field(default_factory=dict)
    leaf_by_id: dict[str, dict[str, Any]] = field(default_factory=dict)
    lineage_by_leaf: dict[str, dict[str, Any]] = field(default_factory=dict)
    panel_by_id: dict[str, dict[str, Any]] = field(default_factory=dict)
    layer_by_id: dict[int, dict[str, Any]] = field(default_factory=dict)
    layer_by_sem_key: dict[str, dict[str, Any]] = field(default_factory=dict)
    scale_by_id: dict[str, dict[str, Any]] = field(default_factory=dict)
    scale_by_sem_key: dict[str, dict[str, Any]] = field(default_factory=dict)
    label_links: dict[str, dict[str, Any]] = field(default_factory=dict)
    role_contracts: dict[str, dict[str, Any]] = field(default_factory=dict)

    @classmethod
    def from_bundle(cls, bundle: GlossBundle) -> "SemanticSceneGraph":
        svg_text = bundle.read_text("scene/scene.svg")
        root = ET.fromstring(svg_text)
        tree = ET.ElementTree(root)

        am = bundle.asset_map
        page = am.get("page") or {}
        ir = am.get("ir") or {}
        scene = am.get("scene") or {}

        w_pt = float(page.get("width_pt") or 504.0)
        h_pt = float(page.get("height_pt") or 360.0)

        el_by_id: dict[str, ET.Element] = {}
        g_by_leaf: dict[str, ET.Element] = {}
        els_by_leaf: dict[str, list[ET.Element]] = {}
        seq = 0

        def walk(node: ET.Element, in_skip: bool, cur_leaf: str | None) -> None:
            nonlocal seq
            tg = local_tag(node)
            skip = in_skip or (tg in SKIP_CONTAINERS) or (node.attrib.get("data-gloss-overlay") == "true")
            leaf = cur_leaf
            if not skip and tg == "g":
                lid = node.attrib.get("data-gloss-leaf")
                if lid is None:
                    gid = node.attrib.get("id", "")
                    if re.match(r"^L\d+$", gid):
                        lid = gid
                if lid:
                    leaf = lid
                    g_by_leaf.setdefault(lid, node)
            if not skip and tg in PRIM_TAGS:
                seq += 1
                eid = node.attrib.get("data-gloss-el") or f"E{seq:04d}"
                node.attrib["data-gloss-el"] = eid
                el_by_id[eid] = node
                if leaf is not None:
                    els_by_leaf.setdefault(leaf, []).append(node)
            for ch in node:
                walk(ch, skip, leaf)

        walk(root, False, None)

        leaf_by_id = {str(lf["leaf_id"]): lf for lf in bundle.leaves if lf.get("leaf_id")}
        el_meta_by_id = {str(em["element_id"]): em for em in bundle.elements if em.get("element_id")}
        lineage_by_leaf = {str(ln["leaf_id"]): ln for ln in (am.get("lineage") or []) if ln.get("leaf_id")}
        panel_by_id = {str(p["panel_id"]): p for p in (ir.get("panels") or []) if p.get("panel_id")}

        layer_by_id: dict[int, dict[str, Any]] = {}
        layer_by_sem_key: dict[str, dict[str, Any]] = {}
        for lyr in ir.get("layers") or []:
            if lyr.get("layer_id") is not None:
                layer_by_id[int(lyr["layer_id"])] = lyr
            if lyr.get("semantic_key"):
                layer_by_sem_key[str(lyr["semantic_key"])] = lyr

        scale_by_id: dict[str, dict[str, Any]] = {}
        scale_by_sem_key: dict[str, dict[str, Any]] = {}
        for sc in ir.get("scales") or []:
            if sc.get("scale_id"):
                scale_by_id[str(sc["scale_id"])] = sc
            if sc.get("semantic_key"):
                scale_by_sem_key[str(sc["semantic_key"])] = sc

        label_links = {
            str(lk["label_element_id"]): dict(lk)
            for lk in (scene.get("label_links") or [])
            if lk.get("label_element_id")
        }

        return cls(
            bundle=bundle,
            tree=tree,
            root=root,
            width_pt=w_pt,
            height_pt=h_pt,
            el_by_id=el_by_id,
            g_by_leaf=g_by_leaf,
            els_by_leaf=els_by_leaf,
            el_meta_by_id=el_meta_by_id,
            leaf_by_id=leaf_by_id,
            lineage_by_leaf=lineage_by_leaf,
            panel_by_id=panel_by_id,
            layer_by_id=layer_by_id,
            layer_by_sem_key=layer_by_sem_key,
            scale_by_id=scale_by_id,
            scale_by_sem_key=scale_by_sem_key,
            label_links=label_links,
            role_contracts=dict(scene.get("role_contracts") or {}),
        )

    def resolve_entity_anchors(
        self,
        entity_values: list[str],
        entity_role: str | None = None,
        *,
        allow_multiple: bool = False,
    ) -> list[dict[str, Any]]:
        """Locate SVG pixel anchors `(px, py)` and element IDs for given entity identifiers."""
        wanted = {str(v).strip() for v in entity_values if str(v).strip()}
        if not wanted:
            return []

        raw_hits_by_table: dict[str, dict[int, str]] = {}
        col_hits_by_table: dict[str, dict[int, str]] = {}

        for ent in self.bundle.asset_map.get("entities") or []:
            if entity_role and ent.get("entity_role") != entity_role and ent.get("name") != entity_role:
                continue
            for bind in ent.get("bindings") or []:
                tid = bind.get("table_id")
                axis = bind.get("axis", "row")
                col = bind.get("column")
                if not tid:
                    continue
                if axis == "row" and col:
                    loaded = self.bundle.load_table(tid)
                    if not loaded:
                        continue
                    _, rows = loaded
                    delim = bind.get("delimiter")
                    for r in rows:
                        val = (r.get(col) or "").strip()
                        rid_s = r.get("_row_id", "")
                        if not rid_s.isdigit():
                            continue
                        if val in wanted:
                            raw_hits_by_table.setdefault(tid, {})[int(rid_s)] = val
                        elif delim and delim in val:
                            for part in val.split(str(delim)):
                                p_clean = part.strip()
                                if p_clean in wanted:
                                    raw_hits_by_table.setdefault(tid, {})[int(rid_s)] = p_clean
                                    break
                elif axis == "col":
                    mcols = self.bundle.matrix_colnames(tid)
                    for idx, cname in enumerate(mcols, start=1):
                        if cname in wanted:
                            col_hits_by_table.setdefault(tid, {})[idx] = cname

        anchors: list[dict[str, Any]] = []
        seen_entities: set[str] = set()
        seen_el_keys: set[tuple[str, str]] = set()

        # 1. Check standard ggplot/base layers via built_table -> _raw_row_id
        for lyr_id, lyr in self.layer_by_id.items():
            geom = str(lyr.get("geom") or "")
            if geom in ("GeomText", "GeomLabel", "GeomTextRepel", "GeomLabelRepel"):
                continue
            rtid = lyr.get("raw_table")
            btid = lyr.get("built_table")
            if rtid in raw_hits_by_table and btid:
                hit_map = raw_hits_by_table[rtid]
                loaded_b = self.bundle.load_table(btid)
                if not loaded_b:
                    continue
                _, brows = loaded_b
                overrides = self.bundle.point_row_overrides(lyr)
                brow_to_ent: dict[int, tuple[str, dict[str, str]]] = {}
                for br in brows:
                    brid_s = br.get("_row_id", "")
                    rr_s = overrides.get(brid_s, br.get("_raw_row_id", ""))
                    if rr_s.isdigit() and int(rr_s) in hit_map and brid_s.isdigit():
                        brow_to_ent[int(brid_s)] = (hit_map[int(rr_s)], br)
                    elif rtid == btid and brid_s.isdigit() and int(brid_s) in hit_map:
                        brow_to_ent[int(brid_s)] = (hit_map[int(brid_s)], br)

                for lid, lin in self.lineage_by_leaf.items():
                    if lin.get("layer_id") != lyr_id:
                        continue
                    pid = lin.get("panel_id")
                    pan = self.panel_by_id.get(str(pid)) if pid else None
                    # Direct element hit
                    for eid, em in self.el_meta_by_id.items():
                        if em.get("leaf_id") != lid:
                            continue
                        br_id = em.get("built_row_id")
                        if br_id is not None and int(br_id) in brow_to_ent:
                            ent_val, _ = brow_to_ent[int(br_id)]
                            if not allow_multiple and ent_val in seen_entities:
                                continue
                            if (lid, eid) in seen_el_keys:
                                continue
                            x0, y0, x1, y1 = em.get("bbox_x0"), em.get("bbox_y0"), em.get("bbox_x1"), em.get("bbox_y1")
                            if None not in (x0, y0, x1, y1):
                                seen_entities.add(ent_val)
                                seen_el_keys.add((lid, eid))
                                anchors.append(
                                    {
                                        "entity": ent_val,
                                        "panel_id": pid,
                                        "leaf_id": lid,
                                        "element_id": eid,
                                        "anchor_pt": [
                                            round(0.5 * (float(x0) + float(x1)), 2),
                                            round(0.5 * (float(y0) + float(y1)), 2),
                                        ],
                                    }
                                )
                    # Dense raster fallback via panel coordinate projection
                    if pan:
                        for brid, (ent_val, br) in brow_to_ent.items():
                            if ent_val in seen_entities:
                                continue
                            xv, yv = parse_float(br.get("x")), parse_float(br.get("y"))
                            if xv is not None and yv is not None:
                                pxpy = panel_rendered_to_px(pan, xv, yv)
                                if pxpy:
                                    seen_entities.add(ent_val)
                                    anchors.append(
                                        {
                                            "entity": ent_val,
                                            "panel_id": pid,
                                            "leaf_id": lid,
                                            "element_id": None,
                                            "anchor_pt": [round(pxpy[0], 2), round(pxpy[1], 2)],
                                        }
                                    )

            # 2. Heatmap column entities via built_col_id
            if rtid in col_hits_by_table:
                chit_map = col_hits_by_table[rtid]
                for eid, em in self.el_meta_by_id.items():
                    bc_id = em.get("built_col_id")
                    if bc_id is not None and int(bc_id) in chit_map:
                        ent_val = chit_map[int(bc_id)]
                        if ent_val in seen_entities:
                            continue
                        x0, y0, x1, y1 = em.get("bbox_x0"), em.get("bbox_y0"), em.get("bbox_x1"), em.get("bbox_y1")
                        if None not in (x0, y0, x1, y1):
                            seen_entities.add(ent_val)
                            lid = str(em.get("leaf_id") or "")
                            pid = self.lineage_by_leaf.get(lid, {}).get("panel_id")
                            anchors.append(
                                {
                                    "entity": ent_val,
                                    "panel_id": pid,
                                    "leaf_id": lid,
                                    "element_id": eid,
                                    "anchor_pt": [
                                        round(0.5 * (float(x0) + float(x1)), 2),
                                        round(float(y0), 2),
                                    ],
                                }
                            )

        # 3. Analytical pixel projection for rasterized heatmap slices (use_raster = TRUE) via ir.orders + slice bbox_pt
        orders = (self.bundle.asset_map.get("ir") or {}).get("orders") or {}
        if orders:
            body_panels = [
                p for p in self.panel_by_id.values() if p.get("panel_role") == "heatmap_body" and p.get("bbox_pt")
            ]
            raster_panel_ids = {
                str(self.lineage_by_leaf.get(str(em.get("leaf_id") or ""), {}).get("panel_id") or "")
                for em in self.el_meta_by_id.values()
                if em.get("tag") == "image"
            }
            seen_raster: set[tuple[str, str]] = set()
            for safe_nm, ord_doc in orders.items():
                hm_nm = str(ord_doc.get("heatmap") or safe_nm)
                hm_pans = [p for p in body_panels if str((p.get("facet_vars") or {}).get("heatmap") or "") == hm_nm] or body_panels
                # Row entities (e.g. genes on rasterized 240-gene heatmap)
                for r_sl in ord_doc.get("row_order") or []:
                    s_idx = int(r_sl.get("slice") or 1)
                    lbls = [str(x) for x in (r_sl.get("labels") or [])]
                    if not lbls:
                        continue
                    match_pans = [p for p in hm_pans if int((p.get("facet_vars") or {}).get("row_slice") or 1) == s_idx]
                    if not match_pans:
                        continue
                    pan = match_pans[0]
                    bb = [float(v) for v in pan["bbox_pt"]]
                    if len(bb) != 4 or bb[3] <= bb[1]:
                        continue
                    pid = str(pan.get("panel_id") or "")
                    is_raster_pan = pid in raster_panel_ids
                    raster_lid = next(
                        (lid for lid, ln in self.lineage_by_leaf.items() if ln.get("panel_id") == pid),
                        None,
                    )
                    n_r = len(lbls)
                    for pos, lbl in enumerate(lbls):
                        if lbl in wanted and (lbl not in seen_entities or (is_raster_pan and (pid, lbl) not in seen_raster)):
                            seen_entities.add(lbl)
                            seen_raster.add((pid, lbl))
                            cy = bb[1] + (pos + 0.5) / n_r * (bb[3] - bb[1])
                            cx = 0.5 * (bb[0] + bb[2])
                            anchors.append(
                                {
                                    "entity": lbl,
                                    "panel_id": pid,
                                    "leaf_id": raster_lid,
                                    "element_id": None,
                                    "resolution": "analytical_raster_row",
                                    "anchor_pt": [round(cx, 2), round(cy, 2)],
                                    "slice_band_pt": [round(bb[0], 2), round(bb[1] + pos / n_r * (bb[3] - bb[1]), 2), round(bb[2], 2), round(bb[1] + (pos + 1) / n_r * (bb[3] - bb[1]), 2)],
                                }
                            )
                # Column entities (e.g. patients on rasterized heatmap)
                for c_sl in ord_doc.get("column_order") or []:
                    s_idx = int(c_sl.get("slice") or 1)
                    lbls = [str(x) for x in (c_sl.get("labels") or [])]
                    if not lbls:
                        continue
                    match_pans = [p for p in hm_pans if int((p.get("facet_vars") or {}).get("col_slice") or 1) == s_idx]
                    if not match_pans:
                        continue
                    pan = match_pans[0]
                    bb = [float(v) for v in pan["bbox_pt"]]
                    if len(bb) != 4 or bb[2] <= bb[0]:
                        continue
                    pid = str(pan.get("panel_id") or "")
                    is_raster_pan = pid in raster_panel_ids
                    raster_lid = next(
                        (lid for lid, ln in self.lineage_by_leaf.items() if ln.get("panel_id") == pid),
                        None,
                    )
                    n_c = len(lbls)
                    for pos, lbl in enumerate(lbls):
                        if lbl in wanted and (lbl not in seen_entities or (is_raster_pan and (pid, lbl) not in seen_raster)):
                            seen_entities.add(lbl)
                            seen_raster.add((pid, lbl))
                            cx = bb[0] + (pos + 0.5) / n_c * (bb[2] - bb[0])
                            cy = bb[1]
                            anchors.append(
                                {
                                    "entity": lbl,
                                    "panel_id": pid,
                                    "leaf_id": raster_lid,
                                    "element_id": None,
                                    "resolution": "analytical_raster_col",
                                    "anchor_pt": [round(cx, 2), round(cy, 2)],
                                    "slice_band_pt": [round(bb[0] + pos / n_c * (bb[2] - bb[0]), 2), round(bb[1], 2), round(bb[0] + (pos + 1) / n_c * (bb[2] - bb[0]), 2), round(bb[3], 2)],
                                }
                            )

        # 4. Exact scene-text fallback for base/circlize/unbridged labeled diagrams (e.g. chord sector labels)
        if len(seen_entities) < len(wanted):
            for tx in self.bundle.texts:
                txt = str(tx.get("text") or "").strip()
                if txt in wanted and txt not in seen_entities:
                    eid = tx.get("element_id")
                    em = self.el_meta_by_id.get(str(eid), {}) if eid else {}
                    x0, y0, x1, y1 = em.get("bbox_x0"), em.get("bbox_y0"), em.get("bbox_x1"), em.get("bbox_y1")
                    if None not in (x0, y0, x1, y1):
                        seen_entities.add(txt)
                        lid = str(tx.get("leaf_id") or em.get("leaf_id") or "")
                        anchors.append(
                            {
                                "entity": txt,
                                "panel_id": self.lineage_by_leaf.get(lid, {}).get("panel_id"),
                                "leaf_id": lid or None,
                                "element_id": str(eid) if eid else None,
                                "resolution": "scene_text_anchor",
                                "anchor_pt": [round(0.5 * (float(x0) + float(x1)), 2), round(0.5 * (float(y0) + float(y1)), 2)],
                            }
                        )

        return anchors
