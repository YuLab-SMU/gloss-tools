"""R Figure Capture Bridge (`gloss_capture` / `glt capture`): turn any R plotting script or code into an audited `.gloss/` bundle."""

from __future__ import annotations

import json
from pathlib import Path
import shutil
import subprocess
import tempfile
from typing import Any

from .audit import audit_bundle
from .inspect import inspect_bundle
from .living_unit import export_living_unit
from .project_graph import build_project_index

R_GLOSS_INSTALL_CMD = 'Rscript -e \'if (!requireNamespace("remotes", quietly = TRUE)) install.packages("remotes", repos = "https://cloud.r-project.org"); remotes::install_github("YuLab-SMU/gloss")\''

_R_CHECK_SCRIPT = r"""
cat(paste0(
  "R_VERSION=", R.version.string, "\n",
  "GLOSS_INSTALLED=", if (requireNamespace("gloss", quietly = TRUE)) "1" else "0", "\n",
  "GLOSS_VERSION=", tryCatch(as.character(utils::packageVersion("gloss")), error = function(e) ""), "\n",
  "GGPLOT2_INSTALLED=", if (requireNamespace("ggplot2", quietly = TRUE)) "1" else "0", "\n"
))
"""

_R_CAPTURE_WRAPPER = r"""
args <- commandArgs(trailingOnly = TRUE)
cfg_path <- args[[1L]]

if (!requireNamespace("gloss", quietly = TRUE)) {
  stop("ERR_R_GLOSS_NOT_INSTALLED: R package 'gloss' is not installed.")
}

read_cfg <- function(path) {
  if (requireNamespace("jsonlite", quietly = TRUE)) {
    return(jsonlite::fromJSON(path, simplifyVector = TRUE))
  }
  stop("ERR_R_JSONLITE_MISSING: R package 'jsonlite' is required by gloss.")
}

cfg <- read_cfg(cfg_path)
user_env <- new.env(parent = globalenv())

is_plottable <- function(obj) {
  if (is.null(obj)) return(FALSE)
  inherits(obj, c(
    "patchwork", "HeatmapList", "Heatmap", "ggplot", "gg", "ggtree",
    "gtable", "gTree", "gList", "grob", "recordedplot", "gloss_capture"
  ))
}

# Open a null PDF device with displaylist recording so base R plotting scripts work automatically.
rec_plot <- NULL
dev_opened <- FALSE
tryCatch({
  grDevices::pdf(
    file = NULL,
    width = if (!is.null(cfg$width)) as.numeric(cfg$width) else 7,
    height = if (!is.null(cfg$height)) as.numeric(cfg$height) else 5
  )
  grDevices::dev.control(displaylist = "enable")
  dev_opened <- TRUE
}, error = function(e) {
  dev_opened <<- FALSE
})

last_val <- NULL
eval_err <- NULL
tryCatch({
  if (!is.null(cfg$script_path) && nzchar(cfg$script_path)) {
    exprs <- parse(file = cfg$script_path, keep.source = TRUE)
  } else {
    exprs <- parse(text = cfg$r_code, keep.source = TRUE)
  }
  for (ex in exprs) {
    res <- withVisible(eval(ex, envir = user_env))
    last_val <- res$value
  }
  if (dev_opened) {
    rec_plot <- tryCatch(grDevices::recordPlot(), error = function(e) NULL)
  }
}, error = function(e) {
  eval_err <<- conditionMessage(e)
}, finally = {
  if (dev_opened && grDevices::dev.cur() > 1L) {
    try(grDevices::dev.off(), silent = TRUE)
  }
})

if (!is.null(eval_err)) {
  stop(paste0("ERR_R_EXECUTION: ", eval_err))
}

target_obj <- NULL
resolved_from <- NULL

if (!is.null(cfg$plot_var) && nzchar(cfg$plot_var)) {
  if (!exists(cfg$plot_var, envir = user_env, inherits = FALSE)) {
    stop(paste0("ERR_PLOT_VAR_NOT_FOUND: Variable '", cfg$plot_var, "' was not created by the R script."))
  }
  target_obj <- get(cfg$plot_var, envir = user_env, inherits = FALSE)
  resolved_from <- paste0("var:", cfg$plot_var)
} else if (is_plottable(last_val)) {
  target_obj <- last_val
  resolved_from <- "last_expression"
} else {
  # Search preferred variable names first, then rank by plottable class specificity
  preferred_names <- c("p", "plt", "plot", "fig", "ht_list", "ht", "heatmap", "tree_plot", "g")
  for (nm in preferred_names) {
    if (exists(nm, envir = user_env, inherits = FALSE)) {
      cand <- get(nm, envir = user_env, inherits = FALSE)
      if (is_plottable(cand)) {
        target_obj <- cand
        resolved_from <- paste0("env:", nm)
        break
      }
    }
  }
  if (is.null(target_obj)) {
    class_rank <- c("gloss_capture", "patchwork", "HeatmapList", "Heatmap", "ggplot", "gg", "gtable", "gTree", "gList", "grob", "recordedplot")
    all_names <- ls(envir = user_env, all.names = FALSE)
    best_score <- 999L
    for (nm in all_names) {
      cand <- get(nm, envir = user_env, inherits = FALSE)
      if (is_plottable(cand)) {
        sc <- which(vapply(class_rank, function(cl) inherits(cand, cl), logical(1L)))
        score <- if (length(sc)) min(sc) else 99L
        if (score < best_score) {
          best_score <- score
          target_obj <- cand
          resolved_from <- paste0("env:", nm)
        }
      }
    }
  }
  if (is.null(target_obj) && isNamespaceLoaded("ggplot2")) {
    lp <- tryCatch(ggplot2::last_plot(), error = function(e) NULL)
    if (is_plottable(lp)) {
      target_obj <- lp
      resolved_from <- "ggplot2::last_plot()"
    }
  }
  if (is.null(target_obj) && !is.null(rec_plot)) {
    has_calls <- tryCatch(length(rec_plot[[1L]]) > 0L, error = function(e) FALSE)
    if (isTRUE(has_calls)) {
      target_obj <- rec_plot
      resolved_from <- "base::recordPlot()"
    }
  }
}

if (is.null(target_obj)) {
  stop("ERR_NO_PLOT_OBJECT: No ggplot, patchwork, ComplexHeatmap, grid grob, or base plot was produced. Pass plot_var='your_var' or return the plot object on the final line.")
}

# Resolve optional upstream data frame
upstream_arg <- NULL
if (!is.null(cfg$upstream_var) && nzchar(cfg$upstream_var)) {
  if (exists(cfg$upstream_var, envir = user_env, inherits = FALSE)) {
    upstream_arg <- get(cfg$upstream_var, envir = user_env, inherits = FALSE)
  }
}

# Build sources vector
src_paths <- character()
if (!is.null(cfg$sources) && length(cfg$sources) > 0L) {
  src_paths <- as.character(unlist(cfg$sources))
}
if (!is.null(cfg$script_path) && nzchar(cfg$script_path)) {
  src_paths <- unique(c(cfg$script_path, src_paths))
}
sources_arg <- if (length(src_paths) > 0L) src_paths else NULL

entities_arg <- NULL
if (!is.null(cfg$entities) && length(cfg$entities) > 0L) {
  entities_arg <- as.list(cfg$entities)
}

parent_arg <- if (!is.null(cfg$parent) && nzchar(cfg$parent)) cfg$parent else NULL
engine_arg <- if (!is.null(cfg$engine) && nzchar(cfg$engine)) cfg$engine else NULL
width_arg <- if (!is.null(cfg$width)) as.numeric(cfg$width) else NULL
height_arg <- if (!is.null(cfg$height)) as.numeric(cfg$height) else NULL
dense_arg <- if (!is.null(cfg$dense)) as.numeric(cfg$dense) else 10000

if (inherits(target_obj, "gloss_capture")) {
  cap <- target_obj
} else {
  cap <- gloss::gloss(
    target_obj,
    sources = sources_arg,
    width = width_arg,
    height = height_arg,
    dense = dense_arg,
    engine = engine_arg,
    preview = TRUE,
    parent = parent_arg,
    entities = entities_arg,
    upstream = upstream_arg
  )
}

out_dir <- gloss::gl_asset_bundle(
  cap,
  path = cfg$out_path,
  overwrite = isTRUE(cfg$overwrite)
)

result_meta <- list(
  bundle_path = as.character(out_dir),
  resolved_from = resolved_from,
  capture_id = cap$capture_id,
  engine = cap$engine
)
cat("__GLOSS_CAPTURE_RESULT__", jsonlite::toJSON(result_meta, auto_unbox = TRUE), "\n", sep = "")
"""


