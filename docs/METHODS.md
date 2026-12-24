# Methods

Status: complete for v1 (2026-11-13). Every result quoted here is produced by a tested command; numbers are for
`national_conus`, HIV diagnoses, global EB unless stated.

Contents: **1 The complex** · **2 H0, prominence and the merge tree** · **3 Invariance** · **4 Linear response** ·
**5 Small-area noise and empirical Bayes** · **6 Fixed pairs, the event study and its inference** · **6a Vineyards** ·
**6b Distances and the noise floor** · 7 Prior art · 8 Open questions · 9 Future work.

---

## 1. The complex: the nerve of the counties

**Definition.** Let $U_1,\dots,U_n$ be the closed county polygons. Their nerve $\mathcal N$ has vertex set $\{1,\dots,n\}$ and
a simplex $\sigma\subseteq\{1,\dots,n\}$ whenever $\bigcap_{i\in\sigma}U_i\neq\emptyset$. We keep simplices of dimension $\le 2$:
an edge $\{i,j\}$ when two counties touch (along a line or at a point), a triangle $\{i,j,k\}$ when three share a point.

**Why the nerve (D4).** *Nerve lemma:* if every non-empty finite intersection of the $U_i$ is contractible, then
$\mathcal N\simeq\bigcup_iU_i$. Counties are (unions of) closed discs and they tile the land, so the nerve has the homotopy type
of the land area: $\beta_0=1$ for a connected geography and $\beta_1=$ the number of holes in it. Both geographies give
$\beta=(1,0)$ (`complexes.betti_numbers`, a rank computation over $\mathbb Z/2$ that needs no GUDHI). The hypothesis fails for
69 county pairs whose intersection is disconnected (two separate boundary segments); the effect on $\beta$ is nil here, and
bounding it in general is an open item (§8).

**Flag complex, for comparison.** The flag (clique) complex of the adjacency graph fills every 3-clique. Three counties can be
pairwise adjacent with empty triple intersection (they surround water or excluded land); the flag complex fills that triangle
and the nerve does not. Nationally: 6,316 flag triangles against 6,286 nerve triangles. H0 depends only on the 1-skeleton, so
it is identical under both; H1 is not (§6b).

**Point contacts.** 352 of the 9,208 national edges join counties that meet only at a point (queen contiguity). Dropping
them gives the "rook" graph, the zero-threshold case of a minimum-shared-boundary rule. Effect on the diagrams: §6b.

**Connecticut.** Its county panel is unusable (planning regions replaced counties), so its eight counties are collapsed to one
supervertex. Collapsing a contractible subcomplex to a point is a homotopy equivalence, so $\beta$ is unchanged; what is lost
is any class with a peak or col inside Connecticut.

**State geographies (D11).** A state alone would make every border county an edge of the world. `state:XX` therefore adds
the out-of-state neighbours of its counties as a buffer, plus any outside county entirely enclosed by members (otherwise the
buffer itself would create a hole, a spurious $H_1$ class). Buffer vertices take part in the filtration; classes whose peak is
a buffer vertex are not reported.

---

## 2. H0 of the superlevel filtration is topographic prominence (§H0)

**Setting.** A graph $G=(V,E)$ (the 1-skeleton of the nerve; triangles do not affect H0) and $f:V\to\mathbb R$. For a threshold $r$,
the superlevel graph $G_r$ has vertices $\{v:f(v)\ge r\}$ and those edges $\{x,y\}$ with $\min(f(x),f(y))\ge r$. Lowering $r$ from
$+\infty$ adds vertices in decreasing order of $f$; an edge appears at the moment its lower endpoint appears.

**Convention (sign discipline).** GUDHI computes sublevel persistence, so the code filters $g=-f$ and converts back with
`to_superlevel(b, d) = (−b, −d)`. Stored classes satisfy birth $=f(\text{birth vertex})\ \ge$ death $=f(\text{death vertex})$.
Cheap check: a peak is born high and dies lower, so birth − death ≥ 0; if a stored persistence is ever negative a sign was flipped twice or not at all.

**Births.** When $x$ is added, every neighbour already present has $f\ge f(x)$. If $x$ has no such neighbour it starts a new
component: $x$ is a local maximum and a class is born at $f(x)$. Otherwise $x$ joins an existing component and creates nothing.

