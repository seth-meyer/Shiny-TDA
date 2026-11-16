# Memorandum

**To:** Readers of the TDA-EHE application
**From:** Seth Meyer
**Date:** November 15, 2026
**Re:** How the application builds basins, and how to read them

---

## 1. Summary

The Basins tab divides the map with one rule, a *steepest-ascent watershed* of f, the log smoothed diagnosis rate. Every
county points to its highest neighbour if that neighbour is higher than itself. A basin is the set of counties whose
arrows lead to the same peak. Three things follow, and each matters for interpretation:

1. **The peaks are the persistence diagram's peaks.** Basins and the H0 diagram use the same ordering of counties, so the
   basin peaks are exactly the H0 classes (tested). They answer different questions: the diagram measures how long a
   peak survives before it merges into a higher one; the watershed assigns every county to one peak.
2. **Every peak owns a basin, however small its prominence.** A peak whose island disappears a few hundredths below its
   summit still keeps all the counties that climb to it.
3. **Basins move.** A county's basin is set by one comparison with its neighbours. A small change in one county's rate
   can move that county, and every county downhill of it, to another basin, even when their own rates did not change.

Basins are descriptive units for exploring how hotspots are organised over time (DECISIONS G4-b). No basin-level estimand
is defined.

## 2. The rule

**Inputs.** For each snapshot window (2012–2014, 2016–2017, 2018–2019, 2022–2024), f is the log of the empirical-Bayes
smoothed diagnosis rate per 100,000 aged 13+, pooled over the window. Counties are neighbours when their closed polygons
touch: the same complex the persistence diagrams use.

**Steps.**

1. Each county points to its **highest** neighbour, if that neighbour's f is higher than its own.
2. A county with no higher neighbour is a **local maximum**: it is a basin peak and points nowhere.
3. Following the arrows from any county climbs strictly, so the walk ends at a peak. The **basin** of a peak is every
   county whose walk ends there.

Ties in f are broken by `filtrations.entry_rank`, the order the superlevel filtration uses: among equal values the lower
FIPS counts as higher. That shared order is why the basin peaks equal the H0 births.

![How a basin is built: values on a graph, arrows to the highest higher neighbour, basins by peak](figures/basins_fig1_how_built.png)

*Figure 1. Illustrative values on a 12-county graph. Left: f on each county; edges are shared borders. Middle: each
county points to its highest higher neighbour; ringed counties have none and are the peaks. Right: colour marks the peak
each county's arrows reach, giving three basins.*

**The code.** The implementation never walks a path. It visits counties from highest to lowest, so a county's uphill
neighbour already knows its peak when the county is reached, and the county copies it: one pass, linear in the number of
edges.

```python
# src/tda_panel/basins.py
def watershed(f, nb):
    rank = fl.entry_rank(f)      # 0 = highest; ties by vertex index
    peak = np.arange(len(f))
    for v in np.argsort(rank):   # highest first: the uphill neighbour's peak is already final
        if nb[v]:
            best = min(nb[v], key=lambda y: rank[y])
            if rank[best] < rank[v]:
                peak[v] = peak[best]
    return peak
```

```r
# R equivalent (not yet run: no R in the session that wrote this memo). nb is a list of 1-based neighbour vectors,
# vertices in FIPS order, so ties.method = "first" gives the lower FIPS the higher rank, as entry_rank does.
watershed <- function(f, nb) {
  rank <- rank(-f, ties.method = "first")   # 1 = highest
  peak <- seq_along(f)
  for (v in order(rank)) {                  # highest first
    if (length(nb[[v]]) > 0) {
      best <- nb[[v]][which.min(rank[nb[[v]]])]
      if (rank[best] < rank[v]) peak[v] <- peak[best]
    }
  }
  peak
}
```

## 3. Basins and the persistence diagram

Lower a water level from the top of f. An island appears at each peak; when two islands touch, the younger one (the lower
peak) dies at that county, the col, and its prominence is f(peak) − f(col). The births are the local maxima, so they are
the basin peaks. What the two objects record afterwards differs.

![Islands at a water level, the H0 barcode, and a peak rising that moves two counties](figures/basins_fig2_peaks_and_fragility.png)

