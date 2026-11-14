# Memorandum

**To:** Professor Adams
**From:** Seth Meyer
**Date:** November 13, 2026
**Re:** TDA-EHE: a tool for describing the geography of HIV diagnoses, what it adds, and what it did not find

---

## 1. Summary

I have built an application that describes the spatial structure of county HIV diagnosis rates, year by year from 2008 to
2024, using methods from topological data analysis. It covers the lower 48 states and, in more detail, California. The
purpose of this memo is to tell you what the tool is, what it adds to the usual county-level toolkit, what it can be used
to examine, and what happened when I used it to ask the question I care about: whether Ending the HIV Epidemic (EHE)
funding changed diagnosis rates.

The short version is this. As a descriptive instrument it works, and it shows things about the organisation of hotspots
that a table of county rates does not. As a route to a causal estimate of EHE's effect it did not work, for a reason I can
now state and quantify. I think the descriptive part is a chapter, the negative result belongs in it, and the causal
question needs a conventional design. I would like your view on that plan. Two California examples I can pull up for you
are in section 5.

## 2. What the tool is

**Data.** CDC AtlasPlus county counts of HIV diagnoses (and prevalence, for robustness), ages 13 and over, 2008–2024. Counts
of 1 to 4 are suppressed by CDC; I treat them as interval-censored rather than as zero or missing. Rates are smoothed by
empirical Bayes before anything else is done, because raw rates in small counties are dominated by Poisson noise. The
surface analysed is f = log of the smoothed rate per 100,000.

**Method, in one paragraph.** Treat f as terrain over the county map. Lower a water level from the highest rate. Islands
appear at local maxima of the rate (peaks). Two islands join at the saddle between them (the col), and the lower peak is
absorbed into the higher. For each peak the method records its own height and the height of the col where it is absorbed.
The difference is the peak's *prominence*: f(peak) − f(col), a log rate ratio between a hotspot and the saddle separating it
from a larger hotspot. This is persistent homology in dimension zero. It requires no threshold defining a "hotspot" and no
choice of comparison counties, and it comes with a stability theorem: changing the surface by at most ε anywhere changes
the summary by at most ε.

**The application.** A browser application (Shiny for Python; R does the smoothing and the regressions) with nine views. A
linked map and persistence diagram, so that clicking a hotspot on one highlights its peak and col on the other. Watershed
*basins*, which assign every county to the peak reached by walking uphill. A *merge tree* showing which hotspot is absorbed
into which. A *vineyard*, which follows each hotspot's prominence through time and marks every year in which its comparison
county changed. Year-to-year *distances* between diagrams. A map of data quality (published, zero, suppressed) by year. And
an event-study view. Every number is precomputed and tested; the pipeline has more than 100 automated tests, including checks
that two independent algorithms (GUDHI and my own union-find) agree on every diagram, and that the Python regressions
reproduce fixest's coefficients and standard errors exactly.

## 3. What it adds

**A definition of "hotspot" that is not a threshold.** Lists of high-burden counties rank by level. Prominence ranks by how
much a county stands out from its surroundings, and it identifies the specific county it stands out *against*. The two
rankings differ in informative ways (section 5).

**Structure, not only levels.** The merge tree and basins say which hotspots are part of the same region and which are
isolated. That is the information relevant to spillovers, to shared programme infrastructure, and to whether the unit of
treatment (a county) matches the unit of the epidemic (a basin of several counties, sometimes crossing state lines).

**An exact fixed-effects property.** A proportional shock common to all counties in a year shifts every birth and death by
the same amount and leaves prominence unchanged. Prominence is therefore a within-year contrast by construction, with the
year effect differenced out before any regression is run.

**A data-driven pairing rule fixed in advance.** If each peak is paired with its col using only pre-period data
(2012–2014, before the 2016–2017 counts on which EHE jurisdictions were selected), a regression of prominence on pair and
year effects and treatment is a paired difference-in-differences in the spirit of Dube, Lester and Reich's contiguous
county pairs, with the topology choosing the pairs.

**A measured noise floor.** Because the object is well defined, its sampling variability can be simulated. I redraw every
county's count from its Poisson distribution, reapply CDC's suppression rule, re-smooth, and recompute. This gives the
distance by which a year's diagram moves from count noise alone. I am not aware of this having been reported for
county-level topological summaries of disease data, and it turns out to be the most important number in the project.

## 4. What I found when I asked about EHE

**The design.** 451 peak–col pairs nationally, defined on 2012–2014; 29 have an EHE county as the peak and an untreated col,
in 18 states. Outcome: prominence. Pair and year fixed effects; 2020 dropped; 2019 as the reference year; standard errors
clustered by state, with wild cluster bootstrap p-values because there are few treated clusters.

**The result is a null, and I can say why.**

- Post-2020 coefficients on prominence are −0.10 to −0.17 log points, with standard errors near 0.10. They are jointly
  insignificant (wild bootstrap p = 0.59). I cannot rule out zero, and I cannot rule out a 30% relative decline.
