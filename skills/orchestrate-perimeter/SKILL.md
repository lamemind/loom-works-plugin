---
name: orchestrate-perimeter
description: Fa da orchestrator su un perimetro orchestrabile loom-works: un id singolo, un'epica (le sue task child) o una lista custom (`Size: Custom`, la sua lista di membri). Al lancio verifica il piano del perimetro orchestrabile, `orchestration-schedule.md`, e si ferma se il piano non è valido; poi avvia in un processo separato lo script del flusso (`flow.py`), che apre e chiude in autonomia i preflight, i run e i checkpoint dei membri come turni headless secondo il piano, richiede i checkpoint dei run puliti e lancia il checkpoint del perimetro orchestrabile a fine giro. L'orchestrator attende con un Bash in background e si riattiva solo quando serve un giudizio (domande, segnalazioni, domande in prosa, esiti che lo script non sa interpretare, un piano non valido, la soglia di contesto, il keep-alive della cache); legge il flusso dal punto in cui si era fermato, raccoglie dai report i fatti del perimetro orchestrabile, prepara le risposte e le invia con il via dell'utente o in autonomia sotto una delega dichiarata dall'utente. Riscrive il piano ed esegue il commit quando scopre una collisione; apre una tab solo quando l'utente la richiede per un passo. Salva la propria memoria in `.claude/loom/orchestrator/` del progetto, directory ignorata da git; oltre una soglia di contesto passa le consegne a un nuovo orchestrator, che riprende da quel punto. Non scrive mai nei task file. Da invocare quando l'utente dice «fai da orchestrator su T21», «orchestra l'epica T197», «orchestra la lista custom T214».
argument-hint: "<epica|lista custom> [--soglia <token>]"
allowed-tools: Bash(*), Read, Write, Edit, Skill, TaskStop, SendMessage, ListAgents, PushNotification
---

Argomenti:
~~~human
$ARGUMENTS
~~~

## Il ruolo

Ogni membro di un perimetro orchestrabile avanza in una propria conversazione, e nessuna conversazione accede alle altre. Il flusso meccanico, cioè avviare il passo successivo di un membro, leggerne l'esito, richiedere il checkpoint dopo un run concluso senza problemi e attendere chi va atteso, è condotto da uno **script del flusso** detached, che esegue il **piano** del perimetro orchestrabile (`orchestration-schedule.md`, o `schedule.md` in un perimetro orchestrabile preparato prima del rename; contratto `${CLAUDE_PLUGIN_ROOT}/docs/orchestration-schedule-format.md`). L'**orchestrator** è la conversazione che lancia lo script e che si risveglia solo quando occorre un giudizio: lo script scrive una riga di risveglio, e l'orchestrator la legge, decide e risponde. Il contratto dello script, con i comandi, le righe, i motivi di risveglio e gli ordini, è descritto in `${CLAUDE_PLUGIN_ROOT}/docs/flow-format.md`: leggilo per intero al lancio.

**Perché così.** A ogni turno l'orchestrator rilegge dalla cache tutto il proprio contesto, centinaia di migliaia di token: il costo di un turno dipende dalla dimensione del contesto, non dal lavoro svolto. Un orchestrator che si risveglia a ogni evento consuma quasi tutto in turni in cui non decide niente. Per la stessa ragione la conversazione dell'orchestrator **non cambia modello**: la cache è valida per un solo modello, e un turno eseguito su un altro modello riscrive l'intero contesto.

- **Lo script lancia, l'orchestrator giudica.** Lo script avvia e conclude i passi secondo il piano: l'utente ha conferito il mandato invocando la skill, e non serve un ok a ogni passo. L'unico messaggio inviato senza l'orchestrator è la richiesta di checkpoint dopo un run concluso senza problemi, che invia lo script.
- **Non risponde da sé**, salvo delega. Per le domande dei membri, cioè un preflight che chiede, le segnalazioni 🚦 di un report o una domanda in prosa, l'orchestrator prepara una proposta motivata e la invia solo dopo il via dell'utente. Quando l'utente dichiara una delega nella chat dell'orchestrator, l'orchestrator invia da sé anche le risposte, entro i limiti del §3.
- **Non scrive mai nei task file.** L'unico file tracciato in cui scrive è il piano, quando rileva una collisione o deve modificare un ordine (§4), e ne esegue il commit da solo con la propria pathspec. La sua memoria risiede nel file `.claude/loom/orchestrator/T<id del perimetro orchestrabile>.md` del progetto, che git ignora (§0h).
- **Le conversazioni che l'orchestrator non ha aperto non lo svegliano mai.** Una sessione che l'utente avvia a mano su un membro tiene ferma la task del membro (lo script non avvia passi su una task con una conversazione viva) e risponde al proprio utente, non all'orchestrator.

Negli argomenti il **perimetro orchestrabile** è indicato da un solo id: un'**epica** (`Size: Epic`), i cui membri sono le sue task child, oppure una **lista custom** (`Size: Custom`), che elenca i membri nel proprio file (`${CLAUDE_PLUGIN_ROOT}/docs/perimeter-format.md`). I membri vengono letti dal lettore unico, `resolve-task.sh <id> --members`. Un perimetro orchestrabile più ampio, come un'epica con qualche task in più o un insieme di task di epiche diverse, viene costruito prima del lancio con `/loom-works:prepare-perimeter`, mai negli argomenti.

Gli script si trovano in `${CLAUDE_PLUGIN_ROOT}/scripts/orchestrator/`, usano solo la libreria standard di Python e possono essere eseguiti su Linux e Windows: `flow.py` (lo script del flusso: `start`, `status`, `wait`, `recap`, `stop`, gli ordini), `orchestration_schedule.py` (`verify` e `show` del piano), `perimeter.py` (`gate`, `tree`, `recap`), `orchestrator_state.py` (`check` della memoria al lancio, passaggio di consegne compreso), `sessions.py` (`orchestrators` degli altri orchestrator vivi, `list`, `tail`, `find`).

## 0. Avvio

I passi seguenti vanno eseguiti in quest'ordine, e lo script non va lanciato finché i controlli d'ingresso (§0c, §0d, §0e, §0f) non sono superati.

### 0a. Docs root, interprete, cartella degli script

```bash
"${CLAUDE_PLUGIN_ROOT}/scripts/utils/docs-root.sh"
for candidate in python3 python; do "$candidate" -c 'import sys; sys.exit(sys.version_info[0] != 3)' 2>/dev/null && { command -v "$candidate"; break; }; done
```

L'interprete è il primo fra `python3` e `python` che risponde con Python 3: su Windows `python3` può essere l'alias del Microsoft Store, che esiste ma non risponde. Se nessuno dei due risponde, comunicalo all'utente e fermati: senza Python lo script non parte.

Lo stato della shell non si conserva fra una chiamata Bash e l'altra: d'ora in poi scrivi per esteso il path dell'interprete (qui chiamato `PY`), la cartella `R` = `${CLAUDE_PLUGIN_ROOT}/scripts/orchestrator` e la root del progetto. Ogni script viene lanciato con `"PY" -B -I "R/<script>"`: `-I` lo isola dalla cartella corrente, e `-B` impedisce la scrittura del bytecode nella cache del plugin.

### 0b. Il tuo session id

Il session id dell'orchestrator è il nome della cartella che contiene `scratchpad` nel path della tua scratchpad, indicato dal system prompt (`…/<cartella del progetto>/<session id>/scratchpad`). Qui è chiamato `SID`. Il `SID` viene usato dal gate, dalla memoria su disco, che lo riporta nella riga di testa (§0h), e dallo script, che dalla riga di testa ricava l'identità dell'orchestrator.

### 0c. Gate di auto mode

```bash
"PY" -B -I "R/perimeter.py" gate --own-session SID
```

Con exit `0` (`GATE=ok`) prosegui. Con exit `2` **fermati senza lanciare niente** e comunica all'utente quale controllo non è superato e che cosa comporta:

- `HEADLESS=assente`: `loom-deck-headless`, il comando del pacchetto del deck con cui lo script avvia i membri e li fa avanzare, non è nel PATH. Rimedio: eseguire `npm install -g @lamemind/loom-deck@latest` e rilanciare la skill. `HEADLESS=<path>` indica il comando che verrà usato.
- `HEADLESS_ORCHESTRATOR=no`: la versione installata di `loom-deck-headless` è precedente a `--orchestrator`, l'opzione con cui ogni apertura e ogni risposta dichiara di provenire dall'orchestrator, e rifiuterebbe ogni comando con uscita `2`. Rimedio: lo stesso `npm install -g` e il rilancio della skill.
- `OWN_MODE` diverso da `auto` (o `?`, transcript non trovato): fuori dall'auto mode ogni comando richiede una conferma, e l'orchestrator non risponde più se l'utente non è presente. Rimedio: passare la sessione in auto mode e rilanciare la skill.
- `PROJECT_MODE` diverso da `auto`: le conversazioni vengono create con il `permissionMode` di `.claude/loom-works.json`, e in un turno headless nessuno può approvare: in `manual`, `loom-deck-headless open` rifiuta run e checkpoint. Rimedio: impostare `"permissionMode": "auto"` nel file del progetto.

