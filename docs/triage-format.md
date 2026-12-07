# Il file degli scenari di triage — formato del record e sede

Contratto per chi **scrive e conta** gli scenari di triage: la sezione del report da cui nascono e la sua tabella delle segnalazioni, la sede su disco, i campi di un record — le parole dell'umano comprese —, la decisione presa su delega dell'utente, l'ignora e la ricorrenza, l'assenza di ogni default, gli scenari storici dello scarto e l'uscita eseguita in un altro progetto.

Uno **scenario** è la decisione presa su una segnalazione del report di fine skill: la segnalazione citata alla lettera, l'uscita scelta fra `subito` · `task` · `ignora`, e chi l'ha scelta. Il file degli scenari sta **fuori dal sistema documentale**: un record è datato, cita alla lettera e porta chi ha deciso, e nessuno di questi tratti ha posto in una doc as-is. È stato di task, e nessun attore del sistema doc lo legge, lo misura o lo instrada.

## Il report e la risposta

Il report finale di `run-task`, di `checkpoint-task` e di `checkpoint-perimeter` chiude con la sezione **`🚦 Segnalazioni`**, presente anche quando è vuota: a zero segnalazioni è la riga `**🚦 Segnalazioni** — nessuna`, così l'assenza è dichiarata e non presunta, e con tutte le segnalazioni decise dalle direttive dell'utente il titolo è `**🚦 Segnalazioni** — tutte decise` (§Le direttive). Ogni segnalazione è una riga `**S{N}** — <segnalazione>`, numerata da 1 dentro il singolo report, con le tre uscite sulla riga sotto. Il testo dopo `— ` è quello che lo scenario cita in riga 1. In ognuno dei tre report le righe `**S{N}** — ` stanno sotto una riga di sintesi e una tabella che pesa ogni segnalazione (§La tabella delle segnalazioni).

Ciò che l'agente ha corretto di sua iniziativa sta **dentro** la sezione, con «subito» già marcato e `Chi: agente`, mai in un inciso del report: è una decisione già presa, e resta ribaltabile solo se l'umano la vede fra le segnalazioni. Il suo scenario si scrive prima di stampare la sezione. L'agente non ignora: una segnalazione che ritiene irrilevante la riporta comunque con le tre uscite.

**La risposta dell'umano è prosa libera, e nessuno strumento la presidia.** Niente domande a scelta, niente griglie: in un terminale una forma imposta costa più di quanto renda, e la prosa è l'unica che si detta anche a voce. La legge l'agente della stessa conversazione, che riconosce la segnalazione da `S1`, `s1`, `1` o «la prima» e scrive uno scenario per ogni segnalazione decisa. La regola operativa sta nel body delle due skill, non in un contratto iniettato: il body è nel transcript quando la risposta arriva, e una sessione senza la skill non ha nessuna sezione a cui rispondere. `checkpoint-perimeter` ne porta una forma breve, e prima del primo scenario apre questo documento. Una risposta che arriva in un'altra sessione, o dopo un `/clear`, non ha più nessuno che la registri.

Le tre uscite nel flusso:

- **subito** — operativo: l'agente scrive lo scenario ed esegue.
- **task** — operativo: l'agente scrive lo scenario e fa senza chiedere ciò che le parole dell'umano dicono; quando non dicono altro, apre la task con `create-task` in modalità YOLO. «task» è già la richiesta: una decisione registrata senza la task che ne segue lascia il lavoro da nessuna parte.
- **ignora** — vuole l'ancora. Non scrive niente oltre allo scenario: se la segnalazione torna, l'agente la riporta di nuovo.

**Un'uscita copre forme diverse, e le parole dell'umano dicono quale.** «task» è una task nuova nel progetto, una task in un altro progetto, un DLV aggiunto a una task che esiste già, oppure l'umano che se ne occupa da sé; «subito» può volere un subagent. L'agente esegue la forma che le parole dicono — «task» con «aggiungi un DLV alla task corrente» aggiunge il DLV e non apre nessuna task, «ci penso io» non esegue niente — e lo scenario le registra alla lettera nel campo `Approfondimento` (§Struttura di un record): senza, due scenari `task` della stessa sessione restano indistinguibili, e il criterio con cui l'umano ha scelto resta solo nel transcript. È il dato che la retroazione sul triage cerca, e l'umano lo dichiara da sé, prima di qualunque punteggio dell'agente, quindi senza ancoraggio.

**L'approfondimento di una segnalazione è tutto ciò che l'umano dice su di lei**, alla lettera, parola d'uscita compresa: spesso l'uscita sta dentro la frase («è a metà tra subito e task… quindi task»), e toglierla vorrebbe dire riscrivere. Restano fuori solo l'identificatore (`S1`, «la prima») e la punteggiatura che la separa dalle vicine. È obbligatorio quando la risposta lo porta; un'uscita, una conferma o un rifiuto senza altre parole («subito», «ok», «no») non lo producono. Una frase che copre più segnalazioni entra nello scenario di ognuna, perché ogni scenario si legge da solo; i pezzi non contigui della stessa segnalazione si uniscono nell'ordine in cui compaiono, con ` […] ` a segnare il salto. Sull'ignora («S5 ignora: già gestito in S4») sono un approfondimento come sulle altre uscite.

