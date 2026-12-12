#!/usr/bin/env python3
"""Controlled 5-Condition Model Ablation & Human Pilot Evaluation Harness (T11).

Implements the dual-track evaluation protocol in `docs/upgrade-acceptance.md` §4:
  1. Leak-free task packet builder across 5 information conditions:
       - A (`png_only`): PNG image(s) only
       - B (`plain_svg`): Stripped plain SVG with ALL `data-gloss-*` and gloss metadata removed
       - C (`png_data_code`): PNG + raw CSV tables + plotting source code
       - D (`gloss_readonly_generic_fs`): Complete read-only `.gloss/` bundle(s), generic file access only
       - E (`gloss_with_tools`): Same `.gloss/` bundle(s) as D + `gloss-tools` deterministic tools
     Automatically strips `.gloss.work/`, `.gloss.view/`, `.gloss-project.json`, demo scripts, and
     historical reports so ground-truth answers never leak into evaluation inputs.
  2. Deterministic run-schedule generator (frozen model/seed/budgets, independent sessions, random order,
     explicit `dev` vs `holdout` project split separation).
  3. Deterministic ablation scorer separating `correct`, `wrong`, `valid_abstention`,
     `unsupported_assertion`, and `timeout` with explicit numerators/denominators, recall, precision,
     fidelity pass rate, answerable rate, latency, and token usage.
  4. Human pilot decision calculator implementing `1 - tool_time / manual_time`, zero-missed-critical
     & zero-misattached-comment gates, anti-all-abstention check, and 30% median time-savings gate.
"""

from __future__ import annotations

import argparse
from collections import Counter
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import random
import re
import shutil
import statistics
import subprocess
import sys
from tempfile import TemporaryDirectory
from typing import Any
import xml.etree.ElementTree as ET

REPO_ROOT = Path(__file__).resolve().parents[1]
if str(REPO_ROOT / "packages" / "engine" / "src") not in sys.path:
    sys.path.insert(0, str(REPO_ROOT / "packages" / "engine" / "src"))

CONDITIONS: dict[str, dict[str, Any]] = {
    "A": {
        "name": "png_only",
        "label": "PNG only",
        "allowed_tools": ["vision_read"],
        "comparison_role": "Baseline reading directly from raster figure image",
    },
    "B": {
        "name": "plain_svg",
        "label": "Plain SVG (gloss semantics stripped)",
        "allowed_tools": ["read_file", "grep"],
        "comparison_role": "Gain from raw vector geometry & text without gloss semantic bindings",
    },
    "C": {
        "name": "png_data_code",
        "label": "PNG + raw CSV tables + plotting code",
        "allowed_tools": ["vision_read", "read_file", "list_dir", "grep"],
        "comparison_role": "Standard workflow with source data and plotting code",
    },
    "D": {
        "name": "gloss_readonly_generic_fs",
        "label": "Read-only .gloss bundle (generic file tools only)",
        "allowed_tools": ["read_file", "list_dir", "grep"],
        "comparison_role": "Combined packaging + compiler metadata gain vs C (not pure format effect)",
    },
    "E": {
        "name": "gloss_with_tools",
        "label": "Read-only .gloss bundle + gloss-tools",
        "allowed_tools": ["glt", "gloss-mcp"],
        "comparison_role": "Deterministic gloss-tools gain over generic file reading on identical .gloss bundle (E vs D)",
    },
}

TASK_FAMILIES = (
    "entity_localization",
    "silent_drops",
    "quantitative_claims",
    "explanation_evidence",
    "view_fidelity",
    "cross_version_diff",
)

VALID_OUTCOMES = {
    "correct",
    "wrong",
    "valid_abstention",
    "unsupported_assertion",
    "timeout",
}

FORBIDDEN_LEAK_NAMES = (
    ".gloss.work",
    ".gloss.view",
    ".gloss-project.json",
    ".gloss-space",
    "run_showcase.py",
    "scorecard.json",
    "scorecard.md",
)

GLOSS_SEMANTIC_TOKENS = (
    "data-gloss-",
    "gloss:",
    "gloss-meta",
    "gloss-semantic",
)


