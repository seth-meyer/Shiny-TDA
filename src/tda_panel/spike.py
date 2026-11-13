"""Phase 4 spike report: do EHE counties (selected on counts) line up with prominence peaks (computed on rates)?

Writes reports/spike_prominence_ehe.md, CSVs under reports/spike/, and PNG maps. Needs GUDHI.

# R: the tables are dplyr summaries of the diagram parquet files; the re-smoothing/re-persisting variants have no R shortcut.
"""
from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd
from scipy.stats import spearmanr

from . import filtrations as fl
from . import persistence as ps
from . import pipeline_smooth as psm
from . import smoothing as sm
from .config import Config
from .geography import geo_dir

WINDOWS = {"pre-period 2012–2014": (3, 2014), "selection 2016–2017": (2, 2017), "latest 2022–2024": (3, 2024)}
RURAL = {"01", "05", "21", "28", "29", "40", "45"}
POP_BINS = [0, 10_000, 50_000, 250_000, np.inf]
POP_LABELS = ["< 10k", "10k–50k", "50k–250k", "≥ 250k"]


# ------------------------------------------------------------------ loading
class Geo:
    def __init__(self, cfg: Config, geo_id: str):
        self.cfg, self.geo_id, self.tag = cfg, geo_id, geo_id.replace(":", "_")
        d = geo_dir(cfg, geo_id)
        self.verts, self.edges, self.tri = (pd.read_parquet(d / f"{k}.parquet") for k in ("vertices", "edges", "triangles"))
        self.E = self.edges[["i", "j"]].to_numpy()
        self.name = dict(zip(self.verts.fips, self.verts.name))
        self.nb = [[] for _ in range(len(self.verts))]
        for i, j in self.E:
            self.nb[i].append(j)
            self.nb[j].append(i)
        self._sm: dict = {}

    def smoothed(self, sid: str, window: int) -> pd.DataFrame | None:
        key = (sid, window)
        if key not in self._sm:
            f = self.cfg.data / "derived" / "smoothed" / f"smoothed_{sid}_w{window}_{self.tag}.parquet"
            self._sm[key] = pd.read_parquet(f) if f.exists() else None
        return self._sm[key]

    def surface(self, sid: str, window: int, year: int, indicator: str = "hiv_diagnoses") -> pd.DataFrame | None:
        s = self.smoothed(sid, window)
        if s is None:
            return None
        g = s[(s.indicator == indicator) & (s.year == year)].sort_values("vertex_index").reset_index(drop=True)
        return g if len(g) == len(self.verts) else None

    def diagram(self, f: np.ndarray, status=None) -> pd.DataFrame:
        return ps.diagram_table(np.asarray(f, dtype=float), self.verts, self.edges, self.tri, status)

    def cells(self, window: int, year: int, indicator: str = "hiv_diagnoses") -> pd.DataFrame:
        c, _ = psm.build_cells(self.cfg, self.geo_id, indicator)
        return c[(c.year > year - window) & (c.year <= year)]


def count_rank_2016_17(cfg: Config, geo: Geo) -> pd.DataFrame:
    """Rank of each unit by 2016–2017 diagnoses (the EHE selection criterion). Suppressed years enter at 2.5 (bounds kept)."""
    c = geo.cells(2, 2017)
    c = c.assign(lo=c.lo.astype(float), hi=c.hi.astype(float))
    g = c.groupby("unit").agg(count_lo=("lo", "sum"), count_hi=("hi", "sum"))
    g["count_mid"] = (g.count_lo + g.count_hi) / 2
    g["count_rank_2016_17"] = g.count_mid.rank(ascending=False, method="min").astype(int)
    return g.reset_index().rename(columns={"unit": "fips"})


