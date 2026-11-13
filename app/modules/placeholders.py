"""Tabs that are not built yet. Each says what it is waiting for (see docs/PROGRESS.md)."""
from shiny import ui

WAITING = {
    "vineyard": ("Vineyard", "Persistence of tracked classes against year, with transposition markers.",
                 "Waiting for Phase 5 vineyards: `Data/derived/vineyards/` does not exist yet (`tda-panel vineyards`)."),
    "distances": ("Distances", "Year × year bottleneck / Wasserstein heat map of centered diagrams.",
                  "Waiting for the Phase 5 distance matrices (GUDHI; computed off-line, never in the app)."),
    "event_study": ("Event Study", "Fixed-pair prominence event study, each estimate three ways (posterior mean, suppressed = 1, suppressed = 4).",
                    "Waiting for Seth to rerun `r/event_study_fixed_pairs.R` (it now writes `Data/derived/event_study/`); the tab is then built "
                    "from those files. The Phase 5 parametric bootstrap is still to come."),
    "merge_tree": ("Merge Tree", "Merge tree of the superlevel filtration, linked to the map.",
                   "The merge trees now exist (`Data/derived/merge_trees/`, from the union-find, checked against the stored diagrams). "
                   "The tab itself is not built yet."),
}


def card(which: str):
    title, what, waiting = WAITING[which]
    return ui.card(ui.card_header(title), ui.p(what), ui.p(ui.strong("Not built yet. "), ui.markdown(waiting)))