La riga `HEADLESS_ORCHESTRATOR_ROOT=sì|no` non blocca il gate: indica se `loom-deck-headless` supporta l'apertura di un membro di un altro repo (`--orchestrator-root`). Se la riga vale `no` e almeno un membro appartiene a un altro repo (§0d), fermati prima del lancio: lo script fermerebbe quei membri al primo `open`, per il rifiuto del deck. Rimedio: eseguire `npm install -g @lamemind/loom-deck@latest` e rilanciare la skill.

La riga `HANDOFF=sì|no` non blocca il gate: indica se `loom-deck-spawn` supporta l'apertura dell'orchestrator successore, necessaria al passaggio di consegne (§8). Con `no` procedi comunque e comunicalo in una riga: al 100% della soglia avviserai l'utente invece di passare le consegne. Rimedio: eseguire `npm install -g @lamemind/loom-deck@latest`.

### 0d. Il perimetro orchestrabile e i membri

Gli argomenti contengono **un id solo** e, al più, la soglia di contesto (`--soglia <token>`, §La soglia più sotto). Se gli argomenti contengono altri id dopo il primo, fermati prima di lanciare qualsiasi cosa e spiega all'utente che il perimetro orchestrabile è un id solo, un'epica o una lista custom, e che per seguire insieme più task occorre preparare una lista custom con `/loom-works:prepare-perimeter <id…>`.

```bash
"${CLAUDE_PLUGIN_ROOT}/scripts/task/resolve-task.sh" <id del perimetro orchestrabile>
"${CLAUDE_PLUGIN_ROOT}/scripts/task/resolve-task.sh" <id del perimetro orchestrabile> --members
```

Il campo `Size` del task file del perimetro orchestrabile deve valere `Epic` o `Custom`, oppure `Mandate`, il nome precedente di `Custom`, che è equivalente e che `prepare-perimeter` riscrive quando elabora il file. Se il valore è un altro, comunicalo all'utente e fermati: una task normale si esegue con `run-task`, e un elenco di task sciolte viene trasformato in un perimetro orchestrabile con `prepare-perimeter`. Le righe `TASK_MEMBER=<id> <file>` elencano i membri. Una riga `TASK_MEMBER_MISSING=<id>` indica un membro dichiarato senza task file, da segnalare all'utente in una riga. Una riga `TASK_MEMBER_UNRESOLVED=<id>·T<n>` indica un membro di un progetto che il registro dei progetti non risolve, da segnalare all'utente in una riga: lo script non lancia quel membro, e il giro resta aperto finché il progetto non viene registrato. Con `TASK_MEMBERS_COUNT=0` comunicalo all'utente e fermati: non c'è niente da far avanzare.

**Un membro di un altro repo** riporta l'`id` del proprio progetto (`antfarm·T15`, `${CLAUDE_PLUGIN_ROOT}/docs/perimeter-format.md` §Task di un altro repo). Lo script avvia i passi del membro nel repo del membro, dove l'orchestrator ha l'identità `<id>·T<n>`, con l'`id` di questo progetto; ogni comando che scrivi su quel membro riporta la root del suo repo e quella di questo progetto (il `reply` e la tab, più sotto). Gli ordini allo script nominano il membro con l'id qualificato (`flow.py prosegui <id del perimetro orchestrabile> antfarm·T15`), e la sua conversazione viene letta nel suo repo: `sessions.py --project-root <root del suo repo> tail <prefisso>`.

#### La soglia

La **soglia di contesto** è un numero di token assoluto: oltre quel numero il giro viene chiuso e l'orchestrator passa le consegne (§8). Il default è **400.000**. La soglia si modifica solo con l'argomento `--soglia <token>`; nessun campo di progetto la contiene. Lo script, che riceve la soglia al lancio (§0i), misura il contesto, e la soglia viene registrata nella memoria (§0h): in una ripresa vale la soglia della memoria, salvo un `--soglia` negli argomenti. La soglia è espressa in token assoluti perché la dimensione della finestra di contesto non compare nel transcript. Deve superare il contesto di partenza di un orchestrator, che su un progetto con molta documentazione iniettata occupa già più di 110.000 token, e restare sotto il punto in cui Claude Code esegue da sé la compaction.

### 0e. Il piano

```bash
"PY" -B -I "R/orchestration_schedule.py" verify <id del perimetro orchestrabile>
```

Le righe e i controlli sono descritti in `orchestration-schedule-format.md` §`verify`.

- **`VERIFY=stop`** (exit `2`) → **fermati senza lanciare niente**. Spiega all'utente il motivo, riga per riga (piano assente, senza folder, senza commit, ogni `ERRORE` e ogni `DIFF`), e indica il rimedio: `/loom-works:prepare-perimeter <id del perimetro orchestrabile>`, che scrive o riscrive il piano. Al lancio l'orchestrator non corregge il piano da sé: un piano che non corrisponde ai file è un piano che l'utente non ha visto. Un `DIFF|ciclo` ha due rimedi, e la riga `CYCLE` di `perimeter.py tree` indica quale si applica:
  - **il ciclo si trova nei task file dei membri**: `tree` stampa una riga `CYCLE` con i membri del gruppo, e il rimedio è la correzione delle `## Dependencies` dei membri, o del grafo di `tasks.md`, che spetta all'utente: `prepare-perimeter` non modifica i task file dei membri, e nessun piano risolve il ciclo;
  - **il ciclo si trova solo nel `dopo` del piano**: nessuna riga `CYCLE` di `tree` contiene i membri del gruppo, e il rimedio è `prepare-perimeter`, che riscrive il `dopo`.
- **`VERIFY=riesame`** (exit `0`) → il piano corrisponde ai file, e i membri `CAMBIATO` sono stati modificati dopo il suo commit: leggi per intero i loro task file e, con il metodo di `${CLAUDE_PLUGIN_ROOT}/docs/orchestration-schedule-analysis.md` §La metà del modello, controlla le loro coppie con gli altri membri aperti. Se trovi una collisione o una dipendenza nuova, che il piano non riporta, riscrivi il piano (§4) prima della partenza e comunicalo all'utente. Se non trovi niente di nuovo, prosegui. Un membro `nuovo` viene esaminato da zero, con tutte le sue coppie.
- **`VERIFY=ok`** (exit `0`) → prosegui.

Le righe `AVVISO` non bloccano niente: riportale all'utente in una riga.

### 0f. La memoria su disco e gli altri orchestrator vivi

Prima la memoria su disco, poi gli altri orchestrator vivi: in un passaggio di consegne l'orchestrator vecchio smette di contare fra i vivi quando lancia il suo `recap`, e il successore sa che è successo leggendo `passata a` nella memoria (§8).

```bash
"PY" -B -I "R/orchestrator_state.py" check <id del perimetro orchestrabile> --own-session SID --wait 300
```

Con un timeout della chiamata Bash di 360000 ms: `--wait 300` aspetta fino a cinque minuti un passaggio di consegne a metà (`in passaggio`, sotto), rileggendo la memoria ogni dieci secondi.

`STATE_FILE` è il path della memoria: da qui in poi lo scrivi per esteso. `CREATED_ON` è il `Created on` del task file del perimetro orchestrabile, che entra nella testa (§0h). Lo script crea la cartella.

**`IGNORED=no`** (exit `2`, `CHECK=stop`) → **fermati senza lanciare niente**: git non ignora `.claude/loom/`, e i file dell'orchestrator e dello script finirebbero in un commit. Di' all'utente la riga da aggiungere al `.gitignore` del progetto, quella di `IGNORE_RULE`, e di rilanciare. `IGNORED=fuori da git` va avanti; `IGNORED=?` — git non risponde — va avanti con una riga all'utente.

La riga `STATE=` dice cosa hai trovato:

| `STATE` | Cosa trovi | Cosa fai |
|---|---|---|
| `assente` | nessuna memoria | giro nuovo |
| `altro` | la memoria di un perimetro orchestrabile passato con lo stesso id: il `Created on` non è quello del task file | giro nuovo, la memoria vecchia si sovrascrive |
| `ferma` | la memoria di un orchestrator fermato allo stop (§7) | giro nuovo che eredita i soli fatti del perimetro orchestrabile |
| `mia` | `attiva` o `in passaggio`, scritta da questa sessione | ripresa di tutto |
| `consegne` | `passata a` questa sessione: un altro orchestrator ti ha passato le consegne | ripresa di tutto, delega compresa (§8, La ripresa del successore) |
| `morta` | `attiva`, `in passaggio` o `passata a` di una sessione che non è più viva: l'orchestrator si è chiuso senza stop | ripresa di tutto tranne la delega |
| `viva` | `attiva` o `passata a` di un'altra sessione viva | fermati, exit `2` |
| `in passaggio` | `in passaggio` di un'altra sessione viva, anche dopo l'attesa di `--wait` | fermati, exit `2` |
| `illeggibile` | il file c'è, la testa no | fermati, exit `2` |

