"""Deterministic Perceptual & Visual Honesty Gate (`perceptual_gate.py`, Points of View Upgrade).

Pure-Python, zero-dependency perceptual diagnostics grounded in Nature Methods'
*Points of View* canon (Bang Wong, Martin Krzywinski et al.). Cross-examines
immutable `.gloss/` tables, grammar IR, and SVG scene geometry to detect:
  1. Colorblindness (Protanopia / Deuteranopia / Tritanopia) categorical collisions (Machado 2009 + CIEDE2000)
  2. Grayscale luminance collapse & excessive categorical color overload
  3. Non-monotonic rainbow continuous ramps & uncentered/sequential ramps on signed diverging data
  4. Bar/area non-zero truncated baselines, dynamite bar+errorbar distribution concealment, small-n boxplots
  5. Severe opaque scatter overplotting (sweep-line bbox occlusion)
  6. Heatmap outlier dynamic-range compression & unclustered matrices
  7. Chrome clutter (gray ggplot canvas / dense grids) & distant discrete legend eye-travel friction

Severity stratification strictly separates `WARN` / `ADVISORY` perceptual guidance from hard
`FAIL` cryptographic/geometric integrity failures.
"""

from __future__ import annotations

from collections import defaultdict
import math
from pathlib import Path
import statistics
from typing import Any
import xml.etree.ElementTree as ET

from . import _core_bridge
from .bundle import GlossBundle, load_bundle, parse_float, quantile_r7
from .scene_graph import get_style_prop, local_tag, normalize_hex, parse_svg_num

# Machado et al. (2009) severity=1.0 dichromacy simulation matrices in linearized RGB space.
_CVD_MATRICES: dict[str, tuple[tuple[float, float, float], ...]] = {
    "protanopia": (
        (0.152286, 1.052583, -0.204868),
        (0.114503, 0.786281, 0.099216),
        (-0.003882, -0.048116, 1.051998),
    ),
    "deuteranopia": (
        (0.367322, 0.860646, -0.227968),
        (0.280085, 0.672501, 0.047413),
        (-0.011820, 0.042940, 0.968881),
    ),
    "tritanopia": (
        (1.255528, -0.076749, -0.178779),
        (-0.078411, 0.930809, 0.147602),
        (0.004733, 0.691367, 0.303900),
    ),
}


def hex_to_srgb01(hex_color: str | None) -> tuple[float, float, float] | None:
    """Convert `#RRGGBB` / `#RGB` / `#RRGGBBAA` to normalized sRGB `(r, g, b)` in `[0, 1]`."""
    nh = normalize_hex(hex_color)
    if not nh or len(nh) != 7 or not nh.startswith("#"):
        return None
    try:
        return (int(nh[1:3], 16) / 255.0, int(nh[3:5], 16) / 255.0, int(nh[5:7], 16) / 255.0)
    except ValueError:
        return None


def _srgb_to_linear(c: float) -> float:
    return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4


def _linear_to_srgb(c: float) -> float:
    c = max(0.0, min(1.0, c))
    return 12.92 * c if c <= 0.0031308 else 1.055 * (c ** (1.0 / 2.4)) - 0.055


def simulate_cvd_rgb(srgb: tuple[float, float, float], deficiency: str) -> tuple[float, float, float]:
    """Simulate color vision deficiency in linear RGB and convert back to sRGB `[0, 1]`."""
    mat = _CVD_MATRICES[deficiency]
    lr, lg, lb = (_srgb_to_linear(c) for c in srgb)
    sr = mat[0][0] * lr + mat[0][1] * lg + mat[0][2] * lb
    sg = mat[1][0] * lr + mat[1][1] * lg + mat[1][2] * lb
    sb = mat[2][0] * lr + mat[2][1] * lg + mat[2][2] * lb
    return (_linear_to_srgb(sr), _linear_to_srgb(sg), _linear_to_srgb(sb))


def srgb_to_lab(srgb: tuple[float, float, float]) -> tuple[float, float, float]:
    """Convert sRGB `[0, 1]` to CIE L*a*b* (D65 illuminant, 2° observer)."""
    r, g, b = (_srgb_to_linear(c) for c in srgb)
    x = (0.4124564 * r + 0.3575761 * g + 0.1804375 * b) / 0.95047
    y = (0.2126729 * r + 0.7151522 * g + 0.0721750 * b) / 1.00000
    z = (0.0193339 * r + 0.1191920 * g + 0.9503041 * b) / 1.08883

    def _f(t: float) -> float:
        return t ** (1.0 / 3.0) if t > 0.008856 else (7.787 * t) + (16.0 / 116.0)

    fx, fy, fz = _f(x), _f(y), _f(z)
    return (116.0 * fy - 16.0, 500.0 * (fx - fy), 200.0 * (fy - fz))