**Ogni rifiuto si legge come ignora.** «S2 no», «lascia perdere», «non vale la pena», un rifiuto che porta un motivo («S2 no, capita una volta l'anno») e la parola «scarto» detta per abitudine sono un ignora, e l'agente lo scrive senza chiedere niente: le parole dell'umano, motivo compreso, sono l'approfondimento. Il triage non ha un'uscita che faccia tacere una segnalazione quando torna (§Lo scarto non esiste più).

La conferma vale quanto il ribaltamento: «ok» sulla segnalazione marcata dall'agente è uno scenario `subito` dell'umano accanto a quello dell'agente, e i due record sono il dato che misura quanto l'agente decide come l'umano.

**Il modello della riga nel body delle skill porta `S{N}`, mai un numero.** Il body di una skill entra nel transcript a ogni invocazione: un id in grassetto con un numero vero lì verrebbe contato come segnalazione stampata da chi conta gli id a `grep` sui transcript. Il titolo invece compare per forza anche lì, e nei tool call che lo scrivono: chi lo cerca in un transcript filtra i blocchi di testo dell'assistente.

## La tabella delle segnalazioni

Nel report di `run-task`, di `checkpoint-task` e di `checkpoint-perimeter`, con almeno una segnalazione, la sezione porta fra il titolo e le righe `**S{N}** — ` una riga di sintesi e una tabella con una riga per segnalazione, nell'ordine delle `S{N}`, comprese quelle che l'agente ha corretto di sua iniziativa:

```markdown
**🚦 Segnalazioni**

Blocca S2, per il DLV 7; non bloccano S1 e S3; la più grave è S3.

| Segnalazione | Gravità | Semplicità del rimedio | Bloccante |
| --- | --- | --- | --- |
| S1 riapertura di un prodotto chiuso | media | alta | no |
| S2 buchi di formato | bassa | alta | sì, per il DLV 7 |
| S3 token in chiaro | alta | alta | no |
```

A zero segnalazioni la sezione resta la riga `**🚦 Segnalazioni** — nessuna`, senza tabella.

**I vocabolari sono chiusi perché l'umano decide con regole che attraversano le righe.** Davanti a più segnalazioni l'umano decide spesso in un turno solo, con una regola generale — «le semplici da chiudere subito», «i bloccanti come ritieni opportuno» —, e una regola così si applica riga per riga solo se ogni colonna ammette pochi valori fissi. Per la stessa ragione ogni cella porta un valore solo.

**La prima cella porta l'id senza grassetto e la segnalazione in poche parole.** Il testo intero sta nella riga `**S{N}** — ` sotto, che lo scenario cita byte per byte. Chi conta le segnalazioni stampate su un transcript conta gli id in grassetto: un id in grassetto anche nella tabella conterebbe ogni segnalazione due volte.

**La riga di sintesi** nomina le segnalazioni bloccanti con ciò che bloccano, dichiara che le altre non bloccano e indica la più grave, o le più gravi a parità di gravità. Senza bloccanti dice «Nessuna blocca» e indica la più grave.

Le definizioni operative, un valore per riga:

| Colonna | Valore | Quando |
|---|---|---|
| Gravità | `alta` | la segnalazione, lasciata com'è, produce un guasto silenzioso, la perdita di un dato o di un segnale, un'esposizione di sicurezza, oppure la rottura di un contratto che altri componenti leggono |
| | `media` | la segnalazione produce un malfunzionamento o un risultato sbagliato che chi lo incontra vede e può aggirare |
| | `bassa` | la segnalazione non ha effetto sul comportamento: forma, leggibilità, un residuo |
| Semplicità del rimedio | `alta` | il rimedio è noto, riguarda pochi punti di un file, non richiede nessuna decision e si chiude nella conversazione del report |
| | `media` | il rimedio è noto, ma si estende a più file o a più componenti, oppure richiede test da scrivere |
| | `bassa` | il rimedio non è noto, oppure richiede una decision di design, una misura o un lavoro in un altro progetto |
| Bloccante | `sì, per <cosa blocca>` | un lavoro non può procedere o chiudersi finché la segnalazione resta aperta, e `<cosa blocca>` nomina quel lavoro: un DLV, un criterio di accettazione, la chiusura della task, il rilascio, un'altra task |
| | `no` | nessun lavoro aspetta la segnalazione |

**Le definizioni sono quelle di `triage/directives-contract.md` di factory, §I field della segnalazione**, perché il trigger di una direttiva legge gli stessi valori: `severity` è la Gravità, `simplicity` la Semplicità del rimedio e `blocking` il Bloccante. Questa copia, e quella nel body delle tre skill, esistono perché in esecuzione loom-works non apre file di factory. Il banco `plugin-tests/triage` del cappello confronta tutte le copie, parola per parola.

**I valori sono il self-report dell'agente che ha prodotto la segnalazione.** Li assegna l'agente che scrive il report, e nessun altro attore li verifica: guidano l'umano che decide l'uscita, e il trigger di una direttiva li legge così come sono (§Le direttive). Un valore che l'umano contesta resta com'era, nella tabella e nello scenario: la correzione dell'umano sta nelle sue parole, e quindi nell'`Approfondimento`. Il confronto fra i valori dell'agente e le parole dell'umano misura quanto l'agente pesa le segnalazioni come l'umano, e un valore riscritto dopo la risposta cancellerebbe proprio quella misura.

**La tabella viaggia con le segnalazioni.** Quando `drive-task` o l'orchestrator di un perimetro orchestrabile portano nella propria chat le segnalazioni di un report, copiano la riga di sintesi e la tabella come il report le stampa, prima delle `S{N}` e delle risposte proposte: chi decide in quella chat, l'utente o la conversazione che ha la delega, legge gli stessi valori del report.

**Ogni scenario copia i tre valori dalla riga della sua segnalazione** (§Struttura di un record): lo scenario che l'agente scrive prima di stampare la sezione e quelli scritti dopo la risposta, dall'umano o su delega. Uno scenario scritto a posteriori da un report senza tabella nasce senza i tre campi.

## La decisione su delega

Tre conversazioni rispondono alle segnalazioni del report di un'altra sessione al posto dell'utente. L'orchestrator di un perimetro orchestrabile (`orchestrate-perimeter`) e la conversazione che guida un passo di `drive-task` rispondono quando l'utente gliel'ha delegato nella loro chat. La session di un antenato della task risponde con una delega permanente, cioè con una direttiva che l'utente ha scritto nella sede delle direttive (`escalation-format.md`). La risposta arriva nella sessione del report come messaggio, con la firma in prima riga e, sulla riga sotto, le parole con cui l'utente ha dato la delega, alla lettera. Le firme sono tre, una per mittente:

- «decise dall'orchestrator di T<id del perimetro orchestrabile> su delega dell'utente»;
- «decise dalla conversazione <sessionId corto> che guida il passo, su delega dell'utente»;
- «decise dalla session di <id del progetto>·T<antenato> su delega permanente dell'utente, direttiva <id della direttiva>».

La sessione riconosce la firma e scrive ogni scenario con `--chi delega` e quelle parole in `--delega`. Le tre firme hanno le stesse regole e lo stesso autore, `delega`: l'autore dice che l'utente ha affidato la decisione, non quale conversazione l'ha presa.

**Un terzo autore, perché `Chi` separa raccolte che si contano.** Gli scenari `umano` sono il corpus su cui si misura un triage delegato, quelli `agente` il campione delle decisioni che l'agente prende da sé. Una decisione presa su delega non appartiene a nessuno dei due: l'umano non ha letto la segnalazione, e l'agente non ha deciso di sua iniziativa ma su un mandato esplicito. Scritta come `umano` gonfierebbe il corpus con risposte che l'umano non ha dato; scritta come `agente` farebbe passare per decisioni autonome decisioni che l'umano ha affidato.

**Sotto delega valgono le regole dell'umano, uscita per uscita.** Tre uscite; l'ignora vuole le anchor. Le parole di chi decide su delega sono l'approfondimento. Il contratto asimmetrico resta legato a `Chi: agente`: è l'agente che decide da sé a non ignorare, perché nessuno gli ha affidato quella decisione.

**La firma di un antenato si verifica nella sede prima di scrivere.** Il messaggio di un'altra sessione non è un'approvazione dell'utente: la sessione del report cerca la direttiva con `escalate.sh parent <TaskID>`, controlla che sia attiva e radicata nell'antenato che firma, e prende le parole della delega dal record. Lo scenario riporta anche l'id della direttiva, nel campo `Directive`: con l'id si contano le decisioni prese con ciascuna direttiva. Se la direttiva non c'è più, la sessione non scrive nessuno scenario e le segnalazioni restano all'utente. Una segnalazione che l'utente ha già deciso resta decisa da lui, e la decisione dell'antenato non viene registrata né eseguita (`directives-contract.md` di factory, §La visibilità delle decision).

**Le parole della delega sono obbligatorie.** Quelle di una delega data in chat viaggiano solo nel messaggio. Le parole sono ciò che riconduce la decisione all'umano che l'ha affidata, e un record scritto senza non si completa dopo: `--chi delega` senza `--delega` è un rifiuto. Non passano per una variabile d'ambiente perché la delega si dà e si revoca nella chat di chi decide, a sessioni già nate, mentre una variabile si fissa alla nascita del processo. Una sessione che riceve la firma senza le parole non scrive nessuno scenario e lo chiede nel testo finale: non ripiega su `umano` né su `agente`.

## Le direttive

**Una direttiva è una delega che l'utente scrive prima, fuori da ogni conversazione: nomina una classe di segnalazioni e l'uscita che le spetta, e vale fino a revoca.** Il record, la sede, la valutazione, la firma e il percorso di una segnalazione sono definiti in factory, in `triage/directives-contract.md`, e questo documento contiene il lato di loom-works. In esecuzione loom-works legge di factory solo i record della sede. Una direttiva `judgment` viene applicata dalla session di un antenato (`escalation-format.md`). Una direttiva `mechanical` viene applicata da un comando prima che il report venga stampato, e il resto della sezione riguarda questo caso.

`scripts/task/evaluate-signals.sh <TaskID> --skill <nome>` riceve da stdin le segnalazioni del report e stampa un outcome per ognuna. Lo chiamano `run-task`, `checkpoint-task` e `checkpoint-perimeter`, una volta per report, prima di comporre la sezione. La forma della dichiarazione e le righe stampate sono descritte in testa a `scripts/orchestrator/signal_evaluation.py`.

**L'agente dichiara i valori, e il comando applica le direttive** (`directives-contract.md` §La dichiarazione dei field). L'agente dichiara `severity`, `simplicity` e `blocking`, cioè i tre valori della tabella, i path che la segnalazione tocca e `reserved`, che vale `sì` quando la decisione spetta all'utente: perché il rimedio richiede un suo atto, oppure perché le parole con cui l'utente ha lanciato il lavoro regolano già quella segnalazione. Quelle parole valgono come deroga alla direttiva che contraddicono, solo per quel lavoro; le parole di una session che guida il lavoro non sono una deroga, a meno che citino quelle dell'utente. Il testo delle direttive non gli arriva: l'output del comando nomina una direttiva con il solo id. Un agente che conosce la regola può dichiarare il valore che produce l'uscita voluta, e il valore smette di misurare la segnalazione.

| Outcome | La segnalazione |
|---|---|
| `decide <uscita> <id>` | è decisa: la session del report esegue l'uscita |
| `uncovered` · `conflict <id>, <id>…` | resta aperta, e passa dall'antenato e poi dall'utente |
| `interpella <id>` · `reserved` | resta aperta, e arriva all'utente senza passare dall'antenato |

La precedenza fra le direttive è quella di `directives-contract.md` §La valutazione. Le direttive vengono applicate anche in un passo guidato da un orchestrator o da `drive-task`, prima di chi guida: chi guida risponde alle segnalazioni `uncovered` e `conflict`, e lascia all'utente le `interpella` e le `reserved` anche quando ha una delega.

**Lo scenario di una segnalazione decisa lo scrive il comando** (`directives-contract.md` §La firma), con `Chi: delega`, le parole della direttiva in `Delega`, il suo id in `Directive` e i tre valori che il trigger ha letto. L'agente lo committa senza aprirlo, perché contiene le parole della direttiva: in un passo guidato il run e il checkpoint sono la stessa conversazione, e le parole lette dopo il primo report peserebbero sui valori del secondo. Lo scenario non ha un `Approfondimento`, perché nessuno ha risposto. Quando `triage.sh` rifiuta lo scenario, per esempio per un path dell'ignora che non esiste, la direttiva non viene applicata, la segnalazione è `uncovered` e il report ne stampa il motivo.

**La session del report esegue le uscite prima di stampare il report** (`directives-contract.md` §L'esecuzione dell'uscita), perché lo script del flusso e la coda di ciò che aspetta l'utente leggono solo l'ultimo messaggio del turno. `subito` viene eseguito come un «subito» dell'utente, `task` apre sempre una task nuova e non aggiunge mai un DLV a una task esistente, `ignora` non richiede altro. Un'uscita che la session non riesce a eseguire riporta la segnalazione fra quelle aperte, col motivo; lo scenario della direttiva resta, perché uno scenario non viene mai riscritto. Una segnalazione nata da un rimedio resta aperta senza essere valutata, perché le direttive vengono applicate una volta per report.

**Le segnalazioni decise restano visibili nel report** (`directives-contract.md` §La visibilità delle decision), in un blocco fra la tabella e le segnalazioni aperte:

```markdown
Decise dalle tue direttive:

**S{N}** — <la segnalazione>
  ☑ subito · direttiva `2026-12-06-0206-le-bloccanti`

Da decidere:

**S{N}** — <la segnalazione>
  subito · task · ignora
  motivo: uncovered, nessuna direttiva la decide

Default: senza una tua risposta nessuna uscita viene registrata.
```

- **Due righe per segnalazione, e non una**, perché il testo dopo `— ` deve coincidere con la riga 1 dello scenario.
- **Prima delle aperte, e non in fondo**: la coda di ciò che aspetta l'utente attribuisce un `☑` alla segnalazione che lo precede, e un `☑` dopo l'ultima aperta toglierebbe il report dalla coda.
- **Ogni segnalazione aperta riporta il motivo** per cui nessuna direttiva l'ha decisa, e la sezione chiude col default, cioè nessuna uscita registrata (`directives-contract.md` §L'umano). Le due righe le stampa il comando, e mancano dove la sede non è dichiarata o non si legge. Il report non raccomanda un'uscita: una raccomandazione arriva solo dalla session di un antenato.
- **Con tutte le segnalazioni decise** il titolo della sezione è `**🚦 Segnalazioni** — tutte decise`, che lo script del flusso e `drive-task` leggono come `nessuna`: il lavoro prosegue, perché nessuno deve rispondere.
- **Una risposta dell'utente su una segnalazione decisa** è uno scenario nuovo con `Chi: umano`, accanto a quello della direttiva.

