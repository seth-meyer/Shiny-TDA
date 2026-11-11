# Progress

## Phase checklist
- [x] **Phase 0 — Setup and inventory** (2026-11-11) — *waiting at Gate 0 for Seth's answers*
  - [x] `docs/BUILD_PROMPT.md`, `CLAUDE.md`, `docs/{DECISIONS,PROGRESS,R_PYTHON_ROSETTA}.md`
  - [x] `pyproject.toml` + `uv.lock`, `config/project.yaml`, `.gitignore`
  - [x] `scripts/inventory_atlasplus.py` → `docs/DATA_DICTIONARY.md`
  - [x] `docs/GATE0.md`: findings, column mapping, open questions, `expected_count < 5` estimate
  - [ ] Seth has answered Gate 0 Q1–Q7
- [ ] Phase 1 — Canonical panel and geography
- [ ] Phase 2 — Smoothing and noise
- [ ] Phase 3 — Persistence core
- [ ] Phase 4 — Spike report (→ Gate 4)
- [ ] Phase 5 — Panel dynamics
- [ ] Phase 6 — Shiny for Python app
- [ ] Phase 7 — Docs and handoff

## Where we left off (2026-11-11)
- Inventory done: one long-format parquet, 5 indicators, no population column, no duplicates.
- HIV diagnoses: 35% suppressed (behaves as 1–4), 41% zero; Alabama absent; DC rows missing identifiers; CT only as planning regions.
- ≈64% of CONUS counties have expected count < 5 in a single year, ≈30% with 3-year pooling.
- Nothing created under `data/` because it is the same directory as `Data/` on macOS.

## Next action
**Seth:** answer Gate 0 Q1–Q7 in `docs/GATE0.md` §4 (a one-line reply per question is enough).

## Open questions for Seth
See `docs/GATE0.md` §4.
