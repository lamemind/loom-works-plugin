---
name: preflight-task
description: Interactive Q&A to freeze design decisions on a task before execution.
allowed-tools: Bash(*), Read, Edit, Glob, AskUserQuestion
---

Questa skill è la fase di preparazione che precede `run-task`. Verifica le premesse della task, identifica le ambiguità e le sottopone al test di appartenenza: **pone all'utente solo le decisioni che spettano a lui** e mostra come **proposte smentibili** quelle che prende da sé. Domande e proposte vengono presentate **in chat, in un turno solo, ognuna sotto il recap del sottosistema che riguarda e di nuovo tutte insieme in un blocco finale**. La skill scrive poi le risposte e le proposte non smentite nel task file come decisioni congelate ed **esegue immediatamente il commit** del task file. Le decisioni restano così tracciate separatamente dall'implementazione.

## Note utente
~~~human
$ARGUMENTS
~~~

## 0. Risoluzione task file

La cascata è la stessa di `run-task`, cioè `arg → $LOOM_TASK`, e viene risolta dallo script:

```bash
${CLAUDE_PLUGIN_ROOT}/scripts/task/resolve-task.sh ${taskId}
```

`${taskId}` è l'ID indicato nelle Note utente (es. `T310`); se l'ID non c'è, ometti l'argomento. Lo script restituisce in output `TASK_ID` · `TASK_FILE` · `TASK_SRC`.

**Un exit code diverso da zero indica che nessun binding è risolvibile: termina con un errore.** Non chiedere all'utente quale sia la task: avviare un preflight su un bersaglio che nessuno ha nominato significa congelare decisioni su una task indovinata ed eseguirne il commit, e il costo non si paga nel turno ma a valle. La cascata `arg → $LOOM_TASK` esiste proprio per questo: quando non risolve la task, la risposta corretta è invocare la skill nominando la task.

**Non usare subagent. Leggi `TASK_FILE` direttamente con `Read`.**

Stampa un header compatto identico a quello di run-task:

```
📋 ${taskId} — ${titolo}
📐 Size: ${size} | ⚡ ${priority}
📝 ${prima riga della Description, troncata a ~100 char}
📦 ${numero deliverables} deliverables
📁 Folder: ${campo Folder se popolato, altrimenti ometti riga}
🛫 Preflight
```

## 0b. Verifica delle premesse — prima di cercare ambiguità

Una task si basa su affermazioni di meccanismo: «il canale che consegna l'envelope codifica in entità HTML», «un file da 12.000 caratteri porta qualche centinaio di span», «il body della skill entra nel transcript come record utente». Lo step 1, per costruzione, non rileva queste affermazioni: cerca ciò che **non è deciso**, mentre una premessa si presenta come un fatto stabilito e quindi non viene notata. Il layout dello step 2 aggrava poi il problema, perché la premessa viene inserita nel recap e ne esce glossata come se fosse sempre stata verificata. In T143 sette domande su sette servivano a calibrare il rimedio per un canale che nessuno aveva misurato, e la task è stata chiusa come superata. Ne consegue che le premesse vengono verificate **qui, prima**, e non durante l'analisi.

