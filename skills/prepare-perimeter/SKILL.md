---
name: prepare-perimeter
description: Prepara il perimetro orchestrabile di un orchestrator prima del suo avvio: crea una lista custom (task `Size: Custom`) da una lista di id o da una descrizione, la modifica aggiungendo o rimuovendo membri, oppure prepara un'epica; poi scrive il piano, `orchestration-schedule.md`, nella task folder del perimetro, e assegna una task folder al perimetro se il perimetro non ne ha una. Il piano contiene l'analisi delle dipendenze e delle collisioni fra i membri, divisa in una metà meccanica (`perimeter.py tree`) e in una metà svolta dal modello, che legge i task file dei membri, e contiene le decisioni d'ordine per lo script del flusso: chi aspetta chi, chi non viene eseguito insieme a chi, quali membri vengono seguiti dall'utente. È presidiata: la lista e il piano vengono confermati dall'utente prima del commit. Con le parole «senza conferma» il piano di un'epica, e soltanto di un'epica, viene scritto e committato senza domande, dopo il proprio controllo: serve a un agente che lavora senza l'utente. Non modifica mai i task file dei membri. Da invocare quando l'utente dice «prepara una lista custom con T52, T61 e T64», «fammi una lista custom con tutte le task di front-end», «aggiungi T70 alla lista custom T230, togli T52», «scrivi il piano di T40», «rifai il piano di T256», «scrivi il piano di T40 senza conferma».
argument-hint: "<Txx Tyy …> | <descrizione> | <lista custom> [aggiungi Txx] [togli Tyy] | <epica> [senza conferma]"
allowed-tools: Bash(*), Read, Write, Edit, Grep, Glob, AskUserQuestion
---

**Lista delle task** — primo passo, prima di ogni altra cosa:

```bash
"${CLAUDE_PLUGIN_ROOT}/scripts/utils/tasks-paths.sh"
```

Lo script stampa la lista delle task di **questo** progetto (`TASKS_LIST`, cioè `tasks/0-tasks.md` oppure `docs/tasks.md`) e la cartella dei task file (`TASKS_DIR`). Usa i due valori in ogni punto in cui sotto compaiono `{tasks_list}` e `{tasks_dir}`. Lo stato della shell non viene conservato fra un'invocazione Bash e la successiva, quindi ricava i valori una volta sola e riusali in forma letterale.

## Note utente
~~~human
$ARGUMENTS
~~~

## Il ruolo

Un **perimetro orchestrabile** è l'insieme di task che un orchestrator porta avanti insieme: le figlie di un'epica, oppure i membri di una **lista custom**, cioè una task `Size: Custom` che elenca nel proprio file task di epiche diverse e orfane. Il formato del task file è `${CLAUDE_PLUGIN_ROOT}/docs/perimeter-format.md`, quello del piano `${CLAUDE_PLUGIN_ROOT}/docs/orchestration-schedule-format.md`: leggili per intero prima di scrivere qualunque file.

Questa skill costruisce il perimetro orchestrabile **prima** che l'orchestrator parta, e ne scrive il **piano**: `orchestration-schedule.md` nella sua task folder, con l'analisi delle relazioni fra i membri in prosa e le decisioni d'ordine in un blocco JSON, che lo script del flusso esegue. Senza un piano valido e committato l'orchestrator non parte. Tre modi:

| Modo | Cosa scrive | Chi committa |
|---|---|---|
| creazione (§2) | un task file nuovo `Size: Custom` con la sua task folder, la sua riga in `tasks.md`, e il piano | `create-task.sh` il task file; la skill il piano |
| modifica (§4) | `## Membri` di una lista custom che esiste, la Description se chiesta, e il piano riscritto | la skill, il file della lista custom e il piano insieme |
| epica (§5) | il piano di un'epica | la skill, il piano e il file dell'epica se cambia |

In ogni modo la skill porta anche il task file del perimetro orchestrabile in regola col formato: la task folder se manca (§7), le due voci di `## Materiale` (§7), e via le sezioni `## Analisi del perimetro` e `## Preferenze d'ordine` di un perimetro orchestrabile preparato prima del piano, che passano nel piano (`orchestration-schedule-analysis.md` §La rianalisi).

Confini, in ogni modo:

- **I task file dei membri non si toccano mai**, nemmeno per correggere un difetto che l'analisi trova — una dipendenza non dichiarata, un `## Materiale` incompleto. Il difetto si dice all'utente alla conferma, e lo corregge chi lavora su quel membro.
- **Nessun commit senza la conferma dell'utente**, chiesta con `AskUserQuestion` (§3). L'unica eccezione è il piano di un'epica chiesto con le parole «senza conferma» (§9). Una conferma chiesta in chat è testo: niente fermerebbe il commit prima della risposta, mentre il tool sospende l'esecuzione finché l'utente non sceglie.
- **Nessuna copia di stato o di cifre**, né nel file del perimetro orchestrabile né nel piano (`perimeter-format.md` §Nessuna copia): niente Prog dei membri, niente DLV contati, niente stime sommate. Tutto questo vive altrove e resterebbe indietro alla prima modifica.
- **Un piano, un orchestrator.** Durante il giro il piano lo riscrive il suo orchestrator: con un orchestrator vivo sul perimetro orchestrabile la skill non scrive (§0).

