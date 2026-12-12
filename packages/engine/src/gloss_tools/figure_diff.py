"""Figure Diff & Manuscript Revision Checklist Engine (T06–T07 / §4).

Compares an old `.gloss` crystal and a new `.gloss` crystal (read-only by default) across:
- Cryptographic integrity & explicit parent-child lineage confirmation
- Entity alignment by `(entity_role, name, value)` (row-order invariant, homonym safe)
- Member additions, removals (with data_funnel disclosure verification), and equal-N replacements
- Per-entity value changes, layer drop/OOB/NA tracking, duplicate semantic keys, scale/unit/param changes
- Dual-version claim evaluation with comparability checks & Markdown/text manuscript sentence anchoring
- Structured, deterministic revision checklist (`MUST_UPDATE`, `PREEXISTING_ISSUE`, `STILL_HOLDS`, `NEEDS_REVIEW`)
  plus coverage gaps for unbound manuscript claims.
"""

from __future__ import annotations

from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import re
from typing import Any

from .audit import audit_bundle, evaluate_claims
from .bundle import GlossBundle, load_bundle, parse_float, sha256_bytes
from .lineage import diff_lineage
from .receipts import aggregate_checks, make_check
from .workspace import init_workspace, read_workspace

DIFF_RULES_VERSION = "1.0.0"

_CAUSAL_PATTERNS = re.compile(
    r"(导致|引起|造成|驱动|决定|归因于|\bcauses?\b|\bcaused\s+by\b|\bleads?\s+to\b|\bdriven\s+by\b|\bresults?\s+in\b)",
    re.IGNORECASE,
)
_QUANT_SENTENCE_RE = re.compile(
    r"(\bn\s*=\s*\d+|\d+(?:\.\d+)?\s*%|\d+\s*(?:家|例|个|名|组|样本|门店|患者|细胞)|\b(?:mean|median|sd|se|iqr|p\s*[<=>])\b|均值|中位数|标准差|标准误)",
    re.IGNORECASE,
)


def _now_utc() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _norm_text(s: str) -> str:
    return " ".join(str(s or "").split()).strip()


def _text_sha256(s: str) -> str:
    return "sha256:" + hashlib.sha256(_norm_text(s).encode("utf-8")).hexdigest()


def _extract_entity_table_records(
    b: GlossBundle,
) -> tuple[dict[str, dict[str, dict[str, Any]]], dict[str, set[str]]]:
    """Build `(records_by_namespace, value_to_namespaces)` keyed by `(role::name)` -> `{entity_val: row_dict}`."""
    records: dict[str, dict[str, dict[str, Any]]] = {}
    val_to_ns: dict[str, set[str]] = {}

    for ent in b.asset_map.get("entities") or []:
        role = str(ent.get("entity_role") or "entity")
        name = str(ent.get("name") or role)
        ns = f"{role}::{name}"
        ns_map = records.setdefault(ns, {})
        for bind in ent.get("bindings") or []:
            tid = str(bind.get("table_id") or "")
            axis = str(bind.get("axis") or "row")
            col = str(bind.get("column") or "")
            if not tid:
                continue
            if axis == "row" and col:
                loaded = b.load_table(tid)
                if not loaded:
                    continue
                _, rows = loaded
                for r in rows:
                    v = str(r.get(col) or "").strip()
                    if not v or v == "NA":
                        continue
                    val_to_ns.setdefault(v, set()).add(ns)
                    row_clean = {k: val for k, val in r.items() if k != "_row_id"}
                    if v not in ns_map:
                        ns_map[v] = {"table_id": tid, "column": col, "rows": [row_clean]}
                    else:
                        ns_map[v]["rows"].append(row_clean)
            elif axis == "col":
                for cname in b.matrix_colnames(tid):
                    val_to_ns.setdefault(cname, set()).add(ns)
                    ns_map.setdefault(cname, {"table_id": tid, "column": "_colname", "rows": [{"_col": cname}]})
    return records, val_to_ns


