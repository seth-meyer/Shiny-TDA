"""Derived artifacts, loaded once and cached. The app computes nothing heavy: every table here is a
filter / join of a parquet file under Data/derived/ (ground rule 6). No GUDHI import anywhere in app/.

# R: think of `Store` as a list of memoised readers -- memoise::memoise(function(geo, sid, w) arrow::read_parquet(...)).

Every file is read through `data_access.DataStore` (`Store.data`): the local Data/ folder by default, or the pinned
remote data release when DATA_MODE=remote (docs/DEPLOYMENT.md). The paths and the analysis are the same either way.
"""
from __future__ import annotations

import io
from dataclasses import dataclass
from pathlib import Path

import numpy as np
import pandas as pd

import data_access
from tda_panel import config as cfg_mod
from tda_panel import ehe as ehe_mod

# The data release this version of the app reads in remote mode (data_release.json, scripts/data_release.py).
# A new release gets a new name and is pinned here; DATA_RELEASE overrides it for testing.
DATA_RELEASE = "v1.0.0"


def _app_version() -> str:
    """The project version from pyproject.toml (one source), shown beside the data release.
    # R: desc::desc_get_version()"""
    try:
        import tomllib
        return tomllib.loads((Path(__file__).resolve().parents[1] / "pyproject.toml").read_text())["project"]["version"]
    except Exception:
        return "unknown"


APP_VERSION = _app_version()

STATUSES = ["positive", "zero", "suppressed", "not_available"]
PEAK_RULES = {"none": "none", "pop13_ge_20000": "peak 13+ pop ≥ 20,000", "pop13_ge_50000": "peak 13+ pop ≥ 50,000",
              "expected_ge_5": "peak expected count ≥ 5"}
SMOOTH_LABELS = {"eb_global": "EB, global prior", "eb_local": "EB, local prior", "bym2": "BYM2 (Stan, 3 windows, robustness only)"}
INDICATOR_LABELS = {"hiv_diagnoses": "HIV diagnoses", "hiv_prevalence": "HIV prevalence"}
# State FIPS -> USPS abbreviation (ANSI standard codes), for display names only: "Lincoln County" occurs in 23 states.
USPS = dict(zip("01 02 04 05 06 08 09 10 11 12 13 15 16 17 18 19 20 21 22 23 24 25 26 27 28 29 30 31 32 33 34 35 36 37 38 39 40 41 42 "
                "44 45 46 47 48 49 50 51 53 54 55 56 72".split(),
                "AL AK AZ AR CA CO CT DE DC FL GA HI ID IL IN IA KS KY LA ME MD MA MI MN MS MO MT NE NV NH NJ NM NY NC ND OH OK OR PA "
                "RI SC SD TN TX UT VT VA WA WV WI WY PR".split()))
STATE_NAMES = dict(zip(USPS, (
    "Alabama|Alaska|Arizona|Arkansas|California|Colorado|Connecticut|Delaware|District of Columbia|Florida|Georgia|Hawaii|Idaho|"
    "Illinois|Indiana|Iowa|Kansas|Kentucky|Louisiana|Maine|Maryland|Massachusetts|Michigan|Minnesota|Mississippi|Missouri|Montana|"
    "Nebraska|Nevada|New Hampshire|New Jersey|New Mexico|New York|North Carolina|North Dakota|Ohio|Oklahoma|Oregon|Pennsylvania|"
    "Rhode Island|South Carolina|South Dakota|Tennessee|Texas|Utah|Vermont|Virginia|Washington|West Virginia|Wisconsin|Wyoming|"
    "Puerto Rico").split("|")))
assert len(STATE_NAMES) == len(USPS) and STATE_NAMES["48"] == "Texas"        # zip() truncates silently; this catches a slip

# A clipped geography is a parent geography restricted to one state's own (non-buffer) counties: "national_conus@48".
# It exists only in the app (no folder on disk); the Basins tab uses it to show the stored national basins state by state.
CLIP = "@"


def clip_id(state_fips: str, parent: str = "national_conus") -> str:
    return f"{parent}{CLIP}{state_fips}"


def split_clip(geo_id: str) -> tuple[str, str | None]:
    """'national_conus@48' -> ('national_conus', '48'); any other id -> (id, None)."""
    parent, sep, st = geo_id.partition(CLIP)
    return (parent, st) if sep else (geo_id, None)


def tag(geo_id: str) -> str:
    return geo_id.replace(":", "_")


def window_label(window: int, year: int) -> str:
    """Trailing windows are labelled by their last year (P2-e)."""
    return str(year) if window == 1 else f"{year - window + 1}–{year}"


def rule_mask(df: pd.DataFrame, rule: str, pop_col: str = "peak_pop13", exp_col: str = "peak_expected") -> pd.Series:
    """G4-a display toggles. A rule hides rows; it never changes the complex or the stored diagram.
    # R: dplyr::filter(df, peak_pop13 >= 20000) etc., returned as a logical vector instead."""
    if rule == "none":
        return pd.Series(True, index=df.index)
    if rule == "pop13_ge_20000":
        return df[pop_col] >= 20_000
    if rule == "pop13_ge_50000":
        return df[pop_col] >= 50_000
    if rule == "expected_ge_5":
        return df[exp_col] >= 5
    raise ValueError(rule)


