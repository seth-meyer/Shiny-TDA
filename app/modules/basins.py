"""Basins: the four steepest-ascent watershed snapshots (G4-b). Descriptive units only: no basin-level estimand is defined.

# R: the same reactiveVal pattern as map_diagram; sf::st_union() for the outline of the selected basin.
"""
from __future__ import annotations

from shiny import module, reactive, render, req, ui
from shinywidgets import output_widget, render_widget

import plots
import state
from modules import _map

COLOR_BY = {"basin": "Basin membership", "share_pop_ehe_county": "Share of basin 13+ pop in EHE counties",
            "share_pop_ehe_any": "Share of basin 13+ pop in any EHE area (counties + rural states)", "peak_f": "f at the basin peak"}


@module.ui
def panel_ui():
    return ui.TagList(
        ui.div(ui.strong("Descriptive only. "),
               "Basins are redrawn in every snapshot and they move: about 35% of counties (65% of population) keep the same basin peak between "
               "consecutive snapshots. Every local maximum seeds a basin, including zero-count artifacts and small counties; the peak rule in the "
               "sidebar hides those basins, it does not reassign their counties. Treated share is a description, not an estimand (G4-b).",
               class_="alert alert-secondary py-1 px-2 mb-2 small"),
        ui.accordion(ui.accordion_panel("How a basin is defined", ui.markdown(
            "**Steepest-ascent watershed of f.** f is the log smoothed diagnosis rate pooled over the snapshot's window. "
            "Two counties are neighbours if their closed polygons touch (the same complex as the persistence diagrams).\n\n"
            "1. Every county points to its **highest neighbour**, if that neighbour is higher than the county itself.\n"
            "2. A county with no higher neighbour is a **local maximum**: it is a basin peak and points to nothing.\n"
            "3. Follow the pointers uphill from any county; the peak where the walk stops is that county's basin peak. "
            "A **basin** is the set of counties whose walk ends at the same peak.\n\n"
            "So the basins partition the map, each has exactly one peak, and the basin peaks are exactly the peaks (H0 classes) "
            "of that window's persistence diagram. Ties in f are broken the same way as in the diagrams (higher rank to the lower FIPS).\n\n"
            "**What a basin is not.** It is not the set of counties a peak *dominates* down to its col (that definition was rejected, G4-b), "
            "and it is not a catchment in any epidemiological sense: a county is assigned by one comparison with its neighbours, "
            "so a small change in f at one county can move it, and everything downhill of it, to another basin. "
            "The walk ignores how big the step up is. *Gap to basin peak* in the tooltip is f(peak) − f(county).\n\n"
            "**Treated share** = 13+ population of the basin's EHE counties (or of any EHE area, counties plus the seven rural states) "
            "÷ the basin's 13+ population.")), id="defn", open=False, class_="mb-2"),
        ui.layout_columns(
            ui.input_select("snap", "Snapshot (HIV diagnoses)", {}), ui.input_select("color", "Colour by", COLOR_BY, selected="basin"),
            ui.div(ui.output_ui("summary"), class_="pt-4"), col_widths=[3, 4, 5]),
        ui.card(ui.card_header(ui.output_ui("selected")), output_widget("map"), full_screen=True),
        ui.card(ui.card_header("Basins on display, largest 13+ population first (click a row to outline the basin)"), ui.output_data_frame("table")),
    )