def _compare_entities_and_values(old_b: GlossBundle, new_b: GlossBundle) -> dict[str, Any]:
    """Row-order-invariant entity & value alignment partitioned by `(entity_role, name)` namespace (D1)."""
    old_recs, old_v2ns = _extract_entity_table_records(old_b)
    new_recs, new_v2ns = _extract_entity_table_records(new_b)

    # Detect homonym entities (same string ID appearing across multiple distinct role::name namespaces)
    homonym_warnings: list[dict[str, Any]] = []
    all_vals = sorted(set(old_v2ns.keys()) | set(new_v2ns.keys()))
    for v in all_vals:
        nss = sorted(old_v2ns.get(v, set()) | new_v2ns.get(v, set()))
        if len(nss) > 1:
            homonym_warnings.append({"entity_value": v, "namespaces": nss})

    new_funnel = (new_b.asset_map.get("ir") or {}).get("data_funnel") or {}
    funnel_excl_set = {str(x).strip() for x in (new_funnel.get("excluded_entities_sample") or []) if str(x).strip()}
    funnel_has_count = int(new_funnel.get("n_upstream_excluded") or 0) > 0

    entity_alignment: list[dict[str, Any]] = []
    value_changes: list[dict[str, Any]] = []

    all_ns = sorted(set(old_recs.keys()) | set(new_recs.keys()))
    for ns in all_ns:
        om = old_recs.get(ns, {})
        nm = new_recs.get(ns, {})
        o_keys = set(om.keys())
        n_keys = set(nm.keys())
        added = sorted(n_keys - o_keys)
        removed = sorted(o_keys - n_keys)
        retained = sorted(o_keys & n_keys)

        disclosed_removed = [e for e in removed if e in funnel_excl_set]
        undisclosed_removed = [e for e in removed if e not in funnel_excl_set]

        # Compare non-internal columns for retained entities (only when 1:1 unique row per entity key)
        ns_val_changes = 0
        for eid in retained:
            o_rows = om[eid]["rows"]
            n_rows = nm[eid]["rows"]
            if len(o_rows) != 1 or len(n_rows) != 1:
                continue
            orow, nrow = o_rows[0], n_rows[0]
            shared_cols = sorted(set(orow.keys()) & set(nrow.keys()))
            for col in shared_cols:
                ov_s = str(orow.get(col) or "").strip()
                nv_s = str(nrow.get(col) or "").strip()
                if ov_s == nv_s:
                    continue
                of = parse_float(ov_s)
                nf = parse_float(nv_s)
                if of is not None and nf is not None:
                    if abs(of - nf) <= 1e-12:
                        continue
                    diff_val: float | None = round(nf - of, 6)
                else:
                    diff_val = None
                ns_val_changes += 1
                value_changes.append(
                    {
                        "namespace": ns,
                        "entity_id": eid,
                        "column": col,
                        "old_value": of if of is not None else ov_s,
                        "new_value": nf if nf is not None else nv_s,
                        "delta": diff_val,
                    }
                )

        entity_alignment.append(
            {
                "namespace": ns,
                "old_n": len(o_keys),
                "new_n": len(n_keys),
                "retained_n": len(retained),
                "added_n": len(added),
                "removed_n": len(removed),
                "equal_n_replacement": bool(len(o_keys) == len(n_keys) and (added or removed)),
                "added_entities": added[:50],
                "removed_entities": removed[:50],
                "disclosed_removed_entities": disclosed_removed[:50],
                "undisclosed_removed_entities": undisclosed_removed[:50],
                "funnel_coverage_verified": bool((not removed) or (not undisclosed_removed)),
                "funnel_has_count_only": bool(removed and undisclosed_removed and funnel_has_count),
                "n_value_changes": ns_val_changes,
            }
        )

    return {
        "entity_alignment": entity_alignment,
        "value_changes": value_changes,
        "n_value_changes": len(value_changes),
        "homonym_warnings": homonym_warnings,
    }


