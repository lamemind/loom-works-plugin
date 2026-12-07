---
name: checkpoint-task
description: Checkpoint task progress: analyze changes, commit, update tasks.md. Fase doc v2: riesame (rilegge le nozioni vive nella loro sede e rimuove quelle smentite dal codice), spostamento nell'inbox della task e attivazione di drainable alla chiusura. Su un'epica o una lista custom lancia checkpoint-perimeter.
allowed-tools: Bash(*), Edit, Read, Write, AskUserQuestion, Skill
---

**Docs root** — primo passo, prima di ogni altra cosa:

```bash
"${CLAUDE_PLUGIN_ROOT}/scripts/utils/docs-root.sh"
```

Stampa la docs-root di **questo** progetto (es. `runtime`; default `docs`). Usa il valore ottenuto ovunque sotto compaia `{docs_root}`. È un fatto per-progetto, letto dal file config del progetto in cui giri: non assumerlo e non riportarlo da un'altra sessione. Lo stato shell non sopravvive fra invocazioni Bash — risolvilo una volta e riusa il valore letterale.

Checkpoint di progresso sulla task attiva: analizza il diff dall'ultimo avanzamento consolidato, aggiorna il task file e `{docs_root}/tasks.md`, committa e pusha. **La doc segue il rilascio, non il commit**: le nozioni traslocano presto in un inbox WIP, che resta della task e si riesamina a ogni checkpoint, e la chiusura lo congela con `drainable`: da lì descrive un rilascio, e l'indice gli dà precedenza su `reference/`.

**Una task, un inbox.** Il primo trasloco lo crea (6.2); da lì è l'unica sede delle nozioni della task, e il riesame (6.1) ci lavora dentro — aggiunge, riscrive, elimina. **Ogni file inbox nasce non-drainable**: `drainable` lo accende la **chiusura della task** (6.4), ed è il momento in cui il corpo si congela. Sede e `drainable` restano quindi due decisioni distinte — la prima dice *dove* vive la nozione, la seconda *da quando* il file descrive un rilascio chiuso.

## Note utente
~~~human
$ARGUMENTS
~~~

## Modalità

Da `$ARGUMENTS` estrai un eventuale **taskId** (pattern `T\d+`), poi risolvi:

```bash
${CLAUDE_PLUGIN_ROOT}/scripts/task/resolve-task.sh ${taskId}
```

Il checkpoint è sempre **detached**: la task la lega la sessione (`$LOOM_TASK`) o l'argomento, mai il worktree, che ospita N sessioni parallele, una task ciascuna. Ne discendono due regole. Nessuna analisi del diff: il diff del worktree raccoglierebbe anche il lavoro delle altre sessioni, quindi i deliverables completati li ricavi dal contesto della conversazione. Nessun `git add -A`: rastrellerebbe nel commit i file su cui stanno lavorando le altre, quindi la lista dei file la passi tu come pathspec. Vedi `${CLAUDE_PLUGIN_ROOT}/docs/task-management.md` §Detached.

Da qui in avanti `${taskId}` = il `TASK_ID` **risolto** dallo script, non l'argomento grezzo.

`Read` di `TASK_FILE`, poi leggi due campi dalla mappa proprietà:

- `**Folder**:` — se popolato, mostralo in output prefixato con 📁 (solo informativo).
- `**Branch**:` — il branch su cui la task sviluppa; **assente o vuoto = `main`**. Governa i marker del trasloco (step 6).

## Epica e lista custom — passa a `checkpoint-perimeter`

Prima di ogni step del flusso, leggi `Size` dall'header di `TASK_FILE`. Su `Size: Epic`, `Size: Custom` o `Size: Mandate` (il nome di prima) la task è un **perimetro orchestrabile**: non ha codice né DLV propri, e il lavoro sta nei membri. Il checkpoint di un perimetro orchestrabile è un altro flusso — riallinea la sua prosa a ciò che i membri hanno scritto, senza analisi del diff, senza DLV e senza fase doc — e lo fa `checkpoint-perimeter`.

Stampa una riga sola, `→ checkpoint-perimeter ${taskId}`, poi invoca il tool `Skill` con `skill` = `loom-works:checkpoint-perimeter` e `args` = le Note utente **verbatim**: la parola «chiudi», se c'è, decide la chiusura del perimetro orchestrabile, e un riassunto la perderebbe. Senza un id nelle Note utente passa `${taskId}` davanti, perché la sotto-skill risolva lo stesso perimetro orchestrabile. Poi fermati: nessuno degli step sotto gira, nessun commit, nessun ping TTS — il report, il commit e le Segnalazioni li fa la sotto-skill.

Vale anche su un'epica con DLV propri ancora aperti: `run-task` rifiuta sempre un perimetro orchestrabile, quindi un'epica non produce mai codice da committare qui.

## Flusso checkpoint

1. **Analisi modifiche**

   Nessuno script di analisi. Ricava dal contesto della conversazione:
   - quali deliverables della task corrente sono completati
   - quali file vanno committati (subset di `git status --porcelain`)
   - sintesi delle modifiche per il Progress Log

2. **Valutazione progresso**
   1. Confronta file modificati con **solo** `Deliverables Checklist`
   2. Identifica items completati
   3. Calcola nuovo progresso %
   4. Chiedi conferma all'utente se necessario

   **IMPORTANTE**: Ignora la sezione `## Prod Validation` — item non checkati lì NON bloccano il completamento.

