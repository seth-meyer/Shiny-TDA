"""Merge-tree tables from an H0Result (behind `features.merge_tree`; needs Seth's `superlevel_h0`)."""
from __future__ import annotations

import pandas as pd

from .prominence import H0Result


def merge_tree_table(res: H0Result, fips) -> pd.DataFrame:
    """§5 schema rows: child_peak_fips, parent_peak_fips, merge_level, col_fips (caller adds the keys)."""
    mt = res.merge_tree
    return pd.DataFrame({"child_peak_fips": [fips[v] for v in mt.child_peak], "parent_peak_fips": [fips[v] for v in mt.parent_peak],
                         "merge_level": mt.merge_level.to_numpy(), "col_fips": [fips[v] for v in mt.col]})


def tree_signature(res: H0Result) -> frozenset:
    """The set of (child_peak, parent_peak) edges: two maps with the same H0 diagram can differ here (§3.3)."""
    return frozenset(zip(res.merge_tree.child_peak.astype(int), res.merge_tree.parent_peak.astype(int)))
