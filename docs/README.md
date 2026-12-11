# loom-works — Doc utente del plugin

Manuali, convenzioni e riferimenti tecnici del sistema che il plugin implementa.

**Iniettato a `SessionStart`** — ogni file ha la propria hook entry, perché il limite di 10.000 caratteri vale per singolo comando: un unico `cat A B C` dividerebbe il budget fra i file e lascerebbe senza spazio gli ultimi della coda.

- `task-management.md` — task, ciclo di vita, grafo delle dipendenze, comandi

**Iniettato a `UserPromptSubmit`**: `restamp.md` — il nucleo dei contratti doc e task, che viene reinserito nel contesto contro il drift al primo turno umano di una sessione e poi ogni due turni (`RESTAMP_EVERY` in `scripts/context/restamp.sh`). È l'unica entry con un costo moltiplicativo, e `scripts/dev/check-injection-budget.sh` ne verifica il limite di 4.500 caratteri.

**On-demand, letti da path**:

- `doc-management.md` — **contratto doc**: i quattro layer e l'inbox come destinazioni di una nozione, i criteri indipendenti e dipendenti, chi scrive la doc. È la fonte unica, senza copie per progetto né override. Lo legge chi scrive una nozione o una pagina di doc
- `task-management-technical.md` — naming, esempi di comandi, dettaglio del workflow
- `tldr-formats.md` — le due posizioni del TLDR (la riga 3 di `reference/` e la riga 4 dell'inbox) e la formula di `inbox/`
- `inbox-format.md` — la struttura di un file `nozioni` dell'inbox e le tre operazioni sul corpo (append, riscrittura, eliminazione). Lo legge chiunque scriva nell'inbox WIP di una task: le skill di cattura e il modello in chat
- `path-conventions.md` — il punto di partenza di un path scritto in un sorgente del plugin e la grafia di un placeholder
- `taskfields-hooks-format.md` — **contratto dei blocchi di progetto** `taskFields` e `hooks` di `.claude/loom-works.json`: i campi propri del progetto nell'header del task file (chiavi riservate, `pattern` nel dialetto di jq, ereditarietà dal parent) e le skill di progetto agganciate a `deliverableDone` e `taskDone` (quando vengono eseguite, gli argomenti, il contratto della skill hook non presidiata, il fallimento che non interrompe il ciclo). Lo legge chi dichiara i blocchi o scrive una skill hook; la regola operativa si trova nel body di `create-task`, `run-task` e `checkpoint-task`
- `perimeter-format.md` — **contratto del perimetro orchestrabile**: il task file `Size: Custom` (la sezione `## Membri` e le voci del piano e dello stato dell'orchestrator in `## Materiale`), i membri, le task child e le dipendenze che si trovano in un altro repo (la forma `<id>·T<n>`, il registro dei progetti, l'esecuzione nel repo del membro), la regola che vieta di copiare lo stato o le cifre dei membri nelle epiche e nelle liste custom, e l'unico comando che legge i membri (`resolve-task.sh <id> --members`). Il file viene consultato da chi scrive o legge il file di un'epica o di una lista custom
- `orchestration-schedule-format.md` — **contratto del piano di un perimetro orchestrabile**: `orchestration-schedule.md` nella task folder del perimetro orchestrabile, con la prosa per il lettore e un blocco JSON per lo script del flusso (`passo`, `dopo`, `risorse`, `dlv`, `umano`), e i controlli che `orchestration_schedule.py verify` esegue. Il file viene consultato da chi scrive o legge il piano
- `orchestration-schedule-analysis.md` — **metodo dell'analisi del perimetro orchestrabile**: il passaggio dalle relazioni fra i membri, ricavate per metà meccanicamente da `perimeter.py tree` e per metà dal modello, ai campi del piano; la rianalisi di un piano o di un'analisi obsoleta. Lo legge chi scrive il piano: `prepare-perimeter` e l'orchestrator a metà giro
- `flow-format.md` — **contratto dello script del flusso**: `flow.py` e i suoi comandi, il giro dello script, la lettura di un turno con un'allowlist, i motivi di risveglio, gli ordini, il keep-alive, la ripresa e le righe del flusso. Lo consultano l'orchestrator e chi riesamina un giro
- `waiting-format.md` — **contratto della coda di ciò che aspetta l'utente**: il record di ogni conversazione in `~/.local/state/loom-works/waiting/`, i motivi dell'attesa, gli hook che scrivono e cancellano il record, le conversazioni che compongono la coda e la conversazione in cui si risponde. Lo legge chi modifica gli hook, la skill `show-waiting` o il lettore di compass
