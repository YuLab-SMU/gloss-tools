(function () {
  "use strict";

  var state = {
    lang: document.documentElement.getAttribute("data-lang") || "zh",
    theme: document.documentElement.getAttribute("data-theme") || "light",
    docs: [],
    activeSlug: "agent-setup",
    search: "",
    mermaidLoaded: false
  };

  function esc(s) {
    return String(s == null ? "" : s)
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;");
  }

  function t(zh, en) {
    return state.lang === "en" ? en : zh;
  }

  var toastTimer = null;
  function showToast(msg) {
    var el = document.getElementById("toast");
    if (!el) return;
    el.textContent = msg;
    el.classList.add("show");
    clearTimeout(toastTimer);
    toastTimer = setTimeout(function () { el.classList.remove("show"); }, 2000);
  }

  function updateThemeIcon() {
    var svg = document.getElementById("ico-theme");
    if (!svg) return;
    if (state.theme === "dark") {
      svg.innerHTML = '<circle cx="12" cy="12" r="4"/><line x1="12" y1="2" x2="12" y2="4"/><line x1="12" y1="20" x2="12" y2="22"/><line x1="4.9" y1="4.9" x2="6.3" y2="6.3"/><line x1="17.7" y1="17.7" x2="19.1" y2="19.1"/><line x1="2" y1="12" x2="4" y2="12"/><line x1="20" y1="12" x2="22" y2="12"/>';
    } else {
      svg.innerHTML = '<path d="M21 12.8A9 9 0 1 1 11.2 3a7 7 0 0 0 9.8 9.8z"/>';
    }
  }

  function parseSlugFromHash() {
    var h = window.location.hash || "";
    var m = h.match(/doc=([a-zA-Z0-9._-]+)/);
    return m ? m[1] : null;
  }

  function renderSidebar() {
    var nav = document.getElementById("docs-nav");
    if (!nav) return;
    var q = state.search.trim().toLowerCase();
    var filtered = state.docs.filter(function (d) {
      if (!q) return true;
      var hay = (d.title_zh + " " + d.title_en + " " + d.path + " " + (d.search_text || "")).toLowerCase();
      return hay.indexOf(q) !== -1;
    });

    if (!filtered.length) {
      nav.innerHTML = '<p style="font-size:13px;color:var(--text-muted);padding:8px;">' + esc(t("无匹配文档", "No matching documents")) + '</p>';
      return;
    }

    var groups = [];
    var byGroup = {};
    filtered.forEach(function (d) {
      var gName = t(d.group_zh, d.group_en);
      if (!byGroup[gName]) {
        byGroup[gName] = [];
        groups.push(gName);
      }
      byGroup[gName].push(d);
    });

    nav.innerHTML = groups.map(function (gName) {
      var btns = byGroup[gName].map(function (d) {
        var cls = d.slug === state.activeSlug ? " active" : "";
        return '<button class="docs-nav-item' + cls + '" data-doc-slug="' + esc(d.slug) + '" type="button">' + esc(t(d.title_zh, d.title_en)) + '</button>';
      }).join("");
      return '<div class="docs-group"><div class="docs-group-title">' + esc(gName) + '</div>' + btns + '</div>';
    }).join("");

    nav.querySelectorAll("[data-doc-slug]").forEach(function (btn) {
      btn.addEventListener("click", function () {
        var slug = btn.getAttribute("data-doc-slug");
        if (slug) selectDoc(slug, true);
      });
    });
  }

  function maybeRenderMermaid(container) {
    var nodes = container.querySelectorAll("pre.mermaid");
    if (!nodes.length) return;
    function run() {
      if (!window.mermaid) return;
      try {
        window.mermaid.initialize({
          startOnLoad: false,
          theme: state.theme === "dark" ? "dark" : "neutral",
          securityLevel: "loose"
        });
        window.mermaid.run({ nodes: nodes });
      } catch (e) {}
    }
    if (window.mermaid) {
      run();
      return;
    }
    if (state.mermaidLoaded) return;
    state.mermaidLoaded = true;
    var s = document.createElement("script");
    s.src = "https://cdn.jsdelivr.net/npm/mermaid@11/dist/mermaid.min.js";
    s.async = true;
    s.onload = run;
    document.head.appendChild(s);
  }

  function selectDoc(slug, updateHash) {
    state.activeSlug = slug;
    if (updateHash) {
      try { window.location.hash = "doc=" + slug; } catch (e) {}
    }
    renderSidebar();

    var content = document.getElementById("docs-content");
    var meta = document.getElementById("docs-meta");
    var tocEl = document.getElementById("docs-toc-list");
    if (content) content.innerHTML = '<p style="color:var(--text-muted);">Loading...</p>';

    fetch("./docs-data/" + encodeURIComponent(slug) + ".json")
      .then(function (r) {
        if (!r.ok) throw new Error("HTTP " + r.status);
        return r.json();
      })
      .then(function (doc) {
        document.title = t(doc.title_zh, doc.title_en) + " — gloss-tools Docs";
        if (meta) {
          meta.innerHTML =
            '<span>' + esc(doc.path) + '</span>' +
            '<div style="display:flex;gap:10px;align-items:center;">' +
              '<a href="' + esc(doc.raw_url) + '" target="_blank" rel="noopener noreferrer">Raw Markdown</a>' +
              '<a href="' + esc(doc.github_url) + '" target="_blank" rel="noopener noreferrer">View on GitHub ↗</a>' +
            '</div>';
        }
        if (content) {
          content.innerHTML = doc.html;
          content.querySelectorAll("[data-copy-code]").forEach(function (btn) {
            btn.addEventListener("click", function () {
              var wrap = btn.closest(".doc-code-wrap");
              var code = wrap ? wrap.querySelector("code") : null;
              if (!code) return;
              if (navigator.clipboard && navigator.clipboard.writeText) {
                navigator.clipboard.writeText(code.textContent || "").then(function () {
                  showToast(t("已复制代码", "Code copied"));
                });
              }
            });
          });
          maybeRenderMermaid(content);
        }
        if (tocEl) {
          var toc = doc.toc || [];
          tocEl.innerHTML = toc.map(function (h) {
            return '<a class="lvl-' + h.level + '" href="#' + esc(h.id) + '" data-toc-id="' + esc(h.id) + '">' + esc(h.text) + '</a>';
          }).join("");
          tocEl.querySelectorAll("[data-toc-id]").forEach(function (a) {
            a.addEventListener("click", function (ev) {
              ev.preventDefault();
              var target = document.getElementById(a.getAttribute("data-toc-id"));
              if (target) target.scrollIntoView({ behavior: "smooth", block: "start" });
            });
          });
        }
        window.scrollTo({ top: 0, behavior: "instant" });
      })
      .catch(function () {
        if (content) content.innerHTML = '<p style="color:var(--rose);">Failed to load document: ' + esc(slug) + '</p>';
      });
  }

  function init() {
    var btnLang = document.getElementById("btn-lang-toggle");
    if (btnLang) {
      btnLang.textContent = state.lang === "en" ? "中文" : "EN";
      btnLang.addEventListener("click", function () {
        state.lang = state.lang === "en" ? "zh" : "en";
        document.documentElement.setAttribute("data-lang", state.lang);
        document.documentElement.lang = state.lang === "en" ? "en" : "zh-CN";
        try { localStorage.setItem("gloss-portal-lang", state.lang); } catch (e) {}
        btnLang.textContent = state.lang === "en" ? "中文" : "EN";
        renderSidebar();
      });
    }

    var btnTheme = document.getElementById("btn-theme-toggle");
    updateThemeIcon();
    if (btnTheme) {
      btnTheme.addEventListener("click", function () {
        state.theme = state.theme === "dark" ? "light" : "dark";
        document.documentElement.setAttribute("data-theme", state.theme);
        try { localStorage.setItem("gloss-portal-theme", state.theme); } catch (e) {}
        updateThemeIcon();
      });
    }

    var searchEl = document.getElementById("docs-search");
    if (searchEl) {
      searchEl.addEventListener("input", function () {
        state.search = searchEl.value || "";
        renderSidebar();
      });
    }

    window.addEventListener("hashchange", function () {
      var slug = parseSlugFromHash();
      if (slug && slug !== state.activeSlug) selectDoc(slug, false);
    });

    fetch("./docs-data/index.json")
      .then(function (r) { return r.json(); })
      .then(function (data) {
        state.docs = data.docs || [];
        var wanted = parseSlugFromHash();
        var exists = state.docs.some(function (d) { return d.slug === wanted; });
        var initial = exists ? wanted : (state.docs[0] ? state.docs[0].slug : "agent-setup");
        selectDoc(initial, false);
      });
  }

  init();
})();
