# Campi di progetto e hook di progetto — i blocchi `taskFields` e `hooks`

Questo contratto si rivolge a chi **dichiara** campi propri nell'header del task file o lega **skill di progetto** a due eventi del ciclo di vita di una task, e a chi **scrive** quelle skill. Le due dichiarazioni si trovano in `.claude/loom-works.json`, il file del progetto versionato nel repo. Le dichiarazioni stanno nel progetto e non nello userConfig del plugin, perché valgono per un solo progetto e descrivono il formato dei task file che si trovano nello stesso repo: in un clone privo della dichiarazione le task verrebbero create senza campi, e senza alcun errore.

Loom conosce le chiavi e solleva l'evento, e non conosce ciò che sta dietro l'evento. La skill di progetto decide che cosa fare con i valori.

```jsonc
"taskFields": [
  { "key": "User Story", "ask": "User story Jira di riferimento", "pattern": "^[A-Z]+-\\d+$", "inherit": true },
  { "key": "Sub-task",   "ask": "Sub-task Jira (vuoto = la task copre la story intera)", "pattern": "^[A-Z]+-\\d+$" }
],
"hooks": {
  "deliverableDone": ["jira-sync"],
  "taskDone": ["jira-sync"]
}
```

Il tipo e il dominio di ogni proprietà sono definiti in `templates/loom-works.schema.json`. Lo schema non è il validatore: la funzione `cfg_validate_blocks` in `scripts/config/lib-config.sh` applica le regole descritte qui sotto.

## `taskFields` — campi dell'header

Ogni voce dichiara un campo, che nel task file diventa una riga dell'header, `- **<key>**: <valore>`, al posto del placeholder `{{campi_progetto}}` di `templates/task-template.md`. Le righe compaiono dopo `Folder` e prima di `Progress`, nell'ordine di dichiarazione, anche quando il valore è vuoto. Un progetto senza `taskFields` ha l'header consueto, perché la riga del placeholder viene rimossa.

| Proprietà | Obbligo | Effetto |
|---|---|---|
| `key` | sì | Nome del campo nell'header. |
| `ask` | no | Domanda che `create-task` pone in modalità interattiva. Assente → `create-task` chiede il valore con il nome del campo. |
| `pattern` | no | Regex che un valore non vuoto deve soddisfare. |
| `inherit` | no | `true` → alla creazione della task il campo assume come default il valore del parent. |

**Tutti i campi sono opzionali.** I campi possono essere compilati anche in seguito, a mano: un'epica viene spesso creata prima che esista il suo riferimento esterno. Nessuna proprietà rende un campo obbligatorio.

**Una `key` non può coincidere con un campo fisso del template**, senza distinzione fra maiuscole e minuscole, né con un'altra voce. Il parser dell'header del deck considera la prima occorrenza di una chiave, e un `Size` di progetto scritto prima del campo fisso lo sostituirebbe. Le chiavi riservate sono le righe `- **<k>**:` dell'header del template, lette dal template stesso: un campo fisso aggiunto al plugin diventa riservato senza modifiche a questa regola. Una `key` non contiene `*`, `:`, `|` né un a capo, e non ha spazi iniziali o finali: `*` e `:` invaliderebbero la sintassi della riga `- **<key>**:`, e `|` separa i campi nell'output del lettore.

**`pattern` è nel dialetto di jq** — `test()`, con il motore Oniguruma, che riconosce `\d`. In ERE POSIX (`grep -E`, `[[ =~ ]]`) `\d` non esiste: chi valuta la regex fuori da jq la valuta in un altro dialetto. Un valore vuoto supera sempre il controllo. La validazione rifiuta una regex che non compila.

**`create-task` chiede, non inventa.** In modalità interattiva `create-task` chiede il valore di ogni campo e accetta una risposta vuota; quando una risposta non corrisponde al `pattern`, ripete la domanda una volta, e alla seconda risposta non conforme lascia il campo vuoto. In YOLO un valore viene scritto nel campo solo se il contesto lo attribuisce a quel campo e il valore corrisponde al `pattern`; altrimenti il campo resta vuoto.

**L'eredità vale solo alla creazione.** Un campo con `inherit: true` assume come default il valore dello stesso campo nel task file del `Parent Task`, qualunque sia il `Size` del parent, anche in YOLO: il valore è un dato del repo, non un valore inventato. Un valore del parent vuoto o non conforme al `pattern` non diventa un default. Un `Parent Task` scritto a mano dopo la creazione non propaga alcun valore.

## `hooks` — skill di progetto sul ciclo di vita

`hooks.<evento>` è una lista di **nomi di skill**, che la skill loom che solleva l'evento invoca una alla volta, nell'ordine della lista, con il tool `Skill`, nel proprio turno. Un nome è una stringa non vuota e senza spazi: `jira-sync` per una skill del progetto o dell'utente, `<plugin>:<skill>` per una skill di un plugin.

| Evento | Chi lo solleva | Quando |
|---|---|---|
| `deliverableDone` | `run-task` | dopo il commit e il push di ogni DLV chiuso |
| `deliverableDone` | `checkpoint-task` | dopo il push dello step 5, per ogni DLV che il checkpoint spunta direttamente, in ordine numerico |
| `taskDone` | `checkpoint-task` | dopo il commit e il push finali (step 8), solo nell'esecuzione che porta la task a `✔️ Done` |

Per un DLV già spuntato da `run-task`, `checkpoint-task` non solleva di nuovo l'evento. Un checkpoint che non chiude la task non solleva `taskDone`. Un evento viene sollevato solo dopo un push riuscito: senza il push, la skill riceverebbe un commit che le altre sessioni non vedono.