def filter_classes(classes: pd.DataFrame, rule: str = "none", min_persistence: float = 0.0) -> pd.DataFrame:
    """Peak rule (H0 only: an H1 class has no peak) and persistence threshold. Essential classes (persistence = inf) always pass
    the threshold."""
    keep = classes.persistence >= min_persistence
    h0 = classes.dim == 0
    keep &= ~h0 | rule_mask(classes, rule)
    out = classes[keep].copy()
    out["rank"] = (-out.persistence).rank(method="first").astype(int)
    return out.sort_values("rank").reset_index(drop=True)


def class_at_peak(classes: pd.DataFrame | None, fips: str) -> str | None:
    """class_id of the H0 class whose peak is this county, among the classes on display; None if the county is not a peak."""
    if classes is None or classes.empty:
        return None
    hit = classes.class_id[(classes.dim == 0) & (classes.peak_fips == fips)]
    return None if hit.empty else str(hit.iloc[0])


def highlight_fips(row) -> tuple[list[str], list[str]]:
    """(solid, dashed) counties to outline for a selected class.
    H0: solid = peak, dashed = col (lower-f endpoint of the death edge; none for the essential class).
    H1: solid = the edge that creates the loop (birth simplex), dashed = the triangle that fills it (death simplex)."""
    if int(row.dim) == 0:
        return [row.peak_fips], ([] if row.essential or pd.isna(row.col_fips) else [row.col_fips])
    return list(row.birth_simplex), list(row.death_simplex)


def class_table(classes: pd.DataFrame) -> pd.DataFrame:
    """Prominence table, one row per class in the same order as `classes` (so a row number is a position in `classes`).
    # R: dplyr::transmute(classes, `#` = rank, Peak = peak, Prominence = round(persistence, 3), ...)"""
    c = classes
    h0 = bool((c.dim == 0).all())
    return pd.DataFrame({
        "#": c["rank"].to_numpy(),
        "Peak" if h0 else "Born at": c.peak.to_numpy(),
        "Prominence": np.where(c.essential, "∞", c.persistence.round(3).astype(str)),
        "z": np.where(c.essential | c.z.isna(), "—", c.z.round(1).astype(str)),
        "Birth f": c.birth.round(3).to_numpy(),
        "Rate /100k": c.peak_rate_per100k.round(1).to_numpy(),
        "Peak status": c.peak_status.astype(str).to_numpy(),
        "Col" if h0 else "Dies at": c.col.fillna("—").to_numpy(),
        "Col status": c.col_status.astype("object").where(c.col_status.notna(), "—").astype(str).to_numpy(),
        "13+ pop": c.peak_pop13.round().astype("Int64").to_numpy(),
        "Expected": c.peak_expected.round(1).to_numpy(),
        "EHE": np.where(c.ehe_county, "county", np.where(c.ehe_rural_state, "rural state", "")),
    })


def geo_label(geo_id: str) -> str:
    """Display name of a geography id: 'national_conus' or 'state:<2-digit FIPS>'."""
    if geo_id == "national_conus":
        return "National (CONUS, CT as one vertex)"
    if geo_id == "state:11":
        return "DC: one county (quasi-state) + out-of-state buffer"          # S-c
    if geo_id.startswith("state:"):
        return f"{USPS.get(geo_id[6:], geo_id[6:])}: state + out-of-state buffer"
    parent, st = split_clip(geo_id)
    if st is not None:
        return f"{USPS.get(st, st)}: {geo_label(parent)}, clipped to the state"
    return geo_id


def distance_matrix(d: pd.DataFrame, dim: int, metric: str) -> pd.DataFrame:
    """Symmetric year x year matrix from the stored upper triangle."""
    x = d[(d.dim == dim) & (d.metric == metric)]
    years = sorted(set(x.a) | set(x.b))
    m = x.pivot(index="a", columns="b", values="value").reindex(index=years, columns=years)
    return m.combine_first(m.T)


def tree_layout(classes: pd.DataFrame, tree: pd.DataFrame, top_n: int) -> pd.DataFrame:
    """Rows to draw for a merge tree: the top_n classes by persistence among `classes` (already filtered for display; H0),
    each with the nearest DISPLAYED ancestor as `shown_parent`, the level at which it merges (`death`), and an x position
    from a depth-first walk so that branches do not cross. The essential class is the root; it has no parent."""
    c = classes[classes.dim == 0].sort_values("persistence", ascending=False).head(int(top_n)).copy()
    shown = set(c.peak_fips)
    parent = dict(zip(tree.child_peak_fips, tree.parent_peak_fips))

    def up(p):
        q = parent.get(p)
        while q is not None and q not in shown:
            q = parent.get(q)
        return q

    parents = [up(p) for p in c.peak_fips]                          # a Python list: a pandas column would turn None into NaN
    c["shown_parent"] = pd.Series(parents, index=c.index, dtype=object)
    kids: dict = {}
    for p, q, lvl in zip(c.peak_fips, parents, c.death):
        kids.setdefault(q, []).append((lvl, p))
    order, stack = [], [p for _, p in sorted(kids.get(None, []), key=lambda t: -dict(zip(c.peak_fips, c.birth))[t[1]])][::-1]
    while stack:                                                   # depth-first: a child is placed right after its parent's subtree start
        p = stack.pop()
        order.append(p)
        stack += [k for _, k in sorted(kids.get(p, []))]           # lowest merge pushed first, so the highest merge is drawn nearest
    c["x"] = c.peak_fips.map({p: i for i, p in enumerate(order)})
    return c.sort_values("x").reset_index(drop=True)


