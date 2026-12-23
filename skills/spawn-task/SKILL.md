---
name: spawn-task
description: Chiede al deck attivo sul progetto di aprire una nuova conversazione su una task (preflight, run di tutti i DLV o di un perimetro eseguibile, recap, checkpoint, l'orchestrator successore in un passaggio di consegne), come se l'utente premesse il tasto nel deck. Gestisce una task per invocazione, senza domande né conferme. Da invocare quando una conversazione deve avviare un piano già approvato, per esempio la conversazione di un'epica: «lancia il preflight di T12», «apri il run dei DLV 1-3 di T14».
argument-hint: "<TaskID> <kind> [perimetro eseguibile] [--model <modello>] [--effort <livello>] [--note <testo>] [--orchestrator <id del perimetro orchestrabile>]"
---
Argomenti:
~~~human
$ARGUMENTS
~~~

## Cosa fa, e cosa non fa

Lo spawn resta compito del **deck**: la skill è un client. Il deck acceso sul progetto ascolta su un endpoint locale (una named pipe su Windows, un socket Unix su Linux, con un indirizzo per progetto) e avvia la conversazione con lo stesso percorso del tasto: registra il binding della task nel sidecar prima di aprire la tab, fissa il `--session-id`, imposta il titolo e sceglie il modello e l'effort con l'override di progetto. Senza un deck acceso sul progetto non viene avviata nessuna conversazione.

**Un'invocazione, uno spawn.** Più spawn richiedono più invocazioni, una dopo l'altra. Durante l'esecuzione della skill non poni domande, non chiedi conferme e non redigi piani: la conferma è già avvenuta nella conversazione che invoca la skill. Chi orchestra decide, a monte, quali task possono essere eseguite in parallelo sullo stesso branch e in che ordine, e la skill non lo controlla.

## 1. Componi la riga

Dagli argomenti ricavi, nell'ordine:

- **`<TaskID>`** — `T` più il numero.
- **`<kind>`** — uno di `preflight` · `run` · `recap` · `recap-task` · `recap-epic` · `checkpoint` · `none` (`none` apre la task senza prompt) · `orchestrator`, che è ammesso solo per il passaggio di consegne (§Il kind `orchestrator`).
- **`[perimetro eseguibile]`** — solo con `run`: i DLV nella grammatica di `run-task`, scritti in **un token solo** senza spazi (`2`, `1,3-5`). Se è assente, vale per tutti i DLV aperti. «DLV da 1 a 3» diventa `1-3`.
- **`--model <modello>`** e **`--effort <livello>`** — solo se l'utente li nomina. Il modello è un id completo, per esempio `claude-opus-5-6`, oppure un alias come `opus`; il livello è `low` · `medium` · `high` · `xhigh` · `max`. Quando uno dei due è assente, vale il valore che il deck userebbe con il tasto.
- **`--note <testo>`** — la nota del titolo della tab, solo se l'utente la detta. Se è assente, vale il titolo dell'azione.
- **`--orchestrator <id del perimetro orchestrabile>`** — l'id dell'epica o della lista custom dell'orchestrator che chiede lo spawn, solo quando chi invoca è un orchestrator (`orchestrate-perimeter`) e lo dichiara. Se è assente, non c'è nessun orchestrator. Il flag non va mai usato con il kind `orchestrator`: la conversazione che viene avviata è a sua volta un orchestrator, e il deck scarterebbe la dichiarazione.

Quando gli argomenti non si traducono in questa forma (un kind fuori elenco, un perimetro eseguibile con un kind diverso da `run`, un prompt libero), riporta che cosa manca ed esci, senza invocare nessun comando: la skill non ha un prompt libero, e una tua interpretazione avvierebbe una conversazione diversa da quella chiesta.

### Il kind `orchestrator`

Con questo kind il deck avvia un **orchestrator nuovo** sul perimetro orchestrabile, cioè su un'epica o su una lista custom, come con il tasto `direct`: nella tab viene lanciato l'orchestrator (`orchestrate-perimeter <id>`) con il modello e l'effort dell'attività `orchestrator`. Questo kind viene chiesto solo da un orchestrator che passa le consegne al successore (`orchestrate-perimeter`, §Il passaggio di consegne), dalla propria conversazione:

```bash
loom-deck-spawn <id del perimetro orchestrabile> orchestrator
```

Il comando non riceve nessun perimetro eseguibile e nessun `--orchestrator`. Nella richiesta è incluso il `sessionId` della conversazione da cui parte lo spawn: `loom-deck-spawn` legge il `sessionId` dal proprio ambiente (`CLAUDE_CODE_SESSION_ID`), e il valore non va passato come argomento. Quando il successore è stato annunciato, il deck scrive su quel `sessionId` la marca `origin: orchestrator` nel suo sidecar. Grazie a questa marca il successore può chiudere con `close-session` l'orchestrator che chiede, anche se l'utente l'aveva aperto a mano: una conversazione marca solo sé stessa. Il deck rifiuta il kind su una task che non è un perimetro orchestrabile, e rifiuta una richiesta senza il `sessionId` di chi chiede; `loom-deck-spawn` esce con `2` se l'ambiente non lo contiene.

## 2. Chiedi lo spawn

Dalla project root, esegui una chiamata sola:

```bash
loom-deck-spawn <TaskID> <kind> [perimetro eseguibile] [--model <modello>] [--effort <livello>] [--note '<testo>'] [--orchestrator <id del perimetro orchestrabile> [--orchestrator-root <dir>]] [--root <dir>]
```

La nota va scritta fra apici singoli.

**`--orchestrator`** assegna alla conversazione la sua posizione nell'organigramma: la conversazione viene avviata con `LOOM_ORCHESTRATOR=<id del perimetro orchestrabile>` nell'ambiente, l'hook `SessionStart` le comunica che le domande vanno scritte in chat a fine turno, dove l'orchestrator le legge, e un hook `PreToolUse` le nega `AskUserQuestion`, che l'orchestrator non può chiudere. Il sidecar del deck registra l'id del perimetro orchestrabile e la sessione dell'orchestrator: `loom-deck-spawn` legge la sessione dal proprio ambiente, e la sessione non va passata come argomento. Il deck rifiuta un orchestrator che non è un'epica né una lista custom del progetto. Per un membro di un altro repo la richiesta va inviata al deck acceso su quel repo (`--root <root del suo repo>`), e `--orchestrator-root <dir>` indica la root del progetto del perimetro: il deck verifica lì il perimetro, e la conversazione viene avviata con `LOOM_ORCHESTRATOR=<id>·T<numero>`, dove l'`id` è quello del progetto del perimetro (`${CLAUDE_PLUGIN_ROOT}/docs/perimeter-format.md` §L'esecuzione nel repo del membro). Nessuna regola di permesso accompagna il comando: fuori da auto mode Claude Code chiede conferma a ogni spawn, e questo comportamento è voluto, perché con lo spawn viene avviata una sessione con il `permissionMode` del progetto e con il prompt del catalogo, `run` compreso.