def _compare_layers_scales_and_drops(old_b: GlossBundle, new_b: GlossBundle) -> dict[str, Any]:
    """Compare layers (preserving duplicate semantic keys!), drops, scales, units, and visual-only styling changes."""
    old_ir = old_b.asset_map.get("ir") or {}
    new_ir = new_b.asset_map.get("ir") or {}

    def _group_layers(ir: dict[str, Any]) -> dict[str, list[dict[str, Any]]]:
        grouped: dict[str, list[dict[str, Any]]] = {}
        for lyr in ir.get("layers") or []:
            sk = str(lyr.get("semantic_key") or f"L{lyr.get('layer_id')}")
            grouped.setdefault(sk, []).append(lyr)
        return grouped

    o_grp = _group_layers(old_ir)
    n_grp = _group_layers(new_ir)

    dup_old = sorted(k for k, v in o_grp.items() if len(v) > 1)
    dup_new = sorted(k for k, v in n_grp.items() if len(v) > 1)
    duplicate_semantic_keys = sorted(set(dup_old) | set(dup_new))

    added_keys = sorted(set(n_grp.keys()) - set(o_grp.keys()))
    removed_keys = sorted(set(o_grp.keys()) - set(n_grp.keys()))

    param_changes: list[dict[str, Any]] = []
    drop_changes: list[dict[str, Any]] = []
    visual_only_changes: list[dict[str, Any]] = []

    _VISUAL_ONLY_PARAM_KEYS = {"colour", "color", "fill", "alpha", "size", "linewidth", "linetype", "shape", "stroke"}

    for sk in sorted(set(o_grp.keys()) & set(n_grp.keys())):
        ol_list = o_grp[sk]
        nl_list = n_grp[sk]
        for occ_idx in range(max(len(ol_list), len(nl_list))):
            if occ_idx >= len(ol_list) or occ_idx >= len(nl_list):
                param_changes.append(
                    {
                        "semantic_key": sk,
                        "occurrence": occ_idx,
                        "kind": "layer_multiplicity_changed",
                        "old_count": len(ol_list),
                        "new_count": len(nl_list),
                    }
                )
                continue
            ol, nl = ol_list[occ_idx], nl_list[occ_idx]
            op = ol.get("params") or {}
            np_ = nl.get("params") or {}
            if op != np_:
                changed_keys = {k for k in (set(op.keys()) | set(np_.keys())) if op.get(k) != np_.get(k)}
                if changed_keys and changed_keys.issubset(_VISUAL_ONLY_PARAM_KEYS):
                    visual_only_changes.append(
                        {"kind": "layer_style_param", "semantic_key": sk, "occurrence": occ_idx, "changed_keys": sorted(changed_keys)}
                    )
                else:
                    param_changes.append(
                        {
                            "semantic_key": sk,
                            "occurrence": occ_idx,
                            "changed_keys": sorted(changed_keys),
                            "old_params": op,
                            "new_params": np_,
                        }
                    )

            # Row accounting / OOB / NA drop comparison
            oa = ol.get("row_accounting") or {}
            na = nl.get("row_accounting") or {}
            o_drids = [int(x) for x in (oa.get("dropped_raw_row_ids") or []) if str(x).isdigit()]
            n_drids = [int(x) for x in (na.get("dropped_raw_row_ids") or []) if str(x).isdigit()]
            o_rtid = ol.get("raw_table")
            n_rtid = nl.get("raw_table")
            o_dents = sorted(
                {v for info in (old_b.resolve_entities_for_rows({o_rtid: set(o_drids)}) if (o_rtid and o_drids) else {}).values() for v in (info.get("values") or [])}
            )
            n_dents = sorted(
                {v for info in (new_b.resolve_entities_for_rows({n_rtid: set(n_drids)}) if (n_rtid and n_drids) else {}).values() for v in (info.get("values") or [])}
            )
            if o_dents or n_dents or oa.get("n_dropped_oob") != na.get("n_dropped_oob") or oa.get("n_dropped_na") != na.get("n_dropped_na"):
                o_set, n_set = set(o_dents), set(n_dents)
                drop_changes.append(
                    {
                        "semantic_key": sk,
                        "occurrence": occ_idx,
                        "old_n_raw": oa.get("n_raw"),
                        "new_n_raw": na.get("n_raw"),
                        "old_n_rendered": oa.get("n_built"),
                        "new_n_rendered": na.get("n_built"),
                        "old_n_dropped_oob": int(oa.get("n_dropped_oob") or 0),
                        "new_n_dropped_oob": int(na.get("n_dropped_oob") or 0),
                        "old_n_dropped_na": int(oa.get("n_dropped_na") or 0),
                        "new_n_dropped_na": int(na.get("n_dropped_na") or 0),
                        "persisting_dropped_entities": sorted(o_set & n_set),
                        "resolved_dropped_entities": sorted(o_set - n_set),
                        "newly_dropped_entities": sorted(n_set - o_set),
                    }
                )

    # Compare scales (distinguishing palette/color-only changes from transform/unit/limits changes!)
    o_scales = {str(s.get("scale_id") or ",".join(s.get("aesthetics") or [])): s for s in (old_ir.get("scales") or [])}
    n_scales = {str(s.get("scale_id") or ",".join(s.get("aesthetics") or [])): s for s in (new_ir.get("scales") or [])}
    scale_or_unit_changes: list[dict[str, Any]] = []

    for sid in sorted(set(o_scales.keys()) & set(n_scales.keys())):
        os_, ns_ = o_scales[sid], n_scales[sid]
        aesthetics = set(os_.get("aesthetics") or []) | set(ns_.get("aesthetics") or [])
        substantive_diffs: dict[str, Any] = {}
        for fld in ("trans", "units", "limits", "type"):
            if os_.get(fld) != ns_.get(fld):
                substantive_diffs[fld] = {"old": os_.get(fld), "new": ns_.get(fld)}
        if substantive_diffs:
            scale_or_unit_changes.append({"scale_id": sid, "aesthetics": sorted(aesthetics), "changes": substantive_diffs})
        else:
            # Check if only colour/fill mapping changed -> visual_only!
            o_map = os_.get("mapping") or os_.get("map")
            n_map = ns_.get("mapping") or ns_.get("map")
            if o_map != n_map and aesthetics.issubset({"colour", "color", "fill", "shape", "linetype"}):
                visual_only_changes.append({"kind": "scale_palette_remap", "scale_id": sid, "aesthetics": sorted(aesthetics)})

    return {
        "added_semantic_keys": added_keys,
        "removed_semantic_keys": removed_keys,
        "duplicate_semantic_keys": duplicate_semantic_keys,
        "param_changes": param_changes,
        "drop_changes": drop_changes,
        "scale_or_unit_changes": scale_or_unit_changes,
        "visual_only_changes": visual_only_changes,
    }


def _parse_manuscript_sentences(paths: list[Path]) -> tuple[list[dict[str, Any]], dict[str, str]]:
    """Parse Markdown / plain text manuscript files into section-tagged sentences with line ranges & fingerprints."""
    sentences: list[dict[str, Any]] = []
    file_hashes: dict[str, str] = {}

    for p in paths:
        raw = p.read_bytes()
        rel_name = p.name
        file_hashes[str(p)] = "sha256:" + sha256_bytes(raw)
        text = raw.decode("utf-8", errors="replace")
        cur_section = "Document"
        for lineno, raw_line in enumerate(text.splitlines(), start=1):
            stripped = raw_line.strip()
            if not stripped:
                continue
            hm = re.match(r"^(#{1,6})\s+(.+)$", stripped)
            if hm:
                cur_section = hm.group(2).strip()
                continue
            # Split line into sentences keeping CJK/EN punctuation
            parts = [seg.strip() for seg in re.split(r"(?<=[。！？!?\.])\s+|(?<=[。！？])", stripped) if seg.strip()]
            for seg in parts:
                sentences.append(
                    {
                        "file": rel_name,
                        "path": str(p),
                        "section": cur_section,
                        "line_start": lineno,
                        "line_end": lineno,
                        "text": seg,
                        "norm_text": _norm_text(seg),
                        "text_sha256": _text_sha256(seg),
                    }
                )
    return sentences, file_hashes


