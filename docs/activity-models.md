# Modello ed effort per attività

**Ogni componente della famiglia loom dichiara le attività per cui lancia `claude`, ciascuna con un modello e un effort di default, e ogni lancio passa i due valori con `--model` e `--effort`.** L'utente cambia i valori nel file utente.

## La dichiarazione di un componente

La dichiarazione è il file `loom-activities.json`, nella cartella principale del componente: per un plugin è la root del plugin. Lo schema è `templates/loom-activities.schema.json`.

```json
{
  "component": "loom-works",
  "activities": [
    { "id": "preflight", "label": "Preflight", "model": "claude-opus-5-6", "effort": "high" }
  ]
}
```

- `model` contiene l'id completo di un modello. Un alias, per esempio `opus`, è ammesso quando l'attività deve seguire la versione più recente
- `effort` è uno fra `low`, `medium`, `high`, `xhigh` e `max`
- `lockedReason`, facoltativo, rende l'attività di sola lettura e ne riporta il motivo. A un'attività di sola lettura non si applica il file utente
- `component` e `id` sono le chiavi del file utente, quindi non vengono rinominati

## Il file utente

Le scelte dell'utente si trovano in `~/.claude/loom-works/loom-works-user.json`, e valgono in tutti i progetti della macchina. Lo schema è `templates/loom-works-user.schema.json`.

```json
{
  "activities": {
    "loom-works": {
      "preflight": { "effort": "xhigh" },
      "run-code": { "model": "claude-sonnet-5-6", "effort": "high" }
    }
  }
}
```

- `model` ed `effort` sono indipendenti: un campo assente lascia il valore del livello successivo
- il file può essere un symlink, e chi scrive il file modifica quello a cui il symlink punta
- chi scrive il file conserva ogni campo che non conosce

## La precedenza

Per ciascuno dei due valori vale il primo livello che lo dichiara:

1. la scelta fatta al lancio, per esempio `loom-deck-headless open T5 run --effort max`
2. il Run Plan della task
3. l'override del progetto, cioè i campi `model` ed `effort` di un'azione nel blocco `spawn` di `.claude/loom-works.json`, che riguarda solo le attività di loom-works
4. il file utente
5. il default del componente

Una chat ripresa conserva il modello e l'effort con cui ha risposto, e la precedenza si applica solo ai valori che il transcript non contiene.

## I valori non validi

Un valore non valido viene ignorato con un avviso, e vale il livello successivo. Un file assente non produce avvisi. Nessuno dei due casi blocca un lancio. Un id di modello sconosciuto è valido, perché l'elenco dei modelli cambia più spesso dei plugin.

## Chi legge i file

Ogni componente legge da sé la propria dichiarazione e il file utente, e non importa il codice di un altro componente. Un plugin che non conosce gli altri componenti riceve il path del file utente da chi lo lancia. Un programma che mostra le attività di tutti i componenti installati trova le dichiarazioni dei plugin attraverso `~/.claude/plugins/installed_plugins.json`. Un componente che non è un plugin non compare in quell'elenco, quindi il programma deve conoscerne la cartella.

| Attività di loom-works | Azioni del deck |
| --- | --- |
| `chat` | la sessione senza task, e la task aperta senza un prompt |
| `preflight` | `preflight` |
| `run-judgment` | `run` senza un Run Plan, o con una cella vuota: il deck non conosce le caratteristiche dei DLV e applica la riga più esigente |
| `run-code`, `run-mechanical` | nessuna: il preflight ne scrive i valori nel Run Plan, secondo `run-directives.md` |
| `recap-checkpoint` | `recap`, `recap-task`, `recap-epic` e `checkpoint` |
| `orchestrator` | `orchestrator` |
| `create-task` | la task creata dal deck |