def ciede2000(lab1: tuple[float, float, float], lab2: tuple[float, float, float]) -> float:
    """Exact CIEDE2000 perceptual color difference (Sharma, Wu & Dalal 2005)."""
    L1, a1, b1 = lab1
    L2, a2, b2 = lab2
    C1 = math.hypot(a1, b1)
    C2 = math.hypot(a2, b2)
    C_bar = 0.5 * (C1 + C2)
    C_bar7 = C_bar**7
    G = 0.5 * (1.0 - math.sqrt(C_bar7 / (C_bar7 + 25.0**7))) if C_bar > 0 else 0.0
    a1p = (1.0 + G) * a1
    a2p = (1.0 + G) * a2
    C1p = math.hypot(a1p, b1)
    C2p = math.hypot(a2p, b2)

    def _hp(ap: float, b: float) -> float:
        if ap == 0.0 and b == 0.0:
            return 0.0
        deg = math.degrees(math.atan2(b, ap))
        return deg + 360.0 if deg < 0.0 else deg

    h1p = _hp(a1p, b1)
    h2p = _hp(a2p, b2)

    dLp = L2 - L1
    dCp = C2p - C1p
    if C1p * C2p == 0.0:
        dhp = 0.0
    else:
        diff = h2p - h1p
        if abs(diff) <= 180.0:
            dhp = diff
        elif diff > 180.0:
            dhp = diff - 360.0
        else:
            dhp = diff + 360.0
    dHp = 2.0 * math.sqrt(C1p * C2p) * math.sin(math.radians(dhp * 0.5))

    L_bar_p = 0.5 * (L1 + L2)
    C_bar_p = 0.5 * (C1p + C2p)
    if C1p * C2p == 0.0:
        h_bar_p = h1p + h2p
    elif abs(h1p - h2p) <= 180.0:
        h_bar_p = 0.5 * (h1p + h2p)
    elif (h1p + h2p) < 360.0:
        h_bar_p = 0.5 * (h1p + h2p + 360.0)
    else:
        h_bar_p = 0.5 * (h1p + h2p - 360.0)

    T = (
        1.0
        - 0.17 * math.cos(math.radians(h_bar_p - 30.0))
        + 0.24 * math.cos(math.radians(2.0 * h_bar_p))
        + 0.32 * math.cos(math.radians(3.0 * h_bar_p + 6.0))
        - 0.20 * math.cos(math.radians(4.0 * h_bar_p - 63.0))
    )
    d_theta = 30.0 * math.exp(-(((h_bar_p - 275.0) / 25.0) ** 2))
    C_bar_p7 = C_bar_p**7
    R_C = 2.0 * math.sqrt(C_bar_p7 / (C_bar_p7 + 25.0**7)) if C_bar_p > 0 else 0.0
    L_term = (L_bar_p - 50.0) ** 2
    S_L = 1.0 + (0.015 * L_term) / math.sqrt(20.0 + L_term)
    S_C = 1.0 + 0.045 * C_bar_p
    S_H = 1.0 + 0.015 * C_bar_p * T
    R_T = -math.sin(math.radians(2.0 * d_theta)) * R_C

    return math.sqrt(
        (dLp / S_L) ** 2
        + (dCp / S_C) ** 2
        + (dHp / S_H) ** 2
        + R_T * (dCp / S_C) * (dHp / S_H)
    )


def wcag_contrast_ratio(hex1: str, hex2: str) -> float | None:
    """Compute WCAG 2.1 contrast ratio in `[1.0, 21.0]` between two hex colors."""
    rgb1 = hex_to_srgb01(hex1)
    rgb2 = hex_to_srgb01(hex2)
    if rgb1 is None or rgb2 is None:
        return None

    def _rel_lum(srgb: tuple[float, float, float]) -> float:
        r, g, b = (_srgb_to_linear(c) for c in srgb)
        return 0.2126 * r + 0.7152 * g + 0.0722 * b

    l1, l2 = _rel_lum(rgb1), _rel_lum(rgb2)
    hi, lo = max(l1, l2), min(l1, l2)
    return (hi + 0.05) / (lo + 0.05)


def _color_delta_e(hex1: str, hex2: str, deficiency: str | None = None) -> float | None:
    rgb1 = hex_to_srgb01(hex1)
    rgb2 = hex_to_srgb01(hex2)
    if rgb1 is None or rgb2 is None:
        return None
    if deficiency:
        rgb1 = simulate_cvd_rgb(rgb1, deficiency)
        rgb2 = simulate_cvd_rgb(rgb2, deficiency)
    return ciede2000(srgb_to_lab(rgb1), srgb_to_lab(rgb2))


def _distribution_shape(vals: list[float]) -> dict[str, Any] | None:
    """Compute n, sample skewness, excess kurtosis, and Sarle's bimodality coefficient."""
    xs = sorted(v for v in vals if math.isfinite(v))
    n = len(xs)
    if n < 3:
        return None
    mu = statistics.fmean(xs)
    m2 = sum((x - mu) ** 2 for x in xs) / n
    if m2 <= 1e-18:
        return {
            "n": n,
            "mean": round(mu, 4),
            "median": round(quantile_r7(xs, 0.5), 4),
            "skewness": 0.0,
            "excess_kurtosis": 0.0,
            "bimodality_coeff": 0.0,
        }
    sd_pop = math.sqrt(m2)
    m3 = sum((x - mu) ** 3 for x in xs) / n
    m4 = sum((x - mu) ** 4 for x in xs) / n
    skew = m3 / (sd_pop**3)
    ex_kurt = (m4 / (m2**2)) - 3.0
    if n >= 4:
        denom = ex_kurt + (3.0 * ((n - 1) ** 2)) / ((n - 2) * (n - 3))
        bc = ((skew**2) + 1.0) / denom if denom > 1e-9 else 0.0
    else:
        bc = 0.0
    return {
        "n": n,
        "mean": round(mu, 4),
        "median": round(quantile_r7(xs, 0.5), 4),
        "q25": round(quantile_r7(xs, 0.25), 4),
        "q75": round(quantile_r7(xs, 0.75), 4),
        "skewness": round(skew, 4),
        "excess_kurtosis": round(ex_kurt, 4),
        "bimodality_coeff": round(bc, 4),
    }


def _index_derived_svg_styles(svg_root: ET.Element) -> dict[str, Any]:
    """Index per-element rendered styles and PoV overlay flags from an SVG tree."""
    el_styles: dict[str, dict[str, str | None]] = {}
    has_direct_labels = False
    for node in svg_root.iter():
        if node.attrib.get("data-gloss-direct-labels") == "true":
            has_direct_labels = True
        eid = node.attrib.get("data-gloss-el")
        if eid:
            el_styles[str(eid)] = {
                "fill": get_style_prop(node, "fill"),
                "stroke": get_style_prop(node, "stroke"),
                "fill_opacity": get_style_prop(node, "fill-opacity"),
                "opacity": get_style_prop(node, "opacity"),
                "stroke_dasharray": get_style_prop(node, "stroke-dasharray"),
            }
    return {"el_styles": el_styles, "has_direct_labels": has_direct_labels}