## La sede

`{docs_root}/triage/`, sorella di `tasks/`. Un file per record, nessuna sottocartella, nessun indice.

Sta sotto la docs-root perché la docs-root è per-progetto: un progetto che tiene la doc in `runtime/` ha gli scenari in `runtime/triage/`. Chi risolve il path non lo scrive hardcoded — lo chiede a `lw_docs_root`.

**Un file per record, mai un file unico.** Chi scrive uno scenario è una sessione detached per costruzione — spawnata dal deck con `LOOM_TASK`, o con la task nominata per argomento — e in detached più sessioni committano nello stesso worktree: un file unico entrerebbe intero nel commit della prima sessione che lo tocca, record altrui compresi. Le misure restano comandi, perché le fa `triage.sh conta`.

**Il nome del file è l'id del record**: `YYYY-MM-DD-HHMM-<slug>.md`. Lo slug lo dà chi scrive.

## Struttura di un record

```markdown
# `publish-plugin.sh` non verifica che il branch del plugin sia pushato prima del bump

- **Uscita**: task
- **Chi**: umano
- **Momento**: flusso
- **Skill**: run-task
- **Progetto**: loom-works
- **Sessione**: 0a0f369d-c827-4fd4-ba34-ddc1b3be56c3
- **Data**: 2026-09-24 18:40
```

