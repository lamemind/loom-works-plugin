# Il file degli scenari di triage — formato del record e sede

Il contratto vale per chi **scrive e conta** gli scenari di triage e descrive la sezione del report da cui gli scenari nascono e la sua tabella delle segnalazioni, la sede su disco, i campi di un record, comprese le parole dell'umano, la decisione presa su delega dell'utente, l'uscita ignora e la ricorrenza, l'assenza di qualunque default, gli scenari storici dello scarto e l'uscita eseguita in un altro progetto.

Uno **scenario** è la decisione presa su una segnalazione del report di fine skill e contiene la segnalazione citata alla lettera, l'uscita scelta fra `subito` · `task` · `ignora` e chi l'ha scelta. Il file degli scenari si trova **fuori dal sistema documentale**: un record porta una data, una citazione alla lettera e il nome di chi ha deciso, e nessuno di questi tratti trova posto in una doc as-is. Il contenuto del file è stato di task, e nessun attore del sistema doc lo legge, lo misura o lo instrada.

## Il report e la risposta

Il report finale di `run-task`, di `checkpoint-task` e di `checkpoint-perimeter` termina con la sezione **`🚦 Segnalazioni`**, che compare anche quando è vuota. Senza segnalazioni la sezione si riduce alla riga `**🚦 Segnalazioni** — nessuna`, così l'assenza viene dichiarata e non presunta; quando le direttive dell'utente hanno deciso tutte le segnalazioni, il titolo è `**🚦 Segnalazioni** — tutte decise` (§Le direttive). Ogni segnalazione occupa una riga `**S{N}** — <segnalazione>`, numerata a partire da 1 all'interno del singolo report, e la riga successiva riporta le tre uscite. Lo scenario cita nella riga 1 il testo che segue `— `. In ognuno dei tre report le righe `**S{N}** — ` seguono una riga di sintesi e una tabella con il peso di ogni segnalazione (§La tabella delle segnalazioni).

Ogni correzione che l'agente ha applicato di sua iniziativa compare **dentro** la sezione, con «subito» già marcato e `Chi: agente`, e mai in un inciso del report: è una decisione già presa, e l'umano può ribaltarla solo se la vede fra le segnalazioni. L'agente scrive lo scenario della correzione prima di stampare la sezione. L'agente non sceglie l'uscita ignora: riporta con le tre uscite anche una segnalazione che ritiene irrilevante.

**L'umano risponde in prosa libera, e nessuno strumento controlla la risposta.** Non vengono poste domande a scelta né proposte griglie: in un terminale una forma imposta costa più di quanto rende, e la prosa è l'unica forma che si può dettare anche a voce. L'agente della stessa conversazione legge la risposta, riconosce la segnalazione da `S1`, `s1`, `1` o «la prima» e scrive uno scenario per ogni segnalazione decisa. La regola operativa si trova nel body delle due skill e non in un contratto iniettato, perché il body è già nel transcript quando arriva la risposta, e una sessione senza la skill non contiene nessuna sezione a cui rispondere. `checkpoint-perimeter` contiene una forma breve della regola e apre questo documento prima di scrivere il primo scenario. Quando la risposta arriva in un'altra sessione o dopo un `/clear`, nessuno la registra più.

Nel flusso le tre uscite si comportano così:

- **subito** — operativo: l'agente scrive lo scenario ed esegue.
- **task** — operativo: l'agente scrive lo scenario ed esegue senza chiedere ciò che le parole dell'umano indicano; quando le parole non indicano altro, l'agente apre la task con `create-task` in modalità YOLO. La parola «task» costituisce già la richiesta: una decisione registrata senza la task conseguente lascia il lavoro senza una sede.
- **ignora** — richiede l'anchor. L'agente scrive solo lo scenario: se la segnalazione si ripresenta, l'agente la riporta di nuovo.

**Un'uscita comprende forme diverse, e le parole dell'umano indicano quale.** «task» indica una task nuova nel progetto, una task in un altro progetto, un DLV aggiunto a una task esistente, oppure l'umano che si occupa del lavoro da sé; «subito» può richiedere un subagent. L'agente esegue la forma che le parole indicano: con «task» e «aggiungi un DLV alla task corrente» aggiunge il DLV e non apre nessuna task, con «ci penso io» non esegue niente. L'agente registra le parole alla lettera nel campo `Approfondimento` dello scenario (§Struttura di un record), perché senza di esse due scenari `task` della stessa sessione restano indistinguibili e il criterio con cui l'umano ha scelto rimane solo nel transcript. Le parole sono il dato che serve alla retroazione sul triage, e l'umano lo dichiara da sé, prima di qualunque punteggio dell'agente, e quindi senza ancoraggio.

**L'approfondimento di una segnalazione contiene, alla lettera, tutto ciò che l'umano dice sulla segnalazione**, compresa la parola d'uscita: l'uscita compare spesso dentro la frase («è a metà tra subito e task… quindi task»), e toglierla significherebbe riscrivere la frase. Restano esclusi solo l'identificatore (`S1`, «la prima») e la punteggiatura che separa la segnalazione dalle vicine. L'approfondimento è obbligatorio quando la risposta lo contiene; un'uscita, una conferma o un rifiuto senza altre parole («subito», «ok», «no») non producono nessun approfondimento. Una frase che riguarda più segnalazioni viene copiata nello scenario di ognuna, perché ogni scenario viene letto da solo; i frammenti non contigui che riguardano la stessa segnalazione vengono uniti nell'ordine in cui compaiono, e ` […] ` marca ogni salto. Anche sull'uscita ignora («S5 ignora: già gestito in S4») le parole dell'umano costituiscono un approfondimento, come sulle altre uscite.

