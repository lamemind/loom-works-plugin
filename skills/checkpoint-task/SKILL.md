---
name: checkpoint-task
description: Checkpoint task progress: analyze changes, commit, update tasks.md. Su un'epica o una lista custom lancia checkpoint-perimeter.
allowed-tools: Bash(*), Edit, Read, Write, AskUserQuestion, Skill
---

**Lista delle task** — primo passo, prima di ogni altra cosa:

```bash
"${CLAUDE_PLUGIN_ROOT}/scripts/utils/tasks-paths.sh"
```

Lo script stampa la lista delle task di **questo** progetto (`TASKS_LIST`, cioè `tasks/0-tasks.md` oppure `docs/tasks.md`) e la cartella dei task file (`TASKS_DIR`). Usa i due valori in ogni punto in cui sotto compaiono `{tasks_list}` e `{tasks_dir}`. Lo stato della shell non viene conservato fra un'invocazione Bash e la successiva, quindi ricava i valori una volta sola e riusali in forma letterale.

Il checkpoint registra il progresso della task attiva: aggiorna il task file e `{tasks_list}`, poi esegue un solo commit e il push.

## Note utente
~~~human
$ARGUMENTS
~~~

## Modalità

Estrai da `$ARGUMENTS` l'eventuale **taskId** (pattern `T\d+`), poi risolvi la task:

```bash
${CLAUDE_PLUGIN_ROOT}/scripts/task/resolve-task.sh ${taskId}
```

Il checkpoint è sempre **detached**: la task viene determinata dalla sessione (`$LOOM_TASK`) o dall'argomento, mai dal worktree, che ospita N sessioni parallele, ciascuna con la propria task. Ne derivano due regole. Nessuna analisi del diff: il diff del worktree includerebbe anche il lavoro delle altre sessioni, quindi ricavi i deliverables completati dal contesto della conversazione. Nessun `git add -A`: il comando includerebbe nel commit i file su cui lavorano le altre sessioni, quindi passi tu la lista dei file come pathspec. Vedi `${CLAUDE_PLUGIN_ROOT}/docs/task-management.md` §Detached.

Da qui in avanti `${taskId}` indica il `TASK_ID` **risolto** dallo script, non l'argomento grezzo.

Leggi `TASK_FILE` con `Read`. Se il campo `**Folder**:` è valorizzato, mostra il valore nell'output preceduto da 📁, a solo scopo informativo.

## Epica e lista custom — passa a `checkpoint-perimeter`

Prima di eseguire qualsiasi step del flusso, leggi `Size` dall'header di `TASK_FILE`. Con `Size: Epic`, `Size: Custom` o `Size: Mandate` (il nome precedente) la task è un **perimetro orchestrabile**: non ha codice né DLV propri, e il lavoro si svolge nei membri. Il checkpoint di un perimetro orchestrabile segue un flusso diverso, eseguito da `checkpoint-perimeter`: riallinea la prosa del perimetro a ciò che i membri hanno scritto, senza analisi del diff e senza DLV.

Stampa una sola riga, `→ checkpoint-perimeter ${taskId}`, poi invoca il tool `Skill` con `skill` = `loom-works:checkpoint-perimeter` e `args` = le Note utente **verbatim**: la parola «chiudi», se presente, determina la chiusura del perimetro orchestrabile, e un riassunto la perderebbe. Se le Note utente non contengono un id, anteponi `${taskId}`, così che la sotto-skill risolva lo stesso perimetro orchestrabile. Poi fermati: nessuno degli step seguenti viene eseguito, non viene creato alcun commit e non parte alcun ping TTS; il report e il commit sono compito della sotto-skill.

La regola vale anche per un'epica con DLV propri ancora aperti: `run-task` rifiuta sempre un perimetro orchestrabile, quindi un'epica non produce mai codice da committare in questo flusso.

## Flusso checkpoint

