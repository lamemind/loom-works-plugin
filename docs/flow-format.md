# Lo script del flusso — `flow.py`

Questo contratto si rivolge a chi **lancia, legge e comanda** lo script del flusso di un giro: all'orchestrator, che lancia lo script come processo detached e viene svegliato dalle sue righe di risveglio, e a chi rilegge un giro in seguito. Lo script esegue il flusso meccanico del piano (`orchestration-schedule-format.md`), cioè apre i passi, legge gli esiti, richiede i checkpoint e lancia il checkpoint del perimetro orchestrabile, e sveglia l'orchestrator solo quando serve un giudizio.

Il costo di un turno dell'orchestrator dipende dalla dimensione del suo contesto e non dal lavoro che l'orchestrator svolge, perché a ogni risveglio l'intero contesto viene riletto dalla cache. Lo script serve a eliminare i risvegli che non richiedono un giudizio.

## Il processo e i file

Ogni perimetro orchestrabile ha il proprio processo, staccato dalla conversazione che lo lancia. Il processo sopravvive alla chiamata Bash e non viene eseguito sotto il tool `Monitor`, che lo terminerebbe entro trenta minuti. Un lock impedisce l'avvio di un secondo processo sullo stesso perimetro orchestrabile.

I file si trovano nella cartella `.claude/loom/orchestrator/` del progetto, che git ignora. Ogni file ha un solo scrittore, tranne la memoria dell'orchestrator:

| File | Scrittore | Cosa porta |
|---|---|---|
| `T<id>-flow.jsonl` | il processo del flusso | il giro, in righe aggiunte solo in coda, ognuna con il proprio `seq` |
| `T<id>-ordini.jsonl` | l'orchestrator, con `flow.py <ordine>` | gli ordini numerati per lo script |
| `T<id>-watch.json` | il processo del flusso | il punto di lettura degli scanner del monitor: transcript, task file, Prog, ref git |
| `T<id>-flow.lock` · `T<id>-flow.log` | il processo del flusso | il lock e lo stderr del processo |
| `T<id>.md` | l'orchestrator; a giro finito il processo del flusso, per la sola riga `Stato:` | la memoria dell'orchestrator; lo script ne legge solo la testa, per individuare l'orchestrator, e la imposta a `ferma` quando il giro è finito (§La fine del giro) |

Lo stato del giro non è salvato in nessun file, ma viene ricostruito rileggendo il flusso dall'inizio. In questo modo lo script riparte dopo un crash, e `recap` e `wait` leggono il giro senza comunicare con il processo.

## I comandi

```bash
"PY" -B -I "${CLAUDE_PLUGIN_ROOT}/scripts/orchestrator/flow.py" <comando> <id del perimetro orchestrabile> …
```

| Comando | Cosa fa | Uscite |
|---|---|---|
| `start [--nuovo] [--context-threshold <token>] [--poll-seconds <s>]` | lancia il processo detached e attende la sua riga `avvio`; se il processo è già vivo, lo segnala e non ne lancia un secondo. `SEQ` è il numero della riga `avvio`, da cui parte il `wait`: un giro già finito scrive il proprio risveglio prima che `start` risponda. Il processo riprende il flusso presente; con `--nuovo` il comando archivia prima il flusso e gli ordini del giro (`T<id>-flow.<ora>.jsonl`) e il giro riparte da zero | `0` avviato o già vivo · `1` non avviato, con le ultime righe del log · `2` `--nuovo` su un processo vivo |
| `status` | indica se il processo è vivo, con il pid e l'ora d'avvio letti dal flusso e verificati sul processo reale | `0` vivo · `3` morto o assente |
| `wait --dopo <seq>` | attende la prima riga `risveglio` successiva a `<seq>` e stampa il recap a partire da quella riga; se la riga esiste già, esce subito. Esce anche quando il processo muore | `0` risveglio · `3` processo morto · `2` flusso assente |
| `recap [--dal <seq>] [--testi]` | stampa lo stato del giro; con `--dal` stampa anche le righe successive a quel `seq`, raggruppate per membro, e con `--testi` il testo finale di ogni turno letto | `0` |
| `stop` | ferma il processo, e l'arresto viene registrato nella riga `fine` | `0` |
| `prosegui` · `abbandona` · `tieni` `<membro>` | invia un ordine allo script (§Gli ordini); se il processo non è vivo, registra l'ordine e stampa un avviso | `0` ordine registrato, anche con l'avviso · `1` membro malformato |

