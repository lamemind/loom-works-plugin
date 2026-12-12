---
name: checkpoint-task
description: Checkpoint task progress: analyze changes, commit, update tasks.md. Su un'epica o una lista custom lancia checkpoint-perimeter.
allowed-tools: Bash(*), Edit, Read, Write, AskUserQuestion, Skill
---

**Docs root** — primo passo, prima di ogni altra cosa:

```bash
"${CLAUDE_PLUGIN_ROOT}/scripts/utils/docs-root.sh"
```

Lo script stampa la docs-root di **questo** progetto (per esempio `runtime`; il default è `docs`). Usa il valore ottenuto in ogni punto del testo che segue in cui compare `{docs_root}`. Il valore dipende dal progetto e viene letto dal file di configurazione del progetto in cui lavori: non presumerlo e non riprenderlo da un'altra sessione. Lo stato della shell non sopravvive fra un'invocazione di Bash e l'altra: risolvi il valore una volta e riusa il valore letterale.

Il checkpoint registra il progresso della task attiva: aggiorna il task file e `{docs_root}/tasks.md`, poi esegue un solo commit e il push.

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
   1. Spunta ogni DLV completato con `${CLAUDE_PLUGIN_ROOT}/scripts/task/task-deliverables.sh ${taskId} --check <n>`, non a mano: la numerazione è posizionale, identica a quella di `run-task`, e l'evento `deliverableDone` (step 6) richiede il numero. Il comando `task-deliverables.sh ${taskId}` elenca ogni DLV con il suo numero. Annota i DLV che spunti in questo giro: un DLV già `[x]` è stato chiuso da `run-task`, che ha già sollevato l'evento.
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
      Ogni riga stampata indica un oggetto marcato che si trova ancora nella folder; se il comando non stampa righe, la task viene chiusa. 💎 significa «portalo fuori prima di chiudere»: la task folder è temporanea e viene eliminata dalla prune, e questa è l'ultima sessione che conosce lo scopo dell'oggetto. Sposta l'oggetto fuori dalla folder, nel path durevole del progetto in cui servirà dopo la task; aggiorna il path della sua voce in `## Materiale`; aggiungi il path vecchio e quello nuovo alla pathspec dello step 6; poi ripeti il controllo. Se dal contesto non ricavi dove l'oggetto debba risiedere, non chiudere la task: lascia Progress invariato e riporta l'oggetto nel feedback (step 7).
   2. Imposta Progress a `✔️ Done` nel task file
   3. **Se nel task file esiste il campo `**Parent Task**: T{N}`**, anche nella forma `<id>·T{N}` con l'`id` di questo progetto:
      - Risolvi la task parent: `{docs_root}/tasks/T{N}-*.md`
      - Spunta la checkbox della riga corrispondente in `## Acceptance Criteria` del parent: `[ ]` → `[x]`. **Cerca la corrispondenza sull'id, non sulla frase intera**. Riscrivi solo la casella e lascia intatti la label e il testo.
      - Se nessuna riga contiene l'id, registra un warning nel log ma non bloccare il flusso.

      **Con un `Parent Task` di un altro repo** (`<id>·T{N}` con l'`id` di un altro progetto, `${CLAUDE_PLUGIN_ROOT}/docs/perimeter-format.md` §La parentela fra repo) non scrivere nel repo del parent. Uno script cerca la casella in quel repo in sola lettura e stampa la frase del report:

      ```bash
      "${CLAUDE_PLUGIN_ROOT}/scripts/task/parent-checkbox.sh" ${taskId}
      ```

      La frase è il testo della riga `REPORT|` senza il prefisso, e va copiata senza modifiche in una riga del feedback (step 7).

      Se lo script termina con un codice diverso da zero, nel feedback viene inserita la riga `⚠ Casella del parent non cercata: <messaggio dello script>` e il checkpoint prosegue.

5. **Aggiorna {docs_root}/tasks.md**
   1. Le stesse due funzioni di `promote-ready` e `promote-wip` scrivono la cella Prog della Tasks Overview e il glifo dei nodi nel grafo dell'Execution Plan, e tu non li scrivi mai a mano. `G` vale `✔️` se la task si è chiusa allo step 4, altrimenti `🟡`:

      ```bash
      source "${CLAUDE_PLUGIN_ROOT}/scripts/utils/lib.sh"
      G="✔️"   # 🟡 se la task non si è chiusa allo step 4
      if lw_tasks_md_prog_set "{docs_root}/tasks.md" "${taskId}" "$G"; then
          echo "-> tasks.md aggiornato: ${taskId} $G"
      else
          echo "WARN: nessuna riga ${taskId} sotto un header con colonna Prog — Prog NON aggiornata" >&2
      fi
      lw_tasks_md_graph_set "{docs_root}/tasks.md" "${taskId}" "$G"
      ```

   2. `lw_tasks_md_graph_set` stampa direttamente i nodi riscritti. Un exit 1 senza nessuna riga indica che la task è assente dal grafo, il caso normale di una task spot. Riporta il `WARN` della cella Prog nel feedback (step 7). Non correggi il grafo a mano e non togli il 🔒 alle task dipendenti: per sbloccare una task dipendente bisogna leggere tutte le sue dipendenze.

6. **Commit e push**

   Passa come pathspec dopo `--` i file di codice della task, e il task file del parent se lo step 4.3 ne ha spuntato la casella, senza eseguire lo stage a mano:
   ```bash
   ${CLAUDE_PLUGIN_ROOT}/scripts/task/checkpoint-task-commit.sh --task ${taskId} "checkpoint(${taskId}): ${descrizione}" -- <file1> <file2> ... ["{docs_root}/tasks.md"] [<file del parent>]
   ```
   Con `--task` lo script associa il task file all'ID risolto e lo aggiunge da sé alla pathspec. Senza pathspec lo script termina con un errore e non committa niente.

   **`{docs_root}/tasks.md` entra nella pathspec solo se lo step 5 ne ha cambiato la cella Prog.** Il file è condiviso: nominato senza una modifica di questo giro, porterebbe nel commit le modifiche non committate di un'altra sessione.

   L'exit 3 segnala la chiusura rifiutata: il task file riporta ✔️, HEAD no, e un oggetto 💎 si trova ancora nella task folder. Lo script ripete il controllo dello step 4.1 perché anche `checkpoint-perimeter` lo usa: non committa niente e riporta il campo Progress al valore di HEAD. Riscrivi tu la cella e il grafo di `tasks.md` con lo snippet dello step 5 e `G="🟡"`, togli la spunta nel parent se l'hai scritta allo step 4.3, poi torna allo step 4.1.

   L'exit 1 con `path della pathspec assenti dal disco, dall'indice e da HEAD` segnala un path della lista che git non conosce in nessuna forma: lo script stampa su stderr ogni path assente, termina prima di qualsiasi commit e non modifica il task file. Non è stato committato niente. Correggi la pathspec e rilancia lo stesso comando: di norma il path è un refuso, oppure il path di partenza di un oggetto spostato fuori dalla task folder senza essere mai stato committato, e in quel caso va rimosso dalla lista. Per un file cancellato che HEAD conosce lo script non produce questo errore, e la cancellazione viene inclusa nel commit.

   **Hook `deliverableDone`** — dopo un push riuscito, per ogni DLV spuntato allo step 3.1 in questo giro, in ordine di numero, esegui:

   ```bash
   "${CLAUDE_PLUGIN_ROOT}/scripts/config/project-config.sh" hooks deliverableDone --task ${taskId} --dlv <n> --sha <sha>
   ```

   `<sha>` è lo SHA che lo script di commit stampa nella riga `-> commit (…): <sha>`. Le skill vengono invocate come indicato in §Hook di progetto. Non invocare l'hook se in questo giro non hai spuntato DLV o se il push è fallito (nessuna riga `-> commit`): la skill hook riceverebbe un commit che le altre sessioni non vedono.

   **Hook `taskDone`** — solo se lo step 4 di questo giro ha aggiornato Progress a `✔️ Done`, dopo il push riuscito e dopo gli hook `deliverableDone`:

   ```bash
   "${CLAUDE_PLUGIN_ROOT}/scripts/config/project-config.sh" hooks taskDone --task ${taskId} --sha <sha>
   ```

   `<sha>` è lo stesso commit. Le skill vengono invocate come descrive §Hook di progetto. Un checkpoint che non chiude la task non solleva `taskDone`.

7. **Feedback finale**
   Emetti prima il ping TTS, perché il feedback va scritto dopo l'ultimo strumento invocato:
   ```bash
   source "${CLAUDE_PLUGIN_ROOT}/scripts/utils/say.sh" && say_auto "checkpoint $(say_id ${taskId}) done"
   ```
   In caso di errore nel commit o nel push, esegui `say_auto "checkpoint $(say_id ${taskId}) failed"`.

   Poi riporta l'avanzamento registrato. Se la task si è chiusa con un parent di un altro repo, riporta su una riga propria la frase dello step 4.3. Se il progetto dichiara hook, riporta anche gli hook invocati in questo giro, evento per evento, con il loro esito.

   **La riga di chiusura.** Quando il commit e il push dello step 6 sono riusciti, scrivi in fondo al feedback la riga `✅ Checkpoint completato`, da sola, e dopo la riga non invocare altri strumenti. Con un commit o un push non riusciti non scrivere la riga. Lo script del flusso dell'orchestrator e la conversazione che guida il passo con `drive-task` leggono solo il testo scritto dopo l'ultimo strumento invocato, e contano il checkpoint come completo solo con la riga e con un `### Avanzamento` in più nel task file (`${CLAUDE_PLUGIN_ROOT}/docs/flow-format.md` §La lettura di un turno).

## Hook di progetto — come si invocano

Lo step 6 solleva due eventi che il progetto può associare a skill proprie in `.claude/loom-works.json` (`hooks.deliverableDone`, `hooks.taskDone`). Lo script dello step stampa:

- **nessuna riga, exit 0** → il progetto non dichiara hook su quell'evento, e non c'è niente da fare.
- **righe `HOOK|<i>|<skill>` e una riga `ARGS=<argomenti>`** → per ogni `HOOK`, nell'ordine di `<i>`, invoca il tool `Skill` con `skill` = `<skill>` e `args` = il valore di `ARGS` copiato tale e quale. Invoca una skill alla volta: avvia la successiva quando la precedente ha dichiarato il suo esito.
- **exit non-zero** → non invocare nessuna skill per quell'evento. Il messaggio indica il guasto: blocco `hooks` invalido, jq assente, task, DLV o sha non risolvibili.

**Un hook non ferma mai il checkpoint.** Commit e push sono già avvenuti, e l'hook non li riapre. Per una skill che non esiste, che termina con un errore o che dichiara un esito di fallimento, scrivi un avviso in linea (`⚠ hook <skill> fallito su DLV<n>: <motivo>`, o `su taskDone`) e una riga nel feedback (step 7); le skill successive della lista e il resto del flusso vengono eseguiti comunque. Non ripetere l'invocazione: un hook fallito a metà può aver già scritto fuori dal repo (un commento sull'issue), e un secondo tentativo lo scriverebbe due volte. Lo stesso vale per un exit non-zero dello script, con l'avviso `⚠ hook <evento> non invocati: <messaggio>`.

Il body di una skill hook viene inserito nel contesto a ogni invocazione e vale soltanto per quell'hook: quando la skill ha dichiarato l'esito, riprendi dallo step successivo. Le operazioni della skill hook restano di sua competenza, e nessuno dei suoi file viene incluso nelle pathspec del checkpoint.

## Convenzione TTS

Prima di ogni `AskUserQuestion`, esegui:
```bash
source "${CLAUDE_PLUGIN_ROOT}/scripts/utils/say.sh" && say_auto "domanda su <topic 3-7 parole specifiche>"
```
Topic = argomento concreto della domanda. NO generici.

## Note

- **Uno script, di commit**: non viene usato nessuno script di analisi, e i deliverable chiusi vengono ricavati dalla conversazione.
- **Due eventi, dopo il push**: `deliverableDone` viene invocato solo per i DLV spuntati in questo giro, e `taskDone` solo nel giro che chiude la task. Un checkpoint che non spunta nessun DLV e non chiude la task non invoca nessun evento.
- **Solo detached**: il diff non viene analizzato e lo stage selettivo è obbligatorio, quindi ogni commit usa la propria pathspec.
