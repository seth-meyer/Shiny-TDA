"""Shiny-TDA explorer (Shiny for Python, Core API + modules). Run from the project root:  uv run shiny run shiny-tda-app.py
This file is also the deployment entry point (Posit Connect Cloud's primary file; G-4).
Reads precomputed artifacts under Data/derived/ only (ground rule 6); never imports GUDHI.

# R: ui <- page_navbar(sidebar = sidebar(...), nav_panel(...)); server <- function(input, output, session) {...}; shinyApp(ui, server)
"""
from __future__ import annotations

import sys
from pathlib import Path
from types import SimpleNamespace

_ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(_ROOT / "app"))                              # so `import state, plots, modules` works however the app is started
sys.path.insert(0, str(_ROOT / "src"))                              # and `import tda_panel` does not depend on the editable install's .pth file

from shiny import App, reactive, render, ui  # noqa: E402

import map_limits  # noqa: E402
import state  # noqa: E402
from modules import basins, data_noise, distances, event_study, map_diagram, merge_tree, methods, vineyard  # noqa: E402

STORE = state.Store()
G0 = STORE.geo_ids[0]
O0 = STORE.options(G0)
S0 = STORE.cfg["smoothing"]["default"]


def _smooth_choices(opts: dict) -> dict:
    return {k: state.SMOOTH_LABELS.get(k, k) for k in ("eb_global", "eb_local", "bym2") if k in opts}


def _window_choices(opts: dict, sid: str) -> dict:
    return {str(w): ("1 year" if w == 1 else f"{w}-year trailing") for w in sorted(opts.get(sid, {}))}


sidebar = ui.sidebar(
    ui.input_select("geo", "Geography", {g: state.geo_label(g) for g in STORE.geo_ids}, selected=G0),
    ui.input_select("indicator", "Indicator", state.INDICATOR_LABELS, selected="hiv_diagnoses"),
    ui.input_select("smoothing", "Smoothing", _smooth_choices(O0), selected=S0),
    ui.input_select("window", "Pooling window", _window_choices(O0, S0), selected="1"),
    ui.input_slider("year", "Year (last year of the window)", min=2008, max=2024, value=2019, step=1, sep="",
                    animate=ui.AnimationOptions(interval=3000, loop=False)),
    ui.input_radio_buttons("dim", "Homology dimension", {"0": "H0: peaks (prominence)", "1": "H1: loops"}, selected="0", inline=False),
    ui.input_slider("min_pers", "Persistence threshold (log points)", min=0, max=3, value=0, step=0.05),
    ui.input_select("rule", "Peak rule (display only)", state.PEAK_RULES, selected=STORE.cfg["peak_rules"]["default"]),
    ui.input_switch("center", "Center f by the year's median", value=True),
    ui.input_switch("ehe", "EHE overlay", value=False),
    ui.help_text("The peak rule and the threshold hide classes; they never change the complex or the stored diagram. "
                 "z (prominence in posterior-sd units) is shown in tooltips and the table, never used as a filter."),
    ui.help_text(f"Shiny-TDA {state.APP_VERSION} · {STORE.data.label()}", class_="mt-2"),   # the data release behind every view
    width=310,
)

app_ui = ui.page_navbar(
    ui.nav_panel("Map ↔ Diagram", map_diagram.panel_ui("md")),
    ui.nav_panel("Basins", basins.panel_ui("bas")),
    ui.nav_panel("Data & Noise", data_noise.panel_ui("dn")),
    ui.nav_panel("Vineyard", vineyard.panel_ui("vy")),
    ui.nav_panel("Distances", distances.panel_ui("ds")),
    ui.nav_panel("Event Study", event_study.panel_ui("es")),
    ui.nav_panel("Merge Tree", merge_tree.panel_ui("mt")),
    ui.nav_panel("Methods", methods.panel_ui()),
    title="Shiny-TDA",
    id="tab",
    sidebar=sidebar,
    header=ui.div(
        map_limits.head(),                                          # zoom 1:1 to 3x and pan near the geography, every map (P6-n)
        ui.div(ui.strong("Diagnoses are not incidence. "),
               "f is the log of a smoothed diagnosis (or prevalence) rate; it moves with testing and reporting as well as with transmission.",
               class_="alert alert-secondary py-1 px-2 mb-1 small"),
        ui.output_ui("regime"),
        class_="px-2 pt-1"),
    fillable=False,
)


def server(input, output, session):
    opts = reactive.calc(lambda: STORE.options(input.geo()))

    @reactive.effect
    def _smoothing_choices():
        ch = _smooth_choices(opts())
        with reactive.isolate():
            cur = input.smoothing()
        ui.update_select("smoothing", choices=ch, selected=cur if cur in ch else next(iter(ch)))

    @reactive.effect
    def _window_choices_effect():
        ch = _window_choices(opts(), input.smoothing())
        with reactive.isolate():
            cur = input.window()
        if ch:
            ui.update_select("window", choices=ch, selected=cur if cur in ch else next(iter(ch)))

    @reactive.calc
    def years() -> list[int]:
        try:
            return opts()[input.smoothing()][int(input.window())].get(input.indicator(), [])
        except (KeyError, ValueError):
            return []

    @reactive.effect
    def _year_range():
        ys = years()
        if not ys:
            return
        with reactive.isolate():
            cur = input.year()
        ui.update_slider("year", min=min(ys), max=max(ys), value=min(ys, key=lambda y: abs(y - cur)))

    @reactive.calc
    def key() -> tuple | None:
        """(geo, smoothing, window, year, indicator) when that surface exists, else None."""
        ys = years()
        if not ys or int(input.year()) not in ys:
            return None
        return (input.geo(), input.smoothing(), int(input.window()), int(input.year()), input.indicator())

    surface = reactive.calc(lambda: None if key() is None else STORE.surface(*key()))
    classes_all = reactive.calc(lambda: None if key() is None else STORE.classes(*key(), int(input.dim())))

    @reactive.calc
    def classes():
        c = classes_all()
        return None if c is None else state.filter_classes(c, input.rule(), float(input.min_pers()))

    @reactive.calc
    def missing_message() -> str:
        if key() is not None:
            return ""
        ys = years()
        what = f"{state.SMOOTH_LABELS.get(input.smoothing(), input.smoothing())}, {input.window()}-year window, {state.INDICATOR_LABELS[input.indicator()]}"
        return f"No surface stored for {what} in {input.year()}." + (f" Available years: {', '.join(map(str, ys))}." if ys else " None for this indicator.")

    ctx = SimpleNamespace(store=STORE, input=input, geo=reactive.calc(lambda: STORE.geo(input.geo())), key=key, surface=surface,
                          classes_all=classes_all, classes=classes, missing_message=missing_message)

    @render.ui
    def regime():
        out = []
        w, y = int(input.window() or 1), int(input.year())
        covid = sorted(STORE.covid_years & set(range(y - w + 1, y + 1)))
        if covid:
            out.append(ui.div(ui.strong(f"{', '.join(map(str, covid))} is its own regime. "),
                              "Testing and reporting were disrupted; do not read a change into or out of this window as a change in transmission (D9).",
                              class_="alert alert-warning py-1 px-2 mb-1 small"))
        if input.smoothing() == "bym2":
            out.append(ui.div("BYM2 surfaces are short Stan runs for three windows (robustness only, not converged to publication standard); "
                              "no persistence diagram is stored for them.", class_="alert alert-warning py-1 px-2 mb-1 small"))
        flag = None if key() is None else STORE.prior_flag(input.geo(), int(input.window()), int(input.year()), input.indicator())
        if flag:
            out.append(ui.div(flag, class_="alert alert-warning py-1 px-2 mb-1 small"))
        if missing_message():
            out.append(ui.div(missing_message(), class_="alert alert-danger py-1 px-2 mb-1 small"))
        return ui.TagList(*out)

    map_diagram.panel_server("md", ctx=ctx)
    basins.panel_server("bas", ctx=ctx)
    data_noise.panel_server("dn", ctx=ctx)
    vineyard.panel_server("vy", ctx=ctx)
    event_study.panel_server("es", ctx=ctx)
    distances.panel_server("ds", ctx=ctx)
    merge_tree.panel_server("mt", ctx=ctx)


app = App(app_ui, server)
