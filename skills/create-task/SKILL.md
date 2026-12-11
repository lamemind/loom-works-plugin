---
name: create-task
description: Create a new task in the project task list with automation-ready metadata.
allowed-tools: Bash(*), Read, Write, Edit, AskUserQuestion
model: opus
---
**Docs root** — il primo passo, da eseguire prima di ogni altra cosa:

```bash
"${CLAUDE_PLUGIN_ROOT}/scripts/utils/docs-root.sh"
```

Lo script stampa la docs-root di **questo** progetto (es. `runtime`; default `docs`). Usa il valore ottenuto ovunque sotto compaia `{docs_root}`. Il valore è specifico di ogni progetto e viene letto dal file di configurazione del progetto in cui lavori: non darlo per scontato e non riportarlo da un'altra sessione. Lo stato della shell non si conserva fra un'invocazione di Bash e l'altra: ricava il valore una volta e riusalo in forma letterale.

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

> ⚠️ La task folder si trova nella **root del progetto**, **mai** sotto `{docs_root}/tasks/`, che contiene solo i task file `.md`. Il nome e la posizione vengono decisi da `set-task-folder.sh` allo step 3b: non inventarli a mano.

---

## Modalità YOLO

Quando la modalità è attiva, deduci automaticamente:
- **Nome task**: dalla descrizione → kebab-case (prime 3-4 parole significative)
- **Priorità**: Med (default)
- **Size**: M (default). Valori: S (express), M (standard), L (full validation), Epic (task cappello, non eseguibile)
- **Durata**: 1-2 ore (default)
- **Dipendenze**: nessuna
- **Acceptance criteria**: "- [ ] Implementare quanto descritto"
- **Deliverables**: "- [ ] Codice funzionante"
- **Campi di progetto**: solo i valori nominati dal contesto o ereditati dal parent; gli altri restano vuoti (§2c)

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
8. **Deliverables**
9. **Dipendenze**: le task da cui questa dipende, indicate per ID; nessuna se l'utente non ne nomina. Le dipendenze vengono scritte nella sezione `## Dependencies` del task file. L'ID di una task di un altro repo viene scritto unito al nome del repo, `- factory·T41 (maniglia)`: se la voce riportasse solo `T41`, l'orchestrator aspetterebbe il T41 di questo progetto (`docs/perimeter-format.md` §Rimandi fra repo)

**Una cifra in un AC è contata, non stimata**: la regola vale anche in YOLO. Se la soglia dipende da una misura, come i byte di un file, le occorrenze, le righe o il tempo, la misura viene eseguita prima di scrivere la riga, e la riga riporta il valore di partenza accanto all'obiettivo (`da 43.206 a ≤ 26.000`), oppure l'obiettivo è relativo a quel valore (`sotto il 60% di oggi`). Una cifra tonda senza la misura accanto è una promessa che il preflight smentirà al primo `wc -c`.

### 2b. Cattura Doc Impact (sempre, sia interattivo che YOLO)

Analizza il contesto della conversazione immediatamente precedente all'invocazione di `create-task`, cioè la discussione che ha generato l'esigenza della task. Questo è il momento più ricco per catturare le nozioni documentali: il problema esplicitato, le decisioni emerse, i vincoli scoperti, i trade-off risolti, i pattern individuati.

**Scope della cattura: nozione + ancora. NON decidere il doc di destinazione.**

L'assegnazione della nozione a uno specifico file di documentazione è una decisione che richiede la conoscenza dell'intero panorama documentale, e non viene presa da nessuna skill: la nozione resta nell'inbox della task, indicizzata. Durante create-task quel contesto manca, e qualsiasi destinazione ipotizzata qui è una supposizione inaffidabile.

Estrai le nozioni e compila la sezione `## Doc Impact` del task file con un elenco puntato conciso. Per ogni nozione:

- **Nozione**: che cosa è emerso e merita di essere documentato (1-2 frasi, concrete)
- **Ancora primaria**: il trigger concreto che la documentazione dovrebbe esporre (tag, keyword, comando, pattern). Esempio: `"interpretare il flag --watch del comando build"` è un'ancora; `"interazione con l'umano"` non lo è.

Se non emerge nulla di significativo, scrivi: `*Nessuna nozione documentale emersa al create-task.*`

**Nessun marker.** La voce resta **viva**: finché la task è attiva, la voce può essere riscritta ed eliminata, e viene mantenuta allineata al codice dal preflight, dal run e dal riesame del checkpoint. Lo spostamento nell'inbox della task spetta a `checkpoint-task`, mai a questa skill: qui il task file è appena stato creato e `## Doc Impact` è necessariamente la sede.

**Pattern dell'utente**: se l'input contiene "come appena discusso", "come discusso", "come emerso" o varianti, la discussione precedente è la fonte principale: non chiedere conferme, cattura le nozioni e procedi.

**YOLO**: questa cattura è sempre attiva, anche in modalità YOLO. La domanda all'utente viene omessa, ma il contesto della conversazione viene letto comunque.

### 2c. Campi di progetto (sempre, sia interattivo che YOLO)

Un progetto può dichiarare in `.claude/loom-works.json` campi propri dell'header del task file (blocco `taskFields`, es. la user story Jira di riferimento). Le chiavi vengono dichiarate dal progetto, non dal template, e i valori vengono raccolti da te in questo step.

```bash
"${CLAUDE_PLUGIN_ROOT}/scripts/config/project-config.sh" fields
```

