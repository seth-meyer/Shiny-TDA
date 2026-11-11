"""Project configuration loaded from config/project.yaml.  # R: yaml::read_yaml()"""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any

import yaml

ROOT = Path(__file__).resolve().parents[2]


@dataclass(frozen=True)
class Config:
    raw: dict[str, Any]
    root: Path = ROOT

    def __getitem__(self, key: str) -> Any:
        return self.raw[key]

    def path(self, *parts: str) -> Path:
        return self.root.joinpath(*parts)

    @property
    def atlas_parquet(self) -> Path:
        return self.root / self.raw["paths"]["atlasplus_dir"] / "atlas_all.parquet"

    @property
    def data(self) -> Path:
        return self.root / self.raw["paths"]["data_root"]

    @property
    def ref(self) -> Path:
        return self.data / "reference"


def load(path: Path | None = None) -> Config:
    path = path or ROOT / "config" / "project.yaml"
    cfg = Config(yaml.safe_load(path.read_text()))
    y = cfg["years"]
    lo, hi = y["pre_period_window"]
    if set(range(lo, hi + 1)) & set(y["ehe_selection_years"]):          # D8 guard (test 14)
        raise ValueError("pre_period_window overlaps ehe_selection_years")
    return cfg
