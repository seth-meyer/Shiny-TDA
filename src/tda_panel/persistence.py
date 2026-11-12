"""Superlevel persistence of f on a 2-complex with GUDHI, with generating simplices mapped to vertices (§3.3, §3.9).

H0 class  = a hotspot: born at its peak vertex, dies at its col (the lower-f endpoint of the death edge).
            persistence = f(peak) - f(col) = topographic prominence.
H1 class  = a "pit": born when a ring of higher counties closes (lower-f endpoint of the birth edge),
            dies when the enclosed area fills (lowest-f vertex of the death triangle).

# R: TDA::filtrationDiag(..., location = TRUE) with library = "Dionysus" is the nearest equivalent.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from . import filtrations as fl


def lower_star_pairs(f: np.ndarray, edges: np.ndarray, triangles: np.ndarray) -> pd.DataFrame:
    """Persistence pairs of the superlevel filtration of f. One row per class of dimension 0 or 1.

    Columns: dim, birth, death, persistence, essential, birth_vertex, death_vertex, birth_simplex, death_simplex.
    birth/death are in the superlevel storage convention and use the unperturbed f.
    """
    import gudhi

    f = np.asarray(f, dtype=float)
    if not np.isfinite(f).all():
        raise ValueError("f must be finite")
    g = fl.entry_rank(f).astype(float)                         # ordering only: exact, deterministic tie-break
    st = gudhi.SimplexTree()
    for i, gi in enumerate(g):                                 # vertices first
        st.insert([i], filtration=gi)
    for i, j in np.asarray(edges, dtype=int):
        st.insert([int(i), int(j)], filtration=max(g[i], g[j]))
    for i, j, k in np.asarray(triangles, dtype=int).reshape(-1, 3):
        st.insert([int(i), int(j), int(k)], filtration=max(g[i], g[j], g[k]))
    changed = st.make_filtration_non_decreasing()
    assert not changed, "lower-star filtration was not monotone: a triangle is missing a face or values are inconsistent"
    st.compute_persistence(homology_coeff_field=2, min_persistence=-1.0, persistence_dim_max=True)

    rows = []
    gsub_all = fl.sublevel_function(f)
    for birth_s, death_s in st.persistence_pairs():
        dim = len(birth_s) - 1
        if dim > 1:
            continue                                           # H2 of the truncated complex (four-corner tetrahedra) is not used
        bv = max(birth_s, key=lambda v: g[v])                  # the vertex that enters last = lowest f
        essential = len(death_s) == 0
        dv = -1 if essential else max(death_s, key=lambda v: g[v])
        if dv == bv:
            continue                                           # trivial lower-star pair (a simplex and its own coface at one vertex)
        birth, death = fl.to_superlevel(gsub_all[bv], np.inf if essential else gsub_all[dv])   # the one conversion back
        rows.append((dim, float(birth), float(death), essential, int(bv), int(dv), sorted(map(int, birth_s)), sorted(map(int, death_s))))
    out = pd.DataFrame(rows, columns=["dim", "birth", "death", "essential", "birth_vertex", "death_vertex", "birth_simplex", "death_simplex"])
    out.insert(3, "persistence", np.where(out.essential, np.inf, out.birth - out.death))
    if (out.persistence < 0).any():
        raise AssertionError("negative persistence: sign convention violated")
    return out.sort_values(["dim", "persistence", "birth_vertex"], ascending=[True, False, True]).reset_index(drop=True)


def diagram_table(f: np.ndarray, verts: pd.DataFrame, edges: pd.DataFrame, tri: pd.DataFrame, status: np.ndarray | None = None,
                  complex_kind: str = "nerve") -> pd.DataFrame:
    """Diagram rows in the §5 schema (without the geo/smoothing/window/year/indicator keys, which the caller adds)."""
    t = tri[tri.in_nerve] if complex_kind == "nerve" else tri[tri.in_flag]
    pairs = lower_star_pairs(f, edges[["i", "j"]].to_numpy(), t[["i", "j", "k"]].to_numpy())
    fips = verts.fips.to_numpy()
    d = pairs.copy()
    d["birth_fips"] = fips[d.birth_vertex]
    d["death_fips"] = np.where(d.death_vertex >= 0, fips[np.maximum(d.death_vertex, 0)], None)
    d["birth_simplex"] = d.birth_simplex.map(lambda s: [fips[v] for v in s])
    d["death_simplex"] = d.death_simplex.map(lambda s: [fips[v] for v in s])
    # H0: the peak identifies the class. H1: one vertex can close several rings, so the id uses the generating simplices
    # (birth edge > death triangle), which GUDHI pairs uniquely.
    h1_id = "H1:" + d.birth_simplex.map("-".join) + ">" + d.death_simplex.map(lambda s: "-".join(s) if s else "inf")
    d["class_id"] = np.where(d.dim == 0, "H0:" + d.birth_fips, h1_id)
    _, shift = fl.center(f, "median", mask=~verts.is_buffer.to_numpy())
    d["f_median"] = shift                                      # centered birth = birth - f_median (§3.4)
    d["zero_persistence"] = d.persistence == 0                 # kept here, dropped from summaries
    d["birth_is_buffer"] = verts.is_buffer.to_numpy()[d.birth_vertex]
    d["artifact"] = False                                      # no structural holes in the current geographies (CT supervertex, AL present)
    if status is not None:                                     # G0-8: observation status of the peak / col (H0) or ring / fill vertex (H1)
        status = np.asarray(status, dtype=object)
        d["birth_status"] = status[d.birth_vertex]
        d["death_status"] = np.where(d.death_vertex >= 0, status[np.maximum(d.death_vertex, 0)], None)
    return d.drop(columns=["birth_vertex", "death_vertex"])


def betti_numbers_gudhi(n: int, edges: np.ndarray, triangles: np.ndarray) -> tuple[int, int]:
    """(beta0, beta1) of the whole complex via GUDHI; cross-check for complexes.betti_numbers."""
    p = lower_star_pairs(np.zeros(n), edges, triangles)
    return int(((p.dim == 0) & p.essential).sum()), int(((p.dim == 1) & p.essential).sum())