1. **Elenca** le affermazioni di meccanismo su cui si basa **più di un DLV, o un AC**, cercandole in Description, Dependencies e Implementation Notes. Un'affermazione su cui si basa un solo DLV viene verificata quando quel DLV viene eseguito, non qui.
2. **Marca** ogni affermazione come `misurata`, se il task file o il materiale ne riporta la misura (una cifra contata, l'output di un comando, un transcript nominato), oppure come `asserita`, se è presentata come un fatto senza una misura accanto.
3. **Misura tu, adesso, le affermazioni asserite, quando la misura consiste in una lettura**: `Read`, `Grep`, `git log`, un conteggio, l'apertura di un transcript. È analisi, non implementazione: questa skill vieta di scrivere codice, non di leggerlo. Quando la misura richiede di **eseguire codice o intervenire su un sistema vivo** (lanciare un job, chiamare un servizio, costruire un banco di prova), non eseguirla: la misura diventa una proposta `P{N}` di primo deliverable, «DLV0: misurare X prima di tutto», che l'utente vede nel turno accanto alle altre (§2).
4. **Assegna a ogni premessa un esito**, scelto fra tre: `✅ misurata`, con la cifra o il comando · `⏸ da misurare`, con la `P{N}` che la trasforma in un DLV · `❌ decaduta`. Il blocco delle premesse **apre il turno** dello step 2, prima delle voci generali, sotto forma di lista compatta, con una riga per premessa e con l'esito e la prova accanto. Se la task non contiene affermazioni su cui si basa più di un DLV, la lista lo dichiara in una riga e non si scrive altro.

### Premessa decaduta — decade tutto

Se la misura smentisce una premessa su cui si basa più di un DLV, **il preflight non pone domande**: le domande costruite su una base falsa producono decisioni ben formate e inutili. Procedi invece così:

- **in chat**, riporta per esteso la premessa com'era scritta nel task file, la misura che la smentisce, i DLV e gli AC che si basano sulla premessa;
- **nel task file**, in `## Decisions`, scrivi un blocco con lo stesso contenuto e senza alcuna `D{N}`:

  ```markdown
  ### Preflight ${YYYY-MM-DD HH:mm} — premessa decaduta

  - **Premessa**: ${testuale, com'era scritta}
  - **Misura**: ${cosa hai misurato, come, la cifra o l'output}
  - **Poggiano su di lei**: ${DLV e AC}
  - _Nessuna domanda posta. Ricostruire le premesse nel task file, poi rilanciare il preflight._
  ```

- esegui il **commit del solo task file** (§4, messaggio `task(${taskId}): preflight - premessa decaduta`), **senza alcuna promozione** (§3c non viene eseguito: la task non è pronta), poi **termina**.

La ricostruzione delle premesse spetta all'utente, in questa conversazione o in un'altra: per questo lo stato viene scritto nel file e non solo in chat, e un preflight rilanciato in seguito legge il blocco e riparte da qui, non dallo step 1. L'heading contiene `— premessa decaduta` perché `run-task` lo distingue così, per costruzione, dal marker «nessuna ambiguità», che è anch'esso un blocco datato senza `D{N}`: senza la dicitura, una task fermata davanti a una premessa falsa risulterebbe pronta per `run-task`.

## 1. Analisi ambiguità — produce candidate, non domande

Leggi tutto il task file. Identifica i punti in cui l'esecuzione richiederebbe scelte non documentate:

- **Description vaga**: termini astratti senza concretizzazione operativa
- **Acceptance Criteria non misurabili**: criteri qualitativi senza una metrica o un check verificabile
- **Dependencies implicite**: la task fa riferimento a moduli, librerie o task non elencati
- **Scope incerto**: il confine fra ciò che è "in" e ciò che è "out" non è chiaro
- **Scelte architetturali aperte**: dove collocare il nuovo codice, quale pattern usare, quali tradeoff accettare
- **Deliverables ambigui**: item che ammettono più interpretazioni
- **Edge case non considerati**: comportamento atteso su input borderline

Per ogni punto formula una **candidata** concreta e decidibile: la candidata deve nominare la scelta che andrà comunque compiuta durante l'esecuzione, non chiedere un parere generico ("come faresti X?"). Sottoponi poi la candidata al test di appartenenza (§1b), che prevede tre uscite e ne assegna una sola a ogni voce: **domanda** `D{N}`, quando la risposta dipende da un dato assente dal repo; **proposta** `P{N}`, quando il dato è presente nel repo e la decisione spetta a te, che la dichiari con la sua ragione; **chiusa da una misura**, quando la risposta si ottiene con un conteggio. Nessuna candidata diventa `D{N}` senza aver superato il test: è il test, non l'elenco qui sopra, a stabilire che cosa viene posto all'utente come domanda. L'elenco indica dove guardare, non che cosa chiedere.

Le domande restano **aperte**: le strade individuate le accompagnano come materiale citabile per id (§2a), mai come il dominio chiuso delle risposte possibili. Chiudere adesso il dominio obbligherebbe a ricavare tre alternative da una questione che al momento della domanda è ancora aperta, e chi legge tre alternative tende a sceglierne una invece di formularne una quarta. Le proposte invece **scelgono**: indicano una strada e la sua ragione, e sono smentibili con una parola.

Per ogni voce, domanda o proposta, annota internamente due dati che servono allo step 2:

- **i sottosistemi che la voce riguarda**, oppure la classe **generale**: da questo dato, e non dal progetto intero, si ricavano il perimetro del recap e il punto del turno in cui la voce comparirà (§2c, §2d);
- **le strade che hai già individuato** analizzando la task: in una domanda vengono riportate come materiale non vincolante (§2a), non come opzioni; in una proposta sono le strade scartate, e il motivo per cui le hai scartate è la ragione della proposta.

Sul primo dato valgono tre precisazioni:

- **Un sottosistema è un'area in cui ricadono le voci**, con la granularità che ti serve: non è un elenco derivato dai file che la task modifica, né un livello architetturale fissato in anticipo. Ordina i sottosistemi come preferisci: nessun criterio è imposto.
- **Una voce può riguardare due sottosistemi.** Annotali entrambi: la voce comparirà sotto entrambi (§2d), e la ripetizione è la stessa su cui si basa tutto questo layout.
- **`generale` è una classe residua e va dichiarata**, non lasciata implicita. Vi ricade la voce trasversale, o quella su una scelta che precede la partizione stessa. Senza questa classe, una voce simile non ha alcun sottosistema sotto cui comparire e scompare dal turno in silenzio: il turno resta ben formato ma contiene una decisione in meno, e il fallimento è invisibile.

  Vale anche il contrario: la comparsa di voci generali è un **sintomo**, non un caso ordinario da gestire. Se l'architettura a monte della task fosse completa, ogni voce ricadrebbe in un proprio perimetro.

## 1b. Il test di appartenenza — da candidata a domanda, proposta o misura

Lo step 1 produce **candidate**, non domande. Un elenco di classi di ambiguità è una quota di produzione: chi lo applica formula una voce per ogni classe che riesce a riempire, e il numero di voci finisce per misurare la ricchezza dell'analisi, non il numero di decisioni che spettano davvero all'utente. Il test che segue è la frase che le distingue.

**Ogni candidata viene sottoposta al test prima di diventare una `D{N}`, e ha esattamente una di tre uscite.**

### Il discriminante: dove sta il dato che risolve

**Una decisione spetta all'utente quando la risposta dipende da un dato assente dal repo.** Non spetta all'utente perché «è importante», né perché «è architetturale», né perché «ha più strade»: chi formula la candidata ha già letto il codice, e tutto ciò che si ricava dal codice, dai contratti, dai precedenti già in uso e dai principi già scritti compete a chi l'ha appena letto. I dati assenti dal repo hanno un nome, e sono questi:

- **tolleranza di spesa** — quante invocazioni a pagamento, quanto diff su quanti file, quanto tempo: per esempio, rigenerare 55 TLDR con ~110 chiamate haiku (T144 `D3`)
- **roadmap e sequenza fra task aperte** — quale delle due va eseguita prima, quale si fa carico di un disallineamento: T140 modifica le stesse tre skill che T139 riscriverà per un motivo proprio (T144 `D2`, T139 `D2`)
- **perimetro della task** — se un difetto trovato durante il lavoro vi rientra, se la task viene divisa in task child, quanto può crescere oltre i DLV dichiarati (T138 `D13` `D14`, T141 `D3`)
- **intento dietro un criterio ambiguo** — un AC che riporta «ogni script del sistema doc» senza definirlo: solo chi l'ha scritto sa che cosa intendeva (T139 `D1`)
- **abitudini di lavoro e lettori** — chi legge la doc, come vengono usati i log oggi, quanti turni l'utente vuole spendere adesso (T141 `D1` `D2`)
- **appetito al rischio** — quanto blast radius accettare sui consumer fuori perimetro, quanta autonomia concedere a un'automazione notturna (T139 `D4` `D11`)

Se la risposta dipende da uno di questi dati, la candidata è una **domanda** → `D{N}`. Altrimenti la decisione spetta **al modello** e la candidata è una **proposta** → `P{N}`: la scelta, accompagnata dalla ragione, cioè il dato del repo che la determina, e smentibile con una parola (forma in §2a). Dove collocare un filtro, quale forma dare a una riga d'indice, quale exit code restituire, se un predicato sia dedicato o generico, quale usare delle due fonti deterministiche già esistenti: in T140 tutte e nove le candidate erano di questo tipo, e nessuna richiedeva l'utente.

### Il pavimento — nessuna istruzione lo abbassa

Le sei classi sopra dichiarano un dato assente dal repo, non una soglia di importanza: se la risposta dipende da uno di quei dati, la candidata resta una **domanda** qualunque istruzione porti l'invocazione — una nota che chiede sintesi, fretta, meno volume, o perfino un'istruzione che nomina esplicitamente «le domande» («fai solo quelle che davvero non puoi decidere da solo»). Quell'istruzione non sospende il discriminante: lo riformula con altre parole, e la candidata che ci cade resta `D{N}` a prescindere da come viene chiesto di limitarla.

Un'istruzione del genere governa la **forma** del turno — corpi più corti, strade viste tagliate, recap compresso (§2b) — e mai la sua **esistenza**: non sopprime una voce, e non la retrocede a `P{N}` scavalcando il discriminante. Vale per le domande quanto per le proposte non ancora chiuse: una `P{N}` soppressa per abbreviare il turno è non smentita per assenza, non per silenzio dell'utente, ed è il fallimento che §2f esiste per prevenire. Vale anche per l'**esplicitezza**: una domanda non evapora nel corpo di un recap o di una proposta senza il suo id — in quella forma non passa da nessun controllo, compreso quello che dovrebbe accorgersi che è sparita.

Chi ha fretta non è senza via d'uscita: resta rispondere, e «non decido ora» con la sua motivazione è già un verdetto ammesso (§2h). È la sola forma che il pavimento riconosce — un default che abbassa da sé il numero di domande sotto pressione si perderebbe proprio nei giri in cui si va di fretta, per una formulazione infelice invece che per una scelta esplicita di chi risponde.

### Non è una domanda, è una misura

**Se la risposta si ottiene contando qualcosa nel repo, si conta.** File, occorrenze, righe, commit: `Grep`, `wc`, `git log`. La cifra decide la candidata da sola o entra in una proposta con il suo numero — mai in una domanda. **Nessuna cifra a spanne nel corpo di una `D{N}`**: «qualche centinaio», «facilmente», «circa» dentro una domanda sono il sintomo che la misura manca, e la stima è libera di essere sbagliata senza che nulla lo segnali. Su T144 `D6` «qualche centinaio di span fra backtick» su un file da 12.000 caratteri erano 62, 69 e 79 su tre file contati: a quel volume la domanda non aveva più oggetto.

Vale anche per la **misura già fatta**: se un paragrafo del tuo stesso turno — il recap, una cifra che hai appena riportato — risolve la candidata, la candidata è chiusa. Su T144 `D11` la misura stava quattro paragrafi sopra la domanda (4 anchor orfane su 1.296, 3 sul file esente) e la domanda è stata posta comunque; su T139 `D12` il recap arrivava alla risposta e la domanda seguiva.

**Una misura decide un fatto, non un intento.** Quando un criterio è ambiguo — un AC che dice «ogni script del sistema doc» senza definire il perimetro — contare quanti script esistono risolve «quanti sono», non «quali intendeva chi ha scritto il criterio»: sono due domande diverse, e la seconda resta dell'utente anche dopo che la prima è stata contata (§Il discriminante, «intento dietro un criterio ambiguo»). Una candidata di questo tipo non si chiude con la cifra: la cifra entra nel corpo della domanda come misura già fatta, e la domanda resta `D{N}`.

### Non è una proposta, è esecuzione

Una candidata del modello diventa `P{N}` **solo se la strada scartata è una che qualcuno potrebbe ragionevolmente preferire** — costa diverso, rompe qualcosa di diverso, resta visibile dopo. Se la strada scartata non ha nessuno dalla sua parte, non c'è niente da smentire: la scelta è **esecuzione**, la prende `run-task` e si legge nel diff. Quale script numera i DLV, se due template si fondono in uno, a che passo del turno gira un controllo: nessuna di queste è una proposta.

Il test è una frase: «se l'utente la smentisse, cosa direbbe?». Se non c'è una risposta che non sia «fai come ti pare», la `P` non nasce. Una proposta senza avversario è una quota di produzione spostata dalle domande alle proposte: il turno si allunga di una voce che nessuno leggerà, e le proposte che contano affogano in mezzo.

### Casi limite

- **Il caso misto si spacca, ma non in due domande.** Una candidata con una metà di preferenza e una metà tecnica pone la sola metà dell'utente; la metà del modello **non diventa una `D{N}` a parte** — va sotto la domanda come conseguenza già derivata per ciascuna risposta possibile («se A, il TLDR si riproduce a ogni checkpoint; se B, solo al rilascio»), o come proposta. Su T138 la scelta fra trasloco a ogni checkpoint e trasloco al rilascio (`D1`, dell'utente) ha generato `D6` e `D7` come domande separate, ed erano le sue conseguenze tecniche: due domande in più per una decisione sola.
- **L'incertezza del modello non è un dato assente dal repo.** Una candidata su cui sei incerto fra due strade resta del modello: l'incertezza è lettura non finita, non una preferenza dell'utente. Si legge ancora finché una strada vince, e si propone con la ragione; se dopo aver letto le due strade sono davvero pari, la proposta lo dice e sceglie — l'utente smentisce con una parola.
- **Il coordinamento con un'altra task aperta è sempre dell'utente**, anche quando il modello vede benissimo qual è l'ordine migliore: la sequenza è roadmap, e la roadmap non sta nel repo. La proposta di ordine può accompagnare la domanda, non sostituirla.
- **Una premessa non è una candidata.** Un'affermazione di meccanismo su cui la task poggia si verifica **prima** dello step 1 (§0b): arrivata qui, una premessa falsa si presenta come fatto stabilito e passa il test senza essere guardata. Su T143 sette domande su sette taravano il rimedio a un canale che nessuno aveva misurato.

