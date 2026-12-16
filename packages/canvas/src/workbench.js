  /* Extra entry points for the multi-file app and the full offline canvas.
   * Single-figure review packages need none of the example or directory adapters. */
  function initWorkbench() {
    document.getElementById("inp-review-import").multiple = true;
    document.getElementById("start-formats").textContent = "多选 .gloss.html 或 .gloss.zip 可并排对照，也可打开 .gloss 文件夹";
    var sample = document.getElementById("btn-sample");
    if (!state.isEmbedded && !GlossDataAdapter.isLocalEngine()) {
      sample.hidden = false;
      var demo = exampleProject();
      var img = document.createElement("img");
      img.src = "data:image/svg+xml;charset=utf-8," + encodeURIComponent(demo.bundle_files["scene/scene.svg"].text);
      img.alt = "三组模拟样本的散点分布";
      sample.innerHTML = '<span class="sample-foot"><span><strong>打开交互示例</strong><small>模拟数据 · 2 张关联图</small></span>' + ico("arrow", "lg") + '</span>';
      sample.prepend(img);
      sample.onclick = function () { openLocalEnvelope(demo); };
    }
    wireTouchViewport(document.getElementById("stage-viewport"));
    restorePreferences();
  }

  // Deterministic paired observations. The preview and the interactive example
  // use exactly the same marks, table rows and identifiers.
  function exampleProject() {
    var seed = 312;
    function random() {
      seed = (seed * 16807) % 2147483647;
      return seed / 2147483647;
    }
    function jitter() { return random() + random() + random() + random() - 2; }
    var groups = ["A", "B", "C"], colors = ["#405ae0", "#f18b4c", "#0c9b8d"];
    var rows = [];
    for (var i = 0; i < 180; i++) {
      var g = i % 3;
      var x = [25, 52, 74][g] + jitter() * 14;
      var y = [34, 70, 40][g] + jitter() * 15 + (x - [25, 52, 74][g]) * [0.6, -0.36, 0.66][g];
      rows.push(["S" + String(i + 1).padStart(3, "0"), groups[g], x.toFixed(2), y.toFixed(2), (x * 0.58 + y * 0.32 + jitter() * 12).toFixed(2)]);
    }
    function figure(id, axis, title) {
      var fields = ["sample", "group", "X", "Y", "Z"];
      var map = {
        page: { width_pt: 600, height_pt: 392, engine: "SVG" },
        schema_version: "1.4.0", capture_id: "gloss-demo-" + id,
        scene: { role_contracts: { data_mark: { locked: ["geometry"], editable: ["fill"] } } },
        lineage: [{ leaf_id: "L001", panel_id: "P1", table_id: "raw", layer_id: 1, semantic_role: "data_mark" }],
        ir: { panels: [{ panel_id: "P1", bbox_pt: [62, 58, 562, 338] }], layers: [{ layer_id: 1, geom: "GeomPoint", raw_table: "raw", built_table: "raw", aes: { x: "X", y: fields[axis], colour: "group" } }] },
        entities: [{ name: "sample", bindings: [{ table_id: "raw", column: "sample" }] }],
      };
      var svg = '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 600 392" font-family="sans-serif" font-size="12" fill="#566483">' +
        '<rect width="600" height="392" fill="white"/><text x="28" y="36" font-size="20" font-weight="600" fill="#182445" data-gloss-el="title">' + title + '</text>';
      groups.forEach(function (name, j) {
        svg += '<circle cx="' + (438 + j * 50) + '" cy="30" r="5" fill="' + colors[j] + '"/><text x="' + (449 + j * 50) + '" y="35" font-size="14">' + name + '</text>';
      });
      for (var t = 0; t <= 100; t += 20) {
        var px = 62 + t * 5, py = 338 - t * 2.8;
        svg += '<path d="M62 ' + py + 'H562M' + px + ' 58V338" stroke="#e5eaf5"/><text x="51" y="' + (py + 4) + '" text-anchor="end">' + t + '</text><text x="' + px + '" y="358" text-anchor="middle">' + t + '</text>';
      }
      svg += '<text x="312" y="381" text-anchor="middle">X</text><text x="13" y="200">' + fields[axis] + '</text>';
      var els = [{ element_id: "title", tag: "text", anchor_x: 28, anchor_y: 36, font_size: 20 }];
      svg += '<g id="L001">';
      rows.forEach(function (row, j) {
        var x = 62 + Number(row[2]) * 5, y = 338 - Number(row[axis]) * 2.8;
        var color = colors[j % 3];
        svg += '<circle data-gloss-el="' + row[0] + '" cx="' + x + '" cy="' + y + '" r="5.4" fill="' + color + '" fill-opacity=".83" stroke="white" stroke-width=".85"/>';
        els.push({ tag: "circle", element_id: row[0], leaf_id: "L001", built_row_id: j + 1, fill: color, part_role: "data_mark",
          bbox_x0: x - 5.4, bbox_y0: y - 5.4, bbox_x1: x + 5.4, bbox_y1: y + 5.4 });
      });
      // Two bound labels demonstrate editing without introducing more data marks.
      svg += "</g>";
      var texts = [{ element_id: "title", text: title, semantic_role: "plot_title", font_size: 20 }];
      var leaves = [{ leaf_id: "L001", semantic_role: "data_mark" }];
      map.scene.label_links = [];
      map.scene.role_contracts.leader_line = {
        locked: ["target_anchor_coord"], gated: ["leader_visibility"],
        editable: ["label_endpoint", "stroke_color", "stroke_width", "stroke_dasharray"],
      };
      [88, 162].forEach(function (n, i) {
        var row = rows[n - 1], sid = row[0], direction = i ? 1 : -1;
        var x = 62 + Number(row[2]) * 5, y = 338 - Number(row[axis]) * 2.8;
        var lx = x + direction * 32, ly = y - 16;
        var tid = "label-" + sid, lid = "leader-" + sid;
        var textLeaf = "L00" + (3 + 2 * i), lineLeaf = "L00" + (2 + 2 * i);
        map.scene.label_links.push({ label_element_id: tid, leader_element_id: lid, target_anchor_pt: [x, y], built_row_id: n });
        [lineLeaf, textLeaf].forEach(function (leaf, idx) {
          var role = idx ? "data_label" : "leader_line";
          leaves.push({ leaf_id: leaf, semantic_role: role, edit_policy: "movable" });
          map.lineage.push({ leaf_id: leaf, panel_id: "P1", table_id: "raw", layer_id: 1, semantic_role: role });
        });
        var label = { tag: "text", element_id: tid, text: sid, leaf_id: textLeaf, part_role: "label",
          semantic_role: "data_label", font_size: 10, built_row_id: n, anchor_x: lx, anchor_y: ly + 3,
          bbox_x0: lx - 12, bbox_x1: lx + 12, bbox_y0: ly - 5, bbox_y1: ly + 5 };
        texts.push(label);
        els.push(label, { tag: "line", element_id: lid, leaf_id: lineLeaf, part_role: "leader", built_row_id: n });
        svg += '<g id="' + lineLeaf + '"><line data-gloss-el="' + lid + '" x1="' + (x + direction * 7) + '" y1="' + (y - 3.5) +
          '" x2="' + (x + direction * 19) + '" y2="' + (y - 9.5) + '" stroke="#64748b" stroke-width="0.9"/></g>' +
          '<g id="' + textLeaf + '"><text data-gloss-el="' + tid + '" text-anchor="middle" x="' + lx + '" y="' + (ly + 3) +
          '" font-size="10" font-weight="600" fill="' + colors[(n - 1) % 3] + '">' + sid + '</text></g>';
      });
      return {
        figure_id: id, example: true, capture_id: "gloss-demo-" + id, title: title, workspace: {},
        bundle_files: {
          "asset-map.json": { text: JSON.stringify(map) },
          "scene/elements.json": { text: JSON.stringify(els) },
          "scene/texts.json": { text: JSON.stringify(texts) },
          "scene/leaves.json": { text: JSON.stringify(leaves) },
          "scene/scene.svg": { text: svg + "</svg>" },
          "tables/raw.csv": { text: [fields].concat(rows).map(function (r) { return r.join(","); }).join("\n") },
        },
      };
    }
    return Object.assign(figure("sample_xy", 3, "样本分布 · X 与 Y"), {
      format: "gloss-living-crystal", primary_figure_id: "sample_xy", example: true,
      project_crystals: { sample_xy: { $ref_primary: true }, sample_xz: figure("sample_xz", 4, "样本分布 · X 与 Z") },
    });
  }

  // Browser-only preferences contain no figure data or file handles.
  function restorePreferences() {
    try {
      var prefs = JSON.parse(localStorage.getItem("gloss.interface.v1") || "{}");
      if (prefs.theme === "dark") {
        state.theme = "dark";
        document.documentElement.dataset.theme = "dark";
        document.getElementById("btn-theme").innerHTML = ico("sun");
      }
      if (prefs.dock >= 280 && prefs.dock <= 600) state.dockWidth = Number(prefs.dock);
      if (prefs.drawer >= 130) state.drawerHeight = Math.min(Number(prefs.drawer), window.innerHeight * 0.55);
      state.hintBarDismissed = prefs.hideHint === true;
    } catch (e) {}
  }

  function savePreferences() {
    try {
      localStorage.setItem("gloss.interface.v1", JSON.stringify({
        theme: state.theme, dock: state.dockWidth, drawer: state.drawerHeight, hideHint: state.hintBarDismissed,
      }));
    } catch (e) {}
  }

  // Keep native taps (including SVG mark clicks). For two fingers, anchor the
  // scale to the moving midpoint. One finger pans only when zoomed or in Hand.
  function wireTouchViewport(vp) {
    var prev = null, pinch = false;
    function measure(touches) {
      var a = touches[0], b = touches[1] || a;
      return { x: (a.clientX + b.clientX) / 2, y: (a.clientY + b.clientY) / 2, d: Math.max(1, Math.hypot(a.clientX - b.clientX, a.clientY - b.clientY)) };
    }
    vp.addEventListener("touchstart", function (ev) {
      if (!state.activeFigId || ev.target.closest("button, input, .board-bar")) return;
      prev = measure(ev.touches);
      if (ev.touches.length >= 2) { pinch = true; ev.preventDefault(); }
    }, { passive: false });
    vp.addEventListener("touchmove", function (ev) {
      if (!prev) return;
      if (!pinch && !state.panTool && (state.zoom <= 1 || state.brushTool || state.commentTool ||
          (state.uiMode === "edit" && ev.target.closest("[data-leader-hit],text[data-gloss-el]")))) return;
      ev.preventDefault();
      var next = measure(ev.touches);
      if (pinch) zoomAtClientPoint(state.zoom * next.d / prev.d, prev.x, prev.y);
      state.panX += next.x - prev.x;
      state.panY += next.y - prev.y;
      applyViewportTransform({ panning: true });
      prev = next;
    }, { passive: false });
    function reset() { prev = null; pinch = false; }
    vp.addEventListener("touchend", reset);
    vp.addEventListener("touchcancel", reset);
  }

  // Reuse the project parser, sidecar loading and hash checks for read-only
  // folder input and browsers that only expose webkitGetAsEntry on drops.
  function readDirectoryFiles(files) {
    function directory(name) {
      var entries = new Map();
      return { kind: "directory", name: name, entries: entries, values: function () { return entries.values(); } };
    }
    var root = directory(files[0].webkitRelativePath.split("/")[0]);
    files.forEach(function (file) {
      var path = file.webkitRelativePath.split("/").slice(1, -1);
      var current = root;
      path.forEach(function (key) {
        if (!current.entries.has(key)) current.entries.set(key, directory(key));
        current = current.entries.get(key);
      });
      current.entries.set(file.name, { kind: "file", name: file.name, getFile: async function () { return file; } });
    });
    return GlossBrowserFS.mountDirectoryHandle(root);
  }

  function dropDirectory(dt) {
    var item = dt.items && dt.items.length === 1 && dt.items[0];
    if (!item || !item.webkitGetAsEntry) return false;
    var entry = item.webkitGetAsEntry();
    if (!entry || !entry.isDirectory) return false;
    function adapt(e) {
      if (e.isFile) return { kind: "file", name: e.name, getFile: function () { return new Promise(function (resolve, reject) { e.file(resolve, reject); }); } };
      return { kind: "directory", name: e.name, values: async function* () {
        var reader = e.createReader();
        while (true) {
          var batch = await new Promise(function (resolve, reject) { reader.readEntries(resolve, reject); });
          if (!batch.length) return;
          for (var child of batch) yield adapt(child);
        }
      } };
    }
    GlossBrowserFS.mountDirectoryHandle(adapt(entry)).then(openDirectoryEnvelope).catch(importFailed);
    return true;
  }

  // A web app links to its runtime. Inline just the portable assets, never the
  // bootstrap script (which may contain an engine URL or a session token).
  var portableTemplate;
  function standaloneTemplate(pristine) {
    if (portableTemplate) return portableTemplate;
    portableTemplate = (async function () {
      var root = pristine.cloneNode(true);
      var chunks = window.__GLOSS_WEBAPP_CONFIG__.chunks;
      var paths = [
        root.querySelector('link[rel="stylesheet"]').getAttribute("href"),
        root.querySelector('script[src*="vendor-core.js"]').getAttribute("src"),
        chunks["layout-engine"].js, chunks["dense-scatter"].js,
        root.querySelector('script[src*="app.js"]').getAttribute("src"),
      ];
      var assets = await Promise.all(paths.map(async function (path) {
        if (!/^assets\/(core\.css|vendor-core\.js|app\.js|chunks\/(layout-engine|dense-scatter)\.js)(\?v=[a-f0-9]+)?$/.test(path)) {
          throw new Error("无法确认离线资源");
        }
        var res = await fetch(path, { mode: "same-origin", redirect: "error" });
        if (!res.ok || /text\/html/.test(res.headers.get("Content-Type"))) throw new Error("无法读取 " + path);
        return res.text();
      }));
      var wasm = window.__GLOSS_WEBAPP_CONFIG__.wasmUrl;
      if (wasm && /^assets\/wasm\/gloss_core\.wasm(\?v=[a-f0-9]+)?$/.test(wasm) && typeof CompressionStream !== "undefined") {
        var response = await fetch(wasm, { mode: "same-origin", redirect: "error" });
        if (!response.ok || /text\/html/.test(response.headers.get("Content-Type"))) throw new Error("无法读取核验引擎");
        var zip = response.body.pipeThrough(new CompressionStream("gzip"));
        var bytes = new Uint8Array(await new Response(zip).arrayBuffer());
        var binary = "";
        for (var i = 0; i < bytes.length; i += 8192) binary += String.fromCharCode.apply(null, bytes.subarray(i, i + 8192));
        assets.splice(1, 0, 'window.__GLOSS_WASM_INLINE_B64__="' + btoa(binary) + '";');
      }
      root.querySelectorAll("link, script:not(#gloss-crystal-payload)").forEach(function (el) { el.remove(); });
      var css = document.createElement("style");
      css.textContent = assets.shift();
      root.querySelector("head").appendChild(css);
      assets.forEach(function (source) {
        var script = document.createElement("script");
        script.textContent = source.replace(/<\/script/gi, "<\\/script");
        root.querySelector("body").appendChild(script);
      });
      return root;
    })().catch(function (err) { portableTemplate = null; throw err; });
    return portableTemplate;
  }

  // Build an in-memory comparison from separately exported figures. Do not
  // assume common lineage or transfer a project's graph or agent session.
  async function openComparison(files) {
    var project = Object.create(null), primary, mode = "archive";
    for (var file of files) {
      if (!/\.(html?|zip)$/i.test(file.name)) throw new Error("对照时请选择单图 HTML 或 ZIP 文件");
      var env = /\.zip$/i.test(file.name) ? await GlossBrowserFS.importZipFile(file, true) : await readFigureHtml(file);
      var ids = Object.keys(env.project_crystals || {});
      if (ids.length > 1) throw new Error(file.name + " 已是多图项目，请单独打开");
      var id = env.primary_figure_id || ids[0] || env.figure_id;
      if (!id || id in Object.prototype) throw new Error(file.name + " 缺少有效的图表标识");
      if (project[id]) throw new Error("图表标识重复 " + id + "，请分别打开");
      var entry = (env.project_crystals || {})[id];
      var src = entry && !entry.$ref_primary ? entry : env;
      var bundle = src.bundle_files;
      if (!bundle || !(bundle["scene/scene.svg"] || bundle["assets/original.svg"])) throw new Error(file.name + " 缺少 SVG 图表");
      var figure = { figure_id: id, example: env.example, title: (entry && entry.title) || src.title || id };
      ["bundle_files", "capture_id", "parent_capture_id", "schema_version", "views", "workspace", "engine",
        "artifacts", "audit_summary", "capabilities", "perceptual_audit", "drop_xray"].forEach(function (key) {
        if (src[key] !== undefined) figure[key] = src[key];
      });
      if (env.share_mode === "public" || env.format === "gloss-derived-public") mode = "public";
      else if (mode === "archive" && (env.derived_package || env.share_mode === "review" || env.format === "gloss-derived-review")) mode = "review";
      if (!primary) primary = figure;
      project[id] = figure;
    }
    project[primary.figure_id] = { $ref_primary: true, title: primary.title };
    openLocalEnvelope(Object.assign({}, primary, {
      format: "gloss-living-crystal", comparison: true, primary_figure_id: primary.figure_id,
      share_mode: mode, derived_package: mode !== "archive", project_crystals: project,
    }));
    showToast("已打开 " + files.length + " 张图表" + (mode === "archive" ? "" : " · 沿用最严格的分享范围"));
  }

  // For streamed projects the rail needs just the SVG, never the full scene
  // (tables, metadata, views). Fetch only previews approaching the viewport.
  var thumbnailObserver;
  function watchRailPreview(node, crystal) {
    if (!GlossDataAdapter.isLocalEngine() || !window.IntersectionObserver) return;
    if (!thumbnailObserver) {
      thumbnailObserver = new IntersectionObserver(function (entries, observer) {
        entries.forEach(async function (entry) {
          if (!entry.isIntersecting) return;
          var placeholder = entry.target, current = placeholder._source;
          observer.unobserve(placeholder);
          if (!placeholder.isConnected || !current) return;
          var id = current.figure_id, maxSize = 1500000;
          try {
            var bytes = await GlossDataAdapter.readBinaryRange(id, "scene/scene.svg", 0, maxSize);
            if (!placeholder.isConnected || current !== state.crystals[id] || railImages.has(id) || bytes.byteLength > maxSize) return;
            var url = URL.createObjectURL(new Blob([bytes], { type: "image/svg+xml" }));
            railImages.set(id, { svg: current.origSvg, source: current, url: url });
            var img = new Image();
            img.alt = "";
            img.onerror = function () { if (img.isConnected) img.replaceWith(placeholder); };
            img.src = url;
            placeholder.parentNode.dataset.preview = url;
            placeholder.replaceWith(img);
          } catch (e) {
            placeholder.title = "预览不可用，点击加载图表";
          }
        });
      }, { root: document.getElementById("object-strip"), rootMargin: "80px" });
    }
    if (node._source !== crystal) {
      node._source = crystal;
      thumbnailObserver.observe(node);
    }
  }

  async function fetchTableText(figureId, tid) {
    if (!GlossDataAdapter.isLocalEngine()) throw new Error("需连接原项目才能读取全表");
    var rel = "tables/" + encodeURIComponent(tid) + ".csv";
    var bytes;
    try {
      bytes = await GlossDataAdapter.readBinaryRange(figureId, rel);
    } catch (err) {
      var compressed = await GlossDataAdapter.readBinaryRange(figureId, rel + ".gz");
      var stream = new Blob([compressed]).stream().pipeThrough(new DecompressionStream("gzip"));
      bytes = await new Response(stream).arrayBuffer();
    }
    return new TextDecoder().decode(bytes);
  }
