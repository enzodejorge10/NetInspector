#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
if [[ ! -x .venv/bin/python ]]; then echo "Ejecuta ./setup.sh primero" >&2; exit 1; fi
if ! .venv/bin/python -c 'import psutil, dns, PySide6' >/dev/null 2>&1; then
  echo "Faltan dependencias de NetInspector. Ejecuta ./setup.sh con conexión a Internet." >&2
  exit 1
fi
export PYTHONPATH="$PWD/src${PYTHONPATH:+:$PYTHONPATH}"
exec .venv/bin/python -m netinspector.main "$@"
