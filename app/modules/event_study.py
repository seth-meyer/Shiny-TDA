"""Event Study: the fixed-pair regressions estimated in R (`r/event_study_fixed_pairs.R`), read from parquet and drawn here.
Nothing is estimated in the app.

# R: this tab is fixest::iplot() + fixest::wald() output, rendered from files instead of from model objects.
"""
from __future__ import annotations

from shiny import module, reactive, render, req, ui
from shinywidgets import output_widget, render_widget

import plots
import state


@module.ui
def panel_ui():
    return ui.TagList(
        ui.div(ui.strong("Not a result yet. "),
               "Treatment is not randomly assigned and the pairs are chosen by the topology. Standard errors are cluster-robust by state of the "
               "peak with 18 treated clusters, which rejects too often; the wild cluster bootstrap p-values, where shown, correct for that. "
               "Regression to the mean and selection of the pairs are not corrected by any of it. "
               "A significant pre-trend test means the parallel-trends assumption fails for that specification.",
               class_="alert alert-warning py-1 px-2 mb-1 small"),
        ui.div(ui.strong("Regression to the mean. "),
               "EHE counties were selected on 2016–2017 diagnosis counts. Counties chosen for being high in those years tend to be lower afterwards "
               "with or without a programme, so a post-2020 decline at treated peaks is expected to some degree. The pairs themselves are defined on "
               "2012–2014, before the selection years (D8).", class_="alert alert-secondary py-1 px-2 mb-2 small"),
        ui.accordion(ui.accordion_panel("What is estimated", ui.markdown(
            "For each fixed pair p (a peak and its col, defined on the 2012–2014 surface and never changed) and year t:\n\n"
            "`y_pt = a_p + g_t + Σ_k β_k · 1[t − 2020 = k] · treat_p + e_pt`\n\n"
            "- `y` is prominence, f(peak) − f(col), or one of its two sides. `treat_p` = 1 if the peak is an EHE county and the col is not "
            "(no pair has only the col treated).\n"
            "- Pair effects `a_p` remove each pair's level; year effects `g_t` remove anything common to all pairs in a year.\n"
            "- 2019 is the reference year (β = 0). 2020 is dropped (its own regime), so the first post year is 2021.\n"
            "- β_k < 0 after 2020: treated hotspots fell relative to untreated ones. Diagnoses are not incidence: a programme that finds more "
            "cases raises diagnoses first.\n"
            "- **2012 onward (P5-n):** the full-period f(peak) run fails pre-trends on 2008–2011, so f(peak) from 2012 is the working main "
            "outcome. The start year was chosen after seeing those coefficients. That is a specification search: read its pre-trend test as "
            "descriptive, and always alongside the full-period run.\n"
            "- Because prominence is exactly f(peak) − f(col), β(prominence) = β(f(peak)) − β(f(col)) in the same sample. "
            "The split view shows which side a coefficient comes from.\n"
            "- *Pre-trend F* tests that every pre-2019 β is 0; *Post F* that every post-2020 β is 0.\n"
            "- Surfaces: global EB, HIV diagnoses. The sidebar's smoothing, indicator, year and peak rule do not apply here; "
            "geography and pooling window choose which run is shown.")), id="defn", open=False, class_="mb-2"),
        ui.input_select("view", "Compare", {k: v[0] for k, v in state.ES_VIEWS.items()}, selected="bounds", width="100%"),
        ui.output_ui("missing"),
        ui.card(ui.card_header(ui.output_text("title")), output_widget("plot"), full_screen=True),
        ui.card(ui.card_header("Joint tests"), ui.output_ui("verdict"), ui.output_data_frame("tests")),
    )