- **Riga 1 è la segnalazione alla lettera**, byte per byte come stampata nel report dopo `**S{N}** — `: backtick, virgolette e spazi restano com'erano. È la chiave con cui una segnalazione ritrovata in un transcript si accoppia al suo scenario. Per questo il record è markdown e non JSON: un escaper fra il testo stampato e il file renderebbe la citazione un'altra stringa.
- **L'header è a campi**, nell'ordine canonico della tabella sotto. `Delega` compare solo con `Chi: delega`, `Directive` solo quando la delega è una direttiva, `Gravità`, `Semplicità del rimedio` e `Bloccante` solo quando lo scenario copia la riga della tabella delle segnalazioni, `Approfondimento` solo quando chi risponde ha detto qualcosa oltre l'uscita, `Ancore` solo sull'ignora, e sempre per ultimo.
- **Nessun corpo.** Le parole di chi risponde, motivo compreso, stanno nell'`Approfondimento`; chi non dice niente oltre l'uscita non lascia niente da scrivere.
- **Le parole dell'umano, di chi decide su delega e della delega stanno in un campo di header, su una riga, mai in un corpo.** I lettori del record — l'awk di `conta` e i `grep` delle misure — cercano righe `- **Campo**:` su tutto il file, non solo nell'header: in un corpo libero una riga che iniziasse come un campo verrebbe letta come campo, mentre un valore scritto dopo l'etichetta sulla stessa riga non può. Il comando rifiuta un a-capo nel valore, come nella segnalazione: parole dette su più righe si uniscono con uno spazio prima di passarle.

