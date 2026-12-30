"""gloss_tools: Semantic Presentation Engine, Crystallization Probes, and Trust Guardrails for .gloss Figure Objects."""

from __future__ import annotations

__version__ = "0.8.0"
SUPPORTED_SCHEMA_MAJOR = 1

from .bundle import GlossBundle, load_bundle, write_sparse_feature_sidecar
from .capture import R_GLOSS_INSTALL_CMD, capture_r_figure, check_r_gloss_environment
from .inspect import inspect_bundle
from .query import query_bundle
from .audit import audit_bundle
from .counting import resolve_count_scope
from .receipts import aggregate_checks, build_audit_checks, evaluate_views_check, make_check
from .perceptual_gate import audit_perceptual, ciede2000, wcag_contrast_ratio
from .lineage import diff_lineage
from .figure_diff import diff_figures
from .view_compiler import (
    THEME_PROFILES,
    canvas_edits_to_operations,
    compile_view,
    preview_replay_view,
    promote_canvas_edits,
    replay_view,
)
from .visual_gate import check_svg_visual
from .fidelity_gate import verify_view
from .focus import focus_decode, focus_locate
from .comments import (
    add_comment,
    confirm_comment_migration,
    delete_comment,
    import_comments,
    list_comments,
    migrate_comments,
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
    generate_agent_rules,
    generate_hook_config,
    generate_mcp_config,
    install_skills,
    list_skills,
    read_skill,
    run_doctor,
    run_session_start_hook,
    run_user_prompt_hook,
)
from .workspace import (
    accrete_context,
    add_evidence,
    drive_workbench,
    init_workspace,
    mount_ai_ui,
    propose_investigation_plan,
    read_agent_inbox,
    read_live_selection,
    read_workspace,
    record_decision,
    reverify_hypothesis,
    save_canvas_edits,
    save_live_selection,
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
from .living_grammar import (
    GRAMMAR_VERSION,
    LIVING_SPEC_KIND,
    LIVING_SPEC_MIME,
    auto_compose_living_spec,
    detect_capabilities,
    detect_figure_capabilities,
    load_active_living_spec,
    parse_layout_algebra,
    validate_living_spec,
)
from .answers import answer_context, preview_answer
from .research_units import export_unit, open_unit, project_unit, save_unit
from .living_unit import export_living_unit, preview_share_package, verify_exported_living_unit
from .serve import create_workbench_server, load_webapp_dir, serve_workbench
from .daemon import daemon_status, ensure_webapp_daemon, stop_daemon
from .plugins import (
    DomainPlugin,
    PerturbationPlugin,
    PhylogenyPlugin,
    PluginRegistry,
    SpatialPlugin,
    SurvivalPlugin,
    get_plugin_registry,
    list_plugins,
    register_plugin,
    run_plugin_operator,
)
from .feedback import (
    compile_feedback_packet,
    evaluate_convergence,
    list_feedback_packets,
    read_convergence_receipt,
)
from .contract_v14 import augment_bundle_v14, resign_bundle_manifest

__all__ = [
    "__version__",
    "GlossBundle",
    "load_bundle",
    "write_sparse_feature_sidecar",
    "R_GLOSS_INSTALL_CMD",
    "capture_r_figure",
    "check_r_gloss_environment",
    "inspect_bundle",
    "query_bundle",
    "audit_bundle",
    "resolve_count_scope",
    "make_check",
    "aggregate_checks",
    "build_audit_checks",
    "evaluate_views_check",
    "audit_perceptual",
    "ciede2000",
    "wcag_contrast_ratio",
    "diff_lineage",
    "diff_figures",
    "THEME_PROFILES",
    "compile_view",
    "preview_replay_view",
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
    "import_comments",
    "migrate_comments",
    "confirm_comment_migration",
    "put_artifact",
    "list_artifacts",
    "get_artifact",
    "delete_artifact",
    "export_artifacts_bundle",
    "inspect_space",
    "list_skills",
    "read_skill",
    "install_skills",
    "generate_agent_rules",
    "generate_mcp_config",
    "generate_hook_config",
    "run_session_start_hook",
    "run_user_prompt_hook",
    "run_doctor",
    "init_workspace",
    "read_workspace",
    "add_evidence",
    "upsert_hypothesis",
    "reverify_hypothesis",
    "propose_investigation_plan",
    "record_decision",
    "save_canvas_edits",
    "save_live_selection",
    "read_live_selection",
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
    "GRAMMAR_VERSION",
    "LIVING_SPEC_KIND",
    "LIVING_SPEC_MIME",
    "detect_figure_capabilities",
    "detect_capabilities",
    "parse_layout_algebra",
    "validate_living_spec",
    "answer_context",
    "preview_answer",
    "save_unit",
    "project_unit",
    "open_unit",
    "export_unit",
    "auto_compose_living_spec",
    "load_active_living_spec",
    "export_living_unit",
    "preview_share_package",
    "verify_exported_living_unit",
    "serve_workbench",
    "create_workbench_server",
    "load_webapp_dir",
    "ensure_webapp_daemon",
    "daemon_status",
    "stop_daemon",
    "DomainPlugin",
    "PluginRegistry",
    "SurvivalPlugin",
    "PhylogenyPlugin",
    "PerturbationPlugin",
    "SpatialPlugin",
    "get_plugin_registry",
    "register_plugin",
    "list_plugins",
    "run_plugin_operator",
    "compile_feedback_packet",
    "evaluate_convergence",
    "list_feedback_packets",
    "read_convergence_receipt",
    "augment_bundle_v14",
    "resign_bundle_manifest",
]
