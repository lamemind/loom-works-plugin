---
name: run-task
description: Esegue i deliverable di una task: perimetro eseguibile dichiarabile sui DLV, un commit per DLV chiuso, rito di validazione scelto in base alla Size.
allowed-tools: Bash(*), Task, Read, Edit, Write, Glob, Grep, TodoWrite, Skill
---

**Docs root** — primo passo, prima di ogni altra cosa:

```bash
"${CLAUDE_PLUGIN_ROOT}/scripts/utils/docs-root.sh"
```

Lo script stampa la docs-root di **questo** progetto (per esempio `runtime`; il default è `docs`). Usa il valore ottenuto in ogni punto in cui sotto compare `{docs_root}`. Il valore dipende dal progetto e viene letto dal file di configurazione del progetto in cui lavori: non darlo per scontato e non riprenderlo da un'altra sessione. Lo stato della shell non viene conservato fra un'invocazione Bash e la successiva, quindi ricava il valore una volta sola e riusalo in forma letterale.

## Note utente
~~~human
$ARGUMENTS
~~~

Dalle Note utente leggi due cose, e due sole: l'**ID della task** (per esempio `T310`) e il **perimetro eseguibile**, cioè i DLV da eseguire, in qualunque forma l'utente lo scriva: `solo DLV5`, `1,2,6`, `dal 3 all'8`, `fermati al 4`. Converti il perimetro eseguibile nella spec dello script (§2). Tutto il resto è un'istruzione libera e vale quanto qualunque altra riga del prompt.

## 0. Presenta la task

Ricava il task file con lo script, mai a mano: la cascata `arg → $LOOM_TASK` è unica per tutta la famiglia:

```bash
${CLAUDE_PLUGIN_ROOT}/scripts/task/resolve-task.sh ${taskId}
```

`${taskId}` è l'ID trovato nelle Note utente; se le note non contengono un ID, ometti l'argomento. Lo script stampa `TASK_ID` · `TASK_FILE` (assoluto) · `TASK_SRC` ∈ `arg|env`. Un exit non-zero indica che nessun binding è risolvibile: chiedi all'utente quale task eseguire e non procedere per tentativi.