**Ogni rifiuto viene letto come ignora.** «S2 no», «lascia perdere», «non vale la pena», un rifiuto motivato («S2 no, capita una volta l'anno») e la parola «scarto» usata per abitudine valgono come ignora, e l'agente scrive lo scenario senza chiedere niente: le parole dell'umano, compreso il motivo, formano l'approfondimento. Nel triage non esiste un'uscita che sopprima una segnalazione quando si ripresenta (§Lo scarto non esiste più).

Una conferma conta quanto un ribaltamento: un «ok» sulla segnalazione marcata dall'agente produce uno scenario `subito` dell'umano accanto a quello dell'agente, e i due record forniscono il dato con cui si misura quanto l'agente decide come l'umano.

**Il modello della riga nel body delle skill riporta `S{N}`, mai un numero.** Il body di una skill viene inserito nel transcript a ogni invocazione, e chi conta gli id con `grep` sui transcript conterebbe un id in grassetto con un numero vero come una segnalazione stampata. Il titolo, invece, compare per forza anche nel body e nei tool call che lo scrivono: chi cerca il titolo in un transcript filtra i blocchi di testo dell'assistente.

## La tabella delle segnalazioni

Quando il report di `run-task`, di `checkpoint-task` o di `checkpoint-perimeter` contiene almeno una segnalazione, la sezione riporta, fra il titolo e le righe `**S{N}** — `, una riga di sintesi e una tabella con una riga per ogni segnalazione, nell'ordine delle `S{N}`, comprese le segnalazioni che l'agente ha corretto di sua iniziativa:

```markdown
**🚦 Segnalazioni**

Blocca S2, per il DLV 7; non bloccano S1 e S3; la più grave è S3.

| Segnalazione | Gravità | Semplicità del rimedio | Bloccante |
| --- | --- | --- | --- |
| S1 riapertura di un prodotto chiuso | media | alta | no |
| S2 buchi di formato | bassa | alta | sì, per il DLV 7 |
| S3 token in chiaro | alta | alta | no |
```

Senza segnalazioni la sezione si riduce alla riga `**🚦 Segnalazioni** — nessuna` e non contiene la tabella.

**I vocabolari sono chiusi perché l'umano decide con regole che valgono per più righe.** Davanti a più segnalazioni l'umano decide spesso in un turno solo, con una regola generale — «le semplici da chiudere subito», «i bloccanti come ritieni opportuno» —, e una regola di questo tipo può essere applicata riga per riga solo se ogni colonna ammette pochi valori fissi. Per la stessa ragione ogni cella contiene un solo valore.

**La prima cella contiene l'id senza grassetto e la segnalazione riassunta in poche parole.** Il testo intero compare nella riga `**S{N}** — ` sottostante, che lo scenario cita byte per byte. Chi conta le segnalazioni stampate su un transcript conta gli id in grassetto: con un id in grassetto anche nella tabella, ogni segnalazione verrebbe contata due volte.

**La riga di sintesi** elenca le segnalazioni bloccanti con ciò che bloccano, afferma che le altre non bloccano e indica la più grave, o le più gravi a parità di gravità. In assenza di bloccanti la riga riporta «Nessuna blocca» e indica la più grave.

La tabella riporta le definizioni operative, un valore per riga:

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

**Le definizioni coincidono con quelle di `triage/directives-contract.md` di factory, §I field della segnalazione**, perché il trigger di una direttiva legge gli stessi valori: `severity` corrisponde alla Gravità, `simplicity` alla Semplicità del rimedio e `blocking` al Bloccante. Questa copia e quella nel body delle tre skill esistono perché loom-works, in esecuzione, non apre file di factory. Il banco `plugin-tests/triage` del cappello confronta tutte le copie, parola per parola.

**I valori sono il self-report dell'agente che ha prodotto la segnalazione.** L'agente che scrive il report assegna i valori, e nessun altro attore li verifica: i valori orientano l'umano che decide l'uscita, e il trigger di una direttiva li legge così come sono (§Le direttive). Quando l'umano contesta un valore, il valore resta invariato nella tabella e nello scenario: la correzione dell'umano è contenuta nelle sue parole, e quindi nell'`Approfondimento`. Il confronto fra i valori dell'agente e le parole dell'umano misura quanto l'agente pesa le segnalazioni come l'umano, e riscrivere un valore dopo la risposta cancellerebbe proprio quella misura.

**La tabella segue le segnalazioni.** Quando `drive-task` o l'orchestrator di un perimetro orchestrabile riportano nella propria chat le segnalazioni di un report, copiano la riga di sintesi e la tabella così come il report le stampa, prima delle `S{N}` e delle risposte proposte: chi decide in quella chat, cioè l'utente o la conversazione che ha la delega, legge gli stessi valori del report.

**In ogni scenario vengono copiati i tre valori dalla riga della sua segnalazione** (§Struttura di un record), sia nello scenario che l'agente scrive prima di stampare la sezione, sia negli scenari scritti dopo la risposta, dall'umano o su delega. Uno scenario scritto a posteriori a partire da un report senza tabella non contiene i tre campi.

## La decisione su delega

Tre conversazioni rispondono al posto dell'utente alle segnalazioni del report di un'altra sessione. L'orchestrator di un perimetro orchestrabile (`orchestrate-perimeter`) e la conversazione che guida un passo di `drive-task` rispondono quando l'utente ha delegato loro la risposta nella loro chat. La session di un antenato della task risponde in forza di una delega permanente, cioè di una direttiva che l'utente ha scritto nella sede delle direttive (`escalation-format.md`). La risposta viene inviata alla sessione del report come messaggio, con la firma nella prima riga e, nella riga successiva, le parole con cui l'utente ha dato la delega, riportate alla lettera. Le firme sono tre, una per mittente:

- «decise dall'orchestrator di T<id del perimetro orchestrabile> su delega dell'utente»;
- «decise dalla conversazione <sessionId corto> che guida il passo, su delega dell'utente»;
- «decise dalla session di <id del progetto>·T<antenato> su delega permanente dell'utente, direttiva <id della direttiva>».

La sessione riconosce la firma, scrive ogni scenario con `--chi delega` e passa quelle parole in `--delega`. Le tre firme seguono le stesse regole e hanno lo stesso autore, `delega`: l'autore indica che l'utente ha affidato la decisione, e non quale conversazione l'ha presa.

**Un terzo autore, perché `Chi` separa raccolte che vengono contate.** Gli scenari `umano` formano il corpus su cui viene misurato un triage delegato, e gli scenari `agente` formano il campione delle decisioni che l'agente prende da sé. Una decisione presa su delega non appartiene a nessuna delle due raccolte: l'umano non ha letto la segnalazione, e l'agente non ha deciso di sua iniziativa ma su un mandato esplicito. Se fosse scritta come `umano`, la decisione gonfierebbe il corpus con risposte che l'umano non ha dato; se fosse scritta come `agente`, farebbe passare per autonome decisioni che l'umano ha affidato.

**Sotto delega valgono le regole dell'umano, uscita per uscita.** Le uscite sono tre, e l'ignora richiede le anchor. Le parole di chi decide su delega costituiscono l'approfondimento. Il contratto asimmetrico resta legato a `Chi: agente`: è l'agente che decide da sé a non ignorare, perché nessuno gli ha affidato quella decisione.

**La firma di un antenato viene verificata nella sede prima della scrittura.** Il messaggio di un'altra sessione non è un'approvazione dell'utente: la sessione del report cerca la direttiva con `escalate.sh parent <TaskID>`, controlla che sia attiva e radicata nell'antenato che firma, e legge le parole della delega dal record. Lo scenario riporta anche l'id della direttiva nel campo `Directive`, e in base all'id vengono contate le decisioni prese con ciascuna direttiva. Se la direttiva non esiste più, la sessione non scrive alcuno scenario e le segnalazioni restano in carico all'utente. Una segnalazione che l'utente ha già deciso resta una decisione dell'utente, e la decisione dell'antenato non viene né registrata né eseguita (`directives-contract.md` di factory, §La visibilità delle decision).

**Le parole della delega sono obbligatorie.** Le parole di una delega data in chat vengono trasmesse solo nel messaggio. Le parole riconducono la decisione all'umano che l'ha affidata, e un record scritto senza le parole non può essere completato in seguito: `--chi delega` senza `--delega` viene rifiutato. Le parole non vengono passate in una variabile d'ambiente, perché la delega viene data e revocata nella chat di chi decide quando le sessioni sono già state avviate, mentre una variabile viene fissata all'avvio del processo. Una sessione che riceve la firma senza le parole non scrive alcuno scenario e chiede le parole nel testo finale: non ripiega né su `umano` né su `agente`.

## Le direttive

**Una direttiva è una delega che l'utente scrive in anticipo, fuori da ogni conversazione: la direttiva indica una classe di segnalazioni e l'uscita che spetta a quella classe, e resta valida fino alla revoca.** Il record, la sede, la valutazione, la firma e il percorso di una segnalazione sono definiti in factory, in `triage/directives-contract.md`, e questo documento descrive la parte di loom-works. Durante l'esecuzione loom-works legge da factory solo i record della sede. Una direttiva `judgment` viene applicata dalla session di un antenato (`escalation-format.md`). Una direttiva `mechanical` viene applicata da un comando prima che il report venga stampato, e il resto della sezione riguarda questo caso.

`scripts/task/evaluate-signals.sh <TaskID> --skill <nome>` legge da stdin le segnalazioni del report e stampa un outcome per ciascuna. `run-task`, `checkpoint-task` e `checkpoint-perimeter` chiamano il comando una volta per report, prima di comporre la sezione. La forma della dichiarazione e le righe stampate sono descritte all'inizio di `scripts/orchestrator/signal_evaluation.py`.

**L'agente dichiara i valori, e il comando applica le direttive** (`directives-contract.md` §La dichiarazione dei field). L'agente dichiara `severity`, `simplicity` e `blocking`, cioè i tre valori della tabella, i path coinvolti dalla segnalazione e `reserved`, che vale `sì` quando la decisione spetta all'utente, perché il rimedio richiede un atto dell'utente oppure perché le parole con cui l'utente ha avviato il lavoro regolano già quella segnalazione. Le parole dell'utente valgono come deroga alla direttiva che contraddicono, solo per quel lavoro; le parole di una session che guida il lavoro non valgono come deroga, a meno che non citino quelle dell'utente. L'agente non riceve il testo delle direttive: l'output del comando indica ogni direttiva con il solo id. Un agente che conosce la regola può dichiarare il valore che produce l'uscita voluta, e il valore non misura più la segnalazione.

| Outcome | La segnalazione |
|---|---|
| `decide <uscita> <id>` | è decisa: la session del report esegue l'uscita |
| `uncovered` · `conflict <id>, <id>…` | resta aperta e viene sottoposta all'antenato e poi all'utente |
| `interpella <id>` · `reserved` | resta aperta e viene sottoposta all'utente senza passare dall'antenato |

La precedenza fra le direttive è definita in `directives-contract.md` §La valutazione. Le direttive vengono applicate anche in un passo guidato da un orchestrator o da `drive-task`, prima che intervenga chi guida: chi guida risponde alle segnalazioni `uncovered` e `conflict`, e lascia all'utente le `interpella` e le `reserved` anche quando ha una delega.

**Lo scenario di una segnalazione decisa viene scritto dal comando** (`directives-contract.md` §La firma), con `Chi: delega`, le parole della direttiva in `Delega`, l'id della direttiva in `Directive` e i tre valori che il trigger ha letto. L'agente esegue il commit dello scenario senza aprirlo, perché lo scenario contiene le parole della direttiva: in un passo guidato il run e il checkpoint sono la stessa conversazione, e le parole lette dopo il primo report influenzerebbero i valori del secondo. Lo scenario non contiene un `Approfondimento`, perché nessuno ha risposto. Quando `triage.sh` rifiuta lo scenario, per esempio per un path dell'ignora che non esiste, la direttiva non viene applicata, la segnalazione risulta `uncovered` e il motivo viene stampato nel report.

**La session del report esegue le uscite prima di stampare il report** (`directives-contract.md` §L'esecuzione dell'uscita), perché lo script del flusso e la coda di ciò che aspetta l'utente leggono solo l'ultimo messaggio del turno. `subito` viene eseguito come un «subito» dell'utente, `task` crea sempre una task nuova e non aggiunge mai un DLV a una task esistente, e `ignora` non richiede altre operazioni. Quando la session non riesce a eseguire un'uscita, la segnalazione torna fra quelle aperte con il motivo, e lo scenario della direttiva resta, perché uno scenario non viene mai riscritto. Una segnalazione generata da un rimedio resta aperta senza essere valutata, perché le direttive vengono applicate una volta per report.

**Le segnalazioni decise restano visibili nel report** (`directives-contract.md` §La visibilità delle decision), in un blocco posto fra la tabella e le segnalazioni aperte:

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
- **Prima delle aperte, e non in fondo**: la coda di ciò che aspetta l'utente attribuisce un `☑` alla segnalazione che lo precede, e un `☑` posto dopo l'ultima segnalazione aperta farebbe uscire il report dalla coda.
- **Ogni segnalazione aperta riporta il motivo** per cui nessuna direttiva l'ha decisa, e la sezione si chiude con il default, cioè con nessuna uscita registrata (`directives-contract.md` §L'umano). Le due righe vengono stampate dal comando, e mancano quando la sede non è dichiarata o non è leggibile. Il report non raccomanda un'uscita: una raccomandazione viene formulata solo dalla session di un antenato.
- **Con tutte le segnalazioni decise** il titolo della sezione è `**🚦 Segnalazioni** — tutte decise`, che lo script del flusso e `drive-task` interpretano come `nessuna`: il lavoro prosegue, perché nessuno deve rispondere.
- **Una risposta dell'utente su una segnalazione decisa** è uno scenario nuovo con `Chi: umano`, accanto a quello della direttiva.

