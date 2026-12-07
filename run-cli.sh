#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
if [[ ! -x .venv/bin/python ]]; then echo "Ejecuta ./setup.sh primero" >&2; exit 1; fi
if ! .venv/bin/python -c 'import psutil, dns' >/dev/null 2>&1; then
  echo "Faltan dependencias (psutil/dnspython). Ejecuta ./setup.sh con conexión a Internet." >&2
  exit 1
fi
export PYTHONPATH="$PWD/src${PYTHONPATH:+:$PYTHONPATH}"
if [[ $# -eq 0 ]]; then set -- --interfaces; fi
exec .venv/bin/python -m netinspector.cli.commands "$@"