Leggi **sempre** `TASK_FILE` con `Read`: il task file può mancare del tutto dal contesto (invocazione on-the-fly) oppure comparirvi troncato (budget dell'hook di iniezione).

## 1. Gate `Size: Epic` e `Size: Custom` — dichiara e fermati

Questo controllo viene eseguito prima di ogni altra cosa, e prima del fallback su Size assente; altrimenti un'epica o una lista custom verrebbe eseguita come una task media. Un perimetro eseguibile dichiarato nelle Note utente **non** apre il gate.

Una task `Size: Epic` è un contenitore: tutto il suo lavoro sta nelle task child. Una task `Size: Custom` è una lista custom, cioè il perimetro orchestrabile che elenca nel proprio task file le task di epiche diverse e le task orfane, e tutto il suo lavoro sta nei membri (`${CLAUDE_PLUGIN_ROOT}/docs/perimeter-format.md`); `Size: Mandate`, il nome precedente, ha lo stesso valore. Nessuna delle due ha un lavoro eseguibile proprio. Non aprire nessun deliverable e non scrivere codice. Stampa invece:

- che `${taskId}` è un'epica, o una lista custom, e che `run-task` non la esegue
- l'elenco dei membri con la loro Prog, ottenuto da `${CLAUDE_PLUGIN_ROOT}/scripts/task/resolve-task.sh ${taskId} --members`: le task child per un'epica, la lista `## Membri` per una lista custom. Una riga `TASK_MEMBER_MISSING=<id>` indica un membro dichiarato senza task file, che compare nell'elenco come tale
- l'invito a eseguire un membro (`/loom-works:run-task T{N}`) o a chiedere il quadro della situazione con `/loom-works:recap-status-epic ${taskId}`

Poi termina, senza promozione, senza ping TTS e senza fase Doc Impact, perché non è stato fatto nessun lavoro.

## 2. Perimetro eseguibile — quali DLV entrano

I deliverable sono **oggetti indirizzabili**, numerati **per posizione a partire da 1** sulle checkbox in colonna zero di `## Deliverables Checklist`. Non contare i deliverable a occhio: il conteggio viene eseguito dallo script che spunta anche le voci (§6), perché due conteggi diversi divergerebbero al primo task file con una forma inattesa.

```bash
${CLAUDE_PLUGIN_ROOT}/scripts/task/task-deliverables.sh ${taskId} [--scope "1,3-5"]
```

- **Nessun perimetro eseguibile nelle Note utente** → invoca lo script senza `--scope`: il perimetro eseguibile comprende **tutti i DLV ancora `[ ]`**, nell'ordine del file.
- **Perimetro eseguibile dichiarato** → convertilo in una spec: una lista `1,2,6`, un range `3-8` o una combinazione dei due, `1,3-5,9`. «Fermati al 4» su una task ai primi DLV diventa `1-4`.

Lo script stampa una riga per ogni deliverable, `DLV|<n>|open⎪done|in⎪out|<testo>`, più `SCOPE_RESOLVED` e `SCOPE_COUNT`. Il testo è sempre l'ultimo campo perché può contenere `|`.

**Con un exit non-zero fermati e riporta l'errore all'utente.** Lo script rifiuta un indice fuori range, una spec malformata, un perimetro eseguibile vuoto e un DLV già `[x]` nominato esplicitamente: un deliverable completato non viene mai rieseguito, nemmeno quando è l'unico richiesto, e per rifarlo davvero l'utente toglie la spunta a mano. Non ripiegare su «eseguo quello che ho capito»: un run-task che lavora su un insieme diverso da quello annunciato è indistinguibile a valle da uno corretto.

**Dichiara il perimetro eseguibile in apertura**, prima di aprire qualunque file di lavoro; la dichiarazione è il contratto con chi ti ha invocato:

```
🎯 Perimetro eseguibile: DLV 3, 5, 6 di 8
   ▶ DLV3 <maniglia>
   ▶ DLV5 <maniglia>
   ▶ DLV6 <maniglia>
   ⏸ fuori dal perimetro eseguibile: DLV1, 2, 4, 7, 8
   ✔️ già chiusi: (nessuno)
```

## 3. Gate preflight — mai partire con dubbi architetturali aperti

Il piano deve essere chiaro **prima** che tu scriva codice. Le aspettative vengono congelate da `preflight-task`, non da te: questa skill non pone nessuna domanda architetturale inline.

- **Size L** → preflight **obbligatorio**. Senza preflight la task viene rifiutata: fermati e rimanda a `/loom-works:preflight-task ${taskId}`.
- **Size S/M** → preflight **preteso quando emergono dubbi**. Finché la strada è chiara procedi; al primo dubbio architetturale fermati e rimanda, senza decidere tu e senza chiedere in chat.

Il blocco `## Decisions` datato nel task file attesta lo stato «Preflight fatto», e vale anche un marker esplicito di «nessuna ambiguità». La Prog 🟢 è il glifo derivato, mentre la fonte è il file.

**Non vale un blocco il cui heading contiene `— premessa decaduta`**: quel blocco registra un preflight che si è fermato davanti a una premessa smentita dalla misura, senza porre domande. Se è il blocco `### Preflight` più recente, fermati **qualunque sia la Size** e rimanda prima alla ricostruzione delle premesse nel task file, poi a `/loom-works:preflight-task ${taskId}`: i DLV poggiano su un meccanismo che la misura ha smentito, e la loro esecuzione produce lavoro ben formato su un terreno falso.

## 4. Rito di validazione — lo sceglie `Size`

`Size` e perimetro eseguibile sono **ortogonali**: Size stabilisce quanta validazione e quanta pianificazione precedono il codice, il perimetro eseguibile stabilisce su quali DLV si lavora.

| Size | Rito |
|------|------|
| **S** | Nessuno. Leggi, implementa, testa ed esegui la build. |
| **M** | Validazione leggera: requisiti chiari e dipendenze dichiarate presenti. Usa `TodoWrite` solo se servono più di 3 passi distinti. |
| **L** | Validazione profonda (collocazione dell'implementazione, requisiti a monte verificabili e presenti, librerie esterne dichiarate) · scomposizione con `TodoWrite` in micro-step, ciascuno validabile · piano top-down prima di modificare il codice. |

Size assente → tratta la task come **M**.

Nessuna Size prevede checkpoint di feedback: il punto di fermo è il commit di ogni DLV descritto in §6, e una task L può chiudersi in un'unica passata. L'esecuzione è unsupervised: qualità e correttezza prevalgono sulla velocità, e l'utente controllerà ogni riga.

## 5. Promozione a 🟡 — subito prima di scrivere codice

Dopo i gate (§1, §3), e dopo il piano quando Size è L:

```bash
${CLAUDE_PLUGIN_ROOT}/scripts/task/promote-wip.sh ${taskId}
```

Lo script aggiorna insieme la cella `Prog`, il nodo del grafo e il campo `Progress` del task file, poi esegue da sé il commit e il push. Promuove **solo da 🔵 e da 🟢**; da ✔️ o 🔒 dichiara il no-op e non modifica niente, così un id sbagliato non riapre una task chiusa.

Il commit è dedicato e immediato perché `tasks.md` è condiviso: una promozione lasciata fuori da un commit finisce nel commit della prima altra sessione che ne esegue uno, con il contenuto giusto e l'attribuzione sbagliata.

## 6. Il ciclo — un DLV alla volta

Per ogni DLV del perimetro eseguibile, **in ordine**:

1. **Lavora** il deliverable fino a chiuderlo davvero: implementa, testa ed esegui la build.
2. **Spunta** la voce: `${CLAUDE_PLUGIN_ROOT}/scripts/task/task-deliverables.sh ${taskId} --check <n>`
3. **Committa** solo il codice di quel DLV, insieme alla spunta appena scritta:

   ```bash
   source "${CLAUDE_PLUGIN_ROOT}/scripts/utils/lib.sh" \
     && lw_git_add_n_commit "run(${taskId}): DLV<n> <maniglia>" <path>... "${TASK_FILE}" \
     && lw_git_push "$(lw_current_branch)" \
     && git log -1 --format='DLV_SHA=%h' -- "${TASK_FILE}"
   ```

   La pathspec è **obbligatoria** e la componi tu, elencando i file che hai modificato per quel deliverable, perché l'indice è un'area comune del worktree e un commit senza path include anche ciò che altre sessioni hanno messo in stage. La pathspec tiene inoltre separato un DLV dal successivo.

   `DLV_SHA` è il commit del DLV, ricavato come l'ultimo commit che modifica il task file e non come `HEAD`, perché un'altra sessione sullo stesso worktree può eseguire un commit fra il tuo commit e la riga successiva. Il valore compare solo se il commit e il push sono riusciti.
4. **Hook di progetto** — solleva l'evento `deliverableDone` solo se il passo 3 ha stampato `DLV_SHA`:

   ```bash
   "${CLAUDE_PLUGIN_ROOT}/scripts/config/project-config.sh" hooks deliverableDone --task ${taskId} --dlv <n> --sha <DLV_SHA>
   ```

   Se manca `DLV_SHA`, il commit o il push non è riuscito: l'evento non viene sollevato, perché la skill hook riceverebbe un commit che le altre sessioni non vedono, e il guasto viene riportato in §8.

   - **Nessuna riga, exit 0** → il progetto non dichiara hook su questo evento: passa al DLV successivo.
   - **Righe `HOOK|<i>|<skill>` e una riga `ARGS=<argomenti>`** → per ogni `HOOK`, nell'ordine di `<i>`, invoca il tool `Skill` con `skill` = `<skill>` e `args` = il valore di `ARGS` copiato tale e quale. Invoca una skill alla volta: la successiva parte quando la precedente ha dichiarato il suo esito.
   - **Exit non-zero** → non invocare nessuna skill per questo DLV. Il messaggio dello script indica il guasto: blocco `hooks` non valido, jq assente, oppure task, DLV o sha non risolvibili.

   **Un hook non ferma mai il ciclo.** Il DLV ha già il commit e il push, e l'hook non lo riapre. Una skill che non esiste, che restituisce un errore o che dichiara un esito di fallimento produce un avviso in linea, `⚠ hook <skill> fallito su DLV<n>: <motivo>`, e una riga in §8; le skill successive della lista e i DLV successivi vengono eseguiti comunque. Non ripetere il tentativo: un hook fallito a metà può aver già scritto fuori dal repo (un commento sull'issue), e un secondo tentativo scriverebbe quel contenuto due volte. Un exit non-zero dello script segue la stessa regola: produce `⚠ hook deliverableDone non invocati su DLV<n>: <messaggio>` e una sola riga in §8, anche se si ripete a ogni DLV.

   Il body di una skill hook viene inserito nel contesto a ogni invocazione e vale soltanto per quell'hook. Quando la skill ha dichiarato l'esito, tornano a valere le regole di questo ciclo: prossimo DLV del perimetro eseguibile, commit leggero, nessuna fase doc. Il lavoro della skill hook resta suo: non viene spuntato e non entra nel commit di nessun DLV.

Il commit è **leggero**: contiene il codice e la spunta, e non modifica `Prog`, il Progress Log o l'inbox. Il tracking e la doc restano compito di `checkpoint-task`, l'unico che chiude la task (✔️, `Done at`, spostamento delle nozioni). Non svolgere qui il suo lavoro.

Se non riesci a chiudere un DLV, **non spuntarlo e non committarlo come fatto**: fermati, dichiara quale DLV è e perché, e lascia intatti quelli successivi. Un DLV non chiuso non solleva `deliverableDone`.

## 7. Chiusura

```bash
source "${CLAUDE_PLUGIN_ROOT}/scripts/utils/say.sh" && say_auto "$(say_id ${taskId}) done"
```

In caso di blocco reale: `say_auto "$(say_id ${taskId}) blocked"`.

Poi riporta quali DLV sono chiusi e quali restano aperti nel task file e, per ogni DLV chiuso, gli hook invocati con il loro esito (quando il progetto ne dichiara), e suggerisci `/loom-works:checkpoint-task` per il checkpoint (Prog, Progress Log, fase doc). Il report si chiude sempre con la sezione `🚦 Segnalazioni` (§8).

## 8. 🚦 Segnalazioni — la sezione fissa del report

> Stato e requisiti rinviati: factory · T12 §Custodia — un limite del triage va segnalato lì, e non va aperta una task qui.

Una segnalazione è un problema incontrato durante il lavoro che richiede una decisione: un difetto fuori perimetro, un rischio, un residuo, una cosa che hai lasciato com'era, una cosa che hai corretto di tua iniziativa. Ogni segnalazione ha tre uscite: **subito** (viene risolta ora), **task** (diventa una task) e **ignora** (il rimedio non viene eseguito e, se la segnalazione si ripresenta, viene riportata). Ogni decisione viene registrata su disco come **scenario**. Formato e sede: `${CLAUDE_PLUGIN_ROOT}/docs/triage-format.md`.

**La sezione compare sempre, anche vuota**: l'assenza di segnalazioni è un fatto dichiarato, non una dimenticanza. La forma è fissa, perché chi rilegge i transcript cerca proprio questa forma:

```
**🚦 Segnalazioni**

<la riga di sintesi>

| Segnalazione | Gravità | Semplicità del rimedio | Bloccante |
| --- | --- | --- | --- |
| S{N} <la segnalazione in poche parole> | <gravità> | <semplicità> | <bloccante> |
| S{N} <ciò che hai corretto, in poche parole> | <gravità> | <semplicità> | <bloccante> |

**S{N}** — <la segnalazione, su una riga>
  subito · task · ignora
**S{N}** — <ciò che hai corretto di tua iniziativa, su una riga>
  ☑ subito (agente) · task · ignora
```

Senza segnalazioni, la sezione è una riga sola, senza tabella: `**🚦 Segnalazioni** — nessuna`.

**Con almeno una segnalazione, la tabella e la riga di sintesi compaiono fra il titolo e le righe `**S{N}** — `.** L'umano decide leggendo la tabella, spesso con una sola regola per tutte le righe («le semplici subito», «i bloccanti come ritieni opportuno»), e una regola del genere può essere applicata riga per riga solo a valori chiusi.

- **Una riga per segnalazione**, nell'ordine delle `S{N}`, comprese le segnalazioni che hai corretto di tua iniziativa. La prima cella contiene `S{N}` senza grassetto e la segnalazione in poche parole: il testo intero compare nella riga `**S{N}** — ` sottostante, e lo scenario cita quel testo.
- **Ogni cella contiene un solo valore, preso dal vocabolario chiuso della sua colonna:**
  - **Gravità** — che cosa accade se la segnalazione resta com'è. `alta`: il problema, lasciato com'è, produce un guasto silenzioso, la perdita di un dato o di un segnale, un'esposizione di sicurezza, oppure la rottura di un contratto che altri componenti leggono. `media`: il problema produce un malfunzionamento o un risultato sbagliato che chi lo incontra vede e può aggirare. `bassa`: il problema non modifica il comportamento: forma, leggibilità, un residuo.
  - **Semplicità del rimedio** — quanto costa risolverla. `alta`: il rimedio è noto, tocca pochi punti di un file, non richiede alcuna decision e viene completato nella conversazione del report. `media`: il rimedio è noto, ma tocca più file o più componenti, oppure richiede la scrittura di test. `bassa`: il rimedio non è noto, oppure richiede una decision di design, una misura o un lavoro in un altro progetto.
  - **Bloccante** — `sì, per <cosa blocca>`: un lavoro non può procedere o chiudersi finché la segnalazione resta aperta, e `<cosa blocca>` nomina quel lavoro: un DLV, un criterio di accettazione, la chiusura della task, il rilascio, un'altra task. `no`: nessun lavoro attende la chiusura della segnalazione.
- **La riga di sintesi** nomina le segnalazioni bloccanti con ciò che bloccano, dichiara che le altre non bloccano e indica la più grave, o le più gravi a parità di gravità: «Blocca S{N}, per <cosa blocca>; non bloccano S{N} e S{N}; la più grave è S{N}.» Senza bloccanti: «Nessuna blocca; la più grave è S{N}.»
- **I valori sono il tuo self-report, non una misura.** I valori vengono assegnati da te, che hai prodotto la segnalazione, e nessun altro attore li verifica: l'umano li legge come guida e poi sceglie l'uscita. Definizioni e regola: `${CLAUDE_PLUGIN_ROOT}/docs/triage-format.md` §La tabella delle segnalazioni.
- **Ogni scenario riporta i tre valori della riga della sua `S{N}`**, copiati senza modifiche dalla tabella: sia lo scenario che scrivi prima di stampare la sezione, sia quelli che scrivi dopo la risposta. I valori restano i tuoi anche quando l'umano li contesta, e la sua correzione viene registrata nell'approfondimento. Il valore di Bloccante va scritto fra virgolette doppie e senza backtick, perché la shell eseguirebbe come comando il testo fra backtick.

- **`S{N}` parte da 1 in questo report**, e la riga contiene l'id e la segnalazione, nient'altro: lo scenario cita byte per byte il testo dopo `— `.
- **Un hook di progetto fallito è sempre una segnalazione** (§6, passo 4): `S{N} — hook <skill> fallito su DLV<n>: <motivo>`, oppure `S{N} — hook deliverableDone non invocati: <messaggio dello script>`. L'avviso in linea si perde nel transcript; l'umano decide sulla riga di questa sezione.
- **Ciò che hai corretto di tua iniziativa compare dentro la sezione, con «subito» già marcato e chi = agente, e mai in un inciso del report.** «Ho corretto un difetto pre-esistente» è una decisione che hai già preso: l'umano può ribaltarla solo se la vede fra le segnalazioni. Prima di stampare la sezione scrivi lo scenario della correzione:

  ```bash
  "${CLAUDE_PLUGIN_ROOT}/scripts/task/triage.sh" scenario --slug <slug> --uscita subito --chi agente \
    --momento flusso --skill run-task --gravita <gravità> --semplicita <semplicità> \
    --bloccante "<bloccante>" --no-commit <<'SCENARIO'
  <la segnalazione, identica al testo della riga S{N}>
  SCENARIO
  ```

- **Tu non ignori.** Anche una segnalazione che ritieni irrilevante va riportata con le tre uscite: un ignora deciso da te equivale a una segnalazione non stampata, e lo script rifiuta quell'uscita con `--chi agente`.

Gli scenari vengono scritti con `--no-commit`, uno per segnalazione, e committati insieme; i path da committare sono quelli che lo script stampa (`-> scenario scritto:`):

```bash
source "${CLAUDE_PLUGIN_ROOT}/scripts/utils/lib.sh" \
  && lw_git_add_n_commit "triage(${taskId}): <N> scenari" <path>... \
  && lw_git_push "$(lw_current_branch)"
```

### Le direttive dell'umano, prima della sezione

**Con almeno una segnalazione, prima di comporre la sezione, un comando confronta le segnalazioni con le direttive dell'umano.** Una direttiva è una regola permanente che nomina una classe di segnalazioni e la loro uscita. Contratto: `${CLAUDE_PLUGIN_ROOT}/docs/triage-format.md` §Le direttive. Le sezioni citate fra parentesi qui sotto appartengono a `triage/directives-contract.md` di factory, la fonte delle regole, che non va aperta durante l'esecuzione.

```bash
"${CLAUDE_PLUGIN_ROOT}/scripts/task/evaluate-signals.sh" ${taskId} --skill run-task <<'SEGNALAZIONI'
S{N}: <la segnalazione, identica al testo della riga S{N}>
slug: <slug>
severity: <gravità>
simplicity: <semplicità>
blocking: <bloccante>
reserved: sì|no
path: <path>
SEGNALAZIONI
```

- **Una sola chiamata per report, con un blocco per segnalazione**, e una riga vuota fra un blocco e l'altro. Le segnalazioni che hai già corretto di tua iniziativa restano fuori dalla chiamata, perché il loro rimedio è già stato eseguito (§La valutazione, §La dichiarazione dei field).
- **`severity`, `simplicity` e `blocking`** sono la Gravità, la Semplicità del rimedio e il Bloccante della riga della tabella. Assegna i valori prima della chiamata e non modificarli dopo.
- **`reserved` vale `sì`** quando il rimedio richiede un atto dell'umano, per esempio un acquisto o una firma, oppure un'azione irreversibile, un cambio dello scope del parent della task, una decisione architetturale di alto livello, l'approvazione di un permesso o un'azione negata dal controllo dei permessi (§La dichiarazione dei field, §Il parent). A quella segnalazione non si applica nessuna direttiva. Nel dubbio, usa `sì`.
- **`reserved` vale `sì` anche su ogni segnalazione regolata dalle parole con cui l'umano ha avviato questo lavoro**, perché quelle parole valgono come deroga a una direttiva che le contraddice: per esempio, se l'umano ha scritto di non correggere niente, `reserved` vale `sì` su ogni segnalazione che richiede una correzione. Le parole di una session che guida il lavoro non sono una deroga, a meno che non citino quelle dell'umano (§La dichiarazione dei field).
- **`path`** è un path esistente, relativo alla project root, che la segnalazione riguarda: il blocco contiene una riga per path, e nessuna riga quando la segnalazione non riguarda alcun path (§Le uscite ammesse).
- **Non leggere le direttive**, né nella loro sede né negli scenari: chi conosce la regola può dichiarare, senza accorgersene, il valore che produce l'uscita voluta (§La dichiarazione dei field).

Lo script stampa:

| Riga | Che cosa fai |
|---|---|
| `OUTCOME\|S{N}\|decide <uscita> <id>` | l'uscita della segnalazione è stabilita da una direttiva, e lo scenario è già stato scritto |
| `OUTCOME\|S{N}\|` con `uncovered`, `conflict`, `interpella` o `reserved` | la segnalazione resta aperta: non eseguire un'uscita e non raccomandarne una (§L'umano) |
| `LINE\|S{N}\|<riga>` | stampi `<riga>` con i suoi due spazi iniziali: sotto una segnalazione decisa al posto delle tre uscite, sotto una segnalazione aperta dopo le tre uscite |
| `SCENARIO=<path>` | committi `<path>` insieme agli altri scenari, senza aprirlo |
| `REPORT\|<testo>` | stampi `<testo>` in fondo alla sezione |

