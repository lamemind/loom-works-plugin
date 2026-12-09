---
name: drive-task
description: Fa avanzare una task di un passo sotto la guida della conversazione che lo chiede: lancia headless, senza tab, un preflight o un run col contesto che la conversazione ha costruito con l'utente, attende la fine di ogni turno, riporta in chat le domande del preflight o le segnalazioni del run e invia le risposte, col via dell'utente o da sé sotto una delega data dall'utente («con delega»). Un run porta con sé il proprio checkpoint, nella stessa conversazione headless, come il ciclo di lavoro dell'orchestrator. Agisce su un passo di una task, non su un perimetro orchestrabile. Registra in `.claude/loom/drive/` del progetto, ignorata da git, chi guida il passo, e al rilancio riprende da questa registrazione il passo già aperto. Non scrive mai nei task file né in un file tracciato. Da invocare quando l'utente dice «lancia il preflight di T66 e rispondi tu», «drive-task T66 preflight», «fai il preflight di T220 con delega», «drive-task T71 run 1-3», «lancia il run di T71 in headless con delega».
argument-hint: "<TaskID> preflight|run [perimetro eseguibile] [con delega]"
allowed-tools: Bash(*), Read, Write, PushNotification
---

Argomenti:
~~~human
$ARGUMENTS
~~~

## Il ruolo

Una conversazione che ha ragionato con l'utente su un tema ha in mano un contesto che una task può usare: le decisioni già prese, le parole dell'utente, i rimandi ai file giusti. `drive-task` usa quel contesto per far avanzare la task di **un passo**: lo lancia **headless** — un processo `claude -p` senza tab, con `loom-deck-headless` —, aspetta che il turno finisca e porta qui le domande e le segnalazioni del passo, invece che in una tab che nessuno guarda. Le risposte partono da qui.

- **Un passo, una task.** I passi sono due: `preflight`, e `run` su un perimetro eseguibile di DLV. Un run è un **ciclo di lavoro** intero: il run, le risposte alle segnalazioni del suo report, il checkpoint nella stessa conversazione headless e le risposte alle segnalazioni del checkpoint (§6). Un perimetro orchestrabile di più task, un'epica o una lista custom, si porta avanti con `orchestrate-perimeter`.
- **Non risponde da sé**, salvo delega: prepara la risposta e la manda col via dell'utente (§5). Con la delega manda da sé le risposte che le parole dell'utente coprono, e scala le altre; sulle segnalazioni sceglie lei l'uscita di ognuna (§6).
- **Non scrive mai nei task file né in un file tracciato.** Il preflight, il run e il checkpoint scrivono nel task file e committano; questa conversazione scrive solo il proprio stato, in `.claude/loom/drive/T<id>.md`, ignorata da git (§Lo stato su disco).

Le regole su firma, delega e azioni che restano all'utente sono quelle dell'orchestrator (`${CLAUDE_PLUGIN_ROOT}/skills/orchestrate-perimeter/SKILL.md` §3), applicate a un passo solo: niente monitor, niente perimetro orchestrabile, niente checkpoint del perimetro. Il ciclo di un run lo porta questa conversazione al posto dello script del flusso (§6).

## 0. Gli argomenti

- **`<TaskID>`** — `T` più il numero.
- **`<passo>`** — `preflight` o `run`. Un altro passo → dillo e fermati, con ciò che resta fuori:
  - `checkpoint` da solo: questa skill lo chiede dentro il ciclo di un run, nella conversazione che ha eseguito il run e ne conosce il contesto, che una conversazione nuova non ha. Un checkpoint fuori dal ciclo si lancia con `/loom-works:checkpoint-task` nella conversazione del lavoro, o con `spawn-task` in una tab;
  - `recap`, o un altro passo: non pone domande a cui rispondere. Si lancia nella conversazione stessa, o con `spawn-task` in una tab.