1. **Analisi modifiche**

   Non viene eseguito alcuno script di analisi. Ricava dal contesto della conversazione:
   - quali deliverables della task corrente sono completati
   - quali file devono essere committati (un sottoinsieme di `git status --porcelain`)
   - la sintesi delle modifiche per il Progress Log

2. **Valutazione progresso**
   1. Confronta i file modificati con la **sola** `Deliverables Checklist`
   2. Individua gli item completati
   3. Calcola la nuova percentuale di progresso
   4. Se necessario, chiedi conferma all'utente

   **IMPORTANTE**: ignora la sezione `## Prod Validation`: gli item non spuntati in quella sezione NON bloccano il completamento.

3. **Aggiornamento task documentation**
   1. Spunta ogni DLV completato con `${CLAUDE_PLUGIN_ROOT}/scripts/task/task-deliverables.sh ${taskId} --check <n>`, non a mano: `<n>` è il numero dell'id, `DLV<n>`, scritto nella voce.
   2. Aggiorna Progress % se il valore è cambiato
   3. Aggiungi la sezione "## Progress Log" se non esiste
   4. Aggiungi una voce al Progress Log:
      ```markdown
      ### Avanzamento ${id_incrementale}
      - Descrizione: ${sintesi_delle_modifiche}
      ```
      Scrivi l'header `### Avanzamento N` in questa forma, la stessa di tutta la famiglia: su un perimetro orchestrabile (epica o lista custom), `checkpoint-perimeter` ricava la finestra del diff dal commit che ha introdotto l'ultimo header in questa forma (`lw_task_baseline_sha`), e con un header in un formato diverso la finestra si estende fino alla creazione del file.

