#!/usr/bin/env bash
# loom-works — inietta la task attiva nel CONTESTO del modello (hook SessionStart).
#
# Fonte unica: $LOOM_TASK, il binding di sessione (N sessioni parallele nello stesso
# worktree, una task ciascuna). Senza $LOOM_TASK non inietta niente: una sessione
# aperta senza binding lavora sulla task che nomina per argomento, e nessun file del
# worktree fa da ripiego.
#
# stdout -> additionalContext: SessionStart inietta lo stdout dell'hook nel prompt 1x
# alla nascita della sessione. E' l'UNICO iniettore della task.
#
# Budget (T40): Claude Code ha un cap di 10.000 CHAR (non byte) per comando hook;
# oltre soglia l'output viene SOSTITUITO da anteprima ~2KB + path -> mutilazione
# silenziosa. Fill greedy per priorita', stop al primo che non entra:
#   - cappello + filepath + Description: sempre presenti. Una Description che da
#     sola sfora il budget si tronca a riga intera, e nient'altro entra: un'epica
#     o una lista custom riscritte dai checkpoint crescono fin li', e senza il taglio
#     il payload intero oltre il cap arriverebbe mutilato al modello (e
#     check-injection-budget.sh fermerebbe ogni publish del plugin)
#   - sezioni canoniche in ordine di priorita' finche' il totale sta nel budget
#   - sezioni non canoniche: mai iniettate
#   - marcatore finale: elenco sezioni omesse + path per recupero via Read
#
# Robustezza: nessun set -e (un task mancante NON deve rompere la sessione); sempre exit 0.

BUDGET=9800    # soglia operativa (T40/D4), sotto il cap reale 10k
RESERVE=400    # quota del budget riservata al marcatore di omissione

proj="${CLAUDE_PROJECT_DIR:-$PWD}"
id="${LOOM_TASK:-}"
src="\$LOOM_TASK=${id}"
f=""

if [ -n "$id" ]; then
  for root in runtime docs; do
    f="$(ls "$proj/$root"/tasks/"${id}"-*.md 2>/dev/null | head -1)"
    [ -n "$f" ] && break
  done
fi

if [ -n "$f" ] && [ -f "$f" ]; then
  awk -v budget="$BUDGET" -v reserve="$RESERVE" -v src="$src" -v path="$f" '
  function canon(h,   n) {
    n = tolower(h)
    sub(/^[ \t]+/, "", n)
    if (n ~ /^description/)         return "Description"
    if (n ~ /^acceptance/)          return "Acceptance Criteria"
    if (n ~ /^deliverables/)        return "Deliverables Checklist"
    if (n ~ /^materiale/)           return "Materiale"
    if (n ~ /^decision/)            return "Decisions"
    if (n ~ /^dependenc/)           return "Dependencies"
    if (n ~ /^implementation note/) return "Implementation Notes"
    if (n ~ /^testing note/)        return "Testing Notes"
    if (n ~ /^doc impact/)          return "Doc Impact"
    if (n ~ /^prod validation/)     return "Prod Validation"
    if (n ~ /^progress log/)        return "Progress Log"
    return ""
  }
  # Il marcatore finale: cosa manca, e dove leggerlo per intero.
  function marker(om, trunc) {
    if (trunc)
      return sprintf("\n_[budget di iniezione: %d caratteri] Description troncata%s. Il contenuto integrale si trova nel file indicato sopra e va letto con Read quando serve._\n", budget, (om != "" ? "; sezioni omesse: " om : ""))
    return sprintf("\n_[budget di iniezione: %d caratteri] Sezioni omesse: %s. Il contenuto integrale si trova nel file indicato sopra e va letto con Read quando serve._\n", budget, om)
  }
  BEGIN {
    nsec = 0
    nprio = split("Acceptance Criteria|Deliverables Checklist|Materiale|Decisions|Dependencies|Implementation Notes|Testing Notes|Doc Impact|Prod Validation|Progress Log", prio, "|")
  }
  /^## / {
    nsec++
    name[nsec] = substr($0, 4)
    body[nsec] = $0 "\n"
    next
  }
  {
    if (nsec == 0) header = header $0 "\n"
    else body[nsec] = body[nsec] $0 "\n"
  }
  END {
    out = "## Task attiva di questa sessione\n\n"
    # \047 scrive un apostrofo: il programma awk sta fra apici singoli.
    out = out "_Iniettata all\047evento SessionStart (loom-works), risolta via " src "._\n"
    out = out "_File completo: " path "_\n\n"
    out = out header

    # Description: imprescindibile, entra sempre per prima
    desc = 0
    for (i = 1; i <= nsec; i++)
      if (canon(name[i]) == "Description") {
        used[i] = 1
        if (length(out) + length(body[i]) <= budget - reserve) out = out body[i]
        else desc = i
      }

    # Description oltre il budget: si taglia a riga intera, col marcatore misurato
    # e non stimato (la lista delle omesse qui è lunga quanto le sezioni del file).
    # Il taglio sull ultimo a-capo resta pulito anche dove length() conta
    # byte (awk senza locale UTF-8): la riga finisce sempre su un carattere intero.
    if (desc) {
      om = ""
      for (i = 1; i <= nsec; i++)
        if (i != desc) om = om (om == "" ? "" : ", ") name[i]
      tail = marker(om, 1)
      room = budget - length(out) - length(tail)
      piece = substr(body[desc], 1, (room > 0 ? room : 0))
      for (k = length(piece); k > 0 && substr(piece, k, 1) != "\n"; k--) ;
      if (k > 0) piece = substr(piece, 1, k)
      printf "%s%s%s", out, piece, tail
      exit
    }

    # greedy per priorita, stop al primo che non entra
    stopped = 0
    for (p = 1; p <= nprio && !stopped; p++) {
      for (i = 1; i <= nsec; i++) {
        if (used[i] || canon(name[i]) != prio[p]) continue
        if (length(out) + length(body[i]) <= budget - reserve) {
          out = out body[i]
          used[i] = 1
        } else {
          stopped = 1
          break
        }
      }
    }

    # omissioni = canoniche non entrate + non canoniche (mai iniettate)
    om = ""
    for (i = 1; i <= nsec; i++)
      if (!used[i]) om = om (om == "" ? "" : ", ") name[i]

    printf "%s", out
    if (om != "") printf "%s", marker(om, 0)
  }
  ' "$f"
fi

exit 0
