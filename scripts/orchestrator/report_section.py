"""
La sezione `🚦 Segnalazioni` di un report dopo le direttive: la riga che il
comando di valutazione fa stampare sotto una segnalazione, la lettura di chi
riceve il report e la parte che spetta alla session di un antenato.

La forma della sezione è in `docs/triage-format.md` §Le direttive.
"""

import re

SIGNAL_LINE = re.compile(r"^\s*(?:[-*]\s+)?\*\*(S\d+)\*\*\s+—.*$", re.M)
DECIDED_LINE = re.compile(r"^\s*☑\s+(?:subito|task|ignora)\s+·\s+direttiva\s", re.M)
DECIDED_LABEL = "Decise dalle tue direttive:"
TABLE_ROW = re.compile(r"^\|\s*(S\d+)\b")
# Le segnalazioni che arrivano all'utente senza passare da un antenato né da chi
# guida il passo. `decisa` è l'uscita di una direttiva che la session del report
# non è riuscita a eseguire, e la riga la scrive l'agente.
USER_REASON = re.compile(r"^\s*motivo:\s*(?:reserved|interpella|decisa)\b", re.M)


def decided_line(exit_name, identifier):
    return f"  ☑ {exit_name} · direttiva `{identifier}`"


def reason_line(kind, identifiers):
    """La riga sotto una segnalazione che le direttive lasciano aperta."""
    names = ", ".join(f"`{identifier}`" for identifier in identifiers)
    explanation = {"uncovered": "nessuna direttiva la decide",
                   "conflict": f"direttive in contrasto: {names}",
                   "interpella": f"la direttiva {names} la lascia a te",
                   "reserved": "la decisione spetta a te"}[kind]
    return f"  motivo: {kind}, {explanation}"


def signals(section):
    """Le segnalazioni della sezione, `(id, testo)`: il testo arriva fino alla
    segnalazione successiva."""
    lines = list(SIGNAL_LINE.finditer(section))
    ends = [line.start() for line in lines[1:]] + [len(section)]
    return [(line.group(1), section[line.start():end]) for line, end in zip(lines, ends)]


def decided_by_directive(text):
    return bool(DECIDED_LINE.search(text))


def for_ancestor(section):
    """La sezione con le sole segnalazioni che un antenato può decidere, stringa
    vuota se non ne resta nessuna: ne escono quelle che una direttiva ha già
    deciso, che l'antenato farebbe eseguire due volte, e quelle che spettano
    all'utente."""
    found = signals(section)
    excluded = {signal for signal, text in found if decided_by_directive(text) or USER_REASON.search(text)}
    if not excluded:
        return section
    if all(signal in excluded for signal, _ in found):
        return ""
    kept = []
    skipping = False
    for line in section.splitlines():
        start = SIGNAL_LINE.match(line)
        if start:
            skipping = start.group(1) in excluded
        elif not line.strip():
            skipping = False
        row = TABLE_ROW.match(line)
        if not skipping and not (row and row.group(1) in excluded) and line.strip() != DECIDED_LABEL:
            kept.append(line)
    return "\n".join(kept) + "\n"