def _now_utc() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _sha256_file(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def strip_svg_gloss_semantics(svg_text: str) -> str:
    """Strip ALL `data-gloss-*` attributes, gloss comments, and gloss metadata from an SVG string."""
    # Remove any XML comments containing gloss provenance
    cleaned = re.sub(r"<!--[\s\S]*?-->", "", svg_text)
    try:
        ET.register_namespace("", "http://www.w3.org/2000/svg")
        root = ET.fromstring(cleaned)
    except ET.ParseError:
        # Fallback regex stripping if XML has non-standard entities
        cleaned = re.sub(r'\s+data-gloss-[a-zA-Z0-9_-]+="[^"]*"', "", cleaned)
        cleaned = re.sub(r"\s+data-gloss-[a-zA-Z0-9_-]+='[^']*'", "", cleaned)
        cleaned = re.sub(r"<metadata[^>]*>[\s\S]*?</metadata>", "", cleaned, flags=re.IGNORECASE)
        return cleaned

    for elem in list(root.iter()):
        for attr in list(elem.attrib.keys()):
            low = attr.lower()
            if "data-gloss" in low or "gloss" in low:
                del elem.attrib[attr]
        # Remove <metadata> or gloss-specific child blocks
        for child in list(elem):
            tag_local = child.tag.split("}", 1)[-1].lower()
            if tag_local == "metadata" or "gloss" in tag_local:
                elem.remove(child)

    out = ET.tostring(root, encoding="unicode")
    # Secondary sweep in case any stray attribute prefix survived
    out = re.sub(r'\s+data-gloss-[a-zA-Z0-9_-]+="[^"]*"', "", out)
    out = re.sub(r"\s+data-gloss-[a-zA-Z0-9_-]+='[^']*'", "", out)
    return out


def _try_render_svg_to_png(svg_path: Path, png_out: Path) -> tuple[bool, str]:
    """Attempt rasterizing an SVG to PNG via installed system rasterizers without fabricating content."""
    if shutil.which("rsvg-convert"):
        proc = subprocess.run(
            ["rsvg-convert", "-o", str(png_out), str(svg_path)],
            capture_output=True,
            text=True,
        )
        if proc.returncode == 0 and png_out.is_file() and png_out.stat().st_size > 0:
            return True, "rsvg-convert"
    if shutil.which("inkscape"):
        proc = subprocess.run(
            ["inkscape", str(svg_path), "--export-type=png", f"--export-filename={png_out}"],
            capture_output=True,
            text=True,
        )
        if proc.returncode == 0 and png_out.is_file() and png_out.stat().st_size > 0:
            return True, "inkscape"
    try:
        import cairosvg  # type: ignore

        cairosvg.svg2png(url=str(svg_path), write_to=str(png_out))
        if png_out.is_file() and png_out.stat().st_size > 0:
            return True, "cairosvg"
    except Exception:
        pass
    return False, "no_svg_rasterizer_available"


def _copy_readonly_bundle(src_bundle: Path, dst_bundle: Path) -> list[str]:
    """Copy a `.gloss/` crystal cleanly without sidecars or hidden scratch files."""
    if dst_bundle.exists():
        shutil.rmtree(dst_bundle)
    shutil.copytree(
        src_bundle,
        dst_bundle,
        ignore=shutil.ignore_patterns("*.work", "*.view", ".DS_Store", "__pycache__"),
    )
    return sorted(str(p.relative_to(dst_bundle)) for p in dst_bundle.rglob("*") if p.is_file())


def verify_packet_isolation(packet_root: Path, condition: str) -> dict[str, Any]:
    """Audit a prepared condition directory for leakage of answers, sidecars, or forbidden tokens."""
    violations: list[dict[str, str]] = []

    for p in packet_root.rglob("*"):
        rel = str(p.relative_to(packet_root))
        for bad in FORBIDDEN_LEAK_NAMES:
            if bad in p.parts or rel.endswith(bad):
                violations.append({"code": "FORBIDDEN_LEAK_PATH", "path": rel, "detail": f"Matched forbidden '{bad}'"})
        if condition in ("A", "B", "C") and any(part.endswith(".gloss") for part in p.parts):
            violations.append({"code": "GLOSS_BUNDLE_IN_NON_GLOSS_CONDITION", "path": rel, "detail": f"Condition {condition} must not include .gloss bundle"})
        if condition == "A" and p.is_file() and p.suffix.lower() in (".svg", ".csv", ".r", ".py"):
            violations.append({"code": "NON_RASTER_IN_CONDITION_A", "path": rel, "detail": f"Condition A allows PNG/shared manuscript only, found {p.suffix}"})
        if condition == "B" and p.is_file() and p.suffix.lower() == ".svg":
            txt = p.read_text(encoding="utf-8", errors="ignore")
            for tok in GLOSS_SEMANTIC_TOKENS:
                if tok in txt:
                    violations.append({"code": "GLOSS_SEMANTIC_TOKEN_IN_PLAIN_SVG", "path": rel, "detail": f"Found forbidden token '{tok}'"})
        if condition == "C" and p.is_file() and p.name.startswith("built_"):
            violations.append({"code": "COMPILER_BUILT_TABLE_IN_CONDITION_C", "path": rel, "detail": "Condition C must contain raw input tables only, not compiler built_* tables"})

    return {
        "ok": len(violations) == 0,
        "condition": condition,
        "packet_root": str(packet_root),
        "violation_count": len(violations),
        "violations": violations,
    }


def prepare_condition_packets(
    *,
    bundles: list[Path],
    out_dir: Path,
    project_id: str,
    split: str = "dev",
    manuscript_path: Path | None = None,
    external_materials: list[Path] | None = None,
    png_map: dict[str, Path] | None = None,
    conditions: tuple[str, ...] = ("A", "B", "C", "D", "E"),
) -> dict[str, Any]:
    """Build cleanly isolated condition packets (A–E) for a single project/task bundle set."""
    if split not in ("dev", "holdout"):
        raise ValueError(f"split must be 'dev' or 'holdout', got {split!r}")

    out_dir.mkdir(parents=True, exist_ok=True)
    png_lookup = {str(k): Path(v) for k, v in (png_map or {}).items()}
    packet_summaries: dict[str, Any] = {}
    all_ok = True

    for cond in conditions:
        if cond not in CONDITIONS:
            raise ValueError(f"Unknown condition {cond!r}")
        cdir = out_dir / f"cond_{cond}_{CONDITIONS[cond]['name']}"
        if cdir.exists():
            shutil.rmtree(cdir)
        cdir.mkdir(parents=True, exist_ok=True)

        # Shared manuscript and approved external materials (identical across A–E)
        shared_files: list[str] = []
        if manuscript_path and manuscript_path.is_file():
            m_dst = cdir / "shared" / manuscript_path.name
            m_dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(manuscript_path, m_dst)
            shared_files.append(str(m_dst.relative_to(cdir)))
        for ext_p in external_materials or []:
            if ext_p.is_file():
                e_dst = cdir / "shared" / "external" / ext_p.name
                e_dst.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(ext_p, e_dst)
                shared_files.append(str(e_dst.relative_to(cdir)))

        figure_entries: list[dict[str, Any]] = []
        missing_pngs: list[str] = []

        for bpath in bundles:
            bpath = Path(bpath).resolve()
            stem = bpath.name[:-6] if bpath.name.endswith(".gloss") else bpath.stem
            fig_entry: dict[str, Any] = {"figure_id": stem, "files": []}

            if cond in ("A", "C"):
                png_dst = cdir / "figures" / f"{stem}.png"
                png_dst.parent.mkdir(parents=True, exist_ok=True)
                src_png = png_lookup.get(stem) or png_lookup.get(bpath.name)
                if src_png is None:
                    for cand_png in (bpath / "assets" / "preview.png", bpath / "assets" / "original.png", bpath / "scene" / "scene.png"):
                        if cand_png.is_file():
                            src_png = cand_png
                            break
                if src_png and src_png.is_file():
                    shutil.copy2(src_png, png_dst)
                    fig_entry["png_status"] = "COPIED"
                    fig_entry["files"].append(str(png_dst.relative_to(cdir)))
                else:
                    svg_src = bpath / "assets" / "original.svg"
                    if not svg_src.is_file():
                        svg_src = bpath / "scene" / "scene.svg"
                    if svg_src.is_file():
                        ok_r, backend = _try_render_svg_to_png(svg_src, png_dst)
                        if ok_r:
                            fig_entry["png_status"] = f"RENDERED:{backend}"
                            fig_entry["files"].append(str(png_dst.relative_to(cdir)))
                        else:
                            fig_entry["png_status"] = "MISSING_PNG_RASTERIZER"
                            missing_pngs.append(stem)
                    else:
                        fig_entry["png_status"] = "MISSING_SOURCE_IMAGE"
                        missing_pngs.append(stem)

            if cond == "B":
                svg_src = bpath / "assets" / "original.svg"
                if not svg_src.is_file():
                    svg_src = bpath / "scene" / "scene.svg"
                if svg_src.is_file():
                    stripped = strip_svg_gloss_semantics(svg_src.read_text(encoding="utf-8"))
                    svg_dst = cdir / "figures" / f"{stem}.svg"
                    svg_dst.parent.mkdir(parents=True, exist_ok=True)
                    svg_dst.write_text(stripped, encoding="utf-8")
                    fig_entry["files"].append(str(svg_dst.relative_to(cdir)))

            if cond == "C":
                # Copy ONLY raw input tables (exclude compiler `built_*` tables) + plotting source code
                tbl_dir = bpath / "tables"
                if tbl_dir.is_dir():
                    for csv_f in sorted(tbl_dir.glob("*.csv")):
                        if csv_f.name.startswith("built_"):
                            continue
                        dst_csv = cdir / "data" / stem / csv_f.name
                        dst_csv.parent.mkdir(parents=True, exist_ok=True)
                        shutil.copy2(csv_f, dst_csv)
                        fig_entry["files"].append(str(dst_csv.relative_to(cdir)))
                code_dir = bpath / "sources" / "code"
                if code_dir.is_dir():
                    for cf in sorted(code_dir.rglob("*")):
                        if cf.is_file():
                            dst_cf = cdir / "code" / stem / cf.relative_to(code_dir)
                            dst_cf.parent.mkdir(parents=True, exist_ok=True)
                            shutil.copy2(cf, dst_cf)
                            fig_entry["files"].append(str(dst_cf.relative_to(cdir)))

            if cond in ("D", "E"):
                dst_b = cdir / "bundles" / bpath.name
                copied = _copy_readonly_bundle(bpath, dst_b)
                fig_entry["files"].extend([f"bundles/{bpath.name}/{rf}" for rf in copied])

            figure_entries.append(fig_entry)

        iso = verify_packet_isolation(cdir, cond)
        if not iso["ok"]:
            all_ok = False

        manifest = {
            "format": "gloss-ablation-packet",
            "version": "1.0.0",
            "project_id": project_id,
            "split": split,
            "condition": cond,
            "condition_meta": CONDITIONS[cond],
            "shared_files": shared_files,
            "figures": figure_entries,
            "missing_pngs": missing_pngs,
            "isolation_audit": iso,
            "created_at": _now_utc(),
        }
        (cdir / "packet_manifest.json").write_text(json.dumps(manifest, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        packet_summaries[cond] = manifest

    return {
        "ok": all_ok,
        "project_id": project_id,
        "split": split,
        "out_dir": str(out_dir),
        "conditions": packet_summaries,
    }


def generate_run_schedule(
    *,
    tasks: list[dict[str, Any]],
    model_id: str,
    conditions: tuple[str, ...] = ("A", "B", "C", "D", "E"),
    repeats: int = 3,
    seed: int = 20260401,
    time_budget_sec: int = 180,
    token_budget: int = 32000,
) -> dict[str, Any]:
    """Generate a frozen, randomized, independent-session evaluation schedule with strict dev/holdout separation."""
    dev_projects = {str(t.get("project_id")) for t in tasks if t.get("split") == "dev"}
    holdout_projects = {str(t.get("project_id")) for t in tasks if t.get("split") == "holdout"}
    overlap = sorted(dev_projects & holdout_projects)
    if overlap:
        return {
            "ok": False,
            "error_code": "ERR_PROJECT_SPLIT_LEAKAGE",
            "summary": f"Projects appear in both dev and holdout splits: {overlap}",
            "overlapping_projects": overlap,
        }

    sessions: list[dict[str, Any]] = []
    for t in tasks:
        fam = str(t.get("family") or "")
        if fam not in TASK_FAMILIES:
            return {
                "ok": False,
                "error_code": "ERR_UNKNOWN_TASK_FAMILY",
                "summary": f"Task {t.get('task_id')} has unknown family '{fam}'; must be one of {TASK_FAMILIES}.",
            }
        for cond in conditions:
            for rep in range(1, repeats + 1):
                sid = f"{t['task_id']}__{cond}__r{rep}"
                sessions.append(
                    {
                        "session_id": sid,
                        "task_id": t["task_id"],
                        "family": fam,
                        "project_id": t["project_id"],
                        "split": t.get("split", "dev"),
                        "condition": cond,
                        "allowed_tools": list(CONDITIONS[cond]["allowed_tools"]),
                        "repeat": rep,
                        "model_id": model_id,
                        "time_budget_sec": time_budget_sec,
                        "token_budget": token_budget,
                        "independent_session": True,
                    }
                )

    rng = random.Random(seed)
    rng.shuffle(sessions)
    for idx, sess in enumerate(sessions, start=1):
        sess["run_order"] = idx

    return {
        "ok": True,
        "format": "gloss-ablation-schedule",
        "frozen_config": {
            "model_id": model_id,
            "conditions": list(conditions),
            "repeats": repeats,
            "seed": seed,
            "time_budget_sec": time_budget_sec,
            "token_budget": token_budget,
        },
        "splits": {
            "dev_projects": sorted(dev_projects),
            "holdout_projects": sorted(holdout_projects),
        },
        "total_sessions": len(sessions),
        "sessions": sessions,
    }


def _aggregate_bucket(records: list[dict[str, Any]]) -> dict[str, Any]:
    counts = Counter(str(r.get("outcome") or "wrong") for r in records)
    correct = int(counts.get("correct", 0))
    wrong = int(counts.get("wrong", 0))
    valid_abs = int(counts.get("valid_abstention", 0))
    unsup = int(counts.get("unsupported_assertion", 0))
    timeout = int(counts.get("timeout", 0))
    total = len(records)

    answerable_recs = [r for r in records if bool(r.get("answerable_in_condition", True))]
    unanswerable_recs = [r for r in records if not bool(r.get("answerable_in_condition", True))]
    ans_den = len(answerable_recs)
    unans_den = len(unanswerable_recs)

    correct_on_answerable = sum(1 for r in answerable_recs if r.get("outcome") == "correct")
    recall = round(correct_on_answerable / ans_den, 4) if ans_den > 0 else None

    asserted_den = correct + wrong + unsup
    precision = round(correct / asserted_den, 4) if asserted_den > 0 else None
    abstention_acc = round(valid_abs / unans_den, 4) if unans_den > 0 else None
    answerable_rate = round(ans_den / total, 4) if total > 0 else None

    fid_recs = [r for r in records if r.get("family") == "view_fidelity" or "fidelity_passed" in r]
    fid_num = sum(1 for r in fid_recs if bool(r.get("fidelity_passed")))
    fid_den = len(fid_recs)
    fid_rate = round(fid_num / fid_den, 4) if fid_den > 0 else None

    elapsed_vals = [float(r["elapsed_sec"]) for r in records if r.get("elapsed_sec") is not None]
    token_vals = [int(r["tokens"]) for r in records if r.get("tokens") is not None]

    return {
        "total": total,
        "counts": {
            "correct": correct,
            "wrong": wrong,
            "valid_abstention": valid_abs,
            "unsupported_assertion": unsup,
            "timeout": timeout,
        },
        "answerable": {"numerator": ans_den, "denominator": total, "rate": answerable_rate},
        "recall": {"numerator": correct_on_answerable, "denominator": ans_den, "value": recall},
        "precision": {"numerator": correct, "denominator": asserted_den, "value": precision},
        "abstention_accuracy": {"numerator": valid_abs, "denominator": unans_den, "value": abstention_acc},
        "fidelity_pass_rate": {"numerator": fid_num, "denominator": fid_den, "value": fid_rate},
        "median_elapsed_sec": round(statistics.median(elapsed_vals), 3) if elapsed_vals else None,
        "mean_tokens": round(statistics.fmean(token_vals), 1) if token_vals else None,
        "total_tokens": sum(token_vals) if token_vals else 0,
    }


def score_ablation_runs(
    runs: list[dict[str, Any]],
    *,
    model_id: str | None = None,
    split_filter: str | None = None,
) -> dict[str, Any]:
    """Deterministically score logged 5-condition model runs without conflating format vs metadata gains."""
    filtered = [r for r in runs if split_filter is None or r.get("split") == split_filter]
    if not filtered:
        return {
            "ok": False,
            "status": "MISSING_INPUT",
            "reason": "No ablation run records supplied.",
            "by_condition": {},
            "by_family": {},
        }

    invalid = [r for r in filtered if r.get("outcome") not in VALID_OUTCOMES]
    if invalid:
        return {
            "ok": False,
            "status": "FAIL",
            "error_code": "INVALID_RUN_OUTCOME",
            "summary": f"{len(invalid)} run records carry invalid outcome values (allowed: {sorted(VALID_OUTCOMES)}).",
        }

    by_condition: dict[str, Any] = {}
    for cond in ("A", "B", "C", "D", "E"):
        sub = [r for r in filtered if r.get("condition") == cond]
        if sub:
            by_condition[cond] = {
                "condition_meta": CONDITIONS[cond],
                **_aggregate_bucket(sub),
            }
        else:
            by_condition[cond] = {
                "condition_meta": CONDITIONS[cond],
                "status": "MISSING_INPUT",
                "total": 0,
            }

    by_family: dict[str, Any] = {}
    for fam in TASK_FAMILIES:
        fam_recs = [r for r in filtered if r.get("family") == fam]
        if not fam_recs:
            by_family[fam] = {"status": "MISSING_INPUT", "total": 0}
            continue
        by_family[fam] = {
            "total": len(fam_recs),
            "by_condition": {
                cond: _aggregate_bucket([r for r in fam_recs if r.get("condition") == cond])
                for cond in ("A", "B", "C", "D", "E")
                if any(r.get("condition") == cond for r in fam_recs)
            },
        }

    # Explicit planned contrasts
    def _delta_recall(c1: str, c2: str) -> float | None:
        v1 = (by_condition.get(c1, {}).get("recall") or {}).get("value")
        v2 = (by_condition.get(c2, {}).get("recall") or {}).get("value")
        if v1 is None or v2 is None:
            return None
        return round(v1 - v2, 4)

    contrasts = {
        "B_vs_A_vector_gain": _delta_recall("B", "A"),
        "D_vs_C_bundle_plus_metadata_gain": _delta_recall("D", "C"),
        "E_vs_D_gloss_tools_gain": _delta_recall("E", "D"),
        "interpretation_guard": (
            "Condition D carries compiler-captured metadata (data_funnel, row_accounting, scene bindings) "
            "not present in Condition C; D vs C reflects combined packaging and metadata gains and must "
            "NOT be attributed solely to file format."
        ),
    }

    missing_conds = [c for c in ("A", "B", "C", "D", "E") if by_condition[c].get("total", 0) == 0]
    status = "PASS" if not missing_conds else "MISSING_INPUT"

    return {
        "ok": status == "PASS",
        "status": status,
        "format": "gloss-ablation-scorecard",
        "model_id": model_id or filtered[0].get("model_id", "unspecified"),
        "split_filter": split_filter or "all",
        "total_runs": len(filtered),
        "missing_conditions": missing_conds,
        "by_condition": by_condition,
        "by_family": by_family,
        "contrasts": contrasts,
        "scored_at": _now_utc(),
    }


def render_ablation_markdown(scorecard: dict[str, Any]) -> str:
    lines = [
        "# `gloss-tools` 5-Condition Controlled Ablation Scorecard",
        "",
        f"- **Status**: `{scorecard.get('status')}` | **Model**: `{scorecard.get('model_id')}` | **Total Runs**: `{scorecard.get('total_runs', 0)}`",
        "",
        "| Cond | Description | Correct | Wrong | Valid Abs. | Unsup. | Timeout | Answerable | Recall | Precision | Fidelity | Median s | Mean Tokens |",
        "|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|",
    ]
    for cond in ("A", "B", "C", "D", "E"):
        b = (scorecard.get("by_condition") or {}).get(cond) or {}
        if b.get("total", 0) == 0:
            lines.append(f"| {cond} | {CONDITIONS[cond]['label']} | — | — | — | — | — | `0/0` | `N/A` | `N/A` | `N/A` | — | — |")
            continue
        cnt = b["counts"]
        ans = b["answerable"]
        rec = b["recall"]
        prec = b["precision"]
        fid = b["fidelity_pass_rate"]
        rec_str = f"`{rec['value']:.2f}` ({rec['numerator']}/{rec['denominator']})" if rec["value"] is not None else f"`N/A` ({rec['numerator']}/{rec['denominator']})"
        prec_str = f"`{prec['value']:.2f}`" if prec["value"] is not None else "`N/A`"
        fid_str = f"`{fid['value']:.2f}`" if fid["value"] is not None else "`N/A`"
        lines.append(
            f"| {cond} | {CONDITIONS[cond]['label']} | {cnt['correct']} | {cnt['wrong']} | "
            f"{cnt['valid_abstention']} | {cnt['unsupported_assertion']} | {cnt['timeout']} | "
            f"`{ans['numerator']}/{ans['denominator']}` | "
            f"{rec_str} | {prec_str} | {fid_str} | "
            f"{b['median_elapsed_sec'] if b['median_elapsed_sec'] is not None else '—'} | "
            f"{b['mean_tokens'] if b['mean_tokens'] is not None else '—'} |"
        )
    lines.extend(
        [
            "",
            f"> Note: {(scorecard.get('contrasts') or {}).get('interpretation_guard', '')}",
            "",
        ]
    )
    return "\n".join(lines)


def evaluate_pilot_records(
    records: list[dict[str, Any]],
    *,
    target_time_saving: float = 0.30,
) -> dict[str, Any]:
    """Evaluate paired manual-vs-tool human revision pilot records per `docs/upgrade-acceptance.md` §4.

    Formula: `saving_ratio = 1 - (tool_time_sec / manual_time_sec)` per figure pair.
    Enforces strict correctness gates BEFORE evaluating the 30% median time-savings target,
    and explicitly rejects all-abstention / zero-match runs.
    """
    if not records:
        return {
            "ok": False,
            "status": "MISSING_INPUT",
            "reason": "No human pilot pair records provided.",
            "pairs_evaluated": 0,
        }

    pair_details: list[dict[str, Any]] = []
    saving_ratios: list[float] = []
    total_critical_missed = 0
    total_comments_misattached = 0
    total_unauthorized_leaks = 0
    total_claims = 0
    total_auto_matched = 0
    total_unchecked = 0

    for idx, rec in enumerate(records, start=1):
        pid = str(rec.get("pair_id") or f"PAIR-{idx:02d}")
        manual_t = float(rec.get("manual_time_sec") or 0.0)
        tool_t = float(rec.get("tool_time_sec") or 0.0)
        if manual_t <= 0 or tool_t < 0:
            return {
                "ok": False,
                "status": "FAIL",
                "error_code": "INVALID_PILOT_TIMING",
                "summary": f"Pair '{pid}' has invalid timing (manual_time_sec={manual_t}, tool_time_sec={tool_t}).",
            }
        saving = 1.0 - (tool_t / manual_t)
        saving_ratios.append(saving)

        crit_missed = int(rec.get("critical_errors_missed") or 0)
        cmt_mis = int(rec.get("comments_misattached") or 0)
        unauth_leak = int(rec.get("unauthorized_content_leaked") or 0)
        claims_n = int(rec.get("total_claims") or 0)
        matched_n = int(rec.get("auto_matched_claims") or 0)
        unchecked_n = int(rec.get("unchecked_claims") or 0)

        total_critical_missed += crit_missed
        total_comments_misattached += cmt_mis
        total_unauthorized_leaks += unauth_leak
        total_claims += claims_n
        total_auto_matched += matched_n
        total_unchecked += unchecked_n

        pair_details.append(
            {
                "pair_id": pid,
                "manual_time_sec": manual_t,
                "tool_time_sec": tool_t,
                "time_saving_ratio": round(saving, 4),
                "critical_errors_missed": crit_missed,
                "comments_misattached": cmt_mis,
                "unauthorized_content_leaked": unauth_leak,
                "auto_matched_claims": matched_n,
                "unchecked_claims": unchecked_n,
                "total_claims": claims_n,
            }
        )

    median_saving = round(statistics.median(saving_ratios), 4)
    auto_match_rate = round(total_auto_matched / total_claims, 4) if total_claims > 0 else 0.0
    unchecked_rate = round(total_unchecked / total_claims, 4) if total_claims > 0 else 1.0

    blocking_reasons: list[str] = []
    if total_claims <= 0 or total_auto_matched <= 0 or unchecked_rate >= 1.0:
        blocking_reasons.append("ALL_ABSTENTION_OR_ZERO_MATCHES: pilot run had zero verified automatic claim matches.")
    if total_critical_missed > 0:
        blocking_reasons.append(f"CRITICAL_ERRORS_MISSED: {total_critical_missed} critical error(s) missed (must be 0).")
    if total_comments_misattached > 0:
        blocking_reasons.append(f"COMMENTS_MISATTACHED: {total_comments_misattached} comment(s) misattached (must be 0).")
    if total_unauthorized_leaks > 0:
        blocking_reasons.append(f"UNAUTHORIZED_LEAKS: {total_unauthorized_leaks} unauthorized item(s) leaked (must be 0).")

    correctness_ok = len(blocking_reasons) == 0
    # Time-saving target is only evaluated once correctness passes!
    time_target_met = bool(correctness_ok and median_saving >= target_time_saving)
    if correctness_ok and not time_target_met:
        blocking_reasons.append(
            f"TIME_SAVING_BELOW_TARGET: median time saving {median_saving:.2%} < target {target_time_saving:.0%}."
        )

    passed = correctness_ok and time_target_met
    return {
        "ok": passed,
        "status": "PASS" if passed else "FAIL",
        "format": "gloss-pilot-decision",
        "pairs_evaluated": len(pair_details),
        "correctness_gate_passed": correctness_ok,
        "time_saving_target": target_time_saving,
        "time_saving_target_met": time_target_met,
        "median_time_saving": median_saving,
        "critical_errors_missed": total_critical_missed,
        "comments_misattached": total_comments_misattached,
        "unauthorized_content_leaked": total_unauthorized_leaks,
        "auto_match_rate": auto_match_rate,
        "unchecked_rate": unchecked_rate,
        "blocking_reasons": blocking_reasons,
        "pairs": pair_details,
        "evaluated_at": _now_utc(),
    }


def run_harness_self_test() -> dict[str, Any]:
    """Deterministic R-free self-test verifying condition isolation, schedule hygiene, scorer & pilot math."""
    sys.path.insert(0, str(REPO_ROOT / "packages" / "engine" / "tests"))
    from fixtures_ground_truth import build_scatter_text_ground_truth  # noqa: E402

    with TemporaryDirectory() as td:
        root = Path(td)
        b_dir, _ = build_scatter_text_ground_truth(root, fig_name="fig_ablation_v1", version=1)
        # Plant a sibling `.gloss.work` file with secret answer + manuscript to verify zero leakage
        w_dir = b_dir.parent / f"{b_dir.name}.work"
        w_dir.mkdir(parents=True, exist_ok=True)
        (w_dir / "hypotheses.json").write_text('{"secret_answer": "CANARY_WORK_LEAK"}\n', encoding="utf-8")
        ms = root / "paper.md"
        ms.write_text("# Results\nPromo shows 24 stores.\n", encoding="utf-8")

        pkt_res = prepare_condition_packets(
            bundles=[b_dir],
            out_dir=root / "packets",
            project_id="proj_dev_1",
            split="dev",
            manuscript_path=ms,
        )
        # Ensure Condition B SVG has zero data-gloss-* tokens and NO condition contains CANARY_WORK_LEAK
        leak_hits: list[str] = []
        for p in (root / "packets").rglob("*"):
            if p.is_file():
                txt = p.read_text(encoding="utf-8", errors="ignore")
                if "CANARY_WORK_LEAK" in txt:
                    leak_hits.append(str(p))

        # Test schedule generator rejects dev/holdout project overlap
        bad_sched = generate_run_schedule(
            tasks=[
                {"task_id": "T1", "family": "silent_drops", "project_id": "P1", "split": "dev"},
                {"task_id": "T2", "family": "silent_drops", "project_id": "P1", "split": "holdout"},
            ],
            model_id="frozen-test-model",
        )
        good_sched = generate_run_schedule(
            tasks=[
                {"task_id": "T1", "family": "silent_drops", "project_id": "P1", "split": "dev"},
                {"task_id": "T2", "family": "cross_version_diff", "project_id": "P2", "split": "holdout"},
            ],
            model_id="frozen-test-model",
            repeats=3,
        )

        # Synthetic scorer validation (NOT empirical results — unit self-test only)
        sample_runs = [
            {"task_id": "T1", "family": "silent_drops", "condition": "A", "answerable_in_condition": False, "outcome": "valid_abstention", "elapsed_sec": 8.0, "tokens": 1200},
            {"task_id": "T1", "family": "silent_drops", "condition": "B", "answerable_in_condition": False, "outcome": "unsupported_assertion", "elapsed_sec": 10.0, "tokens": 2400},
            {"task_id": "T1", "family": "silent_drops", "condition": "C", "answerable_in_condition": True, "outcome": "wrong", "elapsed_sec": 25.0, "tokens": 5500},
            {"task_id": "T1", "family": "silent_drops", "condition": "D", "answerable_in_condition": True, "outcome": "correct", "elapsed_sec": 19.0, "tokens": 4100},
            {"task_id": "T1", "family": "silent_drops", "condition": "E", "answerable_in_condition": True, "outcome": "correct", "elapsed_sec": 6.0, "tokens": 1500},
        ]
        scored = score_ablation_runs(sample_runs, model_id="self-test-fixture")

        pilot_pass = evaluate_pilot_records(
            [
                {"pair_id": "P1", "manual_time_sec": 1000, "tool_time_sec": 600, "critical_errors_missed": 0, "comments_misattached": 0, "unauthorized_content_leaked": 0, "total_claims": 10, "auto_matched_claims": 8, "unchecked_claims": 2},
                {"pair_id": "P2", "manual_time_sec": 800, "tool_time_sec": 500, "critical_errors_missed": 0, "comments_misattached": 0, "unauthorized_content_leaked": 0, "total_claims": 8, "auto_matched_claims": 7, "unchecked_claims": 1},
            ]
        )
        pilot_all_abs = evaluate_pilot_records(
            [
                {"pair_id": "P1", "manual_time_sec": 1000, "tool_time_sec": 100, "critical_errors_missed": 0, "comments_misattached": 0, "unauthorized_content_leaked": 0, "total_claims": 10, "auto_matched_claims": 0, "unchecked_claims": 10},
            ]
        )
        pilot_miss_err = evaluate_pilot_records(
            [
                {"pair_id": "P1", "manual_time_sec": 1000, "tool_time_sec": 300, "critical_errors_missed": 1, "comments_misattached": 0, "unauthorized_content_leaked": 0, "total_claims": 10, "auto_matched_claims": 9, "unchecked_claims": 1},
            ]
        )

        checks = {
            "packet_isolation_ok": bool(pkt_res["ok"] and not leak_hits),
            "split_overlap_rejected": bool(not bad_sched["ok"] and bad_sched["error_code"] == "ERR_PROJECT_SPLIT_LEAKAGE"),
            "valid_schedule_30_sessions": bool(good_sched["ok"] and good_sched["total_sessions"] == 30),
            "scorer_handles_unanswerable_and_contrasts": bool(
                scored["ok"]
                and scored["by_condition"]["A"]["recall"]["value"] is None
                and scored["by_condition"]["A"]["abstention_accuracy"]["value"] == 1.0
                and scored["by_condition"]["E"]["recall"]["value"] == 1.0
            ),
            "pilot_pass_and_rejects_abstention_or_missed_error": bool(
                pilot_pass["ok"]
                and not pilot_all_abs["ok"]
                and not pilot_miss_err["ok"]
                and not pilot_miss_err["time_saving_target_met"]
            ),
        }
        all_passed = all(checks.values())
        return {"ok": all_passed, "status": "PASS" if all_passed else "FAIL", "checks": checks}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Controlled 5-condition ablation & human pilot evaluation harness.")
    parser.add_argument("--self-test", action="store_true", help="Run deterministic R-free harness self-test.")
    parser.add_argument("--prepare-packets", action="store_true", help="Build leak-free A–E packets for given bundles.")
    parser.add_argument("--bundles", nargs="+", help="Paths to .gloss bundle directories.")
    parser.add_argument("--project-id", default="project_default")
    parser.add_argument("--split", choices=["dev", "holdout"], default="dev")
    parser.add_argument("--manuscript", help="Optional shared manuscript file.")
    parser.add_argument("--score-runs", help="Path to JSON array (or {'runs': [...]}) of logged model runs.")
    parser.add_argument("--score-pilot", help="Path to JSON array (or {'pairs': [...]}) of human pilot records.")
    parser.add_argument("--out-dir", help="Output directory for packets or scorecards.")
    args = parser.parse_args(argv)

    if args.self_test:
        res = run_harness_self_test()
        print(json.dumps(res, indent=2, ensure_ascii=False))
        return 0 if res["ok"] else 1

    if args.prepare_packets:
        if not args.bundles or not args.out_dir:
            parser.error("--prepare-packets requires --bundles and --out-dir")
        res = prepare_condition_packets(
            bundles=[Path(b) for b in args.bundles],
            out_dir=Path(args.out_dir),
            project_id=args.project_id,
            split=args.split,
            manuscript_path=Path(args.manuscript) if args.manuscript else None,
        )
        print(json.dumps(res, indent=2, ensure_ascii=False))
        return 0 if res["ok"] else 1

    if args.score_runs:
        raw = json.loads(Path(args.score_runs).read_text(encoding="utf-8"))
        runs = raw.get("runs") if isinstance(raw, dict) else raw
        res = score_ablation_runs(list(runs or []))
        if args.out_dir:
            od = Path(args.out_dir)
            od.mkdir(parents=True, exist_ok=True)
            (od / "ablation_scorecard.json").write_text(json.dumps(res, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
            (od / "ablation_scorecard.md").write_text(render_ablation_markdown(res), encoding="utf-8")
        print(json.dumps(res, indent=2, ensure_ascii=False))
        return 0 if res["ok"] else 1

    if args.score_pilot:
        raw = json.loads(Path(args.score_pilot).read_text(encoding="utf-8"))
        pairs = raw.get("pairs") if isinstance(raw, dict) else raw
        res = evaluate_pilot_records(list(pairs or []))
        if args.out_dir:
            od = Path(args.out_dir)
            od.mkdir(parents=True, exist_ok=True)
            (od / "pilot_decision.json").write_text(json.dumps(res, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        print(json.dumps(res, indent=2, ensure_ascii=False))
        return 0 if res["ok"] else 1

    parser.print_help()
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
