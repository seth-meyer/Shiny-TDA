"""Pure Plotly builders: data in, figure (or a dict of trace properties) out. No Shiny, no file reads, no state.

The maps are built once per geography (`base_map`); everything that changes with the year is a *restyle payload*
(`surface_payload`, `status_payload`, `basin_payload`) applied to trace 0, so the 2 MB GeoJSON is sent to the browser once.

# R: the same split as plotly::plot_ly() once + plotlyProxy() |> plotlyProxyInvoke("restyle", ...) afterwards.
"""
from __future__ import annotations

import numpy as np
import pandas as pd
import plotly.graph_objects as go

# Trace positions in a base map. T_STATE carries the state border only for the legend: the border itself is drawn as two
# layout map layers (white halo under a bold dark line), because plotly re-inserts a restyled choropleth above earlier line
# traces, which would bury a trace-drawn border under the fill; layout layers with below="" stay on top of every trace.
T_FILL, T_RURAL, T_EHE, T_STATE, T_SOLID, T_DASH, T_POINTS = range(7)
STATE_LINE, STATE_HALO = dict(color="#0b0b0b", width=3.2), dict(color="#ffffff", width=6.5)


def state_layers(state_xy: tuple[list, list]) -> list[dict]:
    """Layout map layers for the state border: halo, then line, both on top of every trace (below="").
    # R: the equivalent is adding the border last with plotly::add_sf(..., inherit = FALSE) so it is drawn on top."""
    lines, cur = [], []
    for x, y in zip(*state_xy):
        if x is None:
            if len(cur) > 1:
                lines.append(cur)
            cur = []
        else:
            cur.append([float(x), float(y)])
    if len(cur) > 1:
        lines.append(cur)
    if not lines:
        return []
    src = {"type": "Feature", "properties": {}, "geometry": {"type": "MultiLineString", "coordinates": lines}}
    return [dict(sourcetype="geojson", source=src, type="line", color=s["color"], line=dict(width=s["width"]), below="")
            for s in (STATE_HALO, STATE_LINE)]

INK, MUTED, GRID, SURFACE = "#0b0b0b", "#898781", "#e1e0d9", "#fcfcfb"
SEQ = ["#cde2fb", "#9ec5f4", "#6da7ec", "#3987e5", "#256abf", "#184f95", "#0d366b"]          # one hue, light -> dark
DIV = ["#0d366b", "#256abf", "#6da7ec", "#f0efec", "#f0a585", "#d95926", "#8f3310"]          # below median <- neutral -> above
STATUS_ORDER = ["positive", "zero", "suppressed", "not_available"]
STATUS_COLOR = {"positive": "#2a78d6", "zero": "#eda100", "suppressed": "#e87ba4", "not_available": "#c3c2b7"}
STATUS_LABEL = {"positive": "positive (published)", "zero": "zero", "suppressed": "suppressed (1–4)", "not_available": "not available"}
BASIN_COLORS = ["#2a78d6", "#eb6834", "#1baf7a", "#eda100", "#e87ba4", "#008300", "#6250d6", "#e34948"]
C_OTHER, C_EHE, C_SELECT = "#2a78d6", "#eb6834", "#e34948"


def _scale(colors: list[str]) -> list[list]:
    return [[i / (len(colors) - 1), c] for i, c in enumerate(colors)]


def _discrete_scale(colors: list[str]) -> list[list]:
    """Step colour scale for integer codes 0..k-1 (use with zmin = -0.5, zmax = k - 0.5)."""
    k, out = len(colors), []
    for i, c in enumerate(colors):
        out += [[i / k, c], [(i + 1) / k, c]]
    return out


def outline_xy(rings: dict, fips: list[str]) -> tuple[list, list]:
    """Polygon outlines of the given counties as one polyline with None breaks.
    # R: sf::st_boundary(counties[counties$fips %in% fips, ]) drawn with add_sf()/geom_sf(fill = NA)."""
    lon, lat = [], []
    for f in fips:
        for x, y in rings.get(f, []):
            lon += list(x) + [None]
            lat += list(y) + [None]
    return lon, lat


def union_outline(rings: dict, fips: list[str]) -> tuple[list, list]:
    """Outer boundary of the union of the given counties (a basin, a state) as one polyline with None breaks.
    # R: sf::st_union(counties[counties$fips %in% fips, ]) |> sf::st_boundary()"""
    from shapely.geometry import Polygon
    from shapely.ops import unary_union

    polys = [Polygon(list(zip(x, y))).buffer(0) for f in fips for x, y in rings.get(f, [])]
    if not polys:
        return [], []
    u = unary_union(polys)
    lon, lat = [], []
    for g in ([u] if u.geom_type == "Polygon" else list(u.geoms)):
        xs, ys = g.exterior.xy
        lon += list(xs) + [None]
        lat += list(ys) + [None]
    return lon, lat


def _fmt_cases(lo, hi) -> np.ndarray:
    lo, hi = np.asarray(lo, dtype=float), np.asarray(hi, dtype=float)
    return np.where(lo == hi, np.char.mod("%d", lo), np.char.add(np.char.add(np.char.mod("%d", lo), "–"), np.char.mod("%d", hi)))


