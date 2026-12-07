# loom-works — Doc utente del plugin

Manuali, convenzioni e riferimenti tecnici del sistema che il plugin implementa.

**Iniettato a `SessionStart`** — una hook entry per file, perché il cap di 10.000 char è per comando: un `cat A B C` unico condividerebbe il budget e affamerebbe gli ultimi in coda.

- `task-management.md` — task, ciclo di vita, grafo dipendenze, comandi

**Iniettato a `UserPromptSubmit`**: `restamp.md` — nocciolo dei contratti doc e task ri-timbrato contro il drift al primo turno umano di una sessione e poi ogni due (`RESTAMP_EVERY` in `scripts/context/restamp.sh`). Unica entry a costo moltiplicativo, tetto 4.500 char presidiato da `scripts/dev/check-injection-budget.sh`.

**On-demand, letti da path**:

- `doc-management.md` — **contratto doc**: i quattro layer più l'inbox come punto d'arrivo di una nozione, criteri indipendenti e dipendenti, chi scrive la doc. Fonte unica, senza copie per-progetto né override. Lo apre chi scrive una nozione o una pagina di doc
- `task-management-technical.md` — naming, esempi di comando, dettaglio workflow
- `tldr-formats.md` — le due sedi del TLDR (riga 3 di `reference/`, riga 4 dell'inbox) e la formula `inbox/`
- `inbox-format.md` — struttura di un file inbox `nozioni` e le tre operazioni sul corpo (append, riscrittura, eliminazione). Lo apre chiunque scriva dentro l'inbox WIP di una task: le skill di cattura e il modello in chat
- `path-conventions.md` — da dove parte un path scritto in un sorgente del plugin, e quale grafia porta un placeholder
- `taskfields-hooks-format.md` — **contratto dei blocchi di progetto** `taskFields` e `hooks` di `.claude/loom-works.json`: campi propri nell'header del task file (chiavi riservate, `pattern` nel dialetto di jq, eredità dal parent) e skill di progetto su `deliverableDone` e `taskDone` (quando scattano, gli argomenti, il contratto della skill hook non presidiata, il fallimento che non ferma il ciclo). Lo apre chi dichiara i blocchi o scrive una skill hook; la regola operativa vive nel body di `create-task`, `run-task` e `checkpoint-task`
- `perimeter-format.md` — **contratto del perimetro orchestrabile**: il task file `Size: Custom` (sezione `## Membri`, le voci del piano e dello stato dell'orchestrator in `## Materiale`), i membri, le figlie e le dipendenze che stanno in un altro repo (forma `<id>·T<n>`, registro dei progetti, esecuzione nel repo del membro), la regola che vieta a epiche e liste custom di copiare stato o cifre dei membri, e il lettore unico dei membri (`resolve-task.sh <id> --members`). Lo apre chi scrive o legge il file di un'epica o di una lista custom
- `orchestration-schedule-format.md` — **contratto del piano di un perimetro orchestrabile**: `orchestration-schedule.md` nella task folder del perimetro orchestrabile, prosa per chi legge e un blocco JSON per lo script del flusso (`passo`, `dopo`, `risorse`, `dlv`, `umano`), e i controlli di `orchestration_schedule.py verify`. Lo apre chi scrive il piano o lo legge
- `orchestration-schedule-analysis.md` — **metodo dell'analisi del perimetro orchestrabile**: dalle relazioni fra i membri, metà meccanica da `perimeter.py tree` e metà del modello, ai campi del piano; la rianalisi di un piano o di un'analisi vecchia. Lo apre chi scrive il piano: `prepare-perimeter`, e l'orchestrator a metà giro
- `flow-format.md` — **contratto dello script del flusso**: `flow.py` e i suoi comandi, il giro dello script, la lettura di un turno con un'allowlist, i motivi di risveglio, gli ordini, il keep-alive, la ripresa e le righe del flusso. Lo apre l'orchestrator, e chi rilegge un giro
- `triage-format.md` — **contratto degli scenari di triage**: la sezione `🚦 Segnalazioni` che chiude il report di `run-task`, `checkpoint-task` e `checkpoint-perimeter` e la sua tabella (gravità, semplicità del rimedio, bloccante), le direttive dell'utente che decidono una segnalazione prima del report, la risposta in prosa libera, sede `{docs_root}/triage/`, campi di un record, le tre uscite e gli scenari storici dello scarto, nessun default. La regola operativa vive nel body delle skill, non in un'iniezione: qui sta il contratto per chi scrive o conta gli scenari fuori da `scripts/task/triage.sh`
- `escalation-format.md` — **contratto dell'escalation delle segnalazioni**: l'antenato che decide al posto dell'utente con una direttiva `judgment`, la richiesta alla fine di un report, il passo guidato, la coda di `loom-deck-escalate`. Lo apre chi modifica la sezione `🚦 Segnalazioni` di una skill, la skill `decide-signals` o il comando del deck
- `waiting-format.md` — **contratto della coda di ciò che aspetta l'utente**: il record per conversazione in `~/.local/state/loom-works/waiting/`, i motivi dell'attesa, gli hook che lo scrivono e lo cancellano, quali conversazioni compongono la coda e in quale conversazione si risponde. Lo apre chi modifica gli hook, la skill `show-waiting` o il lettore di compass
