/* Off-main-thread compute Web Worker for Gloss Web App (Web Crypto SHA-256 + heavy CSV parsing). */
"use strict";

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
  try {
    if (d.cmd === "sha256_verify") {
      var items = (d.payload && d.payload.items) || [];
      var mismatches = [];
      for (var i = 0; i < items.length; i++) {
        var it = items[i];
        var bytes = it.bytes instanceof Uint8Array ? it.bytes : new Uint8Array(it.bytes);
        var digest = await self.crypto.subtle.digest("SHA-256", bytes);
        var hex = bytesToHex(digest);
        if (it.expected && hex !== it.expected) {
          mismatches.push({ path: it.path, reason: "sha256_mismatch", expected: it.expected, actual: hex });
        }
      }
      self.postMessage({ id: id, result: { ok: mismatches.length === 0, checked: items.length, mismatches: mismatches } });
      return;
    }
    if (d.cmd === "parse_csv") {
      var parsed = parseCsvWorker(d.payload && d.payload.text);
      self.postMessage({ id: id, result: parsed });
      return;
    }
    self.postMessage({ id: id, error: "Unknown worker command: " + String(d.cmd) });
  } catch (err) {
    self.postMessage({ id: id, error: String(err && err.message ? err.message : err) });
  }
};
