// Local Canvas only. The task host owns its DOM, never workspace panes or the active scene.
var GlossLiveAnswers = (function () {
  var session;

  function node(parent, tag, cls, text) {
    var n = document.createElement(tag);
    if (cls) n.className = cls;
    if (text != null) n.textContent = text;
    parent.appendChild(n);
    return n;
  }
  function button(parent, text, handler) {
    var b = node(parent, "button", "ga-button", text);
    b.type = "button";
    b.onclick = handler;
    return b;
  }
  function post(s, action, t, fields) {
    var e = t?.meta;
    return GlossDataAdapter.apiPostJson("/api/answers", Object.assign({
      action:action, ws_id:s.ws, task_id:e?.task_id, base_revision:e?.revision, base_snapshot:e?.snapshot
    }, fields));
  }
  function focus() {
    return JSON.stringify([state.activeFigId, state.selectedEntities, state.brushedBoxPt, state.selectedMark,
      state.stageFigIds, state.grammarCutoffValues, state.workspaceLayout, state.activeSurface]);
  }
  function editable() {
    return document.activeElement?.matches("input,textarea,select,[contenteditable=true]");
  }
  function mount() {
    var ws = state.liveServer && !state.derivedPackage && GlossDataAdapter.getWsId();
    if (session?.ws === ws) return;
    if (session) window.removeEventListener("resize", session.onResize);
    session?.host.remove();
    session?.badge.remove();
    session = null;
    if (!ws) return;
    var s = session = {ws:ws, client:crypto.randomUUID?.() || String(Date.now()), seq:0, tasks:new Map(), queue:Promise.resolve(), anchor:focus()};
    var host = s.host = node(document.body, "aside");
    host.id = "live-answers";
    host.hidden = true;
    host.setAttribute("aria-label", "实时研究回答");
    var head = node(host, "div", "ga-head");
    node(head, "strong", null, "研究问题");
    head.title = "拖动标题可移动回答";
    head.onpointerdown = function (ev) {
      if (ev.button !== 0 || ev.target.closest("button")) return;
      var box = host.getBoundingClientRect(), dx = ev.clientX - box.left, dy = ev.clientY - box.top;
      head.setPointerCapture(ev.pointerId);
      head.onpointermove = function (p) {
        host.style.left = Math.max(4, Math.min(innerWidth - box.width - 4, p.clientX - dx)) + "px";
        host.style.top = Math.max(4, Math.min(innerHeight - box.height - 4, p.clientY - dy)) + "px";
        host.style.maxHeight = "calc(100dvh - " + host.style.top + " - 4px)";
      };
      head.onlostpointercapture = function () { head.onpointermove = null; };
    };
    s.status = node(head, "span", "ga-meta");
    s.status.setAttribute("role", "status");
    s.pending = button(head, "", function () { s.badge.click(); });
    button(head, "收起", function () { s.collapsed = true; refresh(s); });
    button(head, "关闭任务", function () {
      var task = s.tasks.get(s.active);
      if (!task) return;
      post(s, "close", task).then(function (r) {
        if (!r.ok) showToast("任务版本已变化，请核对最新结果再关闭。");
      }).catch(function () { showToast("未连接到本地工作台，关闭失败。"); });
    });
    s.tabs = node(host, "select");
    s.tabs.setAttribute("aria-label", "切换研究问题");
    s.tabs.onchange = function () { activate(s, s.tabs.value); };
    s.badge = button(document.body, "研究问题", function () {
      var next = Array.from(s.tasks.values()).reverse().find(function (t) { return t.unread; });
      activate(s, next?.meta.task_id || s.active);
    });
    s.badge.id = "live-answer-badge";
    s.badge.hidden = true;
    var form = node(host, "form");
    s.draft = node(form, "textarea");
    s.draft.rows = 2;
    s.draft.maxLength = 500;
    s.draft.placeholder = "结合当前选区追问，提交到本地 Agent 收件箱";
    s.draft.setAttribute("aria-label", "科研追问草稿");
    var send = node(form, "button", "ga-button", "提交追问");
    form.onsubmit = async function (ev) {
      ev.preventDefault();
      var prompt = s.draft.value;
      if (!prompt.trim()) return;
      send.disabled = true;
      try {
        var r = await GlossDataAdapter.apiPostJson("/api/inbox", {figure_id:state.activeFigId,
          entities:state.selectedEntities.slice(), box_pt:state.brushedBoxPt, prompt:prompt.trim()});
        if (!r.ok || !r.request) throw new Error();
        if (s.draft.value === prompt) s.draft.value = "";
        showToast("已提交到本地收件箱，等待 Agent 处理。");
      } catch (_) { showToast("未写入收件箱，已保留草稿。"); }
      finally { send.disabled = false; }
    };
    s.form = form;
    s.onResize = function () {
      if (host.style.left) host.style.left = Math.max(4, Math.min(parseInt(host.style.left), innerWidth - host.offsetWidth - 4)) + "px";
      if (host.style.top && parseInt(host.style.top) > innerHeight - 250) {
        host.style.top = host.style.maxHeight = "";
      }
    };
    window.addEventListener("resize", s.onResize);
  }

  function createTask(s, e) {
    var option = node(s.tabs, "option");
    option.value = e.task_id;
    var article = document.createElement("article");
    article.dataset.taskId = e.task_id;
    article.hidden = true;
    s.host.insertBefore(article, s.form);
    var t = {article:article, option:option, blocks:new Map(), meta:e};
    t.title = node(article, "h2");
    t.summary = node(article, "p", "ga-finding");
    t.alerts = node(article, "div", "live-alerts");
    t.cards = node(article, "div");
    t.versions = node(article, "div");
    s.tasks.set(e.task_id, t);
    return t;
  }
  function drop(s, id) {
    var t = s.tasks.get(id);
    if (!t) return;
    t.article.remove();
    t.option.remove();
    s.tasks.delete(id);
    if (s.active === id) s.active = Array.from(s.tasks.keys()).pop();
    if (!s.tasks.size) s.collapsed = false;
  }
  function refresh(s) {
    var pending = 0, active = s.tasks.get(s.active);
    s.tasks.forEach(function (t) {
      t.article.hidden = t !== active;
      t.option.textContent = (t.unread ? "● " : "") + t.meta.question;
      if (t.unread) pending++;
    });
    s.tabs.hidden = s.tasks.size < 2;
    s.tabs.value = s.active || "";
    s.host.hidden = !active || !!s.collapsed;
    if (!s.host.hidden && s.onResize) s.onResize();
    s.badge.hidden = !s.tasks.size || !s.host.hidden;
    s.pending.hidden = !pending;
    s.pending.textContent = "新结果 " + pending;
    s.badge.textContent = pending ? "查看新结果 · " + pending : "研究问题 · " + s.tasks.size;
    if (active) s.status.textContent = (!active.audit?.rendered ? "未显示" :
      active.meta.kind === "invalidate" ? "待复核" : "实时") + " · v" + active.meta.revision;
  }
  function activate(s, id) {
    var t = s.tasks.get(id);
    if (!t) return;
    s.active = id;
    s.collapsed = false;
    t.unread = false;
    s.anchor = focus();
    refresh(s);
    acknowledge(s, t);
  }
  function acknowledge(s, t) {
    if (!t.audit) return;
    var mounted = Array.from(t.cards.children, function (n) { return n.dataset.answerBlock; });
    var alerts = Array.from(t.alerts.children, function (n) { return n.dataset.alert; });
    post(s, "receipt", t, Object.assign({}, t.audit, {mounted:mounted, alerts:alerts, client:s.client,
      visible:!s.host.hidden && !t.article.hidden && !!t.article.getClientRects().length
    })).catch(function () { if (s === session) s.status.textContent = "回执未送达"; });
  }

  function reconcile(t, e, slots, full) {
    var before = t.blocks, next = new Map(), changed = [], kept = [];
    var scroll = t.article.scrollTop, opened = new Set();
    var versionsOpen = t.versions.querySelector("details")?.open;
    t.article.querySelectorAll("details[open]").forEach(function (d) { opened.add(d.dataset.source || d.dataset.key); });
    slots.selected.forEach(function (id) {
      var block = e.blocks.find(function (b) { return b.id === id; });
      var prior = before.get(id);
      if (!block && !full && prior) {
        next.set(id, prior);
        kept.push(id);
        return;
      }
      if (!block || block.type !== id) throw new Error("缺少完整的研究组件。");
      var signature = JSON.stringify(block);
      if (prior?.signature === signature) {
        next.set(id, prior);
        kept.push(id);
      } else {
        var section = GlossAnswers.renderBlock(block);
        section.querySelectorAll("details").forEach(function (d) {
          if (opened.has(d.dataset.source || d.dataset.key)) d.open = true;
        });
        next.set(id, {node:section, signature:signature});
        changed.push(id);
      }
    });
    // Stage complete blocks first. A failed render must not leave mixed generations on screen.
    before.forEach(function (old, id) {
      if (!next.has(id)) old.node.remove();
      else if (old !== next.get(id)) old.node.replaceWith(next.get(id).node);
    });
    var cursor = t.cards.firstChild;
    next.forEach(function (entry) {
      if (entry.node !== cursor) t.cards.insertBefore(entry.node, cursor);
      cursor = entry.node.nextSibling;
    });
    t.blocks = next;
    t.title.textContent = e.question;
    t.summary.textContent = e.summary;
    t.summary.hidden = ["value","boundary","rows"].includes(e.order[0]) || e.summary === e.order.join(" · ");
    t.alerts.replaceChildren();
    slots.mandatory.forEach(function (a) { node(t.alerts, "span", null, a.label).dataset.alert = a.id; });
    t.versions.replaceChildren();
    GlossAnswers.versions(t.versions, e);
    t.versions.firstChild.open = !!versionsOpen;
    t.article.scrollTop = scroll;
    t.audit = {changed:changed, kept:kept, rendered:true};
  }
  function accepts(base, e) {
    return base ? e.task_id === base.task_id && e.base_revision === base.revision &&
      e.revision === base.revision + 1 && e.base_snapshot === base.snapshot &&
      ((e.kind === "rebase" && e.snapshot !== base.snapshot) ||
       (["patch","invalidate","close"].includes(e.kind) && e.snapshot === base.snapshot))
      : e.kind === "mount" && e.revision === 1 && e.base_revision === 0 && e.base_snapshot === null;
  }
  async function apply(s, e, full) {
    var t = s.tasks.get(e.task_id);
    if (!full && !accepts(t?.meta, e)) throw new Error("版本不连续");
    if (e.kind === "close") { drop(s, e.task_id); refresh(s); return; }
    if (full && t && t.meta.revision > e.revision) return;
    var figures = e.kind === "invalidate" ? [] : Object.keys(e.captures);
    await Promise.all(figures.filter(function (fid) {
      return !state.crystals[fid]?.capture_id || e.blocks.some(function (b) { return b.type === "boundary" && b.row.figure === fid; });
    }).map(GlossDataAdapter.ensureFigureLoaded));
    if (session !== s) return;
    var before = focus(), field = document.activeElement, draft = s.draft.value;
    var busy = editable() || before !== s.anchor;
    if (!t) {
      t = createTask(s, e);
      if (!s.active || (!full && !s.collapsed && !busy)) {
        if (!s.active && busy && !full) s.collapsed = true;
        s.active = e.task_id;
        s.anchor = before;
      }
    }
    t.meta = e;
    t.article.dataset.revision = String(e.revision);
    t.article.dataset.snapshot = e.snapshot;
    t.article.dataset.kind = e.kind;
    try {
      if (figures.some(function (fid) { return state.crystals[fid]?.capture_id !== e.captures[fid]; })) {
        throw new Error("当前图版本不符，已撤下结果。请重新同步。");
      }
      reconcile(t, e, GlossPluginHost.answerSlots(e.order, e.warnings), full);
    } catch (err) {
      t.cards.replaceChildren();
      t.blocks.clear();
      t.versions.replaceChildren();
      t.alerts.replaceChildren();
      t.title.textContent = e.question;
      t.summary.hidden = false;
      t.summary.textContent = err.message;
      t.audit = {changed:[], kept:[], rendered:false};
    }
    t.unread = !full && (s.active !== e.task_id || s.collapsed || busy);
    refresh(s);
    t.audit.preserved = focus() === before && draft === s.draft.value &&
      (!field?.isConnected || document.activeElement === field);
    acknowledge(s, t);
  }
  async function consume(s, batch) {
    if (s !== session || batch.ws_id !== s.ws || (!batch.sync && batch.seq <= s.seq)) return;
    if (batch.sync && batch.seq < s.seq) return;
    if (batch.sync) {
      s.tasks.forEach(function (_, id) { if (!batch.events.some(function (e) { return e.task_id === id; })) drop(s, id); });
      refresh(s);
    }
    for (var e of batch.events) {
      if (!batch.sync && e.seq !== s.seq + 1) throw new Error("缺少任务增量");
      await apply(s, e, batch.sync);
      if (!batch.sync) s.seq = e.seq;
    }
    s.seq = batch.seq;
    if (batch.sync && !s.linked && s.tasks.size) {
      s.linked = true;
      var linked = new URLSearchParams(location.hash.slice(1)).get("task");
      if (linked && s.tasks.has(linked) && !editable()) activate(s, linked);
    }
  }
  function receive(batch) {
    mount();
    var s = session;
    if (!s || batch.ws_id !== s.ws) return;
    s.queue = s.queue.then(function () { return consume(s, batch); }).catch(async function () {
      if (s !== session) return;
      var sync = await post(s, "sync");
      if (!sync.sync) throw new Error();
      await consume(s, sync);
    }).catch(function () { if (s === session) showToast("研究结果未能同步，请检查本地连接。"); });
  }
  return {mount:mount, receive:receive, accepts:accepts, hasTasks:function () { return !!session?.tasks.size; }};
})();