@module.server
def panel_server(input, output, session, ctx):
    root = ctx.input

    @reactive.calc
    def es():
        try:
            return ctx.store.event_study(root.geo(), int(root.window()))
        except ValueError:
            return None

    specs = reactive.calc(lambda: state.ES_VIEWS[input.view()][1])

    @render.ui
    def missing():
        e = es()
        req(e is not None)
        gone = [s for s in specs() if s not in set(e[0].spec)]
        if not gone:
            return None
        return ui.div(f"Not in the stored output: {', '.join(gone)}. Rerun `Rscript r/event_study_fixed_pairs.R` to add them.",
                      class_="alert alert-danger py-1 px-2 mb-1 small")

    @render.text
    def title():
        if es() is None:
            return "No event-study output for this geography and window"
        w = int(root.window())
        return ("Annual surfaces" if w == 1 else f"Trailing {w}-year windows") + " · fixed pairs · 2020 dropped · reference year 2019 · 95% intervals"

    @render_widget
    def plot():
        e = es()
        cfg = ctx.store.cfg["years"]
        w = int(root.window())
        msg = (f"No output for {root.geo()} with a {w}-year window. From the project root: Rscript r/event_study_fixed_pairs.R"
               + ("" if w == 1 else f" {w}") + (" (the script is written for national_conus)" if root.geo() != "national_conus" else ""))
        return plots.event_study_figure(None if e is None else e[0], specs(), ref_year=int(cfg["ehe_start_year"]) - 1,
                                        start_year=int(cfg["ehe_start_year"]), covid_years=sorted(ctx.store.covid_years), message=msg)

    extras = reactive.calc(lambda: ctx.store.event_study_extras(root.geo(), int(root.window())))

    @render.ui
    def verdict():
        """One sentence per specification. Uses the wild cluster bootstrap p-values when they exist (they are the ones to
        trust with ~18 treated clusters); otherwise the analytic ones, and says which."""
        e = es()
        req(e is not None)
        wild = extras().get("wild")
        t = e[1][e[1].spec.isin(specs())]
        fp = lambda p, d=3: "< 0.001" if p < 1e-3 else f"= {p:.{d}f}"
        out = []
        for sp in specs():
            r = t[t.spec == sp].set_index("test")
            if r.empty:
                continue
            pre, post = state.es_wild_p(wild, sp, "pre"), state.es_wild_p(wild, sp, "post")
            kind = "wild bootstrap"
            if pre != pre or post != post:                          # NaN: no bootstrap for this run
                pre, post, kind = float(r.p_value["pre"]), float(r.p_value["post"]), "analytic, not bootstrapped"
            if pre < 0.05:
                txt = (f"pre-trend test rejects (p {fp(pre)}): treated and untreated pairs were already moving differently before 2020, "
                       "so the post coefficients are not a clean comparison" + (f", though they are jointly significant (p {fp(post)})." if post < 0.05 else "."))
            else:
                lead = (f"pre-trend test is borderline (p {fp(pre)}): not rejected at 5%, but not reassuring either" if pre < 0.10
                        else f"pre-trend test does not reject (p {fp(pre)})")
                txt = (f"{lead}; post coefficients are jointly significant (p {fp(post)})." if post < 0.05
                       else f"{lead}; the post test does not reject (p {fp(post)}): no detectable effect.")
            out.append(ui.tags.li(ui.strong(r.label.iloc[0] + ": "), txt, ui.span(f" [{kind}]", class_="text-muted")))
        boot = extras().get("boot")
        note = None
        if boot is not None and "main" in specs():
            sd = boot.groupby(["outcome", "event_time"]).estimate.std().groupby("outcome").median()
            c = e[0][e[0].spec == "main"].se.median()
            note = ui.p(f"Count noise alone (parametric bootstrap, {boot.b.nunique()} replicates) moves a typical coefficient by "
                        f"{sd.get('prominence', float('nan')):.3f} for prominence, {sd.get('f_peak', float('nan')):.3f} for f(peak) and "
                        f"{sd.get('f_col', float('nan')):.3f} for f(col); the median clustered standard error of the main run is {c:.3f}.",
                        class_="small text-muted mb-2")
        return ui.TagList(ui.tags.ul(*out, class_="small mb-2"), note)

    @render.data_frame
    def tests():
        e = es()
        req(e is not None)
        return render.DataGrid(state.es_tests_table(e[1], specs(), extras().get("wild")), width="100%")
