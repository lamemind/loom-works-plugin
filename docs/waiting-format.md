# La coda di ciò che aspetta l'utente — formato del record e regole di lettura

Contratto per chi **scrive e legge** la coda delle conversazioni che aspettano una risposta dell'utente, in ogni progetto. Il contratto definisce il record su disco, i motivi dell'attesa, chi scrive e chi cancella un record, quali conversazioni compongono la coda e in quale conversazione viene data la risposta.

La coda ha due lettori: `scripts/waiting/waiting.py list`, il cui output viene stampato in chat dalla skill `show-waiting`, e compass (`waiting.js`), che elenca le voci della coda in testa al proprio menu e ne mostra il numero nella top bar. I due lettori applicano le stesse regole in due linguaggi, e la suite `plugin-tests/waiting` del cappello loom-works li esegue sugli stessi file. Nessun lettore legge un transcript, perché compass viene eseguito dentro GNOME Shell, dove la lettura bloccherebbe il desktop.

## I motivi

| `reason` | La conversazione aspetta | Come viene riconosciuto |
|---|---|---|
| — | una risposta a `AskUserQuestion` o un permesso | dal registro delle conversazioni vive: `status` vale `waiting` e `waitingFor` non vale `dialog open`, che indica un menu lasciato aperto |
| `report` | una decisione sulle segnalazioni di un report | nell'ultimo messaggio, sotto il titolo `🚦 Segnalazioni`, compare almeno una riga `**S{N}** — ` senza `☑` |
| `preflight` | le risposte a un preflight | nell'ultimo messaggio compare almeno una riga `- **D{N}** — ` o `- **P{N}** — `, insieme a un titolo che contiene «Domande» o «Proposte», a «Strade viste» o a «Smentibile con una parola» |
| `question` | la risposta a una domanda in prosa | da un pattern applicato all'ultimo paragrafo dell'ultimo messaggio: un punto di domanda, «dimmi», «se approvi», «aspetto la tua risposta» e altre forme (`PROSE_QUESTION` in `waiting.py`) |

Il primo motivo non ha un record: Claude Code imposta e rimuove `waiting` da sé, mentre un record scritto da un hook sopravvivrebbe a un ESC, che non esegue nessun hook. Gli altri tre motivi non compaiono nel registro, dove la conversazione risulta `idle` come una conversazione conclusa.

Un report le cui segnalazioni portano tutte un `☑`, perché l'agente le ha corrette o perché sono state decise da una direttiva (`triage-format.md` §Le direttive), non genera nessuna attesa. Una domanda in prosa che il pattern non intercetta non compare nella coda. I blocchi di codice del messaggio non vengono letti, perché citano report e domande di altre conversazioni.

## Il record

Ogni conversazione ha un file JSON, `~/.local/state/loom-works/waiting/<sessionId>.json`. Tutti i progetti condividono la stessa cartella, che si trova fuori dai progetti, perché non tutti i progetti escludono `.claude/loom/` da git, e fuori da `~/.claude/loom-works/`, che può essere un symlink verso un repo git.

| Campo | Valore |
|---|---|
| `sessionId` | l'id della conversazione, uguale al nome del file |
| `promptId` | il prompt del turno in cui è stato scritto il record |
| `since` | l'inizio dell'attesa, in UTC: `2026-12-07T14:51:24Z` |
| `headless` | `true` per un turno di `loom-deck-headless`, `false` per una tab |
| `project` · `projectDir` | l'etichetta `<emoji> <nome>` e la root del progetto; quando il progetto non ha `.claude/loom-works.json`, l'etichetta è il nome della cartella |
| `task` | l'id della task della conversazione, vuoto se la conversazione non ha una task |
| `reason` | `report`, `preflight` o `question` |
| `signals` · `blocking` | solo con `report`: il numero di segnalazioni del report e il numero di quelle bloccanti, escluse le segnalazioni decise da una direttiva |
| `questions` | solo con `preflight`: il numero di `D{N}`; `0` per un turno di sole proposte |
| `tasksFile` | solo headless: il `tasks.md` del progetto |
| `guideFile` | solo headless: il file di stato di chi guida il turno, vuoto se nessuno lo guida (§Dove si risponde) |

## Chi scrive e chi cancella

- **L'hook `Stop` scrive il record** quando riconosce un motivo e, quando non ne riconosce nessuno, conserva il record esistente: in un turno avviato dall'utente il record è già stato cancellato, mentre in un turno avviato da un messaggio automatico la domanda precedente è ancora senza risposta.
- **L'hook `UserPromptSubmit` cancella il record** alla prima risposta dell'utente, o di chi decide su delega. La risposta vale per l'intero report anche quando copre solo alcune segnalazioni, perché lasciare una segnalazione senza risposta è una scelta dell'utente.
- **Un messaggio automatico conserva il record**: sono messaggi automatici la fine di un comando o di un subagent in background, il messaggio di un subagent e il messaggio di un'altra sessione. Fa eccezione il messaggio di un'altra sessione che comincia con `Risposte alle segnalazioni di`, `Risposte al preflight di` o `Risposta alla tua domanda`.
- **Un record sopra un record senza risposta** conserva il `since` del record precedente e, fra i due motivi, quello che pesa di più, nell'ordine `report`, `preflight`, `question`.
- **Un `claude -p` che non è un turno di `loom-deck-headless`** non scrive record, perché nessuno può rispondergli. L'hook riconosce il turno dal file di stato `.claude/loom/headless/<sessionId>.json` del progetto.
- **Un record più vecchio di 30 giorni** viene eliminato.

L'hook riceve un prompt programmato (`/loop`, un cron) nella stessa forma di un prompt dell'utente, e cancella il record.

## Quali conversazioni compongono la coda

La coda contiene una voce per conversazione, e le voci con l'attesa più lunga stanno in testa:

- **una tab viva** che il registro segna ferma su una domanda o su un permesso; questa voce prevale sul record della stessa conversazione;
- **una tab viva** con un record. Alla chiusura della tab la voce scompare e il record rimane su disco, quindi la voce ricompare quando l'utente riprende la conversazione senza rispondere;
- **un turno headless** con un record, finché la sua task non è segnata ✔️ in `tasksFile`. Una task che non ha più una riga in quella tabella viene considerata chiusa.

Ogni turno fermo ha la propria voce, anche quando la conversazione che lo guida è a sua volta in coda.

## Dove si risponde

La risposta a una tab viene data nella tab stessa. A un turno headless risponde chi lo guida, e `guideFile` contiene il path del file di stato della guida: `.claude/loom/drive/T<id>.md` per `drive-task`, `.claude/loom/orchestrator/T<id>.md` per un orchestrator, anche di un altro repo. Il record contiene il path della guida e non il suo `sessionId`, perché un'altra conversazione può subentrare come guida mentre il turno aspetta. Il lettore ricava il `sessionId` dalla riga `Stato:` del file:

| Riga `Stato:` | La guida |
|---|---|
| `aperto · <sid>` · `attiva · <sid>` · `in passaggio · <sid>` | `<sid>` |
| `passata a <nuovo> · da <vecchio>` | `<nuovo>` |
| qualsiasi altra | nessuna |

Quando l'utente ha ripreso in una tab la conversazione del turno, la risposta viene data in quella tab. Quando la guida non è una tab viva, il turno viene ripreso in una tab nuova.
