"""Backend DomainPlugin protocol and pure-stdlib scientific diagnostic math primitives."""

from __future__ import annotations

from collections import Counter, defaultdict
import math
import statistics
from typing import Any, Callable

from ..bundle import GlossBundle, parse_float, quantile_r7


def ranks(values: list[float]) -> list[float]:
    """Compute average ranks (1-based) for Spearman correlation."""
    n = len(values)
    indexed = sorted(enumerate(values), key=lambda kv: kv[1])
    out = [0.0] * n
    i = 0
    while i < n:
        j = i
        while j + 1 < n and indexed[j + 1][1] == indexed[i][1]:
            j += 1
        avg_rank = 0.5 * (i + j) + 1.0
        for k in range(i, j + 1):
            out[indexed[k][0]] = avg_rank
        i = j + 1
    return out


def pearson_corr(xs: list[float], ys: list[float]) -> float | None:
    n = min(len(xs), len(ys))
    if n < 3:
        return None
    mx = sum(xs[:n]) / n
    my = sum(ys[:n]) / n
    num = 0.0
    dx2 = 0.0
    dy2 = 0.0
    for i in range(n):
        dx = xs[i] - mx
        dy = ys[i] - my
        num += dx * dy
        dx2 += dx * dx
        dy2 += dy * dy
    denom = math.sqrt(dx2 * dy2)
    if denom <= 1e-12:
        return None
    return max(-1.0, min(1.0, num / denom))


def spearman_corr(xs: list[float], ys: list[float]) -> float | None:
    n = min(len(xs), len(ys))
    if n < 3:
        return None
    return pearson_corr(ranks(xs[:n]), ranks(ys[:n]))


def ols_fit(xs: list[float], ys: list[float]) -> dict[str, Any] | None:
    """Simple ordinary least squares y = intercept + slope * x with R^2 and residuals."""
    n = min(len(xs), len(ys))
    if n < 3:
        return None
    x = xs[:n]
    y = ys[:n]
    mx = sum(x) / n
    my = sum(y) / n
    sxx = sum((xi - mx) ** 2 for xi in x)
    syy = sum((yi - my) ** 2 for yi in y)
    if sxx <= 1e-15:
        return None
    sxy = sum((x[i] - mx) * (y[i] - my) for i in range(n))
    slope = sxy / sxx
    intercept = my - slope * mx
    preds = [intercept + slope * xi for xi in x]
    resids = [y[i] - preds[i] for i in range(n)]
    sse = sum(r * r for r in resids)
    r2 = max(0.0, 1.0 - (sse / syy)) if syy > 1e-15 else 0.0
    return {
        "n": n,
        "slope": slope,
        "intercept": intercept,
        "r2": r2,
        "sse": sse,
        "rmse": math.sqrt(sse / n),
        "residuals": resids,
        "predictions": preds,
    }