def _audit_color_scales(
    b: GlossBundle,
    findings: list[dict[str, Any]],
    rec_ops: list[dict[str, Any]],
    metrics: dict[str, Any],
    derived_info: dict[str, Any] | None = None,
) -> None:
    ir = (b.asset_map.get("ir") or {})
    scales = ir.get("scales") or []
    secondary_channels = {
        str(sc.get("aesthetic") or "").lower()
        for sc in scales
        if str(sc.get("aesthetic") or "").lower() in ("shape", "linetype")
    }

    # Build optional derived color & dasharray overrides per semantic token
    derived_token_hex: dict[str, str] = {}
    derived_token_dash: dict[str, set[str]] = defaultdict(set)
    if derived_info and b.elements:
        el_styles = derived_info.get("el_styles") or {}
        for em in b.elements:
            eid = str(em.get("element_id") or "")
            if not eid or eid not in el_styles:
                continue
            dst = el_styles[eid]
            fhex = normalize_hex(dst.get("fill"))
            shex = normalize_hex(dst.get("stroke"))
            dash = str(dst.get("stroke_dasharray") or "").strip()
            for tok_k, pref_hex in ((em.get("fill_token"), fhex or shex), (em.get("color_token"), shex or fhex)):
                if tok_k and pref_hex and not str(tok_k).endswith("::continuous"):
                    derived_token_hex[str(tok_k)] = pref_hex
                if tok_k and dash and dash.lower() != "none":
                    derived_token_dash[str(tok_k).split("::", 1)[0]].add(dash)
        if any(len(ds) >= 2 for ds in derived_token_dash.values()):
            secondary_channels.add("linetype")

    min_cvd_de: float | None = None
    min_gray_dl: float | None = None
    color_scales_checked = 0

    for sc in scales:
        aes = str(sc.get("aesthetic") or "").lower()
        if not (aes.startswith("colour") or aes.startswith("color") or aes.startswith("fill")):
            continue
        stype = str(sc.get("scale_type") or "").lower()
        sid = str(sc.get("scale_id") or "")
        field = str(sc.get("field") or "")
        color_scales_checked += 1

        if stype == "discrete":
            pairs: list[tuple[str, str]] = []
            seen_dom: set[str] = set()
            for ent in sc.get("map") or []:
                dom = str(ent.get("domain") or ent.get("label") or "")
                tok_key = f"{sid}::{dom}"
                hx = derived_token_hex.get(tok_key) or normalize_hex(str(ent.get("value") or ""))
                if dom and hx and dom not in seen_dom:
                    seen_dom.add(dom)
                    pairs.append((dom, hx))
            if len(pairs) < 2:
                continue

            # 1. Excessive categorical color overload (PoV: Avoiding color)
            if len(pairs) > 7:
                findings.append(
                    {
                        "code": "PERCEPTUAL_COLOR_OVERLOAD",
                        "severity": "ADVISORY",
                        "gate": "GateE_Perceptual",
                        "pov_reference": "Avoiding color (Jul 2011); Color coding (Aug 2010)",
                        "detail": {
                            "scale_id": sid,
                            "field": field,
                            "n_levels": len(pairs),
                            "recommended_max": 7,
                        },
                        "remediation": (
                            f"Scale '{sid}' encodes {len(pairs)} discrete categories with color alone (>7 exceeds rapid human hue discrimination). "
                            "Spotlight key groups against neutral gray background or split into small multiples."
                        ),
                    }
                )

            # 2. Colorblindness collision check (Protanopia / Deuteranopia / Tritanopia)
            cvd_collisions: list[dict[str, Any]] = []
            gray_collisions: list[dict[str, Any]] = []
            labs_norm = [srgb_to_lab(hex_to_srgb01(h) or (0.5, 0.5, 0.5)) for _, h in pairs]

            for i in range(len(pairs)):
                for j in range(i + 1, len(pairs)):
                    d1, h1 = pairs[i]
                    d2, h2 = pairs[j]
                    de_norm = _color_delta_e(h1, h2) or 0.0
                    de_prot = _color_delta_e(h1, h2, "protanopia") or 0.0
                    de_deut = _color_delta_e(h1, h2, "deuteranopia") or 0.0
                    de_trit = _color_delta_e(h1, h2, "tritanopia") or 0.0
                    worst_rg = min(de_prot, de_deut)
                    worst_all = min(worst_rg, de_trit)
                    if min_cvd_de is None or worst_all < min_cvd_de:
                        min_cvd_de = worst_all

                    if de_norm >= 12.0 and (worst_rg < 12.0 or de_trit < 9.5):
                        worst_type = "deuteranopia" if de_deut <= de_prot and de_deut <= de_trit else (
                            "protanopia" if de_prot <= de_trit else "tritanopia"
                        )
                        cvd_collisions.append(
                            {
                                "pair": [d1, d2],
                                "hex_pair": [h1, h2],
                                "normal_delta_e": round(de_norm, 2),
                                "deuteranopia_delta_e": round(de_deut, 2),
                                "protanopia_delta_e": round(de_prot, 2),
                                "tritanopia_delta_e": round(de_trit, 2),
                                "worst_deficiency": worst_type,
                            }
                        )

                    dl = abs(labs_norm[i][0] - labs_norm[j][0])
                    if min_gray_dl is None or dl < min_gray_dl:
                        min_gray_dl = dl
                    if de_norm >= 12.0 and dl < 6.0:
                        gray_collisions.append(
                            {
                                "pair": [d1, d2],
                                "hex_pair": [h1, h2],
                                "delta_L": round(dl, 2),
                            }
                        )

            if cvd_collisions:
                findings.append(
                    {
                        "code": "PERCEPTUAL_CVD_COLLISION",
                        "severity": "WARN",
                        "gate": "GateE_Perceptual",
                        "pov_reference": "Color blindness (Jun 2011); Color coding (Aug 2010)",
                        "detail": {
                            "scale_id": sid,
                            "aesthetic": aes,
                            "field": field,
                            "n_colliding_pairs": len(cvd_collisions),
                            "collisions": cvd_collisions[:6],
                        },
                        "remediation": (
                            f"Scale '{sid}' has {len(cvd_collisions)} category pair(s) that collapse under color vision deficiency. "
                            "Remap to Okabe-Ito (`remap_palette`) or add redundant shape/linetype encoding."
                        ),
                    }
                )
                rec_ops.append(
                    {
                        "op": "remap_palette",
                        "scale_id": sid,
                        "aesthetic": "fill" if aes.startswith("fill") else "colour",
                        "palette": "okabe-ito",
                        "reason": "Resolve CVD color collision",
                    }
                )

            if len(pairs) >= 3 and gray_collisions and not secondary_channels:
                findings.append(
                    {
                        "code": "PERCEPTUAL_GRAYSCALE_COLLAPSE",
                        "severity": "ADVISORY",
                        "gate": "GateE_Perceptual",
                        "pov_reference": "Avoiding color (Jul 2011); Plotting symbols (Jun 2013)",
                        "detail": {
                            "scale_id": sid,
                            "aesthetic": aes,
                            "n_low_luminance_diff_pairs": len(gray_collisions),
                            "pairs": gray_collisions[:4],
                        },
                        "remediation": (
                            f"Scale '{sid}' has category pairs with nearly identical luminance (ΔL* < 6) and no secondary shape/linetype channel; "
                            "categories may merge in grayscale print. Consider `encode_dual_channel`."
                        ),
                    }
                )

        elif stype == "continuous":
            stops_raw = sc.get("stops") or sc.get("map") or []
            stops: list[tuple[float, str, tuple[float, float, float]]] = []
            for idx, st in enumerate(stops_raw):
                hx = normalize_hex(str(st.get("value") or ""))
                if not hx:
                    continue
                rgb = hex_to_srgb01(hx)
                if rgb is None:
                    continue
                dom_v = parse_float(st.get("domain"))
                pos_v = parse_float(st.get("pos"))
                coord = dom_v if dom_v is not None else (pos_v if pos_v is not None else float(idx))
                stops.append((coord, hx, srgb_to_lab(rgb)))
            if len(stops) < 3:
                continue

            stops.sort(key=lambda x: x[0])
            dom_vals = [s[0] for s in stops]
            l_vals = [s[2][0] for s in stops]
            c_vals = [math.hypot(s[2][1], s[2][2]) for s in stops]

            # Check actual scale domain for signed diverging semantics
            sc_dom = sc.get("domain") or sc.get("limits") or []
            d_nums = [v for v in (parse_float(x) for x in sc_dom) if v is not None] if isinstance(sc_dom, list) else []
            d_lo = min(d_nums) if len(d_nums) >= 2 else min(dom_vals)
            d_hi = max(d_nums) if len(d_nums) >= 2 else max(dom_vals)
            d_span = d_hi - d_lo
            is_signed_data = d_span > 1e-9 and d_lo < 0.0 < d_hi and (min(abs(d_lo), abs(d_hi)) >= 0.15 * d_span)

            # Count significant luminance direction reversals (> 8 L* units)
            reversals = 0
            last_dir = 0
            anchor_l = l_vals[0]
            for lv in l_vals[1:]:
                diff = lv - anchor_l
                if abs(diff) >= 8.0:
                    cur_dir = 1 if diff > 0 else -1
                    if last_dir != 0 and cur_dir != last_dir:
                        reversals += 1
                    last_dir = cur_dir
                    anchor_l = lv

            if is_signed_data:
                # Expect a diverging ramp: 1 luminance extremum (neutral light/dark midpoint) near 0
                zero_frac = (0.0 - d_lo) / d_span
                # Find stop with lowest chroma (most neutral)
                mid_idx = min(range(len(stops)), key=lambda i: c_vals[i])
                mid_chroma = c_vals[mid_idx]
                mid_frac = (stops[mid_idx][0] - d_lo) / d_span if d_span > 1e-9 else 0.5
                is_monotonic_seq = reversals == 0 and abs(l_vals[-1] - l_vals[0]) >= 20.0
                is_rainbow_signed = reversals >= 2 and mid_chroma > 22.0
                midpoint_shifted = (mid_chroma <= 22.0 and abs(mid_frac - zero_frac) > 0.20)

                if is_monotonic_seq or is_rainbow_signed or midpoint_shifted:
                    reason_tag = (
                        "rainbow_non_diverging"
                        if is_rainbow_signed
                        else ("unidirectional_sequential_on_signed" if is_monotonic_seq else "off_zero_neutral_midpoint")
                    )
                    findings.append(
                        {
                            "code": "PERCEPTUAL_DIVERGING_ASYMMETRY",
                            "severity": "WARN",
                            "gate": "GateE_Perceptual",
                            "pov_reference": "Mapping quantitative data to color (Aug 2012); Heat maps (Mar 2012)",
                            "detail": {
                                "scale_id": sid,
                                "field": field,
                                "domain": [round(d_lo, 4), round(d_hi, 4)],
                                "issue": reason_tag,
                                "luminance_reversals": reversals,
                                "zero_position_frac": round(zero_frac, 3),
                                "neutral_stop_frac": round(mid_frac, 3),
                                "min_stop_chroma": round(mid_chroma, 2),
                            },
                            "remediation": (
                                f"Signed quantitative scale '{sid}' (domain [{d_lo:.2g}, {d_hi:.2g}]) uses a {reason_tag} palette. "
                                "Use a zero-centered diverging colorblind-safe ramp (e.g. `puor-safe`)."
                            ),
                        }
                    )
                    rec_ops.append(
                        {
                            "op": "remap_palette",
                            "scale_id": sid,
                            "aesthetic": "fill" if aes.startswith("fill") else "colour",
                            "palette": "puor-safe",
                            "reason": "Align signed continuous data to zero-centered diverging palette",
                        }
                    )
            else:
                # Non-signed continuous data: any substantial luminance reversal (e.g., Jet/Rainbow dark->bright->dark)
                # creates false perceptual boundaries and destroys quantitative ordering.
                if reversals >= 1:
                    findings.append(
                        {
                            "code": "PERCEPTUAL_NON_MONOTONIC_RAMP",
                            "severity": "WARN" if reversals >= 2 else "ADVISORY",
                            "gate": "GateE_Perceptual",
                            "pov_reference": "Color coding (Aug 2010); Mapping quantitative data to color (Aug 2012)",
                            "detail": {
                                "scale_id": sid,
                                "field": field,
                                "luminance_reversals": reversals,
                                "luminance_profile": [round(lv, 1) for lv in l_vals[:10]],
                                "sample_stops": [s[1] for s in stops[:8]],
                            },
                            "remediation": (
                                f"Continuous scale '{sid}' shows {reversals} luminance reversal(s) (non-monotonic rainbow/jet artifact), "
                                "creating artificial visual boundaries. Switch to a perceptually monotonic ramp (`viridis`, `cividis`, or `magma`)."
                            ),
                        }
                    )
                    rec_ops.append(
                        {
                            "op": "remap_palette",
                            "scale_id": sid,
                            "aesthetic": "fill" if aes.startswith("fill") else "colour",
                            "palette": "viridis",
                            "reason": "Replace non-monotonic luminance ramp with perceptually uniform sequential palette",
                        }
                    )

    metrics["color_scales_checked"] = color_scales_checked
    metrics["min_cvd_delta_e"] = round(min_cvd_de, 2) if min_cvd_de is not None else None
    metrics["min_grayscale_delta_L"] = round(min_gray_dl, 2) if min_gray_dl is not None else None