**Deaths (elder rule).** If the already-present neighbours of $x$ lie in $k\ge2$ different components, adding $x$ merges them.
One class must survive; by convention the **elder** — the component whose peak is highest — survives and the other $k-1$ die at
$r=f(x)$. Vertex $x$ is their **col**. The global maximum of each connected component of $G$ never dies (an essential class).

**Claim.** For a peak $v$ that is not a component maximum,
$$d(v)=\max_{P:\,v\leadsto\{w:\,f(w)>f(v)\}}\ \min_{x\in P}f(x),\qquad \operatorname{pers}(v)=f(v)-d(v),$$
the max being over paths from $v$ to any strictly higher vertex. This is the mountaineer's prominence: the least descent needed to
reach higher ground.

*Proof.* Let $r^*$ be the right-hand side. (i) For $r>r^*$ no path in $G_r$ joins $v$ to a higher vertex, so $v$ is the highest
vertex of its component of $G_r$: its class is alive. (ii) At $r=r^*$ some path $P$ with $\min_Pf=r^*$ lies in $G_{r^*}$, so $v$'s
component now contains a higher vertex $w$. Before this level $v$'s component had peak $v$ and $w$'s had a peak at least $f(w)>f(v)$;
they merge at $r^*$ and the elder rule kills the one with the lower peak, $v$'s. So $v$'s class dies exactly at $r^*$, and the col is
the vertex of $P$ attaining the minimum. $\square$
(With ties in $f$, "higher" means earlier in the deterministic order of `filtrations.entry_rank`: by $f$, then by lower vertex index.)

**The merge tree.** Record each death as (child peak, parent peak, merge level $=f(\text{col})$, col), the parent being the peak
of the surviving component. The H0 diagram keeps only (birth, death) of each child and forgets the parent, so it is a lossy summary.
Example: peaks $A=10$, $B=8$, $C=6$.
Map 1 ($A - 4 - B - 5 - C$ along a path): $C$ merges into $B$ at 5, then $B$ into $A$ at 4.
Map 2 ($B - 4 - A - 5 - C$): $C$ merges into $A$ at 5, and $B$ into $A$ at 4.
Both have diagram $\{B:(8,4),\ C:(6,5)\}$; the trees differ ($C\to B\to A$ versus $C\to A\leftarrow B$). Epidemiologically:
a secondary hotspot hanging off a regional hub versus two hotspots each attached directly to the main one.
(`tests/test_persistence.py::test_two_maps_share_one_h0_diagram`, `tests/test_prominence.py::test_same_diagram_different_merge_trees`.)

**Union-find.** The sweep above is implemented with a disjoint-set forest: one `find` per already-present neighbour, a `union`
per merge, and the peak stored at each root. Sorting costs $O(n\log n)$, the sweep $O(m\,\alpha(n))$.
`prominence.superlevel_h0` is Seth's to write (`UNION_FIND_MODE: seth_first`); its docstring is the specification and
`tests/test_prominence.py` checks it against GUDHI, including ties, isolated vertices and three components meeting at one vertex.

**H1 ("pits").** A 1-cycle is born when an edge closes a loop not yet filled by triangles — at the $f$ of that edge's lower
endpoint — and dies when the last triangle filling it enters — at the lowest vertex of that triangle. Caution, learned from a test:
the ring closes at the lowest $f$ on the *particular* cycle that first exists, which with corner (queen) contacts can be a shorter
cycle than the full ring of neighbours.

## 3. Invariance: year fixed effects drop out of persistence

Let $f_t=g+\delta_t$ with $\delta_t$ constant across vertices. For a simplex $\sigma$, $\min_{v\in\sigma}f_t(v)\ge r\iff\min_{v\in\sigma}g(v)\ge r-\delta_t$,
so $K_t(r)=K_g(r-\delta_t)$ for every $r$: the filtration is the same family of complexes, reindexed. Inclusions are preserved,
so the persistence module of $f_t$ is that of $g$ shifted by $\delta_t$, every pair maps $(b,d)\mapsto(b+\delta_t,d+\delta_t)$, and
$b-d$ is unchanged. In logs a common multiplicative shock (national testing volume, a reporting change) is exactly such a shift —
the same reason a log link absorbs a year effect in PPML. Births, deaths, landscapes and Betti curves are indexed by $r$ and do
move; they must be computed after subtracting the year's median $f$ (`filtrations.center`, column `f_median` in the diagram tables).
Not invariant even after centering: anything that changes the *shape* of the map, such as a shock that differs across space (2020).
(`test_shift_invariance`, `test_centering_removes_a_year_effect`.)

