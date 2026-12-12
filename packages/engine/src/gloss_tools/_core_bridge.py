"""Transparent Rust/Native Acceleration Bridge & Differential Fallback (`_core_bridge.py`).

Controlled by `GLOSS_ENGINE_BACKEND`:
- `auto` (default): Prefer compiled `gloss_core_native` (PyO3 abi3 wheel) or
  `libgloss_core.{dylib,so,dll}` (C-ABI via GIL-releasing ctypes), falling back
  cleanly to pure-Python reference implementations if no native binary is built.
- `rust`: Force native Rust backend (raises RuntimeError if unavailable).
- `python`: Force pure-Python reference backend (used as differential oracle in CI).
"""

from __future__ import annotations

import ctypes
import json
import os
from pathlib import Path
import struct
import sys
from typing import Any

_NATIVE_LOADED = False
_PYO3_MOD: Any = None
_CDYLIB: Any = None
_CDYLIB_PATH: str | None = None
_LOAD_ERROR: str | None = None


def _lib_filenames() -> tuple[str, ...]:
    if sys.platform == "darwin":
        return ("libgloss_core.dylib",)
    if sys.platform.startswith("win"):
        return ("gloss_core.dll", "libgloss_core.dll")
    return ("libgloss_core.so",)


def _candidate_cdylib_paths() -> list[Path]:
    env_p = os.environ.get("GLOSS_CORE_LIB", "").strip()
    out: list[Path] = []
    if env_p:
        out.append(Path(env_p).expanduser().resolve())
    pkg_dir = Path(__file__).resolve().parent
    # Bundled inside wheel (`gloss_tools/_native/`) or local Cargo workspace build
    roots = [
        pkg_dir / "_native",
        pkg_dir.parents[2] / "core-rs" / "target" / "release",
        pkg_dir.parents[2] / "core-rs" / "target" / "debug",
    ]
    for root in roots:
        for fname in _lib_filenames():
            out.append(root / fname)
    return out


def _init_native_once() -> None:
    global _NATIVE_LOADED, _PYO3_MOD, _CDYLIB, _CDYLIB_PATH, _LOAD_ERROR
    if _NATIVE_LOADED:
        return
    _NATIVE_LOADED = True

    # 1. Try PyO3 native extension module first (`gloss_core_native`)
    try:
        import gloss_core_native  # type: ignore[import-not-found]

        _PYO3_MOD = gloss_core_native
        return
    except Exception:
        pass

    # 2. Try C-ABI shared library (`libgloss_core.{dylib,so,dll}`) via ctypes (releases GIL)
    for cand in _candidate_cdylib_paths():
        if not cand.is_file():
            continue
        try:
            lib = ctypes.CDLL(str(cand))
            lib.gloss_core_version.argtypes = []
            lib.gloss_core_version.restype = ctypes.c_char_p

            lib.gloss_core_invoke.argtypes = [
                ctypes.c_char_p,
                ctypes.c_size_t,
                ctypes.c_char_p,
                ctypes.c_size_t,
                ctypes.POINTER(ctypes.c_void_p),
                ctypes.POINTER(ctypes.c_size_t),
            ]
            lib.gloss_core_invoke.restype = ctypes.c_int32

            lib.gloss_core_invoke_bin.argtypes = [
                ctypes.c_char_p,
                ctypes.c_size_t,
                ctypes.c_char_p,
                ctypes.c_size_t,
                ctypes.c_char_p,
                ctypes.c_size_t,
                ctypes.POINTER(ctypes.c_void_p),
                ctypes.POINTER(ctypes.c_size_t),
            ]
            lib.gloss_core_invoke_bin.restype = ctypes.c_int32

            lib.gloss_core_free.argtypes = [ctypes.c_void_p, ctypes.c_size_t]
            lib.gloss_core_free.restype = None

            _CDYLIB = lib
            _CDYLIB_PATH = str(cand)
            return
        except Exception as exc:
            _LOAD_ERROR = str(exc)


def reset_backend_cache() -> None:
    """Reset lazy discovery cache (useful after building native library in-process)."""
    global _NATIVE_LOADED, _PYO3_MOD, _CDYLIB, _CDYLIB_PATH, _LOAD_ERROR
    _NATIVE_LOADED = False
    _PYO3_MOD = None
    _CDYLIB = None
    _CDYLIB_PATH = None
    _LOAD_ERROR = None


def requested_backend() -> str:
    val = os.environ.get("GLOSS_ENGINE_BACKEND", "auto").strip().lower()
    return val if val in ("auto", "rust", "python") else "auto"