def check_r_gloss_environment(timeout: int = 12) -> dict[str, Any]:
    """Check whether `Rscript` and the upstream R `gloss` package are available."""
    rscript = shutil.which("Rscript")
    if not rscript:
        return {
            "ok": False,
            "rscript_found": False,
            "rscript_path": None,
            "r_version": None,
            "gloss_installed": False,
            "gloss_version": None,
            "ggplot2_installed": False,
            "install_command": R_GLOSS_INSTALL_CMD,
            "hint": "Install R (>= 4.1) and the upstream R `gloss` package to capture R figures directly.",
        }

    try:
        proc = subprocess.run(
            [rscript, "--vanilla", "-e", _R_CHECK_SCRIPT],
            capture_output=True,
            text=True,
            timeout=timeout,
            check=False,
        )
    except Exception as exc:
        return {
            "ok": False,
            "rscript_found": True,
            "rscript_path": rscript,
            "r_version": None,
            "gloss_installed": False,
            "gloss_version": None,
            "ggplot2_installed": False,
            "error": str(exc),
            "install_command": R_GLOSS_INSTALL_CMD,
        }

    parsed: dict[str, str] = {}
    for line in (proc.stdout or "").splitlines():
        if "=" in line:
            k, v = line.split("=", 1)
            parsed[k.strip()] = v.strip()

    gloss_installed = parsed.get("GLOSS_INSTALLED") == "1"
    gloss_version = parsed.get("GLOSS_VERSION") or None
    r_version = parsed.get("R_VERSION") or None
    ggplot2_installed = parsed.get("GGPLOT2_INSTALLED") == "1"

    out: dict[str, Any] = {
        "ok": gloss_installed,
        "rscript_found": True,
        "rscript_path": rscript,
        "r_version": r_version,
        "gloss_installed": gloss_installed,
        "gloss_version": gloss_version,
        "ggplot2_installed": ggplot2_installed,
    }
    if not gloss_installed:
        out["install_command"] = R_GLOSS_INSTALL_CMD
        out["hint"] = (
            "R is installed, but the upstream R package `gloss` is missing. "
            f"Run: {R_GLOSS_INSTALL_CMD}"
        )
    return out


