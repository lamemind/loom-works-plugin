#!/bin/bash

# Usage: migrate-deliverable-ids.sh [--commit] <project-root>...
#
# Writes the id of every deliverable that has none, in every task file of the projects, closed tasks included. In a
# checklist without ids the number of a deliverable is its position among the checkboxes at column zero, the number
# with which commits, Progress Logs and other tasks already name it. In a checklist that has some ids, a deliverable
# without one receives the highest number plus one, retired ids included. The text of a deliverable does not change.
# The note of the old template, which describes the numbering by position, is replaced by the one of the new template.
# A second execution changes nothing.
#
# A task file with changes not yet committed, or never committed, is not touched: it belongs to the work of another
# session. A later execution migrates it.
#
# --commit commits the migrated files of each project, and only those. Nothing is pushed.
#
# Output: `MIGRATED|<project>|<file>|<ids written>` for each changed file, `SKIPPED|<project>|<file>` for each file not
# touched, then `PROJECT|<project>|migrated=<n>|ids=<n>|skipped=<n>`.
#
# Exit: 0 = every project read · 1 = a project could not be read, migrated or committed · 2 = usage error

set -uo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
# shellcheck source=../utils/lib.sh
source "${SCRIPT_DIR}/../utils/lib.sh"
TASK_TEMPLATE="${SCRIPT_DIR}/../../templates/task-template.md"

COMMIT_FILES=0
PROJECT_ROOTS=()
while [[ $# -gt 0 ]]; do
    case "$1" in
        --commit) COMMIT_FILES=1; shift ;;
        -*) echo "ERROR: unknown option: $1" >&2; exit 2 ;;
        *) PROJECT_ROOTS+=("$1"); shift ;;
    esac
done
(( ${#PROJECT_ROOTS[@]} > 0 )) || { echo "ERROR: no project root given" >&2; exit 2; }

CHECKLIST_NOTE="$(awk '/^## /{ inside = /^## Deliverables Checklist/; next } inside && /^\*.*\*$/ { print; exit }' "$TASK_TEMPLATE")"
[[ -n "$CHECKLIST_NOTE" ]] || { echo "ERROR: no note under '## Deliverables Checklist' in ${TASK_TEMPLATE}" >&2; exit 1; }
export CHECKLIST_NOTE

# Prints the migrated file on stdout, and the number of the ids written on stderr. Two passes on the same file: the
# first finds the highest id. ENVIRON and not -v for the note, because awk interprets the escapes of a -v value.
add_missing_ids() {  # <task file>
    awk '
        FNR == 1 { reading_pass++; inside = 0 }
        /^## / { inside = ($0 ~ /^## Deliverables Checklist/) }
        reading_pass == 1 {
            if (inside && /^- \[[ xX]\] DLV[1-9][0-9]* · /) {
                number = substr($0, 10) + 0
                if (number > highest_id) highest_id = number
            }
            if (inside && /^Retired:/) {
                retired_count = split(substr($0, 9), retired_ids, ",")
                for (i = 1; i <= retired_count; i++) {
                    gsub(/[^0-9]/, "", retired_ids[i])
                    if (retired_ids[i] + 0 > highest_id) highest_id = retired_ids[i] + 0
                }
            }
            next
        }
        inside && /^- \[[ xX]\]/ && !/^- \[[ xX]\] DLV[1-9][0-9]* · / {
            text = substr($0, 6)
            sub(/^[ \t]+/, "", text)
            $0 = substr($0, 1, 5) " DLV" (++highest_id) " · " text
            written_count++
        }
        inside && /^\*Numera(ti|zione) \*\*posizional/ {
            line_end = ($0 ~ /\r$/) ? "\r" : ""
            $0 = ENVIRON["CHECKLIST_NOTE"] line_end
        }
        { print }
        END { print written_count + 0 > "/dev/stderr" }
    ' "$1" "$1"
}

migrate_project() {  # <project root>
    local project_root tasks_dir project_name task_file relative_path migrated_file written_count
    local id_total=0 skipped_count=0 status_file status_entry
    local -a migrated_files=()
    local -A is_uncommitted=()
    project_root="$(git -C "$1" rev-parse --show-toplevel 2>/dev/null)" \
        || { echo "ERROR: $1 is not a git repository" >&2; return 1; }
    [[ "$project_root" -ef "$1" ]] || { echo "ERROR: $1 is not the root of its repository" >&2; return 1; }
    _lw_tasks_dir_of "$project_root"; tasks_dir="$REPLY"
    project_name="$(basename "$project_root")"
    status_file="$(mktemp)"
    git -C "$project_root" status --porcelain -z --no-renames --untracked-files=all -- "$tasks_dir" > "$status_file" \
        || { echo "ERROR: git status failed in ${project_root}" >&2; rm -f "$status_file"; return 1; }
    while IFS= read -r -d '' status_entry; do is_uncommitted["${status_entry:3}"]=1; done < "$status_file"
    rm -f "$status_file"
    migrated_file="$(mktemp)"
    for task_file in "$tasks_dir"/T[0-9]*-*.md; do
        [[ -f "$task_file" ]] || continue
        relative_path="${task_file#"$project_root"/}"
        written_count="$(add_missing_ids "$task_file" 2>&1 >"$migrated_file")"
        [[ "$written_count" =~ ^[0-9]+$ ]] \
            || { echo "ERROR: ${task_file}: ${written_count}" >&2; rm -f "$migrated_file"; return 1; }
        cmp -s "$task_file" "$migrated_file" && continue
        if [[ -n "${is_uncommitted[$relative_path]:-}" ]]; then
            echo "SKIPPED|${project_name}|${relative_path}"
            skipped_count=$((skipped_count + 1))
            continue
        fi
        # cat and not mv: the file keeps its mode, and a symlink stays a symlink.
        cat "$migrated_file" > "$task_file" || { rm -f "$migrated_file"; return 1; }
        migrated_files+=("$relative_path")
        id_total=$((id_total + written_count))
        echo "MIGRATED|${project_name}|${relative_path}|${written_count}"
    done
    rm -f "$migrated_file"
    if (( COMMIT_FILES == 1 && ${#migrated_files[@]} > 0 )); then
        PROJECT_ROOT="$project_root" lw_git_add_n_commit "chore(tasks): id dei deliverable, DLV<n>, in ogni task file" \
            "${migrated_files[@]}" >&2 \
            || { echo "ERROR: commit failed in ${project_root}: the migrated files are in the worktree" >&2; return 1; }
    fi
    echo "PROJECT|${project_name}|migrated=${#migrated_files[@]}|ids=${id_total}|skipped=${skipped_count}"
}

exit_code=0
for given_root in "${PROJECT_ROOTS[@]}"; do
    migrate_project "$given_root" || exit_code=1
done
exit "$exit_code"