def vine_summary(v: pd.DataFrame) -> pd.DataFrame:
    """One row per vine: where it starts and ends, how long it lives, typical size, and how often its pairing changes.
    # R: v |> filter(present) |> group_by(vine_id) |> summarise(years = n(), median_prominence = median(persistence[is.finite(persistence)]), ...)"""
    p = v[v.present]
    fin = p.persistence.where(np.isfinite(p.persistence))
    g = p.assign(fin=fin).groupby("vine_id", sort=False)
    out = g.agg(first_year=("year", "min"), last_year=("year", "max"), years=("year", "size"), median_prominence=("fin", "median"),
                max_prominence=("fin", "max"), peak_pop13=("peak_pop13", "median"), peak_expected=("peak_expected", "median"),
                ehe_county=("ehe_county", "max"), peak_shifts=("event", lambda e: int((e == "peak_shift").sum())),
                col_switches=("col_changed", "sum"), parent_switches=("parent_changed", "sum"), ever_essential=("essential", "max"))
    last = p.sort_values("year").groupby("vine_id").peak.last()
    out["peak"] = last.reindex(out.index)
    return out.reset_index()


def pick_vines(summary: pd.DataFrame, show: str, n: int, rule: str = "none", min_persistence: float = 0.0) -> pd.DataFrame:
    """Vines to draw. `show`: 'ehe' (every vine that ever has an EHE county as its peak) or 'top' (the n largest by median
    prominence). The peak rule is applied to the vine's median peak population / expected count; the threshold to its
    largest finite prominence (a vine that is essential in every year always passes)."""
    s = summary[rule_mask(summary, rule).to_numpy() & (summary.max_prominence.fillna(np.inf) >= min_persistence).to_numpy()]
    if show == "ehe":
        s = s[s.ehe_county.astype(bool)]
    elif show != "top":
        raise ValueError(show)
    return s.sort_values(["median_prominence", "years"], ascending=False, na_position="first").head(int(n)).reset_index(drop=True)


def vine_table(v: pd.DataFrame, vine_id: str) -> pd.DataFrame:
    r = v[v.vine_id == vine_id].sort_values("year")
    na = lambda s: s.astype(object).where(s.notna(), "—")
    return pd.DataFrame({
        "Year": r.year.to_numpy(), "Event": r.event.to_numpy(), "Peak": na(r.peak).to_numpy(),
        "Prominence": [("—" if not pr else "∞" if e else f"{x:.3f}") for pr, e, x in zip(r.present, r.essential, r.persistence)],
        "Col": na(r.col).to_numpy(), "Col status": na(r.col_status).to_numpy(), "Merges into": na(r.parent).to_numpy(),
        "Peak status": na(r.peak_status).to_numpy(), "Matched by": na(r.matched_by).to_numpy(),
        "Peak moved (steps)": [("—" if pd.isna(h) else str(int(h))) for h in r.peak_hops],
    })


ES_VIEWS = {"bounds": ("Prominence, three ways (posterior mean, suppressed = 1, suppressed = 4)", ["main", "sup1", "sup4"]),
            "sides": ("Prominence split into its two sides: f(peak) and f(col)", ["main", "f_peak", "f_col"]),
            "samples": ("Prominence in restricted samples (col published, adjacent pairs)", ["main", "colpub", "adjacent"]),
            "peak2012": ("f(peak) as the outcome: full period against 2012 onward (P5-n)", ["f_peak", "f_peak_2012", "prom_2012"])}


def es_wild_p(wild: pd.DataFrame | None, spec: str, test: str) -> float:
    """Wild cluster bootstrap p-value of a joint test ('pre' / 'post'), NaN when not computed."""
    if wild is None:
        return float("nan")
    r = wild[(wild.spec == spec) & (wild.test == test)]
    return float(r.p_wild.iloc[0]) if len(r) else float("nan")


def es_tests_table(tests: pd.DataFrame, specs: list[str], wild: pd.DataFrame | None = None) -> pd.DataFrame:
    """Joint Wald tests, one row per specification: pre-period (parallel trends) and post-period (any effect).
    'wild' columns are wild cluster bootstrap p-values of the same statistics."""
    specs = [s for s in specs if s in set(tests.spec)]                  # a view may name runs an older output file lacks
    t = tests[tests.spec.isin(specs)]
    w = t.pivot(index="spec", columns="test", values=["stat", "p_value"]).reindex(specs)
    first = t.drop_duplicates("spec").set_index("spec").reindex(specs)
    fmt_p = lambda p: "—" if pd.isna(p) else ("< 0.0001" if p < 1e-4 else f"{p:.4f}")
    return pd.DataFrame({
        "Specification": first.label.to_numpy(), "Outcome": first.outcome.to_numpy(),
        "Pre-trend F": w[("stat", "pre")].round(2).to_numpy(), "Pre-trend p": [fmt_p(p) for p in w[("p_value", "pre")]],
        "Pre-trend p (wild)": [fmt_p(es_wild_p(wild, s, "pre")) for s in specs],
        "Post F": w[("stat", "post")].round(2).to_numpy(), "Post p": [fmt_p(p) for p in w[("p_value", "post")]],
        "Post p (wild)": [fmt_p(es_wild_p(wild, s, "post")) for s in specs],
        "Pairs": first.n_pairs.to_numpy(), "Treated pairs": first.n_treated_pairs.to_numpy(),
        "Treated states": first.n_treated_clusters.to_numpy(), "Obs.": first.n_obs.to_numpy(),
    })


