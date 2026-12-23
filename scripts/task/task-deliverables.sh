#!/bin/bash

# Usage: task-deliverables.sh <task-id> [--scope <spec>]
#        task-deliverables.sh <task-id> --check <n>
#        task-deliverables.sh <task-id> --status
#        task-deliverables.sh <task-id> --plan
# Env:   PROJECT_ROOT (default: $PWD)
#
# The four modes share one parser, because two readings of the checklist diverge at the first task file with an
# unexpected form. The orchestrator has the same rules in scripts/orchestrator/deliverables.py, and the deck in its own
# deliverables.ts. The format is in docs/task-management-technical.md §Il formato di un DLV.
#
# IDS: a deliverable is a checkbox at column zero of `## Deliverables Checklist`, and its number is the one written in
# its id, `- [ ] DLV<n> · <text>`, never its position. An indented line is text of the item above. A file with an open
# deliverable without an id is refused: migrate-deliverable-ids.sh writes the missing ids.
#
# SCOPE: the set of deliverables that a run-task executes, `1,2,6` (list), `3-8` (range) or both, `1,3-5,9`. The numbers
# are ids. A range selects the ids that exist between its ends, and SCOPE_SKIPPED names the others. Without a spec the
# scope is every open deliverable of the next run, or of the whole task without a Run Plan. The order of execution is the
# one of the Run Plan, or of the file without one, and never the order of the spec.
#
# RUN PLAN: the rows of `## Run Plan`, `| <n> | DLV<a>, DLV<b> | <model> | <effort> |`. A run is a session with a model
# and an effort, and it is closed when all its deliverables are checked: the next run is the first one that is not. A
# section without rows is no plan.
#
# HARD ERRORS, never a best effort: a run-task that works on a different set from the one it declared cannot be told
# from a correct one afterwards. The script stops on
#   - an open deliverable without an id, an id used twice or also listed in `Retired:`, a malformed `req`
#   - an id named alone that does not exist or is retired, a range that ends after the highest id
#   - a deliverable already [x] in the spec: whoever wants to execute it again removes the mark by hand, which is a
#     deliberate change and is visible in the diff
#   - a deliverable that requires an open one, when the scope does not execute that one before it
#   - an empty scope
#   - a Run Plan that is not usable, in the scope mode and in --plan: a malformed row, the number of a run or a
#     deliverable there twice, an id that does not exist or is retired, an open deliverable in no run, a deliverable
#     that requires an open one of a later run or of a later place in its run
#
# STATUS: the read-only mode, for whoever checks how a run ended. The scope mode cannot do it, because it refuses a
# deliverable already [x]. After TASK= and TASK_FILE= it prints one line per deliverable, `DLV|<n>|<open|done>|<text>`,
# and exits 0 also when every deliverable is checked.
#
# PLAN: the read-only check of the Run Plan, for whoever has just written it. It prints the rows RUN|… and RUN_NEXT, and
# RUN_PLAN=none for a task without a plan.
#
# Output of the scope mode. The text is always the last field, because it can contain `|`, and it begins with the `req`
# of the deliverable when there is one. A closed deliverable without an id has `-` as its number.
#   TASK=T125
#   TASK_FILE=/abs/path/T125-slug.md
#   SCOPE_SPEC=3-6
#   RUN|2|open|4,3|claude-opus-5-6|high     (one per run, only with a Run Plan; an empty cell is empty)
#   RUN_NEXT=2                              (only with a Run Plan; empty when every run is closed)
#   SCOPE_RUNS=2                            (only with a Run Plan: the runs that the scope touches)
#   DLV|1|done|out|**Referto sul regime attuale** — ...
#   DLV|3|open|in|req DLV1 · **Modello del regime** — ...
#   SCOPE_SKIPPED=5          (only when a range contains ids that do not exist)
#   SCOPE_RESOLVED=3,6,4     (the order of execution)
#   SCOPE_COUNT=3
#
# Exit: 0 = ok · 1 = scope or section not usable · 2 = task not found

SCOPE_SPEC=""
CHECK_NUMBER=""
STATUS_REQUESTED=""
PLAN_REQUESTED=""
TASK_ID_ARG=""

fail_with() {  # <message> [<detail line>...]
    printf 'ERROR: %s\n' "$1" >&2
    shift
    (( $# == 0 )) || printf '       %s\n' "$@" >&2
    exit 1
}

while [[ $# -gt 0 ]]; do
    case "$1" in
        --scope) SCOPE_SPEC="$2"; shift 2 ;;
        --check) CHECK_NUMBER="$2"; shift 2 ;;
        --status) STATUS_REQUESTED=1; shift ;;
        --plan) PLAN_REQUESTED=1; shift ;;
        -*) fail_with "unknown option: $1" ;;
        *) TASK_ID_ARG="$1"; shift ;;
    esac
