"""Multi-Level Scientific Semantic Graph Engine (`.gloss-project.json` v2.0 + Disposable SQLite WAL Cache).

Builds a deterministic, zero-LLM, four-layer attributed directed graph over a research project's
immutable `.gloss/` crystals and `.gloss.work/` epistemic sidecars:
  - L0 (Lazy): VisualMark / DropGhost bindings inside each `.gloss` crystal
  - L1 (Intra-Figure): Variables, hierarchical dendrogram clades (`ir.trees`), explicit network
    topology (`cnetplot` / `ggtree`), compound set membership (`geneID` / `core_enrichment`),
    and intra-table correlations / robust MAD outliers
  - L2 (Inter-Figure): Canonicalized entity super-nodes, anti-collapse weighted figure-to-figure
    semantic links (`derived_from`, `expands_to`, `shares_domain`), cross-figure variable alignment
    (Spearman rho), and cross-figure sign-flip contradiction radar (`contradicts_sign`)
  - L3 (Epistemic): Provenance-tagged evidence, dual-hash substantive staleness ledger for
    hypotheses (`anchor_hash` + `substantive_sig`), and human decisions

Every edge carries an explicit epistemic basis: `compiled` | `normalized` | `computed` | `declared`.
"""

from __future__ import annotations

from collections import defaultdict, deque
from datetime import datetime, timezone
import hashlib
import json
import math
from pathlib import Path
import re
import sqlite3
import statistics
from typing import Any

from .bundle import (
    LEGACY_MEMBER_SEPARATOR,
    MICRO_CARDINALITY_THRESHOLD,
    MICRO_ENTITY_ROLES,
    GlossBundle,
    load_bundle,
    parse_float,
)
from .references import check_feature, check_scope, record_ref, workspace_capture
from .workspace import read_workspace

GRAPH_SCHEMA_VERSION = "2.0.0"

BOILERPLATE_TOKENS = {
    "control",
    "ctrl",
    "wt",
    "wildtype",
    "mock",
    "vehicle",
    "veh",
    "other",
    "others",
    "none",
    "na",
    "nan",
    "null",
    "true",
    "false",
    "yes",
    "no",
    "baseline",
    "all",
    "total",
    "unknown",
    "unassigned",
    "background",
    "default",
    "intercept",
}

BOILERPLATE_RE = re.compile(
    r"^(?:(?:cluster|group|batch|set|cat|category|type|panel|level|class|grp|c|g)[\s_\-]?\d+|\d{1,2})$",
    re.IGNORECASE,
)

IGNORED_ENTITY_COLS = {
    ".ggtangle_id",
    "_row_id",
    "_raw_row_id",
    "panel",
    "group",
    "_group_key",
    "x",
    "y",
    "xend",
    "yend",
    "x2",
    "y2",
    "xintercept",
    "yintercept",
}

QUANT_NUMBER_RE = re.compile(r"[+-]?(?:\d+\.\d+|\d+)(?:[eE][+-]?\d+)?%?")
SUFFIX_COUNT_RE = re.compile(r"(?:\s*\n\s*|\s+)\(\s*(?:n\s*=\s*)?\d+\s*\)\s*$", re.IGNORECASE)
CJK_RUN_RE = re.compile(r"[\u4e00-\u9fff]+")
ASCII_TOKEN_RE = re.compile(r"[A-Za-z0-9]+(?:[:._\-/][A-Za-z0-9]+)*")


def _now_utc() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _sha256_short(text: str, length: int = 12) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()[:length]


def normalize_entity_token(raw: Any) -> str:
    """Strip plotting decorations (e.g. `CRISPR_KD_MAP2K1\\n(35)`, `response=Responder`) while preserving scientific IDs."""
    if raw is None:
        return ""
    s = str(raw).replace("\r\n", "\n").strip()
    if not s or s.upper() in ("NA", "NAN", "NULL", "NONE"):
        return ""
    s = SUFFIX_COUNT_RE.sub("", s)
    s = re.sub(r"\s*\n\s*", " ", s)
    s = re.sub(r"\s{2,}", " ", s).strip()
    # Strip single-variable survival/model strata prefixes such as `response=Responder` -> `Responder`
    m_eq = re.match(r"^[A-Za-z][A-Za-z0-9_.]*=([^=,]+)$", s)
    if m_eq:
        s = m_eq.group(1).strip()
    return s


def canonicalize_role(role: str | None, col_name: str | None = None) -> str:
    """Map heterogeneous per-figure role labels onto unified cross-figure semantic role domains."""
    r = (role or "").strip().lower()
    c = (col_name or "").strip().lower()
    if r in ("go_term", "go_id", "pathway", "term", "ontology") or c in ("description", "pathway", "go_term", "go_id", "term"):
        return "pathway"
    if r in ("gene", "gene_symbol", "feature", "hub_node", "protein", "metabolite", "row_label") or c in (
        "gene",
        "genes",
        "geneid",
        "gene_id",
        "symbol",
        "gene_symbol",
        "row_label",
        "feature",
        "features",
        "features.plot",
        "metric_name",
    ):
        return "feature"
    if r in ("treatment", "sample", "perturbation", "condition", "drug", "cluster", "col_label") or c in (
        "cluster",
        "perturbation",
        "treatment",
        "sample",
        "col_label",
        "drug",
    ):
        return "condition"
    if r in ("subject", "patient", "store") or c in ("store_id", "patient_id", "subject_id", "cell_id"):
        return "subject"
    if r in ("group", "program", "module", "entity_key", "primary_key"):
        return "group"
    return "entity"


def entity_role_weight(canonical_role: str) -> float:
    return {
        "feature": 1.0,
        "pathway": 1.0,
        "subject": 1.0,
        "condition": 0.9,
        "group": 0.45,
        "entity": 0.6,
    }.get(canonical_role, 0.6)


def boilerplate_penalty(canonical_id: str) -> float:
    """Penalize generic experimental/boilerplate tokens (`Control`, `WT`, `Cluster_1`) to prevent graph collapse."""
    s = canonical_id.strip().lower()
    if not s:
        return 0.0
    if s in BOILERPLATE_TOKENS or BOILERPLATE_RE.match(s):
        return 0.12
    return 1.0


def canonical_entity_node_id(canonical_role: str, canonical_id: str) -> str:
    return f"ent:{canonical_role}:{canonical_id}"


def compute_claim_dual_hash(
    figure_id: str,
    hypothesis_id: str,
    statement: str,
    bound_capture_ids: list[str],
    check_metrics: list[Any] | None = None,
) -> dict[str, str]:
    """Dual-hash substantive ledger (Rho v2.0 §4.2.2): separates stable identity from quantitative substance.

    - `anchor_hash`: stable across prose typo/punctuation edits and row reordering.
    - `substantive_sig`: hashes extracted quantitative values + sorted bound `capture_id` digests.
      Polishing wording without updating numbers or re-verifying against a new crystal leaves
      `substantive_sig` unchanged, preventing Silent False-Fresh staleness washout.
    """
    stem = re.sub(r"[^a-zA-Z0-9\u4e00-\u9fff]+", "", f"{figure_id}:{hypothesis_id}").lower()
    anchor_hash = _sha256_short(stem or f"{figure_id}:{statement[:40]}", 12)

    nums = QUANT_NUMBER_RE.findall(statement or "")
    for m in check_metrics or []:
        if isinstance(m, (int, float)) and math.isfinite(m):
            nums.append(f"{float(m):.6g}")
        elif isinstance(m, str):
            nums.extend(QUANT_NUMBER_RE.findall(m))
    norm_caps = sorted({str(c).strip() for c in bound_capture_ids if str(c).strip()})
    sig_payload = json.dumps({"nums": sorted(nums), "captures": norm_caps}, sort_keys=True)
    substantive_sig = hashlib.sha256(sig_payload.encode("utf-8")).hexdigest()[:16]
    return {"anchor_hash": anchor_hash, "substantive_sig": substantive_sig}


def _average_ranks(values: list[float]) -> list[float]:
    n = len(values)
    indexed = sorted(enumerate(values), key=lambda x: x[1])
    ranks = [0.0] * n
    i = 0
    while i < n:
        j = i
        while j + 1 < n and indexed[j + 1][1] == indexed[i][1]:
            j += 1
        avg_r = (i + j) / 2.0 + 1.0
        for k in range(i, j + 1):
            ranks[indexed[k][0]] = avg_r
        i = j + 1
    return ranks


def spearman_rho(xs: list[float], ys: list[float]) -> float | None:
    """Exact tie-adjusted Spearman rank correlation in pure Python."""
    n = len(xs)
    if n < 5 or n != len(ys):
        return None
    rx = _average_ranks(xs)
    ry = _average_ranks(ys)
    mx = sum(rx) / n
    my = sum(ry) / n
    num = sum((a - mx) * (b - my) for a, b in zip(rx, ry))
    dx = math.sqrt(sum((a - mx) ** 2 for a in rx))
    dy = math.sqrt(sum((b - my) ** 2 for b in ry))
    if dx < 1e-12 or dy < 1e-12:
        return None
    return max(-1.0, min(1.0, num / (dx * dy)))


def tokenize_bilingual(text: str) -> list[str]:
    """Bilingual CJK (1-gram + 2-gram) + ASCII/gene/camelCase/snake_case tokenizer (avoids FTS5 CJK pitfalls)."""
    if not text:
        return []
    tokens: list[str] = []
    for run in CJK_RUN_RE.findall(text):
        n = len(run)
        for i in range(n):
            tokens.append(run[i])
            if i + 1 < n:
                tokens.append(run[i : i + 2])
    for tok in ASCII_TOKEN_RE.findall(text):
        tl = tok.lower()
        tokens.append(tl)
        # Split snake_case / hyphen / dot / colon / slash
        parts = re.split(r"[:._\-/]+", tok)
        if len(parts) > 1:
            for p in parts:
                if p:
                    tokens.append(p.lower())
        # Split camelCase sub-parts
        cam = re.findall(r"[A-Z]?[a-z]+|[A-Z]+(?=[A-Z][a-z]|\d|\b)|\d+", tok)
        if len(cam) > 1:
            for cp in cam:
                if len(cp) >= 2:
                    tokens.append(cp.lower())
    return tokens


def _discover_bundle_paths(project_dir: Path) -> list[Path]:
    found: list[Path] = []
    seen_stems: set[Path] = set()
    for p in sorted(project_dir.rglob("*.gloss")):
        if ".gloss-cache" in p.parts:
            continue
        if p.is_dir() and (p / "asset-map.json").is_file():
            found.append(p)
            seen_stems.add(p.resolve())
    for p in sorted(project_dir.rglob("*.gloss.zip")):
        if ".gloss-cache" in p.parts:
            continue
        if p.is_file():
            stem = p.parent / (p.name[: -len(".zip")])
            if stem.resolve() not in seen_stems:
                found.append(p)
    return found


def _compute_project_fingerprint(project_dir: Path, bpaths: list[Path]) -> str:
    """Fast deterministic fingerprint over crystal manifests & `.gloss.work/*.json` mtimes."""
    parts: list[str] = [GRAPH_SCHEMA_VERSION, "scoped-ledgers-v3"]
    for bp in bpaths:
        rel = bp.relative_to(project_dir).as_posix()
        st = bp.stat()
        am_p = bp / "asset-map.json"
        am_mt = am_p.stat().st_mtime_ns if am_p.is_file() else st.st_mtime_ns
        wdir = bp.parent / f"{bp.name}.work"
        w_parts: list[str] = []
        if wdir.is_dir():
            for jf in sorted(wdir.glob("*.json")):
                try:
                    jst = jf.stat()
                    w_parts.append(f"{jf.name}:{jst.st_mtime_ns}:{jst.st_size}")
                except OSError:
                    pass
        parts.append(f"{rel}|{am_mt}|{'/'.join(w_parts)}")
    return hashlib.sha256("\n".join(parts).encode("utf-8")).hexdigest()


def _infer_chart_kind(am: dict[str, Any]) -> str:
    engine = str((am.get("page") or {}).get("engine") or "ggplot").lower()
    if engine == "heatmap":
        return "heatmap"
    if engine == "patchwork":
        return "patchwork"
    if engine == "base":
        return "base"
    ir = am.get("ir") or {}
    layers = ir.get("layers") or []
    geoms = " ".join(str(l.get("geom") or "") for l in layers).lower()
    raw_aes = json.dumps([l.get("aes") or {} for l in layers]).lower()
    if "ggtangle" in json.dumps(am.get("entities") or []).lower() or "newgeomsegment" in geoms:
        return "cnetplot"
    if "ggtree" in geoms or ('"parent"' in raw_aes and '"node"' in raw_aes):
        return "tree"
    if "generatio" in raw_aes or "p.adjust" in raw_aes:
        return "dotplot"
    if "geompoint" in geoms:
        return "scatter"
    return engine


def _classify_narrative_stage(chart_kind: str, fig_id: str) -> int:
    """Topological narrative tier for publication plate ordering (overview -> enrichment -> network -> heatmap)."""
    low = fig_id.lower()
    if "v2" in low or "verify" in low:
        return 5
    order = {
        "tree": 1,
        "scatter": 1,
        "base": 1,
        "dotplot": 2,
        "cnetplot": 3,
        "heatmap": 4,
        "patchwork": 4,
    }
    return order.get(chart_kind, 2)


