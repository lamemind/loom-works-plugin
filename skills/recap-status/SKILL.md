---
name: recap-status
description: Recap dispatcher: individua la task attiva, la classifica e invoca recap-status-task|epic; se non individua una task, risponde «nessuna task» e si ferma. Da usare quando viene chiesto un recap senza nominare il livello.
allowed-tools: Bash(*), Read, Skill
---

**Docs root** — primo passo, da eseguire prima di ogni altra cosa:

```bash
"${CLAUDE_PLUGIN_ROOT}/scripts/utils/docs-root.sh"
```

Lo script stampa la docs-root di **questo** progetto (es. `runtime`; default `docs`). Sostituisci con il valore ottenuto ogni occorrenza di `{docs_root}` nel testo che segue. Il valore è specifico di ogni progetto e viene letto dal file di configurazione del progetto in cui lavori: non darlo per scontato e non copiarlo da un'altra sessione. Lo stato della shell non viene conservato fra un'invocazione di Bash e l'altra: risolvi il valore una volta e riusalo in forma letterale.

## Note utente
~~~human
$ARGUMENTS
~~~

**Questa skill non produce il recap.** La skill classifica la richiesta e la inoltra alla sotto-skill. L'unico testo che scrivi per l'utente è la riga di dispatch dello step 3, o la riga «nessuna task» dello step 2: tutto il resto viene scritto dalla sotto-skill, che eredita il contesto di sessione perché viene eseguita nello stesso turno.

## 1. Risolvi la task attiva

Se le Note utente nominano un ID task (`T113`), passalo come argomento; altrimenti omettilo.

```bash
${CLAUDE_PLUGIN_ROOT}/scripts/task/resolve-task.sh ${taskId}
```

La risoluzione segue la cascata di famiglia `arg → $LOOM_TASK`. Un exit code diverso da zero significa «nessuna task attiva»: è un caso normale e previsto, che viene gestito e concluso nello step 2.

## 2. Classifica

| Esito della risoluzione | Sotto-skill |
|---|---|
| exit code diverso da zero — nessuna task risolta | nessuna: stampa `nessuna task` e termina |
| task risolta con `Size: Epic` | `loom-works:recap-status-epic` |
| task risolta con `Size: Custom` o `Size: Mandate` (il nome precedente) | `loom-works:recap-status-epic` |
| task risolta con qualunque altro `Size` | `loom-works:recap-status-task` |

Una lista custom viene inoltrata a `recap-status-epic` come un'epica: le due forme del perimetro orchestrabile differiscono solo nel punto da cui vengono letti i membri, e la sotto-skill li legge con il lettore unico (`${CLAUDE_PLUGIN_ROOT}/docs/perimeter-format.md`).

Quando nessuna task viene risolta, non c'è un recap da produrre: stampa soltanto la riga `nessuna task` e non invocare nessuna skill. Il recap dell'intero progetto non esiste più.

Leggi il `Size` con una `Read` di `TASK_FILE`, e non dal testo che l'iniezione ha inserito nel contesto: il fill del budget può averlo troncato.

Se l'utente ha nominato di persona la sotto-skill (`/loom-works:recap-status-task` invocata a mano), questa skill non viene nemmeno eseguita: non c'è niente da smistare.

## 3. Invoca

Tool `Skill`:

- `skill` = il nome scelto allo step 2
- `args` = **le Note utente verbatim**, senza riassumerle, tradurle, riordinarle o interpretarle

L'inoltro verbatim non è pignoleria: l'input contiene spesso più richieste distinte, e un dispatcher che lo riassume prima di inoltrarlo elimina proprio la parte che la sotto-skill deve soddisfare.

Prima di invocare la sotto-skill stampa **una riga sola**, nella forma `→ recap-status-{task|epic}` seguita dall'id della task risolta. Poi invoca la sotto-skill e non aggiungere altro.
