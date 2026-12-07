# La coda di ciò che aspetta l'utente — formato del record e regole di lettura

Contratto per chi **scrive e legge** la coda delle conversazioni che aspettano una risposta dell'utente, in ogni progetto: il record su disco, i motivi dell'attesa, chi scrive e chi cancella un record, quali conversazioni compongono la coda e in quale conversazione si risponde.

La coda ha due lettori: `scripts/waiting/waiting.py list`, che la skill `show-waiting` stampa in chat, e compass (`waiting.js`), che la mostra in testa al proprio menu e ne conta le voci nella top bar. I due lettori applicano le stesse regole in due linguaggi, e la suite `plugin-tests/waiting` del cappello loom-works li esegue sugli stessi file. Nessun lettore legge un transcript, perché dentro GNOME Shell, dove compass viene eseguito, la lettura bloccherebbe il desktop.

## I motivi

| `reason` | La conversazione aspetta | Da dove si riconosce |
|---|---|---|
| — | una risposta a `AskUserQuestion` o un permesso | il registro delle conversazioni vive: `status` vale `waiting` e `waitingFor` non vale `dialog open`, che indica un menu lasciato aperto |
| `report` | una decisione sulle segnalazioni di un report | nell'ultimo messaggio, sotto il titolo `🚦 Segnalazioni`, almeno una riga `**S{N}** — ` senza `☑` |
| `preflight` | le risposte a un preflight | nell'ultimo messaggio, almeno una riga `- **D{N}** — ` o `- **P{N}** — `, insieme a un titolo che contiene «Domande» o «Proposte», a «Strade viste» o a «Smentibile con una parola» |
| `question` | la risposta a una domanda in prosa | un pattern sull'ultimo paragrafo dell'ultimo messaggio: un punto di domanda, «dimmi», «se approvi», «aspetto la tua risposta» e altre forme (`PROSE_QUESTION` in `waiting.py`) |

Il primo motivo non ha un record: Claude Code scrive e cancella `waiting` da sé, mentre un record scritto da un hook sopravvivrebbe a un ESC, che non esegue nessun hook. Gli altri tre non compaiono nel registro, dove la conversazione risulta `idle` come una conversazione conclusa.

Un report le cui segnalazioni hanno tutte un `☑`, perché l'agente le ha corrette o una direttiva le ha decise (`triage-format.md` §Le direttive), non aspetta nessuno. Una domanda in prosa che il pattern non riconosce non compare nella coda. I blocchi di codice del messaggio non vengono letti, perché citano report e domande di altre conversazioni.

## Il record

Un file JSON per conversazione, `~/.local/state/loom-works/waiting/<sessionId>.json`. La cartella è una sola per tutti i progetti. Si trova fuori dai progetti, perché non tutti ignorano `.claude/loom/` in git, e fuori da `~/.claude/loom-works/`, che può essere un symlink verso un repo git.

| Campo | Valore |
|---|---|
| `sessionId` | la conversazione, uguale al nome del file |
| `promptId` | il prompt del turno che ha scritto il record |
| `since` | l'inizio dell'attesa, in UTC: `2026-12-07T14:51:24Z` |
| `headless` | `true` per un turno di `loom-deck-headless`, `false` per una tab |
| `project` · `projectDir` | l'etichetta `<emoji> <nome>` e la root del progetto; l'etichetta è il nome della cartella dove il progetto non ha `.claude/loom-works.json` |
| `task` | l'id della task della conversazione, vuoto se non ne ha una |
| `reason` | `report`, `preflight` o `question` |
| `signals` · `blocking` | solo con `report`: quante segnalazioni contiene il report e quante sono bloccanti, senza contare quelle decise da una direttiva |
| `questions` | solo con `preflight`: quante `D{N}`; `0` per un turno di sole proposte |
| `tasksFile` | solo headless: il `tasks.md` del progetto |
| `guideFile` | solo headless: il file di stato di chi guida il turno, vuoto se nessuno lo guida (§Dove si risponde) |

## Chi scrive e chi cancella

- **L'hook `Stop` scrive il record** quando riconosce un motivo. Quando non riconosce un motivo, conserva il record esistente: in un turno cominciato dall'utente il record è già stato cancellato, e in un turno cominciato da un messaggio automatico la domanda precedente è ancora senza risposta.
- **L'hook `UserPromptSubmit` cancella il record** alla prima risposta dell'utente, o di chi decide su delega. La risposta vale per l'intero report anche quando copre solo alcune segnalazioni: una segnalazione senza risposta è una scelta dell'utente.
- **Un messaggio automatico conserva il record**: la fine di un comando o di un subagent in background, il messaggio di un subagent, il messaggio di un'altra sessione. Fa eccezione il messaggio di un'altra sessione che comincia con `Risposte alle segnalazioni di`, `Risposte al preflight di` o `Risposta alla tua domanda`.
- **Un record sopra un record senza risposta** conserva il `since` del primo, e fra i due motivi conserva quello che pesa di più: `report`, poi `preflight`, poi `question`.
- **Un `claude -p` che non è un turno di `loom-deck-headless`** non scrive record, perché nessuno può rispondergli. L'hook riconosce il turno dal file di stato `.claude/loom/headless/<sessionId>.json` del progetto.
- **Un record più vecchio di 30 giorni** viene eliminato.

Un prompt programmato (`/loop`, un cron) arriva all'hook con la stessa forma di un prompt dell'utente, e cancella il record.

## Quali conversazioni compongono la coda

Una voce per conversazione, l'attesa più lunga in testa:

- **una tab viva** ferma su una domanda o su un permesso, secondo il registro; la voce prevale sul record della stessa conversazione;
- **una tab viva** con un record. Alla chiusura della tab la voce scompare e il record rimane su disco, quindi la voce ricompare quando l'utente riprende la conversazione senza rispondere;
- **un turno headless** con un record, finché la sua task non è ✔️ in `tasksFile`. Una task senza più una riga in quella tabella vale come chiusa.

Ogni turno fermo ha la propria voce, anche quando una conversazione lo guida e quella conversazione è a sua volta in coda.

## Dove si risponde

A una tab si risponde nella tab. A un turno headless risponde chi lo guida, e `guideFile` indica il file di stato della guida: `.claude/loom/drive/T<id>.md` per `drive-task`, `.claude/loom/orchestrator/T<id>.md` per un orchestrator, anche di un altro repo. Il record contiene il path e non il `sessionId` della guida, perché un'altra conversazione può subentrare come guida mentre il turno aspetta. Il lettore ricava il `sessionId` dalla riga `Stato:` del file:

| Riga `Stato:` | La guida |
|---|---|
| `aperto · <sid>` · `attiva · <sid>` · `in passaggio · <sid>` | `<sid>` |
| `passata a <nuovo> · da <vecchio>` | `<nuovo>` |
| ogni altra | nessuna |

Quando l'utente ha ripreso la conversazione del turno in una tab, si risponde in quella tab. Quando la guida non è una tab viva, il turno viene ripreso in una tab nuova.