def _extract_numeric_series_for_bundle(
    b: GlossBundle,
    fig_id: str,
    entity_bindings_by_table: dict[str, list[tuple[str, str, str]]],
) -> tuple[list[dict[str, Any]], dict[str, dict[str, Any]]]:
    """Extract numeric Variable nodes and entity-indexed 1D/2D series for intra- and cross-figure alignment.

    Returns `(variable_nodes, var_series_by_id)`.
    """
    am = b.asset_map
    ir = am.get("ir") or {}
    layers = ir.get("layers") or []
    scales = ir.get("scales") or []

    scale_labels: dict[str, str] = {}
    scale_types: dict[str, str] = {}
    for sc in scales:
        aes = str(sc.get("aesthetic") or "").lower()
        if aes:
            if sc.get("name"):
                scale_labels[aes] = str(sc["name"])
            if sc.get("scale_type"):
                scale_types[aes] = str(sc["scale_type"])

    var_nodes: list[dict[str, Any]] = []
    var_series: dict[str, dict[str, Any]] = {}
    seen_vars: set[str] = set()

    # 1. Heatmap matrix series (2D feature x condition + 1D row mean + 1D per-condition slices)
    for lyr in layers:
        geom = str(lyr.get("geom") or "")
        tid = str(lyr.get("raw_table") or "")
        if not tid:
            continue
        if geom == "HeatmapBody" or tid.startswith("matrix_"):
            loaded = b.load_table(tid)
            if not loaded:
                continue
            cols, rows = loaded
            val_cols = [c for c in cols if c not in ("_row_id", "row_label")]
            if not val_cols:
                continue
            mat_name = str((lyr.get("aes") or {}).get("fill") or tid.replace("matrix_", ""))
            vid = f"var:{fig_id}:{tid}:{mat_name}"
            if vid in seen_vars:
                continue
            seen_vars.add(vid)

            vals_2d: dict[tuple[str, str], float] = {}
            vals_1d_row: dict[str, float] = {}
            all_nums: list[float] = []
            for r in rows:
                rl = normalize_entity_token(r.get("row_label"))
                if not rl:
                    continue
                row_nums: list[float] = []
                for c in val_cols:
                    cl = normalize_entity_token(c)
                    fv = parse_float(r.get(c))
                    if fv is not None:
                        vals_2d[(rl, cl)] = fv
                        row_nums.append(fv)
                        all_nums.append(fv)
                if row_nums:
                    # Use max-abs value per gene across perturbations so sparse perturbation matrices keep true signal
                    peak = max(row_nums, key=lambda x: abs(x))
                    vals_1d_row[rl] = peak

            if len(all_nums) >= 4:
                med = statistics.median(all_nums)
                mad = statistics.median([abs(x - med) for x in all_nums])
                var_nodes.append(
                    {
                        "id": vid,
                        "kind": "variable",
                        "figure_id": fig_id,
                        "table_id": tid,
                        "column": mat_name,
                        "label": scale_labels.get("fill") or mat_name,
                        "aesthetic": "fill",
                        "scale_type": "continuous",
                        "n_valid": len(all_nums),
                        "min": round(min(all_nums), 5),
                        "median": round(med, 5),
                        "max": round(max(all_nums), 5),
                        "mad": round(mad, 5),
                        "is_zero_centered": min(all_nums) < 0 < max(all_nums),
                        "outliers": [],
                    }
                )
                var_series[vid] = {
                    "figure_id": fig_id,
                    "var_id": vid,
                    "column": mat_name,
                    "label": scale_labels.get("fill") or mat_name,
                    "key_role_1d": "feature",
                    "key_roles_2d": ("feature", "condition"),
                    "series_1d": vals_1d_row,
                    "series_2d": vals_2d,
                    "is_zero_centered": min(all_nums) < 0 < max(all_nums),
                }
            continue

    # Deduplicate tidy table variables per `(figure_id, column)` preferring primary `raw` table / largest `n_valid`
    best_by_col: dict[str, tuple[int, int, dict[str, Any], dict[str, Any]]] = {}
    for lyr in layers:
        geom = str(lyr.get("geom") or "")
        tid = str(lyr.get("raw_table") or "")
        if not tid or geom == "HeatmapBody" or tid.startswith("matrix_"):
            continue
        aes = lyr.get("aes") or {}
        if not aes:
            continue
        loaded = b.load_table(tid)
        if not loaded:
            continue
        cols, rows = loaded
        col_set = set(cols)
        bindings = entity_bindings_by_table.get(tid) or []
        primary_col: str | None = None
        primary_role: str | None = None
        cond_col: str | None = None
        for bcol, _, crole in bindings:
            if bcol not in col_set or bcol.lower() in IGNORED_ENTITY_COLS:
                continue
            if crole in ("feature", "subject", "pathway") and primary_col is None:
                primary_col, primary_role = bcol, crole
            elif crole == "condition" and cond_col is None:
                cond_col = bcol
        if primary_col is None:
            for bcol, _, crole in bindings:
                if bcol in col_set and bcol.lower() not in IGNORED_ENTITY_COLS:
                    primary_col, primary_role = bcol, crole
                    break

        for aes_k, raw_expr in aes.items():
            aes_kl = str(aes_k).lower()
            if aes_kl not in ("x", "y", "fill", "colour", "color", "size"):
                continue
            cname = str(raw_expr or "").strip()
            if cname not in col_set or cname.lower() in IGNORED_ENTITY_COLS:
                continue

            num_pairs: list[tuple[str | None, str | None, float]] = []
            for r in rows:
                fv = parse_float(r.get(cname))
                if fv is None:
                    continue
                e1 = normalize_entity_token(r.get(primary_col)) if primary_col else None
                e2 = normalize_entity_token(r.get(cond_col)) if cond_col else None
                num_pairs.append((e1 or None, e2 or None, fv))

            if len(num_pairs) < 5:
                continue
            prio = 2 if tid == "raw" else (1 if tid.endswith("_raw") else 0)
            prev = best_by_col.get(cname)
            if prev is not None and (prev[0], prev[1]) >= (prio, len(num_pairs)):
                continue

            vid = f"var:{fig_id}:{tid}:{cname}"
            all_nums = [x[2] for x in num_pairs]
            med = statistics.median(all_nums)
            mad = statistics.median([abs(x - med) for x in all_nums])
            denom = 1.4826 * mad if mad > 1e-9 else (statistics.pstdev(all_nums) if len(all_nums) > 1 else 1.0)
            denom = denom if denom > 1e-9 else 1.0

            s1d_buckets: dict[str, list[float]] = defaultdict(list)
            s2d: dict[tuple[str, str], float] = {}
            outlier_hits: list[tuple[float, str, float]] = []
            for e1, e2, fv in num_pairs:
                if e1:
                    s1d_buckets[e1].append(fv)
                    z = (fv - med) / denom
                    if abs(z) >= 3.2:
                        outlier_hits.append((abs(z), e1, fv))
                if e1 and e2:
                    s2d[(e1, e2)] = fv

            outlier_hits.sort(reverse=True)
            seen_out: set[str] = set()
            outliers: list[dict[str, Any]] = []
            for az, ent_tok, fv in outlier_hits:
                if ent_tok in seen_out:
                    continue
                seen_out.add(ent_tok)
                outliers.append({"entity": ent_tok, "value": round(fv, 5), "mad_z": round(az, 2)})
                if len(outliers) >= 8:
                    break

            s1d = {k: (max(vs, key=lambda x: abs(x)) if min(all_nums) < 0 < max(all_nums) else sum(vs) / len(vs)) for k, vs in s1d_buckets.items()}
            vnode = {
                "id": vid,
                "kind": "variable",
                "figure_id": fig_id,
                "table_id": tid,
                "column": cname,
                "label": scale_labels.get(aes_kl) or cname,
                "aesthetic": aes_kl,
                "scale_type": scale_types.get(aes_kl) or "continuous",
                "n_valid": len(all_nums),
                "min": round(min(all_nums), 5),
                "median": round(med, 5),
                "max": round(max(all_nums), 5),
                "mad": round(mad, 5),
                "is_zero_centered": min(all_nums) < 0 < max(all_nums),
                "outliers": outliers,
            }
            vser = {
                "figure_id": fig_id,
                "var_id": vid,
                "column": cname,
                "label": scale_labels.get(aes_kl) or cname,
                "key_role_1d": primary_role,
                "key_roles_2d": (primary_role, "condition") if (primary_role and cond_col) else None,
                "series_1d": s1d,
                "series_2d": s2d,
                "is_zero_centered": min(all_nums) < 0 < max(all_nums),
            }
            best_by_col[cname] = (prio, len(num_pairs), vnode, vser)

    for _, _, vnode, vser in best_by_col.values():
        if vnode["id"] not in seen_vars:
            seen_vars.add(vnode["id"])
            var_nodes.append(vnode)
            var_series[vnode["id"]] = vser

    return var_nodes, var_series


def _detect_sign_flips(
    pairs: list[tuple[str, float, float]],
) -> list[dict[str, Any]]:
    """Find robust opposite-sign entities across two zero-centered variables."""
    if len(pairs) < 4:
        return []
    abs_a = sorted(abs(p[1]) for p in pairs if abs(p[1]) > 1e-9)
    abs_b = sorted(abs(p[2]) for p in pairs if abs(p[2]) > 1e-9)
    if not abs_a or not abs_b:
        return []
    tau_a = max(0.025, 0.45 * statistics.median(abs_a))
    tau_b = max(0.025, 0.45 * statistics.median(abs_b))
    flips: list[dict[str, Any]] = []
    for key_lbl, va, vb in pairs:
        if va * vb < 0 and abs(va) >= tau_a and abs(vb) >= tau_b:
            mag = min(abs(va) / tau_a, abs(vb) / tau_b)
            flips.append(
                {
                    "entity_key": key_lbl,
                    "value_a": round(va, 5),
                    "value_b": round(vb, 5),
                    "severity": round(mag, 2),
                }
            )
    flips.sort(key=lambda x: x["severity"], reverse=True)
    return flips[:12]