Lo scenario di un ignora chiude con le anchor:

```markdown
# Il messaggio d'errore di `deck-run` cita `--prompt` dove il flag è `--prompt-kind`

- **Uscita**: ignora
- **Chi**: umano
- **Momento**: flusso
- **Skill**: run-task
- **Progetto**: loom-works
- **Sessione**: 0a0f369d-c827-4fd4-ba34-ddc1b3be56c3
- **Data**: 2026-09-24 18:42
- **Ancore**: loom-deck/scripts/deck-run
```

Le parole di chi risponde, quando la risposta le porta, stanno nel campo `Approfondimento`, dopo `Data`:

```markdown
# Il banco del deck sfora il timeout del foreground e il turno si chiude sull'attesa

- **Uscita**: task
- **Chi**: umano
- **Momento**: flusso
- **Skill**: run-task
- **Progetto**: loom-works
- **Sessione**: 0a0f369d-c827-4fd4-ba34-ddc1b3be56c3
- **Data**: 2026-09-24 18:44
- **Approfondimento**: task, ma come DLV della task aperta sul banco: è lo stesso difetto di `run_in_background`, non uno nuovo
```

I tre valori della tabella delle segnalazioni, quando lo scenario li copia, stanno dopo `Data` e prima di `Approfondimento`:

```markdown
# `deck-run` accetta un `--model` fuori dominio e lo passa a `claude`

- **Uscita**: subito
- **Chi**: umano
- **Momento**: flusso
- **Skill**: run-task
- **Progetto**: loom-works
- **Sessione**: 0a0f369d-c827-4fd4-ba34-ddc1b3be56c3
- **Data**: 2026-09-24 18:45
- **Gravità**: media
- **Semplicità del rimedio**: alta
- **Bloccante**: no
- **Approfondimento**: le semplici da chiudere subito
```

Uno scenario deciso su delega porta le parole della delega nel campo `Delega`, subito dopo `Chi`, e quelle di chi ha deciso nell'`Approfondimento`:

```markdown
# `deck-run` accetta un `--model` fuori dominio e lo passa a `claude`

- **Uscita**: subito
- **Chi**: delega
- **Delega**: ti delego i preflight e le segnalazioni, fino a revoca
- **Momento**: flusso
- **Skill**: run-task
- **Progetto**: loom-works
- **Sessione**: 0a0f369d-c827-4fd4-ba34-ddc1b3be56c3
- **Data**: 2026-09-24 18:46
- **Approfondimento**: subito: è una riga di validazione nel case dei modelli, dentro il perimetro della task
```

Uno scenario deciso con una direttiva porta in `Delega` le parole della direttiva e, subito dopo, l'id della direttiva in `Directive`. Questo lo ha deciso la session di un antenato; quello deciso dal comando di valutazione (§Le direttive) ha sempre i tre valori della tabella e mai un `Approfondimento`:

```markdown
# Il banco del deck lascia le cartelle temporanee su Windows

- **Uscita**: task
- **Chi**: delega
- **Delega**: decidi tu le segnalazioni che non cambiano l'epica
- **Directive**: 2026-12-06-0206-segnalazioni-del-custode
- **Momento**: flusso
- **Skill**: run-task
- **Progetto**: loom-works
- **Sessione**: 0a0f369d-c827-4fd4-ba34-ddc1b3be56c3
- **Data**: 2026-09-24 18:47
- **Approfondimento**: task: un DLV in più alla task del porting, che ha già il banco aperto
```

| Campo | Dominio | Regola |
|---|---|---|
| `Uscita` | `subito` \| `task` \| `ignora` | vocabolario chiuso; `scarto` è un rifiuto, e vale solo negli scenari storici (§Lo scarto non esiste più) |
| `Chi` | `umano` \| `agente` \| `delega` | obbligatorio, **senza default**; l'ignora con `agente` è un rifiuto |
| `Delega` | testo libero, una riga | le parole con cui l'utente ha dato la delega, alla lettera; obbligatorio con `Chi: delega`, un rifiuto con gli altri autori |
| `Directive` | `YYYY-MM-DD-HHMM-<slug>` | l'id della direttiva su cui si fonda la decisione; solo con `Chi: delega`, presente solo quando a decidere è una direttiva, applicata dalla session di un antenato o dal comando di valutazione |
| `Momento` | `flusso` \| `posteriori` | obbligatorio, **senza default** |
| `Skill` | `[a-z0-9-]+` | token libero: il nome della skill del report |
| `Progetto` | `[A-Za-z0-9._-]+` | l'`id` di `.claude/loom-works.json`, override `--progetto` |
| `Sessione` | `[A-Za-z0-9._:-]+` | `CLAUDE_CODE_SESSION_ID`, override `--sessione` |
| `Data` | `YYYY-MM-DD HH:MM` | la scrive il comando |
| `Gravità` | `bassa` \| `media` \| `alta` | il valore della riga della tabella delle segnalazioni, self-report dell'agente; i tre valori della tabella stanno nel record tutti e tre o nessuno |
| `Semplicità del rimedio` | `bassa` \| `media` \| `alta` | come `Gravità` |
| `Bloccante` | `no` \| `sì, per <cosa blocca>` | come `Gravità`; su una riga, con `<cosa blocca>` non vuoto |
| `Approfondimento` | testo libero, una riga | le parole di chi risponde alla lettera; solo con `Chi: umano` o `delega`, presente solo quando la risposta le porta |
| `Ancore` | path relativi alla project root, separati da `, ` | solo con `Uscita: ignora`, almeno uno, ognuno deve esistere |

