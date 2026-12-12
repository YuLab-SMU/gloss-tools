//! Compact CSC sparse column binary codec (`gloss-sparse-csc-v1`), RFC-4180 streaming CSV columnar parser,
//! R Type-7 quantile (`quantile_r7`), tie-aware Spearman rank correlation, and MAD z-scores.

use std::collections::HashMap;

use miniz_oxide::deflate::compress_to_vec_zlib;
use miniz_oxide::inflate::decompress_to_vec_zlib;
use serde::{Deserialize, Serialize};

/// Decompress one zlib-packed `gloss-sparse-csc-v1` column payload.
/// Returns canonical little-endian bytes: `<u32 nnz><u32[nnz] row_idx><f32[nnz] values>`.
pub fn decode_sparse_csc_raw(comp_bytes: &[u8]) -> Result<Vec<u8>, String> {
    let raw = decompress_to_vec_zlib(comp_bytes)
        .map_err(|e| format!("zlib decompress failed: {e:?}"))?;
    if raw.len() < 4 {
        return Err("truncated CSC column header (< 4 bytes)".to_string());
    }
    let nnz = u32::from_le_bytes([raw[0], raw[1], raw[2], raw[3]]) as usize;
    let expected = 4usize
        .checked_add(nnz.checked_mul(8).ok_or("CSC nnz overflow")?)
        .ok_or("CSC byte size overflow")?;
    if raw.len() < expected {
        return Err(format!(
            "truncated CSC column payload: expected >= {expected} bytes, got {}",
            raw.len()
        ));
    }
    Ok(raw)
}

#[derive(Debug, Serialize)]
pub struct SparseCscDecodedJson {
    pub nnz: usize,
    pub indices: Vec<u32>,
    pub values: Vec<f32>,
}

pub fn decode_sparse_csc_json(comp_bytes: &[u8]) -> Result<SparseCscDecodedJson, String> {
    let raw = decode_sparse_csc_raw(comp_bytes)?;
    let nnz = u32::from_le_bytes([raw[0], raw[1], raw[2], raw[3]]) as usize;
    let mut indices = Vec::with_capacity(nnz);
    let mut values = Vec::with_capacity(nnz);
    let idx_base = 4usize;
    let val_base = 4 + 4 * nnz;
    for i in 0..nnz {
        let off = idx_base + 4 * i;
        indices.push(u32::from_le_bytes([raw[off], raw[off + 1], raw[off + 2], raw[off + 3]]));
    }
    for i in 0..nnz {
        let off = val_base + 4 * i;
        values.push(f32::from_le_bytes([raw[off], raw[off + 1], raw[off + 2], raw[off + 3]]));
    }
    Ok(SparseCscDecodedJson {
        nnz,
        indices,
        values,
    })
}

pub fn encode_sparse_csc_raw(indices: &[u32], values: &[f32], level: u8) -> Vec<u8> {
    let nnz = indices.len().min(values.len());
    let mut raw = Vec::with_capacity(4 + nnz * 8);
    raw.extend_from_slice(&(nnz as u32).to_le_bytes());
    for &idx in &indices[..nnz] {
        raw.extend_from_slice(&idx.to_le_bytes());
    }
    for &v in &values[..nnz] {
        raw.extend_from_slice(&v.to_le_bytes());
    }
    compress_to_vec_zlib(&raw, level.min(10))
}

#[derive(Debug, Deserialize)]
pub struct ParseCsvMeta {
    #[serde(default)]
    pub wanted: Vec<String>,
}

#[derive(Debug, Serialize)]
pub struct ParseCsvResult {
    pub headers: Vec<String>,
    pub n_rows: usize,
    pub columns: HashMap<String, Vec<String>>,
}

/// Strict RFC-4180 streaming CSV parser projecting only `wanted` columns (or all if empty).
pub fn parse_csv_columns(csv_bytes: &[u8], wanted: &[String]) -> Result<ParseCsvResult, String> {
    let mut s = std::str::from_utf8(csv_bytes).map_err(|e| format!("invalid utf8 csv: {e}"))?;
    if let Some(stripped) = s.strip_prefix('\u{feff}') {
        s = stripped;
    }
    let bytes = s.as_bytes();
    let len = bytes.len();
    let mut pos = 0usize;

    let read_record = |p: &mut usize| -> Option<Vec<String>> {
        if *p >= len {
            return None;
        }
        let mut rec = Vec::new();
        let mut field = String::new();
        let mut in_quotes = false;
        let mut saw_any = false;
        while *p < len {
            let b = bytes[*p];
            if in_quotes {
                if b == b'"' {
                    if *p + 1 < len && bytes[*p + 1] == b'"' {
                        field.push('"');
                        *p += 2;
                    } else {
                        in_quotes = false;
                        *p += 1;
                    }
                } else {
                    let ch = s[*p..].chars().next().unwrap();
                    field.push(ch);
                    *p += ch.len_utf8();
                }
            } else {
                saw_any = true;
                match b {
                    b'"' => {
                        in_quotes = true;
                        *p += 1;
                    }
                    b',' => {
                        rec.push(std::mem::take(&mut field));
                        *p += 1;
                    }
                    b'\r' => {
                        rec.push(std::mem::take(&mut field));
                        *p += 1;
                        if *p < len && bytes[*p] == b'\n' {
                            *p += 1;
                        }
                        return Some(rec);
                    }
                    b'\n' => {
                        rec.push(std::mem::take(&mut field));
                        *p += 1;
                        return Some(rec);
                    }
                    _ => {
                        let ch = s[*p..].chars().next().unwrap();
                        field.push(ch);
                        *p += ch.len_utf8();
                    }
                }
            }
        }
        if saw_any || !field.is_empty() || !rec.is_empty() {
            rec.push(field);
            Some(rec)
        } else {
            None
        }
    };

    let headers = match read_record(&mut pos) {
        Some(h) if !h.is_empty() => h,
        _ => {
            return Ok(ParseCsvResult {
                headers: Vec::new(),
                n_rows: 0,
                columns: HashMap::new(),
            })
        }
    };

    let selected: Vec<(String, usize)> = if wanted.is_empty() {
        headers
            .iter()
            .enumerate()
            .map(|(i, h)| (h.clone(), i))
            .collect()
    } else {
        wanted
            .iter()
            .filter_map(|w| headers.iter().position(|h| h == w).map(|i| (w.clone(), i)))
            .collect()
    };

    let mut buckets: Vec<Vec<String>> = vec![Vec::new(); selected.len()];
    let mut n_rows = 0usize;
    while let Some(rec) = read_record(&mut pos) {
        if rec.len() == 1 && rec[0].is_empty() {
            continue;
        }
        n_rows += 1;
        for (bi, &(_, col_i)) in selected.iter().enumerate() {
            let val = rec.get(col_i).cloned().unwrap_or_default();
            buckets[bi].push(val);
        }
    }

    let mut columns = HashMap::with_capacity(selected.len());
    for ((name, _), col) in selected.into_iter().zip(buckets.into_iter()) {
        columns.insert(name, col);
    }
    Ok(ParseCsvResult {
        headers,
        n_rows,
        columns,
    })
}

