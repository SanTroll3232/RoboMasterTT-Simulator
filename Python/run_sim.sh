#!/usr/bin/env bash
set -e
cd "$(dirname "$0")"
export PYTHONPATH="$(pwd)/simulated:$(pwd)/common:$(pwd):${PYTHONPATH:-}"
export TT_MODE=sim
python "${1:-examples/basic_flight.py}"
