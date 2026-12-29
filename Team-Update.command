#!/bin/bash
set -eu
cd "$(dirname "$0")"

stop_update() {
    printf '%s\n' "$1" >&2
    exit 1
}

# Let Git match paths. Never split filenames on spaces or decode quoted Chinese names.
exclude_notes=':(top,glob,exclude)spaces/me/kb/**/*.[mM][dD]'
check_notes_only() {
    local changes line
    git diff --quiet --no-ext-diff --ignore-submodules=none "$@" -- . "$exclude_notes" ||
        stop_update '发现笔记以外的改动或无法核对差异，已停止更新。'
    # Only regular Markdown additions and edits. --raw quotes embedded newlines in names.
    changes=$(git diff --raw --no-renames --no-ext-diff "$@" -- spaces/me/kb)
    while IFS= read -r line; do
        case "$line" in
            ''|':100644 100644 '*|':000000 100644 '*) ;;
            *) stop_update '知识库中有删除、链接或文件类型变化，请先核对。' ;;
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
git -c http.version=HTTP/1.1 fetch --no-tags --no-recurse-submodules \
    https://github.com/19507429700/agentos-mac.git refs/heads/main
target=$(git rev-parse --verify 'FETCH_HEAD^{commit}')
[[ $target =~ ^[0-9a-f]{40}$ ]] || stop_update '未能核实团队版本。'
base=$(git merge-base --all "$head" "$target") || stop_update '没有找到共同版本，已停止更新。'
[[ $base =~ ^[0-9a-f]{40}$ ]] || stop_update '共同版本不唯一，已停止更新。'

# Compare the team side with the common base, not with the member's private commits.
git diff --quiet --no-ext-diff --ignore-submodules=none "$base" "$target" -- \
    ':(top,icase)spaces/me/kb' ':(top,icase)spaces/me/raw' ||
    stop_update '团队版本涉及个人知识库或采集原文，已停止更新。'
if [[ "$head" != "$base" && "$target" != "$base" ]]; then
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
echo "UPDATE OK  已包含团队版本 $target。下轮同步自动使用新程序，无需重新绑定。"
