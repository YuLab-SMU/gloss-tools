"""Differential parity & integration tests for the Rust micro-kernel (`packages/core-rs`) and Python fallback."""

from __future__ import annotations

import json
import math
import os
from pathlib import Path
import struct
import subprocess
import zlib

import pytest

from gloss_tools import _core_bridge as bridge
from gloss_tools.bundle import load_bundle, quantile_r7, write_sparse_feature_sidecar
from gloss_tools.ecosystem import run_doctor
from gloss_tools.fidelity_gate import verify_view
from gloss_tools.living_grammar import parse_layout_algebra
from gloss_tools.perceptual_gate import audit_perceptual

ROOT = Path(__file__).resolve().parents[3]
CLI_BIN = ROOT / "packages" / "core-rs" / "target" / "release" / "gloss-core-cli"


def _sample_bundle_path() -> Path | None:
    for p in sorted((ROOT / "showcase").rglob("*.gloss")):
        if p.is_dir() and (p / "asset-map.json").is_file() and (p / "scene" / "scene.svg").is_file():
            return p
    return None


def test_python_fallback_mode_always_works(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("GLOSS_ENGINE_BACKEND", "python")
    info = bridge.backend_info()
    assert info["active"] == "python"
    assert bridge.is_rust_active() is False
    assert bridge.parse_layout_algebra_fast("figA | figB") is None

    parsed = parse_layout_algebra("figure:main@0.6 | [inspector, *graph]@0.4")
    assert parsed["ok"] is True
    assert parsed["ast"]["op"] == "row"


def test_doctor_reports_core_kernel_status() -> None:
    doc = run_doctor()
    assert "core_kernel" in doc["checks"]
    assert doc["checks"]["core_kernel"]["active"] in ("rust", "python")


def test_rust_vs_python_differential_parity(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    monkeypatch.setenv("GLOSS_ENGINE_BACKEND", "auto")
    if not bridge.is_rust_active():
        pytest.skip("Native libgloss_core not built in this environment")

    # 1. CSC sparse binary round-trip via GlossBundle (rust vs python)
    bdir = tmp_path / "mini.gloss"
    (bdir / "scene").mkdir(parents=True)
    (bdir / "asset-map.json").write_text(json.dumps({"schema_version": "1.4.0", "capture_id": "c1"}))
    write_sparse_feature_sidecar(
        bdir,
        "expr",
        ["TP53", "EGFR"],
        n_obs=500,
        csc_columns={
            "TP53": ([1, 42, 499], [2.5, 7.25, 0.5]),
            "EGFR": ([0, 10], [1.0, 3.0]),
        },
    )
    monkeypatch.setenv("GLOSS_ENGINE_BACKEND", "python")
    b_py = load_bundle(bdir)
    py_pairs = b_py.load_sparse_feature_pairs("expr", "TP53")

    monkeypatch.setenv("GLOSS_ENGINE_BACKEND", "rust")
    b_rs = load_bundle(bdir)
    rs_pairs = b_rs.load_sparse_feature_pairs("expr", "TP53")
    assert py_pairs == rs_pairs

    # 2. Quantile & Spearman parity
    vals = [1.0, 3.0, 5.0, 8.0, 13.0, 21.0]
    for p in (0.0, 0.25, 0.5, 0.75, 1.0):
        assert math.isclose(quantile_r7(vals, p), bridge.quantile_r7_fast(vals, p) or 0.0, abs_tol=1e-9)
    rho = bridge.spearman_rho_fast([1.0, 2.0, 3.0, 4.0], [2.0, 4.0, 6.0, 8.0])
    assert rho is not None and math.isclose(rho, 1.0, abs_tol=1e-9)

    # 3. Spatial R-Tree polygon & point queries
    polys = [
        {"bbox_pt": [0.0, 0.0, 10.0, 10.0], "ring_pt": [[0, 0], [10, 0], [10, 10], [0, 10]]},
        {"bbox_pt": [20.0, 20.0, 30.0, 30.0], "ring_pt": [[20, 20], [30, 20], [30, 30], [20, 30]]},
    ]
    assert bridge.spatial_query_polygons_fast(polys, point=(5.0, 5.0)) == [0]
    assert bridge.spatial_query_polygons_fast(polys, box=(15.0, 15.0, 25.0, 25.0)) == [1]

    # 4. Layout algebra parity
    for expr in ("figA | figB", "(a | b) / c", "figure:x@0.7 | [inspector, *table:x.raw]@0.3", "bad@"):
        monkeypatch.setenv("GLOSS_ENGINE_BACKEND", "python")
        p_res = parse_layout_algebra(expr)
        monkeypatch.setenv("GLOSS_ENGINE_BACKEND", "rust")
        r_res = parse_layout_algebra(expr)
        assert p_res["ok"] == r_res["ok"]
        if p_res["ok"]:
            assert p_res["ast"] == r_res["ast"]
            assert p_res["figures"] == r_res["figures"]
            assert p_res["views"] == r_res["views"]

    # 5. Real bundle verify_view + audit_perceptual parity
    sample = _sample_bundle_path()
    if sample is not None:
        b = load_bundle(sample)
        svg_p = sample / "scene" / "scene.svg"
        monkeypatch.setenv("GLOSS_ENGINE_BACKEND", "python")
        fv_py = verify_view(b, svg_p)
        pg_py = audit_perceptual(b)

        monkeypatch.setenv("GLOSS_ENGINE_BACKEND", "rust")
        fv_rs = verify_view(b, svg_p)
        pg_rs = audit_perceptual(b)

        assert fv_py["gate_status"] == fv_rs["gate_status"]
        assert fv_py["checked_primitives"] == fv_rs["checked_primitives"]
        assert fv_rs["engine_backend"] == "rust"
        assert math.isclose(fv_py["max_affine_residual_pt"], fv_rs["max_affine_residual_pt"], abs_tol=1e-5)
        assert pg_py["perceptual_status"] == pg_rs["perceptual_status"]
        assert pg_py["score"] == pg_rs["score"]


def test_standalone_zero_python_gloss_core_cli() -> None:
    if not CLI_BIN.is_file():
        pytest.skip("gloss-core-cli binary not built in this environment")
    ver = subprocess.run([str(CLI_BIN), "version"], capture_output=True, text=True, check=True)
    assert ver.stdout.strip().startswith("0.")

    parsed = subprocess.run(
        [str(CLI_BIN), "parse-layout", "figA@0.6 | [inspector, *graph]@0.4"],
        capture_output=True,
        text=True,
        check=True,
    )
    doc = json.loads(parsed.stdout)
    assert doc["ok"] is True
    assert doc["ast"]["op"] == "row"

    sample = _sample_bundle_path()
    if sample is not None:
        res = subprocess.run(
            [str(CLI_BIN), "verify-view", str(sample), str(sample / "scene" / "scene.svg")],
            capture_output=True,
            text=True,
            check=True,
        )
        rec = json.loads(res.stdout)
        assert rec["ok"] is True
        assert rec["gate_status"] == "PASS"
        assert rec["engine_backend"] == "rust"
