// @ts-check
  /* ===== LAZY CHUNK LOADER (`GlossChunkLoader`) =====
   * Dynamically loads optional heavy capability chunks (AG Grid, Driver.js,
   * Dense Scatter Canvas2D accelerator, Composable Layout / DAG engine) in
   * multi-file Web App mode (`window.__GLOSS_WEBAPP_CONFIG__`) while remaining
   * a zero-overhead synchronous no-op in self-contained single-file `.gloss.html`.
   */

  var GlossChunkLoader = (function () {
    var _inflight = {};
    var _loaded = {};

    function _getConfig() {
      return (typeof window !== "undefined" && window.__GLOSS_WEBAPP_CONFIG__) || null;
    }

    function _isAlreadyAvailable(name) {
      if (_loaded[name]) return true;
      if (typeof window === "undefined") return false;
      if (name === "ag-grid") return Boolean(window.__glossVendor && window.__glossVendor.agGrid);
      if (name === "driver") return Boolean(window.__glossVendor && window.__glossVendor.driver);
      if (name === "dense-scatter") return typeof GlossDenseScatter !== "undefined" || Boolean(window.GlossDenseScatter);
      if (name === "layout-engine") return (typeof GlossLayout !== "undefined" || Boolean(window.GlossLayout)) && (typeof GlossGraphLayout !== "undefined" || Boolean(window.GlossGraphLayout));
      return false;
    }

    function hasChunk(name) {
      if (_isAlreadyAvailable(name)) return true;
      var cfg = _getConfig();
      return Boolean(cfg && cfg.chunks && cfg.chunks[name]);
    }

    function _injectCss(href) {
      return new Promise(function (resolve) {
        if (typeof document === "undefined" || !href) { resolve(true); return; }
        var existing = document.querySelector('link[data-gloss-chunk-css="' + href + '"]');
        if (existing) { resolve(true); return; }
        var link = document.createElement("link");
        link.rel = "stylesheet";
        link.href = href;
        link.setAttribute("data-gloss-chunk-css", href);
        link.onload = function () { resolve(true); };
        link.onerror = function () { resolve(false); };
        (document.head || document.documentElement).appendChild(link);
      });
    }

    function _injectScript(src) {
      return new Promise(function (resolve) {
        if (typeof document === "undefined" || !src) { resolve(false); return; }
        var existing = document.querySelector('script[data-gloss-chunk-js="' + src + '"]');
        if (existing && existing.getAttribute("data-loaded") === "1") { resolve(true); return; }
        var s = document.createElement("script");
        s.src = src;
        s.async = true;
        s.setAttribute("data-gloss-chunk-js", src);
        s.onload = function () {
          s.setAttribute("data-loaded", "1");
          resolve(true);
        };
        s.onerror = function () { resolve(false); };
        (document.head || document.documentElement).appendChild(s);
      });
    }

    function ensure(name) {
      if (_isAlreadyAvailable(name)) {
        _loaded[name] = true;
        return Promise.resolve(true);
      }
      var cfg = _getConfig();
      var spec = cfg && cfg.chunks && cfg.chunks[name];
      if (!spec) return Promise.resolve(false);
      if (_inflight[name]) return _inflight[name];

      var tasks = [];
      if (spec.css) tasks.push(_injectCss(spec.css));
      if (spec.js) tasks.push(_injectScript(spec.js));
      var p = Promise.all(tasks).then(function (results) {
        var ok = results.every(Boolean) && (_isAlreadyAvailable(name) || Boolean(spec.js));
        if (ok) _loaded[name] = true;
        delete _inflight[name];
        return ok;
      }).catch(function () {
        delete _inflight[name];
        return false;
      });
      _inflight[name] = p;
      return p;
    }

    function prefetch(names) {
      (names || []).forEach(function (n) {
        if (hasChunk(n) && !_isAlreadyAvailable(n)) {
          ensure(n);
        }
      });
    }

    return {
      isWebAppMode: function () { return Boolean(_getConfig()); },
      hasChunk: hasChunk,
      isLoaded: _isAlreadyAvailable,
      ensure: ensure,
      prefetch: prefetch,
    };
  })();
