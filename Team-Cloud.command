#!/bin/bash
set -eu
if (( $# > 1 )); then echo "Usage: Team-Cloud.command [setup, check, documents, backup, bot, local, status, pause]" >&2; exit 2; fi
cd "$(dirname "$0")/ops"
py="$HOME/.agentos/venv/bin/python"
if [[ ! -x "$py" ]]; then py=/usr/bin/python3; fi
action="${1:-setup}"
if [[ "$action" == setup && -t 0 && -t 1 ]]; then
    /usr/bin/python3 -I -B "$PWD/mac_runtime.py" setup
fi
if [[ "$action" == check ]]; then export AGENTOS_CHECK_WRAPPER=1; fi
status=0
"$py" -B -m team_portal.mac "$action" || status=$?
# Ordinary-only checks already verified the sync task. Skip unrelated runtime checks.
if [[ "$action" == check && ( $status == 10 || $status == 13 ) ]]; then
    exit "$((status - 10))"
fi
if [[ "$action" == check && ( $status == 0 || $status == 3 ) ]]; then
    /usr/bin/python3 -I -B "$PWD/mac_runtime.py" check || { echo 'CHECK INCOMPLETE'; exit 2; }
    if [[ $status == 3 ]]; then
        echo 'WAITING FIRST SYNC  设置已完成。请保持联网，约 10 分钟后再检查，无需重复接入。'
    else
        echo 'CHECK OK'
    fi
fi
exit "$status"
