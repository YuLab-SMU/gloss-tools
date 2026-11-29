"""Dependency-free JSON-RPC 2.0 MCP Server & MCP App UI Resource Adapter (`gloss-mcp`, Module 04)."""

from __future__ import annotations

import json
import sys
from typing import Any

from gloss_tools import (
    THEME_PROFILES,
    __version__,
    accrete_context,
    add_evidence,
    audit_bundle,
    build_project_index,
    compile_view,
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
    upsert_hypothesis,
    verify_view,
)
from gloss_tools.living_unit import load_canvas_template

CANVAS_RESOURCE_URI = "ui://gloss/canvas"
MCP_PROTOCOL_VERSION = "2025-03-26"

TOOLS_MANIFEST: list[dict[str, Any]] = [
    {
        "name": "gloss_inspect",
        "description": "Progressive <4 KB semantic overview of a .gloss figure crystal (panels, layers, scales, entities, trees, silent drop alerts).",
        "inputSchema": {
            "type": "object",
            "properties": {
                "bundle_path": {"type": "string", "description": "Path to .gloss/, .gloss.zip, or .gloss.html"},
            },
            "required": ["bundle_path"],
        },
    },
    {
        "name": "gloss_audit",
        "description": "Run 4-Gate integrity, pre-plot funnel, silent NA/OOB row-drop, quantitative/errorbar claim, and parent lineage verification.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "bundle_path": {"type": "string"},
                "claims": {"type": "array", "items": {"type": "object"}},
                "parent_bundle": {"type": "string"},
                "strict": {"type": "boolean", "default": False},
            },
            "required": ["bundle_path"],
        },
    },
    {
        "name": "gloss_compile_view",
        "description": "Compile a constraint-safe publication/presentation view into .gloss.view with automatic mathematical fidelity gating.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "bundle_path": {"type": "string"},
                "view_id": {"type": "string"},
                "profile": {"type": "string", "enum": sorted(THEME_PROFILES.keys())},
                "operations": {"type": "array", "items": {"type": "object"}},
                "out_dir": {"type": "string"},
                "authorize_gates": {"type": "array", "items": {"type": "string"}},
            },
            "required": ["bundle_path"],
        },
    },
    {
        "name": "gloss_replay_view",
        "description": "Replay an existing declarative .gloss.view spec JSON onto an updated .gloss bundle.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "spec_path": {"type": "string"},
                "target_bundle": {"type": "string"},
                "view_id": {"type": "string"},
                "out_dir": {"type": "string"},
            },
            "required": ["spec_path", "target_bundle"],
        },
    },
    {
        "name": "gloss_verify_view",
        "description": "Independently verify data mark bijection, affine invariance, text conservation, and legend synchronization on any derived SVG.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "bundle_path": {"type": "string"},
                "derived_svg_path": {"type": "string"},
                "receipt_path": {"type": "string"},
                "write_receipt_path": {"type": "string"},
                "authorize_gates": {"type": "array", "items": {"type": "string"}},
                "tol_pt": {"type": "number", "default": 0.05},
            },
            "required": ["bundle_path", "derived_svg_path"],
        },
    },
    {
        "name": "gloss_focus_probe",
        "description": "Bidirectional crystallization probe: `decode` a canvas box/elements/dendrogram branch into entities & covariates, or `locate` entities back onto the canvas.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "action": {"type": "string", "enum": ["decode", "locate"], "default": "decode"},
                "bundle_path": {"type": "string"},
                "box": {"type": "array", "items": {"type": "number"}, "minItems": 4, "maxItems": 4},
                "normalized_box": {"type": "boolean", "default": False},
                "element_ids": {"type": "array", "items": {"type": "string"}},
                "tree_id": {"type": "string"},
                "tree_node_id": {"type": "string"},
                "entities": {"type": "array", "items": {"type": "string"}},
                "entity_role": {"type": "string"},
                "note": {"type": "string"},
                "save_focus_id": {"type": "string"},
                "svg_out": {"type": "string"},
            },
            "required": ["bundle_path"],
        },
    },
    {
        "name": "gloss_project_graph",
        "description": "Index or query cross-figure entity trajectories, feature values, drop statuses, and lineage across a project (.gloss-project.json).",
        "inputSchema": {
            "type": "object",
            "properties": {
                "action": {"type": "string", "enum": ["index", "lookup"], "default": "lookup"},
                "project_dir": {"type": "string"},
                "entities": {"type": "array", "items": {"type": "string"}},
                "entity_role": {"type": "string"},
                "refresh": {"type": "boolean", "default": False},
            },
            "required": ["project_dir"],
        },
    },
    {
        "name": "gloss_work_ledger",
        "description": "Read or update the four-tier epistemic sidecar (.gloss.work/): anchored evidence, data-reverified hypotheses (supports/refutes/unmeasured), and human decisions.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "action": {
                    "type": "string",
                    "enum": ["init", "read", "add_evidence", "upsert_hypothesis", "reverify_hypothesis", "record_decision"],
                },
                "bundle_path": {"type": "string"},
                "domain": {"type": "string", "enum": ["local_field", "public_world"]},
                "category": {"type": "string"},
                "title": {"type": "string"},
                "claim_summary": {"type": "string"},
                "source_uri": {"type": "string"},
                "anchors": {"type": "object"},
                "hypothesis_id": {"type": "string"},
                "focus_id": {"type": "string"},
                "statement": {"type": "string"},
                "supporting_evidence_ids": {"type": "array", "items": {"type": "string"}},
                "check_spec": {"type": "object"},
                "target_id": {"type": "string"},
                "disposition": {"type": "string", "enum": ["accepted", "ruled_out", "parked", "spawn_verification"]},
                "rationale": {"type": "string"},
                "reviewer": {"type": "string"},
                "spawned_capture_ids": {"type": "array", "items": {"type": "string"}},
            },
            "required": ["action", "bundle_path"],
        },
    },
    {
        "name": "gloss_open_canvas",
        "description": "Open the interactive Dual-Mode Investigation & Constrained Styling Canvas (MCP App UI + .gloss.html Living Research Unit).",
        "_meta": {"ui": {"resourceUri": CANVAS_RESOURCE_URI}},
        "inputSchema": {
            "type": "object",
            "properties": {
                "bundle_path": {"type": "string"},
                "out_html_path": {"type": "string"},
                "project_dir": {"type": "string"},
            },
            "required": ["bundle_path"],
        },
    },
    {
        "name": "gloss_accrete_context",
        "description": "Accrete rich external context onto a .gloss crystal seed: attach spatial `canvas_facet` badges tethered to visual clusters/axes or `entity_dossier` profiles onto specific entities.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "bundle_path": {"type": "string"},
                "kind": {"type": "string", "enum": ["canvas_facet", "entity_dossier"]},
                "stage": {"type": "integer", "default": 2, "description": "Crystal growth stage 1..5"},
                "epistemic_tag": {"type": "string", "enum": ["funnel", "context", "refutes", "supports", "view"], "default": "context"},
                "title": {"type": "string"},
                "summary": {"type": "string"},
                "source_uri": {"type": "string"},
                "entity_id": {"type": "string"},
                "attributes": {"type": "object"},
                "anchors": {"type": "object"},
                "dock_side": {"type": "string", "default": "auto"},
                "added_by": {"type": "string", "default": "agent"},
            },
            "required": ["bundle_path", "kind", "title", "summary", "source_uri"],
        },
    },
    {
        "name": "gloss_drive_workbench",
        "description": "Bidirectional Agent <-> Workbench control: `read_inbox` to inspect human visual brush questions, `resolve_inbox` to mark answered, or `drive` to push live viewport/spotlight/split/stage updates over SSE.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "action": {"type": "string", "enum": ["drive", "read_inbox", "resolve_inbox"], "default": "drive"},
                "bundle_path": {"type": "string"},
                "command": {"type": "object", "description": "Viewport state update (compare_mode, split_figure, selected_entities, probe_feature, growth_stage, inspector_tab, active_bottom_view, message)"},
                "agent_name": {"type": "string", "default": "gloss-agent"},
                "request_id": {"type": "string"},
                "resolution_note": {"type": "string"},
            },
            "required": ["bundle_path"],
        },
    },
    {
        "name": "gloss_mount_ui",
        "description": "Generative AI-UI Engine: dynamically author and mount figure-tailored reactive Companion View Components (`dossier_deck`, `facet_stream`, `parallel_metrics`, `cluster_explorer`, `matrix_lens`, or sandboxed `reactive_html` widgets bound to `window.glossUI`) and custom dynamic controls into `.gloss.work/ai_ui.json` without cluttering the pure graphic artboard.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "bundle_path": {"type": "string"},
                "views": {
                    "type": "array",
                    "description": "Independent element-reactive companion view specs (mounted in `bottom` or `right` dock; react instantaneously to canvas hover/click/brush).",
                    "items": {"type": "object"},
                },
                "controls": {
                    "type": "array",
                    "description": "Figure-grammar-tailored AI-UI control specs (`entity_filter_chips`, `metric_threshold_slider`, `cluster_cut_slider`, `quick_spotlight_buttons`, `style_preset_chips`).",
                    "items": {"type": "object"},
                },
                "layout": {"type": "object", "description": "Optional companion dock layout state, e.g. {'bottom_dock_open': True, 'active_bottom_view': '...'}"},
                "replace": {"type": "boolean", "default": False},
                "added_by": {"type": "string", "default": "agent:ai-ui"},
            },
            "required": ["bundle_path"],
        },
    },
]


