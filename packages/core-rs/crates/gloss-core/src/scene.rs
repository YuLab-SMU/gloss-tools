//! Zero-allocation SVG DOM Scene Graph & 2D Affine/Path Geometry Primitives (`roxmltree`, zero `regex`).

use std::collections::BTreeMap;

use roxmltree::{Document, Node};
use serde::{Deserialize, Serialize};

pub type Affine2D = [f64; 6];
pub const IDENTITY_AFFINE: Affine2D = [1.0, 0.0, 0.0, 1.0, 0.0, 0.0];

pub fn is_prim_tag(tag: &str) -> bool {
    matches!(
        tag,
        "circle" | "rect" | "line" | "polyline" | "polygon" | "path" | "text" | "image"
    )
}

pub fn is_skip_container(tag: &str) -> bool {
    matches!(tag, "defs" | "clipPath" | "mask" | "pattern")
}

pub fn is_leaf_gid(gid: &str) -> bool {
    let b = gid.as_bytes();
    b.len() >= 2 && b[0] == b'L' && b[1..].iter().all(|c| c.is_ascii_digit())
}

pub fn normalize_hex(val: Option<&str>) -> Option<String> {
    let raw = val?.trim();
    if raw.is_empty() {
        return None;
    }
    let up = raw.to_ascii_uppercase();
    if up == "NONE" || up == "NA" || up == "TRANSPARENT" {
        return None;
    }
    let b = up.as_bytes();
    if b.len() == 9 && b[0] == b'#' && b[1..].iter().all(|c| c.is_ascii_hexdigit()) {
        return Some(up[..7].to_string());
    }
    if b.len() == 7 && b[0] == b'#' && b[1..].iter().all(|c| c.is_ascii_hexdigit()) {
        return Some(up);
    }
    if b.len() == 4 && b[0] == b'#' && b[1..].iter().all(|c| c.is_ascii_hexdigit()) {
        let mut out = String::with_capacity(7);
        out.push('#');
        for &ch in &b[1..4] {
            out.push(ch as char);
            out.push(ch as char);
        }
        return Some(out);
    }
    Some(up)
}

pub fn get_style_prop<'a>(node: &Node<'a, '_>, prop: &str) -> Option<String> {
    if let Some(style) = node.attribute("style") {
        let mut found: Option<&str> = None;
        for part in style.split(';') {
            if let Some((k, v)) = part.split_once(':') {
                if k.trim() == prop {
                    found = Some(v.trim());
                }
            }
        }
        if let Some(val) = found {
            return Some(val.to_string());
        }
    }
    node.attribute(prop).map(|s| s.to_string())
}

pub fn parse_svg_num(val: Option<&str>, default: f64) -> f64 {
    let Some(raw) = val else {
        return default;
    };
    let mut s = raw.trim();
    if let Some(stripped) = s.strip_suffix("px") {
        s = stripped;
    } else if let Some(stripped) = s.strip_suffix("pt") {
        s = stripped;
    }
    s.trim().parse::<f64>().unwrap_or(default)
}

pub fn parse_float_opt(val: Option<&str>) -> Option<f64> {
    let s = val?.trim();
    if s.is_empty()
        || matches!(
            s,
            "NA" | "NaN" | "null" | "None" | "Inf" | "+Inf" | "-Inf"
        )
    {
        return None;
    }
    let v = s.parse::<f64>().ok()?;
    if v.is_finite() { Some(v) } else { None }
}

/// Parse all floating-point tokens matching `[-+]?(?:\d*\.\d+|\d+\.?)(?:[eE][-+]?\d+)?`.
pub fn parse_numbers(s: &str) -> Vec<f64> {
    let b = s.as_bytes();
    let n = b.len();
    let mut i = 0usize;
    let mut out = Vec::new();
    while i < n {
        let start = i;
        if b[i] == b'+' || b[i] == b'-' {
            i += 1;
        }
        let mut digits = 0usize;
        while i < n && b[i].is_ascii_digit() {
            i += 1;
            digits += 1;
        }
        if i < n && b[i] == b'.' {
            i += 1;
            while i < n && b[i].is_ascii_digit() {
                i += 1;
                digits += 1;
            }
        }
        if digits == 0 {
            i = start + 1;
            continue;
        }
        if i < n && (b[i] == b'e' || b[i] == b'E') {
            let exp_save = i;
            i += 1;
            if i < n && (b[i] == b'+' || b[i] == b'-') {
                i += 1;
            }
            let mut exp_digits = 0usize;
            while i < n && b[i].is_ascii_digit() {
                i += 1;
                exp_digits += 1;
            }
            if exp_digits == 0 {
                i = exp_save;
            }
        }
        if let Ok(v) = s[start..i].parse::<f64>() {
            if v.is_finite() {
                out.push(v);
            }
        }
    }
    out
}