@module.server
def panel_server(input, output, session, ctx):
    root = ctx.input
    sel = reactive.value(None)           # basin_peak_fips or None

    @reactive.effect
    def _choices():
        ch = {f"{w}|{y}": state.window_label(w, y) for w, y in ctx.store.snapshots}
        ui.update_select("snap", choices=ch, selected=next(iter(ch)))

    @reactive.calc
    def snap():
        """(assignment in vertex order, basin table) or None (BYM2 has no basins)."""
        req(input.snap())
        w, y = (int(v) for v in input.snap().split("|"))
        return ctx.store.basin_snapshot(root.geo(), root.smoothing(), w, y)

    @reactive.calc
    def view():
        s = snap()
        return None if s is None else state.basin_view(s[1], root.rule())

    def fill_props() -> dict:
        s, v = snap(), view()
        if s is None:
            return plots.blank_payload(len(ctx.geo().fips))
        return plots.basin_payload(s[0], s[1], input.color(), set(v.basin_peak_fips))

    def marker_props() -> dict:
        v, g = view(), ctx.geo()
        if v is None:
            return plots.points_payload([], g.lonlat, [])
        text = [f"<b>{n}</b><br>basin peak · {k} counties · click to outline" for n, k in zip(v.peak_name, v.counties)]
        return plots.points_payload(v.basin_peak_fips.tolist(), g.lonlat, text)

    def outline_props() -> tuple[list, list]:
        s, b = snap(), sel()
        if s is None or b is None:
            return [], []
        return plots.union_outline(ctx.geo().rings, s[0].fips[s[0].basin_peak_fips == b].tolist())

    def pick(fips: str, is_peak: bool = False) -> None:
        with reactive.isolate():
            s = snap()
        if is_peak:
            sel.set(fips)
        elif s is not None:
            sel.set(str(s[0].basin_peak_fips.iloc[ctx.geo().fips.index(fips)]))

    @reactive.effect
    @reactive.event(root.geo, ignore_init=True)
    def _new_geography():
        sel.set(None)

    @render_widget
    def map():
        g = ctx.geo()
        w = _map.new_map(ctx, g, "basin peaks on display (click)", height=600, width_px=1000)
        w.data[plots.T_SOLID].name, w.data[plots.T_DASH].showlegend = "selected basin", False
        with reactive.isolate():
            _map.restyle(w, plots.T_FILL, fill_props())
            _map.restyle(w, plots.T_POINTS, marker_props())
            _map.set_overlay(w, root.ehe())
            _map.set_line(w, plots.T_SOLID, outline_props())
        _map.on_click(w.data[plots.T_FILL], lambda i: pick(g.fips[i]))
        _map.on_click(w.data[plots.T_POINTS], lambda i: pick(str(w.data[plots.T_POINTS].customdata[i]), True))
        return w

    @reactive.effect
    def _fill():
        props, w = fill_props(), map.widget
        if _map.live(w, ctx.geo().geo_id):
            _map.restyle(w, plots.T_FILL, props)

    @reactive.effect
    def _markers():
        props, w = marker_props(), map.widget
        if _map.live(w, ctx.geo().geo_id):
            _map.restyle(w, plots.T_POINTS, props)

    @reactive.effect
    def _overlay():
        on, w = root.ehe(), map.widget
        if w is not None:
            _map.set_overlay(w, on)

    @reactive.effect
    def _outline():
        xy, w = outline_props(), map.widget
        if _map.live(w, ctx.geo().geo_id):
            _map.set_line(w, plots.T_SOLID, xy)

    @render.ui
    def summary():
        s, v = snap(), view()
        if s is None:
            return ui.span(f"No basin snapshots are stored for {state.SMOOTH_LABELS.get(root.smoothing(), root.smoothing())} (EB surfaces only).",
                           class_="text-danger small")
        t = s[1]
        pop = t.pop13.sum()
        return ui.span(f"{len(v)} of {len(t)} basins on display ({v.pop13.sum() / pop:.0%} of 13+ population). "
                       f"{int((v.share_pop_ehe_county > 0).sum())} contain an EHE county; {int(v.peak_is_ehe_county.sum())} have an EHE county as their peak.",
                       class_="small")

    @render.ui
    def selected():
        s, b = snap(), sel()
        if s is None or b is None:
            return ui.span("Click a county, a peak marker or a table row to outline its basin.", class_="text-muted small")
        r = s[1][s[1].basin_peak_fips == b]
        if r.empty:
            return ui.span(f"The basin of {ctx.geo().names.get(b, b)} does not exist in this snapshot: that county is not a local maximum here.",
                           class_="text-muted small")
        r = r.iloc[0]
        return ui.span(ui.strong(f"Basin of {r.peak_name}"), f" · {int(r.counties)} counties · 13+ pop {r.pop13:,.0f} · "
                       f"{r.share_pop_ehe_county:.0%} in EHE counties, {r.share_pop_ehe_any:.0%} in any EHE area · peak f {r.peak_f:.3f} [{r.peak_status}] · "
                       f"{int(r.suppressed_counties)} suppressed counties", class_="small")

    @render.data_frame
    def table():
        v = view()
        req(v is not None)
        return render.DataGrid(state.basin_table(v), selection_mode="row", height="420px", width="100%")

    @reactive.effect
    def _row_to_sel():
        rows = _map.clicked_rows(input, "table")
        if not rows:
            return
        with reactive.isolate():
            v, cur = view(), sel()
        if v is not None and rows[0] < len(v):
            b = str(v.basin_peak_fips.iloc[rows[0]])
            if b != cur:
                sel.set(b)
