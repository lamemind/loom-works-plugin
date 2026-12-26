---
name: run-task
description: Esegue i deliverable di una task: perimetro eseguibile dichiarabile sui DLV, un commit per DLV chiuso, rito di validazione scelto in base alla Size.
allowed-tools: Bash(*), Task, Read, Edit, Write, Glob, Grep, TodoWrite, Skill
---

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

Poi termina, senza promozione e senza ping TTS, perché non è stato fatto nessun lavoro.

## 2. Perimetro eseguibile — quali DLV entrano

Ogni deliverable ha un **id**, `DLV<n>`, scritto dopo la checkbox, e i numeri del perimetro eseguibile sono i numeri degli id. L'ordine dei numeri può essere diverso dall'ordine del file. Il perimetro eseguibile viene risolto dallo script che spunta anche le voci (§6), mai a occhio.

```bash
${CLAUDE_PLUGIN_ROOT}/scripts/task/task-deliverables.sh ${taskId} [--scope "1,3-5"]
```

- **Nessun perimetro eseguibile nelle Note utente** → invoca lo script senza `--scope`: il perimetro eseguibile comprende i DLV aperti del **run successivo** del `## Run Plan`, cioè del primo run che ne ha, e il run si ferma dopo il suo ultimo DLV, anche quando nella task restano altri DLV aperti. Senza Run Plan comprende **tutti i DLV ancora `[ ]`**, nell'ordine del file.
- **Perimetro eseguibile dichiarato** → convertilo in una spec: una lista `1,2,6`, un range `3-8` o una combinazione dei due, `1,3-5,9`. «Fermati al 4» su una task ai primi DLV diventa `1-4`.

Lo script stampa una riga per ogni deliverable, `DLV|<n>|open⎪done|in⎪out|<testo>`, più `SCOPE_RESOLVED`, cioè i DLV nell'ordine di esecuzione, e `SCOPE_COUNT`. Con un Run Plan l'ordine è quello del piano, e lo script stampa anche `SCOPE_RUNS`, cioè i run a cui appartengono i DLV, e una riga `RUN|…` per ogni run. Il testo è l'ultimo campo perché può contenere `|`, e comincia con `req DLV<n>` quando il DLV dipende da altri DLV. La riga `SCOPE_SKIPPED` elenca gli id ritirati compresi in un range: riportali nella dichiarazione di apertura.

**Con un exit non-zero fermati e riporta l'errore all'utente.** Lo script rifiuta un DLV aperto senza id, un id inesistente o ritirato, una spec malformata, un perimetro eseguibile vuoto, un DLV che dipende da un DLV aperto non eseguito prima, un Run Plan non valido, e un DLV già `[x]` nominato esplicitamente: un deliverable completato non viene mai rieseguito, nemmeno quando è l'unico richiesto, e per rifarlo davvero l'utente toglie la spunta a mano. Non ripiegare su «eseguo quello che ho capito»: un run-task che lavora su un insieme diverso da quello annunciato è indistinguibile a valle da uno corretto.

**Dichiara il perimetro eseguibile in apertura**, prima di aprire qualunque file di lavoro; la dichiarazione è il contratto con chi ti ha invocato:

```
🎯 Perimetro eseguibile: run 2 — DLV 3, 5, 6 di 8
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

**Domande in attesa.** Se il task file contiene `## Awaiting Answer`, confronta ogni voce con il perimetro eseguibile prima di promuovere la task:

- **voce superata**, perché la risposta si trova già nel task file o nelle Note utente, oppure perché il lavoro che ferma è già chiuso: rimuovila con `"${CLAUDE_PLUGIN_ROOT}/scripts/task/awaiting-answer.sh" ${taskId} --close D1@<chat>`, dove `<chat>` sono i primi caratteri dell'id scritto nella voce
- **voce valida che ferma un DLV del perimetro eseguibile**, o che in `Blocks` non nomina nessun DLV: fermati e riporta la domanda, la raccomandazione e la chat che aspetta la risposta. Non rispondere al posto dell'umano, e non scrivere una voce nuova
- **voce valida che ferma soltanto altri DLV**: riportala nella dichiarazione di apertura e prosegui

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

Per ogni DLV del perimetro eseguibile, **nell'ordine di `SCOPE_RESOLVED`**:

1. **Lavora** il deliverable fino a chiuderlo davvero: implementa, testa ed esegui la build.
2. **Spunta** la voce: `${CLAUDE_PLUGIN_ROOT}/scripts/task/task-deliverables.sh ${taskId} --check <n>`
3. **Committa** solo il codice di quel DLV, insieme alla spunta appena scritta:

   ```bash
   source "${CLAUDE_PLUGIN_ROOT}/scripts/utils/lib.sh" \
     && lw_git_add_n_commit "run(${taskId}): DLV<n> <maniglia>" <path>... "${TASK_FILE}" \
     && lw_git_push "$(lw_current_branch)"
   ```

   La pathspec è **obbligatoria** e la componi tu, elencando i file che hai modificato per quel deliverable, perché l'indice è un'area comune del worktree e un commit senza path include anche ciò che altre sessioni hanno messo in stage. La pathspec tiene inoltre separato un DLV dal successivo.

