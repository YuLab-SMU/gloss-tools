"""gloss_tools: Semantic Presentation Engine, Crystallization Probes, and Trust Guardrails for .gloss Figure Objects."""

from __future__ import annotations

__version__ = "0.1.0"
SUPPORTED_SCHEMA_MAJOR = 1

from .bundle import GlossBundle, load_bundle
from .inspect import inspect_bundle
from .audit import audit_bundle
from .lineage import diff_lineage
from .view_compiler import THEME_PROFILES, compile_view, replay_view
from .fidelity_gate import verify_view
from .focus import focus_decode, focus_locate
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
    submit_agent_inbox,
    upsert_hypothesis,
)
from .project_graph import build_project_index, lookup_project_entities
from .living_unit import export_living_unit
from .serve import serve_workbench

__all__ = [
    "__version__",
    "GlossBundle",
    "load_bundle",
    "inspect_bundle",
    "audit_bundle",
    "diff_lineage",
    "THEME_PROFILES",
    "compile_view",
    "replay_view",
    "verify_view",
    "focus_decode",
    "focus_locate",
    "init_workspace",
    "read_workspace",
    "add_evidence",
    "upsert_hypothesis",
    "reverify_hypothesis",
    "record_decision",
    "accrete_context",
    "mount_ai_ui",
    "drive_workbench",
    "submit_agent_inbox",
    "read_agent_inbox",
    "build_project_index",
    "lookup_project_entities",
    "export_living_unit",
    "serve_workbench",
]