def basin_view(table: pd.DataFrame, rule: str = "none") -> pd.DataFrame:
    """Basins whose peak passes the display rule (G4-a), largest 13+ population first (in-state population for a clipped view)."""
    by = "pop13_in_view" if "pop13_in_view" in table else "pop13"
    return table[rule_mask(table, rule).to_numpy()].sort_values(by, ascending=False).reset_index(drop=True)


def basin_table(t: pd.DataFrame) -> pd.DataFrame:
    """Display table. A clipped view (columns *_in_view) adds the in-state part of each basin; the other columns are the
    whole basin, which can extend into other states."""
    clip = {}
    if "pop13_in_view" in t:
        clip = {"Peak in state": np.where(t.peak_in_view, "yes", "no"), "Counties in state": t.counties_in_view.to_numpy(),
                "13+ pop in state": t.pop13_in_view.round().astype("Int64").to_numpy()}
    return pd.DataFrame({
        "Basin peak": t.peak_name.to_numpy(), **clip,
        "Counties": t.counties.to_numpy(), "13+ pop": t.pop13.round().astype("Int64").to_numpy(),
        "% pop in EHE counties": (100 * t.share_pop_ehe_county).round(1).to_numpy(),
        "% pop in any EHE area": (100 * t.share_pop_ehe_any).round(1).to_numpy(),
        "Peak f": t.peak_f.round(3).to_numpy(),
        "Prominence": np.where(t.essential, "∞", t.prominence.round(3).astype(str)),
        "Peak status": t.peak_status.astype(str).to_numpy(), "Peak 13+ pop": t.peak_pop13.round().astype("Int64").to_numpy(),
        "Peak expected": t.peak_expected.round(1).to_numpy(), "Suppressed counties": t.suppressed_counties.to_numpy(),
    })


@dataclass
class Geo:
    geo_id: str
    verts: pd.DataFrame            # vertex order, with EHE flags
    geojson: dict                  # display polygons, feature id = fips
    fips: list[str]                # vertex order
    names: dict[str, str]          # fips -> "Lincoln County, TN"
    lonlat: dict[str, tuple[float, float]]   # fips -> interior point, for peak markers
    rings: dict[str, list[tuple[list[float], list[float]]]]   # fips -> exterior rings (lon, lat), for outlines
    edges: np.ndarray              # (m, 2) vertex indices


def _rings(geojson: dict) -> dict:
    out = {}
    for ft in geojson["features"]:
        g = ft["geometry"]
        polys = [g["coordinates"]] if g["type"] == "Polygon" else g["coordinates"]
        out[ft["properties"]["fips"]] = [([p[0] for p in poly[0]], [p[1] for p in poly[0]]) for poly in polys]
    return out


