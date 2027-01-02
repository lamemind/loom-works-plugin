---
name: drive-task
description: Esegue un passo di una task sotto la guida della conversazione che lo richiede: lancia headless, senza tab, un preflight o un run con il contesto che la conversazione ha costruito con l'utente, attende la fine di ogni turno, riporta in chat le domande del preflight o del run e invia le risposte, con il via dell'utente o in autonomia sotto una delega dell'utente («con delega»). Un run comprende il proprio checkpoint, nella stessa conversazione headless, come il ciclo di lavoro dell'orchestrator. Agisce su un passo di una task, non su un perimetro orchestrabile. Registra in `.claude/loom/drive/` del progetto, ignorata da git, chi guida il passo, e al rilancio riprende da questa registrazione il passo già avviato. Non scrive mai nei task file né in un file tracciato. Da invocare su richieste come «lancia il preflight di T66 e rispondi tu», «drive-task T66 preflight», «fai il preflight di T220 con delega», «drive-task T71 run 1-3», «lancia il run di T71 in headless con delega».
argument-hint: "<TaskID> preflight|run [perimetro eseguibile] [con delega]"
allowed-tools: Bash(*), Read, Write, PushNotification
---

Argomenti:
~~~human
$ARGUMENTS
~~~

## Il ruolo

Una conversazione che ha discusso un tema con l'utente dispone di un contesto utile a una task: le decisioni già prese, le parole dell'utente, i rimandi ai file giusti. `drive-task` usa quel contesto per eseguire **un passo** della task: lancia il passo **headless**, cioè in un processo `claude -p` senza tab avviato da `loom-deck-headless`, attende la fine del turno e riporta in questa conversazione le domande del passo, invece di lasciarle in una tab che nessuno legge. Le risposte vengono inviate da questa conversazione.

- **Un passo, una task.** I passi sono due: `preflight` e `run`, il secondo su un perimetro eseguibile di DLV. Un run è un **ciclo di lavoro** intero, che comprende il run, il checkpoint nella stessa conversazione headless e le risposte alle domande di entrambi (§6). Un perimetro orchestrabile di più task, cioè un'epica o una lista custom, viene eseguito con `orchestrate-perimeter`.
- **Non risponde da sé**, salvo delega: prepara la risposta e la invia con il via dell'utente (§5). Con la delega invia in autonomia le risposte coperte dalle parole dell'utente e inoltra all'utente le altre domande.
- **Non scrive mai nei task file né in un file tracciato.** Il preflight, il run e il checkpoint scrivono nel task file ed eseguono il commit; questa conversazione scrive solo il proprio stato, in `.claude/loom/drive/T<id>.md`, un file ignorato da git (§Lo stato su disco).

Le regole sulla firma, sulla delega e sulle azioni riservate all'utente sono quelle dell'orchestrator (`${CLAUDE_PLUGIN_ROOT}/skills/orchestrate-perimeter/SKILL.md` §3), applicate a un solo passo: senza monitor, senza perimetro orchestrabile e senza checkpoint del perimetro. Il ciclo di un run viene condotto da questa conversazione al posto dello script del flusso (§6).

## 0. Gli argomenti

- **`<TaskID>`** — `T` seguito dal numero.
- **`<passo>`** — `preflight` o `run`. Con un altro passo → dillo e fermati, e indica ciò che resta fuori:
  - `checkpoint` da solo: questa skill richiede il checkpoint dentro il ciclo di un run, nella conversazione che ha eseguito il run e ne conosce il contesto, che una conversazione nuova non ha. Un checkpoint fuori dal ciclo viene lanciato con `/loom-works:checkpoint-task` nella conversazione del lavoro, o con `spawn-task` in una tab;
  - `recap`, o un altro passo: non pone domande a cui rispondere, e viene lanciato nella conversazione stessa o con `spawn-task` in una tab.
