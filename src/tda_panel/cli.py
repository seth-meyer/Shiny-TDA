"""tda-panel CLI.  # R: think of each command as a targets::tar_target()."""
from __future__ import annotations

import typer

from . import config as config_mod

app = typer.Typer(add_completion=False, help="Topological panel analysis of county HIV data.")
GEO_HELP = "'all', one geo_id, a comma-separated list, or 'states' (every state:XX). Reports are rewritten only for 'all'."
REPORTS_HELP = "Also rewrite the cross-geography markdown report, covering exactly the --geo list (e.g. national_conus,state:06)."


def _geos(cfg, geo: str) -> list[str]:
    """Geographies a command runs on, in config order.
    # R: purrr::keep(names(cfg$geographies), ~ geo == "all" || .x %in% strsplit(geo, ",")[[1]])"""
    known = [g for g, s in cfg["geographies"].items() if isinstance(s, dict)]
    if geo == "all":
        return known
    if geo == "states":
        return [g for g in known if g.startswith("state:")]
    want = [g.strip() for g in geo.split(",") if g.strip()]
    bad = [g for g in want if g not in known]
    if bad:
        raise typer.BadParameter(f"not in config/project.yaml geographies: {bad}")
    return [g for g in known if g in want]


@app.command("build-panel")
def build_panel() -> None:
    """Raw AtlasPlus parquet -> Data/interim/panel_county_year.parquet (+ CT regions, crosswalk log)."""
    from . import io_atlasplus
    cfg = config_mod.load()
    out = io_atlasplus.build_panel(cfg)
    d = cfg.data / "interim"
    d.mkdir(parents=True, exist_ok=True)
    out["panel"].to_parquet(d / "panel_county_year.parquet", index=False)
    out["ct_regions"].to_parquet(d / "ct_planning_regions.parquet", index=False)
    out["crosswalk_log"].to_csv(cfg.path("reports", "fips_crosswalk_log.csv"), index=False)
    p = out["panel"]
    from . import reports
    out["state_share"].to_csv(cfg.ref / "state_share13.csv", index=False)
    cfg.path("reports", "denominator_check.md").write_text(reports.denominator_check(p, out["state_share"]), encoding="utf-8")
    typer.echo(p.drop_duplicates(["fips", "year"]).denom_source.value_counts(dropna=False).to_string())
    typer.echo(f"panel: {len(p):,} rows, {p.fips.nunique():,} counties, {p.year.min()}–{p.year.max()}, indicators {sorted(p.indicator.unique())}")
    typer.echo(out["crosswalk_log"].to_string(index=False))


@app.command("build-geo")
def build_geo(force: bool = typer.Option(False, help="Recompute the cached US nerve."), geo: str = typer.Option("all", help=GEO_HELP)) -> None:
    """Nerve + flag complexes for every geography spec, display GeoJSON, reports/adjacency_validation.md."""
    from . import geography, reports
    cfg = config_mod.load()
    us = geography.build_us_nerve(cfg, force=force)
    summaries = []
    for geo_id in _geos(cfg, geo):
        s = geography.build_geo(cfg, geo_id, us)
        geography.write_display_geojson(cfg, geo_id)
        summaries.append(s)
        typer.echo(f"{geo_id}: V={s['n_vertices']} E={s['n_edges']} T_nerve={s['n_triangles_nerve']} T_flag={s['n_triangles_flag']} "
                   f"betti_nerve={s['betti_nerve']} islands={len(s['islands'])}")
    if geo != "all":
        return
    cfg.path("reports").mkdir(exist_ok=True)
    cfg.path("reports", "adjacency_validation.md").write_text(reports.adjacency_validation(cfg, us, summaries), encoding="utf-8")