def _extract_intra_figure_structures(
    b: GlossBundle,
    fig_id: str,
    nodes: dict[str, dict[str, Any]],
    edges: list[dict[str, Any]],
    entity_registry: dict[str, dict[str, Any]],
) -> None:
    """Phase B: Extract L1 dendrogram clades (`ir.trees`), explicit network edges (`cnetplot`), and `ggtree` clades."""
    am = b.asset_map
    ir = am.get("ir") or {}

    def _ensure_entity(role: str, raw_tok: str) -> str | None:
        tok = normalize_entity_token(raw_tok)
        if not tok:
            return None
        eid = canonical_entity_node_id(role, tok)
        if eid not in entity_registry:
            entity_registry[eid] = {
                "id": eid,
                "kind": "entity",
                "canonical_role": role,
                "canonical_id": tok,
                "aliases": set(),
                "figures_direct": set(),
                "figures_embedded": set(),
                "figures_dropped": set(),
                "gamma": boilerplate_penalty(tok),
                "role_weight": entity_role_weight(role),
            }
        if str(raw_tok).strip() and str(raw_tok).strip() != tok:
            entity_registry[eid]["aliases"].add(str(raw_tok).strip())
        return eid

    # Build quick canonical-token -> existing entity_id map so tree clades link to already-registered taxon nodes
    existing_by_tok: dict[str, str] = {}
    for eid_k, einfo in entity_registry.items():
        cid_tok = str(einfo.get("canonical_id") or "")
        if cid_tok and cid_tok not in existing_by_tok:
            existing_by_tok[cid_tok] = eid_k

    # 1. Hierarchical & phylogenetic trees (`ir.trees`) -> compiled clades + co_clustered_with
    has_ir_phylo = False
    for tree in ir.get("trees") or []:
        tree_id = str(tree.get("tree_id") or "tree")
        tree_kind = str(tree.get("kind") or "dendrogram")
        if tree_kind == "phylogeny":
            has_ir_phylo = True
        axis = str(tree.get("axis") or ("tip" if tree_kind == "phylogeny" else "row"))
        default_role = "feature" if axis == "row" else ("sample" if tree_kind == "phylogeny" else "condition")
        t_nodes = tree.get("nodes") or []
        n_leaves = int(tree.get("n_leaves") or 0)
        if not t_nodes or n_leaves < 3:
            continue
        heights = [float(n.get("height") or 0.0) for n in t_nodes]
        h_max = max(heights) if heights else 1.0
        if h_max <= 1e-9:
            h_max = 1.0

        # Track tightest clade per leaf entity
        best_clade_for_leaf: dict[str, dict[str, Any]] = {}
        max_clade_size = min(10, max(3, n_leaves // 2))

        for tn in t_nodes:
            nid = str(tn.get("node_id") or "")
            h = float(tn.get("height") or 0.0)
            h_ratio = h / h_max
            mems_raw = [normalize_entity_token(m) for m in (tn.get("member_labels") or [])]
            mems = [m for m in mems_raw if m]
            if len(mems) < 2 or len(mems) > max_clade_size:
                continue
            if tree_kind != "phylogeny" and h_ratio > 0.62 and len(mems) > 4:
                continue

            cid = f"clade:{fig_id}:{tree_id}:{nid}"
            mem_eids: list[str] = []
            for m in mems:
                eid = existing_by_tok.get(m) or _ensure_entity(default_role, m)
                if eid:
                    mem_eids.append(eid)
            if len(mem_eids) < 2:
                continue
            nodes[cid] = {
                "id": cid,
                "kind": "clade",
                "figure_id": fig_id,
                "tree_id": tree_id,
                "tree_kind": tree_kind,
                "axis": axis,
                "height": round(h, 5),
                "height_ratio": round(h_ratio, 3),
                "clade_sha256": tn.get("clade_sha256"),
                "n_members": len(mem_eids),
                "members": mems,
            }
            edges.append(
                {
                    "source": f"fig:{fig_id}",
                    "target": cid,
                    "rel": "has_clade",
                    "basis": "compiled",
                    "weight": round(1.0 - min(0.9, h_ratio), 3),
                    "meta": {"axis": axis, "tree_kind": tree_kind, "n_members": len(mem_eids)},
                }
            )
            for meid in mem_eids:
                prev = best_clade_for_leaf.get(meid)
                # Prefer tightest meaningful clade (size 3..6 with low height_ratio, or smallest >=2)
                score = (abs(len(mem_eids) - 4) * 0.15) + h_ratio
                if prev is None or score < prev["score"]:
                    best_clade_for_leaf[meid] = {
                        "clade_id": cid,
                        "members": mem_eids,
                        "h_ratio": h_ratio,
                        "score": score,
                    }

        seen_pairs: set[tuple[str, str]] = set()
        for meid, cinfo in best_clade_for_leaf.items():
            edges.append(
                {
                    "source": meid,
                    "target": cinfo["clade_id"],
                    "rel": "in_clade",
                    "basis": "compiled",
                    "weight": round(1.0 - min(0.95, cinfo["h_ratio"]), 3),
                    "meta": {"figure_id": fig_id, "axis": axis},
                }
            )
            w_sib = round(max(0.25, 1.0 - min(0.9, cinfo["h_ratio"])), 3)
            for sib in cinfo["members"]:
                if sib == meid:
                    continue
                pair = (min(meid, sib), max(meid, sib))
                if pair in seen_pairs:
                    continue
                seen_pairs.add(pair)
                edges.append(
                    {
                        "source": pair[0],
                        "target": pair[1],
                        "rel": "co_clustered_with",
                        "basis": "compiled",
                        "weight": w_sib,
                        "meta": {"figure_id": fig_id, "clade_id": cinfo["clade_id"], "axis": axis},
                    }
                )

    # 2. Explicit Network Edges (`cnetplot` / `ggtangle`: `raw` has `.ggtangle_id`, `raw_layer1` has `V1,V2`)
    raw_tbl = b.load_table("raw")
    if raw_tbl:
        rcols, rrows = raw_tbl
        if ".ggtangle_id" in rcols:
            id_to_ent: dict[str, tuple[str, str]] = {}
            for r in rrows:
                gid = str(r.get(".ggtangle_id") or "").strip()
                lbl = normalize_entity_token(r.get("name") or r.get("label"))
                if not gid or not lbl:
                    continue
                is_cat = str(r.get(".isCategory") or "").strip().upper() == "TRUE"
                role = "pathway" if is_cat else "feature"
                eid = _ensure_entity(role, lbl)
                if eid:
                    id_to_ent[gid] = (eid, lbl)
            edge_tbl = b.load_table("raw_layer1")
            if edge_tbl and "V1" in edge_tbl[0] and "V2" in edge_tbl[0]:
                seen_net: set[tuple[str, str]] = set()
                for er in edge_tbl[1]:
                    v1 = str(er.get("V1") or "").strip()
                    v2 = str(er.get("V2") or "").strip()
                    if v1 in id_to_ent and v2 in id_to_ent and v1 != v2:
                        e1, _ = id_to_ent[v1]
                        e2, _ = id_to_ent[v2]
                        key = (min(e1, e2), max(e1, e2))
                        if key in seen_net:
                            continue
                        seen_net.add(key)
                        edges.append(
                            {
                                "source": e1,
                                "target": e2,
                                "rel": "connects_to",
                                "basis": "compiled",
                                "weight": 0.92,
                                "meta": {"figure_id": fig_id},
                            }
                        )

        # 3. Legacy fallback for phylogenetic / semantic trees lacking `ir.trees` (derive clades from parent/node topology!)
        if not has_ir_phylo and "node" in rcols and "parent" in rcols and "label" in rcols:
            children_map: dict[str, list[str]] = defaultdict(list)
            row_by_node: dict[str, dict[str, str]] = {}
            roots: list[str] = []
            for r in rrows:
                nd = str(r.get("node") or "").strip()
                par = str(r.get("parent") or "").strip()
                if not nd:
                    continue
                row_by_node[nd] = r
                if not par or par == nd:
                    roots.append(nd)
                else:
                    children_map[par].append(nd)
            if not roots:
                roots = [nd for nd, r in row_by_node.items() if str(r.get("parent") or "").strip() not in row_by_node]
            if len(roots) == 1:
                memo_mems: dict[str, tuple[list[str], float]] = {}

                def _walk_legacy(nid_cur: str, seen: set[str]) -> tuple[list[str], float]:
                    if nid_cur in memo_mems:
                        return memo_mems[nid_cur]
                    if nid_cur in seen:
                        return [], 0.0
                    seen.add(nid_cur)
                    r = row_by_node.get(nid_cur, {})
                    kids = children_map.get(nid_cur, [])
                    is_tip = str(r.get("isTip") or "").strip().upper() == "TRUE" or not kids
                    bl = parse_float(r.get("branch.length")) or 0.0
                    if is_tip:
                        lbl = normalize_entity_token(r.get("label"))
                        res_t = ([lbl] if lbl else [], bl)
                        memo_mems[nid_cur] = res_t
                        return res_t
                    all_m: list[str] = []
                    max_sub_h = 0.0
                    for ck in kids:
                        cm, ch = _walk_legacy(ck, seen)
                        all_m.extend(cm)
                        max_sub_h = max(max_sub_h, ch)
                    res_i = (all_m, max_sub_h + bl)
                    memo_mems[nid_cur] = res_i
                    return res_i

                _walk_legacy(roots[0], set())
                n_tips_leg = len(memo_mems.get(roots[0], ([], 0.0))[0])
                h_root_leg = max(memo_mems.get(roots[0], ([], 1.0))[1], 1e-6)
                max_cs = min(10, max(3, n_tips_leg // 2))
                for nid_k, (mems_k, h_k) in memo_mems.items():
                    if len(mems_k) < 2 or len(mems_k) > max_cs:
                        continue
                    cid = f"clade:{fig_id}:tree:{nid_k}"
                    mem_eids = [
                        eid for m in mems_k
                        if (eid := (existing_by_tok.get(m) or _ensure_entity("pathway" if len(m) > 22 and " " in m else "sample", m)))
                    ]
                    if len(mem_eids) < 2:
                        continue
                    nodes[cid] = {
                        "id": cid,
                        "kind": "clade",
                        "figure_id": fig_id,
                        "tree_id": "ggtree",
                        "tree_kind": "phylogeny",
                        "axis": "tip",
                        "height": round(h_k, 5),
                        "height_ratio": round(min(1.0, h_k / h_root_leg), 3),
                        "n_members": len(mem_eids),
                        "members": mems_k,
                    }
                    edges.append(
                        {
                            "source": f"fig:{fig_id}",
                            "target": cid,
                            "rel": "has_clade",
                            "basis": "compiled",
                            "weight": round(1.0 - min(0.9, h_k / h_root_leg), 3),
                            "meta": {"n_members": len(mem_eids), "tree_kind": "phylogeny"},
                        }
                    )
                    for idx_i, m1 in enumerate(mem_eids):
                        edges.append(
                            {
                                "source": m1,
                                "target": cid,
                                "rel": "in_clade",
                                "basis": "compiled",
                                "weight": 0.85,
                                "meta": {"figure_id": fig_id},
                            }
                        )
                        for m2 in mem_eids[idx_i + 1 : idx_i + 5]:
                            edges.append(
                                {
                                    "source": min(m1, m2),
                                    "target": max(m1, m2),
                                    "rel": "co_clustered_with",
                                    "basis": "compiled",
                                    "weight": 0.8,
                                    "meta": {"figure_id": fig_id, "clade_id": cid},
                                }
                            )


def build_semantic_graph(
    project_dir: str | Path,
    write_cache: bool = True,
    refresh: bool = False,
) -> dict[str, Any]:
    """Build or incrementally load the deterministic four-layer Semantic Graph for a project directory."""
    pdir = Path(project_dir).resolve()
    if not pdir.is_dir():
        raise NotADirectoryError(f"Project directory does not exist: {pdir}")

    bpaths = _discover_bundle_paths(pdir)
    fingerprint = _compute_project_fingerprint(pdir, bpaths)
    cache_path = pdir / ".gloss-cache" / "semantic-graph.sqlite"

    if not refresh and cache_path.is_file():
        cached = _load_graph_from_sqlite(cache_path, fingerprint)
        if cached is not None:
            return cached

    nodes: dict[str, dict[str, Any]] = {}
    edges: list[dict[str, Any]] = []
    entity_registry: dict[str, dict[str, Any]] = {}
    deferred_bg_mentions: dict[str, list[tuple[str, str]]] = defaultdict(list)  # tok -> [(fig_id, crole)]
    figure_meta: dict[str, dict[str, Any]] = {}
    capture_to_fig: dict[str, str] = {}
    lineage_children: dict[str, list[str]] = defaultdict(list)
    all_var_series: dict[str, dict[str, Any]] = {}
    workspaces_by_fig: dict[str, dict[str, Any]] = {}

    def _register_entity(role: str, raw_val: Any, fig_id: str, presence: str = "direct") -> str | None:
        tok = normalize_entity_token(raw_val)
        if not tok:
            return None
        eid = canonical_entity_node_id(role, tok)
        rec = entity_registry.get(eid)
        if rec is None:
            rec = {
                "id": eid,
                "kind": "entity",
                "canonical_role": role,
                "canonical_id": tok,
                "aliases": set(),
                "figures_direct": set(),
                "figures_embedded": set(),
                "figures_dropped": set(),
                "gamma": boilerplate_penalty(tok),
                "role_weight": entity_role_weight(role),
            }
            entity_registry[eid] = rec
        raw_s = str(raw_val).strip()
        if raw_s and raw_s != tok:
            rec["aliases"].add(raw_s)
        if presence == "direct":
            rec["figures_direct"].add(fig_id)
        elif presence == "embedded":
            rec["figures_embedded"].add(fig_id)
        elif presence == "dropped":
            rec["figures_dropped"].add(fig_id)
        return eid

    # ===== PHASE A & B: Per-Figure Ingestion, Canonical Entity Unpacking & L1 Intra-Figure Graph =====
    for bp in bpaths:
        b = load_bundle(bp)
        am = b.asset_map
        ir = am.get("ir") or {}
        rel_p = bp.relative_to(pdir).as_posix()
        fig_id = bp.name[: -len(".gloss.zip")] if bp.name.endswith(".gloss.zip") else bp.stem
        ws = read_workspace(b)
        workspaces_by_fig[fig_id] = ws

        chart_kind = _infer_chart_kind(am)
        title_txt = fig_id
        for tx in b.texts:
            if tx.get("semantic_role") == "plot_title" and (tx.get("block_text") or tx.get("text")):
                title_txt = str(tx.get("block_text") or tx.get("text")).strip()
                break

        # Collect silent drops per table
        dropped_rids_by_tid: dict[str, set[int]] = {}
        n_unique_drops = 0
        seen_drop_pairs: set[tuple[str, int]] = set()
        for lyr in ir.get("layers") or []:
            r_acc = lyr.get("row_accounting") or {}
            rtid = str(lyr.get("raw_table") or "")
            for x in r_acc.get("dropped_raw_row_ids") or []:
                rid = int(x)
                if rtid:
                    dropped_rids_by_tid.setdefault(rtid, set()).add(rid)
                    if (rtid, rid) not in seen_drop_pairs:
                        seen_drop_pairs.add((rtid, rid))
                        n_unique_drops += 1

        funnel = ir.get("data_funnel") or {}
        funnel_excl = [normalize_entity_token(v) for v in (funnel.get("excluded_entities_sample") or [])]
        funnel_excl = [v for v in funnel_excl if v]

        fid_node = f"fig:{fig_id}"
        nodes[fid_node] = {
            "id": fid_node,
            "kind": "figure",
            "figure_id": fig_id,
            "title": title_txt,
            "bundle_path": rel_p,
            "capture_id": b.capture_id,
            "parent_capture_id": b.parent_capture_id,
            "engine": (am.get("page") or {}).get("engine"),
            "chart_kind": chart_kind,
            "narrative_stage": _classify_narrative_stage(chart_kind, fig_id),
            "n_panels": (am.get("scene") or {}).get("n_panels", 0),
            "n_drops": n_unique_drops,
            "n_funnel_excluded": int(funnel.get("n_upstream_excluded") or 0),
            "n_evidence": len(ws.get("evidence") or []),
            "n_hypotheses": len(ws.get("hypotheses") or []),
            "n_decisions": len(ws.get("decisions") or []),
        }
        figure_meta[fig_id] = nodes[fid_node]
        if b.capture_id:
            capture_to_fig[b.capture_id] = fig_id
        if b.parent_capture_id:
            lineage_children[b.parent_capture_id].append(fig_id)

        # Index declared entities (direct) & compound list columns (`geneID`, `core_enrichment` -> embedded)
        entity_bindings_by_table: dict[str, list[tuple[str, str, str]]] = defaultdict(list)
        per_fig_ent_status: dict[str, str] = {}
        per_fig_ent_normalized: dict[str, bool] = {}

        # Older captures may omit entity declarations for conventional lists.
        member_fields = {key: ("feature", False) for key, sep in b.member_delimiters.items()
                         if sep is LEGACY_MEMBER_SEPARATOR}

        for ent in am.get("entities") or []:
            raw_role = str(ent.get("entity_role") or "entity")
            ename = str(ent.get("name") or raw_role)
            if ename.lower() in IGNORED_ENTITY_COLS:
                continue
            is_declared_micro = (
                str(ent.get("granularity") or "").lower() == "micro"
                or raw_role.lower() in MICRO_ENTITY_ROLES
                or ename.lower() in MICRO_ENTITY_ROLES
            )
            crole = canonicalize_role(raw_role, ename)
            for bind in ent.get("bindings") or []:
                tid = str(bind.get("table_id") or "")
                axis = str(bind.get("axis") or "row")
                col = bind.get("column")
                if not tid:
                    continue
                if axis == "row" and col:
                    col_s = str(col)
                    if col_s.lower() in IGNORED_ENTITY_COLS:
                        continue
                    # Micro-unit cardinality guardrail: avoid expanding 50k cell barcodes or 80k spatial bins into graph nodes!
                    col_proj = b.load_columns(tid, [col_s])
                    if not col_proj or col_s not in col_proj:
                        continue
                    col_vals_raw = col_proj[col_s]
                    uniq_probe = {str(v).strip() for v in col_vals_raw if str(v or "").strip() not in ("", "NA")}
                    if (
                        is_declared_micro
                        or col_s.lower() in MICRO_ENTITY_ROLES
                        or len(uniq_probe) > MICRO_CARDINALITY_THRESHOLD
                    ):
                        member_fields.pop((tid, col_s), None)
                        pool_id = f"pool:{fig_id}:{tid}:{col_s}"
                        nodes[pool_id] = {
                            "id": pool_id,
                            "kind": "micro_unit_pool",
                            "figure_id": fig_id,
                            "table_id": tid,
                            "column": col_s,
                            "entity_role": raw_role,
                            "n_rows": len(col_vals_raw),
                            "n_unique": len(uniq_probe),
                            "domain_sha256": ent.get("domain_sha256"),
                            "sample_values": sorted(uniq_probe)[:8],
                        }
                        edges.append(
                            {
                                "source": fid_node,
                                "target": pool_id,
                                "rel": "has_micro_pool",
                                "basis": "compiled",
                                "weight": 0.5,
                                "meta": {"n_unique": len(uniq_probe)},
                            }
                        )
                        continue
                    loaded = b.load_table(tid)
                    if not loaded:
                        continue
                    cols, rows = loaded
                    is_tree_tbl = ("parent" in cols and "node" in cols and ("isTip" in cols or "is_leaf" in cols))
                    is_bg_ranked = (
                        str(bind.get("scope") or "") == "background_ranked"
                        or (len(rows) > 500 and any(k in cols for k in ("runningScore", "runningES", "geneList")))
                    )
                    delim = b.member_delimiters.get((tid, col_s))
                    row_filter = str(bind.get("row_filter") or "")
                    tips_only = is_tree_tbl or "isTip == TRUE" in row_filter or "is_leaf == TRUE" in row_filter
                    if is_bg_ranked:
                        member_fields.pop((tid, col_s), None)
                    elif delim:
                        member_fields[tid, col_s] = (crole, tips_only)
                    # A set's colour/size is measured on its row. Never
                    # attach the statistic to a member or a joined list ID.
                    if not delim:
                        entity_bindings_by_table[tid].append((col_s, raw_role, crole))
                    seen_bg_toks: set[str] = set()
                    for r in rows:
                        if tips_only:
                            tip_flag = str(r.get("isTip") if "isTip" in cols else r.get("is_leaf", "")).strip().upper()
                            if tip_flag and tip_flag != "TRUE":
                                continue
                        raw_v = r.get(col_s)
                        if raw_v is None:
                            continue
                        raw_parts = delim.split(str(raw_v)) if delim else [raw_v]
                        rid = int(r["_row_id"]) if str(r.get("_row_id", "")).isdigit() else None
                        is_drop = rid is not None and rid in dropped_rids_by_tid.get(tid, set())
                        for part_v in raw_parts:
                            tok = normalize_entity_token(part_v)
                            if not tok:
                                continue
                            if is_bg_ranked:
                                if tok not in seen_bg_toks:
                                    seen_bg_toks.add(tok)
                                    deferred_bg_mentions[tok].append((fig_id, crole))
                                continue
                            eid = _register_entity(crole, part_v, fig_id, presence="dropped" if is_drop else ("embedded" if delim else "direct"))
                            if eid:
                                if is_drop:
                                    per_fig_ent_status[eid] = "dropped_in_layer"
                                elif eid not in per_fig_ent_status:
                                    per_fig_ent_status[eid] = "embedded" if delim else "rendered"
                                if str(part_v).strip() != tok:
                                    per_fig_ent_normalized[eid] = True
                elif axis == "col":
                    for cname in b.matrix_colnames(tid):
                        tok = normalize_entity_token(cname)
                        eid = _register_entity(crole, cname, fig_id, presence="direct")
                        if eid:
                            per_fig_ent_status.setdefault(eid, "rendered")
                            if str(cname).strip() != tok:
                                per_fig_ent_normalized[eid] = True

            if funnel_excl and (funnel.get("entity_role") in (None, raw_role)):
                for ex_v in funnel_excl:
                    eid = _register_entity(crole, ex_v, fig_id, presence="dropped")
                    if eid and eid not in per_fig_ent_status:
                        per_fig_ent_status[eid] = "excluded_pre_plot_funnel"

        # A row can contain several unrelated lists. Each gets its own
        # membership edges, even across identical terms and conditions.
        for (tid, column), (member_role, tips_only) in member_fields.items():
            delim = b.member_delimiters[tid, column]
            loaded = b.load_table(tid)
            if not loaded:
                continue
            rcols, rrows = loaded
            label_col = next((c for c in ("Description", "ID", "pathway", "term", "Cluster") if c in rcols), None)
            cond_col = next((c for c in ("Cluster", "perturbation", "treatment", "group") if c in rcols), None)
            for ridx, r in enumerate(rrows):
                if tips_only and str(r.get("isTip", r.get("is_leaf", ""))).strip().upper() not in ("", "TRUE"):
                    continue
                raw_list = str(r.get(column) or "")
                parts = delim.split(raw_list)
                uniq_members = list(dict.fromkeys(filter(None, map(normalize_entity_token, parts))))
                if not uniq_members:
                    continue
                row_id = str(r.get("_row_id") or ridx + 1)
                set_lbl = (normalize_entity_token(r.get(label_col)) if label_col else "") or f"row_{row_id}"
                cond_lbl = normalize_entity_token(r.get(cond_col)) if cond_col else ""
                # Retain established IDs for single-list raw tables.
                key = f"{set_lbl}|{cond_lbl}|{ridx}"
                if tid != "raw" or len(member_fields) > 1:
                    key = json.dumps([tid, column, row_id, ridx])
                sid = f"set:{fig_id}:{_sha256_short(key, 8)}"
                nodes[sid] = {
                    "id": sid,
                    "kind": "group_set",
                    "figure_id": fig_id,
                    "label": set_lbl,
                    "table_id": tid,
                    "row_id": row_id,
                    "column": column,
                    "condition": cond_lbl or None,
                    "go_id": normalize_entity_token(r.get("ID")) or None,
                    "p_adjust": parse_float(r.get("p.adjust")),
                    "member_count": len(uniq_members),
                    "members_preview": uniq_members[:12],
                }
                edges.append(
                    {
                        "source": fid_node,
                        "target": sid,
                        "rel": "has_set",
                        "basis": "compiled",
                        "weight": 1.0,
                        "meta": {"member_count": len(uniq_members)},
                    }
                )
                # Link pathway entity -> set if present
                p_eid = canonical_entity_node_id("pathway", set_lbl)
                if p_eid in entity_registry:
                    edges.append(
                        {
                            "source": p_eid,
                            "target": sid,
                            "rel": "represents_set",
                            "basis": "compiled",
                            "weight": 1.0,
                            "meta": {"figure_id": fig_id},
                        }
                    )
                for g in uniq_members:
                    geid = _register_entity(member_role, g, fig_id, presence="embedded")
                    if geid:
                        edges.append(
                            {
                                "source": sid,
                                "target": geid,
                                "rel": "contains_member",
                                "basis": "normalized",
                                "weight": 0.9,
                                "meta": {"figure_id": fig_id, "set_label": set_lbl},
                            }
                        )
                        if geid not in per_fig_ent_status:
                            per_fig_ent_status[geid] = "embedded"
                            per_fig_ent_normalized[geid] = True

        # Emit `appears_in` edges for this figure
        for eid, status in per_fig_ent_status.items():
            edges.append(
                {
                    "source": eid,
                    "target": fid_node,
                    "rel": "appears_in",
                    "basis": "normalized" if (status == "embedded" or per_fig_ent_normalized.get(eid)) else "compiled",
                    "weight": 1.0 if status == "rendered" else (0.78 if status == "embedded" else 0.9),
                    "meta": {"status": status},
                }
            )

        # Extract L1 intra-figure structures (`ir.trees`, `cnetplot`, `ggtree`)
        _extract_intra_figure_structures(b, fig_id, nodes, edges, entity_registry)

        # Extract L1 variables & numeric series
        vnodes, vseries = _extract_numeric_series_for_bundle(b, fig_id, entity_bindings_by_table)
        for vn in vnodes:
            nodes[vn["id"]] = vn
            edges.append(
                {
                    "source": fid_node,
                    "target": vn["id"],
                    "rel": "has_variable",
                    "basis": "compiled",
                    "weight": 1.0,
                    "meta": {"aesthetic": vn["aesthetic"]},
                }
            )
        all_var_series.update(vseries)

    # Cross-role canonical entity coalescing: unify identical specific scientific identifiers
    # appearing under heterogeneous per-figure role namespaces (e.g. ComplexHeatmap col_label -> condition
    # vs ggplot patient_id -> subject, or Seurat cell_type -> group vs circlize -> condition).
    role_specificity_rank = {"subject": 5, "feature": 4, "pathway": 4, "group": 3, "condition": 2, "entity": 1}
    by_cid: dict[str, list[str]] = defaultdict(list)
    for eid, rec in entity_registry.items():
        by_cid[rec["canonical_id"]].append(eid)

    remapped_eids: dict[str, str] = {}
    for cid_val, eid_list in by_cid.items():
        if len(eid_list) <= 1:
            continue
        # Prefer subject when present; otherwise prefer the role supported by more figures, then role specificity
        def _rank_winner(e: str) -> tuple[int, int, int]:
            rec = entity_registry[e]
            rname = rec["canonical_role"]
            n_f = len(rec["figures_direct"] | rec["figures_embedded"] | rec["figures_dropped"])
            is_subj = 1 if rname == "subject" else 0
            return (is_subj, n_f, role_specificity_rank.get(rname, 0))

        eid_list_sorted = sorted(eid_list, key=_rank_winner, reverse=True)
        winner = eid_list_sorted[0]
        w_rec = entity_registry[winner]
        obs_roles = set(w_rec.get("observed_roles") or [w_rec["canonical_role"]])
        for loser in eid_list_sorted[1:]:
            l_rec = entity_registry.pop(loser)
            w_rec["figures_direct"] |= l_rec["figures_direct"]
            w_rec["figures_embedded"] |= l_rec["figures_embedded"]
            w_rec["figures_dropped"] |= l_rec["figures_dropped"]
            w_rec["aliases"] |= l_rec["aliases"]
            obs_roles.add(l_rec["canonical_role"])
            remapped_eids[loser] = winner
        w_rec["observed_roles"] = sorted(obs_roles)

    if remapped_eids:
        for e in edges:
            if e.get("source") in remapped_eids:
                e["source"] = remapped_eids[e["source"]]
            if e.get("target") in remapped_eids:
                e["target"] = remapped_eids[e["target"]]

    # Deferred foreground-only linking for high-cardinality background_ranked tables (e.g. 12k GSEA genes):
    # only attach edges for genes that actually appear as foreground entities in at least one other figure.
    if deferred_bg_mentions:
        fg_by_cid: dict[str, str] = {}
        for eid, rec in entity_registry.items():
            fg_by_cid.setdefault(rec["canonical_id"], eid)
        for bg_tok, mentions in deferred_bg_mentions.items():
            fg_eid = fg_by_cid.get(bg_tok)
            if not fg_eid:
                continue
            fg_rec = entity_registry[fg_eid]
            for bg_fig, _ in mentions:
                if bg_fig not in fg_rec["figures_direct"] and bg_fig not in fg_rec["figures_embedded"]:
                    fg_rec["figures_embedded"].add(bg_fig)
                    edges.append(
                        {
                            "source": fg_eid,
                            "target": f"fig:{bg_fig}",
                            "rel": "appears_in",
                            "basis": "normalized",
                            "weight": round(0.75 * fg_rec["role_weight"] * fg_rec["gamma"], 3),
                            "meta": {"status": "background_ranked"},
                        }
                    )

    # Finalize entity nodes with IDF specificity weights
    n_figs = max(1, len(figure_meta))
    for eid, rec in entity_registry.items():
        all_figs = rec["figures_direct"] | rec["figures_embedded"] | rec["figures_dropped"]
        df = max(1, len(all_figs))
        idf = 1.0 + math.log((n_figs + 1.0) / (df + 0.5))
        eff_weight = round(rec["role_weight"] * rec["gamma"] * max(0.35, idf), 4)
        nodes[eid] = {
            "id": eid,
            "kind": "entity",
            "canonical_role": rec["canonical_role"],
            "canonical_id": rec["canonical_id"],
            "aliases": sorted(rec["aliases"])[:8],
            "n_figures": len(all_figs),
            "figures_direct": sorted(rec["figures_direct"]),
            "figures_embedded": sorted(rec["figures_embedded"]),
            "figures_dropped": sorted(rec["figures_dropped"]),
            "gamma": rec["gamma"],
            "specificity_weight": eff_weight,
        }

    # ===== PHASE C1: Anti-Collapse Multi-Gate Figure-to-Figure Semantic Edges =====
    fig_ids = sorted(figure_meta.keys())
    direct_ents_by_fig: dict[str, set[str]] = {f: set() for f in fig_ids}
    embedded_ents_by_fig: dict[str, set[str]] = {f: set() for f in fig_ids}
    for eid, enode in nodes.items():
        if enode.get("kind") != "entity":
            continue
        for f in enode["figures_direct"]:
            direct_ents_by_fig[f].add(eid)
        for f in enode["figures_embedded"]:
            embedded_ents_by_fig[f].add(eid)

    # 1. Compiled lineage edges (`derived_from`)
    for fig_id, fnode in figure_meta.items():
        pcap = fnode.get("parent_capture_id")
        if pcap and pcap in capture_to_fig and capture_to_fig[pcap] != fig_id:
            parent_fig = capture_to_fig[pcap]
            edges.append(
                {
                    "source": f"fig:{fig_id}",
                    "target": f"fig:{parent_fig}",
                    "rel": "derived_from",
                    "basis": "compiled",
                    "weight": 1.0,
                    "meta": {"explanation": f"由 {parent_fig} 派生重算（parent_capture_id）"},
                }
            )
        ws = workspaces_by_fig.get(fig_id) or {}
        for dec in ws.get("decisions") or []:
            for sp_cap in dec.get("spawned_capture_ids") or []:
                if sp_cap in capture_to_fig and capture_to_fig[sp_cap] != fig_id:
                    child_fig = capture_to_fig[sp_cap]
                    edges.append(
                        {
                            "source": f"fig:{child_fig}",
                            "target": f"fig:{fig_id}",
                            "rel": "derived_from",
                            "basis": "compiled",
                            "weight": 1.0,
                            "meta": {
                                "decision_id": dec.get("decision_id"),
                                "explanation": f"由裁决 {dec.get('decision_id')} 触发的新派生验证图",
                            },
                        }
                    )

    # 2. One-to-Many Set Expansion (`expands_to`) & Weighted Direct Overlap (`shares_domain`)
    for i, fa in enumerate(fig_ids):
        for fb in fig_ids[i + 1 :]:
            # Check expansion A -> B and B -> A
            for src_f, dst_f in ((fa, fb), (fb, fa)):
                exp_hits = embedded_ents_by_fig[src_f] & direct_ents_by_fig[dst_f]
                exp_specific = [e for e in exp_hits if nodes[e]["gamma"] >= 0.5]
                if len(exp_specific) >= 3:
                    ratio = len(exp_specific) / max(1, len(direct_ents_by_fig[dst_f]))
                    w_exp = round(min(0.98, 0.58 + 0.40 * min(1.0, ratio)), 3)
                    sample_names = sorted(nodes[e]["canonical_id"] for e in exp_specific)[:6]
                    edges.append(
                        {
                            "source": f"fig:{src_f}",
                            "target": f"fig:{dst_f}",
                            "rel": "expands_to",
                            "basis": "normalized",
                            "weight": w_exp,
                            "meta": {
                                "n_expanded": len(exp_specific),
                                "sample_entities": sample_names,
                                "explanation": f"展开 {len(exp_specific)} 个内嵌成分实体至 {dst_f}",
                            },
                        }
                    )

            # Anti-collapse weighted direct overlap (`Overlap_w` + specific-mass gate)
            ea = direct_ents_by_fig[fa]
            eb = direct_ents_by_fig[fb]
            shared = ea & eb
            if not shared:
                continue
            w_shared = sum(nodes[e]["specificity_weight"] for e in shared)
            w_a = sum(nodes[e]["specificity_weight"] for e in ea) or 1.0
            w_b = sum(nodes[e]["specificity_weight"] for e in eb) or 1.0
            overlap_w = w_shared / min(w_a, w_b)
            # Effective specific entity mass (filters out boilerplate-only overlaps like Control/Cluster_1!)
            specific_mass = sum(
                nodes[e]["gamma"] * entity_role_weight(nodes[e]["canonical_role"])
                for e in shared
            )
            specific_names = sorted(
                (nodes[e]["specificity_weight"], nodes[e]["canonical_id"])
                for e in shared
                if nodes[e]["gamma"] >= 0.5
            )
            specific_names.sort(reverse=True)
            if overlap_w >= 0.20 and specific_mass >= 1.4 and len(specific_names) >= 2:
                has_norm_alias = any(bool(nodes[e]["aliases"]) for e in shared)
                w_edge = round(min(0.96, 0.30 + 0.66 * overlap_w), 3)
                top_s = [nm for _, nm in specific_names[:6]]
                edges.append(
                    {
                        "source": f"fig:{fa}",
                        "target": f"fig:{fb}",
                        "rel": "shares_domain",
                        "basis": "normalized" if has_norm_alias else "compiled",
                        "weight": w_edge,
                        "meta": {
                            "n_shared": len(specific_names),
                            "overlap_w": round(overlap_w, 3),
                            "sample_entities": top_s,
                            "explanation": f"共享 {len(specific_names)} 个特异实体（{', '.join(top_s[:3])} 等）",
                        },
                    }
                )

    # ===== PHASE C2: Intra- & Cross-Figure Variable Alignment + Sign-Flip Contradiction Radar =====
    var_ids = sorted(all_var_series.keys())
    sign_flip_alerts: list[dict[str, Any]] = []
    seen_flip_keys: set[tuple[str, str, str]] = set()
    variable_bridges: list[dict[str, Any]] = []

    def _is_effect_metric(col_name: str, lbl: str) -> bool:
        s = f"{col_name} {lbl}".lower()
        return any(k in s for k in ("lfc", "log2fc", "fc", "delta", "residual", "fold", "effect"))

    for i, va_id in enumerate(var_ids):
        sa = all_var_series[va_id]
        for vb_id in var_ids[i + 1 :]:
            sb = all_var_series[vb_id]
            same_fig = sa["figure_id"] == sb["figure_id"]

            # Prefer 2D (feature, condition) alignment when both variables are 2D; else 1D entity alignment
            aligned_pairs: list[tuple[str, float, float]] = []
            align_mode = "1d"
            if (
                sa["series_2d"]
                and sb["series_2d"]
                and sa["key_roles_2d"] == sb["key_roles_2d"]
            ):
                k2 = sorted(set(sa["series_2d"].keys()) & set(sb["series_2d"].keys()))
                if len(k2) >= 5:
                    align_mode = "2d"
                    aligned_pairs = [(f"{k[0]} @ {k[1]}", sa["series_2d"][k], sb["series_2d"][k]) for k in k2]

            if not aligned_pairs and sa["key_role_1d"] and sa["key_role_1d"] == sb["key_role_1d"]:
                k1 = sorted(set(sa["series_1d"].keys()) & set(sb["series_1d"].keys()))
                if len(k1) >= 5:
                    aligned_pairs = [(k, sa["series_1d"][k], sb["series_1d"][k]) for k in k1]

            if len(aligned_pairs) < 5:
                continue

            xs = [p[1] for p in aligned_pairs]
            ys = [p[2] for p in aligned_pairs]
            rho = spearman_rho(xs, ys)
            raw_flips = _detect_sign_flips(aligned_pairs) if (sa["is_zero_centered"] and sb["is_zero_centered"]) else []

            # Classify sign flips cleanly:
            # 1) Generally concordant pair (rho >= 0.15) -> genuine `sign_contradiction`!
            # 2) Same-unit effect pair with negative rho -> `effect_reversal` (e.g. Resistant +log2fc vs Drug -log2FC)!
            # 3) Different-unit negatively correlated covariates (e.g. wait_z vs rating_change_pct) -> correlation only, not contradiction!
            flip_kind: str | None = None
            flips: list[dict[str, Any]] = []
            if raw_flips:
                both_effects = _is_effect_metric(sa["column"], sa["label"]) and _is_effect_metric(sb["column"], sb["label"])
                same_col = sa["column"].lower() == sb["column"].lower()
                if (rho is not None and rho >= 0.45) or ((both_effects or same_col) and (rho is None or rho >= -0.15)):
                    flip_kind = "sign_contradiction"
                    flips = raw_flips
                elif (both_effects or same_col) and rho is not None and rho < -0.15:
                    flip_kind = "effect_reversal"
                    flips = raw_flips

            if rho is None and not flips:
                continue
            abs_rho = abs(rho) if rho is not None else 0.0
            if abs_rho < 0.35 and not flips:
                continue

            rel_kind = "correlates_with" if same_fig else "aligns_on_entity"
            bridge_rec = {
                "var_a": va_id,
                "var_b": vb_id,
                "fig_a": sa["figure_id"],
                "fig_b": sb["figure_id"],
                "label_a": sa["label"],
                "label_b": sb["label"],
                "align_mode": align_mode,
                "n_shared": len(aligned_pairs),
                "spearman_rho": round(rho, 4) if rho is not None else None,
                "flip_kind": flip_kind,
                "n_sign_flips": len(flips),
                "sign_flips": flips[:6],
                "same_figure": same_fig,
            }
            variable_bridges.append(bridge_rec)
            edges.append(
                {
                    "source": va_id,
                    "target": vb_id,
                    "rel": rel_kind,
                    "basis": "computed",
                    "weight": round(max(abs_rho, 0.75 if flips else 0.35), 3),
                    "meta": {
                        "n_shared": len(aligned_pairs),
                        "spearman_rho": bridge_rec["spearman_rho"],
                        "align_mode": align_mode,
                        "n_sign_flips": len(flips),
                        "flip_kind": flip_kind,
                    },
                }
            )

            if flips:
                for fl in flips[:5]:
                    pair_sig = sorted([f"{sa['figure_id']}.{sa['column']}", f"{sb['figure_id']}.{sb['column']}"])
                    dedup_k = (fl["entity_key"], pair_sig[0], pair_sig[1])
                    if dedup_k in seen_flip_keys:
                        continue
                    seen_flip_keys.add(dedup_k)
                    ent_base = fl["entity_key"].split(" @ ")[0].strip()
                    ent_role = sa["key_role_1d"] or "feature"
                    ent_nid = canonical_entity_node_id(ent_role, ent_base)
                    alert = {
                        "entity": ent_base,
                        "entity_node_id": ent_nid if ent_nid in nodes else None,
                        "entity_key": fl["entity_key"],
                        "fig_a": sa["figure_id"],
                        "fig_b": sb["figure_id"],
                        "var_a": sa["column"],
                        "var_b": sb["column"],
                        "value_a": fl["value_a"],
                        "value_b": fl["value_b"],
                        "severity": fl["severity"],
                        "flip_kind": flip_kind,
                        "same_figure": same_fig,
                        "basis": "computed",
                    }
                    sign_flip_alerts.append(alert)
                    if ent_nid in nodes:
                        edges.append(
                            {
                                "source": ent_nid,
                                "target": vb_id,
                                "rel": "contradicts_sign",
                                "basis": "computed",
                                "weight": round(min(0.99, 0.65 + 0.1 * fl["severity"]), 3),
                                "meta": alert,
                            }
                        )

    sign_flip_alerts.sort(key=lambda x: (0 if not x["same_figure"] else 1, -x["severity"]))
    variable_bridges.sort(key=lambda x: (0 if not x["same_figure"] else 1, -x["n_sign_flips"], -abs(x["spearman_rho"] or 0.0)))

    # ===== PHASE D: L3 Epistemic Layer & Dual-Hash Substantive Staleness Ledger =====
    claim_ledger: list[dict[str, Any]] = []
    stale_hypotheses: list[dict[str, Any]] = []

    for fig_id, ws in workspaces_by_fig.items():
        if not ws.get("initialized"):
            continue
        fnode = figure_meta[fig_id]
        cur_cap = str(fnode.get("capture_id") or "")
        ws_bound_cap = workspace_capture(ws, cur_cap)
        # Only treat direct `parent_capture_id` same-chart-kind revisions (e.g. fig2 -> fig2_v2) as superseding versions,
        # NOT distinct companion chart types (e.g. dotplot -> cnetplot) spawned downstream!
        newer_revisions = [
            c
            for c in lineage_children.get(cur_cap, [])
            if c != fig_id and figure_meta.get(c, {}).get("chart_kind") == fnode.get("chart_kind")
        ]
        if ws_bound_cap and ws_bound_cap != cur_cap:
            newer_revisions = [fig_id] + [c for c in newer_revisions if c != fig_id]

        # Evidence nodes
        for ev in ws.get("evidence") or []:
            ev_id = str(ev.get("evidence_id") or _sha256_short(json.dumps(ev, sort_keys=True), 8))
            ev_nid = "ev:" + record_ref(fig_id, ws_bound_cap, ev_id)
            nodes[ev_nid] = {
                "id": ev_nid,
                "kind": "evidence",
                "evidence_id": ev_id,
                "bound_capture_id": ws_bound_cap,
                "figure_id": fig_id,
                "domain": ev.get("domain") or "public_world",
                "category": ev.get("category") or "note",
                "title": ev.get("title") or ev_id,
                "claim_summary": str(ev.get("claim_summary") or "")[:240],
                "source_uri": ev.get("source_uri") or "",
            }
            edges.append(
                {
                    "source": ev_nid,
                    "target": f"fig:{fig_id}",
                    "rel": "anchors_to",
                    "basis": "declared",
                    "weight": 0.85,
                    "meta": {"domain": nodes[ev_nid]["domain"]},
                }
            )
            anchors = ev.get("anchors") or {}
            ent_vals = list(anchors.get("entity_ids") or anchors.get("entities") or [])
            arole = canonicalize_role(anchors.get("entity_role"))
            for ev_ent in ent_vals:
                tok = normalize_entity_token(ev_ent)
                if not tok:
                    continue
                # Match existing entity node across roles
                matched_nid = None
                for cand_role in (arole, "feature", "condition", "pathway", "subject", "group"):
                    cid = canonical_entity_node_id(cand_role, tok)
                    if cid in nodes:
                        matched_nid = cid
                        break
                if matched_nid:
                    edges.append(
                        {
                            "source": ev_nid,
                            "target": matched_nid,
                            "rel": "anchors_to",
                            "basis": "declared",
                            "weight": 0.9,
                            "meta": {"domain": nodes[ev_nid]["domain"]},
                        }
                    )

        # Hypothesis nodes + Dual-Hash Substantive Staleness Ledger
        for hyp in ws.get("hypotheses") or []:
            hid = str(hyp.get("hypothesis_id") or _sha256_short(str(hyp.get("statement") or ""), 8))
            stmt = str(hyp.get("statement") or "")
            verdict = str(hyp.get("reverification_status") or "pending_check")
            checks = hyp.get("reverification_checks") or []
            bound_caps = [ws_bound_cap] if ws_bound_cap else []
            check_metrics: list[Any] = []
            checked_scopes: set[str] = set()
            outdated = []
            for chk in checks:
                target_fid, _ = check_scope(chk)
                if target_fid in figure_meta and chk.get("bound_capture_id"):
                    if chk["bound_capture_id"] == figure_meta[target_fid].get("capture_id"):
                        checked_scopes.add(target_fid)
                    else:
                        outdated.append(target_fid)
                for mk in ("focus_median", "rest_median", "delta", "p_value", "n_focus", "n_rest"):
                    if chk.get(mk) is not None:
                        check_metrics.append(chk[mk])
                if chk.get("bound_capture_id"):
                    bound_caps.append(str(chk["bound_capture_id"]))

            dh = compute_claim_dual_hash(fig_id, hid, stmt, bound_caps, check_metrics=check_metrics)
            changed_by: str | None = None
            is_stale = False
            if ws_bound_cap and cur_cap and ws_bound_cap != cur_cap:
                is_stale = True
                changed_by = fig_id
            elif outdated:
                is_stale = True
                changed_by = outdated[0]
            elif newer_revisions:
                # Stale if a newer same-figure revision exists in lineage and none of the checks verified against it
                unverified_newer = [
                    nf for nf in newer_revisions if nf not in checked_scopes
                ]
                if unverified_newer:
                    is_stale = True
                    changed_by = unverified_newer[0]

            hyp_nid = "hyp:" + record_ref(fig_id, ws_bound_cap, hid)
            nodes[hyp_nid] = {
                "id": hyp_nid,
                "kind": "hypothesis",
                "hypothesis_id": hid,
                "anchor_hash": dh["anchor_hash"],
                "substantive_sig": dh["substantive_sig"],
                "figure_id": fig_id,
                "statement": stmt,
                "verdict": verdict,
                "bound_capture_id": ws_bound_cap,
                "is_stale": is_stale,
                "changed_by_figure": changed_by,
            }
            claim_ledger.append(
                {
                    "anchor_hash": dh["anchor_hash"],
                    "hypothesis_id": hid,
                    "figure_id": fig_id,
                    "substantive_sig": dh["substantive_sig"],
                    "bound_capture_id": ws_bound_cap,
                    "verdict": verdict,
                    "is_stale": is_stale,
                    "changed_by_figure": changed_by,
                }
            )
            if is_stale:
                stale_hypotheses.append(claim_ledger[-1])
                if changed_by and f"fig:{changed_by}" in nodes:
                    edges.append(
                        {
                            "source": hyp_nid,
                            "target": f"fig:{changed_by}",
                            "rel": "stale_against_crystal",
                            "basis": "declared",
                            "weight": 1.0,
                            "meta": {
                                "bound_capture_id": ws_bound_cap,
                                "substantive_sig": dh["substantive_sig"],
                            },
                        }
                    )

            edges.append(
                {
                    "source": hyp_nid,
                    "target": f"fig:{fig_id}",
                    "rel": "verifies_with",
                    "basis": "declared",
                    "weight": 0.9,
                    "meta": {"verdict": verdict},
                }
            )
            # A name in prose, or a member of the comparison group, is not the measured feature.
            for chk in checks:
                tscope = str(chk.get("target_scope") or "")
                target_fid, _ = check_scope(chk)
                if target_fid not in figure_meta or chk.get("bound_capture_id") != figure_meta[target_fid].get("capture_id"):
                    continue
                if target_fid != fig_id:
                    edges.append(
                        {
                            "source": hyp_nid,
                            "target": f"fig:{target_fid}",
                            "rel": "verifies_with",
                            "basis": "declared",
                            "weight": 0.92,
                            "meta": {"verdict": chk.get("verdict") or verdict, "target_scope": tscope},
                        }
                    )
                feature = check_feature(chk)
                if feature:
                    qtok = normalize_entity_token(feature)
                    if not qtok:
                        continue
                    for cand_role in ("feature", "condition", "pathway", "subject", "group"):
                        cid = canonical_entity_node_id(cand_role, qtok)
                        if cid in nodes:
                            edges.append(
                                {
                                    "source": hyp_nid,
                                    "target": cid,
                                    "rel": "verifies_with",
                                    "basis": "declared",
                                    "weight": 0.88,
                                    "meta": {"verdict": chk.get("verdict") or verdict},
                                }
                            )
                            break

            for ev_ref in hyp.get("supporting_evidence_ids") or []:
                ev_nid = "ev:" + record_ref(fig_id, ws_bound_cap, str(ev_ref))
                if ev_nid in nodes:
                    edges.append(
                        {
                            "source": ev_nid,
                            "target": hyp_nid,
                            "rel": "supports_hypothesis",
                            "basis": "declared",
                            "weight": 0.85,
                            "meta": {},
                        }
                    )

        # Decisions
        for dec in ws.get("decisions") or []:
            did = str(dec.get("decision_id") or _sha256_short(json.dumps(dec, sort_keys=True), 8))
            dnid = "dec:" + record_ref(fig_id, ws_bound_cap, did)
            nodes[dnid] = {
                "id": dnid,
                "kind": "decision",
                "decision_id": did,
                "bound_capture_id": ws_bound_cap,
                "figure_id": fig_id,
                "target_id": dec.get("target_id"),
                "disposition": dec.get("disposition") or "parked",
                "rationale": str(dec.get("rationale") or "")[:240],
            }
            t_hid = dec.get("target_id")
            if t_hid:
                t_nid = "hyp:" + record_ref(fig_id, ws_bound_cap, str(t_hid))
                if t_nid in nodes:
                    edges.append(
                        {
                            "source": dnid,
                            "target": t_nid,
                            "rel": "rules_on",
                            "basis": "declared",
                            "weight": 0.95,
                            "meta": {"disposition": nodes[dnid]["disposition"]},
                        }
                    )

    # Deduplicate edges deterministically
    dedup_edges: list[dict[str, Any]] = []
    seen_e: set[tuple[str, str, str, str]] = set()
    for e in edges:
        ek = (e["source"], e["target"], e["rel"], e["basis"])
        if ek in seen_e:
            continue
        seen_e.add(ek)
        dedup_edges.append(e)

    # Compute recommended narrative order for Multi-Panel Publication Plate (A/B/C/D)
    narrative_order = sorted(
        fig_ids,
        key=lambda f: (figure_meta[f]["narrative_stage"], f),
    )

    graph_doc: dict[str, Any] = {
        "format": "gloss-semantic-graph",
        "schema_version": GRAPH_SCHEMA_VERSION,
        "project_dir": str(pdir),
        "project_fingerprint": fingerprint,
        "updated_at": _now_utc(),
        "cache_path": str(cache_path),
        "stats": {
            "n_figures": len(fig_ids),
            "n_nodes": len(nodes),
            "n_edges": len(dedup_edges),
            "n_entities": sum(1 for n in nodes.values() if n["kind"] == "entity"),
            "n_variables": sum(1 for n in nodes.values() if n["kind"] == "variable"),
            "n_clades": sum(1 for n in nodes.values() if n["kind"] == "clade"),
            "n_variable_bridges": len(variable_bridges),
            "n_sign_flips": len(sign_flip_alerts),
            "n_stale_hypotheses": len(stale_hypotheses),
        },
        "narrative_order": narrative_order,
        "nodes": nodes,
        "edges": dedup_edges,
        "variable_bridges": variable_bridges[:40],
        "sign_flip_alerts": sign_flip_alerts[:24],
        "claim_ledger": claim_ledger,
        "stale_hypotheses": stale_hypotheses,
    }

    if write_cache:
        _save_graph_to_sqlite(cache_path, graph_doc)

    return graph_doc


# ===== DISPOSABLE SQLITE WAL DERIVED CACHE (`.gloss-cache/semantic-graph.sqlite`) =====

def _save_graph_to_sqlite(cache_path: Path, graph_doc: dict[str, Any]) -> None:
    cache_path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(cache_path))
    try:
        conn.execute("PRAGMA journal_mode = WAL;")
        conn.execute("PRAGMA synchronous = NORMAL;")
        conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS graph_meta (
              key TEXT PRIMARY KEY,
              value TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS nodes (
              node_id TEXT PRIMARY KEY,
              kind TEXT NOT NULL,
              figure_id TEXT,
              label TEXT,
              payload_json TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS edges (
              edge_idx INTEGER PRIMARY KEY AUTOINCREMENT,
              source TEXT NOT NULL,
              target TEXT NOT NULL,
              rel TEXT NOT NULL,
              basis TEXT NOT NULL,
              weight REAL NOT NULL,
              meta_json TEXT NOT NULL
            );
            CREATE INDEX IF NOT EXISTS idx_edges_src ON edges(source);
            CREATE INDEX IF NOT EXISTS idx_edges_dst ON edges(target);
            CREATE TABLE IF NOT EXISTS claim_birth_ledger (
              anchor_hash TEXT PRIMARY KEY,
              hypothesis_id TEXT NOT NULL,
              figure_id TEXT NOT NULL,
              substantive_sig TEXT NOT NULL,
              bound_capture_id TEXT NOT NULL,
              verdict TEXT NOT NULL,
              is_stale INTEGER NOT NULL,
              changed_by_figure TEXT
            );
            """
        )
        with conn:
            conn.execute("DELETE FROM graph_meta")
            conn.execute("DELETE FROM nodes")
            conn.execute("DELETE FROM edges")
            conn.execute("DELETE FROM claim_birth_ledger")
            conn.execute(
                "INSERT INTO graph_meta(key, value) VALUES (?, ?)",
                ("fingerprint", graph_doc["project_fingerprint"]),
            )
            conn.execute(
                "INSERT INTO graph_meta(key, value) VALUES (?, ?)",
                ("graph_json", json.dumps(graph_doc, separators=(",", ":"), ensure_ascii=False)),
            )
            conn.executemany(
                "INSERT INTO nodes(node_id, kind, figure_id, label, payload_json) VALUES (?, ?, ?, ?, ?)",
                [
                    (
                        nid,
                        n.get("kind", ""),
                        n.get("figure_id"),
                        str(n.get("canonical_id") or n.get("title") or n.get("label") or n.get("hypothesis_id") or nid),
                        json.dumps(n, separators=(",", ":"), ensure_ascii=False),
                    )
                    for nid, n in graph_doc["nodes"].items()
                ],
            )
            conn.executemany(
                "INSERT INTO edges(source, target, rel, basis, weight, meta_json) VALUES (?, ?, ?, ?, ?, ?)",
                [
                    (
                        e["source"],
                        e["target"],
                        e["rel"],
                        e["basis"],
                        float(e.get("weight", 1.0)),
                        json.dumps(e.get("meta") or {}, separators=(",", ":"), ensure_ascii=False),
                    )
                    for e in graph_doc["edges"]
                ],
            )
            conn.executemany(
                """INSERT INTO claim_birth_ledger(
                    anchor_hash, hypothesis_id, figure_id, substantive_sig,
                    bound_capture_id, verdict, is_stale, changed_by_figure
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
                [
                    (
                        c["anchor_hash"],
                        c["hypothesis_id"],
                        c["figure_id"],
                        c["substantive_sig"],
                        c.get("bound_capture_id") or "",
                        c.get("verdict") or "",
                        1 if c.get("is_stale") else 0,
                        c.get("changed_by_figure"),
                    )
                    for c in graph_doc.get("claim_ledger") or []
                ],
            )
    finally:
        conn.close()


def _load_graph_from_sqlite(cache_path: Path, expected_fingerprint: str) -> dict[str, Any] | None:
    try:
        conn = sqlite3.connect(str(cache_path))
        try:
            row = conn.execute("SELECT value FROM graph_meta WHERE key = 'fingerprint'").fetchone()
            if not row or row[0] != expected_fingerprint:
                return None
            g_row = conn.execute("SELECT value FROM graph_meta WHERE key = 'graph_json'").fetchone()
            if not g_row:
                return None
            doc = json.loads(g_row[0])
            doc["cache_hit"] = True
            return doc
        finally:
            conn.close()
    except (sqlite3.Error, ValueError, OSError):
        return None


# ===== BILINGUAL BM25+ SEARCH OVER GRAPH NODES =====

def search_semantic_graph(
    graph_doc: dict[str, Any],
    query: str,
    limit: int = 20,
) -> list[dict[str, Any]]:
    """Pure-Python bilingual CJK (1/2-gram) + ASCII/gene BM25+ search over all graph nodes."""
    q_tokens = tokenize_bilingual(query)
    if not q_tokens:
        return []
    q_set = set(q_tokens)
    q_low = query.strip().lower()

    docs: list[tuple[str, dict[str, Any], dict[str, list[str]]]] = []
    df: dict[str, int] = defaultdict(int)
    field_weights = {"primary": 3.0, "secondary": 2.0, "body": 1.0}

    for nid, n in (graph_doc.get("nodes") or {}).items():
        kind = n.get("kind")
        if kind == "entity":
            p_txt = f"{n.get('canonical_id', '')} {' '.join(n.get('aliases') or [])}"
            s_txt = f"{n.get('canonical_role', '')} {' '.join(n.get('figures_direct') or [])}"
            b_txt = " ".join(n.get("figures_embedded") or [])
        elif kind == "figure":
            kind_cn = {
                "heatmap": "热图 heatmap 矩阵",
                "dotplot": "气泡图 通路 富集 dotplot compareCluster",
                "scatter": "散点图 火山图 scatter volcano",
                "cnetplot": "网络图 互作 cnetplot network",
                "tree": "进化树 聚类树 tree ggtree treeplot",
                "patchwork": "拼图 多面板 patchwork",
            }.get(str(n.get("chart_kind") or ""), "")
            p_txt = f"{n.get('figure_id', '')} {n.get('title', '')}"
            s_txt = f"{n.get('chart_kind', '')} {kind_cn} {n.get('engine', '')}"
            b_txt = f"丢点 {n.get('n_drops', 0)}" if n.get("n_drops") else ""
        elif kind == "variable":
            p_txt = f"{n.get('column', '')} {n.get('label', '')}"
            s_txt = f"{n.get('figure_id', '')} {n.get('aesthetic', '')} 变量"
            b_txt = " ".join(o.get("entity", "") for o in (n.get("outliers") or []))
        elif kind == "hypothesis":
            p_txt = f"{n.get('hypothesis_id', '')} {n.get('verdict', '')}"
            s_txt = f"{n.get('figure_id', '')} 假说 结论 {'过期 stale' if n.get('is_stale') else ''}"
            b_txt = str(n.get("statement") or "")
        elif kind == "evidence":
            p_txt = f"{n.get('evidence_id', '')} {n.get('title', '')}"
            s_txt = f"{n.get('domain', '')} 证据 线索"
            b_txt = str(n.get("claim_summary") or "")
        elif kind == "group_set":
            p_txt = f"{n.get('label', '')} {n.get('go_id') or ''}"
            s_txt = f"通路 集合 {n.get('figure_id', '')} {n.get('condition') or ''}"
            b_txt = " ".join(n.get("members_preview") or [])
        elif kind == "clade":
            p_txt = f"{n.get('tree_id', '')} 分支 聚类 clade"
            s_txt = f"{n.get('figure_id', '')} {' '.join(n.get('members') or [])}"
            b_txt = ""
        else:
            continue

        ftoks = {
            "primary": tokenize_bilingual(p_txt),
            "secondary": tokenize_bilingual(s_txt),
            "body": tokenize_bilingual(b_txt),
        }
        seen_in_doc = set(ftoks["primary"]) | set(ftoks["secondary"]) | set(ftoks["body"])
        for t in seen_in_doc:
            df[t] += 1
        docs.append((nid, n, ftoks))

    # Also synthesize searchable virtual hits for sign-flip alerts (e.g. searching "反转" or "sign flip")
    for idx, sf in enumerate(graph_doc.get("sign_flip_alerts") or []):
        nid = f"alert:sign_flip:{idx}:{sf['entity']}"
        ftoks = {
            "primary": tokenize_bilingual(f"{sf['entity']} 符号反转 sign_flip 矛盾分歧"),
            "secondary": tokenize_bilingual(f"{sf['fig_a']} {sf['fig_b']} {sf['var_a']} {sf['var_b']}"),
            "body": tokenize_bilingual(sf.get("entity_key", "")),
        }
        for t in set(ftoks["primary"]) | set(ftoks["secondary"]) | set(ftoks["body"]):
            df[t] += 1
        docs.append((nid, {"id": nid, "kind": "sign_flip_alert", **sf}, ftoks))

    n_docs = max(1, len(docs))
    avg_len = sum(len(f["primary"]) + len(f["secondary"]) + len(f["body"]) for _, _, f in docs) / n_docs
    avg_len = max(1.0, avg_len)
    k1, b_param, delta = 1.2, 0.65, 0.5

    scored: list[tuple[float, dict[str, Any]]] = []
    for nid, n, ftoks in docs:
        doc_len = len(ftoks["primary"]) + len(ftoks["secondary"]) + len(ftoks["body"])
        score = 0.0
        for fname, fw in field_weights.items():
            toks = ftoks[fname]
            if not toks:
                continue
            tf_map: dict[str, int] = defaultdict(int)
            for t in toks:
                if t in q_set:
                    tf_map[t] += 1
            for qt, tf in tf_map.items():
                idf = math.log(1.0 + (n_docs - df[qt] + 0.5) / (df[qt] + 0.5))
                bm = idf * ((tf * (k1 + 1.0)) / (tf + k1 * (1.0 - b_param + b_param * doc_len / avg_len)) + delta)
                score += fw * bm
        # Exact match boost on primary identifier
        prim_id = str(n.get("canonical_id") or n.get("figure_id") or n.get("column") or n.get("hypothesis_id") or "").lower()
        if prim_id == q_low:
            score += 8.0
        elif q_low and q_low in prim_id:
            score += 2.5
        if score > 0.0:
            scored.append(
                (
                    score,
                    {
                        "node_id": nid,
                        "kind": n.get("kind"),
                        "score": round(score, 3),
                        "label": str(
                            n.get("canonical_id")
                            or n.get("title")
                            or n.get("label")
                            or n.get("entity_key")
                            or n.get("hypothesis_id")
                            or nid
                        ),
                        "figure_id": n.get("figure_id") or n.get("fig_a"),
                        "node": n,
                    },
                )
            )
    scored.sort(key=lambda x: (-x[0], x[1]["node_id"]))
    return [item for _, item in scored[: max(1, min(limit, 100))]]


# ===== PROGRESSIVE-DISCLOSURE QUERY ENGINE (`gloss_graph_read`) & DIGEST =====

def _resolve_project_dir_from_target(target: str | Path) -> Path:
    p = Path(target).resolve()
    if p.is_dir() and (p / "asset-map.json").is_file():
        return p.parent
    if p.is_file():
        return p.parent
    return p


def _ledger_matches(nodes: dict[str, Any], raw_id: str) -> list[str]:
    if not raw_id or raw_id in nodes:
        return []
    matches = []
    for nid, n in nodes.items():
        kind = n.get("kind")
        if kind not in ("hypothesis", "evidence", "decision"):
            continue
        prefix, _, qualified = nid.partition(":")
        local = str(n.get(kind + "_id") or "")
        if raw_id in (qualified, f"{prefix}:{local}") or raw_id.casefold() == local.casefold():
            matches.append(nid)
        elif kind == "hypothesis" and raw_id == f"hyp:{n.get('anchor_hash')}":
            matches.append(nid)
    return sorted(matches)


def _resolve_fuzzy_node_id(graph_doc: dict[str, Any], raw_id: str) -> str | None:
    """Resolve exact `node_id` or friendly shorthand (`cg2_live_comparecluster`, `PHGDH`, `HYP-1`)."""
    nodes = graph_doc.get("nodes") or {}
    if raw_id in nodes:
        return raw_id
    if f"fig:{raw_id}" in nodes:
        return f"fig:{raw_id}"
    tok = normalize_entity_token(raw_id)
    for role in ("feature", "condition", "pathway", "subject", "group", "entity"):
        cid = canonical_entity_node_id(role, tok)
        if cid in nodes:
            return cid
    matches = _ledger_matches(nodes, raw_id)
    return matches[0] if len(matches) == 1 else None


def _build_adj(edges: list[dict[str, Any]]) -> tuple[dict[str, list[dict[str, Any]]], dict[str, list[dict[str, Any]]]]:
    out_e: dict[str, list[dict[str, Any]]] = defaultdict(list)
    in_e: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for e in edges:
        out_e[e["source"]].append(e)
        in_e[e["target"]].append(e)
    return out_e, in_e


def _format_overview_tree(graph_doc: dict[str, Any]) -> str:
    st = graph_doc["stats"]
    nodes = graph_doc["nodes"]
    out_e, _ = _build_adj(graph_doc["edges"])
    lines = [
        f"[Gloss Semantic Graph v{graph_doc['schema_version']}] {Path(graph_doc['project_dir']).name} "
        f"({st['n_figures']} figures, {st['n_entities']} entities, {st['n_variables']} vars, {st['n_sign_flips']} sign-flip alerts)"
    ]
    for fid in graph_doc.get("narrative_order") or []:
        fnid = f"fig:{fid}"
        fn = nodes.get(fnid) or {}
        drop_tag = f" | drops={fn.get('n_drops')}" if fn.get("n_drops") else ""
        lines.append(f"├─ {fnid} ({fn.get('chart_kind')} · {fn.get('engine')}{drop_tag})")
        fig_rels = [e for e in out_e.get(fnid, []) if e["rel"] in ("derived_from", "expands_to", "shares_domain")]
        fig_rels.sort(key=lambda x: -float(x.get("weight", 0)))
        for e in fig_rels[:4]:
            exp = (e.get("meta") or {}).get("explanation") or e["rel"]
            lines.append(f"│  ├─[{e['rel']} w={e['weight']} basis={e['basis']}]─▶ {e['target']} ({exp})")
    if graph_doc.get("sign_flip_alerts"):
        lines.append("├─ Cross-Variable Sign-Flip Radar (basis=computed):")
        for sf in graph_doc["sign_flip_alerts"][:5]:
            lines.append(
                f"│  ├─ ⚡ {sf['entity_key']}: {sf['fig_a']}.{sf['var_a']}={sf['value_a']:+.4g} ↔ "
                f"{sf['fig_b']}.{sf['var_b']}={sf['value_b']:+.4g}"
            )
    if graph_doc.get("stale_hypotheses"):
        lines.append("└─ Stale Hypotheses (dual-hash crystal mismatch):")
        for sh in graph_doc["stale_hypotheses"][:5]:
            lines.append(
                f"   └─ ⚠ {sh['hypothesis_id']} ({sh['figure_id']}) stale against {sh.get('changed_by_figure')}"
            )
    else:
        lines.append(f"└─ Epistemic Ledger: {len(graph_doc.get('claim_ledger') or [])} hypotheses tracked, 0 stale")
    return "\n".join(lines)


def read_semantic_graph(
    project_or_graph: str | Path | dict[str, Any],
    mode: str | None = None,
    node_id: str | None = None,
    source_id: str | None = None,
    target_id: str | None = None,
    query: str | None = None,
    hops: int = 1,
    limit: int = 40,
    refresh: bool = False,
) -> dict[str, Any]:
    """Single progressive-disclosure query interface (`overview` | `node` | `bridge` | `search`) for MCP, CLI & Live UI."""
    if isinstance(project_or_graph, dict) and project_or_graph.get("format") == "gloss-semantic-graph":
        g = project_or_graph
    else:
        pdir = _resolve_project_dir_from_target(project_or_graph)
        g = build_semantic_graph(pdir, write_cache=True, refresh=refresh)

    eff_mode = (mode or "").strip().lower()
    if not eff_mode:
        if query:
            eff_mode = "search"
        elif source_id and target_id:
            eff_mode = "bridge"
        elif node_id:
            eff_mode = "node"
        else:
            eff_mode = "overview"

    nodes = g["nodes"]
    edges = g["edges"]
    out_e, in_e = _build_adj(edges)
    hops = max(1, min(2, int(hops or 1)))
    limit = max(1, min(100, int(limit or 40)))

    if eff_mode == "overview":
        fig_edges = [e for e in edges if e["rel"] in ("derived_from", "expands_to", "shares_domain")]
        figs = [nodes[f"fig:{fid}"] for fid in g.get("narrative_order") or [] if f"fig:{fid}" in nodes]
        return {
            "ok": True,
            "gate_status": "WARN" if g["stale_hypotheses"] else "PASS",
            "mode": "overview",
            "schema_version": g["schema_version"],
            "stats": g["stats"],
            "narrative_order": g["narrative_order"],
            "figures": figs,
            "figure_edges": fig_edges[:limit],
            "top_variable_bridges": g["variable_bridges"][:8],
            "sign_flip_alerts": g["sign_flip_alerts"][:8],
            "stale_hypotheses": g["stale_hypotheses"][:8],
            "resource_links": [
                {"uri": f"gloss://figure/{f['figure_id']}/bundle", "name": f["figure_id"], "mimeType": "application/json"}
                for f in figs
            ],
            "tree_text": _format_overview_tree(g),
        }

    if eff_mode == "search":
        hits = search_semantic_graph(g, query or "", limit=limit)
        tree_lines = [f"[Search '{query}'] {len(hits)} hits"]
        for h in hits[:15]:
            tree_lines.append(f"├─ [{h['kind']}] {h['node_id']} ({h['label']}) score={h['score']}")
        return {
            "ok": True,
            "gate_status": "PASS" if hits else "WARN",
            "mode": "search",
            "query": query,
            "n_hits": len(hits),
            "hits": hits,
            "tree_text": "\n".join(tree_lines),
        }

    lookup = [node_id] if eff_mode == "node" else ([source_id, target_id] if eff_mode == "bridge" else [])
    for raw in lookup:
        candidates = _ledger_matches(nodes, str(raw or ""))
        if len(candidates) > 1:
            return {
                "ok": False, "gate_status": "FAIL", "mode": eff_mode, "error_code": "AMBIGUOUS_RECORD",
                "error": f"Ambiguous record: {raw}", "candidates": candidates,
                "retry_guidance": "Select a fully qualified node ID from candidates.",
                "tree_text": f"[Ambiguous record] {raw}\n" + "\n".join(candidates),
            }

    if eff_mode == "node":
        resolved = _resolve_fuzzy_node_id(g, str(node_id or ""))
        if not resolved:
            return {
                "ok": False,
                "gate_status": "WARN",
                "mode": "node",
                "error": f"Node not found: {node_id}",
                "tree_text": f"[Node Not Found] {node_id}",
            }
        # BFS up to `hops`
        visited: dict[str, int] = {resolved: 0}
        q: deque[str] = deque([resolved])
        sub_edges: list[dict[str, Any]] = []
        seen_se: set[tuple[str, str, str]] = set()
        while q:
            cur = q.popleft()
            d = visited[cur]
            if d >= hops:
                continue
            cand_edges = sorted(
                out_e.get(cur, []) + in_e.get(cur, []),
                key=lambda x: -float(x.get("weight", 0.0)),
            )
            for e in cand_edges[:limit]:
                ek = (e["source"], e["target"], e["rel"])
                if ek not in seen_se:
                    seen_se.add(ek)
                    sub_edges.append(e)
                nxt = e["target"] if e["source"] == cur else e["source"]
                if nxt not in visited:
                    visited[nxt] = d + 1
                    q.append(nxt)

        sub_nodes = {nid: nodes[nid] for nid in visited if nid in nodes}
        tree_lines = [f"[Node] {resolved} ({nodes[resolved].get('kind')}) · {len(sub_edges)} edges ({hops}-hop)"]
        for e in sub_edges[:25]:
            arrow = "─▶" if e["source"] == resolved else "◀─"
            other = e["target"] if e["source"] == resolved else e["source"]
            tree_lines.append(f"├─[{e['rel']} w={e['weight']} basis={e['basis']}]{arrow} {other}")
        return {
            "ok": True,
            "gate_status": "PASS",
            "mode": "node",
            "node_id": resolved,
            "hops": hops,
            "node": nodes[resolved],
            "neighbors": sub_nodes,
            "edges": sub_edges[:limit],
            "tree_text": "\n".join(tree_lines),
        }

    if eff_mode == "bridge":
        src = _resolve_fuzzy_node_id(g, str(source_id or ""))
        dst = _resolve_fuzzy_node_id(g, str(target_id or ""))
        if not src or not dst:
            return {
                "ok": False,
                "gate_status": "WARN",
                "mode": "bridge",
                "error": f"Could not resolve source ({source_id}) or target ({target_id})",
                "tree_text": f"[Bridge Not Found] {source_id} <-> {target_id}",
            }
        # Direct edges + 2-hop shared intermediaries + matching variable bridges
        direct = [
            e
            for e in edges
            if (e["source"] == src and e["target"] == dst) or (e["source"] == dst and e["target"] == src)
        ]
        # Shortest path up to 3 hops via BFS
        parent_map: dict[str, tuple[str, dict[str, Any]]] = {}
        bfs_q: deque[str] = deque([src])
        seen_b: set[str] = {src}
        found_path = False
        while bfs_q and not found_path:
            cur = bfs_q.popleft()
            for e in out_e.get(cur, []) + in_e.get(cur, []):
                nxt = e["target"] if e["source"] == cur else e["source"]
                if nxt not in seen_b:
                    seen_b.add(nxt)
                    parent_map[nxt] = (cur, e)
                    if nxt == dst:
                        found_path = True
                        break
                    if len(seen_b) < 2500:
                        bfs_q.append(nxt)
        path_edges: list[dict[str, Any]] = []
        if found_path:
            cur = dst
            while cur != src and cur in parent_map:
                prev_n, pe = parent_map[cur]
                path_edges.append(pe)
                cur = prev_n
            path_edges.reverse()

        # Filter variable bridges connecting src & dst if figures
        src_fig = nodes[src].get("figure_id")
        dst_fig = nodes[dst].get("figure_id")
        matching_vbridges = [
            vb
            for vb in g["variable_bridges"]
            if {vb["fig_a"], vb["fig_b"]} == {src_fig, dst_fig}
        ] if (src_fig and dst_fig) else []

        tree_lines = [f"[Bridge] {src} ↔ {dst} (direct={len(direct)}, path_hops={len(path_edges)}, var_bridges={len(matching_vbridges)})"]
        for e in direct[:8]:
            tree_lines.append(f"├─ direct [{e['rel']} w={e['weight']} basis={e['basis']}]: {(e.get('meta') or {}).get('explanation', '')}")
        for vb in matching_vbridges[:5]:
            tree_lines.append(
                f"├─ var_bridge {vb['label_a']} ↔ {vb['label_b']}: n={vb['n_shared']}, ρ={vb['spearman_rho']}, sign_flips={vb['n_sign_flips']}"
            )
        return {
            "ok": True,
            "gate_status": "PASS" if (direct or path_edges or matching_vbridges) else "WARN",
            "mode": "bridge",
            "source_id": src,
            "target_id": dst,
            "direct_edges": direct,
            "shortest_path": path_edges,
            "variable_bridges": matching_vbridges,
            "tree_text": "\n".join(tree_lines),
        }

    return {
        "ok": False,
        "gate_status": "FAIL",
        "error": f"Unknown mode: {eff_mode}. Use overview | node | bridge | search.",
    }


def build_graph_digest(
    project_dir: str | Path,
    max_tokens: int = 350,
    refresh: bool = False,
) -> dict[str, Any]:
    """Build a compact <=350-token `<gloss_graph_digest>` situational card for SessionStart hooks & Rho docking."""
    g = build_semantic_graph(_resolve_project_dir_from_target(project_dir), write_cache=True, refresh=refresh)
    st = g["stats"]
    nodes = g["nodes"]
    fig_edges = [e for e in g["edges"] if e["rel"] in ("derived_from", "expands_to", "shares_domain")]
    fig_edges.sort(key=lambda x: -float(x.get("weight", 0)))

    lines = [
        "<gloss_graph_digest>",
        f"project: {Path(g['project_dir']).name} | figures={st['n_figures']} | entities={st['n_entities']} | vars={st['n_variables']}",
        "narrative_flow: " + " -> ".join(g.get("narrative_order") or []),
    ]
    if fig_edges:
        rel_strs = [
            f"{e['source'].replace('fig:', '')}--[{e['rel']}:{e['weight']}]->{e['target'].replace('fig:', '')}"
            for e in fig_edges[:5]
        ]
        lines.append("figure_links: " + "; ".join(rel_strs))
    if g["sign_flip_alerts"]:
        sf_strs = [
            f"{s['entity_key']}({s['fig_a']}.{s['var_a']}={s['value_a']:+.3g} vs {s['fig_b']}.{s['var_b']}={s['value_b']:+.3g})"
            for s in g["sign_flip_alerts"][:4]
        ]
        lines.append("sign_flip_alerts: " + "; ".join(sf_strs))
    drops = [
        f"{fid}(drops={nodes[f'fig:{fid}']['n_drops']})"
        for fid in g.get("narrative_order") or []
        if f"fig:{fid}" in nodes and nodes[f"fig:{fid}"].get("n_drops", 0) > 0
    ]
    if drops:
        lines.append("silent_drop_figures: " + ", ".join(drops))
    if g["stale_hypotheses"]:
        st_strs = [f"{h['hypothesis_id']}({h['figure_id']}->{h.get('changed_by_figure')})" for h in g["stale_hypotheses"][:4]]
        lines.append("stale_hypotheses: " + "; ".join(st_strs))
    unmeas = [c["hypothesis_id"] for c in g["claim_ledger"] if c.get("verdict") in ("unmeasured", "pending_check")]
    if unmeas:
        lines.append("unmeasured_hypotheses: " + ", ".join(unmeas[:6]))
    lines.append("next_tool: gloss_graph_read(mode='node'|'bridge'|'search')")
    lines.append("</gloss_graph_digest>")

    # Respect max_tokens budget (~3.6 chars/token conservative heuristic for mixed EN/ZH)
    max_chars = max(240, int(max_tokens * 3.6))
    digest_text = "\n".join(lines)
    if len(digest_text) > max_chars:
        trimmed = lines[:1]
        total = len(lines[0]) + len(lines[-1]) + 2
        for ln in lines[1:-1]:
            if total + len(ln) + 1 <= max_chars:
                trimmed.append(ln)
                total += len(ln) + 1
        trimmed.append("</gloss_graph_digest>")
        digest_text = "\n".join(trimmed)

    est_tokens = max(1, math.ceil(len(digest_text) / 3.6))
    return {
        "ok": True,
        "gate_status": "PASS",
        "estimated_tokens": est_tokens,
        "max_tokens": max_tokens,
        "digest": digest_text,
        "stats": st,
    }


def export_compact_canvas_graph(graph_doc: dict[str, Any]) -> dict[str, Any]:
    """Serialize a lean, zero-backend Canvas payload (`envelope['semantic_graph']`) sharing exact backend IDs & edges."""
    nodes = graph_doc.get("nodes") or {}
    edges = graph_doc.get("edges") or []

    # Compact per-figure relations
    fig_relations: list[dict[str, Any]] = []
    # Compact entity neighborhoods: co-clustered siblings, network neighbors, set memberships
    entity_neighbors: dict[str, list[dict[str, Any]]] = defaultdict(list)
    entity_aliases: dict[str, str] = {}
    entity_meta: dict[str, dict[str, Any]] = {}

    for nid, n in nodes.items():
        if n.get("kind") == "entity":
            cid = n["canonical_id"]
            entity_meta[cid] = {
                "node_id": nid,
                "role": n["canonical_role"],
                "gamma": n["gamma"],
                "specificity": n["specificity_weight"],
                "direct": n["figures_direct"],
                "embedded": n["figures_embedded"],
                "dropped": n["figures_dropped"],
            }
            for al in n.get("aliases") or []:
                entity_aliases[al] = cid

    # Keep the old term-wide summary for discovery. Exact drill-down uses
    # the scoped set ID and does not depend on the capped reverse preview.
    sets_by_id: dict[str, dict[str, Any]] = {}
    set_to_members: dict[str, list[str]] = defaultdict(list)
    member_to_sets: dict[str, list[dict[str, Any]]] = defaultdict(list)

    for e in edges:
        rel = e["rel"]
        if rel in ("derived_from", "expands_to", "shares_domain"):
            fig_relations.append(
                {
                    "source": e["source"].replace("fig:", ""),
                    "target": e["target"].replace("fig:", ""),
                    "rel": rel,
                    "basis": e["basis"],
                    "weight": e["weight"],
                    "meta": e.get("meta") or {},
                }
            )
        elif rel in ("co_clustered_with", "connects_to"):
            na = nodes.get(e["source"])
            nb = nodes.get(e["target"])
            if na and nb and na.get("kind") == "entity" and nb.get("kind") == "entity":
                ca, cb = na["canonical_id"], nb["canonical_id"]
                entity_neighbors[ca].append(
                    {"entity": cb, "rel": rel, "basis": e["basis"], "weight": e["weight"], "figure_id": (e.get("meta") or {}).get("figure_id")}
                )
                entity_neighbors[cb].append(
                    {"entity": ca, "rel": rel, "basis": e["basis"], "weight": e["weight"], "figure_id": (e.get("meta") or {}).get("figure_id")}
                )
        elif rel == "contains_member":
            sn = nodes.get(e["source"])
            en = nodes.get(e["target"])
            if sn and en and sn.get("kind") == "group_set" and en.get("kind") == "entity":
                slbl = sn.get("label") or ""
                glbl = en["canonical_id"]
                if sn["id"] not in sets_by_id:
                    sets_by_id[sn["id"]] = {
                        "label": slbl, "figure_id": sn.get("figure_id"), "condition": sn.get("condition"),
                        "table_id": sn.get("table_id"), "row_id": sn.get("row_id"), "column": sn.get("column"),
                        "members": [],
                    }
                sets_by_id[sn["id"]]["members"].append(glbl)
                if slbl and glbl not in set_to_members[slbl]:
                    set_to_members[slbl].append(glbl)
                member_to_sets[glbl].append(
                    {
                        "set_id": sn["id"], "set_label": slbl, "figure_id": sn.get("figure_id"),
                        "condition": sn.get("condition"), "basis": e["basis"],
                    }
                )

    # Cap per-entity neighbor list cleanly for lean HTML payload
    trimmed_neighbors = {}
    for k, lst in entity_neighbors.items():
        lst.sort(key=lambda x: -float(x.get("weight", 0)))
        seen_n: set[tuple[str, str]] = set()
        dedup_n = []
        for it in lst:
            nk = (it["entity"], it["rel"])
            if nk in seen_n:
                continue
            seen_n.add(nk)
            dedup_n.append(it)
            if len(dedup_n) >= 12:
                break
        trimmed_neighbors[k] = dedup_n

    variables_by_fig: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for n in nodes.values():
        if n.get("kind") == "variable":
            variables_by_fig[n["figure_id"]].append(
                {
                    "id": n["id"],
                    "column": n["column"],
                    "label": n["label"],
                    "aesthetic": n["aesthetic"],
                    "min": n["min"],
                    "median": n["median"],
                    "max": n["max"],
                    "outliers": (n.get("outliers") or [])[:5],
                }
            )

    return {
        "schema_version": graph_doc["schema_version"],
        "stats": graph_doc["stats"],
        "narrative_order": graph_doc.get("narrative_order") or [],
        "figure_relations": fig_relations,
        "entity_meta": entity_meta,
        "entity_aliases": entity_aliases,
        "entity_neighbors": trimmed_neighbors,
        "sets_by_id": sets_by_id,
        "set_to_members": dict(set_to_members),
        "member_to_sets": {k: v[:8] for k, v in member_to_sets.items()},
        "variables_by_fig": dict(variables_by_fig),
        "variable_bridges": (graph_doc.get("variable_bridges") or [])[:24],
        "sign_flip_alerts": (graph_doc.get("sign_flip_alerts") or [])[:16],
        "claim_ledger": graph_doc.get("claim_ledger") or [],
        "stale_hypotheses": graph_doc.get("stale_hypotheses") or [],
    }