def _flags(df: pd.DataFrame) -> np.ndarray:
    """Tooltip flags required by the build prompt: status, imputed, suppressed (interval-censored), buffer, supervertex, EHE."""
    out = np.char.add("status: ", df.obs_status.astype(str).to_numpy())
    for col, label in (("censored", "interval-censored 1–4 cells"), ("imputed", "imputed"), ("is_buffer", "out-of-state buffer"),
                       ("is_supervertex", "supervertex"), ("ehe_county", "EHE county"), ("ehe_rural_state", "EHE rural state")):
        if col in df:
            out = np.where(df[col].to_numpy(dtype=bool), np.char.add(out, f" · {label}"), out)
    return out


def _customdata(s: pd.DataFrame) -> list[list]:
    return np.column_stack([np.round(s.f, 3), np.round(s.rate_per100k, 1), _fmt_cases(s.cases_lo, s.cases_hi), np.round(s.pop13).astype(int),
                            np.round(s.expected_count, 1), np.round(s.sd_f, 2), _flags(s)]).tolist()


HOVER_SURFACE = ("<b>%{hovertext}</b><br>f = log rate per 100k: %{customdata[0]}<br>smoothed rate: %{customdata[1]} per 100k"
                 "<br>cases in window: %{customdata[2]}<br>13+ population: %{customdata[3]:,}<br>expected count: %{customdata[4]}"
                 "<br>sd of f: %{customdata[5]}<br>%{customdata[6]}<extra></extra>")


def dashed_xy(xy: tuple[list, list], dashes_per_ring: int = 28) -> tuple[list, list]:
    """Cut each ring of a None-separated polyline into alternating drawn / skipped pieces of equal length.
    Needed because map (WebGL) line traces have no dash style; the pieces are interpolated along the ring.
    # R: sf::st_line_sample() at even spacing, then keep every other segment; ggplot would just use linetype = "dashed"."""
    lon, lat = [], []
    xs, ys = np.asarray([np.nan if v is None else v for v in xy[0]], dtype=float), np.asarray([np.nan if v is None else v for v in xy[1]], dtype=float)
    brk = np.flatnonzero(np.isnan(xs))
    for i0, i1 in zip(np.r_[0, brk + 1], np.r_[brk, len(xs)]):
        x, y = xs[i0:i1], ys[i0:i1]
        if len(x) < 2:
            continue
        d = np.r_[0.0, np.cumsum(np.hypot(np.diff(x), np.diff(y)))]
        if d[-1] <= 0:
            continue
        cuts = np.linspace(0, d[-1], 2 * dashes_per_ring + 1)
        for k in range(0, 2 * dashes_per_ring, 2):                      # even pieces are drawn, odd pieces are gaps
            inside = (d > cuts[k]) & (d < cuts[k + 1])
            t = np.r_[cuts[k], d[inside], cuts[k + 1]]
            lon += np.interp(t, d, x).tolist() + [None]
            lat += np.interp(t, d, y).tolist() + [None]
    return lon, lat


def geo_bounds(geojson: dict) -> tuple[float, float, float, float]:
    """(west, east, south, north) of every feature's outer rings, in degrees: the box a map of this geography must show.
    # R: sf::st_bbox(gj)[c("xmin", "xmax", "ymin", "ymax")]"""
    lon, lat = [], []
    for ft in geojson["features"]:
        g = ft["geometry"]
        for poly in ([g["coordinates"]] if g["type"] == "Polygon" else g["coordinates"]):
            ring = np.asarray(poly[0], dtype=float)
            lon += [ring[:, 0].min(), ring[:, 0].max()]
            lat += [ring[:, 1].min(), ring[:, 1].max()]
    return float(min(lon)), float(max(lon)), float(min(lat)), float(max(lat))


FIT_PAD = 0.12      # zoom levels taken off the exact fit (about 8% margin); the same constant as map_limits.JS


def view_box(geojson: dict, width_px: int = 620, height_px: int = 520) -> dict:
    """Center and zoom of a web-Mercator map that shows every feature: the 1:1 view (P6-n). World width at zoom z is
    512 * 2**z pixels. The browser recomputes the same zoom from the map's real size (`map_limits.JS`); this is the first frame."""
    x0, x1, y0, y1 = geo_bounds(geojson)
    merc = lambda p: np.degrees(np.log(np.tan(np.pi / 4 + np.radians(p) / 2)))      # Mercator y, in degrees of longitude
    zoom = min(np.log2(width_px * 360 / (512 * (x1 - x0))), np.log2(height_px * 360 / (512 * (merc(y1) - merc(y0)))))
    yc = np.degrees(2 * np.arctan(np.exp(np.radians((merc(y0) + merc(y1)) / 2))) - np.pi / 2)
    return dict(center=dict(lon=float((x0 + x1) / 2), lat=float(yc)), zoom=float(zoom) - FIT_PAD)


