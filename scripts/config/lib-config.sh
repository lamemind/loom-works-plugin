#!/bin/bash

# Sourced da register.sh / refresh.sh
#
# Modello: runtime/project/project-config-architecture.md
#   - File config .claude/loom-works.json  = source of truth CONFIG (portabile)
#   - Registro dei progetti ~/.claude/loom-works/loom-projects.json = la LISTA dei
#     progetti (id → cartella), su ogni piattaforma (scripts/utils/lib-projects.sh)
#   - Registry dconf /org/lamemind/loom/    = copia per compass, derivata dal
#     registro dei progetti e dai file config, dove dconf esiste (macchina-locale)
#   - label DERIVATA "{emoji} {name}", mai scritta nel file. `owner` resta nel
#     file e nel registry come metadato organizzativo, ma nessun consumer lo legge.
#   - nessun profilo Ptyxis: chi apre una tab del progetto la lancia sul profilo
#     di default, e la chiave del canale stato è l'`id` del progetto
#
# Modello surface:
#   - TRACKED (rigide): claude, deck → mappa `surfaces` bool. Match finestra + stato.
#   - LAUNCH (custom): lista `launch` di voci {emoji, label?, command?, windows?}.
#     Comando shell arbitrario con cwd=project root; fire-once, niente match/stato.
#     `command` è il comando di Linux, `windows` quello di Windows (letto dal solo
#     deck): una voce ne porta almeno uno.

_LIBCFG_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
# shellcheck source=/dev/null
source "${_LIBCFG_DIR}/../utils/lib.sh"

REG_ROOT="/org/lamemind/loom"
REG_PROJECTS="${REG_ROOT}/projects"

# Un valore stringa dconf è un GVariant single/double-quoted. Emoji/owner/name
# non contengono apici in condizioni normali → single-quote. Se il valore
# contiene un apice singolo (es. un command di `launch[]` con un argomento
# quotato), si passa a double-quote con escape, il formato che dconf stesso usa.

