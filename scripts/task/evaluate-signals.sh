#!/usr/bin/env bash

# Usage: evaluate-signals.sh [--project-root <root>] <TaskID> --skill <nome> < la dichiarazione
#
# L'ingresso di scripts/orchestrator/signal_evaluation.py per le skill: trova
# Python e gli passa gli argomenti. La dichiarazione, le righe stampate e gli exit
# code sono i suoi; il contratto sta in docs/triage-format.md §Le direttive.
#
# Senza Python 3 nessuna direttiva viene applicata, e il report lo dice. Il report
# tace dove la sede delle direttive non e' dichiarata.

set -uo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

# Su Windows `python3` puo' essere l'alias del Microsoft Store, che esiste ma
# non risponde: il nome non basta, l'interprete si prova.
for candidate in python3 python; do
    if "$candidate" -c 'import sys; sys.exit(sys.version_info[0] != 3)' </dev/null >/dev/null 2>&1; then
        exec "$candidate" -B -I "${SCRIPT_DIR}/../orchestrator/signal_evaluation.py" "$@"
    fi
done

if [[ -z "${TRIAGE_DIRECTIVES_ROOT:-}" && ! -L "$HOME/.triage-directives" && ! -e "$HOME/.triage-directives" ]]; then
    echo "SEAT=assente"
    exit 0
fi
echo "SEAT=irraggiungibile"
echo "REPORT|⚠ Direttive del triage: senza Python 3 la sede delle direttive non si legge, e nessuna direttiva viene applicata."
