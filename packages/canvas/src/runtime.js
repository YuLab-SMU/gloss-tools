  /* ===== PRIMITIVE 4: `window.gloss` RUNTIME SDK & SANDBOXED ARTIFACT HOST ===== */

  var _mountedRuntimeFrames = [];

  function buildRuntimeStateSnapshot() {
    var crys = getActiveCrystal();
    if (!crys) return { figureId: null, theme: state.theme, selectedEntities: [], hoveredEntity: null, tables: {} };

    var plainTables = {};
    Object.keys(crys.tables || {}).forEach(function (tid) {
      plainTables[tid] = (crys.tables[tid] && crys.tables[tid].rows) || [];
    });

    var ws = crys.workspace || {};
    return {
      sdkVersion: "2.0",
      theme: state.theme,
      liveServer: state.liveServer,
      figureId: crys.figure_id,
      captureId: crys.capture_id,
      engine: crys.engine,
      activeViewId: crys.editDoc.activeViewId,
      stageFigIds: state.stageFigIds.slice(),
      figures: state.figureOrder.map(function (fid) {
        var c = state.crystals[fid];
        return { figure_id: fid, title: c.displayName, engine: c.engine, capture_id: c.capture_id };
      }),
      selectedEntities: state.selectedEntities.slice(),
      hoveredEntity: state.hoveredEntities.length ? state.hoveredEntities[0] : null,
      hoveredEntities: state.hoveredEntities.slice(),
      selectedMark: state.selectedMark,
      brushedCount: state.brushedMarks.length,
      tables: plainTables,
      tableNames: Object.keys(plainTables),
      dossiers: (ws.accretions && ws.accretions.entity_dossiers) || {},
      evidence: ws.evidence || [],
      hypotheses: ws.hypotheses || [],
      decisions: ws.decisions || [],
      comments: ws.comments || [],
      latestFeedback: ws.latest_feedback || null,
      convergence: ws.convergence || null,
      semanticGraph: (state.envelope && state.envelope.semantic_graph) || null,
      translationActive: Boolean(crys.editDoc && crys.editDoc.translationActive),
      views: Object.keys(crys.views || {}),
      artifacts: getAllVisibleArtifacts().map(function (a) {
        return { artifact_id: a.artifact_id, kind: a.kind, slot: a.slot, title: a.title, revision: a.revision, scope: a.scope };
      }),
    };
  }

  function themeCssVarsString(theme) {
    if (theme === "dark") {
      return (
        "--bg:#12161f;--bg-surface:#12161f;--subtle:#181d28;--bg-subtle:#181d28;--border:#252d3d;" +
        "--text:#eef1f6;--text-sec:#b9c2d1;--muted:#8b95a8;--text-muted:#8b95a8;" +
        "--accent:#67b2f8;--red:#f87882;--rose:#f87882;--green:#38d39f;--amber:#f5bf4f;--violet:#bf94ff;"
      );
    }
    return (
      "--bg:#ffffff;--bg-surface:#ffffff;--subtle:#f4f5f7;--bg-subtle:#f4f5f7;--border:#dcdfe6;" +
      "--text:#10141c;--text-sec:#3b4354;--muted:#555e6f;--text-muted:#555e6f;" +
      "--accent:#1d4e89;--red:#a61e2a;--rose:#a61e2a;--green:#0d684c;--amber:#924c08;--violet:#573698;"
    );
  }

  function buildSandboxedArtifactSrcdoc(artifact, initState) {
    var safeInit = JSON.stringify(initState).replace(/<\/script/gi, "<\\/script");
    var rawBody = String(artifact.content || "");
    var aidJson = JSON.stringify(artifact.artifact_id || "");

    var sdkBootstrap =
      "<script>(function(){" +
      "var cbs=[],pending={},seq=0,cur=" + safeInit + ",myId=" + aidJson + ";" +
      "function post(cmd,payload){parent.postMessage({type:'gloss-sdk-cmd',artifactId:myId,cmd:cmd,payload:payload||{}},'*');}" +
      "function rpc(cmd,payload){return new Promise(function(resolve){var rid='r'+(++seq);pending[rid]=resolve;parent.postMessage({type:'gloss-sdk-cmd',artifactId:myId,reqId:rid,cmd:cmd,payload:payload||{}},'*');});}" +
      "function applyThemeVars(theme){var root=document.documentElement;var dark=theme==='dark';var m=dark?{'--bg':'#12161f','--bg-surface':'#12161f','--subtle':'#181d28','--bg-subtle':'#181d28','--border':'#252d3d','--text':'#eef1f6','--text-sec':'#b9c2d1','--muted':'#8b95a8','--text-muted':'#8b95a8','--accent':'#67b2f8','--red':'#f87882','--rose':'#f87882','--green':'#38d39f','--amber':'#f5bf4f','--violet':'#bf94ff'}:{'--bg':'#ffffff','--bg-surface':'#ffffff','--subtle':'#f4f5f7','--bg-subtle':'#f4f5f7','--border':'#dcdfe6','--text':'#10141c','--text-sec':'#3b4354','--muted':'#555e6f','--text-muted':'#555e6f','--accent':'#1d4e89','--red':'#a61e2a','--rose':'#a61e2a','--green':'#0d684c','--amber':'#924c08','--violet':'#573698'};Object.keys(m).forEach(function(k){root.style.setProperty(k,m[k]);});}" +
      "var api={" +
      "version:'2.0'," +
      "artifactId:myId," +
      "getState:function(){return cur;}," +
      "onUpdate:function(fn){cbs.push(fn);try{fn(cur);}catch(e){}}," +
      "selectEntities:function(ids){post('selectEntities',{entities:ids||[]});}," +
      "hoverEntity:function(id){post('hoverEntity',{entity:id||null});}," +
      "hoverFeature:function(f){post('hoverFeature',{feature:f||null});}," +
      "clearSelection:function(){post('clearSelection',{});}," +
      "focusFigure:function(fid,opts){post('focusFigure',Object.assign({figureId:fid},opts||{}));}," +
      "setView:function(vid){post('setView',{viewId:vid});}," +
      "queryTable:function(tableId,opts){return rpc('queryTable',{tableId:tableId||null,opts:opts||{}});}," +
      "graphRead:function(opts){return rpc('graphRead',opts||{});}," +
      "setTranslations:function(map,active){post('setTranslations',{translations:map||{},active:active!==false});}," +
      "autoDeoverlap:function(){return rpc('autoDeoverlap',{});}," +
      "addComment:function(body,anchor){return rpc('addComment',{body:body||'',anchor:anchor||null});}," +
      "getComments:function(){return (cur&&cur.comments)||[];}," +
      "askAgent:function(prompt,opts){return rpc('askAgent',Object.assign({prompt:prompt||''},opts||{}));}," +
      "saveArtifact:function(id,content,opts){return rpc('saveArtifact',Object.assign({artifact_id:id,content:content},opts||{}));}" +
      "};" +
      "window.gloss=api;window.glossUI=api;" +
      "window.addEventListener('message',function(ev){var d=ev.data;if(!d)return;" +
      "if(d.type==='gloss-sdk-state'||d.type==='gloss-ai-state'){cur=d.state;if(cur&&cur.theme)applyThemeVars(cur.theme);cbs.forEach(function(fn){try{fn(cur);}catch(e){}});}" +
      "else if(d.type==='gloss-sdk-reply'&&d.reqId&&pending[d.reqId]){var fn=pending[d.reqId];delete pending[d.reqId];fn(d.result);}});" +
      "})();<\/script>";

    var baseStyle =
      "<style>:root{" + themeCssVarsString(initState.theme) +
      "--font-sans:-apple-system,BlinkMacSystemFont,'Inter','PingFang SC',sans-serif;--font-mono:ui-monospace,'SF Mono',Menlo,monospace;}" +
      "*{box-sizing:border-box;}body{margin:0;padding:10px;font:12px/1.45 var(--font-sans);color:var(--text);background:var(--bg);overflow-x:hidden;overflow-y:auto;}" +
      "button,input,select{font:inherit;color:inherit;}</style>";

    if (/^\s*<!doctype\s+html/i.test(rawBody) || /<html[\s>]/i.test(rawBody)) {
      if (/<head[\s>]/i.test(rawBody)) {
        return rawBody.replace(/<head([^>]*)>/i, "<head$1>" + baseStyle + sdkBootstrap);
      }
      return baseStyle + sdkBootstrap + rawBody;
    }
    return "<!DOCTYPE html><html><head><meta charset=\"utf-8\"/>" + baseStyle + sdkBootstrap + "</head><body>" + rawBody + "</body></html>";
  }

  function broadcastRuntimeState() {
    if (!_mountedRuntimeFrames.length) return;
    _mountedRuntimeFrames = _mountedRuntimeFrames.filter(function (ifr) {
      return Boolean(ifr && ifr.isConnected && ifr.contentWindow);
    });
    if (!_mountedRuntimeFrames.length) return;
    var snap = buildRuntimeStateSnapshot();
    _mountedRuntimeFrames.forEach(function (ifr) {
      try {
        ifr.contentWindow.postMessage({ type: "gloss-sdk-state", state: snap }, "*");
      } catch (e) {}
    });
  }

  /* Mount any artifact cleanly by MIME / kind (HTML sandbox, SVG vector, JSON control/spec, Markdown/code) */
  function mountArtifactNode(art, frameClass) {
    var mime = String(art.mime_type || "text/plain").toLowerCase();
    var content = String(art.content || "");

    if (mime === "text/html" || (art.kind === "widget" && /<[a-z]/i.test(content))) {
      var ifr = document.createElement("iframe");
      ifr.className = frameClass || "widget-frame";
      ifr.setAttribute("sandbox", "allow-scripts");
      ifr.setAttribute("title", art.title || art.artifact_id);
      ifr.srcdoc = buildSandboxedArtifactSrcdoc(art, buildRuntimeStateSnapshot());
      _mountedRuntimeFrames.push(ifr);
      return ifr;
    }

    if (mime === "image/svg+xml") {
      var wrapSvg = document.createElement("div");
      wrapSvg.style.padding = "10px";
      wrapSvg.style.background = "#fff";
      wrapSvg.innerHTML = content;
      return wrapSvg;
    }

    // Interactive native rendering for JSON control specs (e.g. spotlight buttons / filter chips)
    if (mime === "application/json") {
      try {
        var parsed = JSON.parse(content);
        if (parsed && (parsed.items || parsed.column) && (art.kind === "control" || parsed.control_id)) {
          var ctrlWrap = document.createElement("div");
          ctrlWrap.style.padding = "10px";
          ctrlWrap.style.display = "flex";
          ctrlWrap.style.flexDirection = "column";
          ctrlWrap.style.gap = "8px";
          var chipsHtml = "";
          if (Array.isArray(parsed.items)) {
            chipsHtml = parsed.items.map(function (it, idx) {
              return '<button class="chip" data-ctrl-idx="' + idx + '" type="button">' + escHtml(it.label || ("组 " + (idx + 1))) + "</button>";
            }).join("");
          } else if (parsed.column) {
            var crys = getActiveCrystal();
            var tbl = crys && crys.primaryTableId ? crys.tables[crys.primaryTableId] : null;
            var uniq = {};
            if (tbl) tbl.rows.forEach(function (r) { var v = cleanToken(r[parsed.column]); if (v) uniq[v] = true; });
            chipsHtml = Object.keys(uniq).slice(0, 24).map(function (val) {
              return '<button class="chip" data-ctrl-colval="' + escHtml(val) + '" type="button">' + escHtml(val) + "</button>";
            }).join("");
          }
          ctrlWrap.innerHTML = '<div class="chip-row">' + (chipsHtml || '<span class="muted-empty">无匹配分组</span>') + "</div>";
          ctrlWrap.querySelectorAll("[data-ctrl-idx]").forEach(function (btn) {
            btn.addEventListener("click", function () {
              var it = parsed.items[Number(btn.getAttribute("data-ctrl-idx"))];
              if (it && it.entities) setSelection(it.entities, {});
            });
          });
          ctrlWrap.querySelectorAll("[data-ctrl-colval]").forEach(function (btn) {
            btn.addEventListener("click", function () {
              var val = btn.getAttribute("data-ctrl-colval");
              setSelection([val], {});
            });
          });
          return ctrlWrap;
        }
      } catch (e) {}
    }

    var pre = document.createElement("pre");
    pre.className = "code-box";
    pre.style.maxHeight = "340px";
    pre.textContent = content;
    return pre;
  }

  function persistArtifactFromClient(reqPayload) {
    var crys = getActiveCrystal();
    if (!crys || !reqPayload || !reqPayload.artifact_id) {
      return Promise.resolve({ ok: false, error: "Missing artifact_id or active crystal" });
    }
    var aid = String(reqPayload.artifact_id).trim();
    var content = typeof reqPayload.content === "string" ? reqPayload.content : JSON.stringify(reqPayload.content, null, 2);
    var entry = {
      artifact_id: aid,
      kind: String(reqPayload.kind || "data"),
      title: String(reqPayload.title || aid),
      summary: String(reqPayload.summary || "Saved via window.gloss SDK"),
      mime_type: String(reqPayload.mime_type || (typeof reqPayload.content === "string" ? "text/plain" : "application/json")),
      slot: String(reqPayload.slot || "headless"),
      revision: 1,
      stale: false,
      scope: reqPayload.scope === "project" ? "project" : "figure",
      figure_id: reqPayload.scope === "project" ? null : crys.figure_id,
      tags: reqPayload.tags || ["sdk-saved"],
      content: content,
    };

    // Update local memory immediately so offline `.gloss.html` export preserves it too
    var targetList = entry.scope === "project" ? state.projectArtifacts : crys.artifacts;
    var existing = targetList.find(function (a) { return a.artifact_id === aid; });
    if (existing) {
      entry.revision = (existing.revision || 1) + 1;
      Object.assign(existing, entry);
    } else {
      targetList.push(entry);
    }
    syncEnvelopeFromState();
    syncDefaultArtifactSlots();
    renderDock();
    renderDrawerSlot();

    if (state.liveServer) {
      state._suppressSseToastUntil = Date.now() + 2000;
      var artBody = Object.assign({ action: "put", figure_id: crys.figure_id }, reqPayload);
      if (typeof GlossDataAdapter !== "undefined" && GlossDataAdapter.apiPostJson) {
        return GlossDataAdapter.apiPostJson("/api/artifacts", artBody).catch(function (err) { return { ok: false, error: String(err) }; });
      }
      return fetch("/api/artifacts", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(artBody),
      }).then(function (r) { return r.json(); }).catch(function (err) { return { ok: false, error: String(err) }; });
    }
    return Promise.resolve({ ok: true, offline: true, artifact: entry });
  }

  var _liveSelSyncTimer = null;
  function scheduleLiveSelectionSync(cleared) {
    if (!state.liveServer) return;
    if (_liveSelSyncTimer) clearTimeout(_liveSelSyncTimer);
    _liveSelSyncTimer = setTimeout(function () {
      _liveSelSyncTimer = null;
      var crys = getActiveCrystal();
      if (!crys) return;
      var ents = cleared ? [] : (state.selectedEntities || []).slice(0, 200);
      var elemIds = [];
      if (!cleared) {
        if (state.selectedMark && state.selectedMark.elementId) elemIds.push(state.selectedMark.elementId);
        (state.brushedMarks || []).slice(0, 40).forEach(function (bm) {
          if (bm && bm.elementId && elemIds.indexOf(bm.elementId) < 0) elemIds.push(bm.elementId);
        });
      }
      var rowPrev = null;
      if (!cleared && state.selectedMark && state.selectedMark.row) {
        rowPrev = {};
        var r = state.selectedMark.row;
        Object.keys(r).filter(function (k) { return !isHiddenGeomField(k, r[k]); }).slice(0, 8).forEach(function (k) {
          rowPrev[k] = r[k];
        });
      }
      var isEmpty = Boolean(cleared || (!ents.length && !elemIds.length && !state.brushedBoxPt && !rowPrev));
      state._suppressSseToastUntil = Date.now() + 1200;
      var selPayload = {
        figure_id: crys.figure_id,
        entities: ents,
        element_ids: elemIds,
        box_pt: isEmpty ? null : (state.brushedBoxPt || null),
        brushed_count: isEmpty ? 0 : (state.brushedMarks ? state.brushedMarks.length : 0),
        row_preview: rowPrev,
        cleared: isEmpty,
      };
      if (typeof GlossDataAdapter !== "undefined" && GlossDataAdapter.apiPostJson) {
        GlossDataAdapter.apiPostJson("/api/selection", selPayload).catch(function () {});
      } else {
        fetch("/api/selection", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify(selPayload),
        }).catch(function () {});
      }
    }, 180);
  }

  function buildAgentHandoffText(promptText, probe, ents) {
    var fig = (probe && probe.figure_id) || state.activeFigId || "当前图表";
    var cleanEnts = (ents || []).filter(Boolean);
    var head = cleanEnts.length
      ? ("请查看图「" + fig + "」中选中的 " + cleanEnts.length + " 个对象（" + cleanEnts.slice(0, 12).join(", ") + (cleanEnts.length > 12 ? " 等" : "") + "）")
      : ("请查看图「" + fig + "」中我当前选中的数据点");
    var kvParts = [];
    if (probe && probe.selected_mark && probe.selected_mark.row) {
      var r = probe.selected_mark.row;
      Object.keys(r).filter(function (k) { return !isHiddenGeomField(k, r[k]); }).slice(0, 4).forEach(function (k) {
        var v = r[k];
        if (v !== null && v !== undefined && String(v).trim() !== "") {
          kvParts.push(k + "=" + String(v).slice(0, 32));
        }
      });
    }
    var detail = kvParts.length ? (" [" + kvParts.join(", ") + "]") : "";
    var ask = (promptText && String(promptText).trim())
      ? ("：" + String(promptText).trim())
      : "：请核对它们的原始数据并帮我排查原因。";
    return head + detail + ask;
  }

  function dispatchInboxQuestion(promptText, entities) {
    var probe = buildFocusProbe() || {};
    var ents = (entities && entities.length) ? entities : (probe.selected_entities || []);
    var handoffText = buildAgentHandoffText(promptText, probe, ents);
    if (navigator.clipboard && navigator.clipboard.writeText) {
      navigator.clipboard.writeText(handoffText).catch(function () {});
    }
    if (state.liveServer) {
      scheduleLiveSelectionSync(false);
      var inbBody = {
        figure_id: probe.figure_id || state.activeFigId,
        prompt: promptText || ("检查当前选中的对象：" + (ents.slice(0, 12).join(", ") || "图中选区")),
        entities: ents,
        box_pt: state.brushedBoxPt || null,
      };
      var inbReq = (typeof GlossDataAdapter !== "undefined" && GlossDataAdapter.apiPostJson)
        ? GlossDataAdapter.apiPostJson("/api/inbox", inbBody)
        : fetch("/api/inbox", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify(inbBody),
          }).then(function (r) { return r.json(); });
      return inbReq
        .then(function (res) {
          showToast("已同步选区给 AI Agent，并复制了提问口令（回对话框直接问就行）");
          return res;
        })
        .catch(function () {
          showToast("已复制选区提问口令，直接粘贴给 AI Agent 即可");
          return { ok: true, copied: true };
        });
    }
    showToast("已复制选区提问口令，直接粘贴给 AI Agent 即可");
    return Promise.resolve({ ok: true, copied: true, text: handoffText });
  }

  function wireRuntimeMessageBridge() {
    window.addEventListener("message", function (ev) {
      var d = ev.data;
      if (!d) return;

      // Support legacy gloss-ai-cmd alongside new gloss-sdk-cmd
      if (d.type === "gloss-ai-cmd") {
        if (d.cmd === "selectEntities") setSelection(d.entities || [], {});
        else if (d.cmd === "hoverEntity") {
          state.hoveredClade = null;
          state.hoveredEntities = d.entity ? [cleanToken(d.entity)] : [];
          updateAllStageHighlights({ hoverOnly: true });
        }
        return;
      }

      if (d.type !== "gloss-sdk-cmd") return;
      var cmd = d.cmd, p = d.payload || {}, reqId = d.reqId;

      function reply(result) {
        if (reqId && ev.source && ev.source.postMessage) {
          try { ev.source.postMessage({ type: "gloss-sdk-reply", reqId: reqId, result: result }, "*"); } catch (e) {}
        }
      }

      if (cmd === "selectEntities") {
        setSelection(p.entities || [], {});
      } else if (cmd === "hoverEntity") {
        state.hoveredClade = null;
        state.hoveredEntities = p.entity ? [cleanToken(p.entity)] : [];
        updateAllStageHighlights({ hoverOnly: true });
      } else if (cmd === "hoverFeature") {
        state.hoveredClade = null;
        state.hoveredEntities = p.feature ? [cleanToken(p.feature)] : [];
        updateAllStageHighlights({ hoverOnly: true });
      } else if (cmd === "clearSelection") {
        clearSelection();
      } else if (cmd === "focusFigure" && p.figureId && state.crystals[p.figureId]) {
        if (p.pin) {
          if (state.stageFigIds.indexOf(p.figureId) < 0) {
            state.stageFigIds.push(p.figureId);
            renderStage();
            renderTopbar();
            broadcastRuntimeState();
          }
        } else {
          setActiveFigure(p.figureId, false);
        }
      } else if (cmd === "setView") {
        var c = getActiveCrystal();
        if (c && p.viewId && (p.viewId === "__original__" || c.views[p.viewId])) {
          c.editDoc.activeViewId = p.viewId;
          scheduleSaveCanvasEdits(c);
          renderAll();
        }
      } else if (cmd === "queryTable") {
        if (typeof GlossDataAdapter !== "undefined" && GlossDataAdapter.queryTableAsync) {
          GlossDataAdapter.queryTableAsync(getActiveCrystal(), p.tableId, p.opts).then(reply);
        } else {
          reply(queryCrystalTable(getActiveCrystal(), p.tableId, p.opts));
        }
      } else if (cmd === "graphRead") {
        if (state.liveServer) {
          var grReq = (typeof GlossDataAdapter !== "undefined" && GlossDataAdapter.apiPostJson)
            ? GlossDataAdapter.apiPostJson("/api/graph-read", p || {})
            : fetch("/api/graph-read", {
                method: "POST",
                headers: { "Content-Type": "application/json" },
                body: JSON.stringify(p || {}),
              }).then(function (r) { return r.json(); });
          grReq.then(reply).catch(function () {
            reply({ ok: true, graph: (state.envelope && state.envelope.semantic_graph) || null });
          });
        } else {
          reply({ ok: true, offline: true, graph: (state.envelope && state.envelope.semantic_graph) || null });
        }
      } else if (cmd === "setTranslations") {
        var tc = getActiveCrystal();
        if (tc) {
          if (p.translations && typeof p.translations === "object" && Object.keys(p.translations).length) {
            tc.editDoc.translations = Object.assign({}, tc.editDoc.translations || {}, p.translations);
          }
          tc.editDoc.translationActive = Boolean(p.active);
          scheduleSaveCanvasEdits(tc);
          renderAll();
          broadcastRuntimeState();
          showToast(tc.editDoc.translationActive ? "已开启中文阅读译层（数据坐标与数值刻度未篡改）" : "已切回英文投稿原版");
        }
      } else if (cmd === "autoDeoverlap") {
        var ac = getActiveCrystal();
        var asvg = ac ? _svgMountCache[ac.figure_id] : null;
        reply(ac && asvg ? autoDeoverlapEditableLabels(ac, asvg) : { ok: false });
      } else if (cmd === "addComment") {
        createSpatialComment(state.activeFigId, p.body, p.anchor).then(reply);
      } else if (cmd === "askAgent") {
        createSpatialComment(state.activeFigId, p.prompt, {
          kind: (p.entities && p.entities.length) ? "element" : "figure",
          entities: p.entities || state.selectedEntities,
        }).then(reply);
      } else if (cmd === "saveArtifact") {
        persistArtifactFromClient(p).then(reply);
      }
    });
  }