def base_map(geojson: dict, fips: list[str], names: dict, ehe_xy: tuple[list, list] = ([], []), rural_xy: tuple[list, list] = ([], []),
             height: int = 560, points_name: str = "peaks", width_px: int = 620, state_xy: tuple[list, list] = ([], [])) -> go.Figure:
    """Seven traces, in the order T_FILL..T_POINTS. Only trace 0 holds the GeoJSON; the others are outlines / markers.
    `ehe_xy`, `rural_xy`, `state_xy`: (lon, lat) polylines from `outline_xy` / `union_outline`; `state_xy` is the state
    border of a state view (empty for the national map) and is always drawn, bold, above the fill.
    Drawn as a WebGL map on a blank background (style "white-bg"): no tiles and no base-layer download, so the app needs no
    network, and pan / zoom stay smooth with 3,101 polygons. The price is web-Mercator instead of Albers (DECISIONS P6-a).
    `layout.meta.tda_map.fit` is the geography's box: the browser holds zoom between 1:1 (the box fits the window) and 3x,
    and panning to a quarter-window margin around it (`map_limits.JS`, DECISIONS P6-n).
    # R: plotly::plot_ly(type = "choroplethmap", geojson = gj, locations = fips, z = z) |> layout(map = list(style = "white-bg"))"""
    fig = go.Figure()
    fig.add_trace(go.Choroplethmap(geojson=geojson, locations=fips, featureidkey="properties.fips", z=[0.0] * len(fips),
                                   hovertext=[f"{names[f]} ({f})" for f in fips], marker_line_color="#ffffff", marker_line_width=0.3,
                                   colorscale=_scale(SEQ), colorbar=dict(thickness=12, len=0.7, title=dict(text="f")), name="surface"))
    lon, lat = rural_xy
    fig.add_trace(go.Scattermap(lon=lon, lat=lat, mode="lines", line=dict(color=MUTED, width=0.8), hoverinfo="skip",
                                name="EHE rural-state counties", visible=False))
    lon, lat = ehe_xy
    fig.add_trace(go.Scattermap(lon=lon, lat=lat, mode="lines", line=dict(color=INK, width=1.6), hoverinfo="skip",
                                name="EHE counties", visible=False))
    lon, lat = state_xy
    fig.add_trace(go.Scattermap(lon=lon, lat=lat, mode="lines", line=STATE_LINE, hoverinfo="skip", showlegend=bool(lon), name="state border"))
    fig.add_trace(go.Scattermap(lon=[], lat=[], mode="lines", line=dict(color=C_SELECT, width=3.5), hoverinfo="skip", name="peak (solid)"))
    fig.add_trace(go.Scattermap(lon=[], lat=[], mode="lines", line=dict(color=C_SELECT, width=3.5), hoverinfo="skip", name="col (dashed)"))
    fig.add_trace(go.Scattermap(lon=[], lat=[], mode="markers", marker=dict(size=5, color=INK, opacity=0.75),
                                hovertemplate="%{hovertext}<extra></extra>", name=points_name))
    fig.update_layout(map=dict(style="white-bg", layers=state_layers(state_xy), **view_box(geojson, width_px=width_px, height_px=height - 40)),
                      meta={"tda_map": {"fit": list(geo_bounds(geojson))}},     # zoom and pan limits, applied in the browser (P6-n)
                      margin=dict(l=0, r=0, t=0, b=0), height=height, paper_bgcolor=SURFACE, uirevision="keep",
                      legend=dict(orientation="h", y=0, x=0, font=dict(color=INK), bgcolor="rgba(252,252,251,0.8)"), showlegend=True)
    fig.data[T_FILL].showlegend = False
    return fig


def surface_payload(surface: pd.DataFrame, centered: bool, f_median: float | None = None) -> dict:
    """Trace-0 properties for the f choropleth. Centered: z = f - median_v f, diverging scale symmetric about 0 (D6).
    Uncentered: z = f, sequential scale."""
    f = surface.f.to_numpy(dtype=float)
    out = dict(customdata=_customdata(surface), hovertemplate=HOVER_SURFACE, marker_opacity=1.0, showscale=True)
    if centered:
        med = float(np.median(f)) if f_median is None else float(f_median)
        z = f - med
        lim = float(np.nanquantile(np.abs(z), 0.99)) or 1.0
        out.update(z=z.tolist(), zmin=-lim, zmax=lim, colorscale=_scale(DIV),
                   colorbar=dict(thickness=12, len=0.7, title=dict(text="f − median"), tickmode="auto", tickvals=None, ticktext=None))
    else:
        lo, hi = (float(q) for q in np.nanquantile(f, [0.01, 0.99]))
        out.update(z=f.tolist(), zmin=lo, zmax=hi, colorscale=_scale(SEQ),
                   colorbar=dict(thickness=12, len=0.7, title=dict(text="f = log rate"), tickmode="auto", tickvals=None, ticktext=None))
    return out


def blank_payload(n: int) -> dict:
    """Trace-0 properties when no surface is stored for the current choice: every county left blank."""
    return dict(z=[None] * n, customdata=[[""] * 7] * n, hovertemplate="<b>%{hovertext}</b><br>no surface stored<extra></extra>", showscale=False)


def points_payload(fips: list[str], lonlat: dict, text: list[str], ids: list[str] | None = None) -> dict:
    """Marker-trace properties: one marker per county in `fips` at its interior point; customdata carries an id to click on."""
    return dict(lon=[lonlat[f][0] for f in fips], lat=[lonlat[f][1] for f in fips], hovertext=list(text),
                customdata=list(fips if ids is None else ids))


