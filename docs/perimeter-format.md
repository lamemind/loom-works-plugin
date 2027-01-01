# Il perimetro orchestrabile — formato del task file e lettore dei membri

Contratto per chi **scrive e legge** il task file di un perimetro orchestrabile, nelle sue due forme, epica e lista custom: le sezioni di una lista custom, i membri e le dipendenze che stanno in un altro repo, la regola che vieta le copie di stato, e il lettore unico dei membri. L'analisi del perimetro orchestrabile e l'ordine del giro non stanno nel task file: stanno nel piano, `orchestration-schedule.md` nella sua task folder (`orchestration-schedule-format.md`). `schedule.md` è il nome di prima del piano: chi legge il piano cerca prima il nome nuovo, poi quello, e `prepare-perimeter` lo rinomina quando ci passa.

## Epica e lista custom

Un perimetro orchestrabile vive sempre in un task file, in una di due forme:

- **epica** (`Size: Epic`) — i membri sono le **figlie**, le task che dichiarano `**Parent Task**: T<id>`. La parentela la scrive la figlia, e il campo è uno solo: una task ha un padre solo.
- **lista custom** (`Size: Custom`) — i membri sono **elencati nel file della lista custom**, e possono venire da epiche diverse o non avere un padre. La parentela non cambia: nessun task file dei membri si tocca, una task può stare in più liste custom, e l'epica di dominio resta intatta. `Size: Mandate` è il nome di prima di `Size: Custom` e vale uguale, senza scadenza: lo riscrive `prepare-perimeter` quando passa sul file.

Le due forme differiscono solo nel punto da cui si leggono i membri, e il lettore è uno solo (§Il lettore dei membri). In entrambe un membro può stare in un altro repo (§Task di un altro repo).

Una lista custom non ha lavoro eseguibile proprio, come un'epica: `run-task` dichiara che è una lista custom e si ferma, il recap lo fa `recap-status-epic`, e il checkpoint `checkpoint-perimeter`, che riallinea il file del perimetro orchestrabile a ciò che i membri hanno scritto.

## Struttura del task file

L'header è quello del task template, con `Size: Custom`. Dopo `## Description` viene una sezione propria, `## Membri`:

```markdown
# Task: Lista custom: convention e orchestrator insieme

- **ID**: T230
- **Size**: Custom
- **Parent Task**:
- **Folder**: ./.26-11-20-convention-e-orchestrator
- **Progress**: 🔵 Todo

## Description

Perché questa lista custom esiste e cosa vuole ottenere.

## Membri

- T52 (lettore unico delle convention)
- T61 (gate del deck sulle convention)
- T64 (orchestrator headless)

## Materiale
*📖 fonte · 🔬 analisi · 📤 prodotto · 🎬 stato dell'orchestrator · 💎 da portare fuori prima della chiusura, da affiancare al glifo di ruolo (📤💎); 📁/ = task folder. Si elenca solo il materiale di grande rilevanza, non l'inventario della folder.*

- 🔬 `📁/orchestration-schedule.md` — eseguire il giro: analisi del perimetro e piano dello script
- 🎬 `.claude/loom/orchestrator/T230.md` — seguire il giro dell'orchestrator: fatti del perimetro, proposte in sospeso, delega (fuori da git)
```

`## Materiale` non è una sezione propria della lista custom: è quella del task template, e in un perimetro orchestrabile porta la voce del piano e la voce 🎬 (§La voce 🎬). La task folder di un perimetro orchestrabile c'è sempre, perché ci sta il piano.

### `## Membri`

