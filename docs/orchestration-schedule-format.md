# Il piano di un perimetro orchestrabile — `orchestration-schedule.md`

Contratto per chi **scrive e legge** il piano di un perimetro orchestrabile, epica o lista custom: `prepare-perimeter` scrive il piano prima del giro, l'orchestrator lo riscrive durante il giro e lo script del flusso lo esegue. Il piano contiene in un solo file l'analisi del perimetro orchestrabile e le decisioni d'ordine che ne derivano.

## Dove sta e chi lo scrive

- **Sede**: `orchestration-schedule.md` nella task folder del perimetro orchestrabile, cioè nella cartella indicata dal campo `**Folder**` del suo task file. `schedule.md` è il nome precedente: ogni lettore cerca prima `orchestration-schedule.md` e poi `schedule.md`, e `prepare-perimeter` rinomina il file quando lo elabora. Il file è tracciato da git. Un perimetro orchestrabile senza task folder non ha un piano, e `verify` si ferma.
- **Scrittori**: `prepare-perimeter` prima del giro; l'orchestrator durante il giro, quando scopre una collisione o deve cambiare un ordine. Chi scrive il piano esegue il commit del solo `orchestration-schedule.md`, con la propria pathspec. Nessun altro modifica il file, e nessuno lo copia altrove.
- **Lettori**: lo script del flusso (`scripts/orchestrator/flow.py`), che rilegge il piano quando cambia; `scripts/orchestrator/orchestration_schedule.py verify`, che confronta il piano con i file del progetto; chi legge il perimetro orchestrabile, che del piano legge la prosa.
- **Nel task file del perimetro orchestrabile** il piano ha una voce in `## Materiale`: `` - 🔬 `📁/orchestration-schedule.md` — eseguire il giro: analisi del perimetro e piano dello script ``. `prepare-perimeter` scrive la voce una volta sola.

## La forma

Il piano contiene prosa per chi legge e **un solo blocco** ```` ```json ````, che per lo script è la verità. Nessun dato del blocco viene ricavato dalla prosa, e lo script non legge la prosa.

````markdown
# Piano di T230 — convention e orchestrator insieme

## Analisi del perimetro

- T61 dipende da T52: il gate legge il formato che T52 scrive (Dependencies di T61).
- T52 e T64 toccano tutte e due `scripts/utils/lib.sh` (Materiale dei due).
- T61 e T64 riscrivono tutte e due il poll del deck: nessun campo lo dichiara.

## Ordine

- L'utente vuole le convention prima: T64 parte dopo T52 e T61.
- T52 e T64 pubblicano il plugin: risorsa `publish-plugin`.

## Piano

```json
{
  "perimetro": "T230",
  "membri": [
    {"id": "T52", "passo": "run", "risorse": ["publish-plugin", "scripts/utils/lib.sh"]},
    {"id": "T61", "passo": "preflight", "dopo": ["T52"], "risorse": ["poll del deck"]},
    {"id": "T64", "passo": "preflight", "dopo": ["*"], "risorse": ["publish-plugin", "scripts/utils/lib.sh", "poll del deck"]}
  ]
}
```
````

**La prosa** contiene tre cose: le relazioni fra i membri e la loro origine (una dipendenza dichiarata in `## Dependencies` o nel grafo di `tasks.md`, un path in comune nei `## Materiale`, una collisione che nessun campo dichiara e che emerge dalla lettura dei membri), le preferenze d'ordine dell'utente per questo giro e la ragione di ogni risorsa. Il metodo per trovare le relazioni è descritto in `orchestration-schedule-analysis.md`.

**Il blocco** contiene le decisioni che ne derivano: chi aspetta chi, chi non viene eseguito insieme a chi e da quale passo parte ogni membro. Per lo script non esiste una relazione della prosa che non diventa un campo del blocco.

## Il blocco JSON

Il blocco contiene un oggetto con due chiavi, `perimetro` e `membri`. Una chiave ignota, un tipo sbagliato o un valore fuori dominio rendono il piano non valido. Nessun default sostituisce un campo scritto male, perché lo script, leggendo un campo con il significato sbagliato, fa partire un membro troppo presto senza segnalare alcun errore.

| Chiave | Tipo | Cosa dice |
|---|---|---|
| `perimetro` | `"T<n>"` | l'id del perimetro orchestrabile, epica o lista custom |
| `membri` | lista | una voce per membro, nell'ordine di preferenza che lo script applica a parità di condizioni |

Una voce di `membri`:

| Chiave | Tipo | Default | Cosa dice |
|---|---|---|---|
| `id` | `"T<n>"` · `"<id>·T<n>"` | — | il membro; una task di un altro repo viene scritta con l'`id` del suo progetto (`perimeter-format.md` §Task di un altro repo) |
| `passo` | `preflight` · `run` · `checkpoint` | il passo indicato dai file | il passo da cui il membro parte in questo giro |
| `dopo` | lista di stringhe | `[]` | le task che il membro aspetta, per ogni suo passo |
| `risorse` | lista di stringhe | `[]` | ciò che il ciclo di lavoro del membro occupa |
| `dlv` | `"1,3-5"` | il run successivo del Run Plan, o tutti i DLV aperti | i DLV del prossimo run del membro, indicati con il numero del loro id |
| `umano` | `true` · `false` | `false` | l'umano segue il membro |

### `passo`

Il campo indica il primo passo del membro nel giro. Il campo vale finché il membro non ha eseguito un passo nel giro e finché i file lo permettono: un `preflight` su un membro che ha già eseguito il preflight, o un `run` su un membro senza DLV aperti, cede il posto al passo indicato dai file, cioè al `next` di `perimeter.py tree`. Quando il campo è assente, vale fin dall'inizio il passo indicato dai file.

Il campo serve quando il piano decide diversamente dai file: un `run` su una task S o M ancora 🔵 salta il preflight, che per quelle Size non è obbligatorio, e un `checkpoint` chiude in una conversazione nuova un ciclo che si è fermato prima del checkpoint. `run-task` rifiuta un `run` su una task L senza preflight o con un preflight la cui premessa è decaduta: `verify` blocca quel `run`.

### `dopo`

Il campo elenca le task che il membro aspetta prima di **ogni** suo passo, preflight compreso. Il campo ammette tre forme:

- `"T21"` — dopo la chiusura di T21, cioè quando la sua Prog è ✔️. Una task di un altro repo viene scritta `"antfarm·T21"`, e la sua Prog viene letta nel `tasks.md` del suo repo.
- `"T21:2,4"` — dopo i DLV 2 e 4 di T21, spuntati e **chiusi a ciclo finito**: se T21 è un membro, il ciclo che li ha chiusi deve aver completato il checkpoint. Una task con un ciclo ancora aperto non fa da base per nessuna task.
- `"*"` — dopo la chiusura di tutti gli altri membri, compresi quelli seguiti dall'umano.

Quando una task si trova in un altro repo, il suo id è preceduto dall'`id` del suo progetto in ogni forma: `"antfarm·T21"`, `"antfarm·T21:2,4"`. Un id preceduto dall'`id` del proprio progetto equivale all'id da solo, e `verify` confronta gli id dopo averli ridotti alla stessa forma: in loom-works `"loom-works·T12"` e `"T12"` indicano lo stesso membro, e due voci di questo tipo costituiscono un membro ripetuto.

Una voce può nominare una task fuori dal perimetro orchestrabile, anche in un altro repo. Una dipendenza aperta che un membro dichiara verso una task fuori dal perimetro orchestrabile blocca il membro anche se il `dopo` non la nomina: lo script legge la dipendenza da `tree` (`blocked=`). Una voce `T<n>:<dlv>` su quella task sostituisce la dipendenza: il membro parte quando quei DLV sono spuntati, perché lo script non vede il ciclo di una task fuori dal perimetro orchestrabile.

### `risorse`

Il campo contiene nomi liberi di ciò che un ciclo di lavoro occupa: un publish del plugin, una release o una build del deck, un file che due membri scrivono, un comportamento che due membri riscrivono. **Due membri con una risorsa in comune non hanno mai due cicli di lavoro aperti insieme.** Un ciclo occupa le sue risorse dall'apertura del run alla chiusura del ciclo, checkpoint e risposte comprese. Un preflight non occupa risorse.

Una collisione descritta nella prosa diventa una risorsa in comune o un `dopo` fra i due membri. Le risorse esprimono «non insieme» senza stabilire chi parte prima.

### `dlv`

Il campo indica il perimetro eseguibile del prossimo run del membro, con la grammatica di `run-task`: una lista come `1,2,6` e un intervallo come `3-8`, combinabili fra loro. I numeri sono quelli degli id, e un intervallo comprende gli id esistenti fra i suoi estremi. Il campo viene usato quando un altro membro aspetta un DLV preciso (`"dopo": ["T21:2"]`): il primo ciclo esegue solo quel DLV, e il membro dipendente parte prima che il membro finisca.

Lo script esegue il run sui DLV del campo ancora aperti. Quando sono tutti chiusi, il campo è consumato e i run successivi seguono il Run Plan del membro, o eseguono tutti i DLV aperti se il membro non ne ha uno, finché l'orchestrator non scrive un nuovo perimetro eseguibile.

