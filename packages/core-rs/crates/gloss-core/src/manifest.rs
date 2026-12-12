//! Cryptographic SHA-256 hashing & deterministic manifest integrity verification.

use serde::{Deserialize, Serialize};
use sha2::{Digest, Sha256};

const HEX_CHARS: &[u8; 16] = b"0123456789abcdef";

pub fn sha256_hex(data: &[u8]) -> String {
    let digest = Sha256::digest(data);
    let mut out = String::with_capacity(64);
    for b in digest {
        out.push(HEX_CHARS[(b >> 4) as usize] as char);
        out.push(HEX_CHARS[(b & 0x0f) as usize] as char);
    }
    out
}

#[derive(Debug, Deserialize)]
pub struct ManifestBatchItem {
    pub path: String,
    #[serde(default)]
    pub expected: String,
    /// Raw UTF-8 text or base64-encoded bytes (when `is_base64` is true)
    pub content: String,
    #[serde(default)]
    pub is_base64: bool,
}

#[derive(Debug, Deserialize)]
pub struct VerifyManifestBatchReq {
    pub items: Vec<ManifestBatchItem>,
}

#[derive(Debug, Serialize)]
pub struct ManifestMismatch {
    pub path: String,
    pub reason: String,
    pub expected: String,
    pub actual: String,
}

#[derive(Debug, Serialize)]
pub struct VerifyManifestBatchRes {
    pub ok: bool,
    pub checked: usize,
    pub digests: Vec<(String, String)>,
    pub mismatches: Vec<ManifestMismatch>,
}

pub fn decode_base64(input: &str) -> Result<Vec<u8>, String> {
    let mut out = Vec::with_capacity((input.len() * 3) / 4);
    let mut buf: u32 = 0;
    let mut bits: u32 = 0;
    for &b in input.as_bytes() {
        let val = match b {
            b'A'..=b'Z' => b - b'A',
            b'a'..=b'z' => b - b'a' + 26,
            b'0'..=b'9' => b - b'0' + 52,
            b'+' => 62,
            b'/' => 63,
            b'=' => break,
            b' ' | b'\n' | b'\r' | b'\t' => continue,
            _ => return Err(format!("invalid base64 byte: {b}")),
        };
        buf = (buf << 6) | (val as u32);
        bits += 6;
        if bits >= 8 {
            bits -= 8;
            out.push(((buf >> bits) & 0xff) as u8);
        }
    }
    Ok(out)
}

pub fn verify_manifest_batch(req: &VerifyManifestBatchReq) -> Result<VerifyManifestBatchRes, String> {
    let mut mismatches = Vec::new();
    let mut digests = Vec::with_capacity(req.items.len());
    for item in &req.items {
        let bytes = if item.is_base64 {
            decode_base64(&item.content)?
        } else {
            item.content.as_bytes().to_vec()
        };
        let actual = sha256_hex(&bytes);
        if !item.expected.is_empty() && actual != item.expected {
            mismatches.push(ManifestMismatch {
                path: item.path.clone(),
                reason: "sha256_mismatch".to_string(),
                expected: item.expected.clone(),
                actual: actual.clone(),
            });
        }
        digests.push((item.path.clone(), actual));
    }
    Ok(VerifyManifestBatchRes {
        ok: mismatches.is_empty(),
        checked: req.items.len(),
        digests,
        mismatches,
    })
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn test_sha256_empty_and_abc() {
        assert_eq!(
            sha256_hex(b""),
            "e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855"
        );
        assert_eq!(
            sha256_hex(b"abc"),
            "ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad"
        );
    }
}
