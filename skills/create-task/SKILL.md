---
name: create-task
description: Create a new task in the project task list with automation-ready metadata.
allowed-tools: Bash(*), Read, Write, Edit, AskUserQuestion
---
**Lista delle task** — primo passo, prima di ogni altra cosa:

```bash
"${CLAUDE_PLUGIN_ROOT}/scripts/utils/tasks-paths.sh"
```

Lo script stampa la lista delle task di **questo** progetto (`TASKS_LIST`, cioè `tasks/0-tasks.md` oppure `docs/tasks.md`) e la cartella dei task file (`TASKS_DIR`). Usa i due valori in ogni punto in cui sotto compaiono `{tasks_list}` e `{tasks_dir}`. Lo stato della shell non viene conservato fra un'invocazione Bash e la successiva, quindi ricava i valori una volta sola e riusali in forma letterale.

Crea una nuova task. La skill supporta due modalità:
- **Interattiva** (default): i dettagli vengono chiesti all'utente
- **YOLO**: tutto viene dedotto dalla descrizione, senza alcuna domanda

Input utente:
~~~human
$ARGUMENTS
~~~

## Rilevamento Modalità

Cerca nell'input le keyword **"yolo"**, **"no domande"**, **"senza domande"**
- Se una keyword è presente → modalità YOLO
- Altrimenti → modalità interattiva

## Task Folder — Policy

La decisione è binaria, `CREATE_FOLDER=yes|no`:
- Trigger esplicito nell'input dell'utente: `"con task folder"`, `"con folder"`, ecc. → `CREATE_FOLDER=yes`
- In alternativa, determina il valore dalla Size della task:
  - **Size = L | Epic** → `CREATE_FOLDER=yes`
  - **Size = S | M** → `CREATE_FOLDER=no`

Nel file del template, il campo `**Folder**:` viene compilato automaticamente dallo script (step 3b) con il path relativo alla root `./.YY-MM-DD-slug`.

`CREATE_FOLDER=yes` **assegna il nome** e non crea la directory: la folder viene creata sul disco quando qualcuno vi scrive il primo file. Il campo `**Folder**:` compilato risponde già alla domanda «dove va il materiale», e per rispondere non serve una folder vuota.

> ⚠️ La task folder si trova nella **root del progetto**, **mai** sotto `{tasks_dir}/`, che contiene solo file `.md`. Il nome e la posizione vengono decisi da `set-task-folder.sh` allo step 3b: non inventarli a mano.

---

## Modalità YOLO

Quando la modalità è attiva, deduci automaticamente:
- **Nome task**: dalla descrizione → kebab-case (prime 3-4 parole significative)
- **Priorità**: Med (default)
- **Size**: M (default). Valori: S (express), M (standard), L (full validation), Epic (task cappello, non eseguibile)
- **Durata**: 1-2 ore (default)
- **Dipendenze**: nessuna
- **Acceptance criteria**: "- [ ] Implementare quanto descritto"
- **Deliverables**: "- [ ] DLV1 · Codice funzionante"

Esempio: `/loom-works:create-task yolo migliorare logging dei servizi`
→ Nome: `migliorare-logging-servizi`, Desc: "Migliorare logging dei servizi"

---

## Flusso di Creazione

### 1. Generazione ID task
```bash
TASK_ID=$(${CLAUDE_PLUGIN_ROOT}/scripts/utils/get-next-task-id.sh)
```
Output: l'ID completo, pronto all'uso (es: T319, T320). Il prefisso `T` è hardcoded.

### 2. Raccolta dettagli (solo modalità interattiva)
1. **Nome task**: verifica che il formato sia kebab-case
2. **Priorità**: High/Med/Low
3. **Size**: S/M/L/Epic (S = express, M = standard, L = full validation, Epic = task cappello che non viene eseguita: il lavoro è contenuto nelle task child, vedi `docs/task-management.md` §Epiche)
4. **Durata stimata**
5. **Servizi coinvolti**: bridge, runner, scheduler, pocketbase, xvfb, vnc
6. **File critici**
7. **Acceptance criteria**
8. **Deliverables**, e per ogni deliverable i DLV della task da cui dipende, quando ce ne sono
9. **Dipendenze**: le task da cui questa dipende, indicate per ID; nessuna se l'utente non ne nomina. Le dipendenze vengono scritte nella sezione `## Dependencies` del task file. L'ID di una task di un altro repo viene scritto unito al nome del repo, `- factory·T41 (maniglia)`: se la voce riportasse solo `T41`, l'orchestrator aspetterebbe il T41 di questo progetto (`docs/perimeter-format.md` §Rimandi fra repo)