### Una uscita per candidata, e il conto si fa per voce

Ogni candidata esce dal test una volta: `D{N}`, `P{N}`, o chiusa da una misura. **Una proposta copre una candidata**; se ne copre due, le nomina entrambe. Niente «il resto lo decido io»: la copertura si verifica voce per voce, non per differenza.

Il numero di domande che ne esce **non è un obiettivo in nessuna direzione**: una domanda dell'utente in meno è una decisione presa al posto suo, una del modello in più è il costo che il test esiste per togliere. Il test non accorcia il turno — sposta le decisioni dove il dato sta.

## 2. Il turno — premesse, recap, domande e proposte intrecciati, blocco unico in coda

Domande e proposte si pongono **scrivendo in chat**, non con `AskUserQuestion`, e arrivano tutte in un turno solo. L'utente risponde in prosa nel turno successivo: alle domande con la scelta, alle proposte solo se le smentisce.

La ragione per cui arrivano insieme è che una voce posta da sola precede il contesto che la rende decidibile: chi risponde a `D1` non ha ancora visto `D5`, e le due possono essere accoppiate — dove va un parser vincola come si chiama il flag che lo attiva. Vale per le proposte quanto per le domande: una proposta si smentisce solo se il materiale che la motiva è sotto gli occhi, e una proposta letta senza il suo recap è un fatto compiuto.

