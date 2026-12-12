---
name: run-task
description: Esegue i deliverable di una task: perimetro eseguibile dichiarabile sui DLV, un commit per DLV chiuso, rito di validazione scelto in base alla Size.
allowed-tools: Bash(*), Task, Read, Edit, Write, Glob, Grep, TodoWrite, Skill
---

**Docs root** — primo passo, prima di ogni altra cosa:

```bash
"${CLAUDE_PLUGIN_ROOT}/scripts/utils/docs-root.sh"
```

Lo script stampa la docs-root di **questo** progetto (per esempio `runtime`; il default è `docs`). Usa il valore ottenuto in ogni punto in cui sotto compare `{docs_root}`. Il valore dipende dal progetto e viene letto dal file di configurazione del progetto in cui lavori: non darlo per scontato e non riprenderlo da un'altra sessione. Lo stato della shell non viene conservato fra un'invocazione Bash e la successiva, quindi ricava il valore una volta sola e riusalo in forma letterale.

## Note utente
~~~human
$ARGUMENTS
~~~

Dalle Note utente leggi due cose, e due sole: l'**ID della task** (per esempio `T310`) e il **perimetro eseguibile**, cioè i DLV da eseguire, in qualunque forma l'utente lo scriva: `solo DLV5`, `1,2,6`, `dal 3 all'8`, `fermati al 4`. Converti il perimetro eseguibile nella spec dello script (§2). Tutto il resto è un'istruzione libera e vale quanto qualunque altra riga del prompt.

## 0. Presenta la task

Ricava il task file con lo script, mai a mano: la cascata `arg → $LOOM_TASK` è unica per tutta la famiglia:

```bash
${CLAUDE_PLUGIN_ROOT}/scripts/task/resolve-task.sh ${taskId}
```

`${taskId}` è l'ID trovato nelle Note utente; se le note non contengono un ID, ometti l'argomento. Lo script stampa `TASK_ID` · `TASK_FILE` (assoluto) · `TASK_SRC` ∈ `arg|env`. Un exit non-zero indica che nessun binding è risolvibile: chiedi all'utente quale task eseguire e non procedere per tentativi.

