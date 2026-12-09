# L'escalation delle segnalazioni — la session di un antenato decide al posto dell'utente

Questo contratto riguarda chi **chiede, lancia, decide e riceve** un'escalation: il report di una task si chiude con alcune segnalazioni, e una session di un antenato della task le decide in base a una delega permanente dell'utente. Le regole della delega, cioè la direttiva, la sede delle direttive e il percorso di una segnalazione, sono definite da factory (`triage/directives-contract.md`); questo documento descrive la parte di loom-works e riporta una regola, con il riferimento alla sua sezione, solo dove serve a chi la applica. Durante l'esecuzione, loom-works legge da factory solo i record della sede.

Il contratto coinvolge quattro attori, ognuno con un compito:

| Attore | Che cosa fa | Dove |
|---|---|---|
| la session della task | richiede la session dell'antenato alla fine del report e registra le decisioni quando arrivano | `run-task`, `checkpoint-task`, `checkpoint-perimeter` |
| `escalation.py` | individua l'antenato la cui session decide le segnalazioni e inoltra la richiesta al deck | plugin, tramite `scripts/task/escalate.sh` |
| `loom-deck-escalate` | gestisce la coda dell'antenato e lancia le sue session una alla volta | pacchetto npm `@lamemind/loom-deck` |
| la session dell'antenato | decide le segnalazioni coperte dalla direttiva e lascia le altre all'utente | skill `decide-signals` |

La session della task non lancia alcuna session, ma ne richiede il lancio al comando del deck. Il comando funziona anche con il deck spento, perché pochi progetti hanno un deck acceso e le segnalazioni degli altri progetti tornerebbero all'utente.

## L'antenato che decide

**Decide la session dell'antenato più vicino alla task che ha nella sede una direttiva `judgment` attiva, con il `Territory` radicato nell'antenato stesso** (`subtree:<id del progetto>/T<n>`). Di solito le segnalazioni vengono decise dalla session del parent diretto, e dalla session di un antenato più alto quando il parent diretto non ha una direttiva. La task stessa è esclusa, perché la session che ha prodotto le segnalazioni non le decide (`directives-contract.md` §Il parent).

- **La catena** (§La catena degli antenati) viene ricostruita dal campo `**Parent Task**` di ogni task file, anche negli altri repo, tramite la forma `<id>·T<n>` e il registro dei progetti (`perimeter-format.md` §Task di un altro repo). La catena termina alla task senza parent oppure alla task il cui parent non è leggibile: in quel caso vale la parte letta, e il report segnala l'interruzione.
- **La sede** (§Il path della sede) viene cercata prima in `TRIAGE_DIRECTIVES_ROOT`, poi nel symlink `~/.triage-directives`. Una sede non dichiarata equivale all'assenza di direttive, e il report non la menziona. Una sede dichiarata ma non leggibile e un record malformato vengono segnalati nel report.
- **Una direttiva che nomina lo scarto** è un record malformato, perché le uscite ammesse sono `subito`, `task` e `ignora` (§Le uscite ammesse).

`scripts/task/escalate.sh parent <TaskID>` stampa l'antenato e le sue direttive senza scrivere nulla. Il formato delle righe è descritto in testa a `scripts/orchestrator/escalation.py`.

## La richiesta

La session della task invia la richiesta subito prima di stampare la sezione `🚦 Segnalazioni`, quando la sezione contiene almeno una segnalazione aperta. La sezione viene passata allo script su stdin, perché non è ancora presente nel transcript:

```bash
escalate.sh request <TaskID> --skill run-task|checkpoint-task|checkpoint-perimeter [--session <sessionId> --guide] < sezione
```

| `REQUEST=` | Che cosa è successo | Le segnalazioni |
|---|---|---|
| `inviata` | la richiesta è stata inserita nella coda dell'antenato | vengono decise dalla session dell'antenato; l'utente può rispondere prima |
| `nessuna` | nessun antenato ha una direttiva, oppure nessuna segnalazione spetta a un antenato | restano all'utente |
| `guidata` | un orchestrator o una conversazione con `drive-task` guida il passo | passano a chi guida (§Il passo guidato) |
| `rifiutata` | l'antenato esiste, ma la sua session non può essere lanciata nel suo repo | restano all'utente e non passano mai a un antenato più lontano (`directives-contract.md` di factory, §Il parent) |

