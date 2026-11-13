"""Phase 5: vineyards (H0 classes followed across years) and merge trees (build prompt §3.3, §3.5, Phase 5; DECISIONS P5-f..i).

A vine is one hotspot followed through time. Classes in consecutive years are matched

  1. by identity: the same `class_id`, i.e. the same peak county, in both years;
  2. for what is left over, by optimal partial matching of the two leftover diagrams in centered coordinates
     (the 1-Wasserstein matching with the L-infinity ground metric, each point also allowed to go to the diagonal at cost
     persistence / 2), restricted to pairs of peaks at most `max_hops` steps apart in the county graph. A match here means
     "the same hotspot, whose maximum moved to a nearby county" (`event = peak_shift`).

Everything that changes the pairing is flagged, because that is where the topology says something a fixed-pair regression
cannot (§3.5): `birth`, `death`, `peak_shift`, `col_switch` (same peak, different saddle), `parent_switch` (same peak and
saddle, but the hotspot now merges into a different elder peak).

Merge trees come from the union-find (`prominence.superlevel_h0`); `merge_trees` asserts that its pairs equal the stored GUDHI
diagrams in every year, so the two routes to H0 are checked against each other on the real data. No GUDHI is needed here.

# R: the matching step is clue::solve_LSAP() on the same augmented cost matrix; TDA::wasserstein() returns only the distance.
"""
from __future__ import annotations

from collections import deque

import numpy as np
import pandas as pd
from scipy.optimize import linear_sum_assignment

from . import prominence as pr
from .config import Config
from .geography import geo_dir

EVENTS = ["none", "birth", "death", "peak_shift", "col_switch", "parent_switch"]
KEYS = ["geo_id", "smoothing_id", "window", "indicator"]
BIG = 1e9
MAX_HOPS = 2


def _load(cfg: Config, geo_id: str, smoothing_id: str, window: int):
    tag = geo_id.replace(":", "_")
    d = geo_dir(cfg, geo_id)
    verts = pd.read_parquet(d / "vertices.parquet").sort_values("vertex_index").reset_index(drop=True)
    edges = pd.read_parquet(d / "edges.parquet")[["i", "j"]].to_numpy()
    sm = pd.read_parquet(cfg.data / "derived" / "smoothed" / f"smoothed_{smoothing_id}_w{window}_{tag}.parquet",
                         columns=["vertex_index", "fips", "indicator", "year", "f", "pop", "expected_count"])
    dg = pd.read_parquet(cfg.data / "derived" / "diagrams" / f"diagrams_{tag}_{smoothing_id}_w{window}.parquet")
    return verts, edges, sm, dg[dg.dim == 0]


def merge_trees(cfg: Config, geo_id: str, smoothing_id: str, window: int) -> pd.DataFrame:
    """§5 `merge_trees` rows for every indicator and year. Raises if the union-find pairs differ from the stored diagram."""
    verts, edges, sm, dg = _load(cfg, geo_id, smoothing_id, window)
    fips = verts.fips.to_numpy()
    out = []
    for (ind, year), g in sm.groupby(["indicator", "year"], sort=True):
        g = g.sort_values("vertex_index")
        assert list(g.fips) == list(fips)
        res = pr.superlevel_h0(g.f.to_numpy(), edges)
        d = dg[(dg.indicator == ind) & (dg.year == year)]
        mine = sorted(zip(fips[res.pairs.peak], fips[res.pairs.col]))
        theirs = sorted(zip(d.birth_fips[~d.essential], d.death_fips[~d.essential]))
        if mine != theirs or sorted(fips[res.essential.peak]) != sorted(d.birth_fips[d.essential]):
            raise AssertionError(f"union-find and stored diagram disagree: {geo_id} {smoothing_id} w{window} {ind} {year}")
        t = res.merge_tree
        out.append(pd.DataFrame({"geo_id": geo_id, "smoothing_id": smoothing_id, "window": window, "year": year, "indicator": ind,
                                 "child_peak_fips": fips[t.child_peak], "parent_peak_fips": fips[t.parent_peak],
                                 "merge_level": t.merge_level.to_numpy(), "col_fips": fips[t.col]}))
    return pd.concat(out, ignore_index=True)


def neighbour_lists(n: int, edges: np.ndarray) -> list[list[int]]:
    nb: list[list[int]] = [[] for _ in range(n)]
    for i, j in np.asarray(edges, dtype=int):
        nb[i].append(int(j))
        nb[j].append(int(i))
    return nb


