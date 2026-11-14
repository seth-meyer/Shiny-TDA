"""Phase 5: distances between persistence diagrams (build prompt Phase 5; DECISIONS P5-r, P5-s). Needs GUDHI.

`year_year`   for one family of surfaces, the distance between the diagrams of every pair of years, for H0 and H1:
              bottleneck and 2-Wasserstein distance between the FINITE classes in centered coordinates (D6), and, for H0,
              the shift of the essential class (the global maximum) compared separately, as the build prompt requires.
`robustness`  how far the diagram moves when the complex is changed and f is not: the flag complex instead of the nerve
              (30 extra triangles nationally; only H1 can change) and the "rook" graph that drops the edges between
              counties meeting at a single point (the minimum-shared-boundary rule at threshold zero; H0 and H1 can change).

GUDHI convention: its distance functions want points above the diagonal. Ours are stored superlevel, (birth, death) with
birth >= death, so the two columns are swapped for each call. That is a reflection in the diagonal, under which these
distances are unchanged; no value is negated (signs are touched only in filtrations.py).

# R: TDA::bottleneck(D1, D2, dimension = k) and TDA::wasserstein(D1, D2, p = 2, dimension = k).
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from . import filtrations as fl
from .config import Config
from .geography import geo_dir

METRICS = ("bottleneck", "wasserstein2")


def finite_points(d: pd.DataFrame) -> np.ndarray:
    """(m, 2) centered (birth, death) of the finite, non-zero-persistence, non-buffer classes of one diagram and dimension."""
    k = d[~d.essential & ~d.zero_persistence & ~d.birth_is_buffer]
    return np.column_stack([k.birth.to_numpy() - k.f_median.to_numpy(), k.death.to_numpy() - k.f_median.to_numpy()]).reshape(-1, 2)


def essential_birth(d: pd.DataFrame) -> float:
    """Centered birth of the highest essential class (NaN if the diagram has none in this dimension)."""
    e = d[d.essential]
    return float((e.birth - e.f_median).max()) if len(e) else float("nan")


def distance(a: np.ndarray, b: np.ndarray, metric: str) -> float:
    """Distance between two diagrams given as (m, 2) arrays of (birth, death) with birth >= death."""
    import gudhi
    a, b = np.asarray(a, dtype=float).reshape(-1, 2)[:, ::-1], np.asarray(b, dtype=float).reshape(-1, 2)[:, ::-1]   # see module docstring
    if metric == "bottleneck":
        v = float(gudhi.bottleneck_distance(a, b))
        return 0.0 if v < 1e-12 else v                              # GUDHI returns a denormal (~1e-308), not 0, for identical diagrams
    if metric == "wasserstein2":
        from gudhi.wasserstein import wasserstein_distance
        return float(wasserstein_distance(a, b, order=2.0, internal_p=np.inf))    # L-infinity ground metric, as for the bottleneck
    raise ValueError(metric)


def year_year(cfg: Config, geo_id: str, smoothing_id: str, window: int) -> pd.DataFrame:
    """§5 `distances` rows of kind year_year (both orders of a pair are NOT stored: a < b only, plus the zero diagonal)."""
    tag = geo_id.replace(":", "_")
    dg = pd.read_parquet(cfg.data / "derived" / "diagrams" / f"diagrams_{tag}_{smoothing_id}_w{window}.parquet")
    rows = []
    for (ind, dim), d in dg.groupby(["indicator", "dim"], sort=True):
        by_year = {int(y): g for y, g in d.groupby("year")}
        pts = {y: finite_points(g) for y, g in by_year.items()}
        ess = {y: essential_birth(g) for y, g in by_year.items()}
        years = sorted(pts)
        for i, a in enumerate(years):
            for b in years[i:]:
                for m in METRICS:
                    rows.append((ind, int(dim), a, b, m, 0.0 if a == b else distance(pts[a], pts[b], m)))
                if dim == 0:
                    rows.append((ind, 0, a, b, "essential_shift", abs(ess[a] - ess[b])))
    out = pd.DataFrame(rows, columns=["indicator", "dim", "a", "b", "metric", "value"])
    out.insert(0, "geo_id", geo_id), out.insert(1, "smoothing_id", smoothing_id), out.insert(2, "window", window), out.insert(3, "kind", "year_year")
    out["centered"] = True
    return out


def _diagram(f: np.ndarray, edges: np.ndarray, tri: np.ndarray, core: np.ndarray) -> dict[int, np.ndarray]:
    """dim -> centered finite points, straight from GUDHI for an arbitrary complex on the same vertices."""
    from . import persistence as ps
    p = ps.lower_star_pairs(f, edges, tri)
    _, shift = fl.center(f, "median", mask=core)
    p = p[~p.essential & (p.birth > p.death) & core[p.birth_vertex.to_numpy()]]
    return {dim: np.column_stack([g.birth.to_numpy() - shift, g.death.to_numpy() - shift]).reshape(-1, 2) for dim, g in p.groupby("dim")}


def robustness(cfg: Config, geo_id: str, smoothing_id: str = "eb_global", window: int = 1, indicator: str = "hiv_diagnoses") -> pd.DataFrame:
    """Per year and dimension: bottleneck distance from the baseline (nerve) diagram to the flag-complex diagram and to the
    rook-graph diagram, with class counts. f is identical in all three; only the complex changes."""
    tag = geo_id.replace(":", "_")
    gd = geo_dir(cfg, geo_id)
    verts = pd.read_parquet(gd / "vertices.parquet").sort_values("vertex_index")
    E, T = pd.read_parquet(gd / "edges.parquet"), pd.read_parquet(gd / "triangles.parquet")
    core = ~verts.is_buffer.to_numpy(dtype=bool)
    e_all = E[["i", "j"]].to_numpy()
    e_rook = E.loc[E.contact == "line", ["i", "j"]].to_numpy()
    keep = {tuple(sorted(x)) for x in e_rook.tolist()}
    t_nerve = T.loc[T.in_nerve, ["i", "j", "k"]].to_numpy()
    t_flag = T.loc[T.in_flag, ["i", "j", "k"]].to_numpy()
    ok = [all(tuple(sorted(p)) in keep for p in ((i, j), (i, k), (j, k))) for i, j, k in t_nerve.tolist()]
    t_rook = t_nerve[np.array(ok, dtype=bool)]                       # a triangle survives only if all three of its edges do
    variants = {"flag": (e_all, t_flag), "rook": (e_rook, t_rook)}
    s = pd.read_parquet(cfg.data / "derived" / "smoothed" / f"smoothed_{smoothing_id}_w{window}_{tag}.parquet", columns=["vertex_index", "indicator", "year", "f"])
    s = s[s.indicator == indicator]
    rows = []
    for year, g in s.groupby("year", sort=True):
        f = g.sort_values("vertex_index").f.to_numpy()
        base = _diagram(f, e_all, t_nerve, core)
        for name, (e, t) in variants.items():
            alt = _diagram(f, e, t, core)
            for dim in (0, 1):
                a, b = base.get(dim, np.empty((0, 2))), alt.get(dim, np.empty((0, 2)))
                rows.append((int(year), name, dim, distance(a, b, "bottleneck"), len(a), len(b),
                             float(np.median(a[:, 0] - a[:, 1])) if len(a) else np.nan))
    out = pd.DataFrame(rows, columns=["year", "variant", "dim", "bottleneck", "n_base", "n_variant", "median_persistence_base"])
    for k, v in (("indicator", indicator), ("window", window), ("smoothing_id", smoothing_id), ("geo_id", geo_id)):
        out.insert(0, k, v)
    out.attrs.update(edges_all=len(e_all), edges_rook=len(e_rook), tri_nerve=len(t_nerve), tri_flag=len(t_flag), tri_rook=len(t_rook))
    return out


def report(cfg: Config, tables: dict[tuple, pd.DataFrame], robust: dict[str, pd.DataFrame], noise_floor: float | None) -> str:
    L = ["# Distances between diagrams and robustness to the complex\n",
         "_Generated by `tda-panel distances`. Finite classes in centered coordinates; the essential H0 class is compared separately "
         "(`essential_shift`). Bottleneck = the largest move in the best matching; 2-Wasserstein = root of the summed squared moves. "
         "Definitions: `src/tda_panel/distances.py`; decisions P5-r, P5-s._\n"]
    for (g, sid, w), d in tables.items():
        if sid != "eb_global" or w not in (1, 3):
            continue
        d = d[(d.indicator == "hiv_diagnoses") & (d.a != d.b)]
        L.append(f"## `{g}` — global EB, {w}-year window, HIV diagnoses\n")
        rows = []
        for dim in (0, 1):
            for m in METRICS:
                x = d[(d.dim == dim) & (d.metric == m)]
                adj = x[x.b - x.a == 1].value
                far = x[x.b - x.a >= 5].value
                rows.append({"dim": f"H{dim}", "metric": m, "consecutive years (median)": adj.median(), "5+ years apart (median)": far.median(),
                             "all pairs (min)": x.value.min(), "all pairs (max)": x.value.max()})
        L.append(pd.DataFrame(rows).to_markdown(index=False, floatfmt=".3f") + "\n")
        x = d[(d.dim == 0) & (d.metric == "bottleneck") & (d.b - d.a == 1)]
        covid = set(cfg["years"]["covid_regime"])
        touch = x[[bool(covid & set(range(int(b) - w, int(b) + 1))) for b in x.b]].value
        L.append(f"- H0 bottleneck between consecutive years: median {x.value.median():.3f}; steps whose windows touch 2020: "
                 + (", ".join(f"{v:.3f}" for v in touch) if len(touch) else "none") + ".")
        if noise_floor is not None and g == "national_conus" and w == 1:
            L.append(f"- Noise floor for comparison: the parametric bootstrap puts a replicate of the SAME year a median {noise_floor:.3f} "
                     "from the point estimate (H0 bottleneck). A year-to-year distance at or below that is not distinguishable from count noise.")
        L.append("")
    L.append("## Robustness to the complex (annual, global EB, HIV diagnoses)\n")
    for g, r in robust.items():
        a = r.attrs
        L.append(f"### `{g}`\n")
        L.append(f"Baseline nerve: {a['edges_all']:,} edges, {a['tri_nerve']:,} triangles. Flag complex: same edges, {a['tri_flag']:,} triangles. "
                 f"Rook graph: {a['edges_rook']:,} edges ({a['edges_all'] - a['edges_rook']} point contacts dropped), {a['tri_rook']:,} triangles.\n")
        t = r.groupby(["variant", "dim"]).agg(median_bottleneck=("bottleneck", "median"), max_bottleneck=("bottleneck", "max"),
                                              years_identical=("bottleneck", lambda v: int((v < 1e-9).sum())), years=("bottleneck", "size"),
                                              median_classes_base=("n_base", "median"), median_classes_variant=("n_variant", "median"),
                                              median_persistence=("median_persistence_base", "median")).reset_index()
        L.append(t.to_markdown(index=False, floatfmt=".3f") + "\n")
    L.append("State × state distances are not computed: only one state geography (`state:06`) exists. They become available as states are "
             "added (see `Guides/01_CONTINUANCE_MANUAL.md`).\n")
    return "\n".join(L)
