  /* ===== GLOSS SEMANTIC VECTOR PUBLICATION STUDIO (`GlossEditorStudio`) =====
   * Contract-safe scientific figure editor (offline-first + local engine parity):
   *  - P0: Journal physical sizes, atomic discrete/continuous palette & legend sync,
   *        global & role-based typography (including style-only axis_tick rotation/sizing),
   *        chrome polish (white bg, L-axes, grids, axis width), mark styling (size, opacity,
   *        hollow rings, dual-channel dasharray, group spotlight), whole-legend drag & direct labels.
   *  - P1: Scientific rich text (<tspan> bold/italic/sup/sub/multiline), significance brackets,
   *        enhanced callouts/arrows (straight/elbow/curved), highlight shapes/bands, free text,
   *        live vector Inset Zoom, edit-mode marquee multi-select, handles & duplicate.
   *  - P3: Semantic Spec compiler (editDoc -> replayable gloss-view-spec JSON), live in-browser
   *        WASM fidelity verification & 1-click promote to signed `.gloss.view/` on local engine.
   *  - P2: Multi-panel Figure Plate vector SVG composer (ID namespacing, physical mm sizing,
   *        cross-panel font unification, A/B/C/D panel badges, 300/600 DPI PNG & print PDF).
   */

  var GlossEditorStudio = (function () {
    var SVG_NS = "http://www.w3.org/2000/svg";
    var XLINK_NS = "http://www.w3.org/1999/xlink";

    // Register Studio icons dynamically so canvas-lite.html pays 0 bytes
    if (typeof ICONS !== "undefined" && ICONS) {
      Object.assign(ICONS, {
        cursor: '<path d="M4 3l7.2 17 2.5-6.2L20 11.2z"/>',
        typeText: '<polyline points="4 7 4 4 20 4 20 7"/><line x1="9" y1="20" x2="15" y2="20"/><line x1="12" y1="4" x2="12" y2="20"/>',
        bracket: '<path d="M4 17V9h16v8"/><line x1="12" y1="3" x2="12" y2="6.5"/><line x1="9.5" y1="4.75" x2="14.5" y2="4.75"/>',
        shapeRect: '<rect x="4" y="5" width="16" height="14" rx="2"/>',
        shapeEllipse: '<ellipse cx="12" cy="12" rx="9" ry="6"/>',
        arrowDiag: '<line x1="5" y1="19" x2="19" y2="5"/><polyline points="10 5 19 5 19 14"/>',
        zoomInBox: '<rect x="3" y="3" width="11" height="11" rx="1.5" stroke-dasharray="2.5 1.5"/><rect x="12" y="12" width="9" height="9" rx="1.5"/><line x1="10" y1="10" x2="13" y2="13"/>',
        palette: '<circle cx="13.5" cy="6.5" r=".9"/><circle cx="17.5" cy="10.5" r=".9"/><circle cx="8.5" cy="7.5" r=".9"/><circle cx="6.5" cy="12.5" r=".9"/><path d="M12 2C6.5 2 2 6.5 2 12s4.5 10 10 10c.9 0 1.6-.7 1.6-1.6 0-.4-.2-.8-.4-1.1-.3-.3-.4-.7-.4-1.1 0-.9.7-1.6 1.6-1.6H16c3.3 0 6-2.7 6-6 0-4.9-4.5-8.6-10-8.6z"/>',
        legendBox: '<rect x="3" y="4" width="18" height="16" rx="2"/><circle cx="8" cy="9.5" r="1.5"/><line x1="12" y1="9.5" x2="17" y2="9.5"/><circle cx="8" cy="14.5" r="1.5"/><line x1="12" y1="14.5" x2="17" y2="14.5"/>',
        layoutGrid: '<rect x="3" y="3" width="8" height="8" rx="1"/><rect x="13" y="3" width="8" height="8" rx="1"/><rect x="3" y="13" width="18" height="8" rx="1"/>',
        editPen: '<path d="M12 20h9"/><path d="M16.5 3.5a2.1 2.1 0 0 1 3 3L7 19l-4 1 1-4z"/>',
        wand: '<path d="M15 4V2"/><path d="M15 16v-2"/><path d="M8 9h2"/><path d="M20 9h2"/><path d="M17.8 11.8L19 13"/><path d="M15 9h0"/><path d="M17.8 6.2L19 5"/><path d="M3 21l9-9"/><path d="M12.2 6.2L11 5"/>',
      });
    }

    var PALETTES = {
      "okabe-ito": { label: "Okabe-Ito (色盲安全)", kind: "discrete", colors: ["#0072B2", "#D55E00", "#009E73", "#CC79A7", "#E69F00", "#56B4E9", "#F0E442", "#000000"] },
      "nature-npg": { label: "Nature NPG", kind: "discrete", colors: ["#E64B35", "#4DBBD5", "#00A087", "#3C5488", "#F39B7F", "#8491B4", "#91D1C2", "#DC0000"] },
      "science-aaas": { label: "Science AAAS", kind: "discrete", colors: ["#3B4992", "#EE0000", "#008B45", "#631879", "#008280", "#BB0021", "#5F559B", "#A20056"] },
      "lancet": { label: "Lancet", kind: "discrete", colors: ["#00468B", "#ED0000", "#42B540", "#0099B4", "#925E9F", "#FDAF91", "#AD002A", "#ADB6B6"] },
      "grayscale": { label: "黑白印刷", kind: "discrete", colors: ["#1A1A1A", "#525252", "#787878", "#9E9E9E", "#BDBDBD", "#D9D9D9"] },
      "viridis": { label: "Viridis", kind: "continuous", colors: ["#440154", "#414487", "#2A788E", "#22A884", "#7AD151", "#FDE725"] },
      "cividis": { label: "Cividis (色盲安全)", kind: "continuous", colors: ["#00204C", "#31446B", "#666970", "#958F78", "#CBB967", "#FFE945"] },
      "magma": { label: "Magma", kind: "continuous", colors: ["#000004", "#3B0F70", "#8C2981", "#DE4968", "#FE9F6D", "#FCFDBF"] },
      "puor-safe": { label: "PuOr 双向", kind: "continuous", colors: ["#2D004B", "#542788", "#998EC3", "#F7F7F7", "#FDB863", "#E08214", "#B35806"] },
      "rdbu-safe": { label: "RdBu 双向", kind: "continuous", colors: ["#2166AC", "#67A9CF", "#D1E5F0", "#F7F7F7", "#FDDBC7", "#EF8A62", "#B2182B"] },
      "blues": { label: "Blues", kind: "continuous", colors: ["#F7FBFF", "#C6DBEF", "#6BAED6", "#2171B5", "#08306B"] },
      "reds": { label: "Reds", kind: "continuous", colors: ["#FFF5F0", "#FCBBA1", "#FB6A4A", "#CB181D", "#67000D"] },
    };

    var DUAL_DASHARRAYS = ["none", "6,3", "2,2", "8,3,2,3", "10,3,2,3,2,3", "4,4"];

    var FONT_OPTIONS = [
      { id: "", label: "保持原字体" },
      { id: "Arial, Helvetica, sans-serif", label: "Arial / Helvetica (顶刊默认)" },
      { id: "'Helvetica Neue', Helvetica, Arial, sans-serif", label: "Helvetica Neue" },
      { id: "Georgia, 'Times New Roman', serif", label: "Times / Georgia (衬线)" },
      { id: "ui-monospace, 'SF Mono', Menlo, monospace", label: "等宽字体 (Mono)" },
      { id: "'PingFang SC', 'Microsoft YaHei', Arial, sans-serif", label: "黑体 / 苹方 (中文出版)" },
      { id: "'Songti SC', 'SimSun', Georgia, serif", label: "宋体 / 衬线 (中文论文)" },
    ];

    var ROLE_LABELS = {
      plot_title: "图表主标题",
      plot_subtitle: "副标题",
      axis_title: "坐标轴标题",
      axis_tick: "坐标轴刻度",
      guide_title: "图例标题",
      guide_label: "图例项",
      strip_label: "分面条标题",
      data_label: "数据标签",
      plot_caption: "脚注",
    };

    var ROLE_ORDER = [
      "plot_title", "plot_subtitle", "axis_title", "axis_tick",
      "guide_title", "guide_label", "strip_label", "data_label", "plot_caption",
    ];

    var JOURNAL_PRESETS = [
      {
        id: "nature-single",
        title: "Nature 单栏",
        sub: "89 mm · 7/6pt · 去灰白底",
        width_mm: 89,
        apply: function (doc, crys) {
          var sf = _physScaleFactor(crys, 89);
          doc.physicalSize = { preset: "nature-single", width_mm: 89, height_mm: Number((89 * crys.heightPt / Math.max(1, crys.widthPt)).toFixed(1)) };
          doc.globalTypography.fontFamily = "Arial, Helvetica, sans-serif";
          doc.globalTypography.tabularNums = true;
          doc.globalTypography.roleStyles = {
            plot_title: { fontSize: _clampPhysPt(7.5 * sf, 7, 14) },
            axis_title: { fontSize: _clampPhysPt(7.0 * sf, 6.5, 13) },
            strip_label: { fontSize: _clampPhysPt(6.5 * sf, 6, 12) },
            axis_tick: { fontSize: _clampPhysPt(6.0 * sf, 5.5, 11) },
            guide_label: { fontSize: _clampPhysPt(6.0 * sf, 5.5, 11) },
            data_label: { fontSize: _clampPhysPt(6.0 * sf, 5.5, 11) },
          };
          doc.chrome = Object.assign(doc.chrome, { panelBg: "#FFFFFF", minorGrid: "hide", gridOpacity: 0.18, axisStrokeWidth: 0.65, axisColor: "#334155" });
        },
      },
      {
        id: "nature-double",
        title: "Nature 双栏",
        sub: "183 mm · 8/7pt · 出版标准",
        width_mm: 183,
        apply: function (doc, crys) {
          var sf = _physScaleFactor(crys, 183);
          doc.physicalSize = { preset: "nature-double", width_mm: 183, height_mm: Number((183 * crys.heightPt / Math.max(1, crys.widthPt)).toFixed(1)) };
          doc.globalTypography.fontFamily = "Arial, Helvetica, sans-serif";
          doc.globalTypography.tabularNums = true;
          doc.globalTypography.roleStyles = {
            plot_title: { fontSize: _clampPhysPt(8.5 * sf, 8, 15) },
            axis_title: { fontSize: _clampPhysPt(7.5 * sf, 7, 13) },
            strip_label: { fontSize: _clampPhysPt(7.0 * sf, 6.5, 12.5) },
            axis_tick: { fontSize: _clampPhysPt(6.5 * sf, 6, 11.5) },
            guide_label: { fontSize: _clampPhysPt(6.5 * sf, 6, 11.5) },
            data_label: { fontSize: _clampPhysPt(6.5 * sf, 6, 11.5) },
          };
          doc.chrome = Object.assign(doc.chrome, { panelBg: "#FFFFFF", minorGrid: "hide", gridOpacity: 0.2, axisStrokeWidth: 0.7, axisColor: "#334155" });
        },
      },
      {
        id: "cell-double",
        title: "Cell 全宽",
        sub: "174 mm · L型轴 · 干净留白",
        width_mm: 174,
        apply: function (doc, crys) {
          var sf = _physScaleFactor(crys, 174);
          doc.physicalSize = { preset: "cell-double", width_mm: 174, height_mm: Number((174 * crys.heightPt / Math.max(1, crys.widthPt)).toFixed(1)) };
          doc.globalTypography.fontFamily = "Arial, Helvetica, sans-serif";
          doc.globalTypography.tabularNums = true;
          doc.globalTypography.roleStyles = {
            plot_title: { fontSize: _clampPhysPt(8.5 * sf, 8, 15) },
            axis_title: { fontSize: _clampPhysPt(7.5 * sf, 7, 13) },
            axis_tick: { fontSize: _clampPhysPt(6.5 * sf, 6, 11.5) },
            guide_label: { fontSize: _clampPhysPt(6.5 * sf, 6, 11.5) },
          };
          doc.chrome = Object.assign(doc.chrome, { panelBg: "#FFFFFF", frameMode: "l_axes", minorGrid: "hide", gridOpacity: 0.14, axisStrokeWidth: 0.75, axisColor: "#1E293B" });
        },
      },
      {
        id: "pov-minimal",
        title: "极简 PoV",
        sub: "L型轴 · Okabe-Ito · 去噪",
        width_mm: null,
        apply: function (doc) {
          doc.globalTypography.fontFamily = "Arial, Helvetica, sans-serif";
          doc.globalTypography.tabularNums = true;
          doc.chrome = Object.assign(doc.chrome, { panelBg: "#FFFFFF", frameMode: "l_axes", minorGrid: "hide", gridOpacity: 0.14, axisStrokeWidth: 0.7, axisColor: "#334155" });
          doc.paletteOverrides.preset = "okabe-ito";
          doc.paletteOverrides.scales = {};
        },
      },
      {
        id: "slide-spotlight",
        title: "组会大字版",
        sub: "254 mm · 加粗字号 · 放大点",
        width_mm: 254,
        apply: function (doc, crys) {
          doc.physicalSize = { preset: "slide-spotlight", width_mm: 254, height_mm: Number((254 * crys.heightPt / Math.max(1, crys.widthPt)).toFixed(1)) };
          doc.globalTypography.fontFamily = "Arial, Helvetica, sans-serif";
          doc.globalTypography.tabularNums = true;
          doc.globalTypography.roleStyles = {
            plot_title: { fontSize: 15, fontWeight: "700" },
            axis_title: { fontSize: 12.5, fontWeight: "600" },
            axis_tick: { fontSize: 11 },
            guide_label: { fontSize: 11 },
            data_label: { fontSize: 10.5 },
          };
          doc.marks.pointScale = 1.25;
          doc.chrome = Object.assign(doc.chrome, { panelBg: "#FFFFFF", minorGrid: "hide", gridOpacity: 0.15, axisStrokeWidth: 1.05, axisColor: "#1E293B" });
        },
      },
      {
        id: "grayscale-print",
        title: "黑白印刷安全",
        sub: "灰度色板 + 虚线/空心双编码",
        width_mm: null,
        apply: function (doc) {
          doc.paletteOverrides.preset = "grayscale";
          doc.paletteOverrides.scales = {};
          doc.marks.hollowMarks = true;
          doc.marks.dualDash = true;
          doc.chrome = Object.assign(doc.chrome, { panelBg: "#FFFFFF", minorGrid: "hide", gridOpacity: 0.16, axisStrokeWidth: 0.75, axisColor: "#111111" });
        },
      },
    ];

    var _collapsedSections = {
      chrome: true,
      marks: true,
      legend: true,
      typography: true,
      palette: false,
      presets: false,
      verify: false,
    };

    function _physScaleFactor(crys, widthMm) {
      var targetPt = Number(widthMm) * 72 / 25.4;
      return (crys && crys.widthPt > 10 && targetPt > 10) ? (crys.widthPt / targetPt) : 1.0;
    }

    function _clampPhysPt(v, lo, hi) {
      return Number(Math.max(lo, Math.min(hi, v)).toFixed(1));
    }

    /* ===== COLOR, GRADIENT & ZERO-DEP PNG ENCODER UTILS ===== */
    var NAMED_HEX = {
      black: "#000000", white: "#FFFFFF", red: "#FF0000", green: "#008000", blue: "#0000FF",
      gray: "#808080", grey: "#808080", grey50: "#7F7F7F", gray50: "#7F7F7F", grey30: "#4D4D4D",
      grey80: "#CCCCCC", grey90: "#E5E5E5", grey92: "#EBEBEB", darkgray: "#A9A9A9", lightgray: "#D3D3D3",
      orange: "#FFA500", purple: "#800080", yellow: "#FFFF00", cyan: "#00FFFF", magenta: "#FF00FF",
      navy: "#000080", teal: "#008080", brown: "#A52A2A", pink: "#FFC0CB",
    };

    function normalizeHex(raw) {
      if (!raw) return null;
      var s = String(raw).trim().toLowerCase();
      if (!s || s === "none" || s === "transparent" || s === "inherit") return null;
      if (NAMED_HEX[s]) return NAMED_HEX[s];
      if (/^#[0-9a-f]{6}$/.test(s)) return s.toUpperCase();
      if (/^#[0-9a-f]{8}$/.test(s)) return s.slice(0, 7).toUpperCase();
      if (/^#[0-9a-f]{3}$/.test(s)) return ("#" + s[1] + s[1] + s[2] + s[2] + s[3] + s[3]).toUpperCase();
      var m = s.match(/^rgba?\(\s*([\d.]+)%?\s*,\s*([\d.]+)%?\s*,\s*([\d.]+)%?/);
      if (m) {
        var isPct = s.indexOf("%") >= 0;
        var parts = [m[1], m[2], m[3]].map(function (v) {
          var n = isPct ? Math.round(parseFloat(v) * 2.55) : Math.round(parseFloat(v));
          var h = Math.max(0, Math.min(255, n || 0)).toString(16);
          return h.length < 2 ? ("0" + h) : h;
        });
        return ("#" + parts.join("")).toUpperCase();
      }
      return null;
    }

    function hexToRgb(h) {
      var nh = normalizeHex(h);
      if (!nh) return null;
      return [parseInt(nh.slice(1, 3), 16), parseInt(nh.slice(3, 5), 16), parseInt(nh.slice(5, 7), 16)];
    }

    function interpHexRamp(stops, t) {
      var tc = Math.max(0, Math.min(1, t));
      if (!stops || !stops.length) return "#808080";
      if (stops.length === 1) return normalizeHex(stops[0]) || "#808080";
      var pos = tc * (stops.length - 1);
      var i0 = Math.floor(pos);
      var i1 = Math.min(stops.length - 1, i0 + 1);
      var f = pos - i0;
      var c0 = hexToRgb(stops[i0]) || [128, 128, 128];
      var c1 = hexToRgb(stops[i1]) || [128, 128, 128];
      var r = Math.round(c0[0] + f * (c1[0] - c0[0]));
      var g = Math.round(c0[1] + f * (c1[1] - c0[1]));
      var b = Math.round(c0[2] + f * (c1[2] - c0[2]));
      return "#" + [r, g, b].map(function (x) {
        var hx = Math.max(0, Math.min(255, x)).toString(16);
        return hx.length < 2 ? ("0" + hx) : hx;
      }).join("").toUpperCase();
    }

    function projectHexAlongStops(hexColor, stops) {
      var rgb = hexToRgb(hexColor);
      if (!rgb || !stops || stops.length < 2) return null;
      var bestDist = Infinity, bestT = 0.5;
      for (var i = 0; i < stops.length - 1; i++) {
        var t0 = stops[i][0], c0 = stops[i][1];
        var t1 = stops[i + 1][0], c1 = stops[i + 1][1];
        var vx = c1[0] - c0[0], vy = c1[1] - c0[1], vz = c1[2] - c0[2];
        var vlen2 = vx * vx + vy * vy + vz * vz;
        var u = vlen2 < 1e-6 ? 0 : Math.max(0, Math.min(1, ((rgb[0] - c0[0]) * vx + (rgb[1] - c0[1]) * vy + (rgb[2] - c0[2]) * vz) / vlen2));
        var px = c0[0] + u * vx, py = c0[1] + u * vy, pz = c0[2] + u * vz;
        var d = (rgb[0] - px) * (rgb[0] - px) + (rgb[1] - py) * (rgb[1] - py) + (rgb[2] - pz) * (rgb[2] - pz);
        if (d < bestDist) { bestDist = d; bestT = t0 + u * (t1 - t0); }
      }
      return Math.max(0, Math.min(1, bestT));
    }

    /* Zero-dependency pure-JS 1xH vertical gradient PNG data-URI encoder (RFC 1950 stored zlib) */
    var _CRC_TBL = null;
    function _crc32(bytes) {
      if (!_CRC_TBL) {
        _CRC_TBL = new Uint32Array(256);
        for (var n = 0; n < 256; n++) {
          var c = n;
          for (var k = 0; k < 8; k++) c = (c & 1) ? (0xedb88320 ^ (c >>> 1)) : (c >>> 1);
          _CRC_TBL[n] = c >>> 0;
        }
      }
      var crc = 0xffffffff;
      for (var i = 0; i < bytes.length; i++) crc = _CRC_TBL[(crc ^ bytes[i]) & 0xff] ^ (crc >>> 8);
      return (crc ^ 0xffffffff) >>> 0;
    }

    function encodeVerticalRampPngDataUri(ramp, height, reverse) {
      var h = Math.max(16, Math.min(256, height || 128));
      var raw = new Uint8Array(h * 4);
      for (var y = 0; y < h; y++) {
        var t = y / Math.max(1, h - 1);
        if (reverse) t = 1 - t;
        var rgb = hexToRgb(interpHexRamp(ramp, t)) || [128, 128, 128];
        raw[y * 4] = 0;
        raw[y * 4 + 1] = rgb[0];
        raw[y * 4 + 2] = rgb[1];
        raw[y * 4 + 3] = rgb[2];
      }
      // Zlib wrapper with single uncompressed DEFLATE block (valid for raw.length <= 65535)
      var z = new Uint8Array(2 + 5 + raw.length + 4);
      z[0] = 0x78; z[1] = 0x01;
      z[2] = 0x01;
      z[3] = raw.length & 0xff; z[4] = (raw.length >>> 8) & 0xff;
      var nlen = (~raw.length) & 0xffff;
      z[5] = nlen & 0xff; z[6] = (nlen >>> 8) & 0xff;
      z.set(raw, 7);
      var s1 = 1, s2 = 0;
      for (var ai = 0; ai < raw.length; ai++) { s1 = (s1 + raw[ai]) % 65521; s2 = (s2 + s1) % 65521; }
      var adler = ((s2 << 16) | s1) >>> 0;
      var aOff = 7 + raw.length;
      z[aOff] = (adler >>> 24) & 0xff; z[aOff + 1] = (adler >>> 16) & 0xff; z[aOff + 2] = (adler >>> 8) & 0xff; z[aOff + 3] = adler & 0xff;

      function mkChunk(typeStr, data) {
        var out = new Uint8Array(12 + data.length);
        var dv = new DataView(out.buffer);
        dv.setUint32(0, data.length, false);
        for (var ci = 0; ci < 4; ci++) out[4 + ci] = typeStr.charCodeAt(ci);
        out.set(data, 8);
        dv.setUint32(8 + data.length, _crc32(out.subarray(4, 8 + data.length)), false);
        return out;
      }
      var ihdr = new Uint8Array(13);
      var idv = new DataView(ihdr.buffer);
      idv.setUint32(0, 1, false);
      idv.setUint32(4, h, false);
      ihdr[8] = 8; ihdr[9] = 2; ihdr[10] = 0; ihdr[11] = 0; ihdr[12] = 0;
      var sig = new Uint8Array([137, 80, 78, 71, 13, 10, 26, 10]);
      var c1 = mkChunk("IHDR", ihdr);
      var c2 = mkChunk("IDAT", z);
      var c3 = mkChunk("IEND", new Uint8Array(0));
      var png = new Uint8Array(sig.length + c1.length + c2.length + c3.length);
      var off = 0;
      png.set(sig, off); off += sig.length;
      png.set(c1, off); off += c1.length;
      png.set(c2, off); off += c2.length;
      png.set(c3, off);
      var bin = "";
      for (var bi = 0; bi < png.length; bi++) bin += String.fromCharCode(png[bi]);
      return "data:image/png;base64," + btoa(bin);
    }

    function _normalizeAesChannel(aes) {
      var a = String(aes || "").trim().toLowerCase();
      if (/^(colour|color)(_ggnewscale_\d+|_new.*)?$/.test(a)) return "colour";
      if (/^fill(_ggnewscale_\d+|_new.*)?$/.test(a)) return "fill";
      return a;
    }

    /* ===== SCIENTIFIC RICH TEXT COMPILER (`*italic*`, `**bold**`, `^sup^`, `_sub_`, `\n`) ===== */
    function hasRichMarkup(str) {
      var s = String(str || "");
      return s.indexOf("\n") >= 0 || /(\*\*[^*]+\*\*|\*[^*]+\*|\^[^^]+\^|_[^_]+_)/.test(s);
    }

    function parseRichLineTokens(line) {
      var tokens = [];
      var re = /(\*\*([^*]+)\*\*|\*([^*]+)\*|\^([^^]+)\^|_([^_\s][^_]*)_)/g;
      var last = 0, m;
      while ((m = re.exec(line)) !== null) {
        if (m.index > last) tokens.push({ kind: "plain", text: line.slice(last, m.index) });
        if (m[2] !== undefined) tokens.push({ kind: "bold", text: m[2] });
        else if (m[3] !== undefined) tokens.push({ kind: "italic", text: m[3] });
        else if (m[4] !== undefined) tokens.push({ kind: "sup", text: m[4] });
        else if (m[5] !== undefined) tokens.push({ kind: "sub", text: m[5] });
        last = m.index + m[0].length;
      }
      if (last < line.length) tokens.push({ kind: "plain", text: line.slice(last) });
      return tokens.length ? tokens : [{ kind: "plain", text: "" }];
    }

    function stripRichMarkup(str) {
      return String(str || "")
        .replace(/\*\*([^*]+)\*\*/g, "$1")
        .replace(/\*([^*]+)\*/g, "$1")
        .replace(/\^([^^]+)\^/g, "$1")
        .replace(/_([^_\s][^_]*)_/g, "$1");
    }

    function renderRichSvgText(textNode, rawStr, opts) {
      if (!textNode) return;
      var o = opts || {};
      var s = String(rawStr === null || rawStr === undefined ? "" : rawStr);
      if (!hasRichMarkup(s)) {
        textNode.textContent = s;
        return;
      }
      var xAttr = o.x !== undefined ? String(o.x) : (textNode.getAttribute("x") || "0");
      var lines = s.split(/\r?\n/);
      textNode.textContent = "";
      lines.forEach(function (line, lIdx) {
        var toks = parseRichLineTokens(line);
        var pendingDyReset = 0;
        toks.forEach(function (tk, tIdx) {
          var sp = document.createElementNS(SVG_NS, "tspan");
          if (tIdx === 0) {
            sp.setAttribute("x", xAttr);
            if (lIdx > 0) sp.setAttribute("dy", o.lineHeightEm || "1.24em");
          }
          if (tk.kind === "bold") {
            if (pendingDyReset !== 0) { sp.setAttribute("dy", pendingDyReset.toFixed(2) + "em"); pendingDyReset = 0; }
            sp.setAttribute("font-weight", "700");
          } else if (tk.kind === "italic") {
            if (pendingDyReset !== 0) { sp.setAttribute("dy", pendingDyReset.toFixed(2) + "em"); pendingDyReset = 0; }
            sp.setAttribute("font-style", "italic");
          } else if (tk.kind === "sup") {
            sp.setAttribute("font-size", "0.72em");
            sp.setAttribute("dy", (pendingDyReset - 0.36).toFixed(2) + "em");
            pendingDyReset = 0.36;
          } else if (tk.kind === "sub") {
            sp.setAttribute("font-size", "0.72em");
            sp.setAttribute("dy", (pendingDyReset + 0.26).toFixed(2) + "em");
            pendingDyReset = -0.26;
          } else {
            if (pendingDyReset !== 0) { sp.setAttribute("dy", pendingDyReset.toFixed(2) + "em"); pendingDyReset = 0; }
          }
          sp.textContent = tk.text;
          textNode.appendChild(sp);
        });
        if (pendingDyReset !== 0 && lIdx < lines.length - 1) {
          var rst = document.createElementNS(SVG_NS, "tspan");
          rst.setAttribute("dy", pendingDyReset.toFixed(2) + "em");
          rst.textContent = "";
          textNode.appendChild(rst);
        }
      });
    }

    /* ===== ELEMENT ORIGINAL-STATE SNAPSHOT & RESTORE HELPERS ===== */
    function _getStyleProp(node, prop) {
      if (!node) return "";
      var st = node.style ? node.style.getPropertyValue(prop) : "";
      if (st) return st.trim();
      var attr = node.getAttribute ? node.getAttribute(prop) : "";
      return attr ? String(attr).trim() : "";
    }

    function _setStyleProp(node, prop, val) {
      if (!node || !node.style) return;
      if (val === null || val === undefined || val === "") {
        node.style.removeProperty(prop);
      } else {
        node.style.setProperty(prop, String(val));
      }
    }

    function _cacheOrigGeom(node) {
      if (!node || node.getAttribute("data-st-cached") === "1") return;
      node.setAttribute("data-st-cached", "1");
      node.setAttribute("data-orig-fill", _getStyleProp(node, "fill"));
      node.setAttribute("data-orig-stroke", _getStyleProp(node, "stroke"));
      node.setAttribute("data-orig-sw", _getStyleProp(node, "stroke-width"));
      node.setAttribute("data-orig-op", _getStyleProp(node, "opacity"));
      node.setAttribute("data-orig-so", _getStyleProp(node, "stroke-opacity"));
      node.setAttribute("data-orig-fo", _getStyleProp(node, "fill-opacity"));
      node.setAttribute("data-orig-dash", _getStyleProp(node, "stroke-dasharray"));
      node.setAttribute("data-orig-filter", node.getAttribute("filter") || "");
      if (node.tagName && node.tagName.toLowerCase() === "circle") {
        node.setAttribute("data-orig-r", node.getAttribute("r") || "");
      }
      if (node.tagName && node.tagName.toLowerCase() === "image") {
        node.setAttribute("data-orig-href", node.getAttribute("href") || node.getAttributeNS(XLINK_NS, "href") || "");
      }
    }

    function _restoreOrigGeom(node) {
      if (!node || node.getAttribute("data-st-cached") !== "1") return;
      _setStyleProp(node, "fill", node.getAttribute("data-orig-fill") || "");
      _setStyleProp(node, "stroke", node.getAttribute("data-orig-stroke") || "");
      _setStyleProp(node, "stroke-width", node.getAttribute("data-orig-sw") || "");
      _setStyleProp(node, "opacity", node.getAttribute("data-orig-op") || "");
      _setStyleProp(node, "stroke-opacity", node.getAttribute("data-orig-so") || "");
      _setStyleProp(node, "fill-opacity", node.getAttribute("data-orig-fo") || "");
      _setStyleProp(node, "stroke-dasharray", node.getAttribute("data-orig-dash") || "");
      var ofilt = node.getAttribute("data-orig-filter") || "";
      if (ofilt) node.setAttribute("filter", ofilt);
      else node.removeAttribute("filter");
      if (node.tagName && node.tagName.toLowerCase() === "circle" && node.getAttribute("data-orig-r")) {
        node.setAttribute("r", node.getAttribute("data-orig-r"));
      }
      if (node.tagName && node.tagName.toLowerCase() === "image" && node.getAttribute("data-orig-href")) {
        var oh = node.getAttribute("data-orig-href");
        node.setAttribute("href", oh);
        node.setAttributeNS(XLINK_NS, "xlink:href", oh);
      }
    }

    /* ===== SEMANTIC INTROSPECTION (SCALES, GUIDES, ROLES) ===== */
    function extractScalesModel(crys, svg) {
      var ir = (crys && crys.assetMap && crys.assetMap.ir) || {};
      var scales = ir.scales || [];
      var discrete = [];
      var continuous = [];
      var seenScale = {};

      scales.forEach(function (sc) {
        if (!sc) return;
        var aes = _normalizeAesChannel(sc.channel || sc.aesthetic);
        if (aes !== "colour" && aes !== "fill") return;
        var sid = String(sc.scale_id || (aes + "_" + (sc.field || sc.name || discrete.length)));
        if (seenScale[sid]) return;
        seenScale[sid] = true;
        var stype = String(sc.scale_type || "").toLowerCase();
        if (stype === "discrete" && Array.isArray(sc.map) && sc.map.length > 0) {
          discrete.push({
            scale_id: sid,
            semantic_key: sc.semantic_key || null,
            aesthetic: aes,
            field: sc.field || sc.name || aes,
            items: sc.map.map(function (m) {
              return {
                domain: String(m.domain || ""),
                label: String(m.label || m.domain || ""),
                origHex: normalizeHex(m.value) || "#1D4E89",
              };
            }),
          });
        } else if (stype === "continuous" || stype === "binned") {
          var stops = [];
          if (Array.isArray(sc.stops) && sc.stops.length >= 2) {
            sc.stops.forEach(function (st) {
              var rgb = hexToRgb(st.value);
              if (rgb && st.pos !== null && st.pos !== undefined) stops.push([Number(st.pos), rgb, normalizeHex(st.value)]);
            });
          } else if (Array.isArray(sc.map) && sc.map.length >= 2) {
            sc.map.forEach(function (m, idx) {
              var rgb = hexToRgb(m.value);
              if (rgb) stops.push([idx / Math.max(1, sc.map.length - 1), rgb, normalizeHex(m.value)]);
            });
          }
          var domRng = Array.isArray(sc.domain) ? sc.domain : [];
          var isDiverging = domRng.length >= 2 && isFinite(Number(domRng[0])) && isFinite(Number(domRng[1])) && Number(domRng[0]) < 0 && Number(domRng[1]) > 0;
          var isPvalLog = String(sc.trans || "").indexOf("log") === 0 || String(sc.field || "").toLowerCase().indexOf("p.adj") >= 0;
          continuous.push({
            scale_id: sid,
            semantic_key: sc.semantic_key || null,
            aesthetic: aes,
            field: sc.field || sc.name || aes,
            stops: stops,
            domain: domRng,
            isDiverging: isDiverging,
            isPvalLog: isPvalLog,
          });
        }
      });

      // Fallback for legacy / base-R figures lacking ir.scales: infer color palette from data_mark fills/strokes
      if (!discrete.length && !continuous.length && svg && crys) {
        var counts = {};
        var nodes = svg.__glossElNodes || Array.prototype.slice.call(svg.querySelectorAll("[data-gloss-el]"));
        nodes.forEach(function (nd) {
          var em = crys.elMeta[nd.getAttribute("data-gloss-el")];
          if (!em || em.semantic_role !== "data_mark") return;
          var c = normalizeHex(nd.getAttribute("data-orig-fill") || _getStyleProp(nd, "fill")) ||
                  normalizeHex(nd.getAttribute("data-orig-stroke") || _getStyleProp(nd, "stroke"));
          if (c && c !== "#FFFFFF" && c !== "#000000") counts[c] = (counts[c] || 0) + 1;
        });
        var cols = Object.keys(counts).sort(function (a, b) { return counts[b] - counts[a]; }).slice(0, 8);
        if (cols.length >= 1) {
          discrete.push({
            scale_id: "__legacy_colors__",
            semantic_key: null,
            aesthetic: "colour",
            field: "图元主色",
            isLegacy: true,
            items: cols.map(function (hx, i) { return { domain: hx, label: "色组 " + (i + 1), origHex: hx }; }),
          });
        }
      }

      return { discrete: discrete, continuous: continuous };
    }

    function extractGuideLeaves(crys) {
      var ir = (crys && crys.assetMap && crys.assetMap.ir) || {};
      var guides = ir.guides || {};
      var allSet = {};
      var allIds = [];
      function addLid(lid) {
        var s = String(lid || "");
        if (s && !allSet[s]) { allSet[s] = true; allIds.push(s); }
      }
      (guides.leaf_ids || []).forEach(addLid);
      (guides.entries || []).forEach(function (ent) {
        (ent.leaf_ids || []).forEach(addLid);
      });
      if (!allIds.length && crys && crys.leafById) {
        Object.keys(crys.leafById).forEach(function (lid) {
          var r = String((crys.leafById[lid] && crys.leafById[lid].semantic_role) || "");
          if (r === "guide_key" || r === "guide_label" || r === "guide_title" || r === "guide_box" || r === "legend") addLid(lid);
        });
      }
      return allIds;
    }

    function getLegendWorldBBox(crys, svg) {
      if (!crys || !svg) return null;
      var lids = extractGuideLeaves(crys);
      if (!lids.length) return null;
      var x0 = Infinity, y0 = Infinity, x1 = -Infinity, y1 = -Infinity;
      var doc = ensureEditDocShape(crys.editDoc);
      var ldx = Number((doc.legend && doc.legend.dx) || 0);
      var ldy = Number((doc.legend && doc.legend.dy) || 0);
      lids.forEach(function (lid) {
        var g = svg.querySelector('g[data-gloss-leaf="' + lid + '"]');
        if (!g || !g.getBBox) return;
        try {
          var bb = g.getBBox();
          if (bb && (bb.width > 0.1 || bb.height > 0.1)) {
            if (bb.x + ldx < x0) x0 = bb.x + ldx;
            if (bb.y + ldy < y0) y0 = bb.y + ldy;
            if (bb.x + bb.width + ldx > x1) x1 = bb.x + bb.width + ldx;
            if (bb.y + bb.height + ldy > y1) y1 = bb.y + bb.height + ldy;
          }
        } catch (e) {}
      });
      if (!isFinite(x0)) {
        var gb = crys.assetMap && crys.assetMap.ir && crys.assetMap.ir.guides && crys.assetMap.ir.guides.bbox_pt;
        if (Array.isArray(gb) && gb.length === 4) {
          return [Number(gb[0]) + ldx, Number(gb[1]) + ldy, Number(gb[2]) + ldx, Number(gb[3]) + ldy];
        }
        return null;
      }
      return [x0, y0, x1, y1];
    }

    function extractRoleSummary(crys, svg) {
      var counts = {}, sizes = {};
      if (!crys || !crys.elMeta) return [];
      Object.keys(crys.elMeta).forEach(function (eid) {
        var em = crys.elMeta[eid];
        if (!em || em.tag !== "text" || em.is_halo_clone) return;
        var r = em.semantic_role || "other";
        if (r === "data_mark") return;
        counts[r] = (counts[r] || 0) + 1;
        var fs = Number(em.font_size || 0);
        if (!fs && svg) {
          var nd = svg.querySelector('[data-gloss-el="' + eid + '"]');
          if (nd) fs = parseFloat(nd.getAttribute("data-orig-fs") || _getStyleProp(nd, "font-size") || "0");
        }
        if (fs > 0) {
          if (!sizes[r]) sizes[r] = [];
          sizes[r].push(fs);
        }
      });
      var out = [];
      ROLE_ORDER.forEach(function (r) {
        if (!counts[r]) return;
        var arr = (sizes[r] || []).sort(function (a, b) { return a - b; });
        var med = arr.length ? arr[Math.floor(arr.length / 2)] : 9.0;
        out.push({ role: r, label: ROLE_LABELS[r] || r, count: counts[r], medianFs: Number(med.toFixed(1)) });
      });
      return out;
    }

    /* ===== CORE SVG APPLICATION ENGINE (REVERSIBLE, DETERMINISTIC, CONTRACT-SAFE) ===== */
    function _ensureDesatFilter(svg) {
      var defs = svg.querySelector("defs");
      if (!defs) {
        defs = document.createElementNS(SVG_NS, "defs");
        svg.insertBefore(defs, svg.firstChild);
      }
      var filt = defs.querySelector("#gloss-studio-desat");
      if (!filt) {
        filt = document.createElementNS(SVG_NS, "filter");
        filt.setAttribute("id", "gloss-studio-desat");
        var cm = document.createElementNS(SVG_NS, "feColorMatrix");
        cm.setAttribute("type", "saturate");
        cm.setAttribute("values", "0.14");
        filt.appendChild(cm);
        defs.appendChild(filt);
      }
      return "gloss-studio-desat";
    }

    function _ensureArrowMarker(svg, color, idSuffix) {
      var defs = svg.querySelector("defs");
      if (!defs) {
        defs = document.createElementNS(SVG_NS, "defs");
        svg.insertBefore(defs, svg.firstChild);
      }
      var safeCol = String(color || "#131822").replace(/[^a-zA-Z0-9]/g, "");
      var mid = "gloss-arr-" + (idSuffix || "end") + "-" + safeCol;
      if (!defs.querySelector("#" + mid)) {
        var mk = document.createElementNS(SVG_NS, "marker");
        mk.setAttribute("id", mid);
        mk.setAttribute("viewBox", "0 0 10 10");
        mk.setAttribute("refX", idSuffix === "start" ? "1.5" : "8.5");
        mk.setAttribute("refY", "5");
        mk.setAttribute("markerWidth", "6.5");
        mk.setAttribute("markerHeight", "6.5");
        mk.setAttribute("orient", "auto");
        var p = document.createElementNS(SVG_NS, "path");
        p.setAttribute("d", idSuffix === "start" ? "M 9 1.5 L 1 5 L 9 8.5 z" : "M 1 1.5 L 9 5 L 1 8.5 z");
        p.setAttribute("fill", color || "#131822");
        mk.appendChild(p);
        defs.appendChild(mk);
      }
      return "url(#" + mid + ")";
    }

    function _relaxVertical(ys, minGap, yLo, yHi) {
      if (!ys.length) return [];
      var idx = ys.map(function (v, i) { return { i: i, y: v }; }).sort(function (a, b) { return a.y - b.y; });
      for (var pass = 0; pass < 14; pass++) {
        for (var k = 0; k < idx.length; k++) {
          idx[k].y = Math.max(yLo, Math.min(yHi, idx[k].y));
        }
        for (var j = 1; j < idx.length; j++) {
          var gap = idx[j].y - idx[j - 1].y;
          if (gap < minGap) {
            var push = (minGap - gap) * 0.52;
            idx[j - 1].y -= push;
            idx[j].y += push;
          }
        }
      }
      var out = new Array(ys.length);
      idx.forEach(function (it) { out[it.i] = Math.max(yLo, Math.min(yHi, it.y)); });
      return out;
    }

    function _resolveScaleColorMap(crys, svg) {
      var doc = ensureEditDocShape(crys.editDoc);
      var po = doc.paletteOverrides || {};
      var model = extractScalesModel(crys, svg);
      var tokenToHex = {};
      var oldToNewByScale = {};
      var continuousPlans = {};

      var presetDef = po.preset && PALETTES[po.preset] ? PALETTES[po.preset] : null;
      var discIdx = 0;

      model.discrete.forEach(function (sc) {
        var scOv = (po.scales && po.scales[sc.scale_id]) || {};
        var scPal = scOv.palette && PALETTES[scOv.palette] ? PALETTES[scOv.palette].colors : (presetDef && presetDef.kind === "discrete" ? presetDef.colors : null);
        var expMap = scOv.mapping || {};
        var palOff = scPal ? ((discIdx * 2) % Math.max(1, scPal.length)) : 0;
        discIdx++;
        var oldToNew = {};
        sc.items.forEach(function (it, idx) {
          var newH = normalizeHex(expMap[it.domain]) || (scPal ? scPal[(palOff + idx) % scPal.length] : null);
          if (newH && newH !== it.origHex) {
            tokenToHex[sc.scale_id + "::" + it.domain] = newH;
            oldToNew[it.origHex] = newH;
          }
        });
        if (Object.keys(oldToNew).length) oldToNewByScale[sc.scale_id] = oldToNew;
      });

      model.continuous.forEach(function (sc) {
        var scOv = (po.scales && po.scales[sc.scale_id]) || {};
        var rampKey = scOv.continuousRamp || null;
        if (!rampKey && po.preset) {
          if (po.preset === "okabe-ito") rampKey = sc.isDiverging ? "puor-safe" : "cividis";
          else if (PALETTES[po.preset]) rampKey = po.preset;
        }
        if (rampKey && PALETTES[rampKey]) {
          var baseRamp = PALETTES[rampKey].colors.slice();
          var rev = scOv.reverse !== undefined ? Boolean(scOv.reverse) : sc.isPvalLog;
          if (rev) baseRamp.reverse();
          continuousPlans[sc.scale_id] = { scale: sc, ramp: baseRamp, reverseBar: !rev };
        }
      });

      return { model: model, tokenToHex: tokenToHex, oldToNewByScale: oldToNewByScale, continuousPlans: continuousPlans };
    }

    function applyToSvg(crys, svg, options) {
      if (!crys || !svg) return;
      var doc = ensureEditDocShape(crys.editDoc);
      crys.editDoc = doc;
      var leafById = crys.leafById || {};
      var leafToLineage = crys.leafToLineage || {};
      var layerById = crys.layerById || {};
      var nodes = svg.__glossElNodes || Array.prototype.slice.call(svg.querySelectorAll("[data-gloss-el]"));
      svg.__glossElNodes = nodes;

      var leafGroups = {};
      svg.querySelectorAll("g[data-gloss-leaf]").forEach(function (g) {
        var lid = g.getAttribute("data-gloss-leaf");
        if (lid) leafGroups[lid] = g;
      });

      // Reset previously modified chrome/mark/guide/leaf states cleanly before deterministic re-application
      Object.keys(leafGroups).forEach(function (lid) {
        var g = leafGroups[lid];
        if (g.getAttribute("data-orig-leaf-tf") === null) g.setAttribute("data-orig-leaf-tf", g.getAttribute("transform") || "");
        if (g.getAttribute("data-orig-leaf-op") === null) g.setAttribute("data-orig-leaf-op", g.getAttribute("opacity") || "");
        if (g.getAttribute("data-orig-leaf-disp") === null) g.setAttribute("data-orig-leaf-disp", g.style.display || "");
        var otf = g.getAttribute("data-orig-leaf-tf") || "";
        if (otf) g.setAttribute("transform", otf); else g.removeAttribute("transform");
        var oop = g.getAttribute("data-orig-leaf-op") || "";
        if (oop) g.setAttribute("opacity", oop); else g.removeAttribute("opacity");
        g.style.display = g.getAttribute("data-orig-leaf-disp") || "";
      });

      nodes.forEach(function (nd) {
        var tg = nd.tagName ? nd.tagName.toLowerCase() : "";
        if (tg !== "text") {
          // Detached exports already contain the measured line and its style.
          if (options && options.preserveLeaders && ["leader_line", "leader"].includes(crys.elMeta[nd.getAttribute("data-gloss-el")]?.semantic_role)) return;
          _cacheOrigGeom(nd);
          _restoreOrigGeom(nd);
        }
      });

      // Clean generated Studio overlays prior to re-rendering
      ["#gloss-studio-l-axes", "#gloss-studio-direct-labels", "#gloss-studio-insets", "#gloss-studio-shapes", "#gloss-studio-brackets", "#gloss-studio-freetexts", "#gloss-studio-handles"].forEach(function (sel) {
        var prev = svg.querySelector(sel);
        if (prev) prev.remove();
      });

      /* ----- 1. PLOT CHROME (panel bg, L-axes / minimal frame, grids, axis stroke/color) ----- */
      var ch = doc.chrome || {};
      var panelsWithAxisLine = {};
      Object.keys(leafById).forEach(function (lid) {
        if (leafById[lid] && leafById[lid].semantic_role === "axis_line") {
          panelsWithAxisLine[String(leafById[lid].panel_id || "")] = true;
        }
      });
      var lAxesGroup = null;
      function addLAxisRect(el) {
        var x = parseFloat(el.getAttribute("x") || "0"), y = parseFloat(el.getAttribute("y") || "0");
        var w = parseFloat(el.getAttribute("width") || "0"), h = parseFloat(el.getAttribute("height") || "0");
        if (!(w > 4 && h > 4)) return;
        if (!lAxesGroup) {
          lAxesGroup = document.createElementNS(SVG_NS, "g");
          lAxesGroup.setAttribute("id", "gloss-studio-l-axes");
          lAxesGroup.setAttribute("pointer-events", "none");
        }
        var col = ch.axisColor || "#334155";
        var sw = String(ch.axisStrokeWidth || 0.7);
        var l1 = document.createElementNS(SVG_NS, "line");
        l1.setAttribute("x1", x.toFixed(2)); l1.setAttribute("y1", y.toFixed(2));
        l1.setAttribute("x2", x.toFixed(2)); l1.setAttribute("y2", (y + h).toFixed(2));
        l1.setAttribute("stroke", col); l1.setAttribute("stroke-width", sw);
        var l2 = document.createElementNS(SVG_NS, "line");
        l2.setAttribute("x1", x.toFixed(2)); l2.setAttribute("y1", (y + h).toFixed(2));
        l2.setAttribute("x2", (x + w).toFixed(2)); l2.setAttribute("y2", (y + h).toFixed(2));
        l2.setAttribute("stroke", col); l2.setAttribute("stroke-width", sw);
        lAxesGroup.appendChild(l1);
        lAxesGroup.appendChild(l2);
      }

      if (ch.panelBg || ch.frameMode || ch.minorGrid || ch.majorGrid || ch.gridOpacity !== null || ch.axisStrokeWidth !== null || ch.axisColor) {
        // Compute combined grid stroke thresholds per leaf for minor grid hiding
        var gridLeafEls = {};
        nodes.forEach(function (nd) {
          var em = crys.elMeta[nd.getAttribute("data-gloss-el")];
          if (!em) return;
          var role = em.semantic_role;
          var lid = em.leaf_id || "";
          var lf = leafById[lid] || {};
          var slot = String(lf.layout_slot || lf.grob_path || "").toLowerCase();
          var tg = nd.tagName ? nd.tagName.toLowerCase() : "";

          if ((role === "panel_bg" || role === "panel_background") && ch.panelBg && tg === "rect") {
            _setStyleProp(nd, "fill", ch.panelBg === "transparent" ? "none" : ch.panelBg);
          } else if (role === "panel_frame" || role === "panel_border") {
            if (ch.axisStrokeWidth !== null) _setStyleProp(nd, "stroke-width", Number(ch.axisStrokeWidth).toFixed(2));
            if (ch.axisColor && (!ch.frameMode || ch.frameMode === "keep" || ch.frameMode === "box")) _setStyleProp(nd, "stroke", ch.axisColor);
            if (tg === "rect") {
              if (ch.panelBg && normalizeHex(nd.getAttribute("data-orig-fill"))) {
                _setStyleProp(nd, "fill", ch.panelBg === "transparent" ? "none" : ch.panelBg);
              }
              if (ch.frameMode === "l_axes" || ch.frameMode === "minimal") {
                _setStyleProp(nd, "stroke-opacity", "0");
                if (ch.frameMode === "l_axes" && !panelsWithAxisLine[String(lf.panel_id || "")]) {
                  addLAxisRect(nd);
                }
              } else if (ch.frameMode === "box") {
                _setStyleProp(nd, "stroke-opacity", "1");
                if (!normalizeHex(_getStyleProp(nd, "stroke"))) _setStyleProp(nd, "stroke", ch.axisColor || "#334155");
              }
            }
          } else if (role === "axis_line") {
            if (ch.axisStrokeWidth !== null) _setStyleProp(nd, "stroke-width", Number(ch.axisStrokeWidth).toFixed(2));
            if (ch.axisColor) _setStyleProp(nd, "stroke", ch.axisColor);
          } else if (role === "axis_tick" && tg !== "text") {
            if (ch.axisStrokeWidth !== null) _setStyleProp(nd, "stroke-width", Number(ch.axisStrokeWidth).toFixed(2));
            if (ch.axisColor) _setStyleProp(nd, "stroke", ch.axisColor);
          } else if (role === "panel_grid") {
            if (!gridLeafEls[lid]) gridLeafEls[lid] = { slot: slot, els: [] };
            gridLeafEls[lid].els.push(nd);
          }
        });
        Object.keys(gridLeafEls).forEach(function (lid) {
          var info = gridLeafEls[lid];
          var g = leafGroups[lid];
          var isMinor = info.slot.indexOf("minor") >= 0;
          if (ch.majorGrid === "hide") {
            if (g) g.setAttribute("opacity", "0");
            info.els.forEach(function (el) { _setStyleProp(el, "stroke-opacity", "0"); });
          } else if (ch.minorGrid === "hide" && isMinor) {
            if (g) g.setAttribute("opacity", "0");
            info.els.forEach(function (el) { _setStyleProp(el, "stroke-opacity", "0"); });
          } else {
            if (ch.minorGrid === "hide" && info.els.length > 1) {
              var sws = info.els.map(function (el) { return parseFloat(el.getAttribute("data-orig-sw") || "0.5") || 0.5; });
              var mx = Math.max.apply(null, sws), mn = Math.min.apply(null, sws);
              if (mx > mn * 1.2) {
                var th = 0.5 * (mx + mn);
                info.els.forEach(function (el, i) { if (sws[i] < th) _setStyleProp(el, "stroke-opacity", "0"); });
              }
            }
            if (ch.gridOpacity !== null && g) g.setAttribute("opacity", Number(ch.gridOpacity).toFixed(2));
          }
        });
        if (lAxesGroup) svg.appendChild(lAxesGroup);
      }

      /* ----- 2. ATOMIC SEMANTIC PALETTE REMAPPING (DATA MARKS + GUIDE SWATCHES + COLORBARS) ----- */
      var palPlan = _resolveScaleColorMap(crys, svg);
      var hasDiscRemap = Object.keys(palPlan.tokenToHex).length > 0 || Object.keys(palPlan.oldToNewByScale).length > 0;
      var hasContRemap = Object.keys(palPlan.continuousPlans).length > 0;
      var anyTokens = Object.keys(crys.elMeta || {}).some(function (k) {
        var e = crys.elMeta[k];
        return Boolean(e && (e.color_token || e.fill_token));
      });

      if (hasDiscRemap || hasContRemap) {
        nodes.forEach(function (nd) {
          var eid = nd.getAttribute("data-gloss-el");
          var em = crys.elMeta[eid];
          if (!em) return;
          var lid = em.leaf_id || "";
          var role = em.semantic_role;
          if (role !== "data_mark" && role !== "guide_key") return;
          var ctok = em.color_token || "";
          var ftok = em.fill_token || "";
          var origF = normalizeHex(nd.getAttribute("data-orig-fill"));
          var origS = normalizeHex(nd.getAttribute("data-orig-stroke"));

          // Discrete token-first exact update
          if (ftok && palPlan.tokenToHex[ftok] && origF) {
            _setStyleProp(nd, "fill", palPlan.tokenToHex[ftok]);
          }
          if (ctok && palPlan.tokenToHex[ctok]) {
            if (origS) _setStyleProp(nd, "stroke", palPlan.tokenToHex[ctok]);
            if (origF && !ftok) _setStyleProp(nd, "fill", palPlan.tokenToHex[ctok]);
          }

          // Scoped legacy fallback when tokens are absent for a remapped scale
          if (!ctok && !ftok && role === "data_mark" && Object.keys(palPlan.oldToNewByScale).length) {
            var lin = leafToLineage[lid];
            var lyr = lin && lin.layer_id !== undefined ? layerById[String(lin.layer_id)] : null;
            var srefs = (lyr && lyr.scale_refs) || {};
            var refIds = Object.keys(srefs).map(function (k) { return srefs[k]; });
            Object.keys(palPlan.oldToNewByScale).forEach(function (sid) {
              if (anyTokens && sid !== "__legacy_colors__" && refIds.indexOf(sid) < 0) return;
              var mapO = palPlan.oldToNewByScale[sid];
              if (origF && mapO[origF]) _setStyleProp(nd, "fill", mapO[origF]);
              if (origS && mapO[origS]) _setStyleProp(nd, "stroke", mapO[origS]);
            });
          }

          // Continuous color scale projection
          if (hasContRemap && role === "data_mark") {
            Object.keys(palPlan.continuousPlans).forEach(function (sid) {
              var cplan = palPlan.continuousPlans[sid];
              var contTok = sid + "::continuous";
              var linC = leafToLineage[lid];
              var lyrC = linC && linC.layer_id !== undefined ? layerById[String(linC.layer_id)] : null;
              var srefsC = (lyrC && lyrC.scale_refs) || {};
              var refIdsC = Object.keys(srefsC).map(function (k) { return srefsC[k]; });
              var matchTok = ftok === contTok || ctok === contTok;
              var matchLeg = !ftok && !ctok && (!anyTokens || refIdsC.indexOf(sid) >= 0);
              if (!matchTok && !matchLeg) return;
              if (!cplan.scale.stops || cplan.scale.stops.length < 2) return;
              var aesProp = cplan.scale.aesthetic === "fill" ? "fill" : "stroke";
              var srcHex = aesProp === "fill" ? origF : (origS || origF);
              if (!srcHex) return;
              var tProj = projectHexAlongStops(srcHex, cplan.scale.stops);
              if (tProj === null) return;
              var nh = interpHexRamp(cplan.ramp, tProj);
              if (aesProp === "fill") {
                _setStyleProp(nd, "fill", nh);
              } else {
                if (origS) _setStyleProp(nd, "stroke", nh);
                if (origF && !ftok && (!origS || origF === origS)) _setStyleProp(nd, "fill", nh);
              }
            });
          }
        });

        // Atomic guide synchronization (discrete legend swatches + continuous colorbars)
        var guideEntries = (crys.assetMap && crys.assetMap.ir && crys.assetMap.ir.guides && crys.assetMap.ir.guides.entries) || [];
        guideEntries.forEach(function (gent) {
          var sids = gent.scale_ids || (gent.scale_id ? [gent.scale_id] : []);
          if (gent.kind === "colorbar") {
            sids.forEach(function (sid) {
              var cplan = palPlan.continuousPlans[sid];
              if (!cplan) return;
              (gent.items || []).forEach(function (item) {
                var bars = item.bar_elements || [];
                var nb = Math.max(1, bars.length - 1);
                bars.forEach(function (beid, bi) {
                  var bel = svg.querySelector('[data-gloss-el="' + beid + '"]');
                  if (!bel) return;
                  if (bel.tagName && bel.tagName.toLowerCase() === "image") {
                    var uri = encodeVerticalRampPngDataUri(cplan.ramp, 128, cplan.reverseBar);
                    bel.setAttribute("href", uri);
                    bel.setAttributeNS(XLINK_NS, "xlink:href", uri);
                  } else {
                    var obf = normalizeHex(bel.getAttribute("data-orig-fill"));
                    var obs = normalizeHex(bel.getAttribute("data-orig-stroke"));
                    var tBar = (obf && cplan.scale.stops.length >= 2) ? projectHexAlongStops(obf, cplan.scale.stops) : (1 - bi / nb);
                    var nbc = interpHexRamp(cplan.ramp, tBar !== null ? tBar : (1 - bi / nb));
                    _setStyleProp(bel, "fill", nbc);
                    if (obs && obs === obf) _setStyleProp(bel, "stroke", nbc);
                  }
                });
              });
            });
          } else {
            sids.forEach(function (sid) {
              (gent.items || []).forEach(function (item) {
                var dom = String(item.domain || "");
                var nh = palPlan.tokenToHex[sid + "::" + dom];
                if (!nh) return;
                (item.swatch_elements || []).forEach(function (swId) {
                  var sw = svg.querySelector('[data-gloss-el="' + swId + '"]');
                  if (!sw) return;
                  if (normalizeHex(sw.getAttribute("data-orig-fill"))) _setStyleProp(sw, "fill", nh);
                  if (normalizeHex(sw.getAttribute("data-orig-stroke"))) _setStyleProp(sw, "stroke", nh);
                });
              });
            });
          }
        });
      }

      /* ----- 3. DATA MARK VISUAL STYLING (COORDINATES 100% LOCKED!) ----- */
      var mk = doc.marks || {};
      var ptScale = Number(mk.pointScale || 1.0);
      var mkOp = mk.opacity !== null && mk.opacity !== undefined ? Number(mk.opacity) : null;
      var mkSw = mk.strokeWidth !== null && mk.strokeWidth !== undefined ? Number(mk.strokeWidth) : null;
      var doHollow = Boolean(mk.hollowMarks);
      var doDash = Boolean(mk.dualDash);
      var spotGroups = Array.isArray(mk.spotlightGroups) ? mk.spotlightGroups.filter(Boolean) : [];
      var spotSet = {};
      spotGroups.forEach(function (g) { spotSet[String(g)] = true; });
      var desatId = spotGroups.length ? _ensureDesatFilter(svg) : null;

      // Deterministic level index per discrete scale token for dual-channel dasharray
      var levelIdxByTok = {};
      if (doDash) {
        palPlan.model.discrete.forEach(function (sc) {
          sc.items.forEach(function (it, idx) { levelIdxByTok[sc.scale_id + "::" + it.domain] = idx; });
        });
      }
      var dashedTokens = {};
      var hollowTokens = {};

      if (Math.abs(ptScale - 1.0) > 1e-3 || mkOp !== null || mkSw !== null || doHollow || doDash || spotGroups.length) {
        nodes.forEach(function (nd) {
          var eid = nd.getAttribute("data-gloss-el");
          var em = crys.elMeta[eid];
          if (!em || em.semantic_role !== "data_mark") return;
          var tg = nd.tagName ? nd.tagName.toLowerCase() : "";
          var tok = em.color_token || em.fill_token || "";

          if (Math.abs(ptScale - 1.0) > 1e-3 && tg === "circle") {
            var origR = parseFloat(nd.getAttribute("data-orig-r") || nd.getAttribute("r") || "2.5") || 2.5;
            nd.setAttribute("r", Math.max(0.5, origR * ptScale).toFixed(2));
          }
          if (mkOp !== null) {
            _setStyleProp(nd, "opacity", Math.max(0.08, Math.min(1, mkOp)).toFixed(2));
          }
          if (mkSw !== null && tg !== "text") {
            _setStyleProp(nd, "stroke-width", Math.max(0.2, mkSw).toFixed(2));
          }
          if (doHollow && tg === "circle") {
            var curCol = normalizeHex(_getStyleProp(nd, "stroke")) || normalizeHex(_getStyleProp(nd, "fill"));
            if (curCol) {
              _setStyleProp(nd, "fill", "none");
              _setStyleProp(nd, "stroke", curCol);
              _setStyleProp(nd, "stroke-width", (mkSw !== null ? mkSw : 1.25).toFixed(2));
              if (tok) hollowTokens[tok] = true;
            }
          }
          if (doDash && (tg === "path" || tg === "polyline" || tg === "line") && tok && levelIdxByTok[tok] !== undefined) {
            var dash = DUAL_DASHARRAYS[levelIdxByTok[tok] % DUAL_DASHARRAYS.length];
            _setStyleProp(nd, "stroke-dasharray", dash);
            dashedTokens[tok] = dash;
          }
          if (spotGroups.length) {
            var domMatch = false;
            [em.color_token, em.fill_token].forEach(function (t) {
              if (!t || t.indexOf("::") < 0) return;
              var dm = t.split("::").slice(1).join("::");
              if (spotSet[dm]) domMatch = true;
            });
            if (!domMatch) {
              _setStyleProp(nd, "opacity", "0.28");
              if (desatId) nd.setAttribute("filter", "url(#" + desatId + ")");
            }
          }
        });

        // Synchronize legend swatches for pointScale, hollowMarks, and dualDash
        var gEntries = (crys.assetMap && crys.assetMap.ir && crys.assetMap.ir.guides && crys.assetMap.ir.guides.entries) || [];
        gEntries.forEach(function (gent) {
          if (gent.kind !== "legend") return;
          var isSize = Array.isArray(gent.aesthetics) && gent.aesthetics.indexOf("size") >= 0;
          var sids = gent.scale_ids || (gent.scale_id ? [gent.scale_id] : []);
          (gent.items || []).forEach(function (item) {
            var dom = String(item.domain || "");
            (item.swatch_elements || []).forEach(function (swId) {
              var sw = svg.querySelector('[data-gloss-el="' + swId + '"]');
              if (!sw) return;
              var swTg = sw.tagName ? sw.tagName.toLowerCase() : "";
              if (isSize && Math.abs(ptScale - 1.0) > 1e-3 && swTg === "circle") {
                var or = parseFloat(sw.getAttribute("data-orig-r") || sw.getAttribute("r") || "2.5") || 2.5;
                sw.setAttribute("r", Math.max(0.5, or * ptScale).toFixed(2));
              }
              sids.forEach(function (sid) {
                var tk = sid + "::" + dom;
                if (dashedTokens[tk] && (swTg === "line" || swTg === "polyline" || swTg === "path")) {
                  _setStyleProp(sw, "stroke-dasharray", dashedTokens[tk]);
                }
                if (hollowTokens[tk] && swTg === "circle") {
                  var sc = normalizeHex(_getStyleProp(sw, "stroke")) || normalizeHex(_getStyleProp(sw, "fill"));
                  if (sc) {
                    _setStyleProp(sw, "fill", "none");
                    _setStyleProp(sw, "stroke", sc);
                    _setStyleProp(sw, "stroke-width", (mkSw !== null ? mkSw : 1.25).toFixed(2));
                  }
                }
              });
            });
          });
        });
      }

      /* ----- 4. LEGEND WHOLE-GROUP MOVE / HIDE / DIRECT GROUP LABELS ----- */
      var lg = doc.legend || {};
      var guideLids = extractGuideLeaves(crys);
      var ldx = Number(lg.dx || 0), ldy = Number(lg.dy || 0);
      guideLids.forEach(function (lid) {
        var g = leafGroups[lid];
        if (!g) return;
        if (lg.hidden) {
          g.style.display = "none";
          return;
        }
        if (Math.abs(ldx) > 0.1 || Math.abs(ldy) > 0.1) {
          var base = g.getAttribute("data-orig-leaf-tf") || "";
          g.setAttribute("transform", ("translate(" + ldx.toFixed(2) + "," + ldy.toFixed(2) + ") " + base).trim());
        }
      });

      if (lg.directLabels && palPlan.model.discrete.length) {
        _renderDirectGroupLabels(crys, svg, palPlan.model.discrete[0]);
      }

      /* ----- 5. GLOBAL & ROLE TYPOGRAPHY + RICH TEXT + AXIS TICK ROTATION ----- */
      _applyTypographyAndTexts(crys, svg);

      /* ----- 6. P1 SCIENTIFIC OVERLAYS (INSETS, SHAPES, BRACKETS, FREE TEXTS, HANDLES) ----- */
      renderInsetZooms(crys, svg);
      renderStudioShapes(crys, svg);
      renderSignificanceBrackets(crys, svg);
      renderFreeTexts(crys, svg);
      renderStudioHandles(crys, svg);
    }

    function _renderDirectGroupLabels(crys, svg, sc) {
      if (!sc || !sc.items || sc.items.length < 2 || sc.items.length > 8) return;
      var sid = sc.scale_id;
      var byDom = {};
      var nodes = svg.__glossElNodes || [];
      nodes.forEach(function (nd) {
        var eid = nd.getAttribute("data-gloss-el");
        var em = crys.elMeta[eid];
        if (!em || em.semantic_role !== "data_mark" || !em.center) return;
        var tk = (em.color_token && em.color_token.indexOf(sid + "::") === 0) ? em.color_token : ((em.fill_token && em.fill_token.indexOf(sid + "::") === 0) ? em.fill_token : null);
        if (!tk) return;
        var dom = tk.split("::").slice(1).join("::");
        var col = normalizeHex(_getStyleProp(nd, "stroke")) || normalizeHex(_getStyleProp(nd, "fill")) || "#334155";
        if (!byDom[dom]) byDom[dom] = { xs: [], ys: [], maxX: -Infinity, endY: 0, col: col };
        var cx = em.center[0], cy = em.center[1];
        byDom[dom].xs.push(cx);
        byDom[dom].ys.push(cy);
        if (cx > byDom[dom].maxX) { byDom[dom].maxX = cx; byDom[dom].endY = cy; }
      });
      var panels = (crys.assetMap && crys.assetMap.ir && crys.assetMap.ir.panels) || [];
      var pbb = (panels[0] && panels[0].bbox_pt) || [24, 24, crys.widthPt - 24, crys.heightPt - 24];
      var px1 = Number(pbb[2]), py0 = Number(pbb[1]), py1 = Number(pbb[3]);
      var items = [];
      sc.items.forEach(function (it) {
        var b = byDom[it.domain];
        if (!b || !b.xs.length) return;
        var ysS = b.ys.slice().sort(function (a, c) { return a - c; });
        var xsS = b.xs.slice().sort(function (a, c) { return a - c; });
        items.push({
          label: it.label,
          ax: xsS[Math.floor(xsS.length / 2)],
          ay: ysS[Math.floor(ysS.length / 2)],
          col: b.col,
        });
      });
      if (!items.length) return;
      var relaxed = _relaxVertical(items.map(function (i) { return i.ay; }), 12.5, py0 + 10, py1 - 6);
      var useInside = (crys.widthPt - px1) < 48;
      var railX = useInside ? (px1 - 5) : (px1 + 6);
      var anchor = useInside ? "end" : "start";
      var g = document.createElementNS(SVG_NS, "g");
      g.setAttribute("id", "gloss-studio-direct-labels");
      g.setAttribute("pointer-events", "none");
      items.forEach(function (it, idx) {
        var ly = relaxed[idx];
        var ln = document.createElementNS(SVG_NS, "line");
        ln.setAttribute("x1", it.ax.toFixed(2)); ln.setAttribute("y1", it.ay.toFixed(2));
        ln.setAttribute("x2", (railX + (useInside ? -3 : -2)).toFixed(2)); ln.setAttribute("y2", (ly - 2.5).toFixed(2));
        ln.setAttribute("stroke", it.col); ln.setAttribute("stroke-width", "0.75");
        ln.setAttribute("stroke-opacity", "0.55"); ln.setAttribute("stroke-dasharray", "2.2,1.6");
        g.appendChild(ln);
        var tx = document.createElementNS(SVG_NS, "text");
        tx.setAttribute("x", railX.toFixed(2)); tx.setAttribute("y", ly.toFixed(2));
        tx.setAttribute("text-anchor", anchor);
        tx.setAttribute("fill", it.col);
        tx.setAttribute("font-size", "8.6");
        tx.setAttribute("font-weight", "700");
        tx.setAttribute("font-family", "Arial, Helvetica, sans-serif");
        tx.setAttribute("paint-order", "stroke");
        tx.setAttribute("stroke", "#FFFFFF");
        tx.setAttribute("stroke-width", "2.4");
        tx.setAttribute("stroke-linejoin", "round");
        tx.textContent = it.label;
        g.appendChild(tx);
      });
      svg.appendChild(g);
    }

    function _applyTypographyAndTexts(crys, svg) {
      var doc = ensureEditDocShape(crys.editDoc);
      var gt = doc.globalTypography || {};
      var roleStyles = gt.roleStyles || {};
      var FONT_STACKS_LOCAL = {
        sans: "Arial, Helvetica, 'PingFang SC', sans-serif",
        serif: "Georgia, 'Times New Roman', 'Songti SC', serif",
        mono: "ui-monospace, 'SF Mono', Menlo, monospace",
      };

      svg.querySelectorAll("text").forEach(function (node) {
        if (node.closest("#gloss-user-callouts") || node.closest("#gloss-comments-overlay") ||
            node.closest("#gloss-studio-brackets") || node.closest("#gloss-studio-freetexts") ||
            node.closest("#gloss-studio-shapes") || node.closest("#gloss-studio-direct-labels")) return;

        if (node.hasAttribute("textLength")) node.removeAttribute("textLength");
        if (node.hasAttribute("lengthAdjust")) node.removeAttribute("lengthAdjust");

        var eid = node.getAttribute("data-gloss-el");
        if (!eid) return;
        var em = crys.elMeta[eid];
        if (!em || em.semantic_role === "data_mark") return;

        var isHalo = Boolean((em && em.is_halo_clone) || (typeof isWhiteHaloText === "function" && isWhiteHaloText(node)));
        var ownerId = (em && em.is_halo_clone && em.halo_owner) ? em.halo_owner : eid;
        var role = em.semantic_role || "";
        var isLockedText = em.edit_policy === "geometry_locked" || role === "axis_tick";

        if (node.getAttribute("data-orig-tf") === null) node.setAttribute("data-orig-tf", node.getAttribute("transform") || "");
        if (node.getAttribute("data-orig-txt") === null) node.setAttribute("data-orig-txt", node.textContent || "");
        if (node.getAttribute("data-orig-fs") === null) node.setAttribute("data-orig-fs", node.style.fontSize || node.getAttribute("font-size") || "");
        if (node.getAttribute("data-orig-fw") === null) node.setAttribute("data-orig-fw", node.style.fontWeight || node.getAttribute("font-weight") || "");
        if (node.getAttribute("data-orig-fst") === null) node.setAttribute("data-orig-fst", node.style.fontStyle || node.getAttribute("font-style") || "");
        if (node.getAttribute("data-orig-ff") === null) node.setAttribute("data-orig-ff", node.style.fontFamily || node.getAttribute("font-family") || "");
        if (node.getAttribute("data-orig-fill") === null) node.setAttribute("data-orig-fill", node.style.fill || node.getAttribute("fill") || "");
        if (node.getAttribute("data-orig-ta") === null) node.setAttribute("data-orig-ta", node.style.textAnchor || node.getAttribute("text-anchor") || "");
        if (node.getAttribute("data-orig-paint") === null) node.setAttribute("data-orig-paint", node.style.paintOrder || node.getAttribute("paint-order") || "");
        if (node.getAttribute("data-orig-tstroke") === null) node.setAttribute("data-orig-tstroke", node.style.stroke || node.getAttribute("stroke") || "");
        if (node.getAttribute("data-orig-tsw") === null) node.setAttribute("data-orig-tsw", node.style.strokeWidth || node.getAttribute("stroke-width") || "");

        var rSty = roleStyles[role] || {};
        var sty = (doc.textStyles && doc.textStyles[ownerId]) || {};
        var off = (!isLockedText && doc.textOffsets) ? doc.textOffsets[ownerId] : null;
        var baseTf = node.getAttribute("data-orig-tf") || "";

        // Compute rotation (allowed for BOTH editable text AND axis_tick visual angle around exact anchor!)
        var rotDeg = sty.rotation !== undefined && sty.rotation !== null ? Number(sty.rotation) : (rSty.rotation !== undefined && rSty.rotation !== null ? Number(rSty.rotation) : null);
        var tfParts = [];
        if (off && (Math.abs(off.dx) > 0.05 || Math.abs(off.dy) > 0.05)) {
          tfParts.push("translate(" + off.dx.toFixed(2) + "," + off.dy.toFixed(2) + ")");
        }
        if (rotDeg !== null && isFinite(rotDeg) && Math.abs(rotDeg) > 0.1) {
          var ax = em.anchor_x !== null && em.anchor_x !== undefined ? em.anchor_x : parseFloat(node.getAttribute("x") || (em.center ? String(em.center[0]) : "0"));
          var ay = em.anchor_y !== null && em.anchor_y !== undefined ? em.anchor_y : parseFloat(node.getAttribute("y") || (em.center ? String(em.center[1]) : "0"));
          if (isFinite(ax) && isFinite(ay)) {
            tfParts.push("rotate(" + rotDeg.toFixed(1) + "," + ax.toFixed(2) + "," + ay.toFixed(2) + ")");
          }
        }
        if (baseTf) tfParts.push(baseTf);
        var finalTf = tfParts.join(" ").trim();
        if (finalTf) node.setAttribute("transform", finalTf);
        else node.removeAttribute("transform");

        // Text content (STRICT RED LINE: NEVER alter axis_tick / geometry_locked text content!)
        var origTxt = node.getAttribute("data-orig-txt") || "";
        var nextTxt = origTxt;
        if (!isLockedText) {
          if (doc.textOverrides && doc.textOverrides[ownerId] !== undefined) {
            nextTxt = doc.textOverrides[ownerId];
          } else if (doc.translationActive && doc.translations && typeof isPureNumericLabel === "function" && !isPureNumericLabel(origTxt)) {
            var normK = origTxt.replace(/\s+/g, " ").trim();
            if (doc.translations[origTxt] !== undefined) nextTxt = doc.translations[origTxt];
            else if (doc.translations[normK] !== undefined) nextTxt = doc.translations[normK];
          }
        }
        if (hasRichMarkup(nextTxt)) {
          renderRichSvgText(node, nextTxt, { x: node.getAttribute("x") || "0" });
        } else {
          node.textContent = nextTxt;
        }

        // Visibility (never hide locked axis ticks!)
        node.style.display = (!isLockedText && sty.hidden) ? "none" : "";

        // Typography cascade: per-element > role > global > original
        var effFs = sty.fontSize || rSty.fontSize || null;
        node.style.fontSize = effFs ? (Number(effFs).toFixed(2) + "px") : (node.getAttribute("data-orig-fs") || "");

        var effFw = sty.fontWeight || rSty.fontWeight || null;
        node.style.fontWeight = effFw || (node.getAttribute("data-orig-fw") || "");

        var effFst = sty.fontStyle || rSty.fontStyle || null;
        node.style.fontStyle = effFst || (node.getAttribute("data-orig-fst") || "");

        var effFf = sty.fontFamily ? (FONT_STACKS_LOCAL[sty.fontFamily] || sty.fontFamily) : (rSty.fontFamily || gt.fontFamily || null);
        node.style.fontFamily = effFf || (node.getAttribute("data-orig-ff") || "");

        if (gt.tabularNums && (role === "axis_tick" || role === "guide_label" || role === "data_label")) {
          node.style.setProperty("font-variant-numeric", "tabular-nums");
        } else {
          node.style.removeProperty("font-variant-numeric");
        }

        // Text anchor (auto right-align rotated negative X-axis ticks if user didn't override)
        var effTa = sty.textAnchor || (role === "axis_tick" && rotDeg !== null && rotDeg < -5 ? "end" : null);
        if (effTa) node.style.textAnchor = effTa;
        else node.style.textAnchor = node.getAttribute("data-orig-ta") || "";

        if (!isHalo) {
          var effFill = sty.fill || rSty.fill || null;
          node.style.fill = effFill || (node.getAttribute("data-orig-fill") || "");
          if (sty.halo) {
            node.style.setProperty("paint-order", "stroke");
            node.style.setProperty("stroke", "#FFFFFF");
            node.style.setProperty("stroke-width", "2.6px");
            node.style.setProperty("stroke-linejoin", "round");
          } else {
            node.style.setProperty("paint-order", node.getAttribute("data-orig-paint") || "");
            node.style.setProperty("stroke", node.getAttribute("data-orig-tstroke") || "");
            node.style.setProperty("stroke-width", node.getAttribute("data-orig-tsw") || "");
          }
        }
      });
    }

    /* ===== P1 OVERLAY RENDERERS (INSETS, SHAPES, BRACKETS, ENHANCED CALLOUTS, FREE TEXTS, HANDLES) ===== */
    function renderInsetZooms(crys, svg) {
      var doc = ensureEditDocShape(crys.editDoc);
      var list = doc.insets || [];
      if (!list.length) return;
      var g = document.createElementNS(SVG_NS, "g");
      g.setAttribute("id", "gloss-studio-insets");
      var defs = svg.querySelector("defs");
      if (!defs) {
        defs = document.createElementNS(SVG_NS, "defs");
        svg.insertBefore(defs, svg.firstChild);
      }

      list.forEach(function (ins) {
        var sb = ins.srcBox || [0, 0, 50, 50];
        var db = ins.dstBox || [60, 10, 160, 110];
        var sx0 = Math.min(sb[0], sb[2]), sy0 = Math.min(sb[1], sb[3]);
        var sw = Math.max(6, Math.abs(sb[2] - sb[0])), sh = Math.max(6, Math.abs(sb[3] - sb[1]));
        var dx0 = Math.min(db[0], db[2]), dy0 = Math.min(db[1], db[3]);
        var dw = Math.max(24, Math.abs(db[2] - db[0])), dh = Math.max(24, Math.abs(db[3] - db[1]));
        var col = ins.borderColor || "#334155";
        var isSel = state.selectedAnnotation && state.selectedAnnotation.kind === "inset" && state.selectedAnnotation.id === ins.id;

        var ig = document.createElementNS(SVG_NS, "g");
        ig.setAttribute("data-studio-inset", ins.id);

        // Source dashed rectangle
        var sRect = document.createElementNS(SVG_NS, "rect");
        sRect.setAttribute("x", sx0.toFixed(2)); sRect.setAttribute("y", sy0.toFixed(2));
        sRect.setAttribute("width", sw.toFixed(2)); sRect.setAttribute("height", sh.toFixed(2));
        sRect.setAttribute("fill", "rgba(29,78,137,0.06)");
        sRect.setAttribute("stroke", isSel ? "#1d4e89" : col);
        sRect.setAttribute("stroke-width", isSel ? "1.35" : "0.85");
        sRect.setAttribute("stroke-dasharray", "3,2");
        sRect.style.cursor = "move";
        sRect.setAttribute("data-inset-part", "src");
        ig.appendChild(sRect);

        // Connector lines
        if (ins.showConnectors !== false) {
          var cx1 = dx0 > sx0 + sw ? (sx0 + sw) : (dx0 + dw < sx0 ? sx0 : sx0 + sw / 2);
          var cx2 = dx0 > sx0 + sw ? dx0 : (dx0 + dw < sx0 ? (dx0 + dw) : dx0 + dw / 2);
          var ln = document.createElementNS(SVG_NS, "line");
          ln.setAttribute("x1", cx1.toFixed(2)); ln.setAttribute("y1", sy0.toFixed(2));
          ln.setAttribute("x2", cx2.toFixed(2)); ln.setAttribute("y2", (dy0 + dh).toFixed(2));
          ln.setAttribute("stroke", col); ln.setAttribute("stroke-width", "0.75");
          ln.setAttribute("stroke-dasharray", "2.5,2"); ln.setAttribute("opacity", "0.75");
          ln.setAttribute("pointer-events", "none");
          ig.appendChild(ln);
        }

        // Destination white box
        var bgR = document.createElementNS(SVG_NS, "rect");
        bgR.setAttribute("x", dx0.toFixed(2)); bgR.setAttribute("y", dy0.toFixed(2));
        bgR.setAttribute("width", dw.toFixed(2)); bgR.setAttribute("height", dh.toFixed(2));
        bgR.setAttribute("fill", "#FFFFFF");
        bgR.setAttribute("stroke", isSel ? "#1d4e89" : col);
        bgR.setAttribute("stroke-width", isSel ? "1.6" : "1.0");
        bgR.style.cursor = "move";
        bgR.setAttribute("data-inset-part", "dst");
        ig.appendChild(bgR);

        // Clip path + magnified clone of ALL vector data_mark leaves (circles, lines, paths, polygons, bars!)
        var clipId = "gloss-inset-clip-" + String(ins.id).replace(/[^a-zA-Z0-9_-]/g, "");
        var oldClip = defs.querySelector("#" + clipId);
        if (oldClip) oldClip.remove();
        var cp = document.createElementNS(SVG_NS, "clipPath");
        cp.setAttribute("id", clipId);
        var cr = document.createElementNS(SVG_NS, "rect");
        cr.setAttribute("x", (dx0 + 0.5).toFixed(2)); cr.setAttribute("y", (dy0 + 0.5).toFixed(2));
        cr.setAttribute("width", Math.max(1, dw - 1).toFixed(2)); cr.setAttribute("height", Math.max(1, dh - 1).toFixed(2));
        cp.appendChild(cr);
        defs.appendChild(cp);

        var clipWrap = document.createElementNS(SVG_NS, "g");
        clipWrap.setAttribute("clip-path", "url(#" + clipId + ")");
        clipWrap.setAttribute("pointer-events", "none");
        // Strictly isotropic uniform scaling (single scale factor) so circles & geometry never stretch into ovals!
        var isoScale = Math.min(dw / sw, dh / sh);
        var srcCx = sx0 + sw / 2, srcCy = sy0 + sh / 2;
        var dstCx = dx0 + dw / 2, dstCy = dy0 + dh / 2;
        var tfG = document.createElementNS(SVG_NS, "g");
        tfG.setAttribute(
          "transform",
          "translate(" + dstCx.toFixed(2) + "," + dstCy.toFixed(2) + ") scale(" + isoScale.toFixed(4) + ") translate(" + (-srcCx).toFixed(2) + "," + (-srcCy).toFixed(2) + ")"
        );

        var leafById = crys.leafById || {};
        svg.querySelectorAll("g[data-gloss-leaf]").forEach(function (lgNode) {
          var lid = lgNode.getAttribute("data-gloss-leaf");
          var role = leafById[lid] ? leafById[lid].semantic_role : "";
          if (role !== "data_mark" && role !== "panel_grid") return;
          var cl = lgNode.cloneNode(true);
          cl.removeAttribute("data-gloss-leaf");
          cl.removeAttribute("id");
          cl.querySelectorAll("[data-gloss-el]").forEach(function (n) {
            n.removeAttribute("data-gloss-el");
            n.removeAttribute("data-gloss-role");
            n.removeAttribute("id");
          });
          tfG.appendChild(cl);
        });
        clipWrap.appendChild(tfG);
        ig.appendChild(clipWrap);

        // Crisp border frame on top
        var topFrame = document.createElementNS(SVG_NS, "rect");
        topFrame.setAttribute("x", dx0.toFixed(2)); topFrame.setAttribute("y", dy0.toFixed(2));
        topFrame.setAttribute("width", dw.toFixed(2)); topFrame.setAttribute("height", dh.toFixed(2));
        topFrame.setAttribute("fill", "none");
        topFrame.setAttribute("stroke", isSel ? "#1d4e89" : col);
        topFrame.setAttribute("stroke-width", isSel ? "1.6" : "1.0");
        topFrame.setAttribute("pointer-events", "none");
        ig.appendChild(topFrame);

        _wireInsetDrag(crys, svg, ig, ins);
        g.appendChild(ig);
      });
      svg.appendChild(g);
    }

    function renderStudioShapes(crys, svg) {
      var doc = ensureEditDocShape(crys.editDoc);
      // Anchored marks are drawn by the tree pack in both reader and studio.
      // Free dragging their shapes would silently break the attachment.
      var list = (doc.shapes || []).filter(function (sh) { return !sh.treeAnchor; });
      if (!list.length) return;
      var g = document.createElementNS(SVG_NS, "g");
      g.setAttribute("id", "gloss-studio-shapes");

      list.forEach(function (sh) {
        var sg = document.createElementNS(SVG_NS, "g");
        sg.setAttribute("data-studio-shape", sh.id);
        var stroke = sh.stroke || "#1d4e89";
        var fill = sh.fill || "#1d4e89";
        var fOp = sh.fillOpacity !== undefined ? Number(sh.fillOpacity) : (sh.kind === "band" ? 0.14 : 0.08);
        var sw = Number(sh.strokeWidth || 1.2);
        var el = null;

        if (sh.kind === "ellipse") {
          el = document.createElementNS(SVG_NS, "ellipse");
          el.setAttribute("cx", (sh.x + sh.w / 2).toFixed(2));
          el.setAttribute("cy", (sh.y + sh.h / 2).toFixed(2));
          el.setAttribute("rx", Math.max(2, Math.abs(sh.w) / 2).toFixed(2));
          el.setAttribute("ry", Math.max(2, Math.abs(sh.h) / 2).toFixed(2));
          el.setAttribute("fill", fill);
          el.setAttribute("fill-opacity", fOp.toFixed(2));
          el.setAttribute("stroke", stroke);
          el.setAttribute("stroke-width", sw.toFixed(2));
        } else if (sh.kind === "arrow" || sh.kind === "line") {
          el = document.createElementNS(SVG_NS, "line");
          el.setAttribute("x1", Number(sh.x).toFixed(2));
          el.setAttribute("y1", Number(sh.y).toFixed(2));
          el.setAttribute("x2", Number(sh.x2 !== undefined ? sh.x2 : (sh.x + (sh.w || 40))).toFixed(2));
          el.setAttribute("y2", Number(sh.y2 !== undefined ? sh.y2 : sh.y).toFixed(2));
          el.setAttribute("stroke", stroke);
          el.setAttribute("stroke-width", sw.toFixed(2));
          if (sh.kind === "arrow" || sh.arrowEnd) el.setAttribute("marker-end", _ensureArrowMarker(svg, stroke, "end"));
          if (sh.arrowStart) el.setAttribute("marker-start", _ensureArrowMarker(svg, stroke, "start"));
        } else {
          // rect or shaded band
          el = document.createElementNS(SVG_NS, "rect");
          el.setAttribute("x", Number(sh.x).toFixed(2));
          el.setAttribute("y", Number(sh.y).toFixed(2));
          el.setAttribute("width", Math.max(4, Math.abs(sh.w || 40)).toFixed(2));
          el.setAttribute("height", Math.max(4, Math.abs(sh.h || 24)).toFixed(2));
          if (sh.rx) el.setAttribute("rx", String(sh.rx));
          el.setAttribute("fill", fill);
          el.setAttribute("fill-opacity", fOp.toFixed(2));
          el.setAttribute("stroke", sh.kind === "band" ? "none" : stroke);
          el.setAttribute("stroke-width", sw.toFixed(2));
        }
        if (sh.dashed) el.setAttribute("stroke-dasharray", "4,2.5");
        el.style.cursor = "move";
        sg.appendChild(el);

        if (sh.label) {
          var ltx = document.createElementNS(SVG_NS, "text");
          var lx = sh.kind === "arrow" || sh.kind === "line" ? (sh.x + (sh.x2 || sh.x)) / 2 : (sh.x + (sh.w || 0) / 2);
          var ly = sh.kind === "arrow" || sh.kind === "line" ? (Math.min(sh.y, sh.y2 || sh.y) - 5) : (sh.y - 4);
          ltx.setAttribute("x", lx.toFixed(2)); ltx.setAttribute("y", ly.toFixed(2));
          ltx.setAttribute("text-anchor", "middle");
          ltx.setAttribute("fill", stroke);
          ltx.setAttribute("font-size", String(sh.fontSize || 8.5));
          ltx.setAttribute("font-weight", "600");
          ltx.setAttribute("font-family", "Arial, Helvetica, sans-serif");
          renderRichSvgText(ltx, sh.label, { x: lx.toFixed(2) });
          sg.appendChild(ltx);
        }
        _wireAnnotationSelectAndDrag(crys, svg, sg, "shape", sh);
        g.appendChild(sg);
      });
      svg.appendChild(g);
    }

    function renderSignificanceBrackets(crys, svg) {
      var doc = ensureEditDocShape(crys.editDoc);
      var list = doc.brackets || [];
      if (!list.length) return;
      var g = document.createElementNS(SVG_NS, "g");
      g.setAttribute("id", "gloss-studio-brackets");

      list.forEach(function (br) {
        var bg = document.createElementNS(SVG_NS, "g");
        bg.setAttribute("data-studio-bracket", br.id);
        var x1 = Math.min(Number(br.x1), Number(br.x2));
        var x2 = Math.max(Number(br.x1), Number(br.x2));
        var y = Number(br.y);
        var t1 = br.style === "flat" ? 0 : Number(br.tipH1 !== undefined ? br.tipH1 : 6);
        var t2 = br.style === "flat" ? 0 : Number(br.tipH2 !== undefined ? br.tipH2 : 6);
        var col = br.color || "#131822";
        var sw = Number(br.strokeWidth || 1.0);
        var fs = Number(br.fontSize || 9.0);

        // Wide invisible hit path for effortless clicking/dragging
        var hit = document.createElementNS(SVG_NS, "path");
        var d = "M " + x1.toFixed(2) + " " + (y + t1).toFixed(2) +
                " L " + x1.toFixed(2) + " " + y.toFixed(2) +
                " L " + x2.toFixed(2) + " " + y.toFixed(2) +
                " L " + x2.toFixed(2) + " " + (y + t2).toFixed(2);
        hit.setAttribute("d", d);
        hit.setAttribute("fill", "none");
        hit.setAttribute("stroke", "transparent");
        hit.setAttribute("stroke-width", "10");
        hit.style.cursor = "move";
        bg.appendChild(hit);

        var path = document.createElementNS(SVG_NS, "path");
        path.setAttribute("d", d);
        path.setAttribute("fill", "none");
        path.setAttribute("stroke", col);
        path.setAttribute("stroke-width", sw.toFixed(2));
        path.setAttribute("stroke-linecap", "square");
        if (br.dashed) path.setAttribute("stroke-dasharray", "3,2");
        path.style.cursor = "move";
        bg.appendChild(path);

        var cx = (x1 + x2) / 2;
        var txt = document.createElementNS(SVG_NS, "text");
        txt.setAttribute("x", cx.toFixed(2));
        txt.setAttribute("y", (y - 3.5).toFixed(2));
        txt.setAttribute("text-anchor", "middle");
        txt.setAttribute("fill", col);
        txt.setAttribute("font-size", fs.toFixed(1));
        txt.setAttribute("font-weight", /^\*+$/.test(String(br.label || "").trim()) ? "700" : "600");
        txt.setAttribute("font-family", "Arial, Helvetica, sans-serif");
        txt.style.cursor = "move";
        renderRichSvgText(txt, br.label || "***", { x: cx.toFixed(2) });
        bg.appendChild(txt);

        txt.addEventListener("dblclick", function (ev) {
          ev.stopPropagation();
          openRichInlineEditor(crys, svg, txt, { kind: "bracket", item: br });
        });
        _wireAnnotationSelectAndDrag(crys, svg, bg, "bracket", br);
        g.appendChild(bg);
      });
      svg.appendChild(g);
    }

    function renderFreeTexts(crys, svg) {
      var doc = ensureEditDocShape(crys.editDoc);
      var list = doc.freeTexts || [];
      if (!list.length) return;
      var g = document.createElementNS(SVG_NS, "g");
      g.setAttribute("id", "gloss-studio-freetexts");

      list.forEach(function (ft) {
        var fg = document.createElementNS(SVG_NS, "g");
        fg.setAttribute("data-studio-freetext", ft.id);
        var x = Number(ft.x || 40), y = Number(ft.y || 40);
        var rot = Number(ft.rotation || 0);
        if (Math.abs(rot) > 0.1) fg.setAttribute("transform", "rotate(" + rot.toFixed(1) + "," + x.toFixed(2) + "," + y.toFixed(2) + ")");

        var txt = document.createElementNS(SVG_NS, "text");
        txt.setAttribute("x", x.toFixed(2));
        txt.setAttribute("y", y.toFixed(2));
        txt.setAttribute("text-anchor", ft.textAnchor || "start");
        txt.setAttribute("fill", ft.fill || "#131822");
        txt.setAttribute("font-size", Number(ft.fontSize || 9.5).toFixed(1));
        txt.setAttribute("font-weight", ft.fontWeight || "600");
        txt.setAttribute("font-style", ft.fontStyle || "normal");
        txt.setAttribute("font-family", ft.fontFamily || "Arial, Helvetica, sans-serif");
        if (ft.halo) {
          txt.setAttribute("paint-order", "stroke");
          txt.setAttribute("stroke", "#FFFFFF");
          txt.setAttribute("stroke-width", "2.6");
          txt.setAttribute("stroke-linejoin", "round");
        }
        txt.style.cursor = "move";
        renderRichSvgText(txt, ft.text || "注释文本", { x: x.toFixed(2) });
        fg.appendChild(txt);

        // Optional subtle background box (measured after mount via quick estimate if detached)
        if (ft.bgFill && ft.bgFill !== "none") {
          var lines = String(ft.text || "").split(/\r?\n/);
          var maxLen = Math.max.apply(null, lines.map(function (l) { return stripRichMarkup(l).length; })) || 4;
          var fs = Number(ft.fontSize || 9.5);
          var estW = maxLen * fs * 0.62 + 10;
          var estH = lines.length * fs * 1.25 + 6;
          var bx = (ft.textAnchor === "middle") ? (x - estW / 2) : (ft.textAnchor === "end" ? (x - estW + 4) : (x - 5));
          var by = y - fs - 1;
          var bgR = document.createElementNS(SVG_NS, "rect");
          bgR.setAttribute("x", bx.toFixed(2)); bgR.setAttribute("y", by.toFixed(2));
          bgR.setAttribute("width", estW.toFixed(2)); bgR.setAttribute("height", estH.toFixed(2));
          bgR.setAttribute("rx", "3");
          bgR.setAttribute("fill", ft.bgFill);
          bgR.setAttribute("fill-opacity", String(ft.bgOpacity !== undefined ? ft.bgOpacity : 0.88));
          if (ft.borderColor && ft.borderColor !== "none") {
            bgR.setAttribute("stroke", ft.borderColor);
            bgR.setAttribute("stroke-width", "0.75");
          }
          fg.insertBefore(bgR, txt);
        }

        txt.addEventListener("dblclick", function (ev) {
          ev.stopPropagation();
          openRichInlineEditor(crys, svg, txt, { kind: "freetext", item: ft });
        });
        _wireAnnotationSelectAndDrag(crys, svg, fg, "freetext", ft);
        g.appendChild(fg);
      });
      svg.appendChild(g);
    }

    function renderEnhancedCallouts(crys, svg) {
      var prev = svg.querySelector("#gloss-user-callouts");
      if (prev) prev.remove();
      var list = (crys.editDoc && crys.editDoc.callouts) || [];
      if (!list.length) return;
      var g = document.createElementNS(SVG_NS, "g");
      g.setAttribute("id", "gloss-user-callouts");

      list.forEach(function (co) {
        var isSel = state.selectedCalloutId === co.id || (state.selectedAnnotation && state.selectedAnnotation.kind === "callout" && state.selectedAnnotation.id === co.id);
        var coColor = co.color || "#131822";
        var coFs = Number(co.fontSize || 8.6);
        var cg = document.createElementNS(SVG_NS, "g");
        cg.setAttribute("data-callout-id", co.id);

        var ax = Number(co.anchorX), ay = Number(co.anchorY);
        var lx = Number(co.labelX), ly = Number(co.labelY);
        var dStr = "";
        if (co.lineStyle === "elbow") {
          var midX = ax + (lx - ax) * 0.55;
          dStr = "M " + lx.toFixed(1) + " " + ly.toFixed(1) + " L " + midX.toFixed(1) + " " + ly.toFixed(1) + " L " + ax.toFixed(1) + " " + ay.toFixed(1);
        } else if (co.lineStyle === "curved") {
          var qx = (ax + lx) / 2, qy = Math.min(ay, ly) - Math.max(10, Math.abs(lx - ax) * 0.18);
          dStr = "M " + lx.toFixed(1) + " " + ly.toFixed(1) + " Q " + qx.toFixed(1) + " " + qy.toFixed(1) + " " + ax.toFixed(1) + " " + ay.toFixed(1);
        } else {
          dStr = "M " + lx.toFixed(1) + " " + ly.toFixed(1) + " L " + ax.toFixed(1) + " " + ay.toFixed(1);
        }

        var path = document.createElementNS(SVG_NS, "path");
        path.setAttribute("d", dStr);
        path.setAttribute("fill", "none");
        path.setAttribute("stroke", coColor);
        path.setAttribute("stroke-width", isSel ? "1.45" : Number(co.strokeWidth || 0.95).toFixed(2));
        if (co.dashed || isSel) path.setAttribute("stroke-dasharray", co.dashed ? "3,2" : "3,1.5");
        if (co.arrowHead === "arrow") {
          path.setAttribute("marker-end", _ensureArrowMarker(svg, coColor, "end"));
        }
        path.setAttribute("pointer-events", "none");
        cg.appendChild(path);

        if (co.arrowHead !== "arrow" && co.arrowHead !== "none") {
          var dot = document.createElementNS(SVG_NS, "circle");
          dot.setAttribute("cx", ax.toFixed(1)); dot.setAttribute("cy", ay.toFixed(1));
          dot.setAttribute("r", isSel ? "2.8" : "2.2");
          dot.setAttribute("fill", coColor);
          dot.setAttribute("pointer-events", "none");
          cg.appendChild(dot);
        }

        var txt = document.createElementNS(SVG_NS, "text");
        txt.setAttribute("x", lx.toFixed(1)); txt.setAttribute("y", (ly - 3).toFixed(1));
        txt.setAttribute("text-anchor", lx >= ax ? "start" : "end");
        txt.setAttribute("fill", coColor);
        txt.setAttribute("font-size", coFs.toFixed(1));
        txt.setAttribute("font-weight", isSel ? "700" : "600");
        txt.setAttribute("font-family", "Arial, Helvetica, sans-serif");
        if (co.halo !== false) {
          txt.setAttribute("paint-order", "stroke");
          txt.setAttribute("stroke", "#ffffff");
          txt.setAttribute("stroke-width", "2.8");
          txt.setAttribute("stroke-linejoin", "round");
        }
        if (isSel) txt.setAttribute("text-decoration", "underline");
        txt.style.cursor = "move";
        renderRichSvgText(txt, co.text || "", { x: lx.toFixed(1) });
        cg.appendChild(txt);

        txt.addEventListener("dblclick", function (ev) {
          ev.stopPropagation();
          openRichInlineEditor(crys, svg, txt, { kind: "callout", item: co });
        });
        txt.addEventListener("mousedown", function (ev) {
          if (state.spacePressed) return;
          ev.stopPropagation();
          state.activeFigId = crys.figure_id;
          state.selectedCalloutId = co.id;
          state.selectedAnnotation = { kind: "callout", id: co.id };
          state.selectedTextEl = null;
          state.selectedTextIds = [];
          state.selectedLegendGuideId = null;
          renderEnhancedCallouts(crys, svg);
          renderStudioHandles(crys, svg);
          renderDock();

          var s0 = _clientToSvgPt(svg, ev.clientX, ev.clientY, true);
          if (!s0) return;
          var ox = co.labelX, oy = co.labelY, pushed = false;
          function onMove(mv) {
            var s1 = _clientToSvgPt(svg, mv.clientX, mv.clientY, false);
            if (!s1) return;
            if (!pushed && Math.hypot(s1.x - s0.x, s1.y - s0.y) > 1.2) { pushEditHistory(crys); pushed = true; }
            if (!pushed) return;
            co.labelX = Number((ox + (s1.x - s0.x)).toFixed(2));
            co.labelY = Number((oy + (s1.y - s0.y)).toFixed(2));
            renderEnhancedCallouts(crys, svg);
            renderStudioHandles(crys, svg);
          }
          function onUp() {
            window.removeEventListener("mousemove", onMove);
            window.removeEventListener("mouseup", onUp);
            updateUndoRedoButtons();
            if (pushed) scheduleSaveCanvasEdits(crys);
          }
          window.addEventListener("mousemove", onMove);
          window.addEventListener("mouseup", onUp);
        });

        g.appendChild(cg);
      });
      svg.appendChild(g);
    }

    /* ===== INTERACTIVE SELECTION & RESIZE HANDLES (STRIPPED ON EXPORT!) ===== */
    function _makeHandle(x, y, cursor, onDrag) {
      var r = document.createElementNS(SVG_NS, "rect");
      r.setAttribute("x", (x - 3.6).toFixed(2));
      r.setAttribute("y", (y - 3.6).toFixed(2));
      r.setAttribute("width", "7.2");
      r.setAttribute("height", "7.2");
      r.setAttribute("rx", "1.5");
      r.setAttribute("fill", "#ffffff");
      r.setAttribute("stroke", "#1d4e89");
      r.setAttribute("stroke-width", "1.35");
      r.style.cursor = cursor || "grab";
      r.addEventListener("mousedown", function (ev) {
        ev.stopPropagation();
        ev.preventDefault();
        if (onDrag) onDrag(ev);
      });
      return r;
    }

    function renderStudioHandles(crys, svg) {
      var prev = svg.querySelector("#gloss-studio-handles");
      if (prev) prev.remove();
      if (state.uiMode !== "edit" || !crys || !svg) return;
      var doc = ensureEditDocShape(crys.editDoc);
      var g = document.createElementNS(SVG_NS, "g");
      g.setAttribute("id", "gloss-studio-handles");
      var any = false;

      // 1. Whole-Legend Draggable Selection Frame
      if (state.selectedLegendGuideId && !doc.legend.hidden) {
        var lbb = getLegendWorldBBox(crys, svg);
        if (lbb) {
          var lr = document.createElementNS(SVG_NS, "rect");
          lr.setAttribute("x", (lbb[0] - 4).toFixed(2));
          lr.setAttribute("y", (lbb[1] - 4).toFixed(2));
          lr.setAttribute("width", (lbb[2] - lbb[0] + 8).toFixed(2));
          lr.setAttribute("height", (lbb[3] - lbb[1] + 8).toFixed(2));
          lr.setAttribute("rx", "4");
          lr.setAttribute("fill", "rgba(29,78,137,0.05)");
          lr.setAttribute("stroke", "#1d4e89");
          lr.setAttribute("stroke-width", "1.2");
          lr.setAttribute("stroke-dasharray", "4,2.5");
          lr.style.cursor = "move";
          lr.addEventListener("mousedown", function (ev) {
            ev.stopPropagation();
            ev.preventDefault();
            _startLegendDrag(crys, svg, ev);
          });
          g.appendChild(lr);
          any = true;
        }
      }

      // 2. Selected Annotation Handles (Bracket / Shape / FreeText / Inset / Free Callout Anchor)
      var sa = state.selectedAnnotation;
      if (sa && sa.kind === "bracket") {
        var br = (doc.brackets || []).find(function (x) { return x.id === sa.id; });
        if (br) {
          var t1 = br.style === "flat" ? 0 : Number(br.tipH1 !== undefined ? br.tipH1 : 6);
          var t2 = br.style === "flat" ? 0 : Number(br.tipH2 !== undefined ? br.tipH2 : 6);
          g.appendChild(_makeHandle(br.x1, br.y, "ew-resize", function (ev) {
            _dragCoordHandle(crys, svg, ev, function (dx, dy, orig) { br.x1 = Number((orig.x1 + dx).toFixed(2)); br.y = Number((orig.y + dy).toFixed(2)); }, { x1: br.x1, y: br.y });
          }));
          g.appendChild(_makeHandle(br.x2, br.y, "ew-resize", function (ev) {
            _dragCoordHandle(crys, svg, ev, function (dx, dy, orig) { br.x2 = Number((orig.x2 + dx).toFixed(2)); br.y = Number((orig.y + dy).toFixed(2)); }, { x2: br.x2, y: br.y });
          }));
          if (br.style !== "flat") {
            g.appendChild(_makeHandle(br.x1, br.y + t1, "ns-resize", function (ev) {
              _dragCoordHandle(crys, svg, ev, function (_dx, dy, orig) { br.tipH1 = Math.max(0, Number((orig.t1 + dy).toFixed(2))); }, { t1: t1 });
            }));
            g.appendChild(_makeHandle(br.x2, br.y + t2, "ns-resize", function (ev) {
              _dragCoordHandle(crys, svg, ev, function (_dx, dy, orig) { br.tipH2 = Math.max(0, Number((orig.t2 + dy).toFixed(2))); }, { t2: t2 });
            }));
          }
          any = true;
        }
      } else if (sa && sa.kind === "shape") {
        var sh = (doc.shapes || []).find(function (x) { return x.id === sa.id; });
        if (sh) {
          if (sh.kind === "arrow" || sh.kind === "line") {
            var sx2 = sh.x2 !== undefined ? sh.x2 : (sh.x + (sh.w || 40));
            var sy2 = sh.y2 !== undefined ? sh.y2 : sh.y;
            g.appendChild(_makeHandle(sh.x, sh.y, "move", function (ev) {
              _dragCoordHandle(crys, svg, ev, function (dx, dy, o) { sh.x = Number((o.x + dx).toFixed(2)); sh.y = Number((o.y + dy).toFixed(2)); }, { x: sh.x, y: sh.y });
            }));
            g.appendChild(_makeHandle(sx2, sy2, "move", function (ev) {
              _dragCoordHandle(crys, svg, ev, function (dx, dy, o) { sh.x2 = Number((o.x2 + dx).toFixed(2)); sh.y2 = Number((o.y2 + dy).toFixed(2)); }, { x2: sx2, y2: sy2 });
            }));
          } else {
            var boxR = document.createElementNS(SVG_NS, "rect");
            boxR.setAttribute("x", (sh.x - 1).toFixed(2)); boxR.setAttribute("y", (sh.y - 1).toFixed(2));
            boxR.setAttribute("width", (sh.w + 2).toFixed(2)); boxR.setAttribute("height", (sh.h + 2).toFixed(2));
            boxR.setAttribute("fill", "none"); boxR.setAttribute("stroke", "#1d4e89");
            boxR.setAttribute("stroke-width", "0.9"); boxR.setAttribute("stroke-dasharray", "3,2");
            boxR.setAttribute("pointer-events", "none");
            g.appendChild(boxR);
            g.appendChild(_makeHandle(sh.x + sh.w, sh.y + sh.h, "nwse-resize", function (ev) {
              _dragCoordHandle(crys, svg, ev, function (dx, dy, o) {
                sh.w = Math.max(8, Number((o.w + dx).toFixed(2)));
                sh.h = Math.max(8, Number((o.h + dy).toFixed(2)));
              }, { w: sh.w, h: sh.h });
            }));
            g.appendChild(_makeHandle(sh.x, sh.y, "nwse-resize", function (ev) {
              _dragCoordHandle(crys, svg, ev, function (dx, dy, o) {
                var nw = Math.max(8, o.w - dx), nh = Math.max(8, o.h - dy);
                sh.x = Number((o.x + (o.w - nw)).toFixed(2));
                sh.y = Number((o.y + (o.h - nh)).toFixed(2));
                sh.w = Number(nw.toFixed(2)); sh.h = Number(nh.toFixed(2));
              }, { x: sh.x, y: sh.y, w: sh.w, h: sh.h });
            }));
          }
          any = true;
        }
      } else if (sa && sa.kind === "inset") {
        var ins = (doc.insets || []).find(function (x) { return x.id === sa.id; });
        if (ins && ins.dstBox && ins.srcBox) {
          var swH = Math.max(6, Math.abs(ins.srcBox[2] - ins.srcBox[0]));
          var shH = Math.max(6, Math.abs(ins.srcBox[3] - ins.srcBox[1]));
          var insAspect = swH / shH;
          g.appendChild(_makeHandle(ins.dstBox[2], ins.dstBox[3], "nwse-resize", function (ev) {
            _dragCoordHandle(crys, svg, ev, function (dx, dy, o) {
              var nextW, nextH;
              if (Math.abs(dy) > Math.abs(dx)) {
                nextH = Math.max(24, o.h + dy);
                nextW = Math.max(28, nextH * insAspect);
              } else {
                nextW = Math.max(28, o.w + dx);
                nextH = Math.max(24, nextW / insAspect);
              }
              ins.dstBox[2] = Number((ins.dstBox[0] + nextW).toFixed(2));
              ins.dstBox[3] = Number((ins.dstBox[1] + nextH).toFixed(2));
            }, { w: ins.dstBox[2] - ins.dstBox[0], h: ins.dstBox[3] - ins.dstBox[1] });
          }));
          any = true;
        }
      } else if (sa && sa.kind === "callout") {
        var co = (doc.callouts || []).find(function (x) { return x.id === sa.id; });
        // Free (non-data-mark) callouts allow dragging the pointer anchor too!
        if (co && !co.elementId) {
          g.appendChild(_makeHandle(co.anchorX, co.anchorY, "move", function (ev) {
            _dragCoordHandle(crys, svg, ev, function (dx, dy, o) {
              co.anchorX = Number((o.ax + dx).toFixed(2));
              co.anchorY = Number((o.ay + dy).toFixed(2));
            }, { ax: co.anchorX, ay: co.anchorY });
          }));
          any = true;
        }
      } else if (sa && sa.kind === "freetext") {
        var ftNode = svg.querySelector('[data-studio-freetext="' + sa.id + '"]');
        if (ftNode && ftNode.getBBox) {
          try {
            var fbb = ftNode.getBBox();
            var fr = document.createElementNS(SVG_NS, "rect");
            fr.setAttribute("x", (fbb.x - 3).toFixed(2)); fr.setAttribute("y", (fbb.y - 2).toFixed(2));
            fr.setAttribute("width", (fbb.width + 6).toFixed(2)); fr.setAttribute("height", (fbb.height + 4).toFixed(2));
            fr.setAttribute("rx", "3"); fr.setAttribute("fill", "none");
            fr.setAttribute("stroke", "#1d4e89"); fr.setAttribute("stroke-width", "1");
            fr.setAttribute("stroke-dasharray", "3,2"); fr.setAttribute("pointer-events", "none");
            g.appendChild(fr);
            any = true;
          } catch (e) {}
        }
      }

      if (any) svg.appendChild(g);
    }

    function _dragCoordHandle(crys, svg, downEv, updateFn, origVals) {
      var s0 = _clientToSvgPt(svg, downEv.clientX, downEv.clientY, true);
      if (!s0) return;
      var pushed = false;
      function onMove(mv) {
        var s1 = _clientToSvgPt(svg, mv.clientX, mv.clientY, false);
        if (!s1) return;
        var dx = s1.x - s0.x, dy = s1.y - s0.y;
        if (!pushed && Math.hypot(dx, dy) > 1.0) { pushEditHistory(crys); pushed = true; }
        if (!pushed) return;
        updateFn(dx, dy, origVals);
        applyEditDocToSvg(crys, svg);
      }
      function onUp() {
        window.removeEventListener("mousemove", onMove);
        window.removeEventListener("mouseup", onUp);
        updateUndoRedoButtons();
        if (pushed) { scheduleSaveCanvasEdits(crys); renderDock(); }
      }
      window.addEventListener("mousemove", onMove);
      window.addEventListener("mouseup", onUp);
    }

    function _wireAnnotationSelectAndDrag(crys, svg, groupEl, kind, item) {
      groupEl.addEventListener("mousedown", function (ev) {
        if (ev.button !== 0 || state.spacePressed) return;
        ev.stopPropagation();
        state.activeFigId = crys.figure_id;
        state.selectedAnnotation = { kind: kind, id: item.id };
        state.selectedTextEl = null;
        state.selectedTextIds = [];
        state.selectedCalloutId = null;
        state.selectedLegendGuideId = null;
        if (state.uiMode === "edit") { state.dockOpen = true; state.dockTab = "studio"; }
        renderStudioHandles(crys, svg);
        renderDock();

        var s0 = _clientToSvgPt(svg, ev.clientX, ev.clientY, true);
        if (!s0) return;
        var snap = cloneJson(item);
        var pushed = false;
        function onMove(mv) {
          var s1 = _clientToSvgPt(svg, mv.clientX, mv.clientY, false);
          if (!s1) return;
          var dx = s1.x - s0.x, dy = s1.y - s0.y;
          if (!pushed && Math.hypot(dx, dy) > 1.2) { pushEditHistory(crys); pushed = true; }
          if (!pushed) return;
          if (kind === "bracket") {
            item.x1 = Number((snap.x1 + dx).toFixed(2));
            item.x2 = Number((snap.x2 + dx).toFixed(2));
            item.y = Number((snap.y + dy).toFixed(2));
          } else if (kind === "shape") {
            item.x = Number((snap.x + dx).toFixed(2));
            item.y = Number((snap.y + dy).toFixed(2));
            if (snap.x2 !== undefined) item.x2 = Number((snap.x2 + dx).toFixed(2));
            if (snap.y2 !== undefined) item.y2 = Number((snap.y2 + dy).toFixed(2));
          } else if (kind === "freetext") {
            item.x = Number((snap.x + dx).toFixed(2));
            item.y = Number((snap.y + dy).toFixed(2));
          }
          applyEditDocToSvg(crys, svg);
        }
        function onUp() {
          window.removeEventListener("mousemove", onMove);
          window.removeEventListener("mouseup", onUp);
          updateUndoRedoButtons();
          if (pushed) { scheduleSaveCanvasEdits(crys); renderDock(); }
        }
        window.addEventListener("mousemove", onMove);
        window.addEventListener("mouseup", onUp);
      });
    }

    function _wireInsetDrag(crys, svg, ig, ins) {
      ig.addEventListener("mousedown", function (ev) {
        if (ev.button !== 0 || state.spacePressed) return;
        ev.stopPropagation();
        var part = ev.target && ev.target.getAttribute ? ev.target.getAttribute("data-inset-part") : "dst";
        state.activeFigId = crys.figure_id;
        state.selectedAnnotation = { kind: "inset", id: ins.id };
        state.selectedTextEl = null; state.selectedTextIds = []; state.selectedCalloutId = null; state.selectedLegendGuideId = null;
        if (state.uiMode === "edit") { state.dockOpen = true; state.dockTab = "studio"; }
        renderStudioHandles(crys, svg);
        renderDock();

        var s0 = _clientToSvgPt(svg, ev.clientX, ev.clientY, true);
        if (!s0) return;
        var origBox = (part === "src" ? ins.srcBox : ins.dstBox).slice();
        var pushed = false;
        function onMove(mv) {
          var s1 = _clientToSvgPt(svg, mv.clientX, mv.clientY, false);
          if (!s1) return;
          var dx = s1.x - s0.x, dy = s1.y - s0.y;
          if (!pushed && Math.hypot(dx, dy) > 1.2) { pushEditHistory(crys); pushed = true; }
          if (!pushed) return;
          var tgt = part === "src" ? ins.srcBox : ins.dstBox;
          tgt[0] = Number((origBox[0] + dx).toFixed(2));
          tgt[1] = Number((origBox[1] + dy).toFixed(2));
          tgt[2] = Number((origBox[2] + dx).toFixed(2));
          tgt[3] = Number((origBox[3] + dy).toFixed(2));
          applyEditDocToSvg(crys, svg);
        }
        function onUp() {
          window.removeEventListener("mousemove", onMove);
          window.removeEventListener("mouseup", onUp);
          updateUndoRedoButtons();
          if (pushed) { scheduleSaveCanvasEdits(crys); renderDock(); }
        }
        window.addEventListener("mousemove", onMove);
        window.addEventListener("mouseup", onUp);
      });
    }

    function _startLegendDrag(crys, svg, downEv) {
      var doc = ensureEditDocShape(crys.editDoc);
      var s0 = _clientToSvgPt(svg, downEv.clientX, downEv.clientY, true);
      if (!s0) return;
      var ox = Number(doc.legend.dx || 0), oy = Number(doc.legend.dy || 0);
      var pushed = false;
      function onMove(mv) {
        var s1 = _clientToSvgPt(svg, mv.clientX, mv.clientY, false);
        if (!s1) return;
        var dx = s1.x - s0.x, dy = s1.y - s0.y;
        if (!pushed && Math.hypot(dx, dy) > 1.2) { pushEditHistory(crys); pushed = true; }
        if (!pushed) return;
        doc.legend.dx = Number((ox + dx).toFixed(2));
        doc.legend.dy = Number((oy + dy).toFixed(2));
        applyEditDocToSvg(crys, svg);
      }
      function onUp() {
        window.removeEventListener("mousemove", onMove);
        window.removeEventListener("mouseup", onUp);
        updateUndoRedoButtons();
        if (pushed) { scheduleSaveCanvasEdits(crys); renderDock(); }
      }
      window.addEventListener("mousemove", onMove);
      window.addEventListener("mouseup", onUp);
    }

    /* ===== RICH MULTILINE INLINE EDITOR (TEXT / CALLOUT / BRACKET / FREETEXT) ===== */
    var _richCtx = null;
    function openRichInlineEditor(crys, svg, node, ctx) {
      var box = document.getElementById("inline-editor");
      var ta = document.getElementById("inline-editor-input");
      if (!box || !ta) return;
      var rect = node.getBoundingClientRect ? node.getBoundingClientRect() : { left: 200, top: 140, width: 220 };
      _richCtx = Object.assign({ crys: crys, svg: svg }, ctx);
      if (ctx.kind === "text") {
        ta.value = (crys.editDoc.textOverrides && crys.editDoc.textOverrides[ctx.eid] !== undefined)
          ? crys.editDoc.textOverrides[ctx.eid]
          : (node.getAttribute("data-orig-txt") || node.textContent || "");
      } else if (ctx.kind === "bracket" && ctx.item) {
        ta.value = ctx.item.label || "";
      } else if (ctx.item) {
        ta.value = ctx.item.text || "";
      }
      var boxW = Math.max(290, Math.min(460, Math.round(rect.width + 80)));
      box.style.width = boxW + "px";
      box.style.display = "flex";
      box.style.left = Math.max(12, Math.min(window.innerWidth - boxW - 24, rect.left)) + "px";
      box.style.top = Math.max(54, Math.min(window.innerHeight - 150, rect.top - 56)) + "px";
      ta.focus();
      ta.select();
    }

    function commitRichInlineEditor(commit) {
      var box = document.getElementById("inline-editor");
      var ta = document.getElementById("inline-editor-input");
      if (!box) return false;
      if (!_richCtx) return false;
      var ctx = _richCtx;
      _richCtx = null;
      box.style.display = "none";
      if (commit && ta) {
        pushEditHistory(ctx.crys);
        var val = ta.value;
        if (ctx.kind === "text") {
          ctx.crys.editDoc.textOverrides[ctx.eid] = val;
        } else if (ctx.kind === "bracket" && ctx.item) {
          ctx.item.label = val;
        } else if (ctx.item) {
          ctx.item.text = val;
        }
        applyEditDocToSvg(ctx.crys, ctx.svg);
        renderSvgOverlays(ctx.crys, ctx.svg);
        updateUndoRedoButtons();
        scheduleSaveCanvasEdits(ctx.crys);
        renderTopbar();
        renderDock();
      }
      return true;
    }

    function applyRichFormatWrap(tokenPrefix, tokenSuffix) {
      var ta = document.getElementById("inline-editor-input");
      if (!ta) return;
      var s = ta.selectionStart || 0, e = ta.selectionEnd || 0;
      var v = ta.value || "";
      if (tokenSuffix) {
        var sel = v.slice(s, e) || "x";
        ta.value = v.slice(0, s) + tokenPrefix + sel + tokenSuffix + v.slice(e);
        ta.selectionStart = s + tokenPrefix.length;
        ta.selectionEnd = s + tokenPrefix.length + sel.length;
      } else {
        ta.value = v.slice(0, s) + tokenPrefix + v.slice(e);
        ta.selectionStart = ta.selectionEnd = s + tokenPrefix.length;
      }
      ta.focus();
    }

    /* ===== INTERACTIVE EDIT-MODE STAGE TOOLS (T / S / R / Z / C / LEGEND / TICK / MARQUEE) ===== */
    function _makeId(prefix) {
      return prefix + "-" + Date.now().toString(36).slice(-5) + Math.random().toString(36).slice(2, 4);
    }

    function _refreshCrystalVisuals(crys, svg, needDenseReload) {
      if (!crys) return;
      if (needDenseReload && svg && svg.__glossDense) {
        renderStage();
        return;
      }
      if (svg) {
        applyEditDocToSvg(crys, svg);
        renderSvgOverlays(crys, svg);
      }
    }

    function setEditTool(toolName, opts) {
      var o = opts || {};
      state.editTool = toolName || "select";
      if (o.shapeKind) state.shapeKind = o.shapeKind;
      state.calloutTool = (state.editTool === "callout");
      if (state.editTool !== "select") {
        state.panTool = false;
        state.brushTool = false;
        state.commentTool = false;
      }
      var vp = document.getElementById("stage-viewport");
      if (vp) {
        vp.classList.toggle("tool-draw", state.editTool === "bracket" || state.editTool === "shape" || state.editTool === "inset");
        vp.classList.toggle("tool-text", state.editTool === "text");
      }
      syncStudioToolbar();
      if (typeof updateStageToolButtons === "function") updateStageToolButtons();
    }

    function syncStudioToolbar() {
      var bar = document.getElementById("studio-edit-toolbar");
      if (!bar) return;
      bar.querySelectorAll("[data-st-tool]").forEach(function (b) {
        var t = b.getAttribute("data-st-tool");
        var sk = b.getAttribute("data-st-shape") || "";
        var act = (t === state.editTool) && (!sk || sk === state.shapeKind);
        b.classList.toggle("active", act);
        b.setAttribute("aria-pressed", String(act));
      });
    }

    function _startRubberBandDraw(crys, svg, downEv, kind) {
      var s0 = _clientToSvgPt(svg, downEv.clientX, downEv.clientY, true);
      if (!s0) return;
      var preview = document.createElementNS(SVG_NS, "g");
      preview.setAttribute("id", "gloss-studio-draw-preview");
      preview.setAttribute("pointer-events", "none");
      svg.appendChild(preview);
      var s1 = { x: s0.x, y: s0.y };

      function drawPreview() {
        preview.innerHTML = "";
        var x0 = Math.min(s0.x, s1.x), y0 = Math.min(s0.y, s1.y);
        var w = Math.abs(s1.x - s0.x), h = Math.abs(s1.y - s0.y);
        if (kind === "bracket") {
          var by = Math.min(s0.y, s1.y);
          var p = document.createElementNS(SVG_NS, "path");
          p.setAttribute("d", "M " + x0.toFixed(1) + " " + (by + 6).toFixed(1) + " L " + x0.toFixed(1) + " " + by.toFixed(1) + " L " + (x0 + w).toFixed(1) + " " + by.toFixed(1) + " L " + (x0 + w).toFixed(1) + " " + (by + 6).toFixed(1));
          p.setAttribute("fill", "none"); p.setAttribute("stroke", "#1d4e89"); p.setAttribute("stroke-width", "1.3");
          preview.appendChild(p);
        } else if (kind === "shape" && (state.shapeKind === "arrow" || state.shapeKind === "line")) {
          var ln = document.createElementNS(SVG_NS, "line");
          ln.setAttribute("x1", s0.x.toFixed(1)); ln.setAttribute("y1", s0.y.toFixed(1));
          ln.setAttribute("x2", s1.x.toFixed(1)); ln.setAttribute("y2", s1.y.toFixed(1));
          ln.setAttribute("stroke", "#1d4e89"); ln.setAttribute("stroke-width", "1.4");
          if (state.shapeKind === "arrow") ln.setAttribute("marker-end", _ensureArrowMarker(svg, "#1d4e89", "end"));
          preview.appendChild(ln);
        } else if (kind === "shape" && state.shapeKind === "ellipse") {
          var el = document.createElementNS(SVG_NS, "ellipse");
          el.setAttribute("cx", (x0 + w / 2).toFixed(1)); el.setAttribute("cy", (y0 + h / 2).toFixed(1));
          el.setAttribute("rx", Math.max(2, w / 2).toFixed(1)); el.setAttribute("ry", Math.max(2, h / 2).toFixed(1));
          el.setAttribute("fill", "rgba(29,78,137,0.10)"); el.setAttribute("stroke", "#1d4e89"); el.setAttribute("stroke-dasharray", "3,2");
          preview.appendChild(el);
        } else {
          var rc = document.createElementNS(SVG_NS, "rect");
          rc.setAttribute("x", x0.toFixed(1)); rc.setAttribute("y", y0.toFixed(1));
          rc.setAttribute("width", Math.max(2, w).toFixed(1)); rc.setAttribute("height", Math.max(2, h).toFixed(1));
          rc.setAttribute("fill", kind === "inset" ? "rgba(29,78,137,0.08)" : "rgba(29,78,137,0.12)");
          rc.setAttribute("stroke", "#1d4e89"); rc.setAttribute("stroke-dasharray", "3,2");
          preview.appendChild(rc);
        }
      }

      function onMove(mv) {
        var pt = _clientToSvgPt(svg, mv.clientX, mv.clientY, false);
        if (!pt) return;
        s1 = { x: pt.x, y: pt.y };
        drawPreview();
      }
      function onUp() {
        window.removeEventListener("mousemove", onMove);
        window.removeEventListener("mouseup", onUp);
        preview.remove();
        var dist = Math.hypot(s1.x - s0.x, s1.y - s0.y);
        if (dist < 6) {
          if (kind === "bracket") {
            s1 = { x: s0.x + 54, y: s0.y };
          } else {
            return;
          }
        }
        var doc = ensureEditDocShape(crys.editDoc);
        pushEditHistory(crys);
        var x0 = Math.min(s0.x, s1.x), y0 = Math.min(s0.y, s1.y);
        var x1 = Math.max(s0.x, s1.x), y1 = Math.max(s0.y, s1.y);
        var w = Math.max(10, x1 - x0), h = Math.max(10, y1 - y0);

        if (kind === "bracket") {
          var br = {
            id: _makeId("BR"),
            x1: Number(x0.toFixed(2)),
            x2: Number(x1.toFixed(2)),
            y: Number(y0.toFixed(2)),
            tipH1: 6,
            tipH2: 6,
            label: "***",
            color: "#131822",
            strokeWidth: 1.0,
            fontSize: 9.0,
            style: "square",
            dashed: false,
          };
          doc.brackets.push(br);
          state.selectedAnnotation = { kind: "bracket", id: br.id };
          showToast("已添加显著性括号（拖动端柄调宽/脚长，双击改 P 值）");
        } else if (kind === "shape") {
          var sk = state.shapeKind || "rect";
          var sh = {
            id: _makeId("SH"),
            kind: sk,
            x: Number((sk === "arrow" || sk === "line" ? s0.x : x0).toFixed(2)),
            y: Number((sk === "arrow" || sk === "line" ? s0.y : y0).toFixed(2)),
            w: Number(w.toFixed(2)),
            h: Number(h.toFixed(2)),
            x2: Number(s1.x.toFixed(2)),
            y2: Number(s1.y.toFixed(2)),
            fill: sk === "band" ? "#1d4e89" : "#1d4e89",
            fillOpacity: sk === "band" ? 0.14 : 0.08,
            stroke: "#1d4e89",
            strokeWidth: 1.2,
            dashed: sk === "line",
            rx: sk === "rect" ? 3 : 0,
            arrowEnd: sk === "arrow",
            arrowStart: false,
            label: "",
          };
          doc.shapes.push(sh);
          state.selectedAnnotation = { kind: "shape", id: sh.id };
          showToast("已添加高亮标注图形（拖动角柄缩放，右侧可改颜色与透明度）");
        } else if (kind === "inset") {
          var panels = (crys.assetMap && crys.assetMap.ir && crys.assetMap.ir.panels) || [];
          var pbb = (panels[0] && panels[0].bbox_pt) || [16, 16, crys.widthPt - 16, crys.heightPt - 16];
          var safeW = Math.max(8, w), safeH = Math.max(8, h);
          var maxZ = Math.min(((pbb[2] - pbb[0]) * 0.44) / safeW, ((pbb[3] - pbb[1]) * 0.44) / safeH);
          var z = Math.max(1.25, Math.min(2.2, maxZ));
          var iw = safeW * z;
          var ih = safeH * z;
          var goLeft = (x0 + w / 2) > (pbb[0] + pbb[2]) / 2;
          var ix0 = goLeft ? (pbb[0] + 8) : (pbb[2] - iw - 8);
          var iy0 = pbb[1] + 8;
          var ins = {
            id: _makeId("IN"),
            panelId: (panels[0] && panels[0].panel_id) || "P1",
            srcBox: [Number(x0.toFixed(2)), Number(y0.toFixed(2)), Number(x1.toFixed(2)), Number(y1.toFixed(2))],
            dstBox: [Number(ix0.toFixed(2)), Number(iy0.toFixed(2)), Number((ix0 + iw).toFixed(2)), Number((iy0 + ih).toFixed(2))],
            borderColor: "#334155",
            showConnectors: true,
          };
          doc.insets.push(ins);
          state.selectedAnnotation = { kind: "inset", id: ins.id };
          showToast("已创建矢量局部放大插图（可自由拖动放大框或源选框）");
        } else if (kind === "free_callout") {
          var co = {
            id: _makeId("CO"),
            elementId: null,
            anchorX: Number(s0.x.toFixed(2)),
            anchorY: Number(s0.y.toFixed(2)),
            labelX: Number(s1.x.toFixed(2)),
            labelY: Number(s1.y.toFixed(2)),
            text: "标注说明",
            color: "#131822",
            fontSize: 8.8,
            lineStyle: "straight",
            arrowHead: "arrow",
            halo: true,
          };
          doc.callouts.push(co);
          state.selectedCalloutId = co.id;
          state.selectedAnnotation = { kind: "callout", id: co.id };
          showToast("已添加箭头引线标注（双击改字，拖动两端微调）");
        }

        state.selectedTextEl = null;
        state.selectedTextIds = [];
        state.selectedLegendGuideId = null;
        setEditTool("select");
        if (state.uiMode === "edit") { state.dockOpen = true; state.dockTab = "studio"; }
        applyEditDocToSvg(crys, svg);
        renderSvgOverlays(crys, svg);
        updateUndoRedoButtons();
        scheduleSaveCanvasEdits(crys);
        renderDock();
      }
      window.addEventListener("mousemove", onMove);
      window.addEventListener("mouseup", onUp);
    }

    function _startVectorTextMarquee(crys, boardEl, svg, ev) {
      var hostRect = boardEl.getBoundingClientRect();
      var sx = ev.clientX - hostRect.left, sy = ev.clientY - hostRect.top;
      var rectEl = document.createElement("div");
      rectEl.className = "brush-rect";
      boardEl.appendChild(rectEl);
      var curX = sx, curY = sy;
      function onMove(mv) {
        curX = Math.max(0, Math.min(hostRect.width, mv.clientX - hostRect.left));
        curY = Math.max(0, Math.min(hostRect.height, mv.clientY - hostRect.top));
        rectEl.style.left = Math.min(sx, curX) + "px";
        rectEl.style.top = Math.min(sy, curY) + "px";
        rectEl.style.width = Math.abs(curX - sx) + "px";
        rectEl.style.height = Math.abs(curY - sy) + "px";
      }
      function onUp() {
        window.removeEventListener("mousemove", onMove);
        window.removeEventListener("mouseup", onUp);
        rectEl.remove();
        if (Math.hypot(curX - sx, curY - sy) < 6) {
          if (typeof clearSelection === "function") clearSelection();
          return;
        }
        var p0 = _clientToSvgPt(svg, hostRect.left + Math.min(sx, curX), hostRect.top + Math.min(sy, curY), true);
        var p1 = _clientToSvgPt(svg, hostRect.left + Math.max(sx, curX), hostRect.top + Math.max(sy, curY), false);
        if (!p0 || !p1) return;
        var hitIds = [];
        Object.keys(crys.elMeta || {}).forEach(function (eid) {
          var em = crys.elMeta[eid];
          if (!em || em.tag !== "text" || em.is_halo_clone || em.edit_policy === "geometry_locked" || em.semantic_role === "axis_tick") return;
          if (crys.editDoc.textStyles && crys.editDoc.textStyles[eid] && crys.editDoc.textStyles[eid].hidden) return;
          var node = svg.querySelector('[data-gloss-el="' + eid + '"]');
          if (!node || !node.getBBox) return;
          try {
            var bb = node.getBBox();
            var off = (crys.editDoc.textOffsets && crys.editDoc.textOffsets[eid]) || { dx: 0, dy: 0 };
            var cx = bb.x + bb.width / 2 + off.dx, cy = bb.y + bb.height / 2 + off.dy;
            if (cx >= p0.x && cx <= p1.x && cy >= p0.y && cy <= p1.y) hitIds.push(eid);
          } catch (e) {}
        });
        if (hitIds.length) {
          state.activeFigId = crys.figure_id;
          state.selectedTextIds = hitIds;
          state.selectedTextEl = { figId: crys.figure_id, elementId: hitIds[0] };
          state.selectedAnnotation = null;
          state.selectedLegendGuideId = null;
          state.dockOpen = true;
          state.dockTab = "studio";
          renderSvgOverlays(crys, svg);
          renderDock();
          showToast("框选选中 " + hitIds.length + " 个可编辑标签（可批量移动、改字号或对齐分布）");
        } else if (typeof clearSelection === "function") {
          clearSelection();
        }
      }
      window.addEventListener("mousemove", onMove);
      window.addEventListener("mouseup", onUp);
    }

    function handleStageMouseDown(crys, boardEl, svg, ev) {
      if (state.uiMode !== "edit" || ev.button !== 0 || state.spacePressed || state.commentTool || state.brushTool) return false;
      if (ev.target && ev.target.closest && ev.target.closest("#gloss-studio-handles,#gloss-studio-brackets,#gloss-studio-shapes,#gloss-studio-freetexts,#gloss-studio-insets,#gloss-user-callouts,[data-comment-pin]")) {
        return false;
      }

      // 1. Free Rich Text tool (T)
      if (state.editTool === "text") {
        ev.stopPropagation(); ev.preventDefault();
        var pt = _clientToSvgPt(svg, ev.clientX, ev.clientY, true);
        if (!pt) return true;
        var doc = ensureEditDocShape(crys.editDoc);
        pushEditHistory(crys);
        var ft = {
          id: _makeId("FT"),
          x: Number(pt.x.toFixed(2)),
          y: Number(pt.y.toFixed(2)),
          text: "*n* = 36",
          fontSize: 9.5,
          fontWeight: "600",
          fontStyle: "normal",
          fontFamily: "Arial, Helvetica, sans-serif",
          fill: "#131822",
          bgFill: "none",
          bgOpacity: 0.9,
          borderColor: "none",
          rotation: 0,
          textAnchor: "start",
          halo: true,
        };
        doc.freeTexts.push(ft);
        state.selectedAnnotation = { kind: "freetext", id: ft.id };
        state.selectedTextEl = null; state.selectedTextIds = []; state.selectedLegendGuideId = null;
        setEditTool("select");
        state.dockOpen = true; state.dockTab = "studio";
        applyEditDocToSvg(crys, svg);
        updateUndoRedoButtons();
        scheduleSaveCanvasEdits(crys);
        renderDock();
        var mounted = svg.querySelector('[data-studio-freetext="' + ft.id + '"] text');
        if (mounted) openRichInlineEditor(crys, svg, mounted, { kind: "freetext", item: ft });
        return true;
      }

      // 2. Drawing tools: Significance Bracket (S), Highlight Shape (R), Inset Zoom (Z)
      if (state.editTool === "bracket" || state.editTool === "shape" || state.editTool === "inset") {
        ev.stopPropagation(); ev.preventDefault();
        _startRubberBandDraw(crys, svg, ev, state.editTool);
        return true;
      }

      // 3. Callout tool on blank space -> free pointer arrow
      if (state.editTool === "callout") {
        var hitNode = ev.target && ev.target.closest ? ev.target.closest("[data-gloss-el]") : null;
        var hitEm = hitNode ? crys.elMeta[hitNode.getAttribute("data-gloss-el")] : null;
        if (!hitEm || hitEm.semantic_role !== "data_mark") {
          ev.stopPropagation(); ev.preventDefault();
          _startRubberBandDraw(crys, svg, ev, "free_callout");
          return true;
        }
        return false; // Let stage.js addLockedCallout handle locked data_mark click!
      }

      // 4. Whole-Legend direct drag when Legend tool active OR clicking any guide_key / legend area in Edit Mode
      var guideLids = extractGuideLeaves(crys);
      var hitLeafG = ev.target && ev.target.closest ? ev.target.closest("g[data-gloss-leaf]") : null;
      var hitLid = hitLeafG ? hitLeafG.getAttribute("data-gloss-leaf") : null;
      var isLegendHit = hitLid && guideLids.indexOf(hitLid) >= 0;
      if (state.editTool === "legend" || (isLegendHit && !(ev.target.tagName && ev.target.tagName.toLowerCase() === "text" && ev.detail >= 2))) {
        var elNd = ev.target && ev.target.closest ? ev.target.closest("[data-gloss-el]") : null;
        var elEm = elNd ? crys.elMeta[elNd.getAttribute("data-gloss-el")] : null;
        // Clicking legend swatch/frame or using Legend tool grabs whole legend cleanly (double-click text still edits label!)
        if (state.editTool === "legend" || (isLegendHit && (!elEm || elEm.tag !== "text"))) {
          ev.stopPropagation(); ev.preventDefault();
          state.activeFigId = crys.figure_id;
          state.selectedLegendGuideId = "__all__";
          state.selectedTextEl = null; state.selectedTextIds = []; state.selectedAnnotation = null; state.selectedCalloutId = null;
          state.dockOpen = true; state.dockTab = "studio";
          renderStudioHandles(crys, svg);
          renderDock();
          _startLegendDrag(crys, svg, ev);
          return true;
        }
      }

      // 5. Clicking locked `axis_tick` text in Edit Mode -> select for STYLE-ONLY editing (font/size/color/rotation)!
      var tickNode = ev.target && ev.target.closest ? ev.target.closest("text[data-gloss-el]") : null;
      if (tickNode) {
        var tickEid = tickNode.getAttribute("data-gloss-el");
        var tickEm = crys.elMeta[tickEid];
        if (tickEm && (tickEm.semantic_role === "axis_tick" || tickEm.edit_policy === "geometry_locked")) {
          ev.stopPropagation();
          state.activeFigId = crys.figure_id;
          state.selectedTextEl = { figId: crys.figure_id, elementId: tickEid };
          state.selectedTextIds = [tickEid];
          state.selectedAnnotation = null;
          state.selectedLegendGuideId = null;
          state.dockOpen = true;
          state.dockTab = "studio";
          renderSvgOverlays(crys, svg);
          renderDock();
          showToast("刻度数值与位置已物理锁死 · 右侧可调字号、字体、颜色与旋转角度");
          return true;
        }
      }

      // 6. Dragging on blank space in Edit Mode -> Vector Text Marquee Multi-Select!
      var anyEl = ev.target && ev.target.closest ? ev.target.closest("[data-gloss-el]") : null;
      if (!anyEl && !ev.target.closest("[data-leader-hit]") && !ev.shiftKey && state.editTool === "select" && state.zoom <= 1.01) {
        ev.stopPropagation(); ev.preventDefault();
        _startVectorTextMarquee(crys, boardEl, svg, ev);
        return true;
      }

      return false;
    }

    function duplicateSelected(crys, svg) {
      if (!crys || !state.selectedAnnotation) return false;
      var doc = ensureEditDocShape(crys.editDoc);
      var sa = state.selectedAnnotation;
      var map = { bracket: doc.brackets, shape: doc.shapes, freetext: doc.freeTexts, callout: doc.callouts };
      var arr = map[sa.kind];
      if (!arr) return false;
      var src = arr.find(function (x) { return x.id === sa.id; });
      if (!src) return false;
      pushEditHistory(crys);
      var cp = cloneJson(src);
      cp.id = _makeId(sa.kind.slice(0, 2).toUpperCase());
      if (sa.kind === "bracket") { cp.y = Number((cp.y - 14).toFixed(2)); }
      else if (sa.kind === "shape") { cp.x += 12; cp.y += 12; if (cp.x2 !== undefined) cp.x2 += 12; if (cp.y2 !== undefined) cp.y2 += 12; }
      else if (sa.kind === "freetext") { cp.x += 12; cp.y += 14; }
      else if (sa.kind === "callout") { cp.elementId = null; cp.anchorX += 12; cp.anchorY += 12; cp.labelX += 12; cp.labelY += 12; }
      arr.push(cp);
      state.selectedAnnotation = { kind: sa.kind, id: cp.id };
      if (sa.kind === "callout") state.selectedCalloutId = cp.id;
      applyEditDocToSvg(crys, svg);
      updateUndoRedoButtons();
      scheduleSaveCanvasEdits(crys);
      renderDock();
      showToast("已复制选中标注（⌘D）");
      return true;
    }

    function deleteSelectedAnnotation(crys, svg) {
      if (!crys || !state.selectedAnnotation) return false;
      var doc = ensureEditDocShape(crys.editDoc);
      var sa = state.selectedAnnotation;
      pushEditHistory(crys);
      if (sa.kind === "bracket") doc.brackets = doc.brackets.filter(function (x) { return x.id !== sa.id; });
      else if (sa.kind === "shape") doc.shapes = doc.shapes.filter(function (x) { return x.id !== sa.id; });
      else if (sa.kind === "freetext") doc.freeTexts = doc.freeTexts.filter(function (x) { return x.id !== sa.id; });
      else if (sa.kind === "inset") doc.insets = doc.insets.filter(function (x) { return x.id !== sa.id; });
      else if (sa.kind === "callout") { doc.callouts = doc.callouts.filter(function (x) { return x.id !== sa.id; }); state.selectedCalloutId = null; }
      state.selectedAnnotation = null;
      applyEditDocToSvg(crys, svg);
      updateUndoRedoButtons();
      scheduleSaveCanvasEdits(crys);
      renderDock();
      showToast("已删除选中标注（⌘Z 可撤销）");
      return true;
    }

    function nudgeSelectedStudioItem(crys, svg, dx, dy) {
      if (!crys || !svg) return false;
      var doc = ensureEditDocShape(crys.editDoc);
      if (state.selectedLegendGuideId) {
        pushEditHistory(crys);
        doc.legend.dx = Number(((doc.legend.dx || 0) + dx).toFixed(2));
        doc.legend.dy = Number(((doc.legend.dy || 0) + dy).toFixed(2));
        applyEditDocToSvg(crys, svg);
        updateUndoRedoButtons();
        scheduleSaveCanvasEdits(crys);
        return true;
      }
      var sa = state.selectedAnnotation;
      if (!sa) return false;
      var list = sa.kind === "bracket" ? doc.brackets : (sa.kind === "shape" ? doc.shapes : (sa.kind === "freetext" ? doc.freeTexts : (sa.kind === "inset" ? doc.insets : doc.callouts)));
      var item = (list || []).find(function (x) { return x.id === sa.id; });
      if (!item) return false;
      pushEditHistory(crys);
      if (sa.kind === "bracket") { item.x1 += dx; item.x2 += dx; item.y += dy; }
      else if (sa.kind === "shape") { item.x += dx; item.y += dy; if (item.x2 !== undefined) item.x2 += dx; if (item.y2 !== undefined) item.y2 += dy; }
      else if (sa.kind === "freetext") { item.x += dx; item.y += dy; }
      else if (sa.kind === "inset") { item.dstBox[0] += dx; item.dstBox[2] += dx; item.dstBox[1] += dy; item.dstBox[3] += dy; }
      else if (sa.kind === "callout") { item.labelX += dx; item.labelY += dy; }
      applyEditDocToSvg(crys, svg);
      updateUndoRedoButtons();
      scheduleSaveCanvasEdits(crys);
      return true;
    }

    /* ===== RIGHT DOCK PUBLICATION STUDIO UI (`renderStudioDock`) ===== */
    function _makeCollapsibleSection(key, titleHtml, badgeHtml, isFocus) {
      var sec = document.createElement("div");
      sec.className = "st-card" + (isFocus ? " is-focus" : "") + (_collapsedSections[key] ? " collapsed" : "");
      sec.innerHTML =
        '<div class="st-card-hdr" data-st-toggle="' + escHtml(key) + '">' +
          '<span class="st-card-title">' + titleHtml + "</span>" +
          (badgeHtml || "") +
        "</div>" +
        '<div class="st-card-body"></div>';
      var heading = sec.querySelector("[data-st-toggle]");
      var toggle = document.createElement("button");
      toggle.type = "button";
      toggle.className = "st-expand";
      toggle.setAttribute("aria-label", heading.firstElementChild.textContent);
      toggle.setAttribute("aria-expanded", String(!_collapsedSections[key]));
      toggle.innerHTML = ico("chevDown");
      heading.appendChild(toggle);
      heading.addEventListener("click", function (ev) {
        if (ev.target.closest("button") && !toggle.contains(ev.target)) return;
        _collapsedSections[key] = !_collapsedSections[key];
        sec.classList.toggle("collapsed", _collapsedSections[key]);
        toggle.setAttribute("aria-expanded", String(!_collapsedSections[key]));
      });
      return { root: sec, body: sec.querySelector(".st-card-body") };
    }

    function _commitStudioMutation(crys, fn, opts) {
      var o = opts || {};
      pushEditHistory(crys);
      var doc = ensureEditDocShape(crys.editDoc);
      crys.editDoc = doc;
      fn(doc);
      var svg = _svgMountCache[crys.figure_id];
      _refreshCrystalVisuals(crys, svg, Boolean(o.denseRefresh));
      updateUndoRedoButtons();
      scheduleSaveCanvasEdits(crys);
      if (o.rerenderTop) renderTopbar();
      if (o.rerenderDock !== false) renderDock();
    }

    function renderStudioDock(container, crys) {
      if (!crys || !container) return;
      var doc = ensureEditDocShape(crys.editDoc);
      crys.editDoc = doc;
      var svg = _svgMountCache[crys.figure_id] || null;

      // Top Data-Rail status & quick action strip
      var hdrBar = document.createElement("div");
      hdrBar.className = "st-row wrap";
      hdrBar.innerHTML =
        '<span class="studio-rail-pill">' + ico("shield", "sm") + "数据坐标已锁定</span>" +
        '<div style="display:flex;gap:4px;">' +
          '<button class="btn sm" id="btn-st-deov" type="button" title="自动拉开重叠的数据标签">' + ico("sparkle", "sm") + "自动避让</button>" +
          '<button class="btn sm" id="btn-st-reset" type="button" title="重置本图全部编辑排版">全部复位</button>' +
        "</div>";
      container.appendChild(hdrBar);
      hdrBar.querySelector("#btn-st-deov").addEventListener("click", function () {
        if (svg && typeof autoDeoverlapEditableLabels === "function") autoDeoverlapEditableLabels(crys, svg);
      });
      hdrBar.querySelector("#btn-st-reset").addEventListener("click", function () {
        pushEditHistory(crys);
        var keepView = doc.activeViewId;
        var keepTrans = doc.translations;
        crys.editDoc = defaultEditDoc();
        crys.editDoc.activeViewId = keepView;
        crys.editDoc.translations = keepTrans;
        state.selectedAnnotation = null;
        state.selectedLegendGuideId = null;
        state.selectedTextEl = null;
        state.selectedTextIds = [];
        scheduleSaveCanvasEdits(crys);
        renderAll();
        showToast("已重置该图全部编辑样式（⌘Z 可撤销）");
      });

      /* ----- CONTEXTUAL INSPECTOR A: SELECTED TEXT (INCLUDING STYLE-ONLY AXIS TICKS!) ----- */
      if (state.selectedTextEl && state.selectedTextEl.figId === crys.figure_id) {
        if (!GlossLeaderEditor.inspector(container, crys, svg, _commitStudioMutation)) {
          _renderSelectedTextStudioCard(container, crys, svg, doc);
        }
      } else if (!state.selectedAnnotation && !state.selectedLegendGuideId && svg && svg.__leaders && Object.keys(svg.__leaders).length) {
        container.appendChild(GlossLeaderEditor.picker(crys, svg));
      }

      /* ----- CONTEXTUAL INSPECTOR B: SELECTED LEGEND GROUP ----- */
      if (state.selectedLegendGuideId) {
        _renderSelectedLegendStudioCard(container, crys, svg, doc);
      }

      /* ----- CONTEXTUAL INSPECTOR C: SELECTED ANNOTATION (BRACKET / SHAPE / CALLOUT / FREETEXT / INSET) ----- */
      if (state.selectedAnnotation) {
        _renderSelectedAnnotationStudioCard(container, crys, svg, doc);
      }

      /* ----- SECTION 1: JOURNAL PHYSICAL SIZE & ONE-CLICK PRESETS ----- */
      var secPres = _makeCollapsibleSection("presets", ico("wand", "sm") + "画幅与预设", doc.physicalSize ? ('<span class="chip active" style="font-size:9.5px;padding:1px 6px;">' + doc.physicalSize.width_mm + " mm</span>") : "", false);
      var curWmm = doc.physicalSize ? doc.physicalSize.width_mm : Number((crys.widthPt * 25.4 / 72).toFixed(1));
      var curHmm = Number((curWmm * crys.heightPt / Math.max(1, crys.widthPt)).toFixed(1));
      secPres.body.innerHTML =
        '<div class="st-preset-grid">' +
          JOURNAL_PRESETS.map(function (p) {
            var isAct = doc.physicalSize && doc.physicalSize.preset === p.id;
            return '<button class="st-preset-btn' + (isAct ? " active" : "") + '" data-st-preset="' + p.id + '" type="button"><strong>' + escHtml(p.title) + "</strong><span>" + escHtml(p.sub) + "</span></button>";
          }).join("") +
        "</div>" +
        '<div class="st-row">' +
          '<span class="st-lbl">导出物理宽度</span>' +
          '<div style="display:flex;align-items:center;gap:4px;">' +
            '<input class="st-num" id="inp-st-wmm" type="number" min="40" max="400" step="1" value="' + curWmm + '" />' +
            '<span class="st-lbl">× ' + curHmm + ' mm</span>' +
          "</div>" +
        "</div>";
      secPres.body.querySelectorAll("[data-st-preset]").forEach(function (b) {
        b.addEventListener("click", function () {
          var pid = b.getAttribute("data-st-preset");
          var pres = JOURNAL_PRESETS.find(function (x) { return x.id === pid; });
          if (!pres) return;
          _commitStudioMutation(crys, function (d) { pres.apply(d, crys); }, { denseRefresh: true });
          showToast("已套用「" + pres.title + "」，可撤销");
        });
      });
      secPres.body.querySelector("#inp-st-wmm").addEventListener("change", function (ev) {
        var wv = Math.max(40, Math.min(400, parseFloat(ev.target.value) || curWmm));
        _commitStudioMutation(crys, function (d) {
          d.physicalSize = { preset: "custom", width_mm: Number(wv.toFixed(1)), height_mm: Number((wv * crys.heightPt / Math.max(1, crys.widthPt)).toFixed(1)) };
        });
      });
      container.appendChild(secPres.root);

      /* ----- SECTION 2: ATOMIC SEMANTIC PALETTE & GROUP COLORS ----- */
      var palPlan = _resolveScaleColorMap(crys, svg);
      var nScales = palPlan.model.discrete.length + palPlan.model.continuous.length;
      if (nScales > 0) {
        var secPal = _makeCollapsibleSection("palette", ico("palette", "sm") + "配色与色标", '<span class="st-role-cnt">' + nScales + " 色标</span>", false);
        var palHtml = "";

        if (palPlan.model.discrete.length) {
          palHtml += '<div class="st-pal-grid">' +
            ["okabe-ito", "nature-npg", "science-aaas", "lancet", "grayscale"].map(function (pk) {
              var pd = PALETTES[pk];
              var dots = pd.colors.slice(0, 5).map(function (hx) { return '<span class="st-pal-dot" style="background:' + hx + ';"></span>'; }).join("");
              return '<button class="st-pal-pill' + (doc.paletteOverrides.preset === pk ? " active" : "") + '" data-st-pal="' + pk + '" type="button"><span class="st-pal-dots">' + dots + "</span><span>" + escHtml(pd.label.split(" ")[0]) + "</span></button>";
            }).join("") +
            '<button class="st-pal-pill" data-st-pal="__reset__" type="button">原配色</button>' +
          "</div>";

          palPlan.model.discrete.forEach(function (sc) {
            palHtml += '<div style="font-size:10.5px;font-weight:600;color:var(--text-sec);margin-top:2px;">' + escHtml(sc.field) + "</div>";
            palHtml += '<div class="st-scale-list">' +
              sc.items.slice(0, 12).map(function (it) {
                var tok = sc.scale_id + "::" + it.domain;
                var curHex = palPlan.tokenToHex[tok] || it.origHex;
                var isSpot = (doc.marks.spotlightGroups || []).indexOf(it.domain) >= 0;
                return '<div class="st-scale-item">' +
                  '<div class="st-scale-left">' +
                    '<input class="st-color-well" type="color" value="' + escHtml(curHex) + '" data-st-scid="' + escHtml(sc.scale_id) + '" data-st-dom="' + escHtml(it.domain) + '" title="修改该分组全图配色（同步图例）" />' +
                    '<span class="st-scale-name" title="' + escHtml(it.label) + '">' + escHtml(it.label) + "</span>" +
                  "</div>" +
                  '<div style="display:flex;align-items:center;gap:4px;">' +
                    '<span class="st-scale-hex">' + escHtml(curHex) + "</span>" +
                    (!sc.isLegacy ? '<button class="chip' + (isSpot ? " active" : "") + '" style="font-size:9.5px;padding:1px 5px;" data-st-spot="' + escHtml(it.domain) + '" type="button" title="聚光此分组并柔化其他组">聚光</button>' : "") +
                  "</div>" +
                "</div>";
              }).join("") +
            "</div>";
          });
        }

        if (palPlan.model.continuous.length) {
          palPlan.model.continuous.forEach(function (sc) {
            var scOv = (doc.paletteOverrides.scales && doc.paletteOverrides.scales[sc.scale_id]) || {};
            var curRamp = scOv.continuousRamp || "";
            palHtml += '<div class="st-row" style="margin-top:2px;"><span style="font-size:10.5px;font-weight:600;color:var(--text-sec);">连续色阶 · ' + escHtml(sc.field) + '</span>' +
              '<button class="chip' + (scOv.reverse ? " active" : "") + '" style="font-size:9.5px;padding:1px 6px;" data-st-crev="' + escHtml(sc.scale_id) + '" type="button">反转色阶</button></div>';
            palHtml += '<div class="st-pal-grid">' +
              ["viridis", "cividis", "magma", "puor-safe", "rdbu-safe", "blues", "reds"].map(function (rk) {
                var rp = PALETTES[rk];
                var grad = "linear-gradient(90deg, " + rp.colors.join(", ") + ")";
                return '<button class="st-pal-pill' + (curRamp === rk ? " active" : "") + '" data-st-cramp="' + rk + '" data-st-csid="' + escHtml(sc.scale_id) + '" type="button"><span class="st-ramp-bar" style="background:' + grad + ';"></span><span>' + escHtml(rp.label.split(" ")[0]) + "</span></button>";
              }).join("") +
            "</div>";
          });
        }

        secPal.body.innerHTML = palHtml;
        secPal.body.querySelectorAll("[data-st-pal]").forEach(function (b) {
          b.addEventListener("click", function () {
            var pk = b.getAttribute("data-st-pal");
            _commitStudioMutation(crys, function (d) {
              if (pk === "__reset__") { d.paletteOverrides.preset = null; d.paletteOverrides.scales = {}; }
              else { d.paletteOverrides.preset = pk; d.paletteOverrides.scales = {}; }
            }, { denseRefresh: true });
          });
        });
        secPal.body.querySelectorAll("input[data-st-scid]").forEach(function (inp) {
          inp.addEventListener("input", function (ev) {
            var sid = inp.getAttribute("data-st-scid"), dom = inp.getAttribute("data-st-dom");
            var val = normalizeHex(ev.target.value);
            if (!val) return;
            var d = ensureEditDocShape(crys.editDoc);
            if (!d.paletteOverrides.scales[sid]) d.paletteOverrides.scales[sid] = { mapping: {} };
            if (!d.paletteOverrides.scales[sid].mapping) d.paletteOverrides.scales[sid].mapping = {};
            d.paletteOverrides.scales[sid].mapping[dom] = val;
            _refreshCrystalVisuals(crys, svg, Boolean(svg && svg.__glossDense));
          });
          inp.addEventListener("change", function (ev) {
            var sid = inp.getAttribute("data-st-scid"), dom = inp.getAttribute("data-st-dom");
            var val = normalizeHex(ev.target.value);
            if (!val) return;
            _commitStudioMutation(crys, function (d) {
              if (!d.paletteOverrides.scales[sid]) d.paletteOverrides.scales[sid] = { mapping: {} };
              if (!d.paletteOverrides.scales[sid].mapping) d.paletteOverrides.scales[sid].mapping = {};
              d.paletteOverrides.scales[sid].mapping[dom] = val;
            }, { denseRefresh: true });
          });
        });
        secPal.body.querySelectorAll("[data-st-spot]").forEach(function (b) {
          b.addEventListener("click", function () {
            var dm = b.getAttribute("data-st-spot");
            _commitStudioMutation(crys, function (d) {
              var arr = (d.marks.spotlightGroups || []).slice();
              var idx = arr.indexOf(dm);
              if (idx >= 0) arr.splice(idx, 1); else arr.push(dm);
              d.marks.spotlightGroups = arr;
            }, { denseRefresh: true });
          });
        });
        secPal.body.querySelectorAll("[data-st-cramp]").forEach(function (b) {
          b.addEventListener("click", function () {
            var rk = b.getAttribute("data-st-cramp"), sid = b.getAttribute("data-st-csid");
            _commitStudioMutation(crys, function (d) {
              if (!d.paletteOverrides.scales[sid]) d.paletteOverrides.scales[sid] = {};
              d.paletteOverrides.scales[sid].continuousRamp = rk;
            }, { denseRefresh: true });
          });
        });
        secPal.body.querySelectorAll("[data-st-crev]").forEach(function (b) {
          b.addEventListener("click", function () {
            var sid = b.getAttribute("data-st-crev");
            _commitStudioMutation(crys, function (d) {
              if (!d.paletteOverrides.scales[sid]) d.paletteOverrides.scales[sid] = {};
              d.paletteOverrides.scales[sid].reverse = !d.paletteOverrides.scales[sid].reverse;
            }, { denseRefresh: true });
          });
        });
        container.appendChild(secPal.root);
      }

      /* ----- SECTION 3: GLOBAL & ROLE TYPOGRAPHY (INCLUDING AXIS TICK ROTATION) ----- */
      var roles = extractRoleSummary(crys, svg);
      var secTyp = _makeCollapsibleSection("typography", ico("typeText", "sm") + "字体与字号", '<span class="st-role-cnt">' + roles.length + " 角色</span>", false);
      var tickRot = (doc.globalTypography.roleStyles && doc.globalTypography.roleStyles.axis_tick && doc.globalTypography.roleStyles.axis_tick.rotation) || 0;
      secTyp.body.innerHTML =
        '<div class="st-row">' +
          '<span class="st-lbl">全图字体</span>' +
          '<select class="st-select" id="sel-st-font">' +
            FONT_OPTIONS.map(function (fo) {
              return '<option value="' + escHtml(fo.id) + '"' + ((doc.globalTypography.fontFamily || "") === fo.id ? " selected" : "") + ">" + escHtml(fo.label) + "</option>";
            }).join("") +
          "</select>" +
        "</div>" +
        '<div class="st-row">' +
          '<label style="display:flex;align-items:center;gap:5px;font-size:11px;color:var(--text-sec);cursor:pointer;">' +
            '<input type="checkbox" id="chk-st-tabnums"' + (doc.globalTypography.tabularNums ? " checked" : "") + " /> 等宽数字对齐 (tabular-nums)" +
          "</label>" +
        "</div>" +
        '<div style="display:flex;flex-direction:column;gap:4px;">' +
          roles.map(function (r) {
            var rs = (doc.globalTypography.roleStyles && doc.globalTypography.roleStyles[r.role]) || {};
            var curFs = Number(rs.fontSize || r.medianFs);
            var curCol = rs.fill || "#131822";
            return '<div class="st-role-row">' +
              '<span class="st-role-name">' + escHtml(r.label) + ' <span class="st-role-cnt">(' + r.count + ")</span></span>" +
              '<div style="display:flex;align-items:center;gap:2px;">' +
                '<button class="btn sm" style="padding:0 5px;height:21px;" data-rfs-d="' + r.role + '" data-rfs-cur="' + curFs + '" type="button">−</button>' +
                '<span class="st-val-mono" style="min-width:34px;text-align:center;">' + curFs.toFixed(1) + "</span>" +
                '<button class="btn sm" style="padding:0 5px;height:21px;" data-rfs-u="' + r.role + '" data-rfs-cur="' + curFs + '" type="button">+</button>' +
              "</div>" +
              '<input class="st-color-well" style="width:18px;height:18px;" type="color" value="' + escHtml(curCol) + '" data-rcol="' + r.role + '" title="统一修改此类文字颜色" />' +
              '<button class="btn sm' + (rs.fontWeight === "700" ? " ink" : "") + '" style="padding:0 5px;height:21px;" data-rbold="' + r.role + '" type="button" title="加粗"><strong>B</strong></button>' +
            "</div>";
          }).join("") +
        "</div>" +
        (roles.some(function (r) { return r.role === "axis_tick"; })
          ? '<div class="st-row"><span class="st-lbl">坐标轴刻度旋转</span><div class="st-seg">' +
              [0, -30, -45, -90].map(function (deg) {
                return '<button class="st-seg-btn' + (Number(tickRot) === deg ? " active" : "") + '" data-tick-rot="' + deg + '" type="button">' + deg + "°</button>";
              }).join("") +
            "</div></div>"
          : "");
      secTyp.body.querySelector("#sel-st-font").addEventListener("change", function (ev) {
        _commitStudioMutation(crys, function (d) { d.globalTypography.fontFamily = ev.target.value || null; });
      });
      secTyp.body.querySelector("#chk-st-tabnums").addEventListener("change", function (ev) {
        _commitStudioMutation(crys, function (d) { d.globalTypography.tabularNums = Boolean(ev.target.checked); });
      });
      secTyp.body.querySelectorAll("[data-rfs-d]").forEach(function (b) {
        b.addEventListener("click", function () {
          var rl = b.getAttribute("data-rfs-d"), cur = parseFloat(b.getAttribute("data-rfs-cur") || "9");
          _commitStudioMutation(crys, function (d) {
            if (!d.globalTypography.roleStyles[rl]) d.globalTypography.roleStyles[rl] = {};
            d.globalTypography.roleStyles[rl].fontSize = Math.max(5.0, Number((cur - 0.8).toFixed(1)));
          });
        });
      });
      secTyp.body.querySelectorAll("[data-rfs-u]").forEach(function (b) {
        b.addEventListener("click", function () {
          var rl = b.getAttribute("data-rfs-u"), cur = parseFloat(b.getAttribute("data-rfs-cur") || "9");
          _commitStudioMutation(crys, function (d) {
            if (!d.globalTypography.roleStyles[rl]) d.globalTypography.roleStyles[rl] = {};
            d.globalTypography.roleStyles[rl].fontSize = Math.min(26.0, Number((cur + 0.8).toFixed(1)));
          });
        });
      });
      secTyp.body.querySelectorAll("[data-rcol]").forEach(function (inp) {
        inp.addEventListener("change", function (ev) {
          var rl = inp.getAttribute("data-rcol");
          _commitStudioMutation(crys, function (d) {
            if (!d.globalTypography.roleStyles[rl]) d.globalTypography.roleStyles[rl] = {};
            d.globalTypography.roleStyles[rl].fill = normalizeHex(ev.target.value);
          });
        });
      });
      secTyp.body.querySelectorAll("[data-rbold]").forEach(function (b) {
        b.addEventListener("click", function () {
          var rl = b.getAttribute("data-rbold");
          _commitStudioMutation(crys, function (d) {
            if (!d.globalTypography.roleStyles[rl]) d.globalTypography.roleStyles[rl] = {};
            d.globalTypography.roleStyles[rl].fontWeight = d.globalTypography.roleStyles[rl].fontWeight === "700" ? "400" : "700";
          });
        });
      });
      secTyp.body.querySelectorAll("[data-tick-rot]").forEach(function (b) {
        b.addEventListener("click", function () {
          var deg = Number(b.getAttribute("data-tick-rot"));
          _commitStudioMutation(crys, function (d) {
            if (!d.globalTypography.roleStyles.axis_tick) d.globalTypography.roleStyles.axis_tick = {};
            d.globalTypography.roleStyles.axis_tick.rotation = deg;
          });
        });
      });
      container.appendChild(secTyp.root);

      /* ----- SECTION 4: PLOT CHROME (BG, FRAME / L-AXES, GRIDS, AXES) ----- */
      var secChr = _makeCollapsibleSection("chrome", ico("sliders", "sm") + "背景与坐标轴", "", false);
      var ch = doc.chrome || {};
      var curGridOp = ch.gridOpacity !== null && ch.gridOpacity !== undefined ? Number(ch.gridOpacity) : 1.0;
      var curAxSw = ch.axisStrokeWidth !== null && ch.axisStrokeWidth !== undefined ? Number(ch.axisStrokeWidth) : 0.75;
      secChr.body.innerHTML =
        '<div class="st-row"><span class="st-lbl">面板背景</span><div class="st-seg">' +
          '<button class="st-seg-btn' + (!ch.panelBg ? " active" : "") + '" data-ch-bg="" type="button">原样</button>' +
          '<button class="st-seg-btn' + (ch.panelBg === "#FFFFFF" ? " active" : "") + '" data-ch-bg="#FFFFFF" type="button">纯白</button>' +
          '<button class="st-seg-btn' + (ch.panelBg === "transparent" ? " active" : "") + '" data-ch-bg="transparent" type="button">透明</button>' +
        "</div></div>" +
        '<div class="st-row"><span class="st-lbl">边框形态</span><div class="st-seg">' +
          '<button class="st-seg-btn' + (!ch.frameMode || ch.frameMode === "keep" ? " active" : "") + '" data-ch-fr="keep" type="button">原样</button>' +
          '<button class="st-seg-btn' + (ch.frameMode === "l_axes" ? " active" : "") + '" data-ch-fr="l_axes" type="button">L 型轴</button>' +
          '<button class="st-seg-btn' + (ch.frameMode === "box" ? " active" : "") + '" data-ch-fr="box" type="button">全框</button>' +
          '<button class="st-seg-btn' + (ch.frameMode === "minimal" ? " active" : "") + '" data-ch-fr="minimal" type="button">无框</button>' +
        "</div></div>" +
        '<div class="st-row"><span class="st-lbl">网格线</span><div class="st-seg">' +
          '<button class="st-seg-btn' + (!ch.minorGrid && !ch.majorGrid ? " active" : "") + '" data-ch-gr="all" type="button">保留</button>' +
          '<button class="st-seg-btn' + (ch.minorGrid === "hide" && ch.majorGrid !== "hide" ? " active" : "") + '" data-ch-gr="no_minor" type="button">隐次级</button>' +
          '<button class="st-seg-btn' + (ch.majorGrid === "hide" ? " active" : "") + '" data-ch-gr="none" type="button">全隐藏</button>' +
        "</div></div>" +
        '<div class="st-row"><span class="st-lbl">网格透明度</span><input class="st-range" id="rng-ch-gop" type="range" min="0" max="1" step="0.05" value="' + curGridOp + '" /><span class="st-val-mono">' + Math.round(curGridOp * 100) + "%</span></div>" +
        '<div class="st-row"><span class="st-lbl">轴线粗细</span><input class="st-range" id="rng-ch-sw" type="range" min="0.4" max="2.2" step="0.1" value="' + curAxSw + '" /><span class="st-val-mono">' + curAxSw.toFixed(1) + 'pt</span><input class="st-color-well" style="width:18px;height:18px;" id="inp-ch-axcol" type="color" value="' + escHtml(ch.axisColor || "#334155") + '" title="坐标轴颜色" /></div>';
      secChr.body.querySelectorAll("[data-ch-bg]").forEach(function (b) {
        b.addEventListener("click", function () { _commitStudioMutation(crys, function (d) { d.chrome.panelBg = b.getAttribute("data-ch-bg") || null; }); });
      });
      secChr.body.querySelectorAll("[data-ch-fr]").forEach(function (b) {
        b.addEventListener("click", function () { _commitStudioMutation(crys, function (d) { var v = b.getAttribute("data-ch-fr"); d.chrome.frameMode = v === "keep" ? null : v; }); });
      });
      secChr.body.querySelectorAll("[data-ch-gr]").forEach(function (b) {
        b.addEventListener("click", function () {
          var v = b.getAttribute("data-ch-gr");
          _commitStudioMutation(crys, function (d) {
            if (v === "all") { d.chrome.minorGrid = null; d.chrome.majorGrid = null; }
            else if (v === "no_minor") { d.chrome.minorGrid = "hide"; d.chrome.majorGrid = null; }
            else { d.chrome.minorGrid = "hide"; d.chrome.majorGrid = "hide"; }
          });
        });
      });
      secChr.body.querySelector("#rng-ch-gop").addEventListener("change", function (ev) {
        _commitStudioMutation(crys, function (d) { d.chrome.gridOpacity = parseFloat(ev.target.value); });
      });
      secChr.body.querySelector("#rng-ch-sw").addEventListener("change", function (ev) {
        _commitStudioMutation(crys, function (d) { d.chrome.axisStrokeWidth = parseFloat(ev.target.value); });
      });
      secChr.body.querySelector("#inp-ch-axcol").addEventListener("change", function (ev) {
        _commitStudioMutation(crys, function (d) { d.chrome.axisColor = normalizeHex(ev.target.value); });
      });
      container.appendChild(secChr.root);

      /* ----- SECTION 5: DATA MARK VISUAL STYLING (LOCKED GEOMETRY!) ----- */
      var secMk = _makeCollapsibleSection("marks", ico("layers", "sm") + "数据标记", "", false);
      var mk = doc.marks || {};
      var curPtSc = Number(mk.pointScale || 1.0);
      var curMkOp = mk.opacity !== null && mk.opacity !== undefined ? Number(mk.opacity) : 1.0;
      secMk.body.innerHTML =
        '<div class="st-row"><span class="st-lbl">散点缩放</span><input class="st-range" id="rng-mk-pt" type="range" min="0.45" max="2.2" step="0.05" value="' + curPtSc + '" /><span class="st-val-mono">' + curPtSc.toFixed(2) + "×</span></div>" +
        '<div class="st-row"><span class="st-lbl">图元透明度</span><input class="st-range" id="rng-mk-op" type="range" min="0.15" max="1" step="0.05" value="' + curMkOp + '" /><span class="st-val-mono">' + Math.round(curMkOp * 100) + "%</span></div>" +
        '<div class="st-row wrap">' +
          '<label style="display:flex;align-items:center;gap:4px;font-size:11px;color:var(--text-sec);cursor:pointer;"><input type="checkbox" id="chk-mk-hollow"' + (mk.hollowMarks ? " checked" : "") + " /> 空心圆环</label>" +
          '<label style="display:flex;align-items:center;gap:4px;font-size:11px;color:var(--text-sec);cursor:pointer;"><input type="checkbox" id="chk-mk-dash"' + (mk.dualDash ? " checked" : "") + " /> 线型双编码</label>" +
        "</div>";
      secMk.body.querySelector("#rng-mk-pt").addEventListener("change", function (ev) {
        _commitStudioMutation(crys, function (d) { d.marks.pointScale = parseFloat(ev.target.value); }, { denseRefresh: true });
      });
      secMk.body.querySelector("#rng-mk-op").addEventListener("change", function (ev) {
        _commitStudioMutation(crys, function (d) { var v = parseFloat(ev.target.value); d.marks.opacity = v >= 0.99 ? null : v; }, { denseRefresh: true });
      });
      secMk.body.querySelector("#chk-mk-hollow").addEventListener("change", function (ev) {
        _commitStudioMutation(crys, function (d) { d.marks.hollowMarks = Boolean(ev.target.checked); }, { denseRefresh: true });
      });
      secMk.body.querySelector("#chk-mk-dash").addEventListener("change", function (ev) {
        _commitStudioMutation(crys, function (d) { d.marks.dualDash = Boolean(ev.target.checked); });
      });
      container.appendChild(secMk.root);

      /* ----- SECTION 6: LEGEND WHOLE-GROUP CONTROL & DIRECT LABELS ----- */
      var guideLids = extractGuideLeaves(crys);
      var hiddenIds = Object.keys(doc.textStyles || {}).filter(function (k) { return doc.textStyles[k] && doc.textStyles[k].hidden; });
      if (guideLids.length || hiddenIds.length || (doc.translations && Object.keys(doc.translations).length)) {
        var secLg = _makeCollapsibleSection("legend", ico("legendBox", "sm") + "图例与标签", "", false);
        secLg.body.innerHTML =
          (guideLids.length
            ? '<div style="display:flex;gap:4px;flex-wrap:wrap;">' +
                '<button class="btn sm' + (state.selectedLegendGuideId ? " accent" : "") + '" id="btn-lg-grab" type="button">选中拖动图例</button>' +
                '<button class="btn sm" id="btn-lg-in-tr" type="button">嵌入右上</button>' +
                '<button class="btn sm" id="btn-lg-in-tl" type="button">嵌入左上</button>' +
                '<button class="btn sm" id="btn-lg-reset" type="button">图例复位</button>' +
              "</div>" +
              '<div class="st-row wrap">' +
                '<label style="display:flex;align-items:center;gap:4px;font-size:11px;color:var(--text-sec);cursor:pointer;"><input type="checkbox" id="chk-lg-hide"' + (doc.legend.hidden ? " checked" : "") + " /> 隐藏图例</label>" +
                '<label style="display:flex;align-items:center;gap:4px;font-size:11px;color:var(--text-sec);cursor:pointer;"><input type="checkbox" id="chk-lg-direct"' + (doc.legend.directLabels ? " checked" : "") + " /> 直接分组标注</label>" +
              "</div>"
            : "") +
          (hiddenIds.length
            ? '<button class="btn sm" id="btn-st-restore-hid" type="button">恢复已隐藏标签 (' + hiddenIds.length + ")</button>"
            : "");
        var bGrab = secLg.body.querySelector("#btn-lg-grab");
        if (bGrab) bGrab.addEventListener("click", function () {
          state.selectedLegendGuideId = state.selectedLegendGuideId ? null : "__all__";
          state.selectedTextEl = null; state.selectedTextIds = []; state.selectedAnnotation = null;
          if (svg) renderStudioHandles(crys, svg);
          renderDock();
          if (state.selectedLegendGuideId) showToast("已选中整个图例组，直接拖动蓝色虚线框或按方向键微调");
        });
        function dockLegendToPanelCorner(corner) {
          if (!svg) return;
          var origDx = doc.legend.dx || 0, origDy = doc.legend.dy || 0;
          var lbb = getLegendWorldBBox(crys, svg);
          var panels = (crys.assetMap && crys.assetMap.ir && crys.assetMap.ir.panels) || [];
          var pbb = (panels[0] && panels[0].bbox_pt) || [20, 20, crys.widthPt - 20, crys.heightPt - 20];
          if (!lbb) return;
          var baseX0 = lbb[0] - origDx, baseY0 = lbb[1] - origDy;
          var lw = lbb[2] - lbb[0];
          var tx = corner === "tr" ? (pbb[2] - lw - 8) : (pbb[0] + 8);
          var ty = pbb[1] + 8;
          _commitStudioMutation(crys, function (d) {
            d.legend.hidden = false;
            d.legend.dx = Number((tx - baseX0).toFixed(2));
            d.legend.dy = Number((ty - baseY0).toFixed(2));
          });
        }
        var bTr = secLg.body.querySelector("#btn-lg-in-tr");
        if (bTr) bTr.addEventListener("click", function () { dockLegendToPanelCorner("tr"); });
        var bTl = secLg.body.querySelector("#btn-lg-in-tl");
        if (bTl) bTl.addEventListener("click", function () { dockLegendToPanelCorner("tl"); });
        var bLgRst = secLg.body.querySelector("#btn-lg-reset");
        if (bLgRst) bLgRst.addEventListener("click", function () {
          _commitStudioMutation(crys, function (d) { d.legend.dx = 0; d.legend.dy = 0; d.legend.hidden = false; });
        });
        var cHide = secLg.body.querySelector("#chk-lg-hide");
        if (cHide) cHide.addEventListener("change", function (ev) {
          _commitStudioMutation(crys, function (d) { d.legend.hidden = Boolean(ev.target.checked); });
        });
        var cDir = secLg.body.querySelector("#chk-lg-direct");
        if (cDir) cDir.addEventListener("change", function (ev) {
          _commitStudioMutation(crys, function (d) { d.legend.directLabels = Boolean(ev.target.checked); });
        });
        var bRH = secLg.body.querySelector("#btn-st-restore-hid");
        if (bRH) bRH.addEventListener("click", function () {
          _commitStudioMutation(crys, function (d) {
            hiddenIds.forEach(function (id) { if (d.textStyles[id]) delete d.textStyles[id].hidden; });
          });
          showToast("已恢复全部隐藏标签");
        });
        container.appendChild(secLg.root);
      }

      /* ----- SECTION 7 (P3): VERIFY & PROMOTE TO REPLAYABLE `.gloss.view/` ----- */
      var secVer = _makeCollapsibleSection("verify", ico("shield", "sm") + "核验与保存版本", "", false);
      var recHtml = "";
      if (state.studioLastReceipt && state.studioLastReceipt.figId === crys.figure_id) {
        var rr = state.studioLastReceipt;
        var tone = rr.gate_status === "FAIL" ? " fail" : rr.gate_status === "PASS" ? "" : " warn";
        var first = (rr.violations || [])[0] || {};
        recHtml = '<div role="status" class="st-receipt-box' + tone + '">' +
          '<strong>' + escHtml(verificationLabel(rr)) + '</strong>' +
          (rr.checked_primitives != null ? '<span>已检查 ' + Number(rr.checked_primitives) + ' 个图元 · ' + escHtml(rr.engine_backend || "本地引擎") + '</span>' : "") +
          (rr.message || first.kind || rr.error_code ? '<span>' + escHtml(rr.message || first.kind || rr.error_code) + '</span>' : "") +
          '</div>';
      }
      secVer.body.innerHTML =
        recHtml +
        '<div style="display:flex;gap:5px;flex-wrap:wrap;">' +
          '<button class="btn sm ink" id="btn-st-promote" type="button">' + (state.liveServer ? "固化为可重放视图 (.gloss.view)" : "导出可重放规范 (.view-spec.json)") + "</button>" +
          '<button class="btn sm" id="btn-st-verify" type="button">核验当前图</button>' +
        "</div>" +
        '<div style="font-size:10.5px;color:var(--text-muted);line-height:1.4;">画布排版自动编译为语义选择器规范，下次补样本重跑 v2 时可通过 <code>glt view replay</code> 一键无损继承。</div>';
      secVer.body.querySelector("#btn-st-promote").addEventListener("click", function () {
        if (state.liveServer) {
          var vname = "studio-" + ((doc.physicalSize && doc.physicalSize.preset) || (doc.paletteOverrides && doc.paletteOverrides.preset) || "custom");
          promoteToVerifiedView(crys, vname);
        } else {
          var spec = compileToViewSpec(crys, { viewId: "studio-custom" });
          triggerDownload(new Blob([JSON.stringify(spec, null, 2)], { type: "application/json;charset=utf-8" }), crys.figure_id + ".view-spec.json");
          showToast("已导出可跨版本重放的语义视图规范 (.view-spec.json)");
        }
      });
      secVer.body.querySelector("#btn-st-verify").addEventListener("click", function () {
        GlossMotion.withButtonLoading(this, function () { return verifyCurrentSvgInBrowser(crys); });
      });
      container.appendChild(secVer.root);
    }

    function _renderSelectedTextStudioCard(container, crys, svg, doc) {
      var selIds = getSelectedTextIds(crys);
      var isMulti = selIds.length > 1;
      var eid = state.selectedTextEl.elementId;
      var em = crys.elMeta[eid];
      if (!em) return;
      var isLockedTick = em.edit_policy === "geometry_locked" || em.semantic_role === "axis_tick";
      var sty = (doc.textStyles && doc.textStyles[eid]) || {};
      var rSty = (doc.globalTypography && doc.globalTypography.roleStyles && doc.globalTypography.roleStyles[em.semantic_role]) || {};
      var curTxt = doc.textOverrides[eid] !== undefined ? doc.textOverrides[eid] : (em.text || "");
      var curFs = Number(sty.fontSize || rSty.fontSize || em.font_size || 10.0);
      var curBold = (sty.fontWeight || rSty.fontWeight) === "700" || (sty.fontWeight || rSty.fontWeight) === "bold";
      var curItal = (sty.fontStyle || rSty.fontStyle) === "italic";
      var curFill = normalizeHex(sty.fill || rSty.fill || em.fill) || "#131822";
      var curRot = Number(sty.rotation !== undefined ? sty.rotation : (rSty.rotation !== undefined ? rSty.rotation : 0));
      var curOff = (doc.textOffsets && doc.textOffsets[eid]) || null;
      var movedDist = curOff ? Math.hypot(curOff.dx, curOff.dy) : 0;

      var sec = _makeCollapsibleSection(
        "sel_text",
        ico("typeText", "sm") + (isMulti ? ("批量文字 · 已选 " + selIds.length + " 项") : (ROLE_LABELS[em.semantic_role] || "文字样式")),
        isLockedTick ? '<span class="chip warn" style="font-size:9.5px;padding:1px 6px;">刻度数值锁定 · 仅调样式</span>' : '<span class="chip ok" style="font-size:9.5px;padding:1px 6px;">可编辑</span>',
        true
      );
      sec.root.classList.remove("collapsed");

      var html = "";
      if (!isMulti && !isLockedTick) {
        html +=
          '<div class="ie-rich-bar">' +
            '<button class="ie-rich-btn" data-rt-wrap="**" type="button" title="粗体"><strong>B</strong></button>' +
            '<button class="ie-rich-btn" data-rt-wrap="*" type="button" title="斜体（如基因名 *TP53*）"><em>I</em></button>' +
            '<button class="ie-rich-btn" data-rt-wrap="^" type="button" title="上标（如 10^-4^）">x²</button>' +
            '<button class="ie-rich-btn" data-rt-wrap="_" type="button" title="下标（如 log_2_）">x₂</button>' +
            ["×", "±", "μ", "α", "β", "≤", "≥", "Δ"].map(function (sym) {
              return '<button class="ie-rich-btn" data-rt-ins="' + sym + '" type="button">' + sym + "</button>";
            }).join("") +
          "</div>" +
          '<textarea class="inline-editor-ta" id="ta-st-txt" rows="2" placeholder="支持 *斜体*、^上标^、_下标_ 与回车换行">' + escHtml(curTxt) + "</textarea>";
      }

      html +=
        '<div class="st-row wrap">' +
          '<div style="display:flex;align-items:center;gap:3px;">' +
            '<button class="btn sm" id="btn-st-fsd" type="button">A−</button>' +
            '<input class="st-num" id="inp-st-fs" type="number" min="4" max="32" step="0.5" value="' + curFs.toFixed(1) + '" style="width:48px;" />' +
            '<button class="btn sm" id="btn-st-fsu" type="button">A+</button>' +
            '<button class="btn sm' + (curBold ? " ink" : "") + '" id="btn-st-b" type="button"><strong>B</strong></button>' +
            '<button class="btn sm' + (curItal ? " ink" : "") + '" id="btn-st-i" type="button"><em>I</em></button>' +
          "</div>" +
          '<input class="st-color-well" id="inp-st-tcol" type="color" value="' + escHtml(curFill) + '" title="文字颜色" />' +
        "</div>" +
        '<div class="st-row"><span class="st-lbl">旋转角度</span><div class="st-seg">' +
          [0, -30, -45, -90].map(function (d) {
            return '<button class="st-seg-btn' + (Math.round(curRot) === d ? " active" : "") + '" data-st-trot="' + d + '" type="button">' + d + "°</button>";
          }).join("") +
        "</div></div>";

      if (!isLockedTick) {
        html += '<div class="st-row wrap">' +
          '<label style="display:flex;align-items:center;gap:4px;font-size:11px;color:var(--text-sec);cursor:pointer;"><input type="checkbox" id="chk-st-halo"' + (sty.halo ? " checked" : "") + " /> 白边描边</label>" +
          (!isMulti && movedDist > 7 && !(svg && svg.__leaders && svg.__leaders[eid]) ? '<label style="display:flex;align-items:center;gap:4px;font-size:11px;color:var(--text-sec);cursor:pointer;"><input type="checkbox" id="chk-st-ldr"' + (sty.leader ? " checked" : "") + " /> 牵引线</label>" : "") +
          '<div class="st-seg">' +
            '<button class="st-seg-btn' + (sty.textAnchor === "start" ? " active" : "") + '" data-st-ta="start" type="button">左</button>' +
            '<button class="st-seg-btn' + (sty.textAnchor === "middle" ? " active" : "") + '" data-st-ta="middle" type="button">中</button>' +
            '<button class="st-seg-btn' + (sty.textAnchor === "end" ? " active" : "") + '" data-st-ta="end" type="button">右</button>' +
          "</div>" +
        "</div>";
      }

      if (isMulti && !isLockedTick) {
        html += '<div style="display:flex;gap:4px;flex-wrap:wrap;padding-top:4px;border-top:1px solid var(--border-subtle);">' +
          '<button class="btn sm" data-st-align="left" type="button">左对齐</button>' +
          '<button class="btn sm" data-st-align="center" type="button">居中</button>' +
          '<button class="btn sm" data-st-align="top" type="button">顶对齐</button>' +
          '<button class="btn sm" data-st-align="middle" type="button">垂中</button>' +
          (selIds.length >= 3 ? '<button class="btn sm" data-st-align="distY" type="button">纵等距</button><button class="btn sm" data-st-align="distX" type="button">横等距</button>' : "") +
        "</div>";
      }

      html += '<div style="display:flex;gap:4px;flex-wrap:wrap;">' +
        (!isMulti && !isLockedTick ? '<button class="btn sm ink" id="btn-st-apply-txt" type="button">应用文本</button>' : "") +
        '<button class="btn sm accent" id="btn-st-sync-role" type="button" title="将此样式同步到本图全部同类文字">同步全部' + escHtml(ROLE_LABELS[em.semantic_role] || "同类") + "</button>" +
        (!isLockedTick ? '<button class="btn sm danger" id="btn-st-hide-txt" type="button">隐藏</button>' : "") +
        '<button class="btn sm" id="btn-st-rst-txt" type="button">复位</button>' +
      "</div>";

      sec.body.innerHTML = html;
      container.appendChild(sec.root);

      function mutateSel(fn) {
        _commitStudioMutation(crys, function (d) {
          selIds.forEach(function (id) {
            if (!d.textStyles[id]) d.textStyles[id] = {};
            fn(d.textStyles[id], id);
          });
        });
      }
      var ta = sec.body.querySelector("#ta-st-txt");
      if (ta) {
        sec.body.querySelectorAll("[data-rt-wrap]").forEach(function (b) {
          b.addEventListener("click", function () {
            var tk = b.getAttribute("data-rt-wrap");
            var s = ta.selectionStart || 0, e = ta.selectionEnd || 0, v = ta.value || "";
            var sel = v.slice(s, e) || "x";
            ta.value = v.slice(0, s) + tk + sel + tk + v.slice(e);
            ta.focus();
          });
        });
        sec.body.querySelectorAll("[data-rt-ins]").forEach(function (b) {
          b.addEventListener("click", function () {
            var sym = b.getAttribute("data-rt-ins");
            var s = ta.selectionStart || 0, e = ta.selectionEnd || 0, v = ta.value || "";
            ta.value = v.slice(0, s) + sym + v.slice(e);
            ta.focus();
          });
        });
        var bApp = sec.body.querySelector("#btn-st-apply-txt");
        if (bApp) bApp.addEventListener("click", function () {
          _commitStudioMutation(crys, function (d) { d.textOverrides[eid] = ta.value; }, { rerenderTop: true });
        });
      }
      sec.body.querySelector("#btn-st-fsd").addEventListener("click", function () { mutateSel(function (s) { s.fontSize = Math.max(4.5, Number((curFs - 0.8).toFixed(1))); }); });
      sec.body.querySelector("#btn-st-fsu").addEventListener("click", function () { mutateSel(function (s) { s.fontSize = Math.min(32, Number((curFs + 0.8).toFixed(1))); }); });
      sec.body.querySelector("#inp-st-fs").addEventListener("change", function (ev) {
        var v = Math.max(4.5, Math.min(32, parseFloat(ev.target.value) || curFs));
        mutateSel(function (s) { s.fontSize = Number(v.toFixed(1)); });
      });
      sec.body.querySelector("#btn-st-b").addEventListener("click", function () { mutateSel(function (s) { s.fontWeight = curBold ? "400" : "700"; }); });
      sec.body.querySelector("#btn-st-i").addEventListener("click", function () { mutateSel(function (s) { s.fontStyle = curItal ? "normal" : "italic"; }); });
      sec.body.querySelector("#inp-st-tcol").addEventListener("change", function (ev) { mutateSel(function (s) { s.fill = normalizeHex(ev.target.value); }); });
      sec.body.querySelectorAll("[data-st-trot]").forEach(function (b) {
        b.addEventListener("click", function () { var d = Number(b.getAttribute("data-st-trot")); mutateSel(function (s) { s.rotation = d; }); });
      });
      var cHalo = sec.body.querySelector("#chk-st-halo");
      if (cHalo) cHalo.addEventListener("change", function (ev) { mutateSel(function (s) { s.halo = Boolean(ev.target.checked); }); });
      var cLdr = sec.body.querySelector("#chk-st-ldr");
      if (cLdr) cLdr.addEventListener("change", function (ev) { mutateSel(function (s) { s.leader = Boolean(ev.target.checked); }); });
      sec.body.querySelectorAll("[data-st-ta]").forEach(function (b) {
        b.addEventListener("click", function () { var taV = b.getAttribute("data-st-ta"); mutateSel(function (s) { s.textAnchor = taV; }); });
      });
      sec.body.querySelectorAll("[data-st-align]").forEach(function (b) {
        b.addEventListener("click", function () { if (svg && alignSelectedTexts(crys, svg, b.getAttribute("data-st-align"))) showToast("已对齐选中标签"); });
      });
      sec.body.querySelector("#btn-st-sync-role").addEventListener("click", function () {
        var role = em.semantic_role;
        _commitStudioMutation(crys, function (d) {
          if (!d.globalTypography.roleStyles[role]) d.globalTypography.roleStyles[role] = {};
          var rs = d.globalTypography.roleStyles[role];
          if (sty.fontSize) rs.fontSize = sty.fontSize;
          if (sty.fontWeight) rs.fontWeight = sty.fontWeight;
          if (sty.fontStyle) rs.fontStyle = sty.fontStyle;
          if (sty.fill) rs.fill = sty.fill;
          if (sty.rotation !== undefined) rs.rotation = sty.rotation;
        });
        showToast("已将当前样式同步到全部「" + (ROLE_LABELS[role] || role) + "」");
      });
      var bHid = sec.body.querySelector("#btn-st-hide-txt");
      if (bHid && protectedLeader(crys, selIds)) bHid.remove();
      else if (bHid) bHid.addEventListener("click", function () {
        mutateSel(function (s) { s.hidden = true; });
        state.selectedTextEl = null; state.selectedTextIds = [];
        renderDock();
      });
      sec.body.querySelector("#btn-st-rst-txt").addEventListener("click", function () {
        _commitStudioMutation(crys, function (d) {
          selIds.forEach(function (id) {
            delete d.textOffsets[id]; delete d.textOverrides[id]; delete d.textStyles[id];
          });
        }, { rerenderTop: true });
      });
    }

    function _renderSelectedLegendStudioCard(container, crys, svg, doc) {
      var sec = _makeCollapsibleSection("sel_legend", ico("legendBox", "sm") + "已选中整组图例", '<span class="chip active" style="font-size:9.5px;padding:1px 6px;">整组联动</span>', true);
      sec.root.classList.remove("collapsed");
      sec.body.innerHTML =
        '<div class="st-row"><span class="st-lbl">当前偏移</span><span class="st-val-mono">Δx=' + Number(doc.legend.dx || 0).toFixed(1) + " · Δy=" + Number(doc.legend.dy || 0).toFixed(1) + " pt</span></div>" +
        '<div style="display:flex;gap:5px;flex-wrap:wrap;">' +
          '<button class="btn sm" id="btn-slg-rst" type="button">恢复原位</button>' +
          '<button class="btn sm danger" id="btn-slg-hide" type="button">隐藏图例</button>' +
          '<button class="btn sm" id="btn-slg-done" type="button">取消选中</button>' +
        "</div>";
      sec.body.querySelector("#btn-slg-rst").addEventListener("click", function () {
        _commitStudioMutation(crys, function (d) { d.legend.dx = 0; d.legend.dy = 0; });
      });
      sec.body.querySelector("#btn-slg-hide").addEventListener("click", function () {
        state.selectedLegendGuideId = null;
        _commitStudioMutation(crys, function (d) { d.legend.hidden = true; });
      });
      sec.body.querySelector("#btn-slg-done").addEventListener("click", function () {
        state.selectedLegendGuideId = null;
        if (svg) renderStudioHandles(crys, svg);
        renderDock();
      });
      container.appendChild(sec.root);
    }

    function _renderSelectedAnnotationStudioCard(container, crys, svg, doc) {
      var sa = state.selectedAnnotation;
      if (!sa) return;
      var arr = sa.kind === "bracket" ? doc.brackets : (sa.kind === "shape" ? doc.shapes : (sa.kind === "freetext" ? doc.freeTexts : (sa.kind === "inset" ? doc.insets : doc.callouts)));
      var item = (arr || []).find(function (x) { return x.id === sa.id; });
      if (!item) return;

      var titleMap = { bracket: "显著性括号", shape: "高亮图形标注", freetext: "自由富文本框", callout: "引线 / 箭头标注", inset: "局部放大插图" };
      var sec = _makeCollapsibleSection("sel_ann", ico("editPen", "sm") + (titleMap[sa.kind] || "标注"), '<div style="display:flex;gap:4px;"><button class="btn sm" id="btn-ann-dup" type="button" title="复制 (⌘D)">复制</button><button class="btn sm danger" id="btn-ann-del" type="button">删除</button></div>', true);
      sec.root.classList.remove("collapsed");
      sec.root.querySelector("#btn-ann-dup").addEventListener("click", function (ev) { ev.stopPropagation(); duplicateSelected(crys, svg); });
      sec.root.querySelector("#btn-ann-del").addEventListener("click", function (ev) { ev.stopPropagation(); deleteSelectedAnnotation(crys, svg); });

      if (sa.kind === "bracket") {
        sec.body.innerHTML =
          '<div class="chip-row">' +
            ["***", "**", "*", "****", "ns", "*P* < 0.001", "*P* = 0.01"].map(function (p) {
              return '<button class="chip' + (item.label === p ? " active" : "") + '" data-br-lbl="' + escHtml(p) + '" type="button">' + escHtml(stripRichMarkup(p)) + "</button>";
            }).join("") +
          "</div>" +
          '<input class="input" id="inp-br-lbl" value="' + escHtml(item.label || "") + '" placeholder="支持 *P* = 1.4 × 10^-4^" />' +
          '<div class="st-row"><span class="st-lbl">形态</span><div class="st-seg">' +
            '<button class="st-seg-btn' + (item.style !== "flat" ? " active" : "") + '" data-br-st="square" type="button">标准门形</button>' +
            '<button class="st-seg-btn' + (item.style === "flat" ? " active" : "") + '" data-br-st="flat" type="button">平线无脚</button>' +
          '</div><input class="st-color-well" id="inp-br-col" type="color" value="' + escHtml(item.color || "#131822") + '" /></div>' +
          '<div class="st-row"><span class="st-lbl">字号</span><input class="st-range" id="rng-br-fs" type="range" min="6" max="18" step="0.5" value="' + (item.fontSize || 9) + '" /><span class="st-val-mono">' + Number(item.fontSize || 9).toFixed(1) + "pt</span></div>";
        sec.body.querySelectorAll("[data-br-lbl]").forEach(function (b) {
          b.addEventListener("click", function () { _commitStudioMutation(crys, function () { item.label = b.getAttribute("data-br-lbl"); }); });
        });
        sec.body.querySelector("#inp-br-lbl").addEventListener("change", function (ev) { _commitStudioMutation(crys, function () { item.label = ev.target.value; }); });
        sec.body.querySelectorAll("[data-br-st]").forEach(function (b) {
          b.addEventListener("click", function () { _commitStudioMutation(crys, function () { item.style = b.getAttribute("data-br-st"); }); });
        });
        sec.body.querySelector("#inp-br-col").addEventListener("change", function (ev) { _commitStudioMutation(crys, function () { item.color = normalizeHex(ev.target.value); }); });
        sec.body.querySelector("#rng-br-fs").addEventListener("change", function (ev) { _commitStudioMutation(crys, function () { item.fontSize = parseFloat(ev.target.value); }); });
      } else if (sa.kind === "shape") {
        sec.body.innerHTML =
          '<input class="input" id="inp-sh-lbl" value="' + escHtml(item.label || "") + '" placeholder="可选标注文字（支持 *斜体* / ^上标^）" />' +
          '<div class="st-row"><span class="st-lbl">描边 / 填充</span>' +
            '<div style="display:flex;align-items:center;gap:6px;">' +
              '<input class="st-color-well" id="inp-sh-st" type="color" value="' + escHtml(item.stroke || "#1d4e89") + '" title="描边颜色" />' +
              '<input class="st-color-well" id="inp-sh-fl" type="color" value="' + escHtml(item.fill || "#1d4e89") + '" title="填充颜色" />' +
              '<label style="font-size:11px;display:flex;align-items:center;gap:3px;"><input type="checkbox" id="chk-sh-dash"' + (item.dashed ? " checked" : "") + " /> 虚线</label>" +
            "</div>" +
          "</div>" +
          '<div class="st-row"><span class="st-lbl">填充透明</span><input class="st-range" id="rng-sh-op" type="range" min="0" max="0.6" step="0.02" value="' + (item.fillOpacity !== undefined ? item.fillOpacity : 0.1) + '" /><span class="st-val-mono">' + Math.round((item.fillOpacity || 0.1) * 100) + "%</span></div>" +
          '<div class="st-row"><span class="st-lbl">线宽</span><input class="st-range" id="rng-sh-sw" type="range" min="0.5" max="3.5" step="0.2" value="' + (item.strokeWidth || 1.2) + '" /><span class="st-val-mono">' + Number(item.strokeWidth || 1.2).toFixed(1) + "pt</span></div>";
        sec.body.querySelector("#inp-sh-lbl").addEventListener("change", function (ev) { _commitStudioMutation(crys, function () { item.label = ev.target.value; }); });
        sec.body.querySelector("#inp-sh-st").addEventListener("change", function (ev) { _commitStudioMutation(crys, function () { item.stroke = normalizeHex(ev.target.value); }); });
        sec.body.querySelector("#inp-sh-fl").addEventListener("change", function (ev) { _commitStudioMutation(crys, function () { item.fill = normalizeHex(ev.target.value); }); });
        sec.body.querySelector("#chk-sh-dash").addEventListener("change", function (ev) { _commitStudioMutation(crys, function () { item.dashed = Boolean(ev.target.checked); }); });
        sec.body.querySelector("#rng-sh-op").addEventListener("change", function (ev) { _commitStudioMutation(crys, function () { item.fillOpacity = parseFloat(ev.target.value); }); });
        sec.body.querySelector("#rng-sh-sw").addEventListener("change", function (ev) { _commitStudioMutation(crys, function () { item.strokeWidth = parseFloat(ev.target.value); }); });
      } else if (sa.kind === "callout") {
        sec.body.innerHTML =
          '<input class="input" id="inp-co-t" value="' + escHtml(item.text || "") + '" placeholder="支持 *斜体* / ^上标^ / _下标_" />' +
          '<div class="st-row"><span class="st-lbl">引线形态</span><div class="st-seg">' +
            '<button class="st-seg-btn' + (!item.lineStyle || item.lineStyle === "straight" ? " active" : "") + '" data-co-ls="straight" type="button">直线</button>' +
            '<button class="st-seg-btn' + (item.lineStyle === "elbow" ? " active" : "") + '" data-co-ls="elbow" type="button">折线</button>' +
            '<button class="st-seg-btn' + (item.lineStyle === "curved" ? " active" : "") + '" data-co-ls="curved" type="button">曲线</button>' +
          "</div></div>" +
          '<div class="st-row"><span class="st-lbl">端点</span><div class="st-seg">' +
            '<button class="st-seg-btn' + (!item.arrowHead || item.arrowHead === "dot" ? " active" : "") + '" data-co-ah="dot" type="button">圆点</button>' +
            '<button class="st-seg-btn' + (item.arrowHead === "arrow" ? " active" : "") + '" data-co-ah="arrow" type="button">箭头</button>' +
            '<button class="st-seg-btn' + (item.arrowHead === "none" ? " active" : "") + '" data-co-ah="none" type="button">无</button>' +
          '</div><input class="st-color-well" id="inp-co-c" type="color" value="' + escHtml(item.color || "#131822") + '" /></div>' +
          '<div class="st-row"><span class="st-lbl">字号</span><input class="st-range" id="rng-co-fs" type="range" min="6" max="18" step="0.5" value="' + (item.fontSize || 8.6) + '" /><span class="st-val-mono">' + Number(item.fontSize || 8.6).toFixed(1) + "pt</span></div>";
        sec.body.querySelector("#inp-co-t").addEventListener("change", function (ev) { _commitStudioMutation(crys, function () { item.text = ev.target.value; }); });
        sec.body.querySelectorAll("[data-co-ls]").forEach(function (b) { b.addEventListener("click", function () { _commitStudioMutation(crys, function () { item.lineStyle = b.getAttribute("data-co-ls"); }); }); });
        sec.body.querySelectorAll("[data-co-ah]").forEach(function (b) { b.addEventListener("click", function () { _commitStudioMutation(crys, function () { item.arrowHead = b.getAttribute("data-co-ah"); }); }); });
        sec.body.querySelector("#inp-co-c").addEventListener("change", function (ev) { _commitStudioMutation(crys, function () { item.color = normalizeHex(ev.target.value); }); });
        sec.body.querySelector("#rng-co-fs").addEventListener("change", function (ev) { _commitStudioMutation(crys, function () { item.fontSize = parseFloat(ev.target.value); }); });
      } else if (sa.kind === "freetext") {
        sec.body.innerHTML =
          '<textarea class="inline-editor-ta" id="ta-ft-txt" rows="2">' + escHtml(item.text || "") + "</textarea>" +
          '<div class="st-row"><span class="st-lbl">字号 / 颜色</span><div style="display:flex;align-items:center;gap:5px;">' +
            '<input class="st-num" id="inp-ft-fs" type="number" min="5" max="28" step="0.5" value="' + Number(item.fontSize || 9.5).toFixed(1) + '" style="width:52px;" />' +
            '<input class="st-color-well" id="inp-ft-col" type="color" value="' + escHtml(item.fill || "#131822") + '" />' +
            '<label style="font-size:11px;display:flex;align-items:center;gap:3px;"><input type="checkbox" id="chk-ft-bg"' + (item.bgFill && item.bgFill !== "none" ? " checked" : "") + " /> 卡片底框</label>" +
          "</div></div>";
        sec.body.querySelector("#ta-ft-txt").addEventListener("change", function (ev) { _commitStudioMutation(crys, function () { item.text = ev.target.value; }); });
        sec.body.querySelector("#inp-ft-fs").addEventListener("change", function (ev) { _commitStudioMutation(crys, function () { item.fontSize = parseFloat(ev.target.value) || 9.5; }); });
        sec.body.querySelector("#inp-ft-col").addEventListener("change", function (ev) { _commitStudioMutation(crys, function () { item.fill = normalizeHex(ev.target.value); }); });
        sec.body.querySelector("#chk-ft-bg").addEventListener("change", function (ev) {
          _commitStudioMutation(crys, function () {
            item.bgFill = ev.target.checked ? "#FFFFFF" : "none";
            item.borderColor = ev.target.checked ? "#CBD5E1" : "none";
          });
        });
      } else if (sa.kind === "inset") {
        sec.body.innerHTML =
          '<div class="st-row"><span class="st-lbl">边框颜色</span><input class="st-color-well" id="inp-in-col" type="color" value="' + escHtml(item.borderColor || "#334155") + '" />' +
          '<label style="font-size:11px;display:flex;align-items:center;gap:4px;"><input type="checkbox" id="chk-in-conn"' + (item.showConnectors !== false ? " checked" : "") + " /> 连接虚线</label></div>" +
          '<div style="font-size:10.5px;color:var(--text-muted);">拖动源虚线框可切换放大区域；拖动放大框右下角柄可调缩放倍数。</div>';
        sec.body.querySelector("#inp-in-col").addEventListener("change", function (ev) { _commitStudioMutation(crys, function () { item.borderColor = normalizeHex(ev.target.value); }); });
        sec.body.querySelector("#chk-in-conn").addEventListener("change", function (ev) { _commitStudioMutation(crys, function () { item.showConnectors = Boolean(ev.target.checked); }); });
      }
      container.appendChild(sec.root);
    }

    /* ===== P3: SEMANTIC VIEW SPEC COMPILER + WASM VERIFY + PROMOTE TO `.gloss.view` ===== */
    function compileToViewSpec(crys, opts) {
      var o = opts || {};
      var doc = ensureEditDocShape(crys.editDoc);
      var ops = [];

      if (doc.physicalSize && doc.physicalSize.width_mm) {
        ops.push({ op: "set_canvas_physical_size", width_mm: Number(doc.physicalSize.width_mm) });
      }

      var ch = doc.chrome || {};
      if (ch.panelBg || ch.frameMode || ch.minorGrid || ch.majorGrid || ch.gridOpacity !== null || ch.axisStrokeWidth !== null || ch.axisColor) {
        var chOp = { op: "style_chrome" };
        if (ch.panelBg) chOp.panel_bg_fill = ch.panelBg;
        if (ch.frameMode) chOp.frame_mode = ch.frameMode;
        if (ch.minorGrid) chOp.minor_grid = ch.minorGrid;
        if (ch.majorGrid) chOp.major_grid = ch.majorGrid;
        if (ch.gridOpacity !== null && ch.gridOpacity !== undefined) chOp.grid_opacity = Number(ch.gridOpacity);
        if (ch.axisStrokeWidth !== null && ch.axisStrokeWidth !== undefined) chOp.axis_stroke_width = Number(ch.axisStrokeWidth);
        if (ch.axisColor) chOp.axis_color = ch.axisColor;
        ops.push(chOp);
      }

      var po = doc.paletteOverrides || {};
      if (po.preset) {
        ops.push({ op: "remap_palette", aesthetic: "colour", palette: po.preset });
        ops.push({ op: "remap_palette", aesthetic: "fill", palette: po.preset });
      }
      var scalesMeta = (crys.assetMap && crys.assetMap.ir && crys.assetMap.ir.scales) || [];
      Object.keys(po.scales || {}).forEach(function (sid) {
        if (sid === "__legacy_colors__") return;
        var scOv = po.scales[sid];
        var scMeta = scalesMeta.find(function (s) { return s.scale_id === sid; }) || {};
        var opObj = { op: "remap_palette", scale_id: sid };
        if (scMeta.semantic_key) opObj.semantic_key = scMeta.semantic_key;
        if (scOv.continuousRamp) {
          opObj.palette = scOv.continuousRamp;
          if (scOv.reverse !== undefined) opObj.reverse = Boolean(scOv.reverse);
          ops.push(opObj);
        } else if (scOv.mapping && Object.keys(scOv.mapping).length) {
          opObj.mapping = cloneJson(scOv.mapping);
          ops.push(opObj);
        }
      });

      var mk = doc.marks || {};
      if (Math.abs(Number(mk.pointScale || 1.0) - 1.0) > 1e-3) {
        ops.push({ op: "resize_points", scale: Number(mk.pointScale) });
      }
      if ((mk.opacity !== null && mk.opacity !== undefined) || (mk.strokeWidth !== null && mk.strokeWidth !== undefined)) {
        var smOp = { op: "style_marks" };
        if (mk.opacity !== null && mk.opacity !== undefined) smOp.opacity = Number(mk.opacity);
        if (mk.strokeWidth !== null && mk.strokeWidth !== undefined) smOp.stroke_width = Number(mk.strokeWidth);
        ops.push(smOp);
      }
      if (mk.hollowMarks || mk.dualDash) {
        var chans = [];
        if (mk.dualDash) chans.push("dasharray");
        if (mk.hollowMarks) chans.push("hollow_marks");
        ops.push({ op: "encode_dual_channel", channels: chans });
      }
      if (Array.isArray(mk.spotlightGroups) && mk.spotlightGroups.length) {
        ops.push({ op: "spotlight_groups", groups: mk.spotlightGroups.slice(), background_mode: "desaturate" });
      }

      var lg = doc.legend || {};
      if (Math.abs(Number(lg.dx || 0)) > 0.1 || Math.abs(Number(lg.dy || 0)) > 0.1 || lg.hidden) {
        ops.push({ op: "move_guide", dx: Number(lg.dx || 0), dy: Number(lg.dy || 0), hidden: Boolean(lg.hidden) });
      }
      if (lg.directLabels) {
        ops.push({ op: "direct_label_groups", align_rail: true, hide_redundant_guide: Boolean(lg.hidden) });
      }

      var gt = doc.globalTypography || {};
      if (gt.fontFamily || gt.tabularNums || (gt.roleStyles && Object.keys(gt.roleStyles).length)) {
        var tyOp = { op: "set_typography" };
        if (gt.fontFamily) tyOp.font_family = gt.fontFamily;
        if (gt.tabularNums) tyOp.tabular_nums = true;
        if (gt.roleStyles && Object.keys(gt.roleStyles).length) tyOp.role_styles = cloneJson(gt.roleStyles);
        ops.push(tyOp);
      }

      // Semantic-selector label translations, text styles & editable title/axis overrides (replayable on v2!)
      Object.keys(doc.textOffsets || {}).forEach(function (eid) {
        var off = doc.textOffsets[eid];
        if (!off || (Math.abs(off.dx) <= 0.05 && Math.abs(off.dy) <= 0.05)) return;
        var em = crys.elMeta[eid];
        if (!em || em.edit_policy === "geometry_locked" || em.semantic_role === "axis_tick") return;
        ops.push({
          op: "translate_label",
          element_id: eid,
          semantic_role: em.semantic_role,
          label_text: em.text || "",
          entity: em.primary_token || null,
          dx: Number(off.dx),
          dy: Number(off.dy),
        });
      });

      Object.keys(doc.textStyles || {}).forEach(function (eid) {
        var st = doc.textStyles[eid];
        if (!st || !Object.keys(st).length) return;
        var em = crys.elMeta[eid];
        if (!em) return;
        var isTick = em.semantic_role === "axis_tick" || em.edit_policy === "geometry_locked";
        var stCopy = cloneJson(st);
        if (isTick) { delete stCopy.hidden; delete stCopy.leader; }
        if (!Object.keys(stCopy).length) return;
        ops.push({
          op: "style_text",
          element_id: eid,
          semantic_role: em.semantic_role,
          label_text: em.text || "",
          entity: em.primary_token || null,
          style: stCopy,
        });
      });

      Object.keys(doc.leaderStyles || {}).forEach(function (eid) {
        var em = crys.elMeta[eid];
        if (em && em.tag === "text") ops.push({ op: "style_leader", element_id: eid, semantic_role: em.semantic_role,
          label_text: em.text || "", style: cloneJson(doc.leaderStyles[eid]) });
      });

      Object.keys(doc.textOverrides || {}).forEach(function (eid) {
        var em = crys.elMeta[eid];
        if (!em || em.edit_policy === "geometry_locked" || em.semantic_role === "axis_tick") return;
        // Skip data_label text overrides (gated by fidelity_gate); emit safe title/axis/strip/guide edits
        if (em.semantic_role === "data_label") return;
        ops.push({
          op: "edit_text_content",
          element_id: eid,
          semantic_role: em.semantic_role,
          orig_text: em.text || "",
          text: String(doc.textOverrides[eid] || ""),
        });
      });

      (doc.callouts || []).forEach(function (co) {
        var em = co.elementId ? crys.elMeta[co.elementId] : null;
        var cop = {
          op: "add_callout",
          text: co.text || "",
          offset_pt: [Number((co.labelX - co.anchorX).toFixed(2)), Number((co.labelY - co.anchorY).toFixed(2))],
          color: co.color || "#131822",
          font_size: Number(co.fontSize || 8.6),
          line_style: co.lineStyle || "straight",
          arrow_head: co.arrowHead || "dot",
        };
        if (em && em.primary_token) cop.entities = [em.primary_token];
        else cop.anchor_pt = [Number(co.anchorX), Number(co.anchorY)];
        ops.push(cop);
      });

      (doc.brackets || []).forEach(function (br) {
        ops.push({
          op: "add_significance_bracket",
          x1: br.x1, x2: br.x2, y: br.y,
          tip_h1: br.tipH1, tip_h2: br.tipH2,
          label: br.label, color: br.color,
          stroke_width: br.strokeWidth, font_size: br.fontSize,
          style: br.style, dashed: Boolean(br.dashed),
        });
      });

      (doc.shapes || []).forEach(function (sh) {
        ops.push(Object.assign({ op: "add_annotation_shape" }, cloneJson(sh)));
      });

      (doc.freeTexts || []).forEach(function (ft) {
        ops.push(Object.assign({ op: "add_free_text" }, cloneJson(ft)));
      });

      (doc.insets || []).forEach(function (ins) {
        ops.push({
          op: "add_inset_zoom",
          panel_id: ins.panelId || "P1",
          src_box_pt: ins.srcBox,
          dst_box_pt: ins.dstBox,
          border_color: ins.borderColor || "#334155",
          show_connectors: ins.showConnectors !== false,
        });
      });

      return {
        format: "gloss-view-spec",
        schema_version: crys.schema_version || "1.3.0",
        view_id: o.viewId || "studio-custom",
        source_capture_id: crys.capture_id || null,
        profile: null,
        operations: ops,
        authorized_gates: [],
        created_at: new Date().toISOString().replace(/\.\d+Z$/, "Z"),
      };
    }

    function verificationLabel(res) {
      var first = (res.violations || [])[0];
      if (res.gate_status === "FAIL" && first) {
        if (first.kind === "leader_anchor_drift") return "引线锚点偏移 · " + Number(first.max_delta_pt).toFixed(4) + " pt";
        if (first.kind === "missing_leader") return "核验未通过 · 原图引线缺失";
        if (first.kind === "unmapped_mark_recolored") return "核验未通过 · 未映射的图元发生改色";
        if (first.kind === "stale_legend_color") return "核验未通过 · 图例与数据颜色不一致";
      }
      var label = { PASS: "几何核验通过", FAIL: "几何核验未通过", WARN: "需复核" }[res.gate_status] || "暂未核验";
      return label + (Number.isFinite(res.max_affine_residual_pt) ? " · Δ = " + res.max_affine_residual_pt.toFixed(4) + " pt" : "");
    }

    async function verifyCurrentSvgInBrowser(crys) {
      if (!crys) return null;
      var revision = crys.editRevision;
      var result;
      try {
        var svg = getCleanActiveSvgString();
        if (state.liveServer && typeof GlossDataAdapter !== "undefined") {
          result = await GlossDataAdapter.apiPostJson("/api/verify-canvas-svg", { figure_id: crys.figure_id, derived_svg: svg });
        } else {
          if (!crys.sceneElements || !crys.sceneElements.length) throw new Error("缺少图元信息，请用完整的源图核验");
          var core = window.GlossWasmCore;
          if (!core || !(await core.ensureLoaded())) throw new Error("核验引擎不可用，请用完整工作台打开图表");
          result = core.verifyView({
            asset_map: crys.assetMap, leaves: Object.values(crys.leafById || {}), elements: crys.sceneElements || [],
            orig_svg: crys.origSvg, derived_svg: svg, authorized_gates: [], tol_pt: 0.05, allow_label_move: true,
          });
          var violations = GlossLeaderEditor.checkAnchors(crys, svg);
          if (violations.length) {
            result.ok = false;
            result.gate_status = "FAIL";
            result.violations = violations.concat(result.violations || []);
          }
        }
        if (!result || !result.gate_status) throw new Error("未收到核验结果，请检查连接后重试");
        if (result.gate_status === "PASS" && !(result.checked_primitives > 0)) {
          result = { ok: false, gate_status: "NOT_RUN", message: "没有可核验的图元，请载入含图元信息的源图" };
        }
      } catch (err) {
        result = { ok: false, gate_status: "NOT_RUN", message: err.message || "核验未完成，请重试" };
      }
      if (getActiveCrystal() !== crys || revision !== crys.editRevision) return null;
      state.studioLastReceipt = Object.assign({ figId: crys.figure_id }, result);
      renderDock();
      showToast(verificationLabel(result));
      return result;
    }

    function promoteToVerifiedView(crys, viewId) {
      if (!crys || !state.liveServer) return Promise.resolve(null);
      var spec = compileToViewSpec(crys, { viewId: viewId || "studio-custom" });
      if (!spec.operations.length) {
        showToast("当前尚未做任何排版或样式修改");
        return Promise.resolve(null);
      }
      var req = (typeof GlossDataAdapter !== "undefined" && GlossDataAdapter.apiPostJson)
        ? GlossDataAdapter.apiPostJson("/api/promote-canvas-edits", {
            figure_id: crys.figure_id,
            view_id: spec.view_id,
            operations: spec.operations,
          })
        : fetch("/api/promote-canvas-edits", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ figure_id: crys.figure_id, view_id: spec.view_id, operations: spec.operations }),
          }).then(function (r) { return r.json(); });

      return req.then(function (res) {
        state.studioLastReceipt = Object.assign({ figId: crys.figure_id }, res);
        if (res && res.ok) {
          showToast("已保存视图「" + res.view_id + "」 · " + verificationLabel(res));
          if (typeof GlossDataAdapter !== "undefined" && GlossDataAdapter.reloadFigureScene) {
            GlossDataAdapter.reloadFigureScene(crys.figure_id).then(function () { renderAll(); });
          } else {
            renderDock();
          }
        } else {
          renderDock();
          showToast("固化失败：" + ((res && (res.summary || res.error_code)) || "校验未通过"));
        }
        return res;
      }).catch(function (err) {
        showToast("固化请求失败：" + String(err));
        return null;
      });
    }

    /* ===== P2: MULTI-PANEL FIGURE PLATE COMPOSER & VECTOR SVG/PNG/PDF EXPORTER ===== */
    var PLATE_PRESETS = [
      { id: "nature-single", label: "Nature 单栏 (89 mm)", width_mm: 89 },
      { id: "nature-1.5", label: "Nature 1.5栏 (120 mm)", width_mm: 120 },
      { id: "cell-double", label: "Cell 全宽 (174 mm)", width_mm: 174 },
      { id: "nature-double", label: "Nature 双栏 (183 mm)", width_mm: 183 },
      { id: "slide-wide", label: "PPT 宽屏 (254 mm)", width_mm: 254 },
    ];

    function getDefaultPlateConfig() {
      var act = getActiveCrystal();
      if (act && act.editDoc && act.editDoc.plateConfig && Array.isArray(act.editDoc.plateConfig.rows) && act.editDoc.plateConfig.rows.length) {
        return act.editDoc.plateConfig;
      }
      var figs = state.figureOrder.slice(0, 6);
      var rows = [];
      if (figs.length <= 2) {
        rows.push(figs.map(function (f) { return { figId: f, weight: 1 }; }));
      } else {
        var mid = Math.ceil(figs.length / 2);
        rows.push(figs.slice(0, mid).map(function (f) { return { figId: f, weight: 1 }; }));
        rows.push(figs.slice(mid).map(function (f) { return { figId: f, weight: 1 }; }));
      }
      return {
        preset: "nature-double",
        width_mm: 183,
        gap_mm: 4,
        margin_mm: 4,
        unifyFontPt: 0,
        labelStyle: "bold-upper", // "bold-upper" | "paren-lower" | "lower" | "none"
        labelFontSize: 10,
        rows: rows,
      };
    }

    function savePlateConfig(cfg) {
      var act = getActiveCrystal();
      if (!act) return;
      act.editDoc = ensureEditDocShape(act.editDoc);
      act.editDoc.plateConfig = cloneJson(cfg);
      scheduleSaveCanvasEdits(act);
    }

    function _namespaceSvgIds(svgStr, prefix) {
      var ids = {};
      svgStr.replace(/\bid="([^"]+)"/g, function (_m, idVal) { ids[idVal] = true; return _m; });
      var out = svgStr;
      Object.keys(ids).forEach(function (oldId) {
        var esc = oldId.replace(/[.*+?^${}()|[\]\\]/g, "\\$&");
        var nextId = prefix + oldId;
        out = out.replace(new RegExp('id="' + esc + '"', "g"), 'id="' + nextId + '"');
        out = out.replace(new RegExp("url\\(#" + esc + "\\)", "g"), "url(#" + nextId + ")");
        out = out.replace(new RegExp('(xlink:href|href)="#' + esc + '"', "g"), '$1="#' + nextId + '"');
      });
      return out;
    }

    function _getCleanSvgForFigure(fid, unifyTargetPt, renderedWpt) {
      var crys = state.crystals[fid];
      if (!crys) return null;
      var rawMarkup = getActiveSvgMarkup(crys);
      if (!rawMarkup) return null;
      var tmp = document.createElement("div");
      tmp.innerHTML = rawMarkup;
      var clone = tmp.querySelector("svg");
      if (!clone) return null;
      prepareSafeSvgViewport(crys, clone);
      applyEditDocToSvg(crys, clone);
      ["#gloss-ui-overlay", "#gloss-comments-overlay", "#gloss-snap-guides", "#gloss-grammar-overlay", "#gloss-grammar-hover-layer", "#gloss-coach-beacon", "#gloss-studio-handles"].forEach(function (sel) {
        var n = clone.querySelector(sel);
        if (n) n.remove();
      });
      var vb = String(clone.getAttribute("viewBox") || ("0 0 " + crys.widthPt + " " + crys.heightPt)).trim().split(/\s+/).map(Number);
      var vx = isFinite(vb[0]) ? vb[0] : 0, vy = isFinite(vb[1]) ? vb[1] : 0;
      var vw = (isFinite(vb[2]) && vb[2] > 0) ? vb[2] : crys.widthPt;
      var vh = (isFinite(vb[3]) && vb[3] > 0) ? vb[3] : crys.heightPt;

      // Cross-panel physical font unification: normalize text font sizes so every panel prints at consistent physical pt!
      if (unifyTargetPt > 0 && renderedWpt > 10 && vw > 10) {
        var scaleRatio = vw / renderedWpt; // SVG user units per printed pt
        var targetVbPx = unifyTargetPt * scaleRatio;
        clone.querySelectorAll("text").forEach(function (tx) {
          var eid = tx.getAttribute("data-gloss-el");
          var em = eid ? crys.elMeta[eid] : null;
          if (em && em.semantic_role === "data_mark") return;
          var roleMult = (em && em.semantic_role === "plot_title") ? 1.18 : ((em && em.semantic_role === "axis_title") ? 1.05 : 0.92);
          tx.style.fontSize = Math.max(5.5, Math.min(24, targetVbPx * roleMult)).toFixed(2) + "px";
          tx.removeAttribute("textLength");
          tx.removeAttribute("lengthAdjust");
        });
      }

      return {
        svgEl: clone,
        vx: vx, vy: vy, vw: vw, vh: vh,
        innerXml: _namespaceSvgIds(new XMLSerializer().serializeToString(clone), "glp_" + fid.replace(/[^a-zA-Z0-9]/g, "_") + "_"),
      };
    }

    function composePlateSvg(cfgOverride) {
      var cfg = cfgOverride || getDefaultPlateConfig();
      var mmToPt = 72 / 25.4;
      var pageWpt = Number(cfg.width_mm || 183) * mmToPt;
      var gapPt = Number(cfg.gap_mm !== undefined ? cfg.gap_mm : 4) * mmToPt;
      var marginPt = Number(cfg.margin_mm !== undefined ? cfg.margin_mm : 4) * mmToPt;
      var innerW = Math.max(80, pageWpt - marginPt * 2);
      var lblStyle = cfg.labelStyle || "bold-upper";
      var lblFs = Number(cfg.labelFontSize || 10);
      var unifyPt = Number(cfg.unifyFontPt || 0);

      var rows = (cfg.rows || []).filter(function (r) { return Array.isArray(r) && r.some(function (c) { return state.crystals[c.figId]; }); });
      if (!rows.length) return "";

      var curY = marginPt;
      var letterIdx = 0;
      var bodyParts = [];

      rows.forEach(function (row) {
        var validCells = row.filter(function (c) { return Boolean(state.crystals[c.figId]); });
        if (!validCells.length) return;
        var sumW = validCells.reduce(function (s, c) { return s + Math.max(0.25, Number(c.weight || 1)); }, 0);
        var availRowW = innerW - gapPt * (validCells.length - 1);
        var rowH = 0;
        var placed = [];
        var curX = marginPt;

        validCells.forEach(function (cell) {
          var wFrac = Math.max(0.25, Number(cell.weight || 1)) / sumW;
          var cellW = availRowW * wFrac;
          var info = _getCleanSvgForFigure(cell.figId, unifyPt, cellW);
          if (!info) return;
          var cellH = cellW * (info.vh / Math.max(1, info.vw));
          if (cellH > rowH) rowH = cellH;
          placed.push({ cell: cell, info: info, x: curX, w: cellW, h: cellH });
          curX += cellW + gapPt;
        });

        placed.forEach(function (pl) {
          var letter = String.fromCharCode(65 + (letterIdx++ % 26));
          var badgeTxt = lblStyle === "none" ? "" : (lblStyle === "paren-lower" ? ("(" + letter.toLowerCase() + ")") : (lblStyle === "lower" ? letter.toLowerCase() : letter));
          // Embed panel as a cleanly positioned nested <svg> preserving 100% vector precision & isolated coordinate space!
          var innerRoot = pl.info.innerXml.replace(/^<svg\b[^>]*>/, "").replace(/<\/svg>\s*$/, "");
          var yOff = curY + (rowH - pl.h) * 0.5;
          bodyParts.push(
            '<g data-gloss-plate-panel="' + escHtml(pl.cell.figId) + '">' +
              '<svg x="' + pl.x.toFixed(2) + '" y="' + yOff.toFixed(2) + '" width="' + pl.w.toFixed(2) + '" height="' + pl.h.toFixed(2) + '" viewBox="' + pl.info.vx + " " + pl.info.vy + " " + pl.info.vw + " " + pl.info.vh + '">' +
                innerRoot +
              "</svg>" +
              (badgeTxt
                ? '<text x="' + (pl.x + 1.5).toFixed(2) + '" y="' + (curY + lblFs * 0.92).toFixed(2) + '" font-family="Arial, Helvetica, sans-serif" font-size="' + lblFs.toFixed(1) + '" font-weight="700" fill="#111111">' + escHtml(badgeTxt) + "</text>"
                : "") +
            "</g>"
          );
        });
        curY += rowH + gapPt;
      });

      var totalHpt = Math.max(60, curY - gapPt + marginPt);
      var totalHmm = totalHpt / mmToPt;
      return (
        '<?xml version="1.0" encoding="UTF-8"?>\n' +
        '<svg xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink" ' +
          'width="' + Number(cfg.width_mm || 183).toFixed(2) + 'mm" height="' + totalHmm.toFixed(2) + 'mm" ' +
          'viewBox="0 0 ' + pageWpt.toFixed(2) + " " + totalHpt.toFixed(2) + '">\n' +
          '<rect x="0" y="0" width="' + pageWpt.toFixed(2) + '" height="' + totalHpt.toFixed(2) + '" fill="#FFFFFF"/>\n' +
          bodyParts.join("\n") + "\n</svg>"
      );
    }

    function exportSvgStringAsPng(svgStr, filename, dpi, transparent) {
      if (!svgStr) return;
      var mVb = svgStr.match(/viewBox="([^"]+)"/);
      var vb = mVb ? mVb[1].trim().split(/\s+/).map(Number) : [0, 0, 500, 360];
      var outW = vb[2] || 500, outH = vb[3] || 360;
      var scale = (dpi || 300) / 72;
      var w = Math.min(10000, Math.round(outW * scale)), h = Math.min(10000, Math.round(outH * scale));
      var img = new Image();
      var url = URL.createObjectURL(new Blob([svgStr], { type: "image/svg+xml;charset=utf-8" }));
      img.onload = function () {
        var cv = document.createElement("canvas");
        cv.width = w; cv.height = h;
        var ctx = cv.getContext("2d");
        if (!transparent) { ctx.fillStyle = "#ffffff"; ctx.fillRect(0, 0, w, h); }
        ctx.drawImage(img, 0, 0, w, h);
        URL.revokeObjectURL(url);
        cv.toBlob(function (blob) {
          if (blob) triggerDownload(blob, filename);
          showToast("已导出 " + (dpi || 300) + " DPI 高清图：" + filename);
        }, "image/png");
      };
      img.onerror = function () { URL.revokeObjectURL(url); showToast("位图渲染失败，请改用矢量 SVG 导出"); };
      img.src = url;
    }

    function exportSvgStringAsPdf(svgStr, filename) {
      if (!svgStr) return;
      if (state.liveServer && typeof GlossDataAdapter !== "undefined" && GlossDataAdapter.apiPostJson) {
        fetch("/api/export-figure", {
          method: "POST",
          headers: Object.assign({ "Content-Type": "application/json" }, (window.__GLOSS_LOCAL_ENGINE__ && window.__GLOSS_LOCAL_ENGINE__.token) ? { "X-Gloss-Token": window.__GLOSS_LOCAL_ENGINE__.token } : {}),
          body: JSON.stringify({ format: "pdf", svg: svgStr, filename: filename }),
        }).then(function (r) {
          if (r.ok && (r.headers.get("content-type") || "").indexOf("application/pdf") >= 0) {
            return r.blob().then(function (blob) {
              triggerDownload(blob, filename);
              showToast("已通过本地引擎导出出版级矢量 PDF：" + filename);
            });
          }
          return _printVectorPdfFallback(svgStr, filename);
        }).catch(function () { _printVectorPdfFallback(svgStr, filename); });
        return;
      }
      _printVectorPdfFallback(svgStr, filename);
    }

    function _printVectorPdfFallback(svgStr, title) {
      var w = window.open("", "_blank");
      if (!w) { showToast("请允许浏览器弹窗以使用矢量打印导出 PDF，或先下载 SVG"); return; }
      w.document.open();
      w.document.write(
        '<!DOCTYPE html><html><head><meta charset="utf-8"><title>' + escHtml(title || "Gloss Figure") + "</title>" +
        "<style>@page{margin:0;size:auto;}body{margin:0;display:flex;justify-content:center;align-items:flex-start;background:#fff;}svg{max-width:100%;height:auto;}</style>" +
        "</head><body>" + svgStr + "<script>setTimeout(function(){window.print();},180);<\/script></body></html>"
      );
      w.document.close();
      showToast("已打开纯净矢量打印页，选择「另存为 PDF」即可输出印刷级矢量 PDF");
    }

    function mountShellChrome() {
      var tools = document.getElementById("stage-tools");
      if (tools && !document.getElementById("studio-edit-toolbar")) {
        var bar = document.createElement("div");
        bar.className = "studio-edit-toolbar";
        bar.id = "studio-edit-toolbar";
        bar.setAttribute("role", "toolbar");
        bar.setAttribute("aria-label", "矢量出版编辑工具");
        bar.innerHTML =
          '<button class="studio-tool-btn" data-st-tool="text" type="button" title="自由富文本框：支持 *斜体*、^上标^、_下标_ (T)">' + ico("typeText", "sm") + "<span>文本</span></button>" +
          '<button class="studio-tool-btn" data-st-tool="bracket" type="button" title="拖拽添加科研显著性括号与星号 (S)">' + ico("bracket", "sm") + "<span>显著性</span></button>" +
          '<span class="studio-tool-sep"></span>' +
          '<button class="studio-tool-btn" data-st-tool="shape" data-st-shape="rect" type="button" title="绘制高亮矩形框 (R)">' + ico("shapeRect", "sm") + "<span>框</span></button>" +
          '<button class="studio-tool-btn" data-st-tool="shape" data-st-shape="ellipse" type="button" title="绘制圈选椭圆">' + ico("shapeEllipse", "sm") + "<span>圆</span></button>" +
          '<button class="studio-tool-btn" data-st-tool="shape" data-st-shape="arrow" type="button" title="绘制指向箭头">' + ico("arrowDiag", "sm") + "<span>箭头</span></button>" +
          '<button class="studio-tool-btn" data-st-tool="inset" type="button" title="拖拽框选局部放大插图 (Z)">' + ico("zoomInBox", "sm") + "<span>放大图</span></button>" +
          '<button class="studio-tool-btn" data-st-tool="legend" type="button" title="整组拖拽图例到空白区 (L)">' + ico("legendBox", "sm") + "<span>图例</span></button>";
        tools.appendChild(bar);
        bar.querySelectorAll("[data-st-tool]").forEach(function (btn) {
          btn.addEventListener("click", function () {
            var tool = btn.getAttribute("data-st-tool");
            var sk = btn.getAttribute("data-st-shape") || undefined;
            var same = state.editTool === tool && (!sk || state.shapeKind === sk);
            setEditTool(same && tool !== "select" ? "select" : tool, { shapeKind: sk });
            var hints = {
              text: "自由富文本：点击画布任意位置添加可编辑文本（支持 *斜体* / ^上标^ / _下标_）",
              callout: "引线标注：点击数据点添加物理锁定引线，或在空白处拖拽画自由箭头",
              bracket: "显著性括号：在图上横向拖拽拉出科研显著性门形括号",
              shape: "高亮图形：在图上拖拽绘制非破坏性高亮标注",
              inset: "局部放大图：在密集区拖拽框选区域，自动生成矢量局部放大插图",
              legend: "整组图例：直接拖动图例到面板空白处",
            };
            if (hints[state.editTool]) showToast(hints[state.editTool]);
          });
        });
      }

      // Upgrade inline-editor to multiline rich text editor with formatting bar
      var ieBox = document.getElementById("inline-editor");
      if (ieBox && !ieBox.querySelector(".ie-rich-bar")) {
        ieBox.innerHTML =
          '<div class="ie-rich-bar">' +
            '<button class="ie-rich-btn" data-ie-wrap="**" type="button" title="粗体"><strong>B</strong></button>' +
            '<button class="ie-rich-btn" data-ie-wrap="*" type="button" title="斜体（如基因名 *TP53*）"><em>I</em></button>' +
            '<button class="ie-rich-btn" data-ie-wrap="^" type="button" title="上标（如 10^-4^）">x²</button>' +
            '<button class="ie-rich-btn" data-ie-wrap="_" type="button" title="下标（如 log_2_）">x₂</button>' +
            ["×", "±", "μ", "α", "β", "≤", "≥"].map(function (sym) {
              return '<button class="ie-rich-btn" data-ie-ins="' + sym + '" type="button">' + sym + "</button>";
            }).join("") +
          "</div>" +
          '<textarea id="inline-editor-input" class="inline-editor-ta" rows="2" placeholder="支持 *斜体*、**粗体**、^上标^、_下标_ 与 Shift+Enter 换行"></textarea>' +
          '<div class="ie-footer"><span>Enter 确认 · Shift+Enter 换行 · Esc 取消</span><div style="display:flex;gap:5px;"><button id="inline-editor-cancel" class="btn sm" type="button">取消</button><button id="inline-editor-ok" class="btn ink sm" type="button">确定</button></div></div>';
        ieBox.querySelectorAll("[data-ie-wrap]").forEach(function (b) {
          b.addEventListener("click", function () { var tk = b.getAttribute("data-ie-wrap"); applyRichFormatWrap(tk, tk); });
        });
        ieBox.querySelectorAll("[data-ie-ins]").forEach(function (b) {
          b.addEventListener("click", function () { applyRichFormatWrap(b.getAttribute("data-ie-ins"), ""); });
        });
      }
    }

    function mountExportCards(slotEl, crys, closeFn) {
      if (!slotEl || !crys) return;
      slotEl.innerHTML =
        exportOption("exp-pdf", "fileText", "PDF 矢量图", state.liveServer ? "下载打印文件" : "通过打印窗口另存为 PDF") +
        exportOption("exp-png600", "download", "PNG 高清图", "600 DPI · 印刷") +
        exportOption("exp-view-spec", "sliders", "样式规范 · JSON", "保存可重放的视图设置") +
        (state.figureOrder.length > 1 ? exportOption("exp-plate-svg", "layers", "多图合版 · SVG", "合并项目中的图表") : "");
      slotEl.querySelector("#exp-pdf").addEventListener("click", function () {
        if (closeFn) closeFn();
        exportSvgStringAsPdf(getCleanActiveSvgString(), crys.figure_id + ".pdf");
      });
      slotEl.querySelector("#exp-png600").addEventListener("click", function () {
        exportSvgStringAsPng(getCleanActiveSvgString(), crys.figure_id + "_600dpi.png", 600, false);
        if (closeFn) closeFn();
      });
      var bP = slotEl.querySelector("#exp-plate-svg");
      if (bP) bP.addEventListener("click", function () {
        if (closeFn) closeFn();
        var svgP = composePlateSvg();
        if (svgP) { triggerDownload(new Blob([svgP], { type: "image/svg+xml;charset=utf-8" }), "figure_plate.svg"); showToast("已导出多图合版矢量 SVG"); }
      });
      slotEl.querySelector("#exp-view-spec").addEventListener("click", function () {
        if (closeFn) closeFn();
        var sp = compileToViewSpec(crys, { viewId: "studio-custom" });
        triggerDownload(new Blob([JSON.stringify(sp, null, 2)], { type: "application/json;charset=utf-8" }), crys.figure_id + ".view-spec.json");
        showToast("已导出可跨版本重放视图规范 (.view-spec.json)");
      });
    }

    return {
      PALETTES: PALETTES,
      JOURNAL_PRESETS: JOURNAL_PRESETS,
      PLATE_PRESETS: PLATE_PRESETS,
      mountShellChrome: mountShellChrome,
      mountExportCards: mountExportCards,
      normalizeHex: normalizeHex,
      encodeVerticalRampPngDataUri: encodeVerticalRampPngDataUri,
      hasRichMarkup: hasRichMarkup,
      stripRichMarkup: stripRichMarkup,
      renderRichSvgText: renderRichSvgText,
      extractScalesModel: extractScalesModel,
      extractGuideLeaves: extractGuideLeaves,
      extractRoleSummary: extractRoleSummary,
      applyToSvg: applyToSvg,
      renderEnhancedCallouts: renderEnhancedCallouts,
      renderStudioHandles: renderStudioHandles,
      openRichInlineEditor: openRichInlineEditor,
      commitRichInlineEditor: commitRichInlineEditor,
      applyRichFormatWrap: applyRichFormatWrap,
      setEditTool: setEditTool,
      syncStudioToolbar: syncStudioToolbar,
      handleStageMouseDown: handleStageMouseDown,
      duplicateSelected: duplicateSelected,
      deleteSelectedAnnotation: deleteSelectedAnnotation,
      nudgeSelectedStudioItem: nudgeSelectedStudioItem,
      renderStudioDock: renderStudioDock,
      compileToViewSpec: compileToViewSpec,
      verifyCurrentSvgInBrowser: verifyCurrentSvgInBrowser,
      promoteToVerifiedView: promoteToVerifiedView,
      getDefaultPlateConfig: getDefaultPlateConfig,
      savePlateConfig: savePlateConfig,
      composePlateSvg: composePlateSvg,
      exportSvgStringAsPng: exportSvgStringAsPng,
      exportSvgStringAsPdf: exportSvgStringAsPdf,
    };
  })();