def _normalize_bundle_out_path(out_path: str | Path) -> Path:
    p = Path(out_path).expanduser()
    if not p.name.endswith(".gloss"):
        p = p.with_name(p.name + ".gloss")
    return p.resolve()


def _summarize_plain_alerts(
    ins: dict[str, Any] | None,
    audit_res: dict[str, Any] | None,
) -> list[str]:
    """Turn inspect + audit diagnostics into concise, plain-language scientific alerts for the user."""
    alerts: list[str] = []

    def _add(msg: str) -> None:
        m = msg.strip()
        if m and m not in alerts:
            alerts.append(m)

    for a in (ins or {}).get("alerts") or []:
        if not isinstance(a, dict):
            continue
        code = str(a.get("code") or "")
        if code == "SILENT_LAYER_ROW_DROP":
            n_raw = a.get("n_raw")
            n_ren = a.get("n_rendered")
            n_na = int(a.get("n_dropped_na") or 0)
            n_oob = int(a.get("n_dropped_oob") or 0)
            n_drop = n_na + n_oob
            if not n_drop and isinstance(n_raw, int) and isinstance(n_ren, int):
                n_drop = max(0, n_raw - n_ren)
            geom = a.get("geom") or f"layer {a.get('layer_id', '?')}"
            reasons: list[str] = []
            if n_oob:
                reasons.append(f"out-of-bounds={n_oob}")
            if n_na:
                reasons.append(f"NA={n_na}")
            reason_str = f" ({', '.join(reasons)})" if reasons else ""
            sample_ents: list[str] = []
            de = a.get("dropped_entities")
            if isinstance(de, dict):
                for vals in de.values():
                    if isinstance(vals, list):
                        sample_ents.extend(str(v) for v in vals[:5])
                        break
            ent_str = f", including {', '.join(sample_ents[:5])}" if sample_ents else ""
            if len(sample_ents) >= 5 and n_drop > 5:
                ent_str += f" (+{n_drop - 5} more)"
            _add(f"{geom}: {n_drop} of {n_raw} rows were silently omitted{reason_str}{ent_str}.")
        elif code == "PRE_PLOT_DATA_FUNNEL":
            n_up = a.get("n_upstream")
            n_in = a.get("n_plotted") or a.get("n_raw")
            n_ex = a.get("n_excluded")
            note = f" ({a['note']})" if a.get("note") else ""
            _add(f"Pre-plot filtering excluded {n_ex} rows before plotting ({n_up} -> {n_in}){note}.")
        else:
            msg = str(a.get("message") or a.get("summary") or code).strip()
            if msg:
                _add(msg)

    if isinstance(audit_res, dict):
        for w in audit_res.get("silent_drop_warnings") or []:
            if isinstance(w, str):
                _add(w)
            elif isinstance(w, dict):
                msg = str(w.get("message") or w.get("summary") or "").strip()
                if msg:
                    _add(msg)
        for f in audit_res.get("findings") or []:
            if isinstance(f, dict) and str(f.get("severity") or "").upper() in ("WARN", "FAIL", "ERROR"):
                msg = str(f.get("message") or f.get("summary") or "").strip()
                if msg:
                    _add(msg)
        checks = audit_res.get("checks")
        if isinstance(checks, dict):
            for cname, cval in checks.items():
                if isinstance(cval, dict) and str(cval.get("status") or "").upper() in ("WARN", "FAIL"):
                    summary = str(cval.get("summary") or "").strip()
                    if summary and not any(summary in existing for existing in alerts):
                        _add(f"[{cname}] {summary}")

    return alerts[:8]