**Una cifra in un AC è contata, non stimata**: la regola vale anche in YOLO. Se la soglia dipende da una misura, come i byte di un file, le occorrenze, le righe o il tempo, la misura viene eseguita prima di scrivere la riga, e la riga riporta il valore di partenza accanto all'obiettivo (`da 43.206 a ≤ 26.000`), oppure l'obiettivo è relativo a quel valore (`sotto il 60% di oggi`). Una cifra tonda senza la misura accanto è una promessa che il preflight smentirà al primo `wc -c`.

### 3. Creazione file task
Crea `{tasks_dir}/${TASK_ID}-${taskName}.md` usando il template `${CLAUDE_PLUGIN_ROOT}/templates/task-template.md`.

Ogni deliverable riceve un id, da `DLV1` in avanti: `- [ ] DLV1 · <testo>`. Una dipendenza da altri DLV della task viene scritta fra l'id e il testo, `- [ ] DLV4 · req DLV2, DLV3 · <testo>`, e nel file un DLV segue sempre quelli da cui dipende, perché senza un Run Plan `run-task` li esegue nell'ordine del file. La tabella di `## Run Plan` resta senza righe: le scrive il preflight.

Scrivi `**Parent Task**` e `**Work Package**` solo quando il contesto li nomina, anche in YOLO, e altrimenti lascia vuoti i due campi. `Work Package` contiene il puntatore al work package da cui nasce la task, nella forma `<path>#<anchor>`: il path di un file, relativo alla root del progetto, e un'anchor interna al file. loom-works non risolve il puntatore.

### 3b. Task folder (condizionale)

Se `CREATE_FOLDER=yes` (vedi §Task Folder — Policy):

```bash
${CLAUDE_PLUGIN_ROOT}/scripts/task/set-task-folder.sh ${TASK_ID} --slug ${task-name}
```

Lo script assegna in autonomia la folder canonica `{project_root}/.${YYYY-MM-DD}-${task-name}` (campo Folder + git add del task file). **Nessun `mkdir`**: la directory non viene creata ora, ma insieme al primo file. Non crearla in anticipo con un `mkdir` manuale, e mai sotto `{tasks_dir}/`.

### 4. Finalizzazione
```bash
${CLAUDE_PLUGIN_ROOT}/scripts/task/create-task.sh ${TASK_ID} ${task-name} "${descrizione_breve}" ${priority}
# Priority: High | Med | Low
# descrizione_breve: max 100 caratteri (troncata automaticamente dallo script)
```
- Lo script aggiunge la task alla tabella Tasks Overview di `{tasks_list}` (formato: `| ID | Pri | Prog | Task (max 100) |`)
- Lo script esegue il commit e il push delle modifiche

### 5. Feedback finale
- Path del file creato
- ID assegnato
- Suggerisci la review del file
- Esegui il ping TTS di fine creazione (la pre-analisi per compilare la task può durare >1min → l'utente va avvisato che la task è pronta):
  ```bash
  source "${CLAUDE_PLUGIN_ROOT}/scripts/utils/say.sh" && say_auto "task $(say_id ${TASK_ID}) created"
  ```

---

## Convenzione TTS

Prima di ogni `AskUserQuestion`, esegui:
```bash
source "${CLAUDE_PLUGIN_ROOT}/scripts/utils/say.sh" && say_auto "domanda su <topic 3-7 parole specifiche>"
```
Il topic è l'argomento concreto della domanda. NO ai topic generici.

---

## Note di Esecuzione

- Usa sempre path assoluti
- Se il nome della task contiene spazi → convertilo in kebab-case
- Formato del timestamp: YYYY-MM-DD HH:mm
- Adattati al branch corrente senza forzare cambi
