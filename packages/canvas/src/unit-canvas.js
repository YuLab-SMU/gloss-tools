// A saved research thread has its own scoped renderer. Its frame has no daemon token.
var GlossUnitCanvas = (function () {
  var current;
  function mount() {
    var params = new URLSearchParams(location.search);
    var id = params.get("unit"), ws = GlossDataAdapter.getWsId();
    if (current && (!state.liveServer || ws !== current.ws)) {
      current.host.remove();
      current.reopen.remove();
      current = null;
      return;
    }
    if (current || !state.liveServer || !id || ws !== params.get("ws")) return;
    var host = document.createElement("aside");
    host.id = "gu-canvas";
    var frame = document.createElement("iframe");
    frame.sandbox = "allow-scripts allow-popups allow-popups-to-escape-sandbox";
    frame.title = "已保存的研究单元";
    var close = document.createElement("button");
    close.textContent = "收起研究单元";
    var reopen = document.createElement("button");
    reopen.id = "gu-reopen";
    reopen.textContent = "打开研究单元";
    reopen.hidden = true;
    close.onclick = function () { host.hidden = true; reopen.hidden = false; };
    reopen.onclick = function () { host.hidden = false; reopen.hidden = true; };
    host.append(close,frame);
    document.body.append(host,reopen);
    current = {id:id, ws:ws, frame:frame, host:host, reopen:reopen, seq:0};
    refresh();
  }
  async function refresh() {
    var s = current;
    if (!s || s.ws !== state.wsId) return;
    var seq = ++s.seq;
    try {
      var response = await GlossDataAdapter.apiFetch("/api/unit?share_mode=archive&unit=" + encodeURIComponent(s.id) +
        (s.loaded ? "" : "&frame=1"));
      var result = await response.json();
      if (current !== s || seq !== s.seq) return;
      if (!result.ok) throw new Error();
      if (!s.loaded) {
        s.frame.onload = function () {
          s.loaded = true;
          s.frame.onload = null;
        };
        s.frame.srcdoc = result.frame;
      } else if (s.digest !== result.digest) {
        s.frame.contentWindow.postMessage({type:"gloss-unit-update", view:result}, "*");
      }
      s.digest = result.digest;
    } catch (_) {
      if (current !== s || seq !== s.seq) return;
      s.loaded = false;
      s.frame.onload = null;
      s.frame.srcdoc = '<meta charset="utf-8"><p>研究单元不可用。请重新检查权限和依赖版本。</p>';
    }
  }
  window.addEventListener("message", async function (ev) {
    var s = current, q = ev.data;
    if (!s || s.ws !== state.wsId || ev.source !== s.frame.contentWindow || q?.type !== "gloss-unit-question" ||
        typeof q.prompt !== "string" || !q.prompt.startsWith("[" + s.id + " · ") || q.prompt.length > 560) return;
    var ok = false;
    try {
      var r = await GlossDataAdapter.apiPostJson("/api/inbox", {figure_id:state.activeFigId, prompt:q.prompt,
        entities:state.selectedEntities.slice(), box_pt:state.brushedBoxPt});
      ok = !!(r.ok && r.request);
    } catch (_) {}
    if (s === current) s.frame.contentWindow.postMessage({type:"gloss-unit-ack",id:q.id,ok:ok}, "*");
  });
  return {mount:mount,refresh:refresh,active:function () { return !!current; }};
})();