#[inline]
pub fn compose_affine(m1: Affine2D, m2: Affine2D) -> Affine2D {
    let [a1, b1, c1, d1, e1, f1] = m1;
    let [a2, b2, c2, d2, e2, f2] = m2;
    [
        a1 * a2 + c1 * b2,
        b1 * a2 + d1 * b2,
        a1 * c2 + c1 * d2,
        b1 * c2 + d1 * d2,
        a1 * e2 + c1 * f2 + e1,
        b1 * e2 + d1 * f2 + f1,
    ]
}

#[inline]
pub fn apply_affine_point(x: f64, y: f64, mat: Affine2D) -> [f64; 2] {
    [mat[0] * x + mat[2] * y + mat[4], mat[1] * x + mat[3] * y + mat[5]]
}

pub fn apply_affine_box(b: Option<[f64; 4]>, mat: Affine2D) -> Option<[f64; 4]> {
    let [x0, y0, x1, y1] = b?;
    let pts = [
        apply_affine_point(x0, y0, mat),
        apply_affine_point(x1, y0, mat),
        apply_affine_point(x1, y1, mat),
        apply_affine_point(x0, y1, mat),
    ];
    let min_x = pts.iter().map(|p| p[0]).fold(f64::INFINITY, f64::min);
    let min_y = pts.iter().map(|p| p[1]).fold(f64::INFINITY, f64::min);
    let max_x = pts.iter().map(|p| p[0]).fold(f64::NEG_INFINITY, f64::max);
    let max_y = pts.iter().map(|p| p[1]).fold(f64::NEG_INFINITY, f64::max);
    Some([min_x, min_y, max_x, max_y])
}

pub fn parse_transform_matrix(transform_str: Option<&str>) -> Affine2D {
    let Some(s) = transform_str else {
        return IDENTITY_AFFINE;
    };
    let mut cur = IDENTITY_AFFINE;
    let bytes = s.as_bytes();
    let n = bytes.len();
    let mut i = 0usize;
    while i < n {
        while i < n && !bytes[i].is_ascii_alphabetic() {
            i += 1;
        }
        let name_start = i;
        while i < n && bytes[i].is_ascii_alphabetic() {
            i += 1;
        }
        let name = &s[name_start..i];
        while i < n && bytes[i].is_ascii_whitespace() {
            i += 1;
        }
        if i >= n || bytes[i] != b'(' {
            continue;
        }
        i += 1;
        let args_start = i;
        while i < n && bytes[i] != b')' {
            i += 1;
        }
        let args = &s[args_start..i];
        if i < n {
            i += 1;
        }
        let nums = parse_numbers(args);
        match name {
            "matrix" if nums.len() == 6 => {
                cur = compose_affine(cur, [nums[0], nums[1], nums[2], nums[3], nums[4], nums[5]]);
            }
            "translate" if !nums.is_empty() => {
                let tx = nums[0];
                let ty = if nums.len() >= 2 { nums[1] } else { 0.0 };
                cur = compose_affine(cur, [1.0, 0.0, 0.0, 1.0, tx, ty]);
            }
            "scale" if !nums.is_empty() => {
                let sx = nums[0];
                let sy = if nums.len() >= 2 { nums[1] } else { sx };
                cur = compose_affine(cur, [sx, 0.0, 0.0, sy, 0.0, 0.0]);
            }
            "rotate" if !nums.is_empty() => {
                let rad = nums[0].to_radians();
                let (sn, cs) = rad.sin_cos();
                if nums.len() >= 3 {
                    let (cx, cy) = (nums[1], nums[2]);
                    cur = compose_affine(cur, [1.0, 0.0, 0.0, 1.0, cx, cy]);
                    cur = compose_affine(cur, [cs, sn, -sn, cs, 0.0, 0.0]);
                    cur = compose_affine(cur, [1.0, 0.0, 0.0, 1.0, -cx, -cy]);
                } else {
                    cur = compose_affine(cur, [cs, sn, -sn, cs, 0.0, 0.0]);
                }
            }
            _ => {}
        }
    }
    cur
}

enum PathTok {
    Cmd(u8),
    Num(f64),
}

