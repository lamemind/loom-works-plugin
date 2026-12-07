#!/usr/bin/env bash

# Usage: escalate.sh parent <TaskID>
#        escalate.sh request <TaskID> --skill <nome> [--session <sessionId>] [--guide]
#                    < la sezione delle segnalazioni
#        Prima del sottocomando: [--project-root <root>]
#
# L'ingresso di scripts/orchestrator/escalation.py per le skill: trova Python e
# gli passa gli argomenti. Righe stampate ed exit code sono i suoi; il contratto
# sta in docs/escalation-format.md.
#
# Senza Python 3 le segnalazioni restano all'umano, e il report lo dice. Il
# report tace dove la sede delle direttive non e' dichiarata: li' nessun antenato
# potrebbe decidere comunque.

set -uo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

# Su Windows `python3` puo' essere l'alias del Microsoft Store, che esiste ma
# non risponde: il nome non basta, l'interprete si prova.
for candidate in python3 python; do
    if "$candidate" -c 'import sys; sys.exit(sys.version_info[0] != 3)' </dev/null >/dev/null 2>&1; then
        exec "$candidate" -B -I "${SCRIPT_DIR}/../orchestrator/escalation.py" "$@"
    fi
done

if [[ -z "${TRIAGE_DIRECTIVES_ROOT:-}" && ! -L "$HOME/.triage-directives" && ! -e "$HOME/.triage-directives" ]]; then
    echo "REQUEST=nessuna"
    exit 0
fi
echo "REQUEST=rifiutata"
echo "REPORT|⚠ Le segnalazioni aspettano la tua risposta: senza Python 3 la sede delle direttive non si legge, e nessun antenato può deciderle."
