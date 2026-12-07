---
name: set-task-folder
description: Attach a dot-prefixed task folder to an existing task.
allowed-tools: Bash(*), Read, Edit, Glob
model: haiku
---

**Docs root** — primo passo, prima di ogni altra cosa:

```bash
"${CLAUDE_PLUGIN_ROOT}/scripts/utils/docs-root.sh"
```

Lo script stampa la docs-root di **questo** progetto (es. `runtime`; default `docs`). Usa il valore ottenuto ovunque compaia `{docs_root}` nel testo che segue. Il valore è specifico di ogni progetto e viene letto dal file config del progetto in cui lavori: non darlo per scontato e non riprenderlo da un'altra sessione. Lo stato della shell non viene conservato fra un'invocazione di Bash e l'altra: risolvi il valore una volta e riusalo in forma letterale.

> **NOTA**: lo script `set-task-folder.sh` compila **da sé** il campo `**Folder**:` nel task file e aggiunge il task file all'indice di git. La skill non deve modificare il task file a mano.

La skill aggiunge retroattivamente una task folder a una task esistente.

Input utente:
~~~human
$ARGUMENTS
~~~

## Parsing argomenti

Da `$ARGUMENTS` estrai:
- **taskId**: pattern `T\d+` o `D\d+` (opzionale: quando è omesso, viene risolto dalla cascata)
- **`--slug <slug>`**: slug che sostituisce quello di default nel nome canonico (opzionale). Default: lo slug della task, ricavato dal nome del file.

## Flusso

### 1. Risolvi task file

```bash
${CLAUDE_PLUGIN_ROOT}/scripts/task/resolve-task.sh ${taskId}
```

Lo script segue la cascata `arg → $LOOM_TASK`. Un exit code diverso da zero indica che non esiste alcun binding: in quel caso chiedi il task ID.

Leggi `TASK_FILE` con `Read` ed estrai il valore corrente del campo `**Folder**:`. Se il campo è già compilato, avvisa l'utente e chiedi conferma prima di sovrascriverlo.

### 2. Assegna (o riusa) la folder canonical

Il nome canonico è `.YY-MM-DD-slug` e la folder si trova **nella root del progetto** (mai sotto `{docs_root}/tasks/`: il nome che inizia con il punto è solo il nome, e il parent è la root):

```bash
${CLAUDE_PLUGIN_ROOT}/scripts/task/set-task-folder.sh ${TASK_ID} [--slug <slug>]
```

Passa il `TASK_ID` **risolto** allo step 1, non l'argomento grezzo: senza il `TASK_ID`, lo script ripete la cascata per conto proprio e, con una fonte diversa, scriverebbe il campo `**Folder**:` in un altro task file.

Lo script:
- Calcola `DATE=$(date +%y-%m-%d)`
- Compone `FOLDER_NAME=".${DATE}-${slug}"`
- **Non esegue `mkdir`**: assegna il nome, e la directory viene creata con il primo file che ci scrivi. Se la folder canonica esiste già (perché lo script viene rilanciato o perché la folder è stata riempita a mano), la riusa e la aggiunge all'indice di git
- Aggiorna la riga `- **Folder**:` nel task file con il path relativo alla root `./${FOLDER_NAME}`
- Esegue `git add` del task file, e della folder solo se è già su disco (il commit è lasciato al chiamante)
- Stampa `FOLDER_NAME=...` come ultima riga

### 3. Feedback

```
✅ Task folder impostata per ${taskId}
   Folder: ${folder_name}/
   Task file aggiornato: {docs_root}/tasks/${taskId}-*.md
```

## Note

- **CWD invariato**: non eseguire mai `cd` nella folder. Il CWD resta la root del progetto (dove si trova CLAUDE.md).
- **Idempotenza**: una nuova esecuzione della skill sulla stessa task nello stesso giorno riscrive lo stesso campo `**Folder**:` e riusa la folder canonica se è già su disco (senza errori). Con uno slug diverso o in un giorno diverso, il nome cambia.
- **Creazione differita**: la skill non crea la directory. Il campo `**Folder**:` indica dove va salvato il materiale, e la folder viene creata con il primo file: `Write` crea da sé le directory intermedie, mentre da bash occorre eseguire `mkdir -p` sul path già dichiarato nel campo. Chi legge il campo quando la folder non esiste ancora lo interpreta come «nessun materiale prodotto», non come errore.
- **Git**: git non traccia le directory vuote. Finché la folder non contiene un file, non c'è niente da aggiungere all'indice, e per questo motivo la creazione anticipata della folder non portava alcun vantaggio.
</content>
</invoke>