def _audit_bar_box_and_heatmap_honesty(
    b: GlossBundle,
    findings: list[dict[str, Any]],
    metrics: dict[str, Any],
) -> None:
    ir = (b.asset_map.get("ir") or {})
    layers = ir.get("layers") or []
    panels = ir.get("panels") or []
    trees = ir.get("trees") or []

    geoms = [str(l.get("geom") or "") for l in layers]
    has_bar = any(g in ("GeomBar", "GeomCol") for g in geoms)
    has_errorbar = any(g in ("GeomErrorbar", "GeomErrorbarh", "GeomLinerange", "GeomPointrange") for g in geoms)
    has_raw_points_overlay = any(g in ("GeomPoint", "GeomJitter", "GeomDotplot", "GeomBeeswarm", "GeomViolin") for g in geoms)

    # 1. Truncated non-zero baseline on Bar / Col / Area charts
    bar_layers = [l for l in layers if str(l.get("geom") or "") in ("GeomBar", "GeomCol", "GeomArea")]
    if bar_layers:
        for pan in panels:
            flipped = bool(pan.get("flipped"))
            trans = str(pan.get("x_trans" if flipped else "y_trans") or "identity").lower()
            if trans not in ("identity", "", "linear"):
                continue
            dom = pan.get("x_data_domain" if flipped else "y_data_domain") or pan.get("x_domain" if flipped else "y_domain") or []
            nums = [v for v in (parse_float(x) for x in dom) if v is not None] if isinstance(dom, list) else []
            if len(nums) >= 2:
                lo, hi = min(nums), max(nums)
                span = max(1e-9, hi - lo)
                if lo > 0.02 * span or hi < -0.02 * span:
                    findings.append(
                        {
                            "code": "PERCEPTUAL_TRUNCATED_BAR_BASELINE",
                            "severity": "WARN",
                            "gate": "GateE_Perceptual",
                            "pov_reference": "Bar charts and box plots (Feb 2014); Design of data figures (Sep 2010)",
                            "detail": {
                                "panel_id": pan.get("panel_id"),
                                "axis": "x" if flipped else "y",
                                "domain": [round(lo, 4), round(hi, 4)],
                                "geoms": sorted({str(l.get("geom")) for l in bar_layers}),
                            },
                            "remediation": (
                                f"Bar/area panel '{pan.get('panel_id')}' uses a non-zero baseline [{lo:.3g}, {hi:.3g}], "
                                "distorting visual length ratios. Include 0 on the value axis or switch to a dot/interval plot."
                            ),
                        }
                    )

    # 2. Dynamite plot (Bar + Errorbar without raw points) hiding small-n / skewed / bimodal data
    if has_bar and (has_errorbar or any("Summary" in str(l.get("stat") or "") for l in bar_layers)) and not has_raw_points_overlay:
        for lyr in bar_layers:
            aes = lyr.get("aes") or {}
            rtid = str(lyr.get("raw_table") or "raw")
            loaded = b.load_table(rtid)
            if not loaded:
                continue
            cols, rows = loaded
            if len(rows) < 6:
                continue
            flipped = bool(panels[0].get("flipped")) if panels else False
            grp_col = str(aes.get("y" if flipped else "x") or "")
            val_col = str(aes.get("x" if flipped else "y") or "")
            if grp_col not in cols or val_col not in cols:
                continue
            grouped: dict[str, list[float]] = defaultdict(list)
            for r in rows:
                v = parse_float(r.get(val_col))
                if v is not None:
                    grouped[str(r.get(grp_col) or "")].append(v)
            if not grouped or all(len(vs) <= 1 for vs in grouped.values()):
                # Raw table is already pre-aggregated (1 row per bar)
                continue

            flagged_groups: list[dict[str, Any]] = []
            max_bc = 0.0
            has_bimodal = False
            for gname, vs in grouped.items():
                sh = _distribution_shape(vs)
                if not sh:
                    continue
                bc = float(sh["bimodality_coeff"])
                skew = abs(float(sh["skewness"]))
                max_bc = max(max_bc, bc)
                reasons: list[str] = []
                if sh["n"] >= 8 and bc > 0.555:
                    reasons.append(f"bimodal_BC={bc:.2f}")
                    has_bimodal = True
                if skew > 1.2:
                    reasons.append(f"skew={sh['skewness']:.2f}")
                if sh["n"] <= 10:
                    reasons.append(f"small_n={sh['n']}")
                if reasons:
                    flagged_groups.append({"group": gname, "reasons": reasons, **sh})

            if flagged_groups:
                findings.append(
                    {
                        "code": "PERCEPTUAL_DYNAMITE_DISTRIBUTION_LOSS",
                        "severity": "WARN" if has_bimodal else "ADVISORY",
                        "gate": "GateE_Perceptual",
                        "pov_reference": "Bar charts and box plots (Feb 2014)",
                        "detail": {
                            "layer_id": lyr.get("layer_id"),
                            "group_col": grp_col,
                            "value_col": val_col,
                            "has_bimodal_group": has_bimodal,
                            "max_bimodality_coeff": round(max_bc, 4),
                            "flagged_groups": flagged_groups[:6],
                        },
                        "remediation": (
                            "Bar + error-bar ('dynamite plot') conceals underlying raw distribution shape "
                            "(bimodality, skewness, or small n). Replace with box/violin plot plus overlaid individual points."
                        ),
                    }
                )
                break

    # 3. Small-n Boxplot check (PoV: Bar charts and box plots — boxplots need n >= 5)
    for lyr in layers:
        if str(lyr.get("geom") or "") != "GeomBoxplot":
            continue
        aes = lyr.get("aes") or {}
        rtid = str(lyr.get("raw_table") or "raw")
        loaded = b.load_table(rtid)
        if not loaded:
            continue
        cols, rows = loaded
        flipped = bool(panels[0].get("flipped")) if panels else False
        grp_col = str(aes.get("y" if flipped else "x") or "")
        val_col = str(aes.get("x" if flipped else "y") or "")
        if grp_col not in cols or val_col not in cols:
            continue
        counts: dict[str, int] = defaultdict(int)
        for r in rows:
            if parse_float(r.get(val_col)) is not None:
                counts[str(r.get(grp_col) or "")] += 1
        small_groups = [{"group": g, "n": n} for g, n in sorted(counts.items()) if 1 <= n < 5]
        if small_groups:
            findings.append(
                {
                    "code": "PERCEPTUAL_SMALL_N_BOXPLOT",
                    "severity": "WARN",
                    "gate": "GateE_Perceptual",
                    "pov_reference": "Bar charts and box plots (Feb 2014)",
                    "detail": {
                        "layer_id": lyr.get("layer_id"),
                        "group_col": grp_col,
                        "small_groups": small_groups,
                    },
                    "remediation": (
                        f"Boxplot layer {lyr.get('layer_id')} contains {len(small_groups)} group(s) with n < 5; "
                        "five-number summaries are degenerate at this sample size. Plot individual points directly."
                    ),
                }
            )

    # 4. Heatmap dynamic range compression & unclustered warning (PoV: Heat maps)
    for lyr in layers:
        gname = str(lyr.get("geom") or "")
        if gname not in ("HeatmapBody", "GeomTile", "GeomRaster"):
            continue
        rtid = str(lyr.get("raw_table") or lyr.get("built_table") or "")
        loaded = b.load_table(rtid)
        if not loaded:
            continue
        cols, rows = loaded
        aes = lyr.get("aes") or {}
        fill_col = str(aes.get("fill") or "")
        vals: list[float] = []
        n_matrix_cols = 0
        if fill_col and fill_col in cols:
            vals = [v for v in (parse_float(r.get(fill_col)) for r in rows) if v is not None]
        else:
            # Wide numeric matrix format (e.g. ComplexHeatmap matrix_ops_z)
            num_cols = [c for c in cols if c != "_row_id" and any(parse_float(r.get(c)) is not None for r in rows[:20])]
            n_matrix_cols = len(num_cols)
            for r in rows:
                for c in num_cols:
                    v = parse_float(r.get(c))
                    if v is not None:
                        vals.append(v)

        if len(vals) >= 20:
            vals.sort()
            q025 = quantile_r7(vals, 0.025)
            q975 = quantile_r7(vals, 0.975)
            vmin, vmax = vals[0], vals[-1]
            # Also check scale domain if present
            sref = (lyr.get("scale_refs") or {}).get("fill")
            scale_span = vmax - vmin
            for sc in ir.get("scales") or []:
                if sc.get("scale_id") == sref:
                    sd = [v for v in (parse_float(x) for x in (sc.get("domain") or [])) if v is not None]
                    if len(sd) >= 2:
                        scale_span = max(scale_span, max(sd) - min(sd))
            core_ratio = (q975 - q025) / max(1e-12, scale_span)
            metrics["heatmap_core_range_ratio"] = round(core_ratio, 4)
            if core_ratio < 0.22:
                findings.append(
                    {
                        "code": "PERCEPTUAL_HEATMAP_RANGE_CRUSH",
                        "severity": "WARN",
                        "gate": "GateE_Perceptual",
                        "pov_reference": "Heat maps (Mar 2012); Mapping quantitative data to color (Aug 2012)",
                        "detail": {
                            "layer_id": lyr.get("layer_id"),
                            "table_id": rtid,
                            "n_cells": len(vals),
                            "core_95pct_span": [round(q025, 4), round(q975, 4)],
                            "full_data_span": [round(vmin, 4), round(vmax, 4)],
                            "core_ratio_of_scale": round(core_ratio, 4),
                        },
                        "remediation": (
                            f"95% of heatmap values sit within {core_ratio * 100:.1f}% of the color scale span due to extreme outliers. "
                            "Cap/winsorize the color scale at 2.5%–97.5% quantiles (with explicit legend disclosure) or inspect selected rows via ParallelProfileCard."
                        ),
                    }
                )

        if gname == "HeatmapBody" and not trees and (len(rows) >= 10 or n_matrix_cols >= 10):
            findings.append(
                {
                    "code": "PERCEPTUAL_HEATMAP_UNCLUSTERED",
                    "severity": "ADVISORY",
                    "gate": "GateE_Perceptual",
                    "pov_reference": "Heat maps (Mar 2012)",
                    "detail": {
                        "layer_id": lyr.get("layer_id"),
                        "n_rows": len(rows),
                        "n_cols": n_matrix_cols,
                    },
                    "remediation": (
                        "Large heatmap matrix has no recorded hierarchical clustering trees (`ir.trees` empty); "
                        "meaningful row/column ordering or clustering is essential for pattern discovery."
                    ),
                }
            )


