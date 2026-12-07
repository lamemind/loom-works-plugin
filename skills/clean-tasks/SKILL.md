---
name: clean-tasks
description: Clean tasks on demand — by ID (T15), range (T15-T20 / T15-20), or age ("older than N days"). Removes task file, dot-prefixed folder, and tasks.md row, one commit per task. A task whose folder holds material marked 💎 in ## Materiale is refused and stays whole; with --ignored-files skip, so does a task whose folder holds ignored or untracked files.
allowed-tools: Bash(*), Read, AskUserQuestion
model: sonnet
---

Esegue la prune di task su indicazione diretta. Operazione distruttiva ma recuperabile via git history.

Gli stessi due script girano anche senza questa skill: il deck esegue `clean-tasks.sh` dal tasto `CANC`, e `cleanup-done-tasks.sh` ogni giorno sui progetti che dichiarano `purgeDays` in `.claude/loom-works.json`, sempre con `--ignored-files skip` (§3b). La skill serve a chi esegue la prune a mano, e resta il solo canale che sceglie fra `keep` e `purge`.

Tutto il lavoro lo fa lo script: per ogni task elimina il task file, la folder dot-prefixed e la riga della Tasks Overview in `tasks.md` (l'Execution Plan non lo tocca: è design scritto a mano), e fa **un commit atomico per task**. Il tuo compito è solo interpretare l'input, lanciare il dry-run, chiedere conferma quando serve, eseguire `--apply`. Non fare git/rm a mano e non aggiungere commit tuoi: lo script possiede l'intero flusso, range inclusi.

Input utente:
~~~human
$ARGUMENTS
~~~

## Modi

Interpreta `$ARGUMENTS` e scegli **uno** dei modi:

| Modo | Trigger | Front-end | Conferma |
|------|---------|-----------|----------|
| **A — ID/range** | token `Tnn`, `Tnn-Tmm`, `Tnn-mm` (virgola/spazio) | `clean-tasks.sh` | solo se ci sono NON-Done |
| **B — età** | linguaggio naturale su anzianità Done | `cleanup-done-tasks.sh` | sempre |
| **C — vuoto/ambiguo** | nessun token riconoscibile | — | chiedi cosa pulire |

**Modo C** → chiedi inline (no AskUserQuestion): «Quali task? ID/range (es. `T15-20`) o età (es. "più vecchie di 30 giorni")».

In Modo B estrai `DAYS` dal linguaggio naturale (default `60`).

## Conferma già raccolta dal chiamante — token `yolo`

Se `$ARGUMENTS` contiene **`yolo`** (o **"no domande"**, **"senza domande"** — stesso rilevamento di `create-task`), il chiamante dichiara di aver **già raccolto la conferma**: salta **ogni** `AskUserQuestion` di questa skill — quella sui target NON-Done (§2) e quella sul gate `--ignored-files` (§3b) — e vai diretto all'apply. Il token non cambia nient'altro: il dry-run si esegue e si mostra lo stesso, l'esito si verifica lo stesso.

Il canale esiste perché **una skill che chiede conferma con `AskUserQuestion` non è invocabile da un consumer headless**: in `claude -p` non c'è nessuno che risponda, la sessione resta bloccata finché non la si termina, e per chi la osserva dall'esterno (evento `result` che non arriva mai) è indistinguibile da un'operazione lenta. Un consumer che vuole tenere la conferma dalla propria parte deve poterlo **dire** alla skill, o la conferma resta doppia e la seconda blocca.

Col token, se il gate `--ignored-files` scatta (§3b) e il chiamante non ha passato una direttiva, **non chiedere**: riporta il blocco `ERROR` con folder e file superstiti. Scegliere al posto di chi non ha risposto significherebbe decidere in silenzio se dei file si perdono. Una task rifiutata per il materiale 💎 (§3c) non si chiede mai, col token o senza.

In ogni caso — gate senza direttiva, task rifiutate per il 💎, task rimaste per i file non tracciati con `skip` — la **prima riga** della risposta finale deve nominare le task NON rimosse, in chiaro e per ID, col perché prima dei path: `non rimosse: T07 — materiale 💎 nella folder (.26-01-01-x/tool.py)`. Un consumer headless legge quel testo (`{type:"result"}`) e non ha altro modo di sapere *quali* sono sopravvissute. `is_error` non basta e non va usato come segnale — una spiegazione ben scritta di un blocco chiude comunque `is_error: false`, cioè un successo dichiarato su zero rimozioni.

Chiamante headless che passa già la direttiva: `--ignored-files keep`, `purge` o `skip` compaiono in `$ARGUMENTS` accanto agli ID → inoltrali tali e quali al comando di apply, senza chiedere.

## Flusso — dry-run → conferma → apply

Passa l'intero SPEC/range in **una sola invocazione**: lo script espande i range da solo (gli ID inesistenti finiscono `[missing]`, non bloccano).

### 1. Dry-run

**Modo A:**
```bash
${CLAUDE_PLUGIN_ROOT}/scripts/task/clean-tasks.sh \
    <SPEC...>
```

**Modo B:**
```bash
${CLAUDE_PLUGIN_ROOT}/scripts/task/cleanup-done-tasks.sh \
    --days ${DAYS}
```

Mostra l'output. Lo script elenca i target con tag `[Done]` / `[NOT Done]` / `[orphan row]` / `[missing]`, e marca `[⚠ N ignored/untracked]` le folder che conterrebbero file non rimossi da `git rm` (vedi §3b). Una folder che **resta** sul disco e in git mentre la sua task parte si legge `· folder <nome> resta (<motivo>)` al posto di `+ folder <nome>` — i due motivi in §Note, «Folder che resta». Una task **protetta** dal materiale 💎 si legge `· protetta: 💎 <path>[, <path>…]`: con `--apply` resta intera (§3c). Con `--ignored-files skip`, una task la cui folder in partenza ha file ignorati o non tracciati si legge `· resta: file ignorati o non tracciati in <folder> (N file)`: con `--apply` resta intera (§3b). Il Modo A chiude con una riga riassuntiva:

```
SUMMARY candidates=A non_done=B orphans=C missing=D protected=E untracked=F
```

`protected` conta le task che l'apply rifiuterà, `untracked` quelle che lascerà intere per i file non tracciati (solo con `skip`); `candidates` le comprende.

Nessun candidato e nessuna riga orfana → niente da rimuovere, chiudi.

### 2. Conferma

- **Modo A**: salta la conferma se `non_done == 0` (tutti Done) e vai diretto all'apply. Se `non_done > 0`, conferma obbligatoria.
- **Modo B**: conferma sempre, se ci sono candidati.
- **Token `yolo`**: conferma già raccolta dal chiamante → salta in entrambi i modi.

Quando serve, TTS ping poi `AskUserQuestion`:

```bash
source "${CLAUDE_PLUGIN_ROOT}/scripts/utils/say.sh" && say_auto "conferma pulizia task <topic 3-7 parole>"
```

Nell'`AskUserQuestion`: elenca i target dal dry-run (in Modo A evidenzia le NON-Done, eliminazione forzata; le protette le nomini come task che restano, non come target), ricorda il restore `git checkout <commit>~1 -- <path>`, opzioni **Procedi** / **Annulla**.

### 3. Apply

Stesso comando con `--apply`. Lo script cicla i target e committa uno per uno.

**Modo A:**
```bash
${CLAUDE_PLUGIN_ROOT}/scripts/task/clean-tasks.sh \
    --apply \
    <SPEC...>
```

**Modo B:**
```bash
${CLAUDE_PLUGIN_ROOT}/scripts/task/cleanup-done-tasks.sh \
    --days ${DAYS} \
    --apply
```

### 3b. Gate — task folder con file ignored/untracked

Se una task folder contiene file che `git rm` **non** rimuove (ignorati da un `.gitignore` locale o del root, oppure untracked), rimuovere solo i tracked lascerebbe quei file orfani su disco. Lo script **fallisce con exit 2** prima di toccare qualsiasi cosa, stampando la folder + l'elenco dei file superstiti:

```
ERROR: task folder con file che 'git rm' non rimuove (ignored/untracked):
  .26-06-16-cat/
    - .26-06-16-cat/build/out.bin
    - .26-06-16-cat/notes.local.md
```

Il dry-run le anticipa marcando il candidato con `[⚠ N ignored/untracked]`. Una folder che resta (§Note) è fuori dal gate e da `--ignored-files`: non parte, quindi non lascia niente sul disco da decidere.

Quando l'apply esce con quel blocco `ERROR`, sei tu (chiamante) a decidere — **salvo token `yolo` senza `--ignored-files`**, dove riporti il blocco e chiudi non-zero. TTS ping + `AskUserQuestion`, elenca folder e file, chiedi **come gestirli**. Con `keep` e `purge` la folder sparisce dal disco locale, e la scelta riguarda solo se preservare i file in git; con `skip` la task non parte:

- **Preserva (keep)** → commit-snapshot dedicato che salva quei file in git **prima** del purge; poi la folder viene comunque rimossa dal disco (i file restano recuperabili da quel commit).
- **Elimina (purge)** → nessuno snapshot; `rm` secco della folder (path assoluto, guardato dentro project root — nessun disastro). File persi.
- **Lascia la task (skip)** → la task con i file non tracciati resta intera (task file, folder, riga di `tasks.md`) e le altre partono. Una task rimasta così usa le folder che dichiara o cita, quindi una folder che condivide con una task in partenza resta (`Folder kept:`). L'apply la nomina in `--- salto <id> ---`, chiude con `-> rimaste: <id>, … — file ignorati o non tracciati nella folder` ed esce **4**. È il modo che il deck usa sempre.

Poi rilancia lo **stesso** comando `--apply` aggiungendo `--ignored-files keep`, `purge` **oppure** `skip`:

```bash
${CLAUDE_PLUGIN_ROOT}/scripts/task/clean-tasks.sh \
    --apply --ignored-files <keep|purge|skip> \
    <SPEC...>
```

(Modo B: stesso flag su `cleanup-done-tasks.sh`.)

**Direttiva globale al run**: `--ignored-files` vale per *tutte* le folder con superstiti nella stessa invocazione. Se task diverse richiedono scelte diverse (una keep, una purge), lanciale separatamente.

### 3c. Task protetta — materiale 💎 nella folder

Task folder e task file sono temporanei: la prune li elimina. Una voce di `## Materiale` che porta 💎 accanto al glifo di ruolo (``- 📤💎 `📁/report.xlsx` — …``) marca un oggetto da portare fuori dalla folder prima della chiusura, e `checkpoint-task` non chiude la task finché l'oggetto resta lì. Il controllo dello script è la rete per le task chiuse prima di quella regola: se l'oggetto esiste e sta nella task folder, o in una folder che la task porterebbe via come ultima che la usa, lo script **rifiuta la task**, anche quando la folder resta perché un'altra task la usa. Task file, folder e riga di `tasks.md` restano, le altre task dello stesso giro partono. Una folder condivisa con una task rifiutata resta anche per le task che partono (`· folder <nome> resta (condivisa con T…)`). Una task rifiutata è fuori dal gate `--ignored-files` (§3b): non parte, e non lascia niente da decidere.

L'apply la nomina in `--- rifiuto <id> ---` e chiude con `-> rifiutate: <id>, … — materiale 💎 nella folder` ed **exit 3**: 0 vuol dire tutte eliminate, 2 è il gate `--ignored-files`, 4 una task rimasta per i file non tracciati con `skip`. Quando nella stessa invocazione restano task per tutte e due le cause, l'exit è 3 e l'apply stampa entrambe le righe, `-> rifiutate:` e `-> rimaste:`. A un 3 non si rilancia niente — `--ignored-files` non sblocca una task protetta, e non esiste un flag che forzi l'eliminazione.

**Non chiedere e non sbloccare tu**, col token `yolo` o senza: non spostare l'oggetto, non togliere 💎 dal task file. La task si sblocca in due modi, e la scelta è di chi ha marcato l'oggetto: spostarlo fuori dalla folder, o togliere 💎 dalla sua voce. Riportali nella risposta, dopo la prima riga che nomina le task non rimosse (§Conferma già raccolta dal chiamante).

### 4. Esito

Mostra l'output dello script. Atteso: un commit `chore(tasks): purge …` per ogni task rimossa (più eventuali `reconcile orphan …`), e nessun commit unico che ripulisce `tasks.md` in blocco. Exit 3 o 4: le task rifiutate per il 💎 o rimaste per i file non tracciati restano, le altre sono rimosse — è un esito parziale, e la risposta lo dice in prima riga (§3b, §3c). Se l'esito diverge, segnalalo invece di dichiarare successo.

Se almeno un commit è andato a buon fine:

```bash
source "${CLAUDE_PLUGIN_ROOT}/scripts/utils/say.sh" && say_auto "task cleanup done"
```

## Note

- **Dry-run di default**: sicuro da invocare per sola ispezione.
- **Restore granulare**: ogni commit include file + folder + riga della stessa task → `git checkout <commit>~1 -- <path>`.
- **Modo A ignora stato ed età**: rimuove anche task non-Done (con conferma) e non guarda la soglia giorni; il Modo B elimina solo Done oltre `--days`.
- **Righe orfane**: ID con riga in `tasks.md` ma file già assente → riconciliate con commit dedicato.
- **Folder ignored/untracked**: `git rm` non tocca i file ignorati/untracked di una task folder → gate exit 2, decidi keep, purge o skip (§3b). `--ignored-files` obbligatorio solo se ci sono superstiti.
- **Folder condivisa fra task che partono insieme**: la prima la rimuove, le altre la trovano già sparita e la saltano senza errori.
- **Folder che resta**: task file e riga partono, la folder resta sul disco e in git, e il commit lo scrive in `Folder kept:`. Tre motivi, i primi due anche insieme (`condivisa con T15, citata da T20`):
  - `condivisa con T…` — un'altra task che resta (fuori da questa invocazione, o rifiutata, o rimasta con `skip`) dichiara nel campo `Folder` la stessa folder, una sua sottocartella o una che la contiene;
  - `citata da T…` — un'altra task che resta ne cita il nome nel testo, campo `Folder` compreso. Il confronto è sul nome intero (`.26-x` non cita `.26-xy`) e sbaglia solo per eccesso: una citazione storica tiene in vita la folder più del necessario;
  - `non ha la forma .YY-MM-DD-slug` — il campo `Folder` non nomina una task folder in project root (es. `Folder: .` sarebbe la project root intera).
- **Folder rilasciata**: una folder rimasta per un purge precedente (`Folder kept:` in un commit `chore(tasks): purge` raggiungibile da HEAD) parte col purge dell'ultima task che la nomina, quando nessuna task che resta la usa: il dry-run la legge `+ folder <nome> (ultima task che la usa)`, il commit la toglie e la scrive in `Folder released:`. Una scratch folder di `scratch-new`, mai registrata in `Folder kept:`, resta anche quando la task che la cita parte.
- **Folder senza file tracciati** (vuota, o con soli file non tracciati sotto `purge`): parte come le altre. Se dopo la rimozione restano file che git non elenca (il contenuto di una `.git`), la folder resta sul disco con un avviso `⚠ folder rimasta sul disco`: va guardata a mano.
- **Materiale 💎**: la task che porta nella folder un oggetto marcato non parte, le altre sì, exit 3 (§3c). Un oggetto marcato fuori dalla folder, o già spostato, non ferma niente: la prune non lo eliminerebbe. L'oggetto si porta fuori prima della chiusura, quando chi lo ha prodotto sa ancora a cosa serve: `checkpoint-task` non chiude la task finché l'oggetto resta nella folder.
- **Push**: nessun push automatico; manuale o via `checkpoint-task`.
