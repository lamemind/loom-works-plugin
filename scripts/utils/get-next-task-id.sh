#!/bin/bash

# Usage: get-next-task-id.sh
# Env:   PROJECT_ROOT (default: $PWD)
# Output: ID completo (es: T04, T319)
#
# Il max e' calcolato sull'UNIONE di due sorgenti:
#   1. i FILE in docs/tasks/ (T + numero)
#   2. le RIGHE della tabella Tasks Overview in tasks.md
#
# La sorgente 2 e' necessaria: una task Done puo' avere il file rimosso ma
# la riga ancora viva in tasks.md (orfana). Guardare solo i file riallocherebbe
# quell'ID -> collisione. L'unicita' vive in tasks.md, non nel filesystem.

PREFIX="T"

while [[ $# -gt 0 ]]; do
    case "$1" in
        --docs-root)
            LOOM_DOCS_ROOT="$2"
            shift 2
            ;;
        *)
            break
            ;;
    esac
done

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
# shellcheck source=lib.sh
source "${SCRIPT_DIR}/lib.sh"

PROJECT_ROOT="$(lw_find_project_root)"
DOCS_ROOT="$(lw_docs_root)"
TASKS_DIR="${PROJECT_ROOT}/${DOCS_ROOT}/tasks"
TASKS_FILE="${PROJECT_ROOT}/${DOCS_ROOT}/tasks.md"

MAX_ID=0

if [[ -d "$TASKS_DIR" ]]; then
    for file in "$TASKS_DIR"/*.md; do
        if [[ -f "$file" ]]; then
            FILENAME=$(basename "$file")
            if [[ "$FILENAME" =~ ^${PREFIX}([0-9]+)- ]]; then
                NUM=$((10#${BASH_REMATCH[1]}))
                (( NUM > MAX_ID )) && MAX_ID=$NUM
            fi
        fi
    done
fi

if [[ -f "$TASKS_FILE" ]]; then
    while IFS= read -r NUM; do
        NUM=$((10#$NUM))
        (( NUM > MAX_ID )) && MAX_ID=$NUM
    done < <(grep -oP "^\|\s*${PREFIX}\K[0-9]+" "$TASKS_FILE" 2>/dev/null)
fi

NEXT_ID=$((MAX_ID + 1))
printf "%s%02d\n" "$PREFIX" "$NEXT_ID"