def status_payload(surface: pd.DataFrame) -> dict:
    """Trace-0 properties for the observation-status layer (G0-8): integer codes with a step colour scale."""
    code = surface.obs_status.astype(str).map({s: i for i, s in enumerate(STATUS_ORDER)})
    k = len(STATUS_ORDER)
    return dict(z=code.astype(float).tolist(), zmin=-0.5, zmax=k - 0.5, colorscale=_discrete_scale([STATUS_COLOR[s] for s in STATUS_ORDER]),
                customdata=_customdata(surface), hovertemplate=HOVER_SURFACE, marker_opacity=1.0, showscale=True,
                colorbar=dict(thickness=12, len=0.5, title=dict(text="status"), tickmode="array", tickvals=list(range(k)),
                              ticktext=[STATUS_LABEL[s] for s in STATUS_ORDER]))


def basin_payload(assign: pd.DataFrame, table: pd.DataFrame, color_by: str, shown: set[str] | None = None) -> dict:
    """Trace-0 properties for a basin snapshot. `color_by`: 'basin' (neighbour-separating colours, no meaning),
    'share_pop_ehe_any' / 'share_pop_ehe_county' (treated share of basin 13+ population), 'peak_f'.
    Basins not in `shown` (peak-rule toggle) get z = NaN and are left blank."""
    t = table.set_index("basin_peak_fips")
    b = assign.basin_peak_fips
    cd = np.column_stack([b.map(t.peak_name), b, b.map(t.counties), np.round(b.map(t.share_pop_ehe_county) * 100, 1),
                          np.round(b.map(t.share_pop_ehe_any) * 100, 1), np.round(assign.f, 3), np.round(assign.f_gap_to_peak, 3),
                          np.char.add("status: ", assign.obs_status.astype(str).to_numpy())]).tolist()
    hover = ("<b>%{hovertext}</b><br>basin of %{customdata[0]} (%{customdata[1]}), %{customdata[2]} counties"
             "<br>basin pop in EHE counties: %{customdata[3]}% · any EHE: %{customdata[4]}%"
             "<br>f: %{customdata[5]} · gap to basin peak: %{customdata[6]}<br>%{customdata[7]}<extra></extra>")
    out = dict(customdata=cd, hovertemplate=hover)
    if color_by == "basin":
        z = assign.colour.astype(float)
        k = len(BASIN_COLORS)
        out.update(zmin=-0.5, zmax=k - 0.5, colorscale=_discrete_scale(BASIN_COLORS), showscale=False, marker_opacity=0.6, colorbar=dict(thickness=12))
    elif color_by in ("share_pop_ehe_any", "share_pop_ehe_county"):
        z = b.map(t[color_by]).astype(float)
        out.update(zmin=0.0, zmax=1.0, colorscale=_scale(SEQ), showscale=True, marker_opacity=1.0,
                   colorbar=dict(thickness=12, len=0.7, title=dict(text="treated share"), tickmode="auto", tickvals=None, ticktext=None))
    elif color_by == "peak_f":
        z = b.map(t.peak_f).astype(float)
        out.update(zmin=float(z.quantile(0.01)), zmax=float(z.quantile(0.99)), colorscale=_scale(SEQ), showscale=True, marker_opacity=1.0,
                   colorbar=dict(thickness=12, len=0.7, title=dict(text="f at basin peak"), tickmode="auto", tickvals=None, ticktext=None))
    else:
        raise ValueError(color_by)
    if shown is not None:
        z = z.where(b.isin(shown))
    out["z"] = [None if pd.isna(v) else float(v) for v in z]
    return out


# ---- persistence diagram -------------------------------------------------------------------------------------------
def diagram_xy(classes: pd.DataFrame, mode: str, centered: bool) -> tuple[np.ndarray, np.ndarray, float]:
    """Coordinates for the diagram and the y at which essential classes are drawn.
    lifetime: x = birth (centered if asked), y = persistence >= 0; essential (persistence = inf) drawn on a line above the rest.
    birth_death: x = birth, y = death <= birth (superlevel storage, so points lie BELOW the diagonal); essential (death = -inf)
    drawn on a line below the rest."""
    x = (classes.birth_c if centered else classes.birth).to_numpy(dtype=float)
    fin = ~classes.essential.to_numpy(dtype=bool)
    if mode == "lifetime":
        y = classes.persistence.to_numpy(dtype=float).copy()
        top = float(y[fin].max()) if fin.any() else 1.0
        ess = top * 1.12 + 0.05
    elif mode == "birth_death":
        y = (classes.death_c if centered else classes.death).to_numpy(dtype=float).copy()
        lo, hi = (float(y[fin].min()), float(x.max())) if fin.any() else (float(x.min()) - 1.0, float(x.max()))
        ess = lo - 0.08 * (hi - lo) - 0.05
    else:
        raise ValueError(mode)
    y[~fin] = ess
    return x, y, ess


def _diagram_hover(c: pd.DataFrame) -> list[str]:
    out = []
    for r in c.itertuples():
        pers = "∞ (essential)" if r.essential else f"{r.persistence:.3f}"
        z = "—" if r.essential or pd.isna(r.z) else f"{r.z:.1f}"
        col = "—" if pd.isna(r.col) else f"{r.col} [{r.col_status}]"
        head = f"<b>{r.peak}</b> ({r.peak_fips})" if r.dim == 0 else f"<b>H1 class</b> born at {r.peak}"
        out.append(f"{head}<br>prominence: {pers} · z: {z}<br>birth f: {r.birth:.3f} ({r.peak_rate_per100k:.1f} per 100k) [{r.peak_status}]"
                   f"<br>col: {col}<br>peak 13+ pop: {r.peak_pop13:,.0f} · expected: {r.peak_expected:.1f}"
                   + ("<br>EHE county" if r.ehe_county else "") + ("<br>EHE rural state" if r.ehe_rural_state else ""))
    return out