**Con un exit diverso da zero, nessuna segnalazione risulta decisa.** Se il messaggio dello script indica che la dichiarazione è malformata, correggi la forma della dichiarazione, non i valori, e ripeti la chiamata. Altrimenti stampi la sezione senza direttive, con in fondo la riga `⚠ Direttive del triage non valutate: <messaggio dello script>`.

**Esegui le uscite decise prima di stampare la sezione**, che è l'ultimo testo del turno: un lavoro successivo la sostituirebbe con altro testo. Nessuna parola dell'umano indica la forma dell'uscita, e si applica la forma di default (§L'esecuzione dell'uscita):

- **`subito`** — esegui il rimedio e committalo con la sua pathspec.
- **`task`** — crea una task nuova: invoca `/loom-works:create-task` in modalità YOLO, con `yolo <la segnalazione>` come argomento. Non aggiungere mai un DLV a una task esistente, perché la scelta della task che ospita il lavoro spetta all'umano.
- **`ignora`** — non resta altro da eseguire.

Le uscite `subito` e `task` vengono eseguite nel progetto che la segnalazione nomina, oppure in questo. In un altro progetto le esegue una session figlia (`${CLAUDE_PLUGIN_ROOT}/docs/triage-format.md` §L'uscita eseguita in un altro progetto).

- **Un'uscita che non riesci a eseguire torna all'umano**, per esempio per un permesso negato, per un progetto che non viene risolto o per un gate rosso: stampi la segnalazione sotto `Da decidere:`, con le tre uscite e la riga ``  motivo: decisa <uscita> dalla direttiva `<id>`, non eseguita: <perché>``. Lo scenario già scritto non viene rimosso.
- **Una segnalazione che nasce da un rimedio** va sotto `Da decidere:`, con la riga `  motivo: nata da un rimedio`. Non passi la segnalazione allo script: un rimedio che genera segnalazioni coperte avvierebbe un ciclo senza limite (§La valutazione).

**Le segnalazioni decise vengono stampate fra la tabella e le segnalazioni aperte**, e l'umano non deve rispondere alle segnalazioni decise (§La visibilità delle decision):

```
Decise dalle tue direttive:

**S{N}** — <la segnalazione, su una riga>
  ☑ <uscita> · direttiva `<id>`

Da decidere:

**S{N}** — <la segnalazione, su una riga>
  subito · task · ignora
  motivo: <motivo>
```

- **Le due etichette compaiono solo con almeno una segnalazione decisa.** Una segnalazione che hai corretto di tua iniziativa va sotto `Da decidere:`.
- **L'ordine è fisso**: chi rilegge il report attribuisce un `☑` alla segnalazione che lo precede, e un `☑` in fondo farebbe sembrare decisa l'ultima segnalazione aperta.
- **La tabella comprende tutte le segnalazioni**, e la riga di sintesi riguarda solo le segnalazioni da decidere.
- **Se ogni segnalazione ha l'uscita stabilita da una direttiva**, il titolo della sezione è `**🚦 Segnalazioni** — tutte decise`, e la sezione non contiene né la riga di sintesi né la parte `Da decidere:`.

### L'antenato che decide prima dell'umano

**Con almeno una segnalazione aperta, subito prima di stampare la sezione, invia la richiesta all'antenato.** Un antenato della task, cioè una task lungo la catena dei `**Parent Task**`, può avere una delega permanente dell'umano sulle segnalazioni: una direttiva `judgment`. Lo script cerca l'antenato più vicino che ha una direttiva di questo tipo e richiede al deck una session di quell'antenato (`directives-contract.md` di factory, §Il parent). Contratto: `${CLAUDE_PLUGIN_ROOT}/docs/escalation-format.md`.

```bash
"${CLAUDE_PLUGIN_ROOT}/scripts/task/escalate.sh" request ${taskId} --skill run-task <<'SEGNALAZIONI'
<la sezione, identica a quella che stamperai>
SEGNALAZIONI
```

- **La sezione va passata intera.** Lo script inoltra solo le segnalazioni su cui la session dell'antenato può decidere, ed esclude quelle con l'uscita già stabilita da una direttiva e quelle riservate all'umano, che portano la riga `motivo: reserved`, `motivo: interpella` o `motivo: decisa`.
- **Ogni riga `REPORT|<testo>` va aggiunta in fondo alla sezione**, dopo l'ultima `S{N}`, senza il prefisso `REPORT|`. Se lo script non stampa righe di questo tipo, la sezione resta invariata.
- **Nessun valore di `REQUEST=` modifica il resto del report.** La sezione viene stampata intera, con le tre uscite di ogni segnalazione aperta, e il turno si chiude senza attendere la risposta dell'antenato (`directives-contract.md` di factory, §L'umano).
- **Un exit diverso da zero non interrompe il report**: in fondo alla sezione va aggiunta la riga `⚠ Segnalazioni non inoltrate: <messaggio dello script>`.

