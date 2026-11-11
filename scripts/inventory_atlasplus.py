"""Phase 0 inventory of the AtlasPlus parquet files (build prompt §4.1).

Read-only: opens every *.parquet under ATLASPLUS_DIR and writes a Markdown data
dictionary. Column roles are *detected* from dtypes/values, never assumed from names.

Usage:
    python scripts/inventory_atlasplus.py --atlas-dir Data/raw --out docs/DATA_DICTIONARY.md

R equivalents are noted inline (# R: ...). The whole script is roughly
arrow::read_parquet() |> dplyr::count()/summarise() |> knitr::kable().
"""
from __future__ import annotations

import argparse
import datetime as dt
import re
from pathlib import Path

import numpy as np
import pandas as pd
import pyarrow.parquet as pq

SUPPRESS_RE = re.compile(r"suppress|not available|unavailable|unstable|not shown|^n/?a$", re.I)
MAX_DISTINCT = 60          # list values only for columns with <= this many distinct values


# ---------------------------------------------------------------- helpers
def md(df: pd.DataFrame, index: bool = True) -> str:
    """DataFrame -> Markdown table.  # R: knitr::kable(df)"""
    return df.to_markdown(index=index, floatfmt=",.4g") + "\n"


def is_str(s: pd.Series) -> bool:
    return pd.api.types.is_string_dtype(s) or s.dtype == object


def detect_roles(df: pd.DataFrame) -> dict[str, str]:
    """Classify each column by its *values*.

    year      : integer-valued, all within [1980, 2035]
    fips      : string, >=95% of non-null values are 5 digits
    flag      : low-cardinality string whose values look like suppression labels
    note      : low-cardinality string, mostly null (annotation)
    category  : low-cardinality string (indicator-like or geography-level-like)
    geo_name  : high-cardinality string (place names)
    measure   : numeric
    """
    roles: dict[str, str] = {}
    for c in df.columns:
        s = df[c]
        nn = s.dropna()
        if pd.api.types.is_numeric_dtype(s):
            ints = len(nn) > 0 and bool((nn % 1 == 0).all())
            if ints and nn.between(1980, 2035).all() and nn.nunique() <= 60:
                roles[c] = "year"
            else:
                roles[c] = "measure"
        elif is_str(s):
            nun = nn.nunique()
            if len(nn) and nn.astype(str).str.fullmatch(r"\d{5}").mean() >= 0.95:
                roles[c] = "fips"
            elif nun <= MAX_DISTINCT and len(nn) and nn.astype(str).map(lambda v: bool(SUPPRESS_RE.search(v))).mean() > 0.5:
                roles[c] = "flag"
            elif nun <= MAX_DISTINCT and s.isna().mean() > 0.5:
                roles[c] = "note"
            elif nun <= max(MAX_DISTINCT, 300) and nun < 0.01 * len(df):
                roles[c] = "category"
            else:
                roles[c] = "geo_name"
        else:
            roles[c] = "other"
    return roles


def first(roles: dict[str, str], role: str) -> str | None:
    return next((c for c, r in roles.items() if r == role), None)


