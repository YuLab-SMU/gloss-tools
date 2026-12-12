//! C-ABI shared/static library binding for `gloss-core`.
//! Consumed by Python `_core_bridge.py` (GIL-free ctypes), C/C++, and upstream R `gloss`.

use std::ffi::c_char;
use std::ptr;
use std::slice;

static VERSION_CSTR: &[u8] = concat!(env!("CARGO_PKG_VERSION"), "\0").as_bytes();

#[no_mangle]
pub extern "C" fn gloss_core_version() -> *const c_char {
    VERSION_CSTR.as_ptr() as *const c_char
}

fn write_out_buf(bytes: Vec<u8>, out_ptr: *mut *mut u8, out_len: *mut usize) {
    let boxed: Box<[u8]> = bytes.into_boxed_slice();
    let len = boxed.len();
    let raw = Box::into_raw(boxed) as *mut u8;
    unsafe {
        if !out_ptr.is_null() {
            *out_ptr = raw;
        }
        if !out_len.is_null() {
            *out_len = len;
        }
    }
}

#[no_mangle]
pub unsafe extern "C" fn gloss_core_free(ptr: *mut u8, len: usize) {
    if ptr.is_null() {
        return;
    }
    let slice_ptr = ptr::slice_from_raw_parts_mut(ptr, len);
    drop(Box::from_raw(slice_ptr));
}

#[no_mangle]
pub unsafe extern "C" fn gloss_core_invoke(
    op_ptr: *const u8,
    op_len: usize,
    req_ptr: *const u8,
    req_len: usize,
    out_ptr: *mut *mut u8,
    out_len: *mut usize,
) -> i32 {
    if op_ptr.is_null() || (req_len > 0 && req_ptr.is_null()) {
        write_out_buf(b"null input pointer".to_vec(), out_ptr, out_len);
        return 1;
    }
    let op_bytes = slice::from_raw_parts(op_ptr, op_len);
    let req_bytes = if req_len == 0 {
        &[]
    } else {
        slice::from_raw_parts(req_ptr, req_len)
    };
    let op_str = match std::str::from_utf8(op_bytes) {
        Ok(s) => s,
        Err(e) => {
            write_out_buf(format!("invalid utf8 op: {e}").into_bytes(), out_ptr, out_len);
            return 2;
        }
    };
    let req_str = match std::str::from_utf8(req_bytes) {
        Ok(s) => s,
        Err(e) => {
            write_out_buf(format!("invalid utf8 req: {e}").into_bytes(), out_ptr, out_len);
            return 2;
        }
    };
    match gloss_core::invoke_json(op_str, req_str) {
        Ok(json_out) => {
            write_out_buf(json_out.into_bytes(), out_ptr, out_len);
            0
        }
        Err(err) => {
            write_out_buf(err.into_bytes(), out_ptr, out_len);
            3
        }
    }
}

#[no_mangle]
pub unsafe extern "C" fn gloss_core_invoke_bin(
    op_ptr: *const u8,
    op_len: usize,
    meta_ptr: *const u8,
    meta_len: usize,
    bin_ptr: *const u8,
    bin_len: usize,
    out_ptr: *mut *mut u8,
    out_len: *mut usize,
) -> i32 {
    if op_ptr.is_null() || (meta_len > 0 && meta_ptr.is_null()) || (bin_len > 0 && bin_ptr.is_null()) {
        write_out_buf(b"null input pointer".to_vec(), out_ptr, out_len);
        return 1;
    }
    let op_bytes = slice::from_raw_parts(op_ptr, op_len);
    let meta_bytes = if meta_len == 0 {
        &[]
    } else {
        slice::from_raw_parts(meta_ptr, meta_len)
    };
    let bin_bytes = if bin_len == 0 {
        &[]
    } else {
        slice::from_raw_parts(bin_ptr, bin_len)
    };
    let op_str = match std::str::from_utf8(op_bytes) {
        Ok(s) => s,
        Err(e) => {
            write_out_buf(format!("invalid utf8 op: {e}").into_bytes(), out_ptr, out_len);
            return 2;
        }
    };
    let meta_str = match std::str::from_utf8(meta_bytes) {
        Ok(s) => s,
        Err(e) => {
            write_out_buf(format!("invalid utf8 meta: {e}").into_bytes(), out_ptr, out_len);
            return 2;
        }
    };
    match gloss_core::invoke_bin(op_str, meta_str, bin_bytes) {
        Ok(out_bytes) => {
            write_out_buf(out_bytes, out_ptr, out_len);
            0
        }
        Err(err) => {
            write_out_buf(err.into_bytes(), out_ptr, out_len);
            3
        }
    }
}