def theil_sen_fit(xs: list[float], ys: list[float]) -> dict[str, Any] | None:
    """Outlier-resistant Theil-Sen median slope & intercept estimator (29.3% breakdown point)."""
    n = min(len(xs), len(ys))
    if n < 3:
        return None
    x = xs[:n]
    y = ys[:n]
    slopes: list[float] = []
    # Bound pairwise checks for large N deterministically
    step = max(1, n // 120)
    idxs = list(range(0, n, step))
    m = len(idxs)
    for a in range(m):
        ia = idxs[a]
        for b in range(a + 1, m):
            ib = idxs[b]
            dx = x[ib] - x[ia]
            if abs(dx) > 1e-9:
                slopes.append((y[ib] - y[ia]) / dx)
    if not slopes:
        return None
    slopes.sort()
    slope = quantile_r7(slopes, 0.5)
    intercepts = sorted(y[i] - slope * x[i] for i in range(n))
    intercept = quantile_r7(intercepts, 0.5)
    preds = [intercept + slope * x[i] for i in range(n)]
    resids = [y[i] - preds[i] for i in range(n)]
    return {
        "n": n,
        "slope": slope,
        "intercept": intercept,
        "residuals": resids,
        "predictions": preds,
    }


def robust_mad(values: list[float]) -> tuple[float, float]:
    """Return (median, scaled_mad = 1.4826 * MAD) for robust outlier detection."""
    if not values:
        return 0.0, 0.0
    s = sorted(values)
    med = quantile_r7(s, 0.5)
    abs_dev = sorted(abs(v - med) for v in s)
    mad = quantile_r7(abs_dev, 0.5)
    return med, 1.4826 * mad


def normalized_shannon_entropy(probs: list[float]) -> float | None:
    """Return H / log(K) in [0, 1] for a K-category probability vector (K >= 2)."""
    clean = [p for p in probs if math.isfinite(p) and p >= 0.0]
    k = len(clean)
    if k < 2:
        return None
    total = sum(clean)
    if total <= 1e-12:
        return None
    h = 0.0
    for p in clean:
        q = p / total
        if q > 1e-15:
            h -= q * math.log(q)
    return max(0.0, min(1.0, h / math.log(k)))


def build_spatial_knn(
    xs: list[float],
    ys: list[float],
    k: int = 6,
    max_points: int = 12000,
) -> tuple[list[int], list[list[int]]]:
    """Fast O(N) average-case 2D spatial KNN using a uniform grid hash (pure stdlib).

    When N > max_points, deterministically subsamples evenly across index order so
    spatial diagnostics stay < 80 ms even on 80k-bin Visium HD slides.
    Returns (sampled_indices, neighbor_pos_lists) where neighbor_pos_lists[i] holds
    indices into sampled_indices (0..len(sampled_indices)-1).
    """
    n_all = min(len(xs), len(ys))
    if n_all < 4:
        return list(range(n_all)), [[] for _ in range(n_all)]

    if n_all > max_points:
        step = n_all / max_points
        sel_idx = [int(i * step) for i in range(max_points)]
    else:
        sel_idx = list(range(n_all))

    n = len(sel_idx)
    sx = [xs[i] for i in sel_idx]
    sy = [ys[i] for i in sel_idx]
    min_x, max_x = min(sx), max(sx)
    min_y, max_y = min(sy), max(sy)
    span_x = max(max_x - min_x, 1e-9)
    span_y = max(max_y - min_y, 1e-9)

    area = span_x * span_y
    target_per_cell = max(8.0, float(k) * 2.0)
    cell_size = math.sqrt(area * target_per_cell / max(n, 1))
    cell_size = max(cell_size, max(span_x, span_y) / 256.0, 1e-9)

    grid: dict[tuple[int, int], list[int]] = defaultdict(list)
    coords_cell: list[tuple[int, int]] = []
    for pos in range(n):
        gx = int((sx[pos] - min_x) / cell_size)
        gy = int((sy[pos] - min_y) / cell_size)
        coords_cell.append((gx, gy))
        grid[(gx, gy)].append(pos)

    eff_k = min(k, n - 1)
    neighbors: list[list[int]] = []
    for pos in range(n):
        gx, gy = coords_cell[pos]
        px, py = sx[pos], sy[pos]
        cands: list[int] = []
        radius = 1
        while len(cands) < eff_k + 1 and radius <= 8:
            cands = []
            for dx in range(-radius, radius + 1):
                for dy in range(-radius, radius + 1):
                    bucket = grid.get((gx + dx, gy + dy))
                    if bucket:
                        cands.extend(bucket)
            radius += 1
        if len(cands) < eff_k + 1:
            cands = list(range(n))
        dists: list[tuple[float, int]] = []
        for other in cands:
            if other == pos:
                continue
            dx = sx[other] - px
            dy = sy[other] - py
            dists.append((dx * dx + dy * dy, other))
        dists.sort(key=lambda pair: pair[0])
        neighbors.append([idx for _, idx in dists[:eff_k]])

    return sel_idx, neighbors


def compute_morans_i(values: list[float], neighbors: list[list[int]]) -> float | None:
    """Compute global Moran's I spatial autocorrelation over an unweighted KNN neighbor list."""
    n = min(len(values), len(neighbors))
    if n < 5:
        return None
    mean_v = sum(values[:n]) / n
    devs = [values[i] - mean_v for i in range(n)]
    denom = sum(d * d for d in devs)
    if denom <= 1e-12:
        return None
    w_sum = 0.0
    num = 0.0
    for i in range(n):
        nbrs = neighbors[i]
        if not nbrs:
            continue
        di = devs[i]
        for j in nbrs:
            if 0 <= j < n:
                num += di * devs[j]
                w_sum += 1.0
    if w_sum <= 0.0:
        return None
    return (n / w_sum) * (num / denom)


def safe_numeric_column(bundle: GlossBundle, table_id: str, column: str) -> list[float | None]:
    """Read a column via fast columnar projection if available, returning parsed floats/None."""
    cols_map = bundle.load_columns(table_id, [column])
    if not cols_map or column not in cols_map:
        return []
    return [parse_float(v) for v in cols_map[column]]


def safe_string_column(bundle: GlossBundle, table_id: str, column: str) -> list[str]:
    cols_map = bundle.load_columns(table_id, [column])
    if not cols_map or column not in cols_map:
        return []
    return [("" if v is None else str(v)).strip() for v in cols_map[column]]


def find_first_column(cols: list[str], candidates: list[str]) -> str | None:
    lower_map = {c.lower(): c for c in cols}
    for cand in candidates:
        hit = lower_map.get(cand.lower())
        if hit:
            return hit
    return None


def fitch_parsimony_steps(
    nodes: list[dict[str, Any]],
    tip_states: dict[str, str],
    root_node_id: str | None = None,
) -> tuple[int, dict[str, set[str]]]:
    """Compute Fitch parsimony minimum state transitions across a tree's internal nodes.

    Returns (total_steps, state_to_origin_node_ids_estimate).
    """
    by_id = {str(nd.get("node_id")): nd for nd in nodes if nd.get("node_id") is not None}
    if not by_id:
        return 0, {}
    if not root_node_id or root_node_id not in by_id:
        all_children: set[str] = set()
        for nd in by_id.values():
            for ch in nd.get("children") or []:
                all_children.add(str(ch))
        roots = [nid for nid in by_id if nid not in all_children]
        root_node_id = roots[0] if roots else next(iter(by_id.keys()))

    memo_sets: dict[str, set[str]] = {}
    steps = 0
    visiting: set[str] = set()

    def _dfs(nid: str) -> set[str]:
        nonlocal steps
        if nid in memo_sets:
            return memo_sets[nid]
        if nid in visiting:
            return set()
        visiting.add(nid)
        nd = by_id.get(nid)
        if not nd:
            visiting.discard(nid)
            return set()
        children = [str(c) for c in (nd.get("children") or []) if str(c) in by_id]
        if not children or nd.get("is_leaf"):
            lbl = str(nd.get("label") or "").strip()
            if not lbl and nd.get("member_labels"):
                lbl = str(nd["member_labels"][0]).strip()
            st = tip_states.get(lbl)
            res = {st} if st else set()
            memo_sets[nid] = res
            visiting.discard(nid)
            return res

        child_sets = [_dfs(ch) for ch in children]
        non_empty = [s for s in child_sets if s]
        if not non_empty:
            res = set()
        else:
            inter = set(non_empty[0])
            for s in non_empty[1:]:
                inter &= s
            if inter:
                res = inter
            else:
                steps += 1
                res = set().union(*non_empty)
        memo_sets[nid] = res
        visiting.discard(nid)
        return res

    _dfs(str(root_node_id))

    # Collect maximal pure clades per state (nodes whose entire measured tips share state s)
    pure_clades: dict[str, set[str]] = defaultdict(set)
    for nid, nd in by_id.items():
        mems = [str(m).strip() for m in (nd.get("member_labels") or []) if str(m).strip()]
        sts = {tip_states[m] for m in mems if m in tip_states}
        if len(sts) == 1:
            st = next(iter(sts))
            pid = str(nd.get("parent_id") or "")
            pnd = by_id.get(pid)
            parent_pure = False
            if pnd:
                pmems = [str(m).strip() for m in (pnd.get("member_labels") or []) if str(m).strip()]
                psts = {tip_states[m] for m in pmems if m in tip_states}
                parent_pure = len(psts) == 1 and next(iter(psts)) == st
            if not parent_pure:
                pure_clades[st].add(nid)

    return steps, dict(pure_clades)


class DomainPlugin:
    """Base protocol for deterministic backend domain plugins in `gloss-tools`."""

    plugin_id: str = "base"
    display_name: str = "Base Plugin"
    version: str = "1.0.0"
    skill_name: str | None = None
    description: str = ""

    def detect(self, bundle: GlossBundle) -> dict[str, Any] | None:
        return None

    def compute_metrics(self, bundle: GlossBundle, match: dict[str, Any] | None = None) -> dict[str, Any]:
        return {}

    def diagnose(
        self,
        bundle: GlossBundle,
        workspace: dict[str, Any] | None = None,
        match: dict[str, Any] | None = None,
    ) -> list[dict[str, Any]]:
        return []

    def diff_generations(
        self,
        parent: GlossBundle,
        child: GlossBundle,
    ) -> dict[str, Any]:
        p_match = self.detect(parent)
        c_match = self.detect(child)
        p_metrics = self.compute_metrics(parent, p_match) if p_match else {}
        c_metrics = self.compute_metrics(child, c_match) if c_match else {}
        p_diags = self.diagnose(parent, None, p_match) if p_match else []
        c_diags = self.diagnose(child, None, c_match) if c_match else []

        p_codes = {str(d.get("code")) for d in p_diags if d.get("code")}
        c_codes = {str(d.get("code")) for d in c_diags if d.get("code")}

        metric_deltas: dict[str, dict[str, Any]] = {}
        for k in sorted(set(p_metrics.keys()) | set(c_metrics.keys())):
            pv = p_metrics.get(k)
            cv = c_metrics.get(k)
            entry: dict[str, Any] = {"parent": pv, "child": cv}
            if isinstance(pv, (int, float)) and isinstance(cv, (int, float)) and math.isfinite(pv) and math.isfinite(cv):
                entry["delta"] = round(float(cv) - float(pv), 6)
            metric_deltas[k] = entry

        return {
            "plugin_id": self.plugin_id,
            "parent_active": bool(p_match),
            "child_active": bool(c_match),
            "metric_deltas": metric_deltas,
            "resolved_codes": sorted(p_codes - c_codes),
            "remaining_codes": sorted(p_codes & c_codes),
            "new_codes": sorted(c_codes - p_codes),
            "parent_findings": p_diags,
            "child_findings": c_diags,
        }

    def evaluate_claim_hook(
        self,
        bundle: GlossBundle,
        table_id: str,
        cols: list[str],
        rows: list[dict[str, str]],
        claim: dict[str, Any],
    ) -> dict[str, Any] | None:
        """Optional hook overriding/scoping Gate C claim evaluation (e.g., isTip or survival n.risk)."""
        return None

    def check_hypothesis(
        self,
        bundle: GlossBundle,
        check_spec: dict[str, Any],
    ) -> dict[str, Any] | None:
        """Optional hook handling domain-specific deterministic hypothesis checks in `workspace.py`."""
        return None

    def operators(self) -> dict[str, Callable[[GlossBundle, dict[str, Any]], dict[str, Any]]]:
        return {}


def summary_stats(vals: list[float]) -> dict[str, float]:
    if not vals:
        return {"n": 0}
    s = sorted(vals)
    return {
        "n": len(s),
        "mean": round(statistics.fmean(s), 6),
        "median": round(quantile_r7(s, 0.5), 6),
        "sd": round(statistics.stdev(s), 6) if len(s) >= 2 else 0.0,
        "min": round(s[0], 6),
        "max": round(s[-1], 6),
    }


def make_finding(
    *,
    plugin_id: str,
    code: str,
    severity: str,
    summary: str,
    affected_entities: list[str] | None = None,
    observed_metrics: dict[str, Any] | None = None,
    action_code: str,
    suggested_methods: list[str],
    required_disclosure: str | None = None,
    target_selector: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Create a normalized, machine-actionable DiagnosticFinding for FeedbackPackets."""
    rec: dict[str, Any] = {
        "plugin_id": plugin_id,
        "code": code,
        "severity": severity,
        "summary": summary,
        "affected_entities": list(affected_entities or [])[:50],
        "n_affected": len(affected_entities or []),
        "observed_metrics": dict(observed_metrics or {}),
        "recommended_refinement": {
            "action_code": action_code,
            "suggested_methods": list(suggested_methods),
        },
    }
    if required_disclosure:
        rec["recommended_refinement"]["required_disclosure"] = required_disclosure
    if target_selector:
        rec["target_selector"] = dict(target_selector)
    return rec


def counter_fraction(items: list[str]) -> tuple[str | None, int, float]:
    if not items:
        return None, 0, 0.0
    cnt = Counter(items)
    top_val, top_n = cnt.most_common(1)[0]
    return top_val, top_n, top_n / len(items)
