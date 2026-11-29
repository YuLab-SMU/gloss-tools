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
    add_evidence,
    audit_bundle,
    build_project_index,
    compile_view,
    diff_lineage,
    drive_workbench,
    export_living_unit,
    focus_decode,
    focus_locate,
    init_workspace,
    inspect_bundle,
    lookup_project_entities,
    mount_ai_ui,
    read_agent_inbox,
    read_workspace,
    record_decision,
    replay_view,
    reverify_hypothesis,
    serve_workbench,
    upsert_hypothesis,
    verify_view,
)


def _parse_json_arg(raw: str | None) -> Any:
    if not raw:
        return None
    p = Path(raw)
    if p.is_file():
        return json.loads(p.read_text(encoding="utf-8"))
    return json.loads(raw)


def _emit(result: dict[str, Any], out_path: str | None = None, fail_on_warn: bool = False) -> int:
    rendered = json.dumps(result, indent=2)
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
        description="gloss-tools: Semantic Presentation Engine, Investigation Probes & Trust Guardrails for .gloss crystals.",
    )
    parser.add_argument("--version", action="version", version=f"gloss-tools {__version__}")
    parser.add_argument("--fail-on-warn", action="store_true", help="Exit with code 2 when gate_status is WARN.")
    sub = parser.add_subparsers(dest="cmd", required=True)

    # 1. inspect
    p_ins = sub.add_parser("inspect", help="Progressive <4KB overview of a .gloss bundle.")
    p_ins.add_argument("bundle", help="Path to .gloss/, .gloss.zip, or .gloss.html")
    p_ins.add_argument("--out", help="Optional JSON output file")

    # 2. audit
    p_aud = sub.add_parser("audit", help="Run 4-Gate integrity, funnel, row-drop, claim & lineage verification.")
    p_aud.add_argument("bundle", help="Path to .gloss bundle")
    p_aud.add_argument("--claims", help="JSON string or file path of quantitative/methodological claims")
    p_aud.add_argument("--parent", help="Optional parent .gloss bundle for Gate D lineage diff")
    p_aud.add_argument("--strict", action="store_true", help="Treat silent OOB drops as FAIL")
    p_aud.add_argument("--out", help="Optional JSON output file")

    # 3. diff-lineage
    p_lin = sub.add_parser("diff-lineage", help="Compare parent and child .gloss crystals.")
    p_lin.add_argument("parent", help="Parent .gloss bundle")
    p_lin.add_argument("child", help="Child .gloss bundle")
    p_lin.add_argument("--out", help="Optional JSON output file")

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

    pv_rep = vsub.add_parser("replay", help="Replay a .gloss.view spec JSON onto an updated .gloss bundle.")
    pv_rep.add_argument("spec", help="Path to .gloss.view/specs/<view>.json")
    pv_rep.add_argument("--on", required=True, dest="target_bundle", help="Updated target .gloss bundle")
    pv_rep.add_argument("--view-id", help="Override view_id")
    pv_rep.add_argument("--out-dir", help="Custom .gloss.view output directory")
    pv_rep.add_argument("--out", help="Optional JSON output file")

    pv_ver = vsub.add_parser("verify", help="Verify mathematical data fidelity & legend sync on any derived SVG.")
    pv_ver.add_argument("bundle", help="Source .gloss bundle")
    pv_ver.add_argument("derived_svg", help="Derived SVG file path")
    pv_ver.add_argument("--receipt", help="Existing receipt JSON to cross-check")
    pv_ver.add_argument("--write-receipt", help="Write signed receipt JSON to path")
    pv_ver.add_argument("--tol-pt", type=float, default=0.05, help="Max affine residual tolerance in pt")
    pv_ver.add_argument("--authorize-gate", action="append", default=[], help="Explicitly authorize a gated contract")
    pv_ver.add_argument("--out", help="Optional JSON output file")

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

    pw_ev = wsub.add_parser("add-evidence", help="Attach anchored local_field or public_world evidence.")
    pw_ev.add_argument("bundle", help="Path to .gloss bundle")
    pw_ev.add_argument("--domain", required=True, choices=["local_field", "public_world"])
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

    pw_ui = wsub.add_parser("mount-ui", help="Mount generative AI-UI companion views and controls into .gloss.work/ai_ui.json.")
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
    p_exp.add_argument("--out", help="Optional JSON receipt output file")

    # 9. open (live interactive workbench)
    p_open = sub.add_parser("open", help="Launch interactive Dual-Mode Canvas Workbench in browser.")
    p_open.add_argument("target", help="Path to a .gloss bundle or a project directory containing .gloss figures")
    p_open.add_argument("--host", default="127.0.0.1")
    p_open.add_argument("--port", type=int, default=8765)
    p_open.add_argument("--no-browser", action="store_true", help="Do not auto-open system browser")

    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)

    try:
        if args.cmd == "inspect":
            res = inspect_bundle(args.bundle)
            return _emit(res, args.out, args.fail_on_warn)

        if args.cmd == "audit":
            claims = _parse_json_arg(args.claims)
            res = audit_bundle(args.bundle, claims=claims, parent_bundle=args.parent, strict=args.strict)
            return _emit(res, args.out, args.fail_on_warn)

        if args.cmd == "diff-lineage":
            res = diff_lineage(args.parent, args.child)
            return _emit(res, args.out, args.fail_on_warn)

        if args.cmd == "view":
            if args.view_cmd == "profiles":
                res = {
                    "ok": True,
                    "gate_status": "PASS",
                    "profiles": {k: v["description"] for k, v in THEME_PROFILES.items()},
                }
                return _emit(res, args.out, args.fail_on_warn)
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
                return _emit(res, args.out, args.fail_on_warn)
            if args.view_cmd == "replay":
                res = replay_view(args.spec, target_bundle=args.target_bundle, out_dir=args.out_dir, view_id=args.view_id)
                return _emit(res, args.out, args.fail_on_warn)
            if args.view_cmd == "verify":
                res = verify_view(
                    args.bundle,
                    args.derived_svg,
                    receipt_path=args.receipt,
                    write_receipt_path=args.write_receipt,
                    authorized_gates=args.authorize_gate,
                    tol_pt=args.tol_pt,
                )
                return _emit(res, args.out, args.fail_on_warn)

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
                return _emit(res, args.out, args.fail_on_warn)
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
                return _emit(res, args.out, args.fail_on_warn)

        if args.cmd == "work":
            if args.work_cmd == "init":
                return _emit(init_workspace(args.bundle, work_dir=args.work_dir), args.out, args.fail_on_warn)
            if args.work_cmd == "show":
                return _emit(read_workspace(args.bundle, work_dir=args.work_dir), args.out, args.fail_on_warn)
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
                return _emit(res, args.out, args.fail_on_warn)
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
                return _emit(res, args.out, args.fail_on_warn)
            if args.work_cmd == "reverify":
                chk = _parse_json_arg(args.check)
                res = reverify_hypothesis(args.bundle, hypothesis_id=args.hypothesis_id, check_spec=chk, work_dir=args.work_dir)
                return _emit(res, args.out, args.fail_on_warn)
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
                return _emit(res, args.out, args.fail_on_warn)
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
                return _emit(res, args.out, args.fail_on_warn)
            if args.work_cmd == "drive":
                res = drive_workbench(args.bundle, command=_parse_json_arg(args.command), agent_name=args.agent)
                return _emit(res, args.out, args.fail_on_warn)
            if args.work_cmd == "inbox":
                res = read_agent_inbox(
                    args.bundle,
                    only_pending=not args.all,
                    resolve_request_id=args.resolve,
                    resolution_note=args.note,
                )
                return _emit(res, args.out, args.fail_on_warn)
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
                return _emit(res, args.out, args.fail_on_warn)

        if args.cmd == "project":
            if args.project_cmd == "index":
                return _emit(build_project_index(args.project_dir), args.out, args.fail_on_warn)
            if args.project_cmd == "lookup":
                ents = [x.strip() for x in args.entities.split(",") if x.strip()]
                return _emit(
                    lookup_project_entities(args.project_dir, ents, entity_role=args.role, refresh=args.refresh),
                    args.out,
                    args.fail_on_warn,
                )

        if args.cmd == "export-living":
            res = export_living_unit(
                args.bundle,
                out_html_path=args.out_html,
                view_dir=args.view_dir,
                work_dir=args.work_dir,
                project_dir=args.project_dir,
            )
            return _emit(res, args.out, args.fail_on_warn)

        if args.cmd == "open":
            serve_workbench(
                args.target,
                host=args.host,
                port=args.port,
                open_browser=not args.no_browser,
            )
            return 0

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