@app.command("smooth")
def smooth(geo: str = typer.Option("all", help=GEO_HELP), window: int = typer.Option(0, help="1 or 3; 0 = all configured")) -> None:
    """Global and local EB (interval-censored) for every indicator, pooling window and year; noise report."""
    import pandas as pd
    from . import noise, pipeline_smooth
    cfg = config_mod.load()
    d = cfg.data / "derived" / "smoothed"
    d.mkdir(parents=True, exist_ok=True)
    geos = _geos(cfg, geo)
    windows = cfg["years"]["pooling_windows"] if window == 0 else [window]
    for w in windows:
        for g in geos:
            parts, priors = {"eb_global": [], "eb_local": []}, []
            for ind in cfg["panel"]["indicators"]:
                res, pr = pipeline_smooth.smooth_geo(cfg, g, ind, w)
                for k in parts:
                    parts[k].append(res[k])
                priors.append(pr)
                typer.echo(f"{g} {ind} w{w}: {len(pr)} windows, ML converged={bool(pr.converged.all())}, at_bound={bool(pr.at_bound.any())}")
            tag = g.replace(":", "_")
            for k, v in parts.items():
                pd.concat(v, ignore_index=True).to_parquet(d / f"smoothed_{k}_w{w}_{tag}.parquet", index=False)
            pd.concat(priors, ignore_index=True).to_parquet(d / f"priors_w{w}_{tag}.parquet", index=False)
    # report from everything on disk
    glob = pd.concat([pd.read_parquet(f) for f in sorted(d.glob("smoothed_eb_global_*.parquet"))], ignore_index=True)
    priors = pd.concat([pd.read_parquet(f) for f in sorted(d.glob("priors_*.parquet"))], ignore_index=True)
    core = glob[~glob.is_buffer].assign(theta_cv=lambda x: x.theta_sd / x.theta_hat, f_minus_log_m=lambda x: x.f - (x.m * 1e5).map(__import__("math").log))
    by_status = core.groupby(["geo_id", "indicator", "window", "obs_status"]).agg(
        unit_windows=("fips", "size"), mean_shrink_C=("shrink_C", "mean"), median_theta_cv=("theta_cv", "median"),
        median_f_minus_log_m=("f_minus_log_m", "median"), median_expected=("expected_count", "median"))
    cfg.path("reports", "noise_report.md").write_text(noise.report(noise.summarize(glob), priors, by_status), encoding="utf-8")
    typer.echo("wrote reports/noise_report.md")


@app.command("persist")
def persist(geo: str = typer.Option("all", help=GEO_HELP), complex_kind: str = typer.Option("nerve", help="nerve | flag")) -> None:
    """Persistence diagrams (H0 + H1, superlevel) with generating simplices mapped to FIPS. Needs GUDHI."""
    from . import pipeline_persist
    cfg = config_mod.load()
    d = cfg.data / "derived" / "diagrams"
    d.mkdir(parents=True, exist_ok=True)
    geos = _geos(cfg, geo)
    for g in geos:
        for sid in ("eb_global", "eb_local"):
            for w in cfg["years"]["pooling_windows"]:
                res = pipeline_persist.persist_geo(cfg, g, sid, w, complex_kind)
                suffix = "" if complex_kind == "nerve" else f"_{complex_kind}"
                res.to_parquet(d / f"diagrams_{g.replace(':', '_')}_{sid}_w{w}{suffix}.parquet", index=False)
                h0 = res[(res.dim == 0) & ~res.essential & ~res.zero_persistence]
                typer.echo(f"{g} {sid} w{w}: {len(res):,} classes; H0 finite per diagram: median {h0.groupby(['indicator', 'year']).size().median():.0f}")


@app.command("bym2-assemble")
def bym2_assemble() -> None:
    """Combine per-window BYM2 (Stan) fits `_bym2_part_*.parquet` into smoothed_bym2_w<w>_<geo>.parquet + diagnostics CSV."""
    import json
    import pandas as pd
    cfg = config_mod.load()
    d = cfg.data / "derived" / "smoothed"
    parts = sorted(d.glob("_bym2_part_*.parquet"))
    if not parts:
        raise typer.Exit("no BYM2 parts found")
    allp = pd.concat([pd.read_parquet(f) for f in parts], ignore_index=True)
    for (g, w), df in allp.groupby(["geo_id", "window"]):
        df.to_parquet(d / f"smoothed_bym2_w{w}_{g.replace(':', '_')}.parquet", index=False)
        typer.echo(f"bym2 {g} w{w}: years {sorted(df.year.unique())}")
    diag = pd.DataFrame([json.loads(f.read_text()) for f in sorted(d.glob("_bym2_diag_*.json"))])
    cfg.path("reports", "spike").mkdir(parents=True, exist_ok=True)
    diag.to_csv(cfg.path("reports", "spike", "bym2_diagnostics.csv"), index=False)


