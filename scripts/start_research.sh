#!/usr/bin/env sh
set -eu
export ATLAS_RESEARCH_SNAPSHOT=1
exec python -m streamlit run app.py --server.address 0.0.0.0 --server.port "${PORT:-8501}" --server.headless true