def _locate_claim_anchor(
    cl: dict[str, Any],
    sentences: list[dict[str, Any]],
    has_manuscript: bool,
) -> dict[str, Any]:
    """Resolve a claim's manuscript anchor, handling unique matches, repeated sentences, text changes, and missing anchors."""
    anchor = dict(cl.get("anchor") or {})
    quote = str(anchor.get("quote") or cl.get("statement") or "").strip()
    norm_q = _norm_text(quote)
    req_file = str(anchor.get("file") or "").strip()
    req_section = str(anchor.get("section") or "").strip()
    expected_fp = anchor.get("text_sha256")

    if not has_manuscript:
        return {
            "status": "NO_MANUSCRIPT",
            "file": req_file or None,
            "section": req_section or None,
            "quote": quote,
            "text_sha256": expected_fp or (_text_sha256(quote) if quote else None),
            "locations": [],
        }

    if not norm_q:
        return {
            "status": "NO_QUOTE",
            "file": req_file or None,
            "section": req_section or None,
            "quote": "",
            "text_sha256": None,
            "locations": [],
        }

    # Filter candidate sentences by requested file/section if provided
    cands = sentences
    if req_file:
        cands_f = [s for s in cands if s["file"] == Path(req_file).name or s["path"].endswith(req_file)]
        if cands_f:
            cands = cands_f
    if req_section:
        cands_s = [s for s in cands if req_section.lower() in s["section"].lower()]
    else:
        cands_s = cands

    # Exact or substring match on normalized sentence text
    hits = [s for s in cands_s if norm_q == s["norm_text"] or norm_q in s["norm_text"]]
    # If restricted by section and no hit, widen across file to detect moved/edited sentence
    widened = False
    if not hits and req_section:
        hits = [s for s in cands if norm_q == s["norm_text"] or norm_q in s["norm_text"]]
        widened = bool(hits)

    locs = [
        {
            "file": h["file"],
            "section": h["section"],
            "line_start": h["line_start"],
            "line_end": h["line_end"],
            "excerpt": h["text"],
            "text_sha256": h["text_sha256"],
        }
        for h in hits
    ]

    if not locs:
        return {
            "status": "NOT_FOUND" if anchor else "UNANCHORED_IN_MANUSCRIPT",
            "file": req_file or None,
            "section": req_section or None,
            "quote": quote,
            "expected_text_sha256": expected_fp,
            "locations": [],
        }

    if len(locs) > 1:
        return {
            "status": "MULTIPLE_MATCHES",
            "file": locs[0]["file"],
            "section": locs[0]["section"],
            "quote": quote,
            "text_sha256": locs[0]["text_sha256"],
            "locations": locs,
        }

    loc0 = locs[0]
    if expected_fp and expected_fp != loc0["text_sha256"]:
        return {
            "status": "TEXT_CHANGED",
            "file": loc0["file"],
            "section": loc0["section"],
            "line_start": loc0["line_start"],
            "quote": quote,
            "expected_text_sha256": expected_fp,
            "observed_text_sha256": loc0["text_sha256"],
            "locations": locs,
        }

    return {
        "status": "MATCHED_DIFFERENT_SECTION" if widened else "MATCHED",
        "file": loc0["file"],
        "section": loc0["section"],
        "line_start": loc0["line_start"],
        "line_end": loc0["line_end"],
        "quote": quote,
        "text_sha256": loc0["text_sha256"],
        "locations": locs,
    }