Il turno ha quattro tempi, in quest'ordine:

```
intro / header
⓪ le premesse verificate (§0b): una riga per premessa, esito e prova accanto
① le domande e le proposte generali, precedute dal loro recap contestualizzante        (§2c)
② per ogni sottosistema toccato: il suo recap, poi le sue domande, poi le sue proposte  (§2d)
③ la copertura per DLV, poi il blocco finale: domande verbatim, proposte a maniglia         (§2e)
```

**Ogni voce compare due volte, ed è voluto: non è ridondanza da togliere — ma le due occorrenze non pesano uguale.** La prima, sotto il sottosistema, arriva mentre il materiale che la risolve è ancora sotto gli occhi — chi decide non deve rimappare a memoria quale paragrafo di recap serviva a quale voce, e la maniglia verbo+oggetto identifica la voce ma non riporta indietro il contesto. La seconda è dove si risponde: per una domanda è il posto dove l'utente scrive la sua prosa, e dev'essere completa quanto la prima; per una proposta è dove l'utente la smentisce citando l'id, e la maniglia basta — il corpo che la motiva è a poche righe sopra, letto una volta sola. Chi rilegge questo prompt e vede una domanda ripetuta due volte sta guardando il meccanismo, non un residuo.

Vale la stessa economia del recap senza freni di volume (§2b): un minuto di lettura in più costa meno di una decisione sbagliata congelata in `## Decisions` ed eseguita da `run-task`.

**Il layout a tempi vale sempre, a qualunque numero di domande** — con una sola, con nessuna e sole proposte, con un solo sottosistema, con tutte le voci generali. Nessun collasso a un blocco solo, nessuna soglia sotto cui il turno si accorcia. Il test di §1b riduce le domande, non il layout: quello che resta dopo il test sono per lo più proposte, e valgono per loro la stessa ragione sopra — collassare il layout quando le domande sono poche toglierebbe il contesto proprio alle voci che l'utente non ha chiesto e che deve poter rifiutare. Il costo del layout su un giro leggero è lo scroll, che è gratuito; un criterio di soglia è una regola in più da valutare a ogni giro, compreso quello da tredici domande dove il layout serve davvero.

**Separazione visiva** (§2c, §2d, §2e la usano tutte):

- ogni tempo apre con un **heading di livello 2** — le premesse, il blocco delle generali, ogni sottosistema, il blocco finale;
- dentro un sottosistema, le sue domande aprono con un **heading di livello 3** (`Domande`), le sue proposte con un altro (`Proposte`);
- ogni sottosistema chiude con un separatore `---`.

Un solo ping TTS, prima di scrivere il turno:

```bash
source "${CLAUDE_PLUGIN_ROOT}/scripts/utils/say.sh" && say_auto "domanda su <topic 3-7 parole specifiche>"
```

Topic = argomento concreto del turno, 3-7 parole. NO generici. **Uno solo, non uno per domanda**: è l'unico segnale che avvisa l'utente che la sessione ha smesso di lavorare, perché il badge di stato non annuncia più `ask` (§Note).

### 2a. La forma di una voce — `D{N}` e `P{N}`

Le forme sono due, e ognuna resta identica in tutte le sue occorrenze: sotto le generali, sotto il sottosistema e nel blocco finale.

La domanda:

```markdown
- **D3** — dove collocare il parser dei glifi
  <la domanda per esteso, aperta>

  *Strade viste — citabili per id, non esaustive:*
  - **D3.A** — dentro `view.ts`
  - **D3.B** — modulo nuovo `glyphs.ts`
  - **D3.C** — inline nel renderer
```

La proposta:

```markdown
- **P2** — bump patch, non minor
  <la scelta, e la ragione: il dato del repo che la decide — la regola citata, il precedente, la cifra contata, le strade scartate e perché>
  *Smentibile con una parola.*
```