**L'hook nomina una skill e non uno script**, perché l'azione tipica usa un tool MCP, e solo il modello può chiamare un tool MCP.

**L'esistenza della skill non viene controllata alla validazione.** Una skill può trovarsi in `.claude/skills/` del progetto, in `~/.claude/skills/` o in un plugin, e il file system del progetto mostra solo il primo caso. L'esistenza della skill viene verificata all'invocazione.

### Gli argomenti

La skill hook riceve una sola riga come `args` del tool `Skill`, cioè nel proprio `$ARGUMENTS`:

```
deliverableDone   <taskId> <n> <sha> <task_file> -- <testo del DLV>
taskDone          <taskId> <sha> <task_file>
```

- `<n>` — numero posizionale del DLV, a partire da 1, contato sulle checkbox a colonna zero di `## Deliverables Checklist` dal parser che spunta le voci.
- `<sha>` — sha corto del commit a cui si riferisce l'evento: il commit del DLV o il commit finale del checkpoint. Non è `HEAD`: in stato detached un'altra sessione può creare un commit fra il push e l'hook.
- `<task_file>` — path del task file, relativo alla root del progetto.
- `<testo del DLV>` — il testo della voce, che segue ` -- `. Può contenere spazi e `|`: comprende tutto ciò che segue il primo ` -- `.

La skill riceve il path e il testo perché una skill di progetto non vede `${CLAUDE_PLUGIN_ROOT}`, che viene interpolata solo nei body delle skill del plugin, e senza quella variabile non può ricalcolare la docs-root e la numerazione dei DLV. I valori dei campi di progetto non compaiono negli argomenti: la skill li legge dall'header del task file, nelle righe `- **<key>**: <valore>`, alla prima occorrenza.

La riga viene composta da `scripts/config/project-config.sh hooks <evento> --task <id> --sha <sha> [--dlv <n>]`, e la skill loom la copia senza modifiche. Il formato è definito in un solo posto.

### Il contratto della skill hook

La skill hook viene eseguita **senza nessuno che guardi**: `run-task` è un'esecuzione non presidiata, e nessun meccanismo rileva un hook che attende una risposta. Ne derivano le regole seguenti:

1. **Nessuna domanda.** Una domanda lascia la sessione in attesa finché qualcuno non la vede.
2. **La skill dichiara nel proprio `allowed-tools` i tool che usa**, compresi i tool MCP (es. `mcp__plugin_coface-core_Jira-Connect__add_comment`). I settings del progetto non vengono modificati per un hook.
3. **La skill termina dichiarando un esito**, riuscito o fallito, con il motivo. La skill loom legge l'esito per decidere l'avviso.
4. **Non esegue commit e non spunta nessuna voce.** Il DLV è già chiuso, e le azioni della skill restano di sua competenza.

Il body della skill hook viene inserito nel contesto della sessione a ogni invocazione e vale soltanto per quell'hook: quando la skill hook dichiara l'esito, tornano a valere le regole della skill loom che l'ha invocata.

### Il fallimento

**Un hook non interrompe mai il ciclo.** Il commit e il push del DLV sono già avvenuti, e l'hook non riapre il DLV. Una skill che non esiste, che termina con un errore o che dichiara un fallimento provoca un avviso in linea — `⚠ hook <skill> fallito su DLV<n>: <motivo>`, o `su taskDone` — e una riga nella sezione `🚦 Segnalazioni` del report. Le skill successive della lista e i DLV successivi vengono eseguiti comunque.

**Nessun secondo tentativo.** Un hook fallito a metà può aver già scritto fuori dal repo, per esempio un commento sull'issue, e un secondo tentativo lo scriverebbe due volte.

Un'uscita del lettore con codice diverso da zero — per un blocco `hooks` invalido, per `jq` assente, o per task, DLV o sha non risolvibili — equivale a un hook fallito: per quell'evento nessuna skill viene invocata, e compaiono l'avviso e la riga `🚦`.

## La validazione e `jq`

Un blocco invalido viene rilevato in due punti, con la stessa funzione `cfg_validate_blocks`: in `cfg_validate`, durante `init` e al refresh di compass, e nel lettore `scripts/config/project-config.sh`, a ogni esecuzione di `create-task`, `run-task` e `checkpoint-task`. Il secondo controllo è necessario perché `register.sh` termina prima della validazione quando dconf manca, quindi su Windows `cfg_validate` non viene mai eseguita. Con un blocco invalido il lettore esce con codice 1 e con un messaggio che nomina il valore: `create-task` crea la task senza campi di progetto, `run-task` e `checkpoint-task` non invocano hook, e tutte e tre le skill lo segnalano.

Oltre ai controlli sulle chiavi riservate e sulle liste di stringhe, la validazione rifiuta una proprietà sconosciuta in una voce di `taskFields` e un evento sconosciuto in `hooks`: altrimenti un refuso come `inheritt` o `deliverabledone` non avrebbe alcun effetto, e nessuno lo noterebbe.

**Il lettore richiede `jq` quando il file dichiara i blocchi.** Il lettore legge anche senza `jq` un file privo di `"taskFields"` e di `"hooks"` (output vuoto, exit 0); senza `jq`, un file che nomina i blocchi produce exit 1. Un output vuoto in quel caso farebbe creare task senza campi e lascerebbe gli hook mai invocati, con exit 0.

Banco di prova: `plugin-tests/project-config/run.sh` nel repo cappello.
