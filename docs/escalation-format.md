# L'escalation delle segnalazioni — la session di un antenato decide al posto dell'utente

Contratto per chi **chiede, lancia, decide e riceve** un'escalation: il report di una task chiude con delle segnalazioni, e una session di un antenato della task le decide su una delega permanente dell'utente. Le regole della delega, cioè la direttiva, la sede delle direttive e il percorso di una segnalazione, appartengono a factory (`triage/directives-contract.md`); questo documento contiene il lato di loom-works, e ripete una regola, con la sua sezione, solo dove serve a chi la applica. In esecuzione loom-works legge di factory solo i record della sede.

Quattro attori, ognuno con un compito:

| Attore | Che cosa fa | Dove |
|---|---|---|
| la session della task | chiede la session dell'antenato alla fine del report, e registra le decisioni quando arrivano | `run-task`, `checkpoint-task`, `checkpoint-perimeter` |
| `escalation.py` | trova l'antenato che decide e inoltra la richiesta al deck | plugin, da `scripts/task/escalate.sh` |
| `loom-deck-escalate` | tiene la coda dell'antenato e lancia le sue session, una alla volta | pacchetto npm `@lamemind/loom-deck` |
| la session dell'antenato | decide le segnalazioni coperte dalla direttiva e lascia le altre all'utente | skill `decide-signals` |

La session della task non lancia nessuna session: la richiede. Il lancio spetta al comando del deck, che funziona anche a deck spento, perché pochi progetti hanno un deck acceso e le segnalazioni degli altri tornerebbero all'utente.

## L'antenato che decide

**Decide l'antenato più vicino alla task che ha nella sede una direttiva `judgment` attiva, col `Territory` radicato in sé** (`subtree:<id del progetto>/T<n>`). Di solito è il parent diretto; un antenato più alto decide quando il parent diretto non ha una direttiva. La task stessa è esclusa, perché la session che ha prodotto le segnalazioni non le decide (`directives-contract.md` §Il parent).

- **La catena** (§La catena degli antenati) segue il campo `**Parent Task**` di ogni task file, anche negli altri repo, con la forma `<id>·T<n>` e il registro dei progetti (`perimeter-format.md` §Task di un altro repo). La catena si ferma alla task senza parent, oppure alla task il cui parent non si può leggere: in quel caso vale la parte letta, e il report nomina l'arresto.
- **La sede** (§Il path della sede) si trova con `TRIAGE_DIRECTIVES_ROOT`, poi con il symlink `~/.triage-directives`. Una sede non dichiarata equivale a nessuna direttiva, e il report tace. Una sede dichiarata che non si legge e un record malformato compaiono nel report.
- **Una direttiva che nomina lo scarto** è un record malformato, perché le uscite sono `subito`, `task` e `ignora` (§Le uscite ammesse).

`scripts/task/escalate.sh parent <TaskID>` stampa l'antenato e le sue direttive, senza scrivere niente. Le righe sono descritte in testa a `scripts/orchestrator/escalation.py`.

## La richiesta

La session della task invia la richiesta subito prima di stampare la sezione `🚦 Segnalazioni`, quando la sezione contiene almeno una segnalazione aperta. La sezione arriva allo script da stdin, perché nel transcript non c'è ancora:

```bash
escalate.sh request <TaskID> --skill run-task|checkpoint-task|checkpoint-perimeter [--session <sessionId> --guide] < sezione
```

| `REQUEST=` | Che cosa è successo | Le segnalazioni |
|---|---|---|
| `inviata` | la richiesta è nella coda dell'antenato | le decide l'antenato; l'utente può rispondere prima |
| `nessuna` | nessun antenato ha una direttiva, oppure nessuna segnalazione spetta a un antenato | restano all'utente |
| `guidata` | un orchestrator o una conversazione con `drive-task` guida il passo | le riceve chi guida (§Il passo guidato) |
| `rifiutata` | l'antenato c'è, ma la sua session non si può lanciare nel suo repo | restano all'utente, e mai a un antenato più lontano (`directives-contract.md` di factory, §Il parent) |