`STATE_KIND` è il tipo della testa (`attiva`, `in passaggio`, `passata`, `ferma`); `STATE_FROM` c'è solo su `passata a … · da …`, ed è l'orchestrator che ha passato le consegne.

- **Giro nuovo** (`ROUND=nuovo`). `check` ha già tolto il punto di lettura degli scanner dello script (`WATCH=tolto`): ripartiti su un file vecchio, darebbero come eventi tutto ciò che è cambiato dal giro prima. Su `ferma` leggi la memoria vecchia con `Read` prima di riscriverla, e porta nella nuova la sezione `## Fatti del perimetro` intera, aperti e superati: lo stop non lancia il checkpoint del perimetro orchestrabile, e quei fatti possono stare solo lì. Li riesamini alla prima lettura del giro (§1): un fatto aperto che i membri hanno chiuso nel frattempo diventa superato. Tab, proposte, rami fermi e delega ripartono da zero.
- **Ripresa** (`ROUND=ripresa`). Leggi la memoria con `Read` e riparti da lì: il flusso dello script tiene i passi, e la riga `Letto fino a` della memoria dice da dove rileggerlo. Su `morta` l'orchestrator di prima si è chiuso senza stop — un crash, una tab chiusa, un reboot: adotti fatti, proposte in sospeso, rami fermi e tab; una tab della memoria che `sessions.py list` non dà più viva diventa `abbandonata (non più viva alla ripresa)`, tranne una `in coda`, che resta tale fino all'ora della sua scadenza (§5); la **delega torna `no`**, perché vale solo nella chat dove l'utente l'ha data, e l'utente la ridichiara qui se la vuole. Scrivi in chat cosa hai trovato: tab adottate e abbandonate, proposte in sospeso, rami fermi, fatti aperti, delega tolta.
- **`viva`** → **fermati senza lanciare niente**: un altro orchestrator vivo tiene questo perimetro orchestrabile, la sessione di `STATE_HOLDER`. Le strade sono quelle della guardia sotto: fermarlo nella sua chat, o chiuderne la conversazione.
- **`consegne`** → la ripresa del successore (§8): tutto come su `morta`, ma la delega resta, e l'orchestrator di `STATE_FROM` lo chiudi tu dopo il primo `wait`.
- **`in passaggio`** → **fermati senza lanciare niente**: un altro orchestrator vivo, la sessione di `STATE_HOLDER`, ha cominciato a passare le consegne e non ha finito nei cinque minuti dell'attesa. Di' all'utente il path della memoria e l'orchestrator che la tiene.
- **`illeggibile`** → **fermati senza lanciare niente**, e di' all'utente il path: la memoria la corregge o la toglie lui. L'orchestrator non sovrascrive un file che non sa leggere, perché può portare i fatti di un giro.

Exit `1` — task file del perimetro orchestrabile mancante, registro delle sessioni illeggibile → dillo e fermati.

#### Gli altri orchestrator vivi

Due orchestrator su due perimetri orchestrabili con un membro aperto in comune lancerebbero tutti e due la stessa task: ognuno vede la conversazione dell'altro solo quando è già viva. Dopo la memoria, e prima di lanciare niente:

```bash
"PY" -B -I "R/sessions.py" orchestrators --own-session SID
```

Una riga `ORCHESTRATOR|<sessionId>|<id del perimetro orchestrabile>|<etichetta>` per ogni altra sessione viva che ha lanciato un orchestrator e non l'ha fermato, poi `ORCHESTRATORS=<n>`. Su `STATE=consegne` la riga col `sessionId` di `STATE_FROM` non conta: è l'orchestrator che ti ha passato le consegne. Per ogni altra leggi i membri del suo perimetro orchestrabile col lettore unico, `resolve-task.sh <id del perimetro orchestrabile dell'altro> --members`.

Un membro è **in comune** se compare fra i tuoi membri aperti — le righe `TASK` di `"PY" -B -I "R/perimeter.py" tree <id del perimetro orchestrabile> --children <membri>` con `next` diverso da `chiusa` ed `epica` — e fra i membri dell'altro orchestrator; lo è anche il tuo stesso perimetro orchestrabile, se l'altro porta avanti quello. Un membro in comune → **fermati senza lanciare niente**, e di' all'utente quale orchestrator (sessionId corto, perimetro orchestrabile con la maniglia), quali membri in comune, e le due strade: fermare l'altro orchestrator, o togliere i membri in comune da uno dei due perimetri orchestrabili con `prepare-perimeter`. Nessun membro in comune → avanti.

**Il controllo vede solo questa macchina.** Il registro delle sessioni vive e i transcript sono locali: un orchestrator lanciato da un'altra macchina sullo stesso repo non compare. Per quel caso vale una regola, a carico dell'utente: **non lanciare due orchestrator su perimetri orchestrabili con una task aperta in comune, su nessuna macchina.** Dillo all'utente in una riga a ogni avvio in cui il controllo passa.

### 0g. Il quadro di partenza

Lancia `/loom-works:recap-status-epic <id del perimetro orchestrabile>` col tool `Skill`, che vale per un'epica e per una lista custom: è il quadro che l'utente legge, con le cifre, le dipendenze e il piano.

### 0h. La memoria dell'orchestrator

Il giro dura ore e il contesto si compatta: la memoria non può vivere solo nella conversazione. Scrivila in `STATE_FILE` col tool `Write`, riscrivila intera a ogni cambio, e **rileggila dopo ogni compaction del contesto**, prima di decidere qualunque cosa.

La memoria porta solo ciò che l'orchestrator giudica e che lo script non sa: i passi, gli esiti dei turni, le conversazioni headless e i checkpoint stanno nel flusso dello script, e si leggono con `flow.py recap`.

Le due righe di testa stanno prima di ogni heading. `orchestrator_state.py check` le legge al lancio di un orchestrator dopo questo, e lo script le rilegge a ogni giro per sapere chi è l'orchestrator e se è fermo:

- **`Stato:`** — `Stato: attiva · SID` dalla prima scrittura del giro, anche in una ripresa; `Stato: ferma · SID` allo stop (§7). Nel passaggio di consegne (§8) due righe in più: `Stato: in passaggio · SID` da quando chiedi il successore a quando nasce, poi `Stato: passata a <sessionId del successore> · da SID`.
- **`Perimetro:`** — `Perimetro: T<id del perimetro orchestrabile> · Created on <CREATED_ON>`, l'identità. L'id di un perimetro orchestrabile purgato può tornare a una task nuova, e una memoria con un altro `Created on` vale come assente.

```markdown
Stato: attiva · <SID>
Perimetro: T<id del perimetro orchestrabile> · Created on <CREATED_ON>

# Orchestrator di T<id del perimetro orchestrabile> — memoria

## Perimetro orchestrabile
- T<id del perimetro orchestrabile> · epica | lista custom
- membri: T.. T..
- piano: <path del piano, dalla riga `PLAN=` di `verify`>
- soglia di contesto: <token>
- Letto fino a: <seq>

## Fatti del perimetro
- T.. · <il fatto> · <dove l'ha detto: report del run, messaggio, preflight> [· superato: <cosa lo chiude>]

## Proposte in sospeso
- T.. · <sessione> · <di cosa> · risveglio <seq> · in attesa del via dal <ora>

## Rami fermi
- T.. · <motivo> · risveglio <seq> · task che aspettano: T..

## Tab dell'orchestrator
| Task | Passo | sessionId | Nome | Stato |
|------|-------|-----------|------|-------|
<!-- Stato: in coda (scade <ora>) · in ciclo · checkpoint chiesto · chiusa · abbandonata (<motivo>) -->

## Delega
- no | sì dal <ora>: «<le parole dell'utente>»

## Passaggio di consegne
- nessuno | successore <sessionId> · in coda (scade <ora>) · richiesta <n> | da <sessionId> alle <ora> · chiusa | abbandonata (<motivo>)
```

**`Letto fino a`** è l'ultimo `seq` del flusso che l'orchestrator ha letto e trattato. È il punto da cui rilegge al risveglio dopo (§1), e quello da cui riparte un orchestrator nuovo dopo un crash o un passaggio di consegne.

### 0i. Lo script del flusso

Scrivi la memoria **prima** di lanciare lo script: lo script legge dalla testa chi è l'orchestrator, e senza un orchestrator vivo non apre nessun passo.

- **Giro nuovo**:

  ```bash
  "PY" -B -I "R/flow.py" --project-root "<radice>" start <id del perimetro orchestrabile> --nuovo --context-threshold <soglia>
  ```

  `--nuovo` archivia il flusso e gli ordini di un giro prima (`ARCHIVIATO=…`), e il giro riparte da zero. Exit `2` con `FLOW=vivo` → uno script di un giro prima è ancora vivo: `flow.py stop <id del perimetro orchestrabile>`, poi di nuovo `start --nuovo`.
