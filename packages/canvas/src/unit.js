// Same renderer in a sandboxed Canvas pane, MCP App and self-contained HTML.
(function () {
  "use strict";
  const root = document.getElementById("unit");
  const transport = document.body.dataset.transport;
  const live = transport === "app" && document.body.dataset.session === "live";
  const modeLabels = {archive:"内部归档", review:"审阅", public:"公开"};
  const names = {comparison:"核验", coverage:"覆盖范围", rows:"原表", sources:"来源", references:"文献",
    shared_rows:"获准字段", value:"数值", boundary:"边界", funnel:"行数变化", choose_source:"选择来源"};
  const verdicts = {supports:"支持", refutes:"反驳", insufficient_evidence:"证据不足", unmeasured:"未测量"};
  let latest, nextId = 1, ready = false, origin, canMessage = false, pending;

  function el(parent, tag, text, cls) {
    const n = document.createElement(tag);
    if (text != null) n.textContent = text;
    if (cls) n.className = cls;
    parent.append(n);
    return n;
  }
  function action(parent, label, fn) {
    const n = el(parent,"button",label);
    n.type = "button";
    n.onclick = fn;
    return n;
  }
  function rpc(message) {
    parent.postMessage({jsonrpc:"2.0", ...message}, origin && origin !== "null" ? origin : "*");
  }
  // Search only the cells already in this projection. A reviewer never asks the
  // project for a row, an identity or even a row count outside the grant.
  function records(block, filters, index) {
    const section = document.createElement("section");
    section.dataset.answerBlock = block.type;
    const internal = block.type === "rows";
    const groups = new Map();
    for (const row of block.rows) {
      const key = internal ? row.figure + "/" + row.table : row.table;
      if (!groups.has(key)) groups.set(key, []);
      groups.get(key).push(row);
    }
    const toolbar = el(section,"div",null,"gu-filter");
    const input = el(toolbar,"input");
    input.type = "search";
    input.placeholder = "筛选表名、字段或数值";
    input.setAttribute("aria-label",input.placeholder);
    input.autocomplete = "off";
    input.spellcheck = false;
    const reset = () => {
      input.value = "";
      filter();
      input.focus();
    };
    const clear = action(toolbar,"清除筛选",reset);
    const status = el(toolbar,"span",null,"gu-muted");
    status.setAttribute("role","status");
    const sections = [];
    for (const [name,rows] of groups) {
      const panel = el(section,"div",null,"gu-data");
      const caption = el(panel,"h3",name);
      const fields = Array.from(new Set(rows.flatMap(row => Object.keys(row.cells))));
      const wrap = el(panel,"div",null,"ga-scroll");
      wrap.tabIndex = 0;
      wrap.setAttribute("role","region");
      wrap.setAttribute("aria-label",name + " 数据表");
      const table = el(wrap,"table");
      table.setAttribute("aria-label",name);
      const header = el(el(table,"thead"),"tr");
      const labels = internal ? ["原表行",...fields] : fields;
      labels.forEach(field => el(header,"th",field).scope = "col");
      const body = el(table,"tbody");
      const entries = rows.map(row => {
        const tr = el(body,"tr");
        const values = fields.map(key => row.cells[key]);
        if (internal) values.unshift("#" + row.row + " " + row.entities.join(" / "));
        values.forEach((value,i) => {
          const td = el(tr, i === 0 ? "th" : "td");
          if (i === 0) td.scope = "row";
          const label = el(td,"span",labels[i],"gu-field");
          label.setAttribute("aria-hidden","true");
          const blank = value == null || value === "";
          const cell = el(td,"span",blank ? (value === "" ? "空字符串" : "—") : String(value));
          if (blank) cell.className = "gu-muted";
        });
        return {tr, text:[name,...Object.keys(row.cells),...values].join("\n").toLowerCase()};
      });
      if (rows.some(r => r.columns_omitted)) {
        el(panel,"p","部分字段已省略，请回到原图查阅完整表格。","gu-muted");
      }
      sections.push({panel,caption,name,entries});
    }
    function filter() {
      const query = input.value.trim().toLowerCase();
      filters.set(index,input.value);
      clear.disabled = !input.value;
      let count = 0;
      for (const {panel,caption,name,entries} of sections) {
        let matches = 0;
        for (const {tr,text} of entries) {
          tr.hidden = !text.includes(query);
          if (!tr.hidden) matches++;
        }
        panel.hidden = !matches;
        caption.textContent = name + (sections.length > 1 ? " · " + matches + " 条" : "");
        count += matches;
      }
      status.textContent = !count ? "没有匹配的记录，请更换关键词或清除筛选。" :
        query ? "匹配 " + count + " / " + block.rows.length + " 条" : "共 " + count + " 条记录";
      toolbar.classList.toggle("gu-empty", !count);
    }
    input.value = filters.get(index) || "";
    input.addEventListener("input",filter);
    input.addEventListener("keydown",ev => {
      if (ev.key === "Escape" && input.value) {
        ev.preventDefault();
        reset();
      }
    });
    filter();
    return section;
  }
  function references(block) {
    const section = document.createElement("section");
    section.dataset.answerBlock = block.type;
    for (const item of block.sources) {
      const line = el(section,"div",null,"gu-reference");
      const link = el(line,"a",item.title);
      if (/^https:\/\//i.test(item.uri)) {
        link.href = item.uri;
        link.target = "_blank";
        link.rel = "noopener noreferrer";
      }
      el(line,"div",item.uri,"gu-muted");
    }
    return section;
  }
  function follow(main, view, index) {
    const box = el(main,"div",null,"gu-follow");
    box.id = "gu-follow";
    const text = el(box,"textarea");
    text.placeholder = "继续追问这次调查";
    text.setAttribute("aria-label",text.placeholder);
    text.maxLength = live ? 2100 : 400;
    if (live) text.placeholder = "输入追问，或粘贴新资料并注明出处";
    const send = live || transport === "canvas" || canMessage;
    const submit = action(box,send ? (canMessage ? "提交到对话" : "提交到本地收件箱") : "生成追问文本", async () => {
      if (!text.value.trim()) { text.focus(); return; }
      const prompt = "[" + view.unit_id + " · v" + view.revision + " · 第 " + (index()+1) + " 问] " + text.value.trim();
      if (!send) {
        output.hidden = false;
        output.textContent = prompt;
        stateLine.textContent = "可复制到原项目的 Agent 对话";
        return;
      }
      submit.disabled = true;
      const submitted = text.value;
      const id = ++nextId;
      stateLine.textContent = "等待回执…";
      pending = {id, complete(ok) {
        submit.disabled = false;
        if (live && ok && text.value === submitted) text.value = "";
        stateLine.textContent = ok ? (live ? "上一条已写入本地收件箱" :
          canMessage ? "已提交到宿主" : "已写入，等待 Agent 处理") : "未确认送达，已保留草稿";
        pending = null;
      }};
      if (live) rpc({id, method:"tools/call", params:{name:"gloss_unit_inbox",arguments:{prompt,seen:latest.digest}}});
      else if (canMessage) rpc({id, method:"ui/message", params:{role:"user",content:[{type:"text", text:prompt}]}});
      else parent.postMessage({type:"gloss-unit-question",id,prompt}, "*");
      setTimeout(() => { if (pending?.id === id) pending.complete(false); }, 10000);
    });
    submit.className = "gu-primary";
    const stateLine = el(box,"span");
    stateLine.setAttribute("role","status");
    text.addEventListener("input",()=>{
      output.textContent = "";
      output.hidden = true;
      if (!submit.disabled) stateLine.textContent = "";
    });
    const output = el(box,"pre");
    output.hidden = true;
    return box;
  }
  function blockLabel(b) {
    return (names[b.type] || b.type) + (b.sources ? " · "+b.sources.length : "");
  }
  // Only replace the source section and version footer on a late evidence arrival.
  // A changed binding, verdict, warning, permission or plan requires a new answer.
  function patchSources(view) {
    if (!view?.ok || view.share_mode !== "archive" || latest?.unit_id !== view.unit_id ||
        latest.revision !== view.revision || latest.turns.length !== view.turns.length) return false;
    const a = latest.turns.at(-1), b = view.turns.at(-1);
    const index = b.blocks.findIndex(r=>r.type === "sources");
    if (index < 0 || a.blocks[index]?.type !== "sources") return false;
    const same = (x, y) => JSON.stringify(x) === JSON.stringify(y);
    const comparable = t => ({...t, snapshot:null, plan:{...t.plan,snapshot:null},
      blocks:t.blocks.filter(r=>r.type !== "sources")});
    if (!same(latest.actions,view.actions) || !same(latest.turns.slice(0,-1),view.turns.slice(0,-1)) ||
        !same(comparable(a),comparable(b))) return false;
    const active = root.querySelector(".gu-actions button[aria-pressed=true]");
    if (!active || active === active.parentElement.lastElementChild) {
      const old = root.querySelector('section[data-answer-block="sources"]');
      if (!old) return false;
      const incoming = GlossAnswers.renderBlock(b.blocks[index]);
      incoming.hidden = old.hidden;
      const open = new Set(Array.from(old.querySelectorAll("details[open]"), d=>d.dataset.source));
      incoming.querySelectorAll("details").forEach(d=>{ d.open = open.has(d.dataset.source); });
      const foot = old.parentElement.nextElementSibling;
      const showVersions = foot?.open;
      old.replaceWith(incoming);
      root.querySelector(".gu-tabs").children[index].textContent = blockLabel(b.blocks[index]);
      if (foot?.matches("details")) {
        const body = foot.parentElement;
        foot.remove();
        GlossAnswers.versions(body,b);
        body.lastElementChild.open = showVersions;
      }
    }
    Object.assign(latest,view);
    root.dataset.digest = view.digest;
    return true;
  }

  // An App restart may restore numeric positions for this exact rendering.
  // Do not persist text, selection contents, source names or drafts.
  function bookmark() {
    if (latest?.share_mode !== "archive") return [];
    const selected = cls => Math.max(0,Array.from(root.querySelectorAll(cls+" button"))
      .findIndex(b=>b.getAttribute("aria-pressed")==="true"));
    const open = Array.from(root.querySelectorAll("details")).flatMap((d,i)=>d.open ? [i] : []);
    return [selected(".gu-actions"),selected(".gu-tabs"),...open.slice(0,64)];
  }

  function render(view, resume) {
    const same = view?.share_mode === "archive" && latest?.unit_id === view?.unit_id;
    const previous = same ? root.querySelector("textarea") : null;
    const draft = previous?.value;
    const cursor = previous && document.activeElement === previous
      ? [previous.selectionStart, previous.selectionEnd, previous.selectionDirection] : null;
    const expanded = same && root.querySelector(".gu-follow")?.hidden === false;
    const retain = same && latest?.revision === view?.revision;
    const index = retain ? Array.from(root.querySelectorAll(".gu-actions button")).findIndex(b=>b.getAttribute("aria-pressed")==="true") : -1;
    const block = retain ? root.querySelector("section[data-answer-block]:not([hidden])")?.dataset.answerBlock : null;
    const opened = retain ? Array.from(root.querySelectorAll("details[open]"), d=>d.dataset.key || d.dataset.source).filter(Boolean) : [];
    const scroll = retain ? root.scrollTop : 0;
    if (same && latest && view.revision < latest.revision) return;
    root.replaceChildren();
    delete root.dataset.digest;
    delete root.dataset.mode;
    pending = latest = null;
    if (!view?.ok || view.format !== "gloss-unit-view/v1" || !Object.hasOwn(modeLabels,view.share_mode)) {
      el(root,"p","当前内容不可用，请检查权限和来源版本。","gu-notice");
      return;
    }
    latest = view;
    const internal = view.share_mode === "archive";
    root.dataset.mode = view.share_mode;
    const head = el(root,"header");
    el(head,"b","Gloss　/　研究单元");
    if (transport === "offline") el(head,"small","离线副本","gu-muted");
    el(head,"span",modeLabels[view.share_mode] + (internal ? " · v" + view.revision : ""));
    const main = el(root,"main");
    el(main,"div",view.notice,view.turns.length ? "gu-muted" : "gu-notice");
    const filters = new Map();
    const tabs = el(main,"div",null,"gu-actions");
    let selected;
    if (internal && view.actions.includes("follow_up")) {
      const box = follow(main,view,()=>selected);
      box.hidden = !expanded;
      const toggle = action(head,expanded ? "收起追问" : "继续追问",()=>{
        box.hidden = !box.hidden;
        toggle.textContent = box.hidden ? "继续追问" : "收起追问";
        toggle.setAttribute("aria-expanded",String(!box.hidden));
        if (!box.hidden) box.querySelector("textarea").focus();
      });
      toggle.setAttribute("aria-controls",box.id);
      toggle.setAttribute("aria-expanded",String(!box.hidden));
      const input = box.querySelector("textarea");
      if (draft) input.value = draft;
      if (cursor) {
        input.focus({preventScroll:true});
        input.setSelectionRange(...cursor);
      }
    }
    const body = el(main,"div");
    function select(i, initial) {
      if (i === selected) return;
      const t = view.turns[i];
      selected = i;
      body.replaceChildren();
      Array.from(tabs.children).forEach((a,n) => a.setAttribute("aria-pressed",String(i === n)));
      el(body,"h1",t.question);
      if (t.summary && t.blocks[0]?.type !== "value" && t.summary !== t.blocks.map(b=>b.type).join(" · ")) el(body,"p",t.summary);
      if (t.facts.length) {
        const metrics = el(body,"div",null,"gu-grid");
        const entities = t.plan?.focus?.entities || [];
        const focused = t.facts.filter(f=>entities.includes(f.feature));
        for (const f of focused.length ? focused : t.facts) {
          const m = el(metrics,"div",null,"gu-metric");
          m.dataset.verdict = f.verdict;
          m.dataset.check = f.id;
          const label = f.status === "current" || f.verdict === "unmeasured" ? verdicts[f.verdict] : "待复核";
          el(m,"b",[f.feature,label].filter(Boolean).join(" · "));
          if (f.difference != null) {
            el(m,"strong",(f.difference > 0 ? "+" : "") + f.difference);
            el(m,"div","中位数差 · " + f.focus + " 对 " + f.reference,"gu-muted");
            el(m,"div","目标组 " + f.n_focus + " · 对照组 " + f.n_rest,"gu-muted");
          }
          el(m,"small",f.id);
          action(m,"查看比较条件",()=>{
            const key = JSON.stringify([f.hypothesis_ref,f.id]);
            const detail = Array.from(panels.querySelectorAll("details[data-key]")).find(d=>d.dataset.key === key);
            if (!detail) return;
            pick(Array.from(panels.children).indexOf(detail.closest("section")));
            detail.open = true;
            const group = detail.parentElement.closest("details");
            if (group) group.open = true;
            detail.querySelector("summary").focus();
            detail.scrollIntoView({block:"center"});
          });
        }
        if (focused.length && focused.length < t.facts.length) {
          el(body,"div","其余 " + (t.facts.length - focused.length) + " 条回执保留在下方的核验详情。","gu-muted");
        }
      }
      if (t.warnings.length) el(body,"div",t.warnings.join(" · "),"gu-notice");
      const nav = el(body,"div",null,"gu-tabs");
      nav.setAttribute("role","group");
      nav.setAttribute("aria-label","查看依据");
      nav.hidden = t.blocks.length < 2;
      const panels = el(body,"div");
      function pick(n) {
        Array.from(nav.children).forEach((a,j) => a.setAttribute("aria-pressed",String(n === j)));
        Array.from(panels.children).forEach((s,j) => { s.hidden = n !== j; });
      }
      t.blocks.forEach((b,j) => {
        const isReview = ["shared_rows","references"].includes(b.type);
        if (isReview !== !internal) throw new Error("Invalid block permission");
        action(nav,blockLabel(b),() => pick(j));
        const panel = b.type === "references" ? references(b) :
          ["shared_rows","rows"].includes(b.type) ? records(b,filters,i) : GlossAnswers.renderBlock(b);
        if (internal && t.plan?.focus?.evidence_id && b.type === "sources" && b.sources.length === 1) {
          const source = panel.querySelector("details[data-source]");
          if (source) source.open = true;
        }
        panels.append(panel);
      });
      pick(initial && block ? Math.max(0,t.blocks.findIndex(b=>b.type === block)) : 0);
      if (internal) GlossAnswers.versions(body,t);
    }
    if (view.turns.length > 1) view.turns.forEach((t,i) => {
      const b = action(tabs,"第 " + (i+1) + " 问" + (i === view.turns.length - 1 ? " · 当前" : " · 历史"),() => select(i));
      b.title = t.question;
    });
    const resumeAt = internal && live && !same && Array.isArray(resume) && view.turns[resume[0]]?.blocks[resume[1]];
    if (view.turns.length) select(resumeAt ? resume[0] : index >= 0 && view.turns[index] ? index : view.turns.length-1,true);
    if (resumeAt) {
      root.querySelectorAll(".gu-tabs button")[resume[1]].click();
      const expandedDetails = new Set(resume.slice(2));
      root.querySelectorAll("details").forEach((d,i)=>{d.open = expandedDetails.has(i);});
    }
    if (opened.length) root.querySelectorAll("details").forEach(d=>{
      if (opened.includes(d.dataset.key || d.dataset.source)) d.open = true;
    });
    root.scrollTop = scroll;
    root.dataset.digest = view.digest;
  }

  if (transport === "app") {
    const instance = Date.now().toString(36) + "-" + Math.random().toString(36).slice(2);
    let timer, expires, reading, active = false, patch = "";
    function disconnect() {
      clearTimeout(timer);
      clearTimeout(expires);
      reading = null;
      active = false;
      render(null);
    }
    function sync() {
      if (!live || !active || reading) return;
      clearTimeout(timer);
      reading = ++nextId;
      rpc({id:reading,method:"tools/call",params:{name:"gloss_unit_sync",
        arguments:{instance,seen:latest?.digest || "",patch,bookmark:bookmark()}}});
      // A closed server or a missing response must not leave a privileged card behind.
      expires = setTimeout(()=>{
        reading = null;
        render(null);
        timer = setTimeout(sync,3000);
      },7500);
    }
    function receive(m) {
      clearTimeout(expires);
      reading = null;
      let view, resume;
      try {
        if (!m.error && !m.result?.isError) {
          view = m.result?.structuredContent || JSON.parse(m.result?.content?.[0]?.text);
          if (view?.format === "gloss-app-resume/v1") {
            resume = view.bookmark;
            view = view.view;
          }
        }
        if (!view?.ok || (view.unchanged && view.digest !== latest?.digest)) {
          render(null);
        } else if (!view.unchanged) {
          if (patchSources(view)) {
            patch = "sources";
          } else {
            patch = !latest ? "mounted" : latest.share_mode !== view.share_mode ? "scope" :
              latest.revision !== view.revision ? "turn" : "refresh";
            render(view,resume);
          }
          rpc({method:"ui/notifications/size-changed",params:{height:view.share_mode==="public" ? 156 : 620}});
        }
      } catch (_) { render(null); }
      timer = setTimeout(sync,view?.ok && !view.unchanged ? 280 : 2500);
    }
    window.addEventListener("message", ev => {
      if (ev.source !== parent || (origin && ev.origin !== origin)) return;
      const m = ev.data;
      if (m?.jsonrpc !== "2.0") return;
      if (!ready) {
        if (m.id !== 1 || !m.result?.protocolVersion) return;
        origin = ev.origin;
        ready = true;
        canMessage = !live && !!m.result.hostCapabilities?.message;
        rpc({method:"ui/notifications/initialized",params:{}});
      } else if (live && reading != null && m.id === reading && !m.method) {
        receive(m);
      } else if (m.method === "ui/notifications/tool-result") {
        if (live && !m.params?.isError) {
          active = true;
          sync();
        } else {
          disconnect();
          if (!live && !m.params?.isError) render(m.params?.structuredContent);
        }
      } else if (m.method === "ui/notifications/tool-input" || m.method === "ui/notifications/tool-cancelled") {
        disconnect();
      } else if (m.method === "ui/resource-teardown") {
        disconnect();
        rpc({id:m.id,result:{}});
      } else if (pending && m.id === pending.id) pending.complete(!!m.result && !m.error && !m.result.isError);
    });
    if (parent !== window) rpc({id:1,method:"ui/initialize",params:{protocolVersion:"2026-01-26",
      appInfo:{name:"gloss-research-unit",version:"1.0.0"},appCapabilities:{}}});
  } else {
    if (transport === "canvas") window.addEventListener("message", ev => {
      if (ev.source !== parent) return;
      const m = ev.data;
      if (m?.type === "gloss-unit-ack" && pending && m.id === pending.id) pending.complete(m.ok);
      if (m?.type === "gloss-unit-update") {
        document.getElementById("unit-payload").textContent = JSON.stringify(m.view);
        if (!patchSources(m.view)) render(m.view);
      }
    });
    render(JSON.parse(document.getElementById("unit-payload").textContent));
  }
})();