def capture_r_figure(
    out_path: str | Path,
    *,
    script_path: str | Path | None = None,
    r_code: str | None = None,
    plot_var: str | None = None,
    working_dir: str | Path | None = None,
    width: float | None = None,
    height: float | None = None,
    dense: int | None = None,
    engine: str | None = None,
    entities: dict[str, str] | None = None,
    parent: str | Path | None = None,
    upstream_var: str | None = None,
    sources: list[str] | None = None,
    overwrite: bool = True,
    run_audit: bool = True,
    export_html: str | Path | bool = False,
    update_project_index: bool = True,
    timeout: int = 120,
) -> dict[str, Any]:
    """Execute an R plotting script or snippet, capture it via `gloss::gloss()`, and immediately audit it.

    This bridges R figure creation directly into the Agent runtime so Agents can emit
    interactive, auditable `.gloss/` bundles by default instead of flat PNGs.
    """
    if not script_path and not (r_code and str(r_code).strip()):
        return {
            "ok": False,
            "gate_status": "FAIL",
            "error_code": "ERR_MISSING_R_INPUT",
            "summary": "Provide either `script_path` (an .R file) or `r_code` (inline R plotting code).",
            "retry_guidance": "Pass `script_path='path/to/plot.R'` or `r_code='library(ggplot2); ggplot(...) + ...'`.",
        }

    resolved_script: Path | None = None
    if script_path:
        resolved_script = Path(script_path).expanduser().resolve()
        if not resolved_script.is_file():
            return {
                "ok": False,
                "gate_status": "FAIL",
                "error_code": "ERR_SCRIPT_NOT_FOUND",
                "summary": f"R script not found: {resolved_script}",
                "retry_guidance": "Verify the script path exists or pass inline `r_code` instead.",
            }

    rscript = shutil.which("Rscript")
    if not rscript:
        return {
            "ok": False,
            "gate_status": "FAIL",
            "error_code": "ERR_RSCRIPT_NOT_FOUND",
            "summary": "`Rscript` was not found on PATH.",
            "retry_guidance": "Install R (>= 4.1) and ensure `Rscript` is available on PATH.",
        }

    bundle_out = _normalize_bundle_out_path(out_path)
    bundle_out.parent.mkdir(parents=True, exist_ok=True)
    if working_dir:
        cwd = Path(working_dir).expanduser().resolve()
    elif resolved_script is not None:
        cwd = resolved_script.parent
    else:
        cwd = Path.cwd().resolve()

    src_list: list[str] = []
    for s in sources or []:
        sp = Path(s).expanduser()
        if not sp.is_absolute():
            sp = (cwd / sp).resolve()
        src_list.append(str(sp))

    parent_str: str | None = None
    if parent:
        p_cand = Path(str(parent)).expanduser()
        parent_str = str(p_cand.resolve()) if p_cand.exists() else str(parent)

    cfg: dict[str, Any] = {
        "out_path": str(bundle_out),
        "script_path": str(resolved_script) if resolved_script else "",
        "r_code": str(r_code or ""),
        "plot_var": str(plot_var or ""),
        "width": float(width) if width is not None else None,
        "height": float(height) if height is not None else None,
        "dense": int(dense) if dense is not None else 10000,
        "engine": str(engine or ""),
        "entities": dict(entities) if entities else None,
        "parent": parent_str or "",
        "upstream_var": str(upstream_var or ""),
        "sources": src_list,
        "overwrite": bool(overwrite),
    }

    with tempfile.TemporaryDirectory(prefix="gloss_capture_") as td:
        td_path = Path(td)
        cfg_file = td_path / "capture_cfg.json"
        wrapper_file = td_path / "capture_runner.R"
        cfg_file.write_text(json.dumps(cfg, ensure_ascii=False, indent=2), encoding="utf-8")
        wrapper_file.write_text(_R_CAPTURE_WRAPPER, encoding="utf-8")

        try:
            proc = subprocess.run(
                [rscript, "--vanilla", str(wrapper_file), str(cfg_file)],
                cwd=str(cwd),
                capture_output=True,
                text=True,
                timeout=timeout,
                check=False,
            )
        except subprocess.TimeoutExpired:
            return {
                "ok": False,
                "gate_status": "FAIL",
                "error_code": "ERR_R_TIMEOUT",
                "summary": f"R capture timed out after {timeout}s.",
                "retry_guidance": "Increase `timeout` or verify the R script terminates cleanly without waiting for interactive input.",
            }

    stderr_text = (proc.stderr or "").strip()
    stdout_text = (proc.stdout or "").strip()

    if proc.returncode != 0:
        err_code = "ERR_R_CAPTURE_FAILED"
        retry = "Fix the R error shown in `stderr` and retry `gloss_capture`."
        if "ERR_R_GLOSS_NOT_INSTALLED" in stderr_text:
            err_code = "ERR_R_GLOSS_NOT_INSTALLED"
            retry = f"Install the upstream R package `gloss` first: {R_GLOSS_INSTALL_CMD}"
        elif "ERR_NO_PLOT_OBJECT" in stderr_text:
            err_code = "ERR_NO_PLOT_OBJECT"
            retry = "Pass `plot_var` naming your ggplot/Heatmap/patchwork variable, or end the R code with the plot object."
        elif "ERR_PLOT_VAR_NOT_FOUND" in stderr_text:
            err_code = "ERR_PLOT_VAR_NOT_FOUND"
            retry = "Check the variable name passed to `plot_var`."
        return {
            "ok": False,
            "gate_status": "FAIL",
            "error_code": err_code,
            "summary": stderr_text.splitlines()[-1] if stderr_text else f"Rscript exited with code {proc.returncode}.",
            "stderr": stderr_text[-2500:],
            "stdout": stdout_text[-1200:],
            "retry_guidance": retry,
        }

    meta: dict[str, Any] = {}
    for line in stdout_text.splitlines():
        if line.startswith("__GLOSS_CAPTURE_RESULT__"):
            raw_json = line[len("__GLOSS_CAPTURE_RESULT__") :].strip()
            try:
                meta = json.loads(raw_json)
            except json.JSONDecodeError:
                meta = {}

    if not (bundle_out / "asset-map.json").is_file():
        return {
            "ok": False,
            "gate_status": "FAIL",
            "error_code": "ERR_BUNDLE_NOT_WRITTEN",
            "summary": f"R finished without writing expected bundle at {bundle_out}.",
            "stdout": stdout_text[-1200:],
            "stderr": stderr_text[-1200:],
            "retry_guidance": "Verify `out_path` is writable and the R script produces a supported plot object.",
        }

    ins = inspect_bundle(bundle_out)
    aud: dict[str, Any] | None = None
    if run_audit:
        aud = audit_bundle(bundle_out)

    project_dir = bundle_out.parent
    project_indexed = False
    if update_project_index:
        sibling_bundles = list(project_dir.glob("*.gloss"))
        if len(sibling_bundles) >= 2 or (project_dir / ".gloss-project.json").is_file():
            try:
                build_project_index(project_dir, write_index=True)
                project_indexed = True
            except Exception:
                project_indexed = False

    html_out_path: str | None = None
    export_res: dict[str, Any] | None = None
    if export_html:
        target_html = (
            bundle_out.with_name(bundle_out.stem + ".gloss.html")
            if export_html is True
            else Path(str(export_html)).expanduser().resolve()
        )
        export_res = export_living_unit(
            bundle_out,
            out_html_path=target_html,
            project_dir=project_dir if project_indexed else None,
            include_project_crystals=project_indexed,
            share_mode="archive",
            claims=[],
        )
        if export_res.get("ok") and export_res.get("written"):
            html_out_path = str(target_html)

    audit_gate = str((aud or {}).get("gate_status") or "PASS")
    plain_alerts = _summarize_plain_alerts(ins, aud)
    overall_gate = "WARN" if (audit_gate == "WARN" or plain_alerts) else ("FAIL" if audit_gate == "FAIL" else "PASS")
    page_info = ins.get("page") if isinstance(ins.get("page"), dict) else {}
    resolved_engine = meta.get("engine") or page_info.get("engine")

    return {
        "ok": True,
        "gate_status": overall_gate,
        "bundle_path": str(bundle_out),
        "figure_id": bundle_out.stem,
        "capture_id": meta.get("capture_id") or ins.get("capture_id"),
        "engine": resolved_engine,
        "resolved_from": meta.get("resolved_from"),
        "html_path": html_out_path,
        "project_indexed": project_indexed,
        "audit_status": audit_gate,
        "alerts_summary": plain_alerts,
        "inspect": {
            "n_layers": len(ins.get("layers") or []),
            "n_panels": page_info.get("n_panels"),
            "tables": ins.get("tables"),
            "entities": ins.get("entities"),
            "alerts": ins.get("alerts"),
        },
        "next_actions": [
            f"Run `glt open {bundle_out}` (or `gloss_open_canvas`) to show the interactive figure to the user.",
            "Report any silent row drops or warnings in `alerts_summary` in plain scientific language without exposing internal protocol jargon.",
        ],
    }
