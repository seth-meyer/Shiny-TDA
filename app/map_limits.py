"""Zoom and pan limits for every map in the app (DECISIONS P6-n; the same rule as the STI Forecasting app's D-39).

A map may zoom out no further than the view in which its geography just fits the map window (1:1), zoom in at most 3x
past that, and pan only within a margin of a quarter of the window around the 1:1 view. The box comes from the figure
(`layout.meta.tda_map.fit`, set in `plots.base_map`); the limits are computed in the browser from the window's real size,
because the server never knows it. A new map (another geography) opens at the 1:1 frame; until the user moves it, a
change of window size re-fits it; after that, a resize only recomputes the limits. Double-click returns to the 1:1 frame.

The maps are shinywidgets FigureWidgets, so there is no output binding to hook into: one page script finds every Plotly
graph div as it appears, and applies the limits to its MapLibre map after every draw (`plotly_afterplot`).

# R: plotly maps in R would take the same script per widget: htmlwidgets::onRender(p, "function(el) { ... }").
"""
from __future__ import annotations

from shiny import ui

import plots

MAX_ZOOM_IN = 3.0       # times the 1:1 scale
PAN_MARGIN = 0.25       # share of the window the view may move past the 1:1 frame, on each side

JS = r"""
(() => {
  "use strict";
  if (window.__tdaMapLimits) return;
  window.__tdaMapLimits = true;
  const MAX_ZOOM_IN = Math.log2(__MAX_ZOOM_IN__);   // zoom levels past 1:1
  const PAN_MARGIN = __PAN_MARGIN__;
  const FIT_PAD = __FIT_PAD__;                      // zoom levels off the exact fit (plots.FIT_PAD)
  const D2R = Math.PI / 180;
  const mercY = (lat) => Math.log(Math.tan(Math.PI / 4 + lat * D2R / 2));
  const latOf = (y) => (2 * Math.atan(Math.exp(y)) - Math.PI / 2) / D2R;

  // The 1:1 zoom for box fit = [w, e, s, n] in this map's window, its center, and the pan bounds around it.
  function viewLimits(map, fit) {
    const box = map.getContainer();
    const W = box.clientWidth, H = box.clientHeight;
    if (!W || !H) return null;
    const dx = Math.max(fit[1] - fit[0], 0.05) * D2R;
    const dy = Math.max(mercY(fit[3]) - mercY(fit[2]), 0.001);
    const zFit = Math.log2(2 * Math.PI * Math.min(W / dx, H / dy) / 512) - FIT_PAD;   // MapLibre: 512-px world at z 0
    const px = 512 * Math.pow(2, zFit) / (2 * Math.PI);                              // pixels per radian at zFit
    const cx = (fit[0] + fit[1]) / 2 * D2R, cy = (mercY(fit[2]) + mercY(fit[3])) / 2;
    const hx = (W / 2 / px) * (1 + 2 * PAN_MARGIN), hy = (H / 2 / px) * (1 + 2 * PAN_MARGIN);
    return {zFit: zFit, center: [cx / D2R, latOf(cy)],
            bounds: [[Math.max((cx - hx) / D2R, -180), Math.max(latOf(cy - hy), -85)],
                     [Math.min((cx + hx) / D2R, 180), Math.min(latOf(cy + hy), 85)]]};
  }

  function applyLimits(sub, reframe) {
    const map = sub.map;
    const lim = viewLimits(map, map.__tdaSpec.fit);
    if (!lim) return;
    const c = {lon: lim.center[0], lat: lim.center[1]};
    map.setMaxBounds(null);
    map.setMinZoom(-2);
    map.setMaxZoom(24);
    if (reframe) {
      map.jumpTo({center: lim.center, zoom: lim.zFit});
      // plotly's own record of the view, so the next redraw (a year change) keeps this frame instead of the server's guess
      const opts = sub.gd && sub.gd._fullLayout && sub.gd._fullLayout[sub.id];
      if (opts) {
        opts.center = Object.assign({}, c);
        opts.zoom = lim.zFit;
        if (opts._input) { opts._input.center = Object.assign({}, c); opts._input.zoom = lim.zFit; }
      }
    }
    if (sub.viewInitial) { sub.viewInitial.center = Object.assign({}, c); sub.viewInitial.zoom = lim.zFit; }   // double-click
    map.setMinZoom(lim.zFit);
    map.setMaxZoom(lim.zFit + MAX_ZOOM_IN);
    map.setMaxBounds(lim.bounds);
  }

  const sizeOf = (map) => { const b = map.getContainer(); return b.clientWidth + "x" + b.clientHeight; };

  function limitView(gd) {
    const fl = gd._fullLayout;
    const spec = gd.layout && gd.layout.meta && gd.layout.meta.tda_map;
    if (!fl || !spec || !Array.isArray(spec.fit)) return;
    for (const k of Object.keys(fl)) {
      if (!/^map\d*$/.test(k) || !fl[k] || !fl[k]._subplot) continue;
      const sub = fl[k]._subplot, m = sub.map;
      if (!m || typeof m.setMaxZoom !== "function") continue;
      const rev = JSON.stringify(spec.fit);
      const fresh = m.__tdaRev !== rev;                  // a new map or another geography: open it at the 1:1 frame
      m.__tdaRev = rev;
      m.__tdaSpec = spec;
      if (fresh) { m.__tdaTouched = false; m.__tdaSize = sizeOf(m); }
      applyLimits(sub, fresh);
      if (!m.__tdaHooked) {
        m.__tdaHooked = true;
        // the user has moved the map: a drag or a key (movestart carries the DOM event), or the wheel (it does not)
        m.on("movestart", (e) => { if (e && e.originalEvent) m.__tdaTouched = true; });
        m.on("wheel", () => { m.__tdaTouched = true; });
        m.on("dblclick", () => { m.__tdaTouched = false; });      // plotly's double-click is back to the 1:1 frame
        // plotly calls map.resize() on every redraw; only a real change of window size re-fits an untouched map
        m.on("resize", () => {
          const sz = sizeOf(m), changed = sz !== m.__tdaSize;
          m.__tdaSize = sz;
          applyLimits(sub, changed && !m.__tdaTouched);
        });
      }
    }
  }

  function hook(gd) {
    if (gd.__tdaHooked || typeof gd.on !== "function") return;
    gd.__tdaHooked = true;
    gd.on("plotly_afterplot", () => limitView(gd));
    limitView(gd);
  }
  let queued = false;
  function scan() {
    if (queued) return;
    queued = true;
    requestAnimationFrame(() => { queued = false; document.querySelectorAll(".js-plotly-plot").forEach(hook); });
  }
  new MutationObserver(scan).observe(document.documentElement, {childList: true, subtree: true});
  scan();
})();
""".replace("__MAX_ZOOM_IN__", repr(MAX_ZOOM_IN)).replace("__PAN_MARGIN__", repr(PAN_MARGIN)).replace("__FIT_PAD__", repr(plots.FIT_PAD))


def head():
    """The script, for the page head. # R: tags$head(tags$script(HTML(js)))"""
    return ui.head_content(ui.tags.script(ui.HTML(JS)))
