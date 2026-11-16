# An economist's guide to the topology in TDA-EHE

Two parts. **Part A** is a digest: read it once and you can use the app. **Part B** goes through the same material more
slowly: definitions (one paragraph each, with a source), the project's own vocabulary, and how to read what you see.

Links marked ✓ were checked on 2026-11-13. The others are standard references given from memory: confirm before citing.

---

# Part A — Digest

**The object.** For each year there is one number per county: f = log of the smoothed HIV diagnosis rate per 100,000. Think
of f as terrain over the county map. High ground is where rates are high.

**The question the topology answers.** \*Where are the hills, how tall is each one relative to its surroundings, and how are
they connected?\* It answers without choosing a threshold for "hotspot" and without choosing which counties to compare.

**How.** Flood the terrain and lower the water. Islands appear at **peaks** (local maxima). Two islands join at a **col**
(the saddle between them). When they join, the lower peak's island is absorbed into the higher one's. For each peak record
two numbers: the level where it appeared (**birth**, its own height) and the level where it was absorbed (**death**, the
col's height). Their difference is the peak's **persistence**, which mountaineers call **prominence**: how far you must
descend from this peak before you can climb to something higher.

**In regression terms.** Prominence = f(peak) − f(col) is a log rate ratio between a hotspot and the saddle that separates
it from a bigger hotspot. A year fixed effect (a proportional shock to every county) cancels in it exactly. A regression of
prominence on pair and year effects and treatment is a county-pair difference-in-differences in which the topology, not the
analyst, picks the pair.

**The five things the app shows.**

| You see                 | It is                                                                     | Read it as                                                               |
| ----------------------- | ------------------------------------------------------------------------- | ------------------------------------------------------------------------ |
| **Persistence diagram** | one point per peak: (birth, persistence)                                  | a threshold-free list of hotspots, ranked by how much they stand out     |
| **Merge tree**          | which peak is absorbed into which, and at what level                      | the nesting of hotspots: satellites of one centre, or separate epidemics |
| **Basins**              | every county assigned to the peak you reach by always walking uphill      | catchments: which hotspot a county "belongs to" this period              |
| **Vineyard**            | each peak's prominence followed across years, with pairing changes marked | a panel of hotspots; the markers say when the comparison county changed  |
| **Distances**           | how different two years' diagrams are                                     | a single number for "did the shape of the epidemic change?"              |

**Three warnings that matter more than any definition.**

1. **The col is usually a small county.** Low points are sparsely populated places with few or suppressed counts, so
   f(col) is mostly statistical noise. Prominence inherits that noise. In this project about two thirds of the sampling
   variance of a prominence coefficient is count noise at the col.
2. **Pairings change constantly.** On annual data only 44% of peak-years keep the same peak county, and among those the col
   changes in 69%. A change in prominence across a pairing change is a change of comparison, not a change at the peak.
3. **There is a noise floor, and it is high.** Redrawing the counts from their own Poisson distributions moves a year's
   diagram by a typical 0.46 log points; the typical prominence is about 0.4; the typical year-to-year move is 0.39. Most
   year-to-year movement of the national diagram is indistinguishable from noise.

**What it is good for, given those warnings.** Describing where hotspots are and how they are organised; showing which
structures are robust (large urban peaks: their own height is measured to about 0.06 log points) and which are not;
choosing comparison units by a rule fixed in advance. It did not deliver a causal estimate of EHE's effect.

---

# Part B — The longer version

## B1. Definitions

Each is one paragraph, then where to read more.

**Topological data analysis (TDA).** A set of methods that summarise the *shape* of data (how many pieces, how many holes,
how they are nested) in a way that does not depend on coordinates and changes little when the data are perturbed. The
workhorse is persistent homology, defined below. For an economist the nearest analogy is a nonparametric summary statistic
with a proven robustness property.
*Read:* Chazal & Michel, "An introduction to topological data analysis", [arXiv:1710.04019][1] ✓
(Frontiers in AI 2021); Wasserman, "Topological data analysis", [arXiv:1609.08227][2].

**Simplicial complex.** A combinatorial model of a space built from points (vertices), segments (edges) and filled
triangles, closed under taking faces. Here the vertices are counties, an edge joins two counties whose boundaries touch, and
a triangle fills three counties that meet at a common point. It is the county adjacency graph plus the information about
which triples of neighbours enclose no gap.
*Read:* Ghrist, *Elementary Applied Topology*, ch. 2 "Complexes", [free chapters][3] ✓.

**Nerve.** The simplicial complex attached to a cover of a space by sets: one vertex per set, one simplex for every group of
sets with a common point. The nerve lemma says that when the sets and their intersections are simple (contractible), the
nerve has the same shape as the space. This project uses the nerve of the closed county polygons, so the complex is a
faithful model of the land area and has no artificial holes.
*Read:* [Nerve of a covering][4] (Wikipedia); Ghrist ch. 2.

**Filtration (superlevel).** A nested family of sub-complexes indexed by a number. For a threshold r, keep the counties with
f ≥ r and the edges and triangles among them. Lowering r from +∞ adds counties in order of decreasing rate. This is the
"lowering water" picture, and it is the opposite convention to most textbooks, which raise the level (sublevel sets). The
code computes the textbook version on −f and converts back.
*Read:* Otter et al., "A roadmap for the computation of persistent homology", [arXiv:1506.08903][5] ✓ §3–5.

**Homology, H0 and H1.** Homology counts features of a shape by dimension. **H0** counts connected pieces. **H1** counts
independent loops that enclose a gap. At water level r, H0 of the superlevel set is the number of separate high-rate
regions, and H1 is the number of rings of high-rate counties surrounding a lower-rate interior.
*Read:* Ghrist ch. 4 "Homology"; Hatcher, *Algebraic Topology*, ch. 2, [free book][6].

**Persistent homology.** Homology tracked across the whole filtration. Each feature is **born** at one threshold and **dies**
at another; the record of all (birth, death) pairs is the output. Nothing is thresholded: a feature that exists over a long
range of levels is distinguished from one that flickers.
*Read:* Edelsbrunner & Harer, "Persistent homology: a survey" (2008), and their book *Computational Topology* (AMS, 2010) ch. VII;
Carlsson, "Topology and data", *Bull. AMS* 46 (2009), [doi:10.1090/S0273-0979-09-01249-X][7].

**Persistence diagram.** The scatter plot of those pairs. The app's default draws x = birth and y = persistence, so height
on the plot is how much the feature stands out. A point near the bottom is a feature that barely exists.
*Read:* Otter et al. §2 ✓ (same link as above).

**Birth, death, persistence.** For an H0 class in this project: birth = f at the peak county, death = f at the col county,
persistence = birth − death ≥ 0, in log points. A persistence of 0.69 means the peak's rate is twice the col's.
*Read:* `docs/METHODS.md` §2 in this project (full derivation).

**Essential class.** A feature that never dies. Each connected region of the map has exactly one for H0: its highest peak,
which no higher island can absorb. Its persistence is infinite by convention; the app draws it on a dotted line marked ∞.
*Read:* Edelsbrunner & Harer, *Computational Topology*, ch. VII.

**Topographic prominence.** The mountaineering quantity: the height of a summit above the lowest contour that encircles it
and no higher summit. For a function on a graph it equals H0 persistence in the superlevel filtration. This identity is why
the project can speak of "peaks" and "cols" without any homology.
*Read:* [Topographic prominence][8] (Wikipedia); METHODS §2.

**Elder rule.** When two components merge, the one born later (the lower peak) dies and the older (higher peak) survives.
It is a convention, and it is what makes the pairing of births with deaths unique.
*Read:* Edelsbrunner & Harer, *Computational Topology*, ch. VII.

**Merge tree.** The tree whose leaves are the peaks and whose internal nodes are the cols, recording which component merges
into which as the level falls. The diagram is a summary of the tree that forgets who merged with whom.
*Read:* [Reeb graph / merge tree][9] (Wikipedia; the merge tree is the "join tree" variant).

**Basin (watershed).** The set of counties from which steepest ascent leads to the same peak. Basins partition the map.
They are a different object from persistence: a basin is defined by one uphill comparison per county and has no robustness
guarantee.
*Read:* [Watershed (image processing)][10] (Wikipedia).

**Vineyard, vine.** A stack of persistence diagrams, one per time point; a vine is the path one feature traces through the
stack. Where two critical values swap order, the pairing of births and deaths can change (a "transposition"); those are the
events the app marks.
*Read:* Cohen-Steiner, Edelsbrunner & Morozov, "Vines and vineyards by updating persistence in linear time" (SoCG 2006),
[doi:10.1145/1137856.1137877][11]; Hickok, Needell & Porter (2022), [arXiv:2107.09188][12] ✓,
the closest prior application (COVID in Los Angeles neighbourhoods).

**Bottleneck distance.** A distance between two diagrams: match the points of one to the points of the other (unmatched
points go to the diagonal), and take the largest displacement in the best matching. It measures the single biggest change.
*Read:* Cohen-Steiner, Edelsbrunner & Harer, "Stability of persistence diagrams", *DCG* 37 (2007),
[doi:10.1007/s00454-006-1276-5][13] ✓.

**Wasserstein distance.** The same matching problem with the sum of p-th powers of the displacements in place of the
maximum (here p = 2). It measures total change and grows with the number of features.
*Read:* Chazal & Michel §5 ✓ (link above).

**Stability theorem.** If two functions differ by at most ε at every vertex, their diagrams are within bottleneck distance
ε. This is the robustness guarantee, and also the bad news: the bound is set by the *worst* county, so one noisy county
sets the noise floor for the whole diagram.
*Read:* Cohen-Steiner, Edelsbrunner & Harer (2007) ✓ (link above).

**Centering.** Subtracting each year's median f before comparing diagrams across years. Persistence is unchanged by it;
births and deaths are not. It plays the role of a year fixed effect for the quantities that are not differences.
*Read:* METHODS §3.

## B2. The project's vocabulary

| Term in the app or docs           | Meaning here                                                                                                                                                     |
| --------------------------------- | ---------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| **f**                             | log(smoothed rate × 100,000). The only surface the topology sees.                                                                                                |
| **Smoothing (EB global / local)** | Empirical-Bayes shrinkage of each county's rate toward a prior mean (the nation's, or its neighbours'). Small counties are shrunk most. Never raw rates (D5).    |
| **Pooling window**                | 1, 2 or 3 years of counts pooled before smoothing; labelled by the last year.                                                                                    |
| **Observation status**            | *positive* (published count), *zero*, *suppressed* (count hidden; treated as 1–4), *not available*. Carried through every table.                                 |
| **Class**, `class_id`             | One feature of a diagram. `H0:06075` is the H0 class whose peak is county 06075 (San Francisco).                                                                 |
| **Peak / col**                    | Birth vertex / death vertex of an H0 class. The col is the lower endpoint of the edge at which the merge happens.                                                |
| **Prominence**                    | Persistence of an H0 class, f(peak) − f(col).                                                                                                                    |
| **z**                             | Prominence ÷ its posterior standard deviation. Shown in tooltips; never a filter (G4-a).                                                                         |
| **Peak rule**                     | A display toggle hiding classes whose peak county is small (13+ population under 20,000 or 50,000, or expected count under 5). It never changes the computation. |
| **Persistence threshold**         | A display toggle hiding classes below a chosen persistence.                                                                                                      |
| **Buffer**                        | Out-of-state counties added around a state so its border counties have neighbours. Never reported as peaks.                                                      |
| **Supervertex**                   | Connecticut, collapsed to one vertex because its county panel is unusable.                                                                                       |
| **Fixed pair**                    | A (peak, col) pair defined once on the 2012–2014 surface and held fixed for every year: the unit of the event study.                                             |
| **Pairing holds**                 | In a given year, the fixed pair's peak still has that col. True in about 11% of annual pair-years.                                                               |
| **Event (vineyard)**              | *birth*, *death*, *peak shift* (same hotspot, maximum moved to a nearby county), *col switch*, *parent switch*.                                                  |
| **Noise floor**                   | Median bottleneck distance between a year's diagram and a parametric-bootstrap redraw of the same year (0.46 nationally, annual).                                |
| **2020 regime**                   | 2020 is flagged everywhere and dropped from the event study: testing and reporting were disrupted.                                                               |

## B3. How to interpret what you see (one page)

**A point high on the diagram** is a county whose rate is far above the saddle separating it from any higher-rate area. It
is high *relative to its surroundings*. It need not be high in absolute terms, and a very high county next to a slightly
higher one has low prominence. Compare with a level ranking before drawing conclusions.

**A point low on the diagram** is a bump. With small-area data most bumps are noise. Use the peak rule and read z.

**The col matters as much as the peak.** Hover a class and look at the col's status. If it is *suppressed* or *zero*, the
prominence is a comparison with a number that was imputed, not measured.

**Merge tree.** A peak that merges directly into the national maximum at a low level is an isolated hotspot. A peak that
merges into a nearby larger peak at a high level is part of that peak's region. The second kind is where spillovers and
shared programmes are plausible.

**Basins.** "County X is in the basin of Y" means that walking uphill from X ends at Y. It is a statement about gradients
this period, and basins move: only about 35% of counties keep the same basin peak between snapshots.

**Vineyard.** Read the markers first. Between markers the line moves one-for-one with the peak's own rate relative to a
fixed comparison county. At a marker the comparison changed.

**Distances.** Compare every distance with the noise floor. Below it, nothing can be said. The distance ignores location:
identical diagrams can come from hotspots in different places.

**H1 (loops).** A ring of higher-rate counties around a lower-rate interior. In this data they have no established
epidemiological reading; treat them as secondary (D3).

**What a regression on these objects identifies.** With the pairing fixed, prominence\_t = (α\_peak − α\_col) +
τ(D\_peak,t − D\_col,t) + noise: a paired difference-in-differences (compare Dube, Lester & Reich's contiguous-pair design,
[doi:10.1162/REST\_a\_00039][14]). The usual requirements apply unchanged: parallel trends, no anticipation, no spillover
from peak to col. The topology supplies the pairing rule and nothing else. With few treated clusters use the wild cluster
bootstrap (Cameron, Gelbach & Miller 2008, [doi:10.1162/rest.90.3.414][15]); in this project it moved the prominence
pre-trend p-value from 0.0002 to 0.08.

**Further reading, in order of usefulness to an economist.** Otter et al. ✓ for the pipeline; Chazal & Michel ✓ for the
statistics; Hickok, Needell & Porter ✓ for the same idea on epidemic data; Ghrist ✓ for the mathematics, taught with
applications.

[1]:	https://arxiv.org/abs/1710.04019
[2]:	https://arxiv.org/abs/1609.08227
[3]:	https://www2.math.upenn.edu/~ghrist/notes.html
[4]:	https://en.wikipedia.org/wiki/Nerve_complex
[5]:	https://arxiv.org/abs/1506.08903
[6]:	https://pi.math.cornell.edu/~hatcher/AT/ATpage.html
[7]:	https://doi.org/10.1090/S0273-0979-09-01249-X
[8]:	https://en.wikipedia.org/wiki/Topographic_prominence
[9]:	https://en.wikipedia.org/wiki/Reeb_graph
[10]:	https://en.wikipedia.org/wiki/Watershed_(image_processing)
[11]:	https://doi.org/10.1145/1137856.1137877
[12]:	https://arxiv.org/abs/2107.09188
[13]:	https://doi.org/10.1007/s00454-006-1276-5
[14]:	https://doi.org/10.1162/REST_a_00039
[15]:	https://doi.org/10.1162/rest.90.3.414