"""Data & Noise: observation status (G0-8) as a map layer driven by the sidebar year, and the per-year noise summary.

# R: leaflet/plotly map of obs_status + a stacked geom_col() of count(year, obs_status).
"""
from __future__ import annotations

from shiny import module, reactive, render, req, ui
from shinywidgets import output_widget, render_widget

import plots
import state
from modules import _map


@module.ui
def panel_ui():
    return ui.TagList(
        ui.layout_columns(
            ui.card(ui.card_header(ui.output_text("title")), output_widget("map"), full_screen=True),
            ui.card(ui.card_header("Units by observation status, every year"), output_widget("bars"),
                    ui.output_ui("summary"), full_screen=True),
            col_widths=[7, 5]),
        ui.card(ui.card_header("Noise summary by year (buffer units excluded)"), ui.output_data_frame("table")),
        ui.card(ui.card_header("How to read this"), ui.markdown(
            "- **positive**: a published count above 0 (for HIV diagnoses that means 5 or more). **zero**: a published 0. "
            "**suppressed**: the count is withheld; it is treated as interval-censored on 1–4 (Gate 0), never as 0. "
            "**not available**: nothing reported for that unit-year. In a pooled window the status shown is the window's.\n"
            "- Status is carried per unit-year. A county moving zero ↔ suppressed ↔ positive changes how much of `f` is data and how much is prior, "
            "and that shows up as movement in prominence (DECISIONS G4-c, trade-off 2).\n"
            "- *Expected < 5*: units whose expected count, 13+ population × the window's pooled rate, is below 5. There the smoothed rate is mostly prior.\n"
            "- *Median sd of log rate*: the median unit's `1/sqrt(expected count)`. The full report is `reports/noise_report.md`.")),
    )


@module.server
def panel_server(input, output, session, ctx):
    root = ctx.input

    def fill_props() -> dict:
        s = ctx.surface()
        return plots.blank_payload(len(ctx.geo().fips)) if s is None else plots.status_payload(s)

    @render_widget
    def map():
        g = ctx.geo()
        w = _map.new_map(ctx, g, "", height=520)
        w.data[plots.T_POINTS].showlegend = False
        w.data[plots.T_SOLID].showlegend = False
        w.data[plots.T_DASH].showlegend = False
        with reactive.isolate():
            _map.restyle(w, plots.T_FILL, fill_props())
            _map.set_overlay(w, root.ehe())
        return w

    @reactive.effect
    def _fill():
        props, w = fill_props(), map.widget
        if _map.live(w, ctx.geo().geo_id):
            _map.restyle(w, plots.T_FILL, props)

    @reactive.effect
    def _overlay():
        on, w = root.ehe(), map.widget
        if w is not None:
            _map.set_overlay(w, on)

    @render.text
    def title():
        if ctx.key() is None:
            return "No surface stored for this choice"
        _, sid, w, y, ind = ctx.key()
        return f"Observation status · {state.INDICATOR_LABELS[ind]} · {state.window_label(w, y)}"

    @reactive.calc
    def noise():
        try:
            return ctx.store.noise_by_year(root.geo(), root.smoothing(), int(root.window()), root.indicator())
        except ValueError:
            return None

    @render_widget
    def bars():
        n = noise()
        req(n is not None and len(n))
        return plots.status_by_year(n, int(root.year()), height=330)

    @render.ui
    def summary():
        n = noise()
        req(n is not None)
        r = n[n.year == int(root.year())]
        if r.empty:
            return ui.p("No surface for this year.", class_="text-muted small")
        r = r.iloc[0]
        w = int(root.window())
        return ui.p(f"{state.window_label(w, int(r.year))}: {int(r.units):,} units — " + ", ".join(f"{int(r[s]):,} {plots.STATUS_LABEL[s]}" for s in state.STATUSES)
                    + f". Expected count below 5 in {int(r.expected_lt5):,} ({r.expected_lt5 / r.units:.0%}); {int(r.imputed):,} imputed.", class_="small mb-0")

    @render.data_frame
    def table():
        n = noise()
        req(n is not None)
        t = n.rename(columns={"year": "Year", "units": "Units", "expected_lt5": "Expected < 5", "median_expected": "Median expected",
                              "median_sd_log": "Median sd of log rate", "imputed": "Imputed", "positive": "Positive", "zero": "Zero",
                              "suppressed": "Suppressed", "not_available": "Not available"}).round({"Median expected": 2, "Median sd of log rate": 3})
        return render.DataGrid(t, height="300px", width="100%")