## 0. Avvio

```bash
for candidate in python3 python; do "$candidate" -c 'import sys; sys.exit(sys.version_info[0] != 3)' 2>/dev/null && { command -v "$candidate"; break; }; done
```

L'interprete è il primo fra `python3` e `python` che risponde con Python 3: su Windows `python3` può essere l'alias del Microsoft Store, che esiste ma non risponde. Nessuno dei due → dillo all'utente e fermati: senza Python l'analisi e il controllo del piano non girano.

Lo stato della shell non passa da una chiamata Bash all'altra: d'ora in poi scrivi per esteso il path dell'interprete (lo chiamiamo `PY`) e la cartella `R` = `${CLAUDE_PLUGIN_ROOT}/scripts/orchestrator`. Ogni script si lancia con `"PY" -B -I "R/<script>"`: `-I` lo isola dalla cartella corrente, `-B` non scrive bytecode nella cache del plugin.

**Gli orchestrator vivi**, nei modi modifica ed epica, prima di scrivere qualunque file:

```bash
"PY" -B -I "R/sessions.py" orchestrators
```

Il comando stampa una riga `ORCHESTRATOR|<sessionId>|<id del perimetro orchestrabile>|<etichetta>|<root del suo progetto>` per ogni orchestrator vivo, anche di un altro progetto. Una riga con l'id di questa invocazione e con la root di questo progetto → fermati senza scrivere: quell'orchestrator riscrive il piano durante il giro, e due scrittori sullo stesso file si rubano le modifiche al commit. Di' all'utente quale sessione, e le due strade: fermare l'orchestrator nella sua chat e rilanciare la skill, o chiedere a lui la modifica. Le altre righe non fermano la skill.

## 1. Il modo

**Se le Note utente contengono le parole «senza conferma», leggi il §9 prima di proseguire.**