@app.command("spike")
def spike() -> None:
    """Phase 4 spike report: reports/spike_prominence_ehe.md, CSVs in reports/spike/, PNG maps. Needs GUDHI."""
    from . import spike as spike_mod
    cfg = config_mod.load()
    cfg.path("reports", "spike_prominence_ehe.md").write_text(spike_mod.build(cfg), encoding="utf-8")
    typer.echo("wrote reports/spike_prominence_ehe.md")


@app.command("basins")
def basins(geo: str = typer.Option("all", help=GEO_HELP), reports: bool = typer.Option(False, help=REPORTS_HELP)) -> None:
    """Watershed basin snapshots for the configured windows; reports/basin_snapshots.md. No GUDHI needed."""
    import pandas as pd
    from . import basins as bs
    cfg = config_mod.load()
    d = cfg.data / "derived" / "basins"
    d.mkdir(parents=True, exist_ok=True)
    snaps = [tuple(x) for x in cfg["basins"]["snapshots"]]
    L = ["# Basin snapshots (steepest-ascent watershed)\n", "_Generated by `tda-panel basins`. HIV diagnoses. Basins are recomputed in each window "
         "(they move); they are descriptive units, not the event-study units. Definitions: `src/tda_panel/basins.py`._\n"]
    for g in _geos(cfg, geo):
        tag = g.replace(":", "_")
        for sid in cfg["basins"]["smoothing"]:
            A, B = zip(*(bs.snapshot(cfg, g, sid, w, y) for w, y in snaps))
            A, B = pd.concat(A, ignore_index=True), pd.concat(B, ignore_index=True)
            A.to_parquet(d / f"basin_assignment_{tag}_{sid}.parquet", index=False)
            B.to_parquet(d / f"basin_table_{tag}_{sid}.parquet", index=False)
            T = bs.transitions(A[~A.is_buffer])
            T.to_csv(cfg.path("reports", "spike", f"basin_transitions_{tag}_{sid}.csv"), index=False)
            typer.echo(f"{g} {sid}: basins per snapshot {B.groupby('year').size().to_dict()}")
            if sid != "eb_global":
                continue
            L.append(f"## `{g}` — global EB\n")
            Bc = B[~B.peak_is_buffer.astype(bool)]
            rows = []
            for (y, w), b in Bc.groupby(["year", "window"]):
                e = b[b.ehe_counties > 0]
                rows.append({"window": f"{y - w + 1}–{y}", "basins": len(b), "median counties per basin": f"{b.counties.median():.0f}",
                             "largest basin (share of pop)": f"{b.peak_name.iloc[0]} ({b.pop13.iloc[0] / b.pop13.sum():.1%})",
                             "basins with an EHE county": len(e), "median treated share in those": f"{e.share_pop_ehe_county.median():.2f}",
                             "EHE counties sharing a basin": int(e.loc[e.ehe_counties > 1, "ehe_counties"].sum()),
                             "basins with no EHE of any kind": int((b.share_pop_ehe_any == 0).sum()),
                             "…their share of population": f"{b.loc[b.share_pop_ehe_any == 0, 'pop13'].sum() / b.pop13.sum():.1%}",
                             "basins seeded by a zero-count peak": int((b.peak_status == "zero").sum()),
                             "basins with peak pop < 20k": int((b.peak_pop13 < 20000).sum())})
            if not rows:                                   # e.g. state:09: the CT supervertex is never a peak, every basin drains to the buffer
                L.append("No basin has its peak inside the state in any snapshot.\n")
                continue
            L.append(pd.DataFrame(rows).set_index("window").T.reset_index().rename(columns={"index": ""}).to_markdown(index=False, floatfmt=".2f") + "\n")
            L.append("Stability between consecutive snapshots (core counties):\n")
            L.append(T.astype({"from": int, "to": int, "peaks_from": int, "peaks_to": int, "peaks_in_both": int}).to_markdown(index=False, floatfmt=".3f") + "\n")
            Ae = A[A.ehe_county & ~A.is_buffer]
            if len(Ae):
                names = dict(zip(Bc.basin_peak_fips, Bc.peak_name))
                own = pd.read_parquet(cfg.data / "derived" / "geo" / tag / "vertices.parquet").set_index("fips").name
                wide = Ae.assign(win=(Ae.year - Ae.window + 1).astype(str) + "–" + Ae.year.astype(str), bp=Ae.basin_peak_fips.map(names)).pivot(index="fips", columns="win", values="bp")
                wide.insert(0, "EHE county", wide.index.map(own))
                wide["distinct basin peaks"] = wide.drop(columns="EHE county").nunique(axis=1)
                wide.to_csv(cfg.path("reports", "spike", f"ehe_basin_membership_{tag}.csv"))
                L.append(f"Which basin each EHE county belongs to, by snapshot ({int((wide['distinct basin peaks'] == 1).sum())} of {len(wide)} keep the same basin peak throughout):\n")
                L.append(wide.reset_index(drop=True).to_markdown(index=False) + "\n")
    if geo == "all" or reports:
        cfg.path("reports", "basin_snapshots.md").write_text("\n".join(L), encoding="utf-8")