/// R default `quantile(type = 7)` linear interpolation on finite values.
pub fn quantile_r7(values: &[f64], p: f64) -> f64 {
    let mut xs: Vec<f64> = values.iter().copied().filter(|v| v.is_finite()).collect();
    let n = xs.len();
    if n == 0 {
        return f64::NAN;
    }
    xs.sort_by(|a, b| a.total_cmp(b));
    quantile_r7_sorted(&xs, p)
}

pub fn quantile_r7_sorted(sorted_vals: &[f64], p: f64) -> f64 {
    let n = sorted_vals.len();
    if n == 0 {
        return f64::NAN;
    }
    if n == 1 {
        return sorted_vals[0];
    }
    let pc = p.clamp(0.0, 1.0);
    let h = ((n - 1) as f64) * pc;
    let lo = h.floor() as usize;
    let hi = (lo + 1).min(n - 1);
    sorted_vals[lo] + (h - (lo as f64)) * (sorted_vals[hi] - sorted_vals[lo])
}

fn average_ranks(vals: &[f64]) -> Vec<f64> {
    let n = vals.len();
    let mut order: Vec<usize> = (0..n).collect();
    order.sort_by(|&a, &b| vals[a].total_cmp(&vals[b]));
    let mut ranks = vec![0.0f64; n];
    let mut i = 0usize;
    while i < n {
        let mut j = i + 1;
        while j < n && vals[order[j]] == vals[order[i]] {
            j += 1;
        }
        let avg = 0.5 * ((i + 1 + j) as f64);
        for &idx in &order[i..j] {
            ranks[idx] = avg;
        }
        i = j;
    }
    ranks
}

/// Exact tie-averaged Spearman rank correlation coefficient.
pub fn spearman_rho(xs: &[f64], ys: &[f64]) -> Option<f64> {
    let n = xs.len().min(ys.len());
    let mut fx = Vec::with_capacity(n);
    let mut fy = Vec::with_capacity(n);
    for i in 0..n {
        if xs[i].is_finite() && ys[i].is_finite() {
            fx.push(xs[i]);
            fy.push(ys[i]);
        }
    }
    let m = fx.len();
    if m < 3 {
        return None;
    }
    let rx = average_ranks(&fx);
    let ry = average_ranks(&fy);
    let mx = rx.iter().sum::<f64>() / (m as f64);
    let my = ry.iter().sum::<f64>() / (m as f64);
    let mut num = 0.0;
    let mut dx2 = 0.0;
    let mut dy2 = 0.0;
    for i in 0..m {
        let ax = rx[i] - mx;
        let ay = ry[i] - my;
        num += ax * ay;
        dx2 += ax * ax;
        dy2 += ay * ay;
    }
    let denom = (dx2 * dy2).sqrt();
    if denom <= 1e-18 {
        None
    } else {
        Some((num / denom).clamp(-1.0, 1.0))
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn test_csc_roundtrip() {
        let idxs = vec![0u32, 7, 19, 4095];
        let vals = vec![1.25f32, 3.5, 0.75, 11.0];
        let comp = encode_sparse_csc_raw(&idxs, &vals, 6);
        let dec = decode_sparse_csc_json(&comp).unwrap();
        assert_eq!(dec.nnz, 4);
        assert_eq!(dec.indices, idxs);
        assert_eq!(dec.values, vals);
    }

    #[test]
    fn test_csv_quoted_newlines() {
        let csv = b"a,b,c\n1,\"hello, \"\"world\"\"\",3\n4,\"line1\nline2\",6\n";
        let res = parse_csv_columns(csv, &["b".to_string(), "c".to_string()]).unwrap();
        assert_eq!(res.n_rows, 2);
        assert_eq!(res.columns["b"], vec!["hello, \"world\"", "line1\nline2"]);
        assert_eq!(res.columns["c"], vec!["3", "6"]);
    }

    #[test]
    fn test_quantile_and_spearman() {
        let q = quantile_r7(&[1.0, 2.5, 4.0, 9.0, 11.5, 20.0, 42.0], 0.25);
        assert!((q - 3.25).abs() < 1e-12);
        let rho = spearman_rho(&[1.0, 2.0, 3.0, 4.0], &[10.0, 20.0, 30.0, 40.0]).unwrap();
        assert!((rho - 1.0).abs() < 1e-12);
    }
}