gv_str() {  # <raw-string> → literal GVariant quotato
    local s="$1"
    if [[ "$s" == *\'* ]]; then
        s="${s//\\/\\\\}"   # backslash prima
        s="${s//\"/\\\"}"   # poi double-quote
        printf '"%s"' "$s"
    else
        printf "'%s'" "$s"
    fi
}

gv_unwrap() {  # <dconf-read-output> → raw string (inverso esatto di gv_str)
    local v="$1"
    if [[ "$v" == \'*\' ]]; then
        v="${v#\'}"; v="${v%\'}"
    elif [[ "$v" == \"*\" ]]; then
        v="${v#\"}"; v="${v%\"}"
        # Ordine inverso a gv_str, altrimenti un `gv_str "$(gv_unwrap …)"` (ciclo
        # read-modify-write) ri-escaperebbe ciò che è già escapato e i backslash
        # raddoppierebbero a ogni passaggio. Solo il ramo double-quote: quello
        # single-quote non escapa nulla neanche in scrittura.
        v="${v//\\\"/\"}"
        v="${v//\\\\/\\}"
    fi
    printf '%s' "$v"
}

cfg_file_path() {  # <project-dir> → path del file config
    echo "${1%/}/.claude/loom-works.json"
}

cfg_validate() {  # <json-file> → 0 valido, 1 invalido (messaggio su stderr)
    local f="$1"
    [[ -f "$f" ]] || { echo "config non trovato: $f" >&2; return 1; }
    command -v jq >/dev/null 2>&1 || { echo "jq assente (validazione impossibile)" >&2; return 1; }
    jq -e '
        (.id|type)=="string" and ((.id|length)>0) and
        (.emoji|type)=="string" and
        (.owner|type)=="string" and
        (.name|type)=="string" and
        (.surfaces|type)=="object" and
        ((.launch // []) | (type=="array") and all(.[];
            ((.emoji|type)=="string") and ((.emoji|length)>0) and
            ((has("command") | not) or (((.command|type)=="string") and ((.command|length)>0)))))
    ' "$f" >/dev/null 2>&1 || { echo "config invalido (schema): $f" >&2; return 1; }
    # launch: una voce porta almeno un comando, `command` (Linux) o `windows`
    # (Windows). Check SEPARATO per nominare le voci. Di `windows` conta solo che
    # sia una stringa non vuota quando manca `command`: il tipo lo controlla il
    # deck, il solo che lo legge, perché un rifiuto qui per un refuso farebbe
    # skippare l'intero progetto in refresh.sh.
    local nocmd
    nocmd="$(jq -r '[(.launch // []) | to_entries[]
        | select(((.value.command|type)=="string" and (.value.command|length)>0)
              or ((.value.windows|type)=="string" and (.value.windows|length)>0) | not)
        | "launch[\(.key)]"] | join(", ")' "$f")"
    nocmd="${nocmd%$'\r'}"
    if [[ -n "$nocmd" ]]; then
        echo "config invalido: ${nocmd} senza command né windows (serve almeno uno dei due): $f" >&2; return 1
    fi
    # defaultSurface (opzionale): enum chiuso claude|deck|terminal. Check SEPARATO dal
    # blocco jq sopra per poter nominare il valore incriminato — un typo qui sarebbe
    # altrimenti muto (il consumer degrada a terminal senza dire perché).
    # NOTA: si valida solo il DOMINIO, non la coerenza con `surfaces`. Nominare una
    # surface disabilitata NON invalida la config (disabilitarla è legittimo, e un
    # fail qui farebbe skippare l'intero progetto in refresh.sh): degrada il consumer.
    local ds; ds="$(jq -r '.defaultSurface // empty' "$f")"
    case "$ds" in
        ''|claude|deck|terminal) ;;
        *) echo "config invalido: defaultSurface='$ds' fuori enum (claude|deck|terminal): $f" >&2; return 1 ;;
    esac
    # order (opzionale): intero (gap-by-10). Check separato per nominare il valore:
    # un non-intero scritto in dconf produrrebbe un tipo GVariant diverso (double)
    # e un parse ambiguo lato consumer.
    if ! jq -e '(.order == null) or ((.order|type)=="number" and (.order == (.order|floor)))' "$f" >/dev/null 2>&1; then
        echo "config invalido: order=$(jq -c '.order' "$f") non è un intero: $f" >&2; return 1
    fi
    # purgeDays (opzionale): soglia in giorni della potatura periodica del deck,
    # intero >= 1. Un valore fuori forma spegnerebbe il giro in silenzio, perché
    # il deck lo legge come chiave assente: qui lo si nomina.
    if ! jq -e '(.purgeDays == null) or ((.purgeDays|type)=="number" and (.purgeDays == (.purgeDays|floor)) and (.purgeDays >= 1))' "$f" >/dev/null 2>&1; then
        echo "config invalido: purgeDays=$(jq -c '.purgeDays' "$f") non è un intero >= 1: $f" >&2; return 1
    fi
}

cfg_field() {  # <json-file> <top-level-field> → valore scalare
    jq -r --arg k "$2" '.[$k] // empty' "$1"
}

cfg_enabled_surfaces() {  # <json-file> → kind TRACKED abilitati, uno per riga
    jq -r '.surfaces // {} | to_entries[] | select(.value==true) | .key' "$1"
}

cfg_launch_count() {  # <json-file> → numero di voci launch
    jq '(.launch // []) | length' "$1"
}

cfg_label() {  # <emoji> <name> → label derivata
    printf '%s %s' "$1" "$2"
}

reg_available() { command -v dconf >/dev/null 2>&1; }

reg_project_path() { echo "${REG_PROJECTS}/$1"; }

reg_set() {  # <id> <key> <gvariant-value-già-quotato>
    dconf write "$(reg_project_path "$1")/$2" "$3"
}

reg_get() {  # <id> <key> → raw string
    gv_unwrap "$(dconf read "$(reg_project_path "$1")/$2" 2>/dev/null || echo '')"
}

reg_list_projects() {  # id registrati, uno per riga
    dconf list "${REG_PROJECTS}/" 2>/dev/null | sed 's:/$::' | sed '/^$/d'
}

reg_write_surfaces() {  # <id> <kind...> → scrive array GVariant 'as' delle surface abilitate
    local id="$1"; shift
    local path; path="$(reg_project_path "$id")/surfaces"
    if [[ $# -eq 0 ]]; then
        dconf write "$path" "@as []"
        return 0
    fi
    local arr="[" first=1 k
    for k in "$@"; do
        [[ $first -eq 1 ]] && first=0 || arr+=", "
        arr+="$(gv_str "$k")"
    done
    arr+="]"
    dconf write "$path" "$arr"
}

# Scrive le surface LAUNCH nel registry come sottoalbero indicizzato launch/<j>/{emoji,label,command}.
# Reset del sottoalbero prima di riscrivere → nessuna entry stale se il numero di voci cala.
# Una voce senza `command` (solo `windows`) non entra: compass lancia `command` su
# Linux e non conosce `windows`. Gli indici <j> restano contigui, perché contano le
# sole voci scritte: compass ordina per indice e non deve vedere buchi.
reg_write_launch() {  # <id> <json-file>
    local id="$1" f="$2"
    local base; base="$(reg_project_path "$id")/launch"
    dconf reset -f "${base}/" 2>/dev/null || true
    local n i j=0 emoji label command
    n="$(cfg_launch_count "$f")"
    for (( i=0; i<n; i++ )); do
        command="$(jq -r --argjson i "$i" '.launch[$i].command // empty' "$f")"
        [[ -n "$command" ]] || continue
        emoji="$(jq -r --argjson i "$i" '.launch[$i].emoji' "$f")"
        label="$(jq -r --argjson i "$i" '.launch[$i].label // .launch[$i].command' "$f")"
        dconf write "${base}/${j}/emoji"   "$(gv_str "$emoji")"
        dconf write "${base}/${j}/label"   "$(gv_str "$label")"
        dconf write "${base}/${j}/command" "$(gv_str "$command")"
        j=$((j+1))
    done
}

# Pull: legge il file config di <project-dir> e scrive il registry. Usa l'id
# DAL FILE (non dalla dir). Echoes l'id su stdout. Base comune di register/refresh.
reg_pull() {  # <project-dir> → id (o 1 su config invalido)
    local dir f id emoji owner name
    dir="${1%/}"
    f="$(cfg_file_path "$dir")"
    cfg_validate "$f" || return 1
    id="$(cfg_field "$f" id)"
    emoji="$(cfg_field "$f" emoji)"
    owner="$(cfg_field "$f" owner)"
    name="$(cfg_field "$f" name)"
    reg_set "$id" emoji "$(gv_str "$emoji")"
    reg_set "$id" owner "$(gv_str "$owner")"
    reg_set "$id" name  "$(gv_str "$name")"
    reg_set "$id" dir   "$(gv_str "$dir")"
    local -a surfaces
    mapfile -t surfaces < <(cfg_enabled_surfaces "$f")
    reg_write_surfaces "$id" "${surfaces[@]}"
    reg_write_launch "$id" "$f"
    # docsRoot (opzionale): sottocartella che contiene tasks.md. Fatto PER-PROGETTO
    # cross-membro → derivato nel registry, così deck/compass lo leggono senza toccare
    # i settings di Claude. Presente nel file → scrive; assente → reset (no stale).
    local docsroot; docsroot="$(cfg_field "$f" docsRoot)"
    if [[ -n "$docsroot" ]]; then
        reg_set "$id" docsRoot "$(gv_str "$docsroot")"
    else
        dconf reset "$(reg_project_path "$id")/docsRoot" 2>/dev/null || true
    fi
    # defaultSurface (opzionale): surface aperta dal bottone-nome in compass.
    # Assente → reset, così il consumer applica il suo default (terminal) e non
    # resta agganciato a un valore vecchio dopo che è stato tolto dal file.
    local defsurface; defsurface="$(cfg_field "$f" defaultSurface)"
    if [[ -n "$defsurface" ]]; then
        reg_set "$id" defaultSurface "$(gv_str "$defsurface")"
    else
        dconf reset "$(reg_project_path "$id")/defaultSurface" 2>/dev/null || true
    fi
    # order (opzionale): posizione nel blocco loom di compass. Intero non quotato
    # → dconf lo tipizza int32. Assente → reset (no stale), il consumer mette il
    # progetto in coda alfabetica.
    local order; order="$(cfg_field "$f" order)"
    if [[ -n "$order" ]]; then
        reg_set "$id" order "$order"
    else
        dconf reset "$(reg_project_path "$id")/order" 2>/dev/null || true
    fi
    echo "$id"
}

# La migrazione al registro dei progetti, eseguita una volta: quando il file
# manca, trascrive i progetti che oggi stanno in dconf, prima che chiunque lo
# crei. La chiamano register.sh e refresh.sh, il primo dei due che crea il
# file: se register.sh lo creasse col solo progetto che registra, la migrazione
# non partirebbe piu' e gli altri progetti di dconf resterebbero fuori dalla
# lista senza nessun avviso.
#
# Un progetto la cui cartella non dichiara l'`id` di dconf non entra: la
# risoluzione lo rifiuterebbe comunque, e la riga lo dice.
reg_migrate_to_projects_file() {  # → una riga per progetto saltato e una di sintesi
    local file id dir count=0
    file="$(lw_projects_file)"
    [[ -f "$file" ]] && return 0
    reg_available || return 0
    while read -r id; do
        [[ -n "$id" ]] || continue
        dir="$(reg_get "$id" dir)"
        if [[ -z "$dir" ]]; then
            echo "[migrazione] $id: nessuna dir in dconf → non trascritto"
            continue
        fi
        _lw_config_id "$dir"
        if [[ "$REPLY" != "$id" ]]; then
            echo "[migrazione] $id: $dir non dichiara l'id $id → non trascritto"
            continue
        fi
        lw_projects_register "$id" "$dir" || return 1
        count=$((count + 1))
    done < <(reg_list_projects)
    echo "[migrazione] $count progetti trascritti da dconf in $file"
}