- **`[perimetro eseguibile]`** — solo con `run`: i DLV da eseguire, in qualunque forma l'utente li scriva (`1,3-5`, `solo il 2`, `dal 3 all'8`, `fermati al 4`), tradotti nella spec di `run-task` (`1,3-5`). Se manca → tutti i DLV ancora aperti.
- **`con delega`** — le due parole attivano la delega per questo passo (§5, La delega). In quel caso le **parole della delega** sono la riga di invocazione intera: `/loom-works:drive-task $ARGUMENTS`.
- **Il resto** — le parole dell'utente sul passo: vengono inserite nel contesto (§2) come parole dell'utente, alla lettera.

Senza `<TaskID>` → riporta cosa manca ed esci, senza lanciare niente. Senza `<passo>` la skill serve solo a riprendere un passo già aperto (§La ripresa): se il controllo restituisce un passo nuovo (`ROUND=nuovo`), riporta che manca il passo ed esci.

## 1. I controlli d'ingresso

L'interprete è il primo fra `python3` e `python` che risponde come Python 3 (su Windows `python3` può essere l'alias del Microsoft Store, che esiste ma non risponde):

```bash
for candidate in python3 python; do "$candidate" -c 'import sys; sys.exit(sys.version_info[0] != 3)' 2>/dev/null && { command -v "$candidate"; break; }; done
```

Se nessuno dei due risponde → dillo e fermati. Lo stato della shell non si conserva da una chiamata Bash alla successiva, quindi d'ora in poi scrivi per esteso il path dell'interprete (`PY`). Poi esegui dalla root del progetto:

```bash
"PY" -B -I "${CLAUDE_PLUGIN_ROOT}/scripts/orchestrator/drive_state.py" check <TaskID>
```

Lo script legge il `sessionId` di questa conversazione da `CLAUDE_CODE_SESSION_ID`. Le righe dell'output:

| Riga | Cosa dice |
|---|---|
| `PROJECT_ROOT=` · `OWN_SESSION=` | la root, da passare a ogni `loom-deck-headless` con `--root`, e il tuo `sessionId` (d'ora in poi `SID`) |
| `TASK\|<id>\|prog=…\|size=…\|preflight=…\|title=…` | la task: Prog, Size e se ha già un preflight (`ok`, `decaduta`, `none`) |
| `DEP\|<id>\|<prog>\|<fonte>` · `DEPS_OPEN=<n>` | le dipendenze ancora aperte, lette da `## Dependencies` e dal grafo |
| `HEADLESS=` · `HEADLESS_CONTEXT=` · `PROJECT_MODE=` | il comando del deck, se il comando supporta `--context`, e il permission mode del progetto |
| `STATE_FILE=` · `CREATED_ON=` · `IGNORED=` | lo stato su disco del passo, la sua identità e se git lo ignora |
| `STATE=` · `STATE_HOLDER=` · `STEP_SESSION=` · `STEP_KIND=` · `STEP_LIVE=` | il verdetto sullo stato (§Lo stato su disco) e, in una ripresa, il passo aperto |
| `VIVA\|<sessionId>\|tab\|headless\|<stato>` | un'altra conversazione viva sulla task |
| `ORCHESTRATOR_PASSO\|<sessionId>\|<id del perimetro orchestrabile>\|<stato>` | un turno headless su questa task, aperto da un orchestrator che non è fermo |
| `ORCHESTRATOR\|<sessionId>\|<id del perimetro orchestrabile>\|<etichetta>` | un altro orchestrator vivo sul progetto, da confrontare con i membri (vedi sotto) |
| `ROUND=nuovo\|ripresa` · `STOP\|<motivo>` · `CHECK=ok\|stop` | il giro, una riga per ogni motivo di arresto, il verdetto |

**`CHECK=stop`** (exit `2`) → **fermati senza lanciare niente**, e riporta all'utente ogni riga `STOP` con il suo rimedio:

- `loom-deck-headless` assente, o senza `--context` → `npm install -g @lamemind/loom-deck@latest`, poi rilancia la skill;
- `permissionMode` del progetto diverso da `auto` → nel turno headless nessuno approva le azioni, e al passo verrebbero negati la scrittura del task file e il commit: `"permissionMode": "auto"` in `.claude/loom-works.json`;
- git non ignora `.claude/loom/` → la riga di `IGNORE_RULE` nel `.gitignore` del progetto;
- passo tenuto da un'altra conversazione viva (`STATE=vivo`) → nominala (`STATE_HOLDER`): il passo è guidato da quella conversazione. Il passo viene liberato chiedendo a quella conversazione, nella sua chat, di lasciarlo (§7), oppure chiudendola;
- stato illeggibile → il path: l'utente lo corregge o lo rimuove;
- conversazione viva sulla task (`VIVA`) → nominala: due conversazioni sulla stessa task modificano gli stessi file. La skill va rilanciata quando quella conversazione è chiusa;
- passo aperto in una tab (`STEP_LIVE=tab`) → l'utente ha ripreso il passo dal deck: le risposte vanno date in quella tab, e la skill va rilanciata quando la tab è chiusa;
- turno aperto da un orchestrator (`ORCHESTRATOR_PASSO`) → nomina l'orchestrator e la conversazione: la task resta in mano a quell'orchestrator finché non è fermo, e si sblocca fermando l'orchestrator nella sua chat. Un orchestrator morto e mai fermato trattiene la task finché non viene rilanciato e fermato, o finché lo stato headless del suo turno (`.claude/loom/headless/<sessionId>.json`) non viene rimosso: dillo con queste parole.

