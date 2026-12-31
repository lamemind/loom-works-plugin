# L'analisi del perimetro orchestrabile e il piano — il metodo

Metodo per chi **scrive** `orchestration-schedule.md`, il piano di un perimetro orchestrabile: `prepare-perimeter` lo scrive prima del giro, da zero o rifacendo un piano che c'è già, e l'orchestrator lo riscrive durante il giro quando entra un membro o scopre una collisione. Forma del file, campi del blocco JSON e controlli di `verify`: `orchestration-schedule-format.md`.

Questo documento chiama «conferma» il momento in cui l'utente legge le note e il piano. Nella modalità «senza conferma» di `prepare-perimeter` la conferma manca, e le stesse note compaiono nel testo finale della skill.

Il lavoro ha due tempi. Prima le **relazioni** fra i membri — chi dipende da chi, chi tocca gli stessi file —, che vanno nella prosa con la loro fonte. Poi le **decisioni** che ne discendono, che vanno nel blocco JSON: lo script del flusso legge solo il blocco, e una relazione che non diventa un campo per lo script non esiste.

Le relazioni hanno due metà, e servono entrambe:

- la **metà meccanica** viene da `perimeter.py tree`, che legge i campi dichiarati dei membri: le dipendenze di `## Dependencies` e del grafo di `tasks.md`, e i path in comune nei `## Materiale`. Di `## Dependencies` conta il primo riferimento di ogni voce a colonna zero, e una voce che comincia con «Nessuna» non dichiara niente anche se poi nomina una task («Nessuna. Non parte insieme a T211»): un vincolo «non insieme» è una collisione, e lo trova la metà del modello. Una voce che comincia con un rimando a una task di un altro repo (`factory·T41`, o `factory · T41`) non dichiara niente nel progetto (`perimeter-format.md` §Rimandi fra repo);
- la **metà del modello** trova le collisioni che nessun campo dichiara, per esempio due task spot che toccano lo stesso codice senza scriverlo nel `## Materiale`. Su quelle `tree` tace, e senza una risorsa nel piano lo script lancerebbe le due task in parallelo.

## L'ingresso

