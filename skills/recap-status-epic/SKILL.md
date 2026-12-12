---
name: recap-status-epic
description: Recap di un'epica o di una lista custom: lo stato del perimetro orchestrabile a livello alto, poi i membri (le task child di un'epica, le task elencate da una lista custom) con le cifre DLV/AC e lo stato del preflight, le interdipendenze e un punto d'ingresso a due livelli (quale membro, quale voce).
allowed-tools: Bash(*), Read, Glob
---
**Lista delle task** — primo passo, prima di ogni altra cosa:

```bash
"${CLAUDE_PLUGIN_ROOT}/scripts/utils/tasks-paths.sh"
```

Lo script stampa la lista delle task di **questo** progetto (`TASKS_LIST`, cioè `tasks/0-tasks.md` oppure `docs/tasks.md`) e la cartella dei task file (`TASKS_DIR`). Usa i due valori in ogni punto in cui sotto compaiono `{tasks_list}` e `{tasks_dir}`. Lo stato della shell non viene conservato fra un'invocazione Bash e la successiva, quindi ricava i valori una volta sola e riusali in forma letterale.

## Note utente
~~~human
$ARGUMENTS
~~~

La skill produce il recap di un **perimetro orchestrabile** — una task cappello (`Size: Epic`) e le sue task child, oppure una lista custom (`Size: Custom`) e i membri che elenca — per riprendere un lavoro a più fasi sapendo da quale ripartire. La skill è **read-only**: non scrive né modifica nessun file.

L'epica e la lista custom differiscono solo nel punto da cui si leggono i membri: le task child si leggono da `Parent Task`, i membri della lista custom dalla sua sezione `## Membri`. Il formato della lista custom è descritto in `${CLAUDE_PLUGIN_ROOT}/docs/perimeter-format.md`. Sotto, **membri** vale per entrambi; dove il caso cambia, il testo lo specifica.

## Le coordinate opache

**Una coordinata opaca è sempre accompagnata dalla sua label.** Con N membri il testo è composto di id, ed è precisamente il punto in cui una riga come «catena bloccante: T06 → T15 → T16» smette di essere leggibile. Ogni id è accompagnato dalla sua label verbo+oggetto a **ogni** citazione — `T107 (fusione delle sezioni doc)` — salvo gli id che l'utente stesso ha nominato nel prompt.

## 1. Risolvi il perimetro orchestrabile e i membri

Se le Note utente nominano un ID (`/loom-works:recap-status-epic T74`), passalo come argomento; altrimenti omettilo e lascia che la cascata risolva la task.

```bash
${CLAUDE_PLUGIN_ROOT}/scripts/task/resolve-task.sh ${taskId} --members
```

Lo script applica la cascata di famiglia `arg → $LOOM_TASK`, poi esegue il lettore unico dei membri:

- `TASK_MEMBERS_SRC=parent` — un'epica, o una task qualunque: i membri sono le task child, prima quelle del progetto in ordine numerico, poi quelle di altri repo
- `TASK_MEMBERS_SRC=list` — una lista custom: i membri sono quelli di `## Membri`, nell'ordine del file
- `TASK_MEMBERS_COUNT=<n>` e una riga `TASK_MEMBER=<id> <path>` per membro; la riga di un membro di un altro repo riporta l'`id` del suo progetto, `TASK_MEMBER=antfarm·T15 <path nel suo repo>`
- `TASK_MEMBER_MISSING=<id>` — un membro dichiarato dalla lista custom senza task file, escluso dal conteggio
- `TASK_MEMBER_UNRESOLVED=<id>·T<n>` — un membro di un progetto che non viene risolto tramite il registro dei progetti, escluso dal conteggio (`${CLAUDE_PLUGIN_ROOT}/docs/perimeter-format.md` §Task di un altro repo)

Non riscrivere la lettura a mano: il word boundary sull'id e le regole della lista sono implementati nello script, e `T7` corrisponderebbe anche a `T74`.

Leggi con `Read` l'intero `TASK_FILE`, e poi ogni task file membro.