# ------------------------------------------------------------------ class tables
def h0_table(geo: Geo, surf: pd.DataFrame, ehe: pd.DataFrame, ranks: pd.DataFrame, window: int) -> pd.DataFrame:
    """One row per H0 class with everything needed to judge it."""
    d = geo.diagram(surf.f.to_numpy(), surf.obs_status.to_numpy() if "obs_status" in surf else None)
    h = d[(d.dim == 0) & ~d.zero_persistence].copy()
    s = surf.set_index("fips")
    cv = (s.theta_sd / s.theta_hat) if "f_sd" not in s else s.f_sd                 # sd of f (delta method for EB; posterior sd for BYM2)
    h["peak_fips"], h["col_fips"] = h.birth_fips, h.death_fips
    h["peak"], h["col"] = h.peak_fips.map(geo.name), h.col_fips.map(geo.name)
    h["prominence"] = h.persistence
    h["peak_f"] = h.birth
    h["peak_rate_per100k"] = np.exp(h.birth)
    h["peak_pop13"] = h.peak_fips.map(s["pop"]) / window                           # average annual 13+ population
    h["peak_cases_lo"], h["peak_cases_hi"] = h.peak_fips.map(s.cases_lo), h.peak_fips.map(s.cases_hi)
    h["peak_expected"] = h.peak_fips.map(s.expected_count)
    h["peak_status"], h["col_status"] = h.birth_status, h.death_status
    h["sd_peak"], h["sd_col"] = h.peak_fips.map(cv), h.col_fips.map(cv)
    h["z"] = h.prominence / np.sqrt(h.sd_peak**2 + h.sd_col.fillna(0) ** 2)        # prominence in posterior-sd units
    local = set(ehe.fips[ehe.type != "state"])
    h["ehe_county"] = h.peak_fips.isin(local)
    h["ehe_rural_state"] = h.peak_fips.str[:2].isin(RURAL)
    h = h.merge(ranks[["fips", "count_rank_2016_17"]], left_on="peak_fips", right_on="fips", how="left").drop(columns="fips")
    h["peak_is_buffer"] = h.birth_is_buffer
    h = h[~h.peak_is_buffer]
    h["rank"] = (-h.prominence).rank(method="first").astype(int)
    cols = ["rank", "class_id", "peak_fips", "peak", "col_fips", "col", "prominence", "essential", "peak_f", "peak_rate_per100k", "peak_pop13",
            "peak_cases_lo", "peak_cases_hi", "peak_expected", "peak_status", "col_status", "z", "ehe_county", "ehe_rural_state", "count_rank_2016_17"]
    return h.sort_values("rank")[cols].reset_index(drop=True)


def dominating_peak(geo: Geo, f: np.ndarray, v: int) -> int:
    """Highest vertex reachable from v without descending below v's own level (v itself if v is that vertex)."""
    rank = fl.entry_rank(f)
    seen, stack, best = {v}, [v], v
    while stack:
        x = stack.pop()
        if rank[x] < rank[best]:
            best = x
        for y in geo.nb[x]:
            if y not in seen and rank[y] <= rank[v]:
                seen.add(y)
                stack.append(y)
    return best


def finite_points(d: pd.DataFrame, dim: int = 0) -> np.ndarray:
    """Finite classes as (death, birth) points in centered coordinates, for bottleneck distances."""
    q = d[(d.dim == dim) & ~d.essential & ~d.zero_persistence]
    return np.c_[q.death - q.f_median, q.birth - q.f_median]


def bottleneck(a: pd.DataFrame, b: pd.DataFrame) -> float:
    import gudhi
    return float(gudhi.bottleneck_distance(finite_points(a), finite_points(b)))


def top_peaks(d: pd.DataFrame, k: int) -> set[str]:
    q = d[(d.dim == 0) & ~d.zero_persistence & ~d.birth_is_buffer]
    return set(q.nlargest(k, "persistence").birth_fips)


# ------------------------------------------------------------------ variants that need re-smoothing
def eb_variant(geo: Geo, window: int, year: int, mode: str) -> np.ndarray:
    """f under a counterfactual treatment of suppressed cells: 'sup1' / 'sup4' set every suppressed cell to exactly 1 / 4."""
    c = geo.cells(window, year).copy()
    val = {"sup1": 1, "sup4": 4}[mode]
    cens = c.lo.notna() & (c.lo < c.hi)
    c.loc[cens, ["lo", "hi"]] = val
    u = sm.make_units(c)
    assert list(u.ids) == list(geo.verts.fips)
    return sm.smooth_global(u).f.to_numpy()


def raw_surface(surf: pd.DataFrame) -> np.ndarray:
    """Unsmoothed log rate. Zeros make the log undefined, so f = log((y + 0.5) / n x 1e5), suppressed counts at their midpoint;
    units with no data get the pooled rate."""
    y = (surf.cases_lo.astype(float) + surf.cases_hi.astype(float)) / 2
    n = surf.pop_observed.astype(float)
    r = (y + 0.5) / n
    r = r.where(~surf.imputed & (n > 0), surf.m_pooled)
    return np.log(r.to_numpy(dtype=float) * 1e5)


# ------------------------------------------------------------------ report helpers
def md(df: pd.DataFrame, index: bool = False, floatfmt: str = ".2f") -> str:
    return df.to_markdown(index=index, floatfmt=floatfmt) + "\n"