Exit `1` → riporta il motivo letto da stderr (task file mancante, registro delle sessioni illeggibile) e fermati.

**Gli orchestrator vivi.** Con `CHECK=ok`, per ogni riga `ORCHESTRATOR` leggi i membri del suo perimetro orchestrabile con il lettore unico:

```bash
"${CLAUDE_PLUGIN_ROOT}/scripts/task/resolve-task.sh" <id del perimetro orchestrabile> --members
```

Se la task compare fra le righe `TASK_MEMBER=` o è il perimetro orchestrabile stesso, **fermati**: l'orchestrator `<sessionId corto>` di `<id del perimetro orchestrabile>` lavorerebbe sulla task in parallelo con te. La task si sblocca fermando quell'orchestrator.

**Avvisi, non rifiuti.** L'utente richiede il passo per nome, quindi i casi seguenti vengono segnalati in una riga e il passo viene lanciato lo stesso.

- `DEPS_OPEN` maggiore di zero → le dipendenze aperte, ognuna con la Prog;
- `preflight=ok`, su un preflight → la task ha già un preflight, e questo passo ne aggiunge un altro;
- `preflight=decaduta`, su un preflight → l'ultimo preflight si è fermato su una premessa smentita, e questo preflight la riesamina.

Una task ✔️ è chiusa: dillo e fermati.

### Il gate del run

Su un run, prima di `open`, esegui due controlli che `run-task` eseguirebbe a turno già partito: se i controlli restassero a `run-task`, il rifiuto arriverebbe in chat minuti dopo, al costo di un turno headless.

**Il preflight e la Size**, dalla riga `TASK` — il gate di `run-task` §3:

- `preflight=decaduta`, a ogni Size → fermati: i DLV poggiano su una premessa che la misura ha smentito. La task si sblocca ricostruendo le premesse nel task file e poi eseguendo un preflight: `/loom-works:preflight-task <TaskID>`, o `drive-task <TaskID> preflight`;
- `size=L` e `preflight=none` → fermati, e rimanda al preflight nello stesso modo;
- `size=Epic`, `Custom` o `Mandate` → fermati: un perimetro orchestrabile non ha lavoro proprio, e i suoi membri vengono eseguiti uno per uno o con `orchestrate-perimeter`;
- `preflight=none` a un'altra Size → una riga di avviso, poi lancia il passo: `run-task` chiede il preflight a una task S o M solo quando emergono dubbi.

**Il perimetro eseguibile**, verificato con lo script che lo conta e lo spunta:

```bash
"${CLAUDE_PLUGIN_ROOT}/scripts/task/task-deliverables.sh" <TaskID> [--scope "<spec>"]
```

Exit non-zero → riporta l'errore e fermati: un DLV aperto senza id, un id inesistente o ritirato, una spec malformata, un DLV già spuntato nominato, un DLV che dipende da un DLV aperto fuori dal perimetro, un perimetro vuoto. Un perimetro vuoto perché i DLV sono tutti spuntati, con la Prog diversa da ✔️, indica che alla task resta da fare il checkpoint: dillo e rimanda a `/loom-works:checkpoint-task <TaskID>` nella conversazione che ha eseguito i DLV, se è ancora aperta. Exit `0` → le righe `DLV|<n>|…|in|<testo>` formano il perimetro eseguibile, e `SCOPE_RESOLVED` ne contiene la spec.

## 2. Il contesto del passo

Il passo parte in una conversazione nuova, che non sa niente di questa. Il contesto gli viene passato con `--context`, cioè un testo accodato al prompt dell'azione, che il passo legge fra le sue **Note utente**. Le Note utente hanno valore di istruzione, e da questo dipendono il contenuto del testo e la sua forma.

Il testo contiene tre cose, e nient'altro:

1. **le decisioni già prese con l'utente**, con le sue parole, citate alla lettera;
2. **i rimandi a ciò che sta su disco**: task file, sezione, path, decisioni congelate altrove («le decisioni da cui nasce T66 stanno in T57 §Decisions D18–D43»);
3. **chi risponde e come**: su un preflight «Le domande vengono lette dalla conversazione `<SID corto>`, che ha lanciato il passo: scrivile in chat a fine turno, nel blocco finale del preflight», su un run «Il report viene letto dalla conversazione `<SID corto>`, che ha lanciato il passo»; poi «Risponde con il via dell'utente», oppure «Risponde in autonomia su delega dell'utente».