- **Una riga per membro**, a colonna zero, che comincia con `- `. Vale il **primo riferimento a una task** della riga, `T<numero>` per una task del progetto o `<id>·T<numero>` per una task di un altro repo, e il resto è la maniglia: `- T52 (maniglia)`, `- **T52** — maniglia` e ``- `T52` maniglia`` leggono tutte `T52`, e `- antfarm·T15 (maniglia)` legge la T15 di antfarm. È la stessa tolleranza del campo `**Parent Task**`.
- Righe indentate, righe senza id, righe dentro un blocco ```` ``` ```` e testo fuori dalla lista non contano: sono prosa.
- La sezione finisce al prossimo heading `#` o `##`. Un `###` la divide in gruppi senza chiuderla.
- L'ordine è quello del file. Un id ripetuto conta una volta, alla prima riga, anche quando una riga lo scrive con l'`id` del proprio progetto e l'altra senza; la lista custom che elenca sé stessa non conta.
- **Niente checkbox e niente stato.** Il `checkpoint-task` di un membro spunta solo la checkbox del suo `Parent Task`: una checkbox per membro nella lista custom non ha custode e resta indietro alla prima chiusura. La checkbox per figlia nell'Acceptance di un'epica resta, perché lì il custode c'è.
- **Un'epica o una lista custom fra i membri resta una riga sola.** Il lettore non la sostituisce coi suoi membri: chi consuma la tratta come un perimetro orchestrabile da seguire a parte. Così nessun ciclo fra liste custom può nascere dal lettore. Il prezzo: «tutte le figlie di T40 più due orfane» si scrive elencando le figlie una per una, e una figlia nata dopo non entra da sola.

### L'ordine e l'analisi stanno nel piano

L'ordine che vale **solo per questo giro** («in questo giro prima le convention») e l'analisi delle relazioni fra i membri — chi dipende da chi, chi tocca gli stessi file — stanno in `orchestration-schedule.md`, nella task folder del perimetro orchestrabile: la prosa per chi legge, un blocco JSON per lo script che esegue il giro (`orchestration-schedule-format.md`). Il suo task file non le ripete: una seconda copia resterebbe indietro alla prima modifica del piano.

Le dipendenze vere non stanno nemmeno nel piano: stanno in `## Dependencies` dei membri e nel grafo di `tasks.md`, perché valgono per ogni perimetro orchestrabile che contiene quei membri. Una dipendenza vera scritta solo nel piano resta invisibile a chi lavora sulla task fuori dal perimetro orchestrabile. Il piano la ripete per lo script, e `orchestration_schedule.py verify` controlla che la ripeta.

### Task di altri repo in `## Dependencies`

Di ogni voce di `## Dependencies` a colonna zero conta il primo riferimento a una task, `T<n>` o `<id>·T<n>`, e il resto è prosa. Una task di un altro repo è una dipendenza come una task del progetto: la regola completa, con la forma che non vale, sta in §Task di un altro repo.

### La voce 🎬

Il glifo 🎬, **stato dell'orchestrator**, marca in `## Materiale` di un perimetro orchestrabile — lista custom o epica — la voce che punta al file in cui l'orchestrator tiene la sua memoria del giro: `.claude/loom/orchestrator/T<id>.md`, sotto la project root, ignorato da git. Il file porta fatti del perimetro, proposte in sospeso, rami fermi e delega, e `checkpoint-perimeter` ne porta i fatti nella prosa del perimetro orchestrabile. I passi e le conversazioni del giro stanno nel flusso dello script, accanto (`flow-format.md`).

- La scrive `prepare-perimeter`, una volta sola; l'orchestrator non scrive nei task file.
- È un puntatore per chi legge il task file. L'orchestrator e `checkpoint-perimeter` ricavano il path dall'id del perimetro orchestrabile, quindi un perimetro orchestrabile senza la voce viene seguito lo stesso.
- Il file può non esserci ancora: nasce al primo lancio dell'orchestrator.

### Acceptance e Deliverables

Facoltativi: il formato non prescrive né `## Acceptance Criteria` né `## Deliverables Checklist`. Una lista custom non ha lavoro proprio, e la sua chiusura è la sua Prog in `tasks.md`, non una derivazione dai membri. La Prog ✔️ viene scritta da `checkpoint-perimeter` con la parola «chiudi», oppure da `scripts/task/conclude-task.sh`, che viene lanciato dopo la decisione dell'umano e si ferma davanti a un membro aperto.

## Task di un altro repo