def _audit_overplotting_and_chrome(
    b: GlossBundle,
    findings: list[dict[str, Any]],
    rec_ops: list[dict[str, Any]],
    metrics: dict[str, Any],
    svg_root: ET.Element | None = None,
    derived_info: dict[str, Any] | None = None,
) -> None:
    am = b.asset_map
    ir = am.get("ir") or {}
    layers = ir.get("layers") or []
    point_layer_ids = {
        int(l["layer_id"])
        for l in layers
        if l.get("layer_id") is not None and str(l.get("geom") or "") in ("GeomPoint", "GeomJitter")
    }
    point_leaf_ids = {
        str(lin["leaf_id"])
        for lin in (am.get("lineage") or [])
        if lin.get("leaf_id") and lin.get("layer_id") in point_layer_ids
    }

    # 1. Sweep-line scatter overplotting audit (PoV: Plotting symbols)
    if point_leaf_ids and b.elements:
        marks: list[tuple[float, float, float, float, bool]] = []
        for em in b.elements:
            if str(em.get("leaf_id") or "") not in point_leaf_ids:
                continue
            tag = str(em.get("tag") or em.get("primitive") or "").lower()
            if tag and tag not in ("circle", "path", "rect", "polygon"):
                continue
            bb = em.get("bbox_pt") or em.get("bbox")
            if isinstance(bb, list) and len(bb) == 4:
                x0, y0, x1, y1 = [float(v) for v in bb]
            elif all(em.get(k) is not None for k in ("bbox_x0", "bbox_y0", "bbox_x1", "bbox_y1")):
                x0 = float(em["bbox_x0"])
                y0 = float(em["bbox_y0"])
                x1 = float(em["bbox_x1"])
                y1 = float(em["bbox_y1"])
            else:
                continue
            if x1 <= x0 or y1 <= y0:
                continue
            st = em.get("style") if isinstance(em.get("style"), dict) else {}
            eid_str = str(em.get("element_id") or "")
            dst = (derived_info.get("el_styles") or {}).get(eid_str) if derived_info else None
            if dst is not None:
                fill_v = normalize_hex(dst.get("fill"))
                fill_op = parse_float(dst.get("fill_opacity"))
                op_v = parse_float(dst.get("opacity"))
            else:
                fill_v = normalize_hex(str(em.get("fill") or st.get("fill") or ""))
                fill_op = parse_float(em.get("fill_opacity") or st.get("fill-opacity"))
                op_v = parse_float(em.get("opacity") or st.get("opacity"))
            eff_op = (fill_op if fill_op is not None else 1.0) * (op_v if op_v is not None else 1.0)
            is_opaque = (fill_v is not None) and (eff_op >= 0.80)
            marks.append((x0, y0, x1, y1, is_opaque))

        # Bound sweep cost deterministically on huge dense scatterplots
        if len(marks) >= 15:
            rs_sw = _core_bridge.sweep_overplotting_fast(marks)
        else:
            rs_sw = None

        if rs_sw is not None:
            n_m = int(rs_sw["n_marks_checked"])
            overlap_frac = float(rs_sw["overlap_fraction"])
            opaque_frac = float(rs_sw["opaque_fraction"])
            metrics["scatter_overlap_fraction"] = round(overlap_frac, 4)
            metrics["scatter_opaque_fraction"] = round(opaque_frac, 4)
            if overlap_frac >= 0.50 and opaque_frac >= 0.80:
                findings.append(
                    {
                        "code": "PERCEPTUAL_OPAQUE_OVERPLOTTING",
                        "severity": "ADVISORY",
                        "gate": "GateE_Perceptual",
                        "pov_reference": "Plotting symbols (Jun 2013)",
                        "detail": {
                            "n_marks_checked": n_m,
                            "overlap_fraction": round(overlap_frac, 3),
                            "opaque_fraction": round(opaque_frac, 3),
                        },
                        "remediation": (
                            f"{overlap_frac * 100:.0f}% of scatter marks overlap neighbors while {opaque_frac * 100:.0f}% use opaque solid fills. "
                            "Switch to hollow rings (`encode_dual_channel` with `hollow_marks`), lower alpha, or add an `add_inset_zoom` callout."
                        ),
                    }
                )
                rec_ops.append(
                    {
                        "op": "encode_dual_channel",
                        "channels": ["hollow_marks"],
                        "reason": "Mitigate severe opaque scatter overplotting with open rings",
                    }
                )
            marks = []

        if len(marks) > 1500:
            step = max(1, len(marks) // 1500)
            marks = marks[::step]

        n_m = len(marks)
        if n_m >= 15:
            marks.sort(key=lambda m: m[0])
            overlapped = [False] * n_m
            for i in range(n_m):
                ax0, ay0, ax1, ay1, _ = marks[i]
                area_a = max(1e-6, (ax1 - ax0) * (ay1 - ay0))
                for j in range(i + 1, n_m):
                    bx0, by0, bx1, by1, _ = marks[j]
                    if bx0 >= ax1:
                        break
                    iy = min(ay1, by1) - max(ay0, by0)
                    if iy <= 0.0:
                        continue
                    ix = min(ax1, bx1) - max(ax0, bx0)
                    if ix <= 0.0:
                        continue
                    area_b = max(1e-6, (bx1 - bx0) * (by1 - by0))
                    if (ix * iy) / min(area_a, area_b) >= 0.40:
                        overlapped[i] = True
                        overlapped[j] = True
            overlap_frac = sum(1 for f in overlapped if f) / n_m
            opaque_frac = sum(1 for m in marks if m[4]) / n_m
            metrics["scatter_overlap_fraction"] = round(overlap_frac, 4)
            metrics["scatter_opaque_fraction"] = round(opaque_frac, 4)
            if overlap_frac >= 0.50 and opaque_frac >= 0.80:
                findings.append(
                    {
                        "code": "PERCEPTUAL_OPAQUE_OVERPLOTTING",
                        "severity": "ADVISORY",
                        "gate": "GateE_Perceptual",
                        "pov_reference": "Plotting symbols (Jun 2013)",
                        "detail": {
                            "n_marks_checked": n_m,
                            "overlap_fraction": round(overlap_frac, 3),
                            "opaque_fraction": round(opaque_frac, 3),
                        },
                        "remediation": (
                            f"{overlap_frac * 100:.0f}% of scatter marks overlap neighbors while {opaque_frac * 100:.0f}% use opaque solid fills. "
                            "Switch to hollow rings (`encode_dual_channel` with `hollow_marks`), lower alpha, or add an `add_inset_zoom` callout."
                        ),
                    }
                )
                rec_ops.append(
                    {
                        "op": "encode_dual_channel",
                        "channels": ["hollow_marks"],
                        "reason": "Mitigate severe opaque scatter overplotting with open rings",
                    }
                )

    # 2. Chrome clutter (ggplot gray panel_bg / heavy grids) & distant discrete legend friction
    has_gray_panel_bg = False
    n_grid_lines = 0
    try:
        active_svg = svg_root if svg_root is not None else ET.fromstring(b.read_bytes("scene/scene.svg").decode("utf-8"))
        leaf_roles = {str(lf.get("leaf_id") or ""): str(lf.get("semantic_role") or "") for lf in b.leaves}
        for node in active_svg.iter():
            lid = node.attrib.get("data-gloss-leaf") or (node.attrib.get("id") if local_tag(node) == "g" else None)
            if not lid or lid not in leaf_roles:
                continue
            role = leaf_roles[lid]
            if role in ("panel_bg", "panel_background", "panel_frame"):
                for ch in node.iter():
                    if local_tag(ch) == "rect":
                        fl = normalize_hex(get_style_prop(ch, "fill"))
                        f_op = parse_float(get_style_prop(ch, "fill-opacity"))
                        if fl and (f_op is None or f_op > 0.05):
                            rgb = hex_to_srgb01(fl)
                            if rgb:
                                L, a_v, b_v = srgb_to_lab(rgb)
                                chroma = math.hypot(a_v, b_v)
                                if 72.0 <= L <= 95.5 and chroma <= 5.0:
                                    has_gray_panel_bg = True
            elif role == "panel_grid":
                g_op = parse_float(node.attrib.get("opacity") or get_style_prop(node, "opacity"))
                if g_op is not None and g_op <= 0.05:
                    continue
                for ch in node.iter():
                    if local_tag(ch) in ("line", "polyline", "path"):
                        op_s = parse_float(get_style_prop(ch, "stroke-opacity"))
                        op_g = parse_float(get_style_prop(ch, "opacity"))
                        if (op_s is None or op_s > 0.05) and (op_g is None or op_g > 0.05):
                            n_grid_lines += 1
    except Exception:
        pass

    metrics["has_gray_panel_bg"] = has_gray_panel_bg
    metrics["visible_grid_primitives"] = n_grid_lines

    # Check distant legend eye-travel distance on discrete line/scatter plots
    guides = ir.get("guides") or {}
    panels = ir.get("panels") or []
    vb = ((am.get("scene") or {}).get("coord") or {}).get("viewBox") or [0, 0, 500, 350]
    vb_w = max(1.0, float(vb[2]))
    has_direct_labels = bool(derived_info.get("has_direct_labels")) if derived_info else False
    metrics["has_direct_labels"] = has_direct_labels
    distant_legend_info: dict[str, Any] | None = None
    if panels and len(panels) <= 2 and not has_direct_labels:
        p0 = panels[0].get("bbox_pt") or [0, 0, vb_w, float(vb[3])]
        pcx = 0.5 * (float(p0[0]) + float(p0[2]))
        for gent in guides.get("entries") or []:
            if gent.get("kind") != "legend":
                continue
            items = gent.get("items") or []
            gbb = gent.get("bbox_pt")
            if 2 <= len(items) <= 5 and isinstance(gbb, list) and len(gbb) == 4:
                gcx = 0.5 * (float(gbb[0]) + float(gbb[2]))
                norm_dist = abs(gcx - pcx) / vb_w
                if norm_dist > 0.42:
                    distant_legend_info = {
                        "guide_id": gent.get("guide_id"),
                        "scale_id": gent.get("scale_id"),
                        "n_items": len(items),
                        "normalized_eye_travel": round(norm_dist, 3),
                    }
                    break

    if has_gray_panel_bg or distant_legend_info:
        findings.append(
            {
                "code": "PERCEPTUAL_CHROME_AND_LEGEND_FRICTION",
                "severity": "ADVISORY",
                "gate": "GateE_Perceptual",
                "pov_reference": "Axes, ticks and grids (Mar 2013); Simplify to clarify (Aug 2011); Labels and callouts (Apr 2013)",
                "detail": {
                    "has_gray_panel_bg": has_gray_panel_bg,
                    "visible_grid_primitives": n_grid_lines,
                    "distant_legend": distant_legend_info,
                },
                "remediation": (
                    "Reduce non-data ink (white panel background, L-axes, subtle/hidden minor grids) "
                    "and consider direct group labeling (`direct_label_groups`) to eliminate eye travel between plot and legend."
                ),
            }
        )
        if has_gray_panel_bg:
            rec_ops.append(
                {
                    "op": "style_chrome",
                    "panel_bg_fill": "#FFFFFF",
                    "frame_mode": "l_axes",
                    "minor_grid": "hide",
                    "axis_color": "#334155",
                    "grid_opacity": 0.2,
                    "reason": "Remove gray panel ink and elevate data-to-chrome visual hierarchy",
                }
            )
        if distant_legend_info:
            rec_ops.append(
                {
                    "op": "direct_label_groups",
                    "scale_id": distant_legend_info.get("scale_id"),
                    "align_rail": True,
                    "reason": "Reduce plot-to-legend eye travel with color-synced direct labels",
                }
            )


def audit_perceptual(
    bundle_or_path: GlossBundle | str | Path,
    derived_svg_path: str | Path | None = None,
) -> dict[str, Any]:
    """Run deterministic Points-of-View perceptual & visual honesty checks on a `.gloss` bundle (or derived SVG)."""
    b = bundle_or_path if isinstance(bundle_or_path, GlossBundle) else load_bundle(bundle_or_path)
    findings: list[dict[str, Any]] = []
    rec_ops: list[dict[str, Any]] = []
    metrics: dict[str, Any] = {}

    svg_root: ET.Element | None = None
    derived_info: dict[str, Any] | None = None
    if derived_svg_path is not None:
        dp = Path(derived_svg_path).resolve()
        if dp.is_file():
            svg_root = ET.fromstring(dp.read_text(encoding="utf-8"))
            derived_info = _index_derived_svg_styles(svg_root)

    _audit_color_scales(b, findings, rec_ops, metrics, derived_info=derived_info)
    _audit_bar_box_and_heatmap_honesty(b, findings, metrics)
    _audit_overplotting_and_chrome(b, findings, rec_ops, metrics, svg_root=svg_root, derived_info=derived_info)

    n_warn = sum(1 for f in findings if f["severity"] == "WARN")
    n_adv = sum(1 for f in findings if f["severity"] == "ADVISORY")
    status = "WARN" if n_warn > 0 else ("ADVISORY" if n_adv > 0 else "PASS")

    # Dedup recommended ops while preserving order
    dedup_ops: list[dict[str, Any]] = []
    seen_sigs: set[tuple[str, str | None]] = set()
    for op in rec_ops:
        sig = (str(op.get("op")), str(op.get("scale_id") or op.get("aesthetic") or ""))
        if sig not in seen_sigs:
            seen_sigs.add(sig)
            dedup_ops.append(op)

    score = max(0, 100 - n_warn * 20 - n_adv * 8)

    return {
        "ok": True,  # Perceptual checks never trigger hard integrity FAIL on their own
        "perceptual_status": status,
        "score": score,
        "counts": {"warn": n_warn, "advisory": n_adv, "total": len(findings)},
        "metrics": metrics,
        "findings": findings,
        "recommended_view_ops": dedup_ops,
    }