**Una conclusione di questa conversazione che l'utente non ha espresso viene inserita con una marca**: «conclusione di questa conversazione, non dell'utente». Senza la marca il passo la scambierebbe per una decisione dell'utente: un preflight non porrebbe la domanda e congelerebbe una scelta che nessuno ha preso, e un run la eseguirebbe. Il testo non contiene un riassunto della conversazione, perché il passo trova il resto nei file.

**Mostra il testo in chat prima di `open`**, per intero: il passo lo riceverà come istruzione, e l'utente lo legge mentre il turno parte. Su un run mostra anche il perimetro eseguibile nella forma in cui `run-task` lo dichiara in apertura: i DLV inclusi, quelli esclusi e quelli già chiusi.

## 3. Aprire il passo

```bash
loom-deck-headless open <TaskID> <passo> [<spec>] --context - --root "<PROJECT_ROOT>" <<'CONTESTO'
<il testo del §2>
CONTESTO
```

`<spec>` viene aggiunta solo a un run, e solo quando l'utente ha dichiarato un perimetro eseguibile: è la spec tradotta in §0, che `open` inoltra a `run-task` come fa il tasto del deck. Senza `<spec>`, il passo esegue il run successivo del Run Plan, con il suo modello e il suo effort, oppure tutti i DLV aperti quando la task non ha un Run Plan. L'heredoc fra apici conserva come testo i backtick, gli apici e `$`. `open` compone il titolo, il modello e il binding come il tasto del deck, scrive il binding nel sidecar prima di avviare il processo — la conversazione compare nel deck sotto la sua task — e rimuove da sé l'ambiente di questa conversazione.

- **Uscita `0`** → l'output contiene le righe `sessionId:` e `titolo:`. Scrivi subito lo stato (§Lo stato su disco), con l'intestazione `Stato: aperto · SID`, poi attendi la fine del turno (§4).
- **Uscita `1`** → rifiuto, con il motivo su stderr: riportalo e fermati, senza ritentare.
- **Uscita `2`** → riga composta male: riportala e fermati.

## 4. Aspettare la fine del turno

`open` e `reply` terminano subito, appena il turno è stato avviato. Dopo ciascuno dei due, avvia un comando Bash **in background** (`run_in_background: true`, timeout `3700000` ms), che termina quando il turno finisce o dopo un'ora:

```bash
for i in 1 2 3 4 5 6 7 8 9 10 11 12; do loom-deck-headless status <sessionId> --wait 300 --root "<PROJECT_ROOT>" >/dev/null; [ "$?" -ne 3 ] && break; done; loom-deck-headless status <sessionId> --root "<PROJECT_ROOT>"
```

Quando il comando termina, questa conversazione viene risvegliata, senza monitor e senza polling. Nel frattempo chiudi il turno scrivendo all'utente una riga che riporta l'avvio del passo, il nome della conversazione e la ripresa del lavoro alla fine del turno. L'utente può continuare a scrivere in questa conversazione: rispondi ai suoi messaggi e non avviare un secondo comando d'attesa sullo stesso turno.

Se dopo un'ora il turno è ancora `in corso` (uscita `3`), scrivi una riga all'utente e avvia di nuovo lo stesso comando.

## 5. L'esito, le domande, le risposte

Il comando d'attesa termina con il codice di uscita di `status`, e lo stdout di `status` contiene l'esito:

| Uscita | Classe | Cosa fai |
|---|---|---|
| `0` | `turno chiuso` | leggi il **testo finale**: le domande del preflight, il report del run o del checkpoint, oppure la chiusura del passo |
| `3` | `in corso` | è passata un'ora: scrivi una riga e avvia di nuovo il comando d'attesa (§4) |
| `4` | `permesso negato` | il passo si ferma: vedi sotto |
| `1` | `errore` | riporta il motivo (`motivo:`) senza ritentare |
| `2` | — | la sessione è ignota o la riga è sbagliata: riporta l'errore senza ritentare |

**`turno chiuso` non significa che il passo è finito.** In `claude -p` lo strumento `AskUserQuestion` non esiste: il passo scrive domande e proposte nel testo finale e conclude il turno, con lo stesso esito di ogni altro turno. Il testo finale viene letto sempre, e su un run viene letto con le regole del ciclo (§6).

**`permesso negato` ferma il passo, anche quando il testo finale dichiara concluso il lavoro**: un lavoro concluso dopo un rifiuto ha seguito una strada che nessuno ha approvato. Riporta all'utente lo strumento e l'input di ogni chiamata negata, così come `status` li stampa, e indica come procedere: l'utente riprende la conversazione in una tab dal deck premendo ⏎ e lì approva. Non inviare un `reply` che riformuli la richiesta, nemmeno sotto delega.

