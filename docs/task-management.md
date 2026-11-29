# Task Management

Le task vengono tracciate in `docs/tasks.md` ed eseguite nel worktree del progetto.

## Struttura

Una task viene eseguita nel worktree principale del progetto, su main oppure sul branch dichiarato nel campo `**Branch**:` del task file (§Doc Impact). loom-works non crea, non esegue il merge e non rimuove worktree: è ammesso creare a mano un worktree git, ma nessuna skill lo gestisce.

## Task List

L'unica fonte di verità è `docs/tasks.md`, che contiene:
- **Tasks Overview** (tabella): ID, Priority, Progress, descrizione
- **Execution Plan** (grafo delle dipendenze con cross-deps)

Il prefisso delle task, `T`, è fisso nel codice; contatore unico, ID incrementali (T01, T02, …).

I task file si trovano in `docs/tasks/T{N}-{slug}.md`; il materiale di supporto si salva in una **task folder**, o in una scratch folder se non appartiene a nessuna task (§Task Folder).

## Quale task è attiva

Ogni consumer risolve la task con la stessa cascata: **`arg esplicito → $LOOM_TASK`**. Se mancano entrambi, nessuna task è attiva e nessun file del worktree funge da ripiego.

- **arg** — l'ID indicato nell'invocazione (`/loom-works:run-task T48`). Ha la precedenza, o una sessione già vincolata non potrebbe più chiedere un'altra task.
- **`$LOOM_TASK`** — il binding di **sessione**, esportato all'avvio (`deck-run`). Il worktree non è legato a nessuna task: N sessioni parallele nello stesso worktree lavorano ognuna sulla sua, e solo l'env identifica la task di ognuna.

La cascata è implementata **una volta**, in `lw_resolve_task` (`scripts/utils/lib.sh`); il markdown delle skill, che non può eseguire `source` su uno script bash, usa il wrapper `scripts/task/resolve-task.sh`. Entrambi restituiscono `TASK_ID` · `TASK_FILE` · `TASK_SRC` ∈ `arg|env`: la provenienza resta dichiarata, non implicita.

**La task viene scritta in contesto da un solo canale**: l'hook `SessionStart` (`inject-task.sh`) legge da `$LOOM_TASK` l'id della task e scrive la task in contesto. Un task file **non va importato con @** in `CLAUDE.md`: verrebbe caricato in ogni sessione del progetto, e una sessione legata a un'altra task vedrebbe due task attive divergenti.

## Grafo dipendenze

Le catene sono **design**, non generate dagli script: si scrivono a mano nell'Execution Plan di `docs/tasks.md` in pianificazione, e nessuna skill ne aggiunge. Ogni catena inizia con un'etichetta libera seguita da `:` e da almeno due spazi.

```
Legend: 🟢 Ready  🟡 In Progress  ✔️ Done  🔒 Locked

Epica T10 (nome):   ✔️T01 → ✔️T02 → 🟡T03 → T04 → T05
Spot:               ✔️T06 → 🟡T07 → T08 → T09

Cross-deps:
| Task | Parent | Cross Deps |
| ---- | ------ | ---------- |
| T04  | T03    | ✔️T06       |
| 🔒T11 | T10    | ✔️T02, T09  |
```

Ciclo di vita: `🔵 → 🟢 preflight fatto → 🟡 → ✔️`. Tabella e grafo usano due alfabeti distinti: 🔒 compare solo nel grafo, 🔵 solo nella tabella. Nel grafo una task senza emoji è in attesa.

**Aggiornamenti**: `preflight-task` → Prog 🟢 + emoji grafo, solo da 🔵 · `run-task` → Prog 🟡 + emoji grafo · `checkpoint-task` → Prog (🟡/✔️) + emoji grafo · `create-task` → aggiunge la riga alla tabella.

## Task

- `/loom-works:create-task {id} {name}` — crea la task
- `/loom-works:run-task [{id}] [perimetro eseguibile]` — esegue i DLV (perimetro eseguibile `1,3-5`; senza perimetro, tutti gli aperti), promuove la task a 🟡 e crea un commit leggero per ogni DLV chiuso
- `/loom-works:checkpoint-task [{id}]` — esegue il checkpoint e il commit (file task + docs/tasks.md)

Flusso: `create-task → preflight-task → run-task ⇄ checkpoint-task`. Il preflight è obbligatorio a Size L; alle altre Size si esegue quando emergono dubbi di design. Più task in parallelo nello stesso worktree: §Detached.

**Parentela fra task**: il campo `**Parent Task**: T{N}` viene scritto a mano nella task child, e il parent riporta in Acceptance `- [ ] T{N} (<maniglia>) chiusa`. Alla chiusura della task child, il suo `checkpoint-task` spunta quella checkbox nel parent e la riconosce dall'id, non dalla frase.

**Epiche (task cappello)**: `Size: Epic` marca il cappello. Serve un marker: la parentela viene scritta dalla **task child**, e il task file del parent non elenca le proprie task child. Il cappello contiene visione, ordine delle fasi e in Acceptance una checkbox per task child; le task child contengono il lavoro eseguibile. Una **lista custom** (`Size: Custom`; vale anche il vecchio nome `Size: Mandate`) elenca nel proprio file membri anche di epiche diverse. Epica e lista custom sono i due **perimetri orchestrabili**: nessuna delle due copia stato o cifre dei membri, e `run-task` non le esegue. Membri: `resolve-task.sh <id> --members`; formato: `perimeter-format.md`.