Il commit è **leggero**: contiene il codice e la spunta, e non modifica `Prog` né il Progress Log. Il tracking resta compito di `checkpoint-task`, l'unico che chiude la task (✔️, `Done at`). Non svolgere qui il suo lavoro.

Se non riesci a chiudere un DLV, **non spuntarlo e non committarlo come fatto**: fermati, dichiara quale DLV è e perché, e lascia intatti quelli successivi.

### Quando il run si ferma e aspetta l'umano

**Un run già promosso che si ferma scrive nel task file ciò che aspetta dall'umano**, e la chat conserva le spiegazioni. La regola vale per una domanda, un dubbio architetturale, un DLV non chiuso, un commit o un push non riuscito, e per il segnale di blocco di un altro plugin, di cui la voce riporta il path del file. Non vale per un arresto dei §1-§3, per un'azione negata dal controllo dei permessi, né per una domanda posta con `AskUserQuestion`, che non chiude il turno.

Lancia lo script prima del testo finale, insieme al ping di §7, perché dopo il testo finale non va invocato nessuno strumento:

```bash
"${CLAUDE_PLUGIN_ROOT}/scripts/task/awaiting-answer.sh" ${taskId} --ask <<'QUESTIONS'
- **D1** — ${la domanda in una frase, comprensibile senza la chat}
  - **Recommendation**: ${la risposta che consigli, e il motivo}
  - **Blocks**: run · ${i DLV fermi}
QUESTIONS
```

- L'id è `D<n>` per una domanda e `W<n>` per un'attesa senza domanda, con il primo numero libero nella chat, e il testo finale riporta lo stesso id. Ogni campo occupa una riga sola.
- Con un exit diverso da zero il task file resta com'era: correggi il testo se l'errore riguarda il formato o un hook, altrimenti riporta nel testo finale che la domanda non si trova nel task file, con il motivo.

**Il turno che riceve la risposta rimuove la voce prima di riprendere il lavoro**, con `"${CLAUDE_PLUGIN_ROOT}/scripts/task/awaiting-answer.sh" ${taskId} --close D1`, che ha un commit proprio. Le voci senza risposta restano nella sezione. Rimuovi allo stesso modo una voce che trovi superata, anche senza una risposta.

## 7. Chiusura

```bash
source "${CLAUDE_PLUGIN_ROOT}/scripts/utils/say.sh" && say_auto "$(say_id ${taskId}) done"
```

In caso di blocco reale: `say_auto "$(say_id ${taskId}) blocked"`, dopo la voce in `## Awaiting Answer` (§6).

Poi riporta quali DLV sono chiusi e quali restano aperti nel task file, e suggerisci `/loom-works:checkpoint-task` per il checkpoint (Prog, Progress Log). Quando il Run Plan contiene un altro run aperto, indica il suo numero e i suoi DLV: viene eseguito in una conversazione nuova, dopo il checkpoint, e mai in questa.

**La riga di chiusura.** Quando ogni DLV del perimetro eseguibile è stato spuntato e committato, scrivi in fondo al report la riga `✅ Run completato`, da sola, e dopo la riga non invocare altri strumenti. Quando il run si ferma prima, su un DLV non chiuso o su un commit non riuscito, non scrivere la riga. Lo script del flusso dell'orchestrator e la conversazione che guida il passo con `drive-task` leggono solo il testo scritto dopo l'ultimo strumento invocato, e contano il run come completo solo con la riga e con i DLV del perimetro eseguibile spuntati nel task file (`${CLAUDE_PLUGIN_ROOT}/docs/flow-format.md` §La lettura di un turno).

## Artefatti e materiale di lavoro

Output intermedi che non sono codice del progetto (dump, analisi, findings, script di supporto) → dentro la **task folder**, mai sparsi nel repo né nella cartella dei task file.

- La task folder vive in **project root**, dot-prefixed; il campo `📁 Folder` la mostra root-relative (`./.YY-MM-DD-slug`). La cartella dei task file contiene **solo** file `.md`, **mai** una folder.
- **Non creare la folder a mano** con `mkdir`. Quando la task non ha una folder e il materiale ne richiede una, lo script `${CLAUDE_PLUGIN_ROOT}/scripts/task/set-task-folder.sh ${taskId}` scrive il nome della folder nel campo `**Folder**:`.
- CWD resta sempre project root: scrivi nei file passando il path della folder, non con `cd`.
