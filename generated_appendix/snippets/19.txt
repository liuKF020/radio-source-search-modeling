#!/usr/bin/env bash
set -euo pipefail
submission_root="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
submission_python="${PYTHON_BIN:-python3}"
export PYTHONPATH="$submission_root/solvers${PYTHONPATH:+:$PYTHONPATH}"
exec "$submission_python" -m radio_search --problem 4 --robot-id "${1:?请提供参赛队号}" "${@:2}"
