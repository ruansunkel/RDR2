#!/bin/bash
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
export PYTHONPYCACHEPREFIX="$ROOT/.cache/setup/python"
exec python3 "$ROOT/packaging/setup.py" "$@"
