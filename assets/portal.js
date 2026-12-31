// Shared navigation and preferences. Loaded inside the header before the page content.
(function () {
  "use strict";
  const root = document.documentElement;
  const header = document.currentScript.parentElement;

  function saved(key) {
    try { return localStorage.getItem("gloss-portal-" + key); } catch { return null; }
  }

  function save(key, value) {
    try { localStorage.setItem("gloss-portal-" + key, value); } catch { /* Private browsing */ }
  }

  const links = [
    ["studies", "./studies.html", "研究案例", "Case studies"],
    ["examples", "./examples.html", "交互示例", "Examples"],
    ["setup", "./setup.html", "Agent 接入", "Agent setup"],
    ["reference", "./reference.html", "技术参考", "Technical reference"],
    ["docs", "./docs.html", "教程与文档", "Guides & docs"]
  ];
  header.innerHTML = `
    <div class="container nav-inner">
      <a class="brand" href="./"><img src="./assets/mark.svg" width="36" height="36" alt="">gloss-tools</a>
      <nav class="nav-links" id="navigation" aria-label="主导航 / Main navigation">
        ${links.map(([page, url, zh, en]) => `
          <a class="nav-link" href="${url}" ${document.body.dataset.page === page ? 'aria-current="page"' : ''}>
            <span class="i18n-zh">${zh}</span><span class="i18n-en">${en}</span>
          </a>`).join("")}
      </nav>
      <div class="nav-actions">
        <a class="github" href="https://github.com/YuLab-SMU/gloss-tools" target="_blank" rel="noopener noreferrer" aria-label="GitHub">
          <svg viewBox="0 0 24 24" width="21" height="21" fill="currentColor" aria-hidden="true">
            <path d="M12 .6a11.7 11.7 0 0 0-3.7 22.8c.6.1.8-.2.8-.5v-2.2c-3.3.7-4-1.4-4-1.4-.5-1.4-1.3-1.7-1.3-1.7-1.1-.8.1-.8.1-.8 1.2.1 1.8 1.3 1.8 1.3 1.1 1.8 2.8 1.3 3.5 1 .1-.8.4-1.3.8-1.6-2.6-.3-5.4-1.3-5.4-5.8 0-1.3.5-2.3 1.2-3.2-.1-.3-.5-1.5.2-3.1 0 0 1-.3 3.3 1.2a11 11 0 0 1 5.9 0c2.2-1.5 3.2-1.2 3.2-1.2.7 1.6.3 2.8.2 3.1.7.9 1.2 1.9 1.2 3.2 0 4.5-2.8 5.5-5.4 5.8.5.4.8 1.1.8 2.2v3.2c0 .3.2.6.8.5A11.7 11.7 0 0 0 12 .6Z"/>
          </svg><span>GitHub</span>
        </a>
        <button type="button" id="btn-lang-toggle" title="切换语言 / Switch language"></button>
        <button type="button" id="btn-theme-toggle" aria-label="切换主题 / Toggle theme">
          <svg class="ico lg" viewBox="0 0 24 24" aria-hidden="true">
            <path class="moon" d="M20.8 13A9 9 0 0 1 11 3.2 9 9 0 1 0 20.8 13Z"/>
            <g class="sun"><circle cx="12" cy="12" r="4"/><path d="M12 2v2m0 16v2M2 12h2m16 0h2M5 5l1.5 1.5m11 11L19 19M5 19l1.5-1.5m11-11L19 5"/></g>
          </svg>
        </button>
        <button type="button" id="btn-menu" aria-label="导航菜单 / Navigation" aria-controls="navigation" aria-expanded="false">
          <svg class="ico lg" viewBox="0 0 24 24" aria-hidden="true"><path d="M3 6h18M3 12h18M3 18h18"/></svg>
        </button>
      </div>
    </div>`;

  const language = document.getElementById("btn-lang-toggle");
  function setLanguage(lang) {
    root.dataset.lang = lang;
    root.lang = lang === "en" ? "en" : "zh-CN";
    language.textContent = lang === "en" ? "中文" : "EN";
  }
  setLanguage(saved("lang") === "en" ? "en" : "zh");
  root.dataset.theme = saved("theme") || (matchMedia("(prefers-color-scheme: dark)").matches ? "dark" : "light");

  language.addEventListener("click", () => {
    setLanguage(root.dataset.lang === "en" ? "zh" : "en");
    save("lang", root.dataset.lang);
    document.dispatchEvent(new Event("portal-language"));
  });
  document.getElementById("btn-theme-toggle").addEventListener("click", () => {
    root.dataset.theme = root.dataset.theme === "dark" ? "light" : "dark";
    save("theme", root.dataset.theme);
  });

  const menu = document.getElementById("btn-menu");
  function setMenu(open) {
    menu.setAttribute("aria-expanded", open);
    header.classList.toggle("menu-open", open);
  }
  menu.addEventListener("click", event => {
    const open = !header.classList.contains("menu-open");
    setMenu(open);
    if (open && event.detail === 0) header.querySelector(".nav-link").focus();
  });
  header.addEventListener("focusout", event => {
    if (!header.contains(event.relatedTarget)) setMenu(false);
  });
  document.addEventListener("click", event => {
    if (!menu.contains(event.target)) setMenu(false);
  });
  document.addEventListener("keydown", event => {
    if (event.key === "Escape" && header.classList.contains("menu-open")) {
      setMenu(false);
      menu.focus();
    }
  });
})();
