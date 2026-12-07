---
name: show-waiting
description: Stampa in chat la coda delle conversazioni che aspettano una risposta dell'utente, in ogni progetto: per ognuna il progetto, la task, il motivo (domanda o permesso, report con segnalazioni, preflight, domanda in prosa), da quanto aspetta e dove si risponde, con l'attesa più lunga in testa. È di sola lettura: non risponde a nessuna conversazione e non attiva nessuna tab. Da invocare quando l'utente chiede «cosa aspetta me?», «c'è qualcosa che aspetta me?», «quali conversazioni mi aspettano?», «chi aspetta una mia risposta?».
argument-hint: "[filtro]"
allowed-tools: Bash(*)
---

Argomenti:
~~~human
$ARGUMENTS
~~~

Esegui questo comando, una volta sola:

```bash
for candidate in python3 python; do "$candidate" -c 'import sys; sys.exit(sys.version_info[0] != 3)' 2>/dev/null && { "$candidate" -I "${CLAUDE_PLUGIN_ROOT}/scripts/waiting/waiting.py" list; break; }; done
```

Stampa in chat l'output del comando così com'è: la riga con il numero delle conversazioni e la tabella, oppure `Nessuna conversazione ti aspetta.` Se la domanda dell'utente o gli argomenti restringono la coda («solo factory», «cosa blocca»), stampa solo le righe che corrispondono e dichiara quante ne hai escluse. Non aggiungere commenti e non leggere i transcript: il motivo nella tabella basta a scegliere a quale conversazione rispondere.

- **Nessun output** significa che Python 3 non è installato su questa macchina, e senza Python gli hook non scrivono la coda: avvisa l'utente.
- **La coda è incompleta per costruzione.** Non contiene le domande in prosa scritte in una forma che il pattern non riconosce, né le conversazioni cominciate prima che il plugin avesse questi hook, finché non vengono riavviate. Se l'utente cerca una conversazione che nella tabella non compare, spiega questi due limiti.

Le regole della coda: `${CLAUDE_PLUGIN_ROOT}/docs/waiting-format.md`.
