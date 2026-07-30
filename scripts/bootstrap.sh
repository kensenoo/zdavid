#!/usr/bin/env bash
set -euo pipefail

project_root="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
venv_path="${project_root}/.venv"

if [[ ! -x "${venv_path}/bin/python" ]]; then
  python3 -m venv "${venv_path}"
fi

"${venv_path}/bin/python" -m pip install --disable-pip-version-check -r "${project_root}/requirements-dev.txt"
"${venv_path}/bin/python" -m pytest -q
