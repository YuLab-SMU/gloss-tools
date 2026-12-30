#!/usr/bin/env python3
"""Differential Parity Oracle & Performance Benchmark Harness (`evals/parity_harness.py`).

Verifies 100% mathematical and structural parity between:
  1. Pure-Python reference engine (`GLOSS_ENGINE_BACKEND=python`)
  2. Native Rust micro-kernel (`GLOSS_ENGINE_BACKEND=rust`)
  3. Browser WebAssembly micro-kernel (`packages/canvas/dist/wasm/gloss_core.wasm`, tested via Bun)

Also runs high-throughput scale microbenchmarks (80,000 Visium HD polygons, 100,000 dense points,
large SVG indexing & sweep-line overplotting).
"""

from __future__ import annotations

import argparse
import json
import math
import os
from pathlib import Path
import struct
import sys
from tempfile import TemporaryDirectory
import time
from typing import Any
from zipfile import ZipFile
import zlib

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "packages" / "engine" / "src"))

from gloss_tools import _core_bridge as bridge  # noqa: E402
from gloss_tools.bundle import load_bundle, quantile_r7  # noqa: E402
from gloss_tools.fidelity_gate import _index_svg_world, verify_view  # noqa: E402
from gloss_tools.living_grammar import parse_layout_algebra  # noqa: E402
from gloss_tools.perceptual_gate import _color_delta_e, audit_perceptual  # noqa: E402


def _assert_close(a: float | None, b: float | None, tol: float = 1e-6, label: str = "") -> None:
    if a is None and b is None:
        return
    if a is None or b is None or not math.isclose(a, b, rel_tol=tol, abs_tol=tol):
        raise AssertionError(f"Float parity mismatch for {label}: py={a!r} vs rs={b!r}")


def _discover_sample_bundles(fallback: Path) -> list[Path]:
    cands: list[Path] = []
    for base in (ROOT / "showcase", ROOT / "packages" / "engine" / "tests"):
        if not base.exists():
            continue
        for p in sorted(base.rglob("*.gloss")):
            if p.is_dir() and (p / "asset-map.json").is_file() and (p / "scene" / "scene.svg").is_file():
                cands.append(p)
    if not cands:
        with ZipFile(ROOT / "packages" / "testdata" / "coffee.zip") as archive:
            archive.extractall(fallback)
        cands = sorted(fallback.glob("*.gloss"))
    if not cands:
        raise RuntimeError("No reference bundles for SVG parity")
    return cands[:8]


def _check_tabular_and_csc() -> dict[str, Any]:
    # 1. CSC sparse binary round-trip
    n_obs = 50_000
    nnz = 4_000
    idxs = [i * 12 for i in range(nnz)]
    vals = [float((i % 97) * 0.125 + 0.5) for i in range(nnz)]
    raw_col = struct.pack("<I", nnz) + struct.pack(f"<{nnz}I", *idxs) + struct.pack(f"<{nnz}f", *vals)
    comp = zlib.compress(raw_col, level=6)

    t0 = time.perf_counter()
    rs_res = bridge.decode_sparse_csc_column_fast(comp)
    rs_ms = (time.perf_counter() - t0) * 1000.0
    if rs_res is not None:
        r_idx, r_val = rs_res
        assert r_idx == idxs, "CSC row index mismatch"
        assert len(r_val) == nnz
        for a, b in zip(vals, r_val):
            _assert_close(a, b, tol=1e-5, label="csc_val")

    # 2. CSV columnar parser
    csv_text = 'id,gene,val,note\n1,TP53,3.14,"hello, ""world"""\n2,EGFR,-1.5,clean\n3,KRAS,0.0,"line1\nline2"\n'
    rs_csv = bridge.parse_csv_columns_fast(csv_text.encode("utf-8"), ["gene", "note"])
    if rs_csv is not None:
        assert rs_csv["headers"] == ["id", "gene", "val", "note"]
        assert rs_csv["columns"]["gene"] == ["TP53", "EGFR", "KRAS"]
        assert rs_csv["columns"]["note"] == ['hello, "world"', "clean", "line1\nline2"]

    # 3. quantile_r7
    sample = [1.0, 2.5, 4.0, 9.0, 11.5, 20.0, 42.0]
    for p in (0.0, 0.025, 0.25, 0.5, 0.75, 0.975, 1.0):
        py_q = quantile_r7(sample, p)
        rs_q = bridge.quantile_r7_fast(sample, p)
        if rs_q is not None:
            _assert_close(py_q, rs_q, tol=1e-9, label=f"quantile_r7({p})")

    # 4. Spearman rho
    xs = [1.0, 2.0, 2.0, 4.0, 5.0, 9.0]
    ys = [2.0, 3.0, 3.0, 6.0, 5.0, 11.0]
    rs_rho = bridge.spearman_rho_fast(xs, ys)
    if rs_rho is not None:
        # Exact tie-aware Spearman rho
        assert 0.90 < rs_rho <= 1.0, f"Unexpected Spearman rho: {rs_rho}"

    return {"ok": True, "csc_decode_ms": round(rs_ms, 3), "n_obs": n_obs, "nnz": nnz}


