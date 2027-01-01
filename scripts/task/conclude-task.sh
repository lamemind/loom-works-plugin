#!/usr/bin/env bash

# Usage: conclude-task.sh <task-id> [--project-root <root>] [--reason-file <file>]
#
# Concludes a task without a conversation: an epic or a custom list whose members are all concluded, or a normal task
# that the human has decided not to complete. This header is the contract for every caller, also in another plugin.
#
#   --project-root   the project of the task (default: the first folder above the current one with .claude/loom-works.json)
#   --reason-file    the reason, in UTF-8, written in the Progress Log on one line. A normal task requires it
#
# WHAT CHANGES: the task file gets Progress ✔️ and an entry of the Progress Log, and loses the entries of
# `## Awaiting Answer`; in an epic the checkboxes of the concluded child tasks are ticked. In the list the Prog and the
# nodes of the graph become ✔️. One commit holds these two files alone, and is pushed. Open criteria and deliverables stay
# unticked. The task file of the parent is not written: its own conclusion ticks the checkbox.
#
# WHAT STOPS IT: a member that is not ✔️, a perimeter without members, an object marked 💎 that is still in the task
# folder, a task file with uncommitted changes of somebody else. A member whose task file is gone does not count.
#
# REPEATING IT is safe: only the missing steps are executed, the push included. A launch interrupted before its commit
# is resumed when the reason is the same.
#
# Output, on stdout; what git and the hooks print goes to stderr:
#   OUTCOME=concluded|already-concluded|stopped|error|push-failed
#   COMMIT=<sha>                                                  only when this launch has committed
#   REASON|<text>                                                 why it did not conclude or push, one line per cause
#   CRITERION|<text>                                              one per unticked acceptance criterion
#   DELIVERABLE|<DLV<n>, or - without an id>|<text>               one per unticked deliverable
#   AWAITING|<id>|<chat>|<asked>|<blocks>|<question>              one per entry removed by this launch
# The texts are in Italian, for the human. The criteria and the deliverables follow every outcome except stopped and error.
#
# Exit: 0 = concluded, now or before · 1 = error, and the files are as before · 2 = stopped, no file changed ·
#       3 = committed, but not pushed

set -uo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

# On Windows `python3` can be the alias of the Microsoft Store, which exists and does not answer: the name is not
# enough, the interpreter is tried.
for candidate in python3 python; do
    if "$candidate" -c 'import sys; sys.exit(sys.version_info[0] != 3)' </dev/null >/dev/null 2>&1; then
        exec "$candidate" -B -I "${SCRIPT_DIR}/conclude_task.py" "$@"
    fi
done

printf 'OUTCOME=error\nREASON|%s\n' "senza Python 3 la task non può essere conclusa"
exit 1