**`Uscita` e `Chi` sono chiusi perché si contano.** `Skill` no: dice solo da quale report viene lo scenario, e una skill che adotti la sezione delle segnalazioni non deve richiedere una modifica del comando.

**`Chi` non ha default**, ed è ciò che separa i tre usi del file: gli scenari con `umano` sono il corpus su cui si misura un triage delegato, quelli con `agente` sono il campione delle decisioni che l'agente ha già preso da sé, quelli con `delega` le decisioni prese su un mandato dell'utente dall'orchestrator, dalla conversazione che guida un passo di `drive-task`, dalla session di un antenato (§La decisione su delega) o da una direttiva (§Le direttive).

**`Momento` distingue la decisione che ha avuto effetto da quella che non l'ha avuto.** Nel flusso — l'umano risponde al report nella stessa conversazione — «subito» e «task» sono operativi: l'agente esegue il primo e apre la task del secondo. A posteriori — una sessione aperta dopo, che rilegge i transcript — le stesse parole sono un esito: registrano che si sarebbe voluto farlo, e nessuno lo esegue. La data non basta a distinguerli, perché una risposta a posteriori sulla segnalazione di ieri porta la data di oggi. Il campo sta nel formato dal primo record: aggiunto dopo, lascerebbe su disco due generazioni di record che un parser legge in modo diverso.

**`Uscita` è il solo campo che si conta; le parole dell'umano si registrano, non si classificano.** «Fallo subito ma in un subagente» resta `subito`: il modo di esecuzione non ha un campo strutturato, perché aprirebbe un dominio che nessuno sa contare — e lo stesso vale per il progetto dove l'uscita si esegue e per ciò che ha prodotto. Quando l'umano li dice, entrano nell'`Approfondimento` alla lettera, con tutto il resto delle sue parole.

**`Approfondimento` porta solo parole di chi ha risposto**: l'umano, o chi decide su delega. Con `Chi: agente` è un rifiuto: lo scenario dell'agente si scrive prima di stampare la sezione, quando una risposta ancora non esiste.

**`Ancore` porta path relativi alla project root**, separati da `, ` e normalizzati da `lw_norm_ancora` in `lib.sh`: lo stesso file produce sempre la stessa stringa, e accoppiare due ignora sullo stesso path è un confronto fra stringhe. Sull'ignora le anchor sono obbligatorie perché sono la chiave che accoppia una segnalazione che torna allo scenario di prima, e un record scritto senza non si completa dopo. Su `subito` e `task` sono un rifiuto, perché nessuno le legge.

**`Sessione` e `Progetto` assenti su entrambi i canali sono un rifiuto**, non un valore di comodo: un «assente» scritto nel record renderebbe invisibile proprio l'ambiente che non porta la variabile.

## Nessun default

**Uno scenario è sempre una risposta vera.** La segnalazione che nessuno decide non produce nessun record, e il comando non ha un modo di scriverne uno «di default». Ne discende che il conteggio degli esiti umani non ha bisogno di un filtro che escluda i default: ogni record con `Chi: umano` è una decisione che un umano ha preso, e ogni record con `Chi: delega` una decisione presa su un mandato che un umano ha dato. Il recupero delle segnalazioni rimaste senza risposta è un'operazione a posteriori, e scrive `Momento: posteriori`.

L'ignora non è un default: è sempre una risposta dell'umano. È anche ciò che separa «vista, e non è niente» dalla segnalazione che nessuno ha letto — la non-risposta non scrive niente, e nel file degli scenari le due sarebbero indistinguibili.

## L'ignora e la ricorrenza

**ignora** — «non si fa, e se torna parla»: scrive solo lo scenario, con le anchor. Una segnalazione che torna arriva di nuovo all'umano e viene rivalutata.

**La ricorrenza è il falsificatore dell'ignora.** Un ignora sbagliato si smentisce da solo: la segnalazione torna nel report, e l'umano decide di nuovo.

## L'agente non ignora

Le uscite sbagliano a costi diversi: una task in più si cancella, un «subito» sbagliato si ripristina con un diff, un ignora dell'agente è una segnalazione non stampata, che nessuno vede. Quindi **l'agente non ignora**: il comando rifiuta un ignora con `Chi: agente` (exit 1) prima di scrivere qualunque cosa, e l'agente riporta tutto.

Le anchor valgono solo sull'ignora; passate con un'altra uscita sono un rifiuto, perché il record non ha un campo dove metterle e accettarle le perderebbe in silenzio.

## Lo scarto non esiste più

Il triage aveva una quarta uscita, **scarto**, che scriveva il perché in un registro su disco (`{docs_root}/scarti/`) e faceva tacere la segnalazione quando tornava: l'agente interrogava il registro prima di stampare il report. Il registro conteneva però decisioni, cioè record che stabilivano anche che cosa fare al posto di ciò che veniva scartato. Uno scarto motivato è un sottoinsieme di un ADR, e le decisioni appartengono alle figure agentiche, non a loom-works: il registro è stato eliminato, e con lui l'uscita.

- **`triage.sh scenario --uscita scarto` è un rifiuto** (exit 1), con un messaggio che lo dice, prima di ogni scrittura.
- **Una segnalazione già scartata può tornare**, e viene decisa come le altre: nessun record la fa tacere.
- **Gli scenari storici restano.** Il file degli scenari è append-only: i record scritti con `Uscita: scarto` restano su disco com'erano, col campo `Scarto` (o `ADR`, il suo nome di prima) che porta l'id di un record del registro eliminato. Nessuno script legge quel campo. `conta` li conta ancora come validi, nelle righe `scarto.<chi>`: togliere `scarto` dal vocabolario del filtro li farebbe passare per malformati.
- **La cartella `adr/` appartiene alle figure agentiche**: loom-works non la crea e non la legge.

