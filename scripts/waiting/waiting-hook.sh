#!/usr/bin/env bash
# loom-works — hook della coda di ciò che aspetta l'utente.
#
#   waiting-hook.sh stop     (Stop) scrive il record della conversazione, con waiting.py
#   waiting-hook.sh prompt   (UserPromptSubmit) toglie il record quando qualcuno risponde
#
# Il formato del record e le regole: docs/waiting-format.md.
#
# STDOUT MUTO: su UserPromptSubmit lo stdout di un hook entra nel contesto del
# modello. EXIT 0 SEMPRE: un hook che fallisce disturba il turno.
#
# `prompt` scatta a ogni messaggio, e in Git Bash su Windows ogni sottoprocesso è
# un fork emulato: lancia il solo `rm`, e solo quando il record c'è.

case "${BASH_SOURCE[0]}" in
    */*) script_dir="${BASH_SOURCE[0]%/*}" ;;
    *)   script_dir="." ;;
esac

[ -t 0 ] && exit 0

if [ "${1:-}" = "stop" ]; then
    # Su Windows `python3` può essere l'alias del Microsoft Store, che esiste ma
    # non esegue niente.
    for candidate in python3 python; do
        if "$candidate" -c 'import sys; sys.exit(sys.version_info[0] != 3)' </dev/null >/dev/null 2>&1; then
            "$candidate" -I "${script_dir}/waiting.py" stop >/dev/null 2>&1
            break
        fi
    done
    exit 0
fi

[ "${1:-}" = "prompt" ] || exit 0

payload=''
IFS= read -r -d '' -n 16384 -t 1 payload || true

session_re='"session_id":"([0-9A-Za-z-]+)"'
[[ "$payload" =~ $session_re ]] || exit 0
record="${HOME}/.local/state/loom-works/waiting/${BASH_REMATCH[1]}.json"
[ -f "$record" ] || exit 0

# Un messaggio automatico lascia il record: nessuno ha risposto. Le tre forme, e il
# perché si cercano i byte grezzi del JSON, sono in scripts/context/restamp.sh. Ogni
# altra forma vale come una risposta.
#
# Fa eccezione il messaggio di un'altra sessione che porta una risposta, dell'utente
# o su delega: la riconosce la prima riga, che le skill scrivono fissa.
case "$payload" in
    *'"prompt":"<task-notification>\n<task-id>'*) exit 0 ;;
    *'"prompt":"<agent-message from=\"'*)         exit 0 ;;
    *'"prompt":"<cross-session-message from=\"'*)
        answer_re='>\\n(Risposte alle segnalazioni di|Risposte al preflight di|Risposta alla tua domanda) '
        [[ "$payload" =~ $answer_re ]] || exit 0
        ;;
esac

rm -f -- "$record" >/dev/null 2>&1
exit 0