## La sede

La sede è `{docs_root}/triage/`, cartella sorella di `tasks/`, e contiene un file per record, senza sottocartelle e senza indice.

La sede si trova sotto la docs-root perché ogni progetto ha la propria docs-root: un progetto che tiene la documentazione in `runtime/` ha gli scenari in `runtime/triage/`. Chi risolve il path non lo scrive in modo fisso nel codice, ma lo ottiene da `lw_docs_root`.

**Un file per record, mai un file unico.** Chi scrive uno scenario è per costruzione una sessione detached, avviata dal deck con `LOOM_TASK` o con la task nominata come argomento, e in modalità detached più sessioni eseguono il commit nello stesso worktree: un file unico entrerebbe per intero nel commit della prima sessione che lo modifica, compresi i record delle altre sessioni. Le misure restano comandi, perché vengono calcolate da `triage.sh conta`.

**Il nome del file è l'id del record**: `YYYY-MM-DD-HHMM-<slug>.md`. Lo slug viene scelto da chi scrive il record.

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

- **La riga 1 è la segnalazione alla lettera**, copiata byte per byte da come il report la stampa dopo `**S{N}** — `: backtick, virgolette e spazi restano com'erano. La riga 1 è la chiave che accoppia al suo scenario una segnalazione ritrovata in un transcript. Per questo il record è in markdown e non in JSON: un escaper fra il testo stampato e il file trasformerebbe la citazione in un'altra stringa.
- **L'header è composto da campi**, nell'ordine canonico della tabella qui sotto. `Delega` compare solo con `Chi: delega`, `Directive` solo quando la delega è una direttiva, `Gravità`, `Semplicità del rimedio` e `Bloccante` solo quando lo scenario copia la riga della tabella delle segnalazioni, `Approfondimento` solo quando chi risponde ha detto qualcosa oltre l'uscita, e `Ancore` solo sull'ignora, sempre come ultimo campo.
- **Nessun corpo.** Le parole di chi risponde, motivo compreso, vengono scritte nel campo `Approfondimento`; quando chi risponde non dice niente oltre l'uscita, non c'è niente da scrivere.
- **Le parole dell'umano, di chi decide su delega e della delega vengono scritte in un campo dell'header, su una riga, e mai in un corpo.** Gli script che leggono il record — l'awk di `conta` e i `grep` delle misure — cercano le righe `- **Campo**:` in tutto il file, non solo nell'header: in un corpo libero una riga che iniziasse come un campo verrebbe letta come un campo, mentre un valore scritto dopo l'etichetta sulla stessa riga non può esserlo. Il comando rifiuta un a-capo nel valore, come fa per la segnalazione: le parole dette su più righe vanno unite con uno spazio prima di passarle.