**Il campo può restringere un run del Run Plan, e mai allargarlo**: i suoi DLV aperti appartengono a un solo run. Il campo non contiene un DLV che dipende da un DLV aperto, quando il run non esegue quella dipendenza prima.

### `umano`

L'umano segue il membro: lo script non apre passi sul membro, gli eventi del membro non svegliano l'orchestrator, e lo script smette di seguire un proprio passo ancora aperto sul membro. Gli altri membri possono aspettarlo nel `dopo`, e `"*"` lo aspetta.

## Cosa il piano non porta

- **Nessuno stato e nessuna cifra dei membri**: la Prog si trova in `tasks.md` e i DLV nel task file del membro. Lo stato del giro è registrato nel flusso dello script, fuori da git.
- **Nessun sessionId**: il piano descrive i membri, non le conversazioni. Un membro che l'orchestrator non deve gestire viene marcato `umano`.
- **Nessuna dipendenza che il piano solo conosce**: una dipendenza reale viene dichiarata in `## Dependencies` del membro, dove la vede anche chi lavora sulla task fuori dal perimetro orchestrabile. Il `dopo` ripete la dipendenza per lo script, e `verify` controlla che la ripeta. Una dipendenza che l'analisi trova e che il membro non dichiara viene aggiunta subito al `dopo`, perché lo script legge l'ordine solo dal piano; la prosa la segnala come non dichiarata, e chi scrive il piano chiede a chi lavora sul membro di dichiararla.

## `verify` — il piano contro i file

```bash
"PY" -B -I "${CLAUDE_PLUGIN_ROOT}/scripts/orchestrator/orchestration_schedule.py" verify <id del perimetro orchestrabile>
```

`verify` legge da sé i membri con il lettore unico, `resolve-task.sh <id del perimetro orchestrabile> --members`, ed esegue tutti insieme i controlli seguenti:

1. **Il blocco**: il piano contiene un solo blocco, il JSON è valido e ogni campo rientra nel suo dominio.
2. **Il perimetro orchestrabile**: `perimetro` è l'id richiesto.
3. **I membri**: le voci del piano corrispondono ai membri restituiti dal lettore, senza un membro in più o in meno. Un membro dichiarato senza task file (`TASK_MEMBER_MISSING`) conta fra i membri, e così un membro di un repo che il registro dei progetti non risolve (`TASK_MEMBER_UNRESOLVED`); quest'ultimo produce anche un avviso, perché non parte, chi lo aspetta resta fermo e gli altri membri partono.
4. **Il `dopo`**: ogni task nominata esiste, nel suo repo quando è preceduta dall'`id` di un altro progetto, e una task di un repo che il registro non risolve produce un avviso; un perimetro eseguibile nomina solo DLV che la task contiene; ogni dipendenza dichiarata da un membro aperto verso un altro membro aperto — in `## Dependencies` o nel grafo di `tasks.md`, cioè nelle righe `DEPS` di `perimeter.py tree` — compare nel suo `dopo`, con la task o con `*`. Lo script legge l'ordine solo dal piano: una dipendenza aggiunta a un task file dopo la stesura del piano farebbe partire il membro troppo presto.
5. **Le risorse**: due membri aperti con un path in comune che almeno uno dei due scrive — le righe `CONFLICT … materiale` di `perimeter.py tree` — condividono una risorsa o hanno un `dopo` fra loro.
6. **Il `dlv`** di un membro nomina solo DLV che il membro contiene, e un id ritirato non è valido. I suoi DLV aperti appartengono a un solo run del Run Plan, e nessuno dipende da un DLV aperto che il run non esegue prima. Il Run Plan di un membro aperto supera il controllo di `run-task`. Un membro aperto non contiene DLV aperti senza id, perché `run-task` li rifiuta: gli id vengono scritti da `scripts/task/migrate-deliverable-ids.sh`.
7. **Il `passo`**: un `run` che `run-task` rifiuterebbe, o un `checkpoint` su un membro senza preflight valido, sono bloccanti; un passo che i file hanno superato produce un avviso.
8. **I cicli**: non esiste un gruppo di membri aperti che si aspettano a vicenda, direttamente o attraverso altri membri. Gli archi provengono da `## Dependencies` e dal grafo di `tasks.md` — gli stessi delle righe `CYCLE` di `perimeter.py tree` — e dal `dopo` del piano, dove `*` è un arco verso ogni altro membro aperto e una voce `T<n>:<dlv>` conta finché quei DLV restano aperti. In presenza di un ciclo lo script non lancia nessun membro e il giro non finisce; un membro chiuso rompe il ciclo. `verify` stampa un `DIFF` per gruppo, con le fonti degli archi.
9. **Le dipendenze che non si risolvono**: una dipendenza di un membro aperto verso un id senza riga nel `tasks.md` del suo repo, verso un `<id>·T<n>` di un progetto che il registro non conosce, o scritta nella forma con lo spazio — le righe `WARN` di `perimeter.py tree` — produce un avviso. La dipendenza resta aperta e il membro non parte; lo script avvia il giro sugli altri membri e, quando non resta altro da lanciare, sveglia l'orchestrator con `fermo`, che nomina l'id.
10. **Il commit**: il piano è stato registrato in un commit, e il file nel working tree coincide con quello del commit.

