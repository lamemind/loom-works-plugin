---
name: checkpoint-perimeter
description: Checkpoint di un perimetro orchestrabile: un'epica (`Size: Epic`) o una lista custom (`Size: Custom`). Riallinea il task file del perimetro orchestrabile al lavoro e alle scoperte dei membri dall'ultimo avanzamento: legge i membri e lo stato, il diff dei loro task file e i fatti del perimetro orchestrabile che l'orchestrator ha raccolto nel proprio stato su disco; riporta nella prosa di quel file i bloccanti, le task collegate, le decisioni aperte e le regole cambiate; rimuove le copie dello stato e delle cifre; dichiara se il piano (`orchestration-schedule.md`) è ancora valido, senza riscriverlo. Poi aggiorna la Prog ed esegue il commit del solo file del perimetro orchestrabile insieme a `tasks.md`. Non esegue la fase doc, non pone domande e non modifica i task file dei membri. Viene invocata da `checkpoint-task` quando la task è un'epica o una lista custom, oppure a mano.
argument-hint: "<epica|lista custom> [chiudi]"
allowed-tools: Bash(*), Read, Edit, Grep, Glob, Skill
---

**Docs root** — il primo passo, prima di ogni altra operazione:

```bash
"${CLAUDE_PLUGIN_ROOT}/scripts/utils/docs-root.sh"
```

Lo script stampa la docs-root di **questo** progetto (per esempio `runtime`; il default è `docs`). Usa il valore stampato ovunque compaia `{docs_root}` più sotto. Il valore dipende dal progetto e viene letto dal file di configurazione del progetto in cui lavori: non presumerlo e non copiarlo da un'altra sessione. Lo stato della shell non passa da un'invocazione Bash all'altra: esegui lo script una volta e riusa il valore letterale.

## Note utente
~~~human
$ARGUMENTS
~~~

Dalle note la skill legge due valori: l'**id del perimetro orchestrabile** (`T<numero>`) e la parola **«chiudi»** (§7). Tutto il resto del testo è un'istruzione libera.

## Il ruolo

Un **perimetro orchestrabile** è il task file di un'epica, i cui membri sono le sue task child, oppure di una lista custom, che elenca i propri membri in `## Membri` (`${CLAUDE_PLUGIN_ROOT}/docs/perimeter-format.md`). Il perimetro orchestrabile non contiene lavoro proprio: il lavoro e le scoperte sono registrati nei membri. La sua prosa, però, descrive i membri — chi blocca chi, quali task fuori dal perimetro orchestrabile contano, quali decisioni restano aperte — e si disallinea non appena il lavoro sui membri procede.

**Questa skill è l'unica proprietaria di quella prosa.** Nessun altro attore la scrive: per contratto l'orchestrator non scrive task file; il checkpoint di un membro aggiorna il task file del membro, la sua riga in `tasks.md` e la sua checkbox nell'Acceptance del parent, e lascia di proposito invariato il resto del cappello; la prosa del cappello verrebbe scritta solo da una sessione aperta sul cappello, e mentre un orchestrator è in esecuzione nessuna sessione di questo tipo è attiva.

Confini:

- **I task file dei membri non vengono mai modificati**, nemmeno per correggere un difetto che il giro trova: il difetto viene registrato nelle Segnalazioni e viene corretto da chi lavora su quel membro.
- **Nessuna fase doc.** Un perimetro orchestrabile non produce rilasci, e la doc segue il rilascio dei membri: niente riesame, niente trasloco, niente `drainable`. Le voci del suo `## Doc Impact` restano dove sono e vengono riportate nelle Segnalazioni.
- **Nessuna domanda.** La skill si comporta nello stesso modo chiunque la lanci — l'utente a mano, l'orchestrator a fine giro, il deck —, perché l'unico input oltre all'id è la parola «chiudi», che l'orchestrator non passa mai. Su un caso incerto la skill non pone domande e registra il caso nelle Segnalazioni.
- **Il commit contiene solo il file del perimetro orchestrabile e `tasks.md`**, più il file del parent quando viene chiusa un'epica che ha un parent in questo repo (§7).
- **Nessuna copia di stato o di cifre** nel file del perimetro orchestrabile (`perimeter-format.md` §Nessuna copia): il giro rimuove le copie e non le aggiorna.

## 0. Avvio

```bash
"${CLAUDE_PLUGIN_ROOT}/scripts/task/resolve-task.sh" ${taskId}
for candidate in python3 python; do "$candidate" -c 'import sys; sys.exit(sys.version_info[0] != 3)' 2>/dev/null && { command -v "$candidate"; break; }; done
```

`${taskId}` è l'id letto dalle Note utente; quando le note non contengono un id, lo script risolve la task da solo con la cascata `$LOOM_TASK → symlink`. Un exit code non-zero indica che nessun perimetro orchestrabile è stato risolto: comunicalo e fermati.

Leggi `TASK_FILE` per intero con `Read`. Il campo `Size` dell'header determina il passo successivo:

- `Epic`, `Custom` o `Mandate` (il nome precedente di `Custom`) → prosegui.
- qualunque altro valore → stampa `T<id> non è un perimetro orchestrabile: il checkpoint lo fa /loom-works:checkpoint-task T<id>` e fermati. Non invocare `checkpoint-task` da qui: `checkpoint-task` passa i perimetri orchestrabili a questa skill, e un rinvio automatico all'indietro genera un ciclo al primo `Size` letto in modo errato.

L'interprete è il primo fra `python3` e `python` che risponde con Python 3: su Windows `python3` può essere l'alias del Microsoft Store, che esiste ma non risponde. Se nessuno dei due risponde, comunicalo e fermati: senza Python `perimeter.py tree` e `orchestration_schedule.py verify` non possono essere eseguiti, e lo stato dei membri e il piano non possono essere letti. Lo stato della shell non passa da una chiamata Bash all'altra: d'ora in poi scrivi per esteso il path dell'interprete (`PY`) e la cartella `R` = `${CLAUDE_PLUGIN_ROOT}/scripts/orchestrator`, e lancia ogni script Python con `"PY" -B -I "R/<script>"`.

**Il file del perimetro orchestrabile è pulito:**

```bash
git status --short -- "<TASK_FILE>"
```

Se l'output è vuoto, prosegui. Altrimenti fermati e comunica che il file contiene modifiche non committate, che il commit del giro includerebbe. Chi ha scritto le modifiche le committa o le scarta, e poi rilancia la skill.

Il valore di `TASK_SRC` non cambia il comportamento: sia in linked sia in detached il giro esegue il commit con una pathspec esplicita, perché scrive due file e ne conosce i path.

## 1. I membri e il loro stato

```bash
"${CLAUDE_PLUGIN_ROOT}/scripts/task/resolve-task.sh" <id> --members
"PY" -B -I "R/perimeter.py" tree <id> --children <membri, nell'ordine del lettore>
```