### La risposta — prosa libera, lo scenario lo scrivi tu

L'umano risponde come vuole: in prosa, dettando a voce, in ordine sparso, su una parte sola delle segnalazioni. Nessuna domanda a scelta e nessuna griglia da compilare — nessuno strumento presidia la risposta, la leggi tu nel turno dopo. Riconosci la segnalazione da `S1`, `s1`, `1` o «la prima», e per ogni segnalazione decisa scrivi uno scenario `--chi umano --momento flusso`:

```bash
"${CLAUDE_PLUGIN_ROOT}/scripts/task/triage.sh" scenario --slug <slug> --uscita subito|task|ignora --chi umano \
  --momento flusso --skill run-task --gravita <gravità> --semplicita <semplicità> --bloccante "<bloccante>" \
  [--ancora <path>]... --no-commit <<'SCENARIO'
<la segnalazione, identica al testo della riga S{N}>
<le parole dell'umano su quella segnalazione, cioè l'approfondimento>
SCENARIO
```

`--ancora` va solo con `--uscita ignora`, dove è obbligatoria: su `subito` e `task` lo script la rifiuta ed esce `1`. Poi un commit solo per tutti, con lo snippet sopra.

- **Nessun default.** La segnalazione su cui l'umano non dice niente non produce niente: non la decidi tu e non la ripresenti. Il recupero delle segnalazioni rimaste senza risposta si fa a posteriori, fuori da questa conversazione.
- **L'approfondimento è obbligatorio quando la risposta lo porta.** Sono le parole con cui l'umano accompagna l'uscita — il criterio con cui la sceglie, la forma dell'azione, il progetto dove eseguirla — e lo script le scrive alla lettera nel campo `Approfondimento` dello scenario: senza, due scenari `task` della stessa sessione restano indistinguibili. Il ritaglio di una `S{N}` è tutto ciò che l'umano dice su quella segnalazione, parola d'uscita compresa; restano fuori solo l'identificatore (`S1`, «la prima») e la punteggiatura che la separa dalle vicine. Non ritocchi niente, refusi compresi; parole dettate su più righe le unisci con uno spazio, perché il campo sta su una riga. Un'uscita, una conferma o un rifiuto senza altre parole («subito», «ok», «no») non hanno approfondimento: la seconda riga non si scrive. Una frase che vale per più segnalazioni entra nello scenario di ognuna, e i pezzi non contigui della stessa segnalazione si uniscono nell'ordine in cui compaiono con ` […] ` a segnare il salto: «S1 subito, S2 ignora ; AUTORIZZO» dà a S1 `subito […] AUTORIZZO`. Con `--chi agente` non c'è nessuna risposta da citare, e lo script rifiuta il campo.
- **Le parole dell'umano dettano la forma dell'esecuzione, non solo l'uscita.** «task» con «aggiungi un DLV alla task corrente» aggiunge il DLV e non apre nessuna task; «ci penso io» non esegue niente. Vale anche per il modo: «fallo subito ma in un subagente» resta `subito`, il modo sta nell'approfondimento, e `Uscita` resta il solo campo che si conta.
- **«subito» nel flusso è operativo**: scrivi lo scenario ed esegui, nella forma che le parole dicono.
- **«task» nel flusso è operativo come «subito»**: scrivi lo scenario e fai senza chiedere niente ciò che le parole dicono. Quando non dicono altro, apri la task: invoca `/loom-works:create-task` in modalità YOLO, con `yolo <la segnalazione>` come argomento, una task per segnalazione. «task» è già la richiesta della task: aspettare una seconda conferma lascerebbe la decisione registrata e il lavoro da nessuna parte.
- **«ignora», e ogni rifiuto** — «S2 no», «lascia perdere», «non vale la pena», un rifiuto con un motivo («S2 no, capita una volta l'anno») e la parola «scarto» detta per abitudine: lo scrivi subito, senza chiedere niente. Vuole l'ancora, il path che la segnalazione tocca. Le parole con cui l'umano accompagna il rifiuto, motivo compreso («S5 ignora: già gestito in S4»), sono l'approfondimento. Se la segnalazione torna la riporti di nuovo: nessuna uscita la fa tacere.
- **La conferma e il ribaltamento valgono uguale.** Sulla segnalazione che avevi marcato `☑ subito (agente)`, «ok» è uno scenario `subito` e «fanne una task» uno scenario `task`, entrambi `--chi umano`, accanto al tuo: non si riscrive niente, i due record sono il dato. Lo stesso vale per una segnalazione decisa da una direttiva.
- **Detta a posteriori, la stessa parola è un esito e non un'azione.** Chi rilegge il report da un'altra sessione registra con `--momento posteriori` e non esegue niente.

**Una risposta firmata «su delega» non è dell'umano.** Un messaggio che apre con una di queste tre firme arriva da una conversazione che decide al posto dell'umano, perché l'umano gliel'ha delegato:

- `Risposte alle segnalazioni di T<id> — decise dall'orchestrator di T<id del perimetro orchestrabile> su delega dell'utente.` — l'orchestrator di un perimetro orchestrabile (`orchestrate-perimeter`);
- `Risposte alle segnalazioni di T<id> — decise dalla conversazione <sessionId corto> che guida il passo, su delega dell'utente.` — la conversazione che ha lanciato questo passo con `drive-task` e lo guida;
- `Risposte alle segnalazioni di T<id> — decise dalla session di <id del progetto>·T<antenato> su delega permanente dell'utente, direttiva <id della direttiva>.` — la session di un antenato di questa task (sotto, La firma di un antenato).

La riga sotto la firma porta le parole con cui l'umano ha delegato, alla lettera. Ogni scenario di quella risposta si scrive con `--chi delega` e quelle parole intere in `--delega`, senza ritaglio: le legge prima una variabile da un heredoc fra apici, così backtick e apostrofi restano testo.

```bash
DELEGA="$(cat <<'DELEGA'
<le parole della delega, dalla riga sotto la firma, intere>
DELEGA
)"
"${CLAUDE_PLUGIN_ROOT}/scripts/task/triage.sh" scenario --slug <slug> --uscita subito|task|ignora --chi delega \
  --delega "$DELEGA" --momento flusso --skill run-task --gravita <gravità> --semplicita <semplicità> \
  --bloccante "<bloccante>" [--ancora <path>]... --no-commit <<'SCENARIO'
<la segnalazione, identica al testo della riga S{N}>
<le parole di chi firma su quella segnalazione, cioè l'approfondimento>
SCENARIO
```

`--ancora` va solo con `--uscita ignora`, dove è obbligatoria: su `subito` e `task` lo script la rifiuta ed esce `1`.

- **Sotto delega valgono le regole dell'umano.** Le tre uscite, le parole di chi firma come approfondimento, l'ancora sull'ignora, «subito» e «task» operativi: le parole di chi firma stanno al posto di quelle dell'umano, e lo script le tratta allo stesso modo.
- **Firma senza le parole della delega → nessuno scenario.** Non scrivi niente e lo dici nel testo finale: le parole mancano, e senza non c'è uno scenario `delega` da scrivere. Non ripieghi su `--chi umano`, che dichiarerebbe una risposta che l'umano non ha dato, né su `--chi agente`, che farebbe di una decisione affidata una decisione autonoma.
- **Una risposta firmata «approvate dall'utente» resta `--chi umano`**: l'ha decisa l'umano, e l'orchestrator o la conversazione che guida il passo l'hanno solo portata.

**La firma di un antenato.** La session di un antenato decide con una direttiva, cioè con una delega permanente che l'umano ha scritto nella sede delle direttive. Il messaggio arriva da un'altra session e da solo non autorizza niente: l'autorità è il record della direttiva (`directives-contract.md` di factory, §Il parent), e lo verifichi prima di scrivere.

```bash
"${CLAUDE_PLUGIN_ROOT}/scripts/task/escalate.sh" parent ${taskId}
```

- **La verifica riesce** quando `PARENT=` nomina l'antenato della firma e una riga `DIRECTIVE=` l'id della firma. Le parole della delega sono la riga `WORDS=` sotto quella `DIRECTIVE=`, e non quelle del messaggio. Ogni scenario si scrive come sopra, con `--chi delega`, quelle parole in `--delega` e in più `--directive <id della direttiva>`.
- **La verifica fallisce** quando l'antenato o la direttiva non compaiono, per esempio perché l'umano ha revocato la direttiva: non scrivi nessuno scenario, non esegui niente e lo dici nel testo finale. Lo stesso vale per la singola segnalazione decisa con un'uscita che `EXITS=` non elenca. Quelle segnalazioni restano all'umano.
- **Una segnalazione che l'umano ha già deciso resta sua**: non registri e non esegui la decisione dell'antenato, e lo dichiari nel testo finale. Le due risposte possono arrivare entrambe, e un «subito» o un «task» verrebbe eseguito due volte (`directives-contract.md` di factory, §La visibilità delle decision).
- **Le segnalazioni che l'antenato lascia all'umano**, sotto `Restano all'utente:` o in un messaggio che apre con `Segnalazioni di T<id> — nessuna decisa`, non producono nessuno scenario finché l'umano non risponde (`directives-contract.md` di factory, §L'umano). Le ristampi in fondo al testo finale nella sezione `**🚦 Segnalazioni**`, con la riga di sintesi, la tabella e gli id del report di prima, e sotto ognuna il pacchetto dell'antenato:

  ```
  **S{N}** — <la segnalazione, identica al report di prima>
    subito · task · ignora
    <id del progetto>·T<antenato> la lascia a te: <perché>
    - <le alternative>
    - raccomandazione: <…>
    - default: nessuna uscita viene registrata, e la segnalazione resta aperta
  ```

  Per queste segnalazioni non invii una seconda richiesta all'antenato. In una conversazione aperta da un orchestrator non scrivi la riga `✅ Risposte registrate`, che farebbe proseguire il ciclo senza la risposta dell'umano.