**Materiale della task**: la sezione `## Materiale` dichiara i file di **alto rilievo**, non l'inventario della folder. Voce = glifo + path + maniglia verbo+oggetto. 📖 fonte · 🔬 analisi · 📤 prodotto · 🎬 stato dell'orchestrator · `📁/` = radice della task folder (campo `Folder`). 💎 marca un oggetto da portare fuori prima della chiusura: è un flag dopo il glifo di ruolo (`📤💎`), non un ruolo (§Task Folder).

### Detached (più task in parallelo, stesso worktree)

Ogni task è detached: è legata alla sessione, mai al worktree. Una sessione si lega a una task in due modi, stesso regime: aperta dal deck, che imposta `$LOOM_TASK`, oppure con l'ID esplicito in ogni comando. Il worktree ospita N task in parallelo, una per sessione Claude, e il repo viene modificato anche da altri. Ne derivano due regole:

- **Nessuna analisi del diff** al checkpoint: il diff del worktree includerebbe anche il lavoro delle altre task. I deliverable chiusi si ricavano dal contesto della conversazione.
- **Ogni commit dichiara la propria pathspec**: la lista dei file viene passata allo script, e lo stage altrui resta intatto. Senza pathspec `checkpoint-task-commit.sh` termina con errore senza commit: un `git add -A` includerebbe il lavoro delle altre sessioni, e la contaminazione, silenziosa, emergerebbe solo dopo il push.

Vincoli:
- **Task auto-contenute**: ogni sessione lavora su una sola task.
- **No file overlap**: se due task modificano gli stessi file, evita tu i conflitti (sequenza, non parallelismo reale).
- **Checkpoint sequenziali**: due `checkpoint-task` simultanei possono scrivere in concorrenza su `tasks.md` e `git`. Coordinali tu.

### Doc Impact — sede unica, riesame, trasloco

Le nozioni di una task risiedono in **un posto solo per volta**, e il task file dichiara quale: la sede è `## Doc Impact` finché contiene le voci, il file inbox della task quando contiene al loro posto `→ inbox <basename> · storia: <sha>`. Ogni `checkpoint-task` **riesamina** la sede corrente, riscrivendo o eliminando, con i soli criteri indipendenti (`doc-management.md` §Imbuto). Nessun marker di esito.

Il **trasloco** viene eseguito **una volta sola**, al primo checkpoint con voci da spostare, e crea l'inbox della task (`inbox.sh new`, cappello = parent aperto o task stessa). Ordine vincolante: commit del task file **con** le voci, poi il file inbox, poi la riga puntatore. Da allora l'inbox è WIP e appartiene alla task, che può estenderlo, riscriverlo e sfoltirlo (`inbox-format.md`), finché alla **chiusura** viene impostato `drainable` e l'inbox si congela.

Una task su branch dichiara `**Branch**:` nel task file (si scrive a mano come `Parent Task`; se assente vale `main`). Il suo inbox contiene `branch:<nome>` e mai `drainable`: lo sblocco spetta a `pull-repos`, quando trova il file su main. `branch:` non congela l'inbox per la task proprietaria. L'inbox congelato resta dov'è, indicizzato.

**La fase doc viene eseguita dopo il commit e il push del codice**, mai prima: il push rende il lavoro visibile alle altre sessioni, e un fallimento della fase doc non coinvolge il codice.

## Task Folder

La task folder contiene il materiale di una task (artefatti, dump, analisi, script). Il nome segue lo schema `.YY-MM-DD-{slug}`: il punto iniziale la ordina in cima. **Posizione = project root, sempre**: mai sotto `docs/tasks/`, che contiene solo i task file `.md`.

- **Assegnata, non creata**: `create-task` e `set-task-folder` scrivono il campo `**Folder**:` senza eseguire `mkdir`: la directory viene creata con il primo file che vi scrivi (`Write` crea le directory intermedie; da bash, `mkdir -p` sul path del campo). Campo popolato e directory assente indicano materiale non ancora prodotto, mai un errore. Il campo è sempre presente, vuoto se la task non ha folder.
- **Temporanea, come il task file**: la potatura delle task chiuse elimina task file, folder e riga di `tasks.md`. Il deck la esegue ogni giorno se il progetto dichiara `purgeDays`, la skill `clean-tasks` su richiesta. Una folder dichiarata o citata per nome da un'altra task resta finché quella task esiste. Chi produce un oggetto utile anche dopo la task (script, query, foglio) lo sposta fuori dalla folder prima della chiusura; nessun file durevole (doc, config, codice) punta dentro una task folder o a un task file. 💎 su una voce di `## Materiale` marca un oggetto ancora da spostare: `checkpoint-task` non chiude la task finché l'oggetto resta nella folder, e gli script di potatura non la eliminano.
- **Quando**: `create-task` assegna la folder a size **L**/**Epic**; a S/M solo su richiesta (`"con folder"` nelle Note utente).
- **Comandi**: retroattiva `/loom-works:set-task-folder {taskId}` · orfana, senza task, `/loom-works:scratch-new <slug>`.
- **CWD invariato**: le skill workflow non eseguono mai `cd`: il cwd resta la project root. Dentro la folder si lavora solo su scelta esplicita dell'utente.