- **Le due occorrenze di una domanda contengono lo stesso testo, parola per parola.** Non basta «la stessa forma» in senso lato: la label, il corpo e le strade viste sono **identici** nelle due posizioni, e la seconda occorrenza si ottiene ricopiando la prima, non riscrivendola. L'occorrenza che si impoverisce non è mai la prima: chi riscrive un testo già scritto tende naturalmente a comprimerlo. La seconda stesura risulta più corta, con le strade viste ridotte a due parole ciascuna, e chi risponde decide sulla versione povera invece che su quella mostrata dieci righe prima.
- **Una proposta non viene ricopiata: nella sua seconda occorrenza, nel blocco finale (§2e), compare la sola label, con il rimando al punto che contiene il corpo** — `- **P7** — exit code del gate → ③ Guardie deterministiche`. Il corpo di una proposta viene letto una volta sola, sotto il sottosistema (§2d) o sotto le generali (§2c), accanto al recap che la motiva: chi vuole smentire la proposta risale a quel punto, e chi tace lascia la label così com'è. La regola vale solo per il primo turno: dal secondo giro in poi (§2g) una proposta nuova non ha nessun sottosistema sotto cui comparire, e viene di nuovo scritta con il corpo intero.
- **Ogni voce riporta una label verbo+oggetto**, anche alla prima citazione. `D3` da solo è una coordinata opaca: non ha un contenuto proprio, e un blocco di sette righe con i soli id `D1`…`D7` costringe a rileggere per capire di che cosa si parla, cioè impone esattamente il costo che questo formato esiste per eliminare.
- **Le strade candidate di una domanda compaiono sotto il corpo, una per riga, ognuna con il suo id `D{N}.<lettera>`** (`D3.A`, `D3.B`, …), mai dentro il corpo, e sono dichiarate non esaustive. Dentro la prosa verrebbero lette come il ventaglio delle possibilità; in una lista a parte vengono lette come materiale. Ogni strada occupa una riga perché è spesso una frase intera, e le strade accodate con `·` diventano un paragrafo che nessuno rilegge. L'id esiste perché l'utente possa rispondere con `D3.B` quando una strada vista basta; la risposta in prosa con una strada nuova resta la forma piena, come dichiara la riga d'intestazione. Le lettere seguono l'ordine di presentazione e non vengono mai riassegnate, come gli id delle voci. Ometti la lista quando non hai candidati: nominare candidati finti è peggio che tacere.
- **La ragione di una proposta è scritta nel corpo, ed è un dato del repo.** «Mi sembra più pulito» non è una ragione: sono ragioni la regola che fissa la scelta (`plugin-dev.md` fissa il discriminante sul consumo), il precedente già in uso (`doc_config_file` è già lo scope di `reference/`) e la cifra contata (62 span, non «qualche centinaio»). Una proposta senza il dato che la decide è una domanda travestita, e va sottoposta di nuovo al test (§1b).
- **Una proposta copre una candidata** (§1b); se ne copre due, il corpo le nomina entrambe.
- **Le numerazioni sono due e indipendenti, entrambe nell'ordine di presentazione**: prima le generali, poi un sottosistema dopo l'altro, nell'ordine in cui il giro li percorre; dentro un sottosistema, prima le domande e poi le proposte. La numerazione non segue l'ordine in cui l'analisi ha individuato le candidate: chi legge incontra `D1`, `D2`, `D3` in fila, e qui interpreta un salto negli id come una voce persa.
- **La numerazione è quella che verrà scritta nel file.** `D{N}` e `P{N}` ripartono da 1 a ogni esecuzione della skill (i giri di preflight si distinguono per la data del blocco), ma dentro **questa** esecuzione le voci non vengono mai rinumerate, né fra un giro e il successivo, né alla scrittura di `## Decisions`. Una rinumerazione invaliderebbe ogni id che l'utente ha già citato nelle risposte.
- **Una voce che tocca due sottosistemi compare sotto entrambi**, con lo stesso id e la stessa forma. Non compare solo «sotto il primo» e non compare fra le generali: è la stessa ridondanza voluta su cui si fonda il layout, e sotto il secondo sottosistema la voce si trova accanto all'altra metà del contesto che la decide.

### 2b. Il recap — uno per sottosistema

Il recap è il quadro di ciò su cui verranno prese le decisioni. Serve a richiamare alla memoria ciò su cui si decide: si può prendere una decisione solo su ciò che si ha in mente, e si può smentire una proposta solo su ciò che si ha in mente. **Il recap è diviso in pezzi, uno per sottosistema**, e ogni pezzo va scritto appena sopra le voci che risolve (§2d). I pezzi non vanno raccolti in un blocco unico a inizio turno, che costringerebbe a ricostruire a memoria quale paragrafo serviva a quale voce.

- **Perimetro: tutti i sottosistemi che le voci toccano**, cioè quelli registrati allo step 1, coperti per intero. Il perimetro non è il progetto intero: un preflight che riepiloga tutto ha sostituito l'affaticamento da context-switch con l'affaticamento da volume. Se le voci toccano cinque sottosistemi, il giro ne copre cinque.
- **Nessun freno di volume.** Non si applicano né un tetto in righe, né la riduzione al sottosistema dominante, né un criterio di sufficienza. Il recap è materiale da consultare, non un'introduzione alle voci, e un recap accorciato per brevità perde la funzione per cui esiste.

### 2c. Primo tempo — le generali, domande e proposte

Le voci della classe **generale** (§1) aprono il turno, subito dopo le premesse (⓪) e prima dell'inizio del giro sui sottosistemi. Compaiono in testa e non in coda perché una voce trasversale può vincolare le altre: chi la legge dopo aver già deciso il resto la legge troppo tardi.

Poiché non hanno un sottosistema sotto cui comparire, le voci generali sono precedute da **un recap contestualizzante minimo**, scritto sul **contesto più piccolo che comunque le contiene**: la task stessa, o l'architettura in cui la task rientra. Il criterio è lo stesso del recap per sottosistema, applicato un gradino più in alto: una voce generale non attraversa i sottosistemi ma si colloca sopra di essi, quindi il suo contesto va cercato fuori dalla partizione. Una voce generale presentata senza alcun recap sarebbe la meno decidibile di tutte, cioè l'inverso di ciò che questo layout ottiene per tutte le altre.

Le voci generali seguono le stesse forme (§2a), prima le domande e poi le proposte. Se non ci sono voci generali, il tempo ① non viene scritto affatto: nessun heading vuoto, nessun recap orfano.

### 2d. Secondo tempo — il giro sui sottosistemi

Per ogni sottosistema toccato, nell'ordine che hai scelto allo step 1, scrivi:

1. il **recap del sottosistema** (§2b);
2. le **domande di quel sottosistema**, nella forma di §2a, sotto un heading di livello 3 `Domande`;
3. le **proposte di quel sottosistema**, nella forma di §2a, sotto un heading di livello 3 `Proposte`;
4. il separatore `---`.

Passa poi al sottosistema successivo. Il giro copre **tutti** i sottosistemi registrati, anche quello con una voce sola. **Un sottosistema che contiene solo proposte compare lo stesso, con il suo recap**: è la forma normale dopo il test, dato che su una task tecnica precisa può non restare nessuna domanda, e vale la ragione di §2 (una proposta è smentibile perché il recap è sotto gli occhi di chi legge). Se un tempo non ha domande, l'heading `Domande` non viene scritto; lo stesso vale per `Proposte`.

### 2e. Copertura per DLV, poi il blocco finale

Prima del blocco finale, scrivi una riga per ogni deliverable ancora aperto. `${CLAUDE_PLUGIN_ROOT}/scripts/task/task-deliverables.sh ${taskId}` numera gli stessi DLV che `run-task --scope` userà, e produce la lista da cui partire; i DLV già `[x]` restano esclusi. Per ciascun DLV, la riga riporta le voci (`D{N}`, `P{N}`) che lo toccano, o dichiara esplicitamente che nessuna voce lo tocca:

```markdown
- DLV3 — sfoltimento della prosa: `D2`, `P6`
- DLV4 — gate preflight: nessuna decisione aperta
```

**Se un DLV non viene nominato affatto, il turno è da rifare.** «Nessuna decisione aperta» è una dichiarazione sottoposta all'utente, smentibile come le altre; il silenzio su un DLV intero non lo è, ed è indistinguibile da una dimenticanza.

