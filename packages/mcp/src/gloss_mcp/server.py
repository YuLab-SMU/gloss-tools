"""Dependency-free JSON-RPC 2.0 MCP Server & MCP App UI Resource Adapter (`gloss-mcp`, Module 04).

Supports both binary-safe stdio (NDJSON & Content-Length framing) and zero-dependency Streamable HTTP,
exposing annotated semantic tools, MCP Prompts, dynamic Gloss Object Space resources, and MCP App UI.
"""

from __future__ import annotations

import argparse
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import sys
from typing import Any
from urllib.parse import unquote

from gloss_tools.answers import answer_context, preview_answer
from gloss_tools import (
    THEME_PROFILES,
    __version__,
    accrete_context,
    add_comment,
    add_evidence,
    audit_bundle,
    auto_compose_living_spec,
    build_project_index,
    capture_r_figure,
    compile_feedback_packet,
    compile_view,
    delete_artifact,
    delete_comment,
    detect_capabilities,
    diff_figures,
    drive_workbench,
    ensure_webapp_daemon,
    evaluate_convergence,
    export_living_unit,
    focus_decode,
    focus_locate,
    get_artifact,
    init_workspace,
    inspect_bundle,
    inspect_space,
    list_artifacts,
    list_comments,
    list_feedback_packets,
    list_plugins,
    list_skills,
    lookup_project_entities,
    mount_ai_ui,
    propose_investigation_plan,
    put_artifact,
    query_bundle,
    read_agent_inbox,
    read_live_selection,
    read_semantic_graph,
    read_skill,
    read_workspace,
    record_decision,
    replay_view,
    reply_comment,
    reverify_hypothesis,
    run_plugin_operator,
    set_comment_status,
    upsert_hypothesis,
    verify_view,
)
from gloss_tools.living_unit import load_canvas_template
from gloss_tools.research_units import export_unit, open_unit, project_unit, save_unit, unit_html

from .unit_session import UnitSession

_LIVE_UNIT: UnitSession | None = None
UNIT_RESOURCE_URI = "ui://gloss/research-unit"
_UNIT_SCOPE: tuple[str, str, str] | None = None
UNIT_RESOURCE = {"uri": UNIT_RESOURCE_URI, "name": "Gloss · Saved investigation",
                 "mimeType": "text/html;profile=mcp-app", "description": "Scoped interactive evidence and comparison viewer."}

CANVAS_RESOURCE_URI = "ui://gloss/canvas"
MCP_PROTOCOL_VERSION = "2025-03-26"

_READ_ONLY_ANNOTATIONS = {
    "readOnlyHint": True,
    "destructiveHint": False,
    "idempotentHint": True,
    "openWorldHint": False,
}

_MUTATING_SAFE_ANNOTATIONS = {
    "readOnlyHint": False,
    "destructiveHint": False,
    "idempotentHint": True,
    "openWorldHint": False,
}

UNIT_TOOL = {
    "name": "gloss_research_unit",
    "title": "Read a saved investigation",
    "description": "Read a saved research unit and its evidence in text and as an MCP App. Review by default. "
                   "Use archive only in the project owner's context. For a follow-up, read the current plan, "
                   "resolve a new context and append via gloss_artifact(action='save_unit', unit_revision=revision).",
    "annotations": _READ_ONLY_ANNOTATIONS,
    "_meta": {"ui": {"resourceUri": UNIT_RESOURCE_URI}},
    "inputSchema": {"type": "object", "additionalProperties": False, "properties": {
        "target_path": {"type": "string"}, "unit_id": {"type": "string"},
        "share_mode": {"type": "string", "enum": ["archive", "review", "public"], "default": "review"}},
        "required": ["target_path", "unit_id"]},
}

