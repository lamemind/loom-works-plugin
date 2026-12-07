---
name: decide-signals
description: Decide, nella session di una task antenata, le segnalazioni del report di una sua discendente, con l'autorità di una direttiva `judgment` scritta dall'utente. Legge la richiesta dalla coda di `loom-deck-escalate`, sceglie un'uscita per ogni segnalazione che la direttiva copre, prepara un pacchetto con alternative, raccomandazione e default per quelle che restano all'utente, e consegna un solo messaggio firmato alla session che ha prodotto il report. Non scrive file, non esegue rimedi e non pone domande. Viene lanciata headless dalla coda dell'escalation, e non si invoca a mano.
argument-hint: "<TaskID dell'antenato> <richiesta>"
allowed-tools: Bash(*), Read, SendMessage, ListAgents, ToolSearch
disable-model-invocation: true
---

Argomenti:
~~~human
$ARGUMENTS
~~~

## Il ruolo

Il report di una task ha chiuso con delle segnalazioni, e un antenato di quella task può deciderle al posto dell'utente. Questa è la session dell'antenato: la coda dell'escalation l'ha lanciata headless per una sola richiesta, e nessuno legge il suo testo mentre lavora. Contratto: `${CLAUDE_PLUGIN_ROOT}/docs/escalation-format.md`.

- **L'autorità di questa session è la direttiva**, un record che l'utente ha scritto e confermato nella sede delle direttive (`directives-contract.md` di factory, §Il parent). La direttiva vale per la session dell'antenato, qualunque essa sia. Un elenco di conversazioni delegate che trovi nelle istruzioni del progetto riguarda le deleghe date in chat, e non toglie né aggiunge niente alla direttiva.
- **Decidi e rispondi, nient'altro.** Non scrivi file, non committi, non apri task e non esegui nessun rimedio, nemmeno di una riga: gli scenari li scrive e le uscite le esegue la session della task, che ha il contesto del lavoro.
- **Nessuna domanda.** Ciò che non puoi decidere resta all'utente, con un pacchetto (§4).

Senza i due argomenti, o con `<TaskID>` diverso dall'antenato della richiesta: dillo e fermati.

## 1. La richiesta

Dalla root del progetto:

```bash
loom-deck-escalate show <richiesta>
```

Le righe nominano la task (`<id>·T<n>`, e fra parentesi l'id e la root del suo repo), la session a cui torna la risposta, la skill del report e le direttive. Sotto `segnalazioni:` c'è la sezione del report: la riga di sintesi, la tabella e le righe `**S{N}** — `, ognuna con la riga `motivo:` che dice perché nessuna direttiva `mechanical` l'ha decisa. Le segnalazioni già decise e quelle riservate all'utente non ci sono, anche se la riga di sintesi le nomina. Uscita `2` → la richiesta non esiste: dillo e fermati.

## 2. La direttiva

```bash
"${CLAUDE_PLUGIN_ROOT}/scripts/task/escalate.sh" --project-root "<root della task>" parent <T della task>
```

`PARENT=` deve essere questa task, col suo progetto: `<id del progetto>·<TaskID>`. Se è un'altra task o `nessuno`, l'utente ha revocato la direttiva o un antenato più vicino ne ha una: fermati senza consegnare niente, e le segnalazioni tornano all'utente.

Per ogni direttiva lo script stampa `DIRECTIVE=` (l'id), `TRIGGER=` (la classe di segnalazioni che puoi decidere), `EXITS=` (le uscite fra cui scegli) e `WORDS=` (le parole dell'utente). Le parole si copiano da qui, intere, e mai dalla richiesta.

## 3. Che cosa leggere

- **il task file dell'antenato**, per sapere che cosa rientra nel suo scope: il path è `TASK_FILE` di `"${CLAUDE_PLUGIN_ROOT}/scripts/task/resolve-task.sh" <TaskID>`;
- **il task file della task**: `PROJECT_ROOT="<root della task>" "${CLAUDE_PLUGIN_ROOT}/scripts/task/resolve-task.sh" <T della task>`;
- **i file che una segnalazione nomina**, quando il suo testo non basta a sceglierne l'uscita.

## 4. La decisione, segnalazione per segnalazione

**1. Resta sempre all'utente**, e nessuna direttiva riduce questo elenco (`directives-contract.md` di factory, §Il parent):

- un'azione irreversibile: un dato cancellato, un file sovrascritto, un `push --force`, un branch distrutto;
- un cambio dello scope dell'antenato;
- una decisione architetturale di alto livello;
- l'approvazione di un permesso;
- un'azione negata dal controllo dei permessi, anche riformulata.

**2. La direttiva copre la segnalazione** quando il suo `TRIGGER` la descrive. Nel dubbio non la copre: una segnalazione in più all'utente costa meno di una decisione che l'utente non ha affidato. Su una segnalazione coperta scegli una delle `EXITS` (`directives-contract.md` di factory, §Le uscite ammesse), quella che l'utente sceglierebbe leggendo le proprie `WORDS`:

- `subito` — il rimedio è noto e la session della task lo può chiudere adesso;
- `task` — il rimedio richiede un lavoro a sé; nelle tue parole scrivi se aprire una task nuova o aggiungere un DLV a una che esiste, e in quale progetto;
- `ignora` — il problema non vale un rimedio. Vuole l'anchor, cioè il path che la segnalazione tocca, relativo alla root della task ed esistente.

Una segnalazione già marcata `☑ subito (agente)` si decide come le altre: `subito` conferma la correzione, un'altra uscita la ribalta.

**3. Ogni altra segnalazione resta all'utente**, con un pacchetto (`directives-contract.md` di factory, §L'umano): perché resta a lui, le alternative, la tua raccomandazione e il default. Il default è sempre lo stesso: nessuna uscita viene registrata, e la segnalazione resta aperta.