`wait` è il comando Bash che l'orchestrator esegue in background, e quando termina la sua notifica sveglia la conversazione. `wait` non ha una scadenza propria, ma Claude Code termina un comando in background dopo il `timeout` della chiamata, che vale al massimo due ore: l'orchestrator passa `timeout: 7200000` e rilancia un `wait` scaduto con lo stesso `--dopo`. Un risveglio arrivato mentre l'orchestrator lavorava non va perso, perché `wait` lanciato con il `seq` già letto esce subito.

### Le righe di `recap`

```
FLOW=vivo · pid 4242 · avviato 2026-11-24T14:00:00.000Z
SEQ=187
PIANO=valido · 87149e9c6a6c
CHECKPOINT=libero | T71 00000003
CICLI=3 chiusi · 1 dall'ultimo checkpoint del perimetro orchestrabile
MEMBRO|T71|run attesa|dlv=2|sessione=00000003|titolo=…
MEMBRO|T74|nessun passo|fermo=premessa decaduta
RISVEGLIO|183|domanda|T71|00000003|<prima riga del testo finale>
--- T71
181 T71 turno 1 run · turno chiuso · domanda · .claude/loom/headless/<sessionId>.out.json
182 T71 passo run → attesa · 00000003
--- -
179 git root ● main: run(T71): DLV2 …
```

La riga `MEMBRO` riporta il passo corrente di ogni membro, con passo e fase, e indica se il membro è fermo. Le righe successive al `seq` di `--dal` riportano gli eventi del monitor (task file, Prog, commit, sessioni), i passi, gli esiti dei turni e gli ordini, raggruppati sotto il membro a cui appartengono. Il testo finale di un turno è registrato nel flusso: il file d'esito del deck conserva solo l'ultimo turno della conversazione.

## Il giro dello script

A ogni giro, ripetuto ogni `--poll-seconds` (15 di default), lo script elabora:

1. **L'orchestrator.** Lo script individua l'orchestrator dalla testa di `T<id>.md`, che riporta `Stato: attiva · <sid>`, `in passaggio · <sid>` o `passata a <sid>`, e verifica nel registro dei vivi se l'orchestrator è vivo e nel registro delle ammissioni se è ancora ammesso (§Quando un passo parte). Con `Stato: ferma` lo script chiude il processo, e con un giro finito completa prima un arresto interrotto a metà (§La fine del giro).
2. **Il piano**, che lo script rilegge quando il file cambia e verifica come `orchestration_schedule.py verify`, senza la storia: con un `ERRORE` o un `DIFF` lo script sospende i passi nuovi e sveglia l'orchestrator. La verifica viene ripetuta anche quando cambia il task file del perimetro orchestrabile o di un membro.
3. **Gli scanner del monitor** (`watch_sessions.py`): lo script registra ogni evento del perimetro orchestrabile e dei suoi membri in una riga `evento`. Gli scanner vengono eseguiti anche sul repo di ogni membro che appartiene a un altro repo, su sessioni, task file, `tasks.md` e git, salvano uno stato per repo nella chiave `altrove` di `T<id>-watch.json` e nominano le task dei loro eventi con l'id qualificato (`antfarm·T15`). Una tab aperta dall'utente su quel membro, nel suo repo, conta quindi come una conversazione viva sulla task. Nessun evento sveglia da solo l'orchestrator, tranne quelli elencati in §I risvegli.
4. **Gli ordini** nuovi dell'orchestrator.
5. **I passi aperti**: lo script legge con `loom-deck-headless status` l'esito di ogni turno headless concluso e lo classifica (§La lettura di un turno).
6. **I passi nuovi**, seguiti dalla fine del giro.
7. **Il keep-alive** della cache dell'orchestrator.

### Quando un passo parte