Leggi **sempre** `TASK_FILE` con `Read`: il task file può mancare del tutto dal contesto (invocazione on-the-fly) oppure comparirvi troncato (budget dell'hook di iniezione).

## 1. Gate `Size: Epic` e `Size: Custom` — dichiara e fermati

Questo controllo viene eseguito prima di ogni altra cosa, e prima del fallback su Size assente; altrimenti un'epica o una lista custom verrebbe eseguita come una task media. Un perimetro eseguibile dichiarato nelle Note utente **non** apre il gate.

Una task `Size: Epic` è un contenitore: tutto il suo lavoro sta nelle task child. Una task `Size: Custom` è una lista custom, cioè il perimetro orchestrabile che elenca nel proprio task file le task di epiche diverse e le task orfane, e tutto il suo lavoro sta nei membri (`${CLAUDE_PLUGIN_ROOT}/docs/perimeter-format.md`); `Size: Mandate`, il nome precedente, ha lo stesso valore. Nessuna delle due ha un lavoro eseguibile proprio. Non aprire nessun deliverable e non scrivere codice. Stampa invece:

- che `${taskId}` è un'epica, o una lista custom, e che `run-task` non la esegue
- l'elenco dei membri con la loro Prog, ottenuto da `${CLAUDE_PLUGIN_ROOT}/scripts/task/resolve-task.sh ${taskId} --members`: le task child per un'epica, la lista `## Membri` per una lista custom. Una riga `TASK_MEMBER_MISSING=<id>` indica un membro dichiarato senza task file, che compare nell'elenco come tale
- l'invito a eseguire un membro (`/loom-works:run-task T{N}`) o a chiedere il quadro della situazione con `/loom-works:recap-status-epic ${taskId}`

Poi termina, senza promozione, senza ping TTS e senza fase Doc Impact, perché non è stato fatto nessun lavoro.

## 2. Perimetro eseguibile — quali DLV entrano

I deliverable sono **oggetti indirizzabili**, numerati **per posizione a partire da 1** sulle checkbox in colonna zero di `## Deliverables Checklist`. Non contare i deliverable a occhio: il conteggio viene eseguito dallo script che spunta anche le voci (§6), perché due conteggi diversi divergerebbero al primo task file con una forma inattesa.

```bash
${CLAUDE_PLUGIN_ROOT}/scripts/task/task-deliverables.sh ${taskId} [--scope "1,3-5"]
```

- **Nessun perimetro eseguibile nelle Note utente** → invoca lo script senza `--scope`: il perimetro eseguibile comprende **tutti i DLV ancora `[ ]`**, nell'ordine del file.
- **Perimetro eseguibile dichiarato** → convertilo in una spec: una lista `1,2,6`, un range `3-8` o una combinazione dei due, `1,3-5,9`. «Fermati al 4» su una task ai primi DLV diventa `1-4`.

Lo script stampa una riga per ogni deliverable, `DLV|<n>|open⎪done|in⎪out|<testo>`, più `SCOPE_RESOLVED` e `SCOPE_COUNT`. Il testo è sempre l'ultimo campo perché può contenere `|`.

**Con un exit non-zero fermati e riporta l'errore all'utente.** Lo script rifiuta un indice fuori range, una spec malformata, un perimetro eseguibile vuoto e un DLV già `[x]` nominato esplicitamente: un deliverable completato non viene mai rieseguito, nemmeno quando è l'unico richiesto, e per rifarlo davvero l'utente toglie la spunta a mano. Non ripiegare su «eseguo quello che ho capito»: un run-task che lavora su un insieme diverso da quello annunciato è indistinguibile a valle da uno corretto.

**Dichiara il perimetro eseguibile in apertura**, prima di aprire qualunque file di lavoro; la dichiarazione è il contratto con chi ti ha invocato:

```
🎯 Perimetro eseguibile: DLV 3, 5, 6 di 8
   ▶ DLV3 <maniglia>
   ▶ DLV5 <maniglia>
   ▶ DLV6 <maniglia>
   ⏸ fuori dal perimetro eseguibile: DLV1, 2, 4, 7, 8
   ✔️ già chiusi: (nessuno)
```

## 3. Gate preflight — mai partire con dubbi architetturali aperti

Il piano deve essere chiaro **prima** che tu scriva codice. Le aspettative vengono congelate da `preflight-task`, non da te: questa skill non pone nessuna domanda architetturale inline.

- **Size L** → preflight **obbligatorio**. Senza preflight la task viene rifiutata: fermati e rimanda a `/loom-works:preflight-task ${taskId}`.
- **Size S/M** → preflight **preteso quando emergono dubbi**. Finché la strada è chiara procedi; al primo dubbio architetturale fermati e rimanda, senza decidere tu e senza chiedere in chat.

Il blocco `## Decisions` datato nel task file attesta lo stato «Preflight fatto», e vale anche un marker esplicito di «nessuna ambiguità». La Prog 🟢 è il glifo derivato, mentre la fonte è il file.

**Non vale un blocco il cui heading contiene `— premessa decaduta`**: quel blocco registra un preflight che si è fermato davanti a una premessa smentita dalla misura, senza porre domande. Se è il blocco `### Preflight` più recente, fermati **qualunque sia la Size** e rimanda prima alla ricostruzione delle premesse nel task file, poi a `/loom-works:preflight-task ${taskId}`: i DLV poggiano su un meccanismo che la misura ha smentito, e la loro esecuzione produce lavoro ben formato su un terreno falso.

## 4. Rito di validazione — lo sceglie `Size`

`Size` e perimetro eseguibile sono **ortogonali**: Size stabilisce quanta validazione e quanta pianificazione precedono il codice, il perimetro eseguibile stabilisce su quali DLV si lavora.

| Size | Rito |
|------|------|
| **S** | Nessuno. Leggi, implementa, testa ed esegui la build. |
| **M** | Validazione leggera: requisiti chiari e dipendenze dichiarate presenti. Usa `TodoWrite` solo se servono più di 3 passi distinti. |
| **L** | Validazione profonda (collocazione dell'implementazione, requisiti a monte verificabili e presenti, librerie esterne dichiarate) · scomposizione con `TodoWrite` in micro-step, ciascuno validabile · piano top-down prima di modificare il codice. |

Size assente → tratta la task come **M**.

Nessuna Size prevede checkpoint di feedback: il punto di fermo è il commit di ogni DLV descritto in §6, e una task L può chiudersi in un'unica passata. L'esecuzione è unsupervised: qualità e correttezza prevalgono sulla velocità, e l'utente controllerà ogni riga.

## 5. Promozione a 🟡 — subito prima di scrivere codice

Dopo i gate (§1, §3), e dopo il piano quando Size è L:

```bash
${CLAUDE_PLUGIN_ROOT}/scripts/task/promote-wip.sh ${taskId}
```

Lo script aggiorna insieme la cella `Prog`, il nodo del grafo e il campo `Progress` del task file, poi esegue da sé il commit e il push. Promuove **solo da 🔵 e da 🟢**; da ✔️ o 🔒 dichiara il no-op e non modifica niente, così un id sbagliato non riapre una task chiusa.

Il commit è dedicato e immediato perché `tasks.md` è condiviso: una promozione lasciata fuori da un commit finisce nel commit della prima altra sessione che ne esegue uno, con il contenuto giusto e l'attribuzione sbagliata.

## 6. Il ciclo — un DLV alla volta

Per ogni DLV del perimetro eseguibile, **in ordine**:

1. **Lavora** il deliverable fino a chiuderlo davvero: implementa, testa ed esegui la build.
2. **Spunta** la voce: `${CLAUDE_PLUGIN_ROOT}/scripts/task/task-deliverables.sh ${taskId} --check <n>`
3. **Committa** solo il codice di quel DLV, insieme alla spunta appena scritta:

   ```bash
   source "${CLAUDE_PLUGIN_ROOT}/scripts/utils/lib.sh" \
     && lw_git_add_n_commit "run(${taskId}): DLV<n> <maniglia>" <path>... "${TASK_FILE}" \
     && lw_git_push "$(lw_current_branch)" \
     && git log -1 --format='DLV_SHA=%h' -- "${TASK_FILE}"
   ```

   La pathspec è **obbligatoria** e la componi tu, elencando i file che hai modificato per quel deliverable, perché l'indice è un'area comune del worktree e un commit senza path include anche ciò che altre sessioni hanno messo in stage. La pathspec tiene inoltre separato un DLV dal successivo.

   `DLV_SHA` è il commit del DLV, ricavato come l'ultimo commit che modifica il task file e non come `HEAD`, perché un'altra sessione sullo stesso worktree può eseguire un commit fra il tuo commit e la riga successiva. Il valore compare solo se il commit e il push sono riusciti.
4. **Hook di progetto** — solleva l'evento `deliverableDone` solo se il passo 3 ha stampato `DLV_SHA`:

   ```bash
   "${CLAUDE_PLUGIN_ROOT}/scripts/config/project-config.sh" hooks deliverableDone --task ${taskId} --dlv <n> --sha <DLV_SHA>
   ```

   Se manca `DLV_SHA`, il commit o il push non è riuscito: l'evento non viene sollevato, perché la skill hook riceverebbe un commit che le altre sessioni non vedono, e il guasto viene riportato nel report.

   - **Nessuna riga, exit 0** → il progetto non dichiara hook su questo evento: passa al DLV successivo.
   - **Righe `HOOK|<i>|<skill>` e una riga `ARGS=<argomenti>`** → per ogni `HOOK`, nell'ordine di `<i>`, invoca il tool `Skill` con `skill` = `<skill>` e `args` = il valore di `ARGS` copiato tale e quale. Invoca una skill alla volta: la successiva parte quando la precedente ha dichiarato il suo esito.
   - **Exit non-zero** → non invocare nessuna skill per questo DLV. Il messaggio dello script indica il guasto: blocco `hooks` non valido, jq assente, oppure task, DLV o sha non risolvibili.

   **Un hook non ferma mai il ciclo.** Il DLV ha già il commit e il push, e l'hook non lo riapre. Una skill che non esiste, che restituisce un errore o che dichiara un esito di fallimento produce un avviso in linea, `⚠ hook <skill> fallito su DLV<n>: <motivo>`, e una riga nel report; le skill successive della lista e i DLV successivi vengono eseguiti comunque. Non ripetere il tentativo: un hook fallito a metà può aver già scritto fuori dal repo (un commento sull'issue), e un secondo tentativo scriverebbe quel contenuto due volte. Un exit non-zero dello script segue la stessa regola: produce `⚠ hook deliverableDone non invocati su DLV<n>: <messaggio>` e una sola riga nel report, anche se si ripete a ogni DLV.

   Il body di una skill hook viene inserito nel contesto a ogni invocazione e vale soltanto per quell'hook. Quando la skill ha dichiarato l'esito, tornano a valere le regole di questo ciclo: prossimo DLV del perimetro eseguibile, commit leggero, nessuna fase doc. Il lavoro della skill hook resta suo: non viene spuntato e non entra nel commit di nessun DLV.

Il commit è **leggero**: contiene il codice e la spunta, e non modifica `Prog`, il Progress Log o l'inbox. Il tracking e la doc restano compito di `checkpoint-task`, l'unico che chiude la task (✔️, `Done at`, spostamento delle nozioni). Non svolgere qui il suo lavoro.

Se non riesci a chiudere un DLV, **non spuntarlo e non committarlo come fatto**: fermati, dichiara quale DLV è e perché, e lascia intatti quelli successivi. Un DLV non chiuso non solleva `deliverableDone`.

## 7. Chiusura

```bash
source "${CLAUDE_PLUGIN_ROOT}/scripts/utils/say.sh" && say_auto "$(say_id ${taskId}) done"
```

In caso di blocco reale: `say_auto "$(say_id ${taskId}) blocked"`.

Poi riporta quali DLV sono chiusi e quali restano aperti nel task file e, per ogni DLV chiuso, gli hook invocati con il loro esito (quando il progetto ne dichiara), e suggerisci `/loom-works:checkpoint-task` per il checkpoint (Prog, Progress Log, fase doc).

**La riga di chiusura.** Quando ogni DLV del perimetro eseguibile è stato spuntato e committato, scrivi in fondo al report la riga `✅ Run completato`, da sola, e dopo la riga non invocare altri strumenti. Quando il run si ferma prima, su un DLV non chiuso o su un commit non riuscito, non scrivere la riga. Lo script del flusso dell'orchestrator e la conversazione che guida il passo con `drive-task` leggono solo il testo scritto dopo l'ultimo strumento invocato, e contano il run come completo solo con la riga e con i DLV del perimetro eseguibile spuntati nel task file (`${CLAUDE_PLUGIN_ROOT}/docs/flow-format.md` §La lettura di un turno).

## Artefatti e materiale di lavoro

Output intermedi che non sono codice del progetto (dump, analisi, findings, script di supporto) → dentro la **task folder**, mai sparsi nel repo né sotto `{docs_root}/tasks/`.

- La task folder vive in **project root**, dot-prefixed; il campo `📁 Folder` la mostra root-relative (`./.YY-MM-DD-slug`). Sotto `{docs_root}/tasks/` stanno **solo** i task file `.md` — **mai** una folder.
- **Non creare folder a mano** (`mkdir`). Crearla/agganciarla solo via skill:
  - task senza folder che ora serve → `/loom-works:set-task-folder ${taskId}`
  - materiale fuori dal ciclo task → `/loom-works:scratch-new <slug>`
- CWD resta sempre project root: scrivi nei file passando il path della folder, non con `cd`.

## Doc Impact (append libero durante l'esecuzione)

Se durante run-task individui nozioni documentali (decisioni di design, pattern non ovvi, gotcha, conoscenza che merita di essere documentata), **aggiungile direttamente** alla sede corrente. Formato: un bullet con la **nozione** e l'**ancora primaria** (tag, keyword, comando o pattern).

**La sede è dichiarata dalla sezione `## Doc Impact` del task file**, ed è una sola. Se la sezione contiene le voci, scrivi lì. Se contiene la riga `- → inbox <basename> · storia: <sha>`, il `checkpoint-task` ha già spostato le voci e la sede è quel file: scrivi in `{docs_root}/inbox/<basename>`, con id `max(nN)+1` e senza rinumerare nessuna voce. Il formato e le operazioni sono descritti in `${CLAUDE_PLUGIN_ROOT}/docs/inbox-format.md`. Un inbox che contiene `drainable` alla riga 3 è congelato: non scriverci e riporta la nozione all'utente.

**La voce resta viva, senza marker.** Finché la task è attiva, le voci vengono riscritte ed eliminate, e sei autorizzato, anzi tenuto, a riscrivere o eliminare le voci esistenti quando il codice che stai scrivendo le smentisce: anche run-task riesamina le voci, e la sede non è un archivio ad append. La nozione resta indicizzata nell'inbox della task: nessuna skill la sposta in `reference/`.
