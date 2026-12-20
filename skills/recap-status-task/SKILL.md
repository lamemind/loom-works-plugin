---
name: recap-status-task
description: Recap di una singola task: stato reale rispetto a quello dichiarato, DLV e AC aperti voce per voce, documenti prodotti, interdipendenze interne e una proposta che nomina che cosa fare adesso.
allowed-tools: Bash(*), Read, Glob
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

La skill produce il recap di **una task**, che permette di riprenderla sapendo dove intervenire nel prossimo turno. È **read-only**: non scrive né modifica nessun file.

## Le coordinate opache

**Una coordinata opaca è sempre accompagnata dalla sua label.** `T113`, `D14`, `#4782` non sono termini da imparare, sono indirizzi: ogni citazione riporta la label verbo+oggetto — `T113 (partizione di recap-status)`, mai `T113` da solo. Fa eccezione l'id che l'utente stesso ha nominato nel prompt, perché chi legge lo ha già in memoria.

## 1. Risolvi e leggi la task

Se le Note utente nominano un ID (`/loom-works:recap-status-task T47`), passalo come argomento; altrimenti omettilo e lascia che la cascata risolva la task.

```bash
${CLAUDE_PLUGIN_ROOT}/scripts/task/resolve-task.sh ${taskId}
```

La cascata di famiglia è `arg → $LOOM_TASK`. Un exit code diverso da zero indica che nessuna task è risolvibile: comunicalo e fermati, senza tirare a indovinare.

Esegui **sempre** `Read` di `TASK_FILE`, per intero. Non basarti sul testo che è stato iniettato nel contesto: il riempimento del budget si ferma alla prima sezione che non entra, quindi una sezione può mancare dal contesto senza mancare dal file.

**Se la task ha `Size: Epic`, `Size: Custom` o `Size: Mandate`** (il nome precedente), questa skill non è quella adatta: la task è un cappello o una lista custom, e il suo stato vero si ricava dai membri. Dichiaralo in una riga, indica `/loom-works:recap-status-epic ${TASK_ID}` e **procedi comunque** con il recap del solo cappello: fermarsi sarebbe peggio che consegnare un quadro parziale dichiarato tale.

## 2. Raccogli il contesto reale

```bash
${CLAUDE_PLUGIN_ROOT}/scripts/recap-git-status.sh
```

Lo script serve a confrontare lo stato **reale** con quello **dichiarato**: una checkbox aperta su un file che esiste già, o una checkbox chiusa su un file che non esiste, valgono più di qualunque riassunto.

Poi, se il campo `**Folder**:` è compilato, elenca il contenuto della task folder (`ls -la`), che è la sede del materiale prodotto. Il campo assegna il nome, e la folder viene creata con il primo file: se la directory non esiste, la task non ha ancora prodotto materiale. L'assenza è un dato del recap, non un errore da segnalare.

## 3. Documenti di rilievo

Il materiale prodotto è **parte dello stato della task**, non un allegato: in una task di progettazione le sole checkbox misurano zero avanzamento, mentre il lavoro prodotto è tutto testo.

**Se `## Materiale` è compilata**, la sezione è la fonte: rispetta i glifi (`📖` fonte · `🔬` analisi · `📤` prodotto · `🎬` stato dell'orchestrator, in un perimetro orchestrabile · `💎` da portare fuori prima della chiusura, accanto al glifo di ruolo) e risolvi la root `📁/` in base al campo `**Folder**:`. Riporta le voci con la loro label, non i soli path.

**Se manca o è vuota**, ricostruisci l'insieme da due sedi:

- i **path citati** nel resto del task file: `Description` e `Deliverables Checklist`
- la **task folder**, se il campo `Folder` è compilato: esaminala per trovare altri riferimenti di rilievo

Elenca solo ciò che è di rilievo, cioè i documenti con un contenuto, e non l'inventario della cartella.

## 4. Il recap — in quest'ordine

**Apri con la sostanza.** La lista delle task risolta, la cascata che ha risolto la task, il conteggio delle task child e il nome degli script eseguiti sono passi del tuo lavoro, non contenuto per chi legge. Non scrivere nessuna riga di intestazione tecnica prima del quadro: se un dato di risoluzione conta davvero (una task risolta da un ID esplicito diverso da quella attiva), riportalo nel blocco in cui è rilevante.

**4a. Quadro d'insieme, prima del dettaglio.** Descrivi che cosa vuole ottenere la task, a che punto è davvero e che cosa è cambiato rispetto a quello che è dichiarato nel file. Il quadro occupa poche righe, che precedono il resto anche quando l'utente chiede «zoom alto»: con lo zoom alto l'utente non chiede meno copertura, chiede che il quadro preceda il dettaglio, che segue comunque.

**4b. DLV e AC, voce per voce.** Non riassumere le voci in un giudizio di sintesi: **elenca esplicitamente** i deliverable aperti e gli acceptance criteria aperti. Indica la cifra (`4/12 DLV`, `3/16 AC`) e poi le voci. Per le voci chiuse basta il conteggio, salvo quelle che spiegano lo stato corrente.

Segnala le **incongruenze** dove le trovi: una voce spuntata il cui file è assente, una voce aperta il cui lavoro è già presente nel repo.

**4c. Materiale**, dallo step 3.

**4d. Interdipendenze interne.** In questo blocco il grafo collega **le voci della stessa task**, non task diverse: «l'AC sul guard non è verificabile finché il DLV del bump non è fatto». Le dipendenze fra DLV sono dichiarate con `req`, per esempio `DLV4 · req DLV2`, mentre le altre interdipendenze si ricavano dalla lettura del testo delle voci; sono precisamente ciò che rende la proposta finale una scelta motivata invece della prima casella non spuntata.

**4e. La proposta — blocco terminale, singola e nominata.** Chiudi nominando **un** DLV o **un** AC da affrontare adesso, con la ragione in una riga. A questo livello di zoom il file contiene tutta l'informazione necessaria per sceglierlo: lasciare la scelta al lettore significa non aver svolto il lavoro. Una lista di opzioni equivalenti non è una proposta.

Se qualcosa blocca davvero la scelta — una dipendenza esterna non risolta, un'ambiguità nel testo della task — segnalalo e proponi comunque l'azione che la sblocca.