**L'antenato riceve le sole segnalazioni che può decidere**, e le seleziona lo script dalla sezione intera. Restano fuori quelle che una direttiva `mechanical` ha già deciso, perché la session della task le eseguirebbe due volte, e quelle che arrivano all'utente senza passare dall'antenato, riconoscibili dalla riga `motivo: reserved`, `motivo: interpella` o `motivo: decisa` (`triage-format.md` §Le direttive).

Ogni riga `REPORT|<testo>` va stampata in fondo alla sezione. Il report si chiude senza attendere: nessun livello del triage ferma il lavoro che ha prodotto la segnalazione (`directives-contract.md` di factory, §Il percorso di una segnalazione).

La session dell'antenato **non si può lanciare** quando manca il comando del deck, quando il limite di 10 session al giorno è raggiunto (§La coda), quando l'antenato non ha una riga nel `tasks.md` del suo progetto, e quando il `permissionMode` del progetto non è `auto` né `bypassPermissions`: in un turno headless nessuno approva un permesso.

### Il passo guidato

In un passo lanciato da un orchestrator o da `drive-task` decide chi guida, se l'utente gli ha dato una delega sulle segnalazioni (`directives-contract.md` di factory, §Il parent). Le direttive `mechanical` vengono applicate prima, dalla session del passo, e le segnalazioni `reserved` e `interpella` arrivano all'utente anche quando chi guida ha una delega (§La valutazione). Senza delega le segnalazioni passano dall'antenato e poi dall'utente. Solo chi guida sa se la delega c'è, quindi la session del passo non chiede da sé: `escalate.sh` riconosce il passo guidato dalla variabile `LOOM_ORCHESTRATOR`, oppure dallo stato `.claude/loom/drive/T<id>.md` aperto su quella session e tenuto da una conversazione viva. Chi guida invia la richiesta con `--guide` e con il `sessionId` del passo, a cui torna la risposta.

## La coda

`loom-deck-escalate request` scrive la richiesta nel repo dell'antenato, in `.claude/loom/escalation/<richiesta>.json`, e torna subito. La coda sta nel repo dell'antenato perché task di progetti diversi possono avere lo stesso antenato. Un processo detached, uno per antenato, serve le richieste nell'ordine di arrivo e finisce quando la coda è vuota.

- **Una session alla volta per antenato**, perché due session sullo stesso task file entrano in conflitto. Il limite conta solo le session di escalation: una tab già aperta sull'antenato non viene interrotta e non ferma la coda.
- **Una session nuova per richiesta** (`directives-contract.md` di factory, §Il parent), headless, con il modello opus e con `LOOM_TASK` uguale all'antenato. Nel deck compare sotto la task dell'antenato.
- **Al massimo 10 session al giorno**, contate per tutta la macchina: antenati di progetti diversi spendono dallo stesso conto. Il limite ferma un ciclo in cui ogni correzione genera segnalazioni nuove. Oltre il limite la richiesta viene rifiutata, e le segnalazioni restano all'utente. Il conto è un file per giorno in `~/.local/state/loom-works/escalations/`.
- **Una session fallita non viene ritentata.** La richiesta diventa `fallita` quando la session non parte, finisce in errore, riceve un permesso negato, si chiude senza consegnare la risposta o supera i 30 minuti, e quando è rimasta in coda più di un giorno. Le segnalazioni tornano all'utente: una notifica desktop riporta il motivo, e `status` lo stampa.

| Comando | Che cosa fa | Uscite |
|---|---|---|
| `request <antenato> …` | mette in coda la richiesta | `0` in coda · `1` rifiutata |
| `status <richiesta> [--wait <s>]` | a che punto è la richiesta; riavvia il processo della coda se è morto | `0` chiusa · `1` fallita · `3` in coda o in corso |
| `show <richiesta>` | la task, la session e le segnalazioni, per chi decide | `0` |

Ogni comando vuole `--root <repo dell'antenato>` quando parte da un altro repo, ed esce `2` su un errore d'uso o su una richiesta ignota.

## La session dell'antenato

