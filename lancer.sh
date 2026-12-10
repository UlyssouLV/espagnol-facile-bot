#!/usr/bin/env bash
# Lance ef-bot (Mac / Linux) : ./lancer.sh   ou   ./lancer.sh --dry-run
set -euo pipefail
cd "$(dirname "$0")"
if [ ! -x .venv/bin/ef-bot ]; then
  echo "Première utilisation : installation…"
  ./installer.sh
fi
exec .venv/bin/ef-bot "$@"