**Il piano del perimetro orchestrabile**: il piano è il file `orchestration-schedule.md` nella task folder del perimetro, indicata dal campo `**Folder**` del suo task file, o il file `schedule.md` in un perimetro orchestrabile preparato prima del rename (`${CLAUDE_PLUGIN_ROOT}/docs/orchestration-schedule-format.md`). Se il piano esiste, leggilo per intero con `Read`: la prosa contiene l'analisi delle relazioni fra i membri e le preferenze d'ordine del giro, e il blocco JSON contiene le decisioni che lo script del flusso esegue. Un perimetro orchestrabile senza folder, o con la folder senza piano, non ha un piano: segnalalo nel punto in cui è rilevante (§3b).

**Casi fuori competenza — dichiara e procedi**, senza fallire:

- `TASK_MEMBERS_SRC=parent` e `TASK_MEMBERS_COUNT=0` → la task non ha task child. Può essere un'epica appena aperta, oppure una task normale su cui questa skill è stata invocata a mano. Dichiaralo in una riga, indica `/loom-works:recap-status-task ${TASK_ID}`, e scrivi comunque il recap del solo file risolto.
- `TASK_MEMBERS_SRC=list` e `TASK_MEMBERS_COUNT=0` → è una lista custom che non dichiara ancora membri. Dichiaralo in una riga e scrivi il recap del solo file.
- la task risolta **non** ha `Size: Epic` ma ha task child → è un cappello che non è ancora stato dichiarato tale. Segnalalo come incongruenza da correggere nel file, e procedi normalmente.
- `TASK_MEMBER_MISSING=<id>` → la lista custom elenca una task che non ha più un task file, perché `clean-tasks` ne ha eseguito la prune dopo la chiusura o perché il file non è mai stato creato. Mostrala fra i membri come tale, con la riga di `tasks.md` se esiste ancora, e procedi.
- `TASK_MEMBER_UNRESOLVED=<id>·T<n>` → il progetto del membro non compare nel registro dei progetti, o la sua cartella dichiara un altro `id`. Mostralo fra i membri come tale: l'orchestrator non lo lancia, e il rimedio è eseguire `loom-works init` nella cartella del progetto o correggere il prefisso.
- un membro `Size: Epic`, `Size: Custom` o `Size: Mandate` (il nome precedente) → è un perimetro orchestrabile a sé, e il lettore non lo espande. Mostralo come una riga, con la sua Prog, e indica il suo recap (`/loom-works:recap-status-epic T{N}`): i suoi membri non vengono inclusi in questo recap.

## 2. Raccogli il contesto reale

```bash
${CLAUDE_PLUGIN_ROOT}/scripts/recap-git-status.sh
```

Leggi anche `{tasks_list}` per ricavare la Prog di ogni membro e l'Execution Plan, se questo contiene una catena del perimetro orchestrabile. La Prog di un membro di un altro repo è scritta nella lista delle task del suo repo, `tasks/0-tasks.md` accanto al suo task file oppure `docs/tasks.md` nella cartella sopra: la lista del perimetro non riporta quel membro.

**Lo stato dei membri si legge da `tasks.md` e dai loro task file, mai dal file del perimetro orchestrabile.** Un'epica o una lista custom che contiene una colonna di stato o una cifra ricopiata da un membro viola il formato (`perimeter-format.md` §Nessuna copia): la copia non è più aggiornata dopo la prima modifica. Se ne trovi una, segnala la divergenza come incongruenza da correggere nel file, e scrivi il recap con il dato vero.

**La Prog di `tasks.md` non basta** a stabilire a che punto è un membro. Il glifo `🟢 Ready` distingue ormai una task con il preflight fatto da una task intatta, ma viene scritto solo da `preflight-task`, e solo nelle esecuzioni successive al suo rilascio: una task child il cui preflight è stato eseguito prima resta `🔵` senza alcun avviso. Il verdetto sullo stato si ricava quindi dal task file — blocco `### Preflight` in `## Decisions` — e la Prog vale come conferma, non come fonte.

## 3. Il recap — in quest'ordine

L'ordine non è cosmetico: una proposta formulata prima di esporre le dipendenze non ha i dati per essere quella giusta.

**Apri con la sostanza.** La lista delle task risolta, la cascata che ha risolto il perimetro orchestrabile, il conteggio dei membri e i nomi degli script eseguiti sono passi del tuo lavoro, non contenuto per chi legge. Non scrivere una riga di intestazione tecnica prima del quadro: se un dato di risoluzione conta davvero (membri zero, cappello senza `Size: Epic`, membro senza task file), riportalo dentro il blocco in cui è rilevante.

