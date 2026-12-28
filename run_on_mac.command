#!/bin/bash
# Double-click to run the tests and backtest. Everything is installed inside this folder.
set -e
cd "$(dirname "$0")"
if ! python3 -c 'import sys; sys.exit(sys.version_info < (3, 10))' 2>/dev/null; then
  echo "This needs Python 3.10 or newer: https://www.python.org/downloads/"
  read -r -p "Press Return to close."
  exit 1
fi
[ -d .venv ] || python3 -m venv .venv
.venv/bin/pip install --quiet --upgrade pip
.venv/bin/pip install --quiet -r requirements.txt
.venv/bin/python main.py test
if [ -f data/copper_price_daily.csv ]; then
  .venv/bin/python main.py daily
  .venv/bin/python main.py macro
fi
.venv/bin/python main.py charts
read -r -p "Finished. Results are in the output folder. Press Return to close."
