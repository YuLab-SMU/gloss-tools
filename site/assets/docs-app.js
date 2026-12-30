(function () {
  "use strict";

  var state = {
    lang: document.documentElement.getAttribute("data-lang") || "zh",
    docs: [],
    activeSlug: "guide-what-is-gloss",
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
        var current = d.slug === state.activeSlug ? ' aria-current="page"' : "";
        return '<a class="docs-nav-item" href="#doc=' + esc(d.slug) + '"' + current + '>' + esc(t(d.title_zh, d.title_en)) + '</a>';
      }).join("");
      return '<div class="docs-group"><div class="docs-group-title">' + esc(gName) + '</div>' + btns + '</div>';
    }).join("");
  }

  function maybeRenderMermaid(container) {
    var nodes = container.querySelectorAll("pre.mermaid");
    if (!nodes.length) return;
    function run() {
      if (!window.mermaid) return;
      try {
        window.mermaid.initialize({
          startOnLoad: false,
          theme: document.documentElement.dataset.theme === "dark" ? "dark" : "neutral",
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

  const content = document.getElementById("docs-content");
  const toc = document.getElementById("docs-toc-list");
  const toggle = document.getElementById("toggle-docs");
  const viewer = document.getElementById("doc-image");
  let current, request;

  function renderHeader(doc) {
    document.title = t(doc.title_zh, doc.title_en) + " — gloss-tools";
    const guides = state.docs.filter(item => item.group_zh === "用户教程");
    const index = guides.findIndex(item => item.slug === doc.slug);
    const count = index < 0 ? "" : " · " + (index + 1) + " / " + guides.length;
    document.getElementById("docs-meta").innerHTML =
      '<span>' + esc(t(doc.group_zh, doc.group_en)) + count + '</span>' +
      (doc.version ? '<span>v' + esc(doc.version) + '</span>' : "");
    function chapter(item, label) {
      if (!item) return "";
      return '<a href="#doc=' + esc(item.slug) + '"><small>' + label + '</small>' +
        esc(t(item.title_zh, item.title_en)) + '</a>';
    }
    document.getElementById("docs-pager").innerHTML = index < 0 ? "" :
      chapter(guides[index - 1], t("← 上一篇", "← Previous")) +
      chapter(guides[index + 1], t("下一篇 →", "Next →"));
    document.getElementById("docs-source").innerHTML =
      '<a href="' + esc(doc.raw_url) + '" target="_blank" rel="noopener noreferrer">Markdown ↗</a>' +
      '<a href="' + esc(doc.github_url) + '" target="_blank" rel="noopener noreferrer">GitHub ↗</a>';
  }

  async function copyText(node) {
    try {
      await navigator.clipboard.writeText(node.textContent);
      showToast(t("已复制", "Copied"));
    } catch {
      getSelection().selectAllChildren(node);
      showToast(t("已选中文字，请手动复制", "Text selected. Copy it manually."));
    }
  }

  function disclosure(heading) {
    const details = document.createElement("details");
    const title = document.createElement("summary");
    details.className = "guide-more";
    heading.before(details);
    title.append(heading);
    details.append(title);
    return details;
  }

  function enhanceGuide(doc) {
    const firstLink = content.querySelector('p > a[href^="./examples.html#"]:only-child, p > a[href="./demos/stores-review.html"]:only-child');
    if (firstLink && firstLink.parentElement.textContent === firstLink.textContent) {
      firstLink.classList.add("btn", "accent", "try-example");
      firstLink.append(" →");
    }
    content.querySelectorAll(".doc-figure img").forEach(img => {
      const button = document.createElement("button");
      button.type = "button";
      button.className = "zoom-shot";
      button.setAttribute("aria-haspopup", "dialog");
      button.setAttribute("aria-label", "放大截图 / Zoom — " + img.alt);
      img.before(button);
      button.append(img);
      button.onclick = () => {
        const enlarged = viewer.querySelector("img");
        enlarged.src = img.src;
        enlarged.alt = img.alt;
        viewer.showModal();
        enlarged.parentElement.scrollTo(0, 0);
      };
    });

    // Keep ordinary Markdown tables on GitHub. On Pages offer one language
    // at a time, with a copy action that excludes headings and button labels.
    if (doc.slug === "guide-faq-prompts") {
      content.querySelectorAll("h3 + .doc-table-wrap").forEach(table => {
        const details = disclosure(table.previousElementSibling);
        for (const row of table.querySelectorAll("tbody tr")) {
          const [task, zh, en] = row.cells;
          const entry = document.createElement("div");
          entry.className = "prompt-line";
          const text = document.createElement("div");
          for (const [lang, cell] of [["zh", zh], ["en", en]]) {
            const span = document.createElement("span");
            span.className = "i18n-" + lang;
            span.innerHTML = cell.innerHTML;
            text.append(span);
          }
          const copy = document.createElement("button");
          copy.type = "button";
          copy.className = "btn sm";
          copy.title = task.textContent;
          copy.innerHTML = '<span class="i18n-zh">复制</span><span class="i18n-en">Copy</span>';
          copy.onclick = () => copyText(text.querySelector(".i18n-" + state.lang));
          entry.append(text, copy);
          details.append(entry);
        }
        table.remove();
      });
    }
    content.querySelectorAll("h2").forEach(heading => {
      if (!heading.textContent.startsWith("进阶 ·")) return;
      const details = disclosure(heading);
      while (details.nextElementSibling && details.nextElementSibling.tagName !== "H2") {
        details.append(details.nextElementSibling);
      }
    });
  }

  function loadFailed(retry) {
    content.innerHTML = '<p>' + t("未能加载这篇文档。", "Unable to load this document.") +
      '</p><button class="btn" type="button">' + t("重试", "Retry") + '</button>';
    content.querySelector("button").onclick = retry;
  }

  async function getJSON(path) {
    const response = await fetch("./docs-data/" + path + ".json");
    if (!response.ok) throw new Error(response.status);
    return response.json();
  }

  async function selectDoc(slug) {
    const token = request = {};
    state.activeSlug = slug;
    current = null;
    toggle.setAttribute("aria-expanded", "false");
    if (viewer.open) viewer.close();
    renderSidebar();
    toc.replaceChildren();
    for (const id of ["docs-meta", "docs-pager", "docs-source"]) document.getElementById(id).replaceChildren();
    content.textContent = t("正在载入…", "Loading…");
    let doc;
    try {
      doc = await getJSON(encodeURIComponent(slug));
    } catch {
      if (token === request) loadFailed(() => selectDoc(slug));
      return;
    }
    if (token !== request) return;
    current = doc;
    renderHeader(doc);
    content.innerHTML = doc.html;
    if (doc.group_zh === "用户教程") enhanceGuide(doc);
    content.querySelectorAll("[data-copy-code]").forEach(button => {
      button.innerHTML = '<span class="i18n-zh">复制</span><span class="i18n-en">Copy</span>';
      button.onclick = () => copyText(button.closest(".doc-code-wrap").querySelector("code"));
    });
    maybeRenderMermaid(content);
    for (const h of doc.toc || []) {
      const link = document.createElement("a");
      link.className = "lvl-" + h.level;
      link.href = "#" + h.id;
      link.textContent = h.text;
      link.onclick = event => {
        event.preventDefault();
        const target = document.getElementById(h.id);
        if (!target) return;
        const details = target.closest("details");
        if (details) details.open = true;
        target.scrollIntoView({block:"start"});
      };
      toc.append(link);
    }
    const title = content.querySelector("h1");
    if (title && document.activeElement === document.body) {
      title.tabIndex = -1;
      title.focus({preventScroll:true});
    }
    window.scrollTo({top:0, behavior:"instant"});
  }

  function init() {
    document.addEventListener("portal-language", () => {
      state.lang = document.documentElement.dataset.lang;
      renderSidebar();
      if (current) renderHeader(current);
    });
    const search = document.getElementById("docs-search");
    toggle.onclick = () => {
      const open = toggle.getAttribute("aria-expanded") !== "true";
      toggle.setAttribute("aria-expanded", String(open));
      if (open) search.focus();
    };
    document.getElementById("docs-nav").onclick = event => {
      if (event.target.closest("a")) toggle.setAttribute("aria-expanded", "false");
    };
    viewer.onclick = event => {
      if (event.target === viewer || event.target.tagName === "IMG") viewer.close();
    };
    search.oninput = () => {
      state.search = search.value;
      renderSidebar();
    };
    window.addEventListener("hashchange", () => {
      const slug = parseSlugFromHash() || "guide-what-is-gloss";
      if (state.docs.length && slug !== state.activeSlug) selectDoc(slug);
    });
    getJSON("index").then(data => {
      state.docs = data.docs;
      const wanted = parseSlugFromHash() || state.activeSlug;
      selectDoc(state.docs.some(d => d.slug === wanted) ? wanted : state.docs[0].slug);
    }).catch(() => loadFailed(() => location.reload()));
  }

  init();
})();