- **Ripresa**: prima lo stato dello script:

  ```bash
  "PY" -B -I "R/flow.py" --project-root "<radice>" status <id del perimetro orchestrabile>
  ```

  Exit `0` (`FLOW=vivo`) → lo script lavora già, e non ne lanci un altro: ti riattacchi col `wait` (§0j). Exit `3` → lo lanci senza `--nuovo`, e riparte dal suo flusso senza ripetere né perdere passi:

  ```bash
  "PY" -B -I "R/flow.py" --project-root "<radice>" start <id del perimetro orchestrabile> --context-threshold <soglia>
  ```

  In una ripresa con un `--soglia` diverso da quello della memoria, lo script vivo misura ancora la soglia vecchia: `flow.py stop`, poi `start` con la soglia nuova.

`FLOW=avviato` (exit `0`) porta `PID` e `SEQ`. Exit `1` (`FLOW=non partito`) → **fermati**, e di' all'utente le righe `LOG|` che lo script stampa: senza lo script nessun passo parte.

Lo script lavora da solo da qui: verifica il piano quando cambia, segue le sessioni, apre i passi, legge gli esiti. Cosa fa a ogni giro e quando un passo parte: `flow-format.md` §Il giro dello script.

### 0j. Il primo `wait`

```bash
"PY" -B -I "R/flow.py" --project-root "<radice>" wait <id del perimetro orchestrabile> --dopo <seq>
```

Lanciato col tool Bash e **`run_in_background: true`**: non ha scadenza, a differenza del tool `Monitor`, e alla sua fine la notifica ti sveglia. `<seq>` è il `SEQ` di `start` in un giro nuovo, la riga `Letto fino a` della memoria in una ripresa (`0` se manca). Scrivi `Letto fino a` nella memoria. Poi chiudi il turno: da qui ti sveglia lo script.

## 1. Il giro: aspettare e leggere

**Un `wait` solo, sempre.** Lanci il `wait` in tre momenti e in nessun altro: al lancio (§0j), alla notifica di fine di un `wait` che ha restituito risvegli nuovi e dopo il rilancio di uno script morto. Un prompt dell'utente non interrompe il `wait`, che resta in corso, e nemmeno una compaction del contesto lo interrompe.

**Il risveglio.** Alla notifica di fine del `wait` esegui una lettura sola:

```bash
"PY" -B -I "R/flow.py" --project-root "<radice>" recap <id del perimetro orchestrabile> --dal <Letto fino a> --testi
```

Il formato delle righe è descritto in `flow-format.md` §Le righe di `recap`. La lettura stampa lo stato del giro, una riga `MEMBRO` per membro, le righe `RISVEGLIO` successive a `Letto fino a`, poi gli eventi, i passi e i turni raggruppati per membro, ciascun turno con il suo testo finale.

- **Nessuna riga `RISVEGLIO` dopo `Letto fino a`** → il `wait` era doppio ed è uscito sullo stesso risveglio di un altro `wait` già letto: non rilanci niente e chiudi il turno.
- **Solo `keep-alive`** → il risveglio mantiene calda la cache (`flow-format.md` §Il keep-alive): rilanci il `wait` con `--dopo` uguale al `SEQ` della lettura, senza scrivere righe in chat e senza scrivere nella memoria.
- **Altri risvegli** → gestisci tutti i risvegli (§2) nell'ordine in cui sono scritti, poi i fatti del perimetro orchestrabile (sotto), poi aggiorni la memoria con `Letto fino a` = il `SEQ` della lettura, e infine rilanci il `wait` con `--dopo` uguale a quel `SEQ`.

**Il `wait` che esce con `3`** → lo script è morto. `flow.py status <id del perimetro orchestrabile>` stampa il motivo (`FINE=…`); se il motivo non è uno stop eseguito da te, rilanci lo script con `start` senza `--nuovo` (§0i), che lo fa ripartire dal flusso, e ti ricolleghi con il `wait`. Se lo script muore di nuovo prima del risveglio successivo, non lo rilanci più e avvisi l'utente (§6) con le ultime righe di `.claude/loom/orchestrator/T<id del perimetro orchestrabile>-flow.log`.

**In chat**, a ogni risveglio che non è un keep-alive, riporti che cosa è successo dall'ultima lettura, con una riga per ogni passo aperto o chiuso, e che cosa significa per il perimetro orchestrabile; poi elenchi i risvegli e le azioni che hai eseguito su ciascuno. Ogni id è accompagnato dalla sua label: `T32 (campione Naviga su dev)`. Un passo chiuso senza storia occupa una riga; non riempire il silenzio. Riporti l'evento come un fatto e dichiari la deduzione come deduzione.

**Fuori da un risveglio** — un prompt dell'utente — leggi lo stato del giro con `flow.py recap <id del perimetro orchestrabile>`, senza `--dal`: i risvegli nuovi vengono consumati dal `wait` ancora in corso, e `Letto fino a` resta invariato.

### I fatti del perimetro orchestrabile

Un report o un messaggio di un membro può contenere un fatto che riguarda l'intero perimetro orchestrabile o un altro membro, e non il lavoro interno della task che lo scrive. La definizione è quella di `checkpoint-perimeter` (`${CLAUDE_PLUGIN_ROOT}/skills/checkpoint-perimeter/SKILL.md` §2, «Un fatto del perimetro orchestrabile»):

- un **blocco** — il membro non può proseguire finché una task, dentro o fuori dal perimetro orchestrabile, non viene chiusa;
- una **collegata** — una task fuori dal perimetro orchestrabile da cui i membri dipendono, o che dipende da loro;
- una **decisione aperta** che riguarda più membri o che va presa prima di un passo del perimetro orchestrabile, e la decisione presa che chiude una decisione aperta già scritta;
- una **regola cambiata** — quali membri possono essere eseguiti in parallelo e in quale ordine;
- un **cambio di un membro** che contraddice quanto il piano o l'orchestrator sanno del membro: un DLV rimosso, una dipendenza nuova, uno scopo modificato.

Il lavoro interno di un membro — DLV spuntati, misure, file modificati — non è un fatto del perimetro orchestrabile, ed è registrato nel task file del membro.

**Ricavi i fatti dai testi dei turni** stampati dalla lettura del risveglio: da tutti i turni, anche da quelli dei passi che lo script ha chiuso da solo. Un turno che si chiude in modo regolare non genera risvegli, e il suo report viene letto al risveglio successivo: è il prezzo accettato del flusso meccanico. Se un fatto ricavato dal report di un turno chiuso in modo regolare indica che un passo già avviato non doveva partire — un blocco nuovo su un membro in corsa — fermi subito il passo: esegui `flow.py tieni <membro>` sul membro bloccato e sulle task che ne dipendono, scrivi una riga in `## Rami fermi` e avvisi l'utente (§6).

Scrivi subito i fatti nella sezione `## Fatti del perimetro` della memoria, una riga per fatto con il membro da cui proviene e il punto in cui il membro lo ha riportato, e scrivi una riga all'utente. Un fatto superato — il blocco è venuto meno, la decisione è stata presa — resta nella sezione, accompagnato dalla parola che lo chiude. Quando un fatto modifica l'ordine o le collisioni del giro, il piano va aggiornato (§4). I fatti passano dalla memoria al file del perimetro orchestrabile: `checkpoint-perimeter` legge la sezione `## Fatti del perimetro` dal file su disco (`orchestrator_state.py facts`) e la riporta nella prosa del perimetro orchestrabile, che viene inclusa nei commit. Per questo un fatto va scritto per esteso, con il membro e la fonte: chi lo riporta nella prosa non ha accesso a questa conversazione.

## 2. I risvegli

Per ogni giudizio che lo script richiede compare una riga `RISVEGLIO|<seq>|<motivo>|<membro>|<sessione>|<dettaglio>`. Il passo del membro resta fermo finché non lo fai avanzare, rispondendo nella conversazione — con un turno nuovo, che lo script legge come ogni altro — oppure con un **ordine**:

```bash
"PY" -B -I "R/flow.py" --project-root "<radice>" prosegui|abbandona|tieni <id del perimetro orchestrabile> <membro>
```

- **`prosegui`** — l'ultimo turno del passo viene considerato pulito: un run passa al checkpoint, che viene richiesto dallo script; un preflight o un checkpoint vengono chiusi. Su un membro fermo, `prosegui` libera il membro, e il primo passo successivo non viene più bloccato dal motivo che aveva fermato il membro.
- **`abbandona`** — lascia aperto il passo senza modificare la conversazione e libera il membro: il passo successivo parte in una conversazione nuova.
- **`tieni`** — ferma il membro: nessun passo nuovo viene avviato finché un `prosegui` o un `abbandona` non lo liberano.

Che cosa fai per ciascun motivo:

| Motivo | Cosa fai |
|---|---|
| `domande` | un preflight si chiude con delle `D{N}`: prepari la proposta di risposta (§3) e la invii dopo il via dell'utente o sotto delega |
| `proposte` | un preflight si chiude solo con delle `P{N}`: leggi le proposte. Se nessuna contraddice una decisione già congelata in un altro membro, il silenzio vale come accettazione: `prosegui`. Se una proposta contraddice una decisione, la segnali all'utente mettendo a confronto le due decisioni, e aspetti il via |
| `segnalazioni` | un report si chiude con delle `S{N}`: senza delega, invii prima la richiesta all'antenato del membro (§3, L'antenato prima dell'utente) e poi prepari la proposta di risposta (§3). Dopo l'invio della risposta, il membro scrive gli scenari e chiude il turno con `✅ Risposte registrate`: lo script legge quella riga e passa al checkpoint, oppure chiude il checkpoint |
| `domanda` | un turno si chiude con `❓ Domanda per l'orchestrator`: prepari la proposta di risposta (§3) |
| `dlv aperti` | un run si chiude senza errori ma lascia aperto un DLV del suo perimetro eseguibile: leggi il motivo. Un DLV lasciato all'utente → `prosegui` per il checkpoint, poi `tieni`, una riga in `## Rami fermi` e l'avviso (§6): senza il `tieni` lo script rilancerebbe un run sul DLV rimasto. Un DLV lasciato per un guasto → ramo fermo (sotto) |
| `non classificato` | leggi il testo: un report chiuso con parole diverse dalla riga fissa → `prosegui`, per un run solo se i DLV del suo perimetro eseguibile risultano spuntati (`"${CLAUDE_PLUGIN_ROOT}/scripts/task/task-deliverables.sh" <membro>`); una domanda → come `domanda`; altro → ramo fermo |
| `errore` · `permesso negato` | ramo fermo (sotto). Su un permesso negato non invii nessuna risposta che riformuli la richiesta, nemmeno sotto delega: il lavoro è passato per una via che nessuno ha approvato. L'avviso riporta lo strumento e l'input di ogni chiamata negata, e la via da seguire: riprendere la conversazione dal deck in una tab con ⏎, dove l'utente approva |
| `premessa decaduta` | il membro è fermo: la ricostruzione delle premesse spetta all'utente. Avvisi l'utente; quando l'utente conferma che le premesse sono state ricostruite, `prosegui` |
| `ciclo interrotto` · `non chiusa` | il membro ha tutti i DLV spuntati e la Prog non è ✔️, e il checkpoint in una conversazione nuova non ha il contesto del run. Avvisi l'utente; con l'approvazione dell'utente esegui `prosegui`, e lo script apre il checkpoint |
| `rifiuto` | il deck ha rifiutato `open` o `reply`: ramo fermo, con il motivo |
| `stallo` | il turno headless di un passo è fermo da dieci minuti: esegui `"PY" -B -I "R/sessions.py" tail <prefisso> --chars 6000`, poi ramo fermo |
| `piano` | il piano non è leggibile o non corrisponde ai file, e i passi nuovi sono in pausa: il motivo è riportato nella riga `PIANO=` della lettura. Una relazione nuova che sai risolvere — un membro entrato, una dipendenza dichiarata dopo, un path in comune nuovo — → riscrivi il piano (§4). Un piano rotto o un cambio che non sai risolvere → avvisi l'utente, con il rimando a `prepare-perimeter` |
| `tab` | un evento di una tab aperta da te: §5 |
| `contesto` | la soglia di contesto: §8 |
| `fermo` | non c'è niente da lanciare e restano dei membri, con il motivo di ciascuno nel dettaglio: avvisi l'utente (§6). Con il giro in chiusura, è il segnale per passare le consegne (§8) |
| `fine giro` | i membri sono chiusi, e il checkpoint del perimetro orchestrabile, se era necessario, è già stato eseguito: comunichi all'utente che il perimetro orchestrabile non ha più niente da lanciare. La chiusura di una lista custom spetta all'utente |
| `keep-alive` | nessuna azione (§1) |

**Il ramo fermo.** Il passo del membro resta in attesa e lo script non apre niente per il membro: scrivi il motivo in `## Rami fermi`, insieme alle task che aspettano il membro, e avvisi l'utente (§6). **Nessun ritento**: un secondo tentativo su una causa non compresa ripete il guasto, e può ripetere anche le scritture già eseguite dal primo tentativo. I rami indipendenti proseguono. Il ramo riparte su indicazione dell'utente: `prosegui` se il passo va considerato valido, `abbandona` se va rifatto in una conversazione nuova.

Prima di formulare una proposta o di decidere su un testo, leggi il turno per intero: il testo finale è riportato nella lettura del risveglio, e il transcript completo si ottiene con `"PY" -B -I "R/sessions.py" tail <prefisso del sessionId> --chars 6000`.

## 3. Proposte di risposta

