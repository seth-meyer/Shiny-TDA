"""H0 superlevel persistence by union-find, with the merge tree (build prompt §3.3).

UNION_FIND_MODE = claude_implements (switched by Seth, 2026-11-13). The stored diagrams still come from GUDHI
(`persistence.lower_star_pairs`); this module is the GUDHI-free route to the same H0 pairs and the only source of the
merge tree. `vineyards.merge_trees` asserts that the two agree on every stored diagram.

# R: no packaged equivalent that returns the merge tree. The union-find itself is a few lines with an integer `parent`
#    vector and a `find <- function(v) { while (parent[v] != v) v <- parent[v]; v }` helper.
"""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd

from . import filtrations as fl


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

    Tests: tests/test_prominence.py: agreement with GUDHI on random graphs,
    ties, isolated vertices, disconnected graphs, and the two-maps merge-tree example of §3.3.
    Derivation: build prompt §3.3.
    """
    f = np.asarray(f, dtype=float)
    if f.ndim != 1 or not np.isfinite(f).all():
        raise ValueError("f must be a finite 1-d array")
    n = len(f)
    rank = fl.entry_rank(f)                                    # 0 = highest; exact tie-break. No sign is touched here.
    nb: list[list[int]] = [[] for _ in range(n)]
    for i, j in np.asarray(edges, dtype=int).reshape(-1, 2):
        if i != j:
            nb[i].append(int(j))
            nb[j].append(int(i))

    parent = np.arange(n)                                      # union-find forest
    size = np.ones(n, dtype=np.int64)
    peak = np.arange(n)                                        # peak[root] = highest vertex of the root's component
    added = np.zeros(n, dtype=bool)

    def find(v: int) -> int:
        root = v
        while parent[root] != root:
            root = parent[root]
        while parent[v] != root:                               # path compression
            parent[v], v = root, parent[v]
        return root

    pairs, tree = [], []
    for x in np.argsort(rank):                                 # highest first
        x = int(x)
        added[x] = True
        roots = {find(y) for y in nb[x] if added[y]}           # distinct components that x touches (a set: duplicates collapse)
        if not roots:
            continue                                           # local maximum: x is a new peak
        elder = min(roots, key=lambda r: rank[peak[r]])        # the component with the highest peak survives (elder rule)
        elder_peak = int(peak[elder])
        for r in roots:
            if r != elder:                                     # every younger component dies here; x is its col
                p = int(peak[r])
                pairs.append((p, x, f[p], f[x]))
                tree.append((p, elder_peak, f[x], x))
        root = x                                               # x never had its own class: it joins, it does not die
        for r in roots:                                        # union by size, keeping the eldest peak at the new root
            a, b = (root, r) if size[root] >= size[r] else (r, root)
            parent[b] = a
            size[a] += size[b]
            root = a
        peak[root] = elder_peak

    ess = sorted({int(peak[find(v)]) for v in range(n)})
    P = pd.DataFrame(pairs, columns=["peak", "col", "birth", "death"]).astype({"peak": np.int64, "col": np.int64, "birth": float, "death": float})
    P["persistence"] = P.birth - P.death
    if (P.persistence < 0).any():
        raise AssertionError("negative persistence: ordering violated")
    E = pd.DataFrame({"peak": np.asarray(ess, dtype=np.int64), "birth": f[ess] if ess else np.empty(0), "death": -np.inf})
    T = pd.DataFrame(tree, columns=["child_peak", "parent_peak", "merge_level", "col"]).astype(
        {"child_peak": np.int64, "parent_peak": np.int64, "merge_level": float, "col": np.int64})
    return H0Result(pairs=P, essential=E, merge_tree=T)
