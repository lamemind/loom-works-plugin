# Task Management

Le task vengono tracciate nella lista `tasks/0-tasks.md` ed eseguite nel worktree del progetto, e questo contratto non viene iniettato ai subagent.

## Struttura

Una task viene eseguita nel worktree principale del progetto, su main oppure sul branch dichiarato nel campo `**Branch**:` del task file. Un campo vuoto o assente indica `main`. loom-works non crea, non esegue il merge e non rimuove worktree.

## Task List

L'unica fonte di verità è la lista `tasks/0-tasks.md`, che contiene:
- **Tasks Overview** (tabella): ID, Priority, Progress, descrizione
- **Execution Plan** (grafo delle dipendenze con cross-deps)

Il prefisso delle task, `T`, è fisso nel codice, e gli ID crescono da un contatore unico (T01, T02, …).

I task file si trovano accanto alla lista, in `tasks/T{N}-{slug}.md`. Un progetto che non ha ancora spostato le task tiene la lista in `docs/tasks.md` e i task file in `docs/tasks/`: script e deck leggono `tasks/0-tasks.md` quando il file esiste, e `docs/tasks.md` negli altri casi.

## Quale task è attiva

Ogni consumer risolve la task con la stessa cascata: **`arg esplicito → $LOOM_TASK`**. Se mancano entrambi, nessuna task è attiva e nessun file del worktree funge da fallback.

- **arg** — l'ID indicato nell'invocazione (`/loom-works:run-task T48`). L'argomento ha la precedenza, perché altrimenti una sessione già vincolata non potrebbe chiedere un'altra task.
- **`$LOOM_TASK`** — il binding di **sessione**, esportato all'avvio (`deck-run`). Il worktree non è legato a nessuna task: N sessioni parallele nello stesso worktree lavorano ognuna sulla sua, e solo l'env identifica la task di ognuna.

**La task viene inserita nel contesto da un solo canale**: l'hook `SessionStart` (`inject-task.sh`) legge l'id da `$LOOM_TASK` e inserisce la task nel contesto. Un task file **non va importato con @** in `CLAUDE.md`: verrebbe caricato in ogni sessione del progetto, e una sessione legata a un'altra task vedrebbe due task attive divergenti.

## Grafo dipendenze

Le catene sono **design**: si scrivono a mano nell'Execution Plan della lista in pianificazione, e nessuna skill ne aggiunge. Ogni catena inizia con un'etichetta libera seguita da `:` e da almeno due spazi.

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

**Aggiornamenti**: la Prog e il glifo del grafo vengono scritti da `preflight-task` (🟢, solo da 🔵), da `run-task` (🟡) e da `checkpoint-task` (🟡 o ✔️), e `create-task` aggiunge la riga alla tabella.

## Task

- `/loom-works:create-task {id} {name}` — crea la task
- `/loom-works:run-task [{id}] [perimetro eseguibile]` — esegue i DLV aperti, tutti o quelli del perimetro eseguibile (`1,3-5`), con un commit per ogni DLV chiuso
- `/loom-works:checkpoint-task [{id}]` — esegue il checkpoint e il commit (task file e lista)

Flusso: `create-task → preflight-task → run-task ⇄ checkpoint-task`. Il preflight è obbligatorio a Size L; alle altre Size si esegue quando emergono dubbi di design.

**Parentela fra task**: il campo `**Parent Task**: T{N}` viene scritto a mano nella task child, e il parent riporta in Acceptance `- [ ] T{N} (<maniglia>) chiusa`. Alla chiusura della task child, il suo `checkpoint-task` spunta quella checkbox nel parent e la riconosce dall'id, non dalla frase.

**Epiche (task cappello)**: `Size: Epic` marca il cappello. Serve un marker: la parentela viene scritta dalla **task child**, e il task file del parent non elenca le proprie task child. Una **lista custom** (`Size: Custom`; vale anche il vecchio nome `Size: Mandate`) elenca nel proprio file membri anche di epiche diverse. Epica e lista custom sono i due **perimetri orchestrabili**: nessuna delle due copia stato o cifre dei membri, e `run-task` non le esegue. I membri si leggono con `resolve-task.sh <id> --members`.

**Materiale della task**: la sezione `## Materiale` dichiara i file di **alto rilievo**, non l'inventario della folder. 📖 fonte · 🔬 analisi · 📤 prodotto · 🎬 stato dell'orchestrator · `📁/` = root della task folder (campo `Folder`). 💎 marca un oggetto da portare fuori prima della chiusura: è un flag dopo il glifo di ruolo (`📤💎`), non un ruolo (§Task Folder).

### Detached (più task in parallelo, stesso worktree)

Il worktree ospita N task in parallelo, una per sessione, e ne derivano due regole:

- **Nessuna analisi del diff** al checkpoint: il diff del worktree includerebbe anche il lavoro delle altre task. I deliverable chiusi si ricavano dal contesto della conversazione.
- **Ogni commit dichiara la propria pathspec**: la lista dei file viene passata allo script, e lo stage altrui resta intatto. Un `git add -A` includerebbe il lavoro delle altre sessioni, e la contaminazione emergerebbe solo dopo il push.

Ogni sessione lavora su una sola task. Due task che modificano gli stessi file, e due checkpoint che scrivono la lista nello stesso momento, vanno eseguiti in sequenza.

## Task Folder

La task folder contiene il materiale di una task, e il suo nome segue lo schema `.YY-MM-DD-{slug}`. **La folder sta sempre nella project root**, mai nella cartella dei task file, che contiene solo file `.md`.

- **Assegnata, non creata**: `create-task` e lo script `set-task-folder.sh` scrivono il campo `**Folder**:` senza creare la directory, che nasce con il primo file scritto.
- **Temporanea, come il task file**: la prune delle task chiuse elimina task file, folder e riga della lista. Un oggetto utile anche dopo la task va spostato fuori dalla folder prima della chiusura, e nessun file durevole punta dentro una task folder o a un task file. 💎 su una voce di `## Materiale` marca un oggetto ancora da spostare: `checkpoint-task` non chiude la task finché l'oggetto resta nella folder.
- **CWD invariato**: le skill non eseguono mai `cd`, e il cwd resta la project root.