def is_rust_active() -> bool:
    req = requested_backend()
    if req == "python":
        return False
    _init_native_once()
    if _PYO3_MOD is not None or _CDYLIB is not None:
        return True
    if req == "rust":
        raise RuntimeError(
            f"GLOSS_ENGINE_BACKEND=rust requested but native gloss-core library not found. "
            f"Run `python3 scripts/build_core.py` first. (last_error={_LOAD_ERROR})"
        )
    return False


def backend_info() -> dict[str, Any]:
    req = requested_backend()
    if req == "python":
        return {"requested": "python", "active": "python", "transport": "pure_python", "version": None}
    _init_native_once()
    if _PYO3_MOD is not None:
        return {
            "requested": req,
            "active": "rust",
            "transport": "pyo3",
            "version": str(_PYO3_MOD.version()),
        }
    if _CDYLIB is not None:
        ver_raw = _CDYLIB.gloss_core_version()
        return {
            "requested": req,
            "active": "rust",
            "transport": "ctypes_ffi",
            "library_path": _CDYLIB_PATH,
            "version": ver_raw.decode("utf-8") if ver_raw else None,
        }
    return {
        "requested": req,
        "active": "python",
        "transport": "pure_python_fallback",
        "version": None,
        "load_error": _LOAD_ERROR,
    }


def _invoke_json(op: str, payload: dict[str, Any]) -> Any | None:
    if not is_rust_active():
        return None
    req_bytes = json.dumps(payload, separators=(",", ":"), ensure_ascii=False).encode("utf-8")
    if _PYO3_MOD is not None:
        res_str = _PYO3_MOD.invoke_json(op, req_bytes.decode("utf-8"))
        return json.loads(res_str)
    assert _CDYLIB is not None
    op_bytes = op.encode("utf-8")
    out_ptr = ctypes.c_void_p()
    out_len = ctypes.c_size_t()
    rc = _CDYLIB.gloss_core_invoke(
        op_bytes,
        len(op_bytes),
        req_bytes,
        len(req_bytes),
        ctypes.byref(out_ptr),
        ctypes.byref(out_len),
    )
    try:
        raw = ctypes.string_at(out_ptr.value, out_len.value) if out_ptr.value and out_len.value else b""
    finally:
        if out_ptr.value:
            _CDYLIB.gloss_core_free(out_ptr, out_len.value)
    if rc != 0:
        msg = raw.decode("utf-8", errors="replace") if raw else f"rc={rc}"
        raise RuntimeError(f"gloss-core '{op}' failed: {msg}")
    return json.loads(raw.decode("utf-8"))


def _invoke_bin(op: str, meta: dict[str, Any], raw_bin: bytes) -> bytes | None:
    if not is_rust_active():
        return None
    meta_bytes = json.dumps(meta, separators=(",", ":"), ensure_ascii=False).encode("utf-8")
    if _PYO3_MOD is not None:
        return bytes(_PYO3_MOD.invoke_bin(op, meta_bytes.decode("utf-8"), raw_bin))
    assert _CDYLIB is not None
    op_bytes = op.encode("utf-8")
    out_ptr = ctypes.c_void_p()
    out_len = ctypes.c_size_t()
    rc = _CDYLIB.gloss_core_invoke_bin(
        op_bytes,
        len(op_bytes),
        meta_bytes,
        len(meta_bytes),
        raw_bin,
        len(raw_bin),
        ctypes.byref(out_ptr),
        ctypes.byref(out_len),
    )
    try:
        out = ctypes.string_at(out_ptr.value, out_len.value) if out_ptr.value and out_len.value else b""
    finally:
        if out_ptr.value:
            _CDYLIB.gloss_core_free(out_ptr, out_len.value)
    if rc != 0:
        msg = out.decode("utf-8", errors="replace") if out else f"rc={rc}"
        raise RuntimeError(f"gloss-core bin '{op}' failed: {msg}")
    return out


# ---------------------------------------------------------------------------
# Typed Bridge Functions (return None when pure-Python fallback should run)
# ---------------------------------------------------------------------------


def sha256_hex_fast(data: bytes) -> str | None:
    out = _invoke_bin("sha256_hex", {}, data)
    return out.decode("ascii") if out is not None else None


def decode_sparse_csc_column_fast(comp_bytes: bytes) -> tuple[list[int], list[float]] | None:
    raw = _invoke_bin("decode_sparse_csc", {}, comp_bytes)
    if raw is None:
        return None
    if len(raw) < 4:
        return ([], [])
    nnz = struct.unpack_from("<I", raw, 0)[0]
    idx_end = 4 + 4 * nnz
    idxs = list(struct.unpack_from(f"<{nnz}I", raw, 4)) if nnz else []
    vals = list(struct.unpack_from(f"<{nnz}f", raw, idx_end)) if nnz else []
    return (idxs, vals)