- Splitting prominence into its two sides: f(peak) falls by 0.08 to 0.17 after 2020 relative to untreated peaks, and that is
  jointly significant (p = 0.010). But treated peaks were already on a relative downward path: the 2008–2011 coefficients
  are +0.21 to +0.30. The pre-trend test rejects decisively, and still rejects if I start the sample in 2012 (p = 0.008).
  The f(col) side is noise with no pattern.
- The simulation explains the imprecision. About two thirds of the sampling variance of a prominence coefficient is Poisson
  noise and suppression at the col. Cols are low points; low points are small counties; small counties have counts of 0 to
  4. For EHE pairs the simulated standard deviation of f(peak) is 0.06 and of f(col) is 0.28.
- More generally, the diagram's noise floor is 0.46 log points, the median prominence is about 0.4, and the median
  year-to-year movement of the national diagram is 0.39. Most year-to-year change in the diagram cannot be distinguished
  from count noise. Only 44% of hotspot-years keep the same peak county from one year to the next.

**What I take from this.** Prominence is a clean idea that subtracts a precisely measured quantity from a poorly measured
one. The topology selects the comparison county by a principled rule, and the rule systematically selects counties with
the least information. For large urban peaks the method measures the peak well and the saddle badly. I do not think more
specifications will change that, and I have stopped looking for one that passes.

**What I am not concluding.** I am not concluding that EHE had no effect. Diagnoses are not incidence: a programme whose
first pillar is "Diagnose" should raise diagnoses before it lowers them, so the sign of a short-run effect on this outcome
is ambiguous in any design. And the decline at treated peaks relative to others is real in the data; what I cannot do is
separate it from a trend that predates the programme.

## 5. What it can be used to analyse, with two California examples

The tool is suited to questions of the form *where are the hotspots, how are they organised, is that organisation stable,
and how much of what we see is measurement?* It is suited to choosing and documenting comparison units before estimation.
It is not, on this evidence, a source of identification.

Both examples use the California view (58 counties plus a ring of 17 out-of-state neighbours), global-EB surfaces, and can
be shown live in the app in a few minutes.

**Example 1 — Los Angeles stops being a peak.** Los Angeles County is an EHE jurisdiction and has by far the most diagnoses
in the state. On annual surfaces it is a local maximum of the rate in every year from 2008 to 2017, with prominence falling
from above 1 log point to 0.37. From 2018 it is no longer a local maximum at all. In the 2018–2019 and 2022–2024 basin
snapshots, Los Angeles lies in the basin of **Kern County**, whose smoothed rate in 2022–2024 (26.6 per 100,000, on 593
diagnoses) exceeds Los Angeles's (18.9 per 100,000, on 4,746). Kern is not an EHE county. San Francisco is the state's
highest peak in most years; on three-year windows ending 2021 to 2024 that position passes to Kern. A ranking by level or
by case count would never surface this; it is a statement about the gradient of the rate surface in the southern Central
Valley. *What I can retrieve for you:* the Los Angeles and Kern vines side by side, the four basin maps, and the underlying
counts and status flags for each county in the basin.

**Example 2 — Half of California's EHE counties are never hotspots, and their basins cross county and state lines.** Of the
eight California EHE counties, four (Alameda, Orange, Riverside, San Bernardino) are not a local maximum of the rate in any
year from 2008 to 2024. They are on the slopes of someone else's peak: Alameda in San Francisco's basin throughout;
Riverside in San Diego's basin in 2012–2014 and in **Imperial County**'s from 2016–2017 onward; San Bernardino in Los
Angeles's basin in 2012–2014 and in the basin of **Clark County, Nevada** (Las Vegas, itself an EHE county) in 2016–2019.
The basin that contains San Diego and Riverside has had a non-EHE county, Imperial, as its peak since 2016–2017, and about
93% of that basin's population lives in EHE counties. This bears directly on how one should think about county-level
treatment assignment when the epidemiological unit is a multi-county region. *What I can retrieve for you:* the basin
membership of each EHE county in each of the four periods, the treated share of each basin's population, and the merge tree
showing which of these peaks is absorbed into which.

A caution on both: basins are recomputed each period and they move; only about a third of counties nationally keep the same
basin peak between consecutive snapshots. Kern's and Imperial's positions rest on published counts (593 and 89 diagnoses in
2022–2024), not on suppressed cells, which is why I chose them.

## 6. What I propose

1. Write the descriptive topology of HIV hotspots as a chapter: vineyards, basins, and the noise floor, with the prominence
   null and its explanation reported in full.
2. Take the causal question to a conventional design on county rates (or on f(peak) for peak counties), with the
   specification fixed before estimation, and use the topology only to define and describe the units.
3. Keep California as the worked example and extend to other states on request; the pipeline is general.

I would value twenty minutes to show you the two examples and to hear whether you think item 1 stands on its own.

**A note on tools.** The software was built with substantial assistance from an AI coding assistant (Claude). I specified
the design, made the methodological decisions recorded in the project's decision log, and reviewed the results; the tests
described above exist so that neither of us has to take the code on trust.
