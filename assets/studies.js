// Use the captured scene without replotting or moving overlapping observations.
(() => {
  "use strict";
  const $ = id => document.getElementById(id);
  const t = (zh, en) => document.documentElement.dataset.lang === "en" ? en : zh;
  const article = document.querySelector("article");
  const links = document.querySelectorAll(".studies a");
  const fields = ["origin", "question", "lead", "hint", "finding", "limits"];
  const cases = {
    dose: {
      origin: ["clusterProfiler · 重新计算 / DOSE", "clusterProfiler · Recomputed / DOSE"],
      question: ["命中 34 个基因，\n为何富集倍数更低？", "Why can 34 hits give lower enrichment than 26?"],
      lead: ["取 DOSE 排名前 100 的基因，比较 267 个 GO 生物过程。点越大、颜色越暖，命中越多。",
             "Explore 267 GO biological processes for the first 100 genes in the DOSE ranking. Larger, warmer dots mean more hits."],
      hint: ["点选气泡查看比例。横轴每格翻倍，纵轴越高，BH 校正后 P 值越小。重叠的点可以从列表里选。",
             "Select a bubble. Each x step doubles the fold enrichment. Higher dots have smaller BH-adjusted P values. Use the list for overlaps."],
      finding: ["富集倍数是命中占比除以背景占比。染色体分离命中 34 个，背景有 434 个，对应 14.92 倍。有丝分裂姐妹染色单体分离只命中 26 个，背景却只有 192 个，对应 25.80 倍。",
                "Divide the hit fraction by its background fraction. Chromosome segregation has 34 hits against 434 background genes (14.92×). Mitotic sister chromatid segregation has 26 hits against only 192 background genes (25.80×)."],
      limits: ["以 clusterProfiler-agent 的 100 个 ID 重跑 enrichGO。按输出中的 GeneRatio 用 99 作分母，背景为 18,860。筛选得到的 267 个 GO ID 与参考表完全一致。富集结果本身不能确证因果关系。",
               "We reran enrichGO on the 100 clusterProfiler-agent IDs. The returned GeneRatio denominator is 99 and the background contains 18,860 genes. All 267 retained IDs matched the reference. Enrichment alone cannot establish causality."],
      cite: "YuLab · DOSE geneList ↗",
      url: "https://yulab-smu.top/biomedical-knowledge-mining-book/interpretation.html"
    },
    flower: {
      origin: ["clusterProfiler · 表格重绘 / Gao 等，2025", "clusterProfiler · Redrawn from Gao et al., 2025"],
      question: ["哪些基因在开花 30 分钟后回落？", "Which genes turn back down after 30 minutes?"],
      lead: ["沿百香果花柱的三个时点看 16 个基因。青色点比较盛开与 30 分钟，橙色点比较 30 与 120 分钟。",
             "Follow 16 genes in passion fruit styles. Teal compares 30 minutes with full opening. Orange compares 120 minutes with 30 minutes."],
      hint: ["每行代表一个基因。点选任一端查看两次比较。零线左侧表示下降，右侧表示上升。",
             "Each row is one gene. Select either dot to inspect both contrasts. Left of zero means a decrease, right means an increase."],
      finding: ["表 2 的 16 个基因在第一次比较中都上升，随后有 13 个下降。以 NewGene_2916 为例，两次 log₂ 倍数变化分别为 +3.98038 和 −4.23303。对照前三行，它们在两段时间内都上升。",
                "All 16 genes in Table 2 rise in the first contrast and 13 then decline. The reported log₂ changes for NewGene_2916 are +3.98038 and −4.23303. The first three rows rise in both intervals."],
      limits: ["原研究用 clusterProfiler 展示富集结果。这里按表 2 节选的基因和作者报告的 log₂FC 重绘，未从 FPKM 反推，也未重跑原始测序。这个比例只适用于表中条目。",
               "The authors used clusterProfiler for enrichment visualization. We redrew the selected genes in Table 2 with the published log₂FC values, without re-estimating from FPKM or reprocessing reads. The counts apply only to this selection."],
      doi: "10.1186/s12870-025-07431-8",
      cite: "Gao et al. · BMC Plant Biology (2025), Table 2 ↗",
      url: "https://pmc.ncbi.nlm.nih.gov/articles/PMC12574184/#Tab2"
    },
    poplar: {
      origin: ["clusterProfiler · 表格重绘 / Peña-Ponton 等，2024", "clusterProfiler · Redrawn from Peña-Ponton et al., 2024"],
      question: ["哪一个 GO 条目在七组中都被标记？", "Which GO term is marked in all seven sets?"],
      lead: ["把杨树干旱研究表 1 的 32 个 GO 条目排成列，每行是一个基因集。彩色点保留原表的显著标记，灰点表示空白。",
             "The 32 GO terms in the poplar drought study run across the columns. Each row is a gene set. Color preserves a significance mark in Table 1. Gray means a blank cell."],
      hint: ["点选任意一列。颜色区分生物过程（BP）、分子功能（MF）和细胞组分（CC）。横轴是原表行号。",
             "Select any column. Colors distinguish biological process (BP), molecular function (MF) and cellular component (CC). Numbers follow the source table."],
      finding: ["只有 GO:0097305（对醇的响应）在七组中都有标记。作为对照，GO:0042631（细胞对缺水的响应）在三组中有标记。原表以干旱 CHH-DMRs 的富集条目为参照，因此最后一行全部有标记。",
                "Only GO:0097305 (response to alcohol) is marked in all seven sets. GO:0042631 (cellular response to water deprivation) is marked in three. The authors selected terms using drought CHH-DMRs, which explains the fully marked last row."],
      limits: ["原研究用 clusterProfiler 做富集分析。DR 与 HDR 表示干旱响应和高度干旱响应的转座元件相关基因集。按原表图注保留 P < 0.05 的标记。空白不代表效应为零，颜色也不代表效应大小。",
               "The study used clusterProfiler for enrichment. DR and HDR refer to genes associated with drought-responsive and highly drought-responsive transposable elements. Marks follow the table’s P < 0.05 criterion. Blanks do not imply zero effect. Color does not measure effect size."],
      doi: "10.1093/jxb/erae262",
      cite: "Peña-Ponton et al. · Journal of Experimental Botany (2024), Table 1 ↗",
      url: "https://pmc.ncbi.nlm.nih.gov/articles/PMC11427840/#T1"
    }
  };

  let key, data, groups, selected, request;
  const recordKey = row => row.gene || row.ID;
  const number = value => Number(value).toFixed(2);
  const signed = value => value > 0 ? "+" + value : value.replace("-", "−");

  function add(parent, tag, text, cls) {
    const el = document.createElement(tag);
    el.textContent = text;
    if (cls) el.className = cls;
    parent.append(el);
    return el;
  }

  function read(group) {
    const panel = $("readout");
    const rows = group.map(i => data.rows[i]);
    const row = rows[0];
    panel.replaceChildren();
    add(panel, "h2", row.Description || row.gene);
    if (row.pathway) add(panel, "p", row.pathway);
    const stat = (val, label) => {
      const line = add(panel, "div", "", "stat");
      add(line, "strong", val);
      add(line, "span", label);
    };
    const measure = (label, value, fraction, color) => {
      const line = add(panel, "div", "", "measure");
      add(line, "span", label);
      const fill = add(add(line, "span", "", "track"), "span", "");
      fill.style.width = (100 * fraction) + "%";
      fill.style.background = color;
      add(line, "b", value);
    };
    if (key === "dose") {
      stat(number(row.FoldEnrichment) + "×", t("富集倍数", "Fold enrichment"));
      const ratio = value => {
        const [n, d] = value.split("/").map(Number);
        return n / d;
      };
      measure(t("命中", "Hits"), row.GeneRatio, ratio(row.GeneRatio), "#e46e49");
      measure(t("背景", "Background"), row.BgRatio, ratio(row.BgRatio), "#4188ce");
      add(panel, "p", "BH adjusted P = " + Number(row["p.adjust"]).toExponential(3), "numeric");
    } else if (key === "flower") {
      stat(signed(row.FC21) + "  →  " + signed(row.FC52), "log₂FC");
      const max = Math.max(row.T1, row.T2, row.T5);
      for (const [stage, time] of [["T1", 0], ["T2", 30], ["T5", 120]]) {
        measure(stage + " · " + time + " min", number(row[stage]), row[stage] / max, "#0c998c");
      }
      add(panel, "p", t("FPKM · 按所选基因的峰值缩放", "FPKM · scaled to this gene’s peak"));
    } else {
      const marked = rows.filter(r => r.status === "marked");
      stat(marked.length + " / 7", t("组有标记", "sets marked") + " · " + row.ontology);
      const list = add(panel, "ul", "", "sets");
      for (const r of rows) {
        const hit = r.status === "marked";
        add(list, "li", (hit ? "✓ " : "– ") + r.set, hit ? "marked" : "");
      }
    }
  }

  function highlight(indices) {
    const overlay = $("overlay");
    overlay.replaceChildren();
    for (const i of indices) {
      const [x, y, r] = data.marks[i];
      const ring = document.createElementNS("http://www.w3.org/2000/svg", "circle");
      ring.setAttribute("cx", x);
      ring.setAttribute("cy", y);
      ring.setAttribute("r", r + 2.5);
      overlay.append(ring);
    }
  }

  function select(id) {
    selected = id;
    $("entry").value = id;
    highlight(groups.get(id));
    read(groups.get(id));
    const other = data.focus[id === data.focus[0] ? 1 : 0];
    const pair = groups.get(other).map(i => data.rows[i]);
    const first = pair[0];
    const compare = $("compare");
    compare.replaceChildren();
    add(compare, "span", t("对照 ", "Compare ") + other + " →");
    add(compare, "small", first.Description || first.pathway);
    if (key === "dose") {
      add(compare, "strong", first.GeneRatio + " ÷ " + first.BgRatio + " ≈ " + number(first.FoldEnrichment) + "×");
    } else if (key === "flower") {
      add(compare, "strong", signed(first.FC21) + " → " + signed(first.FC52) + "  log₂FC");
    } else {
      add(compare, "strong", pair.filter(r => r.status === "marked").length + t(" / 7 组有标记", " / 7 sets marked"));
    }
    compare.onclick = () => select(other);
  }

  function setZoom(zoomed) {
    const viewport = $("viewport");
    viewport.classList.toggle("zoomed", zoomed);
    $("zoom").setAttribute("aria-pressed", String(zoomed));
    $("zoom").textContent = zoomed ? t("还原全图", "Fit figure") : t("放大后可左右滑动", "Enlarge and pan");
    if (zoomed) {
      const [x] = data.marks[groups.get(selected)[0]];
      viewport.scrollLeft = x * viewport.scrollWidth / $("overlay").viewBox.baseVal.width - viewport.clientWidth / 2;
    }
  }
  $("zoom").onclick = () => setZoom(!$("viewport").classList.contains("zoomed"));

  function step(delta) {
    const entries = $("entry");
    select(entries.options[(entries.selectedIndex + delta + groups.size) % groups.size].value);
  }

  $("entry").onchange = e => select(e.target.value);
  $("prev").onclick = () => step(-1);
  $("next").onclick = () => step(1);
  $("overlay").onclick = e => {
    const point = new DOMPoint(e.clientX, e.clientY).matrixTransform(e.currentTarget.getScreenCTM().inverse());
    if (key === "poplar" && point.y > data.marks[6][1] + 12) return;
    let best = Infinity, index;
    data.marks.forEach(([x, y, r], i) => {
      const distance = Math.hypot(key === "flower" ? 0 : point.x - x, key === "poplar" ? 0 : point.y - y);
      if (distance < best && distance <= r + 12) {
        best = distance;
        index = i;
      }
    });
    if (index !== undefined) select(recordKey(data.rows[index]));
  };

  function render() {
    const info = cases[key];
    article.dataset.case = key;
    setZoom(false);
    fields.forEach(field => { $(field).textContent = t(...info[field]); });
    document.title = $("question").textContent.replace("\n", "") + " · gloss-tools";
    $("chart").alt = $("lead").textContent;
    $("source").textContent = info.cite;
    $("source").href = info.url;
    $("license").hidden = $("doi").hidden = !info.doi;
    if (info.doi) $("doi").href = "https://doi.org/" + info.doi;
    select(selected);
  }

  async function open() {
    const id = location.hash.slice(1);
    const target = Object.hasOwn(cases, id) ? id : "dose";
    const prefix = "./studies/" + target;
    request?.abort();
    const controller = request = new AbortController();
    article.hidden = true;
    $("status").hidden = false;
    $("status").textContent = t("正在载入图表…", "Loading figure…");
    for (const link of links) {
      if (link.hash === "#" + target) link.setAttribute("aria-current", "page");
      else link.removeAttribute("aria-current");
    }
    try {
      const img = $("chart");
      img.src = prefix + ".svg";
      const res = await fetch(prefix + ".json", {signal: controller.signal});
      if (!res.ok) throw new Error(String(res.status));
      const [result] = await Promise.all([res.json(), img.decode()]);
      if (controller.signal.aborted) return;
      key = target;
      data = result;
      groups = new Map();
      $("entry").replaceChildren();
      data.rows.forEach((row, i) => {
        const id = recordKey(row);
        if (!groups.has(id)) {
          groups.set(id, []);
          $("entry").add(new Option(id, id));
        }
        groups.get(id).push(i);
      });
      $("overlay").setAttribute("viewBox", data.viewBox);
      $("canvas").href = prefix + ".gloss.html";
      $("review").href = prefix + "-review.html";
      $("csv").href = prefix + ".csv";
      $("svg").href = img.src;
      selected = data.focus[0];
      render();
      article.hidden = false;
      $("status").hidden = true;
    } catch (err) {
      if (controller.signal.aborted) return;
      $("status").textContent = t("图表未能完整载入，请刷新重试。", "Could not load the complete figure. Reload to retry.");
    }
  }

  document.addEventListener("portal-language", () => { if (!article.hidden) render(); });
  window.addEventListener("hashchange", open);
  open();
})();