- **`[perimetro eseguibile]`** — solo con `run`: i DLV da eseguire, in qualunque forma l'utente li scriva (`1,3-5`, `solo il 2`, `dal 3 all'8`, `fermati al 4`), tradotti nella spec di `run-task` (`1,3-5`). Assente → tutti i DLV ancora aperti.
- **`con delega`** — le due parole accendono la delega per questo passo (§5, La delega). Le **parole della delega** sono allora la riga di invocazione intera: `/loom-works:drive-task $ARGUMENTS`.
- **Il resto** — parole dell'utente sul passo: entrano nel contesto (§2) come sue, alla lettera.

Senza `<TaskID>` → riporta cosa manca ed esci, senza lanciare niente. Senza `<passo>` la skill vale solo per riprendere un passo già aperto (§La ripresa): se il controllo dà un passo nuovo (`ROUND=nuovo`), riporta che manca il passo ed esci.

## 1. I controlli d'ingresso

L'interprete è il primo fra `python3` e `python` che risponde con Python 3 (su Windows `python3` può essere l'alias del Microsoft Store, che esiste ma non risponde):

```bash
for candidate in python3 python; do "$candidate" -c 'import sys; sys.exit(sys.version_info[0] != 3)' 2>/dev/null && { command -v "$candidate"; break; }; done
```

Nessuno dei due → dillo e fermati. Lo stato della shell non passa da una chiamata Bash all'altra: d'ora in poi scrivi per esteso il path dell'interprete (`PY`). Poi, dalla root del progetto:

```bash
"PY" -B -I "${CLAUDE_PLUGIN_ROOT}/scripts/orchestrator/drive_state.py" check <TaskID>
```

Il `sessionId` di questa conversazione lo legge lo script da `CLAUDE_CODE_SESSION_ID`. Le righe:

| Riga | Cosa dice |
|---|---|
| `PROJECT_ROOT=` · `OWN_SESSION=` | la root, da passare a ogni `loom-deck-headless` con `--root`, e il tuo `sessionId` (lo chiamiamo `SID`) |
| `TASK\|<id>\|prog=…\|size=…\|preflight=…\|title=…` | la task: Prog, Size, se ha già un preflight (`ok`, `decaduta`, `none`) |
| `DEP\|<id>\|<prog>\|<fonte>` · `DEPS_OPEN=<n>` | le dipendenze ancora aperte, da `## Dependencies` e dal grafo |
| `HEADLESS=` · `HEADLESS_CONTEXT=` · `PROJECT_MODE=` | il comando del deck, se conosce `--context`, il permission mode del progetto |
| `STATE_FILE=` · `CREATED_ON=` · `IGNORED=` | lo stato su disco del passo e la sua identità, e se git lo ignora |
| `STATE=` · `STATE_HOLDER=` · `STEP_SESSION=` · `STEP_KIND=` · `STEP_LIVE=` | il verdetto sullo stato (§Lo stato su disco) e, in una ripresa, il passo aperto |
| `VIVA\|<sessionId>\|tab\|headless\|<stato>` | un'altra conversazione viva sulla task |
| `ORCHESTRATOR_PASSO\|<sessionId>\|<id del perimetro orchestrabile>\|<stato>` | un turno headless su questa task aperto da un orchestrator che non è fermo |
| `ORCHESTRATOR\|<sessionId>\|<id del perimetro orchestrabile>\|<etichetta>` | un altro orchestrator vivo sul progetto, da confrontare coi membri (sotto) |
| `ROUND=nuovo\|ripresa` · `STOP\|<motivo>` · `CHECK=ok\|stop` | il giro, una riga per ogni ragione di fermarsi, il verdetto |

**`CHECK=stop`** (exit `2`) → **fermati senza lanciare niente**, e di' all'utente ogni riga `STOP` col suo rimedio:

- `loom-deck-headless` assente, o senza `--context` → `npm install -g @lamemind/loom-deck@latest`, poi rilancia la skill;
- `permissionMode` del progetto diverso da `auto` → il turno headless non ha nessuno che approva, e il passo si vedrebbe negare la scrittura del task file e il commit: `"permissionMode": "auto"` in `.claude/loom-works.json`;
- git non ignora `.claude/loom/` → la riga di `IGNORE_RULE` nel `.gitignore` del progetto;
- passo tenuto da un'altra conversazione viva (`STATE=vivo`) → nominala (`STATE_HOLDER`): il passo lo guida lei. Si libera chiedendole, nella sua chat, di lasciare il passo (§7), o chiudendola;
- stato illeggibile → il path: lo corregge o lo toglie l'utente;
- conversazione viva sulla task (`VIVA`) → nominala: due conversazioni sulla stessa task lavorano sugli stessi file. Si rilancia quando è chiusa;
- passo aperto in una tab (`STEP_LIVE=tab`) → l'utente ha ripreso il passo dal deck: si risponde in quella tab, e la skill si rilancia quando la tab è chiusa;
- turno aperto da un orchestrator (`ORCHESTRATOR_PASSO`) → nomina l'orchestrator e la conversazione: la task è in mano a quell'orchestrator finché non è fermo. Si sblocca fermando l'orchestrator, nella sua chat. Un orchestrator morto e mai fermato tiene la task finché non viene rilanciato e fermato, o finché lo stato headless del suo turno (`.claude/loom/headless/<sessionId>.json`) non viene tolto: lo dici con queste parole.

Exit `1` → il motivo da stderr (task file mancante, registro delle sessioni illeggibile), e fermati.

**Gli orchestrator vivi.** Con `CHECK=ok`, per ogni riga `ORCHESTRATOR` leggi i membri del suo perimetro orchestrabile col lettore unico:

```bash
"${CLAUDE_PLUGIN_ROOT}/scripts/task/resolve-task.sh" <id del perimetro orchestrabile> --members
```

Se la task è fra le righe `TASK_MEMBER=` o è il perimetro orchestrabile stesso, **fermati**: l'orchestrator `<sessionId corto>` di `<id del perimetro orchestrabile>` la porterebbe avanti accanto a te. Si sblocca fermando quell'orchestrator.