Poi, chiuso il giro, scrivi il **blocco finale**: prima tutte le domande nell'ordine degli id, poi tutte le proposte nell'ordine degli id. Il blocco comprende le voci generali e quelle di ogni sottosistema, ognuna una volta sola anche se tocca due sottosistemi.

**Le domande vengono ricopiate, non riassunte.** Ogni domanda viene riportata qui **verbatim**, come l'hai scritta sopra: stessa label, stesso corpo, stesse strade viste (§2a). Se la domanda in coda è più corta di quella sopra, il blocco è sbagliato anche quando si legge bene: hai prodotto un riepilogo del turno, e chi risponde decide sulla versione povera di una voce che sopra era completa. **È la seconda occorrenza, ed è quella su cui l'utente risponde**: chi risponde in fila deve poter leggere la domanda intera nel punto in cui risponde, senza risalire al sottosistema che la conteneva.

**Le proposte compaiono con la sola label** (§2a). L'utente risponde alle proposte solo se le smentisce: il silenzio su una `P{N}` vale come accettazione, e come accettata la proposta viene scritta nel file (§3). Il silenzio riguarda una proposta già letta per intero pochi paragrafi sopra, non una versione povera ricopiata in coda: è quella ripetizione, non l'assenza, a produrre, su una task con più proposte che domande, il muro che nessuno rilegge.

### 2f. Il turno finisce qui

Dopo aver scritto il blocco, **fermati**. Non rispondere alle domande da solo, non chiudere le proposte da solo, non scrivere `## Decisions` e non eseguire commit: lo step 3 parte solo dopo che l'utente ha risposto in un turno successivo.

Questo vincolo è un'istruzione, non un meccanismo. `AskUserQuestion` sospendeva l'esecuzione per costruzione: finché la risposta non arrivava, la sessione non poteva proseguire. Un blocco di domande in markdown è testo come il resto del turno, e nulla impedisce di proseguire fino al commit con decisioni che nessun umano ha preso. Il fallimento è silenzioso: produce un `## Decisions` pieno e ben formato, non un errore. Con le proposte il rischio raddoppia: una `P{N}` è già una decisione scritta, e «non smentita» presuppone che chi poteva smentirla l'abbia **vista**. Se il turno non si ferma, la proposta risulta non smentita per assenza, non per silenzio.

### 2g. Il giro successivo — la risposta parziale è il regime normale

L'utente risponde alle domande che ha in mente in quel momento, smentisce le proposte che vuole smentire e tralascia il resto. Non è un caso degradato: è il funzionamento normale. Ma le risposte date **non lasciano intatte** le voci rimaste: alcune domande vengono risolte per implicazione, di altre viene ridotto il dominio senza che siano chiuse, e la smentita di una proposta riapre una scelta.

Nel giro successivo, quindi, le voci aperte vengono **ricalcolate** invece di essere riproposte immutate. Il vincolo è opposto a quello del blocco finale (§2e), e non è una contraddizione: dentro **un** turno una domanda viene ricopiata verbatim, fra **due** turni viene ricalcolata in base a ciò che l'utente ha appena risposto.

- **domanda risolta per implicazione** → diventa una proposta nuova, nella forma di §2a, con la risposta derivata **e il perché** — es. *P7 — nome del flag → `--glyphs`, discende da D1*. Non chiuderla in silenzio: nel file comparirebbe una decisione che nessuno ha visto, e l'errore è invisibile perché produce una voce ben formata come tutte le altre. È lo stesso meccanismo del primo giro (§1b): al primo giro la decisione discende dal repo, qui da una risposta.
- **domanda solo ristretta** → ripresentala con meno strade, dichiarando quali sono state escluse e da quale risposta. Le strade rimaste conservano la loro lettera: se viene esclusa `D3.B`, restano `D3.A` e `D3.C`.
- **domanda intatta** → ripresentala com'è.
- **proposta smentita** → ritorna come `D{N}` nuova se la smentita apre una scelta dell'utente, o come `P{N}` nuova che recepisce la ragione dell'utente; non viene mai riproposta uguale.
- **proposta non smentita** → è chiusa e non viene ripresentata.

Nessuna voce viene eliminata senza essere stata mostrata all'utente, e nessuna derivazione viene scritta nel file senza essere stata mostrata. Gli id restano gli stessi: `D6` resta `D6`, e una voce nuova riceve l'id successivo del suo contatore.

**Dal secondo giro in poi il layout a tempi non si applica: il turno contiene solo il blocco delle domande aperte e delle proposte nuove.** Non contiene il giro sui sottosistemi, né un recap riscritto, né la doppia occorrenza. La ripetizione accanto al contesto è utile la prima volta che quel contesto viene letto: al secondo giro il materiale è già stato letto una volta e le voci aperte sono un sottoinsieme, quindi il guadagno viene meno mentre il costo in volume resta. Se una voce ricalcolata ha bisogno di contesto nuovo, perché la risposta ne ha cambiato i presupposti, scrivi quella parte accanto alla voce, senza ricostruire il recap del sottosistema. **Le proposte nuove vengono presentate con il corpo intero**, non ridotte alla label: la riduzione alla label (§2a, §2e) vale solo quando il corpo compare altrove nello stesso turno, e dal secondo giro il turno non contiene nessun sottosistema in cui il corpo possa comparire. Se fossero ridotte alla label, la loro ragione non comparirebbe da nessuna parte.

Il resto dello step 2 vale a ogni giro: le forme di voce di §2a, un solo ping TTS e il turno che finisce dopo il blocco.

### 2h. Nessuna voce si chiude senza verdetto

**Ogni `D{N}` deve arrivare a un esito esplicito prima che la skill scriva e committi.** «Non decido ora» è un verdetto legittimo, ma deve essere dichiarato dall'utente **con la sua motivazione** e scritto nel file come tale: non equivale al silenzio su una domanda abbandonata. **Ogni `P{N}` ha un esito per costruzione**: non smentita, o smentita e sostituita dalla voce che ne è nata (§2g).

Ne consegue che i giri si ripetono finché la copertura non è piena: la skill **non chiude e non committa** con una `D{N}` senza esito. Quando una domanda viene posta e poi abbandonata, `run-task` non trova nulla e non sa se su quel punto è libero o se qualcuno si è dimenticato di decidere.