**L'antenato riceve le sole segnalazioni che può decidere**, e lo script le seleziona dall'intera sezione. Sono escluse le segnalazioni già decise da una direttiva `mechanical`, perché la session della task le eseguirebbe due volte, e le segnalazioni che arrivano all'utente senza passare dall'antenato, riconoscibili dalla riga `motivo: reserved`, `motivo: interpella` o `motivo: decisa` (`triage-format.md` §Le direttive).

Ogni riga `REPORT|<testo>` deve essere stampata in fondo alla sezione. Il report si chiude senza attendere: nessun livello del triage blocca il lavoro che ha prodotto la segnalazione (`directives-contract.md` di factory, §Il percorso di una segnalazione).

La session dell'antenato **non può essere lanciata** quando il comando del deck non è disponibile, quando è stato raggiunto il limite di 10 session al giorno (§La coda), quando l'antenato non ha una riga nel `tasks.md` del suo progetto e quando il `permissionMode` del progetto non è né `auto` né `bypassPermissions`: in un turno headless nessuno approva un permesso.

### Il passo guidato

In un passo lanciato da un orchestrator o da `drive-task`, le segnalazioni vengono decise da chi guida, se l'utente gli ha concesso una delega sulle segnalazioni (`directives-contract.md` di factory, §Il parent). La session del passo applica prima le direttive `mechanical`, e le segnalazioni `reserved` e `interpella` arrivano all'utente anche quando chi guida ha una delega (§La valutazione). Senza delega, le segnalazioni passano prima all'antenato e poi all'utente. Solo chi guida sa se la delega esiste, quindi la session del passo non invia la richiesta da sé: `escalate.sh` riconosce il passo guidato dalla variabile `LOOM_ORCHESTRATOR` oppure dal file di stato `.claude/loom/drive/T<id>.md`, aperto su quella session e gestito da una conversazione attiva. Chi guida invia la richiesta con `--guide` e con il `sessionId` del passo, al quale viene consegnata la risposta.

## La coda

`loom-deck-escalate request` scrive la richiesta nel repo dell'antenato, in `.claude/loom/escalation/<richiesta>.json`, e termina subito. La coda risiede nel repo dell'antenato perché task di progetti diversi possono avere lo stesso antenato. Un processo detached, uno per antenato, elabora le richieste nell'ordine di arrivo e termina quando la coda è vuota.

- **Una session alla volta per antenato**, perché due session sullo stesso task file entrano in conflitto. Il limite riguarda solo le session di escalation: una tab già aperta sull'antenato non viene interrotta e non blocca la coda.
- **Una session nuova per richiesta** (`directives-contract.md` di factory, §Il parent): la session è headless, usa il modello opus e ha `LOOM_TASK` impostata sull'antenato. Nel deck la session compare sotto la task dell'antenato.
- **Al massimo 10 session al giorno**, contate sull'intera macchina: gli antenati di progetti diversi attingono allo stesso conteggio. Il limite interrompe un ciclo in cui ogni correzione genera segnalazioni nuove. Oltre il limite la richiesta viene rifiutata, e le segnalazioni restano all'utente. Il conteggio è salvato in un file per giorno in `~/.local/state/loom-works/escalations/`.
- **Una session fallita non viene ritentata.** La richiesta passa allo stato `fallita` quando la session non si avvia, termina con un errore, riceve un permesso negato, si chiude senza consegnare la risposta o supera i 30 minuti, e quando la richiesta è rimasta in coda per più di un giorno. Le segnalazioni tornano all'utente: una notifica desktop riporta il motivo, e il comando `status` lo stampa.

| Comando | Che cosa fa | Uscite |
|---|---|---|
| `request <antenato> …` | inserisce la richiesta in coda | `0` in coda · `1` rifiutata |
| `status <richiesta> [--wait <s>]` | riporta lo stato della richiesta e riavvia il processo della coda se non è più attivo | `0` chiusa · `1` fallita · `3` in coda o in corso |
| `show <richiesta>` | mostra la task, la session e le segnalazioni a chi decide | `0` |