def _render_revision_markdown(report: dict[str, Any]) -> str:
    """Render concise author-readable revision checklist Markdown matching docs/upgrade-plan.md §1."""
    lines = [
        "# Figure Diff 论文修订核查清单",
        "",
        f"- **旧图**：`{report['old_figure_id']}` (`{report['old_capture_id'][:24]}…`)",
        f"- **新图**：`{report['new_figure_id']}` (`{report['new_capture_id'][:24]}…`)",
        f"- **谱系状态**：`{report['lineage_status']}` | **允许自动迁移**：`{report['auto_migration_allowed']}`",
        f"- **原稿核对**：`{'已定位原稿' if report['manuscript_checked'] else '未提供原稿（仅图级差异）'}`",
        "",
    ]

    items = report.get("revision_items") or []
    if items:
        lines.extend(
            [
                "| 状态 | 原句与位置 | 旧图 → 新图 | 建议动作与证据 |",
                "|---|---|---|---|",
            ]
        )
        badge_map = {
            "MUST_UPDATE": "本次需改",
            "PREEXISTING_ISSUE": "原有问题",
            "STILL_HOLDS": "仍成立",
            "NEEDS_REVIEW": "待复核",
        }
        for it in items:
            st_lbl = badge_map.get(it["action"], it["action"])
            stmt = str(it.get("statement") or it["claim_id"]).replace("|", "\\|")
            locs = (it.get("anchor") or {}).get("locations") or []
            loc_str = (
                "；".join(f"{l['file']} §{l['section']} L{l['line_start']}" for l in locs[:3])
                if locs
                else (str((it.get("anchor") or {}).get("section") or "未定位原稿"))
            )
            ev = it.get("evidence_diff") or {}
            old_v = ev.get("old_observed")
            new_v = ev.get("new_observed")
            trans = f"{old_v} → {new_v}" if (old_v is not None or new_v is not None) else "图中无法定量判定"
            adv = str(it.get("advice") or "").replace("|", "\\|")
            lines.append(f"| **{st_lbl}** | {stmt}（{loc_str}） | `{trans}` | {adv} |")
        lines.append("")

    cov = report.get("coverage_gaps") or {}
    if cov.get("unbound_manuscript_sentences"):
        lines.append(f"## 未核查范围（覆盖缺口：{cov.get('checked_claims', 0)}/{cov.get('total_claims', 0)} 声明已检，另有 {len(cov['unbound_manuscript_sentences'])} 条未绑定原稿句子）")
        lines.append("")
        for s in cov["unbound_manuscript_sentences"][:15]:
            lines.append(f"- `{s['file']} §{s['section']} L{s['line_start']}`: {s['text']}")
        lines.append("")
    elif not report.get("manuscript_checked"):
        lines.append("> 未提供原稿文件；本报告仅涵盖图级差异与传入声明，不能宣称全文已核对。")
        lines.append("")

    return "\n".join(lines)


