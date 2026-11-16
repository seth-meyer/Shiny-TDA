"""Shared map plumbing for the tabs: one FigureWidget per tab and geography, restyled in place afterwards.

The GeoJSON travels to the browser once, when the widget is first rendered. Every later change (year, layer, selection) assigns
trace properties on the live widget, which sends only those properties.

# R: p <- plot_ly(...) once; then plotlyProxy("map", session) |> plotlyProxyInvoke("restyle", list(z = list(z)), list(0)).
"""
from __future__ import annotations

import plotly.graph_objects as go

import plots
import state


def build(ctx, geo: state.Geo, points_name: str, height: int = 560, width_px: int = 620) -> go.Figure:
    """The base map as a plain Figure (testable without a Shiny session)."""
    ehe_xy, rural_xy = state.ehe_outlines(ctx.store, geo.geo_id)
    fig = plots.base_map(geo.geojson, geo.fips, geo.names, ehe_xy, rural_xy, height=height, points_name=points_name, width_px=width_px,
                         state_xy=state.state_border(ctx.store, geo.geo_id))
    fig.data[plots.T_FILL].meta = geo.geo_id            # lets a restyle check that it is talking to the right geography
    return fig


def new_map(ctx, geo: state.Geo, points_name: str, height: int = 560, width_px: int = 620) -> go.FigureWidget:
    """The base map as a live widget. A FigureWidget can only be constructed inside a Shiny session (shinywidgets enforces it)."""
    return go.FigureWidget(build(ctx, geo, points_name, height, width_px))


def live(widget, geo_id: str) -> bool:
    """True when the widget exists and shows this geography (a restyle can race the re-render after a geography change)."""
    return widget is not None and widget.data[plots.T_FILL].meta == geo_id


def restyle(widget, trace: int, props: dict) -> None:
    with widget.batch_update():
        widget.data[trace].update(props)


def set_line(widget, trace: int, xy: tuple[list, list]) -> None:
    restyle(widget, trace, dict(lon=list(xy[0]), lat=list(xy[1])))


def set_overlay(widget, on: bool) -> None:
    with widget.batch_update():
        widget.data[plots.T_RURAL].visible = bool(on)
        widget.data[plots.T_EHE].visible = bool(on)


def on_click(trace, fn) -> None:
    """Call fn(point_index) when a point of this trace is clicked.
    # R: observeEvent(event_data("plotly_click", source = "map"), { i <- event_data(...)$pointNumber + 1; ... })"""
    def cb(_trace, points, _state):
        if points.point_inds:
            fn(int(points.point_inds[0]))
    trace.on_click(cb)


def clicked_rows(input, table_id: str) -> list[int]:
    """Rows the user has selected in a DataGrid, read from the raw browser input `<table_id>_cell_selection`.
    Not `table.cell_selection()`: that value is also re-issued, unchanged, when the table's data changes, so an effect reading
    it would run against the new data with the old row number and select whatever now sits in that row.
    # R: input$tbl_rows_selected (DT) behaves like the raw input used here."""
    v = input[f"{table_id}_cell_selection"]()
    return [int(i) for i in (v or {}).get("rows", [])]

