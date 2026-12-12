//! `gloss-core`: Pure-Rust, zero-OS-I/O deterministic micro-kernel shared across
//! Python (`PyO3` / `C-ABI`), Browser WebAssembly (`gloss-wasm`), upstream R (`gloss_core.h`), and CLI.

pub mod fidelity;
pub mod grammar;
pub mod manifest;
pub mod perceptual;
pub mod scene;
pub mod spatial;
pub mod tabular;
pub mod view;

use serde::Deserialize;
use serde_json::{json, Value};

#[derive(Debug, Deserialize)]
struct QuantileReq {
    values: Vec<f64>,
    p: f64,
}

#[derive(Debug, Deserialize)]
struct SpearmanReq {
    xs: Vec<f64>,
    ys: Vec<f64>,
}

#[derive(Debug, Deserialize)]
struct ColorDeltaEReq {
    hex1: String,
    hex2: String,
    #[serde(default)]
    deficiency: Option<String>,
}

#[derive(Debug, Deserialize)]
struct SweepOverplotReq {
    /// Each item is `[x0, y0, x1, y1, is_opaque]`
    marks: Vec<(f64, f64, f64, f64, bool)>,
    #[serde(default = "default_true")]
    cap_1500: bool,
}

fn default_true() -> bool {
    true
}

#[derive(Debug, Deserialize)]
struct LayoutExprReq {
    expr: String,
}

#[derive(Debug, Deserialize)]
struct EncodeSparseCscReq {
    indices: Vec<u32>,
    values: Vec<f32>,
    #[serde(default = "default_zlib_level")]
    level: u8,
}

fn default_zlib_level() -> u8 {
    6
}

/// Unified JSON-in / JSON-out deterministic operator dispatch.
pub fn invoke_json(op: &str, req_json: &str) -> Result<String, String> {
    let val: Value = match op {
        "version" => json!({
            "version": env!("CARGO_PKG_VERSION"),
            "backend": if cfg!(target_arch = "wasm32") { "wasm" } else { "rust" }
        }),
        "verify_manifest_batch" => {
            let req: manifest::VerifyManifestBatchReq =
                serde_json::from_str(req_json).map_err(|e| format!("bad req: {e}"))?;
            let res = manifest::verify_manifest_batch(&req)?;
            serde_json::to_value(res).map_err(|e| e.to_string())?
        }
        "quantile_r7" => {
            let req: QuantileReq =
                serde_json::from_str(req_json).map_err(|e| format!("bad req: {e}"))?;
            let q = tabular::quantile_r7(&req.values, req.p);
            json!({ "value": if q.is_finite() { json!(q) } else { Value::Null } })
        }
        "spearman_rho" => {
            let req: SpearmanReq =
                serde_json::from_str(req_json).map_err(|e| format!("bad req: {e}"))?;
            json!({ "value": tabular::spearman_rho(&req.xs, &req.ys) })
        }
        "spatial_query_polygons" => {
            let req: spatial::SpatialPolygonsReq =
                serde_json::from_str(req_json).map_err(|e| format!("bad req: {e}"))?;
            serde_json::to_value(spatial::query_polygons(&req)).map_err(|e| e.to_string())?
        }
        "spatial_query_points" => {
            let req: spatial::SpatialPointsReq =
                serde_json::from_str(req_json).map_err(|e| format!("bad req: {e}"))?;
            serde_json::to_value(spatial::query_points(&req)).map_err(|e| e.to_string())?
        }
        "verify_view" => {
            let req: fidelity::VerifyViewReq =
                serde_json::from_str(req_json).map_err(|e| format!("bad req: {e}"))?;
            fidelity::verify_view_in_memory(&req)?
        }
        "color_delta_e" => {
            let req: ColorDeltaEReq =
                serde_json::from_str(req_json).map_err(|e| format!("bad req: {e}"))?;
            let v = perceptual::color_delta_e(&req.hex1, &req.hex2, req.deficiency.as_deref());
            json!({ "value": v })
        }
        "sweep_overplotting" => {
            let req: SweepOverplotReq =
                serde_json::from_str(req_json).map_err(|e| format!("bad req: {e}"))?;
            let res = perceptual::sweep_overplotting(&req.marks, req.cap_1500);
            serde_json::to_value(res).map_err(|e| e.to_string())?
        }
        "audit_perceptual" => {
            let req: perceptual::AuditPerceptualReq =
                serde_json::from_str(req_json).map_err(|e| format!("bad req: {e}"))?;
            perceptual::audit_perceptual_in_memory(&req)?
        }
        "parse_layout_algebra" => {
            let req: LayoutExprReq =
                serde_json::from_str(req_json).map_err(|e| format!("bad req: {e}"))?;
            grammar::parse_layout_algebra(&req.expr)
        }
        "solve_label_collisions" => {
            let req: view::SolveLabelCollisionsReq =
                serde_json::from_str(req_json).map_err(|e| format!("bad req: {e}"))?;
            serde_json::to_value(view::solve_label_collisions(&req)).map_err(|e| e.to_string())?
        }
        _ => return Err(format!("unknown gloss-core json operator: {op}")),
    };
    serde_json::to_string(&val).map_err(|e| e.to_string())
}

/// Unified binary-direct operator dispatch (zero Base64 overhead for SVG, CSV, CSC, SHA-256).
pub fn invoke_bin(op: &str, meta_json: &str, bin: &[u8]) -> Result<Vec<u8>, String> {
    match op {
        "sha256_hex" => Ok(manifest::sha256_hex(bin).into_bytes()),
        "decode_sparse_csc" => tabular::decode_sparse_csc_raw(bin),
        "decode_sparse_csc_json" => {
            let dec = tabular::decode_sparse_csc_json(bin)?;
            serde_json::to_vec(&dec).map_err(|e| e.to_string())
        }
        "encode_sparse_csc" => {
            let req: EncodeSparseCscReq =
                serde_json::from_str(meta_json).map_err(|e| format!("bad meta: {e}"))?;
            Ok(tabular::encode_sparse_csc_raw(&req.indices, &req.values, req.level))
        }
        "parse_csv_columns" => {
            let meta: tabular::ParseCsvMeta = if meta_json.trim().is_empty() {
                tabular::ParseCsvMeta { wanted: Vec::new() }
            } else {
                serde_json::from_str(meta_json).map_err(|e| format!("bad meta: {e}"))?
            };
            let res = tabular::parse_csv_columns(bin, &meta.wanted)?;
            serde_json::to_vec(&res).map_err(|e| e.to_string())
        }
        "index_svg_world" => {
            let svg = std::str::from_utf8(bin).map_err(|e| format!("invalid utf8 svg: {e}"))?;
            let idx = scene::index_svg_world(svg)?;
            serde_json::to_vec(&idx).map_err(|e| e.to_string())
        }
        _ => Err(format!("unknown gloss-core bin operator: {op}")),
    }
}