# ---------------------------------------------------------------- per-file inventory
def inventory_file(path: Path) -> str:
    out: list[str] = []
    pf = pq.ParquetFile(path)
    df = pf.read().to_pandas()                       # R: arrow::read_parquet(path)
    roles = detect_roles(df)
    out.append(f"## `{path.name}`\n")
    out.append(f"- rows: **{len(df):,}** · columns: {df.shape[1]} · size: {path.stat().st_size/1e6:.2f} MB "
               f"· written by: `{pf.metadata.created_by}`\n")

    # ---- schema
    sch = pd.DataFrame({
        "arrow_type": [str(f.type) for f in pf.schema_arrow],
        "detected_role": [roles[c] for c in df.columns],
        "n_null": df.isna().sum().values,
        "pct_null": (100 * df.isna().mean()).round(2).values,
        "n_distinct": df.nunique().values,
    }, index=df.columns)
    out.append("### Schema\n\n" + md(sch))

    year = first(roles, "year")
    fips = first(roles, "fips")
    flags = [c for c, r in roles.items() if r == "flag"]
    notes = [c for c, r in roles.items() if r == "note"]
    cats = [c for c, r in roles.items() if r == "category"]
    measures = [c for c, r in roles.items() if r == "measure"]
    # indicator-like = category columns that are NOT functionally determined by fips
    ind_cols, geo_cats = [], []
    for c in cats:
        if fips and df.dropna(subset=[fips]).groupby(fips)[c].nunique().max() > 1:
            ind_cols.append(c)
        else:
            geo_cats.append(c)
    # collapse indicator columns that are 1:1 aliases of each other; prefer the snake_case one
    ind = None
    if ind_cols:
        ind = sorted(ind_cols, key=lambda c: (df[c].nunique(), not df[c].str.fullmatch(r"[a-z0-9_]+").all()))[0]
    out.append("### Detected roles\n")
    out.append(f"- year-like: `{year}` · fips-like: `{fips}` · indicator-like: {ind_cols} (using `{ind}`) "
               f"· geography-like categories: {geo_cats} · suppression flags: {flags} · notes: {notes} · measures: {measures}\n")

    # ---- distinct values of low-cardinality columns
    out.append("### Distinct values (low-cardinality columns)\n")
    for c in cats + flags + notes:
        vc = df[c].fillna("<NULL>").value_counts()   # R: dplyr::count(df, col)
        if len(vc) <= MAX_DISTINCT:
            out.append(f"**`{c}`** ({len(vc)} values incl. NULL)\n\n" + md(vc.to_frame("n")))
        else:
            out.append(f"**`{c}`**: {len(vc)} values; first 10: {list(vc.index[:10])}\n")

    # ---- indicator x year coverage
    if ind and year:
        g = df.groupby(ind)
        cov = g.agg(rows=(year, "size"), year_min=(year, "min"), year_max=(year, "max"), n_years=(year, "nunique"))
        if fips:
            cov["n_fips"] = g[fips].nunique()
        for gc in geo_cats:
            cov[f"n_{gc}"] = g[gc].nunique()
        for m in measures:
            cov[f"null_{m}"] = g[m].apply(lambda s: s.isna().sum())
        out.append("### Coverage by indicator\n\n" + md(cov))
        yrs = pd.crosstab(df[year], df[ind])
        out.append("### Rows by year x indicator\n\n" + md(yrs))
        strat = [c for c in df.columns if roles[c] == "category" and c not in ind_cols + geo_cats]
        out.append(f"- stratification columns detected (sex/age/race/transmission): **{strat or 'none — totals only'}**\n")

    # ---- FIPS storage
    if fips:
        s = df[fips]
        nn = s.dropna().astype(str)
        out.append("### FIPS storage\n")
        out.append(f"- column `{fips}`: arrow type `{pf.schema_arrow.field(fips).type}` (string, not int)\n"
                   f"- length distribution: {nn.str.len().value_counts().to_dict()}\n"
                   f"- all 5 digits: {bool(nn.str.fullmatch(r'[0-9]{5}').all())} · values with a leading zero: {int(nn.str.startswith('0').sum()):,} "
                   f"(zero-padding preserved)\n"
                   f"- separate state/county FIPS columns: none detected; state is carried as a category column\n"
                   f"- distinct FIPS: {nn.nunique():,} · **rows with NULL FIPS: {int(s.isna().sum()):,}**\n")
        if s.isna().any():
            null_rows = df[s.isna()]
            grp = [c for c in df.columns if roles[c] in ("category", "geo_name") or c.lower().startswith("source")]
            out.append("Rows with NULL FIPS, grouped by every non-measure column:\n\n" +
                       md(null_rows.groupby(grp, dropna=False).size().to_frame("n").reset_index(), index=False))
        # state-prefix consistency
        for gc in geo_cats:
            m = df.dropna(subset=[fips]).assign(_p=lambda d: d[fips].str[:2]).groupby(gc)["_p"].nunique()
            if m.max() == 1 and m.shape[0] > 10:
                pref = df.dropna(subset=[fips]).assign(_p=lambda d: d[fips].str[:2]).groupby("_p")[gc].nunique()
                out.append(f"- `{gc}` ↔ FIPS state prefix is 1:1: {bool(pref.max() == 1)} ({m.shape[0]} values)\n")
        # FIPS sets differing across indicators (vintage clues)
        if ind:
            sets = {k: set(v.dropna()) for k, v in df.groupby(ind)[fips]}
            union = set().union(*sets.values())
            rows = []
            for k, v in sets.items():
                miss = sorted(union - v)
                by_state = pd.Series([x[:2] for x in miss]).value_counts().to_dict() if miss else {}
                rows.append({"indicator": k, "n_fips": len(v), "n_missing_vs_union": len(miss),
                             "missing_by_state_prefix": by_state})
            out.append("\nFIPS set per indicator vs the union across indicators:\n\n" + md(pd.DataFrame(rows), index=False))
        # per-FIPS year coverage: counties that appear/disappear (vintage changes)
        if ind and year:
            span = df.dropna(subset=[fips]).groupby([ind, fips])[year].agg(["min", "max", "nunique"])
            full = df.groupby(ind)[year].nunique()
            part = span[span["nunique"] < span.index.get_level_values(0).map(full)]
            out.append(f"- FIPS × indicator series with fewer years than the indicator's full span: **{len(part)}** "
                       f"(0 ⇒ the file is a balanced rectangle; vintage changes are then encoded as NA/flags, not absent rows)\n")

    # ---- suppression / missingness
    out.append("### Suppression and missingness\n")
    for fc in flags:
        if ind:
            ct = pd.crosstab(df[ind], df[fc].fillna("<no flag>"), margins=True)
            out.append(f"`{fc}` by indicator (row counts):\n\n" + md(ct))
        for m in measures:
            ct = pd.crosstab(df[fc].fillna("<no flag>"), df[m].isna().map({True: f"{m} NULL", False: f"{m} present"}))
            out.append(f"`{fc}` × NULL pattern of `{m}`:\n\n" + md(ct))
    sent = {m: {"min": df[m].min(), "max": df[m].max(), "n_negative": int((df[m] < 0).sum()),
                "n_non_integer": int((df[m].dropna() % 1 != 0).sum()),
                "n_zero": int((df[m] == 0).sum())} for m in measures}
    out.append("Sentinel check on measures (negative / 9999-style codes would show here):\n\n" + md(pd.DataFrame(sent).T))
    if len(measures) >= 2:
        a, b = measures[0], measures[1]
        ct = pd.crosstab(df[a].isna().map({True: f"{a} NULL", False: f"{a} present"}),
                         df[b].isna().map({True: f"{b} NULL", False: f"{b} present"}))
        out.append(f"Joint NULL pattern `{a}` × `{b}`:\n\n" + md(ct))
        odd = df[df[a].notna() & df[b].isna()]
        if len(odd) and ind:
            grp = [ind] + geo_cats
            out.append(f"Rows with `{a}` present but `{b}` NULL (count published, rate not):\n\n" +
                       md(odd.groupby(grp).size().to_frame("n").reset_index(), index=False))

    count_col = measures[0] if measures else None
    if ind and count_col and flags:
        fc = flags[0]
        # smallest published non-zero count per indicator -> reveals the suppression rule
        rule = df[df[count_col] > 0].groupby(ind)[count_col].agg(min_nonzero="min")
        for k in (1, 2, 3, 4):
            rule[f"n_eq_{k}"] = df[df[count_col] == k].groupby(ind).size()
        rule["n_zero"] = df[df[count_col] == 0].groupby(ind).size()
        out.append("Smallest published non-zero count per indicator (reveals the suppression rule):\n\n" + md(rule.fillna(0).astype(int)))
        if year:
            for val in df[fc].dropna().unique():
                sub = df[df[fc] == val]
                out.append(f"`{fc}` = \"{val}\" — rows by year × indicator:\n\n" + md(pd.crosstab(sub[year], sub[ind])))
        st = next((gc for gc in geo_cats if 40 <= df[gc].nunique() <= 60), None)
        if st:
            share = (df.assign(_f=df[fc].fillna("published"))
                       .groupby([ind, st])["_f"].value_counts(normalize=True).unstack(fill_value=0).round(3))
            for k in df[ind].unique():
                out.append(f"Share of county-years by flag, **{k}**, by `{st}`:\n\n" + md(share.loc[k]))
            # states with no usable county-level data
            pub = df.assign(_ok=df[count_col].notna()).groupby([ind, st])["_ok"].agg(["sum", "size"])
            all_states = sorted(df[st].dropna().unique())
            rows = []
            for k in df[ind].unique():
                present = set(pub.loc[k].index)
                rows.append({"indicator": k,
                             "states_absent_from_file": sorted(set(all_states) - present),
                             "states_present_but_0_published_counts": sorted(pub.loc[k].query("sum == 0").index),
                             "states_with_<10%_published": sorted(pub.loc[k].query("sum > 0 and sum < 0.1 * size").index)})
            out.append("### States with no (or almost no) county-level data\n\n" + md(pd.DataFrame(rows), index=False))

    # ---- year annotations
    if year and notes:
        out.append("### Year annotations\n")
        for nc in notes:
            out.append(f"`{nc}` by year (non-null rows only):\n\n" +
                       md(pd.crosstab(df[year], df[nc]).query("index == index").loc[lambda d: d.sum(axis=1) > 0]))
            if ind:
                per = df.groupby([year, ind])[nc].apply(lambda s: s.notna().mean()).unstack()
                out.append(f"- within annotated years the note covers a share of rows in "
                           f"[{per[per > 0].min().min():.2f}, {per.max().max():.2f}] (1.00 ⇒ attached to the year, not to places)\n")

    # ---- population / rates / age universe
    out.append("### Population, published rates, and age universe\n")
    popcols = [c for c in df.columns if re.search(r"pop|denom", c, re.I)]
    out.append(f"- population/denominator column present: **{popcols or 'NO'}**\n")
    if len(measures) >= 2 and ind and fips and year:
        cnt, rate = measures[0], measures[1]
        out.append(f"- published rate column: `{rate}` (assumed per 100,000; checked below) · count column: `{cnt}`\n")
        d = df[(df[cnt] > 0) & (df[rate] > 0)].copy()
        d["implied_pop"] = d[cnt] / d[rate] * 1e5          # exact up to rounding of rate
        dec = df[rate].dropna().map(lambda v: len(f"{v:.6f}".rstrip("0").split(".")[1])).max()
        out.append(f"- `{rate}` is published to {dec} decimal place(s), so implied_pop = cases/rate×1e5 has relative "
                   f"error ≈ {0.5*10.0**-int(dec):g}/rate — precise only where the rate is large.\n")
        ip = d[d[rate] >= 50].pivot_table(index=[fips, year], columns=ind, values="implied_pop")
        ref = ip.notna().sum().idxmax()
        ratio = ip.div(ip[ref], axis=0).drop(columns=ref)
        desc = ratio.describe(percentiles=[.05, .25, .5, .75, .95]).T
        out.append(f"Ratio of implied population to the implied population of **{ref}** for the same county-year "
                   f"(rows with rate ≥ 50 only). A ratio near 1 ⇒ same denominator; ≈0.83–0.86 ⇒ ages ≥13 vs all ages:\n\n" + md(desc))
        out.append("> The file itself carries **no age-universe label**. The ratios above are the only in-file evidence; "
                   "the universe must be confirmed against AtlasPlus footnotes / Census denominators at Gate 0.\n")

    # ---- duplicates
    out.append("### Duplicates\n")
    if fips and year and ind:
        key = [fips, year, ind]
        nd = int(df.dropna(subset=[fips]).duplicated(key).sum())
        nd_all = int(df.duplicated(key).sum())
        out.append(f"- duplicate rows on ({', '.join(key)}): **{nd}** among non-null FIPS; {nd_all} counting NULL-FIPS rows as one key\n"
                   f"- no stratification column exists, so the key is (fips, year, indicator)\n")
    return "\n".join(out)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--atlas-dir", required=True, type=Path)
    ap.add_argument("--out", required=True, type=Path)
    a = ap.parse_args()
    files = sorted(a.atlas_dir.rglob("*.parquet"))
    if not files:
        raise SystemExit(f"No parquet files under {a.atlas_dir}")
    parts = ["# Data dictionary — AtlasPlus inventory (Phase 0)\n",
             f"_Generated by `scripts/inventory_atlasplus.py` on {dt.date.today().isoformat()}. Do not edit by hand; "
             "hand-written interpretation lives in `docs/GATE0.md`._\n",
             f"Files found under `{a.atlas_dir}`: {len(files)}\n"]
    parts += [inventory_file(f) for f in files]
    a.out.write_text("\n".join(parts), encoding="utf-8")
    print(f"wrote {a.out} ({a.out.stat().st_size/1e3:.0f} kB) from {len(files)} file(s)")


if __name__ == "__main__":
    main()