## 4. Linear response: what a persistence regression identifies

Let $f_t(v)=\alpha_v+\delta_t+\tau D_{vt}+\varepsilon_{vt}$ and suppose that, over the years considered, the perturbation does not
reorder the simplices that decide a given pair, so peak $v$ stays paired with col $c$. Then
$$p_{vt}=f_t(v)-f_t(c)=(\alpha_v-\alpha_c)+\tau\,(D_{vt}-D_{ct})+(\varepsilon_{vt}-\varepsilon_{ct}).$$
$\delta_t$ cancels within the year (section 3); $\alpha_v-\alpha_c$ is a pair fixed effect. Regressing prominence on pair and year
effects and $D_v-D_c$ is therefore a contiguous-county-pair difference-in-differences in which the topology chose the pairs —
with the caveat that peak and col need not be adjacent: the col is the lowest point on the best path, possibly several counties away.
Sign check: treatment that lowers diagnoses at the peak only ($\tau<0$, $D_v=1$, $D_c=0$) lowers prominence. ✓ Treatment at the col
only raises it — a "treated control" reads as a growing hotspot.
Stability bounds the whole exercise: $d_B\big(\mathrm{Dgm}(f_t-\delta_t),\mathrm{Dgm}(\alpha+\varepsilon_t)\big)\le\lVert\tau D_t\rVert_\infty$.
Where the pairing is stable the topology adds nothing beyond a pair design; the new information is at the transpositions, when a
pairing changes (hotspots merging, splitting, appearing). (`test_linear_response`, `test_stability`.)

---

## 5. Small-area noise and empirical-Bayes smoothing

Notation. Unit $i$ (a county, or the Connecticut supervertex) in one pooling window has exposure $n_i$ (person-years aged 13+)
and count $y_i$. The rate is $\theta_i$ per person-year; the function fed to the filtration is $f_i=\log(10^5\,\hat\theta_i)$.

### 5.1 Why raw rates are unusable (delta method)

Let $y\sim\text{Poisson}(\mu)$, $\mu=n\theta$. With $g(y)=\log(y/n)$, $g'(\mu)=1/\mu$, so
$$\operatorname{Var}\big[\log(y/n)\big]\approx g'(\mu)^2\operatorname{Var}(y)=\frac{1}{\mu^2}\,\mu=\frac1\mu .\tag{N-1}$$
A county expecting 4 diagnoses has SD $\approx 0.5$ log points; one expecting 400 has $0.05$. The stability theorem bounds
diagram perturbations by $\lVert h\rVert_\infty$, so the noisiest county sets the noise floor for the whole diagram. The pipeline
reports `expected_count` $=n_i\,m^{\text{pool}}$ and `sd_log_delta` $=1/\sqrt{\texttt{expected\_count}}$, where
$m^{\text{pool}}=\sum_i \mathbb E[y_i\mid\text{data}]/\sum_i n_i$ is the window's pooled rate.
Cheap check of (N-1): it is dimensionless, and it falls as $\mu$ rises. ✓.

### 5.2 The gamma–Poisson model

$$\theta_i\sim\text{Gamma}(a,b)\ \ (\text{shape }a,\ \text{rate }b),\qquad y_i\mid\theta_i\sim\text{Poisson}(n_i\theta_i).\tag{EB-1}$$
Prior mean and variance: $m=a/b$, $A=a/b^2$; inversely $a=m^2/A$, $b=m/A$.

**Posterior with an exact count.** Multiply prior and likelihood and keep the terms in $\theta$:
$$p(\theta\mid y)\ \propto\ \theta^{a-1}e^{-b\theta}\cdot(n\theta)^{y}e^{-n\theta}\ \propto\ \theta^{a+y-1}e^{-(b+n)\theta},$$
so $\theta\mid y\sim\text{Gamma}(a+y,\ b+n)$ and
$$\hat\theta=\mathbb E[\theta\mid y]=\frac{a+y}{b+n}.\tag{EB-2}$$

