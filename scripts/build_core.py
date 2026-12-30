#!/usr/bin/env python3
"""Build & stage `packages/core-rs` native C-ABI library, standalone CLI, and WebAssembly artifact."""

from __future__ import annotations

import argparse
import gzip
from pathlib import Path
import shutil
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
CORE_RS = ROOT / "packages" / "core-rs"
MANIFEST = CORE_RS / "Cargo.toml"
ENGINE_NATIVE_DIR = ROOT / "packages" / "engine" / "src" / "gloss_tools" / "_native"
CANVAS_WASM_DIR = ROOT / "packages" / "canvas" / "dist" / "wasm"


def _native_lib_name() -> str:
    if sys.platform == "darwin":
        return "libgloss_core.dylib"
    if sys.platform.startswith("win"):
        return "gloss_core.dll"
    return "libgloss_core.so"


def _run(cmd: list[str]) -> None:
    print("+", " ".join(cmd), flush=True)
    subprocess.run(cmd, cwd=ROOT, check=True)


def main() -> int:
    ap = argparse.ArgumentParser(description="Build gloss-core native FFI, CLI, and WASM targets.")
    ap.add_argument("--skip-native", action="store_true")
    ap.add_argument("--skip-wasm", action="store_true")
    ap.add_argument("--stage-engine-native", action="store_true", help="Copy native cdylib into gloss_tools/_native/ for local development.")
    args = ap.parse_args()

    if not args.skip_native:
        _run(["cargo", "build", "--manifest-path", str(MANIFEST), "--release", "-p", "gloss-ffi", "-p", "gloss-cli"])
        lib_src = CORE_RS / "target" / "release" / _native_lib_name()
        if not lib_src.is_file():
            raise FileNotFoundError(f"Expected built library at {lib_src}")
        print(f"Built native library: {lib_src} ({lib_src.stat().st_size:,} bytes)")
        if args.stage_engine_native:
            ENGINE_NATIVE_DIR.mkdir(parents=True, exist_ok=True)
            dst = ENGINE_NATIVE_DIR / lib_src.name
            shutil.copy2(lib_src, dst)
            print(f"Staged local library: {dst}")

    if not args.skip_wasm:
        _run(
            [
                "cargo",
                "build",
                "--manifest-path",
                str(MANIFEST),
                "--profile",
                "wasm-release",
                "--target",
                "wasm32-unknown-unknown",
                "-p",
                "gloss-wasm",
            ]
        )
        wasm_src = CORE_RS / "target" / "wasm32-unknown-unknown" / "wasm-release" / "gloss_core_wasm.wasm"
        if not wasm_src.is_file():
            raise FileNotFoundError(f"Expected built wasm at {wasm_src}")
        CANVAS_WASM_DIR.mkdir(parents=True, exist_ok=True)
        wasm_dst = CANVAS_WASM_DIR / "gloss_core.wasm"
        shutil.copy2(wasm_src, wasm_dst)
        if shutil.which("wasm-opt"):
            _run(["wasm-opt", "-Oz", "--enable-bulk-memory", "-o", str(wasm_dst), str(wasm_dst)])
        raw = wasm_dst.read_bytes()
        gz = gzip.compress(raw, compresslevel=9)
        print(
            f"Staged WASM: {wasm_dst} (raw={len(raw):,} bytes / {len(raw)/1024:.1f} KB, "
            f"gzip={len(gz):,} bytes / {len(gz)/1024:.1f} KB)"
        )

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
