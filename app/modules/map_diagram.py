"""Map <-> Diagram: the core linked view. One reactive value, `sel`, holds the selected class_id; the diagram, the map
and the table all write to it and all read from it.

# R: sel <- reactiveVal(NULL); three observeEvent()s set it (diagram click, map click, table row); three outputs read it.
"""
from __future__ import annotations

import numpy as np
import plotly.graph_objects as go
from shiny import module, reactive, render, req, ui
from shinywidgets import output_widget, render_widget

import plots
import state
from modules import _map


@module.ui
def panel_ui():
    return ui.TagList(
        ui.layout_columns(
            ui.card(ui.card_header(ui.output_text("map_title")), output_widget("map"), full_screen=True),
            ui.card(ui.card_header(ui.div(
                ui.input_radio_buttons("mode", None, {"lifetime": "Lifetime (birth, persistence)", "birth_death": "Birth–death"},
                                       selected="lifetime", inline=True), class_="d-flex justify-content-between")),
                    output_widget("diagram"), full_screen=True),
            col_widths=[7, 5]),
        ui.card(ui.card_header(ui.div(ui.output_ui("selected"), ui.input_action_button("clear", "Clear selection", class_="btn-sm btn-outline-secondary"),
                                      class_="d-flex justify-content-between align-items-start gap-3")),
                ui.output_data_frame("table")),
    )


