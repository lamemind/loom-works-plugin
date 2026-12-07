---
name: pull-repos
description: Aggiorna dal remote il cappello e i submodule (registro: .gitmodules, nessuna lista a mano) e sblocca gli inbox branch trovati su main: la presenza È la prova del merge. Non è presidiata.
allowed-tools: Bash(*), Read, Write, Edit, Glob, Grep
model: sonnet
---

**Docs root** — il primo passo, da eseguire prima di ogni altra cosa:

```bash
"${CLAUDE_PLUGIN_ROOT}/scripts/utils/docs-root.sh"
```

Usa il valore restituito ovunque più sotto compaia `{docs_root}`.

Scarichi il lavoro altrui e **sblocchi** gli inbox di branch che il merge ha portato su main. Non rivolgi nessuna domanda all'utente.

## 1. Pull — il registro è `.gitmodules`

```bash
git pull --ff-only 2>&1 || echo "RED FLAG: pull non fast-forward sul cappello"
git config -f .gitmodules --get-regexp path | awk '{print $2}'
```

Esegui il comando seguente per ogni submodule elencato (nessuna lista viene scritta a mano, perché un registro parallelo diverge al primo add):

```bash
git -C <submodule> pull --ff-only 2>&1 || echo "RED FLAG: <submodule>"
```

## 2. Sblocco — la presenza su main È la prova del merge

Il marker di un inbox creato su un branch contiene `branch:<nome>`: l'indice segnala l'inbox come valido solo per chi lavora su quel branch, e il file non diventa `drainable`. Se l'inbox si trova adesso nel working tree di main, il merge è avvenuto: non serve confrontare liste di branch né chiedere chi ha eseguito il merge. La procedura è identica sia quando il merge arriva dal remote sia quando viene eseguito in locale.

Esegui il comando seguente per ogni file di `{docs_root}/inbox/` il cui marker contiene `branch:` (la colonna BRANCH di `doc-metrics --inbox` non è vuota):

```bash
"${CLAUDE_PLUGIN_ROOT}/scripts/docs/inbox.sh" marker --file <path> --unset branch --set drainable
```

Il comando modifica la sola riga 3 e mai le nozioni: è l'invariante che la primitiva rende strutturale. Se il comando termina con exit 1 (file malformato), riporta una red flag nel report e salta il file.

## 3. Chiusura

```bash
source "${CLAUDE_PLUGIN_ROOT}/scripts/utils/lib.sh"
paths=("{docs_root}/inbox/")
if [[ -d "{docs_root}/reference" ]]; then
    "${CLAUDE_PLUGIN_ROOT}/scripts/docs/build-index.sh" --docs-root "{docs_root}"
    paths+=("{docs_root}/reference/INDEX.md")
fi
lw_git_add_n_commit "docs(pull): <N> inbox sbloccati" "${paths[@]}"
lw_git_push
```

`INDEX.md` viene aggiunto alla pathspec solo se `{docs_root}/reference` esiste: in un progetto la cui documentazione si trova in un corpus di gruppo la cartella manca, `build-index.sh` non ha niente da indicizzare e `lw_git_add_n_commit` rifiuta con exit 4 una pathspec che nomina un path assente.

Se non c'è niente da committare (zero sblocchi), non eseguire nessun commit. Il report elenca i repo su cui è stato eseguito il pull (e quali sono in red flag) e gli inbox sbloccati.
