"""Raw AtlasPlus parquet -> canonical county-year panel (build prompt §4.2, mapping from docs/GATE0.md §3).

# R: arrow::read_parquet() |> dplyr::transmute(...) |> arrow::write_parquet()
"""
from __future__ import annotations

import geopandas as gpd
import pandas as pd

from . import denominators as den
from . import ehe as ehe_mod
from . import fips as fips_mod
from . import suppression as sp
from .config import Config

PANEL_COLUMNS = [
    "fips", "state_fips", "county_name", "state_abbr", "year", "indicator", "cases", "obs_status", "suppressed",
    "not_available", "suppression_label", "cases_lo", "cases_hi", "pop", "pop_universe", "denom_source", "pop_total_census",
    "rate_published_per100k", "rate_recomputed_per100k", "covid_regime", "ehe_county", "ehe_rural_state", "ehe_any",
    "source_file",
]


def target_fips(cfg: Config) -> pd.DataFrame:
    """2020-vintage county list (50 states + DC + PR) from the TIGER/Line file."""
    g = gpd.read_file(f"zip://{cfg.ref / 'tl_2020_us_county.zip'}", ignore_geometry=True)
    g = g[(g.STATEFP.astype(int) <= 56) | (g.STATEFP == "72")]
    return g[["GEOID", "STATEFP", "NAMELSAD"]].rename(columns={"GEOID": "fips", "STATEFP": "state_fips", "NAMELSAD": "name_2020"})


def build_panel(cfg: Config) -> dict[str, pd.DataFrame]:
    raw = pd.read_parquet(cfg.atlas_parquet)
    units = sp.build_unit_table(raw)                                   # DC fix, obs_status, bounds
    units = units.merge(
        raw.assign(fips=raw.fips.fillna("11001"))[["fips", "year", "disease", "rate", "source_file"]]
           .rename(columns={"disease": "indicator", "rate": "rate_published_per100k"}),
        on=["fips", "year", "indicator"], how="left", validate="1:1")
    units = units[units.indicator.isin(cfg["panel"]["indicators"])].copy()

    # Connecticut: planning regions (091xx) are set aside for the supervertex; legacy counties carry no data.
    is_ct = units.fips.str.startswith("09")
    ct_regions = units[is_ct & units.fips.str.fullmatch(r"091\d0")].copy()
    ct_legacy = units[is_ct & ~units.fips.isin(ct_regions.fips)]
    if ct_legacy.cases.notna().any():
        raise ValueError("legacy CT counties unexpectedly carry published counts")
    tgt = target_fips(cfg)
    if cfg["panel"]["include_ct"]:
        raise NotImplementedError("include_ct: true needs a planning-region geography (DECISIONS G0-3)")
    units = units[~is_ct]
    tgt_set = set(tgt.fips[tgt.state_fips != "09"])

    cw = fips_mod.load_crosswalk(cfg.ref / "fips_crosswalk.csv")
    units, cw_log = fips_mod.harmonize(units, cw, tgt_set)

    p = units.copy()
    p["state_fips"] = p.fips.str[:2]
    p["suppressed"] = p.obs_status == "suppressed"
    p["not_available"] = p.obs_status == "not_available"
    denom, state_share = den.build(p.assign(rate_published_per100k=p.rate_published_per100k),
                                   den.load_census_totals(cfg.root / cfg["paths"]["denominators"]))
    p = p.merge(denom.drop(columns="state_fips"), on=["fips", "year"], how="left", validate="m:1")
    p["rate_recomputed_per100k"] = (p.cases.astype("Float64") / p["pop"].astype("Float64") * 1e5).astype(float)
    p["covid_regime"] = p.year.isin(cfg["years"]["covid_regime"])
    p = ehe_mod.add_flags(p, ehe_mod.load_ehe(cfg.ref / "ehe_phase1.csv"))
    p = p[PANEL_COLUMNS].sort_values(["indicator", "fips", "year"]).reset_index(drop=True)

    # acceptance checks (Phase 1 / tests 9, 11)
    assert not p.duplicated(["fips", "year", "indicator"]).any()
    assert p.fips.str.fullmatch(r"\d{5}").all()
    missing = {ind: sorted(tgt_set - set(d.fips)) for ind, d in p.groupby("indicator")}
    assert not any(missing.values()), f"target counties absent from panel: {missing}"
    sizes = p.groupby(["indicator", "fips"]).year.nunique()
    assert sizes.nunique() == 1, "panel is not balanced"
    no_pop = p[p["pop"].isna()]
    if not set(no_pop.state_fips) <= {"02"}:                       # only Alaska may lack a denominator (out of scope for HIV)
        raise ValueError(f"missing denominators outside Alaska: {sorted(set(no_pop.fips[no_pop.state_fips != '02']))[:10]}")
    return {"panel": p, "ct_regions": ct_regions, "crosswalk_log": cw_log, "state_share": state_share}
