#!/usr/bin/env bash

# Usage: discard-schedule.sh <perimeter-id>
# Env:   PROJECT_ROOT (default: the project that contains $PWD)
#
# Brings the files that prepare-perimeter writes back to the last commit: the task file of the perimeter and its plan,
# under both names. A plan that was never committed is deleted, and its task folder goes away when it is left empty.
#
# Every uncommitted change of those files is lost: the caller checks that they are clean BEFORE writing them. No other
# file of the task folder is touched.
#
# Output: DISCARD=ok, or DISCARD=incomplete with one LEFT|<git status line> for each file that still differs.
# Exit:   0 = the files are as in the last commit · 1 = incomplete, or an error

set -uo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
# shellcheck source=../utils/lib.sh
source "${SCRIPT_DIR}/../utils/lib.sh"

restore_committed_file() {  # <root-relative path>
    git restore --source=HEAD --staged --worktree -- "$1"
}

delete_new_file() {  # <root-relative path>
    # -f: a plan staged by `git mv` and then rewritten differs from both the index and HEAD, and git would refuse it.
    git rm -q -f --cached --ignore-unmatch -- "$1" && rm -f -- "$1"
}

discard_file() {  # <root-relative path>
    if git cat-file -e "HEAD:./$1" 2>/dev/null; then restore_committed_file "$1"; else delete_new_file "$1"; fi
}

declared_folder() {  # <task file> -> the Folder field without `./` and the final slash
    local folder_field
    folder_field="$(awk '/^- \*\*Folder\*\*:/ { sub(/^[^:]*: */, ""); print $1; exit }' "$1")"
    folder_field="${folder_field#./}"
    printf '%s\n' "${folder_field%/}"
}

if [[ $# -ne 1 ]]; then
    echo "ERROR: usage: discard-schedule.sh <perimeter-id>" >&2
    exit 1
fi
project_root="$(lw_find_project_root)"
resolved_task="$(lw_resolve_task "$1")" || exit 1
eval "$resolved_task"
cd "$project_root" || exit 1

task_path="${TASK_FILE#"$project_root"/}"
# The field is read before the task file is restored, because the folder may have been assigned by the discarded change.
task_folder="$(declared_folder "$task_path")"
if [[ "$task_folder" == /* || "/${task_folder}/" == */../* ]]; then
    echo "ERROR: the Folder field of ${task_path} points outside the project: ${task_folder}" >&2
    exit 1
fi
written_paths=("$task_path")
if [[ -n "$task_folder" ]]; then
    written_paths+=("${task_folder}/orchestration-schedule.md" "${task_folder}/schedule.md")
    # set-task-folder.sh stages a folder that was already on disk when it assigns it.
    git show "HEAD:./${task_path}" 2>/dev/null | grep -qF -- "$task_folder" || git reset -q -- "$task_folder"
fi

for written_path in "${written_paths[@]}"; do discard_file "$written_path"; done
[[ -n "$task_folder" && -d "$task_folder" ]] && rmdir --ignore-fail-on-non-empty -- "$task_folder"

if ! left_changes="$(git status --short --ignored -- "${written_paths[@]}")" || [[ -n "$left_changes" ]]; then
    echo "DISCARD=incomplete"
    [[ -n "$left_changes" ]] && sed 's/^/LEFT|/' <<<"$left_changes"
    exit 1
fi
echo "DISCARD=ok"