def call_mcp_tool(name: str, arguments: dict[str, Any] | None = None) -> dict[str, Any]:
    """Execute one of the 9 gated semantic tools and return structured MCP tool result."""
    args = arguments or {}
    meta: dict[str, Any] | None = None

    try:
        if name == "gloss_inspect":
            payload = inspect_bundle(args["bundle_path"])
        elif name == "gloss_audit":
            payload = audit_bundle(
                args["bundle_path"],
                claims=args.get("claims"),
                parent_bundle=args.get("parent_bundle"),
                strict=bool(args.get("strict", False)),
            )
        elif name == "gloss_compile_view":
            payload = compile_view(
                args["bundle_path"],
                view_id=args.get("view_id"),
                profile=args.get("profile"),
                operations=args.get("operations"),
                out_dir=args.get("out_dir"),
                authorize_gates=args.get("authorize_gates"),
            )
        elif name == "gloss_replay_view":
            payload = replay_view(
                args["spec_path"],
                target_bundle=args["target_bundle"],
                view_id=args.get("view_id"),
                out_dir=args.get("out_dir"),
            )
        elif name == "gloss_verify_view":
            payload = verify_view(
                args["bundle_path"],
                args["derived_svg_path"],
                receipt_path=args.get("receipt_path"),
                write_receipt_path=args.get("write_receipt_path"),
                authorized_gates=args.get("authorize_gates"),
                tol_pt=float(args.get("tol_pt", 0.05)),
            )
        elif name == "gloss_focus_probe":
            act = args.get("action", "decode")
            if act == "locate":
                payload = focus_locate(
                    args["bundle_path"],
                    entities=args.get("entities"),
                    entity_role=args.get("entity_role"),
                    note=args.get("note"),
                    svg_out=args.get("svg_out"),
                )
            else:
                payload = focus_decode(
                    args["bundle_path"],
                    box=args.get("box"),
                    normalized_box=bool(args.get("normalized_box", False)),
                    element_ids=args.get("element_ids"),
                    tree_id=args.get("tree_id"),
                    tree_node_id=args.get("tree_node_id"),
                    note=args.get("note"),
                    save_focus_id=args.get("save_focus_id"),
                )
        elif name == "gloss_project_graph":
            act = args.get("action", "lookup")
            if act == "index":
                payload = build_project_index(args["project_dir"])
            else:
                payload = lookup_project_entities(
                    args["project_dir"],
                    entity_values=args.get("entities") or [],
                    entity_role=args.get("entity_role"),
                    refresh=bool(args.get("refresh", False)),
                )
        elif name == "gloss_work_ledger":
            act = args["action"]
            bp = args["bundle_path"]
            if act == "init":
                payload = init_workspace(bp)
            elif act == "read":
                payload = read_workspace(bp)
            elif act == "add_evidence":
                payload = add_evidence(
                    bp,
                    domain=args["domain"],
                    title=args["title"],
                    claim_summary=args["claim_summary"],
                    source_uri=args["source_uri"],
                    anchors=args["anchors"],
                    category=args.get("category", "note"),
                )
            elif act == "upsert_hypothesis":
                payload = upsert_hypothesis(
                    bp,
                    statement=args["statement"],
                    focus_id=args.get("focus_id"),
                    supporting_evidence_ids=args.get("supporting_evidence_ids"),
                    check_spec=args.get("check_spec"),
                    hypothesis_id=args.get("hypothesis_id"),
                )
            elif act == "reverify_hypothesis":
                payload = reverify_hypothesis(bp, hypothesis_id=args["hypothesis_id"], check_spec=args["check_spec"])
            elif act == "record_decision":
                payload = record_decision(
                    bp,
                    target_id=args["target_id"],
                    disposition=args["disposition"],
                    rationale=args["rationale"],
                    reviewer=args.get("reviewer", "human_expert"),
                    spawned_capture_ids=args.get("spawned_capture_ids"),
                )
            else:
                payload = {"ok": False, "gate_status": "FAIL", "error_code": "UNKNOWN_WORK_ACTION", "summary": f"Unknown action: {act}"}
        elif name == "gloss_open_canvas":
            payload = export_living_unit(
                args["bundle_path"],
                out_html_path=args.get("out_html_path"),
                project_dir=args.get("project_dir"),
            )
            meta = {"ui": {"resourceUri": CANVAS_RESOURCE_URI}}
        elif name == "gloss_accrete_context":
            payload = accrete_context(
                args["bundle_path"],
                kind=args["kind"],
                title=args["title"],
                summary=args["summary"],
                source_uri=args["source_uri"],
                stage=int(args.get("stage", 2)),
                epistemic_tag=args.get("epistemic_tag", "context"),
                entity_id=args.get("entity_id"),
                attributes=args.get("attributes"),
                anchors=args.get("anchors"),
                dock_side=args.get("dock_side", "auto"),
                added_by=args.get("added_by", "agent"),
            )
        elif name == "gloss_drive_workbench":
            act = args.get("action", "drive")
            if act == "read_inbox":
                payload = read_agent_inbox(args["bundle_path"], only_pending=True)
            elif act == "resolve_inbox":
                payload = read_agent_inbox(
                    args["bundle_path"],
                    only_pending=False,
                    resolve_request_id=args.get("request_id"),
                    resolution_note=args.get("resolution_note"),
                )
            else:
                payload = drive_workbench(
                    args["bundle_path"],
                    command=args.get("command") or {},
                    agent_name=args.get("agent_name", "gloss-agent"),
                )
        elif name == "gloss_mount_ui":
            payload = mount_ai_ui(
                args["bundle_path"],
                views=args.get("views"),
                controls=args.get("controls"),
                layout=args.get("layout"),
                replace=bool(args.get("replace", False)),
                added_by=args.get("added_by", "agent:ai-ui"),
            )
        else:
            payload = {
                "ok": False,
                "gate_status": "FAIL",
                "error_code": "UNKNOWN_TOOL",
                "summary": f"Unknown MCP tool '{name}'.",
            }
    except Exception as exc:
        payload = {
            "ok": False,
            "gate_status": "FAIL",
            "error_code": type(exc).__name__,
            "summary": str(exc),
        }

    is_error = not payload.get("ok", True) or payload.get("gate_status") == "FAIL"
    res: dict[str, Any] = {
        "isError": is_error,
        "content": [{"type": "text", "text": json.dumps(payload, indent=2)}],
        "structuredContent": payload,
    }
    if meta:
        res["_meta"] = meta
    return res


