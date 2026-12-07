---
name: close-session
description: Chiede al deck attivo sul progetto di chiudere una conversazione viva aperta da una richiesta spawn-task, oppure la conversazione dell'orchestrator che ha passato le consegne al successore: il processo claude termina, la tab viene chiusa, il transcript resta e la conversazione può essere ripresa dal deck. Agisce su una conversazione per invocazione, identificata dal sessionId, senza domande né conferme. Da invocare quando una conversazione che orchestra non ha più bisogno di una conversazione che ha aperto, per esempio l'orchestrator di un'epica a ciclo chiuso: «chiudi la conversazione 0a1b2c3d».
argument-hint: "<sessionId>"
---

Argomenti:
~~~human
$ARGUMENTS
~~~

## Cosa fa, e cosa non fa

La chiusura resta un compito del **deck**: la skill è un client, gemella di `spawn-task`. Il deck acceso sul progetto ascolta sullo stesso endpoint locale dello spawn (named pipe su Windows, socket Unix su Linux, un indirizzo per progetto) e chiude la conversazione terminando il suo processo `claude`: la tab si chiude da sé, il transcript resta su disco, e la conversazione può essere ripresa dal deck come ogni altra conversazione chiusa. Il deck risponde dopo aver verificato la fine del processo.

Il deck chiude solo una conversazione **viva**, **del progetto**, **aperta da una richiesta `spawn-task`** e **ferma**, cioè senza un turno in corso né un comando in esecuzione. Fa eccezione l'**orchestrator che ha passato le consegne**: anche quando l'orchestrator è stato aperto a mano, il deck l'ha marcato `origin: orchestrator` all'apertura del successore (`spawn-task <id del perimetro orchestrabile> orchestrator`), e il successore lo chiude. La richiesta viene rifiutata, con il motivo, quando il bersaglio è la conversazione da cui parte la richiesta stessa o ogni altra conversazione aperta a mano: queste conversazioni vengono chiuse dall'utente.

**Un'invocazione, una chiusura.** Più chiusure richiedono più invocazioni. Durante l'esecuzione della skill non vengono poste domande, non vengono chieste conferme e non viene scelto il bersaglio: la decisione è già stata presa nella conversazione da cui la skill viene invocata.

## 1. Il bersaglio

Dagli argomenti ricavi **un `sessionId`**, intero o abbreviato a un prefisso di almeno 8 caratteri esadecimali (`0a1b2c3d`). È il valore che `spawn-task` ha restituito all'apertura, nella riga `sessionId:`.

Se gli argomenti non sono un `sessionId`, ma per esempio un id di task, un nome di tab o più sessioni insieme, riporta cosa manca ed esci, senza invocare niente: la skill non risolve un nome in una sessione, e con una scelta tua verrebbe chiusa una conversazione diversa da quella chiesta.

## 2. Chiedi la chiusura

Dalla project root, esegui una chiamata sola:

```bash
loom-deck-close <sessionId>
```

Nessuna regola di permesso accompagna il comando: fuori da auto mode Claude Code chiede conferma a ogni chiusura, e questo comportamento è voluto, perché la chiusura termina un processo che non appartiene a questa conversazione.

## 3. Riporta l'esito

Riporta l'esito secondo il codice di uscita del comando, senza ritentare:

| Uscita | Esito | Cosa scrivi |
|---|---|---|
| `0` | la conversazione è stata chiusa | le righe di stdout così come sono: `sessionId`, task, processo terminato |
| `1` | il deck ha rifiutato la richiesta, il processo non è terminato in tempo, o il deck non ha risposto | il motivo da stderr, così com'è (conversazione non viva o già chiusa, prefisso ambiguo, conversazione aperta a mano e non marcata da un passaggio di consegne, conversazione al lavoro, conversazione da cui parte la richiesta, processo non terminato) |
| `2` | errore d'uso | il messaggio da stderr: il `sessionId` del passo 1 era malformato |
| `3` | nessun deck è in ascolto sul progetto | che il deck deve essere acceso sul progetto, o aggiornato: la chiusura è disponibile da `loom-deck` 0.88.0 |
| `127` | `loom-deck-close` non è stato trovato | che il deck installato è più vecchio della chiusura: `npm install -g @lamemind/loom-deck@latest` |

Una riga `⚠` in fondo allo stdout di un'uscita `0` indica che il processo è terminato ma un passo successivo non è riuscito, cioè la scrittura della marca che il bottone di restore del deck legge: riporta la riga così com'è.

Dopo un rifiuto per processo non terminato la conversazione resta aperta e al suo posto: non ritentare, e non terminarla per altre vie.
