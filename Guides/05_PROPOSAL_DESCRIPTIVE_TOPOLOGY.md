# Proposal: a descriptive topology of HIV hotspots in the United States, 2008–2024

**Seth Meyer · draft of November 13, 2026**

## 1. The question, restated

I set out to learn what Ending the HIV Epidemic (EHE) funding did to HIV rates, and I chose the topology of the county rate
surface as the way in. The causal part of that plan did not survive contact with the data, for a reason that is itself a
finding. This proposal is for the part that did survive: a description of where HIV diagnosis hotspots are, how they are
organised, how that organisation moves, and how much of what any such description shows is measurement noise. It includes
the null result on prominence, reported straight.

The proposed contribution is descriptive and methodological. It does not claim an effect of EHE.

## 2. Why a descriptive paper is worth writing

Place-based health policy runs on lists of places. EHE Phase I named 48 counties, Washington DC, San Juan and seven states
on the basis of counts in 2016–2017. Three questions about any such list are descriptive, and all three are open:

1. **Is "hotspot" well defined?** A list by count selects large counties. A list by rate selects small noisy ones. Neither
   says what a place is high *relative to*.
2. **Is the county the right unit?** If the epidemic is organised in multi-county regions, a county-level designation
   treats part of a region and calls the rest a control.
3. **How much of the map is real?** With suppressed counts and small populations, some apparent structure is noise.
   Nobody plans around a hotspot that is a rounding artefact, if they know it is one.

Topological summaries give sharp, threshold-free answers to (1) and (2), and the project's bootstrap gives a number for (3).

## 3. The three objects

### 3.1 Vineyards
**What it is.** For each year, every local maximum of the smoothed log rate (a *peak*) is paired with the saddle (*col*) at
which it would merge into a higher peak. Prominence is the difference in log rates between them. A vineyard links each
year's peaks to the next year's: the same county if it is still a peak, otherwise the nearest matching peak within two
county-steps. Each linked sequence is a *vine*. Every year in which a vine's comparison changes is marked: the peak moved
to a neighbouring county, the col switched, or the hotspot now merges into a different larger hotspot.

**What it means.** A vine is a hotspot followed through time. Its markers say when the hotspot's relationship to its
surroundings changed, as distinct from when its own rate changed.

**Why it is important.** It converts a sequence of maps into a panel of hotspots with an explicit record of when the panel's
units are comparable across years. Findings so far (national, HIV diagnoses): on annual surfaces 44% of hotspot-years keep
the same peak county, 28% continue by a shift to a nearby county, and 28% are new; among those that keep their peak, the col
changes in 69%. With three-year pooling: 70%, 13%, 17%, and 56%. Seventy-one vines last all 17 years, 28 of them with an
EHE county as the peak. Persistent hotspots exist and are mostly the large urban ones; the rest of the diagram churns.

### 3.2 Basins
**What it is.** Assign every county to the peak reached by repeatedly stepping to its highest neighbour. The counties
sharing a peak form a *basin*. Basins partition the map. They are computed for four periods: 2012–2014, 2016–2017,
2018–2019 and 2022–2024.

**What it means.** A basin is the region organised around a hotspot in that period: the counties on its slopes.

**Why it is important.** Basins are the natural candidate for "the unit of the epidemic". They show which designated
counties are peaks and which are slopes of another county's peak, and they show regions that cross state lines. In
California, four of the eight EHE counties are never a peak in any year; the basin containing San Diego and Riverside has
had Imperial County, which is not designated, as its peak since 2016–2017; San Bernardino has drained to Clark County,
Nevada. Nationally, basins are unstable: about 35% of counties (65% of population) keep the same basin peak between
consecutive periods. That instability is a result to report, and a caution against treating basins as fixed units.

### 3.3 The noise floor
**What it is.** Redraw every county-year count from a Poisson distribution with the estimated mean; reapply CDC's rule that
hides counts of 1 to 4; re-smooth; recompute the peaks. Repeat 200 times. The *noise floor* is the typical distance
(bottleneck distance) between the diagram of a redraw and the diagram actually estimated for the same year.

**What it means.** It is how far the summary moves when nothing has changed except sampling.

**Why it is important.** It is the yardstick for every other statement. Nationally, on annual surfaces, the noise floor is
0.46 log points. The median prominence is about 0.4. The median distance between consecutive years' diagrams is 0.39, and
13 of 16 year-to-year steps are at or below the floor. So: most year-to-year change in the national diagram cannot be told
apart from count noise, and a typical hotspot's prominence is no larger than the noise in the diagram. The same simulation
shows where the noise lives. For pairs with an EHE peak, the standard deviation of the peak's log rate across redraws is
0.06; of the col's, 0.28.

To my knowledge a simulated noise floor of this kind has not been reported for topological summaries of county disease
data. It is the piece most likely to be useful to others, including people who would otherwise over-read such maps.

## 4. The honest null on prominence

**Design.** 451 peak–col pairs defined on 2012–2014 (before the 2016–2017 selection years) and held fixed; 29 pairs have an
EHE peak and an untreated col, in 18 states. Outcome: prominence. Pair and year fixed effects, 2020 dropped, 2019 as
reference, clustering by state, wild cluster bootstrap for the tests.

**Result.** No detectable effect.

