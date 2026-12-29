#!/bin/bash
set -eu
if (( $# > 1 )); then echo "Usage: Team-Cloud.command [setup, check, documents, backup, bot, local, status, pause]" >&2; exit 2; fi
cd "$(dirname "$0")/ops"
py="$HOME/.agentos/venv/bin/python"
if [[ ! -x "$py" ]]; then py=/usr/bin/python3; fi
exec "$py" -m team_portal.mac "${1:-setup}"