**Avvisi, non rifiuti.** Il passo lo chiede l'utente, per nome: quello che segue si dice in una riga e si lancia lo stesso.

- `DEPS_OPEN` maggiore di zero → le dipendenze aperte, ognuna con la Prog;
- `preflight=ok`, su un preflight → la task ha già un preflight, e questo ne aggiunge un altro;
- `preflight=decaduta`, su un preflight → l'ultimo preflight si è fermato su una premessa smentita: questo la riesamina.

Una task ✔️ è chiusa: dillo e fermati.

### Il gate del run

Su un run, prima di `open`, due controlli che `run-task` farebbe a turno già partito: lasciati a lui, il rifiuto arriverebbe in chat minuti dopo, al prezzo di un turno headless.

**Il preflight e la Size**, dalla riga `TASK` — il gate di `run-task` §3:

- `preflight=decaduta`, a ogni Size → fermati: i DLV poggiano su una premessa che la misura ha smentito. Si sblocca ricostruendo le premesse nel task file, poi con un preflight: `/loom-works:preflight-task <TaskID>`, o `drive-task <TaskID> preflight`;
- `size=L` e `preflight=none` → fermati, e rimanda al preflight allo stesso modo;
- `size=Epic`, `Custom` o `Mandate` → fermati: un perimetro orchestrabile non ha lavoro proprio, e i suoi membri si portano avanti uno per uno o con `orchestrate-perimeter`;
- `preflight=none` a un'altra Size → una riga di avviso, e lanci: `run-task` chiede il preflight a una task S o M solo quando i dubbi emergono.

**Il perimetro eseguibile**, con lo script che lo conta e lo spunta:

```bash
"${CLAUDE_PLUGIN_ROOT}/scripts/task/task-deliverables.sh" <TaskID> [--scope "<spec>"]
```

Exit non-zero → riporta l'errore e fermati: un indice fuori range, una spec malformata, un DLV già spuntato nominato, un perimetro vuoto. Un perimetro vuoto perché i DLV sono tutti spuntati e la Prog non è ✔️ vuol dire che alla task resta il checkpoint: dillo, e rimanda a `/loom-works:checkpoint-task <TaskID>` nella conversazione che ha eseguito i DLV, se è ancora aperta. Exit `0` → le righe `DLV|<n>|…|in|<testo>` sono il perimetro eseguibile, e `SCOPE_RESOLVED` la sua spec.

## 2. Il contesto del passo

Il passo nasce in una conversazione nuova, che di questa non sa niente. Il contesto gli arriva con `--context`: un testo in coda al prompt dell'azione, che il passo legge fra le sue **Note utente**. Le Note utente valgono come istruzione, e da qui discende cosa ci va e come.

Il testo porta tre cose, e nient'altro:

1. **le decisioni già prese con l'utente**, con le sue parole, citate alla lettera;
2. **i rimandi a ciò che sta su disco**: task file, sezione, path, decisioni congelate altrove («le decisioni da cui nasce T66 stanno in T57 §Decisions D18–D43»);
3. **chi risponde e come**: su un preflight «Le domande le legge la conversazione `<SID corto>`, che ha lanciato il passo: scrivile in chat a fine turno, nel blocco finale del preflight», su un run «Le segnalazioni del report le legge la conversazione `<SID corto>`, che ha lanciato il passo»; poi «Risponde col via dell'utente», oppure «Risponde da sé su delega dell'utente».

**Una conclusione di questa conversazione che l'utente non ha detto entra marcata**: «conclusione di questa conversazione, non dell'utente». Senza la marca il passo la prenderebbe per una decisione dell'utente: un preflight non porrebbe la domanda e congelerebbe una scelta che nessuno ha preso, un run la eseguirebbe. Nessun riassunto della conversazione: il resto il passo lo trova nei file.

**Mostra il testo in chat prima di `open`**, intero: è ciò che il passo riceverà come istruzione, e l'utente lo legge mentre il turno parte. Su un run mostra anche il perimetro eseguibile, come lo dichiara `run-task` in apertura: i DLV dentro, quelli fuori, quelli già chiusi.

## 3. Aprire il passo

```bash
loom-deck-headless open <TaskID> <passo> [<spec>] --context - --root "<PROJECT_ROOT>" <<'CONTESTO'
<il testo del §2>
CONTESTO
```

`<spec>` va solo su un run, e solo quando l'utente ha dichiarato un perimetro eseguibile: è la spec tradotta in §0, che `open` passa a `run-task` come il tasto del deck. Senza, il run esegue tutti i DLV aperti. L'heredoc fra apici tiene backtick, apici e `$` come testo. `open` compone titolo, modello e binding come il tasto del deck, scrive il binding nel sidecar prima del processo — la conversazione compare nel deck sotto la sua task — e toglie da sé l'ambiente di questa conversazione.