## 3. Riporta l'esito

Riporta l'esito secondo l'uscita del comando, senza ritentare:

| Uscita | Esito | Cosa scrivi |
|---|---|---|
| `0` | tab aperta | le righe di stdout così come sono: `sessionId`, task, kind, modello ed effort, prompt, titolo, comando in-tab, la riga `orchestrator:` quando l'orchestrator è impostato, la riga `consegne:` con il kind `orchestrator`, e le righe `⚠` quando sono presenti |
| `1` | il deck ha rifiutato o non ha risposto | il motivo da stderr così com'è (task assente, DLV chiusi, inesistenti o senza id, spawn disattivato sulla piattaforma, finestra del progetto non in focus con un compass senza la coda) |
| `2` | errore d'uso | il messaggio da stderr: la riga composta al passo 1 era sbagliata |
| `3` | nessun deck in ascolto sul progetto | che il deck deve essere acceso sul progetto, o aggiornato: l'endpoint esiste da `loom-deck` 0.87.0 |
| `4` | in coda: la tab non esiste ancora | le righe di stdout così come sono: `⏳ in coda`, `sessionId`, task, kind, modello ed effort, prompt, la riga `orchestrator:` quando l'orchestrator è impostato, `scade:`. La conversazione verrà avviata con quel `sessionId`; con il kind `orchestrator` la marca `origin: orchestrator` viene scritta in quel momento, allo spawn vero |
| `127` | `loom-deck-spawn` non trovato | che il deck installato è più vecchio dell'endpoint: `npm install -g @lamemind/loom-deck@latest` |