*Figure 2. The same illustrative graph. Left: at water level 2.15 the counties at or above the level form two islands,
each coloured by its oldest peak. Middle: the H0 barcode; the peaks born at 2.9, 2.7 and 2.6 are the three basin peaks
of Figure 1. The 2.7 peak dies at 2.4 (prominence 0.3) yet keeps a three-county basin. Right: raising that peak from 2.7
to 3.0 moves the 2.4 and 1.8 counties into its basin; neither county's own value changed.*

In California's own complex (58 counties plus 17 out-of-state buffer counties, global EB), 2018–2019 has 10 basins and
10 H0 classes, with the same peaks. Kern's class dies at San Bernardino (f = 2.753), merging into Clark County's island,
a prominence of 0.388; Kern's basin still holds 8 counties and 13.7 million people aged 13+.

## 4. Why basins move: Los Angeles and Kern

The right panel of Figure 2 is what happened to Los Angeles. Its basin is settled by comparing it with its four
neighbours (Kern, Ventura, San Bernardino, Orange):

| Snapshot  | Los Angeles f | Highest neighbour (f) | Result                                                        |
|-----------|---------------|-----------------------|---------------------------------------------------------------|
| 2012–2014 | 3.151         | Kern (2.712)          | Los Angeles is a peak (9-county basin)                        |
| 2016–2017 | 3.091         | Kern (2.873)          | Los Angeles is a peak (6-county basin)                        |
| 2018–2019 | 2.991         | Kern (3.141)          | Kern is 0.150 higher (≈ 16% in rate): Los Angeles joins Kern's basin |
| 2022–2024 | 2.938         | Kern (3.279)          | Kern is 0.341 higher (≈ 41% in rate): Los Angeles stays in Kern's basin |

The walk weighs neither population nor the size of the step. In 2018–2019 a 0.15 log-point lead puts the 8.5 million
people aged 13+ in Los Angeles County into a basin named for Kern (0.7 million). Nationally, about 35% of counties (65% of
population) keep the same basin peak between consecutive snapshots (`reports/basin_snapshots.md`).

## 5. How to read a basin

- **Descriptive only.** A basin is a way to see which hotspot a county sits below in a window. It is not an
  epidemiological catchment and carries no estimand (G4-b).
- **Not the region a peak dominates.** The set of counties a peak dominates down to its col was considered as a basin
  definition and rejected: in 2016–2017 it put 1,674 counties under the national maximum (G4-b).
- **The peak rule hides, never reassigns.** With *peak 13+ pop ≥ 20,000*, *≥ 50,000* or *peak expected count ≥ 5*, a
  basin whose peak fails is left blank on the map; its counties stay in that basin (G4-a). Nationally 21–48 basins per
  snapshot are seeded by zero-count peaks and about 205 have a peak under 20,000.
- **Treated share** = 13+ population of the basin's EHE counties ÷ the basin's 13+ population. It describes a basin.
- **Gap to basin peak** = f(peak) − f(county); **relief** = f(peak) − the lowest f in the basin.

**Not adopted, for discussion.** The diagram already pairs each younger peak with the older one it merges into. At a
prominence threshold τ, each basin whose peak has prominence below τ could be merged into the basin of that older peak,
giving a nested family of basins consistent with the diagram. Small and zero-count peaks would then drop out by merging
rather than by being hidden. This runs against G4-a (hide, never reassign) and would need a dated DECISIONS entry.

## 6. Sources

- Rule: `src/tda_panel/basins.py` (`watershed`, `snapshot`) and `src/tda_panel/filtrations.py` (`entry_rank`).
- California numbers: `Data/derived/geo/state_06/`, `Data/derived/basins/basin_assignment_state_06_eb_global.parquet`,
  `Data/derived/diagrams/diagrams_state_06_eb_global_w{2,3}.parquet`. Recomputing the watershed from f and the edges
  reproduced the stored basin peak of all 75 vertices in all four snapshots, and a union-find pass reproduced the stored
  H0 deaths and prominences.
- National figures and decisions: `reports/basin_snapshots.md`, `docs/DECISIONS.md` (G4-a, G4-b).
- Figures 1 and 2 use illustrative values on a made-up graph, computed with the same rule.
- An interactive version with all four California snapshots (private claude.ai page):
  https://claude.ai/artifact/EKZksMtomH6EUpmhc6FBvP