@module.server
def panel_server(input, output, session, ctx):
    root = ctx.input
    sel = reactive.value(None)          # class_id or None
    note = reactive.value("")           # why the last map click selected nothing

    # ---- what the map should show ----------------------------------------------------------------------------------
    def fill_props() -> dict:
        s = ctx.surface()
        if s is None:
            return plots.blank_payload(len(ctx.geo().fips))
        return plots.surface_payload(s, bool(root.center()), ctx.store.f_median(*ctx.key()))

    def marker_props() -> dict:
        c, g = ctx.classes(), ctx.geo()
        if c is None or c.empty or int(c.dim.iloc[0]) != 0:
            return plots.points_payload([], g.lonlat, [])
        text = [f"<b>{p}</b><br>peak · prominence {'∞' if e else format(v, '.3f')} · click to select" for p, v, e in zip(c.peak, c.persistence, c.essential)]
        return plots.points_payload(c.peak_fips.tolist(), g.lonlat, text, c.class_id.tolist())

    def selected_row():
        c, s = ctx.classes(), sel()
        if c is None or s is None:
            return None
        hit = c[c.class_id == s]
        return None if hit.empty else hit.iloc[0]

    def outline_props() -> tuple[tuple, tuple]:
        r, g = selected_row(), ctx.geo()
        if r is None:
            return ([], []), ([], [])
        solid, dashed = state.highlight_fips(r)
        return plots.outline_xy(g.rings, solid), plots.dashed_xy(plots.outline_xy(g.rings, dashed))

    def pick_county(fips: str) -> None:
        with reactive.isolate():
            c, g = ctx.classes(), ctx.geo()
        cid = state.class_at_peak(c, fips)
        if cid is not None:
            sel.set(cid)
            note.set("")
        elif c is not None and len(c) and int(c.dim.iloc[0]) == 1:
            note.set("County clicks select H0 peaks. Pick an H1 class in the diagram or the table.")
        else:
            note.set(f"{g.names[fips]} is not the peak of a class on display (not a local maximum, zero persistence, or hidden by the peak rule / threshold).")

    @render_widget
    def map():
        g = ctx.geo()
        w = _map.new_map(ctx, g, "peaks on display (click)")
        with reactive.isolate():                                    # painted once here; the effects below keep it current
            _map.restyle(w, plots.T_FILL, fill_props())
            _map.restyle(w, plots.T_POINTS, marker_props())
            _map.set_overlay(w, root.ehe())
            solid, dashed = outline_props()
            _map.set_line(w, plots.T_SOLID, solid)
            _map.set_line(w, plots.T_DASH, dashed)
        _map.on_click(w.data[plots.T_FILL], lambda i: pick_county(g.fips[i]))
        _map.on_click(w.data[plots.T_POINTS], lambda i: (sel.set(str(w.data[plots.T_POINTS].customdata[i])), note.set("")))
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
        (solid, dashed), w = outline_props(), map.widget
        if _map.live(w, ctx.geo().geo_id):
            _map.set_line(w, plots.T_SOLID, solid)
            _map.set_line(w, plots.T_DASH, dashed)

    @render.text
    def map_title():
        if ctx.key() is None:
            return "No surface stored for this choice"
        _, sid, w, y, ind = ctx.key()
        what = "f − median f" if root.center() else "f = log smoothed rate per 100,000"
        return f"{what} · {state.INDICATOR_LABELS[ind]} · {state.window_label(w, y)} · {state.SMOOTH_LABELS.get(sid, sid)}"

    # ---- diagram ---------------------------------------------------------------------------------------------------
    @render_widget
    def diagram():
        c = ctx.classes()
        with reactive.isolate():
            s = sel()
        w = go.FigureWidget(plots.diagram_figure(c, input.mode(), bool(root.center()), s,
                                                 message=ctx.missing_message() or "No persistence diagram is stored for this surface.", height=560))
        for t in (0, 1):
            _map.on_click(w.data[t], lambda i, t=t: (sel.set(str(w.data[t].customdata[i])), note.set("")))
        return w

    @reactive.effect
    def _ring():
        s, w = sel(), diagram.widget
        if w is None:
            return
        with reactive.isolate():
            x, y = plots.selected_xy(ctx.classes(), input.mode(), bool(root.center()), s)
        with w.batch_update():
            w.data[2].x, w.data[2].y = x, y

    # ---- table -----------------------------------------------------------------------------------------------------
    @render.data_frame
    def table():
        c = ctx.classes()
        req(c is not None)
        return render.DataGrid(state.class_table(c), selection_mode="row", height="420px", width="100%")

    @reactive.effect
    def _row_to_sel():
        rows = table.cell_selection()["rows"]
        if not rows:
            return
        with reactive.isolate():
            c, cur = ctx.classes(), sel()
        if c is not None and rows[0] < len(c):
            cid = str(c.class_id.iloc[rows[0]])
            if cid != cur:
                sel.set(cid)
                note.set("")

    @reactive.effect
    async def _sel_to_row():
        """Keep the highlighted row on the selected class. Reading the table's selection (not isolated) makes this run again
        after the table re-renders with a new year's classes, which is when the browser drops the old highlight."""
        s, c = sel(), ctx.classes()
        if c is None or s is None:
            return
        want = [int(i) for i in np.flatnonzero(c.class_id.to_numpy() == s)]
        have = [int(i) for i in table.cell_selection()["rows"]]
        if want and have != want:
            await table.update_cell_selection({"type": "row", "rows": want})

    @reactive.effect
    @reactive.event(root.geo, ignore_init=True)
    def _new_geography():
        sel.set(None)                   # a class_id from another geography means nothing here
        note.set("")

    @reactive.effect
    @reactive.event(input.clear)
    def _clear():
        sel.set(None)
        note.set("")

    @render.ui
    def selected():
        s, r = sel(), selected_row()
        if s is None:
            return ui.span(note() or "Click a diagram point, a peak marker or county on the map, or a table row.", class_="text-muted small")
        if r is None:
            return ui.div(ui.span(f"Selected {s} is not a class on display here (it is not a peak this year, or the peak rule / threshold hides it).",
                                  class_="text-muted small"), ui.div(note(), class_="text-muted small") if note() else None)
        if int(r.dim) == 0:
            prom = "∞ (essential: the highest peak of its component)" if r.essential else f"{r.persistence:.3f} log points"
            bits = [ui.strong(r.peak), f" · prominence {prom}"]
            if not r.essential:
                bits += [f" · z {r.z:.1f} · col {r.col} [{r.col_status}]"]
                if r.col_status in ("suppressed", "not_available"):
                    bits += [ui.span(" · the col's value is an interval-censored posterior, not a measurement (G4-c)", class_="text-danger")]
            bits += [f" · peak status {r.peak_status}"]
        else:
            bits = [ui.strong("H1 class"), f" · persistence {r.persistence:.3f} · solid = edge that closes the loop, dashed = triangle that fills it"]
        return ui.div(ui.span(*bits, class_="small"), ui.div(note(), class_="text-muted small") if note() else None)