**This is Marshall's estimator.** Write $r=y/n$ and substitute $a=mb$:
$$\frac{a+y}{b+n}=\frac{b}{b+n}\,m+\frac{n}{b+n}\,r=m+C\,(r-m),\qquad C=\frac{n}{b+n}.$$
With $b=m/A$: $C=\dfrac{n}{m/A+n}=\dfrac{A}{A+m/n}$, the shrinkage weight of build prompt §3.6. ✓
Checks: $n\to\infty\Rightarrow C\to1$ (no shrinkage); $A\to0\Rightarrow C\to0$ (all units equal the mean); $y=0\Rightarrow\hat\theta=m(1-C)>0$, so the log is defined.

**Marginal distribution.** Integrating $\theta$ out,
$$P(y=k)=\int_0^\infty\frac{(n\theta)^ke^{-n\theta}}{k!}\,\frac{b^a\theta^{a-1}e^{-b\theta}}{\Gamma(a)}\,d\theta
=\frac{n^k}{k!}\,\frac{b^a}{\Gamma(a)}\,\frac{\Gamma(a+k)}{(b+n)^{a+k}},\tag{EB-3}$$
using $\int_0^\infty\theta^{s-1}e^{-c\theta}d\theta=\Gamma(s)/c^{s}$ with $s=a+k$, $c=b+n$. This is negative binomial with size $a$ and
success probability $b/(b+n)$; mean $nm$, variance $nm+n^2A$ (Poisson variance plus between-unit variance).

### 5.3 Marshall's method of moments (the §3.6 baseline)

$$r_i=\frac{y_i}{n_i},\quad m=\frac{\sum y_i}{\sum n_i},\quad s^2=\frac{\sum n_i(r_i-m)^2}{\sum n_i},\quad
A=\max\!\Big(0,\ s^2-\frac{m}{\bar n}\Big),\quad C_i=\frac{A}{A+m/n_i},\quad\hat\theta_i=m+C_i(r_i-m).$$
Why $s^2-m/\bar n$: $\mathbb E[(r_i-m)^2]=A+m/n_i$ (between-unit variance plus Poisson variance of a rate), so
$\mathbb E[s^2]\approx A+m\,\frac{\sum n_i\cdot(1/n_i)}{\sum n_i}=A+\frac{m}{\bar n}$, since $\sum_i 1 /\sum_i n_i=1/\bar n$.

Hand-worked example (`tests/test_smoothing.py::test_marshall_hand_worked_three_counties`): $y=(10,30,60)$, $n=(1000,2000,3000)$.
$r=(0.010,0.015,0.020)$, $m=100/6000=1/60$.
$s^2=\big[1000(1/150)^2+2000(1/600)^2+3000(1/300)^2\big]/6000=(1/12)/6000=1/72000$.
$m/\bar n=(1/60)/2000=1/120000$, so $A=1/72000-1/120000=1/180000$.
$m/n_i=(1/60000,\ 1/120000,\ 1/180000)$, so $C=(1/4,\ 2/5,\ 1/2)$ and $\hat\theta=(0.0150,\ 0.0160,\ 0.01833)$.

### 5.4 Suppressed counts are interval-censored (DECISIONS G0-5)