**`consegne: <sessionId> marcata origin orchestrator`** (kind `orchestrator`, uscita `0`) è la riga con cui viene confermato che il deck ha scritto la marca sull'orchestrator che chiede: il successore potrà chiuderlo. Un deck acceso più vecchio del kind `orchestrator` rifiuta il kind con uscita `1`, e nessuna marca viene scritta.

Una riga `⚠ spawn inerte` in testa allo stdout indica che il deck è in esecuzione con il freno dei test (`LOOM_DECK_NO_SPAWN`): il binding è stato scritto, la tab non è stata aperta. Riporta la riga com'è.

**Finestra del progetto non in focus — in coda** (Linux, uscita `4`). Ptyxis apre la tab nella sua finestra attiva, e il deck non sposta il focus di propria iniziativa: prima di aprire la tab chiede a compass se la finestra in focus appartiene al progetto e, se non vi appartiene, mette la richiesta in coda. compass mostra all'utente una notifica dello spawn in attesa con il bottone «Vai», e la tab viene aperta quando una finestra del progetto torna in focus, con il `sessionId` già stampato: è l'utente a portare la finestra in primo piano, con il bottone o a mano. La riga `titolo:` non è ancora presente: il deck compone il titolo all'apertura della tab. Riporta le righe, riporta che la tab aspetta una finestra del progetto in focus, e **non ritentare**: una seconda richiesta avvierebbe una seconda conversazione sulla stessa task, quando arriva il focus. Una richiesta in coda scade all'ora indicata dalla riga `scade:`, cioè dopo trenta minuti, e in quel caso non viene aperta nessuna tab: il deck avvisa l'utente con una notifica, e chi ha chiesto lo spawn non riceve nessun avviso.

**Schermo bloccato — in coda** (Linux, uscita `4`). Quando lo schermo è bloccato GNOME Shell disattiva compass, e nessuno può sapere in quale finestra verrebbe aperta la tab: il deck mette la richiesta in coda allo stesso modo, e la prima riga lo segnala con `schermo bloccato`. Allo sblocco vale la regola della coda: se la finestra in focus appartiene al progetto la tab viene aperta subito, altrimenti compass mostra «Vai» e la richiesta aspetta. La scadenza non cambia e resta di trenta minuti dalla richiesta: con un blocco più lungo la richiesta scade senza che venga aperta nessuna tab. Riporta le righe, riporta che la tab aspetta lo sblocco, e **non ritentare**, per la stessa ragione.

**Finestra del progetto non in focus — rifiuto** (Linux, uscita `1`). Con un compass che ha il controllo della finestra ma non la coda, il deck rifiuta la richiesta, come avveniva prima dell'introduzione della coda: il motivo contiene l'istruzione per l'utente, cioè portare in primo piano una finestra del progetto e richiedere lo spawn, e il motivo `compass senza AwaitProjectFocus, da aggiornare`. Riportalo e non ritentare, perché solo l'utente può cambiare la finestra in focus.

**`⚠ LOOM_ORCHESTRATOR non impostata`** in stdout indica che la richiesta dichiarava l'orchestrator e che il deck acceso è più vecchio: il deck ha ignorato la dichiarazione e la tab è stata aperta senza `LOOM_ORCHESTRATOR`. In quella tab `AskUserQuestion` funziona, e una domanda posta così resta ferma nella tab finché l'utente non la raggiunge. L'uscita è `0` perché la tab esiste già. Riporta la riga com'è: il rimedio è riavviare il deck.

**`⚠ finestra non verificata`** in stdout indica che il deck non ha potuto interrogare compass, perché compass è assente, è più vecchio del controllo o non conosce il progetto, e ha aperto comunque la tab: la tab è stata aperta nella finestra di terminale attiva, che può appartenere a un altro progetto. Riporta la riga com'è.

Su Windows il controllo non esiste: la tab viene aperta nella finestra di Windows Terminal usata per ultima.
