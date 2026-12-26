#!/usr/bin/env bash

# Usage: awaiting-answer.sh <task-id> [--ask] [--close <ref>[,<ref>...]] [--close-earlier-preflights]
#                                     [--chat <id>] [--asked "YYYY-MM-DD HH:MM"] [--no-commit]
# Env:   PROJECT_ROOT (default: $PWD) · CLAUDE_CODE_SESSION_ID, the chat that asks when --chat is missing
#
# The entry of awaiting_answer.py for the skills: the module writes the section `## Awaiting Answer` of the task file and
# commits that file alone, this script finds the task and Python, then pushes. The options and the format of an entry are
# in the module. Without options the script only prints the entries.
#
# A push that fails is a warning: the question is already in the file and in a commit, and the next push publishes it.
#
# Exit: 0 = done, or nothing to change · 1 = refused or not committed, and the task file is as before · 2 = task not found

set -uo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
# shellcheck source=../utils/lib.sh
source "${SCRIPT_DIR}/../utils/lib.sh"

NO_COMMIT_EXIT=3

if [[ $# -eq 0 || "$1" == -* ]]; then
    echo "ERROR: Usage: awaiting-answer.sh <task-id> [options]" >&2
    exit 1
fi
RESOLVED="$(lw_resolve_task "$1")" || exit 2
shift
eval "$RESOLVED"

# On Windows `python3` can be the alias of the Microsoft Store, which exists and does not answer: the name is not
# enough, the interpreter is tried.
PYTHON=""
for candidate in python3 python; do
    if "$candidate" -c 'import sys; sys.exit(sys.version_info[0] != 3)' </dev/null >/dev/null 2>&1; then
        PYTHON="$candidate"
        break
    fi
done
if [[ -z "$PYTHON" ]]; then
    echo "ERROR: without Python 3 the questions cannot be written in the task file" >&2
    exit 1
fi

"$PYTHON" -B -I "${SCRIPT_DIR}/awaiting_answer.py" "$TASK_ID" "$TASK_FILE" "$@"
edit_exit=$?
[[ $edit_exit -eq $NO_COMMIT_EXIT ]] && exit 0
[[ $edit_exit -eq 0 ]] || exit 1

GIT_TERMINAL_PROMPT=0 lw_git_push "$(lw_current_branch)" \
    || echo "WARNING: the push failed, the commit of ${TASK_ID} is only local" >&2
exit 0
