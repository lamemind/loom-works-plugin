---
name: clean-tasks
description: Clean tasks on demand — by ID (T15), range (T15-T20 / T15-20), or age ("older than N days"). Removes task file, dot-prefixed folder, and tasks.md row, one commit per task. A task whose folder holds material marked 💎 in ## Materiale is refused and stays whole; with --ignored-files skip, so does a task whose folder holds ignored or untracked files.
allowed-tools: Bash(*), Read, AskUserQuestion
model: sonnet
---

La skill esegue la prune di task su indicazione diretta. L'operazione è distruttiva ma recuperabile tramite la git history.

Gli stessi due script vengono eseguiti anche senza questa skill: il deck esegue `clean-tasks.sh` alla pressione del tasto `CANC`, e `cleanup-done-tasks.sh` ogni giorno sui progetti che dichiarano `purgeDays` in `.claude/loom-works.json`, sempre con `--ignored-files skip` (§3b). La skill serve a chi esegue la prune a mano, e resta il solo canale che permette di scegliere fra `keep` e `purge`.

Lo script esegue tutto il lavoro: per ogni task elimina il task file, la folder dot-prefixed e la riga della Tasks Overview in `tasks.md` (l'Execution Plan non viene modificato: è design scritto a mano), e crea **un commit atomico per task**. Il tuo compito è solo interpretare l'input, lanciare il dry-run, chiedere conferma quando serve ed eseguire `--apply`. Non eseguire git/rm a mano e non aggiungere commit tuoi: lo script gestisce l'intero flusso, range inclusi.

Input utente:
~~~human
$ARGUMENTS
~~~

## Modi

Interpreta `$ARGUMENTS` e scegli **uno** dei modi:

| Modo | Trigger | Front-end | Conferma |
|------|---------|-----------|----------|
| **A — ID/range** | token `Tnn`, `Tnn-Tmm`, `Tnn-mm` (virgola/spazio) | `clean-tasks.sh` | solo se ci sono task NON-Done |
| **B — età** | linguaggio naturale sull'anzianità delle task Done | `cleanup-done-tasks.sh` | sempre |
| **C — vuoto/ambiguo** | nessun token riconoscibile | — | chiedi che cosa eliminare |

**Modo C** → chiedi inline (senza AskUserQuestion): «Quali task? ID/range (es. `T15-20`) o età (es. "più vecchie di 30 giorni")».

In Modo B ricava `DAYS` dal linguaggio naturale (default `60`).

## Conferma già raccolta dal chiamante — token `yolo`

Se `$ARGUMENTS` contiene **`yolo`** (o **"no domande"**, **"senza domande"** — stesso rilevamento di `create-task`), il chiamante dichiara di aver **già raccolto la conferma**: salta **ogni** `AskUserQuestion` di questa skill — quella sui target NON-Done (§2) e quella sul gate `--ignored-files` (§3b) — e passa direttamente all'apply. Il token non cambia nient'altro: il dry-run viene comunque eseguito e mostrato, e l'esito viene comunque verificato.

Il canale esiste perché **una skill che chiede conferma con `AskUserQuestion` non è invocabile da un consumer headless**: in `claude -p` non c'è nessuno che risponda, la sessione resta bloccata finché non viene terminata, e per chi la osserva dall'esterno (l'evento `result` non arriva mai) è indistinguibile da un'operazione lenta. Un consumer che vuole gestire la conferma per conto proprio deve poterlo **dichiarare** alla skill, altrimenti la conferma resta doppia e la seconda blocca la sessione.

Con il token, se il gate `--ignored-files` scatta (§3b) e il chiamante non ha passato una direttiva, **non chiedere**: riporta il blocco `ERROR` con le folder e i file superstiti. Scegliere al posto di chi non ha risposto significherebbe decidere in silenzio se dei file vanno persi. Per una task rifiutata a causa del materiale 💎 (§3c) non si chiede mai conferma, con il token o senza.

In ogni caso — gate senza direttiva, task rifiutate per il 💎, task rimaste per i file non tracciati con `skip` — la **prima riga** della risposta finale deve nominare le task NON rimosse, in chiaro e per ID, e indicare il motivo prima dei path: `non rimosse: T07 — materiale 💎 nella folder (.26-01-01-x/tool.py)`. Un consumer headless legge quel testo (`{type:"result"}`) e non ha altro modo di sapere *quali* task sono rimaste. `is_error` non basta e non va usato come segnale: anche quando la risposta spiega bene un blocco, la sessione termina con `is_error: false`, cioè con un successo dichiarato su zero rimozioni.

Quando un chiamante headless passa già la direttiva, `--ignored-files keep`, `purge` o `skip` compaiono in `$ARGUMENTS` accanto agli ID → inoltrali invariati al comando di apply, senza chiedere.

## Flusso — dry-run → conferma → apply

Passa l'intero SPEC/range in **una sola invocazione**: lo script espande i range da solo (gli ID inesistenti vengono marcati `[missing]` e non bloccano l'esecuzione).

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

Mostra l'output. Lo script elenca i target con i tag `[Done]` / `[NOT Done]` / `[orphan row]` / `[missing]`, e marca con `[⚠ N ignored/untracked]` le folder che conterrebbero file non rimossi da `git rm` (vedi §3b). Quando una folder **resta** sul disco e in git mentre la sua task viene eliminata, l'output riporta `· folder <nome> resta (<motivo>)` al posto di `+ folder <nome>`; i due motivi sono descritti in §Note, «Folder che resta». Una task **protetta** dal materiale 💎 è indicata con `· protetta: 💎 <path>[, <path>…]`: con `--apply` resta intera (§3c). Con `--ignored-files skip`, una task che ha file ignorati o non tracciati nella folder da eliminare è indicata con `· resta: file ignorati o non tracciati in <folder> (N file)`: con `--apply` resta intera (§3b). In Modo A l'output termina con una riga riassuntiva:

```
SUMMARY candidates=A non_done=B orphans=C missing=D protected=E untracked=F
```

`protected` indica il numero delle task che l'apply rifiuterà, e `untracked` il numero di quelle che l'apply lascerà intere per i file non tracciati (solo con `skip`); `candidates` comprende le une e le altre.

Se non ci sono né candidati né righe orfane → non c'è niente da rimuovere: termina.

### 2. Conferma

- **Modo A**: salta la conferma se `non_done == 0` (tutte le task sono Done) e passa direttamente all'apply. Se `non_done > 0`, la conferma è obbligatoria.
- **Modo B**: chiedi sempre conferma, se ci sono candidati.
- **Token `yolo`**: il chiamante ha già raccolto la conferma → saltala in entrambi i modi.

Quando la conferma serve, esegui il ping TTS e poi `AskUserQuestion`:

```bash
source "${CLAUDE_PLUGIN_ROOT}/scripts/utils/say.sh" && say_auto "conferma pulizia task <topic 3-7 parole>"
```

Nell'`AskUserQuestion` elenca i target del dry-run (in Modo A evidenzia le task NON-Done, la cui eliminazione è forzata; nomina le task protette come task che restano, non come target), ricorda il comando di restore `git checkout <commit>~1 -- <path>` e proponi le opzioni **Procedi** / **Annulla**.

### 3. Apply

Esegui lo stesso comando con `--apply`. Lo script elabora i target in sequenza e crea un commit per ciascuno.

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

Se una task folder contiene file che `git rm` **non** rimuove (ignorati da un `.gitignore` locale o della root, oppure untracked), la rimozione dei soli file tracked lascerebbe quei file orfani su disco. Lo script **fallisce con exit 2** prima di modificare qualsiasi cosa, e stampa la folder e l'elenco dei file superstiti:

```
ERROR: task folder con file che 'git rm' non rimuove (ignored/untracked):
  .26-06-16-cat/
    - .26-06-16-cat/build/out.bin
    - .26-06-16-cat/notes.local.md
```

Il dry-run segnala in anticipo queste folder marcando il candidato con `[⚠ N ignored/untracked]`. Una folder che resta (§Note) è esclusa dal gate e da `--ignored-files`: non viene eliminata, quindi non lascia sul disco niente su cui decidere.

Quando l'apply termina con quel blocco `ERROR`, la decisione spetta a te (chiamante), **salvo il caso del token `yolo` senza `--ignored-files`**, in cui riporti il blocco e termini con un codice diverso da zero. Esegui il ping TTS e `AskUserQuestion`, elenca le folder e i file, e chiedi **come gestirli**. Con `keep` e `purge` la folder viene rimossa dal disco locale, e la scelta riguarda solo se preservare i file in git; con `skip` la task non viene eliminata:

- **Preserva (keep)** → un commit-snapshot dedicato salva quei file in git **prima** del purge; poi la folder viene comunque rimossa dal disco (i file restano recuperabili da quel commit).
- **Elimina (purge)** → non viene creato nessuno snapshot e la folder viene eliminata direttamente con `rm` (il path è assoluto e lo script verifica che sia dentro la project root — nessun disastro). I file vanno persi.
- **Lascia la task (skip)** → la task con i file non tracciati resta intera (task file, folder, riga di `tasks.md`) e le altre vengono eliminate. Una task rimasta per questo motivo usa le folder che dichiara o cita, quindi una folder che condivide con una task da eliminare resta (`Folder kept:`). L'apply la nomina in `--- salto <id> ---`, stampa alla fine `-> rimaste: <id>, … — file ignorati o non tracciati nella folder` e termina con exit **4**. È il modo che il deck usa sempre.

Poi rilancia lo **stesso** comando `--apply` aggiungendo `--ignored-files keep`, `purge` **oppure** `skip`:

```bash
${CLAUDE_PLUGIN_ROOT}/scripts/task/clean-tasks.sh \
    --apply --ignored-files <keep|purge|skip> \
    <SPEC...>
```

(Modo B: stesso flag su `cleanup-done-tasks.sh`.)

**Direttiva globale al run**: `--ignored-files` si applica a *tutte* le folder con file superstiti nella stessa invocazione. Se task diverse richiedono scelte diverse (una keep, una purge), esegui invocazioni separate.

### 3c. Task protetta — materiale 💎 nella folder

La task folder e il task file sono temporanei: la prune li elimina. Una voce di `## Materiale` che riporta 💎 accanto al glifo di ruolo (``- 📤💎 `📁/report.xlsx` — …``) marca un oggetto da spostare fuori dalla folder prima della chiusura, e `checkpoint-task` non chiude la task finché l'oggetto resta lì. Il controllo dello script protegge le task chiuse prima dell'introduzione di quella regola: se l'oggetto esiste e si trova nella task folder, o in una folder che verrebbe eliminata con la task perché è l'ultima che la usa, lo script **rifiuta la task**, anche quando la folder resta perché un'altra task la usa. Il task file, la folder e la riga di `tasks.md` restano, e le altre task della stessa invocazione vengono eliminate. Una folder condivisa con una task rifiutata resta anche quando vengono eliminate le altre task che la condividono (`· folder <nome> resta (condivisa con T…)`). Una task rifiutata è esclusa dal gate `--ignored-files` (§3b): non viene eliminata, e non lascia niente su cui decidere.

L'apply la nomina in `--- rifiuto <id> ---`, stampa alla fine `-> rifiutate: <id>, … — materiale 💎 nella folder` e termina con **exit 3**: 0 significa che tutte le task sono state eliminate, 2 indica il gate `--ignored-files`, 4 indica una task rimasta per i file non tracciati con `skip`. Quando nella stessa invocazione restano task per entrambe le cause, l'exit è 3 e l'apply stampa entrambe le righe, `-> rifiutate:` e `-> rimaste:`. Dopo un exit 3 non si rilancia niente: `--ignored-files` non sblocca una task protetta, e non esiste un flag che forzi l'eliminazione.

**Non chiedere e non sbloccare tu la task**, con il token `yolo` o senza: non spostare l'oggetto e non rimuovere 💎 dal task file. La task si sblocca in due modi, e la scelta spetta a chi ha marcato l'oggetto: spostarlo fuori dalla folder, o rimuovere 💎 dalla sua voce. Riporta i due modi nella risposta, dopo la prima riga che nomina le task non rimosse (§Conferma già raccolta dal chiamante).

### 4. Esito

Mostra l'output dello script. L'esito atteso è un commit `chore(tasks): purge …` per ogni task rimossa (più eventuali `reconcile orphan …`), e nessun commit unico che ripulisce `tasks.md` in blocco. Con exit 3 o 4, le task rifiutate per il 💎 o rimaste per i file non tracciati restano e le altre sono rimosse: è un esito parziale, e la risposta lo dichiara in prima riga (§3b, §3c). Se l'esito diverge da quello atteso, segnalalo invece di dichiarare successo.

Se almeno un commit è stato creato correttamente:

```bash
source "${CLAUDE_PLUGIN_ROOT}/scripts/utils/say.sh" && say_auto "task cleanup done"
```

## Note

- **Dry-run di default**: lo script può essere invocato senza rischi per la sola ispezione.
- **Restore granulare**: ogni commit include file, folder e riga della stessa task → `git checkout <commit>~1 -- <path>`.
- **Modo A ignora stato ed età**: rimuove anche le task non-Done (con conferma) e non considera la soglia in giorni; il Modo B elimina solo le task Done oltre `--days`.
- **Righe orfane**: gli ID che hanno una riga in `tasks.md` ma il cui file è già assente → vengono riconciliati con un commit dedicato.
- **Folder ignored/untracked**: `git rm` non rimuove i file ignorati/untracked di una task folder → scatta il gate con exit 2, e tu decidi fra keep, purge e skip (§3b). `--ignored-files` è obbligatorio solo se ci sono file superstiti.
- **Folder condivisa fra task che partono insieme**: la folder viene rimossa con la prima task; per le altre risulta già assente e viene saltata senza errori.
- **Folder che resta**: il task file e la riga vengono eliminati, la folder resta sul disco e in git, e il messaggio di commit la riporta in `Folder kept:`. I motivi sono tre, e i primi due possono comparire insieme (`condivisa con T15, citata da T20`):
  - `condivisa con T…` — un'altra task che resta (esclusa da questa invocazione, o rifiutata, o rimasta con `skip`) dichiara nel campo `Folder` la stessa folder, una sua sottocartella o una cartella che la contiene;
  - `citata da T…` — un'altra task che resta ne cita il nome nel testo, campo `Folder` compreso. Il confronto avviene sul nome intero (`.26-x` non cita `.26-xy`) e sbaglia solo per eccesso: per una citazione storica la folder viene conservata più del necessario;
  - `non ha la forma .YY-MM-DD-slug` — il campo `Folder` non nomina una task folder nella project root (es. `Folder: .` sarebbe la project root intera).
- **Folder rilasciata**: una folder rimasta dopo un purge precedente (`Folder kept:` in un commit `chore(tasks): purge` raggiungibile da HEAD) viene eliminata con il purge dell'ultima task che la nomina, quando nessuna task che resta la usa: il dry-run la riporta come `+ folder <nome> (ultima task che la usa)`, e il commit la rimuove e la riporta in `Folder released:`. Una folder che non è mai stata di una task, e che quindi non compare in `Folder kept:`, resta anche quando la task che la cita viene eliminata.
- **Folder senza file tracciati** (vuota, o con soli file non tracciati con `purge`): viene eliminata come le altre. Se dopo la rimozione restano file che git non elenca (il contenuto di una `.git`), la folder resta sul disco e lo script stampa l'avviso `⚠ folder rimasta sul disco`: va controllata a mano.
- **Materiale 💎**: una task che ha nella folder un oggetto marcato non viene eliminata, le altre sì, e l'exit è 3 (§3c). Un oggetto marcato che si trova fuori dalla folder, o che è già stato spostato, non blocca niente: la prune non lo eliminerebbe. L'oggetto va spostato fuori prima della chiusura, quando chi lo ha prodotto sa ancora a che cosa serve: `checkpoint-task` non chiude la task finché l'oggetto resta nella folder.
- **Push**: non viene eseguito nessun push automatico; il push è manuale o avviene tramite `checkpoint-task`.