Lo scenario di un ignora termina con le anchor:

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

Quando la risposta contiene parole di chi risponde, queste vengono scritte nel campo `Approfondimento`, dopo `Data`:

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

Quando lo scenario copia i tre valori della tabella delle segnalazioni, i valori compaiono dopo `Data` e prima di `Approfondimento`:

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

Uno scenario deciso su delega riporta le parole della delega nel campo `Delega`, subito dopo `Chi`, e le parole di chi ha deciso nel campo `Approfondimento`:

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

Uno scenario deciso con una direttiva riporta in `Delega` le parole della direttiva e, subito dopo, l'id della direttiva in `Directive`. Lo scenario dell'esempio è stato deciso dalla session di un antenato; uno scenario deciso dal comando di valutazione (§Le direttive) riporta sempre i tre valori della tabella e mai un `Approfondimento`:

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
| `Uscita` | `subito` \| `task` \| `ignora` | vocabolario chiuso; il comando rifiuta `scarto`, che è valido solo negli scenari storici (§Lo scarto non esiste più) |
| `Chi` | `umano` \| `agente` \| `delega` | obbligatorio, **senza default**; il comando rifiuta l'ignora con `agente` |
| `Delega` | testo libero, una riga | le parole con cui l'utente ha dato la delega, alla lettera; obbligatorio con `Chi: delega`, rifiutato con gli altri autori |
| `Directive` | `YYYY-MM-DD-HHMM-<slug>` | l'id della direttiva su cui si fonda la decisione; ammesso solo con `Chi: delega` e presente solo quando a decidere è una direttiva, applicata dalla session di un antenato o dal comando di valutazione |
| `Momento` | `flusso` \| `posteriori` | obbligatorio, **senza default** |
| `Skill` | `[a-z0-9-]+` | token libero: il nome della skill del report |
| `Progetto` | `[A-Za-z0-9._-]+` | l'`id` di `.claude/loom-works.json`, sostituibile con `--progetto` |
| `Sessione` | `[A-Za-z0-9._:-]+` | `CLAUDE_CODE_SESSION_ID`, sostituibile con `--sessione` |
| `Data` | `YYYY-MM-DD HH:MM` | scritto dal comando |
| `Gravità` | `bassa` \| `media` \| `alta` | il valore della riga della tabella delle segnalazioni, self-report dell'agente; il record contiene tutti e tre i valori della tabella o nessuno |
| `Semplicità del rimedio` | `bassa` \| `media` \| `alta` | come `Gravità` |
| `Bloccante` | `no` \| `sì, per <cosa blocca>` | come `Gravità`; su una riga, con `<cosa blocca>` non vuoto |
| `Approfondimento` | testo libero, una riga | le parole di chi risponde, alla lettera; ammesso solo con `Chi: umano` o `delega` e presente solo quando la risposta le contiene |
| `Ancore` | path relativi alla project root, separati da `, ` | solo con `Uscita: ignora`, almeno uno, e ognuno deve esistere |

