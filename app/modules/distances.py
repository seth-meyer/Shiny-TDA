"""Distances: how far apart the persistence diagrams of two years are, and how that compares with count noise.

# R: a geom_tile() heat map of the year x year matrix and a geom_col() of the first off-diagonal.
"""
from __future__ import annotations

from shiny import module, reactive, render, req, ui
from shinywidgets import output_widget, render_widget

import plots
import state

METRIC = {"bottleneck": "Bottleneck (largest single move)", "wasserstein2": "2-Wasserstein (all moves, squared)",
          "essential_shift": "Shift of the essential class (H0 only)"}


@module.ui
def panel_ui():
    return ui.TagList(
        ui.accordion(ui.accordion_panel("What these distances are", ui.markdown(
            "Each year's surface gives a persistence diagram. A **distance between two diagrams** matches the classes of one to the classes "
            "of the other (a class may also be matched to the diagonal, meaning it has no counterpart) so as to make the moves as small as possible.\n\n"
            "- **Bottleneck**: the largest move in the best matching. It answers *what is the biggest single change?* By the stability theorem "
            "it is never larger than the biggest change in f at any one county.\n"
            "- **2-Wasserstein**: the root of the sum of squared moves. It answers *how much changed in total?*, so it grows with the number of classes.\n"
            "- **Essential shift**: the change in the (centered) height of the global maximum, reported separately because that class never dies.\n\n"
            "Diagrams are compared in centered coordinates (each year's median subtracted), so a change common to every county does not count. "
            "The distance ignores *where* a class is: two years with the same shape of diagram but hotspots in different places are at distance 0. "
            "Location is what the Vineyard tab tracks.\n\n"
            "**Noise floor.** The dashed line is the median distance between the point-estimate diagram and a parametric-bootstrap redraw of the "
            "*same* year. A year-to-year distance at or below it cannot be told apart from Poisson noise and suppression.")),
            id="defn", open=False, class_="mb-2"),
        ui.input_select("metric", "Distance", METRIC, selected="bottleneck"),
        ui.layout_columns(
            ui.card(ui.card_header("Every pair of years"), output_widget("heat"), full_screen=True),
            ui.card(ui.card_header("Each year against the year before"), output_widget("steps"), ui.output_ui("note"), full_screen=True),
            col_widths=[6, 6]),
        ui.card(ui.card_header("Robustness to the complex (annual, global EB, HIV diagnoses): bottleneck distance from the nerve diagram"),
                ui.output_data_frame("robust")),
    )


@module.server
def panel_server(input, output, session, ctx):
    root = ctx.input

    @reactive.calc
    def dist():
        try:
            return ctx.store.distances(root.geo(), root.smoothing(), int(root.window()), root.indicator())
        except ValueError:
            return None

    def dim_metric():
        m = input.metric()
        return (0 if m == "essential_shift" else int(root.dim())), m

    @reactive.calc
    def floor():
        dim, m = dim_metric()
        ok = (m == "bottleneck" and dim == 0 and root.smoothing() == "eb_global" and root.indicator() == "hiv_diagnoses")
        return ctx.store.noise_floor(root.geo(), int(root.window())) if ok else None

    @render_widget
    def heat():
        d = dist()
        dim, m = dim_metric()
        return plots.distance_heatmap(None if d is None else state.distance_matrix(d, dim, m), title=f"H{dim}",
                                      message=f"No distances stored for {state.SMOOTH_LABELS.get(root.smoothing(), root.smoothing())}.")

    @render_widget
    def steps():
        dim, m = dim_metric()
        return plots.consecutive_figure(dist(), dim, m, floor(), sorted(ctx.store.covid_years), int(root.window()))

    @render.ui
    def note():
        d = dist()
        req(d is not None)
        dim, m = dim_metric()
        x = d[(d.dim == dim) & (d.metric == m) & (d.b - d.a == 1)].value
        f = floor()
        txt = f"H{dim}, {METRIC[m].split(' (')[0].lower()}: median step between consecutive years {x.median():.3f}."
        if f is not None:
            txt += (f" The count-noise floor is {f:.3f}; {int((x <= f).sum())} of {len(x)} steps are at or below it, "
                    "so most year-to-year movement of the diagram is not distinguishable from noise.")
        elif m == "bottleneck":
            txt += " No noise floor for this choice (the bootstrap covers the annual national global-EB diagnoses surface, H0)."
        return ui.p(txt, class_="small text-muted mb-0")

    @render.data_frame
    def robust():
        r = ctx.store.robustness(root.geo())
        req(r is not None)
        t = r.groupby(["variant", "dim"]).agg(median=("bottleneck", "median"), max=("bottleneck", "max"), base=("n_base", "median"),
                                              var=("n_variant", "median"), pers=("median_persistence_base", "median")).reset_index()
        t["variant"] = t.variant.map({"flag": "flag complex (extra triangles)", "rook": "rook graph (point contacts dropped)"})
        t["dim"] = "H" + t.dim.astype(str)
        t = t.round({"median": 3, "max": 3, "pers": 3})
        t.columns = ["Complex", "Dim", "Median distance", "Largest distance", "Classes (nerve)", "Classes (variant)", "Median persistence (nerve)"]
        return render.DataGrid(t, width="100%")
