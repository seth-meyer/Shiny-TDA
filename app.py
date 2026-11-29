"""Deployment entry point (Posit Connect Cloud's primary file). The app itself is app/tda-app.py; its hyphenated name
cannot be imported as a module, so it is loaded by path here. Local runs keep using `uv run shiny run app/tda-app.py`.
Data comes from the local Data/ folder or, with DATA_MODE=remote, from the pinned data release (docs/DEPLOYMENT.md).

# R: the equivalent is an app.R that does source("app/tda-app.R") and returns the shinyApp() object.
"""
from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

_PATH = Path(__file__).resolve().parent / "app" / "tda-app.py"
_spec = importlib.util.spec_from_file_location("tda_app", _PATH)
_module = importlib.util.module_from_spec(_spec)
sys.modules["tda_app"] = _module
_spec.loader.exec_module(_module)

app = _module.app
