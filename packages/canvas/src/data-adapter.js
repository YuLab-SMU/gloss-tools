// @ts-check
  /* ===== UNIFIED DATA SOURCE ADAPTER (`GlossDataAdapter`) =====
   * Decouples the Canvas UI from its underlying transport so one codebase runs cleanly across:
   *   1. `local-engine`: Local `gloss-tools` HTTP/SSE server (`127.0.0.1`) with streaming bootstrap,
   *      on-demand figure scene loading, HTTP Range binary reads, delta SSE, and session-token auth.
   *   2. `browser-fs`: Zero-upload online Web App (PWA) mounting local project directories via
   *      File System Access API / `.gloss.zip` with in-place `.gloss.work/` write-back.
   *   3. `inline-payload`: Self-contained single-file `.gloss.html` (`file://` offline mode).
   */

  var GlossDataAdapter = (function () {
    var _sceneInflight = {};
    var _eventSource = null;
    var _browserFsHandle = null;

    function _getLocalCfg() {
      return (typeof window !== "undefined" && window.__GLOSS_LOCAL_ENGINE__) || null;
    }

    function getKind() {
      if (_browserFsHandle) return "browser-fs";
      if (_getLocalCfg()) return "local-engine";
      if (typeof state !== "undefined" && state && state.liveServer) return "local-engine";
      return "inline-payload";
    }

    function getWsId() {
      var cfg = _getLocalCfg();
      if (typeof state !== "undefined" && state && state.wsId) return state.wsId;
      if (cfg && cfg.wsId) return cfg.wsId;
      try {
        var qs = new URLSearchParams(window.location.search || "");
        return qs.get("ws") || "";
      } catch (e) {
        return "";
      }
    }

    function getSessionToken() {
      var cfg = _getLocalCfg();
      return (cfg && cfg.token) ? String(cfg.token) : "";
    }

    function _withWs(urlPath) {
      var cfg = _getLocalCfg();
      var base = (cfg && cfg.baseUrl) ? String(cfg.baseUrl).replace(/\/+$/, "") : "";
      var full = base + urlPath;
      var wsId = getWsId();
      if (wsId && full.indexOf("ws=") < 0) {
        full += (full.indexOf("?") >= 0 ? "&" : "?") + "ws=" + encodeURIComponent(wsId);
      }
      return full;
    }

    function apiFetch(urlPath, opts) {
      var o = Object.assign({}, opts || {});
      var hdrs = Object.assign({}, o.headers || {});
      var tok = getSessionToken();
      if (tok) hdrs["X-Gloss-Token"] = tok;
      o.headers = hdrs;
      return fetch(_withWs(urlPath), o);
    }

    function apiPostJson(urlPath, bodyObj) {
      var payload = Object.assign({}, bodyObj || {});
      var wsId = getWsId();
      if (wsId && !payload.ws_id) payload.ws_id = wsId;
      return apiFetch(urlPath, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(payload),
      }).then(function (r) {
        return r.json().catch(function () {
          return { ok: false, status: r.status };
        });
      });
    }

    function bootstrap(opts) {
      var o = opts || {};
      var q = [];
      var ws = o.wsId || getWsId();
      if (ws) q.push("ws=" + encodeURIComponent(ws));
      var fig = o.figId || "";
      if (fig) q.push("fig=" + encodeURIComponent(fig));
      var url = "/api/bootstrap" + (q.length ? ("?" + q.join("&")) : "");
      return apiFetch(url).then(function (r) {
        if (!r.ok) throw new Error("Bootstrap failed (" + r.status + ")");
        return r.json();
      });
    }

    function ensureFigureLoaded(figId) {
      if (!figId || typeof state === "undefined" || !state) return Promise.resolve(null);
      var existing = state.crystals && state.crystals[figId];
      if (existing && existing._sceneLoaded !== false) {
        return Promise.resolve(existing);
      }
      if (getKind() !== "local-engine") {
        if (_browserFsHandle && typeof GlossBrowserFS !== "undefined" && GlossBrowserFS.loadFigureScene) {
          return GlossBrowserFS.loadFigureScene(figId);
        }
        return Promise.resolve(existing || null);
      }
      if (_sceneInflight[figId]) return _sceneInflight[figId];
      var p = apiFetch("/api/figures/" + encodeURIComponent(figId) + "/scene")
        .then(function (r) { return r.json(); })
        .then(function (res) {
          delete _sceneInflight[figId];
          if (getKind() !== "local-engine" || state.crystals[figId] !== existing) return null;
          if (!res || !res.ok || !res.crystal) return existing || null;
          var hydrated = hydrateCrystal(res.crystal);
          hydrated._sceneLoaded = true;
          if (existing) {
            hydrated.editDoc = existing.editDoc || hydrated.editDoc;
            hydrated.editUndo = existing.editUndo || [];
            hydrated.editRedo = existing.editRedo || [];
          }
          state.crystals[figId] = hydrated;
          if (state.envelope && state.envelope.project_crystals) {
            state.envelope.project_crystals[figId] = res.crystal;
          }
          return hydrated;
        })
        .catch(function () {
          delete _sceneInflight[figId];
          return existing || null;
        });
      _sceneInflight[figId] = p;
      return p;
    }

    function ensureAllFiguresLoaded(figIds) {
      var list = (figIds && figIds.length) ? figIds : (state ? state.figureOrder : []);
      var missing = list.filter(function (fid) {
        var c = state && state.crystals && state.crystals[fid];
        return c && c._sceneLoaded === false;
      });
      if (!missing.length) return Promise.resolve(false);
      return Promise.all(missing.map(ensureFigureLoaded)).then(function () { return true; });
    }

    function refreshFigureWorkspace(figId, opts) {
      var initial = state.crystals[figId];
      if (!figId || getKind() !== "local-engine") return Promise.resolve(false);
      return apiFetch("/api/figures/" + encodeURIComponent(figId) + "/workspace")
        .then(function (r) { return r.json(); })
        .then(function (res) {
          if (!res || !res.ok || getKind() !== "local-engine") return false;
          var c = state.crystals && state.crystals[figId];
          if (!c || c !== initial) return false;
          if (res.workspace) {
            c.workspace = res.workspace;
            if (!Array.isArray(c.workspace.comments)) c.workspace.comments = [];
            if (!opts?.keepLocalEdits && res.workspace.canvas_edits && typeof res.workspace.canvas_edits === "object") {
              c.editDoc = typeof ensureEditDocShape === "function"
                ? ensureEditDocShape(cloneJson(res.workspace.canvas_edits))
                : Object.assign(defaultEditDoc(), cloneJson(res.workspace.canvas_edits));
            }
          }
          if (res.artifacts) {
            c.artifacts = extractArtifactsList(res.artifacts, "figure", figId);
          }
          return true;
        })
        .catch(function () { return false; });
    }

    function reloadFigureScene(figId) {
      if (!figId || getKind() !== "local-engine") return Promise.resolve(false);
      var prev = state.crystals && state.crystals[figId];
      if (prev) prev._sceneLoaded = false;
      return ensureFigureLoaded(figId).then(function (c) { return Boolean(c); });
    }

    function queryTableAsync(crys, tableId, opts) {
      if (!crys) return Promise.resolve({ ok: false, error: "No active crystal" });
      var tid = tableId || crys.primaryTableId || "raw";
      var tbl = crys.tables && crys.tables[tid];
      var isRemote = Boolean(tbl && tbl.remoteStream);
      if (isRemote && getKind() === "local-engine") {
        return apiPostJson("/api/query", {
          figure_id: crys.figure_id,
          kind: "table",
          table_id: tid,
          where: opts && opts.where,
          search: opts && opts.search,
          sort_by: opts && (opts.sortBy || opts.sort_by),
          descending: Boolean(opts && opts.descending),
          offset: Number((opts && opts.offset) || 0),
          limit: Number((opts && opts.limit) || 200),
        });
      }
      return Promise.resolve(queryCrystalTable(crys, tid, opts));
    }

    function readBinaryRange(figId, relPath, start, end) {
      if (getKind() === "local-engine") {
        var hdrs = {};
        if (typeof start === "number" && typeof end === "number") {
          hdrs["Range"] = "bytes=" + start + "-" + end;
        }
        return apiFetch("/api/figures/" + encodeURIComponent(figId) + "/files/" + relPath.replace(/^\/+/, ""), {
          headers: hdrs,
        }).then(function (r) {
          if (!r.ok && r.status !== 206) throw new Error("Range read failed: " + r.status);
          return r.arrayBuffer();
        });
      }
      if (_browserFsHandle && typeof GlossBrowserFS !== "undefined" && GlossBrowserFS.readBinaryRange) {
        return GlossBrowserFS.readBinaryRange(figId, relPath, start, end);
      }
      return Promise.reject(new Error("Binary range reads require local-engine or browser-fs adapter"));
    }

    function connectEvents(onDelta, onLegacyFull, onAnswer) {
      if (getKind() !== "local-engine" || typeof EventSource === "undefined") return null;
      if (_eventSource) {
        try { _eventSource.close(); } catch (e) {}
        _eventSource = null;
      }
      var url = _withWs("/api/events");
      var tok = getSessionToken();
      if (tok) url += (url.indexOf("?") >= 0 ? "&" : "?") + "token=" + encodeURIComponent(tok);
      try {
        var es = new EventSource(url);
        _eventSource = es;
        if (onAnswer) es.addEventListener("answer_update", function (ev) {
          if (_eventSource === es) onAnswer(JSON.parse(ev.data));
        });
        es.addEventListener("delta_update", function (ev) {
          try {
            var delta = JSON.parse(ev.data);
            if (onDelta) onDelta(delta);
          } catch (e) {}
        });
        es.addEventListener("crystal_update", function (ev) {
          try {
            var env = JSON.parse(ev.data);
            if (onLegacyFull) onLegacyFull(env);
          } catch (e) {}
        });
        return es;
      } catch (e) {
        return null;
      }
    }

    function downloadVerifiedExport(opts) {
      if (getKind() !== "local-engine") return Promise.resolve({ ok: false, error: "Not in local-engine mode" });
      var payload = Object.assign({ download: true }, opts || {});
      var wsId = getWsId();
      if (wsId && !payload.ws_id) payload.ws_id = wsId;
      return apiFetch("/api/export-living", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(payload),
      }).then(function (r) {
        if (!r.ok) {
          return r.json().catch(function () { return { ok: false, status: r.status }; });
        }
        var disp = r.headers.get("Content-Disposition") || "";
        var fm = disp.match(/filename="([^"]+)"/i);
        var fname = fm ? fm[1] : ((opts && opts.figure_id ? opts.figure_id : "figure") + ".gloss.html");
        var prof = r.headers.get("X-Gloss-Template-Profile") || "";
        return r.blob().then(function (blob) {
          return { ok: true, blob: blob, filename: fname, template_profile: prof, bytes: blob.size };
        });
      });
    }

    function setBrowserFsHandle(h) {
      if (h && _eventSource) {
        _eventSource.close();
        _eventSource = null;
      }
      _browserFsHandle = h || null;
    }

    return {
      getKind: getKind,
      isLocalEngine: function () { return getKind() === "local-engine"; },
      isBrowserFS: function () { return getKind() === "browser-fs"; },
      isInline: function () { return getKind() === "inline-payload"; },
      getWsId: getWsId,
      getSessionToken: getSessionToken,
      apiFetch: apiFetch,
      apiPostJson: apiPostJson,
      bootstrap: bootstrap,
      ensureFigureLoaded: ensureFigureLoaded,
      ensureAllFiguresLoaded: ensureAllFiguresLoaded,
      refreshFigureWorkspace: refreshFigureWorkspace,
      reloadFigureScene: reloadFigureScene,
      queryTableAsync: queryTableAsync,
      readBinaryRange: readBinaryRange,
      connectEvents: connectEvents,
      downloadVerifiedExport: downloadVerifiedExport,
      setBrowserFsHandle: setBrowserFsHandle,
    };
  })();