**`Uscita` e `Chi` sono chiusi perché vengono contati.** `Skill` invece non è chiuso: indica solo il report da cui proviene lo scenario, e una skill che adotta la sezione delle segnalazioni non deve richiedere una modifica del comando.

**`Chi` non ha default**, e il suo valore separa i tre usi del file: gli scenari con `umano` formano il corpus su cui viene misurato un triage delegato, quelli con `agente` il campione delle decisioni che l'agente ha già preso da sé, e quelli con `delega` le decisioni che l'orchestrator, la conversazione che guida un passo di `drive-task`, la session di un antenato (§La decisione su delega) o una direttiva (§Le direttive) hanno preso su un mandato dell'utente.

**`Momento` distingue la decisione che ha avuto effetto da quella che non l'ha avuto.** Nel flusso — l'umano risponde al report nella stessa conversazione — «subito» e «task» sono operativi: l'agente esegue il primo e apre la task del secondo. A posteriori — in una sessione aperta dopo, che rilegge i transcript — le stesse parole sono un esito: registrano che si sarebbe voluto farlo, e nessuno lo esegue. La data non basta a distinguere i due casi, perché una risposta a posteriori sulla segnalazione di ieri porta la data di oggi. Il campo fa parte del formato fin dal primo record: se venisse aggiunto dopo, lascerebbe su disco due generazioni di record che un parser legge in modo diverso.

**`Uscita` è il solo campo che viene contato; le parole dell'umano vengono registrate, non classificate.** «Fallo subito ma in un subagente» resta `subito`: il modo di esecuzione non ha un campo strutturato, perché un campo simile aprirebbe un dominio che nessuno sa contare, e lo stesso vale per il progetto in cui l'uscita viene eseguita e per ciò che l'uscita ha prodotto. Quando l'umano nomina queste informazioni, vengono scritte alla lettera nel campo `Approfondimento`, insieme al resto delle sue parole.

