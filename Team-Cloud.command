#!/bin/bash
set -eu
cd "$(dirname "$0")/ops"
py="$HOME/.agentos/venv/bin/python"
if [[ ! -x "$py" ]]; then py=/usr/bin/python3; fi
exec "$py" -m team_portal.mac "${1:-setup}"
