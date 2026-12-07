"""
La sezione `🚦 Segnalazioni` di un report dopo le direttive: la riga che il
comando di valutazione fa stampare sotto una segnalazione, e la lettura di chi
riceve il report.

La forma della sezione è in `docs/triage-format.md` §Le direttive.
"""

import re

SIGNAL_LINE = re.compile(r"^\s*(?:[-*]\s+)?\*\*(S\d+)\*\*\s+—.*$", re.M)
DECIDED_LINE = re.compile(r"^\s*☑\s+(?:subito|task|ignora)\s+·\s+direttiva\s", re.M)


def decided_line(exit_name, identifier):
    return f"  ☑ {exit_name} · direttiva `{identifier}`"


def signals(section):
    """Le segnalazioni della sezione, `(id, testo)`: il testo arriva fino alla
    segnalazione successiva."""
    lines = list(SIGNAL_LINE.finditer(section))
    ends = [line.start() for line in lines[1:]] + [len(section)]
    return [(line.group(1), section[line.start():end]) for line, end in zip(lines, ends)]


def decided_by_directive(text):
    return bool(DECIDED_LINE.search(text))
