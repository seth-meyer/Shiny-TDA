"""Phase 0: the inventory must detect column roles from values, not names (build prompt §4.1)."""
import importlib.util
from pathlib import Path

import pandas as pd

_spec = importlib.util.spec_from_file_location(
    "inventory_atlasplus", Path(__file__).parents[1] / "scripts" / "inventory_atlasplus.py")
inv = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(inv)


def _toy() -> pd.DataFrame:
    n = 400
    return pd.DataFrame({
        "a": [f"{i % 40 + 1000:05d}" for i in range(n)],              # 5-digit codes with leading zero
        "b": [2008 + i % 10 for i in range(n)],                        # years
        "c": [float(i % 7) if i % 9 else None for i in range(n)],      # counts with NULLs
        "d": [None if i % 9 else "Data suppressed" for i in range(n)], # suppression flag
        "e": ["x" if i % 2 else "y" for i in range(n)],                # indicator
    })


def test_roles_detected_from_values_not_names():
    roles = inv.detect_roles(_toy())
    assert roles == {"a": "fips", "b": "year", "c": "measure", "d": "flag", "e": "category"}


def test_fips_role_requires_five_digits():
    df = _toy().assign(a=lambda d: d.a.str[1:])                        # 4-digit strings: leading zero lost
    assert inv.detect_roles(df)["a"] != "fips"
