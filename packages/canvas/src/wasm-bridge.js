// @ts-check
  /* ===== ZERO-GLUE WEBASSEMBLY KERNEL BRIDGE (`GlossWasmCore`) =====
   * Hosts `gloss_core.wasm` (compiled from `packages/core-rs/crates/gloss-wasm`) across:
   *   1. Multi-file Local Web App & Zero-Upload Online PWA (lazy-loaded in worker or main thread)
   *   2. Editable offline `.gloss.html` (optional inline gzip+base64 payload)
   *   3. Bun/Node headless unit tests (`WebAssembly.instantiate`)
   *
   * Linear-memory protocol:
   *   - `gloss_alloc(size) -> ptr`, `gloss_dealloc(ptr, size)`
   *   - `gloss_invoke(opPtr, opLen, reqPtr, reqLen) -> BigInt((resPtr << 32) | resLen)`
   *   - `gloss_invoke_bin(opPtr, opLen, metaPtr, metaLen, binPtr, binLen) -> BigInt((resPtr << 32) | resLen)`
   *   - Result byte[0]: 0 = OK payload, 1 = UTF-8 error message
   */

  var GlossWasmCore = (function () {
    /** @type {any} */
    var _exports = null;
    /** @type {Promise<boolean> | null} */
    var _loading = null;
    var _encoder = new TextEncoder();
    var _decoder = new TextDecoder("utf-8");

    function isReady() {
      return Boolean(_exports && _exports.memory && _exports.gloss_invoke);
    }

    /**
     * @param {Uint8Array} bytes
     * @returns {{ ptr: number, len: number }}
     */
    function _writeBytes(bytes) {
      var len = bytes.length;
      var ptr = Number(_exports.gloss_alloc(len));
      if (len > 0) {
        new Uint8Array(_exports.memory.buffer, ptr, len).set(bytes);
      }
      return { ptr: ptr, len: len };
    }

    /**
     * @param {bigint} packed
     * @returns {Uint8Array}
     */
    function _unpackResponse(packed) {
      var u64 = BigInt.asUintN(64, packed);
      var resPtr = Number(u64 >> BigInt(32));
      var resLen = Number(u64 & BigInt(0xffffffff));
      var mem = new Uint8Array(_exports.memory.buffer, resPtr, resLen);
      var status = resLen > 0 ? mem[0] : 1;
      var payload = resLen > 1 ? mem.slice(1) : new Uint8Array(0);
      _exports.gloss_dealloc(resPtr, resLen);
      if (status !== 0) {
        throw new Error(_decoder.decode(payload) || "gloss-wasm invocation error");
      }
      return payload;
    }

    /**
     * @param {ArrayBuffer | Uint8Array} rawBytes
     * @returns {Promise<boolean>}
     */
    function loadFromBytes(rawBytes) {
      var buf = rawBytes instanceof Uint8Array ? rawBytes : new Uint8Array(rawBytes);
      return WebAssembly.instantiate(buf, {}).then(function (inst) {
        var modInst = /** @type {any} */ (inst).instance || inst;
        _exports = /** @type {any} */ (modInst).exports;
        return isReady();
      });
    }

    /**
     * @param {string} url
     * @returns {Promise<boolean>}
     */
    function loadFromUrl(url) {
      if (isReady()) return Promise.resolve(true);
      if (_loading) return _loading;
      _loading = fetch(url)
        .then(function (r) {
          if (!r.ok) throw new Error("Failed to fetch gloss_core.wasm (" + r.status + ")");
          return r.arrayBuffer();
        })
        .then(function (ab) {
          return loadFromBytes(ab);
        })
        .catch(function () {
          _loading = null;
          return false;
        });
      return _loading;
    }

    /**
     * @param {string} b64
     * @param {boolean} [isGzip]
     * @returns {Promise<boolean>}
     */
    function loadFromBase64(b64, isGzip) {
      var binStr = atob(b64);
      var bytes = new Uint8Array(binStr.length);
      for (var i = 0; i < binStr.length; i++) bytes[i] = binStr.charCodeAt(i);
      if (!isGzip) return loadFromBytes(bytes);
      if (typeof DecompressionStream === "undefined") {
        return Promise.resolve(false);
      }
      var ds = new DecompressionStream("gzip");
      var writer = ds.writable.getWriter();
      writer.write(bytes);
      writer.close();
      return new Response(ds.readable).arrayBuffer().then(loadFromBytes);
    }

    /**
     * @returns {Promise<boolean>}
     */
    function ensureLoaded() {
      if (isReady()) return Promise.resolve(true);
      if (typeof window !== "undefined") {
        if (window.__GLOSS_WASM_INLINE_B64__) {
          return loadFromBase64(window.__GLOSS_WASM_INLINE_B64__, true);
        }
        var cfg = window.__GLOSS_WEBAPP_CONFIG__;
        if (cfg && cfg.wasmUrl) {
          return loadFromUrl(cfg.wasmUrl);
        }
      }
      return Promise.resolve(false);
    }

    /**
     * @returns {string}
     */
    function version() {
      if (!isReady()) return "";
      var payload = _unpackResponse(_exports.gloss_version());
      return _decoder.decode(payload);
    }

    /**
     * @param {string} op
     * @param {any} payloadObj
     * @returns {any}
     */
    function invokeJson(op, payloadObj) {
      if (!isReady()) throw new Error("GlossWasmCore not initialized");
      var opBuf = _writeBytes(_encoder.encode(op));
      var reqBuf = _writeBytes(_encoder.encode(JSON.stringify(payloadObj || {})));
      try {
        var packed = _exports.gloss_invoke(opBuf.ptr, opBuf.len, reqBuf.ptr, reqBuf.len);
        var outBytes = _unpackResponse(packed);
        return JSON.parse(_decoder.decode(outBytes));
      } finally {
        _exports.gloss_dealloc(opBuf.ptr, opBuf.len);
        _exports.gloss_dealloc(reqBuf.ptr, reqBuf.len);
      }
    }

    /**
     * @param {string} op
     * @param {any} metaObj
     * @param {Uint8Array | ArrayBuffer} binData
     * @returns {Uint8Array}
     */
    function invokeBin(op, metaObj, binData) {
      if (!isReady()) throw new Error("GlossWasmCore not initialized");
      var opBuf = _writeBytes(_encoder.encode(op));
      var metaBuf = _writeBytes(_encoder.encode(JSON.stringify(metaObj || {})));
      var u8 = binData instanceof Uint8Array ? binData : new Uint8Array(binData);
      var binBuf = _writeBytes(u8);
      try {
        var packed = _exports.gloss_invoke_bin(
          opBuf.ptr,
          opBuf.len,
          metaBuf.ptr,
          metaBuf.len,
          binBuf.ptr,
          binBuf.len
        );
        return _unpackResponse(packed);
      } finally {
        _exports.gloss_dealloc(opBuf.ptr, opBuf.len);
        _exports.gloss_dealloc(metaBuf.ptr, metaBuf.len);
        _exports.gloss_dealloc(binBuf.ptr, binBuf.len);
      }
    }

    return {
      isReady: isReady,
      loadFromBytes: loadFromBytes,
      loadFromUrl: loadFromUrl,
      loadFromBase64: loadFromBase64,
      ensureLoaded: ensureLoaded,
      version: version,
      invokeJson: invokeJson,
      invokeBin: invokeBin,
      /** @param {Uint8Array} bytes */
      sha256Hex: function (bytes) {
        return _decoder.decode(invokeBin("sha256_hex", {}, bytes));
      },
      /** @param {Uint8Array} compBytes */
      decodeSparseCsc: function (compBytes) {
        var out = invokeBin("decode_sparse_csc_json", {}, compBytes);
        return JSON.parse(_decoder.decode(out));
      },
      /** @param {Uint8Array | string} csv @param {string[]} [wanted] */
      parseCsvColumns: function (csv, wanted) {
        var bytes = typeof csv === "string" ? _encoder.encode(csv) : csv;
        var out = invokeBin("parse_csv_columns", { wanted: wanted || [] }, bytes);
        return JSON.parse(_decoder.decode(out));
      },
      /** @param {Uint8Array | string} svg */
      indexSvgWorld: function (svg) {
        var bytes = typeof svg === "string" ? _encoder.encode(svg) : svg;
        var out = invokeBin("index_svg_world", {}, bytes);
        return JSON.parse(_decoder.decode(out));
      },
      /** @param {any} req @returns {GlossFidelityReceipt} */
      verifyView: function (req) {
        return invokeJson("verify_view", req);
      },
      /** @param {any} req @returns {GlossPerceptualReport} */
      auditPerceptual: function (req) {
        return invokeJson("audit_perceptual", req);
      },
      /** @param {string} expr @returns {GlossLayoutParseResult} */
      parseLayoutAlgebra: function (expr) {
        return invokeJson("parse_layout_algebra", { expr: expr });
      },
      /** @param {any[]} polygons @param {{ point?: number[], box?: number[] }} q */
      spatialQueryPolygons: function (polygons, q) {
        return invokeJson("spatial_query_polygons", Object.assign({ polygons: polygons }, q || {}));
      },
      /** @param {number[][]} points @param {{ point?: number[], box?: number[], pad?: number }} q */
      spatialQueryPoints: function (points, q) {
        return invokeJson("spatial_query_points", Object.assign({ points: points }, q || {}));
      },
      /** @param {any} req */
      solveLabelCollisions: function (req) {
        return invokeJson("solve_label_collisions", req);
      },
    };
  })();
  if (typeof window !== "undefined") {
    window.GlossWasmCore = GlossWasmCore;
  }
