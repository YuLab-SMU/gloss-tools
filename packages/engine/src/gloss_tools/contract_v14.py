"""Schema v1.4.0 companion sidecar builder & deterministic manifest signer.

Used during pre-upstream-release workflows or non-R compilers to attach U6 (polygons),
U7 (spatial backdrops & entity bridges), U8 (enriched phylogeny metadata), and
U9 (macro/micro entity tiering & compact CSC sparse feature sidecars) cleanly onto a
newly compiled `.gloss/` bundle BEFORE publishing it as an immutable crystal.
"""

from __future__ import annotations

import csv
import hashlib
import json
from pathlib import Path
from typing import Any

from .bundle import write_sparse_feature_sidecar


def resign_bundle_manifest(bundle_dir: str | Path) -> dict[str, Any]:
    """Recompute deterministic SHA-256 digests & byte lengths for every file in a bundle during build."""
    bdir = Path(bundle_dir).resolve()
    manifest_p = bdir / "manifest.json"
    am_p = bdir / "asset-map.json"
    if not am_p.is_file():
        raise FileNotFoundError(f"Missing asset-map.json in {bdir}")

    am = json.loads(am_p.read_text(encoding="utf-8"))
    manifest = json.loads(manifest_p.read_text(encoding="utf-8")) if manifest_p.is_file() else {}

    files_entries: list[dict[str, Any]] = []
    for fp in sorted(bdir.rglob("*")):
        if not fp.is_file():
            continue
        rel = fp.relative_to(bdir).as_posix()
        if rel == "manifest.json":
            continue
        raw = fp.read_bytes()
        files_entries.append(
            {
                "path": rel,
                "bytes": len(raw),
                "sha256": hashlib.sha256(raw).hexdigest(),
            }
        )

    manifest["format"] = manifest.get("format") or "gloss-manifest"
    manifest["schema_version"] = am.get("schema_version") or manifest.get("schema_version") or "1.4.0"
    manifest["capture_id"] = am.get("capture_id") or manifest.get("capture_id")
    if am.get("parent_capture_id"):
        manifest["parent_capture_id"] = am["parent_capture_id"]
    manifest["files"] = files_entries
    manifest_p.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    return manifest


def augment_bundle_v14(
    bundle_dir: str | Path,
    *,
    parent_capture_id: str | None = None,
    data_funnel: dict[str, Any] | None = None,
    analysis_stage: str | None = None,
    spatial_resolution: str | None = None,
    micro_entity_columns: list[str] | None = None,
    tree_updates: dict[str, Any] | None = None,
    node_updates: dict[str, dict[str, Any]] | None = None,
    polygons_leaf_id: str | None = None,
    polygons_payload: dict[str, Any] | None = None,
    spatial_backdrops: list[dict[str, Any]] | None = None,
    entity_bridges: list[dict[str, Any]] | None = None,
    bridge_tables: dict[str, tuple[list[str], list[list[Any]]]] | None = None,
    sparse_sidecar: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Attach Schema 1.4.0 incremental metadata/sidecars at build time and re-sign manifest.json.

    IMPORTANT: Intended strictly for bundle build time (right after `gl_asset_bundle()`),
    never to mutate an already published crystal after verification.
    """
    bdir = Path(bundle_dir).resolve()
    am_p = bdir / "asset-map.json"
    am = json.loads(am_p.read_text(encoding="utf-8"))
    am["schema_version"] = "1.4.0"

    if parent_capture_id:
        am["parent_capture_id"] = parent_capture_id

    ir = am.setdefault("ir", {})
    scene = am.setdefault("scene", {})

    if data_funnel is not None:
        ir["data_funnel"] = data_funnel
    if analysis_stage is not None:
        ir["analysis_stage"] = analysis_stage
    if spatial_resolution is not None:
        ir["spatial_resolution"] = spatial_resolution

    if micro_entity_columns:
        micro_set = {c.lower() for c in micro_entity_columns}
        for ent in am.get("entities") or []:
            ename = str(ent.get("name") or "").lower()
            erole = str(ent.get("entity_role") or "").lower()
            cols_bound = {str(b.get("column") or "").lower() for b in (ent.get("bindings") or [])}
            if ename in micro_set or erole in micro_set or (cols_bound & micro_set):
                ent["granularity"] = "micro"

    if tree_updates or node_updates:
        trees = ir.get("trees") or []
        if trees:
            tr0 = trees[0]
            if tree_updates:
                tr0.update(tree_updates)
            if node_updates:
                for nd in tr0.get("nodes") or []:
                    nid = str(nd.get("node_id") or "")
                    if nid in node_updates:
                        nd.update(node_updates[nid])

    if polygons_leaf_id and polygons_payload is not None:
        pdir = bdir / "scene" / "polygons"
        pdir.mkdir(parents=True, exist_ok=True)
        (pdir / f"{polygons_leaf_id}.json").write_text(
            json.dumps(polygons_payload, separators=(",", ":")) + "\n",
            encoding="utf-8",
        )
        scene.setdefault("polygon_leaves", [])
        if polygons_leaf_id not in scene["polygon_leaves"]:
            scene["polygon_leaves"].append(polygons_leaf_id)

    if spatial_backdrops:
        scene["spatial_backdrops"] = list(spatial_backdrops)

    if bridge_tables:
        tdir = bdir / "tables"
        tdir.mkdir(parents=True, exist_ok=True)
        for btid, (cols, rows) in bridge_tables.items():
            with (tdir / f"{btid}.csv").open("w", encoding="utf-8", newline="") as fh:
                w = csv.writer(fh)
                w.writerow(cols)
                w.writerows(rows)

    if entity_bridges:
        ir["entity_bridges"] = list(entity_bridges)

    if sparse_sidecar:
        write_sparse_feature_sidecar(
            bdir,
            matrix_id=str(sparse_sidecar["matrix_id"]),
            genes=list(sparse_sidecar["genes"]),
            n_obs=int(sparse_sidecar["n_obs"]),
            csc_columns=dict(sparse_sidecar["csc_columns"]),
        )

    am_p.write_text(json.dumps(am, indent=2) + "\n", encoding="utf-8")
    manifest = resign_bundle_manifest(bdir)
    return {"ok": True, "bundle_dir": str(bdir), "capture_id": am.get("capture_id"), "n_files": len(manifest["files"])}
