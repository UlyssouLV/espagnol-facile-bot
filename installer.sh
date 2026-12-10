#!/usr/bin/env bash
# Installe tout ce qu'il faut pour ef-bot (Mac / Linux). À lancer une seule fois : ./installer.sh
set -euo pipefail
cd "$(dirname "$0")"

# 1. Trouver un Python 3.10 ou plus récent
PY=""
for cmd in python3 python; do
  if command -v "$cmd" >/dev/null 2>&1 && "$cmd" -c 'import sys; sys.exit(sys.version_info < (3, 10))' 2>/dev/null; then
    PY="$cmd"; break
  fi
done
if [ -z "$PY" ]; then
  echo "❌ Il faut Python 3.10 ou plus récent : https://www.python.org/downloads/"
  exit 1
fi
echo "✓ $("$PY" --version)"

# 2. Environnement isolé + bibliothèques
[ -d .venv ] || "$PY" -m venv .venv
echo "→ Installation des bibliothèques Python…"
.venv/bin/python -m pip install --quiet --upgrade pip
.venv/bin/python -m pip install --quiet -e ".[dev]"

# 3. Navigateur Chromium pour Playwright
echo "→ Installation de Chromium (peut prendre une minute)…"
if [ "$(uname)" = "Linux" ]; then
  .venv/bin/python -m playwright install --with-deps chromium
else
  .venv/bin/python -m playwright install chromium
fi

# 4. Vérification
echo "→ Vérification…"
.venv/bin/python -m pytest -q
echo
echo "✅ Installation terminée. Pour lancer : ./lancer.sh"