class Store:
    def __init__(self, cfg: cfg_mod.Config | None = None):
        self.cfg = cfg or cfg_mod.load()
        self.data = data_access.DataStore(self.cfg.data, "shiny-tda", DATA_RELEASE)   # local Data/ or the remote release
        self.derived: Path = self.cfg.data / "derived"
        self.ehe = ehe_mod.load_ehe(io.BytesIO(self.data.read_bytes(self.cfg.ref / "ehe_phase1.csv")))
        self.geo_ids = [g for g in self.cfg["geographies"] if isinstance(self.cfg["geographies"][g], dict)
                        and self.data.exists(self.derived / "geo" / tag(g) / "vertices.parquet")]
        self.snapshots = [tuple(s) for s in self.cfg["basins"]["snapshots"]]          # (window, last year)
        self.covid_years = set(self.cfg["years"]["covid_regime"])
        self._c: dict = {}
        self.stale: set[tuple[str, str, int]] = set()      # (geo, smoothing, window) files on disk that no longer match the geography

    def _memo(self, key, fn):
        if key not in self._c:
            self._c[key] = fn()
        return self._c[key]

    # ---- geography -------------------------------------------------------------------------------------------------
    def geo(self, geo_id: str) -> Geo:
        parent, st = split_clip(geo_id)
        if st is not None:
            return self._memo(("geo", geo_id), lambda: clip_geo(self.geo(parent), st))

        def load():
            d = self.derived / "geo" / tag(geo_id)
            verts = ehe_mod.add_flags(self.data.read_parquet(d / "vertices.parquet").sort_values("vertex_index").reset_index(drop=True), self.ehe)
            gj = self.data.read_json(d / "display.geojson")
            for ft in gj["features"]:
                ft["id"] = ft["properties"]["fips"]
            edges = self.data.read_parquet(d / "edges.parquet")[["i", "j"]].to_numpy()
            verts["name"] = [n if sv else f"{n}, {USPS.get(st, st)}" for n, st, sv in zip(verts.name, verts.state_fips, verts.is_supervertex)]
            return Geo(geo_id, verts, gj, verts.fips.tolist(), dict(zip(verts.fips, verts.name)),
                       {f: (float(x), float(y)) for f, x, y in zip(verts.fips, verts.lon, verts.lat)}, _rings(gj), edges)
        return self._memo(("geo", geo_id), load)

    # ---- smoothed surfaces -----------------------------------------------------------------------------------------
    def _smoothed(self, geo_id: str, sid: str, window: int) -> pd.DataFrame | None:
        def load():
            f = self.derived / "smoothed" / f"smoothed_{sid}_w{window}_{tag(geo_id)}.parquet"
            return self.data.read_parquet(f) if self.data.exists(f) else None
        return self._memo(("sm", geo_id, sid, window), load)

    def options(self, geo_id: str) -> dict[str, dict[int, dict[str, list[int]]]]:
        """{smoothing: {window: {indicator: [years]}}} for what is actually on disk."""
        def load():
            out: dict = {}
            for f in sorted(self.data.glob(self.derived / "smoothed", f"smoothed_*_{tag(geo_id)}.parquet")):
                sid, w = f.stem[len("smoothed_"):-len(tag(geo_id)) - 1].rsplit("_w", 1)
                yi = self.data.read_parquet(f, columns=["indicator", "year", "fips"])
                if set(yi.fips) != set(self.geo(geo_id).fips):     # built on another vertex set (e.g. BYM2 before CT-a): stale, hide it
                    self.stale.add((geo_id, sid, int(w)))
                    continue
                yi = yi[["indicator", "year"]].drop_duplicates()
                out.setdefault(sid, {})[int(w)] = {k: sorted(int(y) for y in v) for k, v in yi.groupby("indicator").year}
            return out
        return self._memo(("opt", geo_id), load)

    def surface(self, geo_id: str, sid: str, window: int, year: int, indicator: str) -> pd.DataFrame | None:
        """One row per vertex, in vertex order, or None when that surface was never computed."""
        def load():
            s = self._smoothed(geo_id, sid, window)
            if s is None:
                return None
            g = self.geo(geo_id)
            x = s[(s.indicator == indicator) & (s.year == year)].sort_values("vertex_index").reset_index(drop=True)
            if len(x) != len(g.verts):
                return None
            assert (x.fips.to_numpy() == g.verts.fips.to_numpy()).all()
            out = x[["vertex_index", "fips", "f", "theta_hat", "cases_lo", "cases_hi", "censored", "imputed", "obs_status",
                     "expected_count", "sd_log_delta", "is_buffer", "is_supervertex"]].copy()
            out["name"] = g.verts.name.to_numpy()
            out["rate_per100k"] = x.theta_hat * 1e5
            out["pop13"] = x["pop"] / window                                   # average annual 13+ population over the window
            out["sd_f"] = x.f_sd if "f_sd" in x else x.theta_sd / x.theta_hat  # BYM2: posterior sd of f; EB: delta method
            out["ehe_county"], out["ehe_rural_state"] = g.verts.ehe_county.to_numpy(), g.verts.ehe_rural_state.to_numpy()
            return out
        return self._memo(("surf", geo_id, sid, window, year, indicator), load)

    # ---- persistence classes ---------------------------------------------------------------------------------------
    def _diagrams(self, geo_id: str, sid: str, window: int) -> pd.DataFrame | None:
        def load():
            f = self.derived / "diagrams" / f"diagrams_{tag(geo_id)}_{sid}_w{window}.parquet"
            return self.data.read_parquet(f) if self.data.exists(f) else None
        return self._memo(("dg", geo_id, sid, window), load)

    def classes(self, geo_id: str, sid: str, window: int, year: int, indicator: str, dim: int) -> pd.DataFrame | None:
        """Stored classes of one diagram, joined to what is needed to judge them. Storage is superlevel:
        birth >= death, persistence = birth - death >= 0 (CLAUDE.md section 5); no sign is touched here.
        None when no diagram is stored (BYM2 surfaces have none)."""
        def load():
            d, surf = self._diagrams(geo_id, sid, window), self.surface(geo_id, sid, window, year, indicator)
            if d is None or surf is None:
                return None
            g = self.geo(geo_id)
            h = d[(d.year == year) & (d.indicator == indicator) & (d.dim == dim) & ~d.zero_persistence & ~d.birth_is_buffer].copy()
            s = surf.set_index("fips")
            h["peak_fips"], h["col_fips"] = h.birth_fips, h.death_fips
            h["peak"], h["col"] = h.peak_fips.map(g.names), h.col_fips.map(g.names)
            h["birth_c"], h["death_c"] = h.birth - h.f_median, h.death - h.f_median     # year-centered values (D6)
            h["peak_rate_per100k"] = np.exp(h.birth)
            num = lambda col, by="peak_fips": h[by].map(s[col]).astype(float)   # astype: .map on an empty Series is str-typed (e.g. an empty H1 diagram)
            h["peak_pop13"], h["peak_expected"] = num("pop13"), num("expected_count")
            h["peak_cases_lo"], h["peak_cases_hi"] = num("cases_lo"), num("cases_hi")
            h["peak_status"], h["col_status"] = h.birth_status, h.death_status
            if dim == 0:   # z = prominence / posterior sd of f(peak) - f(col), treating the two as independent (as in spike.h0_table)
                h["z"] = h.persistence / np.sqrt(num("sd_f") ** 2 + num("sd_f", "col_fips").fillna(0) ** 2)
            else:
                h["z"] = np.nan
            h["ehe_county"] = h.peak_fips.map(s.ehe_county).astype(bool)
            h["ehe_rural_state"] = h.peak_fips.map(s.ehe_rural_state).astype(bool)
            assert (h.persistence >= 0).all()
            cols = ["class_id", "dim", "birth", "death", "persistence", "essential", "f_median", "birth_c", "death_c", "peak_fips", "peak",
                    "col_fips", "col", "birth_simplex", "death_simplex", "peak_rate_per100k", "peak_pop13", "peak_expected",
                    "peak_cases_lo", "peak_cases_hi", "peak_status", "col_status", "z", "ehe_county", "ehe_rural_state"]
            return h[cols].reset_index(drop=True)
        return self._memo(("cls", geo_id, sid, window, year, indicator, dim), load)

    def f_median(self, geo_id: str, sid: str, window: int, year: int, indicator: str) -> float:
        """The year's median of f over the geography's own counties (buffer excluded): the value the stored diagrams are
        centered by (`f_median` in the diagram table), so the map and the diagram share one zero."""
        s = self.surface(geo_id, sid, window, year, indicator)
        return float(s.f[~s.is_buffer.to_numpy(dtype=bool)].median())

    # ---- EB prior fit diagnostics -----------------------------------------------------------------------------------
    def prior_flag(self, geo_id: str, window: int, year: int, indicator: str) -> str | None:
        """A warning when the EB prior fit behind this surface hit its bound (prior variance 0: the surface is flat up to
        count noise, so its peaks and basins are tie-breaking artifacts) or did not converge; None when the fit is clean.
        # R: dplyr::filter(priors, window == w, year == y, indicator == ind, !converged | at_bound)"""
        parent, _ = split_clip(geo_id)

        def load():
            f = self.derived / "smoothed" / f"priors_w{window}_{tag(parent)}.parquet"
            return self.data.read_parquet(f) if self.data.exists(f) else None
        p = self._memo(("priors", parent, window), load)
        if p is None:
            return None
        r = p[(p.year == year) & (p.indicator == indicator)]
        if r.empty or not (r.at_bound.any() or (~r.converged).any()):
            return None
        what = "hit its bound (prior variance 0: the surface is flat up to noise; peaks and basins here are tie-breaking artifacts)" \
            if r.at_bound.any() else "did not converge (treat this surface with care)"
        return f"The EB prior fit for {geo_label(parent)}, {window_label(window, year)}, {INDICATOR_LABELS.get(indicator, indicator)} {what}."

    # ---- basins (G4-b snapshots) -----------------------------------------------------------------------------------
    def basins(self, geo_id: str, sid: str) -> tuple[pd.DataFrame, pd.DataFrame] | None:
        def load():
            d = self.derived / "basins"
            fa, ft = d / f"basin_assignment_{tag(geo_id)}_{sid}.parquet", d / f"basin_table_{tag(geo_id)}_{sid}.parquet"
            return (self.data.read_parquet(fa), self.data.read_parquet(ft)) if self.data.exists(fa) and self.data.exists(ft) else None
        return self._memo(("bas", geo_id, sid), load)

    def basin_states(self) -> dict[str, dict[str, str | None]]:
        """{state FIPS: {"own": "state:XX" if that geography is built else None, "national": clipped id if the state is in
        national_conus else None}} for every state the Basins tab can show. Alaska and Hawaii appear only once a state:02 /
        state:15 geography is built (they are not in national_conus)."""
        def load():
            out: dict = {}
            if "national_conus" in self.geo_ids:
                for st in sorted(set(self.geo("national_conus").verts.state_fips)):
                    out[st] = {"own": None, "national": clip_id(st)}
            for g in self.geo_ids:
                if g.startswith("state:"):
                    out.setdefault(g[6:], {"own": None, "national": None})["own"] = g
            return dict(sorted(out.items(), key=lambda kv: STATE_NAMES.get(kv[0], kv[0])))
        return self._memo(("basin_states",), load)

    def basin_snapshot(self, geo_id: str, sid: str, window: int, year: int) -> tuple[pd.DataFrame, pd.DataFrame] | None:
        """(assignment in vertex order with a map colour index, basin table) for one snapshot.
        A clipped id ('national_conus@48') returns the parent's snapshot restricted to the state's counties; the table keeps the
        basins that reach the state, with whole-basin columns as stored plus counties_in_view, pop13_in_view and peak_in_view.
        Nothing is recomputed: the basins are the parent's, cut at the state line (a basin can drain to a peak in another state).
        # R: dplyr::semi_join(assign, state_counties) |> count(basin_peak_fips) |> inner_join(table)"""
        parent, st = split_clip(geo_id)
        if st is not None:
            return self._memo(("snap", geo_id, sid, window, year), lambda: self._clip_snapshot(parent, geo_id, sid, window, year))

        def load():
            b = self.basins(geo_id, sid)
            if b is None:
                return None
            a, t = (x[(x.window == window) & (x.year == year)] for x in b)
            if a.empty:
                return None
            g = self.geo(geo_id)
            a = a.sort_values("vertex_index").reset_index(drop=True)
            a["name"] = g.verts.name.to_numpy()
            t = t.sort_values("pop13", ascending=False).reset_index(drop=True)
            t["peak_name"] = t.basin_peak_fips.map(g.names)
            a["colour"] = a.basin_peak_fips.map(map_colouring(a.basin_peak_fips.to_numpy(), g.edges))
            return a, t
        return self._memo(("snap", geo_id, sid, window, year), load)

    def _clip_snapshot(self, parent: str, geo_id: str, sid: str, window: int, year: int):
        s = self.basin_snapshot(parent, sid, window, year)
        if s is None:
            return None
        g = self.geo(geo_id)
        a = s[0][s[0].fips.isin(g.fips)].reset_index(drop=True)       # parent vertex order, which the clip preserves
        assert a.fips.tolist() == g.fips
        a["vertex_index"] = np.arange(len(a))                          # colours stay the parent's: neighbours still differ
        inside = a.groupby("basin_peak_fips").agg(counties_in_view=("fips", "size"), pop13_in_view=("pop13", "sum"))
        t = s[1].merge(inside, left_on="basin_peak_fips", right_index=True, how="inner")
        t["peak_in_view"] = t.basin_peak_fips.isin(g.fips)
        return a, t.sort_values("pop13_in_view", ascending=False).reset_index(drop=True)

    # ---- vineyards (Phase 5) ---------------------------------------------------------------------------------------
    def vineyard(self, geo_id: str, sid: str, window: int, indicator: str) -> pd.DataFrame | None:
        """H0 vines for one surface family, with display names. None when no vineyard is stored (BYM2, or not yet computed)."""
        def load():
            f = self.derived / "vineyards" / f"vineyards_{tag(geo_id)}_{sid}_w{window}.parquet"
            if not self.data.exists(f):
                return None
            v = self.data.read_parquet(f)
            v = v[v.indicator == indicator].reset_index(drop=True)
            n = self.geo(geo_id).names
            v["peak"], v["col"], v["parent"] = v.peak_fips.map(n), v.col_fips.map(n), v.parent_peak_fips.map(n)
            return v
        return self._memo(("vine", geo_id, sid, window, indicator), load)

    # ---- event study (written by r/event_study_fixed_pairs.R) ------------------------------------------------------
    def event_study(self, geo_id: str, window: int) -> tuple[pd.DataFrame, pd.DataFrame] | None:
        """(coefficients, joint tests) from the R script, or None when it has not been run for this geography and window.
        # R: arrow::read_parquet() of the two files the script wrote with arrow::write_parquet()."""
        def load():
            d = self.derived / "event_study"
            fc, ft = d / f"event_study_coefs_{tag(geo_id)}_w{window}.parquet", d / f"event_study_tests_{tag(geo_id)}_w{window}.parquet"
            return (self.data.read_parquet(fc), self.data.read_parquet(ft)) if self.data.exists(fc) and self.data.exists(ft) else None
        return self._memo(("es", geo_id, window), load)

    def event_study_extras(self, geo_id: str, window: int) -> dict[str, pd.DataFrame]:
        """Optional inference tables: 'wild' (wild cluster bootstrap p-values, `tda-panel wildboot`) and 'boot' (event-study
        coefficients re-estimated on each parametric-bootstrap replicate, `tda-panel bootstrap`; annual window only)."""
        def load():
            out = {}
            f = self.derived / "event_study" / f"event_study_wildboot_{tag(geo_id)}_w{window}.parquet"
            if self.data.exists(f):
                out["wild"] = self.data.read_parquet(f)
            f = self.derived / "bootstrap" / f"boot_event_study_{tag(geo_id)}_w{window}.parquet"
            if self.data.exists(f):
                out["boot"] = self.data.read_parquet(f)
            return out
        return self._memo(("es_x", geo_id, window), load)

    # ---- distances and merge trees (Phase 5) -----------------------------------------------------------------------
    def distances(self, geo_id: str, sid: str, window: int, indicator: str) -> pd.DataFrame | None:
        """Year x year distances between diagrams for one family of surfaces (a <= b only), or None if not computed."""
        def load():
            f = self.derived / "distances" / f"distances_{tag(geo_id)}_{sid}_w{window}.parquet"
            if not self.data.exists(f):
                return None
            d = self.data.read_parquet(f)
            return d[d.indicator == indicator].reset_index(drop=True)
        return self._memo(("dist", geo_id, sid, window, indicator), load)

    def robustness(self, geo_id: str) -> pd.DataFrame | None:
        def load():
            f = self.derived / "distances" / f"robustness_complex_{tag(geo_id)}.parquet"
            return self.data.read_parquet(f) if self.data.exists(f) else None
        return self._memo(("rob", geo_id), load)

    def noise_floor(self, geo_id: str, window: int) -> float | None:
        """Median H0 bottleneck distance from a parametric-bootstrap replicate to the point estimate of the same year
        (annual global-EB diagnoses surface; None where the bootstrap was not run)."""
        def load():
            f = self.derived / "bootstrap" / f"boot_distance_{tag(geo_id)}_w{window}.parquet"
            return float(self.data.read_parquet(f).bottleneck_h0.median()) if self.data.exists(f) else None
        return self._memo(("floor", geo_id, window), load)

    def merge_tree(self, geo_id: str, sid: str, window: int, year: int, indicator: str) -> pd.DataFrame | None:
        """Merge-tree rows of one surface: child_peak_fips, parent_peak_fips, merge_level, col_fips."""
        def load():
            f = self.derived / "merge_trees" / f"merge_trees_{tag(geo_id)}_{sid}_w{window}.parquet"
            if not self.data.exists(f):
                return None
            t = self._memo(("mt_all", geo_id, sid, window), lambda: self.data.read_parquet(f))
            return t[(t.year == year) & (t.indicator == indicator)].reset_index(drop=True)
        return self._memo(("mt", geo_id, sid, window, year, indicator), load)

    # ---- noise -----------------------------------------------------------------------------------------------------
    def noise_by_year(self, geo_id: str, sid: str, window: int, indicator: str) -> pd.DataFrame | None:
        """Per-year counts of units by observation status and the small-count summary; buffer units excluded."""
        def load():
            s = self._smoothed(geo_id, sid, window)
            if s is None:
                return None
            s = s[(s.indicator == indicator) & ~s.is_buffer]
            n = s.groupby(["year", "obs_status"]).size().unstack(fill_value=0).reindex(columns=STATUSES, fill_value=0)
            q = s.groupby("year").agg(units=("fips", "size"), expected_lt5=("expected_count", lambda v: int((v < 5).sum())),
                                      median_expected=("expected_count", "median"), median_sd_log=("sd_log_delta", "median"),
                                      imputed=("imputed", "sum"))
            return q.join(n).reset_index()
        return self._memo(("noise", geo_id, sid, window, indicator), load)


