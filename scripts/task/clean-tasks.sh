#!/bin/bash

# =============================================================================
# clean-tasks.sh - Purge task ON-DEMAND per ID/range (qualsiasi stato, qualsiasi eta')
# Usage: clean-tasks.sh [--docs-root <path>] [--apply] <SPEC>...
#
# SPEC:
#   Tnn          id singolo            (es. T15)
#   Tnn-Tmm      range inclusivo       (es. T15-T20)
#   Tnn-mm       range shorthand       (es. T15-20)
#
# Dry-run di default: elenca i target con stato [Done]/[NOT Done], senza modifiche,
# ed emette una riga SUMMARY machine-readable.
# Con --apply: elimina task file + folder dot-prefixed + riga tasks.md, un commit
# per task. NON filtra per stato ne' per eta': pota qualunque ID indicato.
# La folder resta, e il dry-run lo dice, se un'altra task fuori dall'invocazione
# la dichiara o ne cita il nome, o se il campo Folder non ha la forma
# .YY-MM-DD-slug. Una folder rimasta perche' usata parte col purge dell'ultima
# task che la usa (riga `Folder released:` nel commit).
# Una task con materiale 💎 nella folder (## Materiale) non parte: resta intera,
# le altre partono. Con --ignored-files skip una task la cui folder in partenza
# contiene file ignorati o non tracciati resta intera, e le altre partono.
# Exit: 0 tutte eliminate · 1 errore · 2 gate --ignored-files · 3 almeno una task
# rifiutata per il materiale 💎 · 4 almeno una task rimasta per file ignorati o
# non tracciati (solo con skip) e nessuna rifiutata per 💎.
#
# La POLICY di conferma (chiedere quando ci sono NON-Done) vive nella skill, non
# qui. Per cleanup per ETA' (Done > N giorni) usa cleanup-done-tasks.sh.
# =============================================================================

set -euo pipefail

APPLY=0
IGNORED_MODE=""   # "" | keep | purge | skip — come gestire i file ignored/untracked in una task folder
SPECS=()

while [[ $# -gt 0 ]]; do
    case "$1" in
        --docs-root)     LOOM_DOCS_ROOT="$2"; shift 2 ;;
        --apply)         APPLY=1; shift ;;
        --ignored-files) IGNORED_MODE="${2:?--ignored-files requires keep|purge|skip}"; shift 2 ;;
        [A-Za-z]*)       SPECS+=("$1"); shift ;;
        *)               echo "ERROR: argomento sconosciuto: $1" >&2; exit 1 ;;
    esac
done

if [[ -n "$IGNORED_MODE" && "$IGNORED_MODE" != "keep" && "$IGNORED_MODE" != "purge" && "$IGNORED_MODE" != "skip" ]]; then
    echo "ERROR: --ignored-files accetta 'keep', 'purge' o 'skip' (dato: ${IGNORED_MODE})" >&2
    exit 1
fi

