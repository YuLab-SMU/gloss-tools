"""Unified CLI (`gloss-tools` / `glt`) with loud exit codes and structured JSON diagnostics."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
import sys
from typing import Any

from . import (
    THEME_PROFILES,
    __version__,
    accrete_context,
    add_comment,
    add_evidence,
    audit_bundle,
    auto_compose_living_spec,
    build_graph_digest,
    build_project_index,
    build_semantic_graph,
    capture_r_figure,
    check_svg_visual,
    compile_feedback_packet,
    compile_view,
    confirm_comment_migration,
    daemon_status,
    delete_artifact,
    delete_comment,
    detect_capabilities,
    diff_figures,
    diff_lineage,
    drive_workbench,
    ensure_webapp_daemon,
    evaluate_convergence,
    export_living_unit,
    focus_decode,
    focus_locate,
    generate_agent_rules,
    generate_hook_config,
    generate_mcp_config,
    get_artifact,
    import_comments,
    init_workspace,
    inspect_bundle,
    inspect_space,
    install_skills,
    list_artifacts,
    list_comments,
    list_feedback_packets,
    list_plugins,
    list_skills,
    lookup_project_entities,
    migrate_comments,
    mount_ai_ui,
    promote_canvas_edits,
    propose_investigation_plan,
    put_artifact,
    query_bundle,
    read_agent_inbox,
    read_convergence_receipt,
    read_semantic_graph,
    read_skill,
    read_workspace,
    record_decision,
    replay_view,
    reply_comment,
    reverify_hypothesis,
    run_doctor,
    run_plugin_operator,
    run_session_start_hook,
    run_user_prompt_hook,
    serve_workbench,
    set_comment_status,
    stop_daemon,
    upsert_hypothesis,
    validate_living_spec,
    verify_view,
)


def _parse_json_arg(raw: str | None) -> Any:
    if not raw:
        return None
    if raw.lstrip().startswith(("{", "[")):
        return json.loads(raw)
    p = Path(raw)
    if p.is_file():
        return json.loads(p.read_text(encoding="utf-8"))
    return json.loads(raw)


def _emit(
    result: dict[str, Any],
    out_path: str | None = None,
    fail_on_warn: bool = False,
    fmt: str = "json",
) -> int:
    if fmt == "compact":
        rendered = json.dumps(result, ensure_ascii=False, separators=(",", ":"))
    else:
        rendered = json.dumps(result, indent=2, ensure_ascii=False)
    if out_path:
        op = Path(out_path).resolve()
        op.parent.mkdir(parents=True, exist_ok=True)
        op.write_text(rendered + "\n", encoding="utf-8")
    print(rendered)
    if not result.get("ok", True) or result.get("gate_status") == "FAIL":
        return 1
    if fail_on_warn and result.get("gate_status") == "WARN":
        return 2
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="glt",
        description="gloss-tools: Gloss Object Space, Semantic Presentation Engine, and Agent Ecosystem Runtime.",
    )
    parser.add_argument("--version", action="version", version=f"gloss-tools {__version__}")
    parser.add_argument("--fail-on-warn", action="store_true", help="Exit with code 2 when gate_status is WARN.")
    parser.add_argument(
        "--format",
        dest="output_format",
        choices=["json", "compact"],
        default="json",
        help="Output serialization format (json or token-compact single-line JSON).",
    )
    sub = parser.add_subparsers(dest="cmd", required=True)

    # 1. inspect
    p_ins = sub.add_parser("inspect", help="Progressive <4KB overview of a .gloss bundle.")
    p_ins.add_argument("bundle", help="Path to .gloss/, .gloss.zip, or .gloss.html")
    p_ins.add_argument("--out", help="Optional JSON output file")

    # 2. audit
    p_aud = sub.add_parser("audit", help="Run 4-Gate integrity, funnel, row-drop, claim, lineage & optional perceptual verification.")
    p_aud.add_argument("bundle", help="Path to .gloss bundle")
    p_aud.add_argument("--claims", help="JSON string or file path of quantitative/methodological claims")
    p_aud.add_argument("--parent", help="Optional parent .gloss bundle for Gate D lineage diff")
    p_aud.add_argument("--strict", action="store_true", help="Treat silent OOB drops as FAIL")
    p_aud.add_argument("--perceptual", action="store_true", help="Include Gate E Points-of-View perceptual & visual honesty audit")
    p_aud.add_argument("--derived-svg", dest="derived_svg", help="Optional derived .gloss.view SVG path to evaluate with --perceptual")
    p_aud.add_argument("--out", help="Optional JSON output file")

    # 3. diff-lineage (preserved for backward compatibility)
    p_lin = sub.add_parser("diff-lineage", help="Compare parent and derived .gloss figure objects.")
    p_lin.add_argument("parent", help="Parent .gloss bundle")
    p_lin.add_argument("child", help="Child .gloss bundle")
    p_lin.add_argument("--out", help="Optional JSON output file")

    # 3b. diff (Figure Diff & Manuscript Revision Checklist - T07)
    p_dif = sub.add_parser("diff", help="Read-only Figure Diff comparing old vs new .gloss figures and generating a manuscript revision checklist.")
    p_dif.add_argument("old_bundle", help="Previous version .gloss bundle")
    p_dif.add_argument("new_bundle", help="Updated version .gloss bundle")
    p_dif.add_argument("--claims", help="JSON string or file path of structured manuscript claims")
    p_dif.add_argument("--manuscript", action="append", default=[], help="Optional Markdown/text manuscript file(s) for sentence anchoring (repeatable)")
    p_dif.add_argument("--save", action="store_true", help="Persist diff receipt into <new>.gloss.work/revisions/ (default read-only stdout)")
    p_dif.add_argument("--revision-id", help="Optional explicit revision ID when --save is used")
    p_dif.add_argument("--work-dir", help="Optional custom .gloss.work directory for --save")
    p_dif.add_argument("--markdown", action="store_true", help="Print author-readable Markdown revision checklist instead of JSON")
    p_dif.add_argument("--out", help="Optional JSON output file")

    # 4. view
    p_view = sub.add_parser("view", help="Compile, replay, or verify constraint-safe .gloss.view variants.")
    vsub = p_view.add_subparsers(dest="view_cmd", required=True)

    pv_prof = vsub.add_parser("profiles", help="List built-in publication & presentation theme profiles.")
    pv_prof.add_argument("--out", help="Optional JSON output file")

    pv_comp = vsub.add_parser("compile", help="Compile a theme profile or declarative operations into .gloss.view.")
    pv_comp.add_argument("bundle", help="Source .gloss bundle")
    pv_comp.add_argument("--view-id", help="Identifier for compiled view")
    pv_comp.add_argument("--profile", help=f"Theme profile ({', '.join(sorted(THEME_PROFILES.keys()))})")
    pv_comp.add_argument("--ops", help="JSON array string or file path of semantic operations")
    pv_comp.add_argument("--out-dir", help="Custom .gloss.view output directory")
    pv_comp.add_argument("--authorize-gate", action="append", default=[], help="Explicitly authorize a gated contract")
    pv_comp.add_argument("--out", help="Optional JSON output file")

    pv_rep = vsub.add_parser("replay", help="Replay a .gloss.view spec JSON onto an updated .gloss bundle (requires fresh auth for gated ops).")
    pv_rep.add_argument("spec", help="Path to .gloss.view/specs/<view>.json")
    pv_rep.add_argument("--on", required=True, dest="target_bundle", help="Updated target .gloss bundle")
    pv_rep.add_argument("--view-id", help="Override view_id")
    pv_rep.add_argument("--out-dir", help="Custom .gloss.view output directory")
    pv_rep.add_argument("--preview", action="store_true", help="Preview editable vs gated op matches without rendering")
    pv_rep.add_argument("--authorize-gate", action="append", default=[], help="Freshly authorize a gated contract for the target bundle")
    pv_rep.add_argument("--tol-pt", type=float, default=0.05, help="Max affine residual tolerance in pt")
    pv_rep.add_argument("--out", help="Optional JSON output file")

    pv_ver = vsub.add_parser("verify", help="Verify mathematical data fidelity & legend sync on any derived SVG.")
    pv_ver.add_argument("bundle", help="Source .gloss bundle")
    pv_ver.add_argument("derived_svg", help="Derived SVG file path")
    pv_ver.add_argument("--receipt", help="Existing receipt JSON to cross-check")
    pv_ver.add_argument("--write-receipt", help="Write signed receipt JSON to path")
    pv_ver.add_argument("--tol-pt", type=float, default=0.05, help="Max affine residual tolerance in pt")
    pv_ver.add_argument("--authorize-gate", action="append", default=[], help="Explicitly authorize a gated contract")
    pv_ver.add_argument("--out", help="Optional JSON output file")

    pv_prom = vsub.add_parser("promote", help="Promote Canvas edits (canvas_edits.json) into a fidelity-verified replayable .gloss.view.")
    pv_prom.add_argument("bundle", help="Source .gloss bundle")
    pv_prom.add_argument("--view-id", default="studio-custom", help="Identifier for promoted view")
    pv_prom.add_argument("--edits", help="Optional path to canvas_edits.json (defaults to <fig>.gloss.work/canvas_edits.json)")
    pv_prom.add_argument("--out-dir", help="Custom .gloss.view output directory")
    pv_prom.add_argument("--out", help="Optional JSON output file")

    pv_vis = vsub.add_parser("check-visual", help="Run optional Chromium perceptual check (clipping, text collisions, colorbar images, PNG snapshot).")
    pv_vis.add_argument("svg_path", help="Compiled SVG file path to visually verify")
    pv_vis.add_argument("--out-dir", help="Optional directory to save HiDPI perceptual PNG")
    pv_vis.add_argument("--min-text-px", type=float, default=5.0, help="Warn if smallest text renders below this pixel height")
    pv_vis.add_argument("--out", help="Optional JSON output file")

    # 5. focus
    p_foc = sub.add_parser("focus", help="Bidirectional spatial & dendrogram FocusProbe engine.")
    fsub = p_foc.add_subparsers(dest="focus_cmd", required=True)

    pf_dec = fsub.add_parser("decode", help="Decode visual box, element IDs, or dendrogram branch into entities & stats.")
    pf_dec.add_argument("bundle", help="Path to .gloss bundle")
    pf_dec.add_argument("--box", help="Comma-separated x0,y0,x1,y1")
    pf_dec.add_argument("--normalized", action="store_true", help="Interpret --box in [0,1] normalized coordinates")
    pf_dec.add_argument("--elements", help="Comma-separated element IDs (e.g. E0001,E0002)")
    pf_dec.add_argument("--tree-id", help="Optional tree_id for dendrogram selection")
    pf_dec.add_argument("--tree-node", help="Dendrogram branch node_id (e.g. N4)")
    pf_dec.add_argument("--note", help="Optional note attached to probe")
    pf_dec.add_argument("--save", help="Save probe to .gloss.work/focus.json under this focus_id")
    pf_dec.add_argument("--work-dir", help="Custom .gloss.work directory")
    pf_dec.add_argument("--out", help="Optional JSON output file")

    pf_loc = fsub.add_parser("locate", help="Reverse-locate entities or table rows onto canvas coordinates.")
    pf_loc.add_argument("bundle", help="Path to .gloss bundle")
    pf_loc.add_argument("--entities", help="Comma-separated entity IDs (e.g. P047,P048)")
    pf_loc.add_argument("--role", help="Optional entity_role filter")
    pf_loc.add_argument("--table", help="Optional table_id for row lookup")
    pf_loc.add_argument("--rows", help="Comma-separated 1-based row IDs")
    pf_loc.add_argument("--note", help="Annotation banner text for --svg-out")
    pf_loc.add_argument("--svg-out", help="Write non-destructive SVG highlight overlay")
    pf_loc.add_argument("--out", help="Optional JSON output file")

    # 6. work
    p_wrk = sub.add_parser("work", help="Manage four-tier epistemic ledger (.gloss.work/).")
    wsub = p_wrk.add_subparsers(dest="work_cmd", required=True)

    pw_init = wsub.add_parser("init", help="Initialize .gloss.work sidecar.")
    pw_init.add_argument("bundle", help="Path to .gloss bundle")
    pw_init.add_argument("--work-dir", help="Custom .gloss.work directory")
    pw_init.add_argument("--out", help="Optional JSON output file")

    pw_show = wsub.add_parser("show", help="Read full .gloss.work epistemic state.")
    pw_show.add_argument("bundle", help="Path to .gloss bundle")
    pw_show.add_argument("--work-dir", help="Custom .gloss.work directory")
    pw_show.add_argument("--out", help="Optional JSON output file")

    pw_ev = wsub.add_parser("add-evidence", help="Attach anchored local_field, public_world, or in_silico_model evidence.")
    pw_ev.add_argument("bundle", help="Path to .gloss bundle")
    pw_ev.add_argument("--domain", required=True, choices=["local_field", "public_world", "in_silico_model"])
    pw_ev.add_argument("--title", required=True)
    pw_ev.add_argument("--summary", required=True)
    pw_ev.add_argument("--source-uri", required=True)
    pw_ev.add_argument("--anchors", required=True, help="JSON dict of anchors (focus_id, entity_ids, etc.)")
    pw_ev.add_argument("--category", default="note")
    pw_ev.add_argument("--work-dir", help="Custom .gloss.work directory")
    pw_ev.add_argument("--out", help="Optional JSON output file")

    pw_hyp = wsub.add_parser("add-hypothesis", help="Create/update candidate hypothesis with optional data check.")
    pw_hyp.add_argument("bundle", help="Path to .gloss bundle")
    pw_hyp.add_argument("--statement", required=True)
    pw_hyp.add_argument("--focus-id", help="Linked focus_id")
    pw_hyp.add_argument("--evidence-ids", help="Comma-separated supporting evidence IDs")
    pw_hyp.add_argument("--check", help="JSON dict or file path for deterministic data check_spec")
    pw_hyp.add_argument("--id", dest="hypothesis_id", help="Explicit hypothesis_id")
    pw_hyp.add_argument("--work-dir", help="Custom .gloss.work directory")
    pw_hyp.add_argument("--out", help="Optional JSON output file")

    pw_rev = wsub.add_parser("reverify", help="Run deterministic data reverification on an existing hypothesis.")
    pw_rev.add_argument("bundle", help="Path to .gloss bundle")
    pw_rev.add_argument("--id", required=True, dest="hypothesis_id")
    pw_rev.add_argument("--check", required=True, help="JSON dict or file path for check_spec")
    pw_rev.add_argument("--work-dir", help="Custom .gloss.work directory")
    pw_rev.add_argument("--out", help="Optional JSON output file")

    pw_plan = wsub.add_parser("plan", help="Propose denominator-matched controls & one discriminating follow-up figure (read-only by default).")
    pw_plan.add_argument("bundle", help="Path to .gloss bundle")
    pw_plan.add_argument("--focus-id", help="Focus probe ID in focus.json")
    pw_plan.add_argument("--focus-entities", help="Comma-separated focus entity IDs")
    pw_plan.add_argument("--candidates", help="JSON array or file path of candidate explanations")
    pw_plan.add_argument("--control-where", help="JSON dict of explicit matched-control inclusion criteria")
    pw_plan.add_argument("--table", dest="table_id", help="Optional primary table_id")
    pw_plan.add_argument("--layer-key", help="Optional layer semantic_key")
    pw_plan.add_argument("--save", action="store_true", help="Persist investigation_plan.json into .gloss.work/")
    pw_plan.add_argument("--work-dir", help="Custom .gloss.work directory")
    pw_plan.add_argument("--out", help="Optional JSON output file")

    pw_dec = wsub.add_parser("decide", help="Record human commitment in decisions.json.")
    pw_dec.add_argument("bundle", help="Path to .gloss bundle")
    pw_dec.add_argument("--target-id", required=True)
    pw_dec.add_argument("--disposition", required=True, choices=["accepted", "ruled_out", "parked", "spawn_verification"])
    pw_dec.add_argument("--rationale", required=True)
    pw_dec.add_argument("--reviewer", default="human_expert")
    pw_dec.add_argument("--type", default="hypothesis_ruling", dest="decision_type")
    pw_dec.add_argument("--spawned", help="Comma-separated spawned child capture IDs")
    pw_dec.add_argument("--work-dir", help="Custom .gloss.work directory")
    pw_dec.add_argument("--out", help="Optional JSON output file")

    pw_acc = wsub.add_parser("accrete", help="Accrete a canvas_facet or entity_dossier onto the .gloss crystal.")
    pw_acc.add_argument("bundle", help="Path to .gloss bundle")
    pw_acc.add_argument("--kind", required=True, choices=["canvas_facet", "entity_dossier"])
    pw_acc.add_argument("--title", required=True)
    pw_acc.add_argument("--summary", required=True)
    pw_acc.add_argument("--source-uri", required=True)
    pw_acc.add_argument("--stage", type=int, default=2, help="Crystal growth stage (1..5)")
    pw_acc.add_argument("--tag", default="context", help="Epistemic tag (funnel, context, refutes, supports, view)")
    pw_acc.add_argument("--entity-id", help="Target entity ID for entity_dossier")
    pw_acc.add_argument("--attributes", help="JSON dict of entity attributes")
    pw_acc.add_argument("--anchors", help="JSON dict of spatial/entity anchors")
    pw_acc.add_argument("--added-by", default="agent")
    pw_acc.add_argument("--out", help="Optional JSON output file")

    pw_drv = wsub.add_parser("drive", help="Push a live Agent command to any open Gloss Workbench browser session.")
    pw_drv.add_argument("bundle", help="Path to .gloss bundle")
    pw_drv.add_argument("--command", required=True, help="JSON command dict (e.g. spotlight, split_figure, growth_stage, message)")
    pw_drv.add_argument("--agent", default="gloss-agent")
    pw_drv.add_argument("--out", help="Optional JSON output file")

    pw_inb = wsub.add_parser("inbox", help="Read or resolve human visual requests queued on the Workbench.")
    pw_inb.add_argument("bundle", help="Path to .gloss bundle")
    pw_inb.add_argument("--all", action="store_true", help="Include resolved requests")
    pw_inb.add_argument("--resolve", help="Request ID to mark resolved")
    pw_inb.add_argument("--note", help="Resolution note")
    pw_inb.add_argument("--out", help="Optional JSON output file")

    pw_ui = wsub.add_parser("mount-ui", help="Mount bespoke reactive widgets/controls directly into .gloss.work/artifacts/ (unified proxy).")
    pw_ui.add_argument("bundle", help="Path to .gloss bundle")
    pw_ui.add_argument("--spec", help="JSON dict or file path containing {views, controls, layout}")
    pw_ui.add_argument("--views", help="JSON array of reactive view component specs")
    pw_ui.add_argument("--controls", help="JSON array of dynamic figure control specs")
    pw_ui.add_argument("--layout", help="JSON dict of companion dock layout options")
    pw_ui.add_argument("--replace", action="store_true", help="Replace existing AI-UI specs instead of merging")
    pw_ui.add_argument("--added-by", default="agent:ai-ui")
    pw_ui.add_argument("--out", help="Optional JSON output file")

    # 7. project
    p_prj = sub.add_parser("project", help="Build and query cross-figure entity graph (.gloss-project.json).")
    psub = p_prj.add_subparsers(dest="project_cmd", required=True)

    pp_idx = psub.add_parser("index", help="Scan project directory and write .gloss-project.json.")
    pp_idx.add_argument("project_dir", help="Project root directory")
    pp_idx.add_argument("--out", help="Optional JSON output file")

    pp_lkp = psub.add_parser("lookup", help="Lookup cross-figure trajectories for entities.")
    pp_lkp.add_argument("project_dir", help="Project root directory")
    pp_lkp.add_argument("--entities", required=True, help="Comma-separated entity values")
    pp_lkp.add_argument("--role", help="Optional entity_role filter")
    pp_lkp.add_argument("--refresh", action="store_true", help="Rebuild index before querying")
    pp_lkp.add_argument("--out", help="Optional JSON output file")

    # 8. export-living
    p_exp = sub.add_parser("export-living", help="Export self-contained .gloss.html Living Research Unit.")
    p_exp.add_argument("bundle", help="Path to .gloss bundle")
    p_exp.add_argument("--out-html", help="Output .gloss.html path")
    p_exp.add_argument("--view-dir", help="Custom .gloss.view directory")
    p_exp.add_argument("--work-dir", help="Custom .gloss.work directory")
    p_exp.add_argument("--project-dir", help="Project directory containing .gloss-project.json")
    p_exp.add_argument("--claims", help="JSON string or file path of quantitative/methodological claims")
    p_exp.add_argument("--single-figure", action="store_true", help="Isolate export to the single primary figure (strip sibling crystals, project index, semantic graph)")
    p_exp.add_argument("--share-mode", choices=["archive", "review", "public"], help="Sharing policy: archive (full internal), review (allowlisted collaborator pack), public (confirmed showcase)")
    p_exp.add_argument("--preview", action="store_true", help="Preview exact included figures, files, columns, comments, evidence & labels without writing HTML")
    p_exp.add_argument("--allow-public", action="store_true", help="Explicitly confirm human label/image review before exporting --share-mode public")
    p_exp.add_argument("--allowed-columns", help="JSON dict {table: [cols]} or comma-separated column allowlist for --share-mode review")
    p_exp.add_argument("--include-comments", action="store_true", help="Include comments in --share-mode review")
    p_exp.add_argument("--include-evidence", action="store_true", help="Include anchored evidence in --share-mode review")
    p_exp.add_argument("--max-figures", type=int, default=10, help="Max project figures in multi-figure export (archive fails if exceeded)")
    p_exp.add_argument("--block-on-claim-fail", action="store_true", help="Block HTML write if any claim fails (instead of writing local diagnostic HTML)")
    p_exp.add_argument("--surface", choices=["workbench", "manuscript-plate", "scrolly-story", "figure-graph"], help="Default presentation surface on open")
    p_exp.add_argument("--compress", action="store_true", help="Force gzip-base64 payload compression regardless of size")
    p_exp.add_argument("--no-compress", action="store_true", help="Force uncompressed JSON payload")
    p_exp.add_argument("--answer-plans", help="JSON array of snapshot-bound plans for a private archive")
    p_exp.add_argument("--full-grid", action="store_true", help="Inline the full ~1.1 MB offline AG Grid + Driver.js bundle inside the exported HTML")
    p_exp.add_argument("--out", help="Optional JSON receipt output file")

    # 9. open (live local Web App — single-instance daemon by default, or --foreground)
    p_open = sub.add_parser("open", help="Launch or reuse local Gloss Web App daemon and mount target project/figure.")
    p_open.add_argument("target", help="Path to a .gloss bundle or a project directory containing .gloss figures")
    p_open.add_argument("--host", default="127.0.0.1")
    p_open.add_argument("--port", type=int, default=8765)
    p_open.add_argument("--surface", choices=["workspace", "workbench", "manuscript-plate", "scrolly-story", "figure-graph"], help="Optional default surface")
    p_open.add_argument("--foreground", action="store_true", help="Run server in the foreground (blocking) instead of reusing background single-instance daemon")
    p_open.add_argument("--no-browser", action="store_true", help="Do not auto-open system browser")
    p_open.add_argument("--out", help="Optional JSON receipt output file (daemon mode)")

    # 9b. server (local Web App daemon lifecycle)
    p_srv = sub.add_parser("server", help="Manage the local single-instance Gloss Web App background daemon.")
    ssub = p_srv.add_subparsers(dest="server_cmd", required=True)
    ps_st = ssub.add_parser("status", help="Show status of the local Gloss Web App daemon.")
    ps_st.add_argument("--out", help="Optional JSON output file")
    ps_sp = ssub.add_parser("stop", help="Stop the local Gloss Web App daemon gracefully.")
    ps_sp.add_argument("--out", help="Optional JSON output file")

    # 10. graph (Multi-Level Semantic Graph v2.0 + SessionStart Digest)
    p_grp = sub.add_parser("graph", help="Build, query, or emit SessionStart digest for the Multi-Level Semantic Graph.")
    gsub = p_grp.add_subparsers(dest="graph_cmd", required=True)

    pg_bld = gsub.add_parser("build", help="Build or refresh four-layer semantic graph and SQLite WAL cache.")
    pg_bld.add_argument("project_dir", help="Project directory or .gloss bundle")
    pg_bld.add_argument("--refresh", action="store_true", help="Force full rebuild ignoring SQLite cache")
    pg_bld.add_argument("--out", help="Optional JSON output file")

    pg_rd = gsub.add_parser("read", help="Progressive-disclosure graph read (overview | node | bridge | search).")
    pg_rd.add_argument("project_dir", help="Project directory or .gloss bundle")
    pg_rd.add_argument("--mode", choices=["overview", "node", "bridge", "search"], help="Read mode (auto-inferred if omitted)")
    pg_rd.add_argument("--node-id", help="Node ID or entity/figure shorthand for mode=node")
    pg_rd.add_argument("--source-id", help="Source node for mode=bridge")
    pg_rd.add_argument("--target-id", help="Target node for mode=bridge")
    pg_rd.add_argument("--query", help="Bilingual CJK/English/gene search query for mode=search")
    pg_rd.add_argument("--hops", type=int, default=1, help="Neighborhood hops (1 or 2)")
    pg_rd.add_argument("--tree", action="store_true", help="Print compact LocAgent indented topology tree instead of JSON")
    pg_rd.add_argument("--out", help="Optional JSON output file")

    pg_dig = gsub.add_parser("digest", help="Emit <=350-token <gloss_graph_digest> situational card for SessionStart hooks.")
    pg_dig.add_argument("project_dir", help="Project directory or .gloss bundle")
    pg_dig.add_argument("--max-tokens", type=int, default=350, help="Token budget cap (default 350)")
    pg_dig.add_argument("--raw", action="store_true", help="Print raw <gloss_graph_digest> text directly for hook stdout")
    pg_dig.add_argument("--out", help="Optional JSON output file")

    # 11. space (Gloss Object Space overview)
    p_spc = sub.add_parser("space", help="Compact overview of a figure or project Gloss Object Space (source bundle + views + work + artifacts).")
    p_spc.add_argument("target", nargs="?", default=".", help="Path to a .gloss bundle or project directory (default '.')")
    p_spc.add_argument("--work-dir", help="Custom .gloss.work or .gloss-space directory")
    p_spc.add_argument("--out", help="Optional JSON output file")

    # 12. query (Progressive bounded query over tables / sources / scene / files)
    p_qry = sub.add_parser("query", help="Progressive read-only query over .gloss tables, embedded sources, scene, or files.")
    p_qry.add_argument("bundle", help="Path to .gloss/, .gloss.zip, .gloss.tar.gz, or .gloss.html")
    p_qry.add_argument("--kind", choices=["table", "source", "scene", "files"], default="table")
    p_qry.add_argument("--table", dest="table_id", help="Table ID for --kind table (omit to list tables)")
    p_qry.add_argument("--columns", help="Comma-separated columns to project")
    p_qry.add_argument("--where", help="JSON filter dict (exact match, list, or {gt,gte,lt,lte,eq,ne,in,contains})")
    p_qry.add_argument("--search", help="Case-insensitive substring search")
    p_qry.add_argument("--sort", dest="sort_by", help="Column name to sort by")
    p_qry.add_argument("--desc", action="store_true", help="Sort descending")
    p_qry.add_argument("--offset", type=int, default=0)
    p_qry.add_argument("--limit", type=int, default=25)
    p_qry.add_argument("--path", help="Source relative path for --kind source (omit to list sources)")
    p_qry.add_argument("--start-line", type=int, default=1, help="1-based start line for --kind source")
    p_qry.add_argument(
        "--section",
        default="summary",
        choices=["summary", "texts", "elements", "panels", "scales", "guides", "trees", "contracts"],
        help="Scene section for --kind scene",
    )
    p_qry.add_argument("--role", help="Semantic role filter for --kind scene")
    p_qry.add_argument("--panel", dest="panel_id", help="Panel ID filter for --kind scene")
    p_qry.add_argument("--prefix", help="Path prefix filter for --kind files")
    p_qry.add_argument("--out", help="Optional JSON output file")

    # 13. artifact (First-class persisted process artifacts in Gloss Object Space)
    p_art = sub.add_parser("artifact", help="Persist, read, list, or remove Agent-generated artifacts in a Gloss Object Space.")
    asub = p_art.add_subparsers(dest="artifact_cmd", required=True)

    for cmd in ("save-unit", "unit", "open-unit", "export-unit"):
        unit = asub.add_parser(cmd, help=f"{cmd} — revisioned project research unit")
        unit.add_argument("target", help="Project directory")
        unit.add_argument("--id", required=True, dest="unit_id")
        if cmd == "save-unit":
            choice = unit.add_mutually_exclusive_group()
            choice.add_argument("--plan", help="Current context.plan, as JSON or file")
            choice.add_argument("--task-id", help="Save an existing live task with both base fields")
            unit.add_argument("--base-revision", type=int)
            unit.add_argument("--base-snapshot")
            unit.add_argument("--unit-revision", type=int, default=0)
            unit.add_argument("--review", help="Allowlist of scoped columns and evidence refs (JSON or file). Use alone with --unit-revision to revise access.")
        else:
            unit.add_argument("--share-mode", choices=("archive", "review", "public"), default="review")
        if cmd == "export-unit":
            unit.add_argument("--out", required=True)
            unit.add_argument("--allow-public", action="store_true")
            unit.add_argument("--expect-digest", help="Write only the exact digest previewed with artifact unit.")
        if cmd == "open-unit":
            unit.add_argument("--no-browser", action="store_true")

    pa_ctx = asub.add_parser("context", help="Collect bounded, read-only facts for a question.")
    pa_ctx.add_argument("target")
    pa_ctx.add_argument("--question", required=True)
    pa_ctx.add_argument("--focus", required=True, help="JSON or file with figure, table, entities, hypothesis_id or evidence_id")
    pa_ctx.add_argument("--out")
    pa_preview = asub.add_parser("preview", help="Compile a scoped answer without changing the project.")
    pa_preview.add_argument("target")
    pa_preview.add_argument("--plan", required=True, help="JSON or file with context.plan and selected blocks")
    pa_preview.add_argument("--out")
    for command in ("live", "publish", "close"):
        task_parser = asub.add_parser(command, help=f"{command} — ephemeral answers in an open local Canvas")
        task_parser.add_argument("target", help="Mounted project directory")
        if command == "publish":
            task_parser.add_argument("--plan", required=True, help="JSON or file with a fresh context.plan")
        if command != "live":
            task_parser.add_argument("--task-id", required=command == "close")
            task_parser.add_argument("--base-revision", type=int, required=command == "close")
            task_parser.add_argument("--base-snapshot", required=command == "close")

    pa_put = asub.add_parser("put", help="Save or update a process artifact (widget, lens, layout, script, view, note, data).")
    pa_put.add_argument("target", help="Path to a .gloss bundle or project directory")
    pa_put.add_argument("--id", required=True, dest="artifact_id", help="Stable artifact identifier")
    pa_put.add_argument("--kind", default="widget", help="Open artifact kind (widget, lens, view, layout, script, note, data, ...)")
    pa_put.add_argument("--title", help="Human-readable title")
    pa_put.add_argument("--summary", default="", help="Concise description of what this artifact does")
    pa_put.add_argument("--slot", default="dock", help="Container mount slot hint (dock, stage, overlay, drawer, headless)")
    pa_put.add_argument("--mime", dest="mime_type", help="Explicit MIME type")
    pa_put.add_argument("--filename", help="Explicit file basename inside artifacts/files/")
    pa_put.add_argument("--content", help="Inline artifact content string")
    pa_put.add_argument("--file", dest="content_file", help="Read artifact content from a local file")
    pa_put.add_argument("--stdin", action="store_true", help="Read artifact content from stdin")
    pa_put.add_argument("--anchors", help="JSON dict of figure/entity/element anchors")
    pa_put.add_argument("--tags", help="Comma-separated tags")
    pa_put.add_argument("--metadata", help="JSON dict of extra metadata")
    pa_put.add_argument("--author", default="agent")
    pa_put.add_argument("--work-dir", help="Custom artifact space directory")
    pa_put.add_argument("--out", help="Optional JSON output file")

    pa_ls = asub.add_parser("list", help="List persisted artifacts in a Gloss Object Space.")
    pa_ls.add_argument("target", help="Path to a .gloss bundle or project directory")
    pa_ls.add_argument("--kind", help="Filter by kind")
    pa_ls.add_argument("--slot", help="Filter by slot")
    pa_ls.add_argument("--tag", help="Filter by tag")
    pa_ls.add_argument("--include-content", action="store_true")
    pa_ls.add_argument("--work-dir", help="Custom artifact space directory")
    pa_ls.add_argument("--out", help="Optional JSON output file")

    pa_get = asub.add_parser("get", help="Read a persisted artifact's metadata and source content.")
    pa_get.add_argument("target", help="Path to a .gloss bundle or project directory")
    pa_get.add_argument("--id", required=True, dest="artifact_id")
    pa_get.add_argument("--raw", action="store_true", help="Print raw artifact content directly to stdout")
    pa_get.add_argument("--work-dir", help="Custom artifact space directory")
    pa_get.add_argument("--out", help="Optional JSON output file")

    pa_rm = asub.add_parser("rm", help="Delete a persisted artifact from a Gloss Object Space.")
    pa_rm.add_argument("target", help="Path to a .gloss bundle or project directory")
    pa_rm.add_argument("--id", required=True, dest="artifact_id")
    pa_rm.add_argument("--work-dir", help="Custom artifact space directory")
    pa_rm.add_argument("--out", help="Optional JSON output file")

    # 14. mcp (MCP Server runner & multi-client config generator)
    p_mcp = sub.add_parser("mcp", help="Run gloss-mcp server or generate MCP client configs (Claude Code, Cursor, Codex, Antigravity).")
    msub = p_mcp.add_subparsers(dest="mcp_cmd", required=True)

    pm_srv = msub.add_parser("serve", help="Start the gloss-mcp server (stdio or Streamable HTTP).")
    pm_srv.add_argument("--transport", choices=["stdio", "http"], default="stdio")
    pm_srv.add_argument("--host", default="127.0.0.1")
    pm_srv.add_argument("--port", type=int, default=8766)

    pm_cfg = msub.add_parser("config", help="Generate or write MCP configuration for an Agent host.")
    pm_cfg.add_argument("--client", choices=["generic", "claude-code", "cursor", "antigravity", "codex"], default="generic")
    pm_cfg.add_argument("--name", default="gloss-mcp", dest="server_name")
    pm_cfg.add_argument("--transport", choices=["stdio", "http"], default="stdio")
    pm_cfg.add_argument("--host", default="127.0.0.1")
    pm_cfg.add_argument("--port", type=int, default=8766)
    pm_cfg.add_argument("--write", dest="write_path", help="Merge-write config directly into target file")
    pm_cfg.add_argument("--raw", action="store_true", help="Print raw JSON/TOML config directly")
    pm_cfg.add_argument("--out", help="Optional JSON output file")

    # 15. skills (Portable SKILL.md discovery & multi-host installer)
    p_sk = sub.add_parser("skills", help="List, inspect, or install portable SKILL.md packs into Agent workbenches.")
    ssub = p_sk.add_subparsers(dest="skills_cmd", required=True)

    ps_ls = ssub.add_parser("list", help="List bundled portable skills.")
    ps_ls.add_argument("--out", help="Optional JSON output file")

    ps_sh = ssub.add_parser("show", help="Print a bundled SKILL.md protocol or reference file.")
    ps_sh.add_argument("name", help="Skill name (e.g. gloss, gloss-view-design, gloss-workbench-copilot)")
    ps_sh.add_argument("--ref", dest="ref_path", help="Optional relative reference path (e.g. references/points-of-view-rubric.md)")
    ps_sh.add_argument("--raw", action="store_true", help="Print raw Markdown directly")
    ps_sh.add_argument("--out", help="Optional JSON output file")

    ps_in = ssub.add_parser("install", help="Install skills into .agents/skills, .claude/skills, .cursor/skills, .codex/skills, or a custom dir.")
    ps_in.add_argument("--target", choices=["agents", "antigravity", "claude", "claude-code", "cursor", "codex"], default="agents")
    ps_in.add_argument("--scope", choices=["project", "user"], default="project")
    ps_in.add_argument("--project-dir", help="Project root for --scope project (default cwd)")
    ps_in.add_argument("--dest", dest="dest_dir", help="Explicit destination directory overriding --target/--scope")
    ps_in.add_argument("--mode", choices=["copy", "symlink"], default="copy")
    ps_in.add_argument("--skills", help="Comma-separated subset of skills to install (default all)")
    ps_in.add_argument("--force", action="store_true", help="Overwrite existing installed skills")
    ps_in.add_argument("--out", help="Optional JSON output file")

    # 16. hook (Deterministic SessionStart / Agent lifecycle hooks)
    p_hk = sub.add_parser("hook", help="Run or configure deterministic Agent lifecycle hooks (SessionStart).")
    hsub = p_hk.add_subparsers(dest="hook_cmd", required=True)

    ph_ss = hsub.add_parser("session-start", help="Emit compact <gloss_space_context> digest when .gloss objects are present.")
    ph_ss.add_argument("project_dir", nargs="?", default=".", help="Workspace directory or .gloss bundle (default '.')")
    ph_ss.add_argument("--max-tokens", type=int, default=380)
    ph_ss.add_argument("--raw", action="store_true", help="Print raw XML context (or nothing if no .gloss present)")
    ph_ss.add_argument("--out", help="Optional JSON output file")

    ph_up = hsub.add_parser("user-prompt", help="Emit <gloss_canvas_context> ONLY when live Canvas selections, inbox items, or open comments await the Agent.")
    ph_up.add_argument("project_dir", nargs="?", default=".", help="Workspace directory or .gloss bundle (default '.')")
    ph_up.add_argument("--max-tokens", type=int, default=320)
    ph_up.add_argument("--max-age", type=int, default=1800, help="Max age in seconds for live Canvas selection (default 1800)")
    ph_up.add_argument("--raw", action="store_true", help="Print raw XML context (or nothing if no active Canvas signals)")
    ph_up.add_argument("--out", help="Optional JSON output file")

    ph_cfg = hsub.add_parser("config", help="Generate SessionStart + UserPromptSubmit hook configuration snippet for Agent hosts.")
    ph_cfg.add_argument("--client", choices=["claude-code", "generic"], default="claude-code")
    ph_cfg.add_argument("--raw", action="store_true", help="Print raw JSON hook config")
    ph_cfg.add_argument("--out", help="Optional JSON output file")

    # 16b. rules (Standing Agent Default Plotting Rule)
    p_rul = sub.add_parser("rules", help="Generate or install the standing Agent rule so R plotting defaults to Gloss.")
    p_rul.add_argument("--client", choices=["claude-code", "cursor", "codex", "antigravity", "generic"], default="generic")
    p_rul.add_argument("--write", dest="write_path", help="Append/write rule snippet into CLAUDE.md, AGENTS.md, or .cursor/rules/gloss-figures.mdc")
    p_rul.add_argument("--raw", action="store_true", help="Print raw markdown rule text")
    p_rul.add_argument("--out", help="Optional JSON output file")

    # 16c. capture (Run an R script or snippet and capture an audited .gloss bundle in one call)
    p_cap = sub.add_parser("capture", help="Execute an R plotting script or inline R code into an audited .gloss bundle.")
    p_cap.add_argument("--out-bundle", "--out", dest="bundle_out", required=True, help="Output .gloss bundle directory path")
    p_cap.add_argument("--script", dest="script_path", help="Path to an existing .R plotting script")
    p_cap.add_argument("--code", dest="r_code", help="Inline R plotting code")
    p_cap.add_argument("--plot-var", help="Optional R variable name holding the plot object")
    p_cap.add_argument("--cwd", help="Working directory for R execution")
    p_cap.add_argument("--width", type=float, help="Figure width in inches")
    p_cap.add_argument("--height", type=float, help="Figure height in inches")
    p_cap.add_argument("--dense", type=int, default=10000, help="Dense non-text rasterization threshold")
    p_cap.add_argument("--engine", help="Optional R gloss engine override (ggplot, patchwork, heatmap, base, grid)")
    p_cap.add_argument("--entities", help="Optional JSON object mapping semantic role -> column name")
    p_cap.add_argument("--parent", help="Optional parent .gloss bundle path or capture_id")
    p_cap.add_argument("--upstream-var", help="Optional R variable name holding pre-plot upstream data frame")
    p_cap.add_argument("--sources", help="Comma-separated extra source file paths to snapshot")
    p_cap.add_argument("--no-audit", action="store_true", help="Skip automatic 4-Gate audit after capture")
    p_cap.add_argument("--export-html", nargs="?", const="__AUTO__", default=None, help="Also export self-contained .gloss.html (optional path)")
    p_cap.add_argument("--no-project-index", action="store_true", help="Skip updating .gloss-project.json")
    p_cap.add_argument("--timeout", type=int, default=120, help="R execution timeout in seconds")
    p_cap.add_argument("--json-out", help="Optional JSON summary output file")

    # 17. doctor (Self-diagnostics)
    p_doc = sub.add_parser("doctor", help="Verify runtime, MCP server, canvas container, bundled skills, and workspace .gloss objects.")
    p_doc.add_argument("project_dir", nargs="?", help="Optional workspace directory to scan")
    p_doc.add_argument("--out", help="Optional JSON output file")

    # 18. comment (Spatial Comments anchored to canvas points, regions, or entities)
    p_cmt = sub.add_parser("comment", help="List, add, reply to, resolve, reopen, or delete spatial comments on .gloss figures.")
    csub = p_cmt.add_subparsers(dest="comment_cmd", required=True)

    pc_ls = csub.add_parser("list", help="List spatial comments on a figure or across an entire project directory.")
    pc_ls.add_argument("target", nargs="?", default=".", help="Path to a .gloss bundle or project directory (default '.')")
    pc_ls.add_argument("--status", choices=["all", "open", "resolved"], default="all")
    pc_ls.add_argument("--work-dir", help="Custom .gloss.work directory")
    pc_ls.add_argument("--out", help="Optional JSON output file")

    pc_add = csub.add_parser("add", help="Add a spatial comment anchored to a figure point, region, or entities.")
    pc_add.add_argument("bundle", help="Path to .gloss bundle")
    pc_add.add_argument("--body", required=True, help="Comment text")
    pc_add.add_argument("--author", default="user", help="Author label (default 'user')")
    pc_add.add_argument("--entities", help="Comma-separated entity labels")
    pc_add.add_argument("--elements", help="Comma-separated SVG element IDs")
    pc_add.add_argument("--point", help="SVG point coordinates 'x,y'")
    pc_add.add_argument("--box", help="SVG bounding box 'x0,y0,x1,y1'")
    pc_add.add_argument("--anchor", help="Raw JSON anchor object (overrides --point/--box/--entities/--elements)")
    pc_add.add_argument("--view-id", default="original", help="Active view ID when commenting")
    pc_add.add_argument("--work-dir", help="Custom .gloss.work directory")
    pc_add.add_argument("--out", help="Optional JSON output file")

    pc_rep = csub.add_parser("reply", help="Reply to an existing spatial comment (and optionally resolve it).")
    pc_rep.add_argument("bundle", help="Path to .gloss bundle")
    pc_rep.add_argument("--id", required=True, dest="comment_id", help="Comment ID (e.g. C1, #1, or 1)")
    pc_rep.add_argument("--body", required=True, help="Reply text")
    pc_rep.add_argument("--author", default="agent", help="Author label (default 'agent')")
    pc_rep.add_argument("--resolve", action="store_true", help="Also mark comment as resolved")
    pc_rep.add_argument("--artifacts", help="Comma-separated linked artifact IDs")
    pc_rep.add_argument("--views", help="Comma-separated linked view IDs")
    pc_rep.add_argument("--work-dir", help="Custom .gloss.work directory")
    pc_rep.add_argument("--out", help="Optional JSON output file")

    pc_res = csub.add_parser("resolve", help="Mark a spatial comment as resolved.")
    pc_res.add_argument("bundle", help="Path to .gloss bundle")
    pc_res.add_argument("--id", required=True, dest="comment_id", help="Comment ID (e.g. C1 or 1)")
    pc_res.add_argument("--work-dir", help="Custom .gloss.work directory")
    pc_res.add_argument("--out", help="Optional JSON output file")

    pc_reo = csub.add_parser("reopen", help="Reopen a resolved spatial comment.")
    pc_reo.add_argument("bundle", help="Path to .gloss bundle")
    pc_reo.add_argument("--id", required=True, dest="comment_id", help="Comment ID (e.g. C1 or 1)")
    pc_reo.add_argument("--work-dir", help="Custom .gloss.work directory")
    pc_reo.add_argument("--out", help="Optional JSON output file")

    pc_rm = csub.add_parser("rm", help="Delete a spatial comment.")

    # 19. grammar (Living Figure Grammar capability detection, auto-composition & 6-gate validation)
    p_grm = sub.add_parser("grammar", help="Inspect capabilities, auto-compose, or validate `gloss-living/v1` UI specs.")
    grsub = p_grm.add_subparsers(dest="grammar_cmd", required=True)

    pg_ins = grsub.add_parser("inspect", help="Detect structural & epistemic capabilities of a figure or project space.")
    pg_ins.add_argument("target", help="Path to a .gloss bundle or project directory")
    pg_ins.add_argument("--work-dir", help="Custom .gloss.work directory")
    pg_ins.add_argument("--out", help="Optional JSON output file")

    pg_cmp = grsub.add_parser("compose", help="Auto-compose a budget-compliant `gloss-living/v1` spec from detected capabilities.")
    pg_cmp.add_argument("target", help="Path to a .gloss bundle or project directory")
    pg_cmp.add_argument("--surface", choices=["auto", "workbench", "manuscript-plate", "scrolly-story", "figure-graph"], default="auto")
    pg_cmp.add_argument("--work-dir", help="Custom .gloss.work directory")
    pg_cmp.add_argument("--out", help="Optional JSON output file")

    pg_val = grsub.add_parser("validate", help="Run all 6 anti-abuse grammar gates on a `gloss-living/v1` spec JSON.")
    pg_val.add_argument("target", help="Path to a .gloss bundle or project directory")
    pg_val.add_argument("spec", help="Path to spec JSON file or inline JSON string")
    pg_val.add_argument("--work-dir", help="Custom .gloss.work directory")
    pg_val.add_argument("--out", help="Optional JSON output file")
    pc_rm.add_argument("bundle", help="Path to .gloss bundle")
    pc_rm.add_argument("--id", required=True, dest="comment_id", help="Comment ID (e.g. C1 or 1)")
    pc_rm.add_argument("--work-dir", help="Custom .gloss.work directory")
    pc_rm.add_argument("--out", help="Optional JSON output file")

    pc_imp = csub.add_parser("import", help="Merge a lightweight .gloss-comments.json review receipt into .gloss.work/.")
    pc_imp.add_argument("target", help="Path to .gloss bundle or project directory")
    pc_imp.add_argument("receipt_file", help="Path to exported .gloss-comments.json review file")
    pc_imp.add_argument("--work-dir", help="Custom .gloss.work directory")
    pc_imp.add_argument("--out", help="Optional JSON output file")

    pc_mig = csub.add_parser("migrate", help="Migrate spatial comments from an old .gloss figure onto an updated .gloss figure.")
    pc_mig.add_argument("old_bundle", help="Previous version .gloss bundle")
    pc_mig.add_argument("new_bundle", help="Updated version .gloss bundle")
    pc_mig.add_argument("--out", help="Optional JSON output file")

    pc_cnf = csub.add_parser("confirm", help="Confirm or re-bind a PENDING_CONFIRMATION comment thread.")
    pc_cnf.add_argument("bundle", help="Path to .gloss bundle")
    pc_cnf.add_argument("--id", required=True, dest="comment_id")
    pc_cnf.add_argument("--anchor", help="Optional updated JSON anchor")
    pc_cnf.add_argument("--work-dir", help="Custom .gloss.work directory")
    pc_cnf.add_argument("--out", help="Optional JSON output file")

    # 20. plugins (List registered domain plugins or run deterministic plugin operators)
    p_plg = sub.add_parser("plugins", help="List registered domain plugins or invoke deterministic domain operators.")
    plsub = p_plg.add_subparsers(dest="plugins_cmd", required=True)

    ppl_ls = plsub.add_parser("list", help="List all registered backend domain plugins.")
    ppl_ls.add_argument("--out", help="Optional JSON output file")

    ppl_op = plsub.add_parser("run", help="Run a deterministic operator exposed by a registered domain plugin.")
    ppl_op.add_argument("bundle", help="Path to .gloss bundle")
    ppl_op.add_argument("plugin_id", help="Registered plugin ID (e.g. phylogeny, perturbation, spatial)")
    ppl_op.add_argument("operator", help="Operator name (e.g. root_to_tip, guide_concordance, spatial_autocorrelation)")
    ppl_op.add_argument("--args", help="Optional JSON object of operator arguments")
    ppl_op.add_argument("--out", help="Optional JSON output file")

    # 21. feedback (Closed-loop RefinementFeedbackPacket compiler & cross-generation ConvergenceReceipt)
    p_fb = sub.add_parser("feedback", help="Compile closed-loop refinement feedback packets and evaluate cross-generation convergence.")
    fbsub = p_fb.add_subparsers(dest="feedback_cmd", required=True)

    pfb_cmp = fbsub.add_parser("compile", help="Compile a RefinementFeedbackPacket (domain diagnostics + human comments) for Agent recomputation.")
    pfb_cmp.add_argument("bundle", help="Path to .gloss bundle")
    pfb_cmp.add_argument("--no-comments", action="store_true", help="Exclude open spatial comments")
    pfb_cmp.add_argument("--no-save", action="store_true", help="Do not persist packet into .gloss.work/feedback_packets/")
    pfb_cmp.add_argument("--work-dir", help="Custom .gloss.work directory")
    pfb_cmp.add_argument("--out", help="Optional JSON output file")

    pfb_ls = fbsub.add_parser("list", help="List persisted feedback packets in .gloss.work/feedback_packets/.")
    pfb_ls.add_argument("bundle", help="Path to .gloss bundle")
    pfb_ls.add_argument("--work-dir", help="Custom .gloss.work directory")
    pfb_ls.add_argument("--out", help="Optional JSON output file")

    pfb_cv = fbsub.add_parser("converge", help="Evaluate parent v(k-1) -> child v(k) diagnostic convergence & funnel disclosure.")
    pfb_cv.add_argument("parent", help="Path to parent .gloss bundle")
    pfb_cv.add_argument("child", help="Path to child .gloss bundle")
    pfb_cv.add_argument("--feedback-id", help="Optional parent FeedbackPacket ID (e.g. FB-001)")
    pfb_cv.add_argument("--no-save", action="store_true", help="Do not persist convergence.json in child .gloss.work/")
    pfb_cv.add_argument("--work-dir", help="Custom child .gloss.work directory")
    pfb_cv.add_argument("--out", help="Optional JSON output file")

    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    fmt = getattr(args, "output_format", "json")

    def emit(result: dict[str, Any], out_path: str | None = None) -> int:
        return _emit(result, out_path=out_path, fail_on_warn=args.fail_on_warn, fmt=fmt)

    try:
        if args.cmd == "inspect":
            res = inspect_bundle(args.bundle)
            return emit(res, args.out)

        if args.cmd == "audit":
            claims = _parse_json_arg(args.claims)
            res = audit_bundle(
                args.bundle,
                claims=claims,
                parent_bundle=args.parent,
                strict=args.strict,
                include_perceptual=bool(args.perceptual),
                derived_svg_path=args.derived_svg,
            )
            return emit(res, args.out)

        if args.cmd == "diff-lineage":
            res = diff_lineage(args.parent, args.child)
            return emit(res, args.out)

        if args.cmd == "diff":
            raw_cl = _parse_json_arg(args.claims) if args.claims else None
            eff_claims = (raw_cl.get("claims") if isinstance(raw_cl, dict) else raw_cl) if raw_cl is not None else None
            ms_list = list(args.manuscript or [])
            res = diff_figures(
                args.old_bundle,
                args.new_bundle,
                claims=eff_claims,
                manuscript_files=ms_list if ms_list else None,
                save=bool(args.save),
                work_dir=args.work_dir,
                revision_id=args.revision_id,
            )
            if args.markdown and res.get("summary_markdown"):
                print(res["summary_markdown"])
                if not res.get("ok", True) or res.get("gate_status") == "FAIL":
                    return 1
                if args.fail_on_warn and res.get("gate_status") == "WARN":
                    return 2
                return 0
            return emit(res, args.out)

        if args.cmd == "view":
            if args.view_cmd == "profiles":
                res = {
                    "ok": True,
                    "gate_status": "PASS",
                    "profiles": {k: v["description"] for k, v in THEME_PROFILES.items()},
                }
                return emit(res, args.out)
            if args.view_cmd == "compile":
                ops = _parse_json_arg(args.ops)
                res = compile_view(
                    args.bundle,
                    view_id=args.view_id,
                    profile=args.profile,
                    operations=ops,
                    out_dir=args.out_dir,
                    authorize_gates=args.authorize_gate,
                )
                return emit(res, args.out)
            if args.view_cmd == "replay":
                res = replay_view(
                    args.spec,
                    target_bundle=args.target_bundle,
                    out_dir=args.out_dir,
                    view_id=args.view_id,
                    authorize_gates=args.authorize_gate,
                    preview_only=bool(args.preview),
                    tol_pt=args.tol_pt,
                )
                return emit(res, args.out)
            if args.view_cmd == "verify":
                res = verify_view(
                    args.bundle,
                    args.derived_svg,
                    receipt_path=args.receipt,
                    write_receipt_path=args.write_receipt,
                    authorized_gates=args.authorize_gate,
                    tol_pt=args.tol_pt,
                )
                return emit(res, args.out)
            if args.view_cmd == "promote":
                ed_doc = _parse_json_arg(args.edits) if args.edits else None
                res = promote_canvas_edits(
                    args.bundle,
                    edit_doc=ed_doc,
                    view_id=args.view_id,
                    out_dir=args.out_dir,
                )
                return emit(res, args.out)
            if args.view_cmd == "check-visual":
                res = check_svg_visual(
                    args.svg_path,
                    out_dir=args.out_dir,
                    min_text_px=args.min_text_px,
                )
                return emit(res, args.out)

        if args.cmd == "focus":
            if args.focus_cmd == "decode":
                bx = [float(x) for x in args.box.split(",")] if args.box else None
                els = [x.strip() for x in args.elements.split(",") if x.strip()] if args.elements else None
                res = focus_decode(
                    args.bundle,
                    box=bx,
                    normalized_box=args.normalized,
                    element_ids=els,
                    tree_id=args.tree_id,
                    tree_node_id=args.tree_node,
                    note=args.note,
                    save_focus_id=args.save,
                    work_dir=args.work_dir,
                )
                return emit(res, args.out)
            if args.focus_cmd == "locate":
                ents = [x.strip() for x in args.entities.split(",") if x.strip()] if args.entities else None
                rids = [int(x.strip()) for x in args.rows.split(",") if x.strip()] if args.rows else None
                res = focus_locate(
                    args.bundle,
                    entities=ents,
                    entity_role=args.role,
                    table_id=args.table,
                    row_ids=rids,
                    note=args.note,
                    svg_out=args.svg_out,
                )
                return emit(res, args.out)

        if args.cmd == "work":
            if args.work_cmd == "init":
                return emit(init_workspace(args.bundle, work_dir=args.work_dir), args.out)
            if args.work_cmd == "show":
                return emit(read_workspace(args.bundle, work_dir=args.work_dir), args.out)
            if args.work_cmd == "add-evidence":
                anchors = _parse_json_arg(args.anchors)
                res = add_evidence(
                    args.bundle,
                    domain=args.domain,
                    title=args.title,
                    claim_summary=args.summary,
                    source_uri=args.source_uri,
                    anchors=anchors,
                    category=args.category,
                    work_dir=args.work_dir,
                )
                return emit(res, args.out)
            if args.work_cmd == "add-hypothesis":
                eids = [x.strip() for x in args.evidence_ids.split(",") if x.strip()] if args.evidence_ids else None
                chk = _parse_json_arg(args.check)
                res = upsert_hypothesis(
                    args.bundle,
                    statement=args.statement,
                    focus_id=args.focus_id,
                    supporting_evidence_ids=eids,
                    check_spec=chk,
                    hypothesis_id=args.hypothesis_id,
                    work_dir=args.work_dir,
                )
                return emit(res, args.out)
            if args.work_cmd == "reverify":
                chk = _parse_json_arg(args.check)
                res = reverify_hypothesis(args.bundle, hypothesis_id=args.hypothesis_id, check_spec=chk, work_dir=args.work_dir)
                return emit(res, args.out)
            if args.work_cmd == "plan":
                f_ents = [x.strip() for x in args.focus_entities.split(",") if x.strip()] if args.focus_entities else None
                cands = _parse_json_arg(args.candidates) if args.candidates else None
                cwhere = _parse_json_arg(args.control_where) if args.control_where else None
                res = propose_investigation_plan(
                    args.bundle,
                    focus_id=args.focus_id,
                    focus_entities=f_ents,
                    candidate_explanations=cands,
                    control_where=cwhere,
                    table_id=args.table_id,
                    layer_key=args.layer_key,
                    work_dir=args.work_dir,
                    save=bool(args.save),
                )
                return emit(res, args.out)
            if args.work_cmd == "decide":
                spawned = [x.strip() for x in args.spawned.split(",") if x.strip()] if args.spawned else None
                res = record_decision(
                    args.bundle,
                    target_id=args.target_id,
                    disposition=args.disposition,
                    rationale=args.rationale,
                    reviewer=args.reviewer,
                    decision_type=args.decision_type,
                    spawned_capture_ids=spawned,
                    work_dir=args.work_dir,
                )
                return emit(res, args.out)
            if args.work_cmd == "accrete":
                res = accrete_context(
                    args.bundle,
                    kind=args.kind,
                    title=args.title,
                    summary=args.summary,
                    source_uri=args.source_uri,
                    stage=args.stage,
                    epistemic_tag=args.tag,
                    entity_id=args.entity_id,
                    attributes=_parse_json_arg(args.attributes),
                    anchors=_parse_json_arg(args.anchors),
                    added_by=args.added_by,
                )
                return emit(res, args.out)
            if args.work_cmd == "drive":
                res = drive_workbench(args.bundle, command=_parse_json_arg(args.command), agent_name=args.agent)
                return emit(res, args.out)
            if args.work_cmd == "inbox":
                res = read_agent_inbox(
                    args.bundle,
                    only_pending=not args.all,
                    resolve_request_id=args.resolve,
                    resolution_note=args.note,
                )
                return emit(res, args.out)
            if args.work_cmd == "mount-ui":
                spec_doc = _parse_json_arg(args.spec) or {}
                views = _parse_json_arg(args.views) if args.views else spec_doc.get("views")
                controls = _parse_json_arg(args.controls) if args.controls else spec_doc.get("controls")
                layout = _parse_json_arg(args.layout) if args.layout else spec_doc.get("layout")
                res = mount_ai_ui(
                    args.bundle,
                    views=views,
                    controls=controls,
                    layout=layout,
                    replace=args.replace,
                    added_by=args.added_by,
                )
                return emit(res, args.out)

        if args.cmd == "project":
            if args.project_cmd == "index":
                return emit(build_project_index(args.project_dir), args.out)
            if args.project_cmd == "lookup":
                ents = [x.strip() for x in args.entities.split(",") if x.strip()]
                return emit(
                    lookup_project_entities(args.project_dir, ents, entity_role=args.role, refresh=args.refresh),
                    args.out,
                )

        if args.cmd == "export-living":
            raw_cl = _parse_json_arg(args.claims) if args.claims else None
            eff_claims = (raw_cl.get("claims") if isinstance(raw_cl, dict) else raw_cl) if raw_cl is not None else None
            eff_cols = None
            if args.allowed_columns:
                raw_ac = args.allowed_columns.strip()
                if raw_ac.startswith("{") or raw_ac.startswith("[") or Path(raw_ac).is_file():
                    eff_cols = _parse_json_arg(raw_ac)
                else:
                    eff_cols = [c.strip() for c in raw_ac.split(",") if c.strip()]
            res = export_living_unit(
                args.bundle,
                out_html_path=args.out_html,
                view_dir=args.view_dir,
                work_dir=args.work_dir,
                project_dir=args.project_dir,
                claims=eff_claims,
                include_project_crystals=not args.single_figure,
                compress=(False if args.no_compress else (True if args.compress else "auto")),
                surface=args.surface,
                block_on_claim_fail=bool(args.block_on_claim_fail),
                share_mode=args.share_mode,
                preview_only=bool(args.preview),
                allow_public=bool(args.allow_public),
                max_project_figures=int(args.max_figures),
                allowed_columns=eff_cols,
                include_comments=bool(args.include_comments),
                include_evidence=bool(args.include_evidence),
                full_grid=bool(args.full_grid),
                answer_plans=_parse_json_arg(args.answer_plans),
            )
            return emit(res, args.out)

        if args.cmd == "open":
            if args.foreground:
                serve_workbench(
                    args.target,
                    host=args.host,
                    port=args.port,
                    open_browser=not args.no_browser,
                )
                return 0
            res = ensure_webapp_daemon(
                args.target,
                host=args.host,
                port=args.port,
                surface=args.surface,
                open_browser=not args.no_browser,
            )
            return emit(res, args.out)

        if args.cmd == "server":
            if args.server_cmd == "status":
                return emit(daemon_status(), args.out)
            if args.server_cmd == "stop":
                return emit(stop_daemon(), args.out)

        if args.cmd == "graph":
            if args.graph_cmd == "build":
                g = build_semantic_graph(args.project_dir, write_cache=True, refresh=args.refresh)
                res = {"ok": True, "gate_status": "PASS", "stats": g["stats"], "cache_path": g["cache_path"], "narrative_order": g["narrative_order"]}
                return emit(res, args.out)
            if args.graph_cmd == "read":
                res = read_semantic_graph(
                    args.project_dir,
                    mode=args.mode,
                    node_id=args.node_id,
                    source_id=args.source_id,
                    target_id=args.target_id,
                    query=args.query,
                    hops=args.hops,
                )
                if args.tree and res.get("tree_text"):
                    print(res["tree_text"])
                    return 0 if res.get("ok") else 1
                return emit(res, args.out)
            if args.graph_cmd == "digest":
                res = build_graph_digest(args.project_dir, max_tokens=args.max_tokens)
                if args.raw:
                    print(res["digest"])
                    return 0
                return emit(res, args.out)

        if args.cmd == "space":
            return emit(inspect_space(args.target, work_dir=args.work_dir), args.out)

        if args.cmd == "query":
            cols = [c.strip() for c in args.columns.split(",") if c.strip()] if args.columns else None
            where = _parse_json_arg(args.where)
            res = query_bundle(
                args.bundle,
                kind=args.kind,
                table_id=args.table_id,
                columns=cols,
                where=where,
                search=args.search,
                sort_by=args.sort_by,
                descending=args.desc,
                offset=args.offset,
                limit=args.limit,
                path=args.path,
                start_line=args.start_line,
                section=args.section,
                role=args.role,
                panel_id=args.panel_id,
                prefix=args.prefix,
            )
            return emit(res, args.out)

        if args.cmd == "artifact":
            if args.artifact_cmd in ("save-unit", "unit", "open-unit", "export-unit"):
                from .research_units import export_unit, open_unit, project_unit, save_unit

                if args.artifact_cmd == "save-unit":
                    result = save_unit(args.target, args.unit_id, plan=_parse_json_arg(args.plan),
                                       unit_revision=args.unit_revision, review=_parse_json_arg(args.review),
                                       task_id=args.task_id, base_revision=args.base_revision, base_snapshot=args.base_snapshot)
                elif args.artifact_cmd == "export-unit":
                    result = export_unit(args.target, args.unit_id, args.out, share_mode=args.share_mode,
                                         allow_public=args.allow_public, expect_digest=args.expect_digest)
                elif args.artifact_cmd == "open-unit":
                    result = open_unit(args.target, args.unit_id, args.share_mode, open_browser=not args.no_browser)
                else:
                    result = project_unit(args.target, args.unit_id, args.share_mode)
                return emit(result, None)
            if args.artifact_cmd in ("live", "publish", "close"):
                from .daemon import live_answer_command

                return emit(live_answer_command(args.target, args.artifact_cmd,
                            plan=_parse_json_arg(args.plan) if args.artifact_cmd == "publish" else None,
                            task_id=getattr(args, "task_id", None), base_revision=getattr(args, "base_revision", None),
                            base_snapshot=getattr(args, "base_snapshot", None)), None)
            if args.artifact_cmd in ("context", "preview"):
                from .answers import answer_context, preview_answer

                if args.out and any(p.name.endswith((".gloss", ".gloss.zip")) for p in
                                    (Path(args.out).resolve(), *Path(args.out).resolve().parents)):
                    return emit({"ok": False, "gate_status": "FAIL", "error_code": "ERR_MUTATE_READONLY_CRYSTAL",
                                 "summary": "Choose an output path outside the source crystal."})
                if args.artifact_cmd == "context":
                    return emit(answer_context(args.target, args.question, _parse_json_arg(args.focus)), args.out)
                return emit(preview_answer(args.target, _parse_json_arg(args.plan)), args.out)
            if args.artifact_cmd == "put":
                if args.content_file:
                    content_val: Any = Path(args.content_file).read_text(encoding="utf-8")
                    inferred_fname = args.filename or Path(args.content_file).name
                elif args.stdin:
                    content_val = sys.stdin.read()
                    inferred_fname = args.filename
                elif args.content is not None:
                    content_val = args.content
                    inferred_fname = args.filename
                else:
                    return emit(
                        {
                            "ok": False,
                            "gate_status": "FAIL",
                            "error_code": "MISSING_ARTIFACT_CONTENT",
                            "summary": "Provide one of --content, --file, or --stdin.",
                            "retry_guidance": "Pass --file path/to/widget.html, --content '...', or pipe via --stdin.",
                        },
                        args.out,
                    )
                tags = [t.strip() for t in args.tags.split(",") if t.strip()] if args.tags else None
                res = put_artifact(
                    args.target,
                    artifact_id=args.artifact_id,
                    content=content_val,
                    kind=args.kind,
                    title=args.title,
                    summary=args.summary,
                    mime_type=args.mime_type,
                    filename=inferred_fname,
                    slot=args.slot,
                    anchors=_parse_json_arg(args.anchors),
                    tags=tags,
                    metadata=_parse_json_arg(args.metadata),
                    author=args.author,
                    work_dir=args.work_dir,
                )
                return emit(res, args.out)
            if args.artifact_cmd == "list":
                res = list_artifacts(
                    args.target,
                    kind=args.kind,
                    slot=args.slot,
                    tag=args.tag,
                    include_content=args.include_content,
                    work_dir=args.work_dir,
                )
                return emit(res, args.out)
            if args.artifact_cmd == "get":
                res = get_artifact(args.target, args.artifact_id, work_dir=args.work_dir)
                if args.raw and res.get("ok"):
                    sys.stdout.write(str(res.get("content", "")))
                    return 0
                return emit(res, args.out)
            if args.artifact_cmd == "rm":
                res = delete_artifact(args.target, args.artifact_id, work_dir=args.work_dir)
                return emit(res, args.out)

        if args.cmd == "mcp":
            if args.mcp_cmd == "serve":
                from .ecosystem import find_repo_root

                repo = find_repo_root()
                if repo is not None:
                    mcp_src = str(repo / "packages" / "mcp" / "src")
                    if mcp_src not in sys.path:
                        sys.path.insert(0, mcp_src)
                from gloss_mcp.server import main as mcp_main

                mcp_argv = ["--transport", args.transport, "--host", args.host, "--port", str(args.port)]
                return mcp_main(mcp_argv)
            if args.mcp_cmd == "config":
                res = generate_mcp_config(
                    client=args.client,
                    server_name=args.server_name,
                    transport=args.transport,
                    host=args.host,
                    port=args.port,
                    write_path=args.write_path,
                )
                if args.raw and res.get("ok"):
                    if res.get("format") == "toml":
                        sys.stdout.write(res["rendered"])
                    else:
                        print(json.dumps(res["config"], indent=2, ensure_ascii=False))
                    return 0
                return emit(res, args.out)

        if args.cmd == "skills":
            if args.skills_cmd == "list":
                return emit(list_skills(), args.out)
            if args.skills_cmd == "show":
                res = read_skill(args.name, ref_path=getattr(args, "ref_path", None))
                if args.raw and res.get("ok"):
                    sys.stdout.write(res["content"])
                    return 0
                return emit(res, args.out)
            if args.skills_cmd == "install":
                sk_list = [s.strip() for s in args.skills.split(",") if s.strip()] if args.skills else None
                res = install_skills(
                    target=args.target,
                    scope=args.scope,
                    project_dir=args.project_dir,
                    dest_dir=args.dest_dir,
                    mode=args.mode,
                    skill_names=sk_list,
                    force=args.force,
                )
                return emit(res, args.out)

        if args.cmd == "hook":
            if args.hook_cmd == "session-start":
                res = run_session_start_hook(args.project_dir, max_tokens=args.max_tokens)
                if args.raw:
                    if res.get("found") and res.get("digest"):
                        print(res["digest"])
                    return 0
                return emit(res, args.out)
            if args.hook_cmd == "user-prompt":
                res = run_user_prompt_hook(
                    args.project_dir,
                    max_tokens=args.max_tokens,
                    selection_max_age_sec=args.max_age,
                )
                if args.raw:
                    if res.get("found") and res.get("digest"):
                        print(res["digest"])
                    return 0
                return emit(res, args.out)
            if args.hook_cmd == "config":
                res = generate_hook_config(client=args.client)
                if args.raw and res.get("ok"):
                    print(json.dumps(res["config"], indent=2, ensure_ascii=False))
                    return 0
                return emit(res, args.out)

        if args.cmd == "rules":
            res = generate_agent_rules(client=args.client, write_path=args.write_path)
            if args.raw and res.get("ok"):
                sys.stdout.write(res["content"])
                return 0
            return emit(res, args.out)

        if args.cmd == "capture":
            ent_map = _parse_json_arg(args.entities) if args.entities else None
            src_list = [s.strip() for s in args.sources.split(",") if s.strip()] if args.sources else None
            exp_html: str | bool = False
            if args.export_html == "__AUTO__":
                exp_html = True
            elif args.export_html:
                exp_html = args.export_html
            res = capture_r_figure(
                args.bundle_out,
                script_path=args.script_path,
                r_code=args.r_code,
                plot_var=args.plot_var,
                working_dir=args.cwd,
                width=args.width,
                height=args.height,
                dense=args.dense,
                engine=args.engine,
                entities=ent_map,
                parent=args.parent,
                upstream_var=args.upstream_var,
                sources=src_list,
                run_audit=not args.no_audit,
                export_html=exp_html,
                update_project_index=not args.no_project_index,
                timeout=args.timeout,
            )
            return emit(res, args.json_out)

        if args.cmd == "doctor":
            return emit(run_doctor(args.project_dir), args.out)

        if args.cmd == "comment":
            if args.comment_cmd == "list":
                return emit(list_comments(args.target, status=args.status, work_dir=args.work_dir), args.out)
            if args.comment_cmd == "add":
                anchor = _parse_json_arg(args.anchor) if args.anchor else {}
                if not args.anchor:
                    if args.point:
                        anchor["point_pt"] = [float(x) for x in args.point.split(",")]
                    if args.box:
                        anchor["box_pt"] = [float(x) for x in args.box.split(",")]
                    if args.entities:
                        anchor["entities"] = [x.strip() for x in args.entities.split(",") if x.strip()]
                    if args.elements:
                        anchor["element_ids"] = [x.strip() for x in args.elements.split(",") if x.strip()]
                    if args.view_id:
                        anchor["view_id"] = args.view_id
                res = add_comment(
                    args.bundle,
                    body=args.body,
                    author=args.author,
                    anchor=anchor,
                    work_dir=args.work_dir,
                )
                return emit(res, args.out)
            if args.comment_cmd == "reply":
                l_arts = [x.strip() for x in args.artifacts.split(",") if x.strip()] if args.artifacts else None
                l_views = [x.strip() for x in args.views.split(",") if x.strip()] if args.views else None
                res = reply_comment(
                    args.bundle,
                    comment_id=args.comment_id,
                    body=args.body,
                    author=args.author,
                    resolve=args.resolve,
                    linked_artifacts=l_arts,
                    linked_views=l_views,
                    work_dir=args.work_dir,
                )
                return emit(res, args.out)
            if args.comment_cmd == "resolve":
                return emit(set_comment_status(args.bundle, args.comment_id, status="resolved", work_dir=args.work_dir), args.out)
            if args.comment_cmd == "reopen":
                return emit(set_comment_status(args.bundle, args.comment_id, status="open", work_dir=args.work_dir), args.out)
            if args.comment_cmd == "rm":
                return emit(delete_comment(args.bundle, args.comment_id, work_dir=args.work_dir), args.out)
            if args.comment_cmd == "import":
                return emit(import_comments(args.target, args.receipt_file, work_dir=args.work_dir), args.out)
            if args.comment_cmd == "migrate":
                return emit(migrate_comments(args.old_bundle, args.new_bundle), args.out)
            if args.comment_cmd == "confirm":
                anc = _parse_json_arg(args.anchor) if args.anchor else None
                return emit(confirm_comment_migration(args.bundle, args.comment_id, new_anchor=anc, work_dir=args.work_dir), args.out)

        if args.cmd == "grammar":
            if args.grammar_cmd == "inspect":
                return emit(detect_capabilities(args.target, work_dir=args.work_dir), args.out)
            if args.grammar_cmd == "compose":
                return emit(auto_compose_living_spec(args.target, surface=args.surface, work_dir=args.work_dir), args.out)
            if args.grammar_cmd == "validate":
                spec_obj = _parse_json_arg(args.spec)
                return emit(validate_living_spec(args.target, spec_obj, work_dir=args.work_dir), args.out)

        if args.cmd == "plugins":
            if args.plugins_cmd == "list":
                return emit({"ok": True, "gate_status": "PASS", "plugins": list_plugins()}, args.out)
            if args.plugins_cmd == "run":
                op_args = _parse_json_arg(args.args) if args.args else {}
                return emit(run_plugin_operator(args.bundle, args.plugin_id, args.operator, op_args), args.out)

        if args.cmd == "feedback":
            if args.feedback_cmd == "compile":
                res = compile_feedback_packet(
                    args.bundle,
                    include_comments=not args.no_comments,
                    save=not args.no_save,
                    work_dir=args.work_dir,
                )
                return emit(res, args.out)
            if args.feedback_cmd == "list":
                return emit(list_feedback_packets(args.bundle, work_dir=args.work_dir), args.out)
            if args.feedback_cmd == "converge":
                res = evaluate_convergence(
                    args.parent,
                    args.child,
                    feedback_id=args.feedback_id,
                    save=not args.no_save,
                    work_dir=args.work_dir,
                )
                return emit(res, args.out)

    except Exception as exc:
        err = {
            "ok": False,
            "gate_status": "FAIL",
            "error_code": type(exc).__name__,
            "summary": str(exc),
        }
        print(json.dumps(err, indent=2), file=sys.stderr)
        return 1

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