| Outcome | Post-2020 coefficients (log points) | Joint post test (wild p) | Joint pre-trend test (wild p) |
|---|---|---|---|
| Prominence | −0.10 to −0.17 | 0.59 | 0.08 |
| f(peak) | −0.08 to −0.17 | 0.010 | < 0.0001 |
| f(peak), 2012 onward | −0.08 to −0.17 | 0.010 | 0.008 |
| f(col) | −0.02 to +0.08 | 0.65 | 0.22 |

**Raw interpretation, in plain terms.**

- *Prominence.* After 2020, treated hotspots stand about 10 to 16 percent less far above their saddles than before,
  relative to untreated hotspots (exp(−0.10) − 1 ≈ −10%; exp(−0.17) − 1 ≈ −16%). The standard errors are near 0.10 log
  points, so a 95% interval for a typical coefficient runs from roughly a 30% decline to a small increase. The data are
  consistent with no change and with a substantial one. This is an uninformative null, not evidence of no effect.
- *The peak side.* Diagnosis rates at treated peaks fell 8 to 16 percent after 2020 relative to untreated peaks, and that
  drop is statistically distinguishable from zero. But the same counties were 23 to 35 percent *higher* relative to
  untreated peaks in 2008–2011 than in 2019 (coefficients +0.21 to +0.30). The post-2020 decline continues a relative
  decline that began a decade before the programme. Starting the sample in 2012 does not remove the problem.
- *The col side.* Nothing, with wide intervals. This is the noise.
- *Why the null is uninformative.* About two thirds of the sampling variance of a prominence coefficient is Poisson noise
  and suppression at the col. The topology picks the comparison county by a principled rule, and that rule picks low
  points, which are small counties with counts of 0 to 4. The design subtracts a badly measured number from a well measured
  one.
- *What cannot be concluded.* That EHE did nothing. Diagnoses are not incidence, and the programme's first pillar aims to
  raise diagnoses in the short run. Regression to the mean (selection on 2016–2017 counts) and the choice of pairs by the
  outcome surface are not corrected by any test above.

I propose to report all of this, including the specifications that were tried and the order in which they were tried.

## 5. Why an economist would care

- **Targeting.** Which places a rule selects depends on the definition of "high". Prominence, level and count give
  different lists; the paper will show the overlap and where they diverge (Los Angeles stops being a peak after 2017; Kern
  County becomes California's highest in recent three-year windows).
- **Spillovers and the unit of analysis.** County-level difference-in-differences assumes no interference between treated
  and control units. Basins and merge trees are a direct description of where that assumption is least plausible.
- **Measurement.** Small-area suppression is usually handled by dropping or zero-filling cells. Here it is modelled, carried
  through every table, and its consequences for a downstream estimate are quantified. The method transfers to any
  suppressed small-area outcome: overdoses, STIs, maternal mortality.
- **Research design.** "Let the data choose the comparison units by a rule fixed in advance" is attractive. This project is
  a worked case of such a rule failing for a diagnosable reason. That is useful to anyone considering topological or other
  data-driven matching on spatial data.
- **A reusable instrument.** The pipeline and application are general in geography, indicator and smoothing method.

## 6. What will be produced

1. A paper or chapter with four sections: method and data; vineyards and basins (national, with California as the worked
   example); the noise floor; the prominence event study and why it is uninformative.
2. A replication package: the tested pipeline and the application.
3. A short methods note on the noise floor, if the chapter becomes too long.

## 7. What remains to be done

- Extend the parametric bootstrap to three-year windows, where the diagram is more stable, and report whether any structure
  clears the floor there. This is the most important open item.
- State the definition of a "persistent hotspot" (for example, a vine present in every year whose prominence exceeds the
  floor) and list them.
- Verify or drop the reading of small high-rate peaks as counties with correctional facilities. It is unverified and the
  current text asserts nothing about it.
- Compare the list of peaks with the EHE list and with a top-N-by-rate list.
- Decide the hop limit for peak shifts (currently two county-steps) on a stated criterion, and show sensitivity.

## 8. Limits

One indicator (diagnoses), one country, county resolution. Results depend on the smoothing model; empirical Bayes shrinks
small counties toward a common mean, which is the reason many cols are near the prior. The bootstrap resamples around the
smoothed surface and so understates uncertainty about the surface itself. Basins have no stability guarantee. Loops (H1)
are computed and not interpreted.

## 9. Sources

Method: Edelsbrunner & Harer, *Computational Topology* (AMS, 2010). Stability: Cohen-Steiner, Edelsbrunner & Harer (2007),
[doi:10.1007/s00454-006-1276-5](https://doi.org/10.1007/s00454-006-1276-5). Vineyards: Cohen-Steiner, Edelsbrunner & Morozov (2006), [doi:10.1145/1137856.1137877](https://doi.org/10.1145/1137856.1137877).
Closest application: Hickok, Needell & Porter (2022), *SIAM J. Math. Data Sci.* 4(3), [arXiv:2107.09188](https://arxiv.org/abs/2107.09188). Disease mapping:
Marshall (1991), *JRSS-C* 40(2). Paired designs: Dube, Lester & Reich (2010), [doi:10.1162/REST_a_00039](https://doi.org/10.1162/REST_a_00039). Few clusters:
Cameron, Gelbach & Miller (2008), [doi:10.1162/rest.90.3.414](https://doi.org/10.1162/rest.90.3.414). EHE: Fauci et al. (2019), *JAMA* 321(9), [doi:10.1001/jama.2019.1343](https://doi.org/10.1001/jama.2019.1343).
The arXiv and stability links were checked on 2026-11-13; confirm the others before citing.