@app.command("pairs")
def pairs(bounds: bool = typer.Option(True, help="Also compute prominence with suppressed counts at 1 and at 4 (slower)."),
          geo: str = typer.Option("all", help=GEO_HELP)) -> None:
    """Fixed peak-col pairs from the pre-period diagram and the pair panel for every year. No GUDHI needed."""
    import pandas as pd
    from . import fixed_pairs as fp
    cfg = config_mod.load()
    d = cfg.data / "derived" / "pairs"
    d.mkdir(parents=True, exist_ok=True)
    for g in _geos(cfg, geo):
        tag = g.replace(":", "_")
        P = fp.define_pairs(cfg, g)
        P.to_parquet(d / f"fixed_pairs_{tag}.parquet", index=False)
        panel = pd.concat([fp.pair_panel(cfg, g, P, w, bounds) for w in (1, 3)], ignore_index=True)
        panel.to_parquet(d / f"pair_panel_{tag}.parquet", index=False)
        a = panel[panel.window == 1]
        typer.echo(f"{g}: {len(P)} pairs ({int(P.peak_ehe_county.sum())} with an EHE peak); panel {len(panel):,} rows; "
                   f"pairing holds in {a.pairing_holds.mean():.0%} of annual pair-years")


@app.command("vineyards")
def vineyards(geo: str = typer.Option("all", help=GEO_HELP), reports: bool = typer.Option(False, help=REPORTS_HELP)) -> None:
    """Merge trees (union-find, checked against the stored diagrams) and vineyards for every geography, EB method and window."""
    from . import vineyards as vy
    cfg = config_mod.load()
    dv, dm = cfg.data / "derived" / "vineyards", cfg.data / "derived" / "merge_trees"
    dv.mkdir(parents=True, exist_ok=True)
    dm.mkdir(parents=True, exist_ok=True)
    tables = {}
    for g in _geos(cfg, geo):
        tag = g.replace(":", "_")
        for sid in ("eb_global", "eb_local"):
            for w in cfg["years"]["pooling_windows"]:
                T = vy.merge_trees(cfg, g, sid, w)
                T.to_parquet(dm / f"merge_trees_{tag}_{sid}_w{w}.parquet", index=False)
                V = vy.vineyard(cfg, g, sid, w, T)
                V.to_parquet(dv / f"vineyards_{tag}_{sid}_w{w}.parquet", index=False)
                tables[(g, sid, w)] = V
                typer.echo(f"{g} {sid} w{w}: {V.vine_id.nunique():,} vines, {len(V):,} rows, events {V.event.value_counts().to_dict()}")
    if geo == "all" or reports:
        cfg.path("reports", "vineyards.md").write_text(vy.report(cfg, tables), encoding="utf-8")
        typer.echo("wrote reports/vineyards.md")


