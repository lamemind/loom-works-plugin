#!/bin/bash

# Usage: sourcato da lib.sh — chi sourca lib.sh ha anche queste funzioni.
#
# Il registro dei progetti: il file utente
# ${CLAUDE_CONFIG_DIR:-~/.claude}/loom-works/loom-projects.json, che associa
# l'`id` di ogni progetto alla sua cartella assoluta, su Linux e su Windows.
# Contratto: docs/perimeter-format.md §La risoluzione: il registro dei progetti.
#
#   {
#     "projects": {
#       "antfarm": "/home/u/work/antfarm",
#       "loom-works": "/home/u/work/loom-works"
#     }
#   }
#
# Il file e' la fonte della lista dei progetti; il registro dconf che compass
# legge ne e' una copia, dove dconf esiste (scripts/config/). La gemella in
# Python e' in scripts/orchestrator/orchestrator_common.py: due regole di
# risoluzione divergerebbero al primo ritocco, quindi le due copie seguono lo
# stesso contratto e i banchi le collaudano insieme.
#
# Env letto:
# - LOOM_PROJECTS_REGISTRY, il path del file: i banchi puntano a un registro di
#   prova senza toccare quello dell'utente
# - CLAUDE_CONFIG_DIR, la cartella utente di Claude Code (default ~/.claude)
#
# Lettura senza jq e senza sottoprocessi: jq non e' un prerequisito del plugin
# (Git for Windows non lo porta), e la risoluzione gira una volta per membro di
# un perimetro, dove su Git Bash ogni processo figlio costa un fork emulato.
# La lettura regge l'ordine delle chiavi e l'a-capo, non un JSON qualsiasi: il
# file lo scrive lw_projects_register, e un edit a mano che tiene la forma
# dell'oggetto `projects` resta leggibile.

declare -gA _LW_PROJECTS=()

# Il path del file, con la stessa precedenza della lettura.
lw_projects_file() {
    printf '%s\n' "${LOOM_PROJECTS_REGISTRY:-${CLAUDE_CONFIG_DIR:-$HOME/.claude}/loom-works/loom-projects.json}"
}

# Il valore di una stringa JSON come sta nel file → il testo. Copre gli escape
# che un path puo' portare: `\\`, `\/` e `\"`. Il segnaposto \x01 tiene un `\\`
# fuori dalle sostituzioni dopo: senza, `\\/` diventerebbe `\` + `/` → `/`.
_lw_json_unescape() {  # <testo> → REPLY
    local s="$1"
    s="${s//\\\\/$'\x01'}"
    s="${s//\\\//\/}"
    s="${s//\\\"/\"}"
    REPLY="${s//$'\x01'/\\}"
}

_lw_json_escape() {  # <testo> → REPLY
    local s="$1"
    s="${s//\\/\\\\}"
    REPLY="${s//\"/\\\"}"
}

# Popola _LW_PROJECTS (id → cartella) dal file. File assente o senza l'oggetto
# `projects` → mappa vuota, exit 0: un registro che manca e' un registro vuoto.
_lw_projects_load() {
    _LW_PROJECTS=()
    local file="${LOOM_PROJECTS_REGISTRY:-${CLAUDE_CONFIG_DIR:-$HOME/.claude}/loom-works/loom-projects.json}"
    local json="" body key matched raw_value
    local re_block='"projects"[[:space:]]*:[[:space:]]*\{([^}]*)\}'
    local re_pair='"(([^"\\]|\\.)+)"[[:space:]]*:[[:space:]]*"(([^"\\]|\\.)*)"'
    [[ -f "$file" ]] || return 0
    IFS= read -r -d '' json < "$file" || true
    [[ "$json" =~ $re_block ]] || return 0
    body="${BASH_REMATCH[1]}"
    while [[ "$body" =~ $re_pair ]]; do
        matched="${BASH_REMATCH[0]}"; raw_value="${BASH_REMATCH[3]}"
        _lw_json_unescape "${BASH_REMATCH[1]}"
        key="$REPLY"
        _lw_json_unescape "$raw_value"
        [[ -n "$key" && -n "$REPLY" ]] && _LW_PROJECTS["$key"]="$REPLY"
        body="${body#*"$matched"}"
    done
}

# I progetti del registro, uno per riga: `<id><TAB><cartella>`, ordinati per id.
lw_projects_list() {
    local id
    _lw_projects_load
    for id in "${!_LW_PROJECTS[@]}"; do
        printf '%s\t%s\n' "$id" "${_LW_PROJECTS[$id]}"
    done | LC_ALL=C sort
}

# Un campo stringa di primo livello di <root>/.claude/loom-works.json, in
# REPLY; vuoto se il file manca o non porta il campo. Regex e non jq: il campo
# letto qui, `id`, compare una volta sola nello schema
# (templates/loom-works.schema.json).
_lw_config_field() {  # <root> <campo> → REPLY
    local cfg="${1%/}/.claude/loom-works.json" json=""
    local re="\"$2\"[[:space:]]*:[[:space:]]*\"([^\"]*)\""
    REPLY=""
    [[ -f "$cfg" ]] || return 0
    IFS= read -r -d '' json < "$cfg" || true
    [[ "$json" =~ $re ]] && REPLY="${BASH_REMATCH[1]}"
    return 0
}

_lw_config_id() {  # <root> → REPLY
    _lw_config_field "$1" id
}

