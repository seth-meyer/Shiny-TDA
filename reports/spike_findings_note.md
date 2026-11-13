## Findings (written by Claude, 2026-11-12, from the tables below; national, HIV diagnoses, global EB)

**Headline.** EHE's count-based selection and rate-based prominence agree on the big isolated cities and disagree almost everywhere
else. Of the 49 EHE local jurisdictions in the lower 48, 27–32 are prominence peaks depending on the window, but only 12–16 are among
the 50 most prominent hotspots and 15–25 among the top 100. Among peaks, the rank correlation between 2016–2017 count and prominence
is 0.27–0.39.

1. **Metro areas collapse into one class.** In the selection window 19 EHE counties are not peaks, and in 16 of those cases the
   county is a shoulder of another EHE county (Fulton over Cobb, DeKalb and Gwinnett; DC over Montgomery and Prince George's;
   Miami-Dade over Broward and Palm Beach; the Bronx over Manhattan and Brooklyn). EHE counted counties; prominence counts hotspots.
2. **Los Angeles County** is first in the country by count. It is a California peak in 2012–2014 (prominence 1.12) and 2016–2017
   (0.46), ranking 65th and 207th nationally by prominence, and in 2022–2024 it is not a peak at all: it is a shoulder of Kern County.
3. **Small counties are a quarter of the top 50** (12–13 peaks with a 13+ population under 20,000), and they are of two kinds.
   *Persistent, with published counts:* Frio TX (top-50 peak in 15 of 15 three-year windows), Jones TX (13), Petersburg VA and
   Union FL (11), Reeves TX and Bee TX (10). *Transient, with suppressed counts:* Oglala Lakota SD, Concho TX, Bledsoe TN, Powell MT
   (4 windows or fewer). Counties under 10,000 that ever reach the top 50 stay there for 2.3 windows on average; counties over
   250,000 stay for 8.2.
   **Not established by these data:** I recognise several of the persistent ones as sites of state prisons or prison intake
   centres (Union FL, Butts GA, Reeves, Jones, Bee and Frio TX, Pickaway OH, Powell MT, Bledsoe TN), and Scott County IN as the
   2015 injection-drug outbreak. If that is right they are real diagnoses attributed to the facility's county, not noise — but it
   is my recollection, not a lookup, and needs checking against a facility list before it is relied on.
4. **Prominence values rest on suppressed cols.** The col is a suppressed county in 58–74% of the top-50 classes. Moving every
   suppressed count from 1 to 4 changes the col for 40–44 of the top-50 peaks and moves prominence by a median of 0.68–0.75 log
   points — more than the median prominence itself (0.40–0.47). Which counties are peaks is much sturdier than how prominent they
   are: 40–41 of the top 50 survive setting every suppressed count to 1 (18–23 survive the extreme of setting all of them to 4).
5. **Smoothing matters more than the complex.** Unsmoothed rates share only 15–19 of the top-50 peaks with global EB. BYM2 (Stan)
   shares 36–45 and local EB 33–40. BYM2 does not remove the persistent small counties: they have real counts.
6. **Noise.** 29% of counties expect fewer than 5 cases in 2012–2014, 43% in the two-year selection window, 33% in 2022–2024.

**BYM2 quality.** Three national Stan fits, 2 chains × 200 draws each: no divergences, but R-hat for the hyperparameters is
1.05–1.10 and for county rates up to 1.06 (minimum bulk ESS 87–202). That is short of convergence; use it as a robustness surface only.