def tmd(rows: list[dict], key: str = "window", nd: int = 2) -> str:
    """Transposed table (one column per window) with numbers formatted before transposing."""
    df = pd.DataFrame(rows).set_index(key)
    def fmt(v):
        if isinstance(v, (bool, np.bool_)):
            return "yes" if v else "no"
        if isinstance(v, (float, np.floating)):
            return "—" if not np.isfinite(v) else (f"{v:,.0f}" if float(v).is_integer() and abs(v) >= 1 else f"{v:.{nd}f}")
        return str(v)
    return df.map(fmt).T.reset_index().rename(columns={"index": ""}).to_markdown(index=False) + "\n"


def show_top(t: pd.DataFrame, k: int) -> pd.DataFrame:
    x = t.head(k).copy()
    x["cases"] = np.where(x.peak_cases_lo == x.peak_cases_hi, x.peak_cases_lo.astype("Int64").astype(str),
                          x.peak_cases_lo.astype("Int64").astype(str) + "–" + x.peak_cases_hi.astype("Int64").astype(str))
    x["z"] = np.where(x.essential, "—", x.z.map("{:.1f}".format))
    x["prominence"] = np.where(x.essential, "global max", x.prominence.map("{:.2f}".format))
    x["col"] = x.col.fillna("—")
    x["col_status"] = x.col_status.fillna("—")
    x["EHE"] = np.where(x.ehe_county, "county", np.where(x.ehe_rural_state, "rural state", ""))
    x["pop 13+"] = x.peak_pop13.round(-2).astype(int).map("{:,}".format)
    return x[["rank", "peak", "peak_fips", "prominence", "peak_rate_per100k", "cases", "pop 13+", "peak_status", "col", "col_status", "z", "EHE",
              "count_rank_2016_17"]].rename(columns={"peak_rate_per100k": "rate/100k", "peak_fips": "fips", "peak_status": "peak status",
                                                     "col_status": "col status", "count_rank_2016_17": "count rank 16–17"})


def rule_mask(t: pd.DataFrame, rule: str) -> pd.Series:
    if rule == "none":
        return pd.Series(True, index=t.index)
    if rule.startswith("pop>="):
        return t.peak_pop13 >= float(rule.split(">=")[1])
    if rule == "expected>=5":
        return t.peak_expected >= 5
    if rule == "z>=2":
        return t.z >= 2
    if rule == "peak published":
        return t.peak_status == "positive"
    raise ValueError(rule)


def rule_row(t: pd.DataFrame, label: str, ehe_local: set[str], k: int = 50) -> dict:
    top = t.nlargest(k, "prominence")
    return {"rule": label, "classes kept": len(t), f"top-{k}: EHE counties": int(top.ehe_county.sum()),
            f"top-{k}: in rural EHE states": int((top.ehe_rural_state & ~top.ehe_county).sum()),
            f"top-{k}: peak pop < 20k": int((top.peak_pop13 < 20_000).sum()), f"top-{k}: median peak pop": f"{top.peak_pop13.median():,.0f}",
            f"top-{k}: median z": float(top.z.median()), "EHE counties that are peaks": int(len(ehe_local & set(t.peak_fips))),
            "EHE counties in top 100": int(len(ehe_local & set(t.nlargest(100, "prominence").peak_fips)))}


# ------------------------------------------------------------------ maps
def maps(cfg: Config, geo: Geo, surf: pd.DataFrame, table: pd.DataFrame, ehe_local: set[str], title: str, out: Path, k: int = 50) -> None:
    import geopandas as gpd
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    g = gpd.read_file(geo_dir(cfg, geo.geo_id) / "display.geojson").merge(surf[["fips", "f", "sd_log_delta"]], on="fips")
    crs = 5070 if geo.geo_id == "national_conus" else 3310
    g = g.to_crs(crs)
    cen = g.set_index("fips").geometry.representative_point()
    fig, ax = plt.subplots(1, 2, figsize=(18, 6.2))
    g.plot(column="f", cmap="YlOrRd", linewidth=0, ax=ax[0], legend=True, legend_kwds={"shrink": 0.6, "label": "f = log smoothed rate per 100k"})
    g[g.fips.isin(ehe_local)].boundary.plot(ax=ax[0], color="#1f4e79", linewidth=0.9)
    top = table.head(k)
    pts = cen.loc[top.peak_fips]
    small = (top.peak_pop13 < 20_000).to_numpy()
    ax[0].scatter(pts.x[~small], pts.y[~small], s=28, facecolor="none", edgecolor="black", linewidth=1.1, label=f"top-{k} peak, pop ≥ 20k")
    ax[0].scatter(pts.x[small], pts.y[small], s=34, marker="x", color="black", linewidth=1.3, label=f"top-{k} peak, pop < 20k")
    ax[0].set_title(f"{title}\nsmoothed surface, top-{k} prominence peaks (EHE counties outlined in blue)", fontsize=11)
    ax[0].legend(loc="lower left", fontsize=8, frameon=False)
    g.assign(sd=g.sd_log_delta.clip(upper=1.5)).plot(column="sd", cmap="Purples", linewidth=0, ax=ax[1], legend=True,
                                                    legend_kwds={"shrink": 0.6, "label": "sd of log raw rate, 1/sqrt(expected count), capped at 1.5"})
    ax[1].set_title(f"{title}\nsmall-area noise", fontsize=11)
    for a in ax:
        a.set_axis_off()
    fig.tight_layout()
    fig.savefig(out, dpi=120)
    plt.close(fig)


