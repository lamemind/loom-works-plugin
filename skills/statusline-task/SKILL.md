---
name: statusline-task
description: Manage the loom-works active-task widget (📌 $LOOM_TASK) in the user's global Claude Code statusLine script. Default mode patches it in; token `unpatch` removes it. Idempotent, marker-based.
allowed-tools: Bash(*), Read, Edit, AskUserQuestion
---

Questa skill gestisce sulla **statusline globale** il widget `📌 Tnn`, che mostra la task della sessione letta da `$LOOM_TASK` (binding per sessione, per esempio lo spawn di `deck-run`). Il task file viene cercato nel progetto della sessione (`workspace.project_dir`) per mostrare lo slug intero e il glifo di `Progress`. Senza `$LOOM_TASK` il widget non compare.

Il widget è **self-contained inline**, cioè non dipende da `${CLAUDE_PLUGIN_ROOT}`, che nel contesto statusLine NON viene espansa, ed è delimitato da **sentinel markers**: per questo la patch è idempotente e l'unpatch è deterministico.

## Modo

La skill ha due modi, che operano sullo stesso file con gli stessi marker:

- **patch** (default): inserisce il widget.
- **unpatch**: rimuove il widget. Si attiva se le Note utente contengono il token `unpatch` (o una richiesta esplicita di rimozione).

## 0. Risolvi il target (entrambi i modi)

```bash
TARGET=$(${CLAUDE_PLUGIN_ROOT}/scripts/statusline/resolve-target.sh) && echo "target: $TARGET"
```

- **exit 2/3** (nessuna statusLine, oppure un command inline senza file `.sh`): NON inventare nulla. In patch riferisci che non esiste uno script statusline a cui applicare la patch e fermati (oppure, solo se l'utente lo chiede, proponi di crearne uno minimale). In unpatch non c'è niente da rimuovere: riferiscilo e fermati.
- **ok**: prosegui con il modo scelto.

---

## Modo patch

### 1. Clean slate (rende la patch idempotente)

```bash
${CLAUDE_PLUGIN_ROOT}/scripts/statusline/strip.sh "$TARGET"
```

Lo script rimuove l'eventuale versione precedente del widget e non esegue nulla se il widget è assente. A questo punto reinserisci il widget da zero.

### 2. Leggi e comprendi lo script

Leggi lo script con `Read "$TARGET"` e individua due variabili:

| Cosa | Come | Default tipico |
| --- | --- | --- |
| **Var JSON** | la variabile che cattura lo stdin (`x=$(cat)` / `$(</dev/stdin)`) | `data` |
| **Var output** | la variabile che contiene la stringa finale, stampata da `echo`/`printf` in fondo allo script | `parts` |

### 3. Inserisci il blocco

Leggi il blocco canonico (single source of truth):

```bash
cat ${CLAUDE_PLUGIN_ROOT}/scripts/statusline/task-widget.block.sh
```

Inserisci il blocco con `Edit` **dopo** la cattura del JSON e **prima** dell'assemblaggio dell'output finale. Modifica il blocco SOLO se il target differisce dai default:

- se la var JSON non è `data`, sostituisci `"$data"` nel blocco con la variabile corretta.
- cartella docs: il blocco cerca il task file in `runtime/tasks/` e in `docs/tasks/`. Se la docs-root del progetto è diversa da entrambe (leggila con `"${CLAUDE_PLUGIN_ROOT}/scripts/utils/docs-root.sh"`), aggiungi `"$LW_proj/{docs_root}/tasks"` come primo candidato del loop.
- **non modificare** i marker `# >>> ... >>>` / `# <<< ... <<<`.

### 4. Wire nell'output

Subito prima della stampa finale aggiungi una **riga dedicata**, mai accodata a una riga esistente dello script host, che antepone il widget alla var output con un separatore condizionale:

```bash
parts="${LW_task:+$LW_task | }$parts"   # loom-works:task-widget:wire
```

Sostituisci `parts` con la var output reale. La riga DEVE terminare con il commento `# loom-works:task-widget:wire`, perché il commento è il contratto su cui si basa l'unpatch.

### 5. Test (obbligatorio)

```bash
SL_DIR=$(mktemp -d); mkdir -p "$SL_DIR/runtime/tasks"
echo x > "$SL_DIR/runtime/tasks/T99-smoke.md"
SL_JSON='{"model":{"display_name":"X"},"workspace":{"project_dir":"'"$SL_DIR"'"},"context_window":{"context_window_size":200000,"used_percentage":10}}'
echo "=== env → slug intero (ID risolto al filename) ==="; LOOM_TASK=T99 bash "$TARGET" <<<"$SL_JSON" | grep -o '📌 [^ ]*' || echo "NO 📌 (FAIL)"
echo "=== env → fallback ID grezzo (file assente) ==="; LOOM_TASK=T42 bash "$TARGET" <<<"$SL_JSON" | grep -o '📌 [^ ]*' || echo "NO 📌 (FAIL)"
echo "=== SENZA \$LOOM_TASK ==="; env -u LOOM_TASK bash "$TARGET" <<<"$SL_JSON" | grep -q '📌' && echo "📌 presente (FAIL)" || echo "ok: niente 📌"
rm -rf "$SL_DIR"
```

Risultato atteso: con la variabile d'ambiente e il file → `📌 T99-smoke` (ID risolto nello slug); con la variabile d'ambiente senza il file → `📌 T42` (fallback sull'ID grezzo); senza `$LOOM_TASK` → nessun 📌 e una riga valida.

### 6. Report

Riferisci in forma compatta il target a cui è stata applicata la patch, l'esito del test e una riga d'esempio. Ricorda che il widget si rimuove con `/loom-works:statusline-task unpatch`. Non serve alcun restart.

---

## Modo unpatch

### 1. Strip

```bash
${CLAUDE_PLUGIN_ROOT}/scripts/statusline/strip.sh "$TARGET"
```

Lo script rimuove il blocco marcato (`# >>> ... >>>` → `# <<< ... <<<`) e la wire line (`# loom-works:task-widget:wire`), e il suo output indica se ha rimosso qualcosa o se non c'era nulla da rimuovere.

### 2. Verifica

```bash
grep -c 'loom-works:task-widget' "$TARGET" || true   # atteso: 0
printf '%s' '{"model":{"display_name":"X"},"context_window":{"context_window_size":200000,"used_percentage":10}}' | bash "$TARGET" | grep -q '📌' && echo "📌 ancora presente (FAIL)" || echo "ok: widget rimosso, statusline valida"
```

### 3. Report

Conferma la rimozione e riferisci l'esito del test. Ricorda che il widget si aggiunge di nuovo con `/loom-works:statusline-task`.

---

## Note

- **Globale**: lo script viene eseguito in TUTTE le sessioni e in tutti i progetti. Nelle sessioni senza `$LOOM_TASK` il widget degrada a vuoto, ed è il comportamento corretto.
- **Idempotente**: una patch invocata di nuovo esegue lo strip e il reinserimento, quindi non duplica il widget; un unpatch su un widget assente è un no-op dichiarato.
- **Sicuro**: `strip.sh` rifiuta di modificare il file se trova un begin marker senza end marker (file corrotto), quindi non tronca nulla.
