// A lesson points to a real, independently openable Canvas. Read only the
// visible controls of this frame. The guide never drives a click or changes data.
(() => {
  "use strict";
  const $ = id => document.getElementById(id);
  const t = pair => pair[document.documentElement.lang === "en" ? 1 : 0];
  const visible = (doc, selector) => Array.from(doc.querySelectorAll(selector)).find(el => el.getClientRects().length);
  const has = (selector, value) => doc => {
    const el = visible(doc, selector);
    return el && (!value || el.textContent.includes(value));
  };
  const selected = (doc, name) => visible(doc, "#reading-guide h2")?.textContent.trim() === name;
  const cg = "cellgemma-perturbation";
  const sets = "fig=cg2_cellgemma_comparecluster&members=E0029";
  const first = "fig=cg1_resistant_volcano";
  const start = "guide-what-is-gloss";
  const trace = "guide-canvas-reading";
  const onFork = has('.gk-tree-node.is-active[data-gk-tree-node="P1_tree::21"]');
  const shaded = has('[data-tree-band="P1_tree::21"]');
  const named = doc => shaded(doc) && has('[data-tree-ink="P1_tree::21"] text')(doc);
  const ringFork = has('.gk-tree-node.is-active[data-gk-tree-node="P1_tree::26"]');
  const ringShade = has('path[data-tree-band="P1_tree::26"]');
  const ringName = doc => ringShade(doc) && has('[data-tree-ink="P1_tree::26"] text')(doc);
  const lessons = [
    {
      id: cg, project: cg, label: ["读一个点", "Read a point"], guide: start, query: first,
      question: ["DUSP6 在哪组表达更高？", "Which group has higher DUSP6 expression?"],
      steps: [
        [["点火山图右上角的 DUSP6，也可在「读图提示」中搜索。", "Select DUSP6 at the upper right, or search in 读图提示."],
          doc => selected(doc, "DUSP6") && has("#reading-guide .read-raw")(doc)],
        [["展开「查看原始字段」，对照 log₂FC 和倍数。", "Expand 查看原始字段 to compare log₂FC with the fold change."],
          doc => selected(doc, "DUSP6") && has("#reading-guide .read-raw[open]")(doc)]
      ],
      result: ["耐药组更高。log₂FC 为 +2.95，约为免疫敏感组的 7.73 倍。", "Higher in the resistant group. A log₂FC of +2.95 means about 7.73 times as high."]
    },
    {
      id: "limits", project: cg, label: ["核对越界点", "Check clipped points"], guide: "guide-plotting-audit", query: first,
      question: ["为什么看不到 HLA-A？", "Why is HLA-A missing from the plot?"],
      steps: [
        [["点画布顶部的盾牌，查看越界提示。", "Open the shield at the top of the canvas."], has(".trust-read [data-trust-point]")],
        [["点 HLA-A，查看原表中的纵轴数值。", "Select HLA-A to check its original y value."], has('[data-trust-point][aria-expanded="true"]', "HLA-A")]
      ],
      result: ["纵轴值 13.4 超过显示范围。点「在图边标出」可以看它的方向。", "13.4 is outside the y range. 在图边标出 marks its direction at the boundary."]
    },
    {
      id: "members", project: cg, label: ["从气泡追到热图", "From bubble to heatmap"], guide: trace, query: sets,
      question: ["气泡里的 B2M 还出现在哪里？", "Where else does B2M appear?"],
      steps: [
        [["这颗气泡有 9 个成员。选 B2M，看看各图的匹配结果。", "Select B2M in the list of nine members to see matches across charts."],
          has("#member-results .member-caption strong", "B2M")],
        [["点「在关系图中追踪」，保留这颗气泡。", "Choose 在关系图中追踪 to follow this bubble into the map."], has('.rl-member[data-rel-member="B2M"][aria-pressed=true]')],
        [["点「图 4 · 热图」，核对这一行的数据。", "Select 图 4 · 热图 to inspect its row."],
          doc => has(".rl-detail-title", "B2M")(doc) && has(".rl-page h2", "热图")(doc) && doc.querySelectorAll(".rl-page dd").length === 6]
      ],
      result: ["6 个格子对应同一基因的 6 列。试试 ICAM1，观察这一行怎么变。", "Six cells, one gene. Select ICAM1 to inspect another row."]
    },
    {
      id: "evidence", project: cg, label: ["核对假说", "Check a hypothesis"], guide: "guide-point-investigate", query: "surface=workbench&panel=research",
      question: ["这条假说实际比较了哪个基因？", "Which gene did the check compare?"],
      steps: [
        [["在假说列表中打开标有「数据支持」的记录。", "Open the hypothesis labelled 数据支持."], has(".wb-research [data-rs-place]", "B2M")],
        [["展开「核验过程」，核对比较对象和来源图。", "Open 核验过程 to inspect the comparison and its source."],
          doc => has(".wb-research [data-rs-place]", "B2M")(doc) && has(".wb-research .read-raw[open] summary", "核验过程")(doc)]
      ],
      result: ["这里核对的是图 4 的 B2M。记录中其他基因仍需单独验证。", "This check used B2M in Figure 4. Other genes need separate checks."]
    },
    {
      id: "leader", project: cg, label: ["选择标签引线", "Select a label line"], guide: "guide-publication-studio", query: first,
      question: ["怎么单独选中 ETV4 的引线？", "How can you select the ETV4 leader line?"],
      steps: [
        [["点画布顶部「编辑」，找到「样式」。", "Choose 编辑 in the toolbar and find 样式."], has("#leader-picker")],
        [["在「按标签选择引线」中选 ETV4，也可以直接点短线。", "Choose ETV4 in 按标签选择引线 or click its line."],
          doc => visible(doc, ".leader-card") && visible(doc, "#leader-picker")?.selectedOptions[0]?.textContent.trim() === "ETV4"]
      ],
      result: ["试着调整线型。移动标签时，数据端仍指向原来的点。", "Try a new line style. Moving the label keeps its data anchor in place."]
    },
    {
      id: "review", project: cg, label: ["检查分享范围", "Check sharing scope"], guide: "guide-reviewer-sharing", query: first,
      question: ["单图审阅会保留 raw 表的几列？", "How many raw columns will be shared?"],
      steps: [
        [["点「导出」，先不要下载文件。", "Open 导出. No download is required."], has("#share-preview-box")],
        [["向下找到「查看审阅范围」，展开查看各表列数。", "Scroll to 查看审阅范围 and expand it to check column counts."], has("#share-preview-box[open]")]
      ],
      result: ["这里的 raw 表保留 8 列。向下核对移除项，分享前还要检查图中文字和图像。", "The raw table keeps 8 columns. Scroll to check exclusions. Review labels and images before sharing."]
    },
    {
      id: "ibd-multiomics", project: "ibd-multiomics", guide: "guide-point-investigate", query: "surface=manuscript-plate",
      question: ["图注中的 UC_019 在哪里？", "Where is UC_019 in this plate?"],
      steps: [
        [["向下找到组图的图注，点 UC_019，查看样本信息。", "Scroll to the figure legend and select UC_019."], has("#plate-focus-bar", "UC_019")]
      ],
      result: ["UC_019 的测序批次是 Batch_2。点「在工作台看全表」可继续核对。", "UC_019 belongs to Batch_2. 在工作台看全表 opens the full table."]
    },
    {
      id: "hcc-oncoprint", project: "hcc-oncoprint", guide: "guide-publication-revision", query: "surface=manuscript-plate",
      question: ["组图里哪几处指向同一个样本？", "Which panels refer to the same sample?"],
      steps: [
        [["在组图下方的图注点 HCC_P19，观察高亮与样本信息。", "Select HCC_P19 in the legend below the panels and look for highlights."], has("#plate-focus-bar", "HCC_P19")]
      ],
      result: ["HCC_P19 的 TMB 为 14.60。对照样本栏，再点「清除」回到整张组图。", "HCC_P19 has a TMB of 14.60. Check the sample bar, then use 清除 to restore the plate."]
    },
    {
      id: "h5n1-phylogeny", project: "h5n1-phylogeny", guide: start, query: "",
      question: ["如何读树上的一个末端标签？", "How do you read one tip label?"],
      steps: [
        [["在读图提示中任选一个示例，或点树上的末端标签。", "Choose an example in the reading guide or a tip label on the tree."], has("#reading-guide [data-read=back]")]
      ],
      result: ["对照高亮位置和选中名称。点「返回全图」可以重新选择。", "Compare the highlight with the selected name. Use 返回全图 to start over."]
    },
    {
      id: "tree-notes", project: "tree-notes", guide: "guide-tree-notes", query: "",
      question: ["怎样给整支上色、起名？", "How do you highlight and name a clade?"],
      steps: [
        [["沿 S09 和 S12 向左看，点两条路径第一次相遇的蓝点。", "Follow S09 and S12 to the left. Select the blue dot where their paths first meet."], onFork],
        [["确认选中 S09 到 S12 四个样本，点「高亮整支」。", "Check for S09 through S12, then choose 高亮整支 to shade the clade."],
          doc => onFork(doc) && shaded(doc)],
        [["在「分支名称」中写入「支系 A」，点「加标签」。", "Enter “Clade A” in 分支名称 and choose 加标签."], named],
        [["点图中的 S09。刚才的底色和名字还在吗？", "Select S09 on the tree. Check that the shading and name stay in place."],
          doc => named(doc) && selected(doc,"S09") && has('[data-tree-target="P1_tree::tip:9"]')(doc)],
        [["在「箭头说明」中写入「核对地点」，点「加箭头」。", "Enter “Check site” in 箭头说明 and choose 加箭头."],
          doc => named(doc) && has('[data-tree-ink="P1_tree::tip:9"] line[marker-end] + text')(doc)]
      ],
      result: ["点「返回全图」看成图。再点支系名或箭头文字就能修改。", "Choose 返回全图 to see the result. Select either label to edit it."],
      followUp: ["导出成图或接着编辑 →", "Export or keep editing →"]
    },
    {
      id: "ring-notes", project: "ring-notes", guide: "guide-tree-notes", query: "",
      label: ["标注多圈树", "Annotate a circular tree"],
      question: ["怎样标出一支，再指向外圈的一根柱？", "How do you mark a clade and point to one bar?"],
      steps: [
        [["在左下方，从 S09 和 S12 向圆心看，点两条路径相遇的蓝点。", "At the lower left, follow S09 and S12 inward. Select the blue fork where they meet."], ringFork],
        [["确认选中了 S09 到 S12，点「高亮整支」。", "Check for S09 through S12, then choose 高亮整支."], doc => ringFork(doc) && ringShade(doc)],
        [["写入「支系 A」，点「加标签」。拖菱形可以切换圈层，拖文字可以调整位置。", "Enter “Clade A” and choose 加标签. Drag the diamond to change the span or the label to reposition it."], ringName],
        [["点右上方 S02 对应的蓝柱。也可以点 S02，再选「第 3 圈」。", "Select the blue bar above S02 at the upper right, or select S02 and choose 第 3 圈."],
          doc => ringName(doc) && selected(doc,"S02") && has('[data-tree-target="P1_tree::tip:2::ring:3"]')(doc)],
        [["确认 visits 为 10，输入「记录 10 次」，点「加箭头」。", "Check that visits is 10. Enter “10 visits” and choose 加箭头."],
          doc => ringName(doc) && has('[data-tree-ink="P1_tree::tip:2::ring:3"] polyline[marker-end] + text')(doc)]
      ],
      result: ["点「返回全图」看成图。试着拖动文字，箭头仍然指向 S02 的蓝柱。", "Choose 返回全图 and drag the label. The arrow stays on the S02 bar."],
      followUp: ["查看标注和导出方法 →", "Annotation and export guide →"]
    }
  ];

  const projects = [
    [cg, ["基因表达", "Gene expression"], ["火山图、气泡图和热图", "Volcano, bubble plot and heatmap"]],
    ["ibd-multiomics", ["多组学热图", "Multi-omics"], ["从图注找样本", "Trace a sample from a legend"]],
    ["hcc-oncoprint", ["肿瘤组图", "Cancer panels"], ["跨图核对样本", "Match a sample across panels"]],
    ["h5n1-phylogeny", ["进化树", "Phylogeny"], ["查看末端标签", "Read a tip label"]],
    ["tree-notes", ["矩形树标注", "Rectangular tree"], ["高亮、命名、加箭头", "Shade, name and point"]],
    ["ring-notes", ["多圈树标注", "Circular tree"], ["拖动扇形、标注外圈", "Adjust a sector and point to a track"]]
  ];
  const aliases = { "coffee-promo": cg, "natmed-myeloid": "ibd-multiomics" };
  let demos = [], lesson, step, stop, status, manifestFailed = false;
  const completed = new Set();
  const small = matchMedia("(max-width: 1040px)");

  function renderCases() {
    $("cases").replaceChildren();
    for (const [id, title, description] of projects) {
      const group = document.createElement("section");
      const current = id === lesson.project;
      group.classList.toggle("current", current);
      const entry = document.createElement("a");
      entry.className = "case";
      entry.href = "#" + (current ? lesson.id : id);
      const thumb = document.createElement("img");
      thumb.alt = "";
      const preview = demos.find(item => item.id === id)?.preview_svg;
      if (preview) {
        thumb.src = preview;
        thumb.onerror = () => thumb.remove();
        entry.append(thumb);
      }
      const caption = document.createElement("span");
      caption.textContent = t(title);
      const sub = document.createElement("small");
      sub.textContent = t(description);
      caption.append(sub);
      entry.append(caption);
      group.append(entry);
      if (current && id === lesson.id && id !== cg) entry.setAttribute("aria-current","page");
      if (id === cg && current) {
        for (const [index, item] of lessons.filter(item => item.project === id).entries()) {
          const link = document.createElement("a");
          link.href = "#" + item.id;
          link.className = "task";
          if (item === lesson) link.setAttribute("aria-current","page");
          const number = document.createElement("span");
          number.textContent = String(index + 1).padStart(2,"0");
          link.append(number, t(item.label));
          group.append(link);
        }
      }
      $("cases").append(group);
    }
    markFinished();
  }

  function markFinished() {
    for (const link of $("cases").querySelectorAll("a")) {
      const groupTitle = link.classList.contains("case") && link.nextElementSibling;
      link.classList.toggle("done", !groupTitle && completed.has(link.hash.slice(1)));
    }
  }

  function renderCue() {
    const done = step === lesson.steps.length;
    $("lesson").classList.toggle("solved", done);
    $("counter").textContent = done ? "✓ " + t(lesson.guide === "guide-tree-notes" ? ["已标注", "Annotated"] : ["已找到", "Found"]) : (step + 1) + " / " + lesson.steps.length;
    $("instruction").textContent = t(done ? lesson.result : lesson.steps[step][0]);
    const next = lessons[lessons.indexOf(lesson) + 1];
    $("advance").hidden = !done;
    $("advance").href = lesson.followUp ? "./docs.html#doc=" + lesson.guide : next ? "#" + next.id : "./docs.html#doc=" + start;
    $("advance").target = lesson.followUp ? "_blank" : "_self";
    $("advance").rel = "noopener";
    $("advance").textContent = t(lesson.followUp || (next ? ["下一题 →", "Next →"] : ["回到教程 →", "Go to guide →"]));
  }

  function renderText() {
    renderCases();
    $("question").textContent = t(lesson.question);
    $("guide").href = "./docs.html#doc=" + lesson.guide;
    document.title = t(lesson.question) + " · Gloss";
    renderCue();
    $("status").hidden = !status;
    $("status").textContent = status ? t(status) : "";
    const frame = $("stage").querySelector("iframe");
    if (frame) frame.title = t(lesson.question);
  }

  function showError(message) {
    status = message;
    $("status").hidden = false;
    $("status").textContent = t(message);
  }

  // Observe one same-origin demo at a time. Recheck on disclosure and
  // selection changes, never poll, persist, or copy any displayed data.
  function observe(frame) {
    let observer, scheduled, ready = false;
    const timeout = setTimeout(() => {
      if (!ready) showError(["载入较慢。可点「重来」或独立打开。", "Still loading. Reset or open in a new tab."]);
    }, 15000);
    function check() {
      scheduled = 0;
      const doc = frame.contentDocument;
      if (!doc || !frame.isConnected) return;
      if (!ready) {
        if (!frame.contentWindow.glossContainer?.getState().figureId) return;
        ready = true;
        clearTimeout(timeout);
        status = null;
        $("status").hidden = true;
      }
      // Reflect what the reader can act on now, including backtracking or
      // choosing the target member directly in the relationship map.
      let reached = 0;
      lesson.steps.forEach(([, matches], index) => {
        if (matches(doc)) reached = index + 1;
      });
      if (step === reached) return;
      step = reached;
      if (step === lesson.steps.length) {
        completed.add(lesson.id);
        markFinished();
        observer.disconnect();
      }
      renderCue();
    }
    frame.onload = () => {
      observer?.disconnect();
      const doc = frame.contentDocument;
      if (!doc?.getElementById("gloss-crystal-payload")) {
        clearTimeout(timeout);
        showError(["示例文件不可用，请重试或查看教程。", "Example unavailable. Reset or open the guide."]);
        return;
      }
      observer = new MutationObserver(() => {
        if (!scheduled) scheduled = requestAnimationFrame(check);
      });
      observer.observe(doc.body, {subtree:true, childList:true, attributes:true,
        attributeFilter:["open", "aria-pressed", "aria-expanded", "hidden", "data-reading"]});
      check();
    };
    return () => {
      clearTimeout(timeout);
      cancelAnimationFrame(scheduled);
      observer?.disconnect();
      frame.onload = null;
      frame.remove();
    };
  }

  function openExercise() {
    stop?.();
    const hash = location.hash.slice(1);
    lesson = lessons.find(item => item.id === (aliases[hash] || hash)) || lessons[0];
    step = 0;
    const demo = demos.find(item => item.id === lesson.project);
    $("release").textContent = demo?.canvas_version ? "v" + demo.canvas_version : "";
    const file = "demos/" + lesson.project + ".gloss.html";
    const available = demo?.url === file;
    const query = lesson.query ? "?" + lesson.query : "";
    $("full").href = (available ? "./" : "https://yulab-smu.top/gloss-tools/") + file + query;
    status = available ? ["载入画布…", "Loading canvas…"] :
      ["此预览未包含示例文件。点「独立打开」访问在线画布。", "This preview has no demo files. Use New tab to visit the live canvas."];
    renderText();
    if (!available) return;
    const frame = document.createElement("iframe");
    frame.title = t(lesson.question);
    frame.src = file + "?chrome=full" + (lesson.query ? "&" + lesson.query : "");
    frame.allow = "fullscreen";
    stop = observe(frame);
    $("stage").append(frame);
  }

  function menu(open) {
    $("choose").setAttribute("aria-expanded", String(open));
    $("lessons").hidden = small.matches && !open;
    if (open) $("cases").querySelector('[aria-current]')?.focus();
  }
  $("choose").onclick = () => menu($("lessons").hidden);
  $("cases").onclick = event => {
    if (!event.target.closest("a")) return;
    if (small.matches) menu(false);
    $("question").focus({preventScroll:true});
  };
  document.addEventListener("keydown", e => {
    if (e.key === "Escape" && small.matches && !$("lessons").hidden) {
      menu(false);
      $("choose").focus();
    }
  });
  document.addEventListener("pointerdown", e => {
    if (small.matches && !e.target.closest("#lessons,#choose")) menu(false);
  });
  small.addEventListener("change", () => menu(false));
  menu(false);
  $("retry").onclick = () => {
    if (manifestFailed) location.reload();
    else {
      completed.delete(lesson.id);
      openExercise();
    }
  };
  document.addEventListener("portal-language", () => { if (lesson) renderText(); });
  window.addEventListener("hashchange", () => {
    if (!lesson) return;
    openExercise();
    $("question").focus({preventScroll:true});
  });
  fetch("./data/demos.json").then(response => {
    if (!response.ok) throw new Error(response.status);
    return response.json();
  }).then(data => {
    demos = data.demos;
  }).catch(() => { manifestFailed = true; }).finally(openExercise);
})();
