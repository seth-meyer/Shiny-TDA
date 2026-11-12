"""Phase 3 driver: smoothed f -> persistence diagrams (H0 + H1) for every geography, method, window, indicator, year."""
from __future__ import annotations

import pandas as pd

from . import persistence as ps
from .config import Config
from .geography import geo_dir

KEYS = ["geo_id", "smoothing_id", "window", "year", "indicator"]
COLUMNS = KEYS + ["dim", "birth", "death", "persistence", "essential", "birth_fips", "death_fips", "birth_simplex", "death_simplex",
                  "class_id", "artifact", "zero_persistence", "f_median", "birth_is_buffer", "birth_status", "death_status", "complex"]


def load_f(cfg: Config, geo_id: str, smoothing_id: str, window: int) -> pd.DataFrame:
    tag = geo_id.replace(":", "_")
    return pd.read_parquet(cfg.data / "derived" / "smoothed" / f"smoothed_{smoothing_id}_w{window}_{tag}.parquet",
                           columns=["vertex_index", "fips", "indicator", "year", "f", "obs_status"])


def persist_geo(cfg: Config, geo_id: str, smoothing_id: str, window: int, complex_kind: str = "nerve") -> pd.DataFrame:
    d = geo_dir(cfg, geo_id)
    verts, edges, tri = (pd.read_parquet(d / f"{k}.parquet") for k in ("vertices", "edges", "triangles"))
    sm = load_f(cfg, geo_id, smoothing_id, window)
    out = []
    for (ind, year), g in sm.groupby(["indicator", "year"], sort=True):
        g = g.sort_values("vertex_index")
        assert list(g.fips) == list(verts.fips), "smoothed table does not cover the vertex set in order"
        t = ps.diagram_table(g.f.to_numpy(), verts, edges, tri, g.obs_status.to_numpy(), complex_kind)
        for k, v in zip(KEYS, (geo_id, smoothing_id, window, year, ind)):
            t[k] = v
        t["complex"] = complex_kind
        out.append(t)
    res = pd.concat(out, ignore_index=True)[COLUMNS]
    assert (res.loc[~res.essential, "persistence"] >= 0).all()
    assert res[(res.dim == 0) & res.essential].groupby(["indicator", "year"]).size().eq(1).all(), "expected exactly one essential H0 class"
    assert not res.duplicated(KEYS + ["class_id"]).any()
    return res