# ------------------------------------------------------------------ the report
def build(cfg: Config) -> str:
    from . import ehe as ehe_mod

    ehe = ehe_mod.load_ehe(cfg.ref / "ehe_phase1.csv")
    out_dir = cfg.path("reports", "spike")
    out_dir.mkdir(parents=True, exist_ok=True)
    L: list[str] = ["# Spike report — do EHE counties line up with prominence peaks?\n",
                    "_Generated by `tda-panel spike`. Indicator: HIV diagnoses, ages 13+. Main specification: `national_conus`, global EB with "
                    "interval-censored suppression, nerve complex. Prominence = H0 persistence of the superlevel filtration of f = log smoothed rate "
                    "per 100k (log points; 0.69 = a factor of two). `z` = prominence ÷ posterior sd of f(peak) − f(col). "
                    "`count rank 16–17` = the county's rank by 2016–2017 diagnosis **count** (what EHE selected on)._\n"]
    note = cfg.path("reports", "spike_findings_note.md")
    if note.exists():                                             # hand-written findings (dated); the rest is generated
        L.append(note.read_text(encoding="utf-8").rstrip() + "\n")
    nat = Geo(cfg, "national_conus")
    ranks = count_rank_2016_17(cfg, nat)
    ehe_local = set(ehe.fips[ehe.type != "state"]) & set(nat.verts.fips)
    L.append(f"EHE local jurisdictions inside the national geography: **{len(ehe_local)}** (48 counties + DC; San Juan is outside the lower 48). "
             f"Sanity check on the selection criterion: {int((ranks[ranks.fips.isin(ehe_local)].count_rank_2016_17 <= len(ehe_local)).sum())} of them are in the "
             f"top {len(ehe_local)} counties by 2016–2017 count; their worst rank is {int(ranks[ranks.fips.isin(ehe_local)].count_rank_2016_17.max())}.\n")

    # ---------------- 1. top classes per window
    L.append("## 1. Most prominent hotspots, national\n")
    tables: dict[str, pd.DataFrame] = {}
    surfs: dict[str, pd.DataFrame] = {}
    for label, (w, y) in WINDOWS.items():
        s = nat.surface("eb_global", w, y)
        t = h0_table(nat, s, ehe, ranks, w)
        tables[label], surfs[label] = t, s
        slug = f"w{w}_{y}"
        t.head(50).to_csv(out_dir / f"top50_national_eb_global_{slug}.csv", index=False)
        t.to_csv(out_dir / f"h0_national_eb_global_{slug}.csv", index=False)
        L.append(f"### {label} — {len(t)} classes; top 20 of 50 (full list: `reports/spike/top50_national_eb_global_{slug}.csv`)\n")
        L.append(md(show_top(t, 20)))
        maps(cfg, nat, s, t, ehe_local, label, cfg.path("reports", f"spike_map_national_{slug}.png"))

    # ---------------- 2. overlap
    L.append("## 2. Overlap between EHE jurisdictions and prominence peaks\n")
    rows, not_peak_rows = [], []
    for label, t in tables.items():
        fin = t[~t.essential]
        med = fin.prominence.median()
        e = t[t.ehe_county]
        rho_peaks = spearmanr(t.count_rank_2016_17, -t.prominence.replace(np.inf, 1e9)).statistic
        allv = nat.verts[["fips"]].merge(t[["peak_fips", "prominence"]], left_on="fips", right_on="peak_fips", how="left").merge(ranks, on="fips")
        rho_all = spearmanr(allv.count_rank_2016_17, -allv.prominence.fillna(0).replace(np.inf, 1e9)).statistic
        rur = t[t.ehe_rural_state & ~t.ehe_county]
        n_rural_counties = int(nat.verts.fips.str[:2].isin(RURAL).sum())
        rows.append({"window": label, "classes": len(t), "median prominence": med, "EHE jurisdictions that are peaks": f"{len(e)} of {len(ehe_local)}",
                     "EHE peaks above median prominence": int((e.prominence > med).sum()), "EHE in top 50": int((e["rank"] <= 50).sum()),
                     "EHE in top 100": int((e["rank"] <= 100).sum()), "Spearman(count, prominence), peaks only": rho_peaks,
                     "Spearman, all counties (non-peaks = 0)": rho_all,
                     "share of top-50 peaks in the 7 rural states": float((t.head(50).ehe_rural_state).mean()),
                     "share of counties in the 7 rural states": n_rural_counties / len(nat.verts)})
        f = surfs[label].f.to_numpy()
        fips = nat.verts.fips.to_numpy()
        for fp in sorted(ehe_local - set(t.peak_fips)):
            v = int(np.where(fips == fp)[0][0])
            p = dominating_peak(nat, f, v)
            not_peak_rows.append({"window": label, "EHE county": nat.name[fp], "fips": fp, "rate/100k": float(np.exp(f[v])),
                                  "dominating peak": nat.name[fips[p]], "peak fips": fips[p], "peak rate/100k": float(np.exp(f[p])),
                                  "gap (log points)": float(f[p] - f[v]), "peak is EHE": fips[p] in ehe_local})
    L.append(tmd(rows, nd=3))
    L.append("A positive Spearman coefficient means counties with more cases are more prominent.\n")
    npk = pd.DataFrame(not_peak_rows)
    npk.to_csv(out_dir / "ehe_not_peaks.csv", index=False)
    L.append("### EHE counties that are *not* peaks\n")
    L.append("A county that is not a local maximum has no class of its own. `dominating peak` is the highest county reachable from it "
             "without going below its own level — the hotspot it is a shoulder of. (Its col and merge-tree parent need the union-find "
             "`superlevel_h0`, which is not implemented yet.)\n")
    sel = npk[npk.window == "selection 2016–2017"]
    L.append(f"Selection window: {len(sel)} EHE counties are not peaks; in {int(sel['peak is EHE'].sum())} cases the dominating peak is itself an EHE county.\n")
    L.append(md(sel.drop(columns="window")))
    L.append("All three windows: `reports/spike/ehe_not_peaks.csv`.\n")

    # ---------------- 3. California
    L.append("## 3. California (`state:06`, with buffer ring), and Los Angeles County\n")
    ca = Geo(cfg, "state:06")
    ca_ranks = count_rank_2016_17(cfg, ca)
    la_rows = []
    for label, (w, y) in WINDOWS.items():
        s = ca.surface("eb_global", w, y)
        t = h0_table(ca, s, ehe, ca_ranks, w)
        t.to_csv(out_dir / f"h0_state06_eb_global_w{w}_{y}.csv", index=False)
        L.append(f"### {label} — {len(t)} classes with a California peak\n")
        L.append(md(show_top(t, 12)))
        maps(cfg, ca, s, t, set(ehe.fips[ehe.type != "state"]) & set(ca.verts.fips), f"California, {label}", cfg.path("reports", f"spike_map_state06_w{w}_{y}.png"), k=10)
        f = s.f.to_numpy()
        fips = ca.verts.fips.to_numpy()
        v = int(np.where(fips == "06037")[0][0])
        is_peak = "06037" in set(t.peak_fips)
        cols_of = t[t.col_fips == "06037"].peak.tolist()
        dp = dominating_peak(ca, f, v)
        nat_t = tables[label]
        role = "peak" if is_peak else ("col" if cols_of else "shoulder (neither peak nor col)")
        la_rows.append({"window": label, "LA rate/100k": float(np.exp(f[v])), "rank among CA counties by rate": int((f[~ca.verts.is_buffer.to_numpy()] > f[v]).sum() + 1),
                        "role in California": role, "prominence (CA)": float(t.loc[t.peak_fips == "06037", "prominence"].replace(np.inf, np.nan).iloc[0]) if is_peak else np.nan,
                        "col for": ", ".join(cols_of) or "—", "dominating peak (CA)": ca.name[fips[dp]],
                        "national: is a peak": "06037" in set(nat_t.peak_fips),
                        "national prominence rank": int(nat_t.loc[nat_t.peak_fips == "06037", "rank"].iloc[0]) if "06037" in set(nat_t.peak_fips) else np.nan,
                        "count rank 16–17 (national)": int(ranks.loc[ranks.fips == "06037", "count_rank_2016_17"].iloc[0])})
    L.append("### Los Angeles County\n")
    L.append(tmd(la_rows))

    # ---------------- 4. sensitivity
    L.append("## 4. Sensitivity of the national diagram to the smoothing choice\n")
    L.append("Bottleneck distance between finite H0 diagrams in year-centered coordinates (log points), and overlap of the top-25 / top-50 peak sets "
             "with the main specification (global EB). `raw` = log((y + 0.5)/n), suppressed counts at 2.5.\n")
    srows = []
    diagrams: dict[tuple[str, str], pd.DataFrame] = {}
    for label, (w, y) in WINDOWS.items():
        s = surfs[label]
        base = nat.diagram(s.f.to_numpy())
        diagrams[(label, "eb_global")] = base
        variants = {"raw": raw_surface(s)}
        for sid in ("eb_local", "bym2"):
            v = nat.surface(sid, w, y)
            if v is not None:
                variants[sid] = v.f.to_numpy()
        s1 = nat.surface("eb_global", 1, y)
        variants["eb_global, single year"] = s1.f.to_numpy()
        variants["suppressed = 1"] = eb_variant(nat, w, y, "sup1")
        variants["suppressed = 4"] = eb_variant(nat, w, y, "sup4")
        for name, f in variants.items():
            d = nat.diagram(f)
            diagrams[(label, name)] = d
            srows.append({"window": label, "variant": name, "classes": int(((d.dim == 0) & ~d.zero_persistence).sum()),
                          "bottleneck to global EB": bottleneck(base, d), "max |f − f_EB| (centered)": float(np.abs((f - np.median(f)) - (s.f - s.f.median())).max()),
                          "top-25 peaks shared": len(top_peaks(base, 25) & top_peaks(d, 25)), "top-50 peaks shared": len(top_peaks(base, 50) & top_peaks(d, 50))})
        srows.append({"window": label, "variant": "suppressed = 1 vs suppressed = 4", "classes": np.nan,
                      "bottleneck to global EB": bottleneck(diagrams[(label, "suppressed = 1")], diagrams[(label, "suppressed = 4")]),
                      "max |f − f_EB| (centered)": np.nan,
                      "top-25 peaks shared": len(top_peaks(diagrams[(label, "suppressed = 1")], 25) & top_peaks(diagrams[(label, "suppressed = 4")], 25)),
                      "top-50 peaks shared": len(top_peaks(diagrams[(label, "suppressed = 1")], 50) & top_peaks(diagrams[(label, "suppressed = 4")], 50))})
    sens = pd.DataFrame(srows)
    sens.to_csv(out_dir / "sensitivity.csv", index=False)
    L.append(md(sens, floatfmt=".3f"))
    L.append("For scale: the median prominence is about " + f"{tables['selection 2016–2017'][~tables['selection 2016–2017'].essential].prominence.median():.2f}"
             " log points. The stability theorem guarantees bottleneck ≤ max |Δf|; the last column but two shows that bound.\n")

    # ---------------- 5. suppression (G0-8)
    L.append("## 5. Impact of suppression (observation status as data)\n")
    st_rows = []
    for label, t in tables.items():
        top = t.head(50)
        for who, col in (("peak", "peak_status"), ("col", "col_status")):
            vc = top[col].fillna("— (essential)").value_counts()
            st_rows.append({"window": label, "of the top-50": f"top 50: {who}", **{k: int(v) for k, v in vc.items()}})
        allc = t[~t.essential]
        st_rows.append({"window": label, "of the top-50": "ALL classes: peak", **{k: int(v) for k, v in allc.peak_status.value_counts().items()}})
        st_rows.append({"window": label, "of the top-50": "ALL classes: col", **{k: int(v) for k, v in allc.col_status.value_counts().items()}})
    stt = pd.DataFrame(st_rows).rename(columns={"of the top-50": "group"})
    num = [c for c in stt.columns if c not in ("window", "group")]
    stt[num] = stt[num].fillna(0).astype(int)
    L.append("Observation status of the peak county and of the col county, for the 50 most prominent classes and for all classes:\n")
    L.append(md(stt))
    ch_rows = []
    for label, (w, y) in WINDOWS.items():
        a, b = diagrams[(label, "suppressed = 1")], diagrams[(label, "suppressed = 4")]
        pa = a[(a.dim == 0) & ~a.essential].set_index("birth_fips")
        pb = b[(b.dim == 0) & ~b.essential].set_index("birth_fips")
        top = tables[label][~tables[label].essential].head(50).peak_fips
        both = [p for p in top if p in pa.index and p in pb.index]
        changed = [p for p in both if pa.loc[p, "death_fips"] != pb.loc[p, "death_fips"]]
        dprom = np.array([abs(pa.loc[p, "persistence"] - pb.loc[p, "persistence"]) for p in both])
        ch_rows.append({"window": label, "top-50 peaks present under both bounds": len(both), "…whose col changes": len(changed),
                        "median |Δ prominence|": float(np.median(dprom)), "max |Δ prominence|": float(dprom.max()),
                        "classes (suppressed = 1)": int(len(pa)), "classes (suppressed = 4)": int(len(pb))})
    L.append("Moving every suppressed count from its lower bound (1) to its upper bound (4):\n")
    L.append(tmd(ch_rows, nd=3))

    # ---------------- 6. noise
    L.append("## 6. Noise\n")
    nrows = []
    for label, s in surfs.items():
        nrows.append({"window": label, "counties": len(s), "expected count < 5": int((s.expected_count < 5).sum()),
                      "share": float((s.expected_count < 5).mean()), "median expected count": float(s.expected_count.median()),
                      "median sd of log raw rate": float(s.sd_log_delta.median()), "share suppressed": float((s.obs_status == "suppressed").mean()),
                      "share zero": float((s.obs_status == "zero").mean())})
    L.append(md(pd.DataFrame(nrows), floatfmt=".3f"))
    L.append("Maps (surface with peaks; noise): `reports/spike_map_national_w3_2014.png`, `…_w2_2017.png`, `…_w3_2024.png`, and `reports/spike_map_state06_*.png`.\n")

    # ---------------- 7. small counties
    L.append("## 7. Small-county spikes: what you need to decide\n")
    L.append("### 7.1 Who the top-50 peaks are, by size of the peak county\n")
    brow = []
    for label, (w, y) in WINDOWS.items():
        for sid in ("eb_global", "eb_local", "bym2"):
            s = nat.surface(sid, w, y)
            if s is None:
                continue
            t = tables[label] if sid == "eb_global" else h0_table(nat, s, ehe, ranks, w)
            if sid != "eb_global":
                t.to_csv(out_dir / f"h0_national_{sid}_w{w}_{y}.csv", index=False)
            top = t.head(50)
            b = pd.cut(top.peak_pop13, POP_BINS, labels=POP_LABELS, right=False).value_counts().reindex(POP_LABELS).fillna(0).astype(int)
            brow.append({"window": label, "smoothing": sid, "classes": len(t), **b.to_dict(), "EHE counties in top 50": int(top.ehe_county.sum()),
                         "EHE counties that are peaks": int(t.ehe_county.sum()), "median z, top 50": float(top.z.median())})
            tables[f"{label}|{sid}"] = t
    L.append(md(pd.DataFrame(brow)))

    L.append("### 7.2 The small counties in the top 25 (global EB), and whether they persist\n")
    L.append("`windows as top-50 peak` counts how many of the 15 trailing 3-year windows (ending 2010–2024) have the county among the 50 most "
             "prominent peaks. A real, stable feature (for example a correctional facility, which CDC counts at the facility's county) "
             "stays; a noise spike comes and goes.\n")
    g3 = nat.smoothed("eb_global", 3)
    g3 = g3[g3.indicator == "hiv_diagnoses"]
    top_by_year = {}
    for y in sorted(g3.year.unique()):
        s = g3[g3.year == y].sort_values("vertex_index")
        top_by_year[y] = top_peaks(nat.diagram(s.f.to_numpy()), 50)
    stay = pd.Series({f: sum(f in v for v in top_by_year.values()) for f in nat.verts.fips})
    small_rows = []
    for label, t in list(tables.items())[:3]:
        x = t.head(25)
        x = x[x.peak_pop13 < 50_000]
        for r in x.itertuples():
            small_rows.append({"window": label, "rank": r.rank, "peak": r.peak, "fips": r.peak_fips, "pop 13+": f"{r.peak_pop13:,.0f}",
                               "cases in window": f"{int(r.peak_cases_lo)}" if r.peak_cases_lo == r.peak_cases_hi else f"{int(r.peak_cases_lo)}–{int(r.peak_cases_hi)}",
                               "status": r.peak_status, "rate/100k": r.peak_rate_per100k,
                               "prominence": f"{r.prominence:.2f}" if np.isfinite(r.prominence) else "global max",
                               "z": f"{r.z:.1f}" if np.isfinite(r.z) else "—", "windows as top-50 peak (of 15)": int(stay[r.peak_fips])})
    small = pd.DataFrame(small_rows)
    small.to_csv(out_dir / "small_county_peaks.csv", index=False)
    L.append(md(small))
    pop3 = g3[g3.year == 2014].set_index("fips")["pop"] / 3
    ever = stay[stay > 0]
    binned = pd.cut(pop3.reindex(ever.index), POP_BINS, labels=POP_LABELS, right=False)
    pst = ever.groupby(binned, observed=False).agg(counties_ever_top50="size", mean_windows="mean", share_in_at_least_10=lambda s: (s >= 10).mean(),
                                                    share_in_at_most_2=lambda s: (s <= 2).mean())
    L.append("Persistence of top-50 membership by county size (counties that are ever a top-50 peak):\n")
    L.append(md(pst.reset_index().rename(columns={"index": "peak pop 13+", "pop": "peak pop 13+"}), floatfmt=".2f"))

    L.append("### 7.3 What each possible rule does (global EB unless stated)\n")
    L.append("Rules that filter classes leave the complex and the filtration untouched: they only decide which classes are reported. "
             "`local EB` and `BYM2` instead change the surface.\n")
    for label, (w, y) in WINDOWS.items():
        t = tables[label]
        rr = [rule_row(t[rule_mask(t, r)], lab, ehe_local) for r, lab in (
            ("none", "no rule (current)"), ("pop>=20000", "peak pop 13+ ≥ 20,000"), ("pop>=50000", "peak pop 13+ ≥ 50,000"),
            ("expected>=5", "peak expected count ≥ 5 in the window"), ("peak published", "peak has only published counts (no suppressed or zero year)"),
            ("z>=2", "prominence ≥ 2 posterior sd (z ≥ 2)"))]
        for sid, lab in (("eb_local", "local EB, no rule"), ("bym2", "BYM2 (Stan), no rule")):
            if f"{label}|{sid}" in tables:
                rr.append(rule_row(tables[f"{label}|{sid}"], lab, ehe_local))
        L.append(f"**{label}**\n")
        L.append(md(pd.DataFrame(rr), floatfmt=".1f"))
        pd.DataFrame(rr).to_csv(out_dir / f"rules_w{w}_{y}.csv", index=False)

    L.append("### 7.4 Zero-count peaks\n")
    zr = []
    for label, t in list(tables.items())[:3]:
        z = t[t.peak_status == "zero"]
        zr.append({"window": label, "classes whose peak is a zero-count county": len(z), "their median prominence": float(z.prominence.median()) if len(z) else np.nan,
                   "their max prominence": float(z.prominence.max()) if len(z) else np.nan, "in top 100": int((z["rank"] <= 100).sum())})
    L.append(md(pd.DataFrame(zr), floatfmt=".3f"))
    L.append("These arise because, among neighbouring zero-count counties, the one with the smallest population is shrunk least toward zero "
             "and so sits highest. They are artifacts of the estimator, not hotspots.\n")

    # ---------------- 8. caveats
    L.append("## 8. Caveats\n")
    L += ["- **Diagnoses are not incidence.** The EHE Diagnose pillar should raise diagnoses in treated areas at first; rising prominence can mean the programme is working.",
          "- **2020 is its own regime** (COVID testing disruption); the latest window here is 2022–2024, the pre-period 2012–2014.",
          "- **Regression to the mean.** EHE counties were selected on 2016–2017 counts; anything comparing that window with later ones is contaminated. Only the pre-period pairs are safe to track forward.",
          "- **Boundaries.** National results use the lower 48 with Connecticut as one supervertex; California results use a buffer ring.",
          "- **Suppression and denominators.** 35% of county-years are suppressed (treated as 1–4); 12% of denominators are Census-based fills for the smallest counties.",
          "- **Counts by residence at diagnosis** include people diagnosed in correctional facilities, attributed to the facility's county.",
          "- **BYM2** fits here are short MCMC runs (see `reports/spike/bym2_diagnostics.csv`); treat them as a robustness surface, not a final estimate.\n"]
    return "\n".join(L)