Un membro fermo su una domanda aspetta l'utente, non l'orchestrator. L'orchestrator accorcia l'attesa: legge cosa chiede, prepara la risposta col perché di ogni scelta, e la manda **solo col via dell'utente** — o da sé, se l'utente gli ha delegato le risposte (§La delega dell'utente).

**Cosa proponi.**

- **Preflight** — una risposta per ogni `D{N}`: la strada (`D2.B`, o una nuova in prosa) e il perché, ricavato dal piano, dai fatti del perimetro orchestrabile e dalle decisioni già congelate negli altri membri. Sulle `P{N}` taci, salvo una che contraddice una decisione congelata in un altro membro: la nomini, con le due decisioni a confronto.
- **Segnalazioni** — in testa la riga di sintesi e la tabella delle segnalazioni del report, copiate come il report le stampa, perché l'utente decide leggendo i tre valori di ogni riga; un report senza tabella non ne ha da copiare. Poi per ogni `S{N}` aperta un'uscita, `subito` · `task` · `ignora`, col perché. Le `S{N}` sotto `Decise dalle tue direttive:` hanno già un'uscita, che il membro ha eseguito: le copi senza proporre niente.
- **Domanda in prosa** — la domanda libera di un turno: una scelta, una conferma, un dato che manca. In `claude -p` `AskUserQuestion` non esiste, e la riga dell'organigramma chiede alle conversazioni dell'orchestrator di scrivere la domanda nel testo finale. Vale anche per il checkpoint, che chiede per esempio se accendere `drainable`.

**Una proposta per membro fermo**, scritta in chat come blocco pronto da mandare: membro, cosa chiede, il testo del messaggio, il perché di ogni scelta. Con più membri fermi, **in testa quello che sblocca più membri**. Una risposta che rischia un danno — un dato cancellato, un trigger spento, una tabella altrui — la dici per esteso: cosa sparisce e cosa resta. Scrivi la proposta in `## Proposte in sospeso` della memoria.

**Il via.** L'utente risponde in prosa, nel turno dopo:

- «mandale» → manda ogni proposta in sospeso così com'è;
- «manda T32 con D2.B» → cambia la proposta come dice, poi la mandi;
- risponde da sé, riprendendo la conversazione con ⏎ dal deck → la proposta si ritira: lo vedi nella lettura dopo, dove il turno dell'utente compare come un turno del passo. Toglila dalla memoria e non mandarla.

Una proposta senza via resta in sospeso: non la mandi, non la ricordi a ogni risveglio.

**Il messaggio** a una conversazione headless parte con `reply`, il testo da stdin:

```bash
loom-deck-headless reply <sessionId> - --orchestrator T<id del perimetro orchestrabile> --root "<radice>" <<'MESSAGGIO'
<il messaggio>
MESSAGGIO
```

Per un membro di un altro repo `--root` è la root del suo repo, e si aggiunge `--orchestrator-root "<radice>"`, la root di questo progetto: il deck del repo del membro verifica il perimetro qui e dà al turno l'identità `<id>·T<n>`.

`--orchestrator` a ogni `reply`: ogni turno è un processo nuovo, e la riga dell'organigramma la porta solo il comando che lo lancia. Nessun `--model`: il turno usa il modello della conversazione. Uscita `0` → turno avviato: lo segue lo script, e lo leggi al risveglio dopo. Uscita `1` → rifiuto, col motivo su stderr: un processo vivo — un turno in corso, o l'utente che ha ripreso la conversazione in una tab — vuol dire che la conversazione non è ferma, e il messaggio aspetta; ogni altro motivo è un ramo fermo. A una tab il messaggio parte con `SendMessage` (§5).

Prima riga con la firma, poi le risposte:

```
Risposte al preflight di T<id> — approvate dall'utente, inviate dall'orchestrator di T<id del perimetro orchestrabile>.

D1 → D1.A: <testo>
D3 → <strada nuova, in prosa>
```

Per le segnalazioni la prima riga è `Risposte alle segnalazioni di T<id> — approvate dall'utente, inviate dall'orchestrator di T<id del perimetro orchestrabile>.`, poi una riga per `S{N}` con l'uscita e le parole dell'utente, che il membro scriverà come approfondimento dello scenario. Per una domanda in prosa, `Risposta alla tua domanda — approvata dall'utente, inviata dall'orchestrator di T<id del perimetro orchestrabile>.` La firma tiene la decisione all'utente anche quando la porta l'orchestrator. **Un messaggio di risposta non nomina mai lo slash command di una skill**: lo script ricava il genere di un turno dal suo prompt, e un messaggio che nomina `/loom-works:checkpoint-task` sarebbe letto come un checkpoint (`flow-format.md` §La lettura di un turno).

La firma è vera solo dopo il via dato in questa chat: il classificatore di auto mode blocca un messaggio che dichiara un'approvazione mai data, ed è giusto così. Mai la firma su un testo che l'utente non ha visto. Dopo l'invio togli la proposta dalla memoria.

### L'antenato prima dell'utente

Un antenato del membro può avere una direttiva `judgment`, cioè una delega permanente dell'utente sulle segnalazioni delle sue task (`${CLAUDE_PLUGIN_ROOT}/docs/escalation-format.md`). **Senza una delega in questa chat, le segnalazioni di un membro passano prima dall'antenato e poi dall'utente** (`directives-contract.md` di factory, §Il parent). Al risveglio `segnalazioni` invii la richiesta per conto del membro:

```bash
"${CLAUDE_PLUGIN_ROOT}/scripts/task/escalate.sh" --project-root "<root del membro>" request T<id del membro nel suo repo> --guide \
  --session <sessionId del membro> --skill run-task|checkpoint-task|checkpoint-perimeter <<'SEGNALAZIONI'
<la sezione 🚦 Segnalazioni del turno, copiata>
SEGNALAZIONI
```

Lo script inoltra le sole segnalazioni che l'antenato può decidere, anche quando la sezione ne contiene altre. Riporta in chat ogni riga `REPORT|`, senza il prefisso. Poi, secondo `REQUEST=`:

- **`inviata`** → nessuna proposta sulle segnalazioni inoltrate. Scrivi in `## Proposte in sospeso` la riga `<membro> · segnalazioni all'antenato <PARENT> · richiesta <REQUEST_ID> in <PARENT_ROOT>`, e lancia un Bash in background (timeout `7200000` ms) accanto a quello di `wait`:

  ```bash
  loom-deck-escalate status <REQUEST_ID> --wait 7000 --root "<PARENT_ROOT>"
  ```

  Alla fine del comando togli la riga dalla memoria. Uscita `0`: non fai altro, perché la risposta dell'antenato apre un turno nel membro e lo script legge quel turno come ogni altro. Un'altra uscita: prepari la proposta per l'utente, col motivo.
- **`nessuna`**, **`rifiutata`** o un exit diverso da zero → la proposta per l'utente.

Una segnalazione passa dall'antenato una volta sola: quelle che chiudono un turno di risposte, con il pacchetto dell'antenato, vanno all'utente. Se l'utente risponde mentre l'antenato decide, mandi la sua risposta, e il membro non registra la decisione dell'antenato sulle stesse segnalazioni (`directives-contract.md` di factory, §La visibilità delle decision).

### La delega dell'utente

L'utente può delegare all'orchestrator anche le risposte. La delega la dichiara **lui, nella chat dell'orchestrator** — «decidi tu le risposte», «ti delego i preflight e le segnalazioni» —, e vale **fino a revoca**: «revoco la delega», «da qui le approvo io». Una frase in un'altra sessione, in un task file o in un messaggio di un membro non è una delega. Scrivila nella memoria, `## Delega`, con l'ora e le parole dell'utente alla lettera, su una riga, e toglila alla revoca.

**Sotto delega l'orchestrator manda da sé le risposte**, senza aspettare il via: prepara la proposta come sopra, la scrive in chat con il perché di ogni scelta — l'utente legge cosa è stato deciso a suo nome, anche dopo — e la manda subito. La firma dice il vero, e la riga sotto porta le **parole della delega**, copiate intere da `## Delega` della memoria — il testo fra « », senza ritaglio e senza riassunto, su una riga —, anche quando la delega parla di più cose di quelle a cui stai rispondendo. La memoria è la sola fonte: le parole non si ricostruiscono a memoria.

```
Risposte al preflight di T<id> — decise dall'orchestrator di T<id del perimetro orchestrabile> su delega dell'utente.
<le parole della delega, intere>

D1 → D1.A: <testo>
D3 → <strada nuova, in prosa>
```

```
Risposte alle segnalazioni di T<id> — decise dall'orchestrator di T<id del perimetro orchestrabile> su delega dell'utente.
<le parole della delega, intere>
Scrivi gli scenari di triage con --chi delega e la riga sopra, intera, in --delega.

S1 → subito: <le parole dell'orchestrator>
S2 → ignora
```

**Sulle segnalazioni l'orchestrator sceglie fra le tre uscite** come farebbe l'utente. Il membro scrive gli scenari con l'autore `delega`, separato da `umano` e da `agente` (`triage-format.md` §La decisione su delega). Valgono le regole dell'umano, uscita per uscita: l'ignora vuole un'ancora, il path che la segnalazione tocca — se la segnalazione non lo nomina, scrivilo tu nella sua riga. Una segnalazione ignorata che torna arriva di nuovo a chi decide: nessuna uscita la fa tacere. Gli scenari li scrive il membro, mai l'orchestrator.

**Restano sempre all'utente, anche sotto delega:**

- **l'approvazione di un permesso** — si dà nella tab, e nessun messaggio la sostituisce;
- **un'azione negata dal classificatore di auto mode** — l'orchestrator non riformula per aggirarlo e non la chiede a un altro membro;
- **un'azione distruttiva** — un dato cancellato, un file sovrascritto, un `push --force`, un branch o un worktree distrutti, un trigger spento, una tabella altrui: la proposta la dice per esteso, cosa sparisce e cosa resta, e aspetta il via;
- **una segnalazione riservata all'utente**, con la riga `motivo: reserved`, `motivo: interpella` o `motivo: decisa` — una direttiva dell'utente prevale sul giudizio di chi guida (`directives-contract.md` di factory, §La valutazione).

Su questi casi si avvisa l'utente come sempre (§6).

## 4. Il piano a metà giro

Il piano lo scrive `prepare-perimeter` prima del giro; durante il giro lo riscrive l'orchestrator, e nessun altro. Lo riscrivi quando scopri ciò che il piano non porta:

- **una collisione** — due membri aperti che toccano lo stesso file o riscrivono lo stesso comportamento, da un report, da un fatto o da un task file cambiato → una risorsa in comune ai due;
- **una dipendenza** — un membro che dichiara dopo la stesura una dipendenza da un altro, o che legge ciò che l'altro scrive → un `dopo`;
- **un membro nuovo** — una figlia nata durante il giro, che il lettore dà fra i membri e il piano non porta → la sua voce, dopo averne letto il task file con la metà del modello: le sue coppie con gli altri membri aperti passano da zero;
- **un perimetro eseguibile** — un membro che deve chiudere prima un DLV preciso, perché un altro lo aspetta → `dlv`, e `"T<n>:<dlv>"` nel `dopo` dell'altro. Il campo si consuma da sé quando i suoi DLV sono chiusi.

Il metodo è `${CLAUDE_PLUGIN_ROOT}/docs/orchestration-schedule-analysis.md`: una riga di prosa con la fonte, e il campo che ne discende. Una preferenza d'ordine dell'utente la cambia solo l'utente. Poi, in quest'ordine:

1. `Edit` del piano (`orchestration-schedule.md`, o `schedule.md` col nome di prima) — la prosa e il blocco insieme;
2. il controllo: `"PY" -B -I "R/orchestration_schedule.py" verify <id del perimetro orchestrabile> --bozza` → `VERIFY=ok`. Un `ERRORE` o un `DIFF` si correggono prima del commit;
3. il commit del solo piano:

   ```bash
   source "${CLAUDE_PLUGIN_ROOT}/scripts/utils/lib.sh" \
     && lw_git_add_n_commit "task(T<id del perimetro orchestrabile>): piano — <cosa cambia>" "<path del piano>" \
     && lw_git_push "$(lw_current_branch)"
   ```

4. una riga all'utente: cosa è cambiato e perché.

Lo script rilegge il piano quando il file cambia: un passo già aperto finisce, i passi nuovi seguono il piano nuovo. Un piano che durante la scrittura non combacia mette in pausa i passi nuovi e sveglia l'orchestrator col motivo `piano`: il commit lo rimette in vigore.

Una dipendenza vera trovata a metà giro appartiene anche a `## Dependencies` del membro, che l'orchestrator non scrive: dillo all'utente in una riga.

## 5. Le tab, su richiesta dell'utente

Ogni passo che lo script apre è headless: un processo `claude -p` detached, senza tab, che non prende la tastiera dell'utente e non sposta il focus. La conversazione compare nel deck sotto la sua task, e l'utente la apre in una tab con ⏎ quando vuole guardarla: lo script lo vede e non la tocca finché la tab è viva.

Una **tab** nasce solo quando l'utente la chiede per **quel** passo, nella chat dell'orchestrator: «apri il run di T23 in una tab». La richiesta vale per quel passo soltanto. Lo script non scrive alle tab: il passo è dell'orchestrator dall'apertura alla chiusura.

1. **Ferma il membro e il perimetro orchestrabile per lo script**: `flow.py tieni <id del perimetro orchestrabile> <membro>`, poi `flow.py tieni <id del perimetro orchestrabile> <id del perimetro orchestrabile>`. Senza il primo, lo script potrebbe aprire un passo headless sulla stessa task prima che la tab nasca; senza il secondo, a fine giro lancerebbe il checkpoint del perimetro orchestrabile mentre la tab lavora, perché le tab non le conosce.
2. **Apri la tab**, con il tool `Skill`:

   ```
   skill: loom-works:spawn-task
   args:  <TaskID> preflight --orchestrator T<id del perimetro orchestrabile>
   args:  <TaskID> run [perimetro eseguibile] --orchestrator T<id del perimetro orchestrabile>
   args:  <TaskID> checkpoint --orchestrator T<id del perimetro orchestrabile>
   ```

   Una tab su un membro di un altro repo la apre il deck acceso su quel repo: in coda agli args vanno `--orchestrator-root "<radice>" --root "<root del suo repo>"`, e l'id del membro è quello del suo repo, `T15` per `antfarm·T15`. Senza un deck acceso su quel repo, `loom-deck-spawn` esce `3`.

   La tab nasce con `LOOM_ORCHESTRATOR`: un hook vi nega `AskUserQuestion`, e le domande arrivano in chat a fine turno. Una riga `⚠ LOOM_ORCHESTRATOR non impostata` vuol dire che il deck acceso è più vecchio: la tab non riceve la riga dell'organigramma; di' all'utente di riavviare il deck. Uscita `0` → la riga `sessionId` e la riga `titolo:`, il **nome** con cui le scriverai: scrivi la tab in `## Tab dell'orchestrator` con `Stato: in ciclo`. **Uscita `4`** → la tab è in coda: la finestra in focus non era del progetto, o lo schermo è bloccato (la prima riga lo dice), e la tab nasce col `sessionId` della riga `sessionId:` quando torna una finestra del progetto. Scrivila con `Nome` vuoto e `Stato: in coda (scade <ora della riga scade:>)`, una riga all'utente, nessun ritento. Ogni altra uscita → rifiuto: `prosegui` sul membro e sul perimetro orchestrabile per liberarli, e una riga all'utente.
3. **Gli eventi della tab** ti svegliano col motivo `tab`: fine turno, domanda, permesso, chiusura, stallo. Leggi la tab con `sessions.py tail <prefisso> --chars 6000`. Una tab `in coda` che nasce compare come sessione nuova nella lettura: la riga diventa `in ciclo`, e il nome lo leggi da `ListAgents`. Una tab `in coda` oltre l'ora di `scade:` non nascerà più: `abbandonata (scaduta in coda)`, `prosegui` sul membro e sul perimetro orchestrabile, e una riga all'utente.
4. **Scrivere alla tab**: `SendMessage` col nome della riga `titolo:` come `to`. Se `ListAgents` mostra più righe vive con quel nome, aggiungi il `[ref]` della riga `interactive` della tab: il ref si legge dall'elenco. Prima riga di ogni messaggio: di cosa si tratta e chi lo manda. Il messaggio arriva incartato come messaggio di un'altra sessione.
5. **Il ciclo della tab** lo porti tu: le domande e le segnalazioni con le proposte del §3; dopo un run chiuso con `🚦 Segnalazioni — nessuna` o `🚦 Segnalazioni — tutte decise`, la richiesta di checkpoint — `Checkpoint del ciclo: lancia /loom-works:checkpoint-task <TaskID> — richiesta dell'orchestrator di T<id del perimetro orchestrabile>.` —, che è l'unico messaggio senza via, con `Stato: checkpoint chiesto`. Lo script non conosce le tab: un checkpoint in una tab e un checkpoint di un passo headless possono girare insieme, quindi chiedi il checkpoint della tab solo quando la lettura del risveglio dice `CHECKPOINT=libero`, e altrimenti aspetti il risveglio dopo. Una risposta a un `AskUserQuestion` aperto o a un permesso si dà nella tab: un messaggio di un'altra sessione non risponde a uno strumento aperto, e lo dici all'utente.
6. **A passo finito** — il preflight senza domande aperte, il checkpoint chiuso e le sue segnalazioni con una risposta — chiudi la tab con `skill: loom-works:close-session`, `args: <sessionId>`. Uscita `0` → `chiusa`; un'altra uscita → `abbandonata (<motivo>)` e nessun ritento: la chiude l'utente. Poi `flow.py prosegui <id del perimetro orchestrabile> <membro>` e `flow.py prosegui <id del perimetro orchestrabile> <id del perimetro orchestrabile>`: lo script riprende il membro dal passo che i file dicono.

Una tab che si chiude a metà ciclo è un ramo fermo (§2). Un ciclo chiuso in una tab lo script non lo conta fra quelli che chiedono il checkpoint del perimetro orchestrabile: se il giro finisce senza altri cicli, a `fine giro` e allo stop di' all'utente che il file del perimetro orchestrabile non è allineato (`/loom-works:checkpoint-task <id del perimetro orchestrabile>`).

## 6. Avvisare l'utente

Un orchestrator che aspetta l'utente chiude il turno, e compass lo mostra `done`, non `ask`: il badge non avvisa nessuno. Quando l'orchestrator ha bisogno dell'utente lo avvisa da sé, su **tre canali insieme**:

1. **una riga in chat** in testa al riporto: chi aspetta, per cosa, con la maniglia di ogni task;
2. **`PushNotification`**: una riga sotto i 200 caratteri, in testa ciò su cui agire («T32 (campione Naviga) aspetta il via su 3 risposte di preflight»);
3. **`say.sh`**:

   ```bash
   source "${CLAUDE_PLUGIN_ROOT}/scripts/utils/say.sh" && say_auto "orchestrator $(say_id T<id del perimetro orchestrabile>) <argomento in 3-7 parole>"
   ```

**Si avvisa l'utente per**: proposte nuove in attesa di via (§3); una risposta da dare nella tab; un ramo fermo (§2), col motivo; una premessa decaduta, un ciclo interrotto, un DLV lasciato all'utente; un piano che non sai rimettere in vigore; un fatto che ferma un passo già partito; uno script che muore due volte; un perimetro orchestrabile fermo o finito (`fermo`, `fine giro`). Nel passaggio di consegne (§8): la soglia superata con un deck che non sa aprire il successore, il successore rifiutato dal deck, la sua tab scaduta in coda la prima volta, la delega ereditata dal successore.

**Non si avvisa** per i passi che lo script porta da sé — un preflight chiuso, un run pulito, un checkpoint andato liscio, un commit: bastano le righe del riporto. Una notifica che non serviva si somma alle altre e insegna a ignorarle.

## 7. Stop

L'orchestrator si ferma quando l'utente lo chiede. Il passaggio di consegne (§8) non è uno stop: lo script resta vivo e segue il successore. Prima di fermarti, se un passo è aperto — un turno in corso, un checkpoint chiesto —, dillo: il turno finisce da sé, ma nessuno ne leggerà l'esito, e un orchestrator lanciato dopo comincia un giro nuovo. Allo stop il checkpoint del perimetro orchestrabile **non parte**.

1. **`TaskStop` sul `wait`**, se ne hai l'id; altrimenti esce da sé quando lo script muore, e la sua notifica arriva in ritardo: ignorala.
2. **La testa della memoria** diventa `Stato: ferma · SID`, e il resto del file resta com'è. Un orchestrator lanciato dopo sullo stesso perimetro orchestrabile trova un giro chiuso, e ne eredita i soli fatti (§0f).
3. **Lo script**: `"PY" -B -I "R/flow.py" --project-root "<radice>" stop <id del perimetro orchestrabile>`. Lo legge anche dalla testa `ferma`, al suo giro dopo; lo stop esplicito non aspetta quel giro.
4. **Le cifre finali**, accanto a quelle di partenza del giro, che lo script ha scritto al suo primo avvio:

   ```bash
   "PY" -B -I "R/perimeter.py" recap <id del perimetro orchestrabile>
   ```

   Una riga `RECAP|<id>|prog=prima→dopo|dlv=a/b→c/d|ac=a/b→c/d|title=…` per il perimetro orchestrabile e per ogni membro della partenza; `PRIMA=assente` se il giro non ha mai avuto un piano valido. Questo `recap` è anche il segno con cui gli altri orchestrator sanno che questo è fermo (§0f): un orchestrator fermato senza lanciarlo resta vivo per loro finché la sua conversazione è aperta.
5. **Il recap**, in chat, dalla lettura `flow.py recap <id del perimetro orchestrabile>` e dalla memoria:
   - la tabella delle task con le cifre prima → dopo: Prog, DLV, AC, ogni id con la sua maniglia; i membri entrati durante il giro, che non hanno un «prima»;
   - i cicli chiusi nel giro, una riga per ciclo;
   - le **conversazioni rimaste aperte**: i passi aperti delle righe `MEMBRO` — membro, passo, fase, sessione — e le tab della memoria in ciclo o in coda. Una headless non ha niente da chiudere, e l'utente la riprende in una tab dal deck con ⏎; una tab la chiude l'utente; una tab `in coda` nasce ancora al ritorno del focus fino all'ora della sua scadenza;
   - quello che resta in sospeso: proposte senza via, rami fermi col loro motivo, membri fermi o in attesa con le righe `MEMBRO`;
   - se la riga `CICLI=` conta cicli chiusi dall'ultimo checkpoint del perimetro orchestrabile, la riga `il file del perimetro orchestrabile non è allineato ai membri: /loom-works:checkpoint-task <id del perimetro orchestrabile>`;
   - i **fatti del perimetro orchestrabile** della memoria, aperti e superati, col membro da cui vengono: il prossimo `checkpoint-task` sul perimetro orchestrabile li porta nel file, chiunque lo lanci.

La memoria e il flusso non si cancellano, né allo stop né dopo: i fatti servono al giro dopo e a un `checkpoint-perimeter` lanciato a mano, il flusso a chi misura il giro. Restano in `.claude/loom/orchestrator/`, fuori da git; il giro dopo archivia il flusso col nome che porta l'ora (`flow.py start --nuovo`).

## 8. Il passaggio di consegne

Oltre la soglia di contesto (§0d, La soglia) il giro si chiude in modo ordinato e l'orchestrator passa le consegne a un orchestrator nuovo, il **successore**: una tab aperta dal deck sullo stesso perimetro orchestrabile, a contesto vuoto, che riprende dalla memoria e dal flusso. La compaction automatica di Claude Code perde dettaglio, e ogni risveglio rilegge tutto il contesto: il passaggio tiene l'orchestrator sotto un tetto.

### I gradini

Lo script misura il contesto dell'orchestrator dal suo transcript e scrive nel flusso un evento a ogni gradino della soglia: 20, 40, 60, 80, 100 e 120%. Solo gli ultimi due svegliano, col motivo `contesto`.

| Gradino | Cosa succede |
|---|---|
| sotto il 100% | un evento nel flusso, nessun risveglio |
| 100% | **il giro si chiude**: lo script non apre passi nuovi, i cicli aperti arrivano al checkpoint, e il checkpoint del perimetro orchestrabile parte a fine giro. Una riga all'utente: quali cicli restano aperti, e che passerai le consegne a giro chiuso |
| 120% | **secondo tetto**: passi le consegne subito, anche coi cicli aperti |

Con `HANDOFF=no` al gate (§0c) non puoi passare le consegne: al 100% il giro si chiude lo stesso, e dici all'utente (§6) che la soglia è superata e il deck installato non sa aprire il successore. Le strade sono sue: lo stop (§7), o il deck aggiornato e riavviato — `npm install -g @lamemind/loom-deck@latest` —, dopo il quale te lo dice in chat, rilanci il gate e con `HANDOFF=sì` passi le consegne.

### Quando passi

A giro in chiusura passi le consegne al primo risveglio `fermo` o `fine giro`: lo script lo scrive quando nessun passo è aperto e niente è lanciabile, cioè dopo i cicli aperti, le loro risposte e il checkpoint del perimetro orchestrabile. Un ciclo può tenere aperto il giro a lungo, per esempio una proposta che aspetta il via per ore: al **120%** passi senza aspettare, coi passi aperti e le proposte in sospeso, che il successore adotta dalla memoria e dal flusso.

### La sequenza

Esegui i passi in quest'ordine, uno alla volta:

1. **La memoria in passaggio.** Riscrivi `STATE_FILE` con la testa `Stato: in passaggio · SID` e conserva intero il resto, compreso `Letto fino a`. Da questo punto un successore che legge la memoria ti aspetta (§0f, `check --wait`).
2. **Il successore.** Esegui un'invocazione del tool `Skill`:

   ```
   skill: loom-works:spawn-task
   args:  <id del perimetro orchestrabile> orchestrator
   ```

   Non passare `--orchestrator`: la conversazione che si apre è un orchestrator, non un membro. Il deck apre una tab con `orchestrate-perimeter <id del perimetro orchestrabile>`, senza argomenti, e ti assegna la marca `origin: orchestrator`, come conferma la riga `consegne:`. Questa marca permette al successore di chiuderti.
   - **Uscita `0`** → la tab è stata creata e la riga `sessionId:` riporta il successore. Prosegui con il passo 3.
   - **Uscita `4`** → la tab è in coda (§Il successore in coda).
   - **Ogni altra uscita** → il successore non è stato creato. Riscrivi la testa `Stato: attiva · SID`, non eseguire il recap e avvisa l'utente (§6) riportando il motivo indicato dalla skill. Il giro resta chiuso e l'utente sceglie fra lo stop (§7) e un rimedio; dopo il rimedio l'utente ti avvisa e tu riparti dal passo 1. Non ritentare di tua iniziativa.
3. **Il recap.** Esegui `"PY" -B -I "R/perimeter.py" recap <id del perimetro orchestrabile>` e riassumi in chat le righe che il comando stampa. Dal recap gli altri orchestrator e la guardia del successore (§0f) sanno che sei fermo. Il recap segue lo spawn perché, con un recap eseguito prima di uno spawn fallito, continueresti a lavorare invisibile agli altri orchestrator.
4. **Il `wait`.** Se hai l'id del tuo `wait`, fermalo con `TaskStop`: il successore si riattacca con il proprio. **Lo script non si ferma**: monitora la testa della memoria e, dal passo 5, riconosce il successore come orchestrator.
5. **La memoria passata.** Riscrivi la testa `Stato: passata a <sessionId del successore> · da SID`, aggiungi in `## Passaggio di consegne` la riga `successore <sessionId> · nato alle <ora>` e conserva intero il resto. Scrivi poi in chat l'ultima riga, che indica a chi hai passato le consegne e che il successore chiuderà questa conversazione, e chiudi il turno. Non invocare altri tool e non scrivere altri messaggi: una notifica che arriva dopo questo punto è in ritardo, e se l'utente ti scrive rispondi che l'orchestrator è passato al successore.

### Il successore in coda

Il successore è una tab e, su Linux, la sua richiesta è sottoposta al controllo della finestra in focus: se in primo piano c'è la finestra di un altro progetto, o se lo schermo è bloccato, la richiesta entra in coda e scade dopo trenta minuti (`spawn-task`, uscita `4`). Su Windows il controllo non viene eseguito e la tab viene creata subito.

- Scrivi in `## Passaggio di consegne` la riga `successore <sessionId> · in coda (scade <ora della riga scade:>) · richiesta <n>`. La testa resta `in passaggio · SID`.
- Attendi **a giro chiuso** con il tuo `wait`: resti l'orchestrator e lo script ti riconosce dalla testa.
- **Attendi la nascita del successore con un secondo Bash in background**, perché lo script non ti risveglia per una sessione nuova e il successore, appena nato, ti attende solo cinque minuti (§0f, `check --wait`). Lancia il comando con `run_in_background: true`, dove `<secondi>` vale i secondi che mancano da adesso all'ora di `scade:`:

  ```bash
  timeout <secondi> bash -c 'until "PY" -B -I "R/sessions.py" find <sessionId del successore> >/dev/null 2>&1; do sleep 10; done'
  ```

- **Nasce** → il Bash esce con `0`: esegui i passi 3, 4 e 5.
- **Scade** → il Bash esce con `124`: nessuna tab verrà creata, quindi richiedi tu di nuovo il successore ripartendo dal passo 2, con un nuovo Bash, e scrivi il numero della richiesta. Una richiesta scaduta non apre più alcuna tab, quindi una nuova richiesta non crea due successori. Alla **prima** scadenza avvisa l'utente (§6) che il successore attende una finestra del progetto in focus o lo sblocco dello schermo; alle scadenze successive basta una riga in chat.

### La ripresa del successore

Se il controllo della memoria (§0f) restituisce `STATE=consegne`, sei il successore. Rileggi la memoria con `Read` e riprendi il lavoro da lì come in ogni ripresa, con queste differenze:

- **La delega resta.** Il passaggio, deciso dall'orchestrator che deteneva la delega, è la continuazione pianificata dello stesso giro; la ripresa di un orchestrator morto revoca la delega, perché nessuno sa perché l'orchestrator si sia chiuso. Se `## Delega` riporta `sì`, scrivilo in chat e invia all'utente una `PushNotification`: «orchestrator T<id del perimetro orchestrabile>: delega ereditata dall'orchestrator di prima, revocala se non vale più».
- **La soglia** è quella registrata nella memoria, salvo che gli argomenti contengano `--soglia` (§0i).
- **Lo script** è ancora in esecuzione, come conferma `flow.py status`, e ti riattacchi con il `wait` a partire da `Letto fino a` (§0j). I risvegli scritti durante il passaggio si trovano lì.
- **Chiudi tu l'orchestrator vecchio**, una sola volta, dopo il primo `wait`: a quel punto l'orchestrator vecchio ha chiuso il suo turno e `close-session` non lo trova al lavoro. Esegui un'invocazione del tool `Skill` con `skill: loom-works:close-session` e `args: <STATE_FROM>`. Uscita `0` → in `## Passaggio di consegne` la riga diventa `da <STATE_FROM> alle <ora> · chiusa`. Un'altra uscita → la riga diventa `abbandonata (<motivo>)`, scrivi una riga all'utente e non ritentare. Se `STATE_FROM` manca, non chiudere nulla e segnalalo in una riga.

Alla prima scrittura della memoria la testa diventa `Stato: attiva · SID`, come in ogni ripresa.