## Immutabilità

**Il file degli scenari è append-only.** Il comando rifiuta un path che esiste già (exit 2).

Una decisione che ne ribalta un'altra — l'umano che risponde «task» dove l'agente aveva già marcato «subito» — è un record nuovo accanto al vecchio, senza un campo di rimando. I due si accoppiano per `Sessione` più riga 1, che è una citazione byte per byte: un campo di rimando sarebbe una seconda chiave per la stessa coppia, e le due divergerebbero al primo record scritto a mano. Tenere entrambi è il dato: la decisione dell'agente e quella dell'umano sulla stessa segnalazione sono ciò che si confronta per sapere quanto l'agente decide come l'umano.

## Il comando

Un solo script, `scripts/task/triage.sh`, con due sottocomandi. Il dettaglio d'uso e gli exit code stanno nel suo header; qui il contratto di forma.

```bash
triage.sh scenario --slug <slug> --uscita subito|task|ignora --chi umano|agente|delega \
                   --momento flusso|posteriori --skill <nome> \
                   [--delega <testo> [--directive <id> [--mechanical]]] \
                   [--progetto <id>] [--sessione <id>] \
                   [--gravita bassa|media|alta --semplicita bassa|media|alta \
                    --bloccante 'no'|'sì, per <cosa blocca>'] \
                   [--ancora <path>]... [--no-commit] <<'SCENARIO'
<la segnalazione alla lettera, su una riga>
<le parole di chi decide, l'approfondimento, su una riga>
SCENARIO

triage.sh conta [--dal <YYYY-MM-DD[ HH:MM]>] [--sessione <id>]
```

**`--ancora` va solo con `ignora`, e lì è obbligatoria.** Su `subito` e `task` il comando la rifiuta ed esce `1`: lo scenario di quelle due uscite non ha dove scriverla, perché il campo `Ancore` sta solo sull'ignora.

**La segnalazione arriva su stdin**, riga 1, e le righe dopo sono le parole di chi decide, cioè l'approfondimento. Una grammatica sola per le tre uscite, perché le parole di chi decide portano backtick e apostrofi quanto la segnalazione e vogliono lo stesso canale. Un heredoc col delimitatore fra apici è l'unico canale che porta un testo arbitrario intatto: fra virgolette doppie la shell eseguirebbe i backtick come comandi, fra apici singoli ogni apostrofo va spezzato a mano. `--segnalazione` e `--approfondimento` esistono per chi chiama da uno script; lo stesso campo passato sui due canali è un rifiuto.

**I tre valori della tabella passano tutti e tre o nessuno.** `--gravita`, `--semplicita` e `--bloccante` vengono dalla stessa riga della tabella, e uno o due soli sono un rifiuto (exit 1), come un valore fuori vocabolario: `si` senza accento, `sì` senza ciò che blocca, una maiuscola. Valgono con ogni uscita e con ogni autore. I nomi dei flag non hanno accenti perché si digitano; i nomi dei campi nel record li hanno, perché si leggono.

**Le parole della delega passano solo da `--delega`**, perché lo stdin porta già segnalazione e parole di chi decide. Per tenerle intatte chi chiama le legge prima in una variabile da un heredoc fra apici, nella stessa invocazione: `DELEGA="$(cat <<'DELEGA'` … `DELEGA` `)"`, poi `--delega "$DELEGA"`. Una variabile fra virgolette doppie non riesegue il suo contenuto: backtick e `$` restano testo.

**`--mechanical` lo passa solo il comando di valutazione** (§Le direttive): dice che ha deciso un comando e che nessuno ha risposto. Il flag rifiuta l'approfondimento, e richiede `--directive`, i tre valori della tabella e `--momento flusso`. Nel record non lascia un campo.

**`scenario` committa da sé** il proprio file, con pathspec e senza push. Chi batcha — la skill che scrive più scenari dopo un report — passa `--no-commit` e committa i path che il comando stampa.

**`conta` stampa una tabella a tab**, una riga per chiave: il totale, `umano`, `agente` e `delega`, le dodici coppie `<uscita>.<chi>` — le tre `scarto.<chi>` contano gli scenari storici (§Lo scarto non esiste più) —, i due momenti, gli scenari dell'umano con l'approfondimento (`approfondimento`) e quelli su delega (`approfondimento.delega`), gli scenari decisi con una direttiva (`directive`), i record malformati, la data del primo e dell'ultimo record. Con `--dal` aggiunge la colonna dei soli record da quella data in poi. Le righe `scarto.agente` e `ignora.agente` valgono 0 per costruzione. I tre valori della tabella non hanno righe: li legge chi decide un'uscita, non chi conta. La riga `approfondimento` conta le sole parole dell'umano; gli scenari storici dello scarto non ci entrano, perché le loro parole stavano nel record dello scarto. L'autore `delega` ha righe sue e non entra in nessuna riga dell'umano o dell'agente: chi legge una cella per nome la trova col significato di sempre.

**Il filtro di validità tiene il vocabolario dei campi chiusi**: un record con un valore fuori dominio conta in `malformati` e in nessun'altra riga. Lo stesso vale per un record `delega` senza il campo `Delega`, per un campo `Delega` o `Directive` su un altro autore, per un `Directive` che non ha la forma di un id, per un `Approfondimento` con `Chi: agente`, e per un record coi tre valori della tabella fuori vocabolario o presenti solo in parte — la regola con cui lo scenario si scrive. Ne discende che ogni record cade in una riga: o conta in `scenari` con ogni suo campo, o conta in `malformati`.

## L'uscita eseguita in un altro progetto

