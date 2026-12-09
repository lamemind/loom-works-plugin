# Gestione Documentazione

Questo contratto fissa le convenzioni della doc: **cosa** è doc e **dove** va. Il contratto non tratta *come* si scrive.

## Il paradigma: la doc è l'as-is di prod

Il codice viene modificato da più fonti (le task, i merge di altri, i commit spot), e un commit non è un rilascio. **La doc descrive prod.** Le nozioni emerse appartengono alla task finché la feature non è materializzata e vengono riesaminate a ogni checkpoint; alla chiusura della task vengono congelate nell'inbox della task, dove restano indicizzate. La cronaca è conservata in git, l'intenzione nel task file, il cantiere nella task folder e lo sviluppo non rilasciato negli inbox di branch.

## I quattro layer

Regola unica: **la doc possiede solo il complemento delle risposte che la fonte nativa del suo layer fornisce da sé.** Ogni duplicato è un puntatore mancato.

- **online** — la **mappa** e la **carta**: dove passano i confini e quali regole vincolano il lavoro futuro. Viene letta *prima* di sapere cosa chiedere ed è caricata tramite `@-import` in `CLAUDE.md`.
- **offline** — il **perché** e l'**estraneo**: ciò che resta vero quando il codice cambia e ciò che il codice non possiede. Risiede in `{docs_root}/reference/` e viene aperta quando il lettore ha già la domanda.
- **codice** — il manuale di ciò che possiedi. Non viene duplicato: **viene puntato**, con `file + simbolo` (mai con `file:riga`, che diventa invalido alla prima riga inserita sopra).
- **fonte viva** — un inventario sempre aggiornato: un MCP su un DB, il `--help` di un CLI, uno schema servito, la suite di test. Non viene copiata: **viene interrogata**. Il puntatore riporta il comando **più la forma della domanda giusta**.

Nei primi due layer la doc **è** la verità. Negli altri due la verità risiede altrove, e una sua copia in una fonte morta ha **valore negativo**: la copia compete con l'originale e vince, perché costa meno leggerla — il lettore usa la risposta vecchia.

**Quattro verdetti**, uno per nozione: `online` · `offline` · `→ codice` · `→ fonte viva`. I due rimandi hanno forme diverse e non sono intercambiabili.

## La base di un path

Un path nella doc dichiara la propria base con la grafia. Dal solo token il lettore non può sapere da quale base l'autore lo intendesse, e un tentativo su entrambe le basi accetterebbe come valido un riferimento rotto che trova un omonimo sull'altra base.

- **`🏠/<path>`** ha come base la project root, e solo quella, anche quando risale sopra la root: un riferimento a un progetto fratello (il corpus di gruppo) si scrive `🏠/../<fratello>/…`. Il path viene risolto solo dalla project root, senza fallback sulla cartella del file.
- **`./…` e `../…` senza marcatore** hanno come base la cartella del file che li cita, mai la project root. È la forma dei link markdown, l'unica che un editor risolve: un `../<fratello>/…` scritto con la root come base risulta rotto anche quando il file esiste.
- **Un path senza marcatore con almeno una barra** (`{docs_root}/reference/x.md`) viene cercato prima a partire dalla cartella del file e poi dalla project root. Il marcatore è additivo: i path senza marcatore restano validi.

La grafia è una convenzione di scrittura: nessuno script verifica i riferimenti di una pagina.

## L'inbox — il punto d'arrivo

`{docs_root}/inbox/` contiene le nozioni che le task hanno prodotto. Non è un quinto verdetto: è il **punto d'arrivo** di una nozione, che vi resta, indicizzata in `INDEX.md`. Nessun processo la sposta nei quattro layer. Le nature sono tre e vengono dichiarate dal marker alla riga 3 del file (`nozioni` · `derivazione` · `sweep`); il formato e il vocabolario dei token sono definiti dagli script (`scripts/docs/inbox.sh`), mai da un prompt. Il checkpoint produce solo file di natura `nozioni`: le altre due nature restano leggibili nei file già scritti, e nessuna skill le esegue.