Nessun passo parte senza un piano valido e un orchestrator vivo e ammesso. L'**ammissione** viene registrata da `orchestrator_state.py check` al lancio della skill, in `~/.claude/loom-works/orchestrator-admissions.json`, quando nessun altro orchestrator occupa un progetto del perimetro (`scripts/orchestrator/orchestrator_admission.py`). L'ammissione successiva di un altro orchestrator su uno di quei progetti la revoca, e la revoca resta fino al rilancio della skill. Un membro riceve un passo nuovo solo se valgono tutte le condizioni seguenti:

- il membro non è seguito dall'umano, non è fermo, non ha un passo aperto e ha un repo che si risolve, e nessuna conversazione viva, tab o turno headless, è legata alla sua task;
- nessuna chat sta guidando un passo della task con `drive-task`, cioè la registrazione `.claude/loom/drive/T<n>.md` nel repo del membro non è `aperto`. La registrazione vale anche quando la chat non ha un processo, e il membro torna disponibile quando la chat conclude o lascia il passo;
- il suo `dopo` è soddisfatto e il membro non è fermato da nessuna sua dipendenza aperta verso una task esterna al perimetro orchestrabile;
- per un ciclo di lavoro, nessuna delle sue risorse è occupata da un altro ciclo aperto;
- per un checkpoint, nessun altro checkpoint è in corso nel perimetro orchestrabile.

Fra i membri pronti parte per primo quello nominato da più membri nel loro `dopo`, e poi conta l'ordine del piano. **Il passo** è il `passo` del piano se il membro non ne ha ancora eseguito uno nel giro e i file lo consentono; altrimenti è il passo indicato dai file (`next` di `perimeter.py tree`). Un preflight a premessa decaduta non parte mai da solo: lo script ferma il membro e sveglia l'orchestrator. Lo stesso accade per un membro con tutti i DLV spuntati e la Prog non ✔️, perché un checkpoint eseguito in una conversazione nuova non ha il contesto del run.

Ogni passo viene eseguito in una conversazione headless (`loom-deck-headless open … --orchestrator <id del perimetro orchestrabile> --root <root del membro>`), con la sessione dell'orchestrator corrente nel sidecar. Un run esegue i DLV del campo `dlv` ancora aperti; se il campo manca, esegue il run successivo del Run Plan del membro, oppure tutti i DLV aperti quando il membro non ha un Run Plan. Il modello e l'effort sono quelli del run.