Per ogni voce, registra internamente: la domanda o la proposta, l'esito, il razionale se l'utente lo fornisce, e la derivazione se l'esito deriva da un'implicazione non smentita.

**Non procedere all'esecuzione**: questa skill si ferma allo step 4 (write + commit del task file) e non implementa nulla.

## 3. Aggiornamento task file

Aggiungi o aggiorna la sezione `## Decisions` nel task file, tra `## Deliverables Checklist` e `## Implementation Notes`. Se la sezione non esiste, creala. Se esiste, **aggiungi** il blocco in fondo (non sovrascrivere: il preflight può essere rieseguito su task evolute).

Formato:

```markdown
## Decisions

### Preflight ${YYYY-MM-DD HH:mm}

- **D1** — ${la maniglia verbo+oggetto, la stessa mostrata in chat}
  - **Scelta**: ${risposta}
  - **Razionale**: ${se presente, altrimenti omettere riga}

- **D2** — ...

**Proposte mostrate nel turno.** Decisioni prese dal preflight col dato del repo e passate davanti all'utente prima di questo commit.

- **P1** — ${la maniglia, la stessa mostrata in chat} — *non smentita*
  ${la scelta e la ragione, com'erano nel turno}
- **P2** — ${maniglia} — *smentita → D4* ${oppure → P5}
```

La scrittura del blocco segue quattro regole:

- **Gli id sono quelli mostrati in chat**, uno per uno. Non vengono rinumerati né ricompattati: l'utente ha risposto citandoli, e una modifica in questo punto li renderebbe non più validi. `D{N}` e `P{N}` ripartono da 1 solo alla prossima **esecuzione** della skill, che è un blocco datato nuovo.
- **Ogni `D{N}` del giro compare, con il suo esito.** Se non è stata decisa dall'utente:

  ```markdown
  - **D4** — ${maniglia}
    - **Non decisa**: ${motivazione dell'utente, testuale}
  ```

  Se è stata risolta per implicazione da una risposta (§2g): `- **Scelta**: ${risposta} — *risolta da P7, non smentita*`, e `P7` compare fra le proposte con la sua ragione. Sono le sole forme ammesse oltre a `**Scelta**`, e permettono a `run-task` di distinguere fra «qui sei libero» e «qualcuno si è dimenticato». Se una domanda è ancora senza esito, **non sei allo step 3**: torna al giro (§2g). Una risposta data con l'id di una strada viene scritta per esteso — `**Scelta**: modulo nuovo glyphs.ts (D3.B)` — perché le strade viste non vengono riportate nel file, dove `D3.B` da solo resterebbe un riferimento a qualcosa che non c'è.
- **Ogni `P{N}` mostrata compare, con il suo esito**: *non smentita*, o *smentita →* la voce che ne è nata. Una proposta smentita non viene eliminata dal file: la sua riga indica la voce in cui è confluita la scelta, e la voce nuova riporta la ragione dell'utente.
- **Il blocco contiene solo id che sono comparsi in chat prima della sua scrittura.** Una derivazione che nasce **mentre scrivi** — «scrivendo `D4` vedo che il nome del flag discende da `D1`» — non richiede una riga in più, ma un giro in più: torna a §2g, mostrala come `P{N}`, e scrivi il blocco solo dopo. «Non smentita» presuppone che chi poteva smentire abbia **visto**; una derivazione dichiarata dopo il push con «smentiscila adesso» è una decisione presa a cose fatte, comunicata con la forma di una proposta. In base al §2h è vietato chiudere una domanda senza esito; in base a questa regola è vietato aprire una decisione senza turno. È questa la regola che incide sulle derivazioni, perché nascono quando lo step delle domande è già dichiarato chiuso.

**Verifica prima del commit, meccanica e non opzionale.** Dopo aver scritto il blocco, estrai gli id dal blocco datato di questa esecuzione — `grep -oE '\*\*[DP][0-9]+\*\*' "${task_file}"` sulle righe sotto `### Preflight ${data}` — e confrontali uno per uno con gli id dei tuoi turni in questa conversazione. Se il file contiene un id che non è stato mostrato in nessun turno, **non committare**, rimuovi la riga e torna a §2g. La verifica spetta a te perché nessuno script legge i turni; il fallimento che previene è silenzioso e produce un blocco ben formato.

**Caso nessuna ambiguità (step 1 vuoto e nessuna proposta)**: scrivi comunque il blocco header datato, senza decisioni:

```markdown
### Preflight ${YYYY-MM-DD HH:mm}

- _Nessuna ambiguità rilevata._ Task pronta per `run-task` senza decisioni da congelare.
```

L'assenza di bullet `**D{N}**` sotto il blocco è il segnale che `run-task` interpreta come "preflight verificata, nessuna decisione" (distinto da "preflight mai eseguita" = blocco assente, e da «premessa decaduta» = heading con la dicitura, §0b). Un giro con zero domande e una o più proposte **non rientra** in questo caso: le proposte sono decisioni, vengono mostrate nel turno (§2) e vengono scritte nel blocco come indicato sopra.

## 3b. Le decisioni che producono una nozione documentale

Una `D{N}` che rende vero un fatto durevole — un comportamento nuovo, un vincolo scoperto, un trade-off risolto — produce una nozione. Aggiungila alla sede dichiarata in `## Doc Impact`: la sezione stessa, o il file inbox nominato dalla sua riga `- → inbox <basename> · storia: <sha>` (formato e operazioni: `${CLAUDE_PLUGIN_ROOT}/docs/inbox-format.md`; gli id seguono `max(nN)+1` e non vengono mai rinumerati; un inbox `drainable` è congelato e non va modificato):

```markdown
- **<la nozione: cosa diventa vero, non cosa si è deciso>**
  Ancora: <trigger concreto — comando, keyword, pattern>
```

Le regole di scrittura sono tutte già note e nessuna è nuova:

- **La sezione `## Doc Impact` si trova fra `## Testing Notes` e `## Prod Validation`.** Se manca, creala in quella posizione. Se contiene solo il placeholder `*Nessuna nozione documentale emersa al create-task.*`, sostituiscilo con le tue voci.
- **La voce resta viva.** Non aggiungere marker: finché la task è attiva la voce può essere riscritta ed eliminata, e sei autorizzato a **riesaminare** quelle esistenti, nella sede corrente, quando una decisione di questo giro le smentisce. Il trasloco spetta a `checkpoint-task` e viene eseguito una volta sola.
- **Non decidere il target doc.** La nozione resta nell'inbox della task, indicizzata: nessuna skill la sposta in `reference/`.