4. **Task completata?**
   Se tutti gli item di `## Deliverables Checklist` **e** di `## Acceptance Criteria` sono `[x]` (la sezione `## Prod Validation` NON conta):
   1. **Materiale 💎** — prima di scrivere ✔️, verifica che nella task folder non resti alcun oggetto marcato con 💎 in `## Materiale`:
      ```bash
      source "${CLAUDE_PLUGIN_ROOT}/scripts/utils/lib.sh" && lw_folder_protected "${TASK_FILE}" "$(lw_task_folder "${TASK_FILE}")"
      ```
      Ogni riga stampata indica un oggetto marcato che si trova ancora nella folder; se il comando non stampa righe, la task viene chiusa. 💎 significa «portalo fuori prima di chiudere»: la task folder è temporanea e viene eliminata dalla prune, e questa è l'ultima sessione che conosce lo scopo dell'oggetto. Sposta l'oggetto fuori dalla folder, nel path durevole del progetto in cui servirà dopo la task; aggiorna il path della sua voce in `## Materiale`; aggiungi il path vecchio e quello nuovo alla pathspec dello step 6; poi ripeti il controllo. Se dal contesto non ricavi dove l'oggetto debba risiedere, non chiudere la task: lascia Progress invariato, scrivi una voce in `## Awaiting Answer` e riporta l'oggetto nel feedback (step 7).
   2. Rimuovi da `## Awaiting Answer` le voci superate (§Quando il checkpoint aspetta l'umano). Con una voce ancora valida non chiudere la task: lascia Progress invariato e riporta la voce nel feedback (step 7). Altrimenti imposta Progress a `✔️ Done` nel task file
   3. **Se nel task file esiste il campo `**Parent Task**: T{N}`**, anche nella forma `<id>·T{N}` con l'`id` di questo progetto:
      - Risolvi la task parent: `{tasks_dir}/T{N}-*.md`
      - Spunta la checkbox della riga corrispondente in `## Acceptance Criteria` del parent: `[ ]` → `[x]`. **Cerca la corrispondenza sull'id, non sulla frase intera**. Riscrivi solo la casella e lascia intatti la label e il testo.
      - Se nessuna riga contiene l'id, registra un warning nel log ma non bloccare il flusso.

      **Con un `Parent Task` di un altro repo** (`<id>·T{N}` con l'`id` di un altro progetto, `${CLAUDE_PLUGIN_ROOT}/docs/perimeter-format.md` §La parentela fra repo) non scrivere nel repo del parent. Uno script cerca la casella in quel repo in sola lettura e stampa la frase del report:

      ```bash
      "${CLAUDE_PLUGIN_ROOT}/scripts/task/parent-checkbox.sh" ${taskId}
      ```

      La frase è il testo della riga `REPORT|` senza il prefisso, e va copiata senza modifiche in una riga del feedback (step 7).

      Se lo script termina con un codice diverso da zero, nel feedback viene inserita la riga `⚠ Casella del parent non cercata: <messaggio dello script>` e il checkpoint prosegue.

5. **Aggiorna {tasks_list}**
   1. Le stesse due funzioni di `promote-ready` e `promote-wip` scrivono la cella Prog della Tasks Overview e il glifo dei nodi nel grafo dell'Execution Plan, e tu non li scrivi mai a mano. `G` vale `✔️` se la task si è chiusa allo step 4, altrimenti `🟡`:

      ```bash
      source "${CLAUDE_PLUGIN_ROOT}/scripts/utils/lib.sh"
      G="✔️"   # 🟡 se la task non si è chiusa allo step 4
      if lw_tasks_md_prog_set "{tasks_list}" "${taskId}" "$G"; then
          echo "-> tasks.md aggiornato: ${taskId} $G"
      else
          echo "WARN: nessuna riga ${taskId} sotto un header con colonna Prog — Prog NON aggiornata" >&2
      fi
      lw_tasks_md_graph_set "{tasks_list}" "${taskId}" "$G"
      ```

   2. `lw_tasks_md_graph_set` stampa direttamente i nodi riscritti. Un exit 1 senza nessuna riga indica che la task è assente dal grafo, il caso normale di una task spot. Riporta il `WARN` della cella Prog nel feedback (step 7). Non correggi il grafo a mano e non togli il 🔒 alle task dipendenti: per sbloccare una task dipendente bisogna leggere tutte le sue dipendenze.

6. **Commit e push**

   Passa come pathspec dopo `--` i file di codice della task, e il task file del parent se lo step 4.3 ne ha spuntato la casella, senza eseguire lo stage a mano:
   ```bash
   ${CLAUDE_PLUGIN_ROOT}/scripts/task/checkpoint-task-commit.sh --task ${taskId} "checkpoint(${taskId}): ${descrizione}" -- <file1> <file2> ... ["{tasks_list}"] [<file del parent>]
   ```
   Con `--task` lo script associa il task file all'ID risolto e lo aggiunge da sé alla pathspec. Senza pathspec lo script termina con un errore e non committa niente.

   **`{tasks_list}` entra nella pathspec solo se lo step 5 ne ha cambiato la cella Prog.** Il file è condiviso: nominato senza una modifica di questo giro, porterebbe nel commit le modifiche non committate di un'altra sessione.

   L'exit 3 segnala la chiusura rifiutata: il task file riporta ✔️, HEAD no, e un oggetto 💎 si trova ancora nella task folder. Lo script ripete il controllo dello step 4.1 perché anche `checkpoint-perimeter` lo usa: non committa niente e riporta il campo Progress al valore di HEAD. Riscrivi tu la cella e il grafo di `tasks.md` con lo snippet dello step 5 e `G="🟡"`, togli la spunta nel parent se l'hai scritta allo step 4.3, poi torna allo step 4.1.

   L'exit 1 con `path della pathspec assenti dal disco, dall'indice e da HEAD` segnala un path della lista che git non conosce in nessuna forma: lo script stampa su stderr ogni path assente, termina prima di qualsiasi commit e non modifica il task file. Non è stato committato niente. Correggi la pathspec e rilancia lo stesso comando: di norma il path è un refuso, oppure il path di partenza di un oggetto spostato fuori dalla task folder senza essere mai stato committato, e in quel caso va rimosso dalla lista. Per un file cancellato che HEAD conosce lo script non produce questo errore, e la cancellazione viene inclusa nel commit.

7. **Feedback finale**
   Emetti prima il ping TTS, perché il feedback va scritto dopo l'ultimo strumento invocato:
   ```bash
   source "${CLAUDE_PLUGIN_ROOT}/scripts/utils/say.sh" && say_auto "checkpoint $(say_id ${taskId}) done"
   ```
   In caso di errore nel commit o nel push, esegui `say_auto "checkpoint $(say_id ${taskId}) failed"`.

   Poi riporta l'avanzamento registrato. Se la task si è chiusa con un parent di un altro repo, riporta su una riga propria la frase dello step 4.3.

   **La riga di chiusura.** Quando il commit e il push dello step 6 sono riusciti, scrivi in fondo al feedback la riga `✅ Checkpoint completato`, da sola, e dopo la riga non invocare altri strumenti. Con un commit o un push non riusciti non scrivere la riga. Lo script del flusso dell'orchestrator e la conversazione che guida il passo con `drive-task` leggono solo il testo scritto dopo l'ultimo strumento invocato, e contano il checkpoint come completo solo con la riga e con un `### Avanzamento` in più nel task file (`${CLAUDE_PLUGIN_ROOT}/docs/flow-format.md` §La lettura di un turno).

## Quando il checkpoint aspetta l'umano

**Un checkpoint che si ferma scrive nel task file ciò che aspetta dall'umano**, e la chat conserva le spiegazioni. La regola vale per una domanda, un oggetto 💎 senza destinazione, un commit o un push non riuscito, e per il segnale di blocco di un altro plugin, di cui la voce riporta il path del file. Non vale per una task non risolta, per un'azione negata dal controllo dei permessi, né per una domanda posta con `AskUserQuestion`, che non chiude il turno.

Lancia lo script dopo il commit dello step 6 e prima del feedback, insieme al ping:

```bash
"${CLAUDE_PLUGIN_ROOT}/scripts/task/awaiting-answer.sh" ${taskId} --ask <<'QUESTIONS'
- **D1** — ${la domanda in una frase, comprensibile senza la chat}
  - **Recommendation**: ${la risposta che consigli, e il motivo}
  - **Blocks**: checkpoint · ${che cosa resta fermo}
QUESTIONS
```

- L'id è `D<n>` per una domanda e `W<n>` per un'attesa senza domanda, con il primo numero libero nella chat, e il feedback riporta lo stesso id. Ogni campo occupa una riga sola.
- Con un exit diverso da zero il task file resta com'era: correggi il testo se l'errore riguarda il formato o un hook, altrimenti riporta nel feedback che la domanda non si trova nel task file, con il motivo.

**Il turno che riceve la risposta rimuove la voce prima di riprendere il lavoro**, con `"${CLAUDE_PLUGIN_ROOT}/scripts/task/awaiting-answer.sh" ${taskId} --close D1`, che ha un commit proprio. Rimuovi allo stesso modo una voce che trovi superata, anche senza una risposta: la voce di un'altra chat si indica con `D1@<primi caratteri dell'id della chat>`. Le altre voci restano nella sezione.

## Convenzione TTS

Prima di ogni `AskUserQuestion`, esegui:
```bash
source "${CLAUDE_PLUGIN_ROOT}/scripts/utils/say.sh" && say_auto "domanda su <topic 3-7 parole specifiche>"
```
Topic = argomento concreto della domanda. NO generici.

## Note

- **Uno script, di commit**: non viene usato nessuno script di analisi, e i deliverable chiusi vengono ricavati dalla conversazione.
- **Solo detached**: il diff non viene analizzato e lo stage selettivo è obbligatorio, quindi ogni commit usa la propria pathspec.