**Un membro di un altro repo si apre nel suo repo** (`perimeter-format.md` §L'esecuzione nel repo del membro): `open`, `reply` e `status` ricevono la `--root` del membro e vengono eseguiti nella cartella di lavoro del membro, e `open` e `reply` aggiungono `--orchestrator-root <root del perimetro>`. Il membro viene aperto con il suo id nel suo repo (`open T15 …`), l'orchestrator vi assume l'identità `<id>·T<n>` e la richiesta di checkpoint nomina l'id del membro nel suo repo. I DLV e gli avanzamenti vengono letti dal task file del repo del membro. Un membro il cui repo non si risolve non parte e mantiene aperto il giro.

**Il ciclo di lavoro** è la sequenza run → checkpoint nella stessa conversazione. Quando un run si chiude senza problemi, lo script invia da sé la richiesta di checkpoint, l'unico messaggio che parte senza l'orchestrator, e la prima riga della richiesta indica il mittente. Il ciclo si chiude quando il checkpoint è pulito.

**Il checkpoint del perimetro orchestrabile** parte quando nessun passo è lanciabile, nessun passo è aperto, nessun checkpoint è in corso e almeno un ciclo si è chiuso dall'ultimo checkpoint del perimetro orchestrabile. Il suo esito viene letto come quello di ogni checkpoint, sul task file del perimetro orchestrabile.

**Un giro fermo** non ha passi aperti né lanciabili, ma non è finito: resta un membro non concluso, oppure il checkpoint del perimetro orchestrabile è trattenuto, per esempio perché il deck lo ha rifiutato. Lo script sveglia l'orchestrator con `fermo`, una sola volta per stato, ed elenca ciò che resta e il motivo. Un'epica o una lista custom annidata conta come un membro non concluso finché la sua Prog non è ✔️. Il motivo nomina ogni riferimento che non si risolve: un membro di un progetto sconosciuto al registro, una dipendenza `repo non risolto` o una dipendenza scritta nella forma con lo spazio.

### La fine del giro

**Quando ogni membro è concluso lo script ferma l'orchestrator, senza aspettare la sua chat.** L'arresto richiede tutte le condizioni seguenti:

- il piano è valido, e l'orchestrator è vivo e ammesso;
- ogni membro ha la Prog ✔️. Un membro senza task file non conta;
- nessun passo è aperto, e nessun ciclo è stato chiuso dopo l'ultimo checkpoint del perimetro orchestrabile;
- il perimetro orchestrabile non è trattenuto, né da un ordine `tieni` né da un checkpoint rifiutato;
- la testa della memoria è `attiva`: durante un passaggio di consegne lo script aspetta che il passaggio finisca.

Lo script esegue quattro passi, in quest'ordine: scrive il risveglio `fine giro`, imposta la testa di `T<id>.md` a `ferma` conservando il resto del file, ritira l'ammissione e termina con la riga `fine`. Da quel momento i keep-alive cessano e un altro orchestrator può essere ammesso nel progetto. Un processo interrotto fra due passi completa l'arresto quando viene rilanciato, senza ripetere il risveglio. L'arresto avviene anche oltre la soglia di contesto, e in quel caso nessun successore viene aperto.

### Senza orchestrator, e col giro in chiusura

- **Orchestrator non vivo**: lo script non avvia passi nuovi e non invia messaggi. I turni in corso arrivano alla fine e il loro esito viene scritto, e i risvegli restano in attesa che l'orchestrator si riattacchi: il successore di un passaggio di consegne riscrive la testa di `T<id>.md` e lo script segue il nuovo orchestrator.
- **Orchestrator vivo ma non ammesso**: la sua conversazione è stata riaperta dopo la fine del processo, e intanto un altro orchestrator ha occupato un progetto del perimetro. Lo script si comporta come senza orchestrator: non avvia passi in nessun progetto, non chiede il checkpoint di un run già concluso e non invia keep-alive. Lo script sveglia l'orchestrator una volta sola, con `progetto occupato`. Un successore che sta ancora eseguendo i controlli d'ingresso non viene svegliato.
- **Giro in chiusura**, quando il contesto dell'orchestrator corrente ha superato il 100% di `--context-threshold`: lo script non avvia passi nuovi, ma i cicli aperti arrivano al checkpoint e il checkpoint del perimetro orchestrabile parte a fine giro.

## La lettura di un turno

**Allowlist.** Lo script chiude un passo solo in presenza di due prove insieme: una riga fissa nel testo finale e lo stato atteso su disco. In ogni altro caso lo script sveglia l'orchestrator. Un riconoscimento per esclusione sbaglia in silenzio alla prima skill che cambia forma, mentre un riconoscimento per inclusione, nel caso peggiore, sveglia l'orchestrator una volta di troppo.

| Passo | Chiuso quando | Prova su disco |
|---|---|---|
| preflight | `✅ Preflight completato` o `🛫 Nessuna ambiguità rilevata` | un blocco datato in `## Decisions`, non a premessa decaduta |
| run | `✅ Run completato` → lo script richiede il checkpoint | tutti i DLV del perimetro eseguibile del run spuntati |
| checkpoint | `✅ Checkpoint completato` | un `### Avanzamento` in più rispetto al momento in cui il checkpoint è stato richiesto |

La riga del run e quella del checkpoint sono distinte, in modo che un run non valga come checkpoint. Il checkpoint del perimetro orchestrabile, eseguito da `checkpoint-perimeter`, viene chiuso con la stessa riga del checkpoint di un membro. Lo script legge solo il testo finale del turno, cioè il testo scritto dopo l'ultimo strumento invocato, e ogni skill deve scrivere la propria riga in quel testo.

Con la riga dell'organigramma, alle conversazioni avviate dall'orchestrator viene richiesto di scrivere la riga di arresto `❓ Domanda per l'orchestrator` in ogni turno che si ferma su qualcosa che non può essere deciso nella conversazione: una domanda, un blocco emerso dopo l'ultimo DLV spuntato o il segnale di un altro plugin. La riga di arresto prevale su ogni altra, anche sulla riga di chiusura di un report. Lo script riconosce solo le righe di loom-works: la sessione, che legge anche il contratto dell'altro plugin, scrive la riga di arresto quando si ferma per un segnale di quel plugin.

**Il genere di un turno** viene ricavato dal suo prompt: il primo turno corrisponde all'azione con cui `open` lo ha aperto, e un turno successivo è un checkpoint, un preflight o un run se il prompt contiene `/loom-works:checkpoint-task`, `/loom-works:preflight-task` o `/loom-works:run-task`, altrimenti è una **risposta**. Una risposta viene letta come il passo a cui fa seguito: dopo un preflight vale come preflight, dopo un checkpoint come checkpoint e dopo un run come run. Ne consegue che **un messaggio dell'orchestrator che nomina una skill è un turno di quella skill**: le risposte alle domande non nominano `checkpoint-task`, e la richiesta di checkpoint lo nomina.

Un turno ripreso dall'utente dal deck in una tab non viene letto da nessuno: lo script attende la chiusura della tab.

## I risvegli

Una riga `risveglio` contiene il motivo, il membro, la sessione e la prima riga del testo che l'ha prodotta. Il passo del membro resta fermo finché l'orchestrator non lo fa avanzare, rispondendo alla conversazione (con un turno nuovo, che lo script legge come ogni altro) oppure con un ordine.

| Motivo | Cosa è successo | Il membro |
|---|---|---|
| `domande` · `proposte` | un preflight si chiude con delle `D{N}` o con sole `P{N}` | passo in attesa |
| `domanda` | la riga di arresto `❓ Domanda per l'orchestrator`: una domanda, o un turno che si ferma su qualcosa che non può essere deciso nella conversazione | passo in attesa |
| `dlv aperti` | un run si chiude con la riga fissa e con un DLV del suo perimetro eseguibile ancora aperto | passo in attesa |
| `non classificato` | nessuna riga fissa, o la riga senza la prova su disco | passo in attesa |
| `interrotto` | il processo del turno è stato terminato: non ha lasciato né un esito né una riga su stderr. Il dettaglio riporta il numero delle interruzioni di fila del membro, che un turno con un altro esito azzera | passo in attesa |
| `errore` · `permesso negato` | l'esito del turno. Un processo che si chiude da solo senza un esito scrive il motivo su stderr, e vale come `errore` | passo in attesa |
| `premessa decaduta` | il membro ha un preflight a premessa decaduta | fermo |
| `ciclo interrotto` · `non chiusa` | tutti i DLV spuntati e la Prog non ✔️, prima del primo passo del giro o dopo un ciclo | fermo |
| `rifiuto` | il deck rifiuta `open` o `reply`, e lo script non ritenta | fermo, o passo in attesa |
| `stallo` | il turno headless di un passo è fermo da dieci minuti | passo aperto |
| `piano` | il piano non è leggibile o non corrisponde ai file | i passi nuovi in pausa |
| `tab` | fine turno, domanda, permesso, chiusura o stallo di una tab aperta dall'orchestrator | — |
| `progetto occupato` | l'orchestrator, riaperto, ha perso l'ammissione: il dettaglio nomina il progetto, l'altro perimetro orchestrabile e la sua conversazione. Un ordine non la restituisce: serve il rilancio della skill | i passi nuovi e le richieste di checkpoint in pausa |
| `contesto` | il contesto dell'orchestrator raggiunge il 100% o il 120% della soglia | il giro si chiude |
| `fermo` | nessun passo da lanciare, e il giro non è finito (§Quando un passo parte) | — |
| `fine giro` | ogni membro è concluso, e l'orchestrator viene fermato (§La fine del giro) | — |
| `keep-alive` | §Il keep-alive | — |

## Gli ordini

Quando la risposta a una conversazione non basta, l'orchestrator comanda lo script con un ordine per membro. Un membro di un altro repo viene nominato con l'id qualificato, `antfarm·T15`:

- **`prosegui <membro>`** — lo script considera pulito l'ultimo turno del passo in attesa: un run passa al checkpoint, e un preflight o un checkpoint vengono chiusi. Su un membro fermo, l'ordine libera il membro, e il primo passo dopo l'ordine scavalca il motivo che aveva fermato il membro: per esempio un preflight su una premessa decaduta ricostruita, o il checkpoint in una conversazione nuova.
- **`abbandona <membro>`** — abbandona il passo aperto e libera il membro, il cui passo successivo parte in una conversazione nuova. Lo script non invia messaggi alla conversazione abbandonata e le toglie il gestore, con una riga che contiene `orchestratorSession` vuoto in `.claude/loom/session-tasks.jsonl` del repo del membro: per chi legge quel file una domanda rimasta senza risposta non è più in attesa dell'umano, e `loom-deck-headless reply --orchestrator` su quella conversazione viene rifiutato.
- **`tieni <membro>`** — ferma il membro, che non riceve passi nuovi finché un `prosegui` o un `abbandona` non lo libera. L'ordine serve prima di aprire una tab su un membro, perché lo script non vedrebbe la tab finché non viene creata.

**Un ordine inviato quando il processo non è vivo viene registrato e non viene rifiutato.** Dopo la riga `ORDINE=` il comando stampa `FLOW=morto` o `FLOW=assente` e una riga `AVVISO|`: nessun processo sta leggendo l'ordine, che viene applicato quando `start` rilancia il flusso. Con `start --nuovo` l'ordine viene archiviato insieme al giro precedente, senza essere applicato.

## Il keep-alive

La cache della conversazione dell'orchestrator dura un'ora e ogni lettura ne fa ripartire il timer; a un risveglio dopo un'ora di silenzio l'intero contesto viene riscritto in cache. Lo script sveglia l'orchestrator dopo 55 minuti di silenzio (`--keepalive-minutes`), a tre condizioni: l'ultima scrittura in cache dell'orchestrator ha una durata di un'ora (in consumo extra Claude Code riduce la durata a cinque minuti, e un keep-alive non manterrebbe niente); ogni risveglio è già stato letto; e non sono già partiti 25 keep-alive consecutivi. Il silenzio viene misurato a partire dall'ultima risposta del modello nel transcript dell'orchestrator, e il conteggio dei keep-alive consecutivi viene azzerato da un altro risveglio o da un prompt dell'utente.

## La ripresa

Un processo rilanciato rilegge il flusso e riprende dallo stato ricostruito, senza ripetere né perdere passi:

- un turno concluso mentre il processo era morto viene letto al primo giro: l'esito resta nello stato del deck;
- un turno terminato insieme al processo sveglia l'orchestrator con `interrotto`, e il passo riparte con `abbandona`;
- prima di ogni `open` lo script scrive il passo con la fase `in apertura`. Se il processo muore prima di registrare il sessionId, alla ripresa lo script cerca fra gli stati headless del deck una conversazione aperta dopo quella riga su quella task, con quell'azione e dall'orchestrator del perimetro orchestrabile: se la trova, la adotta; altrimenti l'apertura non è avvenuta e il passo riparte;
- con una richiesta di checkpoint lo script registra il numero del turno atteso. Il deck numera i turni prima di lanciarli, quindi un numero più basso alla ripresa indica che la richiesta non è partita, e lo script la invia.

## Le righe del flusso

Il flusso contiene una riga JSON per evento, con `seq`, `ts` e `tipo`. Il passo corrente di un membro è descritto dalla sua ultima riga `passo`, che contiene lo stato completo del passo.

| `tipo` | Campi |
|---|---|
| `avvio` · `fine` | pid e ora d'avvio del processo · il motivo della fine |
| `prima` | le cifre dei membri al primo avvio del giro: Prog, DLV, AC, titolo |
| `piano` | `valido` con impronta e membri, o `non valido` con il motivo |
| `evento` | genere, testo, task |
| `passo` | membro, passo, fase (`in apertura`, `turno`, `attesa`, `coda`, `checkpoint`, `chiuso`, `abbandonato`), sessione, titolo, DLV del run, ultimo turno letto, genere dell'ultimo turno, avanzamenti di partenza |
| `turno` | membro, sessione, numero, genere, esito, verdetto, testo finale, file d'esito del deck |
| `risveglio` | motivo, membro, sessione, dettaglio |
| `fermo` · `libero` | membro, motivo |
| `ordine` | numero, ordine, membro, esito |
| `guasto` | la fonte che si è guastata e l'errore; il processo prosegue |
