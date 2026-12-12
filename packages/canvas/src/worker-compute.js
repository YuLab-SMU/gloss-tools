// @ts-check
/* Off-main-thread compute Web Worker for Gloss Web App (gloss_core.wasm + Web Crypto SHA-256 + heavy CSV parsing). */
"use strict";

/** @type {any} */
var _wasmExports = null;
var _enc = new TextEncoder();
var _dec = new TextDecoder("utf-8");

function _wasmReady() {
  return Boolean(_wasmExports && _wasmExports.memory && _wasmExports.gloss_invoke);
}

/**
 * @param {Uint8Array} bytes
 */
function _wasmWrite(bytes) {
  var len = bytes.length;
  var ptr = Number(_wasmExports.gloss_alloc(len));
  if (len > 0) new Uint8Array(_wasmExports.memory.buffer, ptr, len).set(bytes);
  return { ptr: ptr, len: len };
}

/**
 * @param {bigint} packed
 */
function _wasmUnpack(packed) {
  var u64 = BigInt.asUintN(64, packed);
  var ptr = Number(u64 >> BigInt(32));
  var len = Number(u64 & BigInt(0xffffffff));
  var mem = new Uint8Array(_wasmExports.memory.buffer, ptr, len);
  var st = len > 0 ? mem[0] : 1;
  var payload = len > 1 ? mem.slice(1) : new Uint8Array(0);
  _wasmExports.gloss_dealloc(ptr, len);
  if (st !== 0) throw new Error(_dec.decode(payload) || "gloss-wasm worker error");
  return payload;
}

/**
 * @param {string} op
 * @param {any} reqObj
 */
function _wasmJson(op, reqObj) {
  var opB = _wasmWrite(_enc.encode(op));
  var reqB = _wasmWrite(_enc.encode(JSON.stringify(reqObj || {})));
  try {
    var out = _wasmUnpack(_wasmExports.gloss_invoke(opB.ptr, opB.len, reqB.ptr, reqB.len));
    return JSON.parse(_dec.decode(out));
  } finally {
    _wasmExports.gloss_dealloc(opB.ptr, opB.len);
    _wasmExports.gloss_dealloc(reqB.ptr, reqB.len);
  }
}

/**
 * @param {string} op
 * @param {any} metaObj
 * @param {Uint8Array} binBytes
 */
function _wasmBin(op, metaObj, binBytes) {
  var opB = _wasmWrite(_enc.encode(op));
  var mB = _wasmWrite(_enc.encode(JSON.stringify(metaObj || {})));
  var bB = _wasmWrite(binBytes);
  try {
    return _wasmUnpack(_wasmExports.gloss_invoke_bin(opB.ptr, opB.len, mB.ptr, mB.len, bB.ptr, bB.len));
  } finally {
    _wasmExports.gloss_dealloc(opB.ptr, opB.len);
    _wasmExports.gloss_dealloc(mB.ptr, mB.len);
    _wasmExports.gloss_dealloc(bB.ptr, bB.len);
  }
}

function bytesToHex(buf) {
  var arr = new Uint8Array(buf);
  var out = "";
  for (var i = 0; i < arr.length; i++) {
    var h = arr[i].toString(16);
    out += h.length === 1 ? ("0" + h) : h;
  }
  return out;
}

function parseCsvWorker(text) {
  if (!text) return { cols: [], rows: [] };
  var rows = [], cur = [], field = "", inQuotes = false;
  var s = String(text).replace(/\r\n/g, "\n").replace(/\r/g, "\n");
  for (var i = 0; i < s.length; i++) {
    var ch = s[i];
    if (inQuotes) {
      if (ch === '"') {
        if (s[i + 1] === '"') { field += '"'; i++; }
        else inQuotes = false;
      } else {
        field += ch;
      }
    } else {
      if (ch === '"') inQuotes = true;
      else if (ch === ",") { cur.push(field); field = ""; }
      else if (ch === "\n") {
        cur.push(field);
        if (cur.length > 1 || cur[0] !== "") rows.push(cur);
        cur = []; field = "";
      } else {
        field += ch;
      }
    }
  }
  if (field.length || cur.length) {
    cur.push(field);
    if (cur.length > 1 || cur[0] !== "") rows.push(cur);
  }
  if (!rows.length) return { cols: [], rows: [] };
  var cols = rows[0];
  var out = [];
  for (var r = 1; r < rows.length; r++) {
    var obj = {};
    for (var c = 0; c < cols.length; c++) obj[cols[c]] = rows[r][c] !== undefined ? rows[r][c] : "";
    out.push(obj);
  }
  return { cols: cols, rows: out };
}