**`Approfondimento` contiene solo parole di chi ha risposto**: l'umano o chi decide su delega. Con `Chi: agente` il comando rifiuta il campo: l'agente scrive il proprio scenario prima di stampare la sezione, quando una risposta non esiste ancora.

**`Ancore` contiene path relativi alla project root**, separati da `, ` e normalizzati da `lw_norm_ancora` in `lib.sh`: lo stesso file produce sempre la stessa stringa, e l'accoppiamento di due ignora sullo stesso path si riduce a un confronto fra stringhe. Sull'ignora le anchor sono obbligatorie perché sono la chiave che accoppia allo scenario precedente una segnalazione che torna, e un record scritto senza anchor non può essere completato dopo. Su `subito` e `task` il comando le rifiuta, perché nessuno le legge.

**Il comando rifiuta la scrittura quando `Sessione` e `Progetto` mancano su entrambi i canali**, e non scrive un valore di comodo: un «assente» scritto nel record renderebbe invisibile proprio l'ambiente che non fornisce la variabile.

## Nessun default

**Uno scenario è sempre una risposta vera.** Una segnalazione su cui nessuno decide non produce alcun record, e il comando non ha modo di scriverne uno «di default». Di conseguenza il conteggio degli esiti umani non richiede un filtro che escluda i default: ogni record con `Chi: umano` è una decisione che un umano ha preso, e ogni record con `Chi: delega` è una decisione presa su un mandato che un umano ha dato. Il recupero delle segnalazioni rimaste senza risposta è un'operazione a posteriori, e i record che produce riportano `Momento: posteriori`.

L'ignora non è un default: è sempre una risposta dell'umano. L'ignora distingue inoltre il caso «vista, e non è niente» dalla segnalazione che nessuno ha letto: quando manca la risposta non viene scritto niente, e nel file degli scenari i due casi sarebbero indistinguibili.

## L'ignora e la ricorrenza

**ignora** — «non si fa, e se torna parla»: il comando scrive solo lo scenario, con le anchor. Una segnalazione che torna viene sottoposta di nuovo all'umano e rivalutata.

**La ricorrenza è il falsificatore dell'ignora.** Un ignora sbagliato si smentisce da solo: la segnalazione torna nel report, e l'umano decide di nuovo.

## L'agente non ignora

Un'uscita sbagliata ha un costo diverso a seconda dell'uscita: una task in più viene cancellata, un «subito» sbagliato viene annullato con un diff, e un ignora dell'agente è una segnalazione non stampata, che nessuno vede. Per questo **l'agente non ignora**: il comando rifiuta un ignora con `Chi: agente` (exit 1) prima di scrivere qualunque cosa, e l'agente riporta tutto.

Le anchor sono ammesse solo sull'ignora; il comando le rifiuta quando vengono passate con un'altra uscita, perché il record non ha un campo in cui scriverle e, se le accettasse, le perderebbe in silenzio.

## Lo scarto non esiste più

Il triage aveva una quarta uscita, **scarto**, con cui veniva scritto il motivo in un registro su disco (`{docs_root}/scarti/`) e veniva soppressa la segnalazione quando tornava: l'agente consultava il registro prima di stampare il report. Il registro però conteneva decisioni, cioè record che stabilivano anche che cosa fare al posto di ciò che veniva scartato. Uno scarto motivato è un sottoinsieme di un ADR, e le decisioni appartengono alle figure agentiche, non a loom-works: il registro è stato eliminato, e con lui l'uscita.

- **`triage.sh scenario --uscita scarto` è un rifiuto** (exit 1): il comando rifiuta la chiamata prima di qualunque scrittura e stampa un messaggio che lo spiega.
- **Una segnalazione già scartata può tornare**, e viene decisa come le altre: nessun record la sopprime.
- **Gli scenari storici restano.** Il file degli scenari è append-only: i record scritti con `Uscita: scarto` restano su disco com'erano, con il campo `Scarto` (o `ADR`, il suo nome precedente) che contiene l'id di un record del registro eliminato. Nessuno script legge quel campo. `conta` conta ancora quei record come validi, nelle righe `scarto.<chi>`: se `scarto` venisse tolto dal vocabolario del filtro, quei record risulterebbero malformati.
- **La cartella `adr/` appartiene alle figure agentiche**: loom-works non la crea e non la legge.

## Immutabilità

**Il file degli scenari è append-only.** Il comando rifiuta un path che esiste già (exit 2).

Una decisione che ne ribalta un'altra — l'umano che risponde «task» dove l'agente aveva già marcato «subito» — viene scritta come un record nuovo accanto al vecchio, senza un campo di rimando. I due record vengono accoppiati per `Sessione` e riga 1, che è una citazione byte per byte: un campo di rimando sarebbe una seconda chiave per la stessa coppia, e le due chiavi divergerebbero al primo record scritto a mano. I due record conservati insieme sono il dato: il confronto fra la decisione dell'agente e quella dell'umano sulla stessa segnalazione misura quanto l'agente decide come l'umano.

## Il comando

Il comando è un solo script, `scripts/task/triage.sh`, con due sottocomandi. L'header dello script documenta in dettaglio l'uso e gli exit code; questa sezione fissa il contratto di forma.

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

