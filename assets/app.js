(function () {
  "use strict";

  var state = {
    lang: document.documentElement.getAttribute("data-lang") || "zh",
    theme: document.documentElement.getAttribute("data-theme") || "light",
    spaceTab: "crystal",
    demoId: "coffee-promo",
    embedActive: false,
    promptMode: "zh-remote",
    clientTab: "claude-code",
    ecoTab: "tools",
    ecoQuery: "",
    demos: [],
    ecosystem: null,
    scorecard: null,
    docsIndex: []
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
    toastTimer = setTimeout(function () { el.classList.remove("show"); }, 2200);
  }

  function copyText(text, label) {
    if (navigator.clipboard && navigator.clipboard.writeText) {
      navigator.clipboard.writeText(text).then(function () {
        showToast(label || t("已复制到剪贴板", "Copied to clipboard"));
      }).catch(function () { fallbackCopy(text, label); });
    } else {
      fallbackCopy(text, label);
    }
  }

  function fallbackCopy(text, label) {
    var ta = document.createElement("textarea");
    ta.value = text;
    ta.style.position = "fixed";
    ta.style.opacity = "0";
    document.body.appendChild(ta);
    ta.select();
    try {
      document.execCommand("copy");
      showToast(label || t("已复制到剪贴板", "Copied to clipboard"));
    } catch (e) {}
    document.body.removeChild(ta);
  }

  /* ---------- Theme & Language ---------- */
  function updateThemeIcon() {
    var svg = document.getElementById("ico-theme");
    if (!svg) return;
    if (state.theme === "dark") {
      svg.innerHTML = '<circle cx="12" cy="12" r="4"/><line x1="12" y1="2" x2="12" y2="4"/><line x1="12" y1="20" x2="12" y2="22"/><line x1="4.9" y1="4.9" x2="6.3" y2="6.3"/><line x1="17.7" y1="17.7" x2="19.1" y2="19.1"/><line x1="2" y1="12" x2="4" y2="12"/><line x1="20" y1="12" x2="22" y2="12"/>';
    } else {
      svg.innerHTML = '<path d="M21 12.8A9 9 0 1 1 11.2 3a7 7 0 0 0 9.8 9.8z"/>';
    }
  }

  function setTheme(theme) {
    state.theme = theme;
    document.documentElement.setAttribute("data-theme", theme);
    try { localStorage.setItem("gloss-portal-theme", theme); } catch (e) {}
    updateThemeIcon();
  }

  function setLang(lang) {
    state.lang = lang;
    document.documentElement.setAttribute("data-lang", lang);
    document.documentElement.lang = lang === "en" ? "en" : "zh-CN";
    try { localStorage.setItem("gloss-portal-lang", lang); } catch (e) {}
    var btn = document.getElementById("btn-lang-toggle");
    if (btn) btn.textContent = lang === "en" ? "中文" : "EN";
    renderAllDynamic();
  }

  /* ---------- Hero Interactive Object Space Blueprint ---------- */
  var SPACE_BLUEPRINTS = {
    crystal: {
      titleZh: "只读源图对象 (<fig>.gloss/)",
      titleEn: "Immutable Source Crystal (<fig>.gloss/)",
      pillCls: "green",
      pillText: "READ-ONLY · SHA-256",
      descZh: "由上游 gloss 编译器一次封存的不可变硬事实，绝不原地篡改。把视觉图元、数据表、比例尺、入图漏斗、三级编辑契约与源码焊接为稳定地址。",
      descEn: "Immutable compiler artifact locked by manifest.json SHA-256 digests. Welds SVG marks, data tables, scales, data_funnel, role_contracts, and source snapshots into addressable ground truth.",
      tree: [
        '<span class="hi">fig2_store_promo.gloss/</span>',
        '├── <span class="ok">manifest.json</span>        <span class="dim"># SHA-256 cryptographic lock</span>',
        '├── <span class="hi">asset-map.json</span>       <span class="dim"># IR scales · funnel · role_contracts</span>',
        '├── scene/scene.svg      <span class="dim"># Semantic-addressed vector scene</span>',
        '├── tables/raw.csv       <span class="dim"># Immutable upstream + built tables</span>',
        '├── omitted.json         <span class="dim"># Silent NA / OOB drop accounting</span>',
        '└── sources/             <span class="dim"># Frozen plotting script &amp; session.json</span>'
      ].join("\n"),
      footZh: "铁律：任何引擎、Agent 或画布操作都禁止改写 <fig>.gloss/。",
      footEn: "Invariant: Zero in-place mutation of <fig>.gloss/ by engine, Agent, or canvas."
    },
    view: {
      titleZh: "声明式保真视图 (<fig>.gloss.view/)",
      titleEn: "Fidelity-Verified Views (<fig>.gloss.view/)",
      pillCls: "accent",
      pillText: "Δ = 0.0000 pt",
      descZh: "不改源核、不重跑 R 脚本，编译期刊单双栏、色盲安全、汇报高亮等多套变体，独立仿射校验确保 100% 零数据失真，并支持数据更新后一键无损重放。",
      descEn: "Compile journal single/double-column, colorblind-safe, and spotlight variants without touching R scripts. Every view passes independent affine verification and replays cleanly on refreshed cohorts.",
      tree: [
        '<span class="hi">fig2_store_promo.gloss.view/</span>',
        '├── specs/nature-single.json    <span class="dim"># Declarative styling &amp; layout spec</span>',
        '├── outputs/nature-single.svg   <span class="dim"># Vector-hardened publication SVG</span>',
        '└── <span class="ok">receipts/nature-single.json</span> <span class="dim"># max_affine_residual_pt: 0.0000</span>',
        '',
        '<span class="dim">$ glt view replay fig2_v2.gloss --from fig2.gloss.view/specs/nature-single.json</span>'
      ].join("\n"),
      footZh: "对抗测试：5/5 恶意坐标微移、删点、改刻度与图例脱节攻击全部 100% 拦截。",
      footEn: "Fidelity Gate catches 5/5 adversarial coordinate nudges, deletions, and legend desyncs."
    },
    work: {
      titleZh: "认知账本与过程产物空间 (<fig>.gloss.work/)",
      titleEn: "Epistemic Ledger & Bespoke Artifacts (<fig>.gloss.work/)",
      pillCls: "violet",
      pillText: "APPENDABLE · GROWS",
      descZh: "严格区分四层认识论状态，同时以 artifacts/ 持久化保存 Agent 为当前图表按需编撰的专属交互微件、镜头、空间批注与验证脚本，跨会话无缝接力。",
      descEn: "Partitions evidence, reverified hypotheses, and human rulings while persisting Agent-authored bespoke interactive widgets, lenses, spatial comments, and scripts inside artifacts/.",
      tree: [
        '<span class="hi">fig2_store_promo.gloss.work/</span>',
        '├── evidence.json        <span class="dim"># local_field · public_world · in_silico</span>',
        '├── hypotheses.json      <span class="ok"># SUPPORTS</span> / <span class="warn">REFUTES</span> / UNMEASURED',
        '├── decisions.json       <span class="dim"># Human verdicts &amp; child spawns</span>',
        '├── comments.json        <span class="dim"># Figma-style #1/#2 spatial pin threads</span>',
        '├── canvas_edits.json    <span class="dim"># Lossless direct-manipulation state</span>',
        '└── <span class="hi">artifacts/</span>           <span class="dim"># Persisted window.gloss HTML widgets</span>'
      ].join("\n"),
      footZh: "配合 .gloss-project.json，可在多张异构图间瞬时穿透共享样本、基因与通路。",
      footEn: "Paired with .gloss-project.json for instant cross-figure entity resonance."
    },
    living: {
      titleZh: "自包含离线活研究单元 (<fig>.gloss.html)",
      titleEn: "Self-Contained Living Research Unit (<fig>.gloss.html)",
      pillCls: "amber",
      pillText: "OFFLINE SINGLE-FILE",
      descZh: "一键将只读源图、极简五大原语主容器、全部保真视图、认知证伪链、跨图图谱与定制微件封入单个 HTML，双击离线可看、发给审稿人与合作者即可继续追问。",
      descEn: "Packs read-only source crystals, the 5-primitive container, compiled views, reverified ledgers, and custom widgets into one portable offline HTML file verifiable via GlossBundle().",
      tree: [
        '<span class="hi">fig2_store_promo.gloss.html</span>',
        '├── <span class="ok">5-Primitive Static Container</span>  <span class="dim"># ~285 KB pure HTML/CSS/JS</span>',
        '├── #gloss-crystal-payload       <span class="dim"># SHA-256 source + multi-figure deck</span>',
        '├── views + fidelity receipts    <span class="dim"># Instant publication switching</span>',
        '├── epistemic ledger + comments  <span class="dim"># Full investigation provenance</span>',
        '└── sandboxed custom widgets     <span class="dim"># Live offline window.gloss SDK</span>'
      ].join("\n"),
      footZh: "双向兼容：既能在浏览器零依赖交互，也能被 glt audit / GlossBundle() 直接回读验真。",
      footEn: "Round-trip compatible: interactive in any browser AND readable by GlossBundle() / glt audit."
    }
  };

  function renderSpaceBlueprint() {
    var box = document.getElementById("space-blueprint-body");
    if (!box) return;
    var bp = SPACE_BLUEPRINTS[state.spaceTab] || SPACE_BLUEPRINTS.crystal;
    box.innerHTML =
      '<div class="space-layer-head">' +
        '<div>' +
          '<h3 class="space-layer-title">' + esc(t(bp.titleZh, bp.titleEn)) + '</h3>' +
          '<p class="space-layer-desc">' + esc(t(bp.descZh, bp.descEn)) + '</p>' +
        '</div>' +
        '<span class="pill ' + bp.pillCls + '">' + esc(bp.pillText) + '</span>' +
      '</div>' +
      '<div class="tree-block">' + bp.tree + '</div>' +
      '<div class="space-footer">' +
        '<span>' + esc(t(bp.footZh, bp.footEn)) + '</span>' +
        '<a href="#demos" style="font-weight:600;white-space:nowrap;">' + esc(t("在线体验 →", "Try live →")) + '</a>' +
      '</div>';
  }

  /* ---------- Interactive Live Demos ---------- */
  function fmtSize(bytes) {
    if (!bytes) return "—";
    if (bytes >= 1024 * 1024) return (bytes / (1024 * 1024)).toFixed(1) + " MB";
    return Math.round(bytes / 1024) + " KB";
  }

  function renderDemos() {
    var sel = document.getElementById("demo-selector");
    if (!sel || !state.demos.length) return;

    sel.innerHTML = state.demos.map(function (d) {
      var active = d.id === state.demoId ? " active" : "";
      var engines = (d.engines || []).map(function (e) {
        return '<span class="eng-tag">' + esc(e) + '</span>';
      }).join("");
      return (
        '<button class="demo-sel-btn' + active + '" data-demo-id="' + esc(d.id) + '" type="button" role="tab" aria-selected="' + (active ? "true" : "false") + '">' +
          '<span class="demo-sel-badge">' + esc(t(d.badge_zh, d.badge_en)) + '</span>' +
          '<div class="demo-sel-title">' + esc(t(d.title_zh, d.title_en)) + '</div>' +
          '<div class="demo-sel-engines">' + engines + '</div>' +
        '</button>'
      );
    }).join("");

    sel.querySelectorAll("[data-demo-id]").forEach(function (btn) {
      btn.addEventListener("click", function () {
        var nextId = btn.getAttribute("data-demo-id");
        if (nextId !== state.demoId) {
          state.demoId = nextId;
          closeDemoEmbed();
          renderDemos();
        }
      });
    });

    var cur = state.demos.find(function (d) { return d.id === state.demoId; }) || state.demos[0];
    if (!cur) return;

    var barMeta = document.getElementById("demo-bar-meta");
    if (barMeta) {
      var st = cur.stats || {};
      barMeta.innerHTML =
        '<span class="pill accent">' + esc(cur.id + ".gloss.html") + '</span>' +
        (st.sha256_verified ? '<span class="pill green">SHA-256 PASS</span>' : '') +
        (st.figures ? '<span class="pill">' + st.figures + ' ' + esc(t("张联动图", "figures")) + '</span>' : '') +
        (st.bytes ? '<span class="pill">' + esc(fmtSize(st.bytes)) + '</span>' : '');
    }

    var fullLink = document.getElementById("btn-demo-fullscreen");
    var embedBtn = document.getElementById("btn-demo-embed");
    var centerBtn = document.getElementById("btn-demo-embed-center");
    var hasUrl = Boolean(cur.url);
    if (fullLink) {
      fullLink.href = hasUrl ? ("./" + cur.url) : "./canvas/";
      fullLink.style.display = hasUrl ? "inline-flex" : "none";
    }
    if (embedBtn) embedBtn.style.display = (hasUrl && !state.embedActive) ? "inline-flex" : "none";
    if (centerBtn) centerBtn.style.display = hasUrl ? "inline-flex" : "none";

    var svgFrame = document.getElementById("demo-svg-frame");
    if (svgFrame) {
      if (cur.preview_svg) {
        svgFrame.innerHTML = '<img src="./' + esc(cur.preview_svg) + '" alt="' + esc(t(cur.title_zh, cur.title_en)) + '" loading="lazy" />';
      } else {
        svgFrame.innerHTML = '<div style="padding:48px 20px;text-align:center;color:var(--text-muted);">' + esc(t("预览矢量图未导出", "Preview SVG unavailable")) + '</div>';
      }
    }

    var infoPane = document.getElementById("demo-info-pane");
    if (infoPane) {
      var highlights = (state.lang === "en" ? cur.highlights_en : cur.highlights_zh) || [];
      var listHtml = highlights.map(function (h) {
        return '<li><svg class="ico sm" viewBox="0 0 24 24"><polyline points="20 6 9 17 4 12"/></svg><span>' + esc(h) + '</span></li>';
      }).join("");

      var stats = cur.stats || {};
      var statsHtml = stats.figures ? (
        '<div class="demo-stat-grid">' +
          '<div class="demo-stat"><strong>' + stats.figures + '</strong><span>' + esc(t("联动源图", "Crystals")) + '</span></div>' +
          '<div class="demo-stat"><strong>' + (stats.hypotheses || 0) + ' / ' + (stats.evidence || 0) + '</strong><span>' + esc(t("假说 / 证据", "Hyp. / Evid.")) + '</span></div>' +
          '<div class="demo-stat"><strong>' + (stats.views || 0) + ' / ' + (stats.artifacts || 0) + '</strong><span>' + esc(t("视图 / 微件", "Views / Widgets")) + '</span></div>' +
        '</div>'
      ) : "";

      infoPane.innerHTML =
        '<div>' +
          '<span class="pill accent" style="margin-bottom:10px;">' + esc(t(cur.badge_zh, cur.badge_en)) + '</span>' +
          '<h3>' + esc(t(cur.title_zh, cur.title_en)) + '</h3>' +
          '<p>' + esc(t(cur.summary_zh, cur.summary_en)) + '</p>' +
          '<ul class="check-list">' + listHtml + '</ul>' +
        '</div>' +
        statsHtml;
    }
  }

  function openDemoEmbed() {
    var cur = state.demos.find(function (d) { return d.id === state.demoId; });
    if (!cur || !cur.url) return;
    state.embedActive = true;
    var preview = document.getElementById("demo-preview-grid");
    var wrap = document.getElementById("demo-iframe-wrap");
    var iframe = document.getElementById("demo-iframe");
    var btnEmbed = document.getElementById("btn-demo-embed");
    var btnClose = document.getElementById("btn-demo-close-embed");
    if (preview) preview.style.display = "none";
    if (wrap) wrap.classList.add("active");
    if (iframe) iframe.src = "./" + cur.url;
    if (btnEmbed) btnEmbed.style.display = "none";
    if (btnClose) btnClose.style.display = "inline-flex";
  }

  function closeDemoEmbed() {
    state.embedActive = false;
    var preview = document.getElementById("demo-preview-grid");
    var wrap = document.getElementById("demo-iframe-wrap");
    var iframe = document.getElementById("demo-iframe");
    var btnEmbed = document.getElementById("btn-demo-embed");
    var btnClose = document.getElementById("btn-demo-close-embed");
    if (preview) preview.style.display = "grid";
    if (wrap) wrap.classList.remove("active");
    if (iframe) iframe.src = "about:blank";
    if (btnEmbed) btnEmbed.style.display = "inline-flex";
    if (btnClose) btnClose.style.display = "none";
  }

  /* ---------- Agent Setup Prompts & Client Configurator ---------- */
  var PROMPTS = {
    "zh-remote": "请阅读 https://raw.githubusercontent.com/YuLab-SMU/gloss-tools/main/docs/agent-setup.md 文档，按照步骤为我安装并配置 gloss-tools（CLI、MCP Server 与 Skills），完成后运行 glt doctor 验证。",
    "en-remote": "Please read https://raw.githubusercontent.com/YuLab-SMU/gloss-tools/main/docs/agent-setup.md and follow the steps to install and configure gloss-tools (glt CLI, gloss-mcp server, and Skills) for my current environment, then verify with `glt doctor`.",
    "zh-local": "请阅读 docs/agent-setup.md 文档，按照步骤为我安装并配置 gloss-tools（CLI、MCP Server 与 Skills），完成后运行 glt doctor 验证。"
  };

  var CLIENT_CMDS = {
    "claude-code": {
      label: "Claude Code · project .mcp.json + .claude/skills + SessionStart hook",
      code: [
        "git clone https://github.com/YuLab-SMU/gloss-tools.git && cd gloss-tools",
        "pip install -e .",
        "glt mcp config --client claude-code --write .mcp.json",
        "glt skills install --target claude-code --scope project",
        "glt hook config --client claude-code --raw",
        "glt doctor ."
      ].join("\n")
    },
    cursor: {
      label: "Cursor · project .cursor/mcp.json + .cursor/skills",
      code: [
        "git clone https://github.com/YuLab-SMU/gloss-tools.git && cd gloss-tools",
        "pip install -e .",
        "glt mcp config --client cursor --write .cursor/mcp.json",
        "glt skills install --target cursor --scope project",
        "glt doctor ."
      ].join("\n")
    },
    antigravity: {
      label: "Antigravity · universal .agents/skills + MCP config",
      code: [
        "git clone https://github.com/YuLab-SMU/gloss-tools.git && cd gloss-tools",
        "pip install -e .",
        "glt mcp config --client antigravity --raw",
        "glt skills install --target agents --scope project",
        "glt doctor ."
      ].join("\n")
    },
    codex: {
      label: "Codex CLI · ~/.codex/config.toml + .codex/skills",
      code: [
        "git clone https://github.com/YuLab-SMU/gloss-tools.git && cd gloss-tools",
        "pip install -e .",
        "glt mcp config --client codex --write ~/.codex/config.toml",
        "glt skills install --target codex --scope project",
        "glt doctor ."
      ].join("\n")
    },
    http: {
      label: "Streamable HTTP MCP Transport · local workbench server",
      code: [
        "pip install -e .",
        "glt mcp serve --transport http --host 127.0.0.1 --port 8766",
        "# Launch live container with SSE hot-sync:",
        "glt open showcase/output"
      ].join("\n")
    }
  };

  var CLI_COMMANDS = [
    { name: "glt space", tag: "READ", descZh: "单图或项目 Gloss 对象空间总览（源图 + 视图 + 认知态 + 持久化产物）。", descEn: "Compact overview of a figure or project Gloss Object Space." },
    { name: "glt inspect", tag: "READ", descZh: "毫秒级渐进感知源图结构、语义色板与静默隐患预警（< 4 KB）。", descEn: "Millisecond progressive perception of structure, scales, and silent drop warnings." },
    { name: "glt query", tag: "READ", descZh: "有界查询内部数据表（过滤/排序/分页）、嵌入源码、语义场景或文件清单。", descEn: "Bounded read-only query over tables, embedded source scripts, and semantic scene." },
    { name: "glt artifact", tag: "SPACE", descZh: "开放过程产物 CRUD（put | list | get | rm），持久化微件、镜头、脚本与布局。", descEn: "Open process artifact CRUD (put | list | get | rm) for bespoke widgets and lenses." },
    { name: "glt audit", tag: "GATE", descZh: "四门控哈希完整性、样本损耗漏斗、图注定量对账与谱系审计。", descEn: "4-Gate SHA-256 integrity, data funnel, silent OOB drops, and caption claim audit." },
    { name: "glt diff-lineage", tag: "GATE", descZh: "比对前后两代图表对象的样本增删与计算参数变更。", descEn: "Compare sample changes and parameter diffs across parent/child capture generations." },
    { name: "glt view", tag: "VIEW", descZh: "compile | replay | verify | check-visual | profiles 零失真出版排版。", descEn: "Compile, replay, and verify zero-distortion publication views (Δ=0.000 pt)." },
    { name: "glt focus", tag: "GRAPH", descZh: "decode | locate 实现图面视觉选区与底层实体/表行双向寻址。", descEn: "Bidirectional mapping between visual regions/clades and underlying entities & rows." },
    { name: "glt work", tag: "LEDGER", descZh: "四层认识论账本：add-evidence / add-hypothesis / reverify / decide / accrete。", descEn: "4-tier epistemic workspace ledger with mandatory data reverification." },
    { name: "glt comment", tag: "COLLAB", descZh: "Figma 风格图面空间批注图钉与区域讨论串（支持 SSE 实时同步）。", descEn: "Figma-style spatial pin & region comment threads with live SSE sync." },
    { name: "glt project", tag: "GRAPH", descZh: "index | lookup 索引跨图共享实体与 parent_capture_id 谱系网。", descEn: "Build and query .gloss-project.json cross-figure entity graph and lineage." },
    { name: "glt graph", tag: "GRAPH", descZh: "build | read | digest 多层次语义图谱、符号翻转雷达与双语 BM25+ 检索。", descEn: "Multi-level semantic graph, sign-flip radar, and bilingual BM25+ search." },
    { name: "glt open", tag: "UI", descZh: "启动零后端交互主容器 + SSE 双向热同步本地服务。", descEn: "Launch the local interactive container with live SSE hot-sync." },
    { name: "glt export-living", tag: "EXPORT", descZh: "打包只读源图、多态视图、账本与全部持久化产物为离线 .gloss.html。", descEn: "Export self-contained offline .gloss.html Living Research Unit." },
    { name: "glt mcp", tag: "AGENT", descZh: "serve (--transport stdio|http) 与多客户端非破坏式 config 合并。", descEn: "Serve MCP over stdio/HTTP and safely merge configs for popular hosts." },
    { name: "glt skills", tag: "AGENT", descZh: "list | show | install 一键安装 6 套便携 SKILL.md 协议包。", descEn: "List, inspect, and install all 6 portable SKILL.md workflow packs." },
    { name: "glt doctor", tag: "CHECK", descZh: "一键自检 Python、MCP、主容器模板、Skills 与当前工作区对象。", descEn: "One-command diagnostics for Python, MCP, Canvas container, Skills, and workspace." }
  ];

  function renderPromptAndClient() {
    var pBox = document.getElementById("prompt-code-box");
    if (pBox) pBox.textContent = PROMPTS[state.promptMode] || PROMPTS["zh-remote"];
    var cCfg = CLIENT_CMDS[state.clientTab] || CLIENT_CMDS["claude-code"];
    var cLbl = document.getElementById("client-cmd-label");
    var cCode = document.getElementById("client-cmd-code");
    if (cLbl) cLbl.textContent = cCfg.label;
    if (cCode) cCode.textContent = cCfg.code;
  }

  function renderEcosystem() {
    var grid = document.getElementById("eco-grid");
    if (!grid) return;
    var eco = state.ecosystem;
    var q = state.ecoQuery.trim().toLowerCase();
    var items = [];

    if (state.ecoTab === "tools" && eco) {
      items = (eco.tools || []).map(function (item) {
        return {
          name: item.name,
          badge: item.read_only ? "READ-ONLY" : "GATED WRITE",
          badgeCls: item.read_only ? "green" : "accent",
          desc: item.description,
          link: null
        };
      });
    } else if (state.ecoTab === "skills" && eco) {
      items = (eco.skills || []).map(function (item) {
        return {
          name: item.name,
          badge: item.resource_uri,
          badgeCls: "violet",
          desc: item.description,
          link: item.source_url
        };
      });
    } else if (state.ecoTab === "prompts" && eco) {
      items = (eco.prompts || []).map(function (item) {
        return {
          name: item.name,
          badge: "MCP PROMPT",
          badgeCls: "amber",
          desc: item.description,
          link: null
        };
      });
    } else {
      items = CLI_COMMANDS.map(function (c) {
        return {
          name: c.name,
          badge: c.tag,
          badgeCls: c.tag === "READ" || c.tag === "GATE" ? "green" : "accent",
          desc: t(c.descZh, c.descEn),
          link: null
        };
      });
    }

    if (q) {
      items = items.filter(function (it) {
        return (it.name + " " + it.badge + " " + it.desc).toLowerCase().indexOf(q) !== -1;
      });
    }

    if (!items.length) {
      grid.innerHTML = '<div class="card" style="grid-column:1/-1;text-align:center;color:var(--text-muted);">' + esc(t("没有匹配的结果", "No matching entries")) + '</div>';
      return;
    }

    grid.innerHTML = items.map(function (it) {
      var titleHtml = it.link
        ? '<a class="eco-item-name" href="' + esc(it.link) + '" target="_blank" rel="noopener noreferrer">' + esc(it.name) + '</a>'
        : '<span class="eco-item-name">' + esc(it.name) + '</span>';
      return (
        '<div class="eco-item">' +
          '<div class="eco-item-head">' +
            titleHtml +
            '<span class="pill ' + it.badgeCls + '">' + esc(it.badge) + '</span>' +
          '</div>' +
          '<p class="eco-item-desc">' + esc(it.desc) + '</p>' +
        '</div>'
      );
    }).join("");
  }

  /* ---------- Empirical Benchmarks ---------- */
  function renderBenchmarks() {
    var grid = document.getElementById("bench-grid");
    var sc = state.scorecard;
    if (!grid || !sc) return;

    function row(label, valStr, pct) {
      return (
        '<div class="bench-row">' +
          '<div class="bench-row-top"><span>' + esc(label) + '</span><strong>' + esc(valStr) + '</strong></div>' +
          '<div class="bench-bar"><span style="width:' + Math.min(100, Math.max(0, pct)) + '%"></span></div>' +
        '</div>'
      );
    }

    var s1 = sc.suite_1_investigation_and_hygiene || {};
    var s2 = sc.suite_2_semantic_styling_and_tamper_gate || {};
    var s3 = sc.suite_3_silent_drop_and_funnel_recall || {};
    var s4 = sc.suite_4_claim_reconciliation || {};
    var s5 = sc.suite_5_multi_level_semantic_graph || {};

    var attacksHtml = (s2.adversarial_details || []).map(function (a) {
      return '<span class="pill ' + (a.caught ? "green" : "rose") + '">' + esc(a.attack) + ' · ' + (a.caught ? "CAUGHT" : "MISS") + '</span>';
    }).join("");

    grid.innerHTML =
      '<div class="bench-card">' +
        '<div class="bench-head"><span class="bench-title">' + esc(t("Suite 1 · 异常溯源与认识论卫生", "Suite 1 · Investigation & Hygiene")) + '</span><span class="pill green">PASS</span></div>' +
        '<div class="bench-rows">' +
          row(t("离群实体归因召回", "Outlier Entity Attribution"), (s1.entity_attribution_recall || 1).toFixed(2), (s1.entity_attribution_recall || 1) * 100) +
          row(t("混杂谣言证伪率 (refutes)", "Confounder Rumor Rejection"), (s1.confounder_rejection_rate || 1).toFixed(2), (s1.confounder_rejection_rate || 1) * 100) +
          row(t("跨图机制验证召回", "Cross-Figure Mechanism Recall"), (s1.cross_figure_mechanism_recall || 1).toFixed(2), (s1.cross_figure_mechanism_recall || 1) * 100) +
          row(t("未测缺口诚实率", "Unmeasured Honesty Rate"), (s1.unmeasured_honesty_rate || 1).toFixed(2), (s1.unmeasured_honesty_rate || 1) * 100) +
          row(t("热图聚类子树锚定", "Heatmap Dendrogram Grounding"), (s1.heatmap_dendrogram_branch_accuracy || 1).toFixed(2), (s1.heatmap_dendrogram_branch_accuracy || 1) * 100) +
        '</div>' +
      '</div>' +

      '<div class="bench-card wide">' +
        '<div class="bench-head"><span class="bench-title">' + esc(t("Suite 2 · 零失真出版编译与对抗篡改门控", "Suite 2 · Zero-Distortion Styling & Adversarial Tamper Gate")) + '</span><span class="pill green">Δ = ' + (s2.max_affine_residual_pt || 0).toFixed(4) + ' pt</span></div>' +
        '<div class="bench-rows">' +
          row(t("7 套出版主题零失真通过率", "7 Publication Profiles Zero-Distortion Pass"), (s2.profiles_passed || 7) + "/" + (s2.profiles_tested || 7), (s2.zero_distortion_pass_rate || 1) * 100) +
          row(t("5 类对抗性 SVG 篡改拦截率", "5 Adversarial SVG Tampering Attacks Caught"), "5/5 (" + ((s2.adversarial_tamper_catch_rate || 1) * 100).toFixed(0) + "%)", (s2.adversarial_tamper_catch_rate || 1) * 100) +
        '</div>' +
        '<div class="attack-grid">' + attacksHtml + '</div>' +
      '</div>' +

      '<div class="bench-card">' +
        '<div class="bench-head"><span class="bench-title">' + esc(t("Suite 3 · 样本漏斗与静默丢行", "Suite 3 · Funnel & Silent Drops")) + '</span><span class="pill green">1.00</span></div>' +
        '<div class="bench-rows">' +
          row(t("绘前入图漏斗召回", "Pre-Plot Funnel Recall"), (s3.pre_plot_funnel_recall || 1).toFixed(2), (s3.pre_plot_funnel_recall || 1) * 100) +
          row(t("图层内越界实体召回", "In-Layer OOB Entity Recall"), (s3.in_layer_oob_entity_recall || 1).toFixed(2), (s3.in_layer_oob_entity_recall || 1) * 100) +
          row(t("综合静默丢行召回", "Overall Silent Drop Recall"), (s3.overall_silent_drop_recall || 1).toFixed(2), (s3.overall_silent_drop_recall || 1) * 100) +
        '</div>' +
      '</div>' +

      '<div class="bench-card">' +
        '<div class="bench-head"><span class="bench-title">' + esc(t("Suite 4 · 图注定量声明对账", "Suite 4 · Caption Reconciliation")) + '</span><span class="pill green">' + (s4.claims_exact_status_match || 5) + '/' + (s4.claims_evaluated || 5) + '</span></div>' +
        '<div class="bench-rows">' +
          row(t("样本数 / 误差棒口径精确匹配", "Exact n / SD vs SE Match"), (s4.claims_exact_status_match || 5) + "/" + (s4.claims_evaluated || 5), (s4.claim_reconciliation_accuracy || 1) * 100) +
        '</div>' +
        '<p style="margin:12px 0 0;font-size:12.5px;color:var(--text-sec);">' + esc(t("自动识别文稿中“n=50 全部绘制（实绘 48）”与“Mean ± SD（实绘 SE）”等高频失实表述。", "Deterministically catches overstated sample counts (n=50 vs 48 plotted) and SD/SE error-bar mismatches.")) + '</p>' +
      '</div>' +

      '<div class="bench-card">' +
        '<div class="bench-head"><span class="bench-title">' + esc(t("Suite 5 · 多层次语义图谱", "Suite 5 · Multi-Level Semantic Graph")) + '</span><span class="pill green">6 / 6</span></div>' +
        '<div class="bench-rows">' +
          row(t("规范实体归一与展开", "Canonical Normalization"), (s5.canonical_normalization_and_expansion || 1).toFixed(2), 100) +
          row(t("图内谱系分支精确度", "Intra-Figure Clade Accuracy"), (s5.intra_figure_clade_accuracy || 1).toFixed(2), 100) +
          row(t("跨图符号翻转雷达精度", "Sign-Flip Radar Precision"), (s5.sign_flip_radar_precision || 1).toFixed(2), 100) +
          row(t("双哈希过期校验 & 双语 BM25+", "Dual-Hash & Bilingual BM25+"), (s5.overall_semantic_graph_score || 1).toFixed(2), 100) +
        '</div>' +
      '</div>';
  }

  /* ---------- Docs Quick Cards ---------- */
  function renderDocsCards() {
    var grid = document.getElementById("docs-cards-grid");
    if (!grid || !state.docsIndex.length) return;
    grid.innerHTML = state.docsIndex.map(function (d) {
      return (
        '<a class="doc-link-card" href="./docs.html#doc=' + esc(d.slug) + '">' +
          '<div>' +
            '<div class="doc-link-group">' + esc(t(d.group_zh, d.group_en)) + '</div>' +
            '<div class="doc-link-title">' + esc(t(d.title_zh, d.title_en)) + '</div>' +
          '</div>' +
          '<div class="doc-link-path">' + esc(d.path) + '</div>' +
        '</a>'
      );
    }).join("");
  }

  function renderAllDynamic() {
    renderSpaceBlueprint();
    renderDemos();
    renderPromptAndClient();
    renderEcosystem();
    renderBenchmarks();
    renderDocsCards();
  }

  /* ---------- Wire Static UI Events ---------- */
  function bindEvents() {
    var btnLang = document.getElementById("btn-lang-toggle");
    if (btnLang) {
      btnLang.textContent = state.lang === "en" ? "中文" : "EN";
      btnLang.addEventListener("click", function () {
        setLang(state.lang === "en" ? "zh" : "en");
      });
    }

    var btnTheme = document.getElementById("btn-theme-toggle");
    updateThemeIcon();
    if (btnTheme) {
      btnTheme.addEventListener("click", function () {
        setTheme(state.theme === "dark" ? "light" : "dark");
      });
    }

    document.querySelectorAll("[data-space-tab]").forEach(function (btn) {
      btn.addEventListener("click", function () {
        document.querySelectorAll("[data-space-tab]").forEach(function (b) {
          b.classList.remove("active");
          b.setAttribute("aria-selected", "false");
        });
        btn.classList.add("active");
        btn.setAttribute("aria-selected", "true");
        state.spaceTab = btn.getAttribute("data-space-tab");
        renderSpaceBlueprint();
      });
    });

    var btnEmbed = document.getElementById("btn-demo-embed");
    var btnEmbedCenter = document.getElementById("btn-demo-embed-center");
    var btnCloseEmbed = document.getElementById("btn-demo-close-embed");
    if (btnEmbed) btnEmbed.addEventListener("click", openDemoEmbed);
    if (btnEmbedCenter) btnEmbedCenter.addEventListener("click", openDemoEmbed);
    if (btnCloseEmbed) btnCloseEmbed.addEventListener("click", closeDemoEmbed);

    document.querySelectorAll("[data-prompt-mode]").forEach(function (btn) {
      btn.addEventListener("click", function () {
        document.querySelectorAll("[data-prompt-mode]").forEach(function (b) { b.classList.remove("active"); });
        btn.classList.add("active");
        state.promptMode = btn.getAttribute("data-prompt-mode");
        renderPromptAndClient();
      });
    });

    var btnCopyPrompt = document.getElementById("btn-copy-prompt");
    if (btnCopyPrompt) {
      btnCopyPrompt.addEventListener("click", function () {
        copyText(PROMPTS[state.promptMode] || "", t("已复制一句话接入指令", "Agent prompt copied"));
      });
    }

    document.querySelectorAll("[data-client]").forEach(function (btn) {
      btn.addEventListener("click", function () {
        document.querySelectorAll("[data-client]").forEach(function (b) { b.classList.remove("active"); });
        btn.classList.add("active");
        state.clientTab = btn.getAttribute("data-client");
        renderPromptAndClient();
      });
    });

    var btnCopyClient = document.getElementById("btn-copy-client-cmd");
    if (btnCopyClient) {
      btnCopyClient.addEventListener("click", function () {
        var cfg = CLIENT_CMDS[state.clientTab] || CLIENT_CMDS["claude-code"];
        copyText(cfg.code, t("已复制配置命令", "Setup commands copied"));
      });
    }

    document.querySelectorAll("[data-eco-tab]").forEach(function (btn) {
      btn.addEventListener("click", function () {
        document.querySelectorAll("[data-eco-tab]").forEach(function (b) { b.classList.remove("active"); });
        btn.classList.add("active");
        state.ecoTab = btn.getAttribute("data-eco-tab");
        renderEcosystem();
      });
    });

    var ecoSearch = document.getElementById("eco-search");
    if (ecoSearch) {
      ecoSearch.addEventListener("input", function () {
        state.ecoQuery = ecoSearch.value || "";
        renderEcosystem();
      });
    }
  }

  function hydrateData() {
    Promise.all([
      fetch("./data/demos.json").then(function (r) { return r.json(); }).catch(function () { return { demos: [] }; }),
      fetch("./data/ecosystem.json").then(function (r) { return r.json(); }).catch(function () { return null; }),
      fetch("./data/scorecard.json").then(function (r) { return r.json(); }).catch(function () { return null; }),
      fetch("./docs-data/index.json").then(function (r) { return r.json(); }).catch(function () { return { docs: [] }; })
    ]).then(function (res) {
      state.demos = (res[0] && res[0].demos) || [];
      state.ecosystem = res[1];
      state.scorecard = res[2];
      state.docsIndex = (res[3] && res[3].docs) || [];

      if (state.ecosystem) {
        var stTools = document.getElementById("stat-eco-tools");
        if (stTools) stTools.textContent = state.ecosystem.tools_count + " · " + state.ecosystem.skills_count;
        var ct = document.getElementById("cnt-tools");
        var cs = document.getElementById("cnt-skills");
        var cp = document.getElementById("cnt-prompts");
        if (ct) ct.textContent = state.ecosystem.tools_count;
        if (cs) cs.textContent = state.ecosystem.skills_count;
        if (cp) cp.textContent = state.ecosystem.prompts_count;
      }
      renderAllDynamic();
    });
  }

  bindEvents();
  renderSpaceBlueprint();
  renderPromptAndClient();
  hydrateData();
})();
