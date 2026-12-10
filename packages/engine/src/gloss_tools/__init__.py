"""gloss_tools: Semantic Presentation Engine, Crystallization Probes, and Trust Guardrails for .gloss Figure Objects."""

from __future__ import annotations

__version__ = "0.1.0"
SUPPORTED_SCHEMA_MAJOR = 1

from .bundle import GlossBundle, load_bundle
from .inspect import inspect_bundle
from .query import query_bundle
from .audit import audit_bundle
from .lineage import diff_lineage
from .view_compiler import THEME_PROFILES, compile_view, replay_view
from .visual_gate import check_svg_visual
from .fidelity_gate import verify_view
from .focus import focus_decode, focus_locate
from .comments import (
    add_comment,
    delete_comment,
    list_comments,
    reply_comment,
    set_comment_status,
)
from .artifacts import (
    delete_artifact,
    export_artifacts_bundle,
    get_artifact,
    inspect_space,
    list_artifacts,
    put_artifact,
)
from .ecosystem import (
    generate_hook_config,
    generate_mcp_config,
    install_skills,
    list_skills,
    read_skill,
    run_doctor,
    run_session_start_hook,
)
from .workspace import (
    accrete_context,
    add_evidence,
    drive_workbench,
    init_workspace,
    mount_ai_ui,
    read_agent_inbox,
    read_workspace,
    record_decision,
    reverify_hypothesis,
    save_canvas_edits,
    submit_agent_inbox,
    upsert_hypothesis,
)
from .project_graph import build_project_index, lookup_project_entities
from .semantic_graph import (
    build_graph_digest,
    build_semantic_graph,
    compute_claim_dual_hash,
    export_compact_canvas_graph,
    read_semantic_graph,
    search_semantic_graph,
)
from .living_unit import export_living_unit
from .serve import serve_workbench

__all__ = [
    "__version__",
    "GlossBundle",
    "load_bundle",
    "inspect_bundle",
    "query_bundle",
    "audit_bundle",
    "diff_lineage",
    "THEME_PROFILES",
    "compile_view",
    "replay_view",
    "verify_view",
    "check_svg_visual",
    "focus_decode",
    "focus_locate",
    "list_comments",
    "add_comment",
    "reply_comment",
    "set_comment_status",
    "delete_comment",
    "put_artifact",
    "list_artifacts",
    "get_artifact",
    "delete_artifact",
    "export_artifacts_bundle",
    "inspect_space",
    "list_skills",
    "read_skill",
    "install_skills",
    "generate_mcp_config",
    "generate_hook_config",
    "run_session_start_hook",
    "run_doctor",
    "init_workspace",
    "read_workspace",
    "add_evidence",
    "upsert_hypothesis",
    "reverify_hypothesis",
    "record_decision",
    "save_canvas_edits",
    "accrete_context",
    "mount_ai_ui",
    "drive_workbench",
    "submit_agent_inbox",
    "read_agent_inbox",
    "build_project_index",
    "lookup_project_entities",
    "build_semantic_graph",
    "read_semantic_graph",
    "build_graph_digest",
    "export_compact_canvas_graph",
    "search_semantic_graph",
    "compute_claim_dual_hash",
    "export_living_unit",
    "serve_workbench",
]
