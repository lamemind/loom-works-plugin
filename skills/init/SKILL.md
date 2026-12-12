---
name: init
description: Minimal bootstrap of the loom-works structure on the current project.
allowed-tools: Bash(*), Read, Write, Edit, AskUserQuestion
model: sonnet
---

**Docs root** — primo passo, prima di ogni altra cosa:

```bash
"${CLAUDE_PLUGIN_ROOT}/scripts/utils/docs-root.sh"
```

Lo script stampa la docs-root di **questo** progetto (es. `runtime`; default `docs`). Sostituisci il valore ottenuto a `{docs_root}` ovunque compaia sotto. Il valore è specifico di ogni progetto e viene letto dal file config del progetto in cui lavori: non darlo per scontato e non riportarlo da un'altra sessione. Lo stato della shell non viene conservato fra un'invocazione Bash e l'altra: risolvi il valore una volta e riusalo alla lettera.

Inizializza un progetto vergine (o verifica/ripara un progetto esistente) creando la struttura minima che le altre skill loom-works richiedono.

Input utente:
~~~human
$ARGUMENTS
~~~

## Cosa crea

Solo se **assenti** (idempotente):
- `{docs_root}/tasks.md` — dal template `tasks-skeleton.md` (Tasks Overview + Execution Plan)
- `{docs_root}/tasks/` — directory per i file task
- `.claude/loom-works.json` — config del progetto (identità + surface), creata nello **step 1b** (bootstrap interattivo). È anche il marker di project-root per `lib.sh`. È l'unico file che init modifica anche quando esiste già: su un progetto registrato lo step 1b ripropone i campi non identitari con i valori attuali, per completare un file scritto prima che un campo esistesse
- `.claude/settings.json` — solo la regola `Read(~/.claude/plugins/cache/…/**)`, aggiunta in coda a quelle esistenti senza modificare il resto del file. La regola serve a chi apre i contratti del plugin dalla cache (`${CLAUDE_PLUGIN_ROOT}/docs/…`): in assenza della regola, la `Read` è soggetta ad approvazione, e una sessione non presidiata **prosegue senza contratto** invece di fermarsi. Il path indica il segmento stabile, mai la versione: una regola concessa a mano con un «non chiedere più» è version-pinned fin dalla creazione e smette di valere al primo bump

- `.gitignore` — la riga `.claude/loom/headless/`

**CLAUDE.md**: init **propone** (non impone) gli `@-import` di base — vedi step 2. **Non modifica**: la config di git e le dipendenze.

**Fuori dal progetto** init installa o riallinea il widget `📌` della task nella statusLine globale (step 2b).

## Esecuzione

### 0. Mostra configurazione docs root

Prima di eseguire lo script, mostra all'utente il valore che sarà usato:

```
📁 Docs folder: {docs_root}
   (default "docs" — per cambiarla: campo "docsRoot" in .claude/loom-works.json)
```

`docs-root.sh` garantisce già il fallback: se il file config manca o non contiene `docsRoot`, lo script stampa `docs`. Un output vuoto è quindi un guasto dello script, non una configurazione assente: segnalalo invece di tirare a indovinare.

### 1. Run script

```bash
${CLAUDE_PLUGIN_ROOT}/scripts/init/init.sh
```

Se l'input contiene `--force`, passa il flag allo script (rigenera `tasks.md` anche se presente; l'operazione è distruttiva, quindi chiedi prima conferma).

### 1b. Config progetto (`.claude/loom-works.json`) + registrazione del progetto

Questo step definisce l'identità del progetto per l'ecosistema loom (compass/deck). Il modello è descritto in `project-config-architecture.md`. Il file `.claude/loom-works.json` è la **source of truth della config** (portabile, committabile). Il registro dei progetti `~/.claude/loom-works/loom-projects.json` contiene la **lista dei progetti** di questa macchina (`id` → cartella), su Linux e su Windows; il registry dconf `/org/lamemind/loom/` ne è la copia per compass, dove dconf esiste. La `label` (`{emoji} {name}`) è **derivata** e non viene mai scritta nel file. Non esiste alcun profilo Ptyxis dedicato: chi apre una tab del progetto (compass, deck) la lancia sul profilo di default, e la chiave di stato è l'`id`.