`verify` stampa queste righe:

| Riga | Cosa dice |
|---|---|
| `PERIMETRO=<id>\|epica\|custom` · `PLAN=<path>\|assente` · `MEMBRI=<n>` | il perimetro orchestrabile, il piano e il numero di membri; fra parentesi, i membri senza task file e quelli di un repo non risolto |
| `ERRORE\|<motivo>` | il piano non può essere letto: assente, senza folder, blocco mancante o doppio, JSON o campo non validi |
| `PLAN_COMMIT=<sha>\|? (<motivo>)` | il commit del piano, o il motivo per cui manca |
| `DIFF\|<tipo>\|<chi>\|<dettaglio>` | un controllo fallito: `perimetro`, `membri`, `dopo`, `risorse`, `dlv`, `passo`, `ciclo` |
| `DIFF\|ciclo\|T06 · T09\|<dettaglio>` | un gruppo di membri aperti che si aspettano a vicenda, nell'ordine dei membri; il dettaglio nomina le fonti degli archi (`Dependencies`, `grafo di tasks.md`, `dopo del piano`) |
| `AVVISO\|passo\|<id>\|<dettaglio>` | un passo di partenza che i file hanno superato |
| `AVVISO\|dipendenza\|<id>\|<dipendenza>: <causa> — il membro non parte` | una dipendenza del membro che non si risolve: `id assente nel progetto`, `task file senza riga in tasks.md`, `repo non risolto`, `forma con lo spazio` |
| `AVVISO\|membro\|<id>·T<n>\|repo non risolto — il membro non parte` | un membro di un progetto che il registro dei progetti non conosce, o la cui cartella dichiara un altro `id` |
| `AVVISO\|dopo\|<id>\|<id>·T<n>: repo non risolto — il membro non parte` | una voce del `dopo` su una task di un progetto che il registro non risolve |
| `CAMBIATO\|<id>\|modificato\|nuovo` | un membro aperto il cui task file è stato modificato dopo il commit del piano, o creato dopo: chi parte rilegge il task file per cercare una collisione che il piano non ha rilevato. Per un membro di un altro repo, `verify` confronta l'ora del commit del piano con i commit del repo del membro |
| `VERIFY=ok\|riesame\|stop` | `stop` in presenza di un `ERRORE`, di un `DIFF` o di un piano non committato; `riesame` in presenza di un `CAMBIATO`; `ok` negli altri casi |

`verify` termina con exit `0` su `ok` e `riesame`, con `2` su `stop` e con `1` su un id malformato, su un task file del perimetro orchestrabile mancante o su un lettore dei membri che non risponde.

**`verify <id del perimetro orchestrabile> --bozza`** è il controllo che esegue chi ha appena scritto il piano e non ne ha ancora eseguito il commit: `prepare-perimeter` prima della conferma, oppure prima del commit nella modalità «senza conferma», e l'orchestrator prima del commit di una riscrittura. Il comando esegue i controlli da 1 a 9 sui file come si trovano sul disco, compreso il task file del perimetro orchestrabile anche se non committato, e salta il 10: niente `PLAN_COMMIT` e niente `CAMBIATO`. Il comando stampa `VERIFY=ok` senza `ERRORE` e senza `DIFF`, e `stop` negli altri casi.

**A giro avviato lo script rilancia lo stesso controllo** quando cambia il piano o il task file di un membro, senza la storia: i membri cambiano di continuo, e l'orchestrator esegue il commit del piano. In presenza di un `ERRORE` o di un `DIFF`, lo script mette in pausa i passi nuovi e sveglia l'orchestrator; i passi già aperti vengono portati a termine.

`show <id del perimetro orchestrabile>` stampa il piano letto, con una riga `MEMBRO|<id>|passo=…|dopo=…|risorse=…|dlv=…|umano=sì|no` per membro e con i default scritti per esteso.
