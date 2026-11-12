# Methods

Status: the smoothing section (EB) is complete. Sections marked *(pending)* are written in the phase that implements them;
their specification is in `docs/BUILD_PROMPT.md` §3.

Contents: 1 Complex *(pending, Phase 7)* · 2 H0 and prominence *(pending, Phase 3)* · 3 Invariance *(pending)* ·
4 Linear response *(pending)* · **5 Small-area noise and empirical Bayes** · 6 Fixed pairs *(pending, Phase 5)* · 7 Prior art ·
8 Open questions · 9 Future work.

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

## 7. Prior art

- Hickok, Needell & Porter (2022), arXiv:2107.09188 — vineyards on LA-neighbourhood COVID case rates; NYC vaccination by ZIP.
- Feng, Hickok & Porter (2021), arXiv:2104.00720 — level-set complexes; COVID hotspots in LA neighbourhoods and California counties; boundary and hole caveats.
- Lee & Kim (2026), arXiv:2603.02289 — doubly robust topological treatment effects with silhouettes, for many i.i.d. shapes.
- Marshall (1991), JRSS-C — empirical-Bayes disease mapping. Riebler et al. (2016) — BYM2.
- Cohen-Steiner, Edelsbrunner & Harer (2007) — stability. Cohen-Steiner, Edelsbrunner & Morozov (2006) — vineyards.
- Dube, Lester & Reich (2010) — contiguous county-pair designs.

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