def hops_from(src: int, nb: list[list[int]], max_hops: int) -> dict[int, int]:
    """Graph distance from `src` to every vertex within `max_hops` steps (breadth-first search)."""
    dist, q = {src: 0}, deque([src])
    while q:
        v = q.popleft()
        if dist[v] == max_hops:
            continue
        for y in nb[v]:
            if y not in dist:
                dist[y] = dist[v] + 1
                q.append(y)
    return dist


def match_leftovers(prev: pd.DataFrame, cur: pd.DataFrame, hops: np.ndarray, max_hops: int = MAX_HOPS) -> list[tuple[int, int]]:
    """Optimal partial matching of two small diagrams. `prev`, `cur` need columns birth_c, death_c (finite classes only);
    `hops[i, j]` is the graph distance between prev peak i and cur peak j (anything > max_hops forbids the match).
    Returns positional pairs (i, j). A point is left unmatched when sending it to the diagonal is cheaper.

    Cost of matching p to q: max(|b_p - b_q|, |d_p - d_q|). Cost of leaving p unmatched: (b_p - d_p) / 2, its L-infinity
    distance to the diagonal. Solved exactly on the usual (m + k) x (m + k) augmented matrix."""
    m, k = len(prev), len(cur)
    if m == 0 or k == 0:
        return []
    bp, dp, bc, dc = (x.to_numpy(dtype=float) for x in (prev.birth_c, prev.death_c, cur.birth_c, cur.death_c))
    c = np.maximum(np.abs(bp[:, None] - bc[None, :]), np.abs(dp[:, None] - dc[None, :]))
    c = np.where(np.asarray(hops) <= max_hops, c, BIG)
    C = np.full((m + k, m + k), BIG)
    C[:m, :k] = c
    C[:m, k:][np.arange(m), np.arange(m)] = (bp - dp) / 2            # prev point i -> diagonal
    C[m:, :k][np.arange(k), np.arange(k)] = (bc - dc) / 2            # cur point j <- diagonal
    C[m:, k:] = 0.0
    rows, cols = linear_sum_assignment(C)
    return [(int(i), int(j)) for i, j in zip(rows, cols) if i < m and j < k and C[i, j] < BIG]


def step(prev: pd.DataFrame | None, cur: pd.DataFrame, vine_of: dict[str, str], year: int, hop_fn, max_hops: int = MAX_HOPS):
    """One year of the vineyard. `prev`, `cur`: classes of consecutive years (class_id, peak_fips, col_fips, parent_peak_fips,
    birth_c, death_c, essential, ...). `vine_of`: class_id -> vine_id for the classes of `prev`.
    Returns (rows for this year incl. death rows, the new vine_of)."""
    cur = cur.reset_index(drop=True).copy()
    cur["present"], cur["matched_by"], cur["event"], cur["prev_class_id"], cur["peak_hops"] = True, None, "none", None, np.nan
    cur["col_changed"], cur["parent_changed"] = False, False
    if prev is None:                                               # first year of the series: nothing to compare with
        cur["vine_id"] = cur.class_id + "@" + str(year)
        return cur, dict(zip(cur.class_id, cur.vine_id))
    prev = prev.reset_index(drop=True)
    P = prev.set_index("class_id")
    same = cur.class_id.isin(P.index)
    cur.loc[same, "matched_by"] = "identity"
    cur.loc[same, "prev_class_id"] = cur.class_id[same]
    cur.loc[same, "peak_hops"] = 0

    left_prev = prev[~prev.class_id.isin(cur.class_id) & ~prev.essential].reset_index(drop=True)
    left_cur = cur[~same & ~cur.essential]
    if len(left_prev) and len(left_cur):
        hops = np.full((len(left_prev), len(left_cur)), max_hops + 1)
        for i, pf in enumerate(left_prev.peak_fips):
            near = hop_fn(pf)
            hops[i] = [near.get(cf, max_hops + 1) for cf in left_cur.peak_fips]
        for i, j in match_leftovers(left_prev, left_cur, hops, max_hops):
            idx = left_cur.index[j]
            cur.loc[idx, ["matched_by", "prev_class_id", "peak_hops", "event"]] = ["wasserstein", left_prev.class_id[i], hops[i, j], "peak_shift"]

    matched = cur.prev_class_id.notna()
    pc = cur.prev_class_id[matched]
    col_prev, par_prev = pc.map(P.col_fips), pc.map(P.parent_peak_fips)
    differs = lambda a, b: ~((a == b) | (a.isna() & b.isna()))                               # None == None counts as unchanged
    cur.loc[matched, "col_changed"] = differs(cur.col_fips[matched], col_prev).to_numpy()
    cur.loc[matched, "parent_changed"] = differs(cur.parent_peak_fips[matched], par_prev).to_numpy()
    ident = cur.matched_by == "identity"                                                     # one event per row, by precedence
    cur.loc[ident & cur.parent_changed, "event"] = "parent_switch"
    cur.loc[ident & cur.col_changed, "event"] = "col_switch"
    cur.loc[~matched, "event"] = "birth"
    cur["vine_id"] = np.where(matched, cur.prev_class_id.map(vine_of), cur.class_id + "@" + str(year))

    gone = prev[~prev.class_id.isin(set(cur.prev_class_id.dropna()))]
    dead = pd.DataFrame({"class_id": gone.class_id.to_numpy(), "peak_fips": gone.peak_fips.to_numpy(), "present": False, "event": "death",
                         "vine_id": gone.class_id.map(vine_of).to_numpy(), "prev_class_id": gone.class_id.to_numpy(),
                         "ehe_county": gone.ehe_county.to_numpy(), "essential": False, "col_changed": False, "parent_changed": False})
    rows = pd.concat([cur, dead], ignore_index=True) if len(dead) else cur
    return rows, dict(zip(cur.class_id, cur.vine_id))


