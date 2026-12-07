#!/usr/bin/env bash
# Inietta la riga dell'ORGANIGRAMMA nel contesto di una conversazione
# aperta da un orchestrator (hook SessionStart).
#
# stdout -> additionalContext, come ogni entry SessionStart.
#
# Una conversazione aperta dall'orchestrator non sa di esserlo. Se pone una domanda con
# AskUserQuestion l'orchestrator non la puo' chiudere: un messaggio di un'altra sessione
# non risponde a un AskUserQuestion aperto, e la domanda resta ferma nella tab
# finche' l'utente non ci va. La riga dice alla sessione dove sta e dove vanno le
# domande: in chat, a fine turno, dove l'orchestrator le legge dopo l'evento `turno
# finito` del monitor. Il divieto vero lo fa l'hook PreToolUse
# (`deny-ask-orchestrator.sh`): un'istruzione nel prompt il modello la puo' dimenticare,
# l'hook no.
#
# LA RIGA C'E' SOLO CON LOOM_ORCHESTRATOR. La mette il deck, e solo a uno spawn chiesto da
# un orchestrator (`loom-deck-spawn --orchestrator`, `loom-deck-headless open|reply --orchestrator`);
# nessun figlio la eredita dal processo padre. Senza la variabile lo script non
# stampa niente: una conversazione aperta a mano non riceve nessuna riga.
#
# IL VALORE E' L'ID DEL PERIMETRO ORCHESTRABILE E BASTA (`T<numero>`), non la sessione
# dell'orchestrator: la sessione che fa da orchestrator cambia a un passaggio di
# consegne, l'id no. Nel repo di un membro di un altro repo il valore porta l'id
# del progetto del perimetro, `<id>·T<numero>`: un `T<numero>` nudo li' nominerebbe
# una task del repo del membro. Un valore fuori da queste due forme non stampa
# niente: il testo entra nel contesto, e un valore arbitrario non deve diventare
# una riga che il modello legge come istruzione.
#
# DUE RIGHE FISSE per lo script del flusso (`scripts/orchestrator/flow_turns.py`):
# a fine turno lo script legge il testo finale prima dell'orchestrator, e da'
# un passo per chiuso solo sulle righe che riconosce. `❓ Domanda per
# l'orchestrator` dice che il turno chiede qualcosa anche quando chiude con la
# riga fissa di un report; `✅ Risposte registrate` chiude il turno che ha
# scritto gli scenari delle risposte alle segnalazioni, che nessuna skill chiude
# con una riga sua. Senza le due righe lo script
# sveglierebbe l'orchestrator, che e' il ripiego e non un guasto.
#
# Entry PROPRIA e non una sezione di inject-task.sh: quella satura il budget sui
# task file grandi (il cap e' per comando, non per sessione), e la riga deve
# arrivare intera anche quando la task arriva troncata.
#
# NESSUN SOTTOPROCESSO: in un turno headless SessionStart scatta a ogni `--resume`,
# cioe' a ogni risposta dell'orchestrator, e in Git Bash su Windows l'avvio di un
# sottoprocesso e' lento. Il controllo della forma e la stampa sono builtin di bash.
#
# Robustezza: nessun set -e, sempre exit 0 — una riga che non arriva non deve
# rompere la sessione.

orchestrator="${LOOM_ORCHESTRATOR:-}"
identity_re='^([A-Za-z0-9][A-Za-z0-9._-]*·)?T[0-9]+$'
[[ "$orchestrator" =~ $identity_re ]] || exit 0

printf '%s\n' \
  "## Organigramma — conversazione aperta dall'orchestrator di ${orchestrator}" \
  "" \
  "Questa conversazione è stata aperta dall'orchestrator di ${orchestrator}: scrivi le domande in chat a fine turno, e l'orchestrator le legge e ti risponde. Non usare \`AskUserQuestion\`: l'orchestrator non risponde alle domande poste con quello strumento, e in questa conversazione l'uso dello strumento viene negato." \
  "" \
  "Il testo finale di ogni turno viene letto prima da uno script, che vi riconosce due righe fisse. Quando il turno termina con una domanda, scrivi la riga \`❓ Domanda per l'orchestrator\` in testa al testo finale, anche quando il testo finale termina con il report di una skill. Quando nel turno hai registrato le risposte alle segnalazioni — cioè hai scritto e committato gli scenari —, nessuna segnalazione resta all'utente e non hai altre domande, scrivi la riga \`✅ Risposte registrate\` in fondo al testo finale."
exit 0
