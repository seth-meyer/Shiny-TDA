"""FIPS harmonization to the 2020 county vintage (build prompt §4.3).

The AtlasPlus export is already largely in 2020+ codes (GATE0 F6). What remains is (a) retiring codes
that do not exist in the 2020 vintage and (b) refusing to pass anything unmapped.
Crosswalk: Data/reference/fips_crosswalk.csv, each row verified against the Census Bureau's
"Substantial Changes to Counties and County Equivalent Entities" (see SOURCES.md).
"""
from __future__ import annotations

import pandas as pd

ACTIONS = {"recode", "retire_split", "already_applied_upstream"}


def load_crosswalk(path) -> pd.DataFrame:
    cw = pd.read_csv(path, dtype={"from_fips": str, "to_fips": str})
    assert set(cw.action) <= ACTIONS, set(cw.action) - ACTIONS
    assert cw.from_fips.str.fullmatch(r"\d{5}").all() and cw.to_fips.str.fullmatch(r"\d{5}").all()
    return cw


def harmonize(df: pd.DataFrame, cw: pd.DataFrame, target_fips: set[str], count_col: str = "cases") -> tuple[pd.DataFrame, pd.DataFrame]:
    """Return (harmonized rows, log of what each crosswalk row did).

    recode                    from_fips -> to_fips, 1:1 (weight 1)
    retire_split              from_fips was split among several to_fips. Rows are retired ONLY if they carry no
                              published count (splitting a count needs population weights we do not have); otherwise raise.
    already_applied_upstream  from_fips must be absent from the data (CDC already recoded it); asserted.
    Afterwards every FIPS must be in `target_fips`, else raise.  No silent drops.
    """
    df = df.copy()
    log = []
    for (frm, action), rows in cw.groupby(["from_fips", "action"], sort=False):
        present = df.fips == frm
        n = int(present.sum())
        if action == "already_applied_upstream":
            if n:
                raise ValueError(f"{frm} should have been recoded upstream but has {n} rows")
            done = "absent from raw, as expected"
        elif action == "recode":
            (to,) = rows.to_fips
            if (df.fips == to).any() and n:
                raise ValueError(f"recode {frm}->{to} would create duplicate keys")
            df.loc[present, "fips"] = to
            done = f"recoded {n} rows"
        else:  # retire_split
            published = int(df.loc[present, count_col].notna().sum())
            if published:
                raise ValueError(f"{frm} has {published} published counts; a split needs weights (not available)")
            df = df[~present]
            done = f"retired {n} rows with no published count"
        log.append({"from_fips": frm, "to_fips": "|".join(rows.to_fips), "action": action, "rows_in_raw": n, "result": done})
    unmapped = sorted(set(df.fips) - set(target_fips))
    if unmapped:
        raise ValueError(f"FIPS not in the target vintage and not in the crosswalk: {unmapped}")
    return df, pd.DataFrame(log)