def vineyard(cfg: Config, geo_id: str, smoothing_id: str, window: int, trees: pd.DataFrame | None = None, max_hops: int = MAX_HOPS) -> pd.DataFrame:
    """The `vineyards` table: one row per class and year it is present, plus one `death` row in the year after a vine ends."""
    from . import ehe as ehe_mod
    verts, edges, sm, dg = _load(cfg, geo_id, smoothing_id, window)
    verts = ehe_mod.add_flags(verts, ehe_mod.load_ehe(cfg.ref / "ehe_phase1.csv"))
    trees = merge_trees(cfg, geo_id, smoothing_id, window) if trees is None else trees
    nb = neighbour_lists(len(verts), edges)
    index_of = dict(zip(verts.fips, verts.vertex_index))
    fips = verts.fips.to_numpy()
    cache: dict[str, dict[str, int]] = {}

    def hop_fn(f: str) -> dict[str, int]:
        if f not in cache:
            cache[f] = {fips[v]: h for v, h in hops_from(int(index_of[f]), nb, max_hops).items()}
        return cache[f]

    ehe_county = dict(zip(verts.fips, verts.ehe_county))
    covid = set(cfg["years"]["covid_regime"])
    out = []
    for ind, d_ind in dg.groupby("indicator", sort=True):
        prev, vine_of, prev_year = None, {}, None
        for year, d in d_ind.groupby("year", sort=True):
            s = sm[(sm.indicator == ind) & (sm.year == year)].set_index("fips")
            par = trees[(trees.indicator == ind) & (trees.year == year)].set_index("child_peak_fips").parent_peak_fips
            d = d[~d.zero_persistence & ~d.birth_is_buffer]
            cur = pd.DataFrame({"class_id": d.class_id.to_numpy(), "peak_fips": d.birth_fips.to_numpy(), "col_fips": d.death_fips.to_numpy(),
                                "birth": d.birth.to_numpy(), "death": d.death.to_numpy(), "persistence": d.persistence.to_numpy(),
                                "essential": d.essential.to_numpy(), "f_median": d.f_median.to_numpy(),
                                "peak_status": d.birth_status.to_numpy(), "col_status": d.death_status.to_numpy()})
            cur["birth_c"], cur["death_c"] = cur.birth - cur.f_median, cur.death - cur.f_median
            cur["parent_peak_fips"] = cur.peak_fips.map(par).astype(object).where(lambda x: x.notna(), None)
            cur["peak_pop13"] = cur.peak_fips.map(s["pop"]).to_numpy() / window
            cur["peak_expected"] = cur.peak_fips.map(s.expected_count).to_numpy()
            cur["ehe_county"] = cur.peak_fips.map(ehe_county).astype(bool)
            assert prev_year is None or year == prev_year + 1, "years must be consecutive"
            rows, vine_of = step(prev, cur, vine_of, int(year), hop_fn, max_hops)
            rows["year"], rows["indicator"] = int(year), ind
            years_touched = set(range(int(year) - window, int(year) + 1))             # this window and the previous one
            rows["covid_transition"] = bool(covid & years_touched) and prev is not None
            out.append(rows)
            prev, prev_year = cur, year
    v = pd.concat(out, ignore_index=True)
    v.insert(0, "geo_id", geo_id), v.insert(1, "smoothing_id", smoothing_id), v.insert(2, "window", window)
    v["present"] = v.present.astype(bool)
    for c in ("essential", "col_changed", "parent_changed", "ehe_county", "covid_transition"):
        v[c] = v[c].astype(bool)
    assert set(v.event) <= set(EVENTS) and not v[v.present].duplicated(["indicator", "year", "class_id"]).any()
    assert not v[v.present].duplicated(["indicator", "year", "vine_id"]).any(), "a vine has two classes in one year"
    cols = ["geo_id", "smoothing_id", "window", "indicator", "year", "vine_id", "class_id", "present", "event", "matched_by", "prev_class_id",
            "peak_hops", "peak_fips", "col_fips", "parent_peak_fips", "birth", "death", "persistence", "essential", "f_median", "birth_c",
            "death_c", "col_changed", "parent_changed", "peak_status", "col_status", "peak_pop13", "peak_expected", "ehe_county", "covid_transition"]
    return v[cols].sort_values(["indicator", "vine_id", "year"]).reset_index(drop=True)