**`--ancora` si usa solo con `ignora`, e con `ignora` è obbligatorio.** Con `subito` e `task` il comando rifiuta il flag ed esce con `1`: lo scenario di quelle due uscite non ha un campo in cui scrivere l'anchor, perché il campo `Ancore` compare solo negli scenari con uscita `ignora`.

**La segnalazione viene trasmessa su stdin**, alla riga 1, e le righe successive contengono le parole di chi decide, cioè l'approfondimento. Le tre uscite usano una sola grammatica, perché le parole di chi decide contengono backtick e apostrofi quanto la segnalazione e richiedono lo stesso canale. Un heredoc con il delimitatore fra apici è l'unico canale che trasmette intatto un testo arbitrario: fra virgolette doppie la shell eseguirebbe i backtick come comandi, e fra apici singoli chi chiama dovrebbe spezzare a mano ogni apostrofo. I flag `--segnalazione` e `--approfondimento` servono a chi chiama il comando da uno script; il comando rifiuta un'invocazione che trasmette lo stesso campo su entrambi i canali.

**I tre valori della tabella vengono specificati tutti e tre o nessuno.** `--gravita`, `--semplicita` e `--bloccante` provengono dalla stessa riga della tabella, e il comando rifiuta (exit 1) l'invocazione con uno o due soli dei tre flag, come rifiuta un valore fuori vocabolario: `si` senza accento, `sì` senza ciò che blocca, una maiuscola. I tre valori sono ammessi con ogni uscita e con ogni autore. I nomi dei flag non hanno accenti perché vengono digitati; i nomi dei campi nel record hanno gli accenti, perché vengono letti.

**Le parole della delega vengono trasmesse solo con `--delega`**, perché lo stdin contiene già la segnalazione e le parole di chi decide. Per conservarle intatte, chi chiama le legge prima in una variabile da un heredoc fra apici, nella stessa invocazione: `DELEGA="$(cat <<'DELEGA'` … `DELEGA` `)"`, e poi invoca il comando con `--delega "$DELEGA"`. La shell non riesegue il contenuto di una variabile fra virgolette doppie: backtick e `$` restano testo.

**Solo il comando di valutazione imposta `--mechanical`** (§Le direttive), e il flag indica che la decisione è stata presa da un comando e che nessuno ha risposto. Con questo flag il comando rifiuta l'approfondimento e richiede `--directive`, i tre valori della tabella e `--momento flusso`. Il flag non produce alcun campo nel record.

**`scenario` esegue da sé il commit** del proprio file, con pathspec e senza push. Chi scrive gli scenari in batch — la skill che scrive più scenari dopo un report — invoca il comando con `--no-commit` ed esegue il commit dei path che il comando stampa.

**`conta` stampa una tabella separata da tab**, una riga per chiave: il totale, `umano`, `agente` e `delega`, le dodici coppie `<uscita>.<chi>` — le tre `scarto.<chi>` contano gli scenari storici (§Lo scarto non esiste più) —, i due momenti, gli scenari dell'umano con l'approfondimento (`approfondimento`) e quelli su delega (`approfondimento.delega`), gli scenari decisi con una direttiva (`directive`), i record malformati, la data del primo e dell'ultimo record. Con `--dal` il comando aggiunge la colonna dei soli record da quella data in poi. Le righe `scarto.agente` e `ignora.agente` valgono 0 per costruzione. I tre valori della tabella non hanno righe: vengono letti da chi decide un'uscita, non da chi conta. La riga `approfondimento` conta solo le parole dell'umano; gli scenari storici dello scarto ne restano esclusi, perché le loro parole erano scritte nel record dello scarto. L'autore `delega` ha righe proprie e non viene contato in nessuna riga dell'umano o dell'agente: chi legge una cella per nome la trova con il significato di sempre.

**Il filtro di validità applica il vocabolario dei campi chiusi**: un record con un valore fuori dominio viene contato in `malformati` e in nessun'altra riga. Lo stesso vale per un record `delega` senza il campo `Delega`, per un campo `Delega` o `Directive` su un altro autore, per un `Directive` che non ha la forma di un id, per un `Approfondimento` con `Chi: agente`, e per un record con i tre valori della tabella fuori vocabolario o presenti solo in parte — la regola con cui viene scritto lo scenario. Ne consegue che ogni record viene contato in una riga: in `scenari` con ogni suo campo, oppure in `malformati`.

## L'uscita eseguita in un altro progetto

Una segnalazione decisa nel report di un progetto può riguardare un altro progetto: l'uscita «task» apre la task nella lista task dell'altro progetto, e l'uscita «subito» viene eseguita nel suo repo. **Il destinatario è indicato dalla segnalazione**, che di norma nomina il progetto o i file che riguarda: «subito» e «task» agiscono su quel destinatario, senza una conferma prima del lancio. Quando l'umano nomina un progetto nelle sue parole, prevale quel progetto; quando nessuno nomina un progetto, il destinatario resta il progetto della sessione. Lo scenario viene scritto nel progetto della sessione — `Progetto` è il progetto del report, non quello dell'esecuzione — e il destinatario compare nella riga 1 o nell'approfondimento.

**L'uscita viene eseguita da una sessione figlia nella cartella del destinatario, non dalla sessione del report.** Lanciato con la cwd nel progetto destinazione, `claude -p --permission-mode auto` carica `CLAUDE.md`, i settings, le skill e le regole di commit di quel progetto: a scrivere è il progetto che possiede il confine, con il proprio contesto, e la configurazione di un progetto che imposta gli altri in sola lettura (un deny `Edit` sui fratelli) viene rispettata invece di essere aggirata da Bash. Il rischio è accettabile perché l'azione tipica è l'apertura di una task, che si può cancellare con un clic. Valgono due condizioni:

