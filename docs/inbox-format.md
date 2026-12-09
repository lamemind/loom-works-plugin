# Il file inbox — formato e scrittura

Questo contratto si rivolge a chi **scrive dentro** un file inbox di natura `nozioni` e descrive la struttura del file, le tre operazioni ammesse sul corpo e la riga che segna il confine oltre il quale il file non viene più modificato.

Il contratto non riguarda le nature `derivazione` e `sweep`: il checkpoint non le produce, e i file già scritti restano invariati.

## Un inbox per task, WIP finché la task è aperta

`checkpoint-task` crea il file al primo trasloco, con `inbox.sh new`. Da quel momento il file è **l'unica sede delle nozioni di quella task**: la sezione `## Doc Impact` del task file conserva soltanto la riga puntatore, e chi cattura una nozione nuova (`preflight-task`, `run-task`, il modello in chat) la scrive in questo file.

Finché la task è aperta, l'owner del file è la task: nessun altro attore scrive nel file, e l'indice lo elenca come lavoro in corso. **Modificare il file equivale a modificare il task file.**

Alla chiusura della task, `checkpoint-task` attiva il token `drainable` nel marker: da quel momento il file descrive un rilascio chiuso e il corpo è congelato.

## Struttura del file

```markdown
# T138 — modello inbox v2                                  ← riga 1, titolo
                                                           ← riga 2, vuota
> **INBOX**: nozioni · indexed · drainable · branch:feat/x  ← riga 3, marker
> **TLDR**: perimetro della task, non elenco delle voci     ← riga 4, opzionale
                                                           ← riga 5, vuota
- **n1** — testo della nozione, per esteso, su UNA riga
- **n2** — testo della nozione, per esteso, su UNA riga
```

- **Riga 1 e riga 3 sono posizionali.** Un marker che finisce in riga 4 rende il file malformato, e `inbox.sh parse` termina con codice di uscita 2: ogni consumer scarta il file senza che chi legge la coda riceva alcun avviso.
- **La riga 4 si scrive una volta sola**, alla creazione del file, e non viene mai più riscritta. La riga descrive il **perimetro** della task, cioè il cerchio e non l'area: un TLDR che elenca le voci presenti diventa obsoleto a ogni append, mentre un TLDR che traccia il confine del lavoro resta vero finché la task resta la stessa. Le formule sono descritte in `tldr-formats.md`.
- **Una nozione è una riga sola.** Non sono ammessi hard-wrap né righe vuote in mezzo: il parser chiude la nozione alla prima riga che non è né una nozione né un suo sub-bullet.
- **I sub-bullet indentati sono un registro di verdetti** (`router →`, `router ✖️`, `writer ✔️`, `writer ✖️`). I sub-bullet vengono scritti solo da `inbox.sh registro`, mai a mano, e nessuna skill invoca il comando: `inbox.sh parse` legge i sub-bullet nei file che già li contengono.

## Le tre operazioni sul corpo

Le operazioni vengono eseguite direttamente sul file con `Edit`. Non esiste una primitiva: gli scrittori sono cinque e devono anche **rileggere** il contenuto già scritto per rimetterlo in discussione, un lavoro che spetta alla conversazione e non a uno script.

**Aggiungere.** La nuova riga va in coda al file, con id = `max(nN) + 1`, calcolato sugli id presenti nel file. Gli id sono **stabili**: vengono assegnati alla creazione della voce e non vengono riusati.

```markdown
- **n7** — <il fatto per esteso: cosa, perché, e le condizioni in cui vale>. Ancora: <comando, simbolo o path>.
```

**Riscrivere.** Il testo dopo `— ` viene sostituito, e **l'id resta quello**. Il riesame usa questa operazione quando il codice ha cambiato il fatto senza smentirlo.

**Eliminare.** La riga viene rimossa per intero, insieme agli eventuali sub-bullet. **Non si rinumera**: i buchi sono ammessi e attesi (`n1, n2, n4, n7`), e il contatore resta `max+1`. Una rinumerazione invaliderebbe ogni riferimento per id a una voce già scritto altrove e romperebbe l'aggancio di `inbox.sh registro`, che indirizza le voci per id.

## Quando il file non si tocca più

**`drainable` nel marker = congelato.** Il file descrive un rilascio chiuso: l'unica scrittura ammessa riguarda il marker, che `pull-repos` riscrive quando sblocca un inbox di branch. Un append in questo file aggiunge a un rilascio chiuso una nozione che nessun checkpoint riesaminerà più.

Il divieto è **una regola, non un controllo**: nessuno script rifiuta una scrittura vietata. Chi scrive legge la riga 3 prima di scrivere.

**`branch:<nome>` non congela**: la task che possiede il file continua a scrivere nel file e a sfoltirlo come qualsiasi altra task. I due token sono gate distinti: `branch:` indica *per chi* la nozione è vera, `drainable` indica *da quando* il file descrive un rilascio.

## Cosa si scrive, e come

Si applicano i criteri di `doc-management.md`: in questo file la ridondanza **fra** voci è ammessa, mentre la cronaca dentro una voce non lo è.

Il fatto va scritto **per esteso**, con il perché e le condizioni in cui vale, e mai compresso in un aforisma. Chi legge il fatto arriva dall'indice mesi dopo, senza ricordare la conversazione che l'ha prodotto: da una frase ellittica non può ricostruirlo.

- ✅ `- **n3** — **Bash ≥ 5.2 interpreta & nella replacement di ${var//pat/repl} come il match intero**, non come sé stesso: una sostituzione scritta per 5.1 diventa un no-op silenzioso. Ancora: bash 5.2 release notes, ${var//pat/repl}.`
- ❌ `- **n3** — Gotcha su bash e la sostituzione. Ancora: bash.`

## Il conteggio

Le nozioni vengono contate con `inbox.sh parse`, mai con una regex scritta in proprio:

```bash
"${CLAUDE_PLUGIN_ROOT}/scripts/docs/inbox.sh" parse --file <path> --format tsv | grep -c $'^NOZIONE\t'
```

La soglia di avviso è definita in `lib-doc.sh` (`LW_DOC_INBOX_NOZIONI`) ed è l'unica soglia del sistema doc. Quando il conteggio supera la soglia, il checkpoint stampa una riga e prosegue: non taglia, non divide il file e non genera altro lavoro.
