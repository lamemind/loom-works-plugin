#!/bin/bash

# Usage: init.sh [--force]
#
# Crea (solo se assenti):
#   tasks/0-tasks.md                  (da templates/tasks-skeleton.md)
#   tasks/                            (dir)
#   .claude/settings.json             (solo la regola di permesso sulla cache plugin)
#   .gitignore                        (riga .claude/loom/headless/)
#
# Stampa in coda TASKS_LIST=<path della lista, relativo a PROJECT_ROOT>.
#
# NB: l'identità di progetto .claude/loom-works.json (che è anche il marker di
# project-root per lib.sh) è creata dallo step 1b della skill init (bootstrap
# interattivo), non da questo script.
#
# Un progetto che ha ancora la lista in docs/tasks.md, senza tasks/0-tasks.md,
# resta com'e': le task si spostano in tasks/ con `git mv`, che conserva la
# storia dei file (ADR13 di factory), e init completa solo la sede esistente.
#
# Idempotente: file/dir esistenti NON sono sovrascritti.
# Opzione --force: rigenera la lista anche se presente (distruttivo).
#
# Env:
#   PROJECT_ROOT (default: $PWD) — root del progetto target
#   CLAUDE_PLUGIN_ROOT           — root del plugin (per trovare i template)

set -euo pipefail

FORCE=0
while [[ $# -gt 0 ]]; do
    case "$1" in
        --force) FORCE=1; shift ;;
        *) break ;;
    esac
done

PROJECT_ROOT="${PROJECT_ROOT:-$PWD}"
if [[ ! -f "${PROJECT_ROOT}/tasks/0-tasks.md" && -f "${PROJECT_ROOT}/docs/tasks.md" ]]; then
    TASKS_DIR="${PROJECT_ROOT}/docs/tasks"
    TASKS_LIST="${PROJECT_ROOT}/docs/tasks.md"
else
    TASKS_DIR="${PROJECT_ROOT}/tasks"
    TASKS_LIST="${PROJECT_ROOT}/tasks/0-tasks.md"
fi
PLUGIN_ROOT="${CLAUDE_PLUGIN_ROOT:-$(cd "$(dirname "$0")/../.." && pwd)}"

TEMPLATES="${PLUGIN_ROOT}/templates"

log() { echo "[loom-works:init] $*"; }

create_dir() {
    local dir="$1"
    if [[ -d "$dir" ]]; then
        log "dir exists: ${dir#$PROJECT_ROOT/}"
    else
        mkdir -p "$dir"
        log "created dir: ${dir#$PROJECT_ROOT/}"
    fi
}

copy_template() {
    local src="$1"
    local dest="$2"
    local label="${dest#$PROJECT_ROOT/}"

    if [[ -f "$dest" && "$FORCE" -ne 1 ]]; then
        log "file exists (skip): $label"
        return 0
    fi
    if [[ ! -f "$src" ]]; then
        log "ERROR template missing: $src"
        return 1
    fi
    # Il modo della copia lo fissa init, non il sorgente: un file creato da `cp`
    # eredita i bit del template, e un template finito eseguibile in git
    # (succede: un markdown 100755 non lo segnala nessuno) farebbe nascere
    # eseguibile il tasks.md di ogni progetto inizializzato. Il chmod
    # copre anche --force su un file già esistente, dove `cp` tiene il modo di dest.
    cp "$src" "$dest"
    chmod 644 "$dest"
    log "wrote: $label"
}

# Le sessioni e i subagent aprono i contratti del plugin sotto
# ${CLAUDE_PLUGIN_ROOT}/docs/. Quel path sta
# nella cache del plugin, cioè FUORI dalla working directory del progetto: senza una
# regola che lo copra la Read cade sotto approvazione, e chi gira non presidiato NON si
# ferma — prosegue senza il contratto, e il suo esito si legge come legittimo.
#
# IL PATH NON DEVE PORTARE IL NUMERO DI VERSIONE. Una regola concessa a mano da un
# «non chiedere più» nasce version-pinned (…/loom-works/7.1.2/**) e muore al primo
# bump, riportando il guasto dopo che sembrava risolto. Si scrive quindi sul segmento
# stabile, e la tilde resta letterale: Claude Code la espande, così la regola non porta
# l'home di chi ha lanciato init e resta valida per ogni utente del repo.
ensure_cache_permission() {
    local settings="${PROJECT_ROOT}/.claude/settings.json"
    local regola

    # Derivata dal plugin root vivo, non cablata: se il marketplace o il nome del
    # plugin cambiano, la regola li segue. Fuori dalla cache (esecuzione dal repo
    # sorgente) il path derivato non avrebbe senso → si usa quello canonico.
    if [[ "$PLUGIN_ROOT" == */plugins/cache/* ]]; then
        regola="Read($(dirname "${PLUGIN_ROOT#"$HOME"}" | sed 's|^|~|')/**)"
    else
        regola='Read(~/.claude/plugins/cache/lamemind/loom-works/**)'
    fi

    if ! command -v jq > /dev/null; then
        log "WARN jq assente: aggiungi a mano in .claude/settings.json → $regola"
        return 0
    fi

    mkdir -p "${PROJECT_ROOT}/.claude"
    [[ -f "$settings" ]] || echo '{}' > "$settings"

    if jq -e --arg r "$regola" '.permissions.allow // [] | index($r)' "$settings" > /dev/null; then
        log "permission exists (skip): $regola"
        return 0
    fi

    local tmp="${settings}.tmp.$$"
    if jq --arg r "$regola" '.permissions.allow = ((.permissions.allow // []) + [$r])' \
         "$settings" > "$tmp"; then
        mv "$tmp" "$settings"
        log "permission added: $regola"
    else
        rm -f "$tmp"
        log "WARN .claude/settings.json non parsabile: aggiungi a mano → $regola"
    fi
}

log "project root: $PROJECT_ROOT"
log "plugin root:  $PLUGIN_ROOT"

create_dir "$TASKS_DIR"

copy_template "${TEMPLATES}/tasks-skeleton.md" "$TASKS_LIST"

ensure_cache_permission

grep -qxF '.claude/loom/headless/' "${PROJECT_ROOT}/.gitignore" 2>/dev/null \
    || echo '.claude/loom/headless/' >> "${PROJECT_ROOT}/.gitignore"

log "done."
echo "TASKS_LIST=${TASKS_LIST#"${PROJECT_ROOT}/"}"