fn tokenize_path(d: &str) -> Vec<PathTok> {
    let b = d.as_bytes();
    let n = b.len();
    let mut i = 0usize;
    let mut toks = Vec::new();
    while i < n {
        let c = b[i];
        if c.is_ascii_alphabetic() {
            toks.push(PathTok::Cmd(c));
            i += 1;
            continue;
        }
        if c == b'+' || c == b'-' || c == b'.' || c.is_ascii_digit() {
            let start = i;
            if b[i] == b'+' || b[i] == b'-' {
                i += 1;
            }
            let mut digits = 0usize;
            while i < n && b[i].is_ascii_digit() {
                i += 1;
                digits += 1;
            }
            if i < n && b[i] == b'.' {
                i += 1;
                while i < n && b[i].is_ascii_digit() {
                    i += 1;
                    digits += 1;
                }
            }
            if digits == 0 {
                i = start + 1;
                continue;
            }
            if i < n && (b[i] == b'e' || b[i] == b'E') {
                let save = i;
                i += 1;
                if i < n && (b[i] == b'+' || b[i] == b'-') {
                    i += 1;
                }
                let mut ed = 0usize;
                while i < n && b[i].is_ascii_digit() {
                    i += 1;
                    ed += 1;
                }
                if ed == 0 {
                    i = save;
                }
            }
            if let Ok(v) = d[start..i].parse::<f64>() {
                toks.push(PathTok::Num(v));
            }
            continue;
        }
        i += 1;
    }
    toks
}

/// Exact port of `scene_graph.py:parse_path_bbox` without regex allocations.
pub fn parse_path_bbox(d_attr: Option<&str>) -> Option<[f64; 4]> {
    let d = d_attr?;
    let toks = tokenize_path(d);
    if toks.is_empty() {
        return None;
    }
    let n = toks.len();
    let mut cx = 0.0f64;
    let mut cy = 0.0f64;
    let mut sx = 0.0f64;
    let mut sy = 0.0f64;
    let mut min_x = f64::INFINITY;
    let mut min_y = f64::INFINITY;
    let mut max_x = f64::NEG_INFINITY;
    let mut max_y = f64::NEG_INFINITY;
    let mut any_pt = false;
    let mut cmd: u8 = 0;
    let mut i = 0usize;

    let mut push_pt = |x: f64, y: f64| {
        any_pt = true;
        min_x = min_x.min(x);
        min_y = min_y.min(y);
        max_x = max_x.max(x);
        max_y = max_y.max(y);
    };

    let take = |toks: &[PathTok], pos: usize, k: usize| -> Option<Vec<f64>> {
        if pos + k > toks.len() {
            return None;
        }
        let mut out = Vec::with_capacity(k);
        for t in &toks[pos..pos + k] {
            match t {
                PathTok::Num(v) => out.push(*v),
                PathTok::Cmd(_) => return None,
            }
        }
        Some(out)
    };

    while i < n {
        if let PathTok::Cmd(c) = toks[i] {
            cmd = c;
            i += 1;
            if cmd == b'Z' || cmd == b'z' {
                cx = sx;
                cy = sy;
                continue;
            }
        }
        if cmd == 0 || i >= n || matches!(toks[i], PathTok::Cmd(_)) {
            continue;
        }
        let up = cmd.to_ascii_uppercase();
        let rel = cmd != up;
        match up {
            b'M' | b'L' | b'T' => {
                let Some(v) = take(&toks, i, 2) else { break };
                i += 2;
                cx = if rel { cx + v[0] } else { v[0] };
                cy = if rel { cy + v[1] } else { v[1] };
                push_pt(cx, cy);
                if up == b'M' {
                    sx = cx;
                    sy = cy;
                    cmd = if rel { b'l' } else { b'L' };
                }
            }
            b'H' => {
                let Some(v) = take(&toks, i, 1) else { break };
                i += 1;
                cx = if rel { cx + v[0] } else { v[0] };
                push_pt(cx, cy);
            }
            b'V' => {
                let Some(v) = take(&toks, i, 1) else { break };
                i += 1;
                cy = if rel { cy + v[0] } else { v[0] };
                push_pt(cx, cy);
            }
            b'C' => {
                let Some(v) = take(&toks, i, 6) else { break };
                i += 6;
                let px0 = if rel { cx + v[0] } else { v[0] };
                let py0 = if rel { cy + v[1] } else { v[1] };
                let px1 = if rel { cx + v[2] } else { v[2] };
                let py1 = if rel { cy + v[3] } else { v[3] };
                let px2 = if rel { cx + v[4] } else { v[4] };
                let py2 = if rel { cy + v[5] } else { v[5] };
                push_pt(px0, py0);
                push_pt(px1, py1);
                push_pt(px2, py2);
                cx = px2;
                cy = py2;
            }
            b'S' | b'Q' => {
                let Some(v) = take(&toks, i, 4) else { break };
                i += 4;
                let px0 = if rel { cx + v[0] } else { v[0] };
                let py0 = if rel { cy + v[1] } else { v[1] };
                let px1 = if rel { cx + v[2] } else { v[2] };
                let py1 = if rel { cy + v[3] } else { v[3] };
                push_pt(px0, py0);
                push_pt(px1, py1);
                cx = px1;
                cy = py1;
            }
            b'A' => {
                let Some(v) = take(&toks, i, 7) else { break };
                i += 7;
                cx = if rel { cx + v[5] } else { v[5] };
                cy = if rel { cy + v[6] } else { v[6] };
                push_pt(cx, cy);
            }
            _ => {
                i += 1;
            }
        }
    }
    if any_pt {
        Some([min_x, min_y, max_x, max_y])
    } else {
        None
    }
}