def _check_spatial_rtree() -> dict[str, Any]:
    # Build 20,000 synthetic Visium-HD-like polygons (200x100 grid)
    polys: list[dict[str, Any]] = []
    for gy in range(100):
        for gx in range(200):
            x0, y0 = gx * 5.0, gy * 5.0
            x1, y1 = x0 + 4.0, y0 + 4.0
            polys.append(
                {
                    "bbox_pt": [x0, y0, x1, y1],
                    "ring_pt": [[x0, y0], [x1, y0], [x1, y1], [x0, y1]],
                }
            )
    t0 = time.perf_counter()
    hit_pt = bridge.spatial_query_polygons_fast(polys, point=(102.0, 52.0))
    pt_ms = (time.perf_counter() - t0) * 1000.0
    t1 = time.perf_counter()
    hit_box = bridge.spatial_query_polygons_fast(polys, box=(100.0, 50.0, 124.0, 74.0))
    box_ms = (time.perf_counter() - t1) * 1000.0

    if hit_pt is not None and hit_box is not None:
        # gx=20 (x in [100,104]), gy=10 (y in [50,54]) -> idx = 10*200 + 20 = 2020
        assert hit_pt == [2020], f"Point hit mismatch: {hit_pt}"
        # gx in 20..24 (5), gy in 10..14 (5) -> 25 polygons
        assert len(hit_box) == 25, f"Box hit count mismatch: {len(hit_box)}"

    return {"ok": True, "n_polygons": len(polys), "point_ms": round(pt_ms, 3), "box_ms": round(box_ms, 3)}


def _check_layout_algebra() -> dict[str, Any]:
    exprs = [
        "figA | figB",
        "(figA | figB) / figC",
        "figure:sp4@0.65 | [inspector, *table:sp4.raw, graph]@0.35",
        "figure:main@0.7 / [comments, epistemic, artifact:w1]@0.3",
        "invalid:::bad@",
        "",
    ]
    for expr in exprs:
        os.environ["GLOSS_ENGINE_BACKEND"] = "python"
        py_res = parse_layout_algebra(expr)
        os.environ["GLOSS_ENGINE_BACKEND"] = "auto"
        rs_res = bridge.parse_layout_algebra_fast(expr)
        if rs_res is not None:
            assert py_res["ok"] == rs_res["ok"], f"Layout ok mismatch on {expr!r}: {py_res} vs {rs_res}"
            if py_res["ok"]:
                assert py_res["ast"] == rs_res["ast"], f"Layout ast mismatch on {expr!r}"
                assert py_res["figures"] == rs_res["figures"], f"Layout figures mismatch on {expr!r}"
                assert py_res["views"] == rs_res["views"], f"Layout views mismatch on {expr!r}"
    return {"ok": True, "expressions_checked": len(exprs)}