I membri vengono ricavati dal lettore — le task child di un'epica, i membri elencati da una lista custom —, mai da una lettura manuale. Passa a `tree` anche i membri delle righe `TASK_MEMBER_UNRESOLVED`. `TASK_MEMBER_MISSING=<id>` indica un membro dichiarato senza task file, e `TASK_MEMBER_UNRESOLVED=<id>·T<n>` un membro di un progetto che il registro dei progetti non risolve: entrambi vengono riportati nel report come tali, e la lista non viene corretta da qui (in una lista custom la lista è competenza di `prepare-perimeter`, in un'epica del campo `Parent Task` della task child).

**Un membro di un altro repo** (`antfarm·T15`, `${CLAUDE_PLUGIN_ROOT}/docs/perimeter-format.md` §Task di un altro repo) viene letto nel suo repo: `tree` ricava la sua Prog dal `tasks.md` di quel repo, e il suo task file si trova nel path della riga `TASK_MEMBER`. Questa skill legge i file e il git di quel repo (rapporto `read`) e non vi scrive niente.

Dall'output di `tree` leggi per ogni membro la Prog (`prog=`), il passo successivo (`next=`), le dipendenze aperte (`blocked=`), le righe `DEPS` e le righe `CONFLICT`. Lo stato viene letto dalla cella Prog della tabella Tasks Overview, che `tree` legge, **mai dai glifi del grafo**: `promote-ready`, `promote-wip` e `checkpoint-task` riscrivono il glifo del grafo insieme alla cella, ma il grafo resta una copia, che manca per una task assente dal grafo e non viene aggiornata su un nodo scritto in una forma che `lw_tasks_md_graph_set` non riconosce.

Un membro che è a sua volta un'epica o una lista custom occupa una riga sola: i suoi membri non vengono letti qui, ed è un perimetro orchestrabile a sé, con il proprio checkpoint.

Con `TASK_MEMBERS_COUNT=0` il giro prosegue: una lista custom appena creata o un'epica senza task child hanno comunque una prosa e una Prog, e il report riporta il caso.

## 2. La finestra — cosa è cambiato nei membri

Il giro legge ciò che è stato scritto nei membri **dall'ultimo avanzamento del perimetro orchestrabile**:

```bash
source "${CLAUDE_PLUGIN_ROOT}/scripts/utils/lib.sh" \
  && partenza=$(lw_task_baseline_sha "<TASK_FILE>") \
  && echo "PARTENZA=${partenza}" \
  && git diff --stat "${partenza}..HEAD" -- <file dei membri>
```

`lw_task_baseline_sha` restituisce il commit che ha introdotto l'ultimo `### Avanzamento N` del Progress Log del perimetro orchestrabile — l'avanzamento che questa skill scrive (§8) — e, al primo giro, il commit che ha creato il file. Lo stesso meccanismo fa da riferimento per ogni task: nel file non viene scritto nessuno sha, e nessun marcatore deve essere tenuto allineato. Un exit code non-zero (file mai committato) → comunicalo e fermati: committa il file del perimetro orchestrabile e poi rilancia la skill.

Per ogni membro elencato da `--stat` leggi il suo diff (`git diff <partenza>..HEAD -- <file>`), oppure il file intero quando il file è stato creato dentro la finestra. La storia di un membro di un altro repo è registrata nel git del suo repo, dove `partenza` non esiste: la finestra inizia dall'ora del commit di partenza (`git show -s --format=%cI <partenza>`), e il diff si ottiene con `git -C <root del membro> log --since=<ora> -p -- <file>`. **Tutto il diff, non solo il Progress Log**: un blocco o una decisione aperta compaiono anche in `## Decisions`, nella Description, in `## Dependencies` e nei DLV. Il diff si ferma a `HEAD`: le modifiche non committate di un membro sono il lavoro in corso di un'altra sessione, e non sono ancora un fatto.

**Un fatto del perimetro orchestrabile** è ciò che è stato scritto in un membro e che riguarda il perimetro orchestrabile intero o un altro membro:

- un **blocco** — il membro non può proseguire finché una task, dentro o fuori dal perimetro orchestrabile, non viene chiusa; una task che blocca i deploy o un rilascio;
- una **collegata** — una task fuori dal perimetro orchestrabile da cui i membri dipendono, o che dipende dai membri;
- una **decisione aperta** che riguarda più membri, o che va presa prima di un passo del perimetro orchestrabile (un'accensione, un rilascio); e la decisione presa che chiude una decisione aperta già scritta nella prosa del perimetro orchestrabile;
- una **regola cambiata** — chi può essere eseguito in parallelo, in che ordine;
- un **cambio in un membro che contraddice la frase del perimetro orchestrabile che descrive il membro**: un DLV rimosso, una dipendenza nuova, uno scopo spostato.

Il lavoro interno di un membro — DLV spuntati, misure, file modificati — non è un fatto del perimetro orchestrabile: resta registrato nel membro, e il perimetro orchestrabile al massimo vi rimanda.

### I fatti dallo stato dell'orchestrator

Un orchestrator raccoglie fatti del perimetro orchestrabile dai report dei turni dei membri e dai loro messaggi, e alcuni di questi fatti non vengono scritti nel task file di nessun membro. L'orchestrator conserva i fatti nella sua memoria su disco, in `.claude/loom/orchestrator/T<id>.md` del progetto, fuori da git:

```bash
"PY" -B -I "R/orchestrator_state.py" facts <id>
```

Il path viene ricavato dall'id del perimetro orchestrabile, non dalla voce 🎬 di `## Materiale`: anche un perimetro orchestrabile preparato prima che la voce esistesse ha uno stato. Lo script legge la testa dello stato — l'identità, `Perimetro: T<id> · Created on <data>`, che confronta con il `Created on` del file del perimetro orchestrabile — e soltanto la sezione `## Fatti del perimetro`:

| `STATE` | Che cosa significa | Che cosa fai |
|---|---|---|
| `presente` | lo stato di questo perimetro orchestrabile: una riga `FATTO\|<fatto>` per fatto, poi `FATTI=<n>` | usi i fatti nel riallineamento (§3) |
| `assente` | nessun orchestrator ha lavorato su questo perimetro orchestrabile, su questa macchina | niente: il giro legge solo i membri |
| `altro` | lo stato di un perimetro orchestrabile passato con lo stesso id: il `Created on` è diverso | niente, e una riga nel report |
| `illeggibile` | il file esiste, la testa non è leggibile | niente, e una segnalazione |

Un fatto ha la forma `T<n> · <il fatto> · <dove l'ha detto> [· superato: <cosa lo chiude>]`: il membro da cui proviene, il fatto, la fonte — report di un run, messaggio, preflight — e, per un fatto chiuso, la parola che lo chiude. I fatti dello stato non hanno una finestra: a ogni giro vengono letti tutti, aperti e superati, e un fatto già riportato nella prosa viene riconosciuto dal contenuto della prosa (§3).

Lo stato viene scritto solo dall'orchestrator, che lo riscrive per intero a ogni modifica. **Questa skill non scrive mai lo stato**, nemmeno per segnare un fatto come riportato: la riscrittura successiva dell'orchestrator cancellerebbe il segno. Lo stato è un file a un path noto, non un messaggio dell'orchestrator, quindi il giro si comporta nello stesso modo chiunque lo lanci. La cartella `.claude/loom/` è locale alla macchina: un orchestrator eseguito su un'altra macchina non lascia fatti su questa.

## 3. Il riallineamento della prosa

Il perimetro orchestrabile si riallinea in queste sezioni, e solo in queste:

| Sezione | Cosa ci entra |
|---|---|
| Description | i fatti che toccano il perimetro orchestrabile intero: il paragrafo che descrive un membro, l'ordine delle fasi di un'epica, i bloccanti, le decisioni aperte |
| `## Dependencies` | le collegate da cui dipende il perimetro orchestrabile intero, o che bloccano un suo rilascio |
| `## Implementation Notes` | una nota tecnica che vale per tutti i membri |

**Mai** `## Decisions` (la cronaca datata dei preflight del perimetro orchestrabile), `## Membri` (la lista è di `prepare-perimeter`), `## Materiale`, `## Doc Impact`, `## Deliverables Checklist`, `## Prod Validation`. In `## Acceptance Criteria` solo le checkbox del §6. **Mai il piano**, `orchestration-schedule.md` nella task folder, o `schedule.md` in un perimetro orchestrabile preparato prima del rename: lo scrivono `prepare-perimeter` prima del giro e l'orchestrator durante, e una regola d'ordine cambiata va lì, non nella prosa del perimetro orchestrabile. **Mai** le sezioni `## Analisi del perimetro` e `## Preferenze d'ordine` di un perimetro orchestrabile preparato prima del piano: il loro posto è il piano, e le sposta `prepare-perimeter` (§4).

Una **regola cambiata** — chi gira in parallelo, in che ordine — non entra nella prosa: la porta il piano, e una seconda copia resterebbe indietro alla prima riscrittura del piano. Se il piano non la porta ancora, va nelle Segnalazioni, col membro da cui viene e il rimando a `/loom-works:prepare-perimeter <id>`.

**Un fatto nuovo entra nel paragrafo che tratta il suo tema**; se nessun paragrafo lo tratta, in uno nuovo della Description. Le decisioni aperte stanno in un paragrafo che comincia con `**Decisioni aperte.**`, creato al primo fatto di quel tipo e tolto quando l'ultima esce. Il fatto si scrive al presente, come stato delle cose, col puntatore al membro che lo porta — `T<n> (<maniglia>)` e la sezione dove l'ha scritto — e senza data: chi legge il perimetro orchestrabile ritrova la fonte, e la frase resta vera finché il membro non cambia.

**Una frase che il diff smentisce si riscrive**: la Description dice che un membro dipende da un altro solo, e le sue `## Dependencies` ne nominano tre; una decisione aperta che un membro ha preso esce dal paragrafo delle decisioni aperte. La frase si confronta coi membri cambiati nella finestra: la prosa sugli altri l'ha già riallineata il giro precedente, o l'ha scritta un umano dopo.

**I fatti dallo stato dell'orchestrator** (§2) entrano con le stesse regole, più tre:

- **Un fatto aperto entra se la prosa non lo porta già.** Lo stesso blocco, la stessa decisione aperta, scritti con parole diverse, sono lo stesso fatto e non si riscrivono: è ciò che tiene senza effetti un secondo giro sullo stesso stato. Il puntatore va al membro da cui viene il fatto, e la fonte è quella che la riga dello stato nomina.
- **Un fatto superato chiude e basta.** Se la prosa porta la frase del fatto aperto, la riscrive o la toglie: il blocco caduto esce dal paragrafo che lo porta, la decisione presa esce da `**Decisioni aperte.**`. Se la prosa non la porta, un blocco nato e caduto fra due checkpoint non scrive niente; una decisione presa entra come stato presente, senza dire che prima era aperta.
- **Un fatto aperto che i file smentiscono vale come superato**: un blocco su una task che `tree` dà ✔️, una decisione che il `## Decisions` del membro ha già congelato. Nel dubbio non entra, e va nelle Segnalazioni.

**Riallineare non vuol dire riassumere.** Il resto della prosa — visione, perimetro, ragioni — resta com'è, parola per parola: il giro tocca le frasi che un fatto smentisce o completa, e nient'altro.

## 4. Il piano

Il piano del perimetro orchestrabile — `orchestration-schedule.md` nella task folder, l'analisi delle relazioni fra i membri e l'ordine del giro (`${CLAUDE_PLUGIN_ROOT}/docs/orchestration-schedule-format.md`) — non lo scrive questa skill: lo scrive `prepare-perimeter` prima del giro, e l'orchestrator lo riscrive durante. Il giro dice solo se vale ancora, perché chi lancia il prossimo orchestrator lo sappia dal report:

```bash
"PY" -B -I "R/orchestration_schedule.py" verify <id>
```

| `VERIFY` | Cosa vuol dire | Nel report |
|---|---|---|
| `ok` | il piano combacia coi file, e nessun membro aperto è cambiato dopo il suo commit | `piano: ok` |
| `riesame` | combacia, e dei membri aperti sono cambiati dopo il commit: chi lancia il giro li rilegge | `piano: riesame`, coi membri delle righe `CAMBIATO` |
| `stop` | il piano manca, non si legge, non è committato o non copre una relazione fra i membri | `piano: stop`, le righe `ERRORE` e `DIFF` per esteso, e il rimedio `/loom-works:prepare-perimeter <id>` |

Le righe `AVVISO` vanno nel report come sono. Un'uscita `1` — il lettore dei membri che non risponde — va nel report col messaggio dello script: il giro prosegue, perché il piano non entra in nessuna sezione che il giro scrive.

**Un perimetro orchestrabile preparato prima del piano** porta ancora nel task file `## Analisi del perimetro` o `## Preferenze d'ordine`. Il giro non le tocca e non le riscrive: il report dice `sezioni fuori formato: le sposta nel piano /loom-works:prepare-perimeter <id>`.

## 5. Le copie

Leggi il file del perimetro orchestrabile intero a ogni giro, anche con la finestra vuota, e cerca nelle sezioni del §3:

- **stato dei membri** — una colonna o una cella di stato, un glifo di Prog (🔵 🟢 🟡 ✔️ 🔒) accanto a un id, «chiusa», «in corso», «fatta» detto di un membro;
- **cifre ricopiate da un membro** — DLV contati, misure, conteggi, percentuali, stime sommate;
- **schemi** — alberi, liste, diagrammi — che segnano un componente come chiuso o aperto.

Una copia **si toglie, non si aggiorna**: aggiornata resterebbe indietro alla prima modifica del membro, chiunque fosse il suo proprietario. Dove la copia portava un'informazione che serve resta il puntatore: l'id con la maniglia, «la misura sta nel Progress Log di T<n> (<maniglia>)». Lo stato lo dà `tasks.md`, le cifre `recap-status-epic`.

Non sono copie: le checkbox per figlia nell'Acceptance di un'epica (hanno un custode, §6), il Progress Log del perimetro orchestrabile (è la sua storia), `## Decisions` (cronaca datata, non si tocca).

Una copia in una sezione che il giro non scrive — un glifo in `## Membri`, una checkbox per membro in una lista custom — resta com'è e va nelle Segnalazioni.

## 6. Le checkbox dell'epica

**Solo in un'epica.** Ogni riga dell'Acceptance che nomina una figlia con Prog ✔️ (da `tree`) e porta ancora `[ ]` passa a `[x]`: il checkpoint della figlia doveva spuntarla e non l'ha fatto. Matcha sull'id, il primo riferimento a una task della riga, e riscrivi solo il box, lasciando maniglia e testo intatti.

**La figlia di un altro repo** (`- [ ] antfarm·T15 (maniglia) chiusa`) si spunta solo qui: il `checkpoint-task` della figlia lavora nel suo repo e non scrive in questo (`perimeter-format.md` §La parentela fra repo). La sua Prog è quella che `tree` legge nel `tasks.md` del suo repo, e la riga si riconosce dal riferimento qualificato, mai dal solo `T<numero>`, che in questo repo nomina un'altra task. Il riferimento qualificato vale anche con gli spazi attorno al `·`, fra backtick o in grassetto (``- [ ] antfarm · `T15` (maniglia) chiusa``): è la tolleranza di lettura di `scripts/task/parent-checkbox.sh`, descritta in `perimeter-format.md` §La parentela fra repo. Lo script dà l'esito `epica` quando conta su questo giro per la spunta, e una lettura più stretta lascerebbe la casella senza spunta.

Una riga `[x]` su una figlia che non è ✔️ — una figlia riaperta — resta com'è, e va nelle Segnalazioni.

**In una lista custom nessuna checkbox si tocca**: il formato non ne vuole, perché il checkpoint di un membro spunta solo la checkbox del proprio `Parent Task` e nessuno terrebbe le altre allineate. Se la lista custom ne porta, sono copie fuori dal §3: Segnalazioni.

## 7. La Prog e la chiusura

**Il perimetro orchestrabile viene chiuso** — Prog ✔️ — in casi diversi nelle due forme:

| Forma | Viene chiuso quando |
|---|---|
| epica | tutte le voci di `## Acceptance Criteria` sono `[x]` dopo il §6, oppure le Note utente contengono «chiudi» |
| lista custom | solo quando le Note utente contengono «chiudi», anche con tutti i membri ✔️ |

`## Prod Validation` non rientra nella condizione di chiusura. Una lista custom non viene chiusa in automatico, perché la sua chiusura non deriva dai membri: la chiusura dichiara che il giro per cui la lista è stata creata è finito, e la decisione spetta a chi ha aperto la lista. L'orchestrator non trasmette parole al checkpoint, quindi non chiude mai un perimetro orchestrabile.

La cella Prog viene letta e scritta con le primitive di `lib.sh`, che individuano la colonna dall'header della Tasks Overview e non modificano le tabelle sottostanti:

```bash
source "${CLAUDE_PLUGIN_ROOT}/scripts/utils/lib.sh" && lw_tasks_md_prog_get "{docs_root}/tasks.md" <id>
```

`lw_tasks_md_prog_get` vuoto → la riga del perimetro orchestrabile manca: `tasks.md` non viene modificato, e il report segnala l'assenza.

La cella Prog e il glifo dei nodi nel grafo dell'Execution Plan vengono scritti dalle stesse due funzioni che usa `checkpoint-task`, e mai da te a mano. `G` contiene il glifo di arrivo: `✔️` alla chiusura e `🟡` quando il lavoro comincia:

```bash
source "${CLAUDE_PLUGIN_ROOT}/scripts/utils/lib.sh"
G="✔️"   # 🟡 quando il perimetro orchestrabile non si chiude ma il lavoro è cominciato
if lw_tasks_md_prog_set "{docs_root}/tasks.md" "<id>" "$G"; then
    echo "-> tasks.md aggiornato: <id> $G"
else
    echo "WARN: nessuna riga <id> sotto un header con colonna Prog — Prog NON aggiornata" >&2
fi
lw_tasks_md_graph_set "{docs_root}/tasks.md" "<id>" "$G"
```

`lw_tasks_md_graph_set` stampa da sé i nodi riscritti. Un exit 1 senza nessuna riga indica che il perimetro orchestrabile è assente dal grafo, e questo è il caso normale. Il `WARN` della cella Prog va riportato nel report. Non correggere il grafo a mano.

**Alla chiusura**, in quest'ordine:

0. Materiale 💎: `source "${CLAUDE_PLUGIN_ROOT}/scripts/utils/lib.sh" && lw_folder_protected "<TASK_FILE>" "$(lw_task_folder "<TASK_FILE>")"` stampa gli oggetti che `## Materiale` marca con 💎 e che si trovano ancora nella task folder del perimetro orchestrabile. Se il comando stampa almeno una riga, il perimetro orchestrabile non viene chiuso: valgono le regole «Senza chiusura» riportate sotto, e ogni oggetto va elencato nelle Segnalazioni. Questa skill non sposta file: 💎 significa «portalo fuori prima di chiudere», e l'oggetto viene spostato da chi sa a che cosa serve.
1. Header del file: `- **Progress**: ✔️ Done`. La data viene aggiunta dallo script del commit (§9), che riscrive la riga in `✔️ Done at <data>`.
2. Prog ✔️ in `tasks.md` e nel grafo dell'Execution Plan: lo snippet sopra con `G="✔️"`.
3. Se il symlink `{docs_root}/current-task.md` punta a questo file, eliminalo (`rm`). Se punta a un altro file o non esiste, non modificarlo: è il binding di un'altra task.
4. Se l'header contiene `**Parent Task**: T<n>`, anche nella forma `<id>·T<n>` con l'`id` di questo progetto, spunta in `[x]` la checkbox della riga che contiene l'id del perimetro orchestrabile nel file del parent — individua la riga dall'id e riscrivi solo la casella — e aggiungi il file del parent alla pathspec del §9. È la stessa regola di `checkpoint-task`: alla chiusura di una task, il suo checkpoint spunta la riga nel file del parent. Nessuna riga con l'id → un avviso nel report, nessun blocco.

   **Con un `Parent Task` di un altro repo** (`<id>·T<n>` con l'`id` di un altro progetto, `${CLAUDE_PLUGIN_ROOT}/docs/perimeter-format.md` §La parentela fra repo) non scrivere nel repo del parent né nella `T<n>` di questo repo, che è un'altra task: la pathspec del §9 non contiene nessun file del parent. Uno script cerca la casella nel repo del parent in sola lettura e stampa la frase per il report:

   ```bash
   "${CLAUDE_PLUGIN_ROOT}/scripts/task/parent-checkbox.sh" <id>
   ```

   La frase è il testo della riga `REPORT|` senza il prefisso, e va copiata senza modifiche. La riga `OUTCOME=` stabilisce dove va inserita:

   | `OUTCOME` | Che cosa significa | Dove va la frase |
   |---|---|---|
   | `epica` | il parent è un'epica che contiene la casella, e la casella viene spuntata dal `checkpoint-perimeter` dell'epica | in una riga del report |
   | `a-mano` | nessun componente spunta la casella: la spunta spetta a chi lavora in quel repo | in una riga del report |
   | `non-trovata` | nessun antenato del perimetro orchestrabile contiene la casella | in una segnalazione, come testo della riga `S{N}` |
   | `non-registrato` | il registro dei progetti non risolve il progetto del parent | in una segnalazione, come testo della riga `S{N}` |

   Se lo script esce con un exit diverso da zero, il report riporta la riga `⚠ Casella del parent non cercata: <messaggio dello script>`, e la chiusura prosegue.

**Senza chiusura**, la Prog indica se il lavoro del perimetro orchestrabile è cominciato:

- Prog 🔵 o 🟢 e almeno un membro 🟡 o ✔️ → 🟡 in `tasks.md` e nel grafo con lo snippet sopra (`G="🟡"`), `- **Progress**: 🟡 In Progress` nell'header.
- Prog 🔵 o 🟢 e nessun membro avviato → la Prog resta invariata.
- Prog 🟡 → la Prog resta invariata.
- Prog ✔️ → la Prog resta invariata. Un perimetro orchestrabile chiuso non viene riaperto dal checkpoint: se la condizione di chiusura non vale più — un'epica con una task child nuova e la sua checkbox `[ ]` — il report lo segnala, e la riapertura viene decisa dall'umano.

## 8. L'avanzamento

Se il giro ha modificato il file del perimetro orchestrabile **o** la finestra del §2 non era vuota, aggiungi una voce al suo Progress Log (se `## Progress Log` manca, crealo in coda al file):

```markdown
### Avanzamento <N>
- Descrizione: <cosa il giro ha portato nel file — fatti nuovi col membro da cui vengono e la fonte (diff del membro o memoria dell'orchestrator), frasi riscritte, copie tolte, checkbox spuntate, Prog — oppure «nessun fatto del perimetro orchestrabile» sulla finestra letta>
```

`<N>` = il massimo dei `### Avanzamento` esistenti più uno. L'header non è decorativo: fa da ancora per la finestra del giro successivo (§2), e se viene scritto in un'altra forma la finestra riparte dalla creazione del file.

L'avanzamento va scritto anche quando la finestra non contiene fatti del perimetro orchestrabile: sposta in avanti il punto di partenza, così il giro successivo non rilegge lo stesso diff.

**Finestra vuota e file intatto → nessun avanzamento e nessun commit.** Il giro non ha letto niente di nuovo e non ha modificato niente: è il secondo giro sullo stesso perimetro orchestrabile senza lavoro dei membri nel frattempo, e deve restare un no-op, chiunque lo lanci. I fatti dello stato dell'orchestrator che la prosa contiene già non modificano il file; un fatto nuovo dello stato lo modifica anche con la finestra vuota, e in quel caso l'avanzamento va scritto.

## 9. Commit e push

Il commit viene eseguito se il giro ha modificato il file del perimetro orchestrabile. Componi tu la pathspec, che nomina **sempre** quel file:

```bash
"${CLAUDE_PLUGIN_ROOT}/scripts/task/checkpoint-task-commit.sh" --task <id> "checkpoint(<id>): <sintesi del giro>" \
  -- "<TASK_FILE>" ["{docs_root}/tasks.md"] [<file del padre>]
```

- **Il file del perimetro orchestrabile va indicato dopo `--` anche se `--task` lo aggiunge da sé.** Con una pathspec vuota lo script passa al regime linked ed esegue `git add -A`, che includerebbe nel commit tutto il worktree (in detached lo script esce con un errore).
- **`tasks.md` viene aggiunto alla pathspec solo se il giro ne ha riscritto la cella** (§7). È un file condiviso: se venisse nominato senza che il giro l'abbia modificato, porterebbe nel commit le modifiche non committate di un'altra sessione.
- **Il file del parent** viene aggiunto alla pathspec solo alla chiusura di un perimetro orchestrabile con un `Parent Task` di questo repo (§7).
- **`--task`** è obbligatorio anche in linked: alla chiusura il symlink può non esistere più.
- Nessun `--doc-message`: il giro non scrive file doc, e lo script esegue un solo commit.

Lo script esegue il commit e il push, e stampa `-> commit 1 (codice+tracking, …): <sha>`. Exit non-zero → commit o push falliti: nessun hook, ping `failed`, e il report segnala l'errore.

Exit 3 indica la chiusura rifiutata: un oggetto 💎 si trova ancora nella task folder, ed è lo stesso controllo del punto 0 del §7. Lo script non esegue nessun commit e ripristina il campo Progress dell'header al valore di HEAD; tu ripristini la cella e il grafo di `tasks.md` al glifo letto al §7 con lo stesso snippet, togli la spunta dal file del parent e riporti l'oggetto nelle Segnalazioni.

**Hook `taskDone`** — solo se il perimetro orchestrabile è stato chiuso al §7 in questo giro, dopo il push riuscito:

```bash
"${CLAUDE_PLUGIN_ROOT}/scripts/config/project-config.sh" hooks taskDone --task <id> --sha <sha>
```

Se un progetto associa una skill alla chiusura di una task, la skill viene invocata anche alla chiusura di un perimetro orchestrabile. `deliverableDone` non viene mai lanciato: un perimetro orchestrabile non ha DLV.

- **Nessuna riga, exit 0** → il progetto non dichiara hook su `taskDone`.
- **Righe `HOOK|<i>|<skill>` e una riga `ARGS=<argomenti>`** → per ogni `HOOK`, nell'ordine di `<i>`, invoca il tool `Skill` con `skill` = `<skill>` e `args` = il valore di `ARGS` copiato senza modifiche, una skill alla volta.
- **Exit non-zero** → nessuna skill viene invocata: il messaggio indica il guasto (blocco `hooks` invalido, jq assente, task o sha non risolvibili).

Un hook non riapre niente: il commit e il push sono già avvenuti. Quando una skill non esiste, restituisce un errore o dichiara un fallimento, vengono prodotti un avviso in linea — `⚠ hook <skill> fallito su taskDone: <motivo>` — e una segnalazione (`hook <skill> fallito su taskDone: <motivo>`, o `hook taskDone non invocati: <messaggio dello script>`); le skill successive vengono eseguite comunque, e nessuna viene ritentata: un hook fallito a metà può aver già scritto fuori dal repo. Ciò che la skill hook esegue resta di sua competenza, e nessun suo file viene incluso nel commit del giro.

## Il report

In quest'ordine:

- `🧭 Perimetro orchestrabile: <id> — epica|lista custom, <n> membri`, gli eventuali membri senza task file, la finestra (`<partenza corta>..HEAD`) e i membri modificati al suo interno;
- lo **stato dell'orchestrator**: `presente, <n> fatti` · `assente` · `altro (Created on <data>)` · `illeggibile`;
- i **fatti riportati nel file**, uno per riga: il fatto, il membro da cui proviene, la fonte (diff del membro o stato dell'orchestrator), la sezione in cui è stato inserito;
- le **frasi riscritte** e le **copie tolte**;
- il **piano**: il verdetto del §4, con le righe che lo motivano e il rimedio; le eventuali sezioni fuori formato;
- le **checkbox** spuntate, in un'epica;
- la **Prog**, da → a, e se il perimetro orchestrabile è stato chiuso; gli hook `taskDone` invocati, con il loro esito;
- la **casella nel repo del parent**, alla chiusura con un parent di un altro repo: la frase che il §7 assegna al report;
- il **commit**, o `nessun commit: niente di nuovo dall'avanzamento <N>`;
- la sezione `🚦 Segnalazioni`, sempre.

Poi esegui il ping:

```bash
source "${CLAUDE_PLUGIN_ROOT}/scripts/utils/say.sh" && say_auto "checkpoint $(say_id <id>) done"
```

In caso di errore nel commit o nel push: `say_auto "checkpoint $(say_id <id>) failed"`.

## 🚦 Segnalazioni

La sezione chiude sempre il report, anche quando è vuota: con zero segnalazioni la sezione consiste nella riga `**🚦 Segnalazioni** — nessuna`, senza tabella. Altrimenti la sezione ha questa forma:

```
**🚦 Segnalazioni**

<la riga di sintesi>

| Segnalazione | Gravità | Semplicità del rimedio | Bloccante |
| --- | --- | --- | --- |
| S{N} <la segnalazione in poche parole> | <gravità> | <semplicità> | <bloccante> |

**S{N}** — <la segnalazione, su una riga>
  subito · task · ignora
```

**Con almeno una segnalazione, la tabella e la riga di sintesi si trovano fra il titolo e le righe `**S{N}** — `.** L'umano decide leggendo la tabella, spesso con un'unica regola per tutte le righe («le semplici subito», «i bloccanti come ritieni opportuno»), e una regola di questo tipo si applica riga per riga solo a valori chiusi.

- **Una riga per segnalazione**, nell'ordine delle `S{N}`. La prima cella contiene `S{N}` senza grassetto e la segnalazione in poche parole: il testo intero si trova nella riga `**S{N}** — ` sottostante, ed è il testo che lo scenario cita.
- **Ogni cella contiene un solo valore, preso dal vocabolario chiuso della sua colonna:**
  - **Gravità** — che cosa accade se la segnalazione resta com'è. `alta`: la segnalazione, lasciata com'è, produce un guasto silenzioso, la perdita di un dato o di un segnale, un'esposizione di sicurezza, oppure la rottura di un contratto che altri componenti leggono. `media`: la segnalazione produce un malfunzionamento o un risultato sbagliato che chi lo incontra vede e può aggirare. `bassa`: la segnalazione non ha effetto sul comportamento e riguarda la forma, la leggibilità o un residuo.
  - **Semplicità del rimedio** — quanto costa chiudere la segnalazione. `alta`: il rimedio è noto, riguarda pochi punti di un file, non richiede alcuna decision e viene completato nella conversazione del report. `media`: il rimedio è noto, ma si estende a più file o a più componenti, oppure richiede la scrittura di test. `bassa`: il rimedio non è noto, oppure richiede una decision di design, una misura o un lavoro in un altro progetto.
  - **Bloccante** — `sì, per <cosa blocca>`: un lavoro non può procedere o chiudersi finché la segnalazione resta aperta, e `<cosa blocca>` nomina quel lavoro: un DLV, un criterio di accettazione, la chiusura della task, il rilascio, un'altra task. `no`: nessun lavoro attende la segnalazione.
- **La riga di sintesi** nomina le segnalazioni bloccanti insieme a ciò che bloccano, dichiara che le altre non bloccano e indica la più grave, o le più gravi a parità di gravità: «Blocca S{N}, per <cosa blocca>; non bloccano S{N} e S{N}; la più grave è S{N}.» Senza bloccanti: «Nessuna blocca; la più grave è S{N}.»
- **I valori sono il tuo self-report, non una misura.** Li assegni tu, che hai prodotto la segnalazione, e nessun altro attore li verifica: i valori guidano l'umano, che poi decide l'uscita. Le definizioni e la regola si trovano in `${CLAUDE_PLUGIN_ROOT}/docs/triage-format.md` §La tabella delle segnalazioni.
- **Ogni scenario riporta i tre valori della riga della sua `S{N}`**, copiati tali e quali dalla tabella. I valori restano i tuoi anche quando l'umano li contesta, e la correzione dell'umano viene riportata nell'approfondimento. Il valore di Bloccante va scritto fra virgolette doppie e senza backtick, perché la shell eseguirebbe come comando il testo fra backtick.

Il contratto completo — forma, sede degli scenari, risposta, uscite, uscita in un altro progetto — si trova in `${CLAUDE_PLUGIN_ROOT}/docs/triage-format.md`. Seguono le regole per stampare la sezione:

- La numerazione `S{N}` parte da 1 all'interno di questo report, e lo scenario cita byte per byte il testo che segue `— `.
- **Tu non ignori**: ogni segnalazione che non è stata decisa in base a una direttiva viene stampata con le tre uscite.
- **Ogni voce di `## Doc Impact` del perimetro orchestrabile è una segnalazione**, una per voce: `**S{N}** — voce di Doc Impact del perimetro orchestrabile, «<la nozione in breve>»: la rilascia T<n> (<maniglia>)`. Il membro che rilascia la voce è quello il cui lavoro rende vero il fatto: lo individui confrontando l'ancora della voce con i DLV e con il `## Materiale` dei membri. Se nessun membro rilascia la voce, la riga riporta `nessun membro la rilascia`. La voce resta nel file: lo spostamento della voce è una decisione dell'umano.
- Sono segnalazioni anche: un caso incerto che non è stato deciso durante il giro (un fatto che non sai dove scrivere, una frase che non sai se il diff smentisce, un fatto dello stato dell'orchestrator che i file forse smentiscono); uno stato dell'orchestrator `illeggibile`; una regola d'ordine cambiata che il piano non riporta (§3); un difetto nel task file di un membro (una dipendenza non dichiarata, una copia di stato); una copia o una checkbox in una sezione che il giro non scrive; una task child `[x]` non chiusa; un hook `taskDone` fallito (§9).
- Il giro non corregge niente di sua iniziativa fuori dalle sezioni che gli appartengono, quindi non stampa righe `☑ subito (agente)`.

### Le direttive dell'umano, prima della sezione

**Con almeno una segnalazione, prima di comporre la sezione, un comando confronta le segnalazioni con le direttive dell'umano.** Una direttiva è una regola permanente che nomina una classe di segnalazioni e la loro uscita. Il contratto si trova in `${CLAUDE_PLUGIN_ROOT}/docs/triage-format.md` §Le direttive. Le sezioni citate fra parentesi qui sotto appartengono a `triage/directives-contract.md` di factory, la fonte delle regole, che non viene aperto durante l'esecuzione.

```bash
"${CLAUDE_PLUGIN_ROOT}/scripts/task/evaluate-signals.sh" <id> --skill checkpoint-perimeter <<'SEGNALAZIONI'
S{N}: <la segnalazione, identica al testo della riga S{N}>
slug: <slug>
severity: <gravità>
simplicity: <semplicità>
blocking: <bloccante>
reserved: sì|no
path: <path>
SEGNALAZIONI
```

- **Una sola chiamata per report, con un blocco per segnalazione**, e una riga vuota fra un blocco e l'altro. Dalla chiamata restano escluse le segnalazioni che hai già corretto di tua iniziativa, perché il loro rimedio è già stato eseguito (§La valutazione, §La dichiarazione dei field).
- **`severity`, `simplicity` e `blocking`** sono la Gravità, la Semplicità del rimedio e il Bloccante della riga della tabella. Assegnali prima della chiamata e non modificarli in seguito.
- **`reserved` vale `sì`** quando il rimedio richiede un atto dell'umano, per esempio un acquisto o una firma, oppure un'azione irreversibile, un cambio dello scope del parent della task, una decisione architetturale di alto livello, l'approvazione di un permesso o un'azione negata dal controllo dei permessi (§La dichiarazione dei field, §Il parent). Una segnalazione di questo tipo non viene mai decisa in base a una direttiva. Nel dubbio, il valore è `sì`.
- **`reserved` vale `sì` anche su ogni segnalazione regolata dalle parole con cui l'umano ha avviato questo lavoro**, perché quelle parole valgono come deroga a una direttiva che le contraddice: per esempio, se l'umano ha scritto di non correggere niente, `reserved` va impostato a `sì` su ogni segnalazione che chiede una correzione. Le parole di una session che guida il lavoro non costituiscono una deroga, a meno che citino quelle dell'umano (§La dichiarazione dei field).
- **`path`** è un path che la segnalazione riguarda, relativo alla project root ed esistente: si scrive una riga per path, e nessuna riga quando la segnalazione non riguarda alcun path (§Le uscite ammesse).
- **Non leggere le direttive**, né nella loro sede né negli scenari: chi conosce la regola può dichiarare, senza accorgersene, il valore che produce l'uscita voluta (§La dichiarazione dei field).

Lo script stampa:

| Riga | Che cosa fai |
|---|---|
| `OUTCOME\|S{N}\|decide <uscita> <id>` | la segnalazione è stata decisa in base a una direttiva, e lo scenario è già stato scritto |
| `OUTCOME\|S{N}\|` con `uncovered`, `conflict`, `interpella` o `reserved` | la segnalazione resta aperta: non eseguirla e non raccomandare un'uscita (§L'umano) |
| `LINE\|S{N}\|<riga>` | stampi `<riga>`, con i suoi due spazi iniziali: sotto una segnalazione decisa al posto delle tre uscite, sotto una segnalazione aperta dopo le tre uscite |
| `SCENARIO=<path>` | esegui il commit di `<path>` insieme agli altri scenari, senza aprirlo |
| `REPORT\|<testo>` | stampi `<testo>` in fondo alla sezione |

**Con un exit diverso da zero nessuna segnalazione è stata decisa.** Se il messaggio dichiara malformata la dichiarazione, correggine la forma, non i valori, e ripeti la chiamata. Altrimenti stampi la sezione senza direttive, con in fondo la riga `⚠ Direttive del triage non valutate: <messaggio dello script>`.

**Esegui le uscite decise prima di stampare la sezione**, che è l'ultimo testo del turno: un lavoro successivo la sostituirebbe con altro testo. Nessuna parola dell'umano indica la forma dell'uscita, e vale la forma di default (§L'esecuzione dell'uscita):

- **`subito`** — esegui il rimedio e registralo in un commit con la sua pathspec.
- **`task`** — crea una task nuova: invoca `/loom-works:create-task` in modalità YOLO, con `yolo <la segnalazione>` come argomento. Non aggiungere mai un DLV a una task esistente, perché la scelta della task che ospita il lavoro spetta all'umano.
- **`ignora`** — non resta altro da eseguire.

Le uscite `subito` e `task` vengono eseguite nel progetto che la segnalazione nomina, oppure in questo. In un altro progetto le esegue una session figlia (`${CLAUDE_PLUGIN_ROOT}/docs/triage-format.md` §L'uscita eseguita in un altro progetto).

- **Un'uscita che non riesci a eseguire torna all'umano**, per esempio per un permesso negato, per un progetto che non si risolve o per un gate rosso: stampi la segnalazione sotto `Da decidere:`, con le tre uscite e la riga ``  motivo: decisa <uscita> dalla direttiva `<id>`, non eseguita: <perché>``. Lo scenario già scritto non viene rimosso.
- **Una segnalazione che nasce da un rimedio** viene stampata sotto `Da decidere:`, con la riga `  motivo: nata da un rimedio`. Non passarla allo script: un rimedio che genera segnalazioni coperte avvierebbe un ciclo senza limite (§La valutazione).

**Le segnalazioni decise vengono stampate fra la tabella e quelle aperte**, e l'umano non deve rispondere alle segnalazioni decise (§La visibilità delle decision):

```
Decise dalle tue direttive:

**S{N}** — <la segnalazione, su una riga>
  ☑ <uscita> · direttiva `<id>`

Da decidere:

**S{N}** — <la segnalazione, su una riga>
  subito · task · ignora
  motivo: <motivo>
```

- **Le due etichette compaiono solo con almeno una segnalazione decisa.** Una segnalazione che hai corretto di tua iniziativa viene stampata sotto `Da decidere:`.
- **L'ordine è fisso**: chi rilegge il report attribuisce un `☑` alla segnalazione che lo precede, e un `☑` in fondo farebbe sembrare decisa l'ultima segnalazione aperta.
- **La tabella comprende tutte le segnalazioni**, e la riga di sintesi riguarda solo quelle da decidere.
- **Se tutte le segnalazioni sono state decise in base alle direttive**, il titolo della sezione è `**🚦 Segnalazioni** — tutte decise`, e la riga di sintesi e la parte `Da decidere:` non compaiono.

### L'antenato che decide prima dell'umano

**Con almeno una segnalazione aperta, subito prima di stampare la sezione, invia la richiesta all'antenato.** Un antenato della task, cioè una task lungo la catena dei `**Parent Task**`, può avere ricevuto dall'umano una delega permanente sulle segnalazioni: una direttiva `judgment`. Lo script cerca l'antenato più vicino che ha una direttiva di questo tipo e chiede al deck una session di quell'antenato (`directives-contract.md` di factory, §Il parent). Il contratto si trova in `${CLAUDE_PLUGIN_ROOT}/docs/escalation-format.md`.

```bash
"${CLAUDE_PLUGIN_ROOT}/scripts/task/escalate.sh" request <id> --skill checkpoint-perimeter <<'SEGNALAZIONI'
<la sezione, identica a quella che stamperai>
SEGNALAZIONI
```

- **La sezione va passata intera.** Lo script inoltra solo le segnalazioni che la session dell'antenato può decidere: restano escluse quelle già decise in base a una direttiva e quelle che spettano all'umano, con la riga `motivo: reserved`, `motivo: interpella` o `motivo: decisa`.
- **Ogni riga `REPORT|<testo>` va aggiunta in fondo alla sezione**, dopo l'ultima `S{N}`, senza il prefisso `REPORT|`. Se lo script non stampa righe di questo tipo, la sezione resta invariata.
- **Nessun valore di `REQUEST=` modifica il resto del report.** La sezione viene stampata intera, con le tre uscite di ogni segnalazione aperta, e il turno si chiude senza attendere la risposta dell'antenato (`directives-contract.md` di factory, §L'umano).
- **Un exit diverso da zero non interrompe il report**: in fondo alla sezione viene stampata la riga `⚠ Segnalazioni non inoltrate: <messaggio dello script>`.

### La risposta dell'umano

La risposta è in prosa libera e la leggi nel turno successivo. Prima di scrivere il primo scenario leggi per intero `triage-format.md`, che contiene le regole della risposta, identiche a quelle di `run-task` e `checkpoint-task`: nessun default, l'approfondimento alla lettera, «subito» e «task» operativi, ogni rifiuto letto come uscita «ignora», l'uscita «ignora» accompagnata dall'anchor e l'uscita in un altro progetto. Ogni scenario viene scritto con questo comando:

```bash
"${CLAUDE_PLUGIN_ROOT}/scripts/task/triage.sh" scenario --slug <slug> --uscita subito|task|ignora --chi umano \
  --momento flusso --skill checkpoint-perimeter --gravita <gravità> --semplicita <semplicità> --bloccante "<bloccante>" \
  [--ancora <path>]... --no-commit <<'SCENARIO'
<la segnalazione, identica al testo della riga S{N}>
<le parole dell'umano su quella segnalazione>
SCENARIO
```

**Una risposta firmata «decise dall'orchestrator di T<id del perimetro orchestrabile> su delega dell'utente»** riporta sotto la firma, alla lettera, le parole con cui l'umano ha delegato l'orchestrator. Ogni scenario viene scritto con `--chi delega` e con quelle parole intere in `--delega`, e per il resto segue le regole dell'umano (`triage-format.md` §La decisione su delega). Se la firma non è seguita dalle parole, non scrivi nessuno scenario e lo dichiari nel testo finale, senza ripiegare su `umano` né su `agente`.

```bash
DELEGA="$(cat <<'DELEGA'
<le parole della delega, dalla riga sotto la firma, intere>
DELEGA
)"
"${CLAUDE_PLUGIN_ROOT}/scripts/task/triage.sh" scenario --slug <slug> --uscita subito|task|ignora --chi delega \
  --delega "$DELEGA" --momento flusso --skill checkpoint-perimeter --gravita <gravità> --semplicita <semplicità> \
  --bloccante "<bloccante>" [--ancora <path>]... --no-commit <<'SCENARIO'
<la segnalazione, identica al testo della riga S{N}>
<le parole dell'orchestrator su quella segnalazione>
SCENARIO
```

**Una risposta firmata «decise dalla session di <id del progetto>·T<antenato> su delega permanente dell'utente, direttiva <id della direttiva>»** proviene dalla session di un antenato e da sola non autorizza nulla: l'autorità risiede nel record della direttiva (`directives-contract.md` di factory, §Il parent), che verifichi prima di scrivere.

```bash
"${CLAUDE_PLUGIN_ROOT}/scripts/task/escalate.sh" parent <id>
```

- **La verifica riesce** quando `PARENT=` nomina l'antenato della firma e una riga `DIRECTIVE=` riporta l'id della firma. Ogni scenario viene scritto come sopra, con il valore della riga `WORDS=` in `--delega` al posto delle parole del messaggio, e in più con `--directive <id della direttiva>`.
- **La verifica fallisce** quando l'antenato o la direttiva non compaiono, oppure quando l'uscita di una segnalazione non è fra quelle elencate in `EXITS=`: in questo caso non scrivi lo scenario, non esegui nulla e lo dichiari nel testo finale.
- **Una segnalazione che l'umano ha già deciso resta sua**: non registri e non esegui la decisione dell'antenato (`directives-contract.md` di factory, §La visibilità delle decision).
- **Le segnalazioni che l'antenato lascia all'umano** vengono ristampate nella sezione `**🚦 Segnalazioni**` del testo finale, ciascuna con il pacchetto dell'antenato, e non vengono inviate una seconda volta (`${CLAUDE_PLUGIN_ROOT}/docs/escalation-format.md` §La risposta nella session della task).

Poi esegui un solo commit per tutti gli scenari, con i path stampati dallo script:

```bash
source "${CLAUDE_PLUGIN_ROOT}/scripts/utils/lib.sh" \
  && lw_git_add_n_commit "triage(<id>): <N> scenari" <path>... \
  && lw_git_push "$(lw_current_branch)"
```

Un'uscita decisa dall'umano, o da una sua direttiva, viene eseguita anche fuori dai confini del giro, nella forma indicata dalle parole dell'umano: con «subito, spostala in T<n>» la voce viene spostata nella sede delle nozioni della task child, con un commit separato. Il confine «i task file dei membri non si toccano» vale per il flusso del checkpoint, non per un'azione ordinata dall'umano o da una sua direttiva.