if [[ ${#SPECS[@]} -eq 0 ]]; then
    echo "ERROR: nessuno SPEC task (es. T15, T15-T20, T15-20)" >&2
    exit 1
fi

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
source "${SCRIPT_DIR}/../utils/lib.sh"

# Read an OPTIONAL '- **Label**: value' field from a task file.
# Empty string (exit 0) when absent — safe under `set -euo pipefail`.
# Returns ONLY the first whitespace-delimited token of the value (path / SHA):
# an inline annotation after it — e.g. `Folder: .26-06-16-cat (condivisa con T19)`
# — is dropped. The old `tr -d '[:space:]'` collapsed such a note INTO the path
# (`.26-06-16-cat(condivisaconT19)`) → nonexistent dir → folder silently skipped
# → orphaned folder with no warning. First-token extraction fixes that.
read_field() {  # read_field <file> <label>
    grep -m1 "^- \*\*$2\*\*:" "$1" 2>/dev/null | sed 's/^[^:]*: *//' | awk '{print $1; exit}' || true
}

PROJECT_ROOT="$(lw_find_project_root)"
DOCS_ROOT="$(lw_docs_root)"
TASKS_FILE="${PROJECT_ROOT}/${DOCS_ROOT}/tasks.md"
TASKS_DIR="${PROJECT_ROOT}/${DOCS_ROOT}/tasks"

if [[ ! -f "$TASKS_FILE" ]]; then
    echo "ERROR: tasks.md non trovato: ${TASKS_FILE}" >&2
    exit 1
fi

# Remove a task's Overview row from tasks.md — solo quella, confinata alla
# sezione `## Tasks Overview`. L'Execution Plan e' design scritto a mano e nessuno
# script lo pota: il token della task resta nelle catene del grafo e nelle celle
# Cross Deps finche' qualcuno lo toglie a mano. Un `sed "/\b<id>\b/d"` sul file
# intero cancellerebbe anche la riga Overview di un'altra task il cui titolo
# nomina l'id, lasciandone il task file senza riga.
# Leaves the file staged (git add); the caller owns the commit.
# Identica a cleanup-done-tasks.sh per garantire comportamento uniforme.
remove_task_from_tasksmd() {  # <task_id>
    local id="$1"
    awk -v tid="$id" '
        /^## Tasks Overview/ { in_s=1 }
        /^## / && !/^## Tasks Overview/ { in_s=0 }
        in_s && $0 ~ ("^\\| *"tid" *\\|") { next }
        { print }
    ' "$TASKS_FILE" > "${TASKS_FILE}.tmp"
    mv "${TASKS_FILE}.tmp" "$TASKS_FILE"
    git -C "$PROJECT_ROOT" add "$TASKS_FILE"
}

# Stato Done/open dal campo Progress (✔️ o "Done at" => done).
task_status() {  # <task_file> -> "done" | "open"
    local line
    line=$(grep -m1 '^- \*\*Progress\*\*:' "$1" 2>/dev/null || true)
    if [[ "$line" == *"✔️"* || "$line" == *"Done at"* ]]; then
        echo "done"
    else
        echo "open"
    fi
}

# 0 se l'ID ha una riga nella Tasks Overview (anche senza file: orfana).
row_exists() {  # <task_id>
    awk -v tid="$1" '
        /^## Tasks Overview/ { in_s=1 }
        /^## / && !/^## Tasks Overview/ { in_s=0 }
        in_s && $0 ~ ("^\\| *"tid" *\\|") { found=1 }
        END { exit !found }
    ' "$TASKS_FILE"
}

# ---- Expand SPECs to a unique ordered ID list --------------------------------

REQ_IDS=()
add_id() {  # <id>
    local id="$1" e
    for e in "${REQ_IDS[@]:-}"; do
        [[ "$e" == "$id" ]] && return 0
    done
    REQ_IDS+=("$id")
}

for spec in "${SPECS[@]}"; do
    SPEC_UC="${spec^^}"
    if [[ "$SPEC_UC" =~ ^([A-Z]+)([0-9]+)-([A-Z]*)([0-9]+)$ ]]; then
        pfx="${BASH_REMATCH[1]}"; start="${BASH_REMATCH[2]}"
        epfx="${BASH_REMATCH[3]}"; end="${BASH_REMATCH[4]}"
        if [[ -n "$epfx" && "$epfx" != "$pfx" ]]; then
            echo "ERROR: range con prefissi diversi: ${spec}" >&2; exit 1
        fi
        s=$((10#$start)); e=$((10#$end))
        if [[ $s -gt $e ]]; then
            echo "ERROR: range invertito (${start} > ${end}): ${spec}" >&2; exit 1
        fi
        for ((i=s; i<=e; i++)); do add_id "$(printf '%s%02d' "$pfx" "$i")"; done
    elif [[ "$SPEC_UC" =~ ^([A-Z]+)([0-9]+)$ ]]; then
        add_id "$(printf '%s%02d' "${BASH_REMATCH[1]}" "$((10#${BASH_REMATCH[2]}))")"
    else
        echo "ERROR: SPEC non valido: ${spec} (atteso Tnn | Tnn-Tmm | Tnn-mm)" >&2
        exit 1
    fi
done

# ---- Resolve each requested ID -----------------------------------------------

CANDIDATES=()   # id|status|task_file|rel_folder (root-relative, vuoto = nessuna folder su disco)
ORPHANS=()      # id  (riga presente, file assente)
MISSING=()      # id  (nessun file, nessuna riga)
declare -A FOLDER_STAYS=()   # id -> perche' la folder resta; assente = parte con la task

for id in "${REQ_IDS[@]}"; do
    task_file=$(ls "${TASKS_DIR}/${id}-"*.md 2>/dev/null | head -1 || true)
    if [[ -n "$task_file" && -f "$task_file" ]]; then
        status=$(task_status "$task_file")
        folder_field=$(read_field "$task_file" "Folder")
        rel_folder=""
        if [[ -n "$folder_field" ]]; then
            # Stessa normalizzazione di lw_folder_declarers: via `./` e un `/` finale.
            rel_folder="${folder_field#./}"; rel_folder="${rel_folder%/}"
            if [[ ! -d "${PROJECT_ROOT}/${rel_folder}" ]]; then
                rel_folder=""
            elif ! lw_folder_shape_ok "$rel_folder"; then
                # `Folder: .` sarebbe la project root: una folder fuori forma non si tocca.
                rel_folder="$folder_field"
                FOLDER_STAYS[$id]="non ha la forma .YY-MM-DD-slug"
            fi
        fi
        CANDIDATES+=("${id}|${status}|${task_file}|${rel_folder}")
    elif row_exists "$id"; then
        ORPHANS+=("$id")
    else
        MISSING+=("$id")
    fi
done

# ---- Folder lasciate sul disco da un purge precedente ------------------------
# Una folder rimasta perche' una task che restava la usava parte col purge
# dell'ultima task che la usa. Quella task la nomina nel testo (lw_folder_cited),
# e la folder parte con lei solo se un commit di purge l'ha registrata in
# `Folder kept:` (lw_folder_kept) e se nessuna task che resta la usa (sotto).
# Senza il record la folder non e' mai stata di una task: una scratch folder di
# scratch-new citata da una task che parte resta.
declare -A LEFT=()   # id -> folder registrate che la task nomina, separate da spazio
if [[ ${#CANDIDATES[@]} -gt 0 ]]; then
    declare -A BYFILE=() OWN=()
    tfs=(); named=()
    for c in "${CANDIDATES[@]}"; do
        id="${c%%|*}"; rest="${c#*|}"; rest="${rest#*|}"; tf="${rest%%|*}"; rf="${rest#*|}"
        tfs+=("$tf"); BYFILE[${tf##*/}]="$id"; OWN[$id]="$rf"
    done
    while IFS=$'\t' read -r nf nbase; do
        id="${BYFILE[$nbase]}"
        [[ "$nf" != "${OWN[$id]}" && -d "${PROJECT_ROOT}/${nf}" ]] && lw_folder_shape_ok "$nf" || continue
        named+=("${id} ${nf}")
    done < <(lw_folder_cited "${tfs[@]}")
    if [[ ${#named[@]} -gt 0 ]]; then
        declare -A KEPT=()
        while IFS= read -r kf; do KEPT[$kf]=1; done < <(lw_folder_kept)
        for n in "${named[@]}"; do
            id="${n%% *}"; nf="${n#* }"
            if [[ -n "${KEPT[$nf]:-}" ]]; then LEFT[$id]+="${LEFT[$id]:+ }${nf}"; fi
        done
    fi
fi

# ---- Materiale 💎: la task che lo porta non parte ----------------------------
# Una voce di `## Materiale` con 💎 marca un oggetto da portare fuori dalla
# folder prima della chiusura, e checkpoint-task non chiude la task finche'
# l'oggetto resta li'. Qui il controllo e' la rete per le task chiuse prima di
# quella regola: una task in partenza con un oggetto marcato nella propria
# folder, o in una folder lasciata che nomina, e' rifiutata: task file, folder e
# riga restano, le altre task partono. Il controllo vale anche quando la folder resta perche' un'altra task la
# usa (sotto): il segno 💎 sta solo nel task file che parte, e la folder partirebbe
# poi con l'ultima task che la usa senza che nessuno l'abbia letto. Una folder
# fuori forma non parte mai e non si guarda.
# Nessun flag la scavalca: si sblocca spostando l'oggetto o togliendo 💎.
declare -A PROTECTED=()   # id -> oggetti marcati a rischio, separati da ", "
if [[ ${#CANDIDATES[@]} -gt 0 ]]; then
    for c in "${CANDIDATES[@]}"; do
        id="${c%%|*}"; rest="${c#*|}"; rest="${rest#*|}"; tf="${rest%%|*}"; rf="${rest#*|}"
        watch=(${LEFT[$id]:-})
        if [[ -n "$rf" && -z "${FOLDER_STAYS[$id]:-}" ]]; then watch=("$rf" ${watch[@]+"${watch[@]}"}); fi
        marked=""
        for f in ${watch[@]+"${watch[@]}"}; do
            while IFS= read -r p; do marked+="${marked:+, }${p}"; done < <(lw_folder_protected "$tf" "$f")
        done
        if [[ -n "$marked" ]]; then PROTECTED[$id]="$marked"; fi
    done
fi

# ---- Folder usate da una task che resta --------------------------------------
# Una folder e' usata da ogni task che la dichiara nel campo Folder o che ne cita
# il nome nel testo. Una folder usata da una task che resta (fuori da questa
# invocazione, o rifiutata per 💎) resta sul disco e in git: parte la task, non il
# materiale, e il commit registra la folder in `Folder kept:`. Resta anche fuori
# dal gate e da --ignored-files, che decidono dei file che una folder in partenza
# lascerebbe: keep metterebbe in git i suoi ignorati, purge la cancellerebbe.
# La dichiarazione si confronta per prefisso di path (lw_folder_overlaps): una
# task che resta con `.26-x/sub` tiene in vita `.26-x`, che `git rm -rf`
# porterebbe via intera. La citazione si confronta sul nome intero
# (lw_folder_citers) e sbaglia solo per eccesso. Una folder usata solo da task
# che partono qui si toglie con la prima.
# Una folder lasciata (sopra) che nessuna task che resta usa parte con la prima
# task in partenza che la nomina, e il commit la dichiara in `Folder released:`.
#
# Con --ignored-files skip (sotto) l'assegnazione si ripete: una task che resta
# per i file non tracciati usa le sue folder come una che resta per 💎.
declare -A GOES=()       # id -> folder che partono con la task, separate da spazio
declare -A RELEASED=()   # id -> le folder lasciate fra queste
declare -A DIRTY=()      # id -> la folder con file non tracciati che la tiene intera (skip)
declare -A SHAPE_STAYS=()
for id in "${!FOLDER_STAYS[@]}"; do SHAPE_STAYS[$id]="${FOLDER_STAYS[$id]}"; done

stays_whole() {  # <id> → 0 se la task resta intera (💎 o file non tracciati)
    [[ -n "${PROTECTED[$1]:-}" || -n "${DIRTY[$1]:-}" ]]
}

assign_folders() {
    GOES=(); RELEASED=(); FOLDER_STAYS=()
    local k c id rest tf rf f users declared cited
    for k in "${!SHAPE_STAYS[@]}"; do FOLDER_STAYS[$k]="${SHAPE_STAYS[$k]}"; done
    [[ ${#CANDIDATES[@]} -gt 0 ]] || return 0
    local leaving=() folders=""
    for c in "${CANDIDATES[@]}"; do
        id="${c%%|*}"; rest="${c#*|}"; rest="${rest#*|}"; tf="${rest%%|*}"; rf="${rest#*|}"
        ! stays_whole "$id" || continue
        leaving+=("$tf")
        if [[ -n "$rf" && -z "${FOLDER_STAYS[$id]:-}" ]]; then folders+="${rf}"$'\n'; fi
        for f in ${LEFT[$id]:-}; do folders+="${f}"$'\n'; done
    done
    declared="$(lw_folder_declarers "$TASKS_DIR" ${leaving[@]+"${leaving[@]}"})"
    cited="$(lw_folder_citers "$TASKS_DIR" "$folders" ${leaving[@]+"${leaving[@]}"})"
    local -A TAKEN=()   # folder -> gia' assegnata a una task in partenza
    for c in "${CANDIDATES[@]}"; do
        id="${c%%|*}"; rf="${c##*|}"
        [[ -n "$rf" && -z "${FOLDER_STAYS[$id]:-}" ]] && ! stays_whole "$id" || continue
        users="$(lw_folder_users "$rf" "$declared" "$cited")"
        if [[ -n "$users" ]]; then FOLDER_STAYS[$id]="$users"; else GOES[$id]="$rf"; TAKEN[$rf]=1; fi
    done
    for c in "${CANDIDATES[@]}"; do
        id="${c%%|*}"
        ! stays_whole "$id" || continue
        for f in ${LEFT[$id]:-}; do
            [[ -z "${TAKEN[$f]:-}" && -z "$(lw_folder_users "$f" "$declared" "$cited")" ]] || continue
            TAKEN[$f]=1
            GOES[$id]+="${GOES[$id]:+ }${f}"
            RELEASED[$id]+="${RELEASED[$id]:+ }${f}"
        done
    done
}
assign_folders

# ---- --ignored-files skip: la task con file non tracciati resta intera -------
# Una task che porterebbe via una folder con file che `git rm` non rimuove
# resta intera, come una rifiutata per 💎, e le altre partono. La decisione sui
# file, keep o purge, resta a chi lancia la potatura a mano. Una task che resta
# usa le sue folder: l'assegnazione si rifà dopo ogni task marcata, e una
# folder che partiva anche con un'altra task ora resta per quella. Le task che
# restano possono solo crescere, quindi il giro finisce.
if [[ "$IGNORED_MODE" == "skip" ]]; then
    while :; do
        grew=0
        for c in "${CANDIDATES[@]}"; do
            id="${c%%|*}"
            ! stays_whole "$id" || continue
            for f in ${GOES[$id]:-}; do
                [[ -e "${PROJECT_ROOT}/${f}" ]] || continue
                surv="$(lw_folder_survivors "$f")"
                [[ -n "$surv" ]] || continue
                DIRTY[$id]="${f} ($(printf '%s\n' "$surv" | grep -c .) file)"
                grew=1
                break 2
            done
        done
        [[ $grew -eq 1 ]] || break
        assign_folders
    done
fi

# ` [⚠ N ignored/untracked]` quando la folder lascerebbe file che git rm non toglie.
survivors_note() {  # <rel_folder>
    local surv
    surv="$(lw_folder_survivors "$1")"
    [[ -z "$surv" ]] || printf ' [⚠ %s ignored/untracked]' "$(printf '%s\n' "$surv" | grep -c .)"
}

# ---- Report ------------------------------------------------------------------

non_done=0
echo "Target on-demand:"

if [[ ${#CANDIDATES[@]} -gt 0 ]]; then
    for c in "${CANDIDATES[@]}"; do
        id="${c%%|*}"; rest="${c#*|}"; st="${rest%%|*}"; rest="${rest#*|}"; tf="${rest%%|*}"; rf="${rest#*|}"
        tag="[Done]"
        if [[ "$st" == "open" ]]; then tag="[NOT Done]"; non_done=$((non_done+1)); fi
        folder_info=""
        if [[ -n "${PROTECTED[$id]:-}" ]]; then
            folder_info=" · protetta: 💎 ${PROTECTED[$id]}"
        elif [[ -n "${DIRTY[$id]:-}" ]]; then
            folder_info=" · resta: file ignorati o non tracciati in ${DIRTY[$id]}"
        elif [[ -n "${FOLDER_STAYS[$id]:-}" ]]; then
            folder_info=" · folder ${rf} resta (${FOLDER_STAYS[$id]})"
        elif [[ -n "$rf" ]]; then
            folder_info=" + folder ${rf}$(survivors_note "$rf")"
        fi
        for f in ${RELEASED[$id]:-}; do
            folder_info+=" + folder ${f} (ultima task che la usa)$(survivors_note "$f")"
        done
        echo "   ${id}  ${tag}  $(basename "$tf")${folder_info}"
    done
fi

for oid in "${ORPHANS[@]:-}"; do
    [[ -n "$oid" ]] && echo "   ${oid}  [orphan row]  (file assente, rimuovo solo la riga)"
done

for mid in "${MISSING[@]:-}"; do
    [[ -n "$mid" ]] && echo "   ${mid}  [missing]  (nessun file, nessuna riga — skip)"
done

echo ""
echo "SUMMARY candidates=${#CANDIDATES[@]} non_done=${non_done} orphans=${#ORPHANS[@]} missing=${#MISSING[@]} protected=${#PROTECTED[@]} untracked=${#DIRTY[@]}"

if [[ ${#CANDIDATES[@]} -eq 0 && ${#ORPHANS[@]} -eq 0 ]]; then
    echo "-> niente da rimuovere"
    exit 0
fi

if [[ $APPLY -eq 0 ]]; then
    echo ""
    if [[ ${#PROTECTED[@]} -gt 0 ]]; then
        echo "-> ${#PROTECTED[@]} task protette da materiale 💎 nella folder: con --apply restano intere (exit 3)"
    fi
    if [[ ${#DIRTY[@]} -gt 0 ]]; then
        echo "-> ${#DIRTY[@]} task con file ignorati o non tracciati nella folder: con --apply restano intere (exit 4)"
    fi
    echo "-> dry-run: nessuna modifica (aggiungi --apply per eseguire)"
    exit 0
fi

# ---- Apply: delete + commit per task -----------------------------------------

# ---- Gate: task folder con file ignored/untracked ----------------------------
# `git rm -rf` non rimuove i file ignorati/untracked di una folder: sopravvivono
# su disco (il .gitignore che li nascondeva sparisce → "riemergono"). Se il
# chiamante non ha indicato come gestirli, fallisci PRIMA di qualsiasi modifica.
if [[ -z "$IGNORED_MODE" ]]; then
    gate_hit=0
    for c in "${CANDIDATES[@]}"; do
        id="${c%%|*}"
        for f in ${GOES[$id]:-}; do
            [[ -e "${PROJECT_ROOT}/${f}" ]] || continue
            surv="$(lw_folder_survivors "$f")"
            [[ -n "$surv" ]] || continue
            if [[ $gate_hit -eq 0 ]]; then
                echo "" >&2
                echo "ERROR: task folder con file che 'git rm' non rimuove (ignored/untracked):" >&2
                gate_hit=1
            fi
            echo "  ${f}/" >&2
            printf '%s\n' "$surv" | sed 's#^#    - #' >&2
        done
    done
    if [[ $gate_hit -eq 1 ]]; then
        echo "" >&2
        echo "Il chiamante deve indicare come gestirli, poi rilanciare --apply con:" >&2
        echo "  --ignored-files keep    → secondo commit che PRESERVA quei file in git" >&2
        echo "  --ignored-files purge   → rm secco della folder (path assoluto, guardato)" >&2
        exit 2
    fi
fi

# Riconcilia le righe orfane (file gia' assente: rimuovi solo la riga dangling).
if [[ ${#ORPHANS[@]} -gt 0 ]]; then
    for id in "${ORPHANS[@]}"; do
        echo ""
        echo "--- reconcile orphan ${id} ---"
        remove_task_from_tasksmd "$id"
        lw_git_add_n_commit "$(printf 'chore(tasks): reconcile orphan row %s (file already absent)' "$id")" "$TASKS_FILE"
        echo "-> riga orfana rimossa + commit: ${id}"
    done
fi

for c in "${CANDIDATES[@]}"; do
    id="${c%%|*}"; rest="${c#*|}"; st="${rest%%|*}"; rest="${rest#*|}"; tf="${rest%%|*}"; rf="${rest#*|}"
    slug=$(basename "$tf" .md); slug="${slug#${id}-}"
    stays="${FOLDER_STAYS[$id]:-}"

    if [[ -n "${PROTECTED[$id]:-}" ]]; then
        echo ""
        echo "--- rifiuto ${id} (${st}) ---"
        echo "-> protetta: 💎 ${PROTECTED[$id]} — task file, riga e folder restano"
        echo "   per eliminarla: sposta l'oggetto fuori dalla folder, o togli 💎 dalla sua voce di ## Materiale"
        continue
    fi

    if [[ -n "${DIRTY[$id]:-}" ]]; then
        echo ""
        echo "--- salto ${id} (${st}) ---"
        echo "-> resta: file ignorati o non tracciati in ${DIRTY[$id]} — task file, riga e folder restano"
        echo "   per eliminarla: rilancia senza skip e scegli --ignored-files keep o purge"
        continue
    fi

    echo ""
    echo "--- purge ${id} (${st}) ---"

    # keep: PRIMA di qualsiasi git rm, snapshotta in un commit dedicato i file che
    # sopravviverebbero al purge (ignored/untracked). Cosi' restano recuperabili da
    # quel commit; poi il purge sotto li elimina dal disco insieme al resto (ora
    # tracciati). A prescindere dalla scelta, i file NON restano in locale — keep
    # li conserva solo in git history, purge li perde. Una folder che resta non
    # parte, e non ha niente da snapshottare.
    if [[ "$IGNORED_MODE" == "keep" ]]; then
        for f in ${GOES[$id]:-}; do
            [[ -e "${PROJECT_ROOT}/${f}" && -n "$(lw_folder_survivors "$f")" ]] || continue
            git -C "$PROJECT_ROOT" add -f -- "$f"
            git -C "$PROJECT_ROOT" commit -m "$(printf 'chore(tasks): keep ignored files of %s before purge (%s)' "$id" "$f")" -- "$f"
            echo "-> keep: snapshot file ignored/untracked in commit dedicato (${f}/)"
        done
    fi

    # Remove task file
    rel_tf="${DOCS_ROOT}/tasks/$(basename "$tf")"
    git -C "$PROJECT_ROOT" rm -f "$rel_tf"
    echo "-> rimosso: ${rel_tf}"

    # Remove folders — la sua, se parte con la task, e quelle che la task lascia
    # come ultima che le usa, se sono ancora su disco.
    # Task che condividono la stessa Folder partendo insieme si portano dietro lo
    # STESSO path: la prima la rimuove, la seconda la trova gia' sparita.
    # Una folder senza file tracciati (vuota, o con soli non tracciati sotto
    # `purge`) non va a `git rm`: lw_folder_purge lo sa. I tracciati si leggono
    # prima, perche' decidono se la folder entra nel commit e nel suo body.
    if [[ -n "$stays" ]]; then
        echo "-> folder resta: ${rf}/ (${stays})"
    fi
    purged=()
    for f in ${GOES[$id]:-}; do
        if [[ ! -e "${PROJECT_ROOT}/${f}" ]]; then
            echo "-> folder gia' rimossa da una task che la condivide: ${f}/"
            continue
        fi
        tracked="$(git -C "$PROJECT_ROOT" ls-files --cached -- "$f")"
        rc=0; lw_folder_purge "$f" || rc=$?
        case $rc in
            0) echo "-> rimossa folder: ${f}/" ;;
            5) echo "-> ⚠ folder rimasta sul disco: ${f}/ — contiene file che git non elenca (es. una .git): guardala e toglila a mano" ;;
            *) echo "ERROR: rimozione della folder fallita: ${f}/" >&2; exit 1 ;;
        esac
        if [[ -n "$tracked" ]]; then purged+=("$f"); fi
    done

    # Remove the Overview row from tasks.md
    remove_task_from_tasksmd "$id"
    echo "-> rimossa riga tasks.md: ${id}"

    # Commit (subject parlante su stato: Done vs forced)
    if [[ "$st" == "done" ]]; then
        subject=$(printf 'chore(tasks): purge %s (%s) — on-demand' "$id" "$slug")
        status_label="Done"
    else
        subject=$(printf 'chore(tasks): purge %s (%s) — on-demand (NOT Done, forced)' "$id" "$slug")
        status_label="NOT Done"
    fi

    msg="${subject}

Purged (restore: git checkout <this-commit>~1 -- <path>):
  - ${rel_tf}"
    for f in ${purged[@]+"${purged[@]}"}; do msg+=$'\n'"  - ${f}/"; done
    msg+=$'\n'"Status at purge: ${status_label}"
    if [[ -n "$stays" ]]; then msg+=$'\n'"Folder kept: ${rf}/ (${stays})"; fi
    for f in ${RELEASED[$id]:-}; do msg+=$'\n'"Folder released: ${f}/ (ultima task che la usava)"; done

    # Pathspec: task file, folder rimosse con file tracciati, tasks.md. Un `git rm`
    # stagia la cancellazione, ma il commit la prende dal perimetro, non
    # dall'indice intero.
    lw_git_add_n_commit "$msg" "$rel_tf" "$TASKS_FILE" ${purged[@]+"${purged[@]}"}
    echo "-> commit: ${subject}"
done

refused=""; skipped=""
for c in "${CANDIDATES[@]}"; do
    id="${c%%|*}"
    if [[ -n "${PROTECTED[$id]:-}" ]]; then refused+="${refused:+, }${id}"; fi
    if [[ -n "${DIRTY[$id]:-}" ]]; then skipped+="${skipped:+, }${id}"; fi
done
echo ""
echo "-> completato: $(( ${#CANDIDATES[@]} - ${#PROTECTED[@]} - ${#DIRTY[@]} )) task purgate, ${#ORPHANS[@]} righe orfane riconciliate"
if [[ -n "$refused" ]]; then echo "-> rifiutate: ${refused} — materiale 💎 nella folder"; fi
if [[ -n "$skipped" ]]; then echo "-> rimaste: ${skipped} — file ignorati o non tracciati nella folder"; fi
if [[ -n "$refused" ]]; then exit 3; fi
if [[ -n "$skipped" ]]; then exit 4; fi