TOOLS_MANIFEST: list[dict[str, Any]] = [
    UNIT_TOOL,
    {
        "name": "gloss_capture",
        "title": "Capture R Figure into Audited Gloss Object",
        "description": (
            "Default tool for creating or updating ANY scientific figure in R (ggplot2, patchwork, ComplexHeatmap, ggtree, base R). "
            "Executes an R plotting script or inline R code, compiles an immutable .gloss/ source object via R `gloss::gloss()`, "
            "runs automatic 4-Gate silent-drop/NA/OOB audit, optionally exports `.gloss.html`, and returns a compact summary."
        ),
        "annotations": _MUTATING_SAFE_ANNOTATIONS,
        "inputSchema": {
            "type": "object",
            "properties": {
                "out_path": {"type": "string", "description": "Output .gloss bundle directory path (e.g. 'figures/fig1_volcano.gloss')."},
                "script_path": {"type": "string", "description": "Path to an existing .R plotting script."},
                "r_code": {"type": "string", "description": "Inline R code producing a plot object or drawing via base graphics."},
                "plot_var": {"type": "string", "description": "Optional R variable name holding the target plot (auto-detected if omitted)."},
                "working_dir": {"type": "string", "description": "Optional working directory for R execution."},
                "width": {"type": "number", "description": "Figure width in inches (default 7)."},
                "height": {"type": "number", "description": "Figure height in inches (default 5)."},
                "dense": {"type": "integer", "default": 10000, "description": "Non-text element threshold for dense layer rasterization."},
                "engine": {"type": "string", "enum": ["ggplot", "patchwork", "heatmap", "base", "grid"], "description": "Optional engine override."},
                "entities": {"type": "object", "description": "Optional semantic role -> column name map (e.g. {'sample': 'sample_id', 'feature': 'gene'})."},
                "parent": {"type": "string", "description": "Optional parent .gloss bundle path or capture_id for recompute lineage."},
                "upstream_var": {"type": "string", "description": "Optional R variable holding the pre-plot data frame for data_funnel drop tracking."},
                "sources": {"type": "array", "items": {"type": "string"}, "description": "Optional extra source file paths to snapshot."},
                "run_audit": {"type": "boolean", "default": True, "description": "Run automatic 4-Gate silent-drop/NA/OOB audit immediately after capture."},
                "export_html": {"type": "boolean", "default": False, "description": "Also export a standalone .gloss.html beside the .gloss bundle."},
                "update_project_index": {"type": "boolean", "default": True, "description": "Update .gloss-project.json when multiple figures exist."},
                "timeout": {"type": "integer", "default": 120, "description": "R execution timeout in seconds."},
            },
            "required": ["out_path"],
        },
    },
    {
        "name": "gloss_inspect",
        "title": "Inspect Gloss Figure Object",
        "description": "Progressive <4 KB semantic overview of a .gloss figure object (panels, layers, scales, entities, trees, silent drop alerts).",
        "annotations": _READ_ONLY_ANNOTATIONS,
        "inputSchema": {
            "type": "object",
            "properties": {
                "bundle_path": {"type": "string", "description": "Path to .gloss/, .gloss.zip, .gloss.tar.gz, or .gloss.html"},
            },
            "required": ["bundle_path"],
        },
    },
    {
        "name": "gloss_query",
        "title": "Query Gloss Tables, Sources, Scene & Files",
        "description": (
            "Progressive bounded read-only query over an immutable .gloss crystal (dir, zip, tar, or .gloss.html). "
            "Slice/filter/sort data tables (`kind='table'`), read embedded R/Python scripts (`kind='source'`), "
            "inspect semantic scene elements/texts/scales/guides/contracts (`kind='scene'`), or list files (`kind='files'`)."
        ),
        "annotations": _READ_ONLY_ANNOTATIONS,
        "inputSchema": {
            "type": "object",
            "additionalProperties": False,
            "properties": {
                "bundle_path": {"type": "string", "description": "Path to .gloss/, .gloss.zip, .gloss.tar.gz, or .gloss.html"},
                "kind": {
                    "type": "string",
                    "enum": ["table", "source", "scene", "files"],
                    "description": "What to query (default 'table').",
                },
                "table_id": {"type": "string", "description": "Table ID for kind='table'; omit to list tables and schemas."},
                "columns": {"type": "array", "items": {"type": "string"}, "description": "Optional subset of columns to project."},
                "where": {"type": "object", "description": "Optional filter dict: exact value, list, or {gt,gte,lt,lte,eq,ne,in,contains}."},
                "search": {"type": "string", "description": "Optional case-insensitive substring search across fields."},
                "sort_by": {"type": "string", "description": "Column name to sort table rows by."},
                "descending": {"type": "boolean", "description": "Sort descending when sort_by is set."},
                "offset": {"type": "integer", "minimum": 0, "description": "Row pagination offset."},
                "limit": {"type": "integer", "minimum": 1, "maximum": 200, "description": "Max items/rows/lines to return (default 25)."},
                "path": {"type": "string", "description": "Relative source path for kind='source' (omit to list sources)."},
                "start_line": {"type": "integer", "minimum": 1, "description": "1-based start line for kind='source'."},
                "section": {
                    "type": "string",
                    "enum": ["summary", "texts", "elements", "panels", "scales", "guides", "trees", "contracts"],
                    "description": "Scene section for kind='scene'.",
                },
                "role": {"type": "string", "description": "Semantic role filter for kind='scene'."},
                "panel_id": {"type": "string", "description": "Panel ID filter for kind='scene'."},
                "prefix": {"type": "string", "description": "Path prefix filter for kind='files'."},
            },
            "required": ["bundle_path"],
        },
    },
    {
        "name": "gloss_artifact",
        "title": "Manage Gloss Object Space Process Artifacts",
        "description": (
            "First-class Agentic persistence layer for a figure (.gloss) or project Gloss Object Space. "
            "For a research question, use read-only context(question, focus) then preview(plan). Select blocks from available_blocks, "
            "refresh on new evidence and keep the snapshot. Use value alone for a single number. "
            "For an open local Canvas, use project target_path, publish the plan, then read live for browser receipts. "
            "Revise or close using task_id, base_revision and base_snapshot from live. No saved layout changes. "
            "Use save_unit with unit_id and a live task base or validated plan to save a question. Append by unit_revision. "
            "Use open_unit for local Canvas, export_unit for a scoped interactive HTML, gloss_research_unit for reading. "
            "Use `action='space'` for a compact overview (crystal + views + work + artifacts + capabilities); "
            "`action='compose'` to inspect capabilities and auto-compose a baseline `gloss-living/v1` UI spec; "
            "`put` to save or iterate persisted artifacts — when `kind='living_spec'` (preferred Grammar-First UI authoring), "
            "automatically runs all 6 anti-abuse grammar gates (scale validity, no mark deletion, epistemic balance, living legend citation check, layout budgets) "
            "before persisting; `list` / `get` / `delete` to inspect or maintain artifacts."
        ),
        "annotations": _MUTATING_SAFE_ANNOTATIONS,
        "inputSchema": {
            "type": "object",
            "properties": {
                "action": {
                    "type": "string",
                    "enum": ["space", "compose", "context", "preview", "publish", "live", "close", "save_unit", "export_unit", "open_unit", "list", "get", "put", "delete"],
                    "default": "list",
                },
                "target_path": {"type": "string", "description": "Path to a .gloss bundle (figure scope) or project directory (project scope)."},
                "question": {"type": "string", "description": "Research question for action=context."},
                "focus": {"type": "object", "properties": {
                    "figure": {"type": "string"}, "table": {"type": "string"},
                    "entities": {"type": "array", "items": {"type": "string"}, "maxItems": 6},
                    "evidence_id": {"type": "string"}, "hypothesis_id": {"type": "string", "description": "Use * with a figure to cover its full ledger."},
                }, "additionalProperties": False, "description": "Choose exact entity names, or a ledger ID. Use hypothesis_id=* with a figure for all checks."},
                "unit_id": {"type": "string"},
                "unit_revision": {"type": "integer", "minimum": 0},
                "review": {"type": "object", "description": "Explicit grants {columns: {'figure/table':['field']}, evidence: ['figure::capture::id']}. Omit to retain grants. Send alone with unit_revision to replace grants, {} to revoke."},
                "out_html_path": {"type": "string"},
                "allow_public": {"type": "boolean"},
                "expect_digest": {"type": "string", "description": "For export_unit, require the exact digest previewed by gloss_research_unit in this scope."},
                "share_mode": {"type": "string", "enum": ["archive", "review", "public"], "default": "review"},
                "task_id": {"type": "string"},
                "base_revision": {"type": "integer", "minimum": 1},
                "base_snapshot": {"type": "string"},
                "plan": {"type": "object", "description": "context.plan with blocks filled from available_blocks. Bind row refs only. No facts or code."},
                "artifact_id": {"type": "string", "description": "Stable slug ID for get/put/delete (e.g. 'plate-living-spec')."},
                "kind": {"type": "string", "description": "Artifact kind: prefer `living_spec` (`gloss-living/v1` validated grammar AST) for UI/layout/interaction; `widget`, `lens`, `layout`, `script`, `view`, `note`, `data` also supported."},
                "surface": {"type": "string", "enum": ["auto", "workspace", "workbench", "manuscript-plate", "scrolly-story", "figure-graph"], "description": "Optional surface hint for action='compose'. Use 'workspace' with composable layout grammar (`figure:f1@0.65 | [inspector, table:f1, graph]@0.35`) to build non-template multi-pane workbenches."},
                "title": {"type": "string", "description": "Human-readable title."},
                "summary": {"type": "string", "description": "Concise purpose of this artifact for future agents and humans."},
                "content": {"type": "string", "description": "Text/HTML/JSON/SVG/Python/Markdown artifact content for action='put'."},
                "mime_type": {"type": "string", "description": "Optional MIME type override."},
                "filename": {"type": "string", "description": "Optional filename inside artifacts/files/."},
                "slot": {"type": "string", "description": "Container mount hint: dock, stage, overlay, drawer, headless, or custom."},
                "anchors": {"type": "object", "description": "Optional figure_ids / entity_ids / element_ids / focus_id anchors."},
                "tags": {"type": "array", "items": {"type": "string"}},
                "metadata": {"type": "object"},
                "tag": {"type": "string", "description": "Optional tag filter for action='list'."},
                "include_content": {"type": "boolean", "default": False, "description": "Include file contents when action='list'."},
                "author": {"type": "string", "default": "agent"},
            },
            "required": ["target_path"],
        },
    },
    {
        "name": "gloss_audit",
        "title": "Audit Figure Integrity, Funnel, Drops, Claims & Perceptual Honesty",
        "description": "Run 4-Gate integrity, pre-plot funnel, silent NA/OOB row-drop, quantitative/errorbar claim, parent lineage, and optional Gate E Points-of-View perceptual & visual honesty verification.",
        "annotations": _READ_ONLY_ANNOTATIONS,
        "inputSchema": {
            "type": "object",
            "properties": {
                "bundle_path": {"type": "string"},
                "claims": {"type": "array", "items": {"type": "object"}},
                "parent_bundle": {"type": "string"},
                "strict": {"type": "boolean", "default": False},
                "include_perceptual": {"type": "boolean", "default": False, "description": "Include Gate E Points-of-View perceptual & visual honesty diagnostics plus recommended_view_ops."},
                "derived_svg_path": {"type": "string", "description": "Optional compiled .gloss.view SVG path to evaluate perceptual delta against."},
            },
            "required": ["bundle_path"],
        },
    },
    {
        "name": "gloss_diff",
        "title": "Figure Diff & Manuscript Revision Checklist",
        "description": (
            "Read-only comparison of an old vs new .gloss crystal (entities, value deltas, drops, scales/units, duplicate layer keys) "
            "with dual-version claim verification and Markdown/text manuscript sentence anchoring, returning an actionable revision checklist "
            "(MUST_UPDATE, PREEXISTING_ISSUE, STILL_HOLDS, NEEDS_REVIEW) plus coverage gaps. Default save=false performs zero disk writes."
        ),
        "annotations": _READ_ONLY_ANNOTATIONS,
        "inputSchema": {
            "type": "object",
            "properties": {
                "old_bundle": {"type": "string", "description": "Path to previous version .gloss bundle."},
                "new_bundle": {"type": "string", "description": "Path to updated version .gloss bundle."},
                "claims": {"type": "array", "items": {"type": "object"}, "description": "Optional structured manuscript claims with anchor and layer_key."},
                "manuscript": {"type": "string", "description": "Optional Markdown or plain-text manuscript path for sentence anchoring."},
                "manuscript_files": {"type": "array", "items": {"type": "string"}, "description": "Optional list of manuscript file paths."},
                "save": {"type": "boolean", "default": False, "description": "Persist diff receipt to <new>.gloss.work/revisions/ (default false = zero-write)."},
                "revision_id": {"type": "string"},
            },
            "required": ["old_bundle", "new_bundle"],
        },
    },
    {
        "name": "gloss_compile_view",
        "title": "Compile Constraint-Safe Presentation View",
        "description": "Compile a constraint-safe publication/presentation view into .gloss.view with automatic mathematical fidelity gating.",
        "annotations": _MUTATING_SAFE_ANNOTATIONS,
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
        "title": "Replay View Spec onto Updated Figure",
        "description": "Replay an existing declarative .gloss.view spec JSON onto an updated .gloss bundle.",
        "annotations": _MUTATING_SAFE_ANNOTATIONS,
        "inputSchema": {
            "type": "object",
            "properties": {
                "spec_path": {"type": "string"},
                "target_bundle": {"type": "string"},
                "view_id": {"type": "string"},
                "out_dir": {"type": "string"},
                "authorize_gates": {"type": "array", "items": {"type": "string"}, "description": "Fresh gate authorizations explicitly approved for target_bundle."},
                "preview_only": {"type": "boolean", "default": False, "description": "Preview editable vs gated op match without rendering."},
            },
            "required": ["spec_path", "target_bundle"],
        },
    },
    {
        "name": "gloss_verify_view",
        "title": "Verify Mathematical Fidelity of Derived SVG",
        "description": "Independently verify data mark bijection, affine invariance, text conservation, and legend synchronization on any derived SVG.",
        "annotations": _READ_ONLY_ANNOTATIONS,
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
        "title": "Bidirectional Visual-to-Entity Focus Probe",
        "description": "Bidirectional visual focus probe: `decode` a canvas box/elements/dendrogram branch into entities & covariates, or `locate` entities back onto the canvas.",
        "annotations": {
            "readOnlyHint": False,
            "destructiveHint": False,
            "idempotentHint": True,
            "openWorldHint": False,
        },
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
                "mrca_entities": {"type": "array", "items": {"type": "string"}},
                "clade_sha256": {"type": "string"},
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
        "title": "Index or Lookup Cross-Figure Entity Trajectories",
        "description": "Index or query cross-figure entity trajectories, feature values, drop statuses, and lineage across a project (.gloss-project.json).",
        "annotations": _MUTATING_SAFE_ANNOTATIONS,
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
        "name": "gloss_graph_read",
        "title": "Read Multi-Level Scientific Semantic Graph",
        "description": (
            "Read-only progressive-disclosure projection of a project's four-layer scientific graph "
            "(figures, variables, dendrogram clades, network edges, normalized entities, cross-figure "
            "sign-flip contradictions, and dual-hash stale hypotheses). Pass project_dir alone for a compact "
            "overview; pass node_id to expand 1-2 hops; pass source_id+target_id for cross-figure bridge; "
            "pass query for bilingual CJK/English/gene BM25+ search."
        ),
        "annotations": _READ_ONLY_ANNOTATIONS,
        "inputSchema": {
            "type": "object",
            "additionalProperties": False,
            "properties": {
                "project_dir": {"type": "string", "maxLength": 1024, "description": "Project directory or .gloss bundle path."},
                "mode": {
                    "type": "string",
                    "enum": ["overview", "node", "bridge", "search"],
                    "description": "Auto-inferred if omitted: query->search, source_id+target_id->bridge, node_id->node, else overview.",
                },
                "node_id": {"type": "string", "maxLength": 256, "description": "Node ID or shorthand (fig:..., ent:..., PHGDH, HYP-1)."},
                "source_id": {"type": "string", "maxLength": 256, "description": "Bridge source node ID or figure/entity shorthand."},
                "target_id": {"type": "string", "maxLength": 256, "description": "Bridge target node ID or figure/entity shorthand."},
                "query": {"type": "string", "maxLength": 200, "description": "Chinese/English keyword, gene symbol, variable, or alert query."},
                "hops": {"type": "integer", "minimum": 1, "maximum": 2, "description": "Neighborhood depth for mode=node (1 or 2)."},
            },
            "required": ["project_dir"],
        },
    },
    {
        "name": "gloss_work_ledger",
        "title": "Read or Update Four-Tier Epistemic Sidecar",
        "description": "Read or update the four-tier epistemic sidecar (.gloss.work/): anchored evidence, data-reverified hypotheses (supports/refutes/insufficient_evidence/unmeasured), discriminating follow-up investigation plans (propose_plan), and human decisions.",
        "annotations": _MUTATING_SAFE_ANNOTATIONS,
        "inputSchema": {
            "type": "object",
            "properties": {
                "action": {
                    "type": "string",
                    "enum": ["init", "read", "add_evidence", "upsert_hypothesis", "reverify_hypothesis", "propose_plan", "record_decision"],
                },
                "bundle_path": {"type": "string"},
                "work_dir": {"type": "string"},
                "domain": {"type": "string", "enum": ["local_field", "public_world", "in_silico_model"]},
                "category": {"type": "string"},
                "title": {"type": "string"},
                "claim_summary": {"type": "string"},
                "source_uri": {"type": "string"},
                "anchors": {"type": "object"},
                "metadata": {"type": "object", "description": "Optional structured provenance (e.g. model_id, smiles, dose_um, compute_backend for in_silico_model)."},
                "hypothesis_id": {"type": "string"},
                "focus_id": {"type": "string"},
                "focus_entities": {"type": "array", "items": {"type": "string"}},
                "candidate_explanations": {"type": "array", "items": {"type": "object"}},
                "control_where": {"type": "object"},
                "save": {"type": "boolean", "default": False},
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
        "title": "Open Gloss Local Web App or Export Living Unit",
        "description": "Open a `.gloss` figure/project in the local single-instance Gloss Web App (`127.0.0.1`, default interactive mode — fast streaming, zero disk clutter) OR export a self-contained `.gloss.html` when `mode='export_html'` or export options (`out_html_path`, `share_mode`, `preview_only`, `claims`) are passed.",
        "annotations": _MUTATING_SAFE_ANNOTATIONS,
        "_meta": {"ui": {"resourceUri": CANVAS_RESOURCE_URI}},
        "inputSchema": {
            "type": "object",
            "properties": {
                "bundle_path": {"type": "string"},
                "mode": {"type": "string", "enum": ["auto", "webapp", "export_html"], "default": "auto", "description": "'webapp' reuses/starts local single-instance Web App daemon; 'export_html' writes a self-contained .gloss.html; 'auto' opens Web App unless export options are given."},
                "open_browser": {"type": "boolean", "default": False, "description": "When mode resolves to 'webapp', optionally auto-open the system browser tab."},
                "out_html_path": {"type": "string"},
                "project_dir": {"type": "string"},
                "work_dir": {"type": "string"},
                "claims": {"type": "array", "items": {"type": "object"}},
                "single_figure": {"type": "boolean", "default": False},
                "share_mode": {"type": "string", "enum": ["archive", "review", "public"], "description": "Sharing boundary policy: archive (internal full), review (allowlisted collaborator), public (confirmed showcase)."},
                "preview_only": {"type": "boolean", "default": False, "description": "Preview included figures, files, columns, comments, evidence & visible labels without writing."},
                "allow_public": {"type": "boolean", "default": False, "description": "Confirm human review before exporting share_mode='public'."},
                "include_comments": {"type": "boolean", "default": False},
                "include_evidence": {"type": "boolean", "default": False},
                "full_grid": {"type": "boolean", "default": False, "description": "Force embedding the ~1.1 MB offline AG Grid bundle in exported .gloss.html."},
                "surface": {"type": "string", "enum": ["workspace", "workbench", "manuscript-plate", "scrolly-story", "figure-graph"], "description": "Optional default presentation surface ('workspace' opens the composable Split+Tabs layout canvas)."},
            },
            "required": ["bundle_path"],
        },
    },
    {
        "name": "gloss_export_living",
        "title": "Preview or Export Slim Self-Contained .gloss.html",
        "description": "Dedicated sharing & archival exporter producing a capability-shaken, unpack-verified single-file `.gloss.html` (`review` / `public` / `archive`) for advisors, reviewers, or manuscript supplementary files.",
        "annotations": _MUTATING_SAFE_ANNOTATIONS,
        "inputSchema": {
            "type": "object",
            "properties": {
                "bundle_path": {"type": "string"},
                "out_html_path": {"type": "string"},
                "project_dir": {"type": "string"},
                "work_dir": {"type": "string"},
                "claims": {"type": "array", "items": {"type": "object"}},
                "single_figure": {"type": "boolean", "default": True},
                "answer_plans": {"type": "array", "minItems": 1, "maxItems": 12, "items": {"type": "object"},
                                 "description": "Recompile previewed plans in a private archive. For project questions include project_dir and set single_figure=false."},
                "share_mode": {"type": "string", "enum": ["archive", "review", "public"], "default": "review"},
                "preview_only": {"type": "boolean", "default": False},
                "allow_public": {"type": "boolean", "default": False},
                "include_comments": {"type": "boolean", "default": False},
                "include_evidence": {"type": "boolean", "default": False},
                "full_grid": {"type": "boolean", "default": False},
                "surface": {"type": "string", "enum": ["workspace", "workbench", "manuscript-plate", "scrolly-story", "figure-graph"]},
            },
            "required": ["bundle_path"],
        },
    },
    {
        "name": "gloss_accrete_context",
        "title": "Attach Provenance-Tagged Context onto Figure Object",
        "description": "Attach rich external context onto a .gloss figure object: spatial `canvas_facet` badges tethered to visual clusters/axes or `entity_dossier` profiles onto specific entities.",
        "annotations": _MUTATING_SAFE_ANNOTATIONS,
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
        "title": "Bidirectional Agent <-> Container Live Bridge",
        "description": "Bidirectional Agent <-> Workbench control: `read_selection` to see what the user is currently pointing at on the figure, `read_inbox` to inspect queued visual questions, `resolve_inbox` to mark answered, or `drive` to push live viewport/spotlight/split/stage updates over SSE.",
        "annotations": _MUTATING_SAFE_ANNOTATIONS,
        "inputSchema": {
            "type": "object",
            "properties": {
                "action": {"type": "string", "enum": ["drive", "read_selection", "read_inbox", "resolve_inbox"], "default": "drive"},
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
        "title": "Mount Reactive Widget Artifact",
        "description": "Convenience proxy that mounts open-ended reactive HTML/SVG/JS widgets (bound to `window.gloss` / `window.glossUI`) and controls directly into the unified `.gloss.work/artifacts/` store without writing a separate ai_ui.json.",
        "annotations": _MUTATING_SAFE_ANNOTATIONS,
        "inputSchema": {
            "type": "object",
            "properties": {
                "bundle_path": {"type": "string"},
                "views": {
                    "type": "array",
                    "description": "Element-reactive companion view specs (prefer type='reactive_html' with custom html/js bound to window.glossUI).",
                    "items": {"type": "object"},
                },
                "controls": {
                    "type": "array",
                    "description": "Optional figure-grammar-tailored control specs.",
                    "items": {"type": "object"},
                },
                "layout": {"type": "object", "description": "Optional companion dock layout state, e.g. {'bottom_dock_open': True, 'active_bottom_view': '...'}"},
                "replace": {"type": "boolean", "default": False},
                "added_by": {"type": "string", "default": "agent:ai-ui"},
            },
            "required": ["bundle_path"],
        },
    },
    {
        "name": "gloss_comments",
        "title": "Read, Reply To, or Resolve Spatial Comments",
        "description": (
            "Read, create, reply to, resolve, reopen, or delete spatial comments anchored directly onto figures "
            "(`.gloss.work/comments.json`). Call action='list' with status='open' on a project directory or `.gloss` "
            "bundle whenever the user asks to inspect their on-canvas annotations/comments, then reply with evidence "
            "and optional linked_artifacts/linked_views."
        ),
        "annotations": _MUTATING_SAFE_ANNOTATIONS,
        "inputSchema": {
            "type": "object",
            "properties": {
                "action": {
                    "type": "string",
                    "enum": ["list", "add", "reply", "resolve", "reopen", "delete"],
                    "default": "list",
                },
                "target_path": {
                    "type": "string",
                    "description": "Path to a `.gloss` bundle (all actions) or a project directory (`action='list'` scans all figures).",
                },
                "status": {"type": "string", "enum": ["all", "open", "resolved"], "default": "all"},
                "comment_id": {"type": "string", "description": "Comment ID (e.g. 'C1', '#1', or '1') for reply/resolve/reopen/delete."},
                "body": {"type": "string", "description": "Comment or reply text."},
                "author": {"type": "string", "default": "agent"},
                "anchor": {
                    "type": "object",
                    "description": "Optional spatial anchor for action='add': {kind, point_pt, box_pt, element_ids, entities, view_id, label}.",
                },
                "resolve": {"type": "boolean", "default": False, "description": "If true on action='reply', also resolve the comment thread."},
                "linked_artifacts": {"type": "array", "items": {"type": "string"}},
                "linked_views": {"type": "array", "items": {"type": "string"}},
            },
            "required": ["target_path"],
        },
    },
    {
        "name": "gloss_feedback_loop",
        "title": "Closed-Loop Domain Feedback, Convergence & Plugin Operators",
        "description": (
            "Aggregated closed-loop scientific refinement tool powered by registered backend domain plugins "
            "(perturbation, spatial, phylogeny, survival). Actions: 'list_plugins', 'compile_packet' "
            "(diagnose model flaws + merge human canvas directives into a RefinementFeedbackPacket), "
            "'verify_convergence' (compare parent v(k-1) vs child v(k) diagnostic metrics & funnel disclosure), "
            "and 'run_operator' (invoke deterministic domain math operators)."
        ),
        "annotations": _MUTATING_SAFE_ANNOTATIONS,
        "inputSchema": {
            "type": "object",
            "properties": {
                "action": {
                    "type": "string",
                    "enum": ["list_plugins", "compile_packet", "list_packets", "verify_convergence", "run_operator"],
                    "description": "Closed-loop operation to execute.",
                },
                "bundle_path": {"type": "string", "description": "Primary .gloss bundle path (or child bundle for verify_convergence)."},
                "parent_bundle_path": {"type": "string", "description": "Parent v(k-1) .gloss bundle path for action='verify_convergence'."},
                "child_bundle_path": {"type": "string", "description": "Child v(k) .gloss bundle path for action='verify_convergence'."},
                "feedback_id": {"type": "string", "description": "Optional parent FeedbackPacket ID (e.g. FB-001)."},
                "include_comments": {"type": "boolean", "description": "Include open canvas comments in compiled packet (default true)."},
                "save": {"type": "boolean", "description": "Persist packet/receipt into .gloss.work/ (default true)."},
                "plugin_id": {"type": "string", "description": "Registered plugin ID for action='run_operator'."},
                "operator": {"type": "string", "description": "Operator name for action='run_operator'."},
                "operator_args": {"type": "object", "description": "Optional arguments dict for action='run_operator'."},
            },
            "required": ["action"],
        },
    },
]

PROMPTS_MANIFEST: list[dict[str, Any]] = [
    {
        "name": "gloss_plot_with_gloss",
        "description": "Create or update a scientific figure in R via `gloss_capture`, auto-audit for silent data drops, and deliver an interactive view in plain scientific language.",
        "arguments": [
            {"name": "goal", "description": "What figure or analysis the user wants to plot.", "required": True},
            {"name": "data_or_script", "description": "Path to input data table or existing .R plotting script.", "required": False},
        ],
    },
    {
        "name": "gloss_author_artifact",
        "description": "Author and persist a bespoke interactive widget, lens, layout, or analysis artifact tailored to a .gloss object space without rigid templates.",
        "arguments": [
            {"name": "target_path", "description": "Path to a .gloss crystal or project directory.", "required": True},
            {"name": "goal", "description": "What bespoke interactive tool, lens, or view the user needs.", "required": True},
        ],
    },
    {
        "name": "gloss_investigate_anomaly",
        "description": "Run the 4-step open-world crystallization investigation loop with mandatory data reverification.",
        "arguments": [
            {"name": "bundle_path", "description": "Path to the primary .gloss bundle.", "required": True},
            {"name": "question", "description": "Visual anomaly, outlier group, or biological/statistical question to investigate.", "required": False},
        ],
    },
    {
        "name": "gloss_design_publication",
        "description": "Compile zero-distortion publication views with Fidelity Gate verification and cross-version replayability.",
        "arguments": [
            {"name": "bundle_path", "description": "Path to the .gloss bundle.", "required": True},
            {"name": "target_medium", "description": "Journal spec or presentation medium (e.g. 'Nature double-column colorblind-safe').", "required": False},
        ],
    },
    {
        "name": "gloss_audit_manuscript",
        "description": "Audit .gloss crystals against manuscript claims (SHA-256, funnel/OOB drops, stats) and export a self-contained Living Research Unit.",
        "arguments": [
            {"name": "bundle_path", "description": "Path to the .gloss bundle or project directory.", "required": True},
            {"name": "caption_text", "description": "Figure caption or manuscript prose containing quantitative claims to verify.", "required": False},
        ],
    },
]

RESOURCE_TEMPLATES: list[dict[str, Any]] = [
    {
        "uriTemplate": "gloss://skill/{name}",
        "name": "Gloss Portable Skill Protocol",
        "mimeType": "text/markdown",
        "description": "Read a bundled Gloss SKILL.md workflow protocol directly over MCP.",
    },
    {
        "uriTemplate": "gloss://space/{target_path}",
        "name": "Gloss Object Space Overview",
        "mimeType": "application/json",
        "description": "Compact overview of a figure or project Gloss Object Space (crystal, views, work, persisted artifacts).",
    },
    {
        "uriTemplate": "gloss://artifact/{target_path}/{artifact_id}",
        "name": "Gloss Persisted Process Artifact",
        "mimeType": "text/plain",
        "description": "Read a persisted Agent-authored artifact stored inside a Gloss Object Space.",
    },
]


def _render_prompt(name: str, arguments: dict[str, Any]) -> dict[str, Any] | None:
    if name == "gloss_plot_with_gloss":
        goal = str(arguments.get("goal") or "Generate a publication-grade interactive scientific figure in R")
        src = str(arguments.get("data_or_script") or "")
        src_line = f"Data / Script: `{src}`\n" if src else ""
        return {
            "description": "Create an R scientific figure via gloss_capture with automatic silent-drop audit and live interactive delivery.",
            "messages": [
                {
                    "role": "user",
                    "content": {
                        "type": "text",
                        "text": (
                            f"Goal: {goal}\n{src_line}\n"
                            "Follow the Agent-native Gloss plotting protocol:\n"
                            "1. Write clean R plotting code and run `gloss_capture` (do not emit only a flat PNG).\n"
                            "2. Check `alerts_summary` from the capture result and report any silent NA/OOB/pre-plot drops to the user in plain scientific language.\n"
                            "3. Open the live interactive canvas (`glt open` or `gloss_open_canvas`) so the user can inspect points and select regions for follow-up questions.\n"
                            "4. Avoid exposing internal protocol jargon unless the user asks."
                        ),
                    },
                }
            ],
        }
    if name == "gloss_author_artifact":
        target = str(arguments.get("target_path") or "<target_path>")
        goal = str(arguments.get("goal") or "Build a figure-tailored interactive lens")
        skill_doc = read_skill("gloss-workbench-copilot")
        skill_hint = f"\n\nReference protocol (`gloss://skill/gloss-workbench-copilot`):\n{skill_doc['content']}" if skill_doc.get("ok") else ""
        return {
            "description": "Author and persist a bespoke interactive artifact in a Gloss Object Space.",
            "messages": [
                {
                    "role": "user",
                    "content": {
                        "type": "text",
                        "text": (
                            f"Target Gloss Object Space: `{target}`\n"
                            f"Goal: {goal}\n\n"
                            "Follow the Agentic Gloss Object Space workflow:\n"
                            "1. Inspect the target via gloss_artifact(action='space') and gloss_query. Resolve the user's question to exact figure, entity or ledger IDs.\n"
                            "2. Request gloss_artifact(action='context', question=goal, focus=...). Choose the smallest relevant ordered blocks in context.plan. Use value alone for a single observation.\n"
                            "3. Call gloss_artifact(action='preview', plan=...). Refresh context on changes. Report unresolved IDs and distinguish mentions, external evidence and actual comparison features.\n"
                            "4. For a live Canvas, use the mounted project directory. Publish the plan with action='publish'. Inspect action='live' for actual browser receipts. Use task_id plus base_revision and base_snapshot to revise or close. A new question gets a new task. Do not precompute future turns.\n"
                            "5. For a saved question use action='save_unit' with unit_id and current plan. Resume with gloss_research_unit in the authorized scope. Append a fresh plan with unit_revision. Use action='export_unit' for a scoped HTML copy. Never supplement restricted answers with private context.\n"
                            "6. Keep the crystal and defaults unchanged. Only for a requested private Canvas file, call gloss_export_living with share_mode='archive' and answer_plans=[plan]. Use single_figure=false and project_dir for multiple figures. Use action='put' for requested reusable layouts."
                            + skill_hint
                        ),
                    },
                }
            ],
        }

    if name == "gloss_investigate_anomaly":
        bundle = str(arguments.get("bundle_path") or "<bundle_path>")
        question = str(arguments.get("question") or "Inspect anomalies, drops, and candidate causal mechanisms.")
        return {
            "description": "Open-world crystallization investigation with mandatory data reverification.",
            "messages": [
                {
                    "role": "user",
                    "content": {
                        "type": "text",
                        "text": (
                            f"Primary Crystal: `{bundle}`\n"
                            f"Question: {question}\n\n"
                            "Execute the 4-step crystallization loop:\n"
                            "1. Run `gloss_inspect`, `gloss_query`, and `gloss_focus_probe` to decode visual anomalies and silent drops.\n"
                            "2. Gather local field context and public literature, recording provenance-tagged items via `gloss_work_ledger(action='add_evidence', ...)`.\n"
                            "3. Test every candidate hypothesis deterministically via `gloss_work_ledger(action='upsert_hypothesis' / 'reverify_hypothesis', ...)` and preserve `refutes` and `unmeasured` branches honestly.\n"
                            "4. Persist any helpful custom investigation lens or summary report via `gloss_artifact(action='put', ...)`."
                        ),
                    },
                }
            ],
        }

    if name == "gloss_design_publication":
        bundle = str(arguments.get("bundle_path") or "<bundle_path>")
        medium = str(arguments.get("target_medium") or "Publication-grade colorblind-safe vector layout")
        return {
            "description": "Constraint-safe publication view design with Fidelity Gate verification.",
            "messages": [
                {
                    "role": "user",
                    "content": {
                        "type": "text",
                        "text": (
                            f"Crystal: `{bundle}`\n"
                            f"Target medium: {medium}\n\n"
                            "1. Inspect scales, typography, panels, and `role_contracts` via `gloss_inspect` and `gloss_query(kind='scene', section='summary')`.\n"
                            "2. Compile a zero-distortion view via `gloss_compile_view` without mutating locked data geometry.\n"
                            "3. Verify mathematical fidelity (`gloss_verify_view`), honor any `retry_guidance` if gated, and never pass `authorize_gates` without explicit user approval."
                        ),
                    },
                }
            ],
        }

    if name == "gloss_audit_manuscript":
        bundle = str(arguments.get("bundle_path") or "<bundle_path>")
        caption = str(arguments.get("caption_text") or "")
        cap_block = f"\nCaption / Manuscript Claims:\n{caption}\n" if caption else "\n"
        return {
            "description": "Pre-submission 4-Gate audit and Living Research Unit export.",
            "messages": [
                {
                    "role": "user",
                    "content": {
                        "type": "text",
                        "text": (
                            f"Target: `{bundle}`{cap_block}\n"
                            "1. Extract structured quantitative/methodological claims and run `gloss_audit`.\n"
                            "2. Surface any SHA-256 errors, `data_funnel` exclusions, silent `NA`/`OOB` row drops, or claim mismatches loudly.\n"
                            "3. Export a self-contained Living Research Unit (`.gloss.html`) via `gloss_open_canvas` preserving all views, epistemic work, and persisted artifacts."
                        ),
                    },
                }
            ],
        }
    return None


def call_mcp_tool(name: str, arguments: dict[str, Any] | None = None) -> dict[str, Any]:
    """Execute one of the gated semantic tools and return structured MCP tool result."""
    args = arguments or {}
    if _LIVE_UNIT:
        return _LIVE_UNIT.call(name, args)
    if _UNIT_SCOPE and (name != UNIT_TOOL["name"] or args):
        return {"isError": True, "content": [{"type": "text", "text": "Outside the shared unit scope."}]}
    meta: dict[str, Any] | None = None

    try:
        if name == "gloss_research_unit":
            if _UNIT_SCOPE:
                payload = project_unit(*_UNIT_SCOPE)
            else:
                payload = project_unit(args.get("target_path"), args.get("unit_id"), args.get("share_mode") or "review")
            meta = {"ui": {"resourceUri": UNIT_RESOURCE_URI}}
        elif name == "gloss_capture":
            payload = capture_r_figure(
                args["out_path"],
                script_path=args.get("script_path"),
                r_code=args.get("r_code"),
                plot_var=args.get("plot_var"),
                working_dir=args.get("working_dir"),
                width=args.get("width"),
                height=args.get("height"),
                dense=args.get("dense"),
                engine=args.get("engine"),
                entities=args.get("entities"),
                parent=args.get("parent"),
                upstream_var=args.get("upstream_var"),
                sources=args.get("sources"),
                run_audit=bool(args.get("run_audit", True)),
                export_html=bool(args.get("export_html", False)),
                update_project_index=bool(args.get("update_project_index", True)),
                timeout=int(args.get("timeout") or 120),
            )
        elif name == "gloss_inspect":
            payload = inspect_bundle(args["bundle_path"])
        elif name == "gloss_query":
            payload = query_bundle(
                args["bundle_path"],
                kind=str(args.get("kind") or "table"),
                table_id=args.get("table_id"),
                columns=args.get("columns"),
                where=args.get("where"),
                search=args.get("search"),
                sort_by=args.get("sort_by"),
                descending=bool(args.get("descending", False)),
                offset=int(args.get("offset") or 0),
                limit=int(args.get("limit") or 25),
                path=args.get("path"),
                start_line=int(args.get("start_line") or 1),
                section=str(args.get("section") or "summary"),
                role=args.get("role"),
                panel_id=args.get("panel_id"),
                prefix=args.get("prefix"),
            )
        elif name == "gloss_artifact":
            act = str(args.get("action") or "list").strip().lower()
            target = args["target_path"]
            if act == "context":
                payload = answer_context(target, args.get("question", ""), args.get("focus", {}))
            elif act == "save_unit":
                payload = save_unit(target, args.get("unit_id"), plan=args.get("plan"),
                                    unit_revision=args.get("unit_revision", 0), review=args.get("review"),
                                    task_id=args.get("task_id"), base_revision=args.get("base_revision"),
                                    base_snapshot=args.get("base_snapshot"))
            elif act == "export_unit":
                payload = export_unit(target, args.get("unit_id"), args.get("out_html_path"),
                                      share_mode=args.get("share_mode") or "review", allow_public=args.get("allow_public"),
                                      expect_digest=args.get("expect_digest"))
            elif act == "open_unit":
                payload = open_unit(target, args.get("unit_id"), args.get("share_mode") or "review")
            elif act in ("publish", "live", "close"):
                from gloss_tools.daemon import live_answer_command

                payload = live_answer_command(target, act, plan=args.get("plan"), task_id=args.get("task_id"),
                                              base_revision=args.get("base_revision"), base_snapshot=args.get("base_snapshot"))
            elif act == "preview":
                payload = preview_answer(target, args.get("plan"))
            elif act == "space":
                payload = inspect_space(target)
            elif act == "compose":
                payload = auto_compose_living_spec(target, surface=str(args.get("surface") or "auto"))
            elif act == "list":
                payload = list_artifacts(
                    target,
                    kind=args.get("kind"),
                    slot=args.get("slot"),
                    tag=args.get("tag"),
                    include_content=bool(args.get("include_content", False)),
                )
            elif act == "get":
                payload = get_artifact(target, str(args.get("artifact_id") or ""))
            elif act == "put":
                payload = put_artifact(
                    target,
                    artifact_id=str(args.get("artifact_id") or ""),
                    content=args.get("content", ""),
                    kind=str(args.get("kind") or "widget"),
                    title=args.get("title"),
                    summary=str(args.get("summary") or ""),
                    mime_type=args.get("mime_type"),
                    filename=args.get("filename"),
                    slot=str(args.get("slot") or "dock"),
                    anchors=args.get("anchors"),
                    tags=args.get("tags"),
                    metadata=args.get("metadata"),
                    author=str(args.get("author") or "agent"),
                )
            elif act == "delete":
                payload = delete_artifact(target, str(args.get("artifact_id") or ""))
            else:
                payload = {
                    "ok": False,
                    "gate_status": "FAIL",
                    "error_code": "UNKNOWN_ARTIFACT_ACTION",
                    "summary": f"Unknown gloss_artifact action '{act}'.",
                    "retry_guidance": "Use action in {'space', 'compose', 'context', 'preview', 'list', 'get', 'put', 'delete'}.",
                }
        elif name == "gloss_audit":
            payload = audit_bundle(
                args["bundle_path"],
                claims=args.get("claims"),
                parent_bundle=args.get("parent_bundle"),
                strict=bool(args.get("strict", False)),
                include_perceptual=bool(args.get("include_perceptual", False)),
                derived_svg_path=args.get("derived_svg_path"),
            )
        elif name == "gloss_diff":
            payload = diff_figures(
                args["old_bundle"],
                args["new_bundle"],
                claims=args.get("claims"),
                manuscript=args.get("manuscript"),
                manuscript_files=args.get("manuscript_files"),
                save=bool(args.get("save", False)),
                revision_id=args.get("revision_id"),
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
                authorize_gates=args.get("authorize_gates"),
                preview_only=bool(args.get("preview_only", False)),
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
                    mrca_entities=args.get("mrca_entities"),
                    clade_sha256=args.get("clade_sha256"),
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
                    metadata=args.get("metadata"),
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
                payload = reverify_hypothesis(bp, hypothesis_id=args["hypothesis_id"], check_spec=args["check_spec"], work_dir=args.get("work_dir"))
            elif act == "propose_plan":
                payload = propose_investigation_plan(
                    bp,
                    focus_id=args.get("focus_id"),
                    focus_entities=args.get("focus_entities"),
                    candidate_explanations=args.get("candidate_explanations"),
                    control_where=args.get("control_where"),
                    work_dir=args.get("work_dir"),
                    save=bool(args.get("save", False)),
                )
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
            req_mode = str(args.get("mode") or "auto").strip().lower()
            has_export_args = any(
                args.get(k) is not None
                for k in ("out_html_path", "share_mode", "claims")
            ) or bool(args.get("preview_only") or args.get("allow_public") or args.get("full_grid"))
            if req_mode == "export_html" or (req_mode == "auto" and has_export_args):
                payload = export_living_unit(
                    args["bundle_path"],
                    out_html_path=args.get("out_html_path"),
                    work_dir=args.get("work_dir"),
                    project_dir=args.get("project_dir"),
                    claims=args.get("claims"),
                    include_project_crystals=not bool(args.get("single_figure", False)),
                    surface=args.get("surface"),
                    share_mode=args.get("share_mode"),
                    preview_only=bool(args.get("preview_only", False)),
                    allow_public=bool(args.get("allow_public", False)),
                    include_comments=bool(args.get("include_comments", False)),
                    include_evidence=bool(args.get("include_evidence", False)),
                    full_grid=bool(args.get("full_grid", False)),
                )
            else:
                payload = ensure_webapp_daemon(
                    args["bundle_path"],
                    surface=args.get("surface"),
                    open_browser=bool(args.get("open_browser", False)),
                )
            meta = {"ui": {"resourceUri": CANVAS_RESOURCE_URI}}
        elif name == "gloss_export_living":
            payload = export_living_unit(
                args["bundle_path"],
                out_html_path=args.get("out_html_path"),
                work_dir=args.get("work_dir"),
                project_dir=args.get("project_dir"),
                claims=args.get("claims"),
                include_project_crystals=not bool(args.get("single_figure", True)),
                answer_plans=args.get("answer_plans"),
                surface=args.get("surface"),
                share_mode=args.get("share_mode") or "review",
                preview_only=bool(args.get("preview_only", False)),
                allow_public=bool(args.get("allow_public", False)),
                include_comments=bool(args.get("include_comments", False)),
                include_evidence=bool(args.get("include_evidence", False)),
                full_grid=bool(args.get("full_grid", False)),
            )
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
            if act == "read_selection":
                payload = read_live_selection(args["bundle_path"])
            elif act == "read_inbox":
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
        elif name == "gloss_comments":
            act = str(args.get("action") or "list").strip().lower()
            target = args["target_path"]
            if act == "list":
                payload = list_comments(target, status=str(args.get("status") or "all"))
            elif act == "add":
                payload = add_comment(
                    target,
                    body=str(args.get("body") or ""),
                    author=str(args.get("author") or "agent"),
                    anchor=args.get("anchor"),
                )
            elif act == "reply":
                payload = reply_comment(
                    target,
                    comment_id=str(args.get("comment_id") or ""),
                    body=str(args.get("body") or ""),
                    author=str(args.get("author") or "agent"),
                    resolve=bool(args.get("resolve", False)),
                    linked_artifacts=args.get("linked_artifacts"),
                    linked_views=args.get("linked_views"),
                )
            elif act == "resolve":
                payload = set_comment_status(target, comment_id=str(args.get("comment_id") or ""), status="resolved")
            elif act == "reopen":
                payload = set_comment_status(target, comment_id=str(args.get("comment_id") or ""), status="open")
            elif act == "delete":
                payload = delete_comment(target, comment_id=str(args.get("comment_id") or ""))
            else:
                payload = {
                    "ok": False,
                    "gate_status": "FAIL",
                    "error_code": "UNKNOWN_COMMENT_ACTION",
                    "summary": f"Unknown gloss_comments action '{act}'.",
                }
        elif name == "gloss_graph_read":
            def _clean_opt(val: Any) -> str | None:
                if val is None:
                    return None
                s = str(val).strip()
                return s if s else None

            raw_hops = args.get("hops")
            eff_hops = int(raw_hops) if isinstance(raw_hops, (int, float)) and raw_hops else 1
            payload = read_semantic_graph(
                str(args["project_dir"]),
                mode=_clean_opt(args.get("mode")),
                node_id=_clean_opt(args.get("node_id")),
                source_id=_clean_opt(args.get("source_id")),
                target_id=_clean_opt(args.get("target_id")),
                query=_clean_opt(args.get("query")),
                hops=eff_hops,
            )
        elif name == "gloss_feedback_loop":
            act = str(args.get("action") or "compile_packet").strip().lower()
            if act == "list_plugins":
                payload = {"ok": True, "gate_status": "PASS", "plugins": list_plugins()}
            elif act == "compile_packet":
                payload = compile_feedback_packet(
                    args["bundle_path"],
                    include_comments=bool(args.get("include_comments", True)),
                    save=bool(args.get("save", True)),
                )
            elif act == "list_packets":
                payload = list_feedback_packets(args["bundle_path"])
            elif act == "verify_convergence":
                p_path = args.get("parent_bundle_path") or args.get("parent_bundle")
                c_path = args.get("child_bundle_path") or args.get("child_bundle") or args.get("bundle_path")
                if not p_path or not c_path:
                    payload = {
                        "ok": False,
                        "gate_status": "FAIL",
                        "error_code": "MISSING_CONVERGENCE_PAIR",
                        "summary": "verify_convergence requires both parent_bundle_path and child_bundle_path.",
                    }
                else:
                    payload = evaluate_convergence(
                        p_path,
                        c_path,
                        feedback_id=args.get("feedback_id"),
                        save=bool(args.get("save", True)),
                    )
            elif act == "run_operator":
                payload = run_plugin_operator(
                    args["bundle_path"],
                    str(args.get("plugin_id") or ""),
                    str(args.get("operator") or ""),
                    args.get("operator_args") or {},
                )
            else:
                payload = {
                    "ok": False,
                    "gate_status": "FAIL",
                    "error_code": "UNKNOWN_FEEDBACK_ACTION",
                    "summary": f"Unknown gloss_feedback_loop action '{act}'.",
                }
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
    text_body = (
        str(payload["tree_text"])
        if name == "gloss_graph_read" and payload.get("tree_text")
        else json.dumps(payload, indent=2, ensure_ascii=False)
    )
    res: dict[str, Any] = {
        "isError": is_error,
        "content": [{"type": "text", "text": text_body}],
        "structuredContent": payload,
    }
    if name == "gloss_research_unit" and payload.get("ok"):
        res["content"][0]["text"] = payload["text"]
    if meta:
        res["_meta"] = meta
    return res


def to_openai_strict_schema(tool_def: dict[str, Any]) -> dict[str, Any]:
    """Wire-Schema normalizer adapting flat MCP schemas for OpenAI `strict: true` (all props required + nullable)."""
    raw_schema = tool_def.get("inputSchema") or {}
    props = raw_schema.get("properties") or {}
    req_orig = set(raw_schema.get("required") or [])
    strict_props: dict[str, Any] = {}
    for k, v in props.items():
        p = dict(v)
        if k not in req_orig and isinstance(p.get("type"), str):
            p["type"] = [p["type"], "null"]
            if "enum" in p and None not in p["enum"]:
                p["enum"] = list(p["enum"]) + [None]
        strict_props[k] = p
    return {
        "type": "object",
        "additionalProperties": False,
        "properties": strict_props,
        "required": list(props.keys()),
    }


def _list_mcp_resources() -> list[dict[str, Any]]:
    resources: list[dict[str, Any]] = [
        {
            "uri": CANVAS_RESOURCE_URI,
            "name": "Gloss Main Container & Interactive Canvas",
            "mimeType": "text/html;profile=mcp-app",
            "description": "Interactive zero-backend container hosting immutable .gloss crystals, spatial selection, contract-guarded editing, and persisted Agent artifacts.",
        }
    ]
    resources.append(UNIT_RESOURCE)
    sk = list_skills()
    if sk.get("ok"):
        for item in sk.get("skills") or []:
            resources.append(
                {
                    "uri": item["resource_uri"],
                    "name": f"Skill: {item['name']}",
                    "mimeType": "text/markdown",
                    "description": item.get("description") or f"Portable SKILL.md protocol for {item['name']}",
                }
            )
    return resources


def _read_mcp_resource(uri: str) -> tuple[list[dict[str, Any]] | None, str | None]:
    if uri == UNIT_RESOURCE_URI:
        resource = unit_html()
        if _LIVE_UNIT:
            _LIVE_UNIT.log("resource")
            resource = resource.replace('<body data-transport="app">', '<body data-transport="app" data-session="live">', 1)
        return [{**UNIT_RESOURCE, "text": resource, "_meta": {"ui": {"csp": {
            "connectDomains": [], "resourceDomains": []}}}}], None
    if uri == CANVAS_RESOURCE_URI:
        return (
            [
                {
                    "uri": CANVAS_RESOURCE_URI,
                    "mimeType": "text/html;profile=mcp-app",
                    "text": load_canvas_template(),
                }
            ],
            None,
        )

    if uri.startswith("gloss://skill/"):
        raw_tail = unquote(uri[len("gloss://skill/") :]).strip("/")
        if "/" in raw_tail:
            sname, ref_rel = raw_tail.split("/", 1)
            res = read_skill(sname, ref_path=ref_rel)
        else:
            res = read_skill(raw_tail)
        if not res.get("ok"):
            return None, str(res.get("summary") or f"Unknown skill resource: {uri}")
        return (
            [
                {
                    "uri": uri,
                    "mimeType": "text/markdown",
                    "text": str(res["content"]),
                }
            ],
            None,
        )

    if uri.startswith("gloss://space/"):
        raw_target = unquote(uri[len("gloss://space/") :])
        try:
            sp = inspect_space(raw_target)
            return (
                [
                    {
                        "uri": uri,
                        "mimeType": "application/json",
                        "text": json.dumps(sp, indent=2, ensure_ascii=False),
                    }
                ],
                None,
            )
        except Exception as exc:
            return None, str(exc)

    if uri.startswith("gloss://artifact/"):
        rest = uri[len("gloss://artifact/") :]
        if "/" not in rest:
            return None, f"Invalid artifact URI (expected gloss://artifact/<target_path>/<artifact_id>): {uri}"
        enc_target, enc_id = rest.rsplit("/", 1)
        target_path = unquote(enc_target)
        artifact_id = unquote(enc_id)
        try:
            art = get_artifact(target_path, artifact_id)
            if not art.get("ok"):
                return None, str(art.get("summary") or f"Artifact not found: {uri}")
            mime = str((art.get("artifact") or {}).get("mime_type") or "text/plain")
            return (
                [
                    {
                        "uri": uri,
                        "mimeType": mime,
                        "text": str(art.get("content") or ""),
                    }
                ],
                None,
            )
        except Exception as exc:
            return None, str(exc)

    return None, f"Unknown resource URI: {uri}"


def handle_jsonrpc_request(req: dict[str, Any]) -> dict[str, Any] | None:
    """Process a single JSON-RPC 2.0 request or notification."""
    if not isinstance(req, dict):
        return {
            "jsonrpc": "2.0",
            "id": None,
            "error": {"code": -32600, "message": "Invalid Request: expected JSON object."},
        }

    method = req.get("method", "")
    req_id = req.get("id")
    params = req.get("params") or {}

    if req_id is None or str(method).startswith("notifications/"):
        return None

    if method == "initialize":
        if _LIVE_UNIT:
            info = params.get("clientInfo") or {}
            _LIVE_UNIT.log("initialize", client=str(info.get("name", ""))[:100],
                           version=str(info.get("version", ""))[:50])
        return {
            "jsonrpc": "2.0",
            "id": req_id,
            "result": {
                "protocolVersion": MCP_PROTOCOL_VERSION,
                "capabilities": {
                    "tools": {"listChanged": False},
                    "resources": {"subscribe": False, "listChanged": False},
                    "prompts": {"listChanged": False},
                },
                "serverInfo": {
                    "name": "gloss-mcp",
                    "version": __version__,
                },
            },
        }

    if method == "ping":
        return {"jsonrpc": "2.0", "id": req_id, "result": {}}

    if _UNIT_SCOPE or _LIVE_UNIT:
        # A reader process has no owner tools, file access, alternate grants or write commands.
        locked_tool = {**UNIT_TOOL, "description": "Read the shared research unit in the granted scope.",
                       "inputSchema": {"type": "object", "properties": {}, "additionalProperties": False}}
        allowed = _LIVE_UNIT.tools(UNIT_TOOL) if _LIVE_UNIT else [locked_tool]
        lists = {"tools/list": {"tools": allowed}, "resources/list": {"resources": [UNIT_RESOURCE]},
                 "resources/templates/list": {"resourceTemplates": []}, "prompts/list": {"prompts": []}}
        if isinstance(method, str) and method in lists:
            return {"jsonrpc": "2.0", "id": req_id, "result": lists[method]}
        if not isinstance(params, dict) or not (
            (method == "resources/read" and params.get("uri") == UNIT_RESOURCE_URI) or
            (method == "tools/call" and params.get("name") in [t["name"] for t in allowed]
             and (_LIVE_UNIT or not params.get("arguments")))
        ):
            return {"jsonrpc": "2.0", "id": req_id, "error": {"code": -32601, "message": "Outside the shared unit scope."}}

    if method == "tools/list":
        return {"jsonrpc": "2.0", "id": req_id, "result": {"tools": TOOLS_MANIFEST}}

    if method == "tools/call":
        tname = str(params.get("name") or "")
        targs = params.get("arguments") or {}
        return {"jsonrpc": "2.0", "id": req_id, "result": call_mcp_tool(tname, targs)}

    if method == "resources/list":
        return {"jsonrpc": "2.0", "id": req_id, "result": {"resources": _list_mcp_resources()}}

    if method == "resources/templates/list":
        return {"jsonrpc": "2.0", "id": req_id, "result": {"resourceTemplates": RESOURCE_TEMPLATES}}

    if method == "resources/read":
        uri = str(params.get("uri") or "")
        contents, err_msg = _read_mcp_resource(uri)
        if contents is not None:
            return {"jsonrpc": "2.0", "id": req_id, "result": {"contents": contents}}
        return {
            "jsonrpc": "2.0",
            "id": req_id,
            "error": {"code": -32602, "message": err_msg or f"Unknown resource URI: {uri}"},
        }

    if method == "prompts/list":
        return {"jsonrpc": "2.0", "id": req_id, "result": {"prompts": PROMPTS_MANIFEST}}

    if method == "prompts/get":
        pname = str(params.get("name") or "")
        pargs = params.get("arguments") or {}
        rendered = _render_prompt(pname, pargs if isinstance(pargs, dict) else {})
        if rendered is not None:
            return {"jsonrpc": "2.0", "id": req_id, "result": rendered}
        return {
            "jsonrpc": "2.0",
            "id": req_id,
            "error": {"code": -32602, "message": f"Unknown prompt: {pname}"},
        }

    return {
        "jsonrpc": "2.0",
        "id": req_id,
        "error": {"code": -32601, "message": f"Method not found: {method}"},
    }


def dispatch_jsonrpc_payload(payload: Any) -> Any:
    """Handle single JSON-RPC 2.0 request object or JSON-RPC batch array."""
    if isinstance(payload, list):
        if not payload:
            return {"jsonrpc": "2.0", "id": None, "error": {"code": -32600, "message": "Empty JSON-RPC batch."}}
        resps = [r for item in payload if (r := handle_jsonrpc_request(item)) is not None]
        return resps if resps else None
    return handle_jsonrpc_request(payload)


def _write_stdio_frame(out_stream: Any, response: Any, framed: bool) -> None:
    encoded = json.dumps(response, ensure_ascii=False).encode("utf-8")
    if framed:
        out_stream.write(f"Content-Length: {len(encoded)}\r\n\r\n".encode("ascii"))
        out_stream.write(encoded)
    else:
        out_stream.write(encoded + b"\n")
    out_stream.flush()


def run_stdio_server(in_stream: Any = None, out_stream: Any = None) -> int:
    """Binary-safe MCP stdio server supporting both NDJSON and byte-accurate Content-Length framing."""
    inp = in_stream if in_stream is not None else sys.stdin.buffer
    out = out_stream if out_stream is not None else sys.stdout.buffer

    while True:
        raw_line = inp.readline()
        if not raw_line:
            break
        stripped = raw_line.strip()
        if not stripped:
            continue

        if stripped.lower().startswith(b"content-length:"):
            try:
                length = int(stripped.split(b":", 1)[1].strip())
            except ValueError:
                _write_stdio_frame(
                    out,
                    {"jsonrpc": "2.0", "id": None, "error": {"code": -32700, "message": "Invalid Content-Length header."}},
                    framed=True,
                )
                continue
            # Drain remaining headers until blank line
            while True:
                hdr = inp.readline()
                if not hdr or hdr in (b"\r\n", b"\n"):
                    break
            body_bytes = inp.read(length)
            if not body_bytes:
                break
            try:
                req = json.loads(body_bytes.decode("utf-8"))
            except Exception as exc:
                _write_stdio_frame(
                    out,
                    {"jsonrpc": "2.0", "id": None, "error": {"code": -32700, "message": f"Parse error: {exc}"}},
                    framed=True,
                )
                continue
            resp = dispatch_jsonrpc_payload(req)
            if resp is not None:
                _write_stdio_frame(out, resp, framed=True)
            continue

        try:
            req = json.loads(stripped.decode("utf-8"))
        except Exception as exc:
            _write_stdio_frame(
                out,
                {"jsonrpc": "2.0", "id": None, "error": {"code": -32700, "message": f"Parse error: {exc}"}},
                framed=False,
            )
            continue
        resp = dispatch_jsonrpc_payload(req)
        if resp is not None:
            _write_stdio_frame(out, resp, framed=False)

    return 0


def create_http_server(host: str = "127.0.0.1", port: int = 8766) -> ThreadingHTTPServer:
    """Create a zero-dependency MCP Streamable HTTP JSON-RPC 2.0 server (`POST /mcp`, `GET /health`)."""

    class MCPHttpHandler(BaseHTTPRequestHandler):
        protocol_version = "HTTP/1.1"

        def log_message(self, fmt: str, *args: Any) -> None:
            return

        def _cors_headers(self) -> None:
            self.send_header("Access-Control-Allow-Origin", "*")
            self.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS")
            self.send_header("Access-Control-Allow-Headers", "Content-Type, Accept, Mcp-Session-Id")

        def _send_json(self, status: int, data: Any) -> None:
            body = json.dumps(data, ensure_ascii=False).encode("utf-8")
            self.send_response(status)
            self._cors_headers()
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def do_OPTIONS(self) -> None:  # noqa: N802
            self.send_response(204)
            self._cors_headers()
            self.send_header("Content-Length", "0")
            self.end_headers()

        def do_GET(self) -> None:  # noqa: N802
            if self.path in ("/health", "/"):
                self._send_json(
                    200,
                    {
                        "ok": True,
                        "server": "gloss-mcp",
                        "version": __version__,
                        "protocolVersion": MCP_PROTOCOL_VERSION,
                        "endpoint": "/mcp",
                        "tools": 1 if _UNIT_SCOPE else len(TOOLS_MANIFEST),
                        "prompts": 0 if _UNIT_SCOPE else len(PROMPTS_MANIFEST),
                    },
                )
                return
            self._send_json(404, {"ok": False, "error": "Not found"})

        def do_POST(self) -> None:  # noqa: N802
            if self.path not in ("/mcp", "/"):
                self._send_json(404, {"ok": False, "error": "Unknown endpoint; POST JSON-RPC 2.0 to /mcp"})
                return
            length = int(self.headers.get("Content-Length", "0"))
            raw = self.rfile.read(length) if length > 0 else b""
            try:
                payload = json.loads(raw.decode("utf-8"))
            except Exception as exc:
                self._send_json(
                    400,
                    {"jsonrpc": "2.0", "id": None, "error": {"code": -32700, "message": f"Parse error: {exc}"}},
                )
                return
            resp = dispatch_jsonrpc_payload(payload)
            if resp is None:
                self.send_response(202)
                self._cors_headers()
                self.send_header("Content-Length", "0")
                self.end_headers()
                return
            self._send_json(200, resp)

    return ThreadingHTTPServer((host, port), MCPHttpHandler)


def run_http_server(host: str = "127.0.0.1", port: int = 8766) -> int:
    server = create_http_server(host=host, port=port)
    actual_port = server.server_address[1]
    print(
        json.dumps(
            {
                "ok": True,
                "server": "gloss-mcp",
                "transport": "http",
                "url": f"http://{host}:{actual_port}/mcp",
                "health": f"http://{host}:{actual_port}/health",
            }
        ),
        file=sys.stderr,
        flush=True,
    )
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()
    return 0


def main(argv: list[str] | None = None) -> int:
    """Entrypoint for `gloss-mcp` (defaults to stdio; supports `--transport http`)."""
    parser = argparse.ArgumentParser(prog="gloss-mcp", description="gloss-tools MCP Server (stdio / Streamable HTTP).")
    parser.add_argument("--transport", choices=["stdio", "http"], default="stdio")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8766)
    parser.add_argument("--unit-project", help="Constrain this reader to one project and saved unit.")
    parser.add_argument("--unit-id")
    parser.add_argument("--unit-access-file", help="Local stdio only. Use the current scope from a live unit session.")
    parser.add_argument("--unit-mode", choices=["review", "public"], help="Fixed reader scope (default review).")
    args = parser.parse_args(argv)
    global _UNIT_SCOPE, _LIVE_UNIT
    _UNIT_SCOPE = _LIVE_UNIT = None
    if args.unit_access_file is not None:
        if (not args.unit_project or not args.unit_id or not args.unit_access_file or args.unit_mode is not None
                or args.transport != "stdio"):
            parser.error("Use --unit-access-file with --unit-project and --unit-id on stdio only.")
        _LIVE_UNIT = UnitSession(args.unit_project, args.unit_id, args.unit_access_file)
        _LIVE_UNIT.policy()
    elif any(v is not None for v in (args.unit_project, args.unit_id, args.unit_mode)):
        if not args.unit_project or not args.unit_id:
            parser.error("A scoped reader requires both --unit-project and --unit-id.")
        _UNIT_SCOPE = (args.unit_project, args.unit_id, args.unit_mode or "review")
    if args.transport == "http":
        return run_http_server(host=args.host, port=args.port)
    return run_stdio_server()


if __name__ == "__main__":
    raise SystemExit(main())
