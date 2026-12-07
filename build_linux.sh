#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
[[ -x .venv/bin/pyinstaller ]] || { echo "Instala dependencias con ./setup.sh" >&2; exit 1; }
.venv/bin/pyinstaller --clean --noconfirm NetInspector.spec