- **`drainable` indica che il file descrive un rilascio chiuso.** Senza il token, l'owner del file è la task che lo scrive: il corpo viene esteso, riscritto e sfoltito a ogni checkpoint (`inbox-format.md`). Alla chiusura della task il token viene attivato e il file **viene congelato**: da quel momento l'unica scrittura riguarda il marker, che `pull-repos` riscrive quando sblocca un inbox di branch. Il nome del token non cambia perché viene letto dagli script e dal deck ed è contenuto in ogni inbox già scritto.
- **Una task, un inbox**: l'inbox viene creato al primo trasloco e da quel momento è l'unica sede delle nozioni di quella task. Un file per ogni trasloco moltiplicherebbe i file senza moltiplicare il contenuto.
- **Accumulo libero**: non esiste un cap sul numero di file inbox né una soglia bloccante. Su ogni singolo file il checkpoint conta le nozioni e stampa un avviso quando superano `LW_DOC_INBOX_NOZIONI` (`lib-doc.sh`), senza tagliare né dividere il file.
- **Due stati, due semantiche.** Un file **drainable** descrive un rilascio: se contraddice `reference/`, **prevale l'inbox**. Un file **non-drainable** descrive un lavoro in corso, che il checkpoint successivo può smentire: rappresenta un'**inconsistenza, non una precedenza** — è disponibile ma non garantito, e va letto insieme alla task che lo scrive. `build-index.sh` elenca i due stati in due sezioni distinte.
- **`branch:<nome>`** qualifica *per chi* la nozione è vera: la precedenza vale solo per chi lavora su quel branch e non ha alcun effetto per chi lavora su prod. Il qualificatore non congela il file per la task che ne è owner.
- La ridondanza nell'inbox è ammessa: «è già scritto altrove» è un criterio dipendente, che nessuno applica.

## Cosa non va in doc

Nove parole nominano il materiale che ha un custode legittimo altrove:

- **cronaca** — la sequenza degli eventi, il prima e il dopo → git, Progress Log
- **intenzione** — ciò che si voleva ottenere → task file
- **ipotesi** — una previsione fatta prima del lavoro → task file (`Doc Impact`)
- **cantiere** — materiale grezzo, dump, protocolli → task folder
- **scarto** — ciò che è stato provato e abbandonato, con una motivazione non stabile → task folder
- **eco** — la doc che ripete il sorgente → viene cancellata e resta il puntatore
- **inventario** — elenchi, conteggi, colonne, campi, flag → codice o fonte viva
- **calco** — la copia di una fonte che continua a cambiare → fonte viva
- **cornice** — un preambolo che situa il documento invece di consegnarlo → viene cancellata

Due coppie indicano la stessa nozione in due stadi di maturazione: **scarto → sentenza** e **ipotesi → referto**. Confondere i due termini di una coppia porta nella doc materiale che non ha finito di cambiare.

## Imbuto — i criteri indipendenti

A questi criteri si risponde guardando la sola nozione, senza aprire niente, e sono gli unici applicati **al riesame e al trasloco**:

```
sopravvive alla task?          no → non scriverla
costata scoprirla?             no → taglia, il codice basta
le nove parole                 riconoscibili dal testo
```

Tutti gli altri criteri — *eco*, *sorpresa*, *sopravvive al refactor* (dipendono dal codice) · *inventario*, *calco* (dalla fonte viva) · *già scritto*, *online o offline*, *quale file* (dalla doc) — sono **dipendenti**, e nessun passo li applica. Richiederli al checkpoint costringerebbe ogni checkpoint a leggere l'intera doc. Di conseguenza un inbox può contenere doppioni ed echi di ciò che `reference/` riporta già.

## Chi scrive la doc

- nozione emersa in una task → risiede nella sede che il task file dichiara (`## Doc Impact`, poi l'inbox della task dal primo trasloco), viene **riesaminata** a ogni checkpoint (`checkpoint-task`) e congelata alla chiusura
- `reference/` e le pagine online → **nessuna skill le scrive**: vengono scritte e corrette a mano. Nessun meccanismo segnala una pagina che descrive parti che il codice non contiene più

L'unica soglia è definita in uno **script**, mai in un prompt: l'avviso sul numero di nozioni di un inbox (`LW_DOC_INBOX_NOZIONI`).

**La doc segue il rilascio.** Nel checkpoint entrano il codice e il task file. Quando viene aggiunto un file in `reference/` o in `inbox/`, l'indice va rigenerato con `scripts/docs/build-index.sh`; un file di `reference/` senza TLDR alla riga 3 compare nell'indice con il solo titolo.
