  /* ===== HUMAN-FIRST SCIENTIFIC SEMANTIC LAYER (`GlossHumanizer`) =====
   * Translates raw R/Python column names, figure IDs, diagnostic codes, and internal
   * layout/engine tokens into approachable scientific Chinese for non-coding researchers,
   * while preserving raw identifiers in hover tooltips and an optional Developer Toggle.
   */

  var GlossHumanizer = (function () {
    var EXACT_COL_LABELS = {
      // Single-cell / Spatial / Perturb-seq
      cell_id: "细胞编号",
      barcode: "细胞条码",
      spot_id: "空间位点",
      spatial_domain: "空间微区",
      domain: "空间区域",
      cell_type: "细胞类型",
      celltype: "细胞类型",
      program: "功能程序",
      cluster: "细胞亚群",
      seurat_clusters: "聚类亚群",
      leiden: "Leiden 亚群",
      louvain: "Louvain 亚群",
      tissue_x_um: "组织 X (μm)",
      tissue_y_um: "组织 Y (μm)",
      ncount_spatial: "空间 UMI 总数",
      nfeature_spatial: "空间检出基因数",
      ncount_rna: "RNA UMI 总数",
      nfeature_rna: "检出基因数",
      total_counts: "总计数 (UMI)",
      n_genes: "检出基因数",
      n_genes_by_counts: "检出基因数",
      pct_mito: "线粒体占比 (%)",
      "percent.mt": "线粒体占比 (%)",
      mito_pct: "线粒体占比 (%)",
      umap_1: "UMAP 坐标 1",
      umap_2: "UMAP 坐标 2",
      umap1: "UMAP 坐标 1",
      umap2: "UMAP 坐标 2",
      tsne_1: "t-SNE 坐标 1",
      tsne_2: "t-SNE 坐标 2",
      pc_1: "主成分 PC1",
      pc_2: "主成分 PC2",
      perturbation: "扰动靶标",
      perturb: "扰动靶标",
      target_gene: "靶基因",
      guide: "向导 RNA",
      guide_id: "向导编号",
      sgrna: "向导 RNA",
      gi_score: "上位性得分",
      epistasis: "上位性效应",
      epistasis_score: "上位性得分",
      mixscape_class: "扰动响应状态",
      escaper: "逃逸细胞",
      is_escaper: "是否逃逸",
      phase: "细胞周期",
      s_score: "S 期得分",
      g2m_score: "G2/M 期得分",

      // Differential expression / Enrichment / Stats
      gene: "基因",
      row_name: "行名",
      module: "模块",
      neg_log10_padj: "−log₁₀ (校正 P 值)",
      gene_id: "基因编号",
      gene_symbol: "基因名",
      symbol: "基因名",
      feature: "特征指标",
      log2foldchange: "对数倍变 (log2FC)",
      log2fc: "对数倍变 (log2FC)",
      avg_log2fc: "平均对数倍变",
      logfc: "对数倍变 (logFC)",
      fold_change: "变化倍数",
      p_val: "P 值",
      pval: "P 值",
      pvalue: "P 值",
      p_value: "P 值",
      p_val_adj: "校正 P 值 (FDR)",
      padj: "校正 P 值 (FDR)",
      "p.adjust": "校正 P 值 (FDR)",
      fdr: "错误发现率 (FDR)",
      qvalue: "校正 Q 值",
      q_val: "校正 Q 值",
      spatial_perm_p: "空间置换 P 值",
      perm_p: "置换检验 P 值",
      description: "功能 / 通路描述",
      pathway: "信号通路",
      term: "功能条目",
      generatio: "基因比例",
      bgratio: "背景比例",
      count: "命中基因数",
      nes: "富集得分 (NES)",
      z_score: "标准化 Z 值",
      zscore: "标准化 Z 值",
      score: "综合得分",
      effect_size: "效应量",
      mean: "均值",
      median: "中位数",
      sd: "标准差",
      se: "标准误",
      ci_low: "95% 置信下限",
      ci_high: "95% 置信上限",
      residual: "残差",
      clock_residual: "分子钟残差",
      root_to_tip: "根到末端距离",

      // Phylogeny / Clinical / General
      label: "样本 / 毒株",
      tip_label: "末端样本",
      strain: "毒株名称",
      host: "宿主来源",
      year: "采样年份",
      date: "采样日期",
      collection_date: "采样日期",
      country: "国家 / 地区",
      region: "地区",
      location: "采样地点",
      clade: "进化支",
      lineage: "谱系",
      sample_id: "样本编号",
      patient_id: "患者编号",
      subject_id: "受试者编号",
      group: "实验分组",
      cohort: "研究队列",
      condition: "处理条件",
      treatment: "治疗方案",
      response: "疗效响应",
      batch: "批次",
      row_label: "条目名称",
      col_label: "样本 / 列名",
      value: "数值",
      status: "状态",
      stage: "阶段",
      grade: "分级",
      age: "年龄",
      sex: "性别",
      gender: "性别",
      survival_days: "生存天数",
      os_time: "总生存期",
      os_event: "生存结局",
    };

    var KNOWN_GENE_CASE = {
      epcam: "EpCAM",
      cd3d: "CD3D",
      cd4: "CD4",
      cd8a: "CD8A",
      cd19: "CD19",
      cd68: "CD68",
      pecam1: "PECAM1",
      col1a1: "COL1A1",
      fap: "FAP",
      acta2: "ACTA2",
      krt19: "KRT19",
      mki67: "MKI67",
      vegfa: "VEGFA",
      tp53: "TP53",
      kras: "KRAS",
      egfr: "EGFR",
      cebp: "CEBP",
      cebpa: "CEBPA",
      cebpe: "CEBPE",
      klf1: "KLF1",
      bak1: "BAK1",
      stroma: "基质",
      immune: "免疫",
      tumor: "肿瘤",
      epithelial: "上皮",
    };

    var ENGINE_LABELS = {
      ggplot: "统计矢量图",
      ggplot2: "统计矢量图",
      heatmap: "矩阵热图",
      complexheatmap: "复合热图",
      ggtree: "进化树图",
      base: "基础统计图",
      patchwork: "组合科研图",
      gloss: "交互科研图",
    };

    var RELATION_LABELS = {
      derived_from: "版本演化",
      expands_to: "下钻展开",
      shares_domain: "共享样本",
      variable_bridge: "数值关联",
      sign_flip: "结论反转",
    };

    var STATUS_LABELS = {
      CONVERGED: "已验证收敛",
      CONVERGED_READY: "已验证收敛",
      PASS: "核验通过",
      WARN: "存在提示",
      FAIL: "需要处理",
      CONTINUE: "待继续迭代",
      REVISE: "建议复核",
      STALLED: "迭代待调整",
      DISCLOSURE_VIOLATION: "披露待补齐",
      NEEDS_REVISION: "建议复核",
      NEEDS_REVIEW: "待复核",
      OPEN: "待处理",
      RESOLVED: "已解决",
      supports: "数据支持",
      refutes: "已排除 / 证伪",
      unmeasured: "暂未测量",
    };

    var FINDING_CODE_LABELS = {
      PERTURB_ESCAPER_CONTAMINATION: "未响应/逃逸细胞干扰",
      PERTURB_GUIDE_DISCORDANCE: "不同向导 RNA 效应不一致",
      PERTURB_CELL_CYCLE_CONFOUNDING: "细胞周期混杂偏移",
      SPATIAL_PSEUDOREPLICATION: "空间伪重复显著性膨胀",
      SPATIAL_AUTOCORRELATION_BIAS: "空间自相关偏移提醒",
      PHYLO_CLOCK_OUTLIER: "分子钟离群毒株提醒",
      PHYLO_ROOTING_UNCERTAINTY: "进化树定根不确定性",
      PHYLO_TEMPORAL_SIGNAL_WEAK: "时间信号偏弱提醒",
      PHYLO_RATE_SHIFT: "进化速率分段跃迁",
      SILENT_ROW_DROP: "坐标截断导致数据点隐藏",
      BATCH_CONFOUNDING: "批次混杂效应提醒",
      SIGN_FLIP_DETECTED: "跨图数值方向反转",
      STALE_HYPOTHESIS: "上游数据更新后假说待复核",
    };

    function _formatTokenReadable(tok) {
      var low = String(tok || "").toLowerCase();
      if (KNOWN_GENE_CASE[low]) return KNOWN_GENE_CASE[low];
      if (low.length <= 4 && /^[a-z0-9]+$/.test(low)) return low.toUpperCase();
      return low.charAt(0).toUpperCase() + low.slice(1);
    }

    function isTechMode() {
      return Boolean(typeof state !== "undefined" && state && state.showTechFields);
    }

    function humanizeColumn(rawCol, crys) {
      var s = String(rawCol || "").trim();
      if (!s) return "";
      if (isTechMode()) return s;

      // 1. Protocol-declared custom display labels (`asset-map.json` or `living_spec`)
      var amLabels = crys && crys.assetMap && crys.assetMap.column_labels;
      if (amLabels && amLabels[s]) return String(amLabels[s]);
      var spec = (typeof getActiveLivingSpec === "function") ? getActiveLivingSpec() : null;
      if (spec && spec.column_labels && spec.column_labels[s]) return String(spec.column_labels[s]);

      // 2. Exact scientific dictionary
      var low = s.toLowerCase();
      if (EXACT_COL_LABELS[low]) return EXACT_COL_LABELS[low];

      // 3. Domain pattern rules (`marker_*`, `expr_*`, `*_p`, `*_pct`, `*_um`)
      var mMarker = s.match(/^marker[_.-](.+)$/i);
      if (mMarker) return _formatTokenReadable(mMarker[1]) + " 标记表达";
      var mExpr = s.match(/^expr[_.-](.+)$/i);
      if (mExpr) return _formatTokenReadable(mExpr[1]) + " 表达量";
      var mScore = s.match(/^(.+)[_.-]score$/i);
      if (mScore) return _formatTokenReadable(mScore[1]) + " 得分";
      var mUm = s.match(/^(.+)[_.-]um$/i);
      if (mUm) return mUm[1].replace(/[_.-]+/g, " ").toUpperCase() + " (μm)";
      var mPct = s.match(/^(?:pct[_.-](.+)|(.+)[_.-]pct)$/i);
      if (mPct) return _formatTokenReadable(mPct[1] || mPct[2]) + " 占比 (%)";
      var mPval = s.match(/^(.+)[_.-](?:p|pval|pvalue)$/i);
      if (mPval) return _formatTokenReadable(mPval[1]) + " P 值";

      // 4. Clean human-readable fallback (remove underscores, split camelCase cleanly)
      var spaced = s
        .replace(/[_.-]+/g, " ")
        .replace(/([a-z])([A-Z])/g, "$1 $2")
        .replace(/\s+/g, " ")
        .trim();
      if (!spaced) return s;
      return spaced.split(" ").map(function (w) {
        if (w.length <= 3 && /^[A-Z0-9]+$/.test(w)) return w;
        return w.charAt(0).toUpperCase() + w.slice(1);
      }).join(" ");
    }

    function humanizeEngine(engine) {
      var s = String(engine || "").trim();
      if (!s) return "交互科研图";
      if (isTechMode()) return s;
      return ENGINE_LABELS[s.toLowerCase()] || s;
    }

    function humanizeRelation(rel) {
      var s = String(rel || "").trim();
      if (!s) return "关联";
      if (isTechMode()) return s;
      return RELATION_LABELS[s.toLowerCase()] || s.replace(/_/g, " ");
    }

    function humanizeStatus(code) {
      var s = String(code || "").trim();
      if (!s) return "";
      if (isTechMode()) return s;
      return STATUS_LABELS[s] || STATUS_LABELS[s.toUpperCase()] || STATUS_LABELS[s.toLowerCase()] || s.replace(/_/g, " ");
    }

    function humanizeFindingCode(code) {
      var s = String(code || "").trim();
      if (!s) return "诊断提示";
      if (isTechMode()) return s;
      if (FINDING_CODE_LABELS[s]) return FINDING_CODE_LABELS[s];
      return s
        .replace(/^(PERCEPTUAL|PERTURB|SPATIAL|PHYLO|LOOP|ERR)_/i, "")
        .toLowerCase()
        .replace(/_/g, " ")
        .replace(/\b\w/g, function (c) { return c.toUpperCase(); });
    }

    function humanizeFigureRef(figId) {
      if (!figId) return "";
      if (typeof state !== "undefined" && state && state.crystals && state.crystals[figId]) {
        var idx = (state.figureOrder || []).indexOf(figId);
        if (typeof getShortObjectLabel === "function") {
          return getShortObjectLabel(state.crystals[figId], idx >= 0 ? idx : undefined);
        }
        return state.crystals[figId].displayName || figId;
      }
      return String(figId);
    }

    function isPValueColumn(colName) {
      var low = String(colName || "").toLowerCase();
      if (/log_?10/.test(low)) return false;
      return /(^|[_.-])(p|pval|p_val|pvalue|p_value|padj|p_val_adj|p\.adjust|fdr|qval|qvalue|perm_p)$/.test(low);
    }

    function isSignificantPValue(val) {
      if (val === null || val === undefined || val === "") return false;
      var n = Number(val);
      return isFinite(n) && n >= 0 && n < 0.05;
    }

    function formatCellValue(rawVal, colName) {
      if (rawVal === null || rawVal === undefined) return "—";
      var s = String(rawVal).trim();
      if (!s || s === "NA" || s === "NaN" || s === "null" || s === "undefined") return "—";
      if (s === "TRUE" || s === "true") return "是";
      if (s === "FALSE" || s === "false") return "否";
      var n = Number(s);
      if (isFinite(n) && s !== "") {
        if (isPValueColumn(colName)) {
          if (n === 0) return "< 1e-16";
          if (n < 0.001) return n.toExponential(2);
          return n.toFixed(4).replace(/0+$/, "").replace(/\.$/, "");
        }
        if (Number.isInteger(n)) {
          return Math.abs(n) >= 10000 ? n.toLocaleString() : String(n);
        }
        var a = Math.abs(n);
        if (a >= 1000 || (a > 0 && a < 0.001)) return n.toExponential(2);
        if (a >= 100) return n.toFixed(1);
        if (a >= 10) return n.toFixed(2);
        return n.toFixed(3).replace(/0+$/, "").replace(/\.$/, "");
      }
      return s;
    }

    /* Rank columns by scientific relevance so narrow cards & pinned left columns surface key facts first! */
    function rankTableColumns(cols, rows, crys) {
      var list = (cols || []).slice();
      if (!list.length) return { primaryCol: null, orderedCols: [], numericRanges: {} };

      var declaredUnique = {};
      var declaredAny = {};
      var entities = (crys && crys.assetMap && crys.assetMap.entities) || [];
      entities.forEach(function (ent) {
        (ent.bindings || []).forEach(function (b) {
          if (!b || !b.column) return;
          declaredAny[b.column] = ent.entity_role || ent.name || "entity";
          if (b.unique || ent.granularity === "micro") declaredUnique[b.column] = true;
        });
      });

      var sample = (rows || []).slice(0, 120);
      var numericRanges = {};
      var colMeta = list.map(function (c, idx) {
        var low = c.toLowerCase();
        var numVals = [];
        var uniq = {};
        var nonEmpty = 0;
        for (var i = 0; i < sample.length; i++) {
          var v = sample[i] ? sample[i][c] : "";
          if (v === undefined || v === null || v === "" || v === "NA") continue;
          nonEmpty++;
          uniq[String(v)] = 1;
          var nv = Number(v);
          if (isFinite(nv)) numVals.push(nv);
        }
        // A numeric-looking prefix of a text ID column is not a measure.
        // Converting later names to numbers would display them as missing.
        var isNum = nonEmpty > 0 && numVals.length === nonEmpty && !/^(?:row_?name|.*_id|gene|symbol|barcode)$/i.test(c);
        if (isNum && numVals.length >= 2) {
          var mn = Math.min.apply(null, numVals);
          var mx = Math.max.apply(null, numVals);
          numericRanges[c] = { min: mn, max: mx, span: mx - mn };
        }
        var nUniq = Object.keys(uniq).length;
        var prio = 50;
        if (low === "row_name" && list.length > 1) {
          prio = 55;
        } else if (declaredUnique[c] || /^(cell_id|sample_id|patient_id|spot_id|row_label|label|strain|gene|gene_symbol|symbol|barcode)$/.test(low)) {
          prio = 0;
        } else if (declaredAny[c] || /^(spatial_domain|cell_type|celltype|program|cluster|perturbation|group|cohort|condition|host|clade|description|pathway)$/.test(low)) {
          prio = 10;
        } else if (isPValueColumn(c)) {
          prio = 18;
        } else if (/^(marker_|expr_|log2fc|log2foldchange|avg_log2fc|gi_score|epistasis|nes|z_score|effect_size)/.test(low)) {
          prio = 24;
        } else if (/^(ncount|nfeature|total_counts|count|year|date)/.test(low)) {
          prio = 32;
        } else if (/^(tissue_x|tissue_y|umap_|tsne_|pc_)/.test(low)) {
          prio = 70; // coordinates are lower priority in summary cards than biological metrics
        } else if (!isNum && nUniq >= 2 && nUniq <= 20) {
          prio = 28;
        } else if (!isNum && nUniq > nonEmpty * 0.7) {
          prio = 5;
        }
        return { col: c, idx: idx, prio: prio, isNum: isNum };
      });

      var sorted = colMeta.slice().sort(function (a, b) {
        return a.prio - b.prio || a.idx - b.idx;
      });
      var primaryCol = sorted[0] ? sorted[0].col : list[0];
      return {
        primaryCol: primaryCol,
        orderedCols: sorted.map(function (m) { return m.col; }),
        numericRanges: numericRanges,
      };
    }

    return {
      isTechMode: isTechMode,
      humanizeColumn: humanizeColumn,
      humanizeEngine: humanizeEngine,
      humanizeRelation: humanizeRelation,
      humanizeStatus: humanizeStatus,
      humanizeFindingCode: humanizeFindingCode,
      humanizeFigureRef: humanizeFigureRef,
      isPValueColumn: isPValueColumn,
      isSignificantPValue: isSignificantPValue,
      formatCellValue: formatCellValue,
      rankTableColumns: rankTableColumns,
    };
  })();
