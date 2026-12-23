# Task: {{Descrizione_breve}}

- **ID**: {{taskId}}
- **Created on**: {{data_corrente}}
- **Priority**: {{priorita_raccolta}}
- **Estimated Time**: {{durata_standard}}
- **Size**: {{size}}
- **Parent Task**:
- **Work Package**:
- **Branch**:
- **Folder**:
- **Progress**: 🔵 Todo

## Description
{{descrizione_dettagliata}}

## Acceptance Criteria
{{criteri_accettazione_raccolti}}

## Dependencies
{{dipendenze_raccolte}}

## Run Plan
*Ogni riga è un run, cioè una conversazione nuova che esegue i DLV nell'ordine della riga e termina con il checkpoint. Le righe vengono scritte dal preflight; senza righe i DLV vengono eseguiti nell'ordine del file. Una cella Model o Effort vuota lascia il default. Il numero di un run non cambia e non viene riusato.*

| Run | DLV | Model | Effort |
| --- | --- | --- | --- |

## Deliverables Checklist
*Ogni DLV ha un id, che non cambia e non viene riusato: `- [ ] DLV<n> · <testo>`, oppure `- [ ] DLV<n> · req DLV<a>, DLV<b> · <testo>` quando dipende da altri DLV della task. Un DLV nuovo riceve il numero più alto della task più uno, compresi gli id ritirati, anche quando viene inserito a metà della lista. L'id di un DLV rimosso viene aggiunto alla riga `Retired: DLV<n>` in fondo alla sezione. `run-task` seleziona i DLV con i numeri degli id (`--scope "1,3-5"`) e li esegue nell'ordine del Run Plan, o del file quando il piano manca. Le righe indentate fanno parte del testo di una voce.*

{{checklist_deliverables_raccolta}}

## Materiale
*📖 fonte · 🔬 analisi · 📤 prodotto · 🎬 stato dell'orchestrator · 💎 da portare fuori prima della chiusura, da affiancare al glifo di ruolo (📤💎); 📁/ = task folder. Si elenca solo il materiale di grande rilevanza, non l'inventario della folder.*

## Implementation Notes
*Note tecniche e considerazioni sull'implementazione*

## Testing Notes
*Criteri di test e validazione*

## Prod Validation
*Attività di test e verifica da eseguire in produzione dopo il deploy. Questa sezione NON blocca il completamento della task.*
