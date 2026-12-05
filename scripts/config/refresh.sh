#!/bin/bash
set -euo pipefail

# Usage: refresh.sh
#
# Deriva il registry dconf dal registro dei progetti: per ogni progetto di
# ~/.claude/loom-works/loom-projects.json rilegge <dir>/.claude/loom-works.json
# e aggiorna la sua copia in /org/lamemind/loom/projects/. Ripetibile,
# additiva: un progetto che sta in dconf e non nel file resta com'e', perche'
# un deregister non esiste ancora. Progetti con file assente, invalido o con
# un altro id → skip.
#
# Se il registro dei progetti non esiste ancora, prima vi trascrive i progetti
# di dconf (reg_migrate_to_projects_file): e' la migrazione, una volta sola.
# Senza dconf non scrive niente ed esce 0, con una riga che lo dice.

HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
# shellcheck source=/dev/null
source "${HERE}/lib-config.sh"

if ! reg_available; then
    echo "[refresh] dconf assente → noop"
    exit 0
fi

reg_migrate_to_projects_file || die "migrazione da dconf non riuscita"

count=0
skipped=0
while IFS=$'\t' read -r id dir; do
    [[ -z "$id" ]] && continue
    f="$(cfg_file_path "$dir")"
    if [[ ! -f "$f" ]]; then
        echo "[refresh] $id: file config assente ($f) → skip"
        skipped=$((skipped + 1))
        continue
    fi
    _lw_config_id "$dir"
    if [[ "$REPLY" != "$id" ]]; then
        echo "[refresh] $id: $f dichiara l'id '${REPLY}' → skip"
        skipped=$((skipped + 1))
        continue
    fi
    if reg_pull "$dir" >/dev/null; then
        echo "[refresh] $id → aggiornato"
        count=$((count + 1))
    else
        echo "[refresh] $id: config invalido → skip"
        skipped=$((skipped + 1))
    fi
done < <(lw_projects_list)

echo "[refresh] fatto: $count aggiornati, $skipped skippati"