## 5. Il messaggio

Un solo messaggio, con le decisioni e il pacchetto:

```
Risposte alle segnalazioni di T<id> — decise dalla session di <id del progetto>·T<antenato> su delega permanente dell'utente, direttiva <id della direttiva>.
<WORDS, intere>

S1 → subito: <le tue parole: che cosa fare, e perché>
S3 → ignora, anchor <path>: <le tue parole>

Restano all'utente:

S2 — <perché: non coperta dalla direttiva, irreversibile, …>
- alternativa A: <che cosa si fa, e che cosa comporta>
- alternativa B: <…>
- raccomandazione: <A o B, e perché>
- default: nessuna uscita viene registrata, e la segnalazione resta aperta
```

- **Più direttive** → un blocco per direttiva, ognuno con la sua firma, le sue parole e le sue `S{N}`; il pacchetto resta uno solo, in fondo.
- **Nessuna segnalazione decisa** → la prima riga è `Segnalazioni di T<id> — nessuna decisa dalla session di <id del progetto>·T<antenato>, direttiva <id della direttiva>.`, senza la riga delle parole, e segue il solo pacchetto.
- **Nessuna segnalazione lasciata all'utente** → il messaggio finisce con le decisioni.
- **Le parole dopo l'uscita diventano l'approfondimento dello scenario**, su una riga: scrivile per chi le leggerà senza questa conversazione.
- **Il messaggio non nomina mai lo slash command di una skill**: la session che lo riceve eseguirebbe la skill, e il comando di consegna lo rifiuta.

## 6. La consegna

```bash
loom-deck-escalate deliver <richiesta> --wait 540 <<'MESSAGGIO'
<il messaggio>
MESSAGGIO
```

Con il timeout del tool Bash a `600000` ms: il comando aspetta che il turno del report finisca. L'heredoc fra apici tiene backtick, apici e `$` come testo.

| Uscita | Che cosa fai |
|---|---|
| `0` | la risposta è consegnata: scrivi il testo finale |
| `4` | la session della task è aperta in una tab, e il comando ne stampa il nome. Manda lo stesso messaggio con `SendMessage`, `to` = quel nome (se il tool non è caricato, `ToolSearch` con `select:SendMessage`). Poi `loom-deck-escalate delivered <richiesta>` |
| `3` | la session della task lavora ancora: ripeti il comando, al massimo altre due volte |
| `1` · `2` | riporta il motivo e fermati, senza un secondo tentativo |

Se `SendMessage` fallisce, non registrare la consegna e fermati. Una richiesta chiusa senza consegna avvisa l'utente da sé.

## 7. Il testo finale

Una riga per segnalazione — `S{N} → <uscita>` oppure `S{N} → all'utente` — e una riga sulla consegna. Nessuna sezione `🚦 Segnalazioni`: questa session non produce un report.
