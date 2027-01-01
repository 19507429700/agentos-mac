#!/bin/bash
set -eu
seed=$(cd "$(dirname "$0")" && pwd -P)
cd "$seed"

stop_update() {
    printf '%s\n' "$1" >&2
    exit 1
}

pin=''
source_url='https://github.com/19507429700/agentos-mac.git'
[[ $# -le 1 ]] || stop_update 'Usage: Team-Update.command [bootstrap]'
case "${1:-}" in
    '') bootstrap=0 ;;
    bootstrap)
        bootstrap=1
        install="${AGENTOS_INSTALL_DIR:-$HOME/AgentOS}"
        [[ "$install" == /* ]] || stop_update '请指定原安装目录的完整路径。'
        [[ -d "$install/.git" && -f "$install/ops/collect_feishu.py" && ! -L "$install" ]] ||
            stop_update '未找到可补齐的原 Git 安装，请保留原目录。'
        origin=$(git config --local --get remote.origin.url)
        if [[ "$origin" != "$source_url" ]]; then
            pin=${AGENTOS_UPDATE_COMMIT:-}
            [[ "$pin" =~ ^[a-f0-9]{40}$ && "$origin" == /* && "$origin" == "${AGENTOS_UPDATE_BUNDLE:-}" &&
               -f "$origin" && ! -L "$origin" ]] || stop_update '更新来源与 Mac 原仓库不符。'
        fi
        expected=$(git rev-parse --verify 'refs/remotes/origin/main^{commit}')
        [[ "$expected" =~ ^[a-f0-9]{40}$ && "$(git rev-parse --verify 'HEAD^{commit}')" == "$expected" ]] ||
            stop_update '临时副本不是原仓库 main。'
        git diff --quiet HEAD -- Team-Cloud.command Team-Update.command ||
            stop_update '临时更新入口已改变，请重新获取。'
        cd "$install"
        [[ "$(pwd -P)" != "$seed" ]] || stop_update '不要在原安装目录内运行 bootstrap。'
        ;;
    *) stop_update 'Usage: Team-Update.command [bootstrap]' ;;
esac

# Let Git match paths. Never split filenames on spaces or decode quoted Chinese names.
exclude_notes=(
    ':(top,glob,exclude)spaces/me/kb/**/.gitkeep'
    ':(top,glob,exclude)spaces/me/kb/**/?*.[mM][dD]'
    ':(top,glob,exclude)spaces/me/kb/**/?*.[tT][xX][tT]'
    ':(top,glob,exclude)spaces/me/kb/**/?*.[cC][sS][vV]'
    ':(top,glob,exclude)spaces/me/kb/**/?*.[jJ][sS][oO][nN]'
    ':(top,glob,exclude)spaces/me/kb/**/?*.[pP][dD][fF]'
    ':(top,glob,exclude)spaces/me/kb/**/?*.[dD][oO][cC]'
    ':(top,glob,exclude)spaces/me/kb/**/?*.[dD][oO][cC][xX]'
    ':(top,glob,exclude)spaces/me/kb/**/?*.[xX][lL][sS]'
    ':(top,glob,exclude)spaces/me/kb/**/?*.[xX][lL][sS][xX]'
    ':(top,glob,exclude)spaces/me/kb/**/?*.[pP][pP][tT]'
    ':(top,glob,exclude)spaces/me/kb/**/?*.[pP][pP][tT][xX]'
    ':(top,glob,exclude)spaces/me/kb/**/?*.[pP][nN][gG]'
    ':(top,glob,exclude)spaces/me/kb/**/?*.[jJ][pP][gG]'
    ':(top,glob,exclude)spaces/me/kb/**/?*.[jJ][pP][eE][gG]'
    ':(top,glob,exclude)spaces/me/kb/**/?*.[gG][iI][fF]'
    ':(top,glob,exclude)spaces/me/kb/**/?*.[wW][eE][bB][pP]'
    ':(top,glob,exclude)spaces/me/kb/**/?*.[sS][vV][gG]'
)
check_notes_only() {
    local changes line other
    git diff --quiet --no-renames --no-ext-diff --ignore-submodules=none "$@" -- . "${exclude_notes[@]}" ||
        stop_update '发现知识库白名单以外的改动或无法核对差异，已停止更新。'
    if (( $# == 0 )); then
        other=$(git ls-files --others --exclude-standard -- spaces/me/kb "${exclude_notes[@]}")
        [[ -z "$other" ]] || stop_update '知识库有未跟踪的非白名单文件，请先核对。'
        (set -o pipefail
         git ls-files --others --exclude-standard -z -- spaces/me/kb |
             while IFS= read -r -d '' line; do
                 [[ -f "$line" && ! -L "$line" && ! -x "$line" ]] || exit 1
             done) || stop_update '知识库有未跟踪的目录、链接或可执行文件，请先核对。'
    fi
    # Allow only regular files and deletions, including in private backup commits.
    changes=$(git diff --raw --no-renames --no-ext-diff --ignore-submodules=none "$@" -- spaces/me/kb)
    while IFS= read -r line; do
        case "$line" in
            ''|':100644 100644 '*|':000000 100644 '*|':100644 000000 '*) ;;
            *) stop_update '知识库中有链接、执行权限或文件类型变化，请先核对。' ;;
        esac
    done <<< "$changes"
}

check_worktree() {
    local marker path
    for marker in MERGE_HEAD MERGE_AUTOSTASH rebase-merge rebase-apply REBASE_HEAD CHERRY_PICK_HEAD REVERT_HEAD sequencer; do
        path=$(git rev-parse --git-path "$marker")
        [[ ! -e "$path" ]] || stop_update '还有未完成的 Git 操作，请处理后再更新。'
    done
    git diff --cached --quiet --no-ext-diff --ignore-submodules=none HEAD -- ||
        stop_update '发现已暂存的改动或合并冲突，请先核对。'
    check_notes_only
}

[[ -e .git ]] || stop_update '未找到本机 Git 安装目录。'
head=$(git rev-parse --verify 'HEAD^{commit}')
check_worktree
if (( bootstrap )); then
    git fetch --no-tags --no-recurse-submodules "$seed" refs/heads/main
elif [[ -n "${AGENTOS_UPDATE_BUNDLE:-}" ]]; then
    pin=${AGENTOS_UPDATE_COMMIT:-}
    [[ $pin =~ ^[a-f0-9]{40}$ && "$AGENTOS_UPDATE_BUNDLE" == /* && -f "$AGENTOS_UPDATE_BUNDLE" && ! -L "$AGENTOS_UPDATE_BUNDLE" ]] ||
        stop_update '请先独立确认离线数据的完整提交号和路径。'
    git bundle verify "$AGENTOS_UPDATE_BUNDLE"
    git fetch --no-tags --no-recurse-submodules "$AGENTOS_UPDATE_BUNDLE" refs/heads/main
    echo '正在使用指定的离线版本。网络恢复后请再检查最新版本。'
else
    fetched=0
    for attempt in 1 2 3; do
        echo "从 GitHub 获取团队更新，第 $attempt 次。"
        if git -c http.version=HTTP/1.1 -c http.lowSpeedTime=20 -c http.lowSpeedLimit=100 \
            fetch --no-tags --no-recurse-submodules "$source_url" refs/heads/main; then
            fetched=1
            break
        fi
        if [[ $attempt != 3 ]]; then sleep "$attempt"; fi
    done
    if (( ! fetched )); then
        # Web updates may never fall back to a local mirror, even if config changes mid-fetch.
        [[ "${AGENTOS_UPDATE_OFFICIAL_ONLY:-}" != 1 ]] || stop_update 'GitHub 连接失败，网页更新只使用原仓库，未合并。'
        mirror=$(git config --local --get agentos.mirrorUrl || :)
        pin=$(git config --local --get agentos.mirrorCommit || :)
        [[ $mirror =~ ^https://[a-zA-Z0-9.-]+(:[0-9]+)?/[a-zA-Z0-9_./-]+$ && $pin =~ ^[a-f0-9]{40}$ ]] ||
            stop_update 'GitHub 连接失败，未合并。请检查网络或改用核验过的离线数据。'
        git -c http.version=HTTP/1.1 -c http.lowSpeedTime=20 -c http.lowSpeedLimit=100 \
            fetch --no-tags --no-recurse-submodules "$mirror" refs/heads/main
    fi
fi
target=$(git rev-parse --verify 'FETCH_HEAD^{commit}')
if [[ -n "${pin:-}" && "$pin" != "$target" ]]; then stop_update '离线或镜像版本不符，未合并。'; fi
[[ $target =~ ^[0-9a-f]{40}$ ]] || stop_update '未能核实团队版本。'
if (( bootstrap )) && [[ "$target" != "$expected" ]]; then stop_update '来源版本变化，未合并。'; fi
base=$(git merge-base --all "$head" "$target") || stop_update '没有找到共同版本，已停止更新。'
[[ $base =~ ^[0-9a-f]{40}$ ]] || stop_update '共同版本不唯一，已停止更新。'

# Compare the team side with the common base, not with the member's private commits.
git diff --quiet --no-ext-diff --ignore-submodules=none "$base" "$target" -- \
    ':(top,icase)spaces/me/kb' ':(top,icase)spaces/me/raw' ||
    stop_update '团队版本涉及个人知识库或采集原文，已停止更新。'
if [[ "$head" != "$base" ]]; then
    # A previous backup can include older merges. Only its net changes matter.
    check_notes_only "$base" "$head"
fi

# A diverged merge can replace ignored files despite --no-overwrite-ignore.
set -o pipefail
git diff --name-only --no-renames --no-ext-diff --diff-filter=A -z "$base" "$target" -- |
    while IFS= read -r -d '' path; do
        if [[ -e "$path" || -L "$path" ]]; then
            stop_update '团队新增文件与本机已有文件同名，已停止更新，请先核对。'
        fi
        while [[ "$path" == */* ]]; do
            path=${path%/*}
            if [[ -L "$path" || ( -e "$path" && ! -d "$path" ) ]]; then
                stop_update '团队新增目录与本机已有文件或链接冲突，已停止更新。'
            fi
        done
    done
# A scheduled backup may have changed the index or HEAD while the fetch was running.
check_worktree
current=$(git rev-parse --verify 'HEAD^{commit}')
[[ "$current" == "$head" ]] || stop_update '获取更新期间本机版本有变化，请重新运行。'
git -c user.name=AgentOS -c user.email=agentos@localhost merge \
    --ff --no-edit --no-autostash --no-overwrite-ignore "$target" ||
    stop_update '合并未完成，请保留现场并核对，不要强制覆盖。'
git merge-base --is-ancestor "$target" HEAD || stop_update '未能核实团队版本，请保留现场。'
if (( bootstrap )); then
    for file in Team-Cloud.command Team-Update.command ops/team_portal/mac.py ops/collect_feishu.py; do
        [[ -f "$file" ]] || stop_update '更新文件不完整，请保留现场。'
    done
    git diff --quiet --no-ext-diff "$target" -- Team-Cloud.command Team-Update.command ops/team_portal/mac.py ops/collect_feishu.py ||
        stop_update '本机文件与目标版本不一致，请核对。'
fi
# Native runtime scripts execute only after verifying the tracked target bytes.
if ! git ls-files --error-unmatch -- ops/mac_runtime.py >/dev/null ||
   ! git diff --quiet --no-ext-diff --ignore-submodules=none "$target" -- ops ||
   ! /usr/bin/python3 -I -B "$PWD/ops/mac_runtime.py" update; then
    echo "UPDATE PARTIAL  已合并代码 $target，运行副本或采集任务尚未确认。"
    exit 4
fi
echo "UPDATE OK  已包含团队版本 $target。已接入的电脑下轮使用新版，无需重新绑定。"
if (( bootstrap )); then echo '两个入口已就绪。仅更新请用 Team-Update.command，需要接入云端请本人运行 Team-Cloud.command。'; fi