In the AtlasPlus HIV series a published count is $0$ or $\ge5$; "Data suppressed" therefore means $y\in\{1,2,3,4\}$
(an inference from the data, to be confirmed against the technical notes). The §3.6 rule "$C_i=0\Rightarrow\hat\theta_i=m$" ignores
that. By Bayes with the event $E=\{\ell\le y\le h\}$:
$$p(\theta\mid E)\ \propto\ p(\theta)\sum_{k=\ell}^{h}P(y=k\mid\theta)
=\sum_{k=\ell}^{h}\underbrace{\frac{n^k}{k!}\frac{b^a}{\Gamma(a)}\frac{\Gamma(a+k)}{(b+n)^{a+k}}}_{P(y=k)\ \text{by (EB-3)}}\ \text{Gamma}(\theta;\,a+k,\,b+n).$$
So the posterior is a finite mixture of the conjugate posteriors with weights $w_k=P(y=k)/\sum_{j=\ell}^hP(y=j)$, and
$$\hat\theta=\mathbb E[\theta\mid E]=\sum_{k=\ell}^{h}w_k\,\frac{a+k}{b+n},\qquad
\mathbb E[\theta^2\mid E]=\sum_{k=\ell}^{h}w_k\,\frac{(a+k)(a+k+1)}{(b+n)^2}.\tag{EB-4}$$
(The second moment of $\text{Gamma}(s,c)$ is $s(s+1)/c^2$.) Checks: $\ell=h$ gives (EB-2); $\hat\theta$ is a weighted average of the
exact-count answers for $k=\ell..h$, so it lies strictly between them (tested); it agrees with direct numerical integration (tested).
Direction of the correction relative to $\hat\theta=m$: a small county ($nm\ll1$) is pulled **up** (knowing $y\ge1$ is informative);
a large county ($nm\gg4$) is pulled **down**.

### 5.5 Pooled windows and the Connecticut supervertex: the exact version

