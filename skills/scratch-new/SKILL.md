---
name: scratch-new
description: Create a new scratch folder in project root using the .YY-MM-DD-slug convention.
allowed-tools: Bash(*), Read, Write
model: haiku
---

Crea uno scratch, cioè una cartella di lavoro per attività complesse, nella root del progetto, con il pattern `.YY-MM-DD-{slug}`.

Input dell'utente:
~~~human
$ARGUMENTS
~~~

## Concetto

La spec completa si trova in `${CLAUDE_PLUGIN_ROOT}/docs/task-management.md` §Task Folder. In sintesi, lo scratch è una cartella umana visibile e sincronizzata, con un lifecycle libero e senza metadata. È una folder dedicata alle attività estemporanee fuori dal ciclo delle task.

## Esecuzione

### 1. Estrai slug

Lo slug è l'unico argomento. Normalizza lo slug e verifica che sia valido:
- Rimuovi gli spazi iniziali e finali
- Converti il testo in minuscolo
- Sostituisci gli spazi con `-`
- Lo slug contiene solo caratteri `[a-z0-9-]`, senza trattini doppi
- Lo slug non è vuoto

Se lo slug non è valido o è assente, chiedi all'utente uno slug in kebab-case e ripeti il passo.

### 2. Run script

```bash
${CLAUDE_PLUGIN_ROOT}/scripts/scratch/scratch-new.sh <slug>
```

Lo script esegue queste operazioni:
- Calcola `DATE=$(date +%y-%m-%d)`, nel formato `YY-MM-DD`
- Compone il path `<project_root>/.${DATE}-${slug}/`
- Termina con un errore se la folder esiste già (collisione fra lo stesso giorno e lo stesso slug)
- Crea la folder, vuota, con `mkdir`
- Stampa il path creato

### 3. Report

- Riporta il path dello scratch creato, relativo alla root del progetto
- Ricorda all'utente che la folder è vuota e che è l'utente a inserire il materiale di lavoro

## Note

- La famiglia scratch comprende una sola skill. Lo scratch viene rinominato, archiviato ed eliminato a mano (è solo una folder)
- Lo scratch è un AI-pattern minimale: non ha frontmatter, registry o index file
- Se l'utente passa più parole come argomento, unisci le parole in kebab-case (es: `scratch-new prod db clone` → slug `prod-db-clone`)