### L'uscita che riguarda un altro progetto

**Il destinatario lo porta la segnalazione.** Una segnalazione nomina di norma il progetto o i file che riguarda, e «subito» e «task» agiscono lì, senza una conferma prima del lancio. Quando l'umano nomina un progetto nelle sue parole vince quello; quando nessuno ne nomina uno resta il progetto della sessione, e si esegue qui. Lo scenario si scrive comunque qui: il destinatario sta nella segnalazione o nell'approfondimento, e non ha un campo suo.

Un altro progetto non lo scrivi da questa sessione: può tenerti in sola lettura, e una scrittura da Bash aggirerebbe il suo confine. Lo esegue una sessione figlia lanciata nella sua cartella, che ne carica `CLAUDE.md`, settings, skill e regole di commit. In ordine, con `A="${CLAUDE_PLUGIN_ROOT}/scripts/task/triage-altrove.sh"` in testa a ogni invocazione Bash — lo stato della shell non passa da una all'altra:

1. `"$A" risolvi <progetto>` stampa la cartella. Exit `2`: nessun progetto con quel nome, o più d'uno — chiedi la cartella all'umano e non lanciare. Se la cartella è quella di questa sessione, nessun figlio: esegui qui.
2. `"$A" prima --dest <cartella> --atteso task|commit` stampa lo sha di `HEAD`, da passare al gate. `--atteso task` quando il figlio apre una task nuova, `commit` per «subito» e per ogni altra forma, come un DLV aggiunto a una task che c'è già. Exit `2`: l'uscita lì non parte (una task vuole la lista task del destinatario) — dillo all'umano.
3. Scrivi il prompt del figlio in un file fuori dai due repo. Per una task nuova: `/loom-works:create-task yolo <la segnalazione, il contesto che serve a chi non ha questa conversazione, le parole dell'umano>`. Altrimenti: cosa fare, con la segnalazione e le parole dell'umano alla lettera, e la richiesta di committare con le regole del progetto e di chiudere dichiarando l'hash del commit.
4. `"$A" lancia --dest <cartella> --prompt <prompt> --out <out>` lancia il figlio: entra nella cartella, toglie all'ambiente le variabili con cui questa conversazione descrive sé stessa — `LOOM_TASK`, `PROJECT_ROOT`, `PTYXIS_PROFILE`, `LOOM_ORCHESTRATOR` e `CLAUDE_EFFORT` fra le altre —, e lancia `claude -p --permission-mode auto --output-format text` col prompt su stdin e l'output in `<out>`. Esce con l'exit code del figlio; prima del lancio, exit `1` o `2` col motivo su stderr, e il figlio non parte. La lista e cosa sposta ogni variabile: `${CLAUDE_PLUGIN_ROOT}/docs/triage-format.md` §L'uscita eseguita in un altro progetto.
5. `"$A" verifica --dest <cartella> --prima <sha> --atteso task|commit [--hash <l'hash che il figlio dichiara>]`. Il ritorno del figlio è self-report: il gate legge i commit nati nel destinatario dopo `prima`, e per una task vuole il task file aggiunto e la sua riga in `tasks.md`. Verde (exit `0`): riporta all'umano cosa è nato, id e hash. Rosso (exit `2`): nessun secondo lancio — riporta il motivo del gate e il path di `<out>`.