- **Le variabili della conversazione chiamante non attraversano il confine.** Il figlio eredita l'intero ambiente del chiamante, e con esso le variabili con cui la conversazione chiamante descrive sé stessa. Il lancio avviene quindi tramite `triage-altrove.sh lancia`, che rimuove diciannove variabili per nome prima di lanciare il figlio: la stessa lista che il deck rimuove dai `claude` che lancia. Quattro di queste variabili alterano il comportamento del figlio: `LOOM_TASK` — gli id delle task valgono all'interno di un progetto, e il figlio risolverebbe una task che lì non esiste, oppure un'altra task; `PROJECT_ROOT` — la ricerca della root assegna a questa variabile la precedenza sulla cwd, e il figlio scriverebbe nel progetto del chiamante; `PTYXIS_PROFILE` — è la chiave con cui gli hook di stato comunicano lo stato a compass, e una sessione `claude -p` esegue gli hook come una sessione interattiva: il figlio porterebbe a `done` il badge del progetto chiamante mentre il chiamante lavora ancora; `LOOM_ORCHESTRATOR` — l'hook `SessionStart` stamperebbe per il figlio la riga dell'organigramma di un orchestrator che non lo riguarda. Le altre quindici — id, pid, effort, entrypoint, canale dei messaggi, Remote Control e inspector della conversazione chiamante — vengono rimosse per nome, e su un `claude -p` non hanno un effetto misurato; il figlio non ricava l'effort da `CLAUDE_EFFORT`, perché richiede all'API l'`effortLevel` dei settings dell'utente. Queste variabili descrivono un'altra conversazione, e il figlio non ha motivo di ereditarle. Il confronto dei nomi ignora maiuscole e minuscole, perché su Windows l'ambiente non le distingue.
- **Il ritorno del figlio è un self-report, che il chiamante riverifica su disco.** Il figlio dichiara in prosa che cosa ha fatto, con un hash corto nel testo; il gate non parte dalla dichiarazione, ma dall'intervallo fra due `HEAD` del destinatario.

**Il gate legge l'intervallo, e ciò che il figlio dichiara lo restringe.** `HEAD` viene registrato prima del lancio; dopo il lancio, un commit atteso richiede almeno un commit nuovo, e una task attesa richiede un commit che aggiunge un task file `T<N>-*.md` sotto la docs-root del destinatario e la riga di quell'id in `tasks.md` — l'id viene ricavato dal file aggiunto, non dal racconto. Una chiave ricavata solo dal racconto dipenderebbe da come viene letta la prosa, e risulterebbe verde anche su un commit vecchio citato da un figlio che non ha fatto niente. Se il figlio dichiara un hash, quell'hash deve rientrare nell'intervallo, e il gate controlla solo quell'hash: questo controllo restringe il caso debole, cioè una sessione parallela che nel frattempo esegue un commit nel destinatario. Per la stessa ragione due figli sullo stesso destinatario vengono eseguiti in sequenza — condividono l'intervallo e il contatore degli id delle task —, e due figli su destinatari diversi vengono eseguiti in parallelo. Quando il verdetto del gate è rosso, l'agente non lancia il figlio una seconda volta e riporta all'umano il motivo e il path dell'output del figlio.

**Ciò che viene atteso è il prodotto, non l'uscita.** Per «subito» si attende un commit; per una «task» aperta con `create-task` si attende una task; per una «task» che, nelle parole dell'umano, aggiunge un DLV a una task esistente si attende un commit. Un destinatario senza lista task non ha un posto in cui aprire una task: lì l'uscita «task» non viene lanciata, e l'agente lo comunica; l'uscita «subito» viene lanciata su qualunque repo git.

**Dal nome alla cartella, sul registry dei progetti.** L'umano e le segnalazioni nominano un progetto ora per `id`, ora per nome della cartella, e i due nomi non sempre coincidono (`shop-legacy` si trova in `shop-v2_legacy`): la risoluzione cerca prima l'`id`, poi il nome della cartella. Se la risoluzione trova un solo risultato, quel risultato è la cartella; se non ne trova nessuno o ne trova più d'uno, l'agente chiede all'umano e non esegue il lancio. Il registry è stato della macchina e viene letto solo dallo script: le skill non lo nominano.

Lo script è `scripts/task/triage-altrove.sh` e ha quattro sottocomandi — `risolvi <nome>`, `prima --dest <dir> --atteso commit|task`, `lancia --dest <dir> --prompt <file> --out <file>`, `verifica --dest <dir> --prima <sha> --atteso commit|task [--hash <sha>]...` —; gli exit code sono `0` per il verde, `2` per un verdetto (non si lancia, o rosso) e `1` per un errore d'uso. `lancia` esce con l'exit code del figlio, e con `1` o `2` quando il figlio non parte. Le due skill fissano l'ordine dei passi: `risolvi`, `prima`, la scrittura del prompt in un file fuori dai due repo, `lancia`, `verifica`.

## Il file degli scenari non entra nel sistema doc

Nessuno script del sistema doc percorre `triage/`: `build-index.sh` indicizza `reference/` e la cartella inbox, e nessuno script misura l'intera docs-root. Il file degli scenari quindi non richiede un'esclusione.