Se nessuna decisione riguarda la doc, **non scrivere niente**: nessun placeholder, nessuna sezione vuota. Il registro delle decisioni non è `## Doc Impact`, ma `## Decisions`.

## 3c. Promozione a 🟢 Ready

Dopo aver scritto le decisioni, promuovi la task allo stato **🟢 Ready** — «preflight fatto, zero codice», il gradino fra `🔵` e `🟡`. Lo stato serve perché il preflight è un investimento già pagato e, senza un glifo proprio, sarebbe riconoscibile solo aprendo il task file per verificare se `## Decisions` è popolata.

```bash
"${CLAUDE_PLUGIN_ROOT}/scripts/task/promote-ready.sh" ${taskId}
```

Lo script promuove la task **solo da 🔵** e negli altri casi non produce output: la skill è rieseguibile, e un nuovo preflight su una task già `🟡` o `✔️` non deve riaprirla. Per il confronto lo script legge la cella `Prog` di `tasks.md`, non il campo `Progress` del task file, che è testo libero. Lo script aggiorna la riga di tabella, il nodo del grafo e il campo `Progress`.

La promozione vale anche nel caso «nessuna ambiguità»: il marker in `## Decisions` indica che il preflight è stato eseguito, e la Prog deve indicare la stessa cosa.

## 4. Commit del task file

Appena promossa la Prog, committa **subito** il task file e `tasks.md` (commit dedicato, separato dall'implementazione). Usa gli helper di `lib.sh`:

```bash
source "${CLAUDE_PLUGIN_ROOT}/scripts/utils/lib.sh"
# N≥1 → "...- ${N} decisioni congelate" | N=0 (nessuna ambiguità) → "...- nessuna ambiguità" | premessa decaduta → "...- premessa decaduta" (§0b)
lw_git_add_n_commit "task(${taskId}): preflight - ${N} decisioni congelate" "${task_file}" "${tasks_md}"
lw_git_push
```

- Committa **solo** quei due file: `lw_git_add_n_commit` esegue lo stage e il commit con la stessa pathspec, quindi ciò che altre sessioni hanno lasciato in stage nello stesso worktree resta escluso. Non usare `git commit -m` da solo: senza pathspec committa l'intero indice. `tasks.md` è incluso nel commit perché lo step 3c può averne modificato la riga; se la promozione non è avvenuta, il file è pulito e non produce diff.
- Messaggio: `task(${taskId}): preflight - ${N} decisioni congelate` se `${N}` ≥ 1, altrimenti `task(${taskId}): preflight - nessuna ambiguità`.
- `${N}` = le `D{N}` scritte da **questa** esecuzione, comprese quelle non decise, **più** le `P{N}` non smentite: sono decisioni congelate quanto le altre, e lo sono diventate perché sono state mostrate nel turno. Vale 0 nel caso nessuna ambiguità.
- Esegui il push subito dopo il commit, in coerenza con `create-task` / `checkpoint-task` (tutte eseguono il push). Senza remote, `lw_git_push` emette un avviso su stderr ed esce con 0: la skill prosegue e il commit resta locale.

Dopo commit e push, mostra all'utente:

```
✅ Preflight completato: ${N} decisioni congelate in ${task_file} — ${D} domande, ${P} proposte non smentite
   📌 Committate e pushate: task(${taskId}): preflight - ${N} decisioni congelate
   📝 ${M} nozioni in Doc Impact  ← solo se ${M} > 0
   Pronta per /loom-works:run-task
```

## Note

- **Non esegue codice**: preflight fissa le decisioni e registra le nozioni che ne discendono (step 3b). L'implementazione resta affidata a `run-task`.
- **Due sezioni, due mestieri.** `## Decisions` contiene *cosa si è deciso* ed è una cronaca datata, che nessuno legge a valle e che resta sempre nel task file. `## Doc Impact` contiene *cosa è diventato vero*, e dal primo trasferimento in poi contiene solo il puntatore all'inbox della task. L'errore tipico è scrivere la decisione in `## Doc Impact`: quella riga arriverebbe nell'inbox della task come intenzione, cioè come materiale che la doc non conserva.
- **Idempotenza parziale**: una nuova esecuzione di preflight su una task aggiunge un nuovo blocco datato e lo storico delle decisioni resta intatto. Ogni esecuzione produce il proprio commit dedicato.
- **Task piccole / nessuna ambiguità**: se l'analisi (step 1) non rileva ambiguità reali, salta l'intero step 2 — **recap compreso** — ma **scrivi comunque il marker** in `## Decisions` (step 3, caso nessuna ambiguità) e committalo (step 4, messaggio `nessuna ambiguità`). Il marker permette a `run-task` di distinguere "preflight già passata, niente da decidere" da "preflight mai eseguita". Mostra: `🛫 Nessuna ambiguità rilevata — marker registrato. Task pronta per run-task.`
  Il recap esiste per mettere l'utente in condizione di prendere una decisione: senza domande non ha uno scopo e aggiungerebbe solo testo superfluo nel caso più frequente. Chi vuole il quadro di una task senza decidere niente dispone già di `recap-status-task`.
- **Lo stato che la sessione annuncia durante l'attesa è `done`, non `ask`**: è una conseguenza nota della scelta di porre le domande in chat, non un difetto da correggere qui. I due hook che alimentano il badge di compass sono configurati sulla macchina personale (`~/.claude/settings.json`): `Notification` esegue `compass ask`, `Stop` esegue `compass done`. `AskUserQuestion` attivava il primo perché sospendeva l'esecuzione; un blocco di domande scritto chiude il turno e attiva il secondo. Nel rollup `error > ask > done > running > idle` un preflight in attesa ha quindi la stessa priorità di una sessione finita, e ha una priorità inferiore a quella di qualunque altra tab che stia chiedendo un permesso. Questo comportamento non può essere corretto dentro il plugin, perché quegli hook si trovano fuori dal perimetro di famiglia, ed è la ragione per cui il ping TTS dello step 2 resta obbligatorio.
- **Commit + push automatici**: lo step 4 committa **solo** il task file (commit dedicato) ed esegue il push, come le altre skill task-level. Le decisioni vengono tracciate separatamente dall'implementazione.