@app.command("wildboot")
def wildboot(window: int = typer.Option(1), b: int = typer.Option(9999, help="draws for the joint tests"),
             b_single: int = typer.Option(1999, help="draws for each single coefficient")) -> None:
    """Wild cluster (restricted) bootstrap p-values for the fixed-pair event study. Checks its regression against the R output first."""
    import pandas as pd
    from . import inference as inf
    cfg = config_mod.load()
    geo = "national_conus"
    d = cfg.data / "derived" / "event_study"
    d.mkdir(parents=True, exist_ok=True)
    tests, coefs = inf.run(cfg, geo, window, b, b_single)
    r = d / f"event_study_coefs_{geo}_w{window}.parquet"
    if r.exists():
        typer.echo("agreement with fixest (coefficients and standard errors):")
        typer.echo(inf.check_against_r(coefs, pd.read_parquet(r)).to_string(index=False))
    else:
        typer.echo("R output not found: coefficients NOT checked against fixest")
    tests.to_parquet(d / f"event_study_wildboot_{geo}_w{window}.parquet", index=False)
    j = tests[tests.test.isin(["pre", "post"])]
    typer.echo(j[["spec", "test", "stat", "p_analytic", "p_wild", "n_treated_pairs", "n_treated_clusters"]].round(4).to_string(index=False))


@app.command("bootstrap")
def bootstrap(b: int = typer.Option(0, help="replicates; 0 = config bootstrap.B"), processes: int = typer.Option(1),
              budget: float = typer.Option(0.0, help="stop after this many seconds and keep what is done; 0 = no limit")) -> None:
    """Parametric bootstrap of the annual global-EB surface: fixed-pair prominence, pairing stability, bottleneck distance to
    the point estimate (needs GUDHI; left missing without it), and event-study coefficients. Slow: about 6 s per replicate.
    Replicates are cached in Data/interim/bootstrap_cache/, so an interrupted run resumes where it stopped."""
    from . import bootstrap as bs
    cfg = config_mod.load()
    geo = "national_conus"
    d = cfg.data / "derived" / "bootstrap"
    d.mkdir(parents=True, exist_ok=True)
    res = bs.run(cfg, geo, b or None, processes=processes, budget_seconds=budget or None)
    if res is None:
        raise typer.Exit(code=3)
    draws, summ, dist, es = res
    for name, df in (("draws", draws), ("pair_summary", summ), ("distance", dist), ("event_study", es)):
        df.to_parquet(d / f"boot_{name}_{geo}_w1.parquet", index=False)
    typer.echo(f"{draws.b.nunique()} replicates; median sd of fixed-pair prominence {summ.boot_sd.median():.3f}; "
               f"median bottleneck distance to the point estimate {dist.bottleneck_h0.median():.3f}")


@app.command("distances")
def distances(geo: str = typer.Option("all", help=GEO_HELP), reports: bool = typer.Option(False, help=REPORTS_HELP)) -> None:
    """Year x year distances between diagrams (H0, H1; bottleneck, 2-Wasserstein) and robustness to the complex. Needs GUDHI."""
    import pandas as pd
    from . import distances as ds
    cfg = config_mod.load()
    d = cfg.data / "derived" / "distances"
    d.mkdir(parents=True, exist_ok=True)
    tables, robust = {}, {}
    for g in _geos(cfg, geo):
        tag = g.replace(":", "_")
        for sid in ("eb_global", "eb_local"):
            for w in cfg["years"]["pooling_windows"]:
                t = ds.year_year(cfg, g, sid, w)
                t.to_parquet(d / f"distances_{tag}_{sid}_w{w}.parquet", index=False)
                tables[(g, sid, w)] = t
                typer.echo(f"{g} {sid} w{w}: {len(t):,} rows")
        robust[g] = ds.robustness(cfg, g)
        robust[g].to_parquet(d / f"robustness_complex_{tag}.parquet", index=False)
    if geo != "all" and not reports:
        return
    f = cfg.data / "derived" / "bootstrap" / "boot_distance_national_conus_w1.parquet"
    floor = float(pd.read_parquet(f).bottleneck_h0.median()) if f.exists() else None
    cfg.path("reports", "distances.md").write_text(ds.report(cfg, tables, robust, floor), encoding="utf-8")
    typer.echo("wrote reports/distances.md")


if __name__ == "__main__":
    app()