done

[[ -z "$SCOPE_SPEC" || -z "$CHECK_NUMBER" ]] || fail_with "--scope and --check are two different modes"
[[ -z "$STATUS_REQUESTED" || -z "${SCOPE_SPEC}${CHECK_NUMBER}" ]] || fail_with "--status takes neither --scope nor --check"
[[ -z "$PLAN_REQUESTED" || -z "${SCOPE_SPEC}${CHECK_NUMBER}${STATUS_REQUESTED}" ]] || fail_with "--plan takes no other mode"

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
# shellcheck source=../utils/lib.sh
source "${SCRIPT_DIR}/../utils/lib.sh"

RESOLVED="$(lw_resolve_task "$TASK_ID_ARG")" || exit 2
eval "$RESOLVED"

# One record per line: `item|<line>|<open|done>|<number or empty>|<required ids, or ? when malformed>|<text>`, or
# `retired|<ids, or ? when malformed>`, or `run|<line>|<n>|<ids>|<model>|<effort>`, with `run|<line>|?` when malformed.
mapfile -t CHECKLIST_RECORDS < <(awk '
    { sub(/\r$/, "") }
    /^## / {
        inside = ($0 ~ /^## Deliverables Checklist/)
        inside_plan = ($0 ~ /^## Run Plan/)
        next
    }
    inside_plan && /^[ \t]*\|/ {
        row = $0
        sub(/^[ \t]*\|/, "", row)
        sub(/\|[ \t]*$/, "", row)
        cell_count = split(row, cells, "|")
        for (i = 1; i <= cell_count; i++) gsub(/^[ \t]+|[ \t]+$/, "", cells[i])
        if (cells[1] == "Run" || cells[1] ~ /^:?-+:?$/) next
        is_valid = (cell_count == 4 && cells[1] ~ /^[1-9][0-9]*$/ && cells[2] ~ /^DLV[1-9][0-9]*(, *DLV[1-9][0-9]*)*$/)
        is_valid = is_valid && (cells[3] == "" || cells[3] ~ /^[A-Za-z0-9][][A-Za-z0-9._:\/@-]*$/)
        is_valid = is_valid && cells[4] ~ /^(low|medium|high|xhigh|max)?$/
        if (!is_valid) { print "run|" NR "|?"; next }
        gsub(/[^0-9,]/, "", cells[2])
        printf "run|%d|%s|%s|%s|%s\n", NR, cells[1], cells[2], cells[3], cells[4]
    }
    inside && /^Retired:/ {
        ids = substr($0, 9)
        if (ids !~ /^ DLV[1-9][0-9]*(, DLV[1-9][0-9]*)*[ \t]*$/) ids = "?"
        else gsub(/[^0-9,]/, "", ids)
        print "retired|" ids
    }
    inside && /^- \[[ xX]\]/ {
        state = (substr($0, 4, 1) == " ") ? "open" : "done"
        text = substr($0, 7)
        number = ""
        required = ""
        if (substr($0, 6) ~ /^ DLV[1-9][0-9]* · /) {
            number = text
            sub(/^DLV/, "", number)
            sub(/ .*/, "", number)
            sub(/^DLV[0-9]+ · /, "", text)
            if (text ~ /^req /) {
                required = "?"
                if (text ~ /^req DLV[1-9][0-9]*(, DLV[1-9][0-9]*)* · /) {
                    required = text
                    sub(/ · .*/, "", required)
                    gsub(/[^0-9,]/, "", required)
                }
            }
        }
        sub(/^[ \t]+/, "", text)
        printf "item|%d|%s|%s|%s|%s\n", NR, state, number, required, text
    }
' "$TASK_FILE")

declare -A STATE_OF=() LINE_OF=() REQUIRED_BY=() TEXT_OF=() IS_RETIRED=()
FILE_ORDER=()
ITEM_ROWS=()
HIGHEST_ID=0
PROBLEMS=()
LINES_WITHOUT_ID=()
RUN_RECORDS=()

for checklist_record in "${CHECKLIST_RECORDS[@]}"; do
    IFS='|' read -r record_kind line_number item_state dlv_number required_ids item_text <<< "$checklist_record"
    if [[ "$record_kind" == run ]]; then RUN_RECORDS+=("$checklist_record"); continue; fi
    if [[ "$record_kind" == retired ]]; then
        [[ "$line_number" != "?" ]] || { PROBLEMS+=("malformed line \`Retired:\` (expected \`Retired: DLV8, DLV9\`)"); continue; }
        for retired_id in ${line_number//,/ }; do
            IS_RETIRED["$retired_id"]=1
            (( retired_id <= HIGHEST_ID )) || HIGHEST_ID=$retired_id
        done
        continue
    fi
    item_text="${checklist_record#*|*|*|*|*|}"
    ITEM_ROWS+=("${dlv_number:--}|${item_state}|${item_text}")
    if [[ -z "$dlv_number" ]]; then
        [[ "$item_state" == done ]] || LINES_WITHOUT_ID+=("$line_number")
        continue
    fi
    if [[ -n "${STATE_OF[$dlv_number]:-}" ]]; then
        PROBLEMS+=("DLV${dlv_number} is the id of two deliverables, at lines ${LINE_OF[$dlv_number]} and ${line_number}")
        continue
    fi
    STATE_OF["$dlv_number"]="$item_state"
    LINE_OF["$dlv_number"]="$line_number"
    REQUIRED_BY["$dlv_number"]="$required_ids"
    TEXT_OF["$dlv_number"]="$item_text"
    FILE_ORDER+=("$dlv_number")
    (( dlv_number <= HIGHEST_ID )) || HIGHEST_ID=$dlv_number
done

if (( ${#ITEM_ROWS[@]} == 0 )); then
    fail_with "no deliverable in '## Deliverables Checklist' of ${TASK_FILE}" \
        "Expected lines '- [ ] DLV<n> · ...' at column zero under that heading."
fi

if (( ${#LINES_WITHOUT_ID[@]} > 0 )); then
    fail_with "open deliverables without an id in ${TASK_FILE}, at lines $(IFS=','; echo "${LINES_WITHOUT_ID[*]}")" \
        "Expected '- [ ] DLV<n> · <text>'. In a project written before the ids, this command adds them to every task:" \
        "${SCRIPT_DIR}/migrate-deliverable-ids.sh $(lw_find_project_root)"
fi

for dlv_number in "${FILE_ORDER[@]}"; do
    [[ -z "${IS_RETIRED[$dlv_number]:-}" ]] || PROBLEMS+=("DLV${dlv_number} is in the list and also in \`Retired:\`")
    [[ "${STATE_OF[$dlv_number]}" == open ]] || continue
    if [[ "${REQUIRED_BY[$dlv_number]}" == "?" ]]; then
        PROBLEMS+=("malformed \`req\` of DLV${dlv_number} (expected \`DLV4 · req DLV2, DLV3 · <text>\`)")
        continue
    fi
    for required_id in ${REQUIRED_BY[$dlv_number]//,/ }; do
        [[ -n "${STATE_OF[$required_id]:-}" ]] \
            || PROBLEMS+=("DLV${dlv_number} requires DLV${required_id}, which is not in the list")
    done
done
(( ${#PROBLEMS[@]} == 0 )) || fail_with "'## Deliverables Checklist' of ${TASK_FILE} is not usable:" "${PROBLEMS[@]}"

if [[ -n "$STATUS_REQUESTED" ]]; then
    echo "TASK=${TASK_ID}"
    echo "TASK_FILE=${TASK_FILE}"
    printf 'DLV|%s\n' "${ITEM_ROWS[@]}"
    exit 0
fi

# The Run Plan. PLAN_ORDER has its deliverables in the order of execution, and RUN_OF the run of each one.
declare -A RUN_OF=() RUN_LINE_OF=()
PLAN_ORDER=()
RUN_ROWS=()
NEXT_RUN=""

read_run_plan() {
    local plan_problems=() run_record line_number run_number run_ids run_model run_effort dlv_number run_state required_id
    for run_record in "${RUN_RECORDS[@]}"; do
        IFS='|' read -r _ line_number run_number run_ids run_model run_effort <<< "$run_record"
        if [[ "$run_number" == "?" ]]; then
            plan_problems+=("malformed row at line ${line_number} (expected \`| 2 | DLV3, DLV4 | claude-opus-5-6 | high |\`)")
            continue
        fi
        [[ -z "${RUN_LINE_OF[$run_number]:-}" ]] \
            || plan_problems+=("run ${run_number} is there twice, at lines ${RUN_LINE_OF[$run_number]} and ${line_number}")
        RUN_LINE_OF["$run_number"]="$line_number"
        run_state=done
        for dlv_number in ${run_ids//,/ }; do
            if [[ -n "${IS_RETIRED[$dlv_number]:-}" ]]; then
                plan_problems+=("run ${run_number} contains DLV${dlv_number}, which is retired")
            elif [[ -z "${STATE_OF[$dlv_number]:-}" ]]; then
                plan_problems+=("run ${run_number} contains DLV${dlv_number}, which is not in the list")
            elif [[ -n "${RUN_OF[$dlv_number]:-}" ]]; then
                plan_problems+=("DLV${dlv_number} is in the runs ${RUN_OF[$dlv_number]} and ${run_number}")
            else
                RUN_OF["$dlv_number"]="$run_number"
                PLAN_ORDER+=("$dlv_number")
                [[ "${STATE_OF[$dlv_number]}" == done ]] || run_state=open
            fi
        done
        [[ "$run_state" == done || -n "$NEXT_RUN" ]] || NEXT_RUN="$run_number"
        RUN_ROWS+=("${run_number}|${run_state}|${run_ids}|${run_model}|${run_effort}")
    done
    local -A placed_before=()
    for dlv_number in "${PLAN_ORDER[@]}"; do
        if [[ "${STATE_OF[$dlv_number]}" == open ]]; then
            for required_id in ${REQUIRED_BY[$dlv_number]//,/ }; do
                [[ "${STATE_OF[$required_id]}" == done || -n "${placed_before[$required_id]:-}" ]] \
                    || plan_problems+=("DLV${dlv_number} requires DLV${required_id}, which the plan executes later")
            done
        fi
        placed_before["$dlv_number"]=1
    done
    for dlv_number in "${FILE_ORDER[@]}"; do
        [[ "${STATE_OF[$dlv_number]}" == done || -n "${RUN_OF[$dlv_number]:-}" ]] \
            || plan_problems+=("DLV${dlv_number} is open and in no run")
    done
    (( ${#plan_problems[@]} == 0 )) || fail_with "'## Run Plan' of ${TASK_FILE} is not usable:" "${plan_problems[@]}"
}

print_run_plan() {
    printf 'RUN|%s\n' "${RUN_ROWS[@]}"
    echo "RUN_NEXT=${NEXT_RUN}"
}

# An id named alone, by --check or by the spec, that the list does not contain.
fail_unknown_id() {  # <number>
    [[ -z "${IS_RETIRED[$1]:-}" ]] || fail_with "DLV$1 of ${TASK_ID} is retired"
    fail_with "${TASK_ID} has no DLV$1" "Its ids: $(IFS=','; echo "${FILE_ORDER[*]}")"
}

if [[ -n "$CHECK_NUMBER" ]]; then
    [[ "$CHECK_NUMBER" =~ ^[1-9][0-9]*$ ]] || fail_with "--check expects the number of an id, not '${CHECK_NUMBER}'"
    [[ -n "${STATE_OF[$CHECK_NUMBER]:-}" ]] || fail_unknown_id "$CHECK_NUMBER"
    if [[ "${STATE_OF[$CHECK_NUMBER]}" == done ]]; then
        echo "-> DLV${CHECK_NUMBER} already checked, nothing changed"
        exit 0
    fi
    sed -i "${LINE_OF[$CHECK_NUMBER]}s/^- \[ \]/- [x]/" "$TASK_FILE"
    echo "-> DLV${CHECK_NUMBER} checked: ${TEXT_OF[$CHECK_NUMBER]}"
    exit 0
fi

(( ${#RUN_RECORDS[@]} == 0 )) || read_run_plan

if [[ -n "$PLAN_REQUESTED" ]]; then
    echo "TASK=${TASK_ID}"
    echo "TASK_FILE=${TASK_FILE}"
    if (( ${#RUN_RECORDS[@]} == 0 )); then echo "RUN_PLAN=none"; else print_run_plan; fi
    exit 0
fi

# A deliverable closed before the plan was written is in no run: it comes first, and only a spec can name it.
EXECUTION_ORDER=()
for dlv_number in "${FILE_ORDER[@]}"; do
    [[ -n "${RUN_OF[$dlv_number]:-}" ]] || EXECUTION_ORDER+=("$dlv_number")
done
EXECUTION_ORDER+=("${PLAN_ORDER[@]}")

declare -A IN_SCOPE=()
SCOPE_ORDER=()
SKIPPED_IDS=()

if [[ -n "$SCOPE_SPEC" ]]; then
    COMPACT_SPEC="${SCOPE_SPEC// /}"
    [[ "$COMPACT_SPEC" =~ ^[1-9][0-9]*(-[1-9][0-9]*)?(,[1-9][0-9]*(-[1-9][0-9]*)?)*$ ]] \
        || fail_with "malformed scope: '${SCOPE_SPEC}'" "Expected a list of ids and ranges: 1,2,6 · 3-8 · 1,3-5,9"
    IFS=',' read -ra SPEC_PARTS <<< "$COMPACT_SPEC"
    for spec_part in "${SPEC_PARTS[@]}"; do
        if [[ "$spec_part" != *-* ]]; then
            [[ -n "${STATE_OF[$spec_part]:-}" ]] || fail_unknown_id "$spec_part"
            IN_SCOPE["$spec_part"]=1
            continue
        fi
        first_id="${spec_part%%-*}"; last_id="${spec_part##*-}"
        (( first_id <= last_id )) || fail_with "reversed range in the scope: '${spec_part}'"
        (( last_id <= HIGHEST_ID )) \
            || fail_with "the range '${spec_part}' ends after DLV${HIGHEST_ID}, the highest id of ${TASK_ID}"
        for (( dlv_number = first_id; dlv_number <= last_id; dlv_number++ )); do
            if [[ -n "${STATE_OF[$dlv_number]:-}" ]]; then IN_SCOPE["$dlv_number"]=1; else SKIPPED_IDS+=("$dlv_number"); fi
        done
    done
fi

for dlv_number in "${EXECUTION_ORDER[@]}"; do
    if [[ -z "$SCOPE_SPEC" ]]; then
        [[ "${STATE_OF[$dlv_number]}" == open && "${RUN_OF[$dlv_number]:-}" == "$NEXT_RUN" ]] || continue
        IN_SCOPE["$dlv_number"]=1
    fi
    [[ -n "${IN_SCOPE[$dlv_number]:-}" ]] || continue
    [[ "${STATE_OF[$dlv_number]}" == open ]] \
        || fail_with "DLV${dlv_number} is already [x] and the scope contains it: ${TEXT_OF[$dlv_number]}" \
            "A closed deliverable is not executed again. To do it anyway, remove its mark in the task file."
    SCOPE_ORDER+=("$dlv_number")
done

if (( ${#SCOPE_ORDER[@]} == 0 )); then
    [[ -z "$SCOPE_SPEC" ]] || fail_with "the scope '${SCOPE_SPEC}' contains no deliverable of ${TASK_ID}"
    fail_with "${TASK_ID} has no open deliverable: all ${#ITEM_ROWS[@]} are already [x]" \
        "Nothing to execute. To reopen the task, remove the marks in the task file."
fi

declare -A DONE_BEFORE=()
for dlv_number in "${SCOPE_ORDER[@]}"; do
    for required_id in ${REQUIRED_BY[$dlv_number]//,/ }; do
        [[ "${STATE_OF[$required_id]}" == open && -z "${DONE_BEFORE[$required_id]:-}" ]] || continue
        [[ -z "${IN_SCOPE[$required_id]:-}" ]] \
            || fail_with "DLV${dlv_number} requires DLV${required_id}, which the file lists after it" \
                "Without a Run Plan the deliverables are executed in the order of the file: move DLV${required_id} above DLV${dlv_number}."
        fail_with "DLV${dlv_number} requires DLV${required_id}, which is open and out of the scope" \
            "Add DLV${required_id} to the scope, or execute it first."
    done
    DONE_BEFORE["$dlv_number"]=1
done

echo "TASK=${TASK_ID}"
echo "TASK_FILE=${TASK_FILE}"
if [[ -z "$NEXT_RUN" ]]; then
    echo "SCOPE_SPEC=${SCOPE_SPEC:-(none: every open deliverable)}"
else
    echo "SCOPE_SPEC=${SCOPE_SPEC:-(none: the open deliverables of run ${NEXT_RUN})}"
    print_run_plan
    printf 'SCOPE_RUNS=%s\n' "$(for dlv_number in "${SCOPE_ORDER[@]}"; do echo "${RUN_OF[$dlv_number]}"; done | uniq | paste -sd,)"
fi
for item_row in "${ITEM_ROWS[@]}"; do
    IFS='|' read -r dlv_number item_state _ <<< "$item_row"
    scope_side=out
    [[ "$dlv_number" == - || -z "${IN_SCOPE[$dlv_number]:-}" ]] || scope_side=in
    printf 'DLV|%s|%s|%s|%s\n' "$dlv_number" "$item_state" "$scope_side" "${item_row#*|*|}"
done
(( ${#SKIPPED_IDS[@]} == 0 )) || printf 'SCOPE_SKIPPED=%s\n' "$(IFS=','; echo "${SKIPPED_IDS[*]}")"
printf 'SCOPE_RESOLVED=%s\n' "$(IFS=','; echo "${SCOPE_ORDER[*]}")"
echo "SCOPE_COUNT=${#SCOPE_ORDER[@]}"
