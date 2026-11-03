#!/bin/bash
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
export PYTHONPYCACHEPREFIX="${RDR2_BUILD_CACHE_ROOT:-$ROOT/.cache}/python"
exec python3 "$ROOT/packaging/build-main.py" "$@"
