#!/bin/bash

# Usage: checkpoint-task-commit.sh [--docs-root <dir>] [--task <id>] [--doc-message "<msg>"] "commit message" -- <path>...
# Env:   PROJECT_ROOT (default: $PWD)
#
# Doppio commit: i file doc-nozione (sotto <docs-root>/ ma fuori da tasks.md e
# tasks/) finiscono in un commit separato "docs(...)". Codice + task tracking
# (task file, tasks.md) restano nel commit "checkpoint(...)". Se non ci sono
# file doc-nozione il comportamento resta a commit singolo.
#
# Perimetro del commit: la pathspec dopo `--`, obbligatoria. Entrano solo quei
# path piu' il task file. Il worktree non appartiene a una task: ospita N sessioni,
# ognuna sulla sua, e l'indice tiene anche lo stage delle altre. Lo script non
# puo' distinguere il suo dal loro, quindi l'unica fonte della lista e' il
# chiamante. Senza pathspec esce 1 prima di toccare qualunque file: nessun
# `git add -A`, nessun commit.
#
# Un path della pathspec che non sta ne' sul disco, ne' nell'indice, ne' in HEAD
# fa uscire 1 allo stesso punto, col path nominato su stderr: nessuno dei due
# commit parte. Il controllo copre codice e doc insieme perche' i commit sono due
# in sequenza, e quello della primitiva fermerebbe solo il secondo, dopo il primo.
#
# Le righe `-> commit N (…, K path): <sha>` contano i file entrati nel commit,
# non i path dichiarati. Lo sha sta in coda: checkpoint-task lo legge da li'.
#
# Ogni commit porta la propria pathspec (lw_git_add_n_commit): cio' che era in
# stage prima e fuori perimetro resta in stage, non entra.
#
# Chiusura (Progress ✔️ nel task file, non in HEAD) con un oggetto 💎 di
# `## Materiale` ancora nella task folder: exit 3, nessun commit, campo Progress
# riportato a quello di HEAD.

TASK_ID_ARG=""
DOC_MESSAGE=""
while [[ $# -gt 0 ]]; do
    case "$1" in
        --docs-root) LOOM_DOCS_ROOT="$2"; shift 2 ;;
        --task) TASK_ID_ARG="$2"; shift 2 ;;
        --doc-message) DOC_MESSAGE="$2"; shift 2 ;;
        *) break ;;
    esac
done

COMMIT_MESSAGE="${1:?Usage: checkpoint-task-commit.sh [--task <id>] [--doc-message \"<msg>\"] \"commit message\" -- <path>...}"
shift

SCOPE_SPEC=()
if [[ "${1:-}" == "--" ]]; then
    shift
    SCOPE_SPEC=("$@")
