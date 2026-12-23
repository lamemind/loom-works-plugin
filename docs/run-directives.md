# Direttive del Run Plan

**Il preflight divide i DLV aperti in run, e assegna a ogni run un modello e un effort secondo queste direttive.** Un run è una conversazione nuova, che esegue i propri DLV e termina con il checkpoint. Formato e controlli del Run Plan si trovano in `task-management-technical.md` §Il Run Plan.

## La divisione in run

1. **Stesso contesto, stesso run**: due DLV consecutivi che leggono o modificano gli stessi file stanno nello stesso run. Un run nuovo rilegge da capo il task file e il codice, e questa lettura costa più di quanto si risparmia con un modello inferiore su un solo DLV piccolo.
2. **Un run nuovo quando cambia la natura del lavoro**: un gruppo di DLV meccanici dopo un gruppo di DLV che richiedono giudizio, oppure un componente diverso, con file diversi.
3. **Un'azione irreversibile o che aspetta il via dell'utente ha un run proprio**, dopo i DLV che la preparano: una pubblicazione, una migrazione di dati, un deploy.
4. **L'ordine rispetta `req`**, e a parità di dipendenze viene prima il DLV la cui riuscita è più incerta, perché un suo fallimento cambia gli altri.

Una task S o M ha di solito un run solo.

## Il modello e l'effort

A un run si applica la riga più esigente fra quelle dei suoi DLV, e la tabella comincia dalla più esigente:

| Attività | Il DLV |
| --- | --- |
| `run-judgment` | richiede giudizio, per esempio un'architettura, un testo o un'interfaccia; è irreversibile; oppure viene verificato dall'utente |
| `run-code` | è codice con i test, già deciso nel preflight |
| `run-mechanical` | è meccanico e reversibile, e un comando ne verifica l'esito: una rinomina, uno spostamento di file, una sostituzione ripetuta |

I valori di ogni attività sono quelli in vigore, che l'utente può modificare. Il comando stampa una riga `RUN_ACTIVITY|<attività>|<modello>|<effort>` per attività:

```bash
"${CLAUDE_PLUGIN_ROOT}/scripts/task/run-settings.sh" "<project root>"
```

Le celle Model ed Effort riportano i due valori così come il comando li stampa. Una cella vuota è ammessa, e in quel caso il lancio usa il modello o l'effort che userebbe senza Run Plan.
