#!/usr/bin/env bash
# PermitPier setup: install the tool itself, then exit. It never starts a server
# and never prompts - PermitPier is a local CLI, not a service.
set -euo pipefail
cd "$(dirname "$0")"

PYTHON="${PYTHON:-python3}"

echo "==> upgrading pip, setuptools and wheel"
"$PYTHON" -m pip install --upgrade pip setuptools wheel

echo "==> installing permitpier (no runtime dependencies)"
"$PYTHON" -m pip install --no-build-isolation -e .

echo "==> verifying the module imports"
"$PYTHON" -c "import permitpier; print('permitpier', permitpier.__version__, 'OK')"

echo
echo "Setup complete. Nothing is running."
echo "  run it   : permitpier --help        (or: python3 permitpier.py --help)"
echo "  demo     : bash demo.sh"
echo "  tests    : python3 -m pip install -r requirements-dev.txt && python3 -m pytest"