elif [[ $# -gt 0 ]]; then
    echo "ERROR: argomenti dopo il messaggio: la pathspec va introdotta da '--'" >&2
    exit 1
fi

PROJECT_ROOT="${PROJECT_ROOT:-$PWD}"

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
# shellcheck source=../utils/lib.sh
source "${SCRIPT_DIR}/../utils/lib.sh"

TASK_FILE=""
TASK_ID=""
TASK_SRC=""

if RESOLVED="$(lw_resolve_task "$TASK_ID_ARG")"; then
    eval "$RESOLVED"
elif [[ -n "$TASK_ID_ARG" ]]; then
    # Un id chiesto esplicitamente e non risolvibile e' un errore duro: chi lo ha
    # passato sa quale task vuole, committare "quella sbagliata ma qualcosa" sarebbe
    # peggio del fallimento. Senza arg si prosegue: il commit del codice non deve
    # dipendere dall'esistenza di un binding (lw_resolve_task ha gia' loggato perche').
    exit 1
fi

# Senza pathspec l'unico perimetro conoscibile sarebbe "tutto" (git add -A), che
# rastrellerebbe nel commit il lavoro delle altre sessioni sullo stesso worktree.
if [[ ${#SCOPE_SPEC[@]} -eq 0 ]]; then
    echo "ERROR: pathspec assente. Il worktree ospita altre sessioni e lo script non sa quali file sono tuoi: passali dopo '--'." >&2
    echo "       es: checkpoint-task-commit.sh --task ${TASK_ID:-Txx} \"msg\" -- src/a.ts src/b.ts" >&2
    exit 1
fi

# Prima del controllo 💎 e della timbratura `Done at`: lo script esce senza aver
# scritto nel task file, e lo stesso refuso da' lo stesso errore anche a worktree
# pulito, dove l'uscita `no changes to commit` lo nasconderebbe.
if ! ABSENT="$(lw_paths_absent "${SCOPE_SPEC[@]}")"; then
    lw_report_absent_paths "checkpoint-task-commit.sh" "$ABSENT"
    exit 1
fi

# Chiusura con materiale 💎 nella task folder: rifiutata. 💎 su una voce di
# `## Materiale` vuol dire «portalo fuori prima di chiudere»: l'oggetto si sposta
# mentre la sessione ha ancora in contesto a cosa serve, non settimane dopo,
# quando la potatura rifiuterebbe la task a ogni giro. Il controllo scatta sulla
# chiusura, cioe' quando il task file porta Progress ✔️ e HEAD no: un checkpoint
# su una task gia' chiusa, come un riesame doc, non chiude niente. Il campo
# Progress torna quello di HEAD, cosi' la ✔️ scritta dal chiamante non entra nel
# commit di un'altra skill. Vale anche per il task file di un perimetro
# orchestrabile, che checkpoint-perimeter chiude con questo script.
if [[ -n "$TASK_FILE" && -f "$TASK_FILE" ]]; then
    PROGRESS_NOW="$(grep -m1 '^- \*\*Progress\*\*:' "$TASK_FILE" || true)"
    PROGRESS_HEAD="$(git -C "$(dirname "$TASK_FILE")" show "HEAD:./$(basename "$TASK_FILE")" 2>/dev/null \
        | grep -m1 '^- \*\*Progress\*\*:' || true)"
    if [[ "$PROGRESS_NOW" == *"✔️"* && "$PROGRESS_HEAD" != *"✔️"* ]]; then
        MARKED="$(lw_folder_protected "$TASK_FILE" "$(lw_task_folder "$TASK_FILE")")"
        if [[ -n "$MARKED" ]]; then
            echo "ERROR: chiusura rifiutata — materiale 💎 ancora nella task folder:" >&2
            printf '%s\n' "$MARKED" | sed 's/^/  - /' >&2
            echo "       sposta l'oggetto fuori dalla folder e aggiorna la sua voce di ## Materiale, o togli 💎; poi rilancia" >&2
            if [[ -n "$PROGRESS_HEAD" ]]; then
                PH="$PROGRESS_HEAD" awk '!done && /^- \*\*Progress\*\*:/ { print ENVIRON["PH"]; done = 1; next } { print }' \
                    "$TASK_FILE" > "${TASK_FILE}.tmp" && cat "${TASK_FILE}.tmp" > "$TASK_FILE"
                rm -f "${TASK_FILE}.tmp"
                echo "       campo Progress riportato a quello di HEAD: ${PROGRESS_HEAD#*: }" >&2
            fi
            exit 3
        fi
    fi
fi

CURRENT_BRANCH=$(lw_current_branch)
CURRENT_SHA=$(lw_current_sha)

# Normalizza drift Progress: il modello a volte chiude la task con "✔️ 100%"
# invece di "✔️ Done" (idioma percentuale del campo Progress). Replace secco
# prima del commit: il file viene committato corretto.
if [[ -n "$TASK_FILE" && -f "$TASK_FILE" ]]; then
    sed -i '0,/^- \*\*Progress\*\*:/s|^\(- \*\*Progress\*\*:\) ✔️ 100%|\1 ✔️ Done|' "$TASK_FILE"
    DONE_DATE=$(date +%Y-%m-%d)
    sed -i '0,/^- \*\*Progress\*\*:/s|^\(- \*\*Progress\*\*:\) ✔️ Done$|\1 ✔️ Done at '"${DONE_DATE}"'|' "$TASK_FILE"
fi

STATUS=$(lw_git_status_porcelain)

if [[ -z "$STATUS" ]]; then
    echo "-> no changes to commit (SHA: ${CURRENT_SHA})"
    exit 0
fi

cd "$PROJECT_ROOT" || exit 1

declare -A SEEN=()
SCOPE=()
add_scope() {  # <path>
    local p="$1"
    [[ -z "$p" ]] && return 0
    if [[ "$p" == /* ]]; then
        p="$(realpath -m --relative-to="$PROJECT_ROOT" "$p")"
    fi
    p="${p#./}"
    [[ -n "${SEEN[$p]:-}" ]] && return 0
    SEEN["$p"]=1
    SCOPE+=("$p")
}

for p in "${SCOPE_SPEC[@]}"; do add_scope "$p"; done
# Il task file entra sempre: porta la timbratura Done at e i marker Doc Impact,
# e il chiamante non deve ricordarsi di elencarlo.
if [[ -n "$TASK_FILE" && -f "$TASK_FILE" ]]; then
    add_scope "$TASK_FILE"
fi
echo "-> perimetro dichiarato: ${#SCOPE[@]} path (l'indice altrui resta in stage)"

DOCS_ROOT="$(lw_docs_root)"
DOC_FILES=()
CODE_FILES=()
for f in "${SCOPE[@]}"; do
    if [[ "$f" == "${DOCS_ROOT}/"* \
          && "$f" != "${DOCS_ROOT}/tasks.md" \
          && "$f" != "${DOCS_ROOT}/tasks/"* ]]; then
        DOC_FILES+=("$f")
    else
        CODE_FILES+=("$f")
    fi
done

COMMIT1_DONE=0
if [[ ${#CODE_FILES[@]} -gt 0 ]]; then
    lw_git_add_n_commit "$COMMIT_MESSAGE" "${CODE_FILES[@]}"
    case $? in
        0) COMMIT1_SHA=$(lw_current_sha); COMMIT1_DONE=1 ;;
        2) echo "-> nessuna modifica sui file codice/tracking" ;;
        *) echo "ERROR: Commit (codice+tracking) fallito" >&2; exit 1 ;;
    esac
else
    echo "-> nessun file codice/tracking nel perimetro"
fi

COMMIT2_DONE=0
if [[ ${#DOC_FILES[@]} -gt 0 ]]; then
    DOC_MESSAGE="${DOC_MESSAGE:-docs(${TASK_ID:-task}): capture nozioni documentali}"
    lw_git_add_n_commit "$DOC_MESSAGE" "${DOC_FILES[@]}"
    case $? in
        0) COMMIT2_SHA=$(lw_current_sha); COMMIT2_DONE=1 ;;
        2) echo "-> nessuna modifica sui file doc-nozione (skip commit doc)" ;;
        *) echo "ERROR: Commit (doc-nozione) fallito" >&2; exit 1 ;;
    esac
fi

if [[ $COMMIT1_DONE -eq 0 && $COMMIT2_DONE -eq 0 ]]; then
    echo "-> nothing committed"
    exit 0
fi

if ! lw_git_push "$CURRENT_BRANCH"; then
    echo "ERROR: Push fallito" >&2
    exit 1
fi

files_in() {  # <sha>
    git -C "$PROJECT_ROOT" diff-tree --root --no-commit-id --name-only -r --no-renames "$1" | wc -l | tr -d ' '
}

if [[ $COMMIT1_DONE -eq 1 ]]; then
    echo "-> commit 1 (codice+tracking, $(files_in "$COMMIT1_SHA") path): ${COMMIT1_SHA}"
fi
if [[ $COMMIT2_DONE -eq 1 ]]; then
    echo "-> commit 2 (doc-nozione, $(files_in "$COMMIT2_SHA") path): ${COMMIT2_SHA}"
fi