def diagram_figure(classes: pd.DataFrame | None, mode: str = "lifetime", centered: bool = True, selected: str | None = None,
                   message: str = "No diagram stored for this surface.", height: int = 560) -> go.Figure:
    """Traces: 0 other classes, 1 classes whose peak is an EHE county, 2 the selected class (open ring). customdata = class_id."""
    fig = go.Figure()
    fig.update_layout(height=height, margin=dict(l=50, r=10, t=10, b=45), paper_bgcolor=SURFACE, plot_bgcolor=SURFACE, uirevision="keep",
                      legend=dict(orientation="h", y=-0.14, yanchor="top", x=0, font=dict(color=INK)),      # below the axis: clear of the modebar
                      xaxis=dict(gridcolor=GRID, zeroline=False, linecolor="#c3c2b7"), yaxis=dict(gridcolor=GRID, zeroline=False, linecolor="#c3c2b7"))
    if classes is None or classes.empty:
        for name, color in (("other peaks", C_OTHER), ("EHE county peak", C_EHE), ("selected", INK)):
            fig.add_trace(go.Scatter(x=[], y=[], mode="markers", name=name, marker=dict(color=color)))
        fig.add_annotation(text=message if classes is None else "No classes pass the current filters.", showarrow=False,
                           xref="paper", yref="paper", x=0.5, y=0.5, font=dict(color=MUTED))
        return fig
    x, y, ess = diagram_xy(classes, mode, centered)
    hover = np.array(_diagram_hover(classes), dtype=object)
    symbol = np.where(classes.essential, "triangle-up" if mode == "lifetime" else "triangle-down", "circle")
    ehe = classes.ehe_county.to_numpy(dtype=bool)
    for mask, name, color in ((~ehe, "other peaks", C_OTHER), (ehe, "EHE county peak", C_EHE)):
        fig.add_trace(go.Scatter(x=x[mask], y=y[mask], mode="markers", name=name, customdata=classes.class_id.to_numpy()[mask],
                                 hovertext=hover[mask], hovertemplate="%{hovertext}<extra></extra>",
                                 marker=dict(size=9, color=color, symbol=symbol[mask], opacity=0.8, line=dict(color=SURFACE, width=1))))
    sx, sy = selected_xy(classes, mode, centered, selected)
    fig.add_trace(go.Scatter(x=sx, y=sy, mode="markers", name="selected", hoverinfo="skip",
                             marker=dict(size=18, color="rgba(0,0,0,0)", line=dict(color=INK, width=2.5))))
    cx = "centered birth, f(peak) − median f" if centered else "birth, f(peak)"
    if mode == "lifetime":
        fig.update_xaxes(title_text=cx)
        fig.update_yaxes(title_text="persistence = prominence (log points)", rangemode="tozero")
    else:
        lo, hi = float(min(x.min(), y.min())), float(max(x.max(), y.max()))
        fig.add_shape(type="line", x0=lo, y0=lo, x1=hi, y1=hi, line=dict(color=MUTED, width=1, dash="dot"))
        fig.update_xaxes(title_text=cx)
        fig.update_yaxes(title_text="death, f(col)" + (" − median f" if centered else "") + "  (superlevel: below the diagonal)")
    if classes.essential.any():
        fig.add_hline(y=ess, line=dict(color=MUTED, width=1, dash="dot"), annotation_text="essential (∞)", annotation_font_color=MUTED,
                      annotation_position="top left" if mode == "lifetime" else "bottom left")
    return fig


def selected_xy(classes: pd.DataFrame | None, mode: str, centered: bool, selected: str | None) -> tuple[list, list]:
    if classes is None or classes.empty or selected is None or selected not in set(classes.class_id):
        return [], []
    x, y, _ = diagram_xy(classes, mode, centered)
    i = int(np.flatnonzero(classes.class_id.to_numpy() == selected)[0])
    return [float(x[i])], [float(y[i])]


# ---- data & noise --------------------------------------------------------------------------------------------------
def status_by_year(noise: pd.DataFrame, year: int | None = None, height: int = 300) -> go.Figure:
    """Stacked bars: number of units in each observation status per year (one axis; the selected year is marked)."""
    fig = go.Figure()
    for s in STATUS_ORDER:
        fig.add_trace(go.Bar(x=noise.year, y=noise[s], name=STATUS_LABEL[s], marker=dict(color=STATUS_COLOR[s], line=dict(color=SURFACE, width=1)),
                             hovertemplate="%{x}: %{y:,} units<extra>" + STATUS_LABEL[s] + "</extra>"))
    fig.update_layout(barmode="stack", height=height, margin=dict(l=50, r=10, t=10, b=40), paper_bgcolor=SURFACE, plot_bgcolor=SURFACE,
                      legend=dict(orientation="h", y=1.0, yanchor="bottom", x=0), bargap=0.15,
                      xaxis=dict(title_text="year (last year of the window)", dtick=1, linecolor="#c3c2b7"),
                      yaxis=dict(title_text="units", gridcolor=GRID))
    if year is not None and year in set(noise.year):
        fig.add_vline(x=year, line=dict(color=INK, width=1, dash="dot"))
    return fig