- **la testa** — l'id del perimetro orchestrabile, lista custom o epica. Il suo task file deve esistere su disco, col campo `**Folder**`: `tree` senza file esce 1 (`ERROR: task file di T<n> non trovato`), e `verify` senza folder non trova il piano. Non serve che sia committato.
- **i membri** — quelli del lettore unico, `resolve-task.sh <testa> --members`: per una lista custom la sua `## Membri` già scritta sul disco, per un'epica le figlie. `verify` confronta il piano con quella lettura, quindi la lista va scritta nel task file prima del controllo.
- **le parole dell'utente** per questo giro: un ordine, un membro che segue lui, un perimetro eseguibile (§Le preferenze dell'utente).
- **il piano vecchio**, quando c'è; oppure, in un perimetro orchestrabile preparato prima del piano, le sezioni `## Analisi del perimetro` e `## Preferenze d'ordine` del suo task file (§La rianalisi).

## La metà meccanica — da `perimeter.py tree`

```bash
"PY" -B -I "${CLAUDE_PLUGIN_ROOT}/scripts/orchestrator/perimeter.py" tree <testa> --children <membri…>
```

`PY` è il primo fra `python3` e `python` che risponde con Python 3. Le righe che servono:

| Riga | Cosa dà all'analisi |
|---|---|
| `TASK\|<id>\|…\|next=…\|blocked=…\|…` | `next=chiusa` → membro chiuso; `next=irrisolto` → membro di un repo che il registro dei progetti non risolve. `blocked=` → le dipendenze aperte del membro, dentro e fuori dal perimetro orchestrabile, anche in altri repo. Un membro di un altro repo porta il suo id qualificato, `antfarm·T15` |
| `DEPS\|<id>\|T52 🟢 (deps) · factory·T41 🟡 (deps) · T40 ✔ (grafo)` | il verso di ogni dipendenza, e da dove viene; una task di un altro repo porta l'`id` del suo progetto e la Prog del `tasks.md` del suo repo |
| `WARN\|<id>\|<dipendenza>\|<causa>` | una dipendenza che non si risolve: `id assente nel progetto` (né task file né riga), `task file senza riga in tasks.md`, `repo non risolto` (un `<id>·T<n>` che il registro dei progetti non conosce, come un alias) o `forma con lo spazio` (`factory · T41`). La dipendenza resta in `blocked=`, e il membro non parte |
| `CONFLICT\|<a>\|<b>\|dipendenza` | una dipendenza fra due membri aperti |
| `CONFLICT\|<a>\|<b>\|materiale: <path>, …` | un path in comune fra due membri aperti, che almeno uno dei due scrive |
| `CYCLE\|T06\|T07\|T09` | un gruppo di membri aperti che si aspettano a vicenda, direttamente o attraverso gli altri, nell'ordine della lista dei membri; archi e fonti stanno nelle righe `DEPS` |

`tree` stampa una riga `CONFLICT` solo fra due membri ancora aperti: una task chiusa non riparte, e un suo conflitto non ferma nessuno. Per la stessa ragione un membro chiuso non entra in nessuna riga `CYCLE`, e rompe il ciclo che passava da lui.

**Ogni riga `CONFLICT` diventa una riga di prosa e un campo del blocco.** È la proprietà che `verify` controlla: ricalcola le stesse righe dai file e stampa un `DIFF` per ognuna che il blocco non copre.

- **`dipendenza`** → il verso viene da `DEPS`: A dipende da B se le `DEPS` di A nominano B. La prosa: `- T61 dipende da T52: <la voce di ## Dependencies di T61, accorciata> (## Dependencies di T61)`, o `(grafo di tasks.md)` per una freccia che viene solo dal grafo. Il blocco: `"dopo": ["T52"]` in T61. Se la voce nomina dei DLV precisi di B («serve il DLV2 di T52»), il `dopo` è `"T52:2"`, e B prende `"dlv": "2"`: il suo primo ciclo fa solo quei DLV, e A parte prima della fine di B.
- **Una riga `CYCLE`** è un gruppo di membri che si aspettano a vicenda, e nessun piano la scioglie: `verify` vuole i `dopo` di ogni dipendenza, e un `dopo` a ciclo dà `VERIFY=stop`. La prosa lo scrive, `- T06, T07 e T09 si aspettano a vicenda (righe DEPS)`, e alla conferma è un difetto dei task file da correggere prima del giro. Anche il blocco può creare un ciclo che i task file non hanno: un membro con `"dopo": ["*"]` che un altro membro aspetta, o due `dopo` incrociati, e `verify --bozza` lo ferma.
- **`materiale: <path>`** → la prosa: ``- T52 e T64 scrivono `scripts/utils/lib.sh` (## Materiale dei due)``; se uno dei due dichiara il path come 📖 fonte, la riga lo dice. Il blocco: una risorsa in comune, col nome del path, nei due membri. Un `dopo` fra i due già scritto, per una dipendenza o una preferenza, basta da solo: due membri in fila non girano mai insieme.
- **Una dipendenza verso una task chiusa** non scrive niente.
- **Una riga `WARN`** scrive una riga di prosa, `- T61 aspetta T999, id assente nel progetto (## Dependencies di T61)`, e niente nel blocco: lo script tiene fermo il membro, e alla conferma è una voce da correggere nel task file del membro — un refuso, una task eliminata dalla prune, una task di un altro repo scritta senza il nome del repo, un alias al posto dell'`id` del progetto, una forma con lo spazio da riscrivere come `factory·T41` o come `T41` — o una riga da aggiungere in `tasks.md`, o un progetto da registrare con `loom-works init`. Una voce che cita una task senza esserne la base va spostata fuori da `## Dependencies`.
- **Una dipendenza aperta verso una task fuori dal perimetro orchestrabile** — un id in `blocked=` che non è fra i membri — scrive una riga di prosa, `- T61 aspetta T70, fuori dal perimetro orchestrabile (## Dependencies di T61)`, e niente nel blocco: lo script la legge da `tree` e ferma il membro finché T70 non chiude. Se la voce nomina dei DLV di T70, il `dopo` può portare `"T70:2"`, e il membro parte quando quei DLV sono spuntati. Alla conferma si offre di aggiungere T70 ai membri; in un'epica l'offerta non c'è, perché le figlie le decide il `Parent Task` della figlia, e si dice che per seguirla insieme serve una lista custom. Una task di un altro repo vale allo stesso modo: `- T61 aspetta factory·T41, fuori dal perimetro orchestrabile`, con la Prog letta nel `tasks.md` del suo repo, e una lista custom può accoglierla fra i membri.

## La metà del modello — le collisioni non dichiarate

**Cosa legge**: il task file di ogni membro aperto, **per intero** — Description, Deliverables, `## Materiale`, Decisions, Implementation Notes. Non legge i membri chiusi, che non ripartono, né i membri di un membro epica o lista custom: quello è un perimetro orchestrabile a sé, e il lettore non lo espande.

**Il procedimento:**

1. **L'impronta di ogni membro aperto**: i file e le cartelle che nomina in qualunque punto del task file, non solo nel `## Materiale`; i simboli che nomina (funzioni, script, skill, sezioni di un documento, campi di configurazione); i comportamenti che dichiara di riscrivere («il poll del deck», «il commit del checkpoint»).
2. **Il confronto per coppia.** Lo stesso file, o una cartella che contiene il file dell'altro → collisione su quel file. Un simbolo nominato da un membro e un path nominato dall'altro → si cerca il simbolo nel repo per sapere in quale file vive:

   ```bash
   git grep -l -F --recurse-submodules -- '<simbolo>'
   ```

   Se il file trovato è il path dell'altro membro, la collisione è su quel file. Due simboli diversi si cercano allo stesso modo, per vedere se cadono nello stesso file.
3. **Lo stesso comportamento** riscritto da tutti e due, detto in prosa → collisione sul comportamento.

La ricerca nel repo si fa **solo sui path e sui simboli che due membri nominano**. Il codice non si esplora per i membri che non nominano file: la ricerca resta proporzionata al perimetro orchestrabile, e il prezzo è un punto cieco dichiarato (sotto).

**Lo stesso file basta, anche su righe lontane.** Due sessioni nello stesso worktree che toccano lo stesso file si rubano le modifiche al commit: la pathspec del commit prende il file intero, e chi committa per primo porta con sé il lavoro a metà dell'altra.

**Cosa entra nel piano**: una collisione solo quando l'oggetto è concreto — un file, un simbolo, un comportamento che tutti e due nominano. «Potrebbero interferire» non è una collisione. Se la metà meccanica dice già la stessa cosa per quella coppia — lo stesso path, o una dipendenza dichiarata — non si ripete.

- **Una collisione** → la prosa: `- T61 e T70 riscrivono il poll del deck: nessun campo lo dichiara`. Il blocco: una risorsa in comune, col nome dell'oggetto (`"poll del deck"`, o il path del file).
- **Una dipendenza non dichiarata** — A legge ciò che B scrive, e A non dichiara B → la prosa: `- T61 legge il formato che scrive T52: dipendenza non dichiarata`. Il blocco: `"dopo": ["T52"]` in T61, subito, perché lo script legge l'ordine solo dal piano. La dipendenza vera appartiene a `## Dependencies` di T61, che chi scrive il piano non tocca: alla conferma si chiede a chi lavora su T61 di dichiararla.

## Le risorse del ciclo di lavoro

Oltre ai file, un ciclo di lavoro occupa ciò che il suo run fa fuori dal codice. Si leggono dai DLV e dalla Description dei membri aperti, e prendono un nome fisso, perché la risorsa vale solo se due membri la scrivono uguale:

| Risorsa | Quando un membro la prende | Perché due cicli non la condividono |
|---|---|---|
| `publish-plugin` | un DLV pubblica il plugin (`publish-plugin.sh`, un bump) | lo script si ferma se il repo del plugin contiene file modificati o commit locali che il rilascio non dichiara: il lavoro a metà dell'altro run bloccherebbe il rilascio |
| `release-deck` | un DLV rilascia il deck (publish npm, tag) | il rilascio del deck pubblica tutti i commit di `main`, compreso il lavoro a metà dell'altro run |
| `build-deck` | un DLV builda o collauda il deck (`npm test`, gate pty) | i gate pty avviano il deck dalla build: una build dell'altro run cambia il codice sotto un collaudo in corso |

Una riga di prosa in `## Ordine` dice perché ogni risorsa c'è: `- T52 e T64 pubblicano il plugin: risorsa publish-plugin`. Un nome fuori da questa tabella è ammesso — un comportamento, un servizio condiviso — se due membri lo scrivono uguale.

## Le preferenze dell'utente

Le preferenze d'ordine valgono **solo per questo giro** e le dice l'utente. Ognuna diventa una riga di prosa in `## Ordine`, con le sue parole nella sostanza, e un campo del blocco:

| L'utente dice | Il blocco |
|---|---|
| «prima T52, poi T64» | `"dopo": ["T52"]` in T64 |
| «T255 per ultima» | `"dopo": ["*"]` in T255 |
| «T245 la seguo io» | `"umano": true` in T245 |
| «di T21 in questo giro solo il DLV2» | `"dlv": "2"` in T21 |
| «T64 parte dal run, senza preflight» | `"passo": "run"` in T64 — solo su una S o una M: `run-task` rifiuta il run su una L senza preflight, e `verify` lo ferma |
| «T21 riparte dal checkpoint» | `"passo": "checkpoint"` in T21 |

**L'ordine dei membri nel blocco** è la preferenza a parità di condizioni: fra due membri pronti lo script lancia prima quello che sblocca più membri, poi il primo nel blocco. Senza parole dell'utente vale l'ordine del lettore.

**Una dipendenza vera non è una preferenza.** Se l'utente dice «T61 ha bisogno del formato di T52», la dipendenza va in `## Dependencies` di T61: entra nel `dopo` come una dipendenza non dichiarata (§La metà del modello), e la conferma lo dice.

## Il file scritto

````markdown
# Piano di T<testa> — <tema>

## Analisi del perimetro

- <una relazione per riga, con la fonte fra parentesi>

## Ordine

- <una preferenza o una risorsa per riga, col perché>

## Piano

```json
{"perimetro": "T<testa>", "membri": [ … ]}
```
````

- **La prosa dell'analisi**, in quest'ordine: le dipendenze dichiarate, i path in comune, le collisioni del modello, le dipendenze aperte fuori dal perimetro orchestrabile; dentro ogni gruppo, per posizione nella lista del primo membro nominato. Nessuna relazione → una riga sola: `Nessuna relazione fra i membri aperti.`
- **`## Ordine`** c'è solo se c'è una preferenza o una risorsa da spiegare.
- **Il blocco** porta una voce per ogni membro del lettore, nell'ordine scelto: i membri chiusi, i membri epica o lista custom e i `TASK_MEMBER_MISSING` compresi, con il solo `id`. `verify` li conta, e lo script non lancia niente su di loro.
- **Niente sha, niente data, niente Prog, niente cifre**: il piano descrive relazioni e decisioni, non lo stato dei membri.
- **Si riscrive intero** a ogni rianalisi.

Scritto il file, il controllo:

```bash
"PY" -B -I "${CLAUDE_PLUGIN_ROOT}/scripts/orchestrator/orchestration_schedule.py" verify <testa> --bozza
```

`VERIFY=ok` → il piano copre ogni relazione meccanica. Un `ERRORE` è un blocco scritto male; un `DIFF` è una relazione che non è diventata un campo: si corregge il piano e si rilancia, prima di mostrarlo a nessuno. Un `AVVISO` su un `passo` vuol dire che i file lo hanno già superato: il campo si toglie.

## La rianalisi

Quando un piano c'è già, il piano si rifà **intero**, col vecchio in ingresso:

- le relazioni meccaniche si ricalcolano da `tree`: quelle vecchie non contano;
- ogni collisione del modello vecchia viene **confermata** (stesso testo), **riscritta** (testo nuovo, con la ragione) o **tolta** (con la ragione: membro chiuso, membro tolto, il task file non nomina più quel file). Nessuna sparisce in silenzio;
- le preferenze dell'utente restano, salvo che l'utente le cambi o che nominino un membro tolto;
- un `dlv` resta se i suoi DLV sono ancora aperti; un `passo` resta se `verify --bozza` non lo dà superato;
- le coppie nuove, quelle di un membro aggiunto, passano dalla metà del modello da zero.

**Un perimetro orchestrabile preparato prima del piano** porta nel task file la tabella `## Analisi del perimetro` e, in una lista custom, `## Preferenze d'ordine`. Le righe con fonte `modello` della tabella sono le collisioni del modello vecchie da confermare, riscrivere o togliere; quelle `dichiarata` e `materiale` si ricalcolano; ogni voce delle preferenze diventa una preferenza. Le due sezioni escono dal task file nello stesso commit che scrive il piano: due copie resterebbero disallineate alla prima modifica.

Alla conferma la differenza si mostra riga per riga, sulla prosa e sul blocco:

```
= T52 e T64 scrivono `scripts/utils/lib.sh` (## Materiale dei due)
+ T61 e T70 riscrivono il poll del deck: nessun campo lo dichiara
- T52 e T58 scrivono `docs/tasks.md` — T58 tolta dai membri
~ T61 e T64 scrivono `src/hooks.ts` — T64 non nomina più `src/sessions.ts`
~ T64 dopo=T52 → dopo=T52,T61 · risorse=publish-plugin → publish-plugin,poll del deck
```

## I punti ciechi

Si dicono alla conferma, mai nel piano:

- i membri aperti che non nominano nessun file: una loro collisione resta invisibile anche dopo l'analisi;
- i membri epica o lista custom: le collisioni dei loro membri non sono analizzate qui.
