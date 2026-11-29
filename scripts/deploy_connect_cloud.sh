#!/bin/bash
# Deploy (or redeploy) Shiny-TDA to Posit Connect Cloud with rsconnect-python (docs/DEPLOYMENT.md, G-5).
#   One-time setup:  uv tool install rsconnect-python
#                    rsconnect add --connect-cloud --account seth-meyer --name connect-cloud   (browser sign-in)
#   Then, from anywhere:  scripts/deploy_connect_cloud.sh
# Redeploys update the same content (the record is in rsconnect-python/, git-ignored; content id in DEPLOYMENT.md).
# The bundle is the code only: Data/, reports/, tests/, Guides/ and build outputs are excluded; the app reads the public
# release. Python 3.12 comes from .python-version. No credential is in this file: rsconnect uses the saved login.
# R: rsconnect::deployApp() is the R counterpart (not used here).
set -euo pipefail
cd "$(dirname "$0")/.."
rsconnect deploy shiny . --name connect-cloud --entrypoint shiny-tda-app:app --title "Shiny-TDA" \
  -E DATA_MODE=remote -E DATA_BASE_URL="${DATA_BASE_URL:-https://pub-d10927e51f394326bd9e45b781816306.r2.dev}" \
  -x 'Data/**' -x 'Data' -x 'data/**' -x 'data' -x 'reports/**' -x 'reports' -x 'dist/**' -x 'dist' \
  -x 'tests/**' -x 'tests' -x '.pytest_cache/**' -x '.hypothesis/**' -x 'Guides/**' -x 'Claude outputs/**' -x '*.pdf'