# ---- vineyard --------------------------------------------------------------------------------------------------------
EVENT_STYLE = {"peak_shift": ("diamond", "#6250d6", "peak moved to a nearby county"), "col_switch": ("circle-open", INK, "col switched"),
               "parent_switch": ("square-open", "#008300", "merges into a different peak"), "birth": ("triangle-up", "#1baf7a", "birth"),
               "death": ("x", "#e34948", "death (year after the last)")}


def vineyard_figure(v: pd.DataFrame | None, selected: str | None = None, year: int | None = None, covid_years=(), window: int = 1,
                    message: str = "No vineyard is stored for this surface.", height: int = 560) -> go.Figure:
    """Prominence against year for the given vines (rows of the `vineyards` table, already filtered to the vines to draw).
    Traces: 0 other vines, 1 EHE-county-peak vines (lines with None breaks, customdata = vine_id), then one marker trace per
    event type in EVENT_STYLE order, then the selected vine. Essential years (prominence = infinity) are drawn on a dotted line
    above the rest; a death is marked at y = 0 in the year after the vine's last year."""
    fig = go.Figure()
    fig.update_layout(height=height, margin=dict(l=55, r=10, t=10, b=45), paper_bgcolor=SURFACE, plot_bgcolor=SURFACE, uirevision="keep",
                      legend=dict(orientation="h", y=-0.14, yanchor="top", x=0, font=dict(color=INK)), hovermode="closest",
                      xaxis=dict(title_text="year (last year of the window)", dtick=1, gridcolor=GRID, zeroline=False, linecolor="#c3c2b7"),
                      yaxis=dict(title_text="prominence (log points)", gridcolor=GRID, zeroline=False, linecolor="#c3c2b7", rangemode="tozero"))
    names = ["other peaks", "EHE county peak"] + [EVENT_STYLE[e][2] for e in EVENT_STYLE] + ["selected vine"]
    if v is None or v.empty:
        for nme in names:
            fig.add_trace(go.Scatter(x=[], y=[], name=nme, mode="markers"))
        fig.add_annotation(text=message if v is None else "No vines pass the current filters.", showarrow=False, xref="paper", yref="paper",
                           x=0.5, y=0.5, font=dict(color=MUTED))
        return fig
    v = v.sort_values(["vine_id", "year"]).reset_index(drop=True)
    finite = v.present & ~v.essential
    ess = (float(v.persistence[finite].max()) if finite.any() else 1.0) * 1.08 + 0.05
    v["y"] = np.where(~v.present, 0.0, np.where(v.essential, ess, v.persistence.where(finite, 0.0)))
    pers = np.where(~v.present, "—", np.where(v.essential, "∞ (essential)", v.persistence.round(3).astype(str)))
    v["hover"] = ("<b>" + v.peak.fillna(v.class_id).astype(str) + "</b> · " + v.year.astype(str) + "<br>prominence: " + pers + "<br>col: "
                  + v.col.fillna("—").astype(str) + " [" + v.col_status.fillna("—").astype(str) + "]<br>merges into: " + v.parent.fillna("—").astype(str)
                  + "<br>event: " + v.event.astype(str))

    def lines(d: pd.DataFrame):
        xs, ys, cd, hv = [], [], [], []
        for vid, g in d[d.present].groupby("vine_id", sort=False):
            xs += g.year.tolist() + [None]
            ys += g.y.tolist() + [None]
            cd += [vid] * len(g) + [None]
            hv += g.hover.tolist() + [None]
        return xs, ys, cd, hv

    ehe_vines = set(v.vine_id[v.ehe_county.astype(bool) & v.present])
    is_ehe = v.vine_id.isin(ehe_vines)
    for mask, nme, color in ((~is_ehe, names[0], C_OTHER), (is_ehe, names[1], C_EHE)):
        xs, ys, cd, hv = lines(v[mask])
        fig.add_trace(go.Scatter(x=xs, y=ys, customdata=cd, hovertext=hv, hovertemplate="%{hovertext}<extra></extra>", mode="lines+markers",
                                 name=nme, line=dict(color=color, width=1.2), marker=dict(size=4, color=color), opacity=0.55, connectgaps=False))
    for ev, (symbol, color, nme) in EVENT_STYLE.items():
        d = v[v.event == ev]
        fig.add_trace(go.Scatter(x=d.year.tolist(), y=d.y.tolist(), customdata=d.vine_id.tolist(), hovertext=d.hover.tolist(),
                                 hovertemplate="%{hovertext}<extra></extra>", mode="markers", name=nme,
                                 marker=dict(symbol=symbol, size=9, color=color, line=dict(color=color, width=1.5))))
    sx, sy = vine_xy(fig, selected)
    fig.add_trace(go.Scatter(x=sx, y=sy, mode="lines", name=names[-1], line=dict(color=INK, width=3.5), hoverinfo="skip"))
    lo, hi = int(v.year.min()), int(v.year.max())
    for cy in covid_years:                                            # every surface whose window contains a regime year
        if lo <= cy + window - 1 and cy <= hi:
            fig.add_vrect(x0=cy - 0.5, x1=cy + window - 0.5, fillcolor="#eda100", opacity=0.12, line_width=0, layer="below")
    if year is not None and lo <= year <= hi:
        fig.add_vline(x=year, line=dict(color=INK, width=1, dash="dot"))
    if bool((v.essential & v.present).any()):
        fig.add_hline(y=ess, line=dict(color=MUTED, width=1, dash="dot"), annotation_text="essential (∞)", annotation_font_color=MUTED,
                      annotation_position="top left")
    return fig