def handle_jsonrpc_request(req: dict[str, Any]) -> dict[str, Any] | None:
    """Process a single JSON-RPC 2.0 request or notification."""
    method = req.get("method", "")
    req_id = req.get("id")
    params = req.get("params") or {}

    if req_id is None or method.startswith("notifications/"):
        return None

    if method == "initialize":
        return {
            "jsonrpc": "2.0",
            "id": req_id,
            "result": {
                "protocolVersion": MCP_PROTOCOL_VERSION,
                "capabilities": {
                    "tools": {"listChanged": False},
                    "resources": {"subscribe": False, "listChanged": False},
                },
                "serverInfo": {
                    "name": "gloss-mcp",
                    "version": __version__,
                },
            },
        }

    if method == "ping":
        return {"jsonrpc": "2.0", "id": req_id, "result": {}}

    if method == "tools/list":
        return {"jsonrpc": "2.0", "id": req_id, "result": {"tools": TOOLS_MANIFEST}}

    if method == "tools/call":
        tname = str(params.get("name") or "")
        targs = params.get("arguments") or {}
        return {"jsonrpc": "2.0", "id": req_id, "result": call_mcp_tool(tname, targs)}

    if method == "resources/list":
        return {
            "jsonrpc": "2.0",
            "id": req_id,
            "result": {
                "resources": [
                    {
                        "uri": CANVAS_RESOURCE_URI,
                        "name": "Gloss Dual-Mode Investigation & Constrained Styling Canvas",
                        "mimeType": "text/html;profile=mcp-app",
                        "description": "Interactive zero-backend canvas for spatial focus probes, tri-source evidence convergence, and data-rail-safe figure styling.",
                    }
                ]
            },
        }

    if method == "resources/read":
        uri = str(params.get("uri") or "")
        if uri == CANVAS_RESOURCE_URI:
            return {
                "jsonrpc": "2.0",
                "id": req_id,
                "result": {
                    "contents": [
                        {
                            "uri": CANVAS_RESOURCE_URI,
                            "mimeType": "text/html;profile=mcp-app",
                            "text": load_canvas_template(),
                        }
                    ]
                },
            }
        return {
            "jsonrpc": "2.0",
            "id": req_id,
            "error": {"code": -32602, "message": f"Unknown resource URI: {uri}"},
        }

    return {
        "jsonrpc": "2.0",
        "id": req_id,
        "error": {"code": -32601, "message": f"Method not found: {method}"},
    }


def main() -> int:
    """Run MCP stdio server supporting newline-delimited JSON-RPC 2.0."""
    for raw_line in sys.stdin:
        line = raw_line.strip()
        if not line:
            continue
        if line.lower().startswith("content-length:"):
            length = int(line.split(":", 1)[1].strip())
            # Consume blank header separator line
            sys.stdin.readline()
            body = sys.stdin.read(length)
            req = json.loads(body)
            resp = handle_jsonrpc_request(req)
            if resp is not None:
                encoded = json.dumps(resp).encode("utf-8")
                sys.stdout.write(f"Content-Length: {len(encoded)}\r\n\r\n")
                sys.stdout.write(encoded.decode("utf-8"))
                sys.stdout.flush()
            continue

        req = json.loads(line)
        resp = handle_jsonrpc_request(req)
        if resp is not None:
            sys.stdout.write(json.dumps(resp) + "\n")
            sys.stdout.flush()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
