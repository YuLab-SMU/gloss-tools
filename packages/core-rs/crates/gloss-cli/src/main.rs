//! Standalone zero-Python deterministic native CLI (`gloss-core-cli`).

use std::env;
use std::fs;
use std::path::Path;
use std::process;

use serde_json::{json, Value};

fn usage() -> ! {
    eprintln!(
        "gloss-core-cli {} — zero-Python deterministic verifier & geometry engine\n\
         Usage:\n\
           gloss-core-cli version\n\
           gloss-core-cli verify-manifest <bundle.gloss>\n\
           gloss-core-cli index-svg <file.svg>\n\
           gloss-core-cli verify-view <bundle.gloss> <derived.svg> [--tol 0.05]\n\
           gloss-core-cli parse-layout <expr>",
        env!("CARGO_PKG_VERSION")
    );
    process::exit(2);
}

fn read_json_file(p: &Path) -> Result<Value, String> {
    let txt = fs::read_to_string(p).map_err(|e| format!("read {}: {e}", p.display()))?;
    serde_json::from_str(&txt).map_err(|e| format!("parse {}: {e}", p.display()))
}

fn run() -> Result<(), String> {
    let args: Vec<String> = env::args().skip(1).collect();
    if args.is_empty() {
        usage();
    }
    match args[0].as_str() {
        "version" => {
            println!("{}", env!("CARGO_PKG_VERSION"));
            Ok(())
        }
        "index-svg" => {
            let p = args.get(1).ok_or("missing <file.svg>")?;
            let bytes = fs::read(p).map_err(|e| format!("read {p}: {e}"))?;
            let out = gloss_core::invoke_bin("index_svg_world", "{}", &bytes)?;
            println!("{}", String::from_utf8_lossy(&out));
            Ok(())
        }
        "parse-layout" => {
            let expr = args.get(1).ok_or("missing <expr>")?;
            let out = gloss_core::invoke_json("parse_layout_algebra", &json!({"expr": expr}).to_string())?;
            println!("{out}");
            Ok(())
        }
        "verify-manifest" => {
            let bdir = Path::new(args.get(1).ok_or("missing <bundle.gloss>")?);
            let manifest = read_json_file(&bdir.join("manifest.json"))?;
            let files = manifest
                .get("files")
                .and_then(|v| v.as_array())
                .ok_or("manifest.json missing files array")?;
            let mut mismatches = Vec::new();
            let mut checked = 0usize;
            for entry in files {
                let rel = entry.get("path").and_then(|v| v.as_str()).unwrap_or("");
                let expected = entry.get("sha256").and_then(|v| v.as_str()).unwrap_or("");
                let fp = bdir.join(rel);
                if !fp.is_file() {
                    mismatches.push(json!({"path": rel, "reason": "missing_file"}));
                    continue;
                }
                let raw = fs::read(&fp).map_err(|e| format!("read {}: {e}", fp.display()))?;
                let actual = gloss_core::manifest::sha256_hex(&raw);
                checked += 1;
                if !expected.is_empty() && actual != expected {
                    mismatches.push(json!({
                        "path": rel,
                        "reason": "sha256_mismatch",
                        "expected": expected,
                        "actual": actual,
                    }));
                }
            }
            let valid = mismatches.is_empty();
            println!(
                "{}",
                serde_json::to_string_pretty(&json!({
                    "ok": valid,
                    "valid": valid,
                    "checked": checked,
                    "mismatches": mismatches,
                    "engine_backend": "rust"
                }))
                .unwrap()
            );
            if !valid {
                process::exit(1);
            }
            Ok(())
        }
        "verify-view" => {
            let bdir = Path::new(args.get(1).ok_or("missing <bundle.gloss>")?);
            let dsvg = Path::new(args.get(2).ok_or("missing <derived.svg>")?);
            let mut tol_pt = 0.05f64;
            if args.len() >= 5 && args[3] == "--tol" {
                tol_pt = args[4].parse().map_err(|_| "invalid --tol")?;
            }
            let asset_map = read_json_file(&bdir.join("asset-map.json"))?;
            let leaves = read_json_file(&bdir.join("scene/leaves.json")).unwrap_or_else(|_| json!([]));
            let elements = read_json_file(&bdir.join("scene/elements.json")).unwrap_or_else(|_| json!([]));
            let orig_svg = fs::read_to_string(bdir.join("scene/scene.svg"))
                .map_err(|e| format!("read orig scene.svg: {e}"))?;
            let derived_svg = fs::read_to_string(dsvg)
                .map_err(|e| format!("read derived svg: {e}"))?;
            let req = json!({
                "asset_map": asset_map,
                "leaves": leaves,
                "elements": elements,
                "orig_svg": orig_svg,
                "derived_svg": derived_svg,
                "authorized_gates": [],
                "tol_pt": tol_pt,
                "allow_label_move": true
            });
            let out = gloss_core::invoke_json("verify_view", &req.to_string())?;
            let parsed: Value = serde_json::from_str(&out).unwrap_or_else(|_| json!({"ok": false}));
            println!("{}", serde_json::to_string_pretty(&parsed).unwrap());
            if !parsed.get("ok").and_then(|v| v.as_bool()).unwrap_or(false) {
                process::exit(1);
            }
            Ok(())
        }
        _ => usage(),
    }
}

fn main() {
    if let Err(err) = run() {
        eprintln!("error: {err}");
        process::exit(1);
    }
}
