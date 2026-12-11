"""Global DomainPlugin registry and capability-driven dispatcher."""

from __future__ import annotations

from typing import Any

from ..bundle import GlossBundle, load_bundle
from .base import DomainPlugin
from .perturbation import PerturbationPlugin
from .phylogeny import PhylogenyPlugin
from .spatial import SpatialPlugin
from .survival import SurvivalPlugin


class PluginRegistry:
    """Thread-safe deterministic registry for backend `gloss-tools` domain plugins."""

    def __init__(self) -> None:
        self._plugins: dict[str, DomainPlugin] = {}

    def register(self, plugin: DomainPlugin) -> None:
        self._plugins[plugin.plugin_id] = plugin

    def unregister(self, plugin_id: str) -> None:
        self._plugins.pop(plugin_id, None)

    def get(self, plugin_id: str) -> DomainPlugin | None:
        return self._plugins.get(plugin_id)

    def list_plugins(self) -> list[dict[str, Any]]:
        out: list[dict[str, Any]] = []
        for pid, pl in self._plugins.items():
            out.append(
                {
                    "plugin_id": pid,
                    "display_name": pl.display_name,
                    "version": pl.version,
                    "skill_name": pl.skill_name,
                    "description": pl.description,
                    "operators": sorted(pl.operators().keys()),
                }
            )
        return out

    def detect_plugins(self, bundle_or_path: GlossBundle | str) -> list[tuple[DomainPlugin, dict[str, Any]]]:
        b = bundle_or_path if isinstance(bundle_or_path, GlossBundle) else load_bundle(bundle_or_path)
        hits: list[tuple[DomainPlugin, dict[str, Any]]] = []
        for pl in self._plugins.values():
            m = pl.detect(b)
            if m is not None:
                hits.append((pl, m))
        return hits

    def run_operator(
        self,
        bundle_or_path: GlossBundle | str,
        plugin_id: str,
        op_name: str,
        args: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        b = bundle_or_path if isinstance(bundle_or_path, GlossBundle) else load_bundle(bundle_or_path)
        pl = self.get(plugin_id)
        if pl is None:
            return {
                "ok": False,
                "gate_status": "FAIL",
                "error_code": "UNKNOWN_PLUGIN",
                "summary": f"Plugin '{plugin_id}' is not registered.",
                "available_plugins": sorted(self._plugins.keys()),
            }
        ops = pl.operators()
        fn = ops.get(op_name)
        if fn is None:
            return {
                "ok": False,
                "gate_status": "FAIL",
                "error_code": "UNKNOWN_PLUGIN_OPERATOR",
                "summary": f"Operator '{op_name}' not found in plugin '{plugin_id}'.",
                "available_operators": sorted(ops.keys()),
            }
        return fn(b, dict(args or {}))

    def dispatch_claim_hook(
        self,
        bundle: GlossBundle,
        table_id: str,
        cols: list[str],
        rows: list[dict[str, str]],
        claim: dict[str, Any],
    ) -> dict[str, Any] | None:
        for pl in self._plugins.values():
            hook_res = pl.evaluate_claim_hook(bundle, table_id, cols, rows, claim)
            if hook_res is not None:
                return hook_res
        return None

    def dispatch_hypothesis_check(
        self,
        bundle: GlossBundle,
        check_spec: dict[str, Any],
    ) -> dict[str, Any] | None:
        for pl in self._plugins.values():
            res = pl.check_hypothesis(bundle, check_spec)
            if res is not None:
                return res
        return None


_DEFAULT_REGISTRY = PluginRegistry()
_DEFAULT_REGISTRY.register(SurvivalPlugin())
_DEFAULT_REGISTRY.register(PhylogenyPlugin())
_DEFAULT_REGISTRY.register(PerturbationPlugin())
_DEFAULT_REGISTRY.register(SpatialPlugin())


def get_plugin_registry() -> PluginRegistry:
    return _DEFAULT_REGISTRY


def register_plugin(plugin: DomainPlugin) -> None:
    _DEFAULT_REGISTRY.register(plugin)


def list_plugins() -> list[dict[str, Any]]:
    return _DEFAULT_REGISTRY.list_plugins()


def run_plugin_operator(
    bundle_or_path: GlossBundle | str,
    plugin_id: str,
    op_name: str,
    args: dict[str, Any] | None = None,
) -> dict[str, Any]:
    return _DEFAULT_REGISTRY.run_operator(bundle_or_path, plugin_id, op_name, args)