- **Nessuna riga, exit 0** → il progetto non dichiara campi: non c'è niente da chiedere, e allo step 3 la riga del placeholder viene eliminata.
- **Exit non-zero** → il blocco non è valido, oppure `jq` manca e il file dichiara il blocco: riporta all'utente il messaggio dello script, crea la task **senza** campi di progetto e segnalalo nel feedback finale. Non inventare i campi leggendo il JSON a mano.
- **Righe `FIELD|<key>|<inherit|->|<ask>`** → ogni riga descrive un campo, nell'ordine di dichiarazione; `<ask>` è la domanda da porre (se è vuota → usa il nome del campo come domanda). Una riga `PATTERN|<key>|<regex>` indica che il campo ha un formato.

**Tutti i campi sono opzionali**: il vuoto è sempre una risposta valida, e un campo può essere compilato anche dopo, a mano. Per ogni campo il valore viene deciso così, in quest'ordine:

1. **Default ereditato.** Se la task ha un parent, cioè il `**Parent Task**` che scrivi quando il contesto nomina il parent, leggi i default dei campi ereditabili:
   ```bash
   "${CLAUDE_PLUGIN_ROOT}/scripts/config/project-config.sh" inherit <parentId>
   ```
   Ogni riga `INHERIT|<key>|<valore>` contiene il default di quel campo, letto dal task file del parent, qualunque sia la sua Size. Se per un campo non compare nessuna riga, il campo non ha default. L'eredità vale solo qui, alla creazione della task: un `Parent Task` aggiunto dopo non propaga alcun valore.
2. **Interattiva.** Chiedi tutti i campi insieme con una domanda scritta **in chat**, non con il tool: i campi sono testo libero, e `AskUserQuestion` non ha una forma per raccoglierli. Per ogni campo indica la key, la domanda `<ask>`, il default se esiste («invio = AA-1, dal parent T16») e il fatto che il vuoto è accettato. Esegui il ping prima della domanda, come per le altre (§Convenzione TTS). La risposta dell'utente prevale sul default; per un campo che l'utente non nomina vale il default, o il vuoto.
3. **YOLO.** Non porre nessuna domanda. Un campo riceve un valore solo se il contesto attribuisce il valore a quel campo («sub-task AA-1240»): un valore che il contesto non collega a un campo preciso non viene scritto in nessun campo, e un valore non viene mai dedotto. Il valore nominato dal contesto prevale sul default ereditato; se mancano entrambi, il campo resta vuoto. Il default ereditato viene scritto anche in YOLO: è un dato del repo, non un'invenzione. La regola vale anche quando la skill viene invocata da un'altra skill o da un altro progetto.

**Formato.** Ogni valore non vuoto che non proviene dal parent viene controllato prima di essere scritto. La regex viene valutata dallo script, nel dialetto dichiarato dal progetto, e mai da te a occhio:

```bash
"${CLAUDE_PLUGIN_ROOT}/scripts/config/project-config.sh" match "<key>" "<valore>"
```

`MATCH=1` → il valore viene scritto. `MATCH=0` → in modalità interattiva chiedi di nuovo quel campo una volta, indicando il formato atteso; se neanche la seconda risposta rispetta il formato, il campo resta vuoto e lo segnali nel feedback. In YOLO un valore che non rispetta il formato non viene scritto. I default restituiti da `inherit` sono già controllati.

### 3. Creazione file task
Crea `{docs_root}/tasks/${TASK_ID}-${taskName}.md` usando il template `${CLAUDE_PLUGIN_ROOT}/templates/task-template.md`.

Il placeholder `{{campi_progetto}}` dell'header viene sostituito da una riga per ogni campo dello step 2c, nell'ordine di dichiarazione, **anche se il campo è vuoto**: `- **<key>**: <valore>`, oppure `- **<key>**:` senza valore. Se il progetto non ha campi → la riga del placeholder viene eliminata del tutto, senza lasciare una riga vuota: l'header resta quello di sempre, con `Progress` come ultima riga.

### 3b. Task folder (condizionale)

Se `CREATE_FOLDER=yes` (vedi §Task Folder — Policy):

```bash
${CLAUDE_PLUGIN_ROOT}/scripts/task/set-task-folder.sh ${TASK_ID} --slug ${task-name}
```

Lo script assegna in autonomia la folder canonica `{project_root}/.${YYYY-MM-DD}-${task-name}` (campo Folder + git add del task file). **Nessun `mkdir`**: la directory non viene creata ora, ma insieme al primo file. Non crearla in anticipo con un `mkdir` manuale, e mai sotto `{docs_root}/tasks/`.

### 4. Finalizzazione
```bash
${CLAUDE_PLUGIN_ROOT}/scripts/task/create-task.sh ${TASK_ID} ${task-name} "${descrizione_breve}" ${priority}
# Priority: High | Med | Low
# descrizione_breve: max 100 caratteri (troncata automaticamente dallo script)
```
- Lo script aggiunge la task alla tabella Tasks Overview di `{docs_root}/tasks.md` (formato: `| ID | Pri | Prog | Task (max 100) |`)
- Lo script esegue il commit e il push delle modifiche

### 5. Feedback finale
- Path del file creato
- ID assegnato
- Campi di progetto (se il progetto ne dichiara): i valori scritti con la loro fonte (risposta, contesto, parent), i campi rimasti vuoti, e l'errore del lettore se la task è stata creata senza campi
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
