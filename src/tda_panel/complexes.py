"""Nerve and flag complexes of county polygons (build prompt §3.2), plus Betti numbers for checks.

Nerve N of closed polygons C_v: a simplex sigma is in N iff the intersection of C_v, v in sigma, is non-empty.
Built to dimension 2 (vertices, edges, triangles) — enough for H0 and H1.

# R: spdep::poly2nb(queen = TRUE) gives the edge set; R has no direct equivalent for the triangle step.
"""
from __future__ import annotations

from itertools import combinations

import numpy as np
import pandas as pd
import shapely
from shapely.strtree import STRtree


# ------------------------------------------------------------------ nerve
def _n_components(geom) -> int:
    """Connected components of an intersection geometry (points/lines). 1 ⇒ contractible if it is a path or point."""
    if geom.is_empty:
        return 0
    merged = shapely.line_merge(geom) if shapely.get_type_id(geom) in (1, 5, 7) else geom
    parts = list(shapely.get_parts(merged))
    if len(parts) == 1:
        return 1
    parent = list(range(len(parts)))                       # union-find over parts that touch each other
    def find(a):
        while parent[a] != a:
            parent[a] = parent[parent[a]]
            a = parent[a]
        return a
    tree = STRtree(parts)
    a, b = tree.query(parts, predicate="intersects")
    for x, y in zip(a, b):
        if x < y:
            parent[find(x)] = find(y)
    return len({find(i) for i in range(len(parts))})


OVERLAP_TOL_DEG2 = 1e-9      # about 9 m² at 41°N; the largest sliver at the CT seam is 1.07 m² (DECISIONS CT-a)
SEAM_TOL_DEG = 2e-6          # about 20 cm: a triple that includes a `seam` polygon meets if it comes this close (vintages differ by <= 3 cm)