def vine_xy(fig, vine_id: str | None) -> tuple[list, list]:
    """The drawn (year, y) points of one vine, read back from the two line traces of a vineyard figure (or widget)."""
    xs, ys = [], []
    if vine_id is not None:
        for t in (0, 1):
            tr = fig.data[t]
            for x, y, c in zip(tr.x if tr.x is not None else [], tr.y if tr.y is not None else [], tr.customdata if tr.customdata is not None else []):
                if c == vine_id:
                    xs.append(x)
                    ys.append(y)
    return xs, ys


# ---- event study -----------------------------------------------------------------------------------------------------
ES_COLORS = [INK, "#2a78d6", "#eb6834"]


def event_study_figure(coefs: pd.DataFrame | None, specs: list[str], ref_year: int = 2019, start_year: int = 2020, covid_years=(2020,),
                       message: str = "The event study has not been run for this choice.", height: int = 520) -> go.Figure:
    """Coefficients beta_k with 95% intervals against calendar year, one trace per specification (at most three, dodged
    sideways so the intervals do not overlap). The reference year is drawn as an open point at exactly 0; dropped regime
    years are shaded; a vertical line marks the first post year.
    # R: fixest::iplot(list(m1, m2, m3)), with year on the axis instead of event time."""
    fig = go.Figure()
    fig.update_layout(height=height, margin=dict(l=60, r=10, t=10, b=45), paper_bgcolor=SURFACE, plot_bgcolor=SURFACE, hovermode="closest",
                      legend=dict(orientation="h", y=-0.16, yanchor="top", x=0, font=dict(color=INK)),
                      xaxis=dict(title_text="year", dtick=1, gridcolor=GRID, zeroline=False, linecolor="#c3c2b7"),
                      yaxis=dict(title_text="coefficient on treated × year (log points)", gridcolor=GRID, zeroline=True, zerolinecolor=INK,
                                 zerolinewidth=1, linecolor="#c3c2b7"))
    if coefs is None or coefs.empty:
        fig.add_annotation(text=message, showarrow=False, xref="paper", yref="paper", x=0.5, y=0.5, font=dict(color=MUTED))
        return fig
    specs = [s for s in specs if s in set(coefs.spec)][:3]
    offs = np.linspace(-0.18, 0.18, len(specs)) if len(specs) > 1 else [0.0]
    for sp, off, color in zip(specs, offs, ES_COLORS):
        c = coefs[coefs.spec == sp].sort_values("year")
        hover = [f"<b>{lab}</b> · {y} (k = {k:+d})<br>β = {b:.3f} (se {se:.3f})<br>95% CI [{lo:.3f}, {hi:.3f}] · p = {p:.3f}<br>treated pairs: {n}"
                 for lab, y, k, b, se, lo, hi, p, n in zip(c.label, c.year, c.event_time, c.estimate, c.se, c.ci_lo, c.ci_hi, c.p_value, c.n_treated_pairs)]
        fig.add_trace(go.Scatter(x=(c.year + off).tolist(), y=c.estimate.tolist(), mode="markers", name=str(c.label.iloc[0]), hovertext=hover,
                                 hovertemplate="%{hovertext}<extra></extra>", marker=dict(size=7, color=color),
                                 error_y=dict(type="data", symmetric=False, array=(c.ci_hi - c.estimate).tolist(),
                                              arrayminus=(c.estimate - c.ci_lo).tolist(), color=color, thickness=1.2, width=3)))
    fig.add_trace(go.Scatter(x=[ref_year], y=[0.0], mode="markers", name=f"reference year ({ref_year}) = 0", hoverinfo="skip",
                             marker=dict(size=10, symbol="circle-open", color=INK, line=dict(width=2))))
    for cy in covid_years:
        fig.add_vrect(x0=cy - 0.5, x1=cy + 0.5, fillcolor="#eda100", opacity=0.14, line_width=0, layer="below")
    fig.add_vline(x=start_year - 0.5, line=dict(color=INK, width=1, dash="dot"))
    return fig


# ---- distances -------------------------------------------------------------------------------------------------------
def distance_heatmap(m: pd.DataFrame | None, title: str = "distance", message: str = "No distances stored for this surface.", height: int = 480) -> go.Figure:
    """Year x year heat map of a symmetric distance matrix (one hue, light = close)."""
    fig = go.Figure()
    fig.update_layout(height=height, margin=dict(l=50, r=10, t=10, b=45), paper_bgcolor=SURFACE, plot_bgcolor=SURFACE)
    if m is None or m.empty:
        fig.add_annotation(text=message, showarrow=False, xref="paper", yref="paper", x=0.5, y=0.5, font=dict(color=MUTED))
        return fig
    fig.add_trace(go.Heatmap(z=m.to_numpy(), x=list(m.columns), y=list(m.index), colorscale=_scale(SEQ), xgap=1, ygap=1,
                             colorbar=dict(thickness=12, title=dict(text=title)),
                             hovertemplate="%{y} vs %{x}: %{z:.3f}<extra></extra>"))
    fig.update_xaxes(dtick=1, side="bottom")
    fig.update_yaxes(dtick=1, autorange="reversed", scaleanchor="x")
    return fig


