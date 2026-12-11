"""Pluggable deterministic domain extensions for `gloss-tools`."""

from .base import DomainPlugin, make_finding
from .perturbation import PerturbationPlugin
from .phylogeny import PhylogenyPlugin
from .registry import (
    PluginRegistry,
    get_plugin_registry,
    list_plugins,
    register_plugin,
    run_plugin_operator,
)
from .spatial import SpatialPlugin
from .survival import SurvivalPlugin

__all__ = [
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
    "make_finding",
]