def build_nerve(geoms, with_diagnostics: bool = True, seam=None) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Edges and triangles of the nerve of closed polygons.

    Returns (edges, triangles) with integer vertex positions i < j (< k) into `geoms`.
    edges: i, j, contact ('line' | 'point'), n_components
    triangles: i, j, k
    Exact predicates, no tolerance: requires topologically integrated polygons (TIGER/Line).
    """
    geoms = np.asarray(geoms, dtype=object)
    shapely.prepare(geoms)
    tree = STRtree(geoms)
    a, b = tree.query(geoms, predicate="intersects")       # R: sf::st_intersects(x, x)
    keep = a < b
    i, j = a[keep], b[keep]
    order = np.lexsort((j, i))
    i, j = i[order], j[order]
    inter = shapely.intersection(geoms[i], geoms[j])       # shared boundary (lines and/or points)
    dim = shapely.get_dimensions(inter)
    if (dim == 2).any():
        # Sliver overlaps where two vintages meet (CT planning regions 2024 vs 2020 neighbours, about 1 m²) are line contacts;
        # anything larger is a broken tessellation. Elsewhere the 2020 TIGER polygons overlap nowhere.
        area = np.array([sum(p.area for p in shapely.get_parts(x) if p.geom_type in ("Polygon", "MultiPolygon")) for x in inter[dim == 2]])
        if (area > OVERLAP_TOL_DEG2).any():
            bad = [(int(x), int(y), float(a)) for x, y, a in zip(i[dim == 2], j[dim == 2], area) if a > OVERLAP_TOL_DEG2]
            raise ValueError(f"polygons overlap with positive area (not a valid tessellation): {bad[:5]}")
        dim = np.where(dim == 2, 1, dim)
    edges = pd.DataFrame({"i": i, "j": j, "contact": np.where(dim == 1, "line", "point")})
    edges["n_components"] = [_n_components(g) for g in inter] if with_diagnostics else 1

    nbrs: dict[int, set[int]] = {}
    for x, y in zip(i, j):
        nbrs.setdefault(int(x), set()).add(int(y))
        nbrs.setdefault(int(y), set()).add(int(x))
    cand_e, cand_k = [], []
    for e, (x, y) in enumerate(zip(i, j)):                 # i < j < k, each candidate once
        for k in nbrs[int(x)] & nbrs[int(y)]:
            if k > y:
                cand_e.append(e)
                cand_k.append(k)
    cand_e, cand_k = np.asarray(cand_e, dtype=int), np.asarray(cand_k, dtype=int)
    if len(cand_e):
        hit = shapely.intersects(inter[cand_e], geoms[cand_k])   # (C_i ∩ C_j) ∩ C_k ≠ ∅
        if seam is not None:
            # Polygons from another vintage (CT planning regions, 2024) meet the 2020 ones only up to a few centimetres, so
            # their triple junctions are not exact points: accept a triple with a seam member if it closes within SEAM_TOL_DEG.
            seam = np.asarray(seam, dtype=bool)
            near = ~hit & (seam[i[cand_e]] | seam[j[cand_e]] | seam[cand_k])
            if near.any():
                # (C_i ∩ C_j) ∩ C_k, (C_i ∩ C_k) ∩ C_j and (C_j ∩ C_k) ∩ C_i are the same set, but not in floating point:
                # use the smallest of the three distances (seen: 187 m one way, 3 nm another, for 09190-36059-36103).
                ii, jj, kk = i[cand_e[near]], j[cand_e[near]], cand_k[near]
                d = np.minimum.reduce([shapely.distance(inter[cand_e[near]], geoms[kk]),
                                       shapely.distance(shapely.intersection(geoms[ii], geoms[kk]), geoms[jj]),
                                       shapely.distance(shapely.intersection(geoms[jj], geoms[kk]), geoms[ii])])
                hit[near] = d <= SEAM_TOL_DEG
        tri = pd.DataFrame({"i": i[cand_e][hit], "j": j[cand_e][hit], "k": cand_k[hit]})
    else:
        tri = pd.DataFrame({"i": [], "j": [], "k": []}, dtype=int)
    return edges, tri.sort_values(["i", "j", "k"]).reset_index(drop=True)


def flag_triangles(edges) -> set[tuple[int, int, int]]:
    """All 3-cliques of the edge set (the 2-skeleton of the flag/clique complex)."""
    nbrs: dict[int, set[int]] = {}
    E = {(int(min(a, b)), int(max(a, b))) for a, b in edges}
    for a, b in E:
        nbrs.setdefault(a, set()).add(b)
        nbrs.setdefault(b, set()).add(a)
    return {(a, b, k) for a, b in E for k in nbrs[a] & nbrs[b] if k > b}


def quotient(n: int, edges, triangles, label: np.ndarray):
    """Image of a complex under the vertex map v -> label[v] (collapses e.g. a state to one supervertex).

    Degenerate simplices (repeated vertices) are dropped and duplicates merged.
    """
    E = {tuple(sorted((int(label[a]), int(label[b])))) for a, b in edges}
    E = {e for e in E if e[0] != e[1]}
    T = {tuple(sorted((int(label[a]), int(label[b]), int(label[c])))) for a, b, c in triangles}
    T = {t for t in T if len(set(t)) == 3}
    return sorted(E), sorted(T)


# ------------------------------------------------------------------ Betti numbers (independent of GUDHI)
def _rank_mod2(columns: list[set[int]]) -> int:
    """Rank over GF(2) by the standard column reduction (pivot = max row index)."""
    pivot_of: dict[int, set[int]] = {}
    rank = 0
    for col in columns:
        col = set(col)
        while col:
            p = max(col)
            if p in pivot_of:
                col ^= pivot_of[p]
            else:
                pivot_of[p] = col
                rank += 1
                break
    return rank


def betti_numbers(n: int, edges, triangles) -> tuple[int, int]:
    """(β0, β1) over GF(2) of the 2-complex.  β1 = |E| − rank ∂1 − rank ∂2,  rank ∂1 = n − β0."""
    edges = [tuple(sorted(map(int, e))) for e in edges]
    eid = {e: t for t, e in enumerate(edges)}
    parent = list(range(n))
    def find(a):
        while parent[a] != a:
            parent[a] = parent[parent[a]]
            a = parent[a]
        return a
    for a, b in edges:
        parent[find(a)] = find(b)
    b0 = len({find(v) for v in range(n)})
    for t in triangles:
        for f in combinations(sorted(map(int, t)), 2):
            if f not in eid:
                raise ValueError(f"triangle {t} has face {f} that is not an edge: not a simplicial complex")
    d2 = [{eid[f] for f in combinations(sorted(map(int, t)), 2)} for t in triangles]
    b1 = len(edges) - (n - b0) - _rank_mod2(d2)
    return b0, b1