def parse_csv_columns_fast(csv_bytes: bytes, wanted: list[str] | None = None) -> dict[str, Any] | None:
    raw = _invoke_bin("parse_csv_columns", {"wanted": wanted or []}, csv_bytes)
    if raw is None:
        return None
    return json.loads(raw.decode("utf-8"))


def quantile_r7_fast(values: list[float], p: float) -> float | None:
    res = _invoke_json("quantile_r7", {"values": values, "p": p})
    if res is None:
        return None
    return float(res["value"])


def spearman_rho_fast(xs: list[float], ys: list[float]) -> float | None:
    res = _invoke_json("spearman_rho", {"xs": xs, "ys": ys})
    if res is None:
        return None
    return None if res.get("value") is None else float(res["value"])


def spatial_query_polygons_fast(
    polygons: list[dict[str, Any]],
    *,
    point: tuple[float, float] | None = None,
    box: tuple[float, float, float, float] | None = None,
) -> list[int] | None:
    payload: dict[str, Any] = {"polygons": polygons}
    if point is not None:
        payload["point"] = [float(point[0]), float(point[1])]
    if box is not None:
        payload["box"] = [float(v) for v in box]
    res = _invoke_json("spatial_query_polygons", payload)
    if res is None:
        return None
    return [int(i) for i in res.get("indices", [])]


def spatial_query_points_fast(
    points: list[tuple[float, float, float]],
    *,
    point: tuple[float, float] | None = None,
    box: tuple[float, float, float, float] | None = None,
    pad: float = 0.0,
) -> list[int] | None:
    payload: dict[str, Any] = {
        "points": [[float(x), float(y), float(r)] for x, y, r in points],
        "pad": float(pad),
    }
    if point is not None:
        payload["point"] = [float(point[0]), float(point[1])]
    if box is not None:
        payload["box"] = [float(v) for v in box]
    res = _invoke_json("spatial_query_points", payload)
    if res is None:
        return None
    return [int(i) for i in res.get("indices", [])]


def index_svg_world_fast(svg_bytes: bytes) -> dict[str, list[dict[str, Any]]] | None:
    raw = _invoke_bin("index_svg_world", {}, svg_bytes)
    if raw is None:
        return None
    return json.loads(raw.decode("utf-8"))


def verify_view_in_memory_fast(
    *,
    asset_map: dict[str, Any],
    leaves: list[dict[str, Any]],
    elements: list[dict[str, Any]],
    orig_svg_utf8: str,
    derived_svg_utf8: str,
    authorized_gates: list[str] | None = None,
    tol_pt: float = 0.05,
    allow_label_move: bool = True,
) -> dict[str, Any] | None:
    return _invoke_json(
        "verify_view",
        {
            "asset_map": asset_map,
            "leaves": leaves,
            "elements": elements,
            "orig_svg": orig_svg_utf8,
            "derived_svg": derived_svg_utf8,
            "authorized_gates": list(authorized_gates or []),
            "tol_pt": float(tol_pt),
            "allow_label_move": bool(allow_label_move),
        },
    )


def ciede2000_fast(hex1: str, hex2: str, deficiency: str | None = None) -> float | None:
    res = _invoke_json("color_delta_e", {"hex1": hex1, "hex2": hex2, "deficiency": deficiency})
    if res is None:
        return None
    return None if res.get("value") is None else float(res["value"])


def sweep_overplotting_fast(marks: list[tuple[float, float, float, float, bool]]) -> dict[str, Any] | None:
    return _invoke_json(
        "sweep_overplotting",
        {"marks": [[x0, y0, x1, y1, bool(op)] for x0, y0, x1, y1, op in marks]},
    )


def audit_perceptual_in_memory_fast(
    *,
    asset_map: dict[str, Any],
    leaves: list[dict[str, Any]],
    elements: list[dict[str, Any]],
    svg_utf8: str,
    derived_svg_utf8: str | None = None,
    tables: dict[str, dict[str, Any]] | None = None,
) -> dict[str, Any] | None:
    return _invoke_json(
        "audit_perceptual",
        {
            "asset_map": asset_map,
            "leaves": leaves,
            "elements": elements,
            "svg": svg_utf8,
            "derived_svg": derived_svg_utf8,
            "tables": tables or {},
        },
    )


def parse_layout_algebra_fast(expr: str) -> dict[str, Any] | None:
    return _invoke_json("parse_layout_algebra", {"expr": expr})


def solve_label_collisions_fast(payload: dict[str, Any]) -> dict[str, Any] | None:
    return _invoke_json("solve_label_collisions", payload)
