# Decision log

Dated entries. Never contradict an entry silently: add a new dated entry with the reason.

## 2026-11-11 — seeded from the design conversation (build prompt §2)

| # | Decision | Why |
|---|---|---|
| D1 | Shiny for Python (Core API with modules), not Streamlit, not R Shiny | Linked views (diagram point → counties on the map) fit Shiny's reactive graph; Streamlit reruns the whole script. Python GUDHI exposes generating simplices more richly than R `TDA`. |
| D2 | R does smoothing and econometrics; Python does topology and UI; parquet between them | BYM2/INLA and fixest are Seth's strengths; no reticulate in the deployed app. |
| D3 | Main object: H0 superlevel persistence = topographic prominence of hotspots, plus the merge tree. H1 secondary | Clean interpretation and a clean link to econometrics. |
| D4 | Complex = nerve of closed county polygons; flag complex of queen contiguity reported as alternative | Nerve lemma: the filtration is homotopy-equivalent to the actual map regions. |
| D5 | Function = log of a smoothed rate (EB default, BYM2 optional), 1- or 3-year pooling. Never raw rates | Small-area Poisson noise makes raw-rate diagrams mostly noise. |
| D6 | Lifetime-based summaries or year-centered values; landscapes/Betti curves only after centering | Persistence is invariant to year fixed effects in logs; landscapes and Betti curves are not. |
| D7 | No Takens/delay embeddings | ~15 annual observations per county; diagnoses don't oscillate. |
| D8 | Fixed-pair design: pairs defined in a pre-period window disjoint from EHE selection years (2016–2017), tracked forward | EHE counties were selected on high 2016–17 burden; naive flattening is regression to the mean. |
| D9 | 2020 is its own regime | COVID testing disruption coincides with EHE start and varies over space. |
| D10 | Suppressed/missing counties are imputed from the posterior, never dropped; missing states handled explicitly | Deleting a vertex changes the topology. |
| D11 | State-level analyses use a buffer ring of out-of-state neighbors | Boundary hotspots need not appear as homology classes. |
| D12 | First milestone is the spike report (Phase 4), not the app | Do EHE counties (selected on counts) line up with prominence peaks (computed on rates)? |

## 2026-11-11 — Phase 0 (Claude)

- **P0-a (made):** Phase 0 created nothing under `data/`. Reason: on Seth's case-insensitive macOS volume `Data/` (raw, read-only)
  and `data/` (outputs) are the same directory. Resolution pending Gate 0 Q1.
- **P0-b (made):** Virtualenvs are not kept in the project folder; `uv.lock` is committed instead. Reason: Claude's shell is a
  Linux VM, Seth's machine is macOS — a shared `.venv` would be wrong on one of them.
- **P0-c (proposed, not adopted):** treat "Data suppressed" HIV counts as interval-censored `y ∈ {1,…,4}` instead of the §3.6 rule
  `C_i = 0 ⇒ θ̂_i = m`. See `docs/GATE0.md` Q5. Changes §3.6; needs Seth's sign-off.
