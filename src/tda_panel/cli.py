"""tda-panel CLI.  # R: think of each command as a targets::tar_target()."""
from __future__ import annotations

import typer

from . import config as config_mod

app = typer.Typer(add_completion=False, help="Topological panel analysis of county HIV data.")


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
def build_geo(force: bool = typer.Option(False, help="Recompute the cached US nerve.")) -> None:
    """Nerve + flag complexes for every geography spec, display GeoJSON, reports/adjacency_validation.md."""
    from . import geography, reports
    cfg = config_mod.load()
    us = geography.build_us_nerve(cfg, force=force)
    summaries = []
    for geo_id, spec in cfg["geographies"].items():
        if not isinstance(spec, dict):
            continue
        s = geography.build_geo(cfg, geo_id, us)
        geography.write_display_geojson(cfg, geo_id)
        summaries.append(s)
        typer.echo(f"{geo_id}: V={s['n_vertices']} E={s['n_edges']} T_nerve={s['n_triangles_nerve']} T_flag={s['n_triangles_flag']} "
                   f"betti_nerve={s['betti_nerve']} islands={len(s['islands'])}")
    cfg.path("reports").mkdir(exist_ok=True)
    cfg.path("reports", "adjacency_validation.md").write_text(reports.adjacency_validation(cfg, us, summaries), encoding="utf-8")


if __name__ == "__main__":
    app()