- **Uscita `0`** → le righe portano `sessionId:` e `titolo:`. Scrivi subito lo stato (§Lo stato su disco), con la testa `Stato: aperto · SID`, poi aspetta la fine del turno (§4).
- **Uscita `1`** → rifiuto, col motivo su stderr: riportalo e fermati, senza ritentare.
- **Uscita `2`** → riga composta male: riportala e fermati.

## 4. Aspettare la fine del turno

`open` e `reply` tornano subito, a turno appena lanciato. Dopo ognuno lancia un comando Bash **in background** (`run_in_background: true`, timeout `3700000` ms), che esce quando il turno finisce, o dopo un'ora:

```bash
for i in 1 2 3 4 5 6 7 8 9 10 11 12; do loom-deck-headless status <sessionId> --wait 300 --root "<PROJECT_ROOT>" >/dev/null; [ "$?" -ne 3 ] && break; done; loom-deck-headless status <sessionId> --root "<PROJECT_ROOT>"
```

La fine del comando risveglia questa conversazione: nessun monitor, nessun polling. Intanto chiudi il turno con una riga all'utente — il passo è partito, il nome della conversazione, e che riprendi quando il turno finisce. L'utente può continuare a scrivere qui: rispondigli, e non lanciare un secondo comando d'attesa sullo stesso turno.

Un'ora di turno ancora `in corso` (uscita `3`) → una riga all'utente, e rilancia lo stesso comando.

## 5. L'esito, le domande, le risposte

L'uscita del comando d'attesa è quella di `status`, e il suo stdout porta l'esito:

| Uscita | Classe | Cosa fai |
|---|---|---|
| `0` | `turno chiuso` | leggi il **testo finale**: le domande del preflight, il report del run o del checkpoint, o la chiusura del passo |
| `3` | `in corso` | un'ora passata: una riga, e riarmi l'attesa (§4) |
| `4` | `permesso negato` | il passo si ferma, sotto |
| `1` | `errore` | il motivo (`motivo:`): riportalo, nessun ritento |
| `2` | — | sessione ignota o riga sbagliata: riportala, nessun ritento |

**`turno chiuso` non dice che il passo è finito.** In `claude -p` lo strumento `AskUserQuestion` non esiste: il passo scrive domande, proposte e segnalazioni nel testo finale e chiude il turno, con l'esito di ogni altro turno. Il testo finale si legge sempre. Su un run il testo si legge con le regole del ciclo (§6).

**`permesso negato` ferma il passo, anche se il testo finale dice che il lavoro è fatto**: un lavoro chiuso dopo un rifiuto è passato per una via che nessuno ha approvato. Di' all'utente strumento e input di ogni chiamata negata, come li stampa `status`, e la via: riprendere la conversazione in una tab dal deck con ⏎, dove l'utente approva. Nessun `reply` che riformuli la richiesta, nemmeno sotto delega.

### Le domande in chat

A turno chiuso con domande, scrivi in chat:

- **le domande che scalano**, intere: la domanda, le strade che il preflight vede, e il pezzo di recap che serve a deciderle;
- **le domande coperte**, con la risposta che proponi — o che hai inviato, sotto delega — e il perché;
- **le proposte `P{N}` del preflight**, tutte, una riga l'una con la scelta.

Il resto del recap non si ricopia: sta nella conversazione del passo, che l'utente apre dal deck con ⏎. Il silenzio accetta una proposta solo se chi può smentirla l'ha vista, e l'output di `status` lo legge questa conversazione, non l'utente: per questo le proposte arrivano in chat tutte. Le segnalazioni di un run e del suo checkpoint arrivano in chat allo stesso modo, con le regole di §6.

Scrivi le domande in sospeso nello stato (`## Domande in sospeso`), e aggiorna la riga `turno:` del passo.

Quando la risposta aspetta l'utente — il via, o una domanda che scala — avvisalo anche con `PushNotification`: una riga sotto i 200 caratteri, in testa ciò su cui agire («T66 (riordino factory): 2 domande del preflight aspettano te», «T71 (export CSV): 3 segnalazioni del run aspettano te»). Il turno del passo dura minuti, e nel frattempo l'utente può essere altrove: la sola riga in chat non lo raggiunge.

### Coperta o da scalare

Una domanda è **coperta** quando la risposta sta in ciò che l'utente ha detto in questa conversazione, o in una decisione già congelata che questa conversazione cita. Se per rispondere dovresti indovinare una preferenza dell'utente, **scala**. Il preflight pone come domanda solo ciò che dipende da un dato che nel repo non c'è: l'unico posto dove quel dato può stare è la conversazione con l'utente, e una risposta inventata congela una scelta che nessuno ha preso.

Una proposta `P{N}` del preflight la smentisci solo con le parole dell'utente in mano: senza, taci, e il silenzio la accetta.

**Restano sempre all'utente, anche sotto delega:**

- **l'approvazione di un permesso** — si dà in una tab, e nessun messaggio la sostituisce;
- **un'azione negata dal classificatore di auto mode** — non riformuli per aggirarlo;
- **un'azione distruttiva** — un dato cancellato, un file sovrascritto, un `push --force`, un branch distrutto: la proposta la dice per esteso, cosa sparisce e cosa resta, e aspetta il via.