### Le domande in chat

Quando il turno si chiude con delle domande, scrivi in chat:

- **le domande che scalano**, per intero: la domanda, le strade che il preflight individua e la parte del recap necessaria per decidere;
- **le domande coperte**, con la risposta che proponi, o che hai inviato sotto delega, e il perché;
- **le proposte `P{N}` del preflight**, tutte, ciascuna su una riga con la scelta.

Il resto del recap non viene ricopiato: si trova nella conversazione del passo, che l'utente apre dal deck con ⏎. Il silenzio vale come accettazione di una proposta solo quando l'utente ha letto la proposta, e l'output di `status` viene letto da questa conversazione, non dall'utente: per questo motivo ogni proposta viene riportata in chat.

Registra le domande in sospeso nello stato (`## Domande in sospeso`) e aggiorna la riga `turno:` del passo.

Quando la risposta dipende dall'utente, perché serve il suo via o perché una domanda scala, avvisa l'utente anche con `PushNotification`, con una riga di meno di 200 caratteri che comincia con ciò su cui agire («T66 (riordino factory): 2 domande del preflight aspettano te», «T71 (export CSV): una domanda del run aspetta te»). Il turno del passo dura minuti, e nel frattempo l'utente può essere altrove: la sola riga in chat non basta.

### Coperta o da scalare

Una domanda è **coperta** quando la risposta si ricava da ciò che l'utente ha detto in questa conversazione o da una decisione già congelata che questa conversazione cita. Se per rispondere dovresti indovinare una preferenza dell'utente, la domanda **scala**. Il preflight pone come domanda solo ciò che dipende da un dato assente dal repo: quel dato può trovarsi solo nella conversazione con l'utente, e una risposta inventata congela una scelta che nessuno ha fatto.

Smentisci una proposta `P{N}` del preflight solo sulla base delle parole dell'utente; senza quelle parole taci, e il silenzio vale come accettazione della proposta.

**Restano sempre all'utente, anche sotto delega:**

- **l'approvazione di un permesso**, che viene data in una tab e che nessun messaggio sostituisce;
- **un'azione negata dal classificatore di auto mode**: non riformulare la richiesta per aggirarlo;
- **un'azione distruttiva**, come la cancellazione di un dato, la sovrascrittura di un file, un `push --force` o l'eliminazione di un branch: descrivi l'azione per esteso nella proposta, con ciò che sparisce e ciò che resta, e aspetta il via.

### Senza delega — proposta e via

È il comportamento predefinito. Scrivi in chat la risposta pronta da inviare, con una riga per ogni `D{N}` che riporta la strada (`D2.B`, o una strada nuova in prosa) e il perché; le domande che scalano restano aperte e vengono poste all'utente. Poi aspetta la risposta dell'utente, che scrive in prosa:

- «vai», «mandala» → invii la risposta così com'è;
- «D2 → B» → modifichi la risposta come indica l'utente, poi la invii;
- l'utente risponde alle domande che scalavano → inserisci le sue parole alla lettera nella risposta, poi la invii.

Una risposta senza via resta in sospeso: non inviarla e non ricordarla all'utente a ogni turno.

### La delega

La delega consente l'invio senza via. L'utente attiva la delega in due modi, e la delega vale **per il passo** fino alla revoca:

- **`con delega`** negli argomenti (§0): le parole della delega sono l'intera riga di invocazione;
- **a passo aperto, in questa chat**: «rispondi tu», «ti delego le risposte»; le parole della delega sono quella frase dell'utente, alla lettera. L'utente disattiva la delega con frasi come «Revoco la delega» o «da qui le approvo io».

Registra la delega nello stato (`## Delega`) su una riga, con l'ora e le parole alla lettera, e rimuovila alla revoca: dopo una compaction del contesto la delega è registrata solo lì. Con la forma breve la copertura resta la stessa: la delega non estende ciò che le parole dell'utente coprono.