# La sede delle task del progetto in <root> si legge a cascata: `tasks/`, con la
# lista `tasks/0-tasks.md`, quando quel file esiste; altrimenti `docs/`, con la
# lista `docs/tasks.md` e i task file in `docs/tasks/`. La cascata resta finche'
# l'ultimo progetto del registro non ha spostato le task in `tasks/` (ADR13 di
# factory). Una cartella `tasks/` senza la lista non basta, perche' puo' essere
# una cartella di codice del progetto. Deck e orchestrator ripetono la regola in
# `resolveTasksHome` di loom-deck e in `tasks_list` di orchestrator_common.py.
_lw_tasks_dir_of() {  # <root> → REPLY
    if [[ -f "${1%/}/tasks/0-tasks.md" ]]; then
        REPLY="${1%/}/tasks"
    else
        REPLY="${1%/}/docs/tasks"
    fi
}

_lw_tasks_list_of() {  # <root> → REPLY
    if [[ -f "${1%/}/tasks/0-tasks.md" ]]; then
        REPLY="${1%/}/tasks/0-tasks.md"
    else
        REPLY="${1%/}/docs/tasks.md"
    fi
}

# Un id usato dentro una regex estesa: i caratteri speciali presi alla lettera.
_lw_ere_escape() {  # <testo> → REPLY
    local s="$1" out="" c i
    for (( i=0; i<${#s}; i++ )); do
        c="${s:i:1}"
        case "$c" in
            [.\[\]\(\)\{\}*+?^\$\|\\]) out+="\\${c}" ;;
            *) out+="$c" ;;
        esac
    done
    REPLY="$out"
}

# L'`id` del progetto in <root> (default: la root del progetto corrente).
lw_project_id() {  # [<root>]
    _lw_config_id "${1:-$(lw_find_project_root)}"
    [[ -n "$REPLY" ]] || return 1
    printf '%s\n' "$REPLY"
}

# La cartella del progetto <id>, in REPLY. Exit 1 quando il registro non lo
# conosce, o quando la cartella registrata non dichiara quell'`id`: una
# cartella spostata o riusata da un altro progetto non deve rispondere al posto
# del progetto giusto. Nessun ripiego sulla cartella sorella `../<id>`.
# Legge la mappa gia' caricata: chi risolve piu' id carica una volta sola.
_lw_project_dir() {  # <id> → REPLY
    local want="$1" dir
    dir="${_LW_PROJECTS[$want]:-}"
    REPLY=""
    [[ -n "$dir" ]] || return 1
    _lw_config_id "$dir"
    [[ "$REPLY" == "$want" ]] || { REPLY=""; return 1; }
    REPLY="$dir"
}

lw_project_dir() {  # <id> → cartella; exit 1 se non risolto
    _lw_projects_load
    _lw_project_dir "$1" || return 1
    printf '%s\n' "$REPLY"
}

# Registra <id> → <cartella> nel file, sostituendo una voce con lo stesso id.
#
# SCRIVE SUL FILE A CUI PUNTA IL PATH. Il file, o la cartella
# ~/.claude/loom-works/, puo' essere un symlink verso un repo git che lo
# versiona: un `mv` atomico sul path del symlink lo sostituirebbe con un file
# normale, e il registro si staccherebbe dal repo senza nessun errore. La
# scrittura atomica (file temporaneo + `mv`) avviene quindi accanto al file
# risolto da `realpath`.
#
# Su Windows la cartella si scrive con le barre in avanti e la lettera del
# disco (`C:/Users/…`), la forma che leggono sia il bash di Git sia Python: la
# forma MSYS `/c/…` non la capirebbe Python.
#
# Exit: 0 scritto · 1 argomenti mancanti o scrittura fallita
lw_projects_register() {  # <id> <cartella>
    local id="${1:-}" dir="${2:-}" file target tmp key out
    if [[ -z "$id" || -z "$dir" ]]; then
        echo "ERROR: lw_projects_register: servono <id> e <cartella>" >&2
        return 1
    fi
    dir="${dir%/}"
    if [[ "${OSTYPE:-}" == msys* || "${OSTYPE:-}" == cygwin* ]] && [[ "$dir" =~ ^/([a-zA-Z])(/.*)?$ ]]; then
        dir="${BASH_REMATCH[1]^^}:${BASH_REMATCH[2]:-/}"
    fi
    _lw_projects_load
    _LW_PROJECTS["$id"]="$dir"

    out="{"$'\n'"  \"projects\": {"
    local first=1
    while IFS= read -r key; do
        [[ -n "$key" ]] || continue
        [[ $first -eq 1 ]] && first=0 || out+=","
        _lw_json_escape "$key"; out+=$'\n'"    \"${REPLY}\": "
        _lw_json_escape "${_LW_PROJECTS[$key]}"; out+="\"${REPLY}\""
    done < <(printf '%s\n' "${!_LW_PROJECTS[@]}" | LC_ALL=C sort)
    out+=$'\n'"  }"$'\n'"}"$'\n'

    file="$(lw_projects_file)"
    target="$(realpath -m -- "$file")" || return 1
    mkdir -p "$(dirname "$target")" || return 1
    tmp="${target}.tmp.$$"
    printf '%s' "$out" > "$tmp" || { rm -f "$tmp"; return 1; }
    mv -f "$tmp" "$target" || { rm -f "$tmp"; return 1; }
}