**Le domande di questo step sono raggruppate in tre chiamate, divise per oggetto.** I campi formano un blocco anagrafico omogeneo, cioè chi è il progetto e come si apre, e una chiamata per campo costringerebbe l'utente a sei cambi di contesto su un solo argomento.

**Nessun ping TTS in questo step**: non eseguire `say_auto` né prima delle chiamate né prima della domanda aperta finale. L'utente ha lanciato `init` di persona e sta guardando lo schermo. Il costo accettato è che la domanda finale chiude il turno, quindi compass segnala `done` invece di `ask`.

Controlla `{project_root}/.claude/loom-works.json`:

- **ASSENTE** → esegui Ask 1, Ask 2, Ask 3 e la domanda aperta. `id` e `name` = basename della project root (mostralo all'utente).
- **PRESENTE** → salta **Ask 1** (l'identità non viene modificata: `id`, `name`, `owner`, `emoji` restano quelli del file) ed esegui **Ask 2, Ask 3 e la domanda aperta**, proponendo il valore attuale del file come **prima opzione di ogni domanda, marcata `(attuale)`**. Questo passaggio serve ad allineare un progetto registrato prima che un campo esistesse: `register.sh` e il refresh propagano nel registry **solo ciò che il file contiene**, quindi un file incompleto resta incompleto per sempre se `init` non ripete le domande. Quando scrivi il file, **conserva ogni campo non chiesto** (`docsRoot`, `order`, `purgeDays`, e qualunque altro presente): se il file venisse riscritto da zero, la docs-root del progetto andrebbe persa.

**Ask 1 — identità** (una chiamata, due domande):

1. **owner** — metadato organizzativo (a chi appartiene il progetto). Non compare né nella label né nei titoli delle tab: nessun consumer lo legge, e il campo resta come classificazione. Opzioni: `LOCAL`, `LAMEMIND`, `COFACE`, `SHADOW`, `BBETTER` + Other (custom).
2. **emoji** — emoji del **cappello** (progetto). Proponi 3-4 default comuni + Other (l'utente incolla l'emoji che vuole).

**Ask 2 — surface e regime** (una chiamata, tre domande):

1. **surfaces tracked** — multi-select (`multiSelect: true`): SOLO `claude`, `deck` (surface rigide, con match finestra + stato). Default suggerito: entrambe.
2. **defaultSurface** — la surface che viene aperta dal click sul **nome** del progetto nella riga di compass (focus-or-launch). Proponi **tutte e tre le opzioni**: `terminal` (default suggerito, shell @project-root), `claude`, `deck`, senza limitarle alle surface della domanda accanto, a cui l'utente non ha ancora risposto nella stessa schermata. Una scelta incoerente (`deck` con `deck` non abilitato) viene scritta **com'è**: `cfg_validate` rifiuta i valori fuori dominio, mai le incoerenze incrociate, e il consumer ripiega su `terminal`.
3. **permissionMode** — il permission mode con cui viene avviata una sessione `claude` lanciata dal deck. **Poni sempre la domanda**, anche se `claude` non viene scelta fra le tracked: il campo esprime una preferenza su *come* si lancia quella surface, valida se e quando la surface viene abilitata, e se la domanda dipendesse da quella accanto non potrebbe essere posta nella stessa schermata. Opzioni: `manual` (default suggerito — ogni azione richiede conferma), `acceptEdits` (accetta le modifiche ai file senza chiedere), `auto`, `plan` (parte in planning, non esegue). **Non proporre in lista** gli altri due valori del CLI, `dontAsk` e `bypassPermissions`: restano raggiungibili via Other, perché `bypassPermissions` disattiva i controlli e non deve essere selezionabile con un solo click.

**Ask 3 — launch preconfezionati** (una chiamata, tre domande sì/no). Ogni sì produce una voce `launch` con emoji, label e comando già fissati qui, e l'utente non deve digitare nulla:

| Label | Emoji | Command |
|---|---|---|
| Vs Code | 📝 | `codium .` |
| IntelliJ | ☕ | `idea .` |
| File Manager | 📁 | `xdg-open .` |

`xdg-open .` apre il file manager registrato dal sistema, così la voce non è legata a un desktop specifico.

**Domanda aperta — launch custom** (scritta in chat, **non** con il tool). La domanda non è aggregabile per costruzione: il dominio è aperto, il numero di voci non è noto in anticipo, e ogni voce richiede tre campi di testo libero che il tool non ha modo di raccogliere. Scrivi in chat le tre variabili di una voce — **emoji**, **label** leggibile, **command** shell (eseguito con cwd = project root; può includere una subdir come target, es. `idea ud-maven-parent`, o flag arbitrari) — e aggiungi due o tre esempi liberi (una connessione `ssh`, un tail di log remoto, un altro editor), poi chiedi all'utente se vuole aggiungerne. Nessuna voce = solo quelle di Ask 3, o `launch: []` se anche quelle risposte sono tutte no.

**Se lo schema di `AskUserQuestion` non accetta un gruppo intero**, dividi quel gruppo tenendo insieme i campi indipendenti e rimandando a una chiamata successiva quelli che dipendono da una risposta della stessa schermata (`defaultSurface` e `permissionMode` dipendono da `surfaces`). Il criterio di divisione è la dipendenza, mai l'ordine in cui i campi compaiono qui.

Poi scrivi il file con `Write`. **Scrivi sempre tutti i campi**, anche quando il valore coincide con il fallback del consumer (`defaultSurface: terminal`, `permissionMode: manual`): l'omissione cancella la differenza fra «qualcuno ha scelto» e «nessuno ha mai deciso», e senza il campo scritto non c'è modo di sapere quali domande siano già state poste. Il significato dell'assenza non cambia: per ogni consumer un campo assente equivale al fallback.

**Scrivi `purgeDays: 60` solo quando il file è ASSENTE, e senza chiedere.** La chiave attiva la prune periodica delle task chiuse, che il deck esegue al più una volta al giorno con la soglia in giorni indicata dalla chiave; se la chiave è assente, la prune periodica è disattivata. Su un progetto nuovo non c'è niente da proteggere, quindi la prune periodica è attiva dall'inizio. Su un file PRESENTE la chiave **non va né aggiunta né proposta**: un progetto esistente può avere task chiuse con materiale da portare fuori prima della prima prune, e la prune periodica viene attivata da chi ha controllato. Quando la chiave è presente, il suo valore viene conservato come ogni altro campo non chiesto.

```json
{
  "id": "<basename>",
  "emoji": "<scelto>",
  "owner": "<scelto>",
  "name": "<basename>",
  "surfaces": { "claude": true, "deck": true },
  "launch": [
    { "emoji": "📝", "label": "Vs Code", "command": "codium ." }
  ],
  "defaultSurface": "claude",
  "permissionMode": "auto",
  "purgeDays": 60
}
```

**In entrambi i casi**, registra il progetto (idempotente, su ogni piattaforma):
```bash
${CLAUDE_PLUGIN_ROOT}/scripts/config/register.sh
```
`register.sh` (cwd) scrive l'`id` e la cartella del progetto nel registro dei progetti, il file con cui l'orchestrator risolve una task `<id>·T<n>` di un altro repo (`${CLAUDE_PLUGIN_ROOT}/docs/perimeter-format.md` §La risoluzione: il registro dei progetti). Se il registro non esiste ancora, lo script vi trascrive prima i progetti di dconf. Dove dconf esiste, lo script scrive poi identità e surface nel registry dconf; senza dconf lo segnala e si ferma lì. Senza `jq` lo script non valida lo schema del file config, e lo segnala.

### 2. Integrazione CLAUDE.md

`CLAUDE.md` è il punto di ingresso, e init vi **propone** (non impone) l'`@-import` della lista task. Il file può esistere già, perché il plugin si installa anche su un progetto maturo, e il contenuto esistente non viene riscritto.

Senza questa riga le skill task-level partono senza informazioni, perché non sanno dove si trovi `{docs_root}/tasks.md`. La riga contiene sia l'`@-import` sia l'ancora MD cliccabile:

```markdown
- @{docs_root}/tasks.md [Tasks]({docs_root}/tasks.md)
```

**Nessun task file va @-importato**, mai — nemmeno "per comodità". La task attiva viene inserita nel contesto **solo** dall'hook `SessionStart` (`inject-task.sh`), che la legge da `$LOOM_TASK`. Con un `@-import` la task verrebbe inserita in tutte le sessioni del progetto, comprese quelle legate a un'altra task: il modello riceverebbe **due** task attive divergenti, quella inserita dall'hook e quella importata.

**Rilevazione**: cerca la riga `@{docs_root}/tasks.md` dentro `CLAUDE.md`.

Caso A — **`CLAUDE.md` assente**:
- Usa `AskUserQuestion` → "Creo `CLAUDE.md` con skeleton minimo (@-import a {docs_root}/tasks.md)?"
- Su **yes** → scrivi con `Write` uno skeleton: heading di progetto placeholder e blocco `@-import`.
- Su **no** → stampa lo snippet, e l'utente lo aggiunge a mano.

Caso B — **`CLAUDE.md` presente ma privo della riga `@-import`**:
- Usa `AskUserQuestion` → "Aggiungo la riga dell'`@-import` in fondo a `CLAUDE.md`?"
- Su **yes** → aggiungi in fondo con `Edit` la riga, nel formato sopra. Il resto del file non viene modificato.
- Su **no** → stampa la riga, e l'utente la aggiunge a mano.

Caso C — **`CLAUDE.md` presente e già completo**: non porre alcuna domanda e scrivi nel log "CLAUDE.md already wired".

### 2b. Widget della task nella statusLine globale

Il widget `📌` mostra nella statusLine di ogni session la task di `$LOOM_TASK`, con il glifo di `Progress`. La statusLine è globale, quindi ogni `init` controlla lo stesso file su ogni progetto: lo script lo modifica solo quando il widget installato differisce da quello del plugin, e poi ne verifica il funzionamento.

```bash
"${CLAUDE_PLUGIN_ROOT}/scripts/statusline/install.sh"
```

- `STATUSLINE=nessuna` → l'utente non ha uno script di statusLine. Non crearne uno.
- `STATUSLINE=allineato` o `riallineato`, con tre righe `CHECK|…|ok` → il widget funziona.
- `STATUSLINE=assente` → installa il widget nel file di `TARGET`, dopo averlo letto con `Read`. Inserisci con `Edit` il contenuto di `${CLAUDE_PLUGIN_ROOT}/scripts/statusline/task-widget.block.sh`, marker compresi, dopo la riga che legge il JSON dallo stdin e prima dell'assemblaggio dell'output; se lo script legge il JSON in una variabile diversa da `data`, sostituisci `"$data"` nel blocco. Subito prima della stampa finale aggiungi una riga propria, `parts="${LW_task:+$LW_task | }$parts"   # loom-works:task-widget:wire`, con il nome della variabile di output dello script: il commento finale è il marker con cui `strip.sh` rimuove la riga. Poi rilancia `install.sh`.
- Una riga `CHECK|…|FAIL` o un exit 1 → riporta l'output e non correggere il file a mano.

Il widget si rimuove con `"${CLAUDE_PLUGIN_ROOT}/scripts/statusline/strip.sh" <TARGET>`.

### 3. Report

Riepiloga le operazioni eseguite dallo script (file/dir creati vs saltati), lo stato dell'`@-import` in `CLAUDE.md` (creato / riga aggiunta / già completo / snippet stampato da copiare) e la **config del progetto** (`.claude/loom-works.json` creato interattivamente o aggiornato, con i campi cambiati rispetto al file precedente; esito di `register`: progetto registrato nel registro dei progetti, e in dconf oppure no se dconf è assente) e lo stato del widget nella statusLine (`STATUSLINE=` con l'esito delle righe `CHECK`).

## Note

- Lo script può essere rilanciato senza rischi: salta i file già presenti
- Il plugin non dichiara preferenze cross-project (`userConfig`); tutti i dati **per-progetto** — identità, surface e **docs-root** (`docsRoot`) — sono contenuti in `.claude/loom-works.json`, file **obbligatorio** e unico marker di project-root per `lib.sh`. Il discriminante è la portata, non il tipo di dato: un userConfig vale per tutti i progetti insieme, quindi non può descriverne uno. Non esiste alcun fallback: il vecchio sentinel `.claude/loom-works.initialized` non è più valido e va rimosso.
