# The topology under this project: a study map

Seth — this is written to you. You have a math degree and you are working through Ghrist. Some of what follows is ahead of
where you are; that is intended. For each idea: what it is, the smallest example, where it sits in this project, and where
to read it properly. Try the exercises before you look at the code they point to.

Links marked ✓ were checked on 2026-11-13; the rest are standard references from memory.

**Primary text:** Ghrist, *Elementary Applied Topology* (EAT), [free chapters](https://www2.math.upenn.edu/~ghrist/notes.html) ✓. Chapters, in order: Manifolds,
Complexes, Euler characteristic, Homology, Sequences, Cohomology, Morse theory, Homotopy, Sheaves, Categorification.
**Second text when you want proofs:** Edelsbrunner & Harer, *Computational Topology: An Introduction* (AMS, 2010).
**Reference for algebraic topology:** Hatcher, *Algebraic Topology*, [free](https://pi.math.cornell.edu/~hatcher/AT/ATpage.html).

## The route, in the order the project uses it

### 1. Simplicial complexes: turning a map into a combinatorial object
A simplicial complex is a set of vertices together with a collection of finite subsets (simplices) that is closed under
taking subsets. A 0-simplex is a vertex, a 1-simplex an edge, a 2-simplex a filled triangle.
**Smallest example.** Three mutually adjacent counties: vertices {a, b, c}, edges {ab, bc, ac}. With the triangle {abc} it
is a filled disc; without it, a hollow loop. That one triangle is the whole difference between "no hole" and "one hole".
**Here.** `Data/derived/geo/<geo>/{vertices,edges,triangles}.parquet`. Nationally: 3,101 vertices, 9,208 edges, 6,286 triangles.
**Read.** EAT ch. 2. Edelsbrunner–Harer ch. III.

### 2. The nerve, and why not just use the adjacency graph
Given sets U₁,…,Uₙ covering a space, the nerve has a vertex per set and a simplex for each sub-collection with non-empty
common intersection. **Nerve lemma:** if every non-empty intersection is contractible, the nerve is homotopy equivalent to
the union. Counties are closed polygons covering the land, so their nerve models the land.
**Why it matters.** The alternative, the *flag complex* of the adjacency graph, fills in every triangle of the graph. Three
counties can be pairwise adjacent without sharing a common point: they then surround something (water, or land that is not
in the geography). The nerve leaves that triangle empty, because the three sets have no common point; the flag complex fills
it. The two differ by 30 triangles nationally. `reports/distances.md` shows that this leaves H0
untouched (it must: H0 only sees the graph) and moves H1 by a median 0.12.
**You have not met yet:** *homotopy equivalence* (EAT ch. 8). Working definition for now: two spaces are homotopy equivalent
if each can be continuously deformed into the other; they then have the same homology.
**Read.** EAT ch. 2 (nerves) and ch. 8. [Nerve complex](https://en.wikipedia.org/wiki/Nerve_complex) (Wikipedia). METHODS §1.

### 3. Homology: counting pieces and holes with linear algebra
Take coefficients in the field ℤ/2. C_k is the vector space with basis the k-simplices. The boundary map ∂_k: C_k → C_{k−1}
sends a simplex to the sum of its faces, and ∂∂ = 0. Then H_k = ker ∂_k / im ∂_{k+1}: cycles modulo boundaries.
dim H₀ = number of connected components; dim H₁ = number of independent loops not filled by triangles.
**Exercise 1.** For the hollow triangle {a, b, c; ab, bc, ac}, write ∂₁ as a 3×3 matrix over ℤ/2, find its rank, and
conclude dim H₀ = 1, dim H₁ = 1. Add the 2-simplex abc, write ∂₂, and show H₁ becomes 0.
**Here.** `complexes.betti_numbers` does exactly this rank computation, and is how the project checks β = (1, 0) for each
geography without GUDHI.
**Read.** EAT ch. 4. Hatcher ch. 2.1 (simplicial homology). This is the chapter to do slowly.

### 4. Filtrations: one complex becomes a family
A filtration is a nested sequence K₁ ⊆ K₂ ⊆ … ⊆ K. Given f on the vertices, the **lower-star filtration** adds each vertex
with all simplices for which it is the highest-valued vertex. That gives sublevel sets. The project wants **superlevel**
sets {f ≥ r}, so it runs the lower-star filtration of g = −f and negates the answers once on the way out.
**The one place signs live:** `src/tda_panel/filtrations.py`. Given your known error pattern, the rule to keep is: a peak is
born high and dies lower, so stored birth ≥ death and persistence ≥ 0. If you ever see a negative persistence, a sign was
flipped twice or not at all.
**Read.** Edelsbrunner–Harer ch. VI.3 (lower-star) and VII.1. Otter et al. [arXiv:1506.08903](https://arxiv.org/abs/1506.08903) ✓ §5.

### 5. Persistent homology: homology of the whole family at once
Inclusion K_i ⊆ K_j induces a linear map H_k(K_i) → H_k(K_j). A class is **born** at i if it is not in the image from
K_{i−1}, and **dies** at j if it merges into an older class there. The **structure theorem** says the whole family
decomposes uniquely into intervals [birth, death): the barcode, equivalently the persistence diagram.
**You have not met yet:** the algebra behind the structure theorem (a persistence module is a graded module over the
polynomial ring 𝔽[t], and finitely generated modules over a PID decompose). You do not need it to compute anything. It is
why the answer is unique.
**Exercise 2 (do this one).** Path graph with f = (5, 1, 3, 0.5, 4) on vertices 0–4. Lower the level from 5. Record when
each component appears and when it is absorbed, using the elder rule. You should get two finite classes and one essential
class. Check against `tests/test_union_find.py` and against `tda_panel.prominence.superlevel_h0`.
**Read.** EAT ch. 5 (persistence appears in "Sequences"; check the table of contents). Edelsbrunner–Harer ch. VII.
Carlsson, "Topology and data", [doi:10.1090/S0273-0979-09-01249-X](https://doi.org/10.1090/S0273-0979-09-01249-X).

### 6. H0 persistence = prominence = union-find
For H0 nobody needs matrices. Add vertices from highest to lowest. A vertex with no already-added neighbour starts a
component (a peak). A vertex whose added neighbours lie in several components merges them: the component with the highest
peak survives (elder rule) and the others die at this vertex (their col). A union-find structure does this in near-linear
time. The claim "death level of peak v = the highest pass on any path from v to higher ground" is proved in METHODS §2.
**Exercise 3.** Before reading the code: write the algorithm for Exercise 2's graph in R with a `parent` vector and a
`find()` function. Then read `prominence.superlevel_h0` (about 40 lines) and compare. Then break ties: f = (2, 0, 2). Which
peak survives, and why must the rule be deterministic?
**Read.** [Disjoint-set data structure](https://en.wikipedia.org/wiki/Disjoint-set_data_structure) (Wikipedia). [Topographic prominence](https://en.wikipedia.org/wiki/Topographic_prominence) (Wikipedia). Edelsbrunner–Harer ch. VII.2.

### 7. Morse theory: why peaks, cols and pits are the only things that happen
For a smooth function on a surface, the topology of the superlevel set changes only at critical points. Lowering the level:
a **maximum** creates a component (H0 birth). A **saddle** either joins two components (H0 death) or closes a ring around
a region (H1 birth). A **minimum** fills a ring (H1 death). The county surface is a discrete version of this.
**So:** H0 classes pair maxima with saddles; H1 classes pair saddles with minima. That is the whole dictionary for the app's
two homology dimensions.
**You have not met yet:** Morse theory proper (EAT ch. 7). Read it after homology; it will make the diagram feel inevitable.
**Read.** EAT ch. 7. Edelsbrunner–Harer ch. VI.

### 8. Merge trees: what the diagram forgets
The merge tree records which component merges into which. Two functions can have identical H0 diagrams and different merge
trees. The project's example: on a path A–x–B–y–C, compare f = (10, 4, 8, 5, 6) with f = (8, 4, 10, 5, 6). Same diagram
{(8, 4), (6, 5)}; in the first C merges into B and B into A, in the second both merge into the same peak.
**Exercise 4.** Verify that by hand, then find the test that encodes it (`test_same_diagram_different_merge_trees`).
**Read.** [Reeb graph](https://en.wikipedia.org/wiki/Reeb_graph) (Wikipedia). Edelsbrunner–Harer ch. VI.4.

### 9. Stability: the theorem that makes this statistics
d_B(Dgm(f), Dgm(g)) ≤ ‖f − g‖_∞. The bottleneck distance between diagrams is at most the largest pointwise difference
between the functions. Two consequences here. A shift f + c moves every point by (c, c) and leaves persistence alone
(METHODS §3). And noise at the single worst county bounds how far the whole diagram can move, which is why the project's
noise floor (0.46) is large: the worst counties are tiny.
**Read.** Cohen-Steiner, Edelsbrunner & Harer, "Stability of persistence diagrams", [doi:10.1007/s00454-006-1276-5](https://doi.org/10.1007/s00454-006-1276-5) ✓
([author PDF](https://pub.ista.ac.at/~edels/Papers/2007-01-StabilityPersistenceDiagrams.pdf) ✓). The statement and the first two pages are readable now; the
proof uses what you learn in EAT ch. 5.

### 10. Distances between diagrams
A matching between two diagrams pairs points with points or with the diagonal. Bottleneck = minimise the largest
displacement; q-Wasserstein = minimise the q-th root of the sum of q-th powers. Both are optimal-transport problems; the
vineyard matching in this project is the same assignment problem solved with `scipy.optimize.linear_sum_assignment`.
**Trap you already hit in the tests:** shifting a whole diagram by 5 does not cost 5. Once a shift exceeds half a point's
persistence it is cheaper to send that point to the diagonal. Hence centering before comparing years.
**Read.** Chazal & Michel [arXiv:1710.04019](https://arxiv.org/abs/1710.04019) ✓ §5. `tests/test_distances.py`.

### 11. Vineyards: persistence in a one-parameter family
Let f_t vary with t. Each diagram point traces a curve (a vine). The pairing is locally constant and changes only when two
simplices swap order in the filtration (a transposition). Between transpositions, a class's persistence is
f_t(peak) − f_t(col) for fixed vertices, which is why METHODS §4 can treat prominence as a linear outcome there and nowhere
else.
**Here.** With yearly data there is no continuous family, so the project matches consecutive years: same peak first, then
optimal matching among the leftovers within two county-steps (`vineyards.py`, decision P5-f).
**Read.** Cohen-Steiner, Edelsbrunner & Morozov, "Vines and vineyards" (SoCG 2006), [doi:10.1145/1137856.1137877](https://doi.org/10.1145/1137856.1137877).
Hickok, Needell & Porter, [arXiv:2107.09188](https://arxiv.org/abs/2107.09188) ✓, §2 for a gentle statement and §4 for the same construction on a map.

## A reading order for the next few weeks

1. EAT ch. 2, then Exercises 1–3 above. (Complexes; H0 by hand.)
2. EAT ch. 4. Redo Exercise 1 properly. (Homology.)
3. Otter et al. ✓ §2–5 as a bridge to persistence, then Exercise 2 again with the vocabulary.
4. METHODS §2–4 in this project. You will now be able to check every step.
5. EAT ch. 7 (Morse), then ch. 5 (sequences, persistence), then the stability paper.
6. Hickok, Needell & Porter ✓ end to end: it is this project's nearest relative.

## What you can skip for now
Cohomology (EAT ch. 6), sheaves (ch. 9), categorification (ch. 10), multiparameter persistence, Mapper. None is used here.

## Software, if you want to compute outside the project
Python: [GUDHI](https://gudhi.inria.fr/python/latest/) (`SimplexTree`, `bottleneck_distance`). R: the `TDA` package (`TDA::filtrationDiag`, `TDA::bottleneck`)
wraps GUDHI and Dionysus. `docs/R_PYTHON_ROSETTA.md` maps every call the project makes.