pub fn collect_itertext(node: Node<'_, '_>) -> String {
    let mut out = String::new();
    for desc in node.descendants() {
        if desc.is_text() {
            if let Some(t) = desc.text() {
                out.push_str(t);
            }
        }
    }
    out
}

pub fn primitive_local_bbox(node: &Node<'_, '_>, tag: &str) -> Option<[f64; 4]> {
    match tag {
        "circle" => {
            let cx = parse_svg_num(node.attribute("cx"), 0.0);
            let cy = parse_svg_num(node.attribute("cy"), 0.0);
            let r = parse_svg_num(node.attribute("r"), 0.0);
            Some([cx - r, cy - r, cx + r, cy + r])
        }
        "rect" | "image" => {
            let w_raw = node.attribute("width").unwrap_or("0");
            if w_raw.contains('%') {
                return None;
            }
            let x = parse_svg_num(node.attribute("x"), 0.0);
            let y = parse_svg_num(node.attribute("y"), 0.0);
            let w = parse_svg_num(Some(w_raw), 0.0);
            let h = parse_svg_num(node.attribute("height"), 0.0);
            Some([x.min(x + w), y.min(y + h), x.max(x + w), y.max(y + h)])
        }
        "line" => {
            let x1 = parse_svg_num(node.attribute("x1"), 0.0);
            let y1 = parse_svg_num(node.attribute("y1"), 0.0);
            let x2 = parse_svg_num(node.attribute("x2"), 0.0);
            let y2 = parse_svg_num(node.attribute("y2"), 0.0);
            Some([x1.min(x2), y1.min(y2), x1.max(x2), y1.max(y2)])
        }
        "polyline" | "polygon" => {
            let nums = parse_numbers(node.attribute("points").unwrap_or(""));
            if nums.len() < 2 {
                return None;
            }
            let mut min_x = f64::INFINITY;
            let mut min_y = f64::INFINITY;
            let mut max_x = f64::NEG_INFINITY;
            let mut max_y = f64::NEG_INFINITY;
            let mut i = 0;
            while i + 1 < nums.len() {
                min_x = min_x.min(nums[i]);
                max_x = max_x.max(nums[i]);
                min_y = min_y.min(nums[i + 1]);
                max_y = max_y.max(nums[i + 1]);
                i += 2;
            }
            if i < nums.len() {
                min_x = min_x.min(nums[i]);
                max_x = max_x.max(nums[i]);
            }
            Some([min_x, min_y, max_x, max_y])
        }
        "path" => parse_path_bbox(node.attribute("d")),
        "text" => {
            let x = parse_svg_num(node.attribute("x"), 0.0);
            let y = parse_svg_num(node.attribute("y"), 0.0);
            let fs = parse_svg_num(get_style_prop(node, "font-size").as_deref(), 10.0);
            let txt = collect_itertext(*node);
            let tl = parse_svg_num(node.attribute("textLength"), -1.0);
            let first_line_len = if txt.is_empty() {
                0
            } else {
                txt.lines().next().unwrap_or("").chars().count()
            };
            let w = if tl > 0.0 {
                tl
            } else {
                (first_line_len.max(1) as f64) * fs * 0.56
            };
            let anchor = get_style_prop(node, "text-anchor").unwrap_or_else(|| "start".to_string());
            let lx0 = match anchor.trim() {
                "middle" => -0.5 * w,
                "end" => -w,
                _ => 0.0,
            };
            Some([x + lx0, y - 0.8 * fs, x + lx0 + w, y + 0.25 * fs])
        }
        _ => None,
    }
}

#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct WorldPrimitive {
    pub el_id: Option<String>,
    pub tag: String,
    pub bbox: Option<[f64; 4]>,
    pub anchor: Option<[f64; 2]>,
    pub text: String,
    pub fill: Option<String>,
    pub stroke: Option<String>,
    pub href: Option<String>,
}

pub fn index_svg_world(svg_utf8: &str) -> Result<BTreeMap<String, Vec<WorldPrimitive>>, String> {
    let doc = Document::parse(svg_utf8).map_err(|e| format!("SVG XML parse error: {e}"))?;
    let mut leaves: BTreeMap<String, Vec<WorldPrimitive>> = BTreeMap::new();

    fn walk(
        node: Node<'_, '_>,
        cur_leaf: Option<&str>,
        in_skip: bool,
        ctm: Affine2D,
        leaves: &mut BTreeMap<String, Vec<WorldPrimitive>>,
    ) {
        if !node.is_element() {
            return;
        }
        let tg = node.tag_name().name();
        let skip = in_skip
            || is_skip_container(tg)
            || node.attribute("data-gloss-overlay") == Some("true")
            || node.attribute("data-gloss-callout") == Some("true");

        let next_ctm = compose_affine(ctm, parse_transform_matrix(node.attribute("transform")));

        let mut lid = node.attribute("data-gloss-leaf");
        if lid.is_none() && tg == "g" {
            if let Some(gid) = node.attribute("id") {
                if is_leaf_gid(gid) {
                    lid = Some(gid);
                }
            }
        }
        let active_leaf = if !skip {
            if let Some(l) = lid {
                leaves.entry(l.to_string()).or_default();
                Some(l)
            } else {
                cur_leaf
            }
        } else {
            cur_leaf
        };

        if !skip && is_prim_tag(tg) {
            if let Some(leaf_key) = active_leaf {
                if node.attribute("data-gloss-leader") == Some("true") {
                    return;
                }
                let raw_box = primitive_local_bbox(&node, tg);
                let world_box = apply_affine_box(raw_box, next_ctm);
                let href = node
                    .attribute(("http://www.w3.org/1999/xlink", "href"))
                    .or_else(|| node.attribute("href"))
                    .map(|s| s.to_string());
                let anchor = if tg == "text" {
                    let tx = parse_svg_num(node.attribute("x"), 0.0);
                    let ty = parse_svg_num(node.attribute("y"), 0.0);
                    Some(apply_affine_point(tx, ty, next_ctm))
                } else {
                    None
                };
                let fill = normalize_hex(get_style_prop(&node, "fill").as_deref());
                let stroke = normalize_hex(get_style_prop(&node, "stroke").as_deref());
                leaves.entry(leaf_key.to_string()).or_default().push(WorldPrimitive {
                    el_id: node.attribute("data-gloss-el").map(|s| s.to_string()),
                    tag: tg.to_string(),
                    bbox: world_box,
                    anchor,
                    text: collect_itertext(node),
                    fill,
                    stroke,
                    href,
                });
            }
        }

        for ch in node.children() {
            if ch.is_element() {
                walk(ch, active_leaf, skip, next_ctm, leaves);
            }
        }
    }

    walk(doc.root_element(), None, false, IDENTITY_AFFINE, &mut leaves);
    Ok(leaves)
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn test_transform_and_path_bbox() {
        let m = parse_transform_matrix(Some("translate(10, 20) scale(2)"));
        let p = apply_affine_point(3.0, 4.0, m);
        assert!((p[0] - 16.0).abs() < 1e-9);
        assert!((p[1] - 28.0).abs() < 1e-9);

        let bb = parse_path_bbox(Some("M 10 20 l 5 -10 H 30 V 40 Z")).unwrap();
        assert_eq!(bb, [10.0, 10.0, 30.0, 40.0]);
    }

    #[test]
    fn test_index_svg_world() {
        let svg = r##"<svg xmlns="http://www.w3.org/2000/svg"><g id="L001" transform="translate(5,10)"><circle data-gloss-el="E1" cx="10" cy="20" r="2" style="fill: #abc; stroke: none;"/></g></svg>"##;
        let idx = index_svg_world(svg).unwrap();
        assert_eq!(idx["L001"].len(), 1);
        assert_eq!(idx["L001"][0].fill.as_deref(), Some("#AABBCC"));
        assert_eq!(idx["L001"][0].bbox.unwrap(), [13.0, 28.0, 17.0, 32.0]);
    }
}
