#!/usr/bin/env bash
# Start TalentLens on macOS or Linux.
#   macOS: double-click this file (the first time: right-click -> Open).
#   Linux: run  bash start_mac_linux.command
# The first start creates a private Python environment in the .venv folder and
# installs what the app needs; this takes a few minutes. Later starts are quick.
set -euo pipefail
cd "$(dirname "$0")"

PY=""
for candidate in python3 python; do
    if command -v "$candidate" >/dev/null 2>&1 \
        && "$candidate" -c 'import sys; sys.exit(sys.version_info < (3, 10))' 2>/dev/null; then
        PY="$candidate"
        break
    fi
done
if [ -z "$PY" ]; then
    echo "TalentLens needs Python 3.10 or newer: https://www.python.org/downloads/"
    echo "Install it, then start this file again."
    read -r -p "Press Enter to close." _ || true
    exit 1
fi

if [ ! -x .venv/bin/python ]; then
    echo "Creating the Python environment (first start only)..."
    "$PY" -m venv .venv
fi
if ! cmp -s requirements.txt .venv/requirements.installed; then
    echo "Installing what the app needs (first start only, a few minutes)..."
    .venv/bin/python -m pip install --disable-pip-version-check -q --upgrade pip
    .venv/bin/python -m pip install --disable-pip-version-check -r requirements.txt
    cp requirements.txt .venv/requirements.installed
fi

echo
echo "TalentLens is starting at http://localhost:8501"
echo "Keep this window open while you use it. To stop: close it or press Ctrl+C."
echo
exec .venv/bin/python -m streamlit run app.py "$@"