La session esegue la skill `decide-signals` sulla richiesta. La sua autorità è la direttiva, non la delega che l'utente ha dato in chat a un'altra conversazione: vale per ogni session dell'antenato, e quindi anche per una lanciata da un processo (`directives-contract.md` di factory, §Il parent). La session rilegge la direttiva dalla sede prima di decidere, perché fra la richiesta e la decisione l'utente può averla revocata.

**La session decide ciò che il `Trigger` della direttiva descrive, e sceglie fra le uscite della sua `Action`** (`directives-contract.md` di factory, §L'action). Restano sempre all'utente, e nessuna direttiva riduce l'elenco (§Il parent): un'azione irreversibile, un cambio dello scope dell'antenato, una decisione architetturale di alto livello, l'approvazione di un permesso e un'azione negata dal controllo dei permessi.

La session non scrive file e non esegue rimedi. Gli scenari li scrive e le uscite le esegue la session della task, perché una risposta data in un'altra session non viene registrata da nessuno (`triage-format.md` §Il report e la risposta).

## Il messaggio

Un solo messaggio contiene le uscite decise e le segnalazioni lasciate all'utente:

```
Risposte alle segnalazioni di T<id> — decise dalla session di <id del progetto>·T<antenato> su delega permanente dell'utente, direttiva <id della direttiva>.
<le parole della direttiva, il suo field `Words`, intere>

S1 → subito: <le parole della session>
S3 → ignora, anchor <path>: <le parole della session>

Restano all'utente:

S2 — <perché>
- alternativa A: <…>
- alternativa B: <…>
- raccomandazione: <…>
- default: nessuna uscita viene registrata, e la segnalazione resta aperta
```

Con più direttive il messaggio contiene un blocco per direttiva, ognuno con la sua firma. Quando la session non decide nessuna segnalazione la prima riga è `Segnalazioni di T<id> — nessuna decisa dalla session di <id del progetto>·T<antenato>, direttiva <id della direttiva>.`, e segue il pacchetto.

## La consegna

`loom-deck-escalate deliver <richiesta>` sceglie il canale da dove si trova la session della task:

| La session della task | Il canale |
|---|---|
| senza un processo vivo, nata headless o in una tab chiusa | un turno headless nuovo della stessa conversazione, con l'orchestrator del suo ultimo turno |
| aperta in una tab | un messaggio di `SendMessage`, che solo un'altra conversazione può mandare: `deliver` esce `4` col nome della tab, e la session dell'antenato registra l'invio con `delivered` |
| al lavoro in un turno headless | `deliver` aspetta la fine del turno, fino a `--wait` secondi, poi esce `3` |

Uscite di `deliver`: `0` consegnata · `1` rifiuto · `3` · `4`. Un rifiuto arriva quando la richiesta non è in corso, quando la risposta è già partita, quando il messaggio nomina uno slash command di loom-works, e quando il progetto della task non ammette un turno headless (`permissionMode`).

Una tab con un permission mode diverso da quello della session dell'antenato trattiene il messaggio finché l'utente non lo approva: in quel caso la decisione aspetta l'utente nella tab.

## La risposta nella session della task

La session della task riconosce la firma, verifica la direttiva nella sede e registra le decisioni (`triage-format.md` §La decisione su delega). La regola operativa si trova nel body di `run-task`, di `checkpoint-task` e di `checkpoint-perimeter`, perché il body è nel transcript quando la risposta arriva.

- **Le decisioni** diventano scenari con `Chi: delega`, le parole della direttiva in `Delega` e il suo id in `Directive` (`directives-contract.md` di factory, §La firma). «subito» e «task» vengono eseguiti come se li avesse scritti l'utente.
- **Le segnalazioni lasciate all'utente** non producono nessuno scenario: la session le ristampa nella sezione `🚦 Segnalazioni` del testo finale, ognuna col suo pacchetto, e non invia una seconda richiesta (`directives-contract.md` di factory, §L'umano).
- **L'utente ha la precedenza.** Il report si è chiuso senza attendere, quindi l'utente può rispondere mentre l'antenato decide: sulle segnalazioni che ha già deciso, la decisione dell'antenato non viene registrata né eseguita (`directives-contract.md` di factory, §La visibilità delle decision).
