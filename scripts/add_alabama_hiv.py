"""One-off: append the Alabama HIV AtlasPlus export to Data/raw/atlas_all.parquet.

Done on Seth's explicit instruction (2026-11-11); see docs/DECISIONS.md P0-d. This is the ONLY
script allowed to write to the raw parquet. It is idempotent: it refuses to run if Alabama HIV
rows are already present. A byte-for-byte backup is written first.

    python scripts/add_alabama_hiv.py --raw-dir Data/raw --csv "AP AL HIV 2017-2024.csv"

# R: readr::read_csv(skip = n) |> mutate(...) |> bind_rows(old, .) |> arrow::write_parquet()
"""
from __future__ import annotations

import argparse
import shutil
from pathlib import Path

import numpy as np
import pandas as pd
import pyarrow as pa
import pyarrow.parquet as pq

FLAGS = {"Data suppressed", "Data not available"}
DISEASE = {"HIV diagnoses": "hiv_diagnoses", "HIV prevalence": "hiv_prevalence"}


def read_atlas_csv(path: Path) -> pd.DataFrame:
    lines = path.read_text(encoding="utf-8-sig").splitlines()
    start = next(i for i, l in enumerate(lines) if l.startswith("Indicator,Year,Geography,FIPS,"))
    df = pd.read_csv(path, skiprows=start, dtype=str, encoding="utf-8-sig", keep_default_na=False)
    df.columns = ["indicator", "year_raw", "geography", "fips", "cases_raw", "rate_raw"]
    return df


def to_canonical(df: pd.DataFrame, source_file: str) -> pd.DataFrame:
    out = pd.DataFrame({"indicator": df.indicator})
    out.insert(0, "disease", df.indicator.map(DISEASE))
    out["state"] = df.geography.str[-2:]
    out["geo_level"] = "county"
    out["geography"] = df.geography
    out["fips"] = df.fips
    yr = df.year_raw.str.extract(r"^(\d{4})\s*(?:\((.+)\))?$")
    out["year"] = yr[0].astype("Int64")
    is_flag = df.cases_raw.isin(FLAGS)
    num = lambda s: pd.to_numeric(s.str.replace(",", "", regex=False), errors="raise")
    out["cases"] = num(df.cases_raw.where(~is_flag)).astype("float64")
    out["rate"] = num(df.rate_raw.where(~df.rate_raw.isin(FLAGS) & (df.rate_raw != ""))).astype("float64")
    out["year_note"] = yr[1].where(yr[1].notna(), None)
    out["cases_flag"] = df.cases_raw.where(is_flag, None)
    out["source_file"] = source_file
    # hard checks: nothing unparsed, nothing unexpected
    assert out.disease.notna().all(), "unknown indicator label"
    assert (out.state == "AL").all() and out.fips.str.fullmatch(r"01\d{3}").all()
    assert out.year.notna().all()
    assert (out.cases.isna() == out.cases_flag.notna()).all()
    assert not out.duplicated(["fips", "year", "disease"]).any()
    return out


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--raw-dir", type=Path, required=True)
    ap.add_argument("--csv", required=True)
    a = ap.parse_args()
    pq_path = a.raw_dir / "atlas_all.parquet"
    pf = pq.ParquetFile(pq_path)
    schema = pf.schema_arrow
    old = pf.read().to_pandas()
    if ((old.state == "AL") & old.disease.isin(DISEASE.values())).any():
        raise SystemExit("Alabama HIV rows already present; nothing done.")

    new = to_canonical(read_atlas_csv(a.raw_dir / a.csv), a.csv)[list(old.columns)]
    # 2020 annotation must match the convention already in the file
    note = old.loc[old.year == 2020, "year_note"].dropna().unique()
    assert set(new.loc[new.year == 2020, "year_note"].dropna()) <= set(note), "2020 note differs from existing convention"
    new.loc[new.year == 2020, "year_note"] = note[0]
    assert new.loc[new.year != 2020, "year_note"].isna().all()

    # original rows keep their exact order; Alabama HIV rows are appended at the end
    both = pd.concat([old, new], ignore_index=True)

    backup = a.raw_dir / "backup" / "atlas_all.parquet.pre-alabama.bak"
    backup.parent.mkdir(exist_ok=True)
    if not backup.exists():
        shutil.copy2(pq_path, backup)
    tbl = pa.Table.from_pandas(both, schema=schema, preserve_index=False)
    tmp = pq_path.with_suffix(".parquet.tmp")
    pq.write_table(tbl, tmp, compression=pf.metadata.row_group(0).column(0).compression.lower())
    # verify before replacing: every original row survives unchanged
    chk = pq.read_table(tmp).to_pandas()
    kept = chk[~((chk.state == "AL") & chk.disease.isin(DISEASE.values()))].reset_index(drop=True)
    pd.testing.assert_frame_equal(kept, old.reset_index(drop=True))
    tmp.replace(pq_path)
    print(f"added {len(new):,} rows ({new.fips.nunique()} counties, {new.year.min()}–{new.year.max()}); "
          f"{len(old):,} -> {len(both):,} rows; backup: {backup}")


if __name__ == "__main__":
    main()
