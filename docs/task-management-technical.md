# Task Management - Dettagli Tecnici

---

La panoramica del sistema (struttura, grafo delle dipendenze, comandi principali) è descritta in [Task Management](./task-management.md).

---

## Esempi Comandi

### Ciclo di una task

```bash
# Crea la task
/loom-works:create-task T319 "Setup database models"

# Congela le decisioni di design (obbligatorio a Size L)
/loom-works:preflight-task T319

# Esegue i deliverable, poi il checkpoint
/loom-works:run-task T319
/loom-works:checkpoint-task T319
```

---

## Workflow Interno Task - Dettagli

### run-task (Esecutore)

La skill esegue i **deliverable** di una task, uno alla volta, e può essere lanciata più volte, su perimetri eseguibili diversi.

**Fasi**:

1. **Gate `Epic` / `Custom`** — un cappello o una lista custom non viene eseguito: la skill elenca i membri (`resolve-task.sh --members`) e si ferma
2. **Perimetro eseguibile** — `task-deliverables.sh` risolve `--scope "1,3-5"` sui numeri degli id; senza `--scope` il perimetro comprende tutti i DLV aperti. I DLV vengono eseguiti nell'ordine del file. Un DLV aperto senza id, un id inesistente o ritirato, una spec malformata, un perimetro eseguibile vuoto, un DLV con una dipendenza aperta non eseguita prima o un DLV già `[x]` nominato nello scope causano un errore secco
3. **Gate preflight** — nessun dubbio architetturale deve essere aperto: la sezione `## Decisions` è obbligatoria per `L`, e per `S`/`M` lo è quando il dubbio emerge. La skill non pone domande inline. Un blocco `### Preflight` con l'heading `— premessa decaduta` non vale come preflight eseguito, a nessun Size: il preflight si è interrotto davanti a una premessa smentita dalla misura senza porre domande, e i DLV si basano su un meccanismo che la misura ha già smentito
4. **Rito** — `Size` determina quanta validazione e quanta pianificazione precedono il codice (`S` nessuna · `M` leggera · `L` profonda + piano top-down)
5. **Promozione 🟡** — `promote-wip.sh` aggiorna tre posti insieme e crea un commit dedicato, solo da 🔵 o 🟢
6. **Ciclo per-DLV** — la skill svolge il lavoro, spunta `[x]`, crea il commit `run(Txx): DLVn <maniglia>` con una pathspec esplicita ed esegue il push

**Definition of Done** (per deliverable, non per task):

- Il DLV è chiuso davvero: i test passano e la build termina senza errori
- Il DLV viene spuntato con `[x]` e registrato in un commit leggero, che contiene il codice e la spunta, senza `Prog`
- Un DLV che non si chiude non viene spuntato: la skill dichiara la fermata, e i DLV successivi restano intatti

### Il formato di un DLV

Un deliverable è una checkbox in colonna zero di `## Deliverables Checklist`, e una riga indentata fa parte del testo della voce precedente.

```
DLV       - [ ] DLV<n>[ · req DLV<a>[, DLV<b>…]] · <testo>
Retired   Retired: DLV<n>[, DLV<m>…]
```

- **id**: il numero di un DLV nuovo è il più alto della task più uno, compresi gli id ritirati, anche quando il DLV viene inserito a metà della lista. Un id non cambia e non viene riusato
- **`req`**: i DLV della stessa task da cui il DLV dipende. Una dipendenza fra due task si scrive in `## Dependencies`
- **`Retired:`**: l'ultima riga della sezione, con gli id dei DLV rimossi dalla lista
- **perimetro eseguibile**: `1,3-5` indica gli id 1, 3, 4 e 5. Un range comprende gli id esistenti fra i suoi estremi e salta quelli ritirati, che `SCOPE_SKIPPED` elenca. Un id inesistente o ritirato, nominato da solo, causa un errore

Il formato viene letto da `task-deliverables.sh`, da `scripts/orchestrator/deliverables.py`, dal deck e da cockpit. Un progetto con task file scritti prima degli id si migra con un comando, che può essere ripetuto:

```bash
"${CLAUDE_PLUGIN_ROOT}/scripts/task/migrate-deliverable-ids.sh" --commit <root del progetto>
```

Lo script assegna a ogni DLV la sua posizione nella lista, cioè il numero con cui i commit e i Progress Log già lo nominano. I task file con modifiche non committate vengono elencati e non modificati.

### checkpoint-task (Checkpoint)

La skill salva il progresso ed esegue il commit delle modifiche.

**Quando usarlo**:

- Dopo una review approvata
- A fine giornata (checkpoint intermedio)
- Prima di passare a un'altra task

**Epica e lista custom**: su `Size: Epic` o `Size: Custom` la skill non esegue il proprio flusso e invoca `checkpoint-perimeter`, che riallinea il file del perimetro orchestrabile a ciò che i membri hanno scritto, aggiorna la Prog ed esegue il commit del solo file del perimetro orchestrabile con `tasks.md`.

### Pattern di Iterazione

```
# Task
create → preflight → run → checkpoint

# Checkpoint intermedio (fine giornata)
run → checkpoint → (pausa) → run → checkpoint
```

---

## Naming Convention

| Elemento | Pattern | Esempio (illustrativo) |
| -------- | ------- | ---------------------- |
| Task ID  | `T{N}`  | `T319`                 |

Il prefisso `T` delle task è hardcoded e il counter è unico (ID incrementali).

---

## Legend Progress/Priority

I marcatori seguenti sono lo standard per il tracking nelle task table.

### Prog (colonna emoji-only)

| Emoji | Significato |
| ----- | ----------- |
| 🔵 | Non iniziata |
| 🟢 | Preflight eseguito (design congelato, zero codice) |
| 🟡 | In corso |
| ✔️ | Completata |

Il ciclo di vita è `🔵 → 🟢 → 🟡 → ✔️`. Il verde viene scritto da `preflight-task`, e solo su una task `🔵`: in qualunque altro stato la cella resta intatta, perché la skill è rieseguibile e un nuovo preflight su una task chiusa non deve riaprirla.

`🔒` (bloccata da cross-deps) resta **esclusivo del grafo Execution Plan** e non compare mai in tabella.

### Pri (colonna emoji-only)

| Emoji | Significato |
| ----- | ----------- |
| 🔥 | Priorità alta |
| ⚡ | Priorità media |
| 🔹 | Priorità bassa |

---

## Esempio Task Table

La tabella mostra il formato standard della lista delle task (Task max 100 caratteri).

| ID   | Pri | Prog | Task (max 100)                                                                                       |
| ---- | --- | ---- | ---------------------------------------------------------------------------------------------------- |
| T319 | 🔥 | ✔️   | Task completata              |
| T321 | ⚡ | 🟡   | Task in corso                |
| T322 | ⚡ | 🟢   | Task con il preflight eseguito |
| T323 | ⚡ | 🔵   | Task non iniziata            |
