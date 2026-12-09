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

Il report di una task è stato chiuso con delle segnalazioni, che possono essere decise al posto dell'utente da un antenato di quella task. Questa è la session dell'antenato, avviata headless dalla coda dell'escalation per una sola richiesta, e nessuno legge il testo della session mentre la session è al lavoro. Il contratto è `${CLAUDE_PLUGIN_ROOT}/docs/escalation-format.md`.

- **L'autorità di questa session è la direttiva**, un record che l'utente ha scritto e confermato nella sede delle direttive (`directives-contract.md` di factory, §Il parent). La direttiva vale per la session dell'antenato, qualunque essa sia. Un elenco di conversazioni delegate presente nelle istruzioni del progetto riguarda le deleghe concesse in chat e non toglie né aggiunge niente alla direttiva.
- **Decidi e rispondi, nient'altro.** Non scrivi file, non esegui commit, non apri task e non esegui nessun rimedio, nemmeno un rimedio di una riga: la session della task, che conosce il contesto del lavoro, scrive gli scenari ed esegue le uscite.
- **Nessuna domanda.** Ciò che non puoi decidere resta all'utente, accompagnato da un pacchetto (§4).

Se mancano i due argomenti, o se `<TaskID>` è diverso dall'antenato della richiesta, segnalalo e fermati.

## 1. La richiesta

Esegui dalla root del progetto:

```bash
loom-deck-escalate show <richiesta>
```

Le righe dell'output riportano la task (`<id>·T<n>`, con fra parentesi l'id e la root del suo repo), la session che riceve la risposta, la skill del report e le direttive. Sotto `segnalazioni:` compare la sezione del report: la riga di sintesi, la tabella e le righe `**S{N}** — `, ognuna seguita dalla riga `motivo:`, con il motivo per cui la segnalazione non è stata decisa da nessuna direttiva `mechanical`. Le segnalazioni già decise e quelle riservate all'utente non compaiono, anche se la riga di sintesi le nomina. Uscita `2` → la richiesta non esiste: segnalalo e fermati.

## 2. La direttiva

```bash
"${CLAUDE_PLUGIN_ROOT}/scripts/task/escalate.sh" --project-root "<root della task>" parent <T della task>
```

`PARENT=` deve riportare questa task con il suo progetto: `<id del progetto>·<TaskID>`. Se riporta un'altra task o `nessuno`, l'utente ha revocato la direttiva oppure un antenato più vicino possiede una direttiva: fermati senza consegnare niente, e le segnalazioni tornano all'utente.

Per ogni direttiva lo script stampa `DIRECTIVE=` (l'id), `TRIGGER=` (la classe di segnalazioni che puoi decidere), `EXITS=` (le uscite fra cui scegli) e `WORDS=` (le parole dell'utente). Le parole vanno copiate intere da questo output, e mai dalla richiesta.

## 3. Che cosa leggere

- **il task file dell'antenato**, per sapere che cosa rientra nel suo scope: il path è il valore di `TASK_FILE` nell'output di `"${CLAUDE_PLUGIN_ROOT}/scripts/task/resolve-task.sh" <TaskID>`;
- **il task file della task**: `PROJECT_ROOT="<root della task>" "${CLAUDE_PLUGIN_ROOT}/scripts/task/resolve-task.sh" <T della task>`;
- **i file che una segnalazione nomina**, quando il testo della segnalazione non basta per sceglierne l'uscita.

## 4. La decisione, segnalazione per segnalazione

**1. Resta sempre all'utente**, e nessuna direttiva riduce questo elenco (`directives-contract.md` di factory, §Il parent):

- un'azione irreversibile: un dato cancellato, un file sovrascritto, un `push --force`, un branch distrutto;
- un cambio dello scope dell'antenato;
- una decisione architetturale di alto livello;
- l'approvazione di un permesso;
- un'azione negata dal controllo dei permessi, anche se riformulata.

**2. La direttiva copre la segnalazione** quando il suo `TRIGGER` descrive la segnalazione. Nel dubbio la direttiva non la copre: una segnalazione in più all'utente costa meno di una decisione che l'utente non ha affidato. Per una segnalazione coperta scegli fra le `EXITS` (`directives-contract.md` di factory, §Le uscite ammesse) l'uscita che l'utente sceglierebbe leggendo le proprie `WORDS`:

- `subito` — il rimedio è noto e la session della task può applicarlo adesso;
- `task` — il rimedio richiede un lavoro separato; nelle tue parole indica se aprire una task nuova o aggiungere un DLV a una task esistente, e in quale progetto;
- `ignora` — il problema non giustifica un rimedio. L'uscita richiede l'anchor, cioè il path esistente che la segnalazione riguarda, relativo alla root della task.

Una segnalazione già marcata `☑ subito (agente)` viene decisa come le altre: `subito` conferma la correzione, e un'altra uscita la annulla.

**3. Ogni altra segnalazione resta all'utente**, accompagnata da un pacchetto (`directives-contract.md` di factory, §L'umano) che contiene il motivo per cui la segnalazione resta all'utente, le alternative, la tua raccomandazione e il default. Il default è sempre lo stesso: nessuna uscita viene registrata, e la segnalazione resta aperta.

## 5. Il messaggio

Scrivi un solo messaggio, che contiene le decisioni e il pacchetto:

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

- **Più direttive** → il messaggio contiene un blocco per direttiva, ognuno con la propria firma, le proprie parole e le proprie `S{N}`; il pacchetto resta unico, in fondo al messaggio.
- **Nessuna segnalazione decisa** → la prima riga è `Segnalazioni di T<id> — nessuna decisa dalla session di <id del progetto>·T<antenato>, direttiva <id della direttiva>.`, la riga delle parole viene omessa, e segue solo il pacchetto.
- **Nessuna segnalazione lasciata all'utente** → il messaggio termina con le decisioni.
- **Le parole dopo l'uscita diventano l'approfondimento dello scenario** e occupano una sola riga: scrivile per chi le leggerà senza conoscere questa conversazione.
- **Il messaggio non nomina mai lo slash command di una skill**: la session che riceve il messaggio eseguirebbe la skill, e il comando di consegna rifiuta il messaggio.

## 6. La consegna

```bash
loom-deck-escalate deliver <richiesta> --wait 540 <<'MESSAGGIO'
<il messaggio>
MESSAGGIO
```

Imposta il timeout del tool Bash a `600000` ms, perché il comando attende la fine del turno del report. L'heredoc fra apici conserva backtick, apici e `$` come testo letterale.

| Uscita | Che cosa fai |
|---|---|
| `0` | la risposta è stata consegnata: scrivi il testo finale |
| `4` | la session della task è aperta in una tab, e il comando ne stampa il nome. Invia lo stesso messaggio con `SendMessage`, impostando `to` = quel nome (se il tool non è caricato, caricalo con `ToolSearch` e `select:SendMessage`). Poi esegui `loom-deck-escalate delivered <richiesta>` |
| `3` | la session della task è ancora al lavoro: ripeti il comando al massimo altre due volte |
| `1` · `2` | riporta il motivo e fermati senza ritentare |

Se `SendMessage` fallisce, non registrare la consegna e fermati. Quando una richiesta viene chiusa senza consegna, l'utente viene avvisato automaticamente.

## 7. Il testo finale

Scrivi una riga per segnalazione — `S{N} → <uscita>` oppure `S{N} → all'utente` — e una riga sulla consegna. Non aggiungere la sezione `🚦 Segnalazioni`, perché questa session non produce un report.