### Senza delega — proposta e via

Il default. Scrivi in chat la risposta pronta da mandare, una riga per `D{N}`: la strada (`D2.B`, o una nuova in prosa) e il perché; le domande che scalano restano aperte, come domande all'utente. Poi aspetti. L'utente risponde in prosa:

- «vai», «mandala» → la mandi così com'è;
- «D2 → B» → la cambi come dice, poi la mandi;
- risponde alle domande che scalavano → le sue parole entrano nella risposta, alla lettera, poi la mandi.

Una risposta senza via resta in sospeso: non la mandi e non la ricordi a ogni turno.

### La delega

La delega accende l'invio senza via. Si accende in due modi, e vale **per il passo** fino a revoca:

- **`con delega`** negli argomenti (§0): le parole della delega sono la riga di invocazione intera;
- **a passo aperto, in questa chat**: «rispondi tu», «ti delego le risposte» — le parole della delega sono quella frase dell'utente, alla lettera. «Revoco la delega», «da qui le approvo io» la spengono.

Scrivila nello stato (`## Delega`), con l'ora e le parole alla lettera, su una riga, e toglila alla revoca: dopo una compaction del contesto la ritrovi solo lì. Sotto la forma breve la copertura resta la stessa: la delega non allarga ciò che le parole dell'utente coprono. Sulle segnalazioni la delega va oltre la copertura (§6).

**Sotto delega** prepari la risposta come sopra, la scrivi in chat col perché di ogni scelta — l'utente legge cosa è stato deciso a suo nome —, e:

- nessuna domanda scala → la mandi subito;
- una o più domande scalano → le porti all'utente, e **il passo aspetta**: nessun messaggio parte finché l'utente non ha risposto a quelle. Poi una risposta sola, con tutte le `D{N}`: il preflight congela le decisioni quando le ha tutte, e una risposta a metà lo lascerebbe a chiedere di nuovo.

### Il messaggio

Parte con `reply`, dopo aver riletto lo stato. Il testo passa da stdin:

```bash
loom-deck-headless reply <sessionId> - --root "<PROJECT_ROOT>" <<'MESSAGGIO'
<il messaggio>
MESSAGGIO
```

Un `reply` arriva al passo come un prompt del suo utente, senza involucro: la **prima riga** è l'unica fonte di chi parla, e dice il vero. Le forme:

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

- **La seconda forma vale appena una riga è decisa su delega**; quando tutte le risposte sono dell'utente — il via a ogni riga, anche a delega accesa — vale la prima.
- **Ogni risposta porta il suo perché**, e il preflight lo scrive nel `Razionale` della decisione. Sotto delega il perché comincia con «su delega»: in `## Decisions` è ciò che distingue una risposta decisa su delega da una dell'utente. Una domanda che scalava e a cui ha risposto l'utente porta «risposta dell'utente» e le sue parole.
- **Le parole della delega** si copiano intere dallo stato, su una riga, anche quando parlano di più cose di quelle a cui rispondi: non si ricostruiscono a memoria.
- **Una `P{N}` smentita** dall'utente entra come riga sua: `P3 → smentita: <le parole dell'utente>`.
- **La firma «approvate dall'utente» è vera solo dopo il via dato in questa chat**: mai su un testo che l'utente non ha visto. Il classificatore di auto mode blocca un messaggio che dichiara un'approvazione mai data, ed è giusto così.
- **Un messaggio di risposta non nomina mai lo slash command di una skill**: il passo lo prenderebbe per una richiesta di quella skill. Il solo messaggio che ne nomina uno è la richiesta di checkpoint (§6).

Uscita `0` → togli le domande inviate da `## Domande in sospeso`, scrivi la riga in `## Risposte mandate`, e riarma l'attesa (§4). Uscita `1` con un processo vivo nel motivo → l'utente ha ripreso il passo in una tab dal deck: il passo è suo, lì. Diglielo, e non mandare niente. Ogni altro rifiuto → riportalo, nessun ritento.

## 6. Il ciclo del run

Un run è il **ciclo di lavoro** dello script del flusso: run e checkpoint nella stessa conversazione, ognuno con le risposte alle segnalazioni del proprio report. Le regole del ciclo — quando un turno chiude un passo, quando parte la richiesta di checkpoint, quando il ciclo è chiuso — stanno in `${CLAUDE_PLUGIN_ROOT}/docs/flow-format.md`, §Quando un passo parte (il paragrafo «Il ciclo di lavoro») e §La lettura di un turno. Leggi le due sezioni prima del primo `open` di un run, e applicale da lì: due descrizioni dello stesso ciclo divergono alla prima modifica, e questa sezione dice solo ciò che cambia quando il ciclo lo porta una conversazione al posto dello script.