def diff_figures(
    old_bundle: GlossBundle | str | Path,
    new_bundle: GlossBundle | str | Path,
    *,
    claims: list[dict[str, Any]] | str | Path | None = None,
    manuscript: str | Path | None = None,
    manuscript_files: list[str | Path] | None = None,
    save: bool = False,
    work_dir: str | Path | None = None,
    revision_id: str | None = None,
) -> dict[str, Any]:
    """Compare old vs new `.gloss` crystals and generate a deterministic, auditable revision checklist (read-only by default)."""
    old_b = old_bundle if isinstance(old_bundle, GlossBundle) else load_bundle(old_bundle)
    new_b = new_bundle if isinstance(new_bundle, GlossBundle) else load_bundle(new_bundle)

    # 1. Verify integrity of both source crystals
    old_aud = audit_bundle(old_b)
    new_aud = audit_bundle(new_b)
    if not old_aud["manifest_integrity"]["valid"] or not new_aud["manifest_integrity"]["valid"]:
        bad_which = []
        if not old_aud["manifest_integrity"]["valid"]:
            bad_which.append("old_bundle")
        if not new_aud["manifest_integrity"]["valid"]:
            bad_which.append("new_bundle")
        return {
            "ok": False,
            "gate_status": "FAIL",
            "written": False,
            "error_code": "ERR_MANIFEST_TAMPERED",
            "summary": f"Integrity verification failed for {', '.join(bad_which)}; refusing to diff tampered bundle(s).",
            "old_integrity": old_aud["manifest_integrity"],
            "new_integrity": new_aud["manifest_integrity"],
        }

    # 2. Check explicit parent-child lineage
    lin = diff_lineage(old_b, new_b)
    if new_b.parent_capture_id == old_b.capture_id:
        lineage_status = "CONFIRMED_CHILD"
        auto_migration_allowed = True
    elif new_b.parent_capture_id:
        lineage_status = "PARENT_MISMATCH"
        auto_migration_allowed = False
    else:
        lineage_status = "UNCONFIRMED_SIDE_BY_SIDE"
        auto_migration_allowed = False

    # 3. Structural alignment: entities, values, layers, drops, scales, visual-only diffs
    ent_cmp = _compare_entities_and_values(old_b, new_b)
    lyr_cmp = _compare_layers_scales_and_drops(old_b, new_b)

    has_substantive_data_change = bool(
        any(e["added_n"] > 0 or e["removed_n"] > 0 or e["n_value_changes"] > 0 for e in ent_cmp["entity_alignment"])
        or lyr_cmp["added_semantic_keys"]
        or lyr_cmp["removed_semantic_keys"]
        or lyr_cmp["param_changes"]
        or lyr_cmp["scale_or_unit_changes"]
        or any(
            d["old_n_rendered"] != d["new_n_rendered"]
            or d["resolved_dropped_entities"]
            or d["newly_dropped_entities"]
            for d in lyr_cmp["drop_changes"]
        )
    )

    # 4. Parse manuscript files (Markdown / plain text)
    ms_paths: list[Path] = []
    if manuscript:
        ms_paths.append(Path(manuscript).resolve())
    if manuscript_files:
        ms_paths.extend(Path(p).resolve() for p in manuscript_files)
    # Deduplicate while preserving order
    ms_paths = list(dict.fromkeys(ms_paths))
    missing_ms = [str(p) for p in ms_paths if not p.is_file()]
    if missing_ms:
        return {
            "ok": False,
            "gate_status": "FAIL",
            "written": False,
            "error_code": "MISSING_MANUSCRIPT_FILE",
            "summary": f"Manuscript file(s) not found: {missing_ms}",
        }
    sentences, ms_fingerprints = _parse_manuscript_sentences(ms_paths)
    has_manuscript = len(ms_paths) > 0

    # 5. Load claims
    claim_list: list[dict[str, Any]] = []
    if claims is not None:
        if isinstance(claims, (str, Path)):
            raw_c = json.loads(Path(claims).read_text(encoding="utf-8"))
            claim_list = raw_c if isinstance(raw_c, list) else list(raw_c.get("claims") or [])
        else:
            claim_list = list(claims)

    claims_sha256 = (
        "sha256:" + sha256_bytes(json.dumps(claim_list, sort_keys=True, ensure_ascii=False).encode("utf-8"))
        if claim_list
        else None
    )

    # Read optional workspace evidence/hypotheses from old & new (for causal / non-executable claim context)
    old_ws = read_workspace(old_b)
    new_ws = read_workspace(new_b)
    available_evidence_ids = sorted(
        {
            str(e.get("evidence_id"))
            for e in ((old_ws.get("evidence") or []) + (new_ws.get("evidence") or []))
            if e.get("evidence_id")
        }
    )

    # Check if any continuous scale unit/transform changed (triggers comparability guard!)
    unit_or_trans_changed = [
        sc
        for sc in lyr_cmp["scale_or_unit_changes"]
        if "units" in (sc.get("changes") or {}) or "trans" in (sc.get("changes") or {})
    ]

    # 6. Evaluate each claim on both bundles & build actionable revision items (§4.3)
    revision_items: list[dict[str, Any]] = []
    matched_sentence_keys: set[tuple[str, int, str]] = set()
    checked_executable_count = 0

    for idx, cl in enumerate(claim_list):
        cid = str(cl.get("id") or f"rev_{idx + 1:02d}")
        stmt = str(cl.get("statement") or "")
        op = str(cl.get("op") or "").lower().strip()
        kind = str(cl.get("kind") or "").lower().strip()

        anchor_info = _locate_claim_anchor(cl, sentences, has_manuscript)
        for loc in anchor_info.get("locations") or []:
            matched_sentence_keys.add((loc["file"], loc["line_start"], loc["excerpt"]))

        # Non-executable / causal / qualitative claim (e.g. "等待时间导致评分下降。")
        is_non_exec = (
            kind in ("causal", "qualitative", "unexecutable", "interpretation")
            or op in ("", "causal", "qualitative", "none")
            or ("expected" not in cl and op not in ("errorbar_kind",))
        )
        if is_non_exec:
            is_causal = kind == "causal" or op == "causal" or bool(_CAUSAL_PATTERNS.search(stmt))
            revision_items.append(
                {
                    "item_id": f"REV-{idx + 1:03d}",
                    "claim_id": cid,
                    "statement": stmt,
                    "action": "NEEDS_REVIEW",
                    "reason_code": "CAUSAL_CLAIM_NOT_DECIDABLE_FROM_FIGURE" if is_causal else "NON_EXECUTABLE_CLAIM",
                    "owner": "author",
                    "anchor": anchor_info,
                    "denominator": None,
                    "evidence_diff": {
                        "old_observed": None,
                        "new_observed": None,
                        "old_status": "NON_EXECUTABLE",
                        "new_status": "NON_EXECUTABLE",
                        "linked_evidence_ids": available_evidence_ids[:10],
                    },
                    "advice": (
                        "图中无法判定因果关系；请保留原句供研究者结合实验设计与外部证据复核"
                        + (f"（已有工作账本证据：{', '.join(available_evidence_ids[:5])}）。" if available_evidence_ids else "（当前工作账本尚无外部因果证据记录）。")
                        if is_causal
                        else "该句缺少可执行定量检查条件，请研究者人工核对或补充结构化声明。"
                    ),
                }
            )
            continue

        checked_executable_count += 1
        old_res = evaluate_claims(old_b, [cl])[0]
        new_res = evaluate_claims(new_b, [cl])[0]

        old_st = old_res["status"]
        new_st = new_res["status"]
        old_obs = old_res.get("observed")
        new_obs = new_res.get("observed")
        delta = (
            round(float(new_obs) - float(old_obs), 6)
            if isinstance(old_obs, (int, float)) and isinstance(new_obs, (int, float))
            else None
        )

        # Comparability check BEFORE numeric diff recommendation!
        incomparable_reasons: list[str] = []
        if old_res.get("unit") and new_res.get("unit") and old_res.get("unit") != new_res.get("unit"):
            incomparable_reasons.append(f"unit changed ({old_res.get('unit')} -> {new_res.get('unit')})")
        if old_res.get("scope") and new_res.get("scope") and old_res.get("scope") != new_res.get("scope"):
            incomparable_reasons.append(f"scope changed ({old_res.get('scope')} -> {new_res.get('scope')})")
        # If numeric metric claim (mean/median/min/max/sum/sd/se/iqr) and scale units/trans changed!
        if unit_or_trans_changed and op in ("mean", "median", "sd", "se", "q25", "q75", "iqr", "min", "max", "sum", "fold_change"):
            incomparable_reasons.append(
                "scale units/transform changed: "
                + ", ".join(f"{sc['scale_id']}({sc['changes']})" for sc in unit_or_trans_changed)
            )

        anchor_problem = anchor_info["status"] in ("TEXT_CHANGED", "NOT_FOUND")
        multi_anchor = anchor_info["status"] == "MULTIPLE_MATCHES"

        # Apply §4.3 decision table strictly
        if incomparable_reasons:
            action = "NEEDS_REVIEW"
            reason_code = "UNIT_OR_SCOPE_INCOMPARABLE"
            owner = "author"
            advice = f"口径或单位发生变化（{'; '.join(incomparable_reasons)}），禁止直接替换数值，请人工复核。"
        elif old_st == "UNVERIFIABLE_FROM_BUNDLE" or new_st == "UNVERIFIABLE_FROM_BUNDLE":
            action = "NEEDS_REVIEW"
            reason_code = "UNVERIFIABLE_FROM_BUNDLE"
            owner = "analyst"
            why = new_res.get("reason") if new_st == "UNVERIFIABLE_FROM_BUNDLE" else old_res.get("reason")
            advice = f"缺少足够数据或图层映射无法自动核验（{why}），禁止直接替换。"
        elif old_st == "ROUNDING_DRIFT" or new_st == "ROUNDING_DRIFT":
            action = "NEEDS_REVIEW"
            reason_code = "ROUNDING_DRIFT"
            owner = "author"
            advice = f"存在舍入漂移（旧图 {old_obs}，新图 {new_obs}，原句预期 {cl.get('expected')}），请确认有效数字后再决定是否改写。"
        elif anchor_problem:
            action = "NEEDS_REVIEW"
            reason_code = f"ANCHOR_{anchor_info['status']}"
            owner = "author"
            advice = (
                f"原稿句子定位状态为 {anchor_info['status']}（旧图 {old_obs} → 新图 {new_obs}），"
                "原稿措辞已变或未找到唯一定位，请作者确认对应原句后再修改。"
            )
        elif old_st == "MISMATCH":
            action = "PREEXISTING_ISSUE"
            reason_code = "PREEXISTING_MANUSCRIPT_MISMATCH"
            owner = "author"
            if new_st == "VERIFIED":
                advice = f"旧稿原句在旧图时即已不符（旧图实测 {old_obs}，原句写 {cl.get('expected')}），新图恰好符合（{new_obs}）；请注意旧稿原有错误，勿归因于本次重跑。"
            else:
                advice = f"旧稿原有错误：旧图实测 {old_obs}、新图实测 {new_obs}，均与原句 {cl.get('expected')} 不符，请作者核实修正。"
        elif old_st == "VERIFIED" and new_st == "MISMATCH":
            action = "MUST_UPDATE"
            reason_code = "DATA_CHANGED_CLAIM_INVALIDATED"
            owner = "author"
            excl_new = new_res.get("excluded_sample_ids") or []
            excl_hint = f"（注意：新图该组仍有 {len(excl_new)} 个样本被排除/越界：{', '.join(excl_new[:6])}）" if excl_new else ""
            loc_hint = f" 共定位到 {len(anchor_info['locations'])} 处相同表述，请全部核对更新。" if multi_anchor else ""
            advice = f"本次需改：原句在旧图成立（{old_obs}），新图变为 {new_obs}（Δ={delta}），建议更新为 {new_obs}{excl_hint}。{loc_hint}"
        else:
            # Both VERIFIED
            action = "STILL_HOLDS"
            reason_code = "VERIFIED_IN_BOTH_VERSIONS"
            owner = "none"
            if delta is not None and abs(delta) > 1e-12:
                advice = f"仍成立（在容差 {cl.get('tol', 1e-6)} 内）：旧图 {old_obs} → 新图 {new_obs}（Δ={delta}）。"
            else:
                advice = f"仍成立：旧图与新图均为 {new_obs}。"

        denominator_info = {
            "table": new_res.get("table") or old_res.get("table"),
            "scope": new_res.get("scope") or old_res.get("scope"),
            "unit": new_res.get("unit") or old_res.get("unit"),
            "layer_key": new_res.get("layer_key") or old_res.get("layer_key"),
            "panel_id": new_res.get("panel_id") or old_res.get("panel_id"),
            "where": cl.get("where") or {},
            "old_excluded_reasons": old_res.get("excluded_reasons") or {},
            "new_excluded_reasons": new_res.get("excluded_reasons") or {},
        }
        evidence_diff = {
            "expected": cl.get("expected"),
            "old_observed": old_obs,
            "new_observed": new_obs,
            "delta": delta,
            "old_status": old_st,
            "new_status": new_st,
            "old_excluded_sample_ids": old_res.get("excluded_sample_ids") or [],
            "new_excluded_sample_ids": new_res.get("excluded_sample_ids") or [],
            "old_evidence_paths": old_res.get("evidence_paths") or [],
            "new_evidence_paths": new_res.get("evidence_paths") or [],
            "old_accounting_note": old_res.get("accounting_note"),
            "new_accounting_note": new_res.get("accounting_note"),
            "new_bundle_matches": new_st == "VERIFIED",
        }

        revision_items.append(
            {
                "item_id": f"REV-{idx + 1:03d}",
                "claim_id": cid,
                "statement": stmt,
                "action": action,
                "reason_code": reason_code,
                "owner": owner,
                "needs_multi_location_update": multi_anchor,
                "anchor": anchor_info,
                "denominator": denominator_info,
                "evidence_diff": evidence_diff,
                "advice": advice,
            }
        )

    # 7. Coverage gaps: list quantitative/causal manuscript sentences not bound to any claim!
    unbound_sentences: list[dict[str, Any]] = []
    if has_manuscript:
        for s in sentences:
            skey = (s["file"], s["line_start"], s["text"])
            if skey in matched_sentence_keys:
                continue
            if _QUANT_SENTENCE_RE.search(s["text"]) or _CAUSAL_PATTERNS.search(s["text"]):
                unbound_sentences.append(
                    {
                        "file": s["file"],
                        "section": s["section"],
                        "line_start": s["line_start"],
                        "text": s["text"],
                        "reason": "unbound_quantitative_or_causal_sentence",
                    }
                )

    action_counts = {
        "MUST_UPDATE": sum(1 for x in revision_items if x["action"] == "MUST_UPDATE"),
        "PREEXISTING_ISSUE": sum(1 for x in revision_items if x["action"] == "PREEXISTING_ISSUE"),
        "STILL_HOLDS": sum(1 for x in revision_items if x["action"] == "STILL_HOLDS"),
        "NEEDS_REVIEW": sum(1 for x in revision_items if x["action"] == "NEEDS_REVIEW"),
    }

    checks = {
        "bundle_integrity": make_check("PASS", "Both old and new source bundles passed SHA-256 integrity checks.", required=True),
        "lineage": make_check(
            "PASS" if lineage_status == "CONFIRMED_CHILD" else "WARN",
            f"Lineage={lineage_status}; auto_migration_allowed={auto_migration_allowed}.",
            evidence=[old_b.capture_id, new_b.capture_id],
        ),
        "claims": (
            make_check("NOT_RUN", "未提供声明 (no claims evaluated).")
            if not claim_list
            else make_check(
                "WARN" if (action_counts["MUST_UPDATE"] or action_counts["PREEXISTING_ISSUE"] or action_counts["NEEDS_REVIEW"]) else "PASS",
                (
                    f"{action_counts['MUST_UPDATE']} must update, {action_counts['PREEXISTING_ISSUE']} preexisting, "
                    f"{action_counts['NEEDS_REVIEW']} needs review, {action_counts['STILL_HOLDS']} still holds."
                ),
            )
        ),
    }
    overall_ok, gate_status = aggregate_checks(checks, required_keys=("bundle_integrity",))

    report: dict[str, Any] = {
        "ok": overall_ok,
        "gate_status": gate_status,
        "written": False,
        "format": "gloss-figure-diff",
        "rules_version": DIFF_RULES_VERSION,
        "generated_at": _now_utc(),
        "old_figure_id": old_b.stem_path().stem,
        "new_figure_id": new_b.stem_path().stem,
        "old_capture_id": old_b.capture_id,
        "new_capture_id": new_b.capture_id,
        "lineage_status": lineage_status,
        "auto_migration_allowed": auto_migration_allowed,
        "has_substantive_data_change": has_substantive_data_change,
        "manuscript_checked": has_manuscript,
        "manuscript_fingerprints": ms_fingerprints,
        "claims_sha256": claims_sha256,
        "checks": checks,
        "summary_counts": action_counts,
        "entity_alignment": ent_cmp["entity_alignment"],
        "value_changes": ent_cmp["value_changes"],
        "homonym_warnings": ent_cmp["homonym_warnings"],
        "layer_diffs": lyr_cmp,
        "lineage_findings": lin.get("findings") or [],
        "revision_items": revision_items,
        "coverage_gaps": {
            "total_claims": len(claim_list),
            "checked_claims": checked_executable_count,
            "non_executable_claims": len(claim_list) - checked_executable_count,
            "manuscript_checked": has_manuscript,
            "unbound_manuscript_sentences": unbound_sentences,
            "full_manuscript_verified": False if (not has_manuscript or unbound_sentences or action_counts["NEEDS_REVIEW"] > 0) else True,
        },
    }
    report["summary_markdown"] = _render_revision_markdown(report)

    if save:
        wdir = Path(work_dir).resolve() if work_dir else new_b.default_work_dir()
        init_workspace(new_b, work_dir=wdir)
        rev_dir = wdir / "revisions"
        rev_dir.mkdir(parents=True, exist_ok=True)
        rid = revision_id or f"REV-{old_b.capture_id[7:15]}-to-{new_b.capture_id[7:15]}"
        out_p = rev_dir / f"{rid}.json"
        report["written"] = True
        report["revision_id"] = rid
        report["saved_path"] = str(out_p)
        out_p.write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    return report