Un perimetro orchestrabile può contenere task di repo diversi dal proprio: una lista custom le elenca in `## Membri`, e un'epica ha come figlie anche le task di altri repo che la nominano nel proprio `**Parent Task**`. L'orchestrator esegue ogni passo di un membro nel repo del membro, e il piano ordina i membri di repo diversi con le stesse regole dei membri dello stesso repo.

### La forma `<id>·T<n>`

Una task di un altro repo si scrive con l'`id` del suo progetto attaccato all'id della task: `antfarm·T15`, `loom-works·T300`. L'`id` è il campo `id` del `.claude/loom-works.json` del progetto della task, e il separatore è `·` (U+00B7), senza spazi. La forma vale in quattro punti, con lo stesso significato:

- in `## Membri` di una lista custom;
- nel campo `**Parent Task**` di una figlia;
- in `## Dependencies`;
- nel `dopo` del piano, anche con i DLV: `antfarm·T15:2` (`orchestration-schedule-format.md`).

**Un id si legge sempre nel repo del file che lo contiene.** Nel task file di un membro di antfarm, `T20` è la T20 di antfarm e `loom-works·T300` è la T300 di loom-works; un perimetro di loom-works legge quindi la prima come `antfarm·T20` e la seconda come la propria `T300`. Per lo stesso motivo l'`id` del proprio progetto davanti a un id di task vale come il solo id: in loom-works `loom-works·T300` e `T300` nominano la stessa task, e il lettore stampa `T300`.

**Gli alias non si risolvono.** Un prefisso corto come `lw·` o `af·`, che un progetto usa nella prosa, vale come un progetto che il registro non conosce (§Un `id` che il registro non conosce).

### La risoluzione: il registro dei progetti

L'`id` di un progetto viene risolto nella sua cartella dal registro dei progetti, il file `${CLAUDE_CONFIG_DIR:-~/.claude}/loom-works/loom-projects.json`, uno per utente, su Linux e su Windows:

```json
{
  "projects": {
    "antfarm": "/home/u/work/antfarm",
    "loom-works": "/home/u/work/loom-works"
  }
}
```

- **Il file porta per ogni progetto l'`id` e la cartella assoluta, e niente altro**: gli altri campi restano nel `.claude/loom-works.json` del progetto. Su Windows la cartella si scrive con le barre in avanti (`C:/Users/u/work/antfarm`), la forma che leggono sia il bash di Git sia Python.
- **La risoluzione controlla che il `.claude/loom-works.json` della cartella trovata dichiari lo stesso `id`.** Una cartella spostata, o riusata da un altro progetto, non risponde al posto del progetto giusto.
- **Non esiste un fallback sulla cartella sorella `../<id>`**: un `id` assente dal registro non si risolve.
- **Il file viene scritto da `loom-works init`**, che vi registra il progetto su ogni piattaforma, anche senza dconf e senza compass. Il registro dconf che compass legge ne è una copia, derivata da `register.sh` e da `refresh.sh` dove dconf esiste (`runtime/project/project-config-architecture.md` nel cappello di loom-works).
- **I banchi puntano a un registro di prova** con la variabile `LOOM_PROJECTS_REGISTRY`, che porta il path del file.

La risoluzione esiste in due linguaggi, con la stessa regola: `lw_project_dir` in `scripts/utils/lib-projects.sh` per gli script bash, `project_dir` in `scripts/orchestrator/orchestrator_common.py` per gli script dell'orchestrator.

### Un `id` che il registro non conosce

Un `<id>·T<n>` il cui `id` non si risolve non viene letto come un id del progetto, perché il progetto ha spesso una sua `T<n>`:

- **fra i membri** — il lettore lo stampa in una riga propria, `TASK_MEMBER_UNRESOLVED`, distinta da `TASK_MEMBER_MISSING` perché il rimedio è un altro. `orchestration_schedule.py verify` dà un `AVVISO`, il membro non parte, chi lo aspetta nel `dopo` resta fermo, e gli altri membri partono;
- **in `## Dependencies`** — `perimeter.py tree` stampa `WARN|<membro>|<id>·T<n>|repo non risolto`, la dipendenza resta aperta, e il membro non parte;
- **in `**Parent Task**`** — il checkpoint che chiude la task non può cercare la checkbox, e il report nomina il riferimento (§La parentela fra repo).