Due figli sullo stesso destinatario girano in sequenza, perché condividono l'intervallo del gate e il contatore degli id; su destinatari diversi vanno in parallelo.

## Artefatti e materiale di lavoro

Output intermedi che non sono codice del progetto (dump, analisi, findings, script di supporto) → dentro la **task folder**, mai sparsi nel repo né sotto `{docs_root}/tasks/`.

- La task folder vive in **project root**, dot-prefixed; il campo `📁 Folder` la mostra root-relative (`./.YY-MM-DD-slug`). Sotto `{docs_root}/tasks/` stanno **solo** i task file `.md` — **mai** una folder.
- **Non creare folder a mano** (`mkdir`). Crearla/agganciarla solo via skill:
  - task senza folder che ora serve → `/loom-works:set-task-folder ${taskId}`
  - materiale fuori dal ciclo task → `/loom-works:scratch-new <slug>`
- CWD resta sempre project root: scrivi nei file passando il path della folder, non con `cd`.

## Doc Impact (append libero durante l'esecuzione)

Se durante run-task individui nozioni documentali (decisioni di design, pattern non ovvi, gotcha, conoscenza che merita di essere documentata), **aggiungile direttamente** alla sede corrente. Formato: un bullet con la **nozione** e l'**ancora primaria** (tag, keyword, comando o pattern).

**La sede è dichiarata dalla sezione `## Doc Impact` del task file**, ed è una sola. Se la sezione contiene le voci, scrivi lì. Se contiene la riga `- → inbox <basename> · storia: <sha>`, il `checkpoint-task` ha già spostato le voci e la sede è quel file: scrivi in `{docs_root}/inbox/<basename>`, con id `max(nN)+1` e senza rinumerare nessuna voce. Il formato e le operazioni sono descritti in `${CLAUDE_PLUGIN_ROOT}/docs/inbox-format.md`. Un inbox che contiene `drainable` alla riga 3 è congelato: non scriverci e riporta la nozione all'utente.

**La voce resta viva, senza marker.** Finché la task è attiva, le voci vengono riscritte ed eliminate, e sei autorizzato, anzi tenuto, a riscrivere o eliminare le voci esistenti quando il codice che stai scrivendo le smentisce: anche run-task riesamina le voci, e la sede non è un archivio ad append. La nozione resta indicizzata nell'inbox della task: nessuna skill la sposta in `reference/`.