**Sotto delega** prepari la risposta come sopra e la scrivi in chat con il perché di ogni scelta (l'utente vi legge ciò che è stato deciso a suo nome), e:

- nessuna domanda scala → invii subito la risposta;
- una o più domande scalano → sottoponi quelle domande all'utente, e **il passo aspetta**: non invii nessun messaggio finché l'utente non ha risposto a quelle domande. Poi invii una risposta sola, con tutte le `D{N}`: il preflight congela le decisioni quando le ha ricevute tutte, e una risposta parziale lo porterebbe a chiedere di nuovo.

### Il messaggio

**Prima di ogni `reply`, compresa la richiesta di checkpoint (§6), e prima di ogni riscrittura dello stato rileggi la testa del file.** Mentre questa conversazione era ferma, un'altra può avere ripreso il passo: `check` lo permette quando il titolare non ha un processo. Se la testa non riporta più `Stato: aperto · SID`, non sei più il titolare: non inviare il messaggio, non riscrivere lo stato e comunica all'utente quale conversazione compare nella testa. Per riprendere il passo l'utente invoca di nuovo la skill in questa conversazione, dopo che l'altra lo ha lasciato (§7) o è stata chiusa.

Se sei ancora il titolare, invia il messaggio con `reply`, passando il testo da stdin:

```bash
loom-deck-headless reply <sessionId> - --root "<PROJECT_ROOT>" <<'MESSAGGIO'
<il messaggio>
MESSAGGIO
```

Il passo riceve un `reply` come un prompt del proprio utente, senza involucro: la **prima riga** è l'unica fonte che indica chi parla, e dice il vero. Le forme:

```
Risposte al preflight di T<id> — approvate dall'utente, inviate dalla conversazione <SID corto> che guida il passo.

D1 → D1.A: <testo> — perché: <le parole dell'utente o la ragione che ha approvato>
D3 → <strada nuova, in prosa> — perché: <…>
```

```
Risposte al preflight di T<id> — decise dalla conversazione <SID corto> che guida il passo, su delega dell'utente.
<le parole della delega, intere>

D1 → D1.A: <testo> — perché: su delega: <la ragione, con le parole dell'utente che la coprono>
D2 → D2.B: <testo> — perché: risposta dell'utente: «<sue parole>»
```

- **La seconda forma si usa non appena una riga viene decisa su delega**; quando tutte le risposte vengono dall'utente, cioè quando l'utente ha dato il via a ogni riga, anche con la delega attiva, si usa la prima.
- **Ogni risposta riporta il proprio perché**, che il preflight scrive nel `Razionale` della decisione. Sotto delega il perché comincia con «su delega»: in `## Decisions` questo prefisso distingue una risposta decisa su delega da una risposta dell'utente. La risposta a una domanda che scalava, data dall'utente, riporta «risposta dell'utente» e le sue parole.
- **Le parole della delega** vengono copiate intere dallo stato, su una riga, anche quando riguardano più cose di quelle a cui rispondi, e non vengono ricostruite a memoria.
- **Una `P{N}` smentita** dall'utente compare su una riga propria: `P3 → smentita: <le parole dell'utente>`.
- **La firma «approvate dall'utente» è vera solo dopo il via dato in questa chat**: non va mai apposta a un testo che l'utente non ha visto. Il classificatore di auto mode blocca un messaggio che dichiara un'approvazione mai data, ed è giusto così.
- **Un messaggio di risposta non nomina mai lo slash command di una skill**: il passo lo interpreterebbe come una richiesta di quella skill. L'unico messaggio che nomina uno slash command è la richiesta di checkpoint (§6).

Con l'uscita `0`, rimuovi le domande inviate da `## Domande in sospeso`, scrivi la riga in `## Risposte mandate` e avvia di nuovo il comando d'attesa (§4). Con l'uscita `1` e un processo attivo nel motivo, l'utente ha ripreso il passo in una tab dal deck, e lì il passo è nelle sue mani: comunicalo all'utente e non inviare niente. Ogni altro rifiuto va riportato senza ritentare.

## 6. Il ciclo del run

Un run è il **ciclo di lavoro** dello script del flusso, cioè il run e il checkpoint eseguiti nella stessa conversazione. Le regole del ciclo, cioè quando un turno completa un passo, quando viene inviata la richiesta di checkpoint e quando il ciclo è completo, sono descritte in `${CLAUDE_PLUGIN_ROOT}/docs/flow-format.md`, §Quando un passo parte (il paragrafo «Il ciclo di lavoro») e §La lettura di un turno. Prima del primo `open` di un run vanno lette le due sezioni, che contengono le regole da applicare. Questa sezione descrive solo ciò che cambia quando il ciclo viene eseguito da una conversazione al posto dello script, perché due descrizioni dello stesso ciclo divergono alla prima modifica.

**Il lettore sei tu.** Leggi il testo finale di ogni turno con `status` e applichi l'allowlist di §La lettura di un turno: un passo è completo solo quando il testo contiene la riga fissa e la prova su disco è presente. Per verificare la prova di un run, esegui `task-deliverables.sh <TaskID> --status`: ogni DLV di `SCOPE_RESOLVED` deve risultare `done`. La prova di un checkpoint è una riga `### Avanzamento` in più nel task file rispetto al conteggio scritto nello stato al momento della richiesta. In questo caso la riga di arresto `❓ Domanda per l'orchestrator` non compare, perché viene richiesta solo alle conversazioni avviate da un orchestrator, e quindi una domanda o un turno fermo vengono riconosciuti dal testo finale.

**La richiesta di checkpoint viene inviata da questa conversazione**, subito e senza il via dell'utente, in due casi: quando lo script la invierebbe, cioè dopo un run completato con la riga fissa e con i DLV del perimetro eseguibile spuntati, e quando il run lascia un DLV all'utente (sotto). È l'unico messaggio inviato senza il via dell'utente e senza delega, perché l'utente ha già richiesto il checkpoint lanciando il run. Prima del `reply` scrivi nello stato `- fase: checkpoint dal turno <n> · avanzamenti <m>`, dove `<n>` è il numero del turno che la richiesta avvia (il numero della riga `turno:` più uno) e `<m>` è il numero di righe `### Avanzamento` presenti nel task file in quel momento; se il `reply` viene rifiutato, riscrivi la riga come `- fase: run`.

```
Checkpoint del ciclo: lancia /loom-works:checkpoint-task T<id> — richiesta automatica della conversazione <SID corto> che guida il passo.

<il perché: «Il tuo run si è chiuso con tutti i DLV del suo perimetro eseguibile spuntati.», o «La conversazione che guida il passo ha letto il tuo ultimo turno e lascia proseguire il ciclo.»> Il ciclo passa quindi al checkpoint in questa conversazione, che ha il contesto del run.
```

**Giudichi gli altri esiti come l'orchestrator** e applichi la tabella dei motivi di `orchestrate-perimeter` §2; gli ordini che l'orchestrator impartisce allo script diventano azioni che esegui tu:

- **un run chiuso con un DLV del perimetro eseguibile aperto** → leggi il motivo. Un DLV lasciato all'utente → invii la richiesta di checkpoint e, a ciclo chiuso, comunichi all'utente quale DLV resta a suo carico. Un DLV lasciato per un guasto → il passo si ferma;
- **un testo senza la riga fissa** → un report che si chiude con parole diverse vale come la riga fissa, se la prova su disco è presente; tratti una domanda come una domanda (sotto); con qualsiasi altro testo il passo si ferma;
- **`errore` e `permesso negato`** → il passo si ferma, come in §5.

**Un passo fermo resta com'è**: comunichi all'utente che il passo è fermo e il motivo, scrivi nello stato `turno: <n> · fermo · <motivo>` e non invii nessun messaggio. Il passo non viene ritentato: un secondo tentativo su una causa non compresa ripete il guasto e può ripetere anche le scritture già eseguite dal primo tentativo. Il passo riparte quando l'utente lo chiede, con un messaggio che contiene le sue parole oppure riprendendo la conversazione dal deck in una tab.

### Una domanda in prosa, o un turno fermo

Quando un turno di run o di checkpoint si chiude con una domanda, oppure si ferma su qualcosa che non può essere deciso nella conversazione del passo, per esempio un blocco emerso dopo l'ultimo DLV spuntato, leggi il testo finale e i file che il testo cita. Poi riporti la domanda in chat come una domanda del preflight e applichi la stessa regola di copertura (§5). Il messaggio di risposta comincia con `Risposta alla tua domanda — approvata dall'utente, inviata dalla conversazione <SID corto> che guida il passo.`, oppure con `Risposta alla tua domanda — decisa dalla conversazione <SID corto> che guida il passo, su delega dell'utente.` seguito dalle parole della delega sulla riga successiva.

## 7. La fine del passo, e lasciarlo

**Il preflight** è concluso quando il testo finale dichiara che le decisioni sono congelate e committate e non contiene altre richieste. Rileggi il blocco nuovo di `## Decisions` nel task file e il suo commit (`git log -1 --format='%h %s' -- <task file>`), e riporti all'utente in una riga il commit, il numero di decisioni e il numero di proposte.

**Il run** è concluso quando il ciclo è completo (§6), cioè quando il checkpoint risulta pulito. Rileggi i DLV (`task-deliverables.sh <TaskID> --status`), la Prog nel task file e il commit del checkpoint (`git log -1 --format='%h %s' -- <task file>`), e riporti all'utente in una riga i DLV chiusi, il commit, la Prog e i DLV del perimetro eseguibile ancora aperti, con il loro motivo.

Poi la riga di testa dello stato viene riscritta come `Stato: chiuso · SID`. La conversazione del passo resta nel deck sotto la sua task e, poiché è headless, non c'è niente da chiudere.

**Lasciare il passo.** L'utente può chiedere di lasciare il passo, con parole come «lascia il passo» o «lo prendo da un'altra conversazione»: la riga di testa diventa `Stato: lasciato · SID`, e il passo viene ripreso dalla conversazione che rilancia la skill sulla stessa task (§La ripresa). Da quel momento non invii più nessun messaggio al passo.

## Lo stato su disco

Lo stato è salvato in un file per task: `STATE_FILE` di `drive_state.py`, cioè `.claude/loom/drive/T<id>.md`. Il file si trova sotto `.claude/loom/`, una cartella ignorata da git, perché sopravviva a una compaction e a una chiusura senza essere incluso in un commit. Scrivi il file intero con il tool `Write` a ogni modifica e lo **rileggi dopo ogni compaction del contesto**, prima di decidere il passo successivo, perché il file contiene la delega, la fase del ciclo e le domande in sospeso.

```markdown
Stato: aperto · <SID>
Task: T<id> · Created on <CREATED_ON>

# drive-task T<id> — stato

## Passo
- passo: preflight | run
- sessionId: <sessionId del passo>
- titolo: <titolo>
- turno: <n> · in corso | domande in sospeso | risposte mandate | fermo · <motivo> | chiuso
- aperto alle: <ora>
- perimetro: <SCOPE_RESOLVED> · <la spec dell'utente | tutti gli aperti>
- fase: run | checkpoint dal turno <n> · avanzamenti <m>

## Delega
- no | sì dal <ora>: «<le parole della delega>»

## Domande in sospeso
- nessuna | D<n> | domanda in prosa · <di cosa> · all'utente dal <ora>

## Risposte mandate
- nessuna | turno <n> · D<n> | domanda in prosa · approvate dall'utente | su delega
```

Le righe `perimetro:` e `fase:` vengono scritte solo in un run. `drive_state.py check` legge le due righe di testa a ogni lancio. La riga `Stato:` registra il titolare del passo, con `aperto`, `lasciato` o `chiuso` seguito dal `sessionId` della conversazione che lo guida, e la riga `Task:` registra l'identità della task: l'id di una task di cui è stata eseguita la prune può essere assegnato a una task nuova, e uno stato con un altro `Created on` vale come assente. Il titolare è necessario perché una conversazione headless ferma su domande non ha un processo, e fra due turni `reply` non rifiuta nessuna risposta: senza il titolare, una seconda conversazione risponderebbe allo stesso passo mentre la prima è ancora in attesa.

### La ripresa

| `STATE` | Cosa trovi | Cosa fai |
|---|---|---|
| `assente` · `altro` · `chiuso` | nessun passo aperto | apri un passo nuovo (§2), e lo stato viene sovrascritto |
| `mio` | il passo di cui questa conversazione è titolare | ripresa completa, delega compresa |
| `lasciato` | un passo che il titolare ha lasciato | ripresa senza la delega: diventi titolare |
| `morto` | un passo aperto da una conversazione non più attiva | ripresa senza la delega: diventi titolare |
| `vivo` · `illeggibile` | — | stop (§1) |

In una ripresa leggi lo stato con `Read` e riscrivi l'intestazione `Stato: aperto · SID`; con `lasciato` e `morto` la delega viene riportata a `no`, perché vale solo nella chat in cui l'utente l'ha concessa, e l'utente può concederla di nuovo in questa chat se vuole. Segnali la ripresa all'utente in una riga e indichi il titolare precedente. Poi rileggi una volta il turno del passo (`STEP_SESSION`), senza `--wait`:

```bash
loom-deck-headless status <STEP_SESSION> --root "<PROJECT_ROOT>"
```

Se il turno risulta `in corso`, riprendi l'attesa (§4); se risulta `turno chiuso`, leggi il testo finale secondo §5, e dal testo dipendono le domande da riportare in chat, il ciclo del run (§6) o la fine del passo (§7); gli esiti `errore` e `permesso negato` vengono gestiti come in §5. Una ripresa riguarda il passo registrato nello stato (`STEP_KIND`), anche quando la skill viene rilanciata con il solo `<TaskID>`. In un run si tiene conto anche della fase: quando lo stato contiene `fase: checkpoint dal turno <n>` e il turno del deck, cioè il campo `state.turn` di `status <STEP_SESSION> --json`, è minore di `<n>`, la richiesta di checkpoint non è stata inviata, e la invii ora (§6).
