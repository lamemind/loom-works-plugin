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

Stampa una sola riga, `→ checkpoint-perimeter ${taskId}`, poi invoca il tool `Skill` con `skill` = `loom-works:checkpoint-perimeter` e `args` = le Note utente **verbatim**: la parola «chiudi», se presente, determina la chiusura del perimetro orchestrabile, e un riassunto la perderebbe. Se le Note utente non contengono un id, anteponi `${taskId}`, così che la sotto-skill risolva lo stesso perimetro orchestrabile. Poi fermati: nessuno degli step seguenti viene eseguito, non viene creato alcun commit e non parte alcun ping TTS; il report, il commit e le Segnalazioni sono compito della sotto-skill.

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
      Ogni riga stampata indica un oggetto marcato che si trova ancora nella folder; se il comando non stampa righe, la task viene chiusa. 💎 significa «portalo fuori prima di chiudere»: la task folder è temporanea e viene eliminata dalla prune, e questa è l'ultima sessione che conosce lo scopo dell'oggetto. Sposta l'oggetto fuori dalla folder, nel path durevole del progetto in cui servirà dopo la task; aggiorna il path della sua voce in `## Materiale`; aggiungi il path vecchio e quello nuovo alla pathspec dello step 5; poi ripeti il controllo. Se dal contesto non ricavi dove l'oggetto debba risiedere, non chiudere la task: lascia Progress invariato e riporta l'oggetto nelle Segnalazioni.
   2. Imposta Progress a `✔️ Done` nel task file
   3. **Se nel task file esiste il campo `**Parent Task**: T{N}`**, anche nella forma `<id>·T{N}` con l'`id` di questo progetto:
      - Risolvi la task parent: `{docs_root}/tasks/T{N}-*.md`
      - Spunta la checkbox della riga corrispondente in `## Acceptance Criteria` del parent: `[ ]` → `[x]`. **Cerca la corrispondenza sull'id, non sulla frase intera**. Riscrivi solo la casella e lascia intatti la label e il testo.
      - Se nessuna riga contiene l'id, registra un warning nel log ma non bloccare il flusso.

      **Con un `Parent Task` di un altro repo** (`<id>·T{N}` con l'`id` di un altro progetto, `${CLAUDE_PLUGIN_ROOT}/docs/perimeter-format.md` §La parentela fra repo) non scrivere nel repo del parent. Uno script cerca la casella in quel repo in sola lettura e stampa la frase del report:

      ```bash
      "${CLAUDE_PLUGIN_ROOT}/scripts/task/parent-checkbox.sh" ${taskId}
      ```

      La frase è il testo della riga `REPORT|` senza il prefisso, e va copiata senza modifiche. Il valore della riga `OUTCOME=` stabilisce dove va inserita la frase:

      | `OUTCOME` | Che cosa significa | Dove va la frase |
      |---|---|---|
      | `epica` | il parent è un'epica che contiene la casella, e la casella viene spuntata dal `checkpoint-perimeter` dell'epica | in una riga del feedback (step 9) |
      | `a-mano` | nessun componente spunta la casella, che spetta a chi lavora in quel repo | in una riga del feedback (step 9) |
      | `non-trovata` | nessun antenato della task contiene la casella | in una segnalazione, come testo della riga `S{N}` |
      | `non-registrato` | il registro dei progetti non risolve il progetto del parent | in una segnalazione, come testo della riga `S{N}` |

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

   2. `lw_tasks_md_graph_set` stampa direttamente i nodi riscritti. Un exit 1 senza nessuna riga indica che la task è assente dal grafo, il caso normale di una task spot. Riporta il `WARN` della cella Prog nelle Segnalazioni. Non correggi il grafo a mano e non togli il 🔒 alle task dipendenti: per sbloccare una task dipendente bisogna leggere tutte le sue dipendenze.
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
   Riporta l'avanzamento registrato, la sede su cui è stato eseguito il riesame e le voci che il riesame ha riscritto o eliminato, se il trasloco ha creato l'inbox e con quali marker e, se la task si è chiusa, quali inbox sono diventati drainable e quali sono stati saltati (perché assenti o congelati da `branch:`). Se la task si è chiusa con un parent di un altro repo, riporta su una riga propria la frase che lo step 4.3 assegna al feedback. Se il progetto dichiara hook, riporta anche gli hook invocati in questo giro, evento per evento, con il loro esito. Il feedback si chiude sempre con la sezione `🚦 Segnalazioni` (§🚦 Segnalazioni, più sotto). Poi emetti il ping TTS:
   ```bash
   source "${CLAUDE_PLUGIN_ROOT}/scripts/utils/say.sh" && say_auto "checkpoint $(say_id ${taskId}) done"
   ```
   In caso di errore nel commit o nel push, esegui `say_auto "checkpoint $(say_id ${taskId}) failed"`.

## Hook di progetto — come si invocano

Gli step 5 e 8 sollevano due eventi che il progetto può associare a skill proprie in `.claude/loom-works.json` (`hooks.deliverableDone`, `hooks.taskDone`). Lo script dello step stampa:

- **nessuna riga, exit 0** → il progetto non dichiara hook su quell'evento, e non c'è niente da fare.
- **righe `HOOK|<i>|<skill>` e una riga `ARGS=<argomenti>`** → per ogni `HOOK`, nell'ordine di `<i>`, invoca il tool `Skill` con `skill` = `<skill>` e `args` = il valore di `ARGS` copiato tale e quale. Invoca una skill alla volta: avvia la successiva quando la precedente ha dichiarato il suo esito.
- **exit non-zero** → non invocare nessuna skill per quell'evento. Il messaggio indica il guasto: blocco `hooks` invalido, jq assente, task, DLV o sha non risolvibili.

**Un hook non ferma mai il checkpoint.** Commit e push sono già avvenuti, e l'hook non li riapre. Per una skill che non esiste, che termina con un errore o che dichiara un esito di fallimento, scrivi un avviso in linea (`⚠ hook <skill> fallito su DLV<n>: <motivo>`, o `su taskDone`) e una riga nelle Segnalazioni; le skill successive della lista e il resto del flusso vengono eseguiti comunque. Non ripetere l'invocazione: un hook fallito a metà può aver già scritto fuori dal repo (un commento sull'issue), e un secondo tentativo lo scriverebbe due volte. Lo stesso vale per un exit non-zero dello script, con l'avviso `⚠ hook <evento> non invocati: <messaggio>`.

Il body di una skill hook viene inserito nel contesto a ogni invocazione e vale soltanto per quell'hook: quando la skill ha dichiarato l'esito, riprendi dallo step successivo. Le operazioni della skill hook restano di sua competenza, e nessuno dei suoi file viene incluso nelle pathspec del checkpoint.

## 🚦 Segnalazioni — la sezione fissa del report

> Stato e requisiti rinviati: factory · T12 §Custodia — un limite del triage va segnalato lì, e per quel limite non va aperta una task qui.

Una segnalazione è un problema, incontrato durante il checkpoint, che richiede una decisione: un difetto fuori perimetro, un rischio, un residuo, una cosa che hai lasciato com'era, una cosa che hai corretto di tua iniziativa. Ogni segnalazione ha tre uscite — **subito** (viene risolta ora), **task** (diventa una task), **ignora** (non viene trattata e, se si ripresenta, viene segnalata di nuovo) — e ogni decisione viene scritta su disco come **scenario**. Formato e sede: `${CLAUDE_PLUGIN_ROOT}/docs/triage-format.md`.

**La sezione compare sempre, anche vuota**: l'assenza di segnalazioni è un fatto dichiarato, non una dimenticanza. La sezione ha una forma fissa, perché chi rilegge i transcript cerca quella forma:

```
**🚦 Segnalazioni**

<la riga di sintesi>

| Segnalazione | Gravità | Semplicità del rimedio | Bloccante |
| --- | --- | --- | --- |
| S{N} <la segnalazione in poche parole> | <gravità> | <semplicità> | <bloccante> |
| S{N} <ciò che hai corretto, in poche parole> | <gravità> | <semplicità> | <bloccante> |

**S{N}** — <la segnalazione, su una riga>
  subito · task · ignora
**S{N}** — <ciò che hai corretto di tua iniziativa, su una riga>
  ☑ subito (agente) · task · ignora
```

Senza segnalazioni, la sezione si riduce a una riga sola: `**🚦 Segnalazioni** — nessuna`, senza tabella.

**Con almeno una segnalazione, la tabella e la riga di sintesi compaiono fra il titolo e le righe `**S{N}** — `.** L'umano decide leggendo la tabella, spesso con una regola sola per tutte le righe («le semplici subito», «i bloccanti come ritieni opportuno»), e una regola simile può essere applicata riga per riga solo a valori chiusi.

- **Una riga per segnalazione**, nell'ordine delle `S{N}`, comprese quelle che hai corretto di tua iniziativa. La prima cella contiene `S{N}`, senza grassetto, e la segnalazione in poche parole: il testo intero compare nella riga `**S{N}** — ` sottostante, ed è il testo che lo scenario cita.
- **Ogni cella contiene un solo valore, preso dal vocabolario chiuso della sua colonna:**
  - **Gravità** — che cosa succede se la segnalazione resta com'è. `alta`: la segnalazione, lasciata com'è, produce un guasto silenzioso, la perdita di un dato o di un segnale, un'esposizione di sicurezza, oppure la rottura di un contratto che altri componenti leggono. `media`: la segnalazione produce un malfunzionamento o un risultato sbagliato che chi lo incontra vede e può aggirare. `bassa`: la segnalazione non influisce sul comportamento e riguarda la forma, la leggibilità o un residuo.
  - **Semplicità del rimedio** — quanto costa chiudere la segnalazione. `alta`: il rimedio è noto, riguarda pochi punti di un file, non richiede nessuna decision e viene completato nella conversazione del report. `media`: il rimedio è noto, ma si estende a più file o a più componenti, oppure richiede la scrittura di test. `bassa`: il rimedio non è noto, oppure richiede una decision di design, una misura o un lavoro in un altro progetto.
  - **Bloccante** — `sì, per <cosa blocca>`: un lavoro non può procedere o chiudersi finché la segnalazione resta aperta, e `<cosa blocca>` nomina quel lavoro: un DLV, un criterio di accettazione, la chiusura della task, il rilascio, un'altra task. `no`: nessun lavoro attende la segnalazione.
- **La riga di sintesi** nomina le segnalazioni bloccanti con ciò che bloccano, dichiara che le altre non bloccano e indica la più grave, o le più gravi a parità di gravità: «Blocca S{N}, per <cosa blocca>; non bloccano S{N} e S{N}; la più grave è S{N}.» Senza bloccanti: «Nessuna blocca; la più grave è S{N}.»
- **I valori sono il tuo self-report, non una misura.** Li assegni tu, che hai prodotto la segnalazione, e nessun altro attore li verifica: i valori guidano l'umano, che poi decide l'uscita. Definizioni e regola: `${CLAUDE_PLUGIN_ROOT}/docs/triage-format.md` §La tabella delle segnalazioni.
- **Ogni scenario riporta i tre valori della riga della sua `S{N}`**, copiati tali e quali dalla tabella: la regola vale per lo scenario che scrivi prima di stampare la sezione e per quelli che scrivi dopo la risposta. I valori restano quelli assegnati da te anche quando l'umano li contesta, e la sua correzione viene riportata nell'approfondimento. Il valore di Bloccante va scritto fra virgolette doppie e senza backtick, perché la shell eseguirebbe un backtick come comando.

- **Le `S{N}` sono numerate da 1 dentro questo report**, e la riga contiene l'id e la segnalazione, nient'altro: lo scenario cita byte per byte il testo dopo `— `.
- **Un hook di progetto fallito è sempre una segnalazione** (§Hook di progetto): `S{N} — hook <skill> fallito su DLV<n>: <motivo>` (o `su taskDone`), oppure `S{N} — hook <evento> non invocati: <messaggio dello script>`. L'avviso in linea si perde nel transcript; l'umano decide sulla riga di questa sezione.
- **Ciò che hai corretto di tua iniziativa va riportato nella sezione, con «subito» già marcato e chi = agente, e mai in un inciso del report.** «Ho corretto un difetto pre-esistente» è una decisione che hai già preso: l'umano può ribaltarla solo se la vede fra le segnalazioni. Prima di stampare la sezione, scrivi lo scenario della correzione:

  ```bash
  "${CLAUDE_PLUGIN_ROOT}/scripts/task/triage.sh" scenario --slug <slug> --uscita subito --chi agente \
    --momento flusso --skill checkpoint-task --gravita <gravità> --semplicita <semplicità> \
    --bloccante "<bloccante>" --no-commit <<'SCENARIO'
  <la segnalazione, identica al testo della riga S{N}>
  SCENARIO
  ```

- **Tu non ignori.** Riporti con le tre uscite anche una segnalazione che ritieni irrilevante: un ignora deciso da te equivale a una segnalazione non stampata, e lo script lo rifiuta con `--chi agente`.

Gli scenari vengono scritti con `--no-commit`, uno per segnalazione, e committati insieme, con i path che lo script stampa (`-> scenario scritto:`):

```bash
source "${CLAUDE_PLUGIN_ROOT}/scripts/utils/lib.sh" \
  && lw_git_add_n_commit "triage(${taskId}): <N> scenari" <path>... \
  && lw_git_push "$(lw_current_branch)"
```

### Le direttive dell'umano, prima della sezione

**Con almeno una segnalazione, prima di comporre la sezione, un comando confronta le segnalazioni con le direttive dell'umano.** Una direttiva è una regola permanente che nomina una classe di segnalazioni e la loro uscita. Contratto: `${CLAUDE_PLUGIN_ROOT}/docs/triage-format.md` §Le direttive. Le sezioni citate fra parentesi qui sotto appartengono a `triage/directives-contract.md` di factory, la fonte delle regole, che non va aperto durante l'esecuzione.

```bash
"${CLAUDE_PLUGIN_ROOT}/scripts/task/evaluate-signals.sh" ${taskId} --skill checkpoint-task <<'SEGNALAZIONI'
S{N}: <la segnalazione, identica al testo della riga S{N}>
slug: <slug>
severity: <gravità>
simplicity: <semplicità>
blocking: <bloccante>
reserved: sì|no
path: <path>
SEGNALAZIONI
```

- **Una sola chiamata per report, con un blocco per segnalazione**, e una riga vuota fra un blocco e l'altro. Dalla chiamata restano escluse le segnalazioni che hai già corretto di tua iniziativa, perché il loro rimedio è già stato eseguito (§La valutazione, §La dichiarazione dei field).
- **`severity`, `simplicity` e `blocking`** sono la Gravità, la Semplicità del rimedio e il Bloccante della riga della tabella. Assegnali prima della chiamata e non cambiarli dopo.
- **`reserved` vale `sì`** quando il rimedio richiede un atto dell'umano, per esempio un acquisto o una firma, oppure un'azione irreversibile, un cambio dello scope del parent della task, una decisione architetturale di alto livello, l'approvazione di un permesso o un'azione negata dal controllo dei permessi (§La dichiarazione dei field, §Il parent). Nessuna direttiva si applica a una segnalazione simile. Nel dubbio, il valore è `sì`.
- **`reserved` vale `sì` anche su ogni segnalazione regolata dalle parole con cui l'umano ha avviato questo lavoro**, perché quelle parole valgono come deroga a una direttiva che le contraddice: per esempio, se l'umano ha scritto di non correggere niente, `reserved` vale `sì` su ogni segnalazione che richiede una correzione. Le parole di una session che guida il lavoro non valgono come deroga, a meno che non citino quelle dell'umano (§La dichiarazione dei field).
- **`path`** è un path esistente, relativo alla project root, che la segnalazione tocca: la dichiarazione contiene una riga per path, e nessuna riga quando la segnalazione non tocca alcun path (§Le uscite ammesse).
- **Non leggere le direttive**, né nella loro sede né negli scenari: chi conosce la regola può dichiarare, senza accorgersene, il valore che produce l'uscita voluta (§La dichiarazione dei field).

Lo script stampa:

| Riga | Che cosa fai |
|---|---|
| `OUTCOME\|S{N}\|decide <uscita> <id>` | la segnalazione è stata decisa in base a una direttiva, e lo scenario è già stato scritto |
| `OUTCOME\|S{N}\|` con `uncovered`, `conflict`, `interpella` o `reserved` | la segnalazione resta aperta: non eseguire nessuna uscita e non raccomandarne una (§L'umano) |
| `LINE\|S{N}\|<riga>` | stampi `<riga>` con i suoi due spazi iniziali: sotto una segnalazione decisa, al posto delle tre uscite; sotto una segnalazione aperta, dopo le tre uscite |
| `SCENARIO=<path>` | committi `<path>` insieme agli altri scenari, senza aprirlo |
| `REPORT\|<testo>` | stampi `<testo>` in fondo alla sezione |

**Con un exit diverso da zero, nessuna segnalazione è stata decisa.** Se il messaggio segnala che la dichiarazione è malformata, correggi la forma della dichiarazione, non i valori, e ripeti la chiamata. Altrimenti stampi la sezione senza direttive, con in fondo la riga `⚠ Direttive del triage non valutate: <messaggio dello script>`.

**Esegui le uscite decise prima di stampare la sezione**, che è l'ultimo testo del turno: un lavoro successivo la sostituirebbe con altro testo. Nessuna parola dell'umano indica la forma dell'uscita, e si applica la forma di default (§L'esecuzione dell'uscita):

- **`subito`** — esegui il rimedio e committalo con la sua pathspec.
- **`task`** — apri una task nuova: invoca `/loom-works:create-task` in modalità YOLO, con `yolo <la segnalazione>` come argomento. Non aggiungere mai un DLV a una task esistente, perché la scelta della task che ospita il lavoro spetta all'umano.
- **`ignora`** — non serve eseguire altro.

Le uscite `subito` e `task` vengono eseguite nel progetto che la segnalazione nomina, oppure in questo. In un altro progetto vengono eseguite da una session figlia (`${CLAUDE_PLUGIN_ROOT}/docs/triage-format.md` §L'uscita eseguita in un altro progetto).

- **Un'uscita che non riesci a eseguire torna all'umano**, per esempio a causa di un permesso negato, di un progetto che non viene risolto o di un gate rosso: stampi la segnalazione sotto `Da decidere:`, con le tre uscite e la riga ``  motivo: decisa <uscita> dalla direttiva `<id>`, non eseguita: <perché>``. Lo scenario già scritto non viene rimosso.
- **Una segnalazione che nasce da un rimedio** va stampata sotto `Da decidere:`, con la riga `  motivo: nata da un rimedio`. Non passi la segnalazione allo script: un rimedio che genera segnalazioni coperte avvierebbe un ciclo senza limite (§La valutazione).

**Le segnalazioni decise vengono stampate fra la tabella e quelle aperte**, e l'umano non deve rispondere alle segnalazioni decise (§La visibilità delle decision):

```
Decise dalle tue direttive:

**S{N}** — <la segnalazione, su una riga>
  ☑ <uscita> · direttiva `<id>`

Da decidere:

**S{N}** — <la segnalazione, su una riga>
  subito · task · ignora
  motivo: <motivo>
```

- **Le due etichette compaiono solo con almeno una segnalazione decisa.** Una segnalazione che hai corretto di tua iniziativa va stampata sotto `Da decidere:`.
- **L'ordine è fisso**: chi rilegge il report attribuisce un `☑` alla segnalazione che lo precede, e un `☑` in fondo farebbe sembrare decisa l'ultima segnalazione aperta.
- **La tabella comprende tutte le segnalazioni**, e la riga di sintesi riguarda solo quelle da decidere.
- **Se tutte le segnalazioni sono state decise in base alle direttive**, il titolo della sezione è `**🚦 Segnalazioni** — tutte decise`, e la sezione non contiene la riga di sintesi né la parte `Da decidere:`.

### L'antenato che decide prima dell'umano

**Con almeno una segnalazione aperta, subito prima di stampare la sezione, invia la richiesta all'antenato.** Un antenato della task, cioè una task lungo la catena dei `**Parent Task**`, può avere una delega permanente dell'umano sulle segnalazioni, cioè una direttiva `judgment`. Lo script cerca l'antenato più vicino che ha una delega simile e chiede al deck una session di quell'antenato (`directives-contract.md` di factory, §Il parent). Contratto: `${CLAUDE_PLUGIN_ROOT}/docs/escalation-format.md`.

```bash
"${CLAUDE_PLUGIN_ROOT}/scripts/task/escalate.sh" request ${taskId} --skill checkpoint-task <<'SEGNALAZIONI'
<la sezione, identica a quella che stamperai>
SEGNALAZIONI
```

- **La sezione va passata intera.** Lo script inoltra solo le segnalazioni che la session dell'antenato può decidere ed esclude quelle già decise in base a una direttiva e quelle che spettano all'umano, con la riga `motivo: reserved`, `motivo: interpella` o `motivo: decisa`.
- **Ogni riga `REPORT|<testo>` va aggiunta in fondo alla sezione**, dopo l'ultima `S{N}`, senza il prefisso `REPORT|`. Se lo script non stampa righe `REPORT|`, la sezione resta com'è.
- **Nessun valore di `REQUEST=` cambia il resto del report.** La sezione viene stampata intera, con le tre uscite di ogni segnalazione aperta, e il turno si chiude senza attendere la risposta dell'antenato (`directives-contract.md` di factory, §L'umano).
- **Un exit diverso da zero non ferma il report**: in fondo alla sezione va aggiunta la riga `⚠ Segnalazioni non inoltrate: <messaggio dello script>`.

### La risposta — prosa libera, lo scenario lo scrivi tu

L'umano risponde come vuole: in prosa, dettando a voce, in ordine sparso, su una parte sola delle segnalazioni. Nessuna domanda a scelta e nessuna griglia da compilare — nessuno strumento presidia la risposta, la leggi tu nel turno dopo. Riconosci la segnalazione da `S1`, `s1`, `1` o «la prima», e per ogni segnalazione decisa scrivi uno scenario `--chi umano --momento flusso`:

```bash
"${CLAUDE_PLUGIN_ROOT}/scripts/task/triage.sh" scenario --slug <slug> --uscita subito|task|ignora --chi umano \
  --momento flusso --skill checkpoint-task --gravita <gravità> --semplicita <semplicità> --bloccante "<bloccante>" \
  [--ancora <path>]... --no-commit <<'SCENARIO'
<la segnalazione, identica al testo della riga S{N}>
<le parole dell'umano su quella segnalazione, cioè l'approfondimento>
SCENARIO
```

`--ancora` va solo con `--uscita ignora`, dove è obbligatoria: su `subito` e `task` lo script la rifiuta ed esce `1`. Poi un commit solo per tutti, con lo snippet sopra.

- **Nessun default.** La segnalazione su cui l'umano non dice niente non produce niente: non la decidi tu e non la ripresenti. Il recupero delle segnalazioni rimaste senza risposta si fa a posteriori, fuori da questa conversazione.
- **L'approfondimento è obbligatorio quando la risposta lo porta.** Sono le parole con cui l'umano accompagna l'uscita — il criterio con cui la sceglie, la forma dell'azione, il progetto dove eseguirla — e lo script le scrive alla lettera nel campo `Approfondimento` dello scenario: senza, due scenari `task` della stessa sessione restano indistinguibili. Il ritaglio di una `S{N}` è tutto ciò che l'umano dice su quella segnalazione, parola d'uscita compresa; restano fuori solo l'identificatore (`S1`, «la prima») e la punteggiatura che la separa dalle vicine. Non ritocchi niente, refusi compresi; parole dettate su più righe le unisci con uno spazio, perché il campo sta su una riga. Un'uscita, una conferma o un rifiuto senza altre parole («subito», «ok», «no») non hanno approfondimento: la seconda riga non si scrive. Una frase che vale per più segnalazioni entra nello scenario di ognuna, e i pezzi non contigui della stessa segnalazione si uniscono nell'ordine in cui compaiono con ` […] ` a segnare il salto: «S1 subito, S2 ignora ; AUTORIZZO» dà a S1 `subito […] AUTORIZZO`. Con `--chi agente` non c'è nessuna risposta da citare, e lo script rifiuta il campo.
- **Le parole dell'umano dettano la forma dell'esecuzione, non solo l'uscita.** «task» con «aggiungi un DLV alla task corrente» aggiunge il DLV e non apre nessuna task; «ci penso io» non esegue niente. Vale anche per il modo: «fallo subito ma in un subagente» resta `subito`, il modo sta nell'approfondimento, e `Uscita` resta il solo campo che si conta.
- **«subito» nel flusso è operativo**: scrivi lo scenario ed esegui, nella forma che le parole dicono.
- **«task» nel flusso è operativo come «subito»**: scrivi lo scenario e fai senza chiedere niente ciò che le parole dicono. Quando non dicono altro, apri la task: invoca `/loom-works:create-task` in modalità YOLO, con `yolo <la segnalazione>` come argomento, una task per segnalazione. «task» è già la richiesta della task: aspettare una seconda conferma lascerebbe la decisione registrata e il lavoro da nessuna parte.
- **«ignora», e ogni rifiuto** — «S2 no», «lascia perdere», «non vale la pena», un rifiuto con un motivo («S2 no, capita una volta l'anno») e la parola «scarto» detta per abitudine: lo scrivi subito, senza chiedere niente. Vuole l'ancora, il path che la segnalazione tocca. Le parole con cui l'umano accompagna il rifiuto, motivo compreso («S5 ignora: già gestito in S4»), sono l'approfondimento. Se la segnalazione torna la riporti di nuovo: nessuna uscita la fa tacere.
- **La conferma e il ribaltamento valgono uguale.** Sulla segnalazione che avevi marcato `☑ subito (agente)`, «ok» è uno scenario `subito` e «fanne una task» uno scenario `task`, entrambi `--chi umano`, accanto al tuo: non si riscrive niente, i due record sono il dato. Lo stesso vale per una segnalazione decisa da una direttiva.
- **Detta a posteriori, la stessa parola è un esito e non un'azione.** Chi rilegge il report da un'altra sessione registra con `--momento posteriori` e non esegue niente.

**Una risposta firmata «su delega» non è dell'umano.** Un messaggio che apre con una di queste tre firme arriva da una conversazione che decide al posto dell'umano, perché l'umano gliel'ha delegato:

- `Risposte alle segnalazioni di T<id> — decise dall'orchestrator di T<id del perimetro orchestrabile> su delega dell'utente.` — l'orchestrator di un perimetro orchestrabile (`orchestrate-perimeter`);
- `Risposte alle segnalazioni di T<id> — decise dalla conversazione <sessionId corto> che guida il passo, su delega dell'utente.` — la conversazione che ha lanciato questo passo con `drive-task` e lo guida;
- `Risposte alle segnalazioni di T<id> — decise dalla session di <id del progetto>·T<antenato> su delega permanente dell'utente, direttiva <id della direttiva>.` — la session di un antenato di questa task (sotto, La firma di un antenato).

La riga sotto la firma porta le parole con cui l'umano ha delegato, alla lettera. Ogni scenario di quella risposta si scrive con `--chi delega` e quelle parole intere in `--delega`, senza ritaglio: le legge prima una variabile da un heredoc fra apici, così backtick e apostrofi restano testo.

```bash
DELEGA="$(cat <<'DELEGA'
<le parole della delega, dalla riga sotto la firma, intere>
DELEGA
)"
"${CLAUDE_PLUGIN_ROOT}/scripts/task/triage.sh" scenario --slug <slug> --uscita subito|task|ignora --chi delega \
  --delega "$DELEGA" --momento flusso --skill checkpoint-task --gravita <gravità> --semplicita <semplicità> \
  --bloccante "<bloccante>" [--ancora <path>]... --no-commit <<'SCENARIO'
<la segnalazione, identica al testo della riga S{N}>
<le parole di chi firma su quella segnalazione, cioè l'approfondimento>
SCENARIO
```

`--ancora` va solo con `--uscita ignora`, dove è obbligatoria: su `subito` e `task` lo script la rifiuta ed esce `1`.

- **Sotto delega valgono le regole dell'umano.** Le tre uscite, le parole di chi firma come approfondimento, l'ancora sull'ignora, «subito» e «task» operativi: le parole di chi firma stanno al posto di quelle dell'umano, e lo script le tratta allo stesso modo.
- **Firma senza le parole della delega → nessuno scenario.** Non scrivi niente e lo dici nel testo finale: le parole mancano, e senza non c'è uno scenario `delega` da scrivere. Non ripieghi su `--chi umano`, che dichiarerebbe una risposta che l'umano non ha dato, né su `--chi agente`, che farebbe di una decisione affidata una decisione autonoma.
- **Una risposta firmata «approvate dall'utente» resta `--chi umano`**: l'ha decisa l'umano, e l'orchestrator o la conversazione che guida il passo l'hanno solo portata.

**La firma di un antenato.** La session di un antenato decide con una direttiva, cioè con una delega permanente che l'umano ha scritto nella sede delle direttive. Il messaggio arriva da un'altra session e da solo non autorizza niente: l'autorità è il record della direttiva (`directives-contract.md` di factory, §Il parent), e lo verifichi prima di scrivere.

```bash
"${CLAUDE_PLUGIN_ROOT}/scripts/task/escalate.sh" parent ${taskId}
```

- **La verifica riesce** quando `PARENT=` nomina l'antenato della firma e una riga `DIRECTIVE=` l'id della firma. Le parole della delega sono la riga `WORDS=` sotto quella `DIRECTIVE=`, e non quelle del messaggio. Ogni scenario si scrive come sopra, con `--chi delega`, quelle parole in `--delega` e in più `--directive <id della direttiva>`.
- **La verifica fallisce** quando l'antenato o la direttiva non compaiono, per esempio perché l'umano ha revocato la direttiva: non scrivi nessuno scenario, non esegui niente e lo dici nel testo finale. Lo stesso vale per la singola segnalazione decisa con un'uscita che `EXITS=` non elenca. Quelle segnalazioni restano all'umano.
- **Una segnalazione che l'umano ha già deciso resta sua**: non registri e non esegui la decisione dell'antenato, e lo dichiari nel testo finale. Le due risposte possono arrivare entrambe, e un «subito» o un «task» verrebbe eseguito due volte (`directives-contract.md` di factory, §La visibilità delle decision).
- **Le segnalazioni che l'antenato lascia all'umano**, sotto `Restano all'utente:` o in un messaggio che apre con `Segnalazioni di T<id> — nessuna decisa`, non producono nessuno scenario finché l'umano non risponde (`directives-contract.md` di factory, §L'umano). Le ristampi in fondo al testo finale nella sezione `**🚦 Segnalazioni**`, con la riga di sintesi, la tabella e gli id del report di prima, e sotto ognuna il pacchetto dell'antenato:

  ```
  **S{N}** — <la segnalazione, identica al report di prima>
    subito · task · ignora
    <id del progetto>·T<antenato> la lascia a te: <perché>
    - <le alternative>
    - raccomandazione: <…>
    - default: nessuna uscita viene registrata, e la segnalazione resta aperta
  ```

  Per queste segnalazioni non invii una seconda richiesta all'antenato. In una conversazione aperta da un orchestrator non scrivi la riga `✅ Risposte registrate`, che farebbe proseguire il ciclo senza la risposta dell'umano.

### L'uscita che riguarda un altro progetto

**Il destinatario lo porta la segnalazione.** Una segnalazione nomina di norma il progetto o i file che riguarda, e «subito» e «task» agiscono lì, senza una conferma prima del lancio. Quando l'umano nomina un progetto nelle sue parole vince quello; quando nessuno ne nomina uno resta il progetto della sessione, e si esegue qui. Lo scenario si scrive comunque qui: il destinatario sta nella segnalazione o nell'approfondimento, e non ha un campo suo.

Un altro progetto non lo scrivi da questa sessione: può tenerti in sola lettura, e una scrittura da Bash aggirerebbe il suo confine. Lo esegue una sessione figlia lanciata nella sua cartella, che ne carica `CLAUDE.md`, settings, skill e regole di commit. In ordine, con `A="${CLAUDE_PLUGIN_ROOT}/scripts/task/triage-altrove.sh"` in testa a ogni invocazione Bash — lo stato della shell non passa da una all'altra:

1. `"$A" risolvi <progetto>` stampa la cartella. Exit `2`: nessun progetto con quel nome, o più d'uno — chiedi la cartella all'umano e non lanciare. Se la cartella è quella di questa sessione, nessun figlio: esegui qui.
2. `"$A" prima --dest <cartella> --atteso task|commit` stampa lo sha di `HEAD`, da passare al gate. `--atteso task` quando il figlio apre una task nuova, `commit` per «subito» e per ogni altra forma, come un DLV aggiunto a una task che c'è già. Exit `2`: l'uscita lì non parte (una task vuole la lista task del destinatario) — dillo all'umano.
3. Scrivi il prompt del figlio in un file fuori dai due repo. Per una task nuova: `/loom-works:create-task yolo <la segnalazione, il contesto che serve a chi non ha questa conversazione, le parole dell'umano>`. Altrimenti: cosa fare, con la segnalazione e le parole dell'umano alla lettera, e la richiesta di committare con le regole del progetto e di chiudere dichiarando l'hash del commit.
4. `"$A" lancia --dest <cartella> --prompt <prompt> --out <out>` lancia il figlio: entra nella cartella, toglie all'ambiente le variabili con cui questa conversazione descrive sé stessa — `LOOM_TASK`, `PROJECT_ROOT`, `PTYXIS_PROFILE`, `LOOM_ORCHESTRATOR` e `CLAUDE_EFFORT` fra le altre —, e lancia `claude -p --permission-mode auto --output-format text` col prompt su stdin e l'output in `<out>`. Esce con l'exit code del figlio; prima del lancio, exit `1` o `2` col motivo su stderr, e il figlio non parte. La lista e cosa sposta ogni variabile: `${CLAUDE_PLUGIN_ROOT}/docs/triage-format.md` §L'uscita eseguita in un altro progetto.
5. `"$A" verifica --dest <cartella> --prima <sha> --atteso task|commit [--hash <l'hash che il figlio dichiara>]`. Il ritorno del figlio è self-report: il gate legge i commit nati nel destinatario dopo `prima`, e per una task vuole il task file aggiunto e la sua riga in `tasks.md`. Verde (exit `0`): riporta all'umano cosa è nato, id e hash. Rosso (exit `2`): nessun secondo lancio — riporta il motivo del gate e il path di `<out>`.

Due figli sullo stesso destinatario girano in sequenza, perché condividono l'intervallo del gate e il contatore degli id; su destinatari diversi vanno in parallelo.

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