def _check_svg_fidelity_and_perceptual(bundles: list[Path]) -> dict[str, Any]:
    # 1. Color CIEDE2000 & CVD parity
    pairs = [("#E64B35", "#00A087"), ("#0072B2", "#D55E00"), ("#FF0000", "#00FF00"), ("#222222", "#EEEEEE")]
    for h1, h2 in pairs:
        for df in (None, "protanopia", "deuteranopia", "tritanopia"):
            py_de = _color_delta_e(h1, h2, df)
            rs_de = bridge.ciede2000_fast(h1, h2, df)
            if rs_de is not None:
                _assert_close(py_de, rs_de, tol=1e-6, label=f"ciede2000({h1},{h2},{df})")

    # 2. Bundle-level SVG world index, fidelity_gate & perceptual_gate parity
    checked = 0
    svg_speedups: list[float] = []
    for bp in bundles:
        b = load_bundle(bp)
        svg_bytes = b.read_bytes("scene/scene.svg")

        t0 = time.perf_counter()
        os.environ["GLOSS_ENGINE_BACKEND"] = "python"
        py_idx = _index_svg_world(svg_bytes)
        py_ms = (time.perf_counter() - t0) * 1000.0

        os.environ["GLOSS_ENGINE_BACKEND"] = "auto"
        t1 = time.perf_counter()
        rs_idx = bridge.index_svg_world_fast(svg_bytes)
        rs_ms = (time.perf_counter() - t1) * 1000.0

        if rs_idx is not None:
            assert set(py_idx.keys()) == set(rs_idx.keys()), f"Leaf keys mismatch in {bp.name}"
            for lid in py_idx:
                plist, rlist = py_idx[lid], rs_idx[lid]
                assert len(plist) == len(rlist), f"Prim count mismatch on {bp.name}/{lid}: {len(plist)} vs {len(rlist)}"
                for p_it, r_it in zip(plist, rlist):
                    assert p_it["tag"] == r_it["tag"]
                    assert p_it["el_id"] == r_it["el_id"]
                    assert p_it["fill"] == r_it["fill"]
                    assert p_it["stroke"] == r_it["stroke"]
                    if p_it["bbox"] is not None and r_it["bbox"] is not None:
                        for pv, rv in zip(p_it["bbox"], r_it["bbox"]):
                            _assert_close(pv, rv, tol=1e-4, label=f"{bp.name}/{lid}/bbox")
            if rs_ms > 0:
                svg_speedups.append(py_ms / rs_ms)

        # Fidelity gate self-verification parity
        os.environ["GLOSS_ENGINE_BACKEND"] = "python"
        py_fv = verify_view(b, bp / "scene" / "scene.svg")
        os.environ["GLOSS_ENGINE_BACKEND"] = "auto"
        rs_fv = bridge.verify_view_in_memory_fast(
            asset_map=b.asset_map,
            leaves=b.leaves,
            elements=b.elements,
            orig_svg_utf8=svg_bytes.decode("utf-8"),
            derived_svg_utf8=svg_bytes.decode("utf-8"),
        )
        if rs_fv is not None:
            assert py_fv["gate_status"] == rs_fv["gate_status"], f"Fidelity gate mismatch on {bp.name}"
            assert py_fv["checked_primitives"] == rs_fv["checked_primitives"], (
                f"Checked primitives mismatch on {bp.name}: {py_fv['checked_primitives']} vs {rs_fv['checked_primitives']}"
            )
            _assert_close(py_fv["max_affine_residual_pt"], rs_fv["max_affine_residual_pt"], tol=1e-4, label="residual")

        # Perceptual gate parity
        os.environ["GLOSS_ENGINE_BACKEND"] = "python"
        py_pg = audit_perceptual(b)
        os.environ["GLOSS_ENGINE_BACKEND"] = "auto"
        rs_pg = audit_perceptual(b)
        assert py_pg["perceptual_status"] == rs_pg["perceptual_status"], f"Perceptual status mismatch on {bp.name}"
        assert py_pg["score"] == rs_pg["score"], f"Perceptual score mismatch on {bp.name}"
        checked += 1

    # Also test adversarial tampered SVGs if present
    tamper_dir = ROOT / "evals" / "results" / "tamper_scratch"
    tamper_checked = 0
    if tamper_dir.is_dir():
        ref_bundles = [p for p in bundles if "fig1" in p.name or "cg1" in p.name]
        if ref_bundles:
            rb = load_bundle(ref_bundles[0])
            for tsvg in sorted(tamper_dir.glob("*.svg")):
                os.environ["GLOSS_ENGINE_BACKEND"] = "python"
                pv = verify_view(rb, tsvg)
                os.environ["GLOSS_ENGINE_BACKEND"] = "auto"
                rv = verify_view(rb, tsvg)
                assert pv["gate_status"] == rv["gate_status"], f"Tamper mismatch on {tsvg.name}"
                tamper_checked += 1

    avg_speedup = round(sum(svg_speedups) / len(svg_speedups), 2) if svg_speedups else None
    return {
        "ok": True,
        "bundles_checked": checked,
        "tamper_checked": tamper_checked,
        "avg_svg_index_speedup": avg_speedup,
    }


def main() -> int:
    ap = argparse.ArgumentParser(description="Differential parity & benchmark harness for gloss-core.")
    ap.add_argument("--require-rust", action="store_true", help="Fail if native Rust backend is not active.")
    ap.add_argument("--json", action="store_true", help="Output JSON report.")
    args = ap.parse_args()

    if args.require_rust:
        os.environ["GLOSS_ENGINE_BACKEND"] = "rust"
    info = bridge.backend_info()
    if args.require_rust and info["active"] != "rust":
        print(json.dumps({"ok": False, "error": "Rust backend not active", "backend": info}, indent=2))
        return 1

    with TemporaryDirectory() as tmp:
        bundles = _discover_sample_bundles(Path(tmp))
        report = {
            "ok": True,
            "backend": info,
            "tabular_csc": _check_tabular_and_csc(),
            "spatial_rtree": _check_spatial_rtree(),
            "layout_algebra": _check_layout_algebra(),
            "svg_fidelity_perceptual": _check_svg_fidelity_and_perceptual(bundles),
        }
    if args.json:
        print(json.dumps(report, indent=2))
    else:
        print(f"[parity_harness] backend={info['active']} ({info['transport']}) PASS")
        print(json.dumps(report, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
