//! Zero-glue WebAssembly (`wasm32-unknown-unknown`) binding for `gloss-core`.
//!
//! Protocol:
//! - Host allocates input slices via `gloss_alloc(size)` and frees them via `gloss_dealloc(ptr, size)`.
//! - `gloss_invoke` and `gloss_invoke_bin` return a packed `u64`: `(res_ptr << 32) | res_len`.
//! - First byte of result slice is status (`0x00` = OK payload follows, `0x01` = UTF-8 error message follows).
//! - Host frees the returned result slice via `gloss_dealloc(res_ptr, res_len)`.

use std::ptr;
use std::slice;

#[no_mangle]
pub extern "C" fn gloss_alloc(size: usize) -> *mut u8 {
    let boxed: Box<[u8]> = vec![0u8; size].into_boxed_slice();
    Box::into_raw(boxed) as *mut u8
}

#[no_mangle]
pub unsafe extern "C" fn gloss_dealloc(ptr: *mut u8, size: usize) {
    if ptr.is_null() {
        return;
    }
    let slice_ptr = ptr::slice_from_raw_parts_mut(ptr, size);
    drop(Box::from_raw(slice_ptr));
}

fn pack_response(status: u8, payload: &[u8]) -> u64 {
    let mut out = Vec::with_capacity(1 + payload.len());
    out.push(status);
    out.extend_from_slice(payload);
    let boxed: Box<[u8]> = out.into_boxed_slice();
    let len = boxed.len() as u64;
    let ptr = Box::into_raw(boxed) as *mut u8 as usize as u64;
    (ptr << 32) | (len & 0xffff_ffff)
}

#[no_mangle]
pub extern "C" fn gloss_version() -> u64 {
    pack_response(0, env!("CARGO_PKG_VERSION").as_bytes())
}

#[no_mangle]
pub unsafe extern "C" fn gloss_invoke(
    op_ptr: *const u8,
    op_len: usize,
    req_ptr: *const u8,
    req_len: usize,
) -> u64 {
    let op_bytes = if op_len == 0 { &[] } else { slice::from_raw_parts(op_ptr, op_len) };
    let req_bytes = if req_len == 0 { &[] } else { slice::from_raw_parts(req_ptr, req_len) };
    let op_str = match std::str::from_utf8(op_bytes) {
        Ok(s) => s,
        Err(e) => return pack_response(1, format!("invalid utf8 op: {e}").as_bytes()),
    };
    let req_str = match std::str::from_utf8(req_bytes) {
        Ok(s) => s,
        Err(e) => return pack_response(1, format!("invalid utf8 req: {e}").as_bytes()),
    };
    match gloss_core::invoke_json(op_str, req_str) {
        Ok(json_out) => pack_response(0, json_out.as_bytes()),
        Err(err) => pack_response(1, err.as_bytes()),
    }
}

#[no_mangle]
pub unsafe extern "C" fn gloss_invoke_bin(
    op_ptr: *const u8,
    op_len: usize,
    meta_ptr: *const u8,
    meta_len: usize,
    bin_ptr: *const u8,
    bin_len: usize,
) -> u64 {
    let op_bytes = if op_len == 0 { &[] } else { slice::from_raw_parts(op_ptr, op_len) };
    let meta_bytes = if meta_len == 0 { &[] } else { slice::from_raw_parts(meta_ptr, meta_len) };
    let bin_bytes = if bin_len == 0 { &[] } else { slice::from_raw_parts(bin_ptr, bin_len) };
    let op_str = match std::str::from_utf8(op_bytes) {
        Ok(s) => s,
        Err(e) => return pack_response(1, format!("invalid utf8 op: {e}").as_bytes()),
    };
    let meta_str = match std::str::from_utf8(meta_bytes) {
        Ok(s) => s,
        Err(e) => return pack_response(1, format!("invalid utf8 meta: {e}").as_bytes()),
    };
    match gloss_core::invoke_bin(op_str, meta_str, bin_bytes) {
        Ok(out_bytes) => pack_response(0, &out_bytes),
        Err(err) => pack_response(1, err.as_bytes()),
    }
}