def consecutive_figure(d: pd.DataFrame | None, dim: int, metric: str, floor: float | None = None, covid_years=(), window: int = 1,
                       height: int = 480) -> go.Figure:
    """Distance from each year's diagram to the previous year's, with the bootstrap noise floor as a reference line."""
    fig = go.Figure()
    fig.update_layout(height=height, margin=dict(l=55, r=10, t=10, b=45), paper_bgcolor=SURFACE, plot_bgcolor=SURFACE, showlegend=False,
                      xaxis=dict(title_text="year (distance to the year before)", dtick=1, linecolor="#c3c2b7"),
                      yaxis=dict(title_text="distance (log points)", gridcolor=GRID, rangemode="tozero"))
    if d is None or d.empty:
        return fig
    x = d[(d.dim == dim) & (d.metric == metric) & (d.b - d.a == 1)].sort_values("b")
    fig.add_trace(go.Bar(x=x.b.tolist(), y=x.value.tolist(), marker=dict(color=C_OTHER), hovertemplate="%{x}: %{y:.3f}<extra></extra>"))
    for cy in covid_years:                                           # steps into and out of any window containing a regime year
        fig.add_vrect(x0=cy - 0.5, x1=cy + window + 0.5, fillcolor="#eda100", opacity=0.12, line_width=0, layer="below")
    if floor is not None:
        fig.add_hline(y=floor, line=dict(color=C_SELECT, width=1.5, dash="dash"), annotation_text=f"count-noise floor {floor:.2f}",
                      annotation_font_color=C_SELECT, annotation_position="top left")
    return fig


# ---- merge tree ------------------------------------------------------------------------------------------------------
def merge_tree_figure(layout: pd.DataFrame | None, selected: str | None = None, message: str = "No merge tree stored for this surface.",
                      height: int = 560) -> go.Figure:
    """Merge tree of the superlevel filtration, drawn like a dendrogram hanging from the peaks. Each class is a vertical bar
    from its birth f(peak) DOWN to the level where it merges (its death, f(col)); a horizontal link at that level joins it to
    the bar of the peak it merges into. The root (the essential class) runs to the bottom of the plot.
    Traces: 0 the bars and links, 1 other peaks, 2 EHE county peaks (customdata = class_id), 3 the selected class."""
    fig = go.Figure()
    fig.update_layout(height=height, margin=dict(l=55, r=10, t=10, b=30), paper_bgcolor=SURFACE, plot_bgcolor=SURFACE,
                      legend=dict(orientation="h", y=-0.06, yanchor="top", x=0), hovermode="closest",
                      xaxis=dict(visible=False), yaxis=dict(title_text="f = log smoothed rate per 100,000", gridcolor=GRID, zeroline=False))
    if layout is None or layout.empty:
        for nme in ("tree", "other peaks", "EHE county peak", "selected"):
            fig.add_trace(go.Scatter(x=[], y=[], name=nme))
        fig.add_annotation(text=message if layout is None else "No classes pass the current filters.", showarrow=False, xref="paper",
                           yref="paper", x=0.5, y=0.5, font=dict(color=MUTED))
        return fig
    L = layout
    finite = L.death[np.isfinite(L.death)]
    floor = (float(finite.min()) if len(finite) else float(L.birth.min())) - 0.25
    bottom = np.where(np.isfinite(L.death), L.death, floor)
    xpos = dict(zip(L.peak_fips, L.x))
    xs, ys = [], []
    for x, b, d, par in zip(L.x, L.birth, bottom, L.shown_parent):
        xs += [x, x, None]
        ys += [b, d, None]
        if isinstance(par, str) and par in xpos:
            xs += [x, xpos[par], None]
            ys += [d, d, None]
    fig.add_trace(go.Scatter(x=xs, y=ys, mode="lines", line=dict(color=MUTED, width=1.3), hoverinfo="skip", name="tree"))
    hover = np.array([f"<b>{p}</b><br>born at f = {b:.3f}<br>" + ("essential: never merges" if e else f"merges at f = {d:.3f} (col {c}) into {q}<br>prominence {pe:.3f}")
                      for p, b, e, d, c, q, pe in zip(L.peak, L.birth, L.essential, L.death, L.col.fillna("—"), L.parent_name.fillna("—"), L.persistence)], dtype=object)
    ehe = L.ehe_county.to_numpy(dtype=bool)
    for mask, nme, color in ((~ehe, "other peaks", C_OTHER), (ehe, "EHE county peak", C_EHE)):
        fig.add_trace(go.Scatter(x=L.x[mask].tolist(), y=L.birth[mask].tolist(), mode="markers", name=nme, customdata=L.class_id[mask].tolist(),
                                 hovertext=hover[mask].tolist(), hovertemplate="%{hovertext}<extra></extra>", marker=dict(size=9, color=color)))
    s = L[L.class_id == selected] if selected is not None else L.iloc[:0]
    fig.add_trace(go.Scatter(x=s.x.tolist(), y=s.birth.tolist(), mode="markers", name="selected", hoverinfo="skip",
                             marker=dict(size=18, color="rgba(0,0,0,0)", line=dict(color=INK, width=2.5))))
    return fig