A unit may consist of several cells $c$ (county-years in a 3-year window; region-years for Connecticut), each with its own exposure
$n_c$ and its own censoring set $S_c$ (a single value if published, $\{1..4\}$ if suppressed), sharing one $\theta$. Conditional on
$\theta$ the cells are independent Poisson, so
$$P(E\mid\theta)=\prod_c\sum_{k_c\in S_c}\frac{(n_c\theta)^{k_c}e^{-n_c\theta}}{k_c!}
=e^{-N\theta}\sum_{K}c_K\,\theta^{K},\qquad N=\sum_cn_c,\quad c_K=\sum_{\substack{(k_c):\,k_c\in S_c\\ \sum k_c=K}}\ \prod_c\frac{n_c^{k_c}}{k_c!}.$$
$c_K$ is the coefficient of $\theta^K$ in a product of short polynomials, i.e. a **convolution** of the sequences
$u_c(k)=n_c^k/k!$, $k\in S_c$. Multiplying by the prior and integrating term by term exactly as in (EB-3):
$$p(\theta\mid E)=\sum_K W_K\,\text{Gamma}(\theta;\,a+K,\,b+N),\qquad W_K\ \propto\ c_K\,\frac{\Gamma(a+K)}{(b+N)^{a+K}},\tag{EB-5}$$
and $\hat\theta$, $\mathbb E[\theta^2\mid E]$ follow as in (EB-4) with $(k,n)\to(K,N)$. Treating a pooled window as one interval
$[\sum\ell_c,\sum h_c]$ would instead use $c_K=N^K/K!$, which wrongly allows, e.g., all the uncertainty to sit in one year; (EB-5)
keeps "each suppressed year is 1–4". Published cells contribute a factor independent of $K$ and drop out of $W_K$.
Cells that are "not available" are omitted from $N$ and from the product; a unit with no observed cell gets the prior,
$\hat\theta=m$ (this is where §3.6's $C_i=0$ rule survives). Assumption to remember: $\theta$ is constant within a window.

### 5.6 Estimating the prior with censoring: marginal maximum likelihood

The marginal probability of unit $i$'s data is, from (EB-5),
$$L_i(a,b)=\frac{b^a}{\Gamma(a)}\sum_Kc_{iK}\,\frac{\Gamma(a+K)}{(b+N_i)^{a+K}},\tag{EB-6}$$
and $(\hat a,\hat b)=\arg\max\sum_i\log L_i$ over observed units, parametrised as $(\log m,\log a)$ and maximised by L-BFGS-B.
Why not Marshall's moments here: they need every $r_i$, and a third of them are censored. Plugging in midpoints (2.5) is biased in a
known way — it overstates small counties whose true expected count is far below 2.5 — and, separately, Marshall's $m$ is
population-weighted (see R2). ML uses exactly the information the data give: $P(1\le y\le4)$ for a suppressed unit.
Simulation check (tested): with a true prior, lognormal exposures and 1–4 suppression at a rate like the real panel's, ML recovers
$m$ within 6% and $a$ within 15%.

### 5.7 Local EB

For unit $i$ with nerve neighbours $\mathcal N(i)$, the prior moments $(m_i,A_i)$ are Marshall's moments over $\{i\}\cup\mathcal N(i)$.
Censored neighbours enter at $\mathbb E[K_j\mid E_j]=\sum_KW_{jK}K$ under the global fit (one EM-type step, not full local ML:
seven-unit neighbourhoods cannot support a two-parameter likelihood fit). Unit $i$'s own data are then treated exactly with (EB-5)
under $\text{Gamma}(m_i^2/A_i,\ m_i/A_i)$. If $A_i=0$, $\hat\theta_i=m_i$. If the neighbourhood has no cases ($m_i=0$) the local
moments are degenerate and the unit uses the global prior (`local_fallback = True`; 0.7% of national unit-windows).

### 5.8 Remarks and limits

- **R1 — what is logged.** $f=\log(10^5\hat\theta)$ is the log of the posterior mean, not the posterior mean of the log
  (Jensen: the latter is smaller by about half the squared posterior CV, which is largest for zero and suppressed units).
  `theta_sd` is stored so the Phase 5 bootstrap and any later switch are possible.
- **R2 — the prior mean is not the national rate.** The ML prior mean of county rates is ≈ 8 per 100k for diagnoses, while the
  pooled rate is ≈ 14.5: rates rise with county size, and the likelihood weights counties, not people. Global EB therefore shrinks
  small counties toward ≈ 8; Marshall's moments would shrink them toward ≈ 14.5, a level set by large cities. The gamma prior with a
  common mean is itself misspecified for the same reason (the mean should depend on size/urbanicity). Local EB and BYM2 relax it.
- **R3 — pooling.** Windows are trailing: window $w$ ending in year $t$ covers $t-w+1..t$ and is labelled by $t$. Trailing windows
  leak treatment timing backward only by construction of the label (a 2021 window contains 2019–2021); the fixed-pair pre-period
  (2012–2014) is a single window ending 2014 and never touches 2016–2017.
- **R4 — denominators.** Exposure is the 13+ population of `denominators.py` (DECISIONS G0-4a/b); Census base is Vintage 2020.
- **R5 — BYM2.** `r/smooth_bym2.R` writes the same schema but has not been run (INLA unavailable for the installed R).

---

## 6. Fixed pairs, the event study and its inference

**Pairs (D8, P5-a).** Let $\mathcal P$ be the finite, non-zero-persistence $H_0$ classes of the diagram of the 2012–2014 pooled
surface, peak not in a buffer. Each is a pair $p=(v_p,c_p)$ of a peak and its col. $|\mathcal P|=453$; 29 have an EHE peak and
an untreated col. The window is disjoint from the 2016–2017 selection years by construction (asserted in code and in a test).
The pairs are then **held fixed**: for every year $t$,
$$y_{pt}=f_t(v_p)-f_t(c_p),$$
whether or not $v_p$ is still a peak or $c_p$ its col in year $t$. Under §4, while the pairing holds, $y_{pt}$ is the class's
prominence. It holds in 11% of annual pair-years; elsewhere $y_{pt}$ is still a well-defined contrast between two fixed
counties, and may be negative.

**Model.** With $D_p=\mathbf 1[v_p\text{ EHE}]-\mathbf 1[c_p\text{ EHE}]\in\{0,1\}$, event time $k=t-2020$, reference $k=-1$:
$$y_{pt}=a_p+g_t+\sum_{k\ne-1}\beta_k\,\mathbf 1[t-2020=k]\,D_p+e_{pt}.$$
2020 is dropped (D9). Because $y=f(v)-f(c)$ exactly and the regressors are the same,
$$\hat\beta_k(y)=\hat\beta_k\big(f(v)\big)-\hat\beta_k\big(f(c)\big)$$
in any common sample (OLS is linear in the outcome). The script verifies this to $4\times10^{-15}$.

**Estimation.** On a balanced panel the two-way within transformation is exact:
$\tilde z_{pt}=z_{pt}-\bar z_{p\cdot}-\bar z_{\cdot t}+\bar z_{\cdot\cdot}$; then $\hat\beta=(\tilde X'\tilde X)^{-1}\tilde X'\tilde y$.
Cluster-robust covariance (CR1), clusters $g$ = state of the peak:
$$\hat V=c\,(\tilde X'\tilde X)^{-1}\Big(\sum_g\tilde X_g'\hat u_g\hat u_g'\tilde X_g\Big)(\tilde X'\tilde X)^{-1},\qquad
c=\frac{G}{G-1}\cdot\frac{n-1}{n-K-T},$$
with $K$ slope coefficients and $T$ year effects counted and the pair effects not (they are nested in the clusters). This is
fixest's default, and `inference.fit` reproduces fixest's estimates to $10^{-13}$ and its standard errors exactly (tested).

**A saturated event study does not respond to trimming the pre-period.** Each $\hat\beta_k$ is a difference-in-differences
between year $k$ and the reference year. Dropping other years leaves it unchanged on a balanced panel. Restricting to 2012
onward (P5-n) therefore cannot change the post coefficients (for $f(\text{peak})$ the post $F$ is 5.16 in both); it only removes pre coefficients
from the pre-trend test.

**Wild cluster restricted bootstrap (P5-p).** For $H_0:\beta_S=0$ and the statistic $W=\hat\beta_S'\hat V_{SS}^{-1}\hat\beta_S/|S|$:
1. Fit the model with $H_0$ imposed (regress $\tilde y$ on $\tilde X_{-S}$); keep fitted values $\tilde y^0$ and residuals $\tilde u^0$.
2. Draw $w_g\in\{-1,+1\}$ with equal probability, one per cluster. Set $y^*=\tilde y^0+w_{g(p)}\tilde u^0$ and re-apply the within
   transformation (the reweighted residuals are no longer year-demeaned).
3. Re-estimate the unrestricted model on $y^*$, with its own $\hat V^*$; compute $W^*$.
4. $p=\Pr^*(W^*\ge W)$ over 9,999 draws.
Imposing the null and studentising are what give the procedure good size with few treated clusters (Cameron, Gelbach & Miller
2008). Here 18 of 48 clusters contain a treated pair.

**Results** (pre-trend / post, wild $p$): prominence 0.17 / 0.59; suppressed counts at 1: 0.14 / 0.66; at 4: 0.12 / 0.58;
col published 0.87 / 0.55; adjacent pairs 0.20 / 0.83; $f(\text{peak})$ <0.0001 / 0.0091; $f(\text{col})$ 0.37 / 0.53;
$f(\text{peak})$ from 2012: 0.0052 / 0.0073. Analytic $p$-values for the prominence pre-trend are 0.0006–0.0022: the difference is
the over-rejection of CR1 with few treated clusters.

**Parametric bootstrap (P5-q).** For each available cell draw $y^*\sim\text{Poisson}(n\hat\theta)$, replace a draw in $\{1,\dots,4\}$ by the
censored interval $[1,4]$ (the publication rule), re-estimate the prior by censored ML, re-smooth, recompute $H_0$. From
$B=200$ replicates: sd of fixed-pair prominence (median 0.41; EHE pairs 0.30); for EHE pairs sd of $f(\text{peak})$ 0.06 and of
$f(\text{col})$ 0.30; sd of an event-study coefficient from count noise alone 0.084 (prominence), 0.028 ($f$(peak)), 0.078
($f$(col)), against a median clustered se of 0.099. So roughly $(0.084/0.099)^2\approx 0.7$ of a prominence coefficient's
sampling variance is count noise and suppression, almost all of it at the col. The replicates resample around $\hat\theta$, which
is already shrunk, and are shrunk again: their means are not centred on the estimates, and only their spreads are used.

**Reading.** No post-2020 effect on prominence is detectable; the interval is wide enough to include both zero and a decline
of about 30%. $f(\text{peak})$ falls after 2020 but fails pre-trends, on 2008–2011 and still from 2012. Nothing here corrects for
regression to the mean or for the selection of pairs by the outcome surface.

## 6a. Vineyards

Classes of consecutive years are matched (P5-f, P5-g): (i) identity of the peak county; (ii) among the leftovers, the optimal
partial matching for the cost $\max(|b-b'|,|d-d'|)$ on centered coordinates, with unmatched points sent to the diagonal at cost
$(b-d)/2$, admissible only for peaks at graph distance $\le 2$. The second step is the 1-Wasserstein matching with the
$L^\infty$ ground metric, solved exactly as an assignment problem on the $(m+k)\times(m+k)$ augmented matrix. Events: birth,
death, peak shift (matched in step ii), col switch, parent switch (the parent is the elder peak in the merge tree, §2).
A true vineyard (Cohen-Steiner, Edelsbrunner & Morozov 2006) follows a continuous family $f_t$ and updates the pairing at
each transposition; with annual data there is no such family, and this matching is a discrete substitute, not the same object.

## 6b. Distances and the noise floor

For diagrams $A,B$ (finite classes, centered), with $\Gamma$ the partial matchings and unmatched points sent to the diagonal:
$$d_B(A,B)=\min_{\gamma\in\Gamma}\max_{a}\|a-\gamma(a)\|_\infty,\qquad W_2(A,B)=\Big(\min_{\gamma\in\Gamma}\sum_a\|a-\gamma(a)\|_\infty^2\Big)^{1/2}.$$
The essential $H_0$ class is compared separately by $|b-b'|$. **Stability** gives $d_B(\mathrm{Dgm}f,\mathrm{Dgm}g)\le\|f-g\|_\infty$.
A common shift is not a small perturbation in this metric: once it exceeds half a class's persistence the class is cheaper to
send to the diagonal, so distances between uncentered diagrams saturate and mean nothing. Hence centering (D6).

**Noise floor.** $\phi=\operatorname{median}_{b,t}\,d_B(\mathrm{Dgm}f_t^{*b},\mathrm{Dgm}f_t)$ over bootstrap replicates $b$ and years $t$: 0.46
(5–95%: 0.35–0.74). Median $d_B$ between consecutive years: 0.39; 13 of 16 steps are $\le\phi$. Median prominence: about 0.4.
Year-to-year movement of the national annual $H_0$ diagram is mostly within count noise.

**Robustness to the complex** (annual; bottleneck distance from the nerve diagram, median over years / maximum): flag complex
$H_0$ 0 / 0 (as it must be), $H_1$ 0.12 / 0.48; rook graph $H_0$ 0.14 / 0.36, $H_1$ 0.24 / 0.60. The choice of complex moves the
diagram by less than count noise does.

---

## 7. Prior art

- Hickok, Needell & Porter (2022), arXiv:2107.09188 — vineyards on LA-neighbourhood COVID case rates; NYC vaccination by ZIP.
- Feng, Hickok & Porter (2021), arXiv:2104.00720 — level-set complexes; COVID hotspots in LA neighbourhoods and California counties; boundary and hole caveats.
- Lee & Kim (2026), arXiv:2603.02289 — doubly robust topological treatment effects with silhouettes, for many i.i.d. shapes.
- Marshall (1991), JRSS-C — empirical-Bayes disease mapping. Riebler et al. (2016) — BYM2.
- Cohen-Steiner, Edelsbrunner & Harer (2007) — stability. Cohen-Steiner, Edelsbrunner & Morozov (2006) — vineyards.
- Dube, Lester & Reich (2010) — contiguous county-pair designs. Cameron, Gelbach & Miller (2008) — wild cluster bootstrap.

## 8. Open questions

- **Topological DiD for one evolving field.** Lee & Kim's units are many i.i.d. shapes; here there is one shape per geography-year
  with treatment assigned to vertices inside it, so interference is built in. A possible methods paper.
- **Cols are small counties.** Prominence $=f(\text{peak})-f(\text{col})$ inherits its noise mostly from the col, whose value is
  often a censored or zero-count posterior. How much of measured prominence variation is col noise? (Phase 4 "impact of suppression".)
- **Size-dependent prior mean** (R2): would a prior with $\log m_i=\alpha+\beta\log n_i$ change the diagram materially?
- **Collapsing Connecticut:** state the homotopy argument (quotient by a contractible subcomplex) explicitly.
- **Non-contractible pairwise intersections** (69 county pairs): bound their effect on the nerve-lemma equivalence.

## 9. Future work (out of scope for v1)

Metric swap (Social Connectedness Index or commuting flows instead of contiguity) · multiparameter persistence · Mapper on county
covariates as an overlap diagnostic · a formal topological DiD estimator · sub-county LA geography · deployment.