**Il lettore sei tu.** Il testo finale di ogni turno lo leggi da `status`, con l'allowlist di §La lettura di un turno: un passo è chiuso sulla riga fissa e sulla prova su disco insieme. La prova la misuri: i DLV del perimetro eseguibile con `task-deliverables.sh <TaskID> --scope "<SCOPE_RESOLVED>"`, l'avanzamento del checkpoint come un `### Avanzamento` in più nel task file rispetto al conteggio scritto nello stato alla richiesta. Le due righe che la riga dell'organigramma chiede, `✅ Risposte registrate` e `❓ Domanda per l'orchestrator`, qui non arrivano, perché il passo non è aperto da un orchestrator: un turno di risposte alle segnalazioni lo riconosci dal testo, che nomina gli scenari scritti e il loro commit, e una domanda dal testo che la pone.

**La richiesta di checkpoint la mandi tu**, subito e senza via: nei due casi in cui la manda lo script — un run chiuso con «🚦 Segnalazioni — nessuna» o «🚦 Segnalazioni — tutte decise» e coi DLV del perimetro eseguibile spuntati, oppure le risposte alle segnalazioni del run registrate e i DLV spuntati — e su un DLV che il run lascia all'utente (sotto). È l'unico messaggio che parte senza il via dell'utente e senza delega: l'utente l'ha chiesto lanciando il run. Prima del `reply` scrivi nello stato `- fase: checkpoint dal turno <n> · avanzamenti <m>`, con `<n>` il numero del turno che la richiesta apre (quello della riga `turno:` più uno) e `<m>` le righe `### Avanzamento` del task file in quel momento; un rifiuto del `reply` riporta la riga a `- fase: run`.

```
Checkpoint del ciclo: lancia /loom-works:checkpoint-task T<id> — richiesta automatica della conversazione <SID corto> che guida il passo.

<il perché: «Il tuo run si è chiuso senza segnalazioni a cui rispondere e con tutti i DLV del suo perimetro eseguibile spuntati.», o «Le risposte alle segnalazioni del tuo run sono registrate, e i DLV del suo perimetro eseguibile sono spuntati.», o «La conversazione che guida il passo ha letto il tuo ultimo turno e lascia proseguire il ciclo.»> Il ciclo passa quindi al checkpoint in questa conversazione, che ha il contesto del run.
```

**Gli altri esiti li giudichi come l'orchestrator**, con la tabella dei motivi di `orchestrate-perimeter` §2; gli ordini che l'orchestrator dà allo script diventano azioni tue:

- **un run chiuso con un DLV del perimetro eseguibile aperto** → leggi perché. Un DLV lasciato all'utente → la richiesta di checkpoint, e a ciclo chiuso dici all'utente quale DLV resta suo. Un DLV lasciato per un guasto → il passo si ferma;
- **un testo senza la riga fissa** → un report chiuso con parole diverse vale come la riga fissa, se la prova su disco c'è; una domanda la tratti come domanda (sotto); il resto ferma il passo;
- **`errore` e `permesso negato`** → il passo si ferma, come in §5.

**Un passo fermo resta com'è**: lo dici all'utente col motivo, scrivi nello stato `turno: <n> · fermo · <motivo>`, e non mandi niente. Nessun ritento: un secondo tentativo su una causa non capita ripete il guasto, e può ripetere anche ciò che il primo ha già scritto. Il passo riparte quando l'utente lo dice: con un messaggio che porta le sue parole, o riprendendo la conversazione in una tab dal deck.

### Le segnalazioni

Un report di run o di checkpoint che chiude con delle `S{N}` aperte ferma il ciclo finché non arrivano le risposte. Le `S{N}` sotto `Decise dalle tue direttive:` hanno già un'uscita, che la session del passo ha eseguito: le porti in chat come il report le stampa, senza proporre niente, e non le metti nel messaggio di risposta. Per le aperte porti in chat la riga di sintesi e la tabella delle segnalazioni del report, copiate come il report le stampa, perché l'utente decide leggendo i tre valori di ogni riga: gravità, semplicità del rimedio e bloccante. Un report senza tabella non ne ha da copiare. Poi porti ogni `S{N}`, con la sua riga del report, e la risposta che proponi: l'uscita — `subito` · `task` · `ignora` — col perché; sull'`ignora` l'ancora, cioè il path che la segnalazione tocca, che scrivi tu nella riga se la segnalazione non lo nomina. Le scrivi nello stato (`## Domande in sospeso`) come le domande, e avvisi l'utente con `PushNotification` quando la risposta aspetta lui (§5).

