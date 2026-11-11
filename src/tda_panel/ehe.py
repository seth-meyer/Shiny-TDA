"""EHE Phase I flags from Data/reference/ehe_phase1.csv (official HHS list; never typed from memory)."""
from __future__ import annotations

import pandas as pd

EXPECTED = {"county": 48, "district": 1, "municipio": 1, "state": 7}


def load_ehe(path) -> pd.DataFrame:
    ehe = pd.read_csv(path, dtype=str)
    counts = ehe.type.value_counts().to_dict()
    if counts != EXPECTED:
        raise ValueError(f"EHE list has {counts}, expected {EXPECTED}")
    assert ehe.fips.is_unique
    return ehe


def add_flags(df: pd.DataFrame, ehe: pd.DataFrame) -> pd.DataFrame:
    local = set(ehe.loc[ehe.type != "state", "fips"])
    states = set(ehe.loc[ehe.type == "state", "fips"].str[:2])
    out = df.copy()
    out["ehe_county"] = out.fips.isin(local)                   # 48 counties + DC + San Juan
    out["ehe_rural_state"] = out.fips.str[:2].isin(states)
    out["ehe_any"] = out.ehe_county | out.ehe_rural_state
    return out
