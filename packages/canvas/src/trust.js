  // Read the existing audit, never recalculate a gate from how many marks are
  // visible. A finding, a dropped table row and a point are different units.
  var GlossTrust = (function () {
    function list(xs) { return Array.isArray(xs) ? xs : []; }
    function count(n) { return Number.isSafeInteger(n) && n >= 0 ? n : null; }
    function point(g) { return /^(new)?(geom)?point$/i.test(g); }

    function rows(c) {
      var ir = c.assetMap?.ir || {}, xr = c.dropXray || {};
      var findings = list(c.auditSummary?.findings);
      var pre = findings.find(function (f) { return /^PRE_PLOT_(FUNNEL_EXCLUSION|EXCLUSIONS)$/.test(f.code); });
      var funnel = ir.data_funnel || {};
      var up = count(xr.n_upstream ?? pre?.n_upstream ?? funnel.n_upstream);
      var input = count(xr.n_plot_input ?? pre?.n_plot_input ?? funnel.n_plot_input);
      var excluded = count(xr.n_upstream_excluded ?? pre?.n_excluded ?? funnel.n_upstream_excluded);
      var layers = list(ir.layers).filter(function (l) { return point(l.geom); });
      var details = findings.map(function (f) { return f.detail; }).filter(function (d) { return d && point(d.geom); });
      var layer = layers.length === 1 && layers[0];
      var detail = layers.length <= 1 && details.length === 1 ? details[0] : null;
      var a = layer?.row_accounting || detail;
      var records = list(xr.dropped_records).filter(function (r) {
        return r.reason === "oob" && list(r.geoms).some(point);
      });
      // Layer receipts may count a mixture of missing and out-of-bounds
      // records. In that case a layer-level reason cannot identify each row.
      var oob = count(a?.n_dropped_oob) ?? records.length;
      if (a?.n_dropped_na || records.length !== oob) records = [];
      var drawn = count(a?.n_built ?? a?.n_rendered);
      var table = layer?.raw_table || detail?.raw_table;
      var continuous = input != null && input === a?.n_raw && drawn != null &&
        drawn + oob + (a.n_dropped_na ?? 0) === input &&
        (!layer?.stat || /^(new)?statidentity$/i.test(layer.stat)) &&
        (!table || !c.primaryTableId || table === c.primaryTableId);
      return {up:up, input:input, excluded:excluded, drawn:continuous ? drawn : null,
        oob:oob, records:records, hint:pre?.filter_hint || xr.filter_hint || funnel.filter_hint};
    }

    // Preview markers belong on the panel edge, never at a fabricated data
    // position. Legacy packages only identify the first panel of a facet grid.
    function markers(c, data) {
      var panels = list(c.assetMap?.ir?.panels), panel = panels[0];
      if (panels.length !== 1 || panel.flipped || (panel.coord && panel.coord !== "CoordCartesian") ||
          [panel.x_trans,panel.y_trans].some(function (t) { return t && t !== "identity"; })) return [];
      var box = list(panel.bbox_pt), x = list(panel.x_domain), y = list(panel.y_domain);
      if (box.length !== 4 || x.length !== 2 || y.length !== 2 || !box.concat(x,y).every(Number.isFinite) ||
          x[0] >= x[1] || y[0] >= y[1] || box[0] >= box[2] || box[1] >= box[3]) return [];
      var result = [];
      (data || rows(c)).records.forEach(function (r) {
        if (!Number.isFinite(r.x_val) || !Number.isFinite(r.y_val) ||
            (r.panel_id && panel.panel_id && r.panel_id !== panel.panel_id)) return;
        var u = (r.x_val-x[0])/(x[1]-x[0]), v = (r.y_val-y[0])/(y[1]-y[0]);
        if (u >= 0 && u <= 1 && v >= 0 && v <= 1) return;
        result.push({x:box[0] + Math.min(1,Math.max(0,u))*(box[2]-box[0]),
          y:box[3] - Math.min(1,Math.max(0,v))*(box[3]-box[1]),
          angle:v > 1 ? 0 : v < 0 ? 180 : u < 0 ? -90 : 90, name:r.entity, left:u < .5});
      });
      return result;
    }

    function summarize(c, receipt) {
      var audit = c.auditSummary || {};
      var checks = Object.keys(audit.checks || {}).length ? audit.checks : receipt?.checks || {};
      var facts = rows(c), findings = list(audit.findings);
      var binding = c.pointNotice || findings.find(function (f) { return f.code === "POINT_ROW_BINDING_MISMATCH"; });
      var blocked = Object.keys(checks).filter(function (key) {
        var ck = checks[key];
        return ck?.status === "FAIL" || (ck?.required && (!ck.status || ck.status === "NOT_RUN"));
      });
      var gate = audit.gate_status || receipt?.gate_status;
      var failed = gate === "FAIL" || receipt?.gate_status === "FAIL" || audit.manifest_valid === false || blocked.length ||
        findings.some(function (f) { return f.severity === "FAIL"; });
      var warned = gate === "WARN" || findings.some(function (f) { return f.severity === "WARN"; }) ||
        Object.values(checks).some(function (ck) { return ck?.status === "WARN"; });
      var label, title;
      if (failed) {
        label = "核验未通过";
        title = audit.manifest_valid === false ? "源文件与清单不一致" : label;
      } else if (c.example) {
        label = title = "模拟数据";
      } else if (binding?.n_unresolved) {
        label = binding.n_unresolved + " 个点待核对";
        title = "有 " + binding.n_unresolved + " 个点无法对应到原表";
      } else if (facts.oob) {
        label = facts.oob + " 个点越界";
        title = facts.oob + " 个数据点超出坐标范围";
      } else if (facts.excluded) {
        label = "作图前有筛选";
        title = facts.excluded + " 条记录未进入绘图";
      } else if (binding?.n_resolved) {
        label = "已修正 " + binding.n_resolved + " 处关联";
        title = "已按原始坐标重新关联 " + binding.n_resolved + " 个点";
      } else if (warned) {
        label = "核验提示";
        title = "这张图有需要核对的地方";
      } else if (gate === "PASS") {
        label = audit.files_only ? "文件已核验" : "核验通过";
        title = audit.files_only ? "源文件与清单一致" : "已执行的检查均通过";
      } else {
        label = "尚未核验";
        title = "这张图没有附带核验结果";
      }
      var pending = !failed && !warned && !binding && !facts.oob && !facts.excluded && c.editedOffline && !c.example;
      if (pending) {
        label = "编辑待复核";
        title = "当前编辑尚未核验";
      }
      var tone = failed ? "fail" : warned || binding || facts.oob || facts.excluded || c.editedOffline ? "warn" :
        gate === "PASS" && !c.example ? "pass" : "idle";
      return {label:label, title:title, tone:tone, facts:facts, findings:findings, binding:binding,
        checks:checks, blocked:blocked, pending:pending};
    }
    return {rows:rows, markers:markers, summarize:summarize};
  })();

  function activeTrustReport(c) {
    var primary = state.envelope?.primary_figure_id || state.figureOrder[0];
    return GlossTrust.summarize(c, primary === c.figure_id && !c.auditSummary?.files_only ? state.deliveryReceipt : null);
  }