self.onmessage = async function (ev) {
  var d = ev.data || {};
  var id = d.id;
  var p = d.payload || {};
  try {
    if (d.cmd === "init_wasm") {
      if (p.bytes) {
        var inst = /** @type {any} */ (
          await WebAssembly.instantiate(
            p.bytes instanceof Uint8Array ? p.bytes : new Uint8Array(p.bytes),
            {}
          )
        );
        _wasmExports = (inst.instance || inst).exports;
      } else if (p.url) {
        var resp = await fetch(p.url);
        if (!resp.ok) throw new Error("Failed to fetch wasm: " + resp.status);
        var ab = await resp.arrayBuffer();
        var inst2 = /** @type {any} */ (await WebAssembly.instantiate(ab, {}));
        _wasmExports = (inst2.instance || inst2).exports;
      }
      var ver = _wasmReady() ? _dec.decode(_wasmUnpack(_wasmExports.gloss_version())) : "";
      self.postMessage({ id: id, result: { ok: _wasmReady(), version: ver } });
      return;
    }

    if (d.cmd === "sha256_verify") {
      var items = p.items || [];
      var mismatches = [];
      for (var i = 0; i < items.length; i++) {
        var it = items[i];
        var bytes = it.bytes instanceof Uint8Array ? it.bytes : new Uint8Array(it.bytes);
        var hex = "";
        if (_wasmReady()) {
          hex = _dec.decode(_wasmBin("sha256_hex", {}, bytes));
        } else {
          var digest = await self.crypto.subtle.digest("SHA-256", bytes);
          hex = bytesToHex(digest);
        }
        if (it.expected && hex !== it.expected) {
          mismatches.push({ path: it.path, reason: "sha256_mismatch", expected: it.expected, actual: hex });
        }
      }
      self.postMessage({
        id: id,
        result: {
          ok: mismatches.length === 0,
          checked: items.length,
          mismatches: mismatches,
          backend: _wasmReady() ? "wasm" : "webcrypto",
        },
      });
      return;
    }

    if (d.cmd === "parse_csv") {
      if (_wasmReady() && p.columnar) {
        var rawBytes = p.bytes
          ? (p.bytes instanceof Uint8Array ? p.bytes : new Uint8Array(p.bytes))
          : _enc.encode(String(p.text || ""));
        var colOut = JSON.parse(_dec.decode(_wasmBin("parse_csv_columns", { wanted: p.wanted || [] }, rawBytes)));
        self.postMessage({ id: id, result: colOut });
        return;
      }
      var parsed = parseCsvWorker(p.text);
      self.postMessage({ id: id, result: parsed });
      return;
    }

    if (d.cmd === "decode_sparse_csc") {
      if (!_wasmReady()) throw new Error("gloss_core.wasm required for decode_sparse_csc");
      var comp = p.bytes instanceof Uint8Array ? p.bytes : new Uint8Array(p.bytes);
      var cscOut = JSON.parse(_dec.decode(_wasmBin("decode_sparse_csc_json", {}, comp)));
      self.postMessage({ id: id, result: cscOut });
      return;
    }

    if (d.cmd === "index_svg_world") {
      if (!_wasmReady()) throw new Error("gloss_core.wasm required for index_svg_world");
      var svgBytes = p.bytes
        ? (p.bytes instanceof Uint8Array ? p.bytes : new Uint8Array(p.bytes))
        : _enc.encode(String(p.svg || ""));
      var idxOut = JSON.parse(_dec.decode(_wasmBin("index_svg_world", {}, svgBytes)));
      self.postMessage({ id: id, result: idxOut });
      return;
    }

    if (
      d.cmd === "spatial_query_polygons" ||
      d.cmd === "spatial_query_points" ||
      d.cmd === "verify_view" ||
      d.cmd === "audit_perceptual" ||
      d.cmd === "parse_layout_algebra" ||
      d.cmd === "solve_label_collisions"
    ) {
      if (!_wasmReady()) throw new Error("gloss_core.wasm required for " + d.cmd);
      var res = _wasmJson(d.cmd, p);
      self.postMessage({ id: id, result: res });
      return;
    }

    self.postMessage({ id: id, error: "Unknown worker command: " + String(d.cmd) });
  } catch (err) {
    self.postMessage({ id: id, error: String(err && err.message ? err.message : err) });
  }
};
