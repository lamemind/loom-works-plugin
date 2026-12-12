---
name: checkpoint-task
description: Checkpoint task progress: analyze changes, commit, update tasks.md. Fase doc v2: riesame (rilegge le nozioni vive nella loro sede e rimuove quelle smentite dal codice), spostamento nell'inbox della task e attivazione di drainable alla chiusura. Su un'epica o una lista custom lancia checkpoint-perimeter.
allowed-tools: Bash(*), Edit, Read, Write, AskUserQuestion, Skill
---

**Docs root** — primo passo, prima di ogni altra cosa:

```bash
"${CLAUDE_PLUGIN_ROOT}/scripts/utils/docs-root.sh"
```

Lo script stampa la docs-root di **questo** progetto (per esempio `runtime`; il default è `docs`). Usa il valore ottenuto in ogni punto del testo che segue in cui compare `{docs_root}`. Il valore dipende dal progetto e viene letto dal file di configurazione del progetto in cui lavori: non presumerlo e non riprenderlo da un'altra sessione. Lo stato della shell non sopravvive fra un'invocazione di Bash e l'altra: risolvi il valore una volta e riusa il valore letterale.

Il checkpoint registra il progresso della task attiva: analizza il diff dall'ultimo avanzamento consolidato, aggiorna il task file e `{docs_root}/tasks.md`, crea il commit ed esegue il push. **La doc segue il rilascio, non il commit**: le nozioni vengono traslocate presto in un inbox WIP, che resta legato alla task e viene riesaminato a ogni checkpoint; alla chiusura della task l'inbox viene congelato con `drainable`, e da quel momento descrive un rilascio e l'indice gli dà la precedenza su `reference/`.

**Una task, un inbox.** L'inbox viene creato dal primo trasloco (6.2) e da quel momento è l'unica sede delle nozioni della task; durante il riesame (6.1) si lavora all'interno dell'inbox: si aggiunge, si riscrive e si elimina. **Ogni file inbox viene creato non-drainable**: `drainable` viene attivato alla **chiusura della task** (6.4), e in quel momento il corpo del file viene congelato. Sede e `drainable` restano quindi due decisioni distinte: la prima stabilisce *dove* risiede la nozione, la seconda *da quando* il file descrive un rilascio chiuso.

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

Leggi `TASK_FILE` con `Read`, poi leggi due campi dalla mappa delle proprietà:

- `**Folder**:` — se il campo è valorizzato, mostra il valore nell'output preceduto da 📁 (a solo scopo informativo).
- `**Branch**:` — il branch su cui si sviluppa la task; **se il campo è assente o vuoto, il branch è `main`**. Il branch determina i marker del trasloco (step 6).

## Epica e lista custom — passa a `checkpoint-perimeter`

