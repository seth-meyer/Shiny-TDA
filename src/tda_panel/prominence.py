"""H0 superlevel persistence by union-find, with the merge tree (build prompt §3.3).

UNION_FIND_MODE = seth_first: the body of `superlevel_h0` is Seth's to write. Everything else in the project
runs on GUDHI H0 (`persistence.lower_star_pairs`) until it exists; merge-tree features stay behind
`features.merge_tree` in config/project.yaml.
"""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd


@dataclass(frozen=True)
class H0Result:
    """Result of `superlevel_h0`.

    pairs       one row per FINITE class: peak (vertex), col (vertex), birth = f[peak], death = f[col],
                persistence = birth - death >= 0. Zero-persistence pairs are included.
    essential   one row per connected component: peak (its global maximum), birth = f[peak], death = -inf.
    merge_tree  one row per merge: child_peak, parent_peak, merge_level = f[col], col.
                `child_peak` is the peak whose class dies at this merge; `parent_peak` is the peak of the
                component that absorbs it (the elder). Every finite pair appears exactly once as a child.
    """
    pairs: pd.DataFrame
    essential: pd.DataFrame
    merge_tree: pd.DataFrame


def superlevel_h0(f: np.ndarray, edges: np.ndarray) -> H0Result:
    """Superlevel-set H0 persistence of f on a graph, by union-find, with the merge tree.

    Parameters
    ----------
    f : (n,) float array. f[v] is the value at vertex v. Must be finite.
    edges : (m, 2) int array of undirected edges (i, j), i != j. Duplicates and isolated vertices are allowed.

    Specification (§3.3)
    --------------------
    1. Order the vertices by f, highest first. Ties are broken deterministically by vertex index: among equal f,
       the LOWER index comes first (it is treated as the higher vertex). This is the same rule as
       `filtrations.entry_rank`, so results must agree with GUDHI exactly, including which vertex is the peak
       and which is the col.
    2. Add vertices one at a time in that order. When x is added it starts its own component with peak x, then is
       unioned with each neighbour that has already been added.
    3. Each time adding x joins two DIFFERENT components, the elder rule applies: the component whose peak is
       lower (in the step-1 order) dies at f[x]; x is its col. Record
           pairs:      (peak = dying peak, col = x, birth = f[peak], death = f[x])
           merge_tree: (child_peak = dying peak, parent_peak = surviving peak, merge_level = f[x], col = x)
       Note that x itself is a component (born at f[x]) at the moment it is added. If x has an already-added
       neighbour, x's own class dies immediately at f[x] with col x: a zero-persistence pair (peak = x, col = x).
       GUDHI reports no pair for such a vertex (a vertex that is not a local maximum creates no class in the
       lower-star filtration), so do NOT emit a pair for x itself: only local maxima (vertices with no
       already-added neighbour when they are inserted) are peaks.
    4. When x joins three or more components at once, process the merges so that the result does not depend on the
       order of x's neighbour list: all but the eldest die at f[x] with col x, and each one's parent_peak is the
       eldest of the components meeting at x.
    5. After all vertices are added, the peak of each remaining component is an essential class.

    Returns
    -------
    H0Result (see its docstring). All vertex references are integer vertex indices, not FIPS.

    Complexity target: O(m alpha(n) + n log n) with path compression and union by rank or size. Keep the peak of
    each component at its root (union by rank changes which vertex is the root, so store the peak separately).

    Tests: tests/test_prominence.py (skipped until this is implemented): agreement with GUDHI on random graphs,
    ties, isolated vertices, disconnected graphs, and the two-maps merge-tree example of §3.3.
    Derivation: docs/METHODS.md §H0 (pending) and build prompt §3.3.
    """
    raise NotImplementedError("Seth implements this — see docs/METHODS.md §H0 and tests/test_prominence.py")