3. **Aggiornamento task documentation**
   1. Spunta ogni DLV completato con `${CLAUDE_PLUGIN_ROOT}/scripts/task/task-deliverables.sh ${taskId} --check <n>`, non a mano: la numerazione è posizionale, la stessa di `run-task`, e il numero serve all'evento `deliverableDone` (step 5). `task-deliverables.sh ${taskId}` elenca ogni DLV col suo numero. Annota i DLV che spunti in questo giro: uno già `[x]` l'ha chiuso `run-task`, che ha già sollevato l'evento.
   2. Aggiorna Progress % se cambiato
   3. Aggiungi sezione "## Progress Log" se non esiste
   4. Aggiungi entry nel Progress Log:
      ```markdown
      ### Avanzamento ${id_incrementale}
      - Descrizione: ${sintesi_delle_modifiche}
      ```
      Scrivi l'header `### Avanzamento N` in questa forma, la stessa di tutta la famiglia: su un perimetro orchestrabile (epica o lista custom) `checkpoint-perimeter` deriva la finestra di diff dal commit che ha introdotto l'ultimo header di questa forma (`lw_task_baseline_sha`), e un header in altro formato allarga la finestra fino alla nascita del file.

4. **Task completata?**
   Se tutti gli item in `## Deliverables Checklist` **e** in `## Acceptance Criteria` sono `[x]` (la sezione `## Prod Validation` NON conta):
   1. **Materiale 💎** — prima di scrivere ✔️, controlla che nella task folder non resti un oggetto che `## Materiale` marca con 💎:
      ```bash
      source "${CLAUDE_PLUGIN_ROOT}/scripts/utils/lib.sh" && lw_folder_protected "${TASK_FILE}" "$(lw_task_folder "${TASK_FILE}")"
      ```
      Ogni riga stampata è un oggetto marcato ancora nella folder; senza righe la task si chiude. 💎 vuol dire «portalo fuori prima di chiudere»: la task folder è temporanea e la prune la elimina, e questa è l'ultima sessione che sa a cosa serve l'oggetto. Spostalo fuori dalla folder, nel path durevole del progetto dove serve dopo la task; riscrivi il path della sua voce in `## Materiale`; aggiungi il path vecchio e quello nuovo alla pathspec dello step 5; poi ripeti il controllo. Se dal contesto non ricavi dove deve vivere l'oggetto, non chiudere la task: lascia Progress com'è e riporta l'oggetto nelle Segnalazioni.
   2. Imposta Progress a `✔️ Done` (nel file task)
   3. **Se nel task file esiste il campo `**Parent Task**: T{N}`**, anche nella forma `<id>·T{N}` con l'`id` di questo progetto:
      - Risolvi task parent: `{docs_root}/tasks/T{N}-*.md`
      - Flagga la riga della checkbox in `## Acceptance Criteria` del parent: `[ ]` → `[x]`. **Matcha sull'id, non sulla frase intera**. Riscrivi solo il box, lasciando maniglia e testo intatti.
      - Se nessuna riga porta l'id, log warning ma non bloccare.

      **Con un `Parent Task` di un altro repo** (`<id>·T{N}` con l'`id` di un altro progetto, `${CLAUDE_PLUGIN_ROOT}/docs/perimeter-format.md` §La parentela fra repo) non scrivere nel repo del parent. Uno script cerca la casella in quel repo, in sola lettura, e stampa la frase del report:

      ```bash
      "${CLAUDE_PLUGIN_ROOT}/scripts/task/parent-checkbox.sh" ${taskId}
      ```

      La frase è il testo della riga `REPORT|`, senza il prefisso, e va copiata com'è. La riga `OUTCOME=` ne stabilisce il posto:

      | `OUTCOME` | Che cosa significa | Dove va la frase |
      |---|---|---|
      | `epica` | il parent è un'epica che contiene la casella, e il suo `checkpoint-perimeter` la spunta | in una riga del feedback (step 9) |
      | `a-mano` | nessun componente spunta la casella, che spetta a chi lavora in quel repo | in una riga del feedback (step 9) |
      | `non-trovata` | nessun antenato della task contiene la casella | in una segnalazione, come testo della riga `S{N}` |
      | `non-registrato` | il registro dei progetti non risolve il progetto del parent | in una segnalazione, come testo della riga `S{N}` |

      Con un exit diverso da zero, nel feedback va la riga `⚠ Casella del parent non cercata: <messaggio dello script>`, e il checkpoint prosegue.

5. **Commit e push — fase codice**

   Il codice si committa **e si pusha prima** della fase doc: il push è il punto in cui il lavoro diventa visibile alle altre sessioni. **Il task file entra QUI, con le nozioni correnti in `## Doc Impact`** — è il commit su cui il trasloco (step 6) potrà puntare come storia.

   **`tasks.md` non è ancora stato toccato** e non entra in questo commit: la sua Prog si scrive allo step 7.

   Passa la lista dei file **codice** della task come pathspec dopo `--`, nessuno stage a mano:
   ```bash
   ${CLAUDE_PLUGIN_ROOT}/scripts/task/checkpoint-task-commit.sh --task ${taskId} "checkpoint(${taskId}): ${descrizione}" -- <file1> <file2> ...
   ```
   `--task` fissa il task file all'ID risolto; lo script lo aggiunge da sé alla pathspec. Senza pathspec lo script esce in errore e non committa niente.

   Exit 3 è la chiusura rifiutata: il task file porta ✔️, HEAD no, e un oggetto 💎 è ancora nella task folder. Lo script ripete il controllo dello step 4.1 perché lo usa anche `checkpoint-perimeter`: non committa niente e riporta il campo Progress a quello di HEAD. Se allo step 4.3 hai spuntato la checkbox nel parent, togli la spunta, poi torna allo step 4.1.

   Exit 1 con `path della pathspec assenti dal disco, dall'indice e da HEAD` è un path della lista che git non conosce in nessuna forma: lo script nomina ogni path assente su stderr, esce prima di ogni commit e non tocca il task file. Niente è stato committato. Correggi la pathspec e rilancia lo stesso comando: di norma è un refuso, oppure il path di partenza di un oggetto spostato fuori dalla task folder senza essere mai stato committato, che va tolto dalla lista. Un file cancellato che HEAD conosce non produce questo errore, e la cancellazione entra nel commit. Lo stesso errore vale per il commit dello step 8.

   **Hook `deliverableDone`** — dopo il push riuscito, per ogni DLV spuntato allo step 3.1 di questo giro, in ordine di numero:

   ```bash
   "${CLAUDE_PLUGIN_ROOT}/scripts/config/project-config.sh" hooks deliverableDone --task ${taskId} --dlv <n> --sha <sha>
   ```

   `<sha>` è quello che lo script di commit stampa in `-> commit 1 (codice+tracking, …): <sha>`, cioè il commit che porta le spunte. Le skill si invocano come dice §Hook di progetto. Nessuna invocazione se in questo giro non hai spuntato DLV, o se il push è fallito (nessuna riga `-> commit`): la skill hook riceverebbe un commit che le altre sessioni non vedono.

6. **Fase doc — riesame e trasloco**

   Nessuno spawn di subagent. L'unica domanda ammessa all'utente è quella del punto 6.4 (drainable a chiusura incerta): il flusso è presidiato per natura.

   **La sede delle nozioni è una sola in ogni momento, e la dichiara il task file.** `## Doc Impact` porta le voci finché l'inbox della task non esiste; dal primo trasloco in poi porta la sola riga `- → inbox <basename> · storia: <sha>`, e la sede è quel file. **Leggila prima di tutto il resto**: decide su cosa gira il riesame e se il trasloco deve girare affatto.

   **6.1 — Riesame: rigiudica, non collocare.** Leggi ogni voce **nella sede corrente** — `## Doc Impact` finché l'inbox non esiste, il file inbox da lì in avanti. La voce è **viva**: riscrivila se il codice di questo checkpoint l'ha cambiata, eliminala se l'ha resa falsa o inutile. Applichi i **soli criteri indipendenti** — *sopravvive alla task* · *costo di scoperta* · le nove parole leggibili nel testo (cronaca, intenzione, ipotesi, cantiere, scarto, eco, inventario, calco, cornice: le prime cinque si giudicano qui, le altre dipendono da fonti e non le applica nessuno). **Nessun marker di esito**: una voce eliminata sparisce, non viene marcata.

   Sull'inbox le operazioni sono tre e hanno una regola sola non ovvia — **gli id non si rinumerano mai**, i buchi sono attesi. Apri `${CLAUDE_PLUGIN_ROOT}/docs/inbox-format.md` prima di scrivere: porta il formato, le tre operazioni e gli snippet.

   **Un inbox `drainable` non si tocca**: descrive un rilascio chiuso ed è congelato. Capita su una task riaperta dopo la chiusura — leggi la riga 3 con `inbox.sh parse`, e se il token c'è dichiara in output che il riesame è saltato e perché.

   **6.2 — Il trasloco: una volta sola per task.** Scatta al **primo** checkpoint che trova voci in `## Doc Impact`, e crea l'inbox della task. Non è condizionato al rilascio né alla chiusura: quelle governano `drainable` (6.4), non *dove* vive la nozione. Se il puntatore c'è già, il trasloco non gira — le nozioni sono già nella loro sede.

   Ordine vincolante:

   1. **Commit del task file CON le voci**, se ha modifiche non committate (il riesame 6.1 lo sporca): 
      ```bash
      source "${CLAUDE_PLUGIN_ROOT}/scripts/utils/lib.sh"
      lw_git_add_n_commit "task(${taskId}): riesame nozioni pre-trasloco" "${task_file}"
      ```
      Poi lo sha di storia: `sha=$(git log -1 --format=%h -- "${task_file}")`.
   2. **Risolvi il cappello**: leggi `**Parent Task**: T{N}` dal task file. Il cappello è `T{N}` se il campo c'è, `{docs_root}/tasks/T{N}-*.md` esiste, e la sua Prog in `tasks.md` **non** è `✔️`. Altrimenti è la task corrente — dichiaralo in output con quale ramo è scattato. Un `Parent Task` di un altro repo (`<id>·T{N}`) non fa da cappello: l'inbox vive in questo repo, e il cappello è la task corrente.
   3. **Crea il file inbox**:
      ```bash
      printf '%s\n' "<voce 1 per esteso>" "<voce 2 per esteso>" | \
        "${CLAUDE_PLUGIN_ROOT}/scripts/docs/inbox.sh" new --docs-root "{docs_root}" \
          --cappello <cappello> --slug <tema-della-task> --natura nozioni \
          --titolo "<cappello> — <tema>" --tldr "<perimetro, formula inbox di tldr-formats.md>" \
          --indexed [--branch <nome>]
      ```
      Una voce = una riga su stdin, **per esteso** (il fatto, il perché, le condizioni; l'ancora in coda alla voce). Lo script assegna gli id `n1..nN`, valida i marker e stampa `INBOX_PATH=`. Exit 1 = input malformato: correggi, non aggirare.

      Lo slug descrive **la task**, non il tema di queste voci: il file le assorbirà tutte fino alla chiusura. Stessa ragione per il TLDR — perimetro della task, scritto qui una volta e **mai più riscritto** (`docs/inbox-format.md` §Struttura). `--branch <nome>` se la task dichiara `**Branch**:`: lo sblocco è di `pull-repos`, al merge, ed è un gate suo indipendente da `drainable`.
   4. **Nel task file, al posto delle voci traslocate**, due righe:
      ```markdown
      - → inbox <basename del file creato> · storia: <sha>
      - Le nozioni nuove di questa task si scrivono **nell'inbox**, non qui.
      ```
   5. Rigenera l'indice, solo se il progetto tiene una `reference/` propria:
      ```bash
      [[ -d "{docs_root}/reference" ]] && "${CLAUDE_PLUGIN_ROOT}/scripts/docs/build-index.sh" --docs-root "{docs_root}"
      ```
      Cartella assente = la doc del progetto vive in un corpus di gruppo, fuori da questo repo: l'indice lo rigenera chi lavora lì, e da qui non c'è niente da fare.

   **6.3 — Riconciliazione.** Se il puntatore esiste **e** `## Doc Impact` porta comunque delle voci, qualcuno ha scritto nella sede sbagliata (una skill non allineata, il modello in chat prima di leggere il puntatore). Spostale nell'inbox con `Edit`, con id `max+1`, e togli le righe dal task file. Non è un secondo trasloco: nessun file nuovo, nessuna riga puntatore in più.

   **6.4 — Accensione di `drainable`.** Gira **solo se la task si è chiusa** allo step 4, e **dopo** il 6.2: il trasloco ha appena scritto la propria riga puntatore, e questo giro la deve vedere.

   La lista degli inbox della task è già nel task file: il trasloco ha lasciato in `## Doc Impact` la riga `- → inbox <basename>.md · storia: <sha>`. Normalmente è una sola — una task ha un inbox — ma una task riaperta dopo la chiusura può averne una seconda, e il giro le prende tutte. È la fonte esatta, e risolve da sé il caso della figlia di un'epica: il file si chiama col cappello (`T74-…`), ma la riga sta nel task file della task che ha traslocato.

   ```bash
   grep -oP '^- → inbox \K\S+\.md' "${task_file}"
   ```

   Per ogni basename, se il file esiste ancora in `{docs_root}/inbox/`:

   ```bash
   "${CLAUDE_PLUGIN_ROOT}/scripts/docs/inbox.sh" marker --file "{docs_root}/inbox/<basename>" --set drainable
   ```

   - **File assente**, mai un errore: un file inbox può essere uscito dal repo, ma la riga puntatore resta nel task file per sempre (è l'indirizzo storico). Salta quel basename e prosegui.
   - **File con `branch:` → salta**, non accendere. I due token sono gate distinti e cumulativi: `pull-repos` accende `drainable` al merge quando il branch è la sola cosa che manca, ma un file che porta ancora `branch:` non è in esercizio comunque. Leggi il marker con `inbox.sh parse` prima di decidere.
   - **Materializzazione incerta** — non sai se la feature è davvero in esercizio: `AskUserQuestion` all'utente, drainable sì/no. `No` salta l'intero giro, inbox vecchi compresi: la task è chiusa ma il file non descrive ancora un rilascio.
   - Un `marker` su un file già drainable è un no-op scritto: nessun danno, la riga 3 si riscrive identica.

   **6.5 — Conteggio dell'inbox.** Ultimo passo della fase doc, sullo stato finale del file:

   ```bash
   source "${CLAUDE_PLUGIN_ROOT}/scripts/docs/lib-doc.sh"
   n=$("${CLAUDE_PLUGIN_ROOT}/scripts/docs/inbox.sh" parse --file "{docs_root}/inbox/<basename>" --format tsv | grep -c $'^NOZIONE\t')
   (( n > LW_DOC_INBOX_NOZIONI )) && echo "[inbox] ${n} nozioni, soglia ${LW_DOC_INBOX_NOZIONI}"
   ```

   Sopra soglia riporta la riga in output e **prosegui**: non tagli, non splitti, non apri una task. È un dato per chi legge il checkpoint, non un gate — la soglia vive in `lib-doc.sh` e l'avviso dichiara il numero contro cui ha misurato.

7. **Aggiorna {docs_root}/tasks.md**
   1. Cella Prog della Tasks Overview e glifo dei nodi nel grafo dell'Execution Plan li scrivono le stesse due funzioni di `promote-ready` e `promote-wip`, mai tu a mano. `G` vale `✔️` se la task si è chiusa allo step 4, altrimenti `🟡`:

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

   2. `lw_tasks_md_graph_set` stampa da sé i nodi riscritti. Exit 1 senza nessuna riga è la task assente dal grafo, il caso normale di una task spot. Il `WARN` della cella Prog va nelle Segnalazioni. Non correggi il grafo a mano e non togli il 🔒 ai dipendenti: lo sblocco richiede di leggere tutte le dipendenze del dipendente.
   3. L'ordine fra questo step e la fase doc è **libero**: la Prog in `tasks.md` non è un gate per niente — a governare le sezioni dell'indice è il marker dentro il file inbox, che il 6.4 accende alla chiusura.

8. **Commit e push — fase tracking e doc**

   **Gira sempre**, anche se lo step 6 non ha traslocato niente: `tasks.md` è stato toccato allo step 7. Unica eccezione, working tree già pulito sul perimetro tracking+doc:

   ```bash
   git status --porcelain -- "{docs_root}/tasks.md" "{docs_root}/tasks/" "{docs_root}/inbox/" "{docs_root}/reference/INDEX.md"
   ```

   Output vuoto → salta lo step. Altrimenti pathspec esplicita:
   ```bash
   paths=("{docs_root}/tasks.md" "{docs_root}/inbox/<ogni file inbox toccato>.md")
   [[ -d "{docs_root}/reference" ]] && paths+=("{docs_root}/reference/INDEX.md")
   ${CLAUDE_PLUGIN_ROOT}/scripts/task/checkpoint-task-commit.sh --task ${taskId} --doc-message "docs(${taskId}): trasloco in inbox" "checkpoint(${taskId}): Prog + riesame" -- "${paths[@]}"
   ```

   `INDEX.md` entra nella pathspec solo se `{docs_root}/reference` esiste, con la stessa guardia della rigenerazione dello step 6.2.5. In un progetto la cui doc vive in un corpus di gruppo la cartella manca e l'indice non viene generato: nominato comunque, il path assente farebbe uscire 1 lo script.

   La pathspec nomina **ogni file inbox toccato**, non solo quello appena creato: il riesame (6.1) riscrive il corpo di un inbox nato in un checkpoint precedente e il 6.4 ne riscrive la riga marker, e un file modificato ma fuori pathspec resta dirty nel worktree, con un riesame che nessun commit porta su main.

   Nessun file sotto `inbox/` toccato → pathspec col solo `tasks.md` e **ometti `--doc-message`**.

   - **la pathspec dopo `--`** è obbligatoria: il push della fase codice è già avvenuto e altre sessioni possono aver ripreso a lavorare — un `git add -A` qui rastrellerebbe lavoro non tuo.
   - **`--task`** è obbligatorio: senza `$LOOM_TASK`, cioè con la task nominata per argomento, lo script non avrebbe altro modo di risolvere il task file.

   **Hook `taskDone`** — solo se lo step 4 di questo giro ha portato Progress a `✔️ Done`, dopo il push riuscito dello step 8:

   ```bash
   "${CLAUDE_PLUGIN_ROOT}/scripts/config/project-config.sh" hooks taskDone --task ${taskId} --sha <sha>
   ```

   `<sha>` è l'ultimo commit che lo step 8 stampa — `-> commit 2 (doc-nozione, …)` se c'è, altrimenti `-> commit 1 (…)` — cioè lo stato finale della chiusura; con lo step 8 saltato, l'ultimo dello step 5. Le skill si invocano come dice §Hook di progetto. Un checkpoint che non chiude non solleva `taskDone`.

9. **Feedback finale**
   Riporta: avanzamento registrato, su quale sede è girato il riesame e cosa ha riscritto o eliminato, se il trasloco ha creato l'inbox e con quali marker, e — se la task si è chiusa — quali inbox sono diventati drainable e quali sono stati saltati (assenti, o congelati da `branch:`). Se la task si è chiusa con un parent di un altro repo, riporta su una riga propria la frase che lo step 4.3 assegna al feedback. Se il progetto dichiara hook, riporta anche quelli invocati in questo giro, evento per evento, col loro esito. Il feedback chiude con la sezione `🚦 Segnalazioni` (§🚦 Segnalazioni, sotto), sempre. Poi il ping TTS:
   ```bash
   source "${CLAUDE_PLUGIN_ROOT}/scripts/utils/say.sh" && say_auto "checkpoint $(say_id ${taskId}) done"
   ```
   In caso di errore nel commit/push: `say_auto "checkpoint $(say_id ${taskId}) failed"`.

## Hook di progetto — come si invocano

Gli step 5 e 8 sollevano due eventi che il progetto può legare a skill proprie in `.claude/loom-works.json` (`hooks.deliverableDone`, `hooks.taskDone`). Lo script dello step stampa:

- **nessuna riga, exit 0** → il progetto non dichiara hook su quell'evento: niente da fare.
- **righe `HOOK|<i>|<skill>` e una riga `ARGS=<argomenti>`** → per ogni `HOOK`, nell'ordine di `<i>`, invoca il tool `Skill` con `skill` = `<skill>` e `args` = il valore di `ARGS` copiato tale e quale. Una skill alla volta: la successiva parte quando la precedente ha dichiarato il suo esito.
- **exit non-zero** → nessuna skill per quell'evento. Il messaggio nomina il guasto: blocco `hooks` invalido, jq assente, task, DLV o sha non risolvibili.

**Un hook non ferma mai il checkpoint.** Commit e push sono già avvenuti, e l'hook non li riapre. Una skill che non esiste, che dà errore o che dichiara un esito di fallimento produce un avviso in linea — `⚠ hook <skill> fallito su DLV<n>: <motivo>`, o `su taskDone` — e una riga nelle Segnalazioni; le skill successive della lista e il resto del flusso girano comunque. Nessun secondo tentativo: un hook fallito a metà ha già potuto scrivere fuori dal repo (un commento sulla issue), e lo scriverebbe due volte. Un exit non-zero dello script vale uguale: `⚠ hook <evento> non invocati: <messaggio>`.

Il body di una skill hook entra nel contesto a ogni invocazione e vale per quell'hook soltanto: quando la skill ha dichiarato l'esito, riprendi dallo step che segue. Ciò che la skill hook fa resta suo, e nessun suo file entra nelle pathspec del checkpoint.

## 🚦 Segnalazioni — la sezione fissa del report

> Stato e requisiti rinviati: factory · T12 §Custodia — un limite del triage si segnala lì, non si apre una task qui.

Una segnalazione è un problema incontrato durante il checkpoint che chiede una decisione: un difetto fuori perimetro, un rischio, un residuo, una cosa che hai lasciato com'era, una cosa che hai corretto di tua iniziativa. Ogni segnalazione ha tre uscite — **subito** (si risolve ora), **task** (diventa una task), **ignora** (non si fa, e se torna parla) — e ogni decisione diventa uno **scenario** su disco. Formato e sede: `${CLAUDE_PLUGIN_ROOT}/docs/triage-format.md`.

**La sezione c'è sempre, anche vuota**: l'assenza di segnalazioni è un fatto dichiarato, non una dimenticanza. La forma è fissa, perché è ciò che chi rilegge i transcript cerca:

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

A zero segnalazioni, una riga sola: `**🚦 Segnalazioni** — nessuna`, senza tabella.

**La tabella e la riga di sintesi stanno fra il titolo e le righe `**S{N}** — `, con almeno una segnalazione.** L'umano decide leggendo la tabella, spesso con una regola sola per tutte le righe («le semplici subito», «i bloccanti come ritieni opportuno»), e una regola così si applica riga per riga solo a valori chiusi.

- **Una riga per segnalazione**, nell'ordine delle `S{N}`, comprese quelle che hai corretto di tua iniziativa. La prima cella porta `S{N}` senza grassetto e la segnalazione in poche parole: il testo intero sta nella riga `**S{N}** — ` sotto, ed è quello che lo scenario cita.
- **Ogni cella porta un valore solo, dal vocabolario chiuso della sua colonna:**
  - **Gravità** — che cosa succede se la segnalazione resta com'è. `alta`: la segnalazione, lasciata com'è, produce un guasto silenzioso, la perdita di un dato o di un segnale, un'esposizione di sicurezza, oppure la rottura di un contratto che altri componenti leggono. `media`: la segnalazione produce un malfunzionamento o un risultato sbagliato che chi lo incontra vede e può aggirare. `bassa`: la segnalazione non ha effetto sul comportamento: forma, leggibilità, un residuo.
  - **Semplicità del rimedio** — quanto costa chiuderla. `alta`: il rimedio è noto, riguarda pochi punti di un file, non richiede nessuna decision e si chiude nella conversazione del report. `media`: il rimedio è noto, ma si estende a più file o a più componenti, oppure richiede test da scrivere. `bassa`: il rimedio non è noto, oppure richiede una decision di design, una misura o un lavoro in un altro progetto.
  - **Bloccante** — `sì, per <cosa blocca>`: un lavoro non può procedere o chiudersi finché la segnalazione resta aperta, e `<cosa blocca>` nomina quel lavoro: un DLV, un criterio di accettazione, la chiusura della task, il rilascio, un'altra task. `no`: nessun lavoro aspetta la segnalazione.
- **La riga di sintesi** nomina le segnalazioni bloccanti con ciò che bloccano, dichiara che le altre non bloccano e indica la più grave, o le più gravi a parità di gravità: «Blocca S{N}, per <cosa blocca>; non bloccano S{N} e S{N}; la più grave è S{N}.» Senza bloccanti: «Nessuna blocca; la più grave è S{N}.»
- **I valori sono il tuo self-report, non una misura.** Li assegni tu, che hai prodotto la segnalazione, e nessun altro attore li verifica: guidano l'umano, che poi decide l'uscita. Definizioni e regola: `${CLAUDE_PLUGIN_ROOT}/docs/triage-format.md` §La tabella delle segnalazioni.
- **Ogni scenario riporta i tre valori della riga della sua `S{N}`**, copiati tali e quali dalla tabella: lo scenario che scrivi prima di stampare la sezione e quelli che scrivi dopo la risposta. I valori restano i tuoi anche quando l'umano li contesta, e la sua correzione entra nell'approfondimento. Il valore di Bloccante va fra virgolette doppie e senza backtick, perché la shell eseguirebbe un backtick come comando.

- **`S{N}` numera da 1 dentro questo report**, e la riga porta l'id e la segnalazione, nient'altro: il testo dopo `— ` è quello che lo scenario cita byte per byte.
- **Un hook di progetto fallito è sempre una segnalazione** (§Hook di progetto): `S{N} — hook <skill> fallito su DLV<n>: <motivo>` (o `su taskDone`), oppure `S{N} — hook <evento> non invocati: <messaggio dello script>`. L'avviso in linea si perde nel transcript; la riga qui è ciò che l'umano decide.
- **Ciò che hai corretto di tua iniziativa sta dentro la sezione, con «subito» già marcato e chi = agente — mai in un inciso del report.** «Ho corretto un difetto pre-esistente» è una decisione che hai già preso: resta ribaltabile solo se l'umano la vede fra le segnalazioni. Prima di stampare la sezione ne scrivi lo scenario:

  ```bash
  "${CLAUDE_PLUGIN_ROOT}/scripts/task/triage.sh" scenario --slug <slug> --uscita subito --chi agente \
    --momento flusso --skill checkpoint-task --gravita <gravità> --semplicita <semplicità> \
    --bloccante "<bloccante>" --no-commit <<'SCENARIO'
  <la segnalazione, identica al testo della riga S{N}>
  SCENARIO
  ```

- **Tu non ignori.** Una segnalazione che ritieni irrilevante la riporti comunque con le tre uscite: un tuo ignora è una segnalazione non stampata, e lo script lo rifiuta con `--chi agente`.

Gli scenari si scrivono con `--no-commit`, uno per segnalazione, e si committano insieme — i path sono quelli che lo script stampa (`-> scenario scritto:`):

```bash
source "${CLAUDE_PLUGIN_ROOT}/scripts/utils/lib.sh" \
  && lw_git_add_n_commit "triage(${taskId}): <N> scenari" <path>... \
  && lw_git_push "$(lw_current_branch)"
```

### Le direttive dell'umano, prima della sezione

**Con almeno una segnalazione, prima di comporre la sezione, un comando confronta le segnalazioni con le direttive dell'umano.** Una direttiva è una regola permanente, che nomina una classe di segnalazioni e la loro uscita. Contratto: `${CLAUDE_PLUGIN_ROOT}/docs/triage-format.md` §Le direttive. Le sezioni fra parentesi qui sotto sono di `triage/directives-contract.md` di factory, la fonte delle regole, che in esecuzione non si apre.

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

- **Una sola chiamata per report, con un blocco per segnalazione**, e una riga vuota fra un blocco e l'altro. Ne restano fuori le segnalazioni che hai già corretto di tua iniziativa, perché il loro rimedio è già stato eseguito (§La valutazione, §La dichiarazione dei field).
- **`severity`, `simplicity` e `blocking`** sono la Gravità, la Semplicità del rimedio e il Bloccante della riga della tabella. Assegnali prima della chiamata, e non cambiarli dopo.
- **`reserved` vale `sì`** quando il rimedio richiede un atto dell'umano, per esempio un acquisto o una firma, oppure un'azione irreversibile, un cambio dello scope del parent della task, una decisione architetturale di alto livello, l'approvazione di un permesso o un'azione negata dal controllo dei permessi (§La dichiarazione dei field, §Il parent). Nessuna direttiva decide quella segnalazione. Nel dubbio `sì`.
- **`reserved` vale `sì` anche su ogni segnalazione regolata dalle parole con cui l'umano ha lanciato questo lavoro**, perché quelle parole valgono come deroga a una direttiva che le contraddice: se l'umano ha scritto di non correggere niente, per esempio, su ogni segnalazione che chiede una correzione. Le parole di una session che guida il lavoro non sono una deroga, a meno che citino quelle dell'umano (§La dichiarazione dei field).
- **`path`** è un path che la segnalazione tocca, relativo alla project root ed esistente: una riga per path, e nessuna riga quando la segnalazione non ne tocca (§Le uscite ammesse).
- **Non leggere le direttive**, né nella loro sede né negli scenari: chi conosce la regola può dichiarare, senza accorgersene, il valore che produce l'uscita voluta (§La dichiarazione dei field).

Lo script stampa:

| Riga | Che cosa fai |
|---|---|
| `OUTCOME\|S{N}\|decide <uscita> <id>` | una direttiva ha deciso la segnalazione, e lo scenario è già scritto |
| `OUTCOME\|S{N}\|` con `uncovered`, `conflict`, `interpella` o `reserved` | la segnalazione resta aperta: non eseguirla e non raccomandare un'uscita (§L'umano) |
| `LINE\|S{N}\|<riga>` | stampi `<riga>`, coi suoi due spazi di testa: sotto una segnalazione decisa al posto delle tre uscite, sotto una aperta dopo le tre uscite |
| `SCENARIO=<path>` | committi `<path>` insieme agli altri scenari, senza aprirlo |
| `REPORT\|<testo>` | stampi `<testo>` in fondo alla sezione |

**Con un exit diverso da zero nessuna segnalazione è stata decisa.** Se il messaggio dice che la dichiarazione è malformata, correggine la forma, non i valori, e ripeti la chiamata. Altrimenti stampi la sezione senza direttive, con in fondo la riga `⚠ Direttive del triage non valutate: <messaggio dello script>`.

**Esegui le uscite decise prima di stampare la sezione**, che è l'ultimo testo del turno: un lavoro successivo la sostituirebbe con altro testo. Nessuna parola dell'umano indica la forma dell'uscita, e vale quella di default (§L'esecuzione dell'uscita):

- **`subito`** — esegui il rimedio, e committalo con la sua pathspec.
- **`task`** — apri una task nuova: invoca `/loom-works:create-task` in modalità YOLO, con `yolo <la segnalazione>` come argomento. Non aggiungere mai un DLV a una task esistente, perché la scelta della task che ospita il lavoro spetta all'umano.
- **`ignora`** — non c'è altro da eseguire.

`subito` e `task` agiscono nel progetto che la segnalazione nomina, oppure in questo. In un altro progetto li esegue una session figlia (`${CLAUDE_PLUGIN_ROOT}/docs/triage-format.md` §L'uscita eseguita in un altro progetto).

- **Un'uscita che non riesci a eseguire torna all'umano**, per esempio per un permesso negato, per un progetto che non si risolve o per un gate rosso: stampi la segnalazione sotto `Da decidere:`, con le tre uscite e la riga ``  motivo: decisa <uscita> dalla direttiva `<id>`, non eseguita: <perché>``. Lo scenario già scritto resta.
- **Una segnalazione che nasce da un rimedio** va sotto `Da decidere:`, con la riga `  motivo: nata da un rimedio`. Non la passi allo script: un rimedio che genera segnalazioni coperte avvierebbe un ciclo senza limite (§La valutazione).

**Le segnalazioni decise vengono stampate fra la tabella e quelle aperte**, e a loro l'umano non deve rispondere (§La visibilità delle decision):

```
Decise dalle tue direttive:

**S{N}** — <la segnalazione, su una riga>
  ☑ <uscita> · direttiva `<id>`

Da decidere:

**S{N}** — <la segnalazione, su una riga>
  subito · task · ignora
  motivo: <motivo>
```

- **Le due etichette compaiono solo con almeno una segnalazione decisa.** Una segnalazione che hai corretto di tua iniziativa va sotto `Da decidere:`.
- **L'ordine è fisso**: chi rilegge il report attribuisce un `☑` alla segnalazione che lo precede, e un `☑` in fondo farebbe sembrare decisa l'ultima segnalazione aperta.
- **La tabella comprende tutte le segnalazioni**, e la riga di sintesi riguarda solo quelle da decidere.
- **Se le direttive hanno deciso tutte le segnalazioni**, il titolo della sezione è `**🚦 Segnalazioni** — tutte decise`, e mancano la riga di sintesi e la parte `Da decidere:`.

### L'antenato che decide prima dell'umano

**Con almeno una segnalazione aperta, subito prima di stampare la sezione, invia la richiesta all'antenato.** Un antenato della task, cioè una task lungo la catena dei `**Parent Task**`, può avere una delega permanente dell'umano sulle segnalazioni: una direttiva `judgment`. Lo script cerca l'antenato più vicino che ne ha una e chiede al deck una session di quell'antenato (`directives-contract.md` di factory, §Il parent). Contratto: `${CLAUDE_PLUGIN_ROOT}/docs/escalation-format.md`.

```bash
"${CLAUDE_PLUGIN_ROOT}/scripts/task/escalate.sh" request ${taskId} --skill checkpoint-task <<'SEGNALAZIONI'
<la sezione, identica a quella che stamperai>
SEGNALAZIONI
```

- **La sezione va passata intera.** Lo script inoltra le sole segnalazioni che l'antenato può decidere: restano fuori quelle decise da una direttiva e quelle che spettano all'umano, con la riga `motivo: reserved`, `motivo: interpella` o `motivo: decisa`.
- **Ogni riga `REPORT|<testo>` entra in fondo alla sezione**, dopo l'ultima `S{N}`, senza il prefisso `REPORT|`. Se lo script non ne stampa, la sezione resta com'è.
- **Nessun valore di `REQUEST=` cambia il resto del report.** La sezione viene stampata intera, con le tre uscite di ogni segnalazione aperta, e il turno si chiude senza attendere la risposta dell'antenato (`directives-contract.md` di factory, §L'umano).
- **Un exit diverso da zero non ferma il report**: in fondo alla sezione va la riga `⚠ Segnalazioni non inoltrate: <messaggio dello script>`.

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

- **Uno script, di commit**: nessuno script di analisi, i deliverables chiusi si ricavano dalla conversazione.
- **Due fasi di commit**: la fase codice (step 5) chiude e pusha il lavoro prima che la doc cominci; la seconda (step 8) porta `tasks.md` e l'eventuale trasloco con pathspec esplicita. Un fallimento della fase doc non porta con sé il codice.
- **Due eventi, ognuno dopo il proprio push**: `deliverableDone` dopo lo step 5, solo per i DLV spuntati in questo giro; `taskDone` dopo lo step 8, solo nel giro che chiude. Un checkpoint che non spunta e non chiude non invoca niente.
- **Riesame ≠ archivio**: il riesame (6.1) è il lavoro della fase doc anche quando nessun trasloco scatta — ed è il grosso del lavoro dopo il primo, perché da lì in avanti c'è solo lui. Un checkpoint che non riscrive mai niente sta saltando la fase, non risparmiandola. Sull'inbox vale di più che sul task file: rigiudica un file già pubblicato e indicizzato, letto da chi non ha la task in mano.
- **Il file inbox è WIP finché la task è aperta**: l'owner è la task, e il corpo si estende, si riscrive e si sfoltisce a ogni checkpoint — le tre operazioni e la regola degli id stanno in `${CLAUDE_PLUGIN_ROOT}/docs/inbox-format.md`. Il congelamento arriva con `drainable` (6.4): da lì l'unica scrittura ammessa è la riga marker (lo sblocco di `pull-repos`).
- **Solo detached**: niente analisi del diff, stage selettivo obbligatorio — ogni commit porta la propria pathspec.
- **Nessuna allerta sul numero di file**: l'accumulo degli inbox è libero — nessun cap, nessun tetto. L'unico conteggio è quello del 6.5, dentro un singolo file, e stampa un numero senza chiedere niente.
