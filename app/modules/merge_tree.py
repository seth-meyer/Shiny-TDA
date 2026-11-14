"""Merge Tree: which hotspot merges into which, and at what level (H0 of the superlevel filtration, by union-find).

# R: like plot(as.dendrogram(hclust(...))) turned upside down: leaves are peaks at their own heights, joins are cols.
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
        ui.accordion(ui.accordion_panel("How to read the tree", ui.markdown(
            "Lower a water level from the highest rate downward. Each **peak** appears as an island when the level reaches its height "
            "(the top of its bar). When two islands join, at a **col**, the one with the lower peak is absorbed into the one with the higher "
            "peak (the elder rule): its bar ends there, and a horizontal link shows which peak it merged into. The length of a bar is the "
            "peak's **prominence**. The highest peak is never absorbed; its bar runs to the bottom.\n\n"
            "The persistence diagram records only the bar lengths. The tree adds **who merges into whom**: two maps can have the same diagram "
            "and different trees (a chain of hotspots feeding one centre, or separate hotspots each joining the national background).\n\n"
            "Only the classes on display are drawn (peak rule, threshold, and the count below). A class whose parent is hidden is linked "
            "to its nearest displayed ancestor. H0 only.")), id="defn", open=False, class_="mb-2"),
        ui.layout_columns(ui.input_numeric("n", "Classes to draw (largest prominence first)", 40, min=2, max=200, step=10),
                          ui.div(ui.output_ui("selected"), class_="pt-4"), col_widths=[3, 9]),
        ui.card(ui.card_header(ui.output_text("title")), output_widget("plot"), full_screen=True),
        ui.card(ui.card_header("Merges among the classes drawn"), ui.output_data_frame("table")),
    )


@module.server
def panel_server(input, output, session, ctx):
    root = ctx.input
    sel = reactive.value(None)

    @reactive.calc
    def layout():
        req(input.n() is not None)
        if ctx.key() is None:
            return None
        c = ctx.store.classes(*ctx.key(), 0)
        t = ctx.store.merge_tree(*ctx.key())
        if c is None or t is None:
            return None
        c = state.filter_classes(c, root.rule(), float(root.min_pers()))
        L = state.tree_layout(c, t, int(input.n()))
        names = ctx.geo().names
        L["parent_name"] = L.shown_parent.map(names)
        return L

    @render.text
    def title():
        if ctx.key() is None:
            return "No surface stored for this choice"
        _, sid, w, y, ind = ctx.key()
        return f"Merge tree · {state.INDICATOR_LABELS[ind]} · {state.window_label(w, y)} · {state.SMOOTH_LABELS.get(sid, sid)}"

    @render_widget
    def plot():
        L = layout()
        with reactive.isolate():
            s = sel()
        w = go.FigureWidget(plots.merge_tree_figure(L, s, message=ctx.missing_message() or "No merge tree is stored for this surface."))
        for t in (1, 2):
            _map.on_click(w.data[t], lambda i, t=t: sel.set(str(w.data[t].customdata[i])))
        return w

    @reactive.effect
    def _ring():
        s, w = sel(), plot.widget
        if w is None:
            return
        with reactive.isolate():
            L = layout()
        r = L[L.class_id == s] if (L is not None and s is not None) else None
        with w.batch_update():
            w.data[3].x, w.data[3].y = ([], []) if r is None or r.empty else (r.x.tolist(), r.birth.tolist())

    @render.ui
    def selected():
        L, s = layout(), sel()
        if L is None or s is None or s not in set(L.class_id):
            return ui.span("Click a peak to see what it merges into.", class_="text-muted small")
        r = L[L.class_id == s].iloc[0]
        if r.essential:
            return ui.span(ui.strong(r.peak), " is the highest peak: it never merges (essential class).", class_="small")
        return ui.span(ui.strong(r.peak), f" · born at f = {r.birth:.3f} · merges at f = {r.death:.3f}, at {r.col}, into "
                       f"{r.parent_name if isinstance(r.parent_name, str) else 'a class not on display'} · prominence {r.persistence:.3f}", class_="small")

    @render.data_frame
    def table():
        L = layout()
        req(L is not None)
        t = L[~L.essential].sort_values("death", ascending=False)
        out = t.assign(b=t.birth.round(3), d=t.death.round(3), p=t.persistence.round(3),
                       par=t.parent_name.where(t.parent_name.notna(), "—"))[["peak", "par", "d", "col", "b", "p"]]
        out.columns = ["Peak", "Merges into (nearest drawn)", "At level f", "Col", "Peak f", "Prominence"]
        return render.DataGrid(out, height="340px", width="100%")