Una segnalazione decisa nel report di un progetto può riguardarne un altro: «task» va aperta nella lista task dell'altro progetto, «subito» si esegue nel suo repo. **Il destinatario lo porta la segnalazione**, che nomina di norma il progetto o i file che riguarda: «subito» e «task» agiscono lì, senza una conferma prima del lancio. Quando l'umano nomina un progetto nelle sue parole vince quello; quando nessuno ne nomina uno resta il progetto della sessione. Lo scenario si scrive nel progetto della sessione — `Progetto` è quello del report, non quello dell'esecuzione — e il destinatario sta nella riga 1 o nell'approfondimento.

**Esegue una sessione figlia nella cartella del destinatario, non la sessione del report.** `claude -p --permission-mode auto` lanciato con cwd nel progetto destinazione ne carica `CLAUDE.md`, settings, skill e regole di commit: scrive il progetto che possiede il confine, col proprio contesto, e un progetto che tiene gli altri in sola lettura (un deny `Edit` sui fratelli) resta rispettato invece di essere aggirato da Bash. Il rischio è accettabile perché l'azione tipica è aprire una task, che si cancella con un clic. Due condizioni:

- **Le variabili della conversazione chiamante non attraversano il confine.** Il figlio eredita l'ambiente intero del chiamante, e con lui le variabili con cui la conversazione chiamante descrive sé stessa. Il lancio passa quindi per `triage-altrove.sh lancia`, che ne toglie diciannove per nome prima di lanciare il figlio: la stessa lista che il deck toglie ai `claude` che lancia. Quattro spostano il figlio: `LOOM_TASK` — gli id delle task valgono dentro un progetto, e il figlio risolverebbe una task che lì non esiste, o un'altra; `PROJECT_ROOT` — la ricerca della root le dà precedenza sulla cwd, e il figlio scriverebbe nel progetto del chiamante; `PTYXIS_PROFILE` — è la chiave con cui gli hook di stato annunciano a compass, e una sessione `claude -p` esegue gli hook come una interattiva: il figlio porterebbe a `done` il badge del progetto chiamante mentre il chiamante lavora ancora; `LOOM_ORCHESTRATOR` — l'hook `SessionStart` stamperebbe al figlio la riga dell'organigramma di un orchestrator che non lo riguarda. Le altre quindici — id, pid, effort, entrypoint, canale dei messaggi, Remote Control e inspector della conversazione chiamante — si tolgono per nome, senza un effetto misurato su un `claude -p`; `CLAUDE_EFFORT` non sposta l'effort del figlio, che chiede all'API l'`effortLevel` dei settings dell'utente: descrivono un'altra conversazione, e il figlio non ha motivo di portarle. Il confronto coi nomi ignora le maiuscole, perché su Windows l'ambiente non le distingue.
- **Il ritorno del figlio è self-report, e il chiamante lo riverifica su disco.** Il figlio dichiara cosa ha fatto in prosa, con un hash corto dentro; il gate non parte da lì, ma dall'intervallo fra due `HEAD` del destinatario.

**Il gate legge l'intervallo, e il dichiarato lo restringe.** `HEAD` si fotografa prima del lancio; dopo, un commit atteso vuole almeno un commit nuovo, una task attesa vuole un commit che aggiunge un task file `T<N>-*.md` sotto la docs-root del destinatario e la riga di quell'id in `tasks.md` — l'id si ricava dal file aggiunto, non dal racconto. Una chiave presa solo dal racconto dipenderebbe da come si legge la prosa, e sarebbe verde anche su un commit vecchio citato da un figlio che non ha fatto niente. Se il figlio dichiara un hash, quell'hash deve stare nell'intervallo, e il gate guarda solo lui: è ciò che restringe il caso debole, una sessione parallela che committa nel destinatario nel frattempo. Per la stessa ragione due figli sullo stesso destinatario girano in sequenza — condividono l'intervallo e il contatore degli id delle task —, su destinatari diversi in parallelo. Sul rosso nessun secondo lancio: l'agente riporta all'umano il motivo e il path dell'output del figlio.

**Ciò che si attende è il prodotto, non l'uscita.** «subito» attende un commit; «task» aperta con `create-task` attende una task; «task» che nelle parole dell'umano aggiunge un DLV a una task esistente attende un commit. Un destinatario senza lista task non ha dove aprire una task: lì «task» non parte, e l'agente lo dice; «subito» parte su qualunque repo git.

**Dal nome alla cartella, sul registry dei progetti.** L'umano e le segnalazioni nominano un progetto ora per `id`, ora per nome della cartella, e i due non coincidono sempre (`shop-legacy` sta in `shop-v2_legacy`): la risoluzione prova prima l'`id`, poi il nome della cartella. Un risultato solo è la cartella; nessuno o più d'uno, e l'agente chiede all'umano e non lancia. Il registry è stato della macchina, e lo legge solo lo script: le skill non lo nominano.

Lo script è `scripts/task/triage-altrove.sh`, con quattro sottocomandi — `risolvi <nome>`, `prima --dest <dir> --atteso commit|task`, `lancia --dest <dir> --prompt <file> --out <file>`, `verifica --dest <dir> --prima <sha> --atteso commit|task [--hash <sha>]...` —; exit `0` verde, `2` verdetto (non si lancia, o rosso), `1` errore d'uso. `lancia` esce con l'exit code del figlio, e con `1` o `2` quando il figlio non parte. Le due skill ne fissano l'ordine: `risolvi`, `prima`, il prompt in un file fuori dai due repo, `lancia`, `verifica`.

## Il file degli scenari non entra nel sistema doc

Nessuno script del sistema doc percorre `triage/`: `build-index.sh` indicizza `reference/` e la cartella inbox, e nessuno misura la docs-root intera. Il file degli scenari non ha quindi bisogno di un'esclusione.
