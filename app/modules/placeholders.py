"""Tabs that are not built yet. Each says what it is waiting for (see docs/PROGRESS.md)."""
from shiny import ui

WAITING = {
    "vineyard": ("Vineyard", "Persistence of tracked classes against year, with transposition markers.",
                 "Waiting for Phase 5 vineyards: `Data/derived/vineyards/` does not exist yet (`tda-panel vineyards`)."),
    "distances": ("Distances", "Year × year bottleneck / Wasserstein heat map of centered diagrams.",
                  "Waiting for the Phase 5 distance matrices (GUDHI; computed off-line, never in the app)."),
    "event_study": ("Event Study", "Fixed-pair prominence event study, each estimate three ways (posterior mean, suppressed = 1, suppressed = 4).",
                    "Waiting for (1) Seth to run `r/event_study_fixed_pairs.R` and write its estimates to `Data/derived/`, "
                    "(2) confirmation of `ehe_start_year: 2020`, (3) the Phase 5 parametric bootstrap. The pair panel itself exists."),
    "merge_tree": ("Merge Tree", "Merge tree of the superlevel filtration, linked to the map.",
                   "Behind `features.merge_tree: false`. Waiting for Seth's union-find `prominence.superlevel_h0` to pass its five tests."),
}


def card(which: str):
    title, what, waiting = WAITING[which]
    return ui.card(ui.card_header(title), ui.p(what), ui.p(ui.strong("Not built yet. "), ui.markdown(waiting)))