def clip_geo(g: Geo, state_fips: str) -> Geo:
    """The parent geography restricted to one state's own counties (buffer counties dropped), vertices renumbered 0..k-1 in the
    parent's order, edges kept only between two kept vertices. `names` keeps every parent county, so a basin peak in another
    state still has a display name.
    # R: keep <- verts$state_fips == st & !verts$is_buffer; edges[keep[i] & keep[j], ] with new <- cumsum(keep)"""
    v = g.verts
    keep = ((v.state_fips == state_fips) & ~v.is_buffer.astype(bool)).to_numpy()
    if not keep.any():
        raise KeyError(f"no counties of state {state_fips} in {g.geo_id}")
    new = np.full(len(keep), -1)
    new[keep] = np.arange(int(keep.sum()))
    edges = new[g.edges[keep[g.edges[:, 0]] & keep[g.edges[:, 1]]]]
    verts = v[keep].reset_index(drop=True).assign(vertex_index=lambda d: np.arange(len(d)))
    fips = verts.fips.tolist()
    fs = set(fips)
    gj = {"type": "FeatureCollection", "features": [ft for ft in g.geojson["features"] if ft["properties"]["fips"] in fs]}
    return Geo(clip_id(state_fips, g.geo_id), verts, gj, fips, g.names, {f: g.lonlat[f] for f in fips}, {f: g.rings[f] for f in fips}, edges)


