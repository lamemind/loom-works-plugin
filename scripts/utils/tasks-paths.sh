#!/usr/bin/env bash

# Usage: tasks-paths.sh [--abs]
#
# Stampa la lista delle task e la cartella dei task file del progetto, relative
# alla project root, o assolute con --abs:
#
#   TASKS_LIST=tasks/0-tasks.md      oppure  docs/tasks.md
#   TASKS_DIR=tasks                  oppure  docs/tasks
#
# Serve al markdown delle skill, che puo' invocare un comando ma non puo' sourcare
# una libreria bash: la cascata sta in `_lw_tasks_dir_of` (scripts/utils/lib-projects.sh),
# e uno script che sourca lib.sh chiama `lw_tasks_list` e `lw_tasks_dir`.
#
# Env: PROJECT_ROOT (default: la root trovata da lw_find_project_root)
# Exit: 0 sempre, perche' la cascata ha un ultimo gradino che non puo' mancare

set -uo pipefail

ABS=0

while [[ $# -gt 0 ]]; do
    case "$1" in
        --abs) ABS=1; shift ;;
        -*)    echo "ERROR: argomento sconosciuto: $1" >&2; exit 1 ;;
        *)     echo "ERROR: argomento posizionale non atteso: $1" >&2; exit 1 ;;
    esac
done

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
# shellcheck source=./lib.sh
source "${SCRIPT_DIR}/lib.sh"

ROOT="$(lw_find_project_root)"
_lw_tasks_list_of "$ROOT"; LIST="$REPLY"
_lw_tasks_dir_of "$ROOT"; DIR="$REPLY"
if [[ "$ABS" -eq 0 ]]; then
    LIST="${LIST#"${ROOT%/}/"}"
    DIR="${DIR#"${ROOT%/}/"}"
fi
printf 'TASKS_LIST=%s\nTASKS_DIR=%s\n' "$LIST" "$DIR"
