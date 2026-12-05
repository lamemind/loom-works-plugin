#!/bin/bash
set -euo pipefail

# Usage: register.sh [<project-dir>]     (default: $PWD)
#
# Registra il progetto: scrive id → cartella nel registro dei progetti
# (~/.claude/loom-works/loom-projects.json, scripts/utils/lib-projects.sh) su
# ogni piattaforma, poi, dove dconf esiste, ne deriva la copia per compass in
# /org/lamemind/loom/projects/<id>/. One-shot additivo a `loom-works init`.
# Idempotente (riscrive le stesse chiavi).
#
# Se il registro dei progetti non esiste ancora, prima di crearlo vi trascrive
# i progetti di dconf (reg_migrate_to_projects_file).
#
# Senza jq la validazione dello schema non si puo' fare: il registro dei
# progetti porta solo id e cartella, quindi si scrive lo stesso, e lo script lo
# dice. Con dconf la validazione resta il gate della copia per compass.

HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
# shellcheck source=/dev/null
source "${HERE}/lib-config.sh"

PROJECT_DIR="${1:-$PWD}"
PROJECT_DIR="$(cd "$PROJECT_DIR" && pwd)"

f="$(cfg_file_path "$PROJECT_DIR")"
[[ -f "$f" ]] || die "config assente: $f"
if command -v jq >/dev/null 2>&1; then
    cfg_validate "$f" || die "config non valido: $f"
else
    echo "[register] jq assente: schema del config non validato"
fi

id="$(lw_project_id "$PROJECT_DIR")" || die "campo id assente in $f"

reg_migrate_to_projects_file || die "migrazione da dconf non riuscita"
lw_projects_register "$id" "$PROJECT_DIR" || die "registro dei progetti non scritto: $(lw_projects_file)"
echo "[register] '$id' → registro dei progetti ($(lw_projects_file))"
echo "[register]   dir:      $PROJECT_DIR"

if ! reg_available; then
    echo "[register] dconf assente → nessuna copia per compass"
    exit 0
fi

reg_pull "$PROJECT_DIR" >/dev/null
emoji="$(cfg_field "$f" emoji)"
name="$(cfg_field "$f" name)"

echo "[register] '$id' → registry dconf ($(reg_project_path "$id"))"
echo "[register]   label:    $(cfg_label "$emoji" "$name")"
echo "[register]   surfaces: $(cfg_enabled_surfaces "$f" | tr '\n' ' ')"
echo "[register]   launch:   $(cfg_launch_count "$f") voce/i"

defsurface="$(cfg_field "$f" defaultSurface)"
echo "[register]   default:  ${defsurface:-terminal (implicito)}"
