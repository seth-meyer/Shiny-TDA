"""Phase 5 parametric bootstrap (build prompt Phase 5; DECISIONS P5-p).

One replicate: for every available county-year cell draw y* ~ Poisson(n x theta_hat), theta_hat being the annual global-EB
posterior mean; apply the publication rule to y* (a draw of 1-4 becomes an interval-censored cell, exactly as in the data);
re-smooth with the same global EB (prior re-estimated by censored ML); recompute H0 by union-find. From each replicate we keep

  * f*(peak) and f*(col) of every FIXED pair, hence its prominence, and whether the pairing still holds in that replicate;
  * the bottleneck distance between the replicate's centered H0 diagram and the point estimate's (needs GUDHI);
  * the event-study coefficients re-estimated on the replicate's pair panel.

What this measures: variation from Poisson sampling of counts and from suppression, given the smoothed surface. What it
leaves out: uncertainty about theta itself beyond that (it resamples around the shrunken surface, so replicate surfaces are,
if anything, too smooth), reporting changes, and anything in the regression error that is not count noise.

# R: rpois(length(n), n * theta_hat) inside replicate(B, ...); parallel::mclapply() for the pool.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from . import filtrations as fl
from . import inference as inf
from . import pipeline_smooth as psm
from . import prominence as pr
from . import smoothing as sm
from .config import Config
from .geography import geo_dir

INDICATOR, SMOOTHING, WINDOW = "hiv_diagnoses", "eb_global", 1
_S: dict = {}                                                       # per-process state for the worker pool


def draw_cells(cells: pd.DataFrame, theta: np.ndarray, rng: np.random.Generator, censor: tuple[int, int]) -> pd.DataFrame:
    """A bootstrap copy of `cells` (columns unit, year, n, lo, hi). theta: rate per cell. Unavailable cells stay unavailable."""
    out = cells[["unit", "place", "year", "n"]].copy()
    avail = cells.lo.notna().to_numpy()
    y = rng.poisson(np.where(avail, cells.n.to_numpy() * theta, 0.0)).astype(float)
    lo, hi = y.copy(), y.copy()
    sup = (y >= censor[0]) & (y <= censor[1])                       # the publication rule, applied to the draw
    lo[sup], hi[sup] = censor
    lo[~avail], hi[~avail] = np.nan, np.nan
    out["lo"], out["hi"] = pd.array(lo, dtype="Float64").astype("Int64"), pd.array(hi, dtype="Float64").astype("Int64")
    return out


def h0_points(f: np.ndarray, edges: np.ndarray, core: np.ndarray):
    """(finite classes as an (m, 2) array of centered (birth, death), centered birth of the essential class, peak -> col dict)
    for peaks outside the buffer, zero-persistence classes dropped: the same classes the stored diagrams keep."""
    res = pr.superlevel_h0(f, edges)
    _, shift = fl.center(f, "median", mask=core)
    p = res.pairs[(res.pairs.persistence > 0) & core[res.pairs.peak.to_numpy()]]
    pts = np.column_stack([p.birth.to_numpy() - shift, p.death.to_numpy() - shift])
    ess = float(res.essential.birth.max() - shift)
    return pts, ess, dict(zip(res.pairs.peak.to_numpy(), res.pairs.col.to_numpy())), set(res.essential.peak.to_numpy())


def _init(cfg: Config, geo_id: str) -> None:
    tag = geo_id.replace(":", "_")
    cells, verts = psm.build_cells(cfg, geo_id, INDICATOR)
    verts = verts.sort_values("vertex_index").reset_index(drop=True)
    edges = pd.read_parquet(geo_dir(cfg, geo_id) / "edges.parquet")[["i", "j"]].to_numpy()
    s = pd.read_parquet(cfg.data / "derived" / "smoothed" / f"smoothed_{SMOOTHING}_w{WINDOW}_{tag}.parquet")
    s = s[s.indicator == INDICATOR]
    theta = cells.merge(s[["fips", "year", "theta_hat"]].rename(columns={"fips": "unit"}), on=["unit", "year"], how="left", validate="m:1")
    assert theta.theta_hat.notna().all() and (theta.unit.to_numpy() == cells.unit.to_numpy()).all()
    pairs = pd.read_parquet(cfg.data / "derived" / "pairs" / f"fixed_pairs_{tag}.parquet")
    idx = dict(zip(verts.fips, verts.vertex_index))
    years = sorted(cells.year.unique())
    f0 = s.pivot(index="fips", columns="year", values="f").reindex(verts.fips)
    core = ~verts.is_buffer.to_numpy(dtype=bool)
    point = {t: h0_points(f0[t].to_numpy(), edges, core) for t in years}
    panel = inf.load_panel(cfg, geo_id, WINDOW)
    _S.update(cfg=cfg, cells=cells, theta=theta.theta_hat.to_numpy(), verts=verts, edges=edges, years=years, core=core, point=point,
              pk=pairs.peak_fips.map(idx).to_numpy(), cl=pairs.col_fips.map(idx).to_numpy(), pair_id=pairs.pair_id.to_numpy(),
              censor=tuple(cfg["suppression"]["hiv_censor_interval"]), panel=panel, year_groups=cells.groupby("year").indices)


def replicate(args: tuple[int, np.random.SeedSequence]) -> dict:
    """One bootstrap replicate. Returns small arrays only (the pool pickles them back)."""
    b, seq = args
    S = _S
    rng = np.random.default_rng(seq)
    star = draw_cells(S["cells"], S["theta"], rng, S["censor"])
    try:
        import gudhi
    except ImportError:                                             # no wheel for this platform: distances are left missing
        gudhi = None
    P, T = len(S["pk"]), len(S["years"])
    f_peak, f_col = np.empty((P, T), dtype=np.float32), np.empty((P, T), dtype=np.float32)
    is_peak, same_col = np.zeros((P, T), dtype=bool), np.zeros((P, T), dtype=bool)
    dist = []
    for j, t in enumerate(S["years"]):
        u = sm.make_units(star.iloc[S["year_groups"][t]])
        assert list(u.ids) == list(S["verts"].fips)
        f = sm.smooth_global(u).f.to_numpy()
        f_peak[:, j], f_col[:, j] = f[S["pk"]], f[S["cl"]]
        pts, ess, col_of, ess_peaks = h0_points(f, S["edges"], S["core"])
        cur = np.array([col_of.get(p, -1) for p in S["pk"]])
        is_peak[:, j] = (cur >= 0) | np.isin(S["pk"], list(ess_peaks))
        same_col[:, j] = cur == S["cl"]
        p0, e0, _, _ = S["point"][t]
        # GUDHI expects points above the diagonal (x <= y). Ours are stored superlevel, (birth, death) with birth >= death, so
        # the two columns are swapped for the call. Reflection in the diagonal preserves L-infinity distances, so the
        # bottleneck distance is the same number; no value is negated.
        d = float(gudhi.bottleneck_distance(pts[:, ::-1], p0[:, ::-1])) if gudhi is not None else np.nan
        dist.append((b, t, d, abs(ess - e0), len(pts)))
    # event-study coefficients on this replicate's panel (same sample and regression as the main specification)
    wide = {"f_peak": pd.DataFrame(f_peak, index=S["pair_id"], columns=S["years"]), "f_col": pd.DataFrame(f_col, index=S["pair_id"], columns=S["years"])}
    pan = S["panel"][["pair_id", "year", "event_time", "treat_diff", "state_fips_peak"]].copy()
    for k, w in wide.items():
        pan[k] = w.stack().reindex(pd.MultiIndex.from_frame(pan[["pair_id", "year"]])).to_numpy(dtype=float)
    pan["prominence"] = pan.f_peak - pan.f_col
    es = []
    for y in ("prominence", "f_peak", "f_col"):
        m = inf.fit(pan, y)
        es += [(b, y, k, float(v)) for k, v in zip(m.ks, m.beta)]
    return {"b": b, "f_peak": f_peak, "f_col": f_col, "is_peak": is_peak, "same_col": same_col, "dist": dist, "es": es}


def _cached(args) -> int:
    """Run one replicate unless its file exists; write it atomically. Lets a long run be interrupted and resumed."""
    b, seq, cache = args
    f = cache / f"rep_{b:04d}.npz"
    if not f.exists():
        r = replicate((b, seq))
        tmp = cache / f"rep_{b:04d}.tmp.npz"
        np.savez_compressed(tmp, f_peak=r["f_peak"], f_col=r["f_col"], is_peak=r["is_peak"], same_col=r["same_col"],
                            dist=np.array(r["dist"], dtype=float), es_outcome=np.array([e[1] for e in r["es"]]),
                            es_k=np.array([e[2] for e in r["es"]]), es_beta=np.array([e[3] for e in r["es"]]))
        tmp.replace(f)
    return b


def _load_rep(b: int, cache) -> dict:
    z = np.load(cache / f"rep_{b:04d}.npz")
    return {"b": b, "f_peak": z["f_peak"], "f_col": z["f_col"], "is_peak": z["is_peak"], "same_col": z["same_col"],
            "dist": [(b, int(t), d, e, int(n)) for _, t, d, e, n in z["dist"]],
            "es": [(b, str(o), int(k), float(v)) for o, k, v in zip(z["es_outcome"], z["es_k"], z["es_beta"])]}


def run(cfg: Config, geo_id: str = "national_conus", B: int | None = None, seed: int | None = None, processes: int = 1,
        budget_seconds: float | None = None):
    """Returns (draws, pair-year summary, distances, event-study coefficient draws), or None if the time budget ran out
    before every replicate was done (call again to continue: finished replicates are kept in Data/interim/bootstrap_cache/)."""
    import time
    B = int(cfg["bootstrap"]["B"]) if B is None else B
    seed = int(cfg["bootstrap"]["seed"]) if seed is None else seed
    import hashlib
    tag = geo_id.replace(':', '_')
    # Fingerprint the inputs (complex + annual global-EB surface + fixed pairs), so a rebuilt geography (e.g. CT-a) can never
    # resume from replicates drawn on the old one.
    ins = [cfg.data / "derived" / "geo" / tag / "vertices.parquet", cfg.data / "derived" / "geo" / tag / "edges.parquet",
           cfg.data / "derived" / "smoothed" / f"smoothed_eb_global_w{WINDOW}_{tag}.parquet",
           cfg.data / "derived" / "pairs" / f"fixed_pairs_{tag}.parquet"]
    fp = hashlib.md5(b"".join(hashlib.md5(f.read_bytes()).digest() for f in ins)).hexdigest()[:10]
    cache = cfg.data / "interim" / "bootstrap_cache" / f"{tag}_w{WINDOW}_seed{seed}_{fp}"
    cache.mkdir(parents=True, exist_ok=True)
    seqs = np.random.SeedSequence(seed).spawn(B)                    # one independent stream per replicate: order-proof
    todo = [(b, seqs[b], cache) for b in range(B) if not (cache / f"rep_{b:04d}.npz").exists()]
    t0 = time.time()
    if todo and processes > 1:
        import multiprocessing as mp
        with mp.get_context("fork").Pool(processes, initializer=_init, initargs=(cfg, geo_id)) as pool:
            for _ in pool.imap_unordered(_cached, todo, chunksize=1):
                if budget_seconds is not None and time.time() - t0 > budget_seconds:
                    pool.terminate()
                    break
    elif todo:
        _init(cfg, geo_id)
        for j in todo:
            _cached(j)
            if budget_seconds is not None and time.time() - t0 > budget_seconds:
                break
    done = sum((cache / f"rep_{b:04d}.npz").exists() for b in range(B))
    if done < B:
        print(f"{done} of {B} replicates done; run again to continue")
        return None
    _init(cfg, geo_id)
    reps = [_load_rep(b, cache) for b in range(B)]
    S = _S
    P, T = len(S["pk"]), len(S["years"])
    grid = pd.MultiIndex.from_product([S["pair_id"], S["years"]], names=["pair_id", "year"]).to_frame(index=False)
    draws = pd.concat([grid.assign(b=np.int16(r["b"]), f_peak=r["f_peak"].ravel(), f_col=r["f_col"].ravel(), is_peak=r["is_peak"].ravel(),
                                   same_col=r["same_col"].ravel()) for r in reps], ignore_index=True)
    FP, FC = np.stack([r["f_peak"] for r in reps]).astype(float), np.stack([r["f_col"] for r in reps]).astype(float)
    PR = FP - FC
    point = S["panel"]
    full = pd.read_parquet(cfg.data / "derived" / "pairs" / f"pair_panel_{geo_id.replace(':', '_')}.parquet")
    full = full[full.window == WINDOW].set_index(["pair_id", "year"]).reindex(pd.MultiIndex.from_frame(grid))
    q = lambda a, p: np.quantile(a, p, axis=0).ravel()
    summ = grid.assign(prominence=full.prominence.to_numpy(), f_peak=full.f_peak.to_numpy(), f_col=full.f_col.to_numpy(),
                       boot_mean=PR.mean(0).ravel(), boot_sd=PR.std(0, ddof=1).ravel(), q025=q(PR, 0.025), q975=q(PR, 0.975),
                       sd_f_peak=FP.std(0, ddof=1).ravel(), sd_f_col=FC.std(0, ddof=1).ravel(),
                       p_is_peak=np.stack([r["is_peak"] for r in reps]).mean(0).ravel(),
                       p_same_col=np.stack([r["same_col"] for r in reps]).mean(0).ravel(), B=B)
    dist = pd.DataFrame([d for r in reps for d in r["dist"]], columns=["b", "year", "bottleneck_h0", "essential_shift", "n_classes"])
    es = pd.DataFrame([e for r in reps for e in r["es"]], columns=["b", "outcome", "event_time", "estimate"])
    for df in (draws, summ, dist, es):
        df.insert(0, "geo_id", geo_id)
    return draws, summ, dist, es
