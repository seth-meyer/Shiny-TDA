"""Vineyard: H0 classes followed across years (Phase 5), with every change of pairing marked.

# R: ggplot(v, aes(year, persistence, group = vine_id)) + geom_line() + geom_point(data = filter(v, event != "none"), aes(shape = event))
"""
from __future__ import annotations

import plotly.graph_objects as go
from shiny import module, reactive, render, req, ui
from shinywidgets import output_widget, render_widget

import plots
import state
from modules import _map


@module.ui
def panel_ui():
    return ui.TagList(
        ui.accordion(ui.accordion_panel("How a vine is built, and what the markers mean", ui.markdown(
            "A **vine** is one hotspot followed through time. Classes in consecutive years are linked\n\n"
            "1. **by identity**: the same peak county in both years;\n"
            "2. otherwise by **optimal matching** of the leftover classes on centered (birth, death), allowed only between peaks at most "
            "2 steps apart in the county graph. A link of this kind is a **peak shift**: the same hotspot, its maximum now in a nearby county.\n\n"
            "What is left is a **birth** or a **death**. On a linked class, a **col switch** means the same peak now dies at a different saddle, "
            "and **merges into a different peak** means the same peak and saddle, but a different elder hotspot on the other side.\n\n"
            "**Read the markers before the line.** Prominence is f(peak) − f(col). When the col switches, the line is comparing the peak with a "
            "different county than the year before, so a jump there is a change of comparison, not necessarily a change at the peak. "
            "Prominence moves one-for-one with the peak only *between* markers (the linear-response argument). "
            "Small-count noise produces many of these events: on annual surfaces most class-years have one.\n\n"
            "The peak rule is applied to a vine's median peak population / expected count, the threshold to its largest prominence. "
            "H0 only: loops (H1) have no peak to follow.")), id="defn", open=False, class_="mb-2"),
        ui.layout_columns(
            ui.input_select("show", "Vines to draw", {"ehe": "Every vine with an EHE county peak", "top": "Largest by median prominence"}, selected="ehe"),
            ui.input_numeric("n", "At most", 40, min=1, max=300, step=10),
            ui.div(ui.output_ui("summary"), class_="pt-4"), col_widths=[4, 2, 6]),
        ui.card(ui.card_header(ui.div(ui.output_ui("selected"), ui.input_action_button("clear", "Clear selection", class_="btn-sm btn-outline-secondary"),
                                      class_="d-flex justify-content-between align-items-start gap-3")),
                output_widget("plot"), full_screen=True),
        ui.layout_columns(
            ui.card(ui.card_header("Selected vine, year by year"), ui.output_data_frame("detail")),
            ui.card(ui.card_header("Vines drawn (click a row to select)"), ui.output_data_frame("vines")),
            col_widths=[7, 5]),
    )


@module.server
def panel_server(input, output, session, ctx):
    root = ctx.input
    sel = reactive.value(None)                      # vine_id or None

    @reactive.calc
    def vine_all():
        try:
            return ctx.store.vineyard(root.geo(), root.smoothing(), int(root.window()), root.indicator())
        except ValueError:
            return None

    @reactive.calc
    def summary_all():
        v = vine_all()
        return None if v is None else state.vine_summary(v)

    @reactive.calc
    def picked():
        s = summary_all()
        req(input.n() is not None)
        return None if s is None else state.pick_vines(s, input.show(), int(input.n()), root.rule(), float(root.min_pers()))

    @reactive.calc
    def rows():
        v, p = vine_all(), picked()
        return None if v is None else v[v.vine_id.isin(set(p.vine_id))]

    @reactive.effect
    @reactive.event(root.geo, root.smoothing, root.window, root.indicator, ignore_init=True)
    def _new_family():
        sel.set(None)                               # vine ids belong to one family of surfaces

    @render_widget
    def plot():
        r = rows()
        with reactive.isolate():
            s = sel()
        w = go.FigureWidget(plots.vineyard_figure(r, s, int(root.year()), sorted(ctx.store.covid_years), int(root.window()),
                                                  message=f"No vineyard is stored for {state.SMOOTH_LABELS.get(root.smoothing(), root.smoothing())}."))
        for t in range(len(w.data) - 1):            # every trace but the highlight carries vine_id in customdata
            _map.on_click(w.data[t], lambda i, t=t: sel.set(None if w.data[t].customdata[i] is None else str(w.data[t].customdata[i])))
        return w

    @reactive.effect
    def _highlight():
        s, w = sel(), plot.widget
        if w is None:
            return
        x, y = plots.vine_xy(w, s)
        with w.batch_update():
            w.data[-1].x, w.data[-1].y = x, y

    @render.ui
    def summary():
        v, p = vine_all(), picked()
        if v is None:
            return ui.span("No vineyard stored for this smoothing (EB surfaces only). Run `tda-panel vineyards` if the folder is missing.",
                           class_="text-danger small")
        note = " The sidebar is on H1; vines are H0 only." if int(root.dim()) == 1 else ""
        pres = v[v.present]
        later = pres[pres.year > pres.year.min()]
        ident = later[later.matched_by == "identity"]
        return ui.span(f"{len(p)} of {v.vine_id.nunique():,} vines drawn. In this family, {(later.matched_by == 'identity').mean():.0%} of class-years "
                       f"continue with the same peak, {(later.matched_by == 'wasserstein').mean():.0%} by a peak shift, "
                       f"{(later.event == 'birth').mean():.0%} are births; the col changes in {ident.col_changed.mean():.0%} of same-peak links." + note,
                       class_="small")

    @render.ui
    def selected():
        s, a = sel(), summary_all()
        if s is None or a is None:
            return ui.span("Click a line, a marker or a table row to follow one vine.", class_="text-muted small")
        r = a[a.vine_id == s]
        if r.empty:
            return ui.span(f"{s} is not a vine in this family.", class_="text-muted small")
        r = r.iloc[0]
        med = "∞" if r.median_prominence != r.median_prominence else f"{r.median_prominence:.3f}"
        return ui.span(ui.strong(r.peak), f" · {int(r.first_year)}–{int(r.last_year)} ({int(r.years)} years) · median prominence {med}"
                       f" · {int(r.col_switches)} col switches · {int(r.parent_switches)} parent switches · {int(r.peak_shifts)} peak shifts"
                       + (" · EHE county peak" if r.ehe_county else ""), class_="small")

    @render.data_frame
    def detail():
        v, s = vine_all(), sel()
        req(v is not None and s is not None)
        return render.DataGrid(state.vine_table(v, s), height="360px", width="100%")

    @render.data_frame
    def vines():
        p = picked()
        req(p is not None)
        t = p.assign(med=p.median_prominence.round(3), mx=p.max_prominence.round(3))[
            ["peak", "first_year", "last_year", "years", "med", "mx", "col_switches", "parent_switches", "peak_shifts"]]
        t.columns = ["Peak (latest)", "From", "To", "Years", "Median prom.", "Max prom.", "Col sw.", "Parent sw.", "Peak shifts"]
        return render.DataGrid(t, selection_mode="row", height="360px", width="100%")

    @reactive.effect
    def _row_to_sel():
        rws = _map.clicked_rows(input, "vines")
        if not rws:
            return
        with reactive.isolate():
            p, cur = picked(), sel()
        if p is not None and rws[0] < len(p):
            vid = str(p.vine_id.iloc[rws[0]])
            if vid != cur:
                sel.set(vid)

    @reactive.effect
    @reactive.event(input.clear)
    def _clear():
        sel.set(None)
