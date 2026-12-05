#!/usr/bin/env bash
# loom-works — ri-timbra i contratti nel CONTESTO, solo sui turni umani e con una
# cadenza (hook UserPromptSubmit).
#
# stdout -> contesto del modello.
#
# Perche' uno script e non un `cat` diretto di docs/restamp.md: Claude Code chiama
# prompt anche cio' che non ha scritto nessuno — la fine di un comando o di un
# subagent in background, il messaggio di un subagent, il messaggio di un'altra
# sessione. Il restamp contrasta il drift sui turni umani: su quei messaggi ripete
# il contratto senza un turno da proteggere, e il costo cresce col numero di agenti
# invece che col numero di turni.
#
# IL SOLO DISCRIMINANTE E' IL TESTO DI `prompt`. Il payload ha le stesse chiavi per
# umano e macchina, e l'origine del messaggio (`origin.kind`, `commandMode`) sta nel
# transcript, non sullo stdin.
#
# SI SOPPRIME SOLO SU UNA FORMA NOTA, tutto il resto riceve il restamp: stdin vuoto,
# JSON rotto, forma nuova. Il filtro poggia su un testo che il CLI puo' cambiare
# senza avviso, e la direzione del guasto deve restare questa: torna lo spreco, mai
# un umano senza contratto.
#
# I PATTERN CERCANO I BYTE GREZZI DEL JSON: `"prompt":"` senza spazio, l'a capo
# scritto `\n`, le virgolette scritte `\"`. Un prompt umano che CITA una di queste
# forme non matcha, perche' nel JSON le sue virgolette arrivano scritte `\"` e la
# chiave non si ricompone. Chi invece APRE il prompt con una forma nota perde il
# restamp per un turno, ed e' accettato.
#
# NESSUN SOTTOPROCESSO, e la ragione e' il costo: lo script gira a ogni messaggio
# consegnato, e in Git Bash su Windows ogni sottoprocesso e' un fork emulato. Per
# questo niente `jq` per il match e niente `cat`/`$(<file)` per la stampa — e
# `$(<file)` taglierebbe anche l'a capo finale, mentre lo stdout deve essere
# identico al file byte per byte.
#
# Robustezza: nessun set -e, sempre exit 0 — una regola che non arriva non deve
# rompere la sessione.

script_path="${BASH_SOURCE[0]}"
case "$script_path" in
    */*) script_dir="${script_path%/*}" ;;
    *)   script_dir="." ;;
esac
restamp_file="${script_dir}/../../docs/restamp.md"

[ -f "$restamp_file" ] || exit 0

# Il tetto di caratteri limita il costo sui messaggi lunghi: `read` da una pipe legge
# un byte per chiamata, e la decisione dipende solo dall'inizio del `prompt`, che nel
# payload viene dopo i soli campi brevi (id e path). Un `prompt` oltre il tetto non
# matcha e riceve il restamp, che e' la direzione giusta del guasto.
stdin_prefix=''
if [ ! -t 0 ]; then
    IFS= read -r -d '' -n 16384 -t 1 stdin_prefix || true
fi

case "$stdin_prefix" in
    *'"prompt":"<task-notification>\n<task-id>'*) exit 0 ;;
    *'"prompt":"<agent-message from=\"'*)         exit 0 ;;
    *'"prompt":"<cross-session-message from=\"'*) exit 0 ;;
esac

# LA CADENZA: il restamp esce al primo turno umano di una sessione e poi ogni
# RESTAMP_EVERY turni umani. Claude Code salva l'output dell'hook nel transcript
# insieme al messaggio, quindi ogni copia resta nel contesto fino alla compattazione:
# una copia nuova serve solo a riportare il contratto vicino alla fine del contesto,
# e una copia a ogni turno fa crescere il costo col numero dei turni.
#
# Il contatore dei turni umani sta in un file per sessione, in una cartella
# temporanea: è uno stato di questa macchina e di questa conversazione, e la cartella
# di XDG_RUNTIME_DIR, quando esiste, è privata dell'utente. Ogni guasto spinge verso
# la stampa, come il filtro sopra: senza session_id, con un file illeggibile,
# corrotto o non scrivibile, o con un link simbolico al posto del file (in /tmp lo
# può creare un altro utente), il restamp esce a ogni turno.
RESTAMP_EVERY=2
session_re='"session_id":"([0-9A-Za-z_-]+)"'
if [[ "$stdin_prefix" =~ $session_re ]]; then
    state_file="${XDG_RUNTIME_DIR:-${TMPDIR:-/tmp}}/loom-restamp.${BASH_REMATCH[1]}"
    if [[ ! -L "$state_file" ]]; then
        human_turns=''
        { IFS= read -r human_turns < "$state_file"; } 2>/dev/null
        [[ "$human_turns" =~ ^[0-9]{1,9}$ ]] || human_turns=0
        human_turns=$(( 10#$human_turns + 1 ))
        if { printf '%s\n' "$human_turns" > "$state_file"; } 2>/dev/null \
            && (( (human_turns - 1) % RESTAMP_EVERY != 0 )); then
            exit 0
        fi
    fi
fi

restamp_text=''
IFS= read -r -d '' restamp_text < "$restamp_file" || true
printf '%s' "$restamp_text"
exit 0