Prima di eseguire qualsiasi step del flusso, leggi `Size` dall'header di `TASK_FILE`. Con `Size: Epic`, `Size: Custom` o `Size: Mandate` (il nome precedente) la task è un **perimetro orchestrabile**: non ha codice né DLV propri, e il lavoro si svolge nei membri. Il checkpoint di un perimetro orchestrabile segue un flusso diverso, eseguito da `checkpoint-perimeter`: riallinea la prosa del perimetro a ciò che i membri hanno scritto, senza analisi del diff, senza DLV e senza fase doc.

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
   1. Spunta ogni DLV completato con `${CLAUDE_PLUGIN_ROOT}/scripts/task/task-deliverables.sh ${taskId} --check <n>`, non a mano: la numerazione è posizionale, identica a quella di `run-task`, e l'evento `deliverableDone` (step 5) richiede il numero. Il comando `task-deliverables.sh ${taskId}` elenca ogni DLV con il suo numero. Annota i DLV che spunti in questo giro: un DLV già `[x]` è stato chiuso da `run-task`, che ha già sollevato l'evento.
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
      Ogni riga stampata indica un oggetto marcato che si trova ancora nella folder; se il comando non stampa righe, la task viene chiusa. 💎 significa «portalo fuori prima di chiudere»: la task folder è temporanea e viene eliminata dalla prune, e questa è l'ultima sessione che conosce lo scopo dell'oggetto. Sposta l'oggetto fuori dalla folder, nel path durevole del progetto in cui servirà dopo la task; aggiorna il path della sua voce in `## Materiale`; aggiungi il path vecchio e quello nuovo alla pathspec dello step 5; poi ripeti il controllo. Se dal contesto non ricavi dove l'oggetto debba risiedere, non chiudere la task: lascia Progress invariato e riporta l'oggetto nel feedback (step 9).
   2. Imposta Progress a `✔️ Done` nel task file
   3. **Se nel task file esiste il campo `**Parent Task**: T{N}`**, anche nella forma `<id>·T{N}` con l'`id` di questo progetto:
      - Risolvi la task parent: `{docs_root}/tasks/T{N}-*.md`
      - Spunta la checkbox della riga corrispondente in `## Acceptance Criteria` del parent: `[ ]` → `[x]`. **Cerca la corrispondenza sull'id, non sulla frase intera**. Riscrivi solo la casella e lascia intatti la label e il testo.
      - Se nessuna riga contiene l'id, registra un warning nel log ma non bloccare il flusso.

      **Con un `Parent Task` di un altro repo** (`<id>·T{N}` con l'`id` di un altro progetto, `${CLAUDE_PLUGIN_ROOT}/docs/perimeter-format.md` §La parentela fra repo) non scrivere nel repo del parent. Uno script cerca la casella in quel repo in sola lettura e stampa la frase del report:

      ```bash
      "${CLAUDE_PLUGIN_ROOT}/scripts/task/parent-checkbox.sh" ${taskId}
      ```

      La frase è il testo della riga `REPORT|` senza il prefisso, e va copiata senza modifiche in una riga del feedback (step 9).

      Se lo script termina con un codice diverso da zero, nel feedback viene inserita la riga `⚠ Casella del parent non cercata: <messaggio dello script>` e il checkpoint prosegue.

5. **Commit e push — fase codice**

   Il codice viene committato **e pushato prima** della fase doc: con il push il lavoro diventa visibile alle altre sessioni. **Il task file viene incluso QUI, con le nozioni correnti in `## Doc Impact`**: è il commit a cui il trasloco (step 6) potrà fare riferimento come storia.

   **`tasks.md` non è ancora stato modificato** e non viene incluso in questo commit: la sua Prog viene scritta allo step 7.

   Passa la lista dei file di **codice** della task come pathspec dopo `--`, senza eseguire lo stage a mano:
   ```bash
   ${CLAUDE_PLUGIN_ROOT}/scripts/task/checkpoint-task-commit.sh --task ${taskId} "checkpoint(${taskId}): ${descrizione}" -- <file1> <file2> ...
   ```
   Con `--task` lo script associa il task file all'ID risolto e lo aggiunge da sé alla pathspec. Senza pathspec lo script termina con un errore e non committa niente.

   L'exit 3 segnala la chiusura rifiutata: il task file riporta ✔️, HEAD no, e un oggetto 💎 si trova ancora nella task folder. Lo script ripete il controllo dello step 4.1 perché anche `checkpoint-perimeter` lo usa: non committa niente e riporta il campo Progress al valore di HEAD. Se allo step 4.3 hai spuntato la checkbox nel parent, togli la spunta, poi torna allo step 4.1.

   L'exit 1 con `path della pathspec assenti dal disco, dall'indice e da HEAD` segnala un path della lista che git non conosce in nessuna forma: lo script stampa su stderr ogni path assente, termina prima di qualsiasi commit e non modifica il task file. Non è stato committato niente. Correggi la pathspec e rilancia lo stesso comando: di norma il path è un refuso, oppure il path di partenza di un oggetto spostato fuori dalla task folder senza essere mai stato committato, e in quel caso va rimosso dalla lista. Per un file cancellato che HEAD conosce lo script non produce questo errore, e la cancellazione viene inclusa nel commit. Lo stesso errore vale anche per il commit dello step 8.

   **Hook `deliverableDone`** — dopo un push riuscito, per ogni DLV spuntato allo step 3.1 in questo giro, in ordine di numero, esegui:

   ```bash
   "${CLAUDE_PLUGIN_ROOT}/scripts/config/project-config.sh" hooks deliverableDone --task ${taskId} --dlv <n> --sha <sha>
   ```

   `<sha>` è lo SHA che lo script di commit stampa nella riga `-> commit 1 (codice+tracking, …): <sha>`, cioè quello del commit che contiene le spunte. Le skill vengono invocate come indicato in §Hook di progetto. Non invocare l'hook se in questo giro non hai spuntato DLV o se il push è fallito (nessuna riga `-> commit`): la skill hook riceverebbe un commit che le altre sessioni non vedono.

6. **Fase doc — riesame e trasloco**

   Questa fase non avvia nessun subagent. L'unica domanda che puoi porre all'utente è quella del punto 6.4 (drainable a chiusura incerta): il flusso è presidiato per natura.

   **In ogni momento le nozioni hanno una sola sede, e il task file la dichiara.** `## Doc Impact` contiene le voci finché l'inbox della task non esiste; dal primo trasloco in poi contiene solo la riga `- → inbox <basename> · storia: <sha>`, e la sede è quel file inbox. **Leggila prima di tutto il resto**: la sede determina dove viene eseguito il riesame e se il trasloco va eseguito.

   **6.1 — Riesame: rigiudica, non collocare.** Leggi ogni voce **nella sede corrente**: `## Doc Impact` finché l'inbox non esiste, il file inbox da quel momento in poi. La voce è **viva**: riscrivila se il codice di questo checkpoint l'ha cambiata, ed eliminala se il codice l'ha resa falsa o inutile. Applica i **soli criteri indipendenti**: *sopravvive alla task* · *costo di scoperta* · le nove parole leggibili nel testo (cronaca, intenzione, ipotesi, cantiere, scarto, eco, inventario, calco, cornice: le prime cinque vengono giudicate qui, e le altre dipendono da fonti e non vengono applicate da nessuno). **Nessun marker di esito**: una voce eliminata sparisce dal testo e non viene marcata.

   Le operazioni sull'inbox sono tre e seguono una sola regola non ovvia: **gli id non vengono mai rinumerati**, e i buchi sono attesi. Prima di scrivere, apri `${CLAUDE_PLUGIN_ROOT}/docs/inbox-format.md`: il file contiene il formato, le tre operazioni e gli snippet.

   **Un inbox `drainable` non va modificato**: descrive un rilascio chiuso ed è congelato. Il caso si presenta su una task riaperta dopo la chiusura: leggi la riga 3 con `inbox.sh parse` e, se il token è presente, dichiara in output che il riesame è stato saltato e perché.

   **6.2 — Il trasloco: una volta sola per task.** Il trasloco viene eseguito al **primo** checkpoint che trova voci in `## Doc Impact` e crea l'inbox della task. Il trasloco non dipende dal rilascio né dalla chiusura: rilascio e chiusura determinano `drainable` (6.4), non *dove* si trova la nozione. Se il puntatore esiste già, il trasloco non viene eseguito: le nozioni sono già nella loro sede.

   Ordine vincolante:

   1. **Commit del task file CON le voci**, se il file ha modifiche non committate (il riesame 6.1 vi introduce modifiche): 
      ```bash
      source "${CLAUDE_PLUGIN_ROOT}/scripts/utils/lib.sh"
      lw_git_add_n_commit "task(${taskId}): riesame nozioni pre-trasloco" "${task_file}"
      ```
      Poi ricava lo sha di storia: `sha=$(git log -1 --format=%h -- "${task_file}")`.
   2. **Risolvi il cappello**: leggi `**Parent Task**: T{N}` dal task file. Il cappello è `T{N}` se il campo è presente, se `{docs_root}/tasks/T{N}-*.md` esiste e se la sua Prog in `tasks.md` **non** è `✔️`. Altrimenti il cappello è la task corrente: dichiara in output quale ramo è stato applicato. Un `Parent Task` di un altro repo (`<id>·T{N}`) non diventa il cappello: l'inbox risiede in questo repo, e il cappello è la task corrente.
   3. **Crea il file inbox**:
      ```bash
      printf '%s\n' "<voce 1 per esteso>" "<voce 2 per esteso>" | \
        "${CLAUDE_PLUGIN_ROOT}/scripts/docs/inbox.sh" new --docs-root "{docs_root}" \
          --cappello <cappello> --slug <tema-della-task> --natura nozioni \
          --titolo "<cappello> — <tema>" --tldr "<perimetro, formula inbox di tldr-formats.md>" \
          --indexed [--branch <nome>]
      ```
      Ogni voce occupa una riga su stdin ed è scritta **per esteso** (il fatto, il perché, le condizioni, e l'ancora in coda alla voce). Lo script assegna gli id `n1..nN`, valida i marker e stampa `INBOX_PATH=`. Exit 1 indica un input malformato: correggi l'input e non aggirare l'errore.

      Lo slug descrive **la task**, non il tema di queste voci: il file accoglierà tutte le voci della task fino alla chiusura. Per la stessa ragione il TLDR descrive il perimetro della task, viene scritto qui una volta sola e non viene **mai più riscritto** (`docs/inbox-format.md` §Struttura). Passa `--branch <nome>` se la task dichiara `**Branch**:`: lo sblocco spetta a `pull-repos`, al merge, ed è un gate di `pull-repos` indipendente da `drainable`.
   4. **Nel task file, al posto delle voci traslocate**, scrivi due righe:
      ```markdown
      - → inbox <basename del file creato> · storia: <sha>
      - Le nozioni nuove di questa task si scrivono **nell'inbox**, non qui.
      ```
   5. Rigenera l'indice solo se il progetto ha una propria `reference/`:
      ```bash
      [[ -d "{docs_root}/reference" ]] && "${CLAUDE_PLUGIN_ROOT}/scripts/docs/build-index.sh" --docs-root "{docs_root}"
      ```
      Se la cartella manca, la doc del progetto risiede in un corpus di gruppo, fuori da questo repo: l'indice viene rigenerato da chi lavora lì, e da qui non c'è niente da fare.

   **6.3 — Riconciliazione.** Se il puntatore esiste **e** `## Doc Impact` contiene comunque delle voci, qualcuno le ha scritte nella sede sbagliata (una skill non allineata, il modello in chat prima di leggere il puntatore). Sposta le voci nell'inbox con `Edit`, con id `max+1`, e rimuovi le righe dal task file. L'operazione non è un secondo trasloco: non crea nessun file nuovo e non aggiunge nessuna riga puntatore.

   **6.4 — Accensione di `drainable`.** Il passo viene eseguito **solo se la task si è chiusa** allo step 4, e **dopo** il 6.2: il trasloco ha appena scritto la propria riga puntatore, e questo giro deve leggerla.

   Il task file contiene già la lista degli inbox della task: il trasloco ha scritto in `## Doc Impact` la riga `- → inbox <basename>.md · storia: <sha>`. Di norma la riga è una sola, perché una task ha un inbox, ma una task riaperta dopo la chiusura può averne una seconda, e il giro le elabora tutte. Questa lista è la fonte esatta e risolve da sola il caso della task child di un'epica: il nome del file contiene il cappello (`T74-…`), ma la riga si trova nel task file della task che ha eseguito il trasloco.

   ```bash
   grep -oP '^- → inbox \K\S+\.md' "${task_file}"
   ```

   Per ogni basename, se il file esiste ancora in `{docs_root}/inbox/`:

   ```bash
   "${CLAUDE_PLUGIN_ROOT}/scripts/docs/inbox.sh" marker --file "{docs_root}/inbox/<basename>" --set drainable
   ```

   - **File assente**: non è mai un errore. Un file inbox può essere stato rimosso dal repo, ma la riga puntatore resta per sempre nel task file, perché è l'indirizzo storico. Salta quel basename e prosegui.
   - **File con `branch:` → salta**, e non impostare il marker. I due token sono gate distinti e cumulativi: `pull-repos` imposta `drainable` al merge quando il branch è l'unica cosa che manca, ma un file che riporta ancora `branch:` non è comunque in esercizio. Prima di decidere, leggi il marker con `inbox.sh parse`.
   - **Materializzazione incerta**, cioè non sai se la feature è davvero in esercizio: chiedi all'utente con `AskUserQuestion` se impostare drainable, sì o no. La risposta `No` fa saltare l'intero giro, compresi gli inbox vecchi: la task è chiusa, ma il file non descrive ancora un rilascio.
   - Un `marker` su un file già drainable è un no-op che scrive: non causa nessun danno, e la riga 3 viene riscritta identica.

   **6.5 — Conteggio dell'inbox.** Questo è l'ultimo passo della fase doc e conta le nozioni sullo stato finale del file:

   ```bash
   source "${CLAUDE_PLUGIN_ROOT}/scripts/docs/lib-doc.sh"
   n=$("${CLAUDE_PLUGIN_ROOT}/scripts/docs/inbox.sh" parse --file "{docs_root}/inbox/<basename>" --format tsv | grep -c $'^NOZIONE\t')
   (( n > LW_DOC_INBOX_NOZIONI )) && echo "[inbox] ${n} nozioni, soglia ${LW_DOC_INBOX_NOZIONI}"
   ```

   Se il conteggio supera la soglia, riporta la riga in output e **prosegui**: non tagli, non dividi e non apri una task. Il conteggio è un dato per chi legge il checkpoint, non un gate: la soglia è definita in `lib-doc.sh`, e l'avviso dichiara il valore con cui il conteggio è stato confrontato.

7. **Aggiorna {docs_root}/tasks.md**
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

   2. `lw_tasks_md_graph_set` stampa direttamente i nodi riscritti. Un exit 1 senza nessuna riga indica che la task è assente dal grafo, il caso normale di una task spot. Riporta il `WARN` della cella Prog nel feedback (step 9). Non correggi il grafo a mano e non togli il 🔒 alle task dipendenti: per sbloccare una task dipendente bisogna leggere tutte le sue dipendenze.
   3. L'ordine fra questo step e la fase doc è **libero**: la Prog in `tasks.md` non fa da gate per nessuna operazione, e le sezioni dell'indice sono determinate dal marker nel file inbox, che il 6.4 imposta alla chiusura.

8. **Commit e push — fase tracking e doc**

   **Lo step va eseguito sempre**, anche se lo step 6 non ha traslocato niente: lo step 7 ha modificato `tasks.md`. L'unica eccezione è un working tree già pulito sul perimetro tracking+doc:

   ```bash
   git status --porcelain -- "{docs_root}/tasks.md" "{docs_root}/tasks/" "{docs_root}/inbox/" "{docs_root}/reference/INDEX.md"
   ```

   Se l'output è vuoto, salta lo step; altrimenti passa una pathspec esplicita:
   ```bash
   paths=("{docs_root}/tasks.md" "{docs_root}/inbox/<ogni file inbox toccato>.md")
   [[ -d "{docs_root}/reference" ]] && paths+=("{docs_root}/reference/INDEX.md")
   ${CLAUDE_PLUGIN_ROOT}/scripts/task/checkpoint-task-commit.sh --task ${taskId} --doc-message "docs(${taskId}): trasloco in inbox" "checkpoint(${taskId}): Prog + riesame" -- "${paths[@]}"
   ```

   `INDEX.md` viene incluso nella pathspec solo se `{docs_root}/reference` esiste, con la stessa guardia della rigenerazione dello step 6.2.5. In un progetto la cui doc risiede in un corpus di gruppo la cartella manca e l'indice non viene generato: se il path assente venisse nominato comunque, lo script uscirebbe con exit 1.

   La pathspec elenca **ogni file inbox toccato**, non solo quello appena creato: il riesame (6.1) riscrive il corpo di un inbox creato in un checkpoint precedente, il 6.4 ne riscrive la riga marker, e un file modificato ma escluso dalla pathspec resta dirty nel worktree, con un riesame che nessun commit registra su main.

   Se nessun file sotto `inbox/` è stato toccato, la pathspec contiene solo `tasks.md` e **ometti `--doc-message`**.

   - **la pathspec dopo `--`** è obbligatoria: il push della fase codice è già avvenuto e altre sessioni possono aver ripreso a lavorare, e un `git add -A` a questo punto includerebbe nel commit lavoro non tuo.
   - **`--task`** è obbligatorio: senza `$LOOM_TASK`, cioè con la task nominata per argomento, lo script non avrebbe altro modo di individuare il task file.

   **Hook `taskDone`**: invocalo solo se lo step 4 di questo giro ha aggiornato Progress a `✔️ Done`, dopo che il push dello step 8 è riuscito:

   ```bash
   "${CLAUDE_PLUGIN_ROOT}/scripts/config/project-config.sh" hooks taskDone --task ${taskId} --sha <sha>
   ```

   `<sha>` è l'ultimo commit stampato dallo step 8, cioè `-> commit 2 (doc-nozione, …)` se presente, altrimenti `-> commit 1 (…)`, e corrisponde allo stato finale della chiusura; se lo step 8 è stato saltato, è l'ultimo commit dello step 5. Le skill vengono invocate come descrive §Hook di progetto. Un checkpoint che non chiude la task non solleva `taskDone`.

9. **Feedback finale**
   Emetti prima il ping TTS, perché il feedback va scritto dopo l'ultimo strumento invocato:
   ```bash
   source "${CLAUDE_PLUGIN_ROOT}/scripts/utils/say.sh" && say_auto "checkpoint $(say_id ${taskId}) done"
   ```
   In caso di errore nel commit o nel push, esegui `say_auto "checkpoint $(say_id ${taskId}) failed"`.

   Poi riporta l'avanzamento registrato, la sede su cui è stato eseguito il riesame e le voci che il riesame ha riscritto o eliminato, se il trasloco ha creato l'inbox e con quali marker e, se la task si è chiusa, quali inbox sono diventati drainable e quali sono stati saltati (perché assenti o congelati da `branch:`). Se la task si è chiusa con un parent di un altro repo, riporta su una riga propria la frase dello step 4.3. Se il progetto dichiara hook, riporta anche gli hook invocati in questo giro, evento per evento, con il loro esito.

   **La riga di chiusura.** Quando i commit e i push dello step 5 e dello step 8, se eseguito, sono riusciti, scrivi in fondo al feedback la riga `✅ Checkpoint completato`, da sola, e dopo la riga non invocare altri strumenti. Con un commit o un push non riusciti non scrivere la riga. Lo script del flusso dell'orchestrator e la conversazione che guida il passo con `drive-task` leggono solo il testo scritto dopo l'ultimo strumento invocato, e contano il checkpoint come completo solo con la riga e con un `### Avanzamento` in più nel task file (`${CLAUDE_PLUGIN_ROOT}/docs/flow-format.md` §La lettura di un turno).

## Hook di progetto — come si invocano

Gli step 5 e 8 sollevano due eventi che il progetto può associare a skill proprie in `.claude/loom-works.json` (`hooks.deliverableDone`, `hooks.taskDone`). Lo script dello step stampa:

- **nessuna riga, exit 0** → il progetto non dichiara hook su quell'evento, e non c'è niente da fare.
- **righe `HOOK|<i>|<skill>` e una riga `ARGS=<argomenti>`** → per ogni `HOOK`, nell'ordine di `<i>`, invoca il tool `Skill` con `skill` = `<skill>` e `args` = il valore di `ARGS` copiato tale e quale. Invoca una skill alla volta: avvia la successiva quando la precedente ha dichiarato il suo esito.
- **exit non-zero** → non invocare nessuna skill per quell'evento. Il messaggio indica il guasto: blocco `hooks` invalido, jq assente, task, DLV o sha non risolvibili.

**Un hook non ferma mai il checkpoint.** Commit e push sono già avvenuti, e l'hook non li riapre. Per una skill che non esiste, che termina con un errore o che dichiara un esito di fallimento, scrivi un avviso in linea (`⚠ hook <skill> fallito su DLV<n>: <motivo>`, o `su taskDone`) e una riga nel feedback (step 9); le skill successive della lista e il resto del flusso vengono eseguiti comunque. Non ripetere l'invocazione: un hook fallito a metà può aver già scritto fuori dal repo (un commento sull'issue), e un secondo tentativo lo scriverebbe due volte. Lo stesso vale per un exit non-zero dello script, con l'avviso `⚠ hook <evento> non invocati: <messaggio>`.

Il body di una skill hook viene inserito nel contesto a ogni invocazione e vale soltanto per quell'hook: quando la skill ha dichiarato l'esito, riprendi dallo step successivo. Le operazioni della skill hook restano di sua competenza, e nessuno dei suoi file viene incluso nelle pathspec del checkpoint.

## Convenzione TTS

Prima di ogni `AskUserQuestion`, esegui:
```bash
source "${CLAUDE_PLUGIN_ROOT}/scripts/utils/say.sh" && say_auto "domanda su <topic 3-7 parole specifiche>"
```
Topic = argomento concreto della domanda. NO generici.

## Note

- **Uno script, di commit**: non viene usato nessuno script di analisi, e i deliverable chiusi vengono ricavati dalla conversazione.
- **Due fasi di commit**: nella fase codice (step 5) il lavoro viene chiuso e pushato prima che cominci la fase doc, mentre la seconda fase (step 8) committa `tasks.md` e l'eventuale trasloco con una pathspec esplicita. Un fallimento della fase doc non coinvolge il codice.
- **Due eventi, ognuno dopo il proprio push**: `deliverableDone` viene invocato dopo lo step 5, solo per i DLV spuntati in questo giro, e `taskDone` dopo lo step 8, solo nel giro che chiude la task. Un checkpoint che non spunta nessun DLV e non chiude la task non invoca nessun evento.
- **Riesame ≠ archivio**: il riesame (6.1) costituisce il lavoro della fase doc anche quando non scatta nessun trasloco, e dopo il primo trasloco ne costituisce la parte principale, perché da quel momento in poi è l'unico lavoro della fase. Un checkpoint che non riscrive mai niente salta la fase, invece di risparmiarla. Il riesame conta più sull'inbox che sul task file, perché rivaluta un file già pubblicato e indicizzato, che viene letto da chi non ha in mano la task.
- **Il file inbox è WIP finché la task è aperta**: l'owner del file è la task, e a ogni checkpoint il corpo viene esteso, riscritto e sfoltito; le tre operazioni e la regola degli id sono descritte in `${CLAUDE_PLUGIN_ROOT}/docs/inbox-format.md`. Il file viene congelato con `drainable` (6.4), e da quel momento l'unica scrittura ammessa è la riga marker, che sblocca `pull-repos`.
- **Solo detached**: il diff non viene analizzato e lo stage selettivo è obbligatorio, quindi ogni commit usa la propria pathspec.
- **Nessuna allerta sul numero di file**: gli inbox si accumulano liberamente, senza cap e senza tetto. L'unico conteggio è quello del 6.5, che avviene dentro un singolo file, stampa un numero e non chiede niente.
