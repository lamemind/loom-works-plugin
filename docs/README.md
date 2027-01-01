# loom-works — Doc utente del plugin

Manuali, convenzioni e riferimenti tecnici del sistema che il plugin implementa.

**Iniettato a `SessionStart`** — ogni file ha la propria hook entry, perché il limite di 10.000 caratteri vale per singolo comando: un unico `cat A B C` dividerebbe il budget fra i file e lascerebbe senza spazio gli ultimi della coda.

- `task-management.md` — task, ciclo di vita, grafo delle dipendenze, comandi

**Iniettato a `UserPromptSubmit`**: `restamp.md` — il nucleo del contratto delle task, che viene reinserito nel contesto contro il drift al primo turno umano di una sessione e poi ogni due turni (`RESTAMP_EVERY` in `scripts/context/restamp.sh`). È l'unica entry con un costo moltiplicativo, e `scripts/dev/check-injection-budget.sh` ne verifica il limite di 4.500 caratteri.

**On-demand, letti da path**:

- `task-management-technical.md` — naming, esempi di comandi, dettaglio del workflow, conclusione di una task senza una conversazione (`conclude-task.sh`)
- `path-conventions.md` — il punto di partenza di un path scritto in un sorgente del plugin e la grafia di un placeholder
- `perimeter-format.md` — **contratto del perimetro orchestrabile**: il task file `Size: Custom` (la sezione `## Membri` e le voci del piano e dello stato dell'orchestrator in `## Materiale`), i membri, le task child e le dipendenze che si trovano in un altro repo (la forma `<id>·T<n>`, il registro dei progetti, l'esecuzione nel repo del membro), la regola che vieta di copiare lo stato o le cifre dei membri nelle epiche e nelle liste custom, e l'unico comando che legge i membri (`resolve-task.sh <id> --members`). Il file viene consultato da chi scrive o legge il file di un'epica o di una lista custom
- `orchestration-schedule-format.md` — **contratto del piano di un perimetro orchestrabile**: `orchestration-schedule.md` nella task folder del perimetro orchestrabile, con la prosa per il lettore e un blocco JSON per lo script del flusso (`passo`, `dopo`, `risorse`, `dlv`, `umano`), e i controlli che `orchestration_schedule.py verify` esegue. Il file viene consultato da chi scrive o legge il piano
- `orchestration-schedule-analysis.md` — **metodo dell'analisi del perimetro orchestrabile**: il passaggio dalle relazioni fra i membri, ricavate per metà meccanicamente da `perimeter.py tree` e per metà dal modello, ai campi del piano; la rianalisi di un piano o di un'analisi obsoleta. Lo legge chi scrive il piano: `prepare-perimeter` e l'orchestrator a metà giro
- `flow-format.md` — **contratto dello script del flusso**: `flow.py` e i suoi comandi, il giro dello script, la lettura di un turno con un'allowlist, i motivi di risveglio, gli ordini, la fine del giro con l'arresto dell'orchestrator, il keep-alive, la ripresa e le righe del flusso. Lo consultano l'orchestrator e chi riesamina un giro
- `run-directives.md` — **direttive del Run Plan**: come il preflight divide i DLV in run, e quale modello ed effort assegna a ogni run. Il file viene consultato da `preflight-task`
- `activity-models.md` — **contratto di modello ed effort per attività**: il file `loom-activities.json` con cui un componente dichiara le proprie attività, il file utente `loom-works-user.json`, la precedenza fra i valori e il trattamento di un valore non valido. Il file viene consultato da chi scrive un componente che lancia `claude`