def summary(v: pd.DataFrame) -> pd.DataFrame:
    """Per year: classes present, how each was matched, and the count of each event."""
    p = v[v.present]
    a = p.groupby("year").agg(classes=("class_id", "size"), by_identity=("matched_by", lambda s: int((s == "identity").sum())),
                              by_wasserstein=("matched_by", lambda s: int((s == "wasserstein").sum())))
    e = v.groupby(["year", "event"]).size().unstack(fill_value=0).reindex(columns=EVENTS, fill_value=0)
    return a.join(e).reset_index()


def report(cfg: Config, tables: dict[tuple, pd.DataFrame]) -> str:
    L = ["# Vineyards\n", "_Generated by `tda-panel vineyards`. H0 classes (peaks) followed across consecutive years; zero-persistence and "
         "buffer-peak classes excluded. Matching: same peak county first; then optimal matching of the leftovers in centered coordinates, "
         f"only between peaks at most {MAX_HOPS} steps apart (`peak_shift`). One event per class-year, by precedence "
         "peak_shift > col_switch > parent_switch. A `death` row is written in the year after a vine's last year. "
         "Definitions: `src/tda_panel/vineyards.py`; decisions P5-f..i._\n"]
    for (g, sid, w), v in tables.items():
        if sid != "eb_global" or w not in (1, 3):
            continue
        v = v[v.indicator == "hiv_diagnoses"]
        L.append(f"## `{g}` — global EB, {w}-year window, HIV diagnoses\n")
        L.append(summary(v).to_markdown(index=False) + "\n")
        p = v[v.present]
        n_years = p.year.nunique()
        life = p.groupby("vine_id").agg(years=("year", "size"), ehe=("ehe_county", "max"))
        cont = p[p.year > p.year.min()]
        L.append(f"- {len(life):,} vines over {n_years} years; {int((life.years == n_years).sum())} are present in every year "
                 f"({int(((life.years == n_years) & life.ehe).sum())} of them with an EHE county peak); median vine length {life.years.median():.0f} year(s).")
        L.append(f"- Of class-years after the first year: {np.mean(cont.matched_by == 'identity'):.0%} continue by identity, "
                 f"{np.mean(cont.matched_by == 'wasserstein'):.1%} by a peak shift, {np.mean(cont.event == 'birth'):.0%} are births.")
        ci = cont[cont.matched_by == "identity"]
        L.append(f"- Among identity-matched class-years the col changes in {ci.col_changed.mean():.0%} and the parent peak in {ci.parent_changed.mean():.0%} "
                 f"(EHE county peaks: {ci[ci.ehe_county].col_changed.mean():.0%} and {ci[ci.ehe_county].parent_changed.mean():.0%}).\n")
    return "\n".join(L)
