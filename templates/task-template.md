# Task: {{Descrizione_breve}}

- **ID**: {{taskId}}
- **Created on**: {{data_corrente}}
- **Priority**: {{priorita_raccolta}}
- **Estimated Time**: {{durata_standard}}
- **Size**: {{size}}
- **Parent Task**:
- **Branch**:
- **Folder**:
{{campi_progetto}}
- **Progress**: 🔵 Todo

## Description
{{descrizione_dettagliata}}

## Acceptance Criteria
{{criteri_accettazione_raccolti}}

## Dependencies
{{dipendenze_raccolte}}

## Deliverables Checklist
*Numerazione **posizionale 1-based**, calcolata solo sulle checkbox a colonna zero: `run-task` usa questi numeri per selezionare le voci (`--scope "1,3-5"`). Le righe indentate fanno parte del testo di una voce e non sono voci: aggiungere righe indentate non cambia la numerazione.*

{{checklist_deliverables_raccolta}}

## Materiale
*📖 fonte · 🔬 analisi · 📤 prodotto · 🎬 stato dell'orchestrator · 💎 da portare fuori prima della chiusura, da affiancare al glifo di ruolo (📤💎); 📁/ = task folder. Si elenca solo il materiale di grande rilevanza, non l'inventario della folder.*

## Implementation Notes
*Note tecniche e considerazioni sull'implementazione*

## Testing Notes
*Criteri di test e validazione*

## Doc Impact
*Chi registra una nozione (`create-task`, `preflight-task`, `run-task`, il modello in chat) scrive **nozione + ancora primaria**. La voce resta VIVA e viene RIESAMINATA a ogni checkpoint: finché la task è attiva, la voce viene riscritta o eliminata, senza marker di esito e senza restare in attesa.*
*Il primo `checkpoint-task` che trova voci da spostare le sposta nell'inbox della task e scrive qui la riga `→ inbox <file> · storia: <sha>`. **Da quel momento le nozioni nuove vengono scritte nell'inbox, non qui**: le nozioni hanno una sola sede, e questa riga la indica.*

{{doc_impact}}

## Prod Validation
*Attività di test e verifica da eseguire in produzione dopo il deploy. Questa sezione NON blocca il completamento della task.*