def map_colouring(labels: np.ndarray, edges: np.ndarray, k: int = 8) -> dict:
    """Greedy colouring of the basin adjacency graph so neighbouring basins get different colour indices (0..k-1).
    The colours carry no meaning; they only separate neighbours."""
    adj: dict = {}
    for i, j in edges:
        a, b = labels[i], labels[j]
        if a != b:
            adj.setdefault(a, set()).add(b)
            adj.setdefault(b, set()).add(a)
    col: dict = {}
    for b in sorted(set(labels), key=lambda x: (-len(adj.get(x, ())), x)):
        used = {col[n] for n in adj.get(b, ()) if n in col}
        free = [c for c in range(k) if c not in used]
        col[b] = free[0] if free else len(used) % k
    return col


def state_border(store: Store, geo_id: str) -> tuple[list, list]:
    """(lon, lat) outer border of the state in a state view: the union of the state's own (non-buffer) counties in `state:XX`,
    of every county in a clipped view `national_conus@XX`; empty for the national map.
    # R: sf::st_union(counties[!counties$is_buffer, ]) |> sf::st_boundary()"""
    def load():
        from plots import union_outline
        _, st = split_clip(geo_id)
        if st is None and not geo_id.startswith("state:"):
            return [], []
        v = store.geo(geo_id).verts
        return union_outline(store.geo(geo_id).rings, v.fips[~v.is_buffer.astype(bool)].tolist())
    return store._memo(("state_xy", geo_id), load)


def ehe_outlines(store: Store, geo_id: str) -> tuple[tuple[list, list], tuple[list, list]]:
    """((lon, lat) outlines of EHE counties, (lon, lat) outer boundaries of the EHE rural states' counties in this geography)."""
    def load():
        from plots import outline_xy, union_outline
        g = store.geo(geo_id)
        v = g.verts
        rural: tuple[list, list] = ([], [])
        for _, grp in v[v.ehe_rural_state].groupby("state_fips"):
            lon, lat = union_outline(g.rings, grp.fips.tolist())
            rural = (rural[0] + lon, rural[1] + lat)
        return outline_xy(g.rings, v.fips[v.ehe_county].tolist()), rural
    return store._memo(("ehe_xy", geo_id), load)
