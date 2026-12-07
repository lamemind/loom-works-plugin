#!/usr/bin/env bash

# Usage: parent-checkbox.sh [--project-root <root>] <TaskID>
#
# L'ingresso di scripts/orchestrator/parent_checkbox.py per le skill: trova Python
# e gli passa gli argomenti. Righe stampate ed exit code sono i suoi; senza
# Python 3, exit 1.

set -uo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

# Su Windows `python3` puo' essere l'alias del Microsoft Store, che esiste ma
# non risponde: il nome non basta, l'interprete si prova.
for candidate in python3 python; do
    if "$candidate" -c 'import sys; sys.exit(sys.version_info[0] != 3)' </dev/null >/dev/null 2>&1; then
        exec "$candidate" -B -I "${SCRIPT_DIR}/../orchestrator/parent_checkbox.py" "$@"
    fi
done

echo "ERROR: senza Python 3 il repo del parent non si legge" >&2
exit 1