- **Senza delega** → prima l'antenato della task, poi l'utente (sotto, L'antenato prima dell'utente; `directives-contract.md` di factory, §Il parent). Quando la decisione spetta all'utente, proposta e via, come per le domande (§5): l'utente risponde in prosa, e le sue parole su ogni segnalazione entrano nella sua riga, alla lettera.
- **Sotto delega** → scegli tu l'uscita di ogni segnalazione, col metro dell'orchestrator (`orchestrate-perimeter` §3, La delega dell'utente), scrivi in chat il perché di ognuna e mandi subito. La copertura di §5 vale per le domande, non per le segnalazioni: sotto delega una segnalazione non scala perché l'utente non ne ha parlato. Scalano solo i tre casi che restano sempre all'utente (§5) e le segnalazioni riservate all'utente.
- **Le segnalazioni riservate all'utente** sono quelle con la riga `motivo: reserved`, `motivo: interpella` o `motivo: decisa`: scalano anche sotto delega, perché una direttiva dell'utente prevale sul giudizio di chi guida (`directives-contract.md` di factory, §La valutazione), e non passano dall'antenato. Seguono proposta e via.

**L'antenato prima dell'utente.** Un antenato della task può avere una direttiva `judgment`, cioè una delega permanente dell'utente sulle segnalazioni delle sue task (`${CLAUDE_PLUGIN_ROOT}/docs/escalation-format.md`). Senza delega in questa chat, invia la richiesta all'antenato per conto del passo:

```bash
"${CLAUDE_PLUGIN_ROOT}/scripts/task/escalate.sh" --project-root "<PROJECT_ROOT>" request <TaskID> --guide \
  --session <sessionId del passo> --skill run-task|checkpoint-task <<'SEGNALAZIONI'
<la sezione 🚦 Segnalazioni del report, copiata>
SEGNALAZIONI
```

Lo script inoltra le sole segnalazioni che l'antenato può decidere, anche quando la sezione ne contiene altre. Riporta in chat ogni riga `REPORT|`, senza il prefisso. Poi, secondo `REQUEST=`:

- **`inviata`** → porti in chat le segnalazioni inoltrate senza proporre risposte, scrivi nello stato `turno: <n> · segnalazioni all'antenato <PARENT> · richiesta <REQUEST_ID> in <PARENT_ROOT>`, e aspetti con un comando Bash in background (`run_in_background: true`, timeout `7200000` ms):

  ```bash
  loom-deck-escalate status <REQUEST_ID> --wait 7000 --root "<PARENT_ROOT>"
  ```

  Uscita `0`: la session dell'antenato ha risposto alla session del passo, che sta registrando le decisioni in un turno nuovo. Aspetta la fine di quel turno (§4) e leggilo: le segnalazioni che l'antenato ha lasciato all'utente vi compaiono con un pacchetto, e per quelle valgono proposta e via. Un'altra uscita: riporta il motivo, poi proposta e via su tutte.
- **`nessuna`**, **`rifiutata`** o un exit diverso da zero → proposta e via.

L'utente può rispondere mentre l'antenato decide: mandi la sua risposta come sempre, e la session del passo non registra la decisione dell'antenato sulle stesse segnalazioni (`directives-contract.md` di factory, §La visibilità delle decision). Una segnalazione passa dall'antenato una volta sola: quelle che chiudono un turno di risposte vanno all'utente.

Il messaggio parte con `reply`, come in §5:

```
Risposte alle segnalazioni di T<id> — approvate dall'utente, inviate dalla conversazione <SID corto> che guida il passo.

S1 → subito: <le parole dell'utente>
S2 → ignora
```

```
Risposte alle segnalazioni di T<id> — decise dalla conversazione <SID corto> che guida il passo, su delega dell'utente.
<le parole della delega, intere>
Scrivi gli scenari di triage con --chi delega e la riga sopra, intera, in --delega.

S1 → subito: <le tue parole: cosa fare, e perché>
S2 → ignora: <le tue parole>
```

La sessione del passo riconosce le due firme (`run-task` §8, `checkpoint-task` §Segnalazioni, `triage-format.md` §La decisione su delega): con la prima scrive scenari `umano`, con la seconda scenari `delega`. Le parole dopo l'uscita diventano l'approfondimento dello scenario: scrivile per chi le leggerà senza questa conversazione. Valgono le regole di §5 sul messaggio: la seconda forma appena una riga è decisa su delega, le parole della delega copiate intere dallo stato, la firma «approvate dall'utente» solo dopo il via.

A risposte mandate la sessione del passo scrive gli scenari, esegue i `subito`, apre le `task` e chiude il turno: il turno dopo lo leggi come il passo che segue, run o checkpoint.

### Una domanda in prosa

Un turno di run o di checkpoint che chiude su una domanda — il checkpoint chiede per esempio se impostare `drainable` — la porta in chat come una domanda del preflight, con la stessa regola di copertura (§5). Il messaggio apre con `Risposta alla tua domanda — approvata dall'utente, inviata dalla conversazione <SID corto> che guida il passo.`, oppure con `Risposta alla tua domanda — decisa dalla conversazione <SID corto> che guida il passo, su delega dell'utente.` e le parole della delega sulla riga sotto.

## 7. La fine del passo, e lasciarlo

**Il preflight** è finito quando il testo finale dice che le decisioni sono congelate e committate, e non chiede altro. Rileggi il blocco nuovo di `## Decisions` nel task file e il suo commit (`git log -1 --format='%h %s' -- <task file>`), e di' all'utente in una riga: il commit, quante decisioni e quante proposte.

**Il run** è finito quando il ciclo è chiuso (§6): il checkpoint risulta pulito, o le risposte alle sue segnalazioni sono registrate. Rileggi i DLV (`task-deliverables.sh <TaskID>`), la Prog nel task file e il commit del checkpoint (`git log -1 --format='%h %s' -- <task file>`), e di' all'utente in una riga: i DLV chiusi, il commit, la Prog, e i DLV del perimetro eseguibile rimasti aperti col loro motivo.

Poi la testa dello stato diventa `Stato: chiuso · SID`. La conversazione del passo resta nel deck sotto la sua task: è headless, non c'è niente da chiudere.

**Lasciare il passo.** L'utente può chiedere di lasciarlo — «lascia il passo», «lo prendo da un'altra conversazione»: la testa diventa `Stato: lasciato · SID`, e la conversazione che rilancia la skill sulla stessa task lo riprende (§La ripresa). Da qui non mandi più niente al passo.

## Lo stato su disco

Un file per task: `STATE_FILE` di `drive_state.py`, `.claude/loom/drive/T<id>.md`. Sta sotto `.claude/loom/`, che git ignora, perché sopravviva a una compaction e a una chiusura senza finire in un commit. Lo scrivi col tool `Write`, intero a ogni cambio, e lo **rileggi dopo ogni compaction del contesto**, prima di decidere il passo successivo: delega, fase del ciclo e domande in sospeso stanno lì.

```markdown
Stato: aperto · <SID>
Task: T<id> · Created on <CREATED_ON>

# drive-task T<id> — stato

## Passo
- passo: preflight | run
- sessionId: <sessionId del passo>
- titolo: <titolo>
- turno: <n> · in corso | domande in sospeso | segnalazioni in sospeso | segnalazioni all'antenato <PARENT> · richiesta <REQUEST_ID> in <PARENT_ROOT> | risposte mandate | fermo · <motivo> | chiuso
- aperto alle: <ora>
- perimetro: <SCOPE_RESOLVED> · <la spec dell'utente | tutti gli aperti>
- fase: run | checkpoint dal turno <n> · avanzamenti <m>

## Delega
- no | sì dal <ora>: «<le parole della delega>»

## Domande in sospeso
- nessuna | D<n> | S<n> · <di cosa> · all'utente dal <ora>

## Risposte mandate
- nessuna | turno <n> · D<n>, S<n> · approvate dall'utente | su delega
```

Le righe `perimetro:` e `fase:` le scrive solo un run. Le due righe di testa le legge `drive_state.py check` a ogni lancio. `Stato:` dice chi tiene il passo — `aperto`, `lasciato`, `chiuso` più il `sessionId` di chi lo guida —, `Task:` l'identità: l'id di una task purgata può tornare a una task nuova, e uno stato con un altro `Created on` vale come assente. Il titolare serve perché una headless ferma su domande non ha un processo, e fra due turni `reply` non rifiuta nessuno: senza, una seconda conversazione risponderebbe allo stesso passo mentre la prima aspetta ancora.

### La ripresa

| `STATE` | Cosa trovi | Cosa fai |
|---|---|---|
| `assente` · `altro` · `chiuso` | nessun passo aperto | passo nuovo (§2), e lo stato viene sovrascritto |
| `mio` | il passo di cui questa conversazione è titolare | ripresa completa, delega compresa |
| `lasciato` | un passo che il titolare ha lasciato | ripresa senza la delega: diventi titolare |
| `morto` | un passo aperto da una conversazione non più viva | ripresa senza la delega: diventi titolare |
| `vivo` · `illeggibile` | — | stop (§1) |

In una ripresa leggi lo stato con `Read` e riscrivi l'intestazione `Stato: aperto · SID`; con `lasciato` e `morto` la delega viene riportata a `no`, perché vale solo nella chat in cui l'utente l'ha concessa, e l'utente la concede di nuovo qui se la vuole. Segnalalo in una riga, indicando il titolare precedente. Poi rileggi una volta il turno del passo (`STEP_SESSION`), senza `--wait`:

```bash
loom-deck-headless status <STEP_SESSION> --root "<PROJECT_ROOT>"
```

Con `in corso` passi all'attesa (§4); con `turno chiuso` leggi il testo finale secondo §5, da cui seguono le domande o le segnalazioni da portare in chat, il ciclo del run (§6) o la chiusura (§7); `errore` e `permesso negato` si gestiscono come in §5. Una ripresa riprende il passo registrato nello stato (`STEP_KIND`), anche quando la skill viene rilanciata con il solo `<TaskID>`. Quando la riga `turno:` riporta `segnalazioni all'antenato`, riprendi l'attesa della richiesta (§6, L'antenato prima dell'utente). In un run conta anche la fase: quando trovi `fase: checkpoint dal turno <n>` e il turno del deck, cioè il campo `state.turn` di `status <STEP_SESSION> --json`, è minore di `<n>`, la richiesta di checkpoint non è stata inviata, e la invii tu (§6).