**3a. Il perimetro orchestrabile, a zoom alto.** Descrivi che cosa l'epica o la lista custom vuole ottenere, a che punto è arrivata nel suo insieme e che cosa resta da fare. Prima di questo quadro i membri non vengono nemmeno nominati: chi legge deve ricevere il quadro, non ricostruirlo da un elenco.

Distingui lo **stato del perimetro orchestrabile** da quello dei membri: i DLV e gli AC propri del file (compresa la checkbox per ogni task child nell'Acceptance di un'epica) appartengono al perimetro, e possono essere aperti mentre i membri sono in esecuzione. Una lista custom può non averne affatto: il formato non li prescrive.

**3b. La catena delle fasi — o, per una lista custom, il perimetro orchestrabile dichiarato.**

- **Epica**: elenca le task child in ordine, con la loro Prog, come catena leggibile e non come tabella di soli id.
- **Lista custom**: al posto della catena, elenca i **membri** dal file della lista custom, nell'ordine della lista, ognuno con la sua label, la sua Prog da `tasks.md` e l'epica a cui appartiene (`Parent Task`) o «orfana».

Poi, per l'una e per l'altra, riporta il **piano** (`orchestration-schedule.md`), in due blocchi. L'**analisi** riporta riga per riga le relazioni fra i membri descritte nella prosa, con la loro fonte: le collisioni che nessun campo dichiara sono state ricavate da una lettura dei task file, e se un membro è cambiato dopo possono essere superate. L'**ordine del giro** riporta le preferenze e le risorse indicate nella prosa e, dal blocco JSON, i membri che l'utente segue (`umano`), quelli che aspettano tutti gli altri (`"*"`) e i perimetri eseguibili (`dlv`), precisando la loro validità: solo per questo perimetro orchestrabile, e solo per lo script del flusso. Un piano assente viene dichiarato in una riga: l'orchestrator non parte senza il piano, che viene scritto da `/loom-works:prepare-perimeter <id del perimetro orchestrabile>`.

Il task file di un perimetro orchestrabile preparato prima dell'introduzione del piano può contenere le sezioni `## Analisi del perimetro` e `## Preferenze d'ordine`. Riportale come sono, e segnala che sono fuori formato: il loro posto è il piano, e `prepare-perimeter` le sposta.

**3c. I membri, uno per uno, con una cifra.** «In corso» da solo non permette di capire se un membro è a un passo dalla chiusura o appena aperto. Per ognuno indica:

- quanti **DLV** sono spuntati su quanti, e quanti **AC** sono spuntati su quanti
- in quale dei **tre stati di avanzamento** si trova: lavoro in corso · **solo il preflight fatto** (sezione `## Decisions` popolata, design congelato, zero codice — Prog `🟢` se promossa) · intatta

Il preflight fatto è un investimento già pagato, ed è il discriminante che incide di più sulla scelta del punto da cui ripartire.

**3d. Interdipendenze.** Descrivi, fra i membri, chi blocca chi, che cosa è già sbloccato e che cosa resta sospeso per una fase non chiusa. Le fonti sono la sezione `## Dependencies` dei membri, l'Execution Plan di `tasks.md` e ciò che il testo del cappello dichiara sull'ordine delle fasi; segue il piano, che però vale meno delle dipendenze dichiarate dai membri quando le contraddice. Se una dipendenza è stata dichiarata dopo la stesura del piano e non compare nel suo `dopo`, segnalala come tale: l'orchestrator non parte finché la dipendenza non è riportata anche nel piano. Senza questo blocco il punto d'ingresso è indistinguibile da una scelta arbitraria fra i membri percorribili.

**3e. Il punto d'ingresso — blocco terminale, due livelli.** Chiudi nella forma «**riprendi da T{N}** *(maniglia)*, e lì fai il **DLV {X}**»: indica prima il membro, poi la voce dentro quel membro. Il punto d'ingresso non è leggibile da nessun campo: si ricava incrociando la Prog dei membri, l'ordine delle fasi (o l'ordine del giro del piano) e le dipendenze appena scritte, e la ragione dell'incrocio va spiegata in una riga.

Il punto d'ingresso resta una proposta, non un verdetto: se due membri sono percorribili in parallelo segnalalo, ma indica comunque da quale conviene iniziare.
