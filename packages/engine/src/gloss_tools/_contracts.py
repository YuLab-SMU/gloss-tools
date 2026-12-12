"""TypedDict data contracts mirrored from `schemas/v1.4/*.schema.json`."""

from __future__ import annotations

from typing import Any, Literal, TypedDict


class DerivedSvgDigest(TypedDict):
    path: str
    bytes: int
    sha256: str


class FidelityReceipt(TypedDict, total=False):
    ok: bool
    format: Literal["gloss-view-receipt"]
    view_id: str
    gate_status: Literal["PASS", "FAIL"]
    schema_version: str
    capture_id: str | None
    parent_manifest_sha256: str | None
    parent_scene_sha256: str
    derived_svg: DerivedSvgDigest
    checked_data_leaves: int
    checked_primitives: int
    checked_texts: int
    max_affine_residual_pt: float
    tol_pt: float
    authorized_gates: list[str]
    operations: list[dict[str, Any]]
    violations: list[dict[str, Any]]
    verified_at: str
    engine_backend: Literal["python", "rust", "wasm"]
    error_code: str
    retry_guidance: str


class PerceptualCounts(TypedDict):
    warn: int
    advisory: int
    total: int


class PerceptualAuditReport(TypedDict, total=False):
    ok: bool
    perceptual_status: Literal["PASS", "ADVISORY", "WARN"]
    score: int
    counts: PerceptualCounts
    metrics: dict[str, Any]
    findings: list[dict[str, Any]]
    recommended_view_ops: list[dict[str, Any]]


class LayoutAlgebraResult(TypedDict, total=False):
    ok: bool
    error: str
    expr: str
    tree: dict[str, Any]
    figures: list[str]
    views: list[dict[str, Any]]
    has_composable_views: bool


class PolygonEntry(TypedDict, total=False):
    poly_id: str
    element_id: str | None
    built_row_id: int | None
    raw_row_id: int | None
    bbox_pt: list[float]
    ring_pt: list[list[float]]
    tissue_centroid: list[float] | None


class SparseCscMeta(TypedDict):
    format: Literal["gloss-sparse-csc-v1"]
    bin_path: str
    n_obs: int
    genes: list[str]
    col_index: dict[str, list[int]]