Dalle Note utente leggi gli id (`T<numero>`) e il resto, che è una descrizione oppure dei **verbi sulla lista** («aggiungi T64», «togli T52»). Di ogni id leggi il task file con `resolve-task.sh <id>` (`Size` nell'header) e la Prog dalla tabella Tasks Overview di `{tasks_list}`.

Il modo lo decidono il primo id e quello che lo segue:

| Note utente | Modo |
|---|---|
| il primo id è `Size: Custom` (o `Size: Mandate`, il nome di prima, che vale uguale), da solo o seguito da verbi sulla lista — gli id dopo il primo sono gli oggetti dei verbi | modifica (§4) |
| un solo id, `Size: Epic`, e nient'altro | epica (§5) |
| due o più id senza verbi, oppure una descrizione, con o senza id | creazione (§2) |
| un solo id di una task normale, e nient'altro | errore |
| niente | errore |

È il dispatch per marcatore di `run-task`: il `Size` del primo id decide.

**Errore** → stampa l'uso e fermati, senza scrivere niente:

```
/loom-works:prepare-perimeter T52 T61 T64            crea una lista custom da una lista di id
/loom-works:prepare-perimeter le task di front-end   crea una lista custom da una descrizione
/loom-works:prepare-perimeter T230 aggiungi T70      modifica la lista custom T230 (anche: togli T52)
/loom-works:prepare-perimeter T40                    scrive il piano dell'epica T40
/loom-works:prepare-perimeter T40 senza conferma     lo scrive e lo committa senza domande, solo per un'epica
```

**Lettura dubbia** → dichiara il modo che hai letto e chiedilo con `AskUserQuestion` prima di scrivere qualunque file. Tre casi tipici: «le figlie di T40» da solo (il piano dell'epica T40, oppure una lista custom nuova con le sue figlie aperte?); una lista custom seguita da altri id senza verbi (aggiungerli alla lista custom, oppure una lista custom nuova che la contiene come riga sola?); una lista custom seguita da parole che non sono verbi sulla lista né preferenze d'ordine.

Prima di proseguire dichiara il modo in una riga: `🧭 Modo: creazione da lista — 3 id`.

**Le preferenze d'ordine** stanno nelle stesse Note utente, in ogni modo: «prima le convention», «T255 per ultima», «T245 lo seguo io». Valgono per questo giro e vanno nel piano (`orchestration-schedule-analysis.md` §Le preferenze dell'utente), mai nel task file.

## 2. Creazione

### 2a. La lista — da id

Per ogni id nominato, nell'ordine in cui l'utente lo nomina:

- **Nessun task file** (`resolve-task.sh` esce non-zero) → resta fuori dalla lista. Lo dici alla conferma: un id sbagliato non deve diventare un membro senza file.
- **Prog ✔️** → entra, con un avviso alla conferma: una task chiusa non dà lavoro all'orchestrator.
- **`Size: Epic` o `Size: Custom`** → entra come riga sola (`perimeter-format.md` §Membri: il lettore non la espande). La conferma dice che l'orchestrator non lancerà i suoi membri: la tratterà come un perimetro orchestrabile da seguire a parte.
- **«le figlie di T40»** → le leggi da `resolve-task.sh T40 --members` e scrivi le aperte (Prog diversa da ✔️) una per una, nell'ordine del lettore. Una figlia nata dopo non entra da sola: lo dici alla conferma.
- **Una task di un altro repo** (`antfarm·T15`) → entra con l'`id` del suo progetto attaccato all'id della task (`${CLAUDE_PLUGIN_ROOT}/docs/perimeter-format.md` §Task di un altro repo). `resolve-task.sh` non la risolve: la risolve il lettore dei membri, col registro dei progetti. Alla conferma `TASK_MEMBER_UNRESOLVED` è un progetto da registrare (`loom-works init` nella sua cartella) o un alias da riscrivere con l'`id` del progetto, e `TASK_MEMBER_MISSING` un id sbagliato in un progetto risolto.

Da una lista di id non c'è una fermata qui: la lista la conferma l'utente insieme alla bozza e al piano, in una fermata sola (§3).

### 2b. La lista — da una descrizione

La proposta si costruisce in due passi:

1. **I titoli delle aperte.** Le righe della tabella Tasks Overview di `{tasks_list}` con Prog 🔵, 🟢 o 🟡 — solo quella tabella: le tabelle che la seguono (cross-deps) hanno righe della stessa forma. Dai titoli scegli i candidati e i dubbi.
2. **I task file dei candidati e dei dubbi**, letti per Description, Deliverables e `## Materiale`. Il titolo da solo non basta: è troncato a 100 caratteri, e dà falsi positivi.

Le task ✔️ non entrano nella proposta. Un id nominato dall'utente accanto alla descrizione entra con le regole del §2a.

La proposta in chat porta una ragione per membro e l'elenco corto dei vicini esclusi — le task che un lettore si aspetterebbe di trovare, con il perché non ci sono:

```
📋 Proposta — «tutte le task di front-end»
   T52 (lettore delle convention del deck) — riscrive il parser della tabella task
   T61 (gate del deck sulle convention) — legge il formato di T52 nel deck
   esclusi:
   T58 (suite delle convention) — tocca solo plugin-tests/, nessun file del deck
```

Poi la **prima fermata**: `AskUserQuestion` con la domanda «Confermi i membri della lista custom?» e tre opzioni — confermo · correggo (scrivi cosa aggiungere o togliere) · annulla. Una correzione rifà la proposta e la richiede; annulla chiude la skill senza scrivere niente.

### 2c. Il file su disco, prima del piano

Il task file della lista custom si scrive **prima** del piano e **non si committa** fino alla conferma. Tre ragioni: `perimeter.py tree` vuole in testa un id il cui task file esiste su disco, e senza esce 1; il piano sta nella task folder che il campo `**Folder**` del file dichiara, e `verify` legge i membri dalla `## Membri` del file; e `get-next-task-id.sh` conta i file oltre alle righe di `tasks.md`, quindi il file non committato riserva l'id contro una sessione parallela che crea una task durante l'attesa della conferma.

1. L'id:

   ```bash
   "${CLAUDE_PLUGIN_ROOT}/scripts/utils/get-next-task-id.sh"
   ```

2. Il file, col tool `Write`, in `{tasks_dir}/<id>-lista-custom-<slug>.md`:

   ```markdown
   # Task: Lista custom: <tema>

   - **ID**: <id>
   - **Created on**: <YYYY-MM-DD HH:mm>
   - **Priority**: Med
   - **Estimated Time**:
   - **Size**: Custom
   - **Parent Task**:
   - **Branch**:
   - **Folder**:
   - **Progress**: 🔵 Todo

   ## Description

   <perché questa lista custom esiste e cosa vuole ottenere>

   ## Membri

   - T52 (lettore delle convention del deck)
   - T61 (gate del deck sulle convention)

   ## Materiale
   *📖 fonte · 🔬 analisi · 📤 prodotto · 🎬 stato dell'orchestrator · 💎 da portare fuori prima della chiusura, da affiancare al glifo di ruolo (📤💎); 📁/ = task folder. Si elenca solo il materiale di grande rilevanza, non l'inventario della folder.*

   - 🔬 `📁/orchestration-schedule.md` — eseguire il giro: analisi del perimetro e piano dello script
   - 🎬 `.claude/loom/orchestrator/<id>.md` — seguire il giro dell'orchestrator: fatti del perimetro, proposte in sospeso, delega (fuori da git)
   ```

3. La task folder (§7):

   ```bash
   "${CLAUDE_PLUGIN_ROOT}/scripts/task/set-task-folder.sh" <id>
   ```

   Lo script scrive il campo `**Folder**` e mette il file in stage: resta tuo, e non è ancora committato.

Le regole del file:

- **Titolo** «Lista custom: <tema>», col tema dalle parole dell'utente; da soli id, il tema che i membri hanno in comune. **Slug**: il tema in kebab-case, senza accenti, con il prefisso `lista-custom-`.
- **Priority** Med se l'utente non la dice (High, Med, Low).
- **Estimated Time** vuoto: la stima di una lista custom sarebbe la somma dei membri, cioè una copia.
- **Description**: dalle parole dell'utente. Da soli id, un paragrafo corto sul tema comune, che l'utente corregge alla conferma. Niente sullo stato dei membri, niente ordine del giro: l'ordine sta nel piano.
- **Membri**: `- T<id> (maniglia)`, con la maniglia verbo+oggetto ricavata dal titolo del membro. Niente Prog, niente checkbox, niente epica di provenienza: la parentela vive nel `Parent Task` del membro.
- **Materiale**: le due voci del §7, e nient'altro.
- Niente `## Acceptance Criteria` e niente `## Deliverables Checklist`: una lista custom non ha lavoro proprio (`perimeter-format.md` §Acceptance e Deliverables).

### 2d. Il piano

Scrivi `orchestration-schedule.md` nella task folder col metodo del §6, con l'id della lista custom in testa, i membri della lista e le preferenze delle Note utente. Poi la conferma (§3).

## 3. La conferma e il commit della creazione

In chat, prima della domanda:

- la **bozza** del task file intero, e il **piano** intero;
- le **note** che l'utente deve leggere prima di dire sì: gli id rimasti fuori senza task file, i membri ✔️, i membri epica o lista custom, le dipendenze aperte verso task fuori dal perimetro orchestrabile con l'offerta di aggiungerle (§6), le dipendenze che non si risolvono (righe `WARN`: un id che il progetto non conosce, un repo che il registro dei progetti non risolve, una voce con la forma con lo spazio), i membri di un repo non risolto (`TASK_MEMBER_UNRESOLVED`, `next=irrisolto`), le dipendenze non dichiarate che l'analisi ha trovato e che il piano ripete nel `dopo`, i cicli di dipendenze (righe `CYCLE`), i punti ciechi dell'analisi (§6).

Poi la fermata: `AskUserQuestion` con la domanda «Scrivo la lista custom <id>?» e tre opzioni — scrivi · correggo (lista, descrizione, ordine) · annulla. Le preferenze d'ordine l'utente le aggiunge qui, nella risposta.

- **Scrivi** → se la risposta porta delle preferenze, portale nel piano col metodo del §6 e rilancia `verify --bozza`. Poi i due commit, nell'ordine:

  ```bash
  "${CLAUDE_PLUGIN_ROOT}/scripts/task/create-task.sh" <id> lista-custom-<slug> "Lista custom: <tema>" <Priority>
  ```

  Lo script aggiunge la riga a `tasks.md`, committa il task file e `tasks.md` con una pathspec esplicita, e pusha. Poi il piano:

  ```bash
  source "${CLAUDE_PLUGIN_ROOT}/scripts/utils/lib.sh" \
    && lw_git_add_n_commit "task(<id>): piano del perimetro orchestrabile" "<path del piano>" \
    && lw_git_push "$(lw_current_branch)"
  ```

  E il controllo finale (§8).
- **Correggo** → applica la correzione. Se cambia la lista dei membri, riscrivi `## Membri` e rifai il piano (§2d). Mostra di nuovo bozza, piano e note, e richiedi.
- **Annulla** → cancella quello che hai scritto: `git status --short -- <task file>` deve stampare `A ` o `??`, cioè un file mai committato, che è il tuo — togli lo stage con `git rm -q --cached -- <task file>`, poi cancella il task file, il piano e la task folder se resta vuota. L'id torna libero. Se `git status` stampa altro, il file non è più solo tuo: non cancellarlo, e dillo.

Chiudi con il path del task file e del piano, l'id, il numero di membri, le relazioni del piano per fonte e il verdetto del controllo finale.

## 4. Modifica di una lista custom

Una lista custom che esiste si rilancia per aggiungere o togliere membri, cambiare descrizione o ordine, o solo per rifare il piano. Il piano si rifà **intero** a ogni rilancio, anche quando la lista non cambia.

### 4a. I file sono puliti

```bash
git status --short -- <file della lista custom> <path del piano nei due nomi, orchestration-schedule.md e schedule.md, se il campo Folder c'è>
```

Output vuoto → avanti. Altrimenti fermati e dillo: un file ha modifiche non committate, e il commit di questa skill le porterebbe con sé. Chi le ha scritte le committa o le scarta, poi si rilancia.

### 4b. La lista nuova

I membri di oggi si leggono col lettore unico, mai a mano:

```bash
"${CLAUDE_PLUGIN_ROOT}/scripts/task/resolve-task.sh" <lista custom> --members
```

Poi si applicano le parole dell'utente:

- **«aggiungi T64»** → una riga nuova in fondo a `## Membri`, o nel punto che l'utente dice, con le regole del §2a: task file assente → fuori, ✔️ → avviso, epica o lista custom → riga sola. La lista custom non aggiunge sé stessa, e un id già in lista non si ripete.
- **«togli T52»** → la riga di T52 sparisce. Un id che non è in lista si dice alla conferma, senza toccare niente.
- **«le figlie di T40»** → come al §2a, le aperte una per una.
- **descrizione, una maniglia** → si riscrive quello che le parole dicono, e nient'altro.
- **preferenze d'ordine** → vanno nel piano, non nel file.
- **nessun verbo** → la lista resta com'è, e si rifà il solo piano.

Un `TASK_MEMBER_MISSING=<id>` — un membro senza task file, per esempio una task chiusa e purgata — resta in lista finché l'utente non dice di toglierlo: lo mostri alla conferma come tale.

### 4c. Il file e il piano, su disco

Il file della lista custom si scrive **prima** della conferma, perché `verify` legge i membri dalla sua `## Membri`; i file erano puliti (§4a), quindi un annulla li riporta al commit. Col tool `Edit`:

- `## Membri` con la lista nuova; la Description se l'utente l'ha chiesto;
- la task folder, se il campo `**Folder**` è vuoto (§7);
- via `## Analisi del perimetro` e `## Preferenze d'ordine`, se ci sono: il loro contenuto è l'ingresso della rianalisi (`orchestration-schedule-analysis.md` §La rianalisi);
- le voci di `## Materiale` che mancano (§7);
- `Size: Mandate` e il piano `schedule.md`, se ci sono: qui scatta la migrazione del §7, «I nomi di prima».

Poi il piano col metodo del §6, §La rianalisi: il piano vecchio, o le sezioni tolte, in ingresso; `tree` con l'id della lista custom in testa e la **lista nuova** dopo `--children`; le relazioni meccaniche ricalcolate; ogni collisione del modello vecchia confermata, riscritta o tolta con la ragione; le coppie dei membri aggiunti analizzate da zero.

### 4d. La conferma e il commit

In chat, prima della domanda:

- la differenza di `## Membri`: `+ T64 (maniglia)`, `− T52 (maniglia)`;
- la descrizione nuova, se cambia;
- la differenza del piano riga per riga (`=` `+` `-` `~`, §6), o il piano intero se prima non c'era;
- le sezioni tolte dal task file, la task folder assegnata e le voci di `## Materiale` aggiunte, se ci sono;
- le note del §3: avvisi sui membri, dipendenze aperte fuori dal perimetro orchestrabile, dipendenze verso un id che il progetto non conosce, rimandi fra repo saltati, dipendenze non dichiarate, cicli, punti ciechi.

Poi la fermata: `AskUserQuestion` con la domanda «Aggiorno la lista custom <id>?» e tre opzioni — aggiorna · correggo · annulla.

- **Aggiorna** → il commit del file della lista custom e del piano, insieme:

  ```bash
  source "${CLAUDE_PLUGIN_ROOT}/scripts/utils/lib.sh" \
    && lw_git_add_n_commit "task(<id>): lista custom — <+T64 −T52 | piano rifatto>" "<file della lista custom>" "<path del piano>" \
    && lw_git_push "$(lw_current_branch)"
  ```

  `tasks.md` non si tocca: la riga della lista custom non cambia. Poi il controllo finale (§8).
- **Correggo** → applica, rifai il piano se cambia la lista, mostra e richiedi.
- **Annulla** → riporta il file della lista custom al commit (`git restore --staged --worktree -- <file della lista custom>`) e il piano al suo commit, o cancellalo se non era tracciato.

## 5. Il piano di un'epica

Un'epica ha già i suoi membri — le figlie, che dichiarano `**Parent Task**` — e non ha una lista da costruire. Le manca, finché nessuno lo scrive, il piano: lo stesso file di una lista custom, con la stessa forma. In questo modo la skill scrive **solo** il piano e, nel file dell'epica, la task folder, le voci di `## Materiale` e la rimozione di `## Analisi del perimetro` (§7): le figlie, la loro checkbox nell'Acceptance dell'epica, la Prog e `tasks.md` non si toccano.

Con le parole «senza conferma» i punti 5 e 6 vengono sostituiti dal §9.

1. **I file sono puliti** — la guardia del §4a, sul file dell'epica e sul piano nei due nomi.
2. **Le figlie** — dal lettore unico:

   ```bash
   "${CLAUDE_PLUGIN_ROOT}/scripts/task/resolve-task.sh" <epica> --members
   ```

   `TASK_MEMBERS_COUNT=0` → dillo e fermati: un'epica senza figlie non ha un giro da pianificare.
3. **Il file dell'epica** — la task folder se manca, via `## Analisi del perimetro` se c'è, le voci di `## Materiale` che mancano (§7). Un piano `schedule.md` nella folder fa scattare qui la migrazione del §7, «I nomi di prima».
4. **Il piano** — col metodo del §6, con l'epica in testa e le figlie dopo `--children`, nell'ordine del lettore, e le preferenze delle Note utente. Un piano o un'analisi che c'erano già sono l'ingresso della rianalisi.
5. **La conferma** — in chat il piano nuovo, o la differenza riga per riga se c'era, le modifiche al file dell'epica, e le note del §3. Una dipendenza aperta verso una task che non è figlia non si può aggiungere ai membri da qui, perché le figlie le decide il `Parent Task` della figlia: la nota dice che per seguirla insieme all'epica serve una lista custom. Poi `AskUserQuestion` con la domanda «Scrivo il piano dell'epica <id>?» e tre opzioni — scrivi · correggo · annulla. L'annulla riporta i file al commit, come al §4d.
6. **Il commit** — il piano, e il file dell'epica se è cambiato:

   ```bash
   source "${CLAUDE_PLUGIN_ROOT}/scripts/utils/lib.sh" \
     && lw_git_add_n_commit "task(<epica>): piano del perimetro orchestrabile" "<path del piano>" ["<file dell'epica>"] \
     && lw_git_push "$(lw_current_branch)"
   ```

   Poi il controllo finale (§8).

## 6. Il piano

Il metodo è `${CLAUDE_PLUGIN_ROOT}/docs/orchestration-schedule-analysis.md`: leggilo per intero prima del primo piano della conversazione. Vale per i tre modi, ed è lo stesso che usa l'orchestrator quando riscrive il piano a metà giro.

In breve:

1. **Le relazioni, metà meccanica** — `tree` con la testa e i membri, la trascrizione delle sue righe `CONFLICT` in prosa e in campi del blocco, e le righe `WARN` e `CYCLE` in prosa e nelle note della conferma:

   ```bash
   "PY" -B -I "R/perimeter.py" tree <testa> --children <membri…>
   ```

   La testa è la lista custom o l'epica: il suo task file deve esistere su disco, ed è per questo che la creazione lo scrive prima (§2c). I membri si passano nell'ordine della lista, compresi quelli delle righe `TASK_MEMBER_UNRESOLVED`, e un membro di un altro repo col suo id qualificato. Nel blocco del piano un membro o un `dopo` di un altro repo si scrivono allo stesso modo, `"antfarm·T15"`, `"antfarm·T15:2"`. `tree` legge e basta, nessun file del repo cambia.
2. **Le relazioni, metà del modello** — il task file intero di ogni membro aperto, e `git grep` sui soli path e simboli che due membri nominano, per sapere se cadono sullo stesso file.
3. **Le risorse del ciclo di lavoro** — un publish del plugin, una release o una build del deck, dai DLV dei membri.
4. **Le preferenze dell'utente** — ordine, membri che segue lui, perimetri eseguibili, passi di partenza.
5. **Il file** — `orchestration-schedule.md` nella task folder, col tool `Write`, poi il controllo:

   ```bash
   "PY" -B -I "R/orchestration_schedule.py" verify <testa> --bozza
   ```

   `VERIFY=ok` → la conferma. Un `ERRORE` o un `DIFF` → correggi il piano e rilancia, prima di mostrarlo: un `DIFF` è una relazione che non è diventata un campo. Un `AVVISO` su un `passo` → togli il campo. Due righe possono restare, perché il difetto sta nei task file dei membri, che questa skill non tocca:

   - **`DIFF|ciclo`** → un arco del `dopo` dentro il gruppo che nessuna riga `DEPS` chiede è un errore del piano: cambialo e rilancia. Il ciclo che resta è quello delle righe `CYCLE` di `tree`, e sta nei task file: il piano ripete le dipendenze nel `dopo`, e `verify` resta a `stop`. Alla conferma il ciclo è la prima nota, col verdetto: l'orchestrator non parte finché chi lavora sui membri non corregge le loro `## Dependencies` o il grafo.
   - **`AVVISO|dipendenza`** → è la riga `WARN` di `tree` vista da `verify`: il membro resta fermo, e alla conferma è una voce da correggere o una riga da aggiungere in `tasks.md`.

Le note che l'analisi produce oltre al piano vanno alla conferma, mai nel file: le dipendenze aperte verso task fuori dal perimetro orchestrabile, le dipendenze verso un id che il progetto non conosce, i rimandi fra repo saltati, le dipendenze non dichiarate, i cicli, i punti ciechi.

## 7. La task folder e le voci di `## Materiale`

**La task folder.** Il piano risiede nella task folder, e un perimetro orchestrabile senza folder non ha piano. Se il campo `**Folder**` del perimetro è vuoto, la folder viene assegnata dallo script, che sceglie il nome canonico `.YY-MM-DD-<slug>` nella root del progetto e aggiunge il task file all'area di stage:

```bash
"${CLAUDE_PLUGIN_ROOT}/scripts/task/set-task-folder.sh" <id>
```

La cartella viene creata insieme al piano dal tool `Write`, che crea anche le cartelle intermedie. Un campo già compilato non viene riscritto.

**I nomi di prima.** Un perimetro orchestrabile preparato prima del rename usa due nomi vecchi, e questa skill li migra quando elabora il perimetro, nei modi modifica ed epica, nello stesso commit del piano:

- **`Size: Mandate`** nell'header → `Size: Custom`, con il tool `Edit` applicato alla sola riga `**Size**`. I lettori interpretano i due valori allo stesso modo, quindi la riga cambia il nome e non i membri.
- **`📁/schedule.md`** → `📁/orchestration-schedule.md`. Se la task folder contiene il piano con il nome precedente e non quello nuovo, rinominalo prima della rianalisi, così la storia del file segue il piano:

  ```bash
  git mv "<folder>/schedule.md" "<folder>/orchestration-schedule.md"
  ```

  Il piano rifatto (§6) viene scritto nel file con il nome nuovo, e il commit include i due path. Se esistono entrambi i file, vale quello nuovo: `schedule.md` viene rimosso con `git rm` nello stesso commit, e lo segnali nella conferma.
- **La voce 🔬 di `## Materiale`** che punta a `📁/schedule.md` viene riscritta su `📁/orchestration-schedule.md`: è la sola voce che questa skill riscrive, perché punterebbe a un file che non esiste più.

La migrazione avviene solo qui, perché la preparazione è l'unico momento in cui nessun orchestrator è vivo sul file (§0): lo script del flusso di un giro vivo legge i file con il lettore della versione del plugin da cui è stato avviato, e una versione precedente al rename non riconosce né `Size: Custom` né `orchestration-schedule.md`. Le migrazioni eseguite vengono riportate nella conferma, una riga ciascuna.

**Le due voci.** La sezione `## Materiale` del perimetro orchestrabile contiene una voce per il piano e una per lo stato dell'orchestrator:

```markdown
- 🔬 `📁/orchestration-schedule.md` — eseguire il giro: analisi del perimetro e piano dello script
- 🎬 `.claude/loom/orchestrator/<id>.md` — seguire il giro dell'orchestrator: fatti del perimetro, proposte in sospeso, delega (fuori da git)
```

- **Sono puntatori per chi legge il task file**, e nient'altro. Lo script del flusso, `verify` e `checkpoint-perimeter` ricavano i path dal campo `**Folder**` e dall'id del perimetro orchestrabile, e non leggono le voci. Il file di stato dell'orchestrator può non esistere ancora — l'orchestrator lo crea al primo lancio — e la voce resta valida.
- **Le scrive questa skill**, l'unica che prepara il perimetro orchestrabile: l'orchestrator non scrive nei task file.
- **Una sola volta.** Una voce già presente non viene riscritta né duplicata; una voce 🎬 con una label precedente resta invariata.
- **Dove.** In una lista custom nuova la sezione `## Materiale` si trova in coda, dopo `## Membri` (§2c). In un file privo della sezione, come una lista custom preparata in precedenza o un'epica senza `## Materiale`, crea la sezione con la legenda del template prima del primo heading fra `## Decisions`, `## Implementation Notes`, `## Testing Notes`, `## Prod Validation` e `## Progress Log`, oppure in coda se il file non contiene nessuno di questi heading. Nel task template `## Materiale` occupa la stessa posizione.
- **Non sono collisioni.** `perimeter.py tree` ignora le voci 🎬, e il piano si trova nella folder del perimetro orchestrabile, in cui nessun membro scrive.

## 8. Il controllo finale

Dopo il commit, esegui il controllo sul piano committato:

```bash
"PY" -B -I "R/orchestration_schedule.py" verify <testa>
```

`VERIFY=ok` → il piano è pronto per l'orchestrator, e lo segnali nel messaggio di chiusura. `VERIFY=riesame` → un membro è stato modificato fra la lettura e il commit, perché un'altra sessione ci sta lavorando: segnalalo elencando i membri `CAMBIATO`, e l'orchestrator li rileggerà al lancio. `VERIFY=stop` dopo un `--bozza` superato significa che il commit non ha incluso il piano o il task file: segnalalo riportando le righe dello script, senza correggere nulla da questa skill.

## 9. La modalità «senza conferma»

**Quando le Note utente contengono le parole «senza conferma», la skill scrive il piano di un'epica ed esegue il commit senza porre domande.** La modalità è pensata per un agente che lavora senza l'umano, in `claude -p`, dove `AskUserQuestion` non è disponibile. Le parole valgono soltanto per l'invocazione che le contiene. Rimuovile dalle Note utente prima di determinare il modo (§1): il testo restante segue le regole consuete, comprese le preferenze d'ordine.

**In questa modalità la skill non pone domande, né con `AskUserQuestion` né in chat.** Quando i §0, §1 e §5 prescrivono di fermarti o di interpellare l'utente, rifiuta l'invocazione: scrivi il testo finale con il motivo e con la riga `⛔`.

**La modalità vale soltanto per un'epica.** La creazione e la modifica di una lista custom vengono rifiutate prima di scrivere qualunque file, anche quando la lista dei membri non cambierebbe, perché i membri di una lista custom vengono scelti dall'umano. Vengono rifiutati allo stesso modo una lettura dubbia, un uso errato, un orchestrator vivo sull'epica, l'assenza di Python e un'epica senza task child.

I passi, dopo il §0 e il §1:

1. **I file sono puliti.** Esegui la guardia del §4a sul file dell'epica e sul piano in entrambi i nomi, aggiungendo l'opzione `--ignored`: `git status --short --ignored -- <path>…`. Un output non vuoto comporta il rifiuto, e i file restano invariati. Un piano ignorato da git non può entrare in un commit, e l'annullamento lo cancellerebbe.
2. **Il file dell'epica e il piano.** Esegui i punti 2, 3 e 4 del §5. Scrivi e controlla il piano anche quando `tree` stampa una riga `CYCLE`: il motivo del rifiuto è l'esito del controllo, e non una previsione.
3. **Il controllo prima del commit**, `verify <epica> --bozza` (§6):
   - `VERIFY=ok` → prosegui, anche in presenza di righe `AVVISO`, che vanno riportate come note nel testo finale
   - `VERIFY=stop` per un errore del piano → correggi il piano e riesegui il controllo, per tre correzioni al massimo
   - `VERIFY=stop` per una causa che risiede nei task file dei membri, come un ciclo segnalato dalle righe `CYCLE`, oppure dopo la terza correzione, oppure un controllo che termina con exit `1` → annulla le modifiche e rifiuta
4. **Il commit**, separato dal push, perché i due esiti vengono gestiti in modo diverso:

   ```bash
   source "${CLAUDE_PLUGIN_ROOT}/scripts/utils/lib.sh" \
     && lw_git_add_n_commit "task(<epica>): piano del perimetro orchestrabile" "<path del piano>" ["<file dell'epica>"] ["<path di schedule.md>"]
   ```

   Il path di `schedule.md` va aggiunto soltanto quando la migrazione del §7 ha rinominato o rimosso il file: senza quel path la rimozione resterebbe nell'area di stage, fuori dal commit.

   - exit `0` → esegui il push con `source "${CLAUDE_PLUGIN_ROOT}/scripts/utils/lib.sh" && lw_git_push "$(lw_current_branch)"`, poi esegui il controllo finale (§8)
   - exit `2` → il piano rifatto è identico a quello dell'ultimo commit: non c'è nulla da includere in un commit, e il piano è valido. Esegui il controllo finale, e riportalo fra le note
   - ogni altro exit → il commit è stato rifiutato: annulla le modifiche e rifiuta, riportando il messaggio di git o dell'hook

   **Dopo il commit niente viene annullato.** Un push rifiutato non viene forzato, e un controllo finale diverso da `VERIFY=ok` non viene corretto: riportali fra le note.

**L'annullamento** ripristina allo stato dell'ultimo commit il file dell'epica e il piano in entrambi i nomi, e cancella un piano che non è mai entrato in un commit:

```bash
"${CLAUDE_PLUGIN_ROOT}/scripts/task/discard-schedule.sh" <epica>
```

`DISCARD=ok` → i file sono stati ripristinati. `DISCARD=incomplete` → riporta nel testo finale i file delle righe `LEFT`, senza altri tentativi.

**Il testo finale** sostituisce la conferma, ed è l'unico testo che legge chi ha invocato la skill. Scrivilo dopo l'ultima tool call, in quest'ordine:

- **le note** che nel §5 precedono la conferma, una per riga: i membri ✔️ e i membri epica o lista custom, le dipendenze aperte verso task fuori dall'epica, le dipendenze e i membri che non vengono risolti, le dipendenze non dichiarate, i cicli, i punti ciechi dell'analisi, le righe `AVVISO`, il push rifiutato, il controllo finale diverso da `ok`. In assenza di note scrivi `Note: nessuna`
- **le modifiche al file dell'epica**, migrazioni comprese, e il path del piano. Il piano non viene ricopiato
- dopo un rifiuto, **il motivo** per esteso, con le righe `ERRORE` e `DIFF` del controllo e ciò che va corretto, e l'esito dell'annullamento
- **la riga fissa**, da sola in fondo, in una delle due forme:

```
✅ Piano committato: T<id> · <commit>
⛔ Piano non scritto: T<id> · <motivo in una frase>
```

`<commit>` è l'output di `git log -1 --format=%h -- <path del piano>`. Quando le Note utente non contengono un id, la riga `⛔` riporta il motivo senza l'id.

## Convenzione TTS

Prima di ogni `AskUserQuestion`:

```bash
source "${CLAUDE_PLUGIN_ROOT}/scripts/utils/say.sh" && say_auto "domanda su <topic 3-7 parole specifiche>"
```

Al termine del lavoro, dopo il commit:

```bash
source "${CLAUDE_PLUGIN_ROOT}/scripts/utils/say.sh" && say_auto "$(say_id <id>) ready"
```