Quando non resta altro da lanciare, lo script del flusso sveglia l'orchestrator con `fermo`, e il risveglio nomina il riferimento. Il rimedio è registrare il progetto, cioè lanciare `loom-works init` nella sua cartella, oppure correggere il prefisso.

### Le dipendenze fra repo

```markdown
## Dependencies

- factory·T41 (formato del registro): serve il suo DLV2
- T07 (lettore dei membri)
```

- **Una task di un altro repo è una dipendenza come una task del progetto.** `perimeter.py tree` la scrive nella riga `DEPS` del membro con il prefisso e con la Prog letta nel `tasks.md` del suo repo, e la tiene in `blocked=` finché quella Prog non è ✔️. Se la task è un membro del perimetro, il `dopo` del piano la nomina, come una dipendenza fra due membri dello stesso repo. Se è fuori dal perimetro, ferma il membro come una dipendenza locale fuori dal perimetro, e una voce `<id>·T<n>:<dlv>` nel `dopo` sostituisce l'attesa della chiusura con l'attesa di quei DLV.
- **Una voce che cita una task senza esserne la base va scritta fuori da `## Dependencies`**, perché lì ferma il membro: una fonte o un'origine si scrivono in `## Description` o in `## Materiale`.
- **La forma con lo spazio non vale.** Una voce come `- factory · T41` o `- parser · T41` dà `WARN|<membro>|factory · T41|forma con lo spazio`, e il membro non parte finché la voce non viene riscritta come `factory·T41`, o come `T41` se è una task del progetto. In `T21 · T22`, dove la parola prima del `·` è un id di task, il punto separa due task del progetto e la voce dichiara T21.
- **Senza separatore il prefisso non si riconosce.** `- factory T41` resta una dipendenza del progetto su T41: se il progetto ha una sua T41, l'orchestrator aspetta la task sbagliata, e nessuna riga lo avvisa.
- **Le frecce del grafo valgono nel repo del `tasks.md` che le contiene.** Un membro di un altro repo prende le dipendenze dal grafo del proprio repo, e un nodo `<id>·T<n>` scritto nel grafo non viene letto come una dipendenza.

### La parentela fra repo

Una figlia di un altro repo nomina l'epica nel proprio `**Parent Task**` con l'`id` del progetto dell'epica: `**Parent Task**: loom-works·T40`. Il lettore delle figlie cerca nei task file del progetto dell'epica e in quelli di ogni progetto del registro, e stampa la figlia di un altro repo con l'`id` del suo progetto.

La checkbox della figlia nell'Acceptance dell'epica (`- [ ] antfarm·T15 (maniglia) chiusa`) viene spuntata da `checkpoint-perimeter` dell'epica, che gira nel repo dell'epica e legge la Prog della figlia nel `tasks.md` del repo della figlia. Il `checkpoint-task` della figlia non scrive nel repo dell'epica, e lo dichiara nel report. Fra la chiusura della figlia e il checkpoint del perimetro la checkbox resta quindi indietro. Anche `scripts/task/conclude-task.sh` spunta le checkbox delle figlie ✔️, di questo repo e degli altri, quando conclude l'epica; quando conclude una figlia, invece, non scrive nel file dell'epica e non cerca la checkbox.

**Il parent di un altro repo non è sempre un'epica.** Il campo può nominare anche una task di Size S, M o L, oppure una lista custom: in quel caso nessun componente spunta la checkbox, e la spunta viene eseguita a mano da chi lavora nel repo del parent. Nemmeno un'epica che non contiene la riga della task la spunta, perché `checkpoint-perimeter` modifica solo righe esistenti: in quel caso la checkbox può stare in un antenato dell'epica.