Ogni comando richiede `--root <repo dell'antenato>` quando viene eseguito da un altro repo, ed esce con `2` in caso di errore d'uso o di richiesta sconosciuta.

## La session dell'antenato

La session esegue la skill `decide-signals` sulla richiesta. L'autorità della session deriva dalla direttiva e non dalla delega che l'utente ha concesso in chat a un'altra conversazione: la regola vale per ogni session dell'antenato, e quindi anche per una session lanciata da un processo (`directives-contract.md` di factory, §Il parent). La session rilegge la direttiva dalla sede prima di decidere, perché fra la richiesta e la decisione l'utente può averla revocata.

**La session decide ciò che il `Trigger` della direttiva descrive, e sceglie fra le uscite della sua `Action`** (`directives-contract.md` di factory, §L'action). Alcune decisioni restano sempre all'utente, e nessuna direttiva ne riduce l'elenco (§Il parent): un'azione irreversibile, un cambio dello scope dell'antenato, una decisione architetturale di alto livello, l'approvazione di un permesso e un'azione negata dal controllo dei permessi.

La session dell'antenato non scrive file e non esegue rimedi. La session della task scrive gli scenari ed esegue le uscite, perché nessuno registra una risposta data in un'altra session (`triage-format.md` §Il report e la risposta).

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

Quando le direttive sono più di una, il messaggio contiene un blocco per ogni direttiva, ciascuno con la propria firma. Quando la session non decide alcuna segnalazione, la prima riga è `Segnalazioni di T<id> — nessuna decisa dalla session di <id del progetto>·T<antenato>, direttiva <id della direttiva>.`, seguita dal pacchetto.

## La consegna

`loom-deck-escalate deliver <richiesta>` sceglie il canale in base a dove si trova la session della task:

| La session della task | Il canale |
|---|---|
| senza un processo attivo, avviata headless o in una tab chiusa | un turno headless nuovo della stessa conversazione, con l'orchestrator del suo ultimo turno |
| aperta in una tab | un messaggio di `SendMessage`, che solo un'altra conversazione può inviare: `deliver` esce con `4` riportando il nome della tab, e la session dell'antenato registra l'invio con `delivered` |
| impegnata in un turno headless | `deliver` attende la fine del turno per al massimo `--wait` secondi, poi esce con `3` |

Uscite di `deliver`: `0` consegnata · `1` rifiuto · `3` · `4`. `deliver` rifiuta la consegna quando la richiesta non è in corso, quando la risposta è già stata inviata, quando il messaggio contiene uno slash command di loom-works e quando il progetto della task non consente un turno headless (`permissionMode`).

Quando una tab ha un permission mode diverso da quello della session dell'antenato, il messaggio viene trattenuto finché l'utente non lo approva: in quel caso la decisione resta nella tab in attesa dell'utente.

## La risposta nella session della task

La session della task riconosce la firma, verifica la direttiva nella sede e registra le decisioni (`triage-format.md` §La decisione su delega). La regola operativa è scritta nel body di `run-task`, di `checkpoint-task` e di `checkpoint-perimeter`, perché il body è presente nel transcript quando arriva la risposta.

- **Le decisioni** vengono registrate come scenari con `Chi: delega`, con le parole della direttiva in `Delega` e con il suo id in `Directive` (`directives-contract.md` di factory, §La firma). Le uscite «subito» e «task» vengono eseguite come se le avesse scritte l'utente.
- **Le segnalazioni lasciate all'utente** non producono alcuno scenario: la session le ristampa nella sezione `🚦 Segnalazioni` del testo finale, ognuna con il suo pacchetto, e non invia una seconda richiesta (`directives-contract.md` di factory, §L'umano).
- **L'utente ha la precedenza.** Il report si è chiuso senza attendere, quindi l'utente può rispondere mentre la session dell'antenato decide: sulle segnalazioni che l'utente ha già deciso, la decisione dell'antenato non viene né registrata né eseguita (`directives-contract.md` di factory, §La visibilità delle decision).
