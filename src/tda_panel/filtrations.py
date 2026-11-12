"""Filtration conventions (build prompt §3.1). THE ONLY PLACE IN THE CODEBASE WHERE A SIGN IS FLIPPED.

    f           the function on vertices, f = log(theta_hat x 1e5); high = hotspot
    filtration  superlevel sets of f, computed as the lower-star (sublevel) filtration of g = -f
    storage     superlevel: birth = f(birth vertex) >= death = f(death vertex), persistence = birth - death >= 0

Two functions form the pair: `sublevel_function` (f -> g = -f, going in) and `to_superlevel` (coming out).
Nothing else may negate a filtration value.

# R: no direct equivalent; TDA::gridDiag(..., sublevel = FALSE) hides the same flip.
"""
from __future__ import annotations

import numpy as np

def sublevel_function(f: np.ndarray) -> np.ndarray:
    """g = -f, so that superlevel sets of f are sublevel sets of g."""
    return -np.asarray(f, dtype=float)


def to_superlevel(birth_sub, death_sub):
    """(birth, death) of a sublevel class of g = -f  ->  (birth, death) in the superlevel convention for f."""
    return -np.asarray(birth_sub, dtype=float), -np.asarray(death_sub, dtype=float)


def entry_rank(f: np.ndarray) -> np.ndarray:
    """Order in which vertices enter the superlevel filtration: rank 0 = highest f.

    Ties are broken deterministically by vertex index (= FIPS order): among equal f the LOWER index enters first,
    i.e. counts as the higher vertex. Ranks are exact integers, so the rule holds however close two values are
    (an additive epsilon would reorder values closer than epsilon; ranks cannot).
    """
    g = sublevel_function(f)
    order = np.lexsort((np.arange(len(g)), g))                 # sort by g ascending, then by index
    rank = np.empty(len(g), dtype=np.int64)
    rank[order] = np.arange(len(g))
    return rank


def center(f: np.ndarray, how: str | None = "median", mask: np.ndarray | None = None) -> tuple[np.ndarray, float]:
    """Subtract the year's median f (over `mask`, e.g. non-buffer vertices). Returns (centered f, the shift).

    Persistence is unchanged by this (§3.4); births, deaths, landscapes and Betti curves are not, so they must be centered.
    """
    f = np.asarray(f, dtype=float)
    if how is None:
        return f, 0.0
    if how != "median":
        raise ValueError(how)
    shift = float(np.median(f if mask is None else f[np.asarray(mask, dtype=bool)]))
    return f - shift, shift