Il checkpoint che chiude la task (`checkpoint-task`, oppure `checkpoint-perimeter` quando si chiude un'epica o una lista custom) cerca la checkbox in sola lettura con `scripts/task/parent-checkbox.sh <TaskID>`, e riporta la frase che lo script stampa. Prima della chiusura la checkbox non viene cercata. Gli esiti sono quattro:

| `OUTCOME` | Quando | Chi spunta | Nel report |
|---|---|---|---|
| `epica` | il parent è un'epica, e la sua Acceptance contiene la checkbox | `checkpoint-perimeter` dell'epica | una riga |
| `a-mano` | la checkbox sta in un parent che non è un'epica, o in un antenato del parent | chi lavora nel repo che la contiene | una riga, con il repo, il task file e il numero di riga |
| `non-trovata` | nessuna Acceptance letta contiene la checkbox | nessuno: prima va corretto il dato | una riga |
| `non-registrato` | il registro dei progetti non risolve il progetto del parent | nessuno: prima va registrato il progetto | una riga |

- **La ricerca parte dal parent, risale la catena dei `**Parent Task**`, anche in un terzo repo, e si ferma alla prima checkbox trovata.** La checkbox può infatti trovarsi in un'epica che la task non nomina: se loom-works·T80 ha per parent antfarm·T15, che non è un'epica ed è figlia di antfarm·T3, la checkbox di T80 può stare nell'Acceptance di antfarm·T3. Va spuntata a mano, perché loom-works·T80 non è una figlia di antfarm·T3.
- **La checkbox si riconosce dal riferimento `<id>·T<n>` che ne apre il testo.** Una riga che cita la task più avanti è un criterio che ne parla. In lettura valgono anche gli spazi attorno al `·`, i backtick e il grassetto; chi scrive una checkbox usa la forma senza spazi.

Il deck non legge `<id>·T<n>` come un id del proprio progetto, né in `**Parent Task**` né in `## Membri`: nella gerarchia del deck la figlia di un'epica di un altro repo resta senza cappello, e un membro di un altro repo non compare sotto la lista custom.

### L'esecuzione nel repo del membro

Lo script del flusso esegue il preflight, il run e il checkpoint di un membro di un altro repo nel repo del membro. Apre la conversazione con `loom-deck-headless … --root <root del membro>`, legge DLV, avanzamenti e Prog nei file di quel repo, e segue le sessioni, i task file, `tasks.md` e i commit di quel repo come quelli del proprio. La conversazione del membro carica `CLAUDE.md`, settings e skill del repo del membro, e committa nel repo del membro con le regole di quel progetto.

**Nel repo di un membro di un altro repo l'orchestrator ha l'identità `<id>·T<n>`**, con l'`id` del progetto del perimetro: `loom-works·T40`. Lo script la chiede al deck con `--orchestrator T40 --orchestrator-root <root del perimetro>`. Il deck verifica che T40 sia un perimetro orchestrabile nel `tasks.md` di quella root, e scrive l'identità qualificata in `LOOM_ORCHESTRATOR`, nel campo `orchestrator` del sidecar e nello stato headless del repo del membro, insieme alla root del perimetro. Su un membro dello stesso repo l'identità resta `T<n>`. Un `loom-deck-headless` che non conosce `--orchestrator-root` rifiuta l'apertura, e lo script ferma il membro col motivo del rifiuto.

Il checkpoint di un membro tiene il turno di checkpoint di tutto il perimetro: un checkpoint alla volta, anche quando i membri committano in repo diversi. Il checkpoint del perimetro gira nel repo del perimetro e scrive solo il file del perimetro.

### I rapporti fra il perimetro e i repo dei membri

I rapporti usano i nomi che il progetto factory dà ai rapporti fra una position delle figure e i suoi target (`docs/lexicon.md` di factory, voce «link e item»):

- **`mandate`** — l'orchestrator affida i passi di un membro a una conversazione aperta nel repo del membro;
- **`operate`** — la conversazione del membro lavora con la configurazione del suo repo in contesto;
- **`read`** — l'orchestrator e `checkpoint-perimeter` leggono task file, `tasks.md` e git dei repo dei membri, e dei repo nominati nel `dopo` o in `## Dependencies`.

Il formato non ha una colonna `Relation` e non ha il rapporto `act`. Il rapporto discende dal ruolo, e una colonna dichiarata a mano ripeterebbe ciò che `## Membri` e le dipendenze dicono già (§Nessuna copia di stato o di cifre). Nessun componente del perimetro scrive in un repo diverso dal proprio, quindi `act` non ha un caso. L'oggetto del rapporto è il repo, non il target delle figure. Il rapporto `mandate` non ha legami con `Size: Mandate`, il nome di prima della lista custom.

## Nessuna copia di stato o di cifre

**Il file di un perimetro orchestrabile — lista custom o epica — non copia niente che vive altrove:**

- niente colonna di stato dei membri: la Prog sta in `tasks.md`;
- niente cifre ricopiate da un membro (DLV spuntati, misure, conteggi): si scrive il puntatore al membro che le produce.

Una copia scritta a mano resta indietro alla prima modifica, chiunque sia il proprietario. Su un progetto reale, dopo un orchestrator, quattro dei sei disallineamenti del cappello erano copie: lo stato delle figlie, lo stato di una task collegata, una cifra ricopiata da una figlia, un componente chiuso non segnato nello schema.

Il piano non è una copia: descrive relazioni fra membri e decisioni d'ordine, non il loro stato, e `verify` lo ricontrolla contro i file.

## Il lettore dei membri

```bash
${CLAUDE_PLUGIN_ROOT}/scripts/task/resolve-task.sh <id> --members
```

Dopo le tre righe della risoluzione (`TASK_ID`, `TASK_FILE`, `TASK_SRC`) stampa la fonte, il conteggio e una riga per membro. Le righe dei membri non sono %q-quotate: sono per un lettore, non per `eval`.

```
TASK_MEMBERS_SRC=list
TASK_MEMBERS_COUNT=3
TASK_MEMBER=T52 /abs/path/tasks/T52-slug.md
TASK_MEMBER_MISSING=T58
TASK_MEMBER=antfarm·T15 /abs/antfarm/docs/tasks/T15-slug.md
TASK_MEMBER_UNRESOLVED=lw·T12
TASK_MEMBER=T61 /abs/path/tasks/T61-slug.md
```

- **`TASK_MEMBERS_SRC=list`** quando l'header porta `- **Size**: Custom`: i membri vengono da `## Membri`, nell'ordine del file.
- **`TASK_MEMBERS_SRC=parent`** su ogni altra task: i membri sono le figlie, con la stessa regola di `--children` (`T7` non matcha `T74`): prima quelle del progetto in ordine numerico, poi quelle degli altri progetti del registro, in ordine di `id` del progetto e poi di numero.
- **`TASK_MEMBER=<id>·T<n> <path>`** — un membro di un altro repo, col path del suo task file nel repo del membro. Un membro scritto con l'`id` del proprio progetto esce senza prefisso.
- **`TASK_MEMBER_MISSING=<id>`** — un membro dichiarato senza task file, anche nella forma `<id>·T<n>` quando il repo si risolve. Non entra nel conteggio e non ferma il lettore, exit 0: una task chiusa e purgata da `clean-tasks` è un caso normale, e chi consuma decide cosa farne.
- **`TASK_MEMBER_UNRESOLVED=<id>·T<n>`** — un membro di un progetto che il registro non conosce, o la cui cartella dichiara un altro `id` (§Un `id` che il registro non conosce). Non entra nel conteggio e non ferma il lettore, exit 0.
- Una lista custom senza `## Membri`, o con la sezione vuota, dà `TASK_MEMBERS_COUNT=0` ed exit 0. Il lettore **non ripiega sulle figlie**: i membri di una lista custom sono la sua lista, e una task che la nomina in `Parent Task` non ne diventa membro.

`--children` stampa le figlie da `Parent Task`, anche su una lista custom, comprese quelle di altri repo (`TASK_CHILD=antfarm·T15 <path>`). Il calcolo vive in `lw_task_members` e in `lw_task_children` (`scripts/utils/lib.sh`); uno script che sourca `lib.sh` chiama la funzione, non il wrapper.
