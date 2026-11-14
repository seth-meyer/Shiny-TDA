"""Methods: docs/METHODS.md rendered in the app. Formulas are typeset by MathJax when the browser can reach its CDN;
without a connection they are shown as TeX source, which is still readable.

# R: shiny::includeMarkdown("docs/METHODS.md") + withMathJax().
"""
from __future__ import annotations

import html
import re
from pathlib import Path

from shiny import ui

DOC = Path(__file__).resolve().parents[2] / "docs" / "METHODS.md"
_MATH = re.compile(r"\$\$(.+?)\$\$|\$(.+?)\$", re.S)


def protect_math(text: str) -> tuple[str, list[str]]:
    """Replace every $...$ / $$...$$ by a placeholder so the markdown renderer cannot touch underscores, stars or
    backslashes inside formulas. Returns the text and the HTML to put back."""
    out: list[str] = []

    def keep(m: re.Match) -> str:
        display = m.group(1) is not None
        tex = html.escape(m.group(1) if display else m.group(2))
        out.append(f'<span class="math">\\[{tex}\\]</span>' if display else f'<span class="math">\\({tex}\\)</span>')
        return f"MATHPLACEHOLDER{len(out) - 1}X"

    return _MATH.sub(keep, text), out


def render(text: str) -> str:
    body, maths = protect_math(text)
    page = str(ui.markdown(body))
    for i, m in enumerate(maths):
        page = page.replace(f"MATHPLACEHOLDER{i}X", m)
    return page


def panel_ui():
    if not DOC.exists():
        return ui.card(ui.card_header("Methods"), ui.p("docs/METHODS.md was not found."))
    return ui.TagList(
        ui.head_content(ui.tags.script(src="https://cdn.jsdelivr.net/npm/mathjax@3/es5/tex-mml-chtml.js", **{"async": ""})),
        ui.div(ui.HTML(render(DOC.read_text(encoding="utf-8"))), class_="px-3", style="max-width: 62rem;"),
    )
