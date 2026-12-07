"""
La sede delle direttive del triage: dove si trova, quali record sono validi e
quali sono attivi.

Il contratto è `triage/directives-contract.md` di factory: il codice ne legge in
esecuzione i soli record della sede. Una direttiva è un file, il nome del file
è l'id, e un record non viene mai modificato: una correzione o una revoca è un
record nuovo che nomina il vecchio in `Supersedes`.

Chi legge la sede salta il record malformato e lo nomina nel report. Il
`Supersedes` di un record malformato rende comunque inattivi i record che
nomina: se la revoca contiene un refuso, la segnalazione in più all'umano costa
meno di una decisione presa con una regola revocata.

Il modulo importa solo la libreria standard.
"""

import os
import re

ROOT_VARIABLE = "TRIAGE_DIRECTIVES_ROOT"
HOME_LINK = ".triage-directives"

FIELDS = ("Trigger", "Territory", "Detection", "Action", "Words", "Session", "Date", "Confirmation",
          "Confirmation session", "Confirmation date", "Supersedes")
RULE_FIELDS = ("Trigger", "Territory", "Detection", "Confirmation", "Confirmation session", "Confirmation date")
EXITS = ("subito", "task", "ignora")
SIGNAL_VALUES = {"severity": ("alta", "media", "bassa"), "simplicity": ("alta", "media", "bassa"),
                 "blocking": ("sì", "no")}

RECORD_ID = re.compile(r"^\d{4}-\d{2}-\d{2}-\d{4}-[a-z0-9]+(?:-[a-z0-9]+)*$")
FIELD_LINE = re.compile(r"^- \*\*([^*]+)\*\*:(.*)$")
MOMENT = re.compile(r"^\d{4}-\d{2}-\d{2} \d{2}:\d{2}$")
NAME = r"[A-Za-z0-9][A-Za-z0-9._-]*"
TERRITORY = re.compile(rf"^(?:all|project:{NAME}|subtree:{NAME}/{NAME}|node:{NAME}/{NAME})$")
EQUALITY = re.compile(r"^(\S+) = (\S+)$")


class Malformed(Exception):
    """Il record viola una regola del contratto; il messaggio nomina la regola."""


class Directive:
    def __init__(self, identifier, label, fields):
        self.id = identifier
        self.label = label
        self.fields = fields
        self.detection = fields.get("Detection", "")
        self.territory = fields["Territory"].split(", ") if "Territory" in fields else []
        self.action, self.exits = split_action(fields["Action"])

    @property
    def words(self):
        return self.fields["Words"]

    @property
    def trigger(self):
        return self.fields.get("Trigger", "")

    @property
    def conditions(self):
        """Le uguaglianze del trigger di una direttiva `mechanical`:
        `{field della segnalazione: valore}`."""
        return dict(EQUALITY.match(part).groups() for part in self.trigger.split(" and "))

    def breadth(self, node, ancestors):
        """L'ampiezza della direttiva per un nodo: quella dell'elemento più
        stretto del `Territory` che lo contiene, `None` se nessuno lo contiene.
        Le ampiezze si confrontano fra loro, e la minore è la più stretta.

        `node` e gli `ancestors`, dal più vicino, sono coppie `(progetto, id)`."""
        lineage = [node, *ancestors]
        found = []
        for element in self.territory:
            kind, _, place = element.partition(":")
            if kind == "all":
                found.append((3, 0))
            elif kind == "project":
                if place == node[0]:
                    found.append((2, 0))
            elif tuple(place.split("/")) in lineage:
                distance = lineage.index(tuple(place.split("/")))
                if kind == "subtree":
                    found.append((1, distance))
                elif distance == 0:
                    found.append((0, 0))
        return min(found, default=None)


class Seat:
    """Una lettura della sede. `path` è vuoto quando la sede non è dichiarata:
    in quel caso non ci sono direttive e non c'è niente da segnalare.
    `unreachable` è vero quando la sede è dichiarata e la cartella non si legge."""

    def __init__(self, path="", unreachable=False):
        self.path = path
        self.unreachable = unreachable
        self.records = {}
        self.malformed = []
        self.superseded = set()

    @property
    def absent(self):
        return not self.path

    def active(self):
        """Le direttive attive, dalla più vecchia: l'id comincia con la data."""
        return [self.records[identifier] for identifier in sorted(self.records)
                if identifier not in self.superseded]

    def warnings(self):
        """Ciò che il report deve dire della sede: che non si legge, e quali
        record non vengono applicati."""
        if self.unreachable:
            return [f"la sede delle direttive è dichiarata ma non si legge: {self.path}"]
        return [f"il record `{name}` delle direttive non viene applicato: {rule}" for name, rule in self.malformed]

    def mechanical(self):
        return [directive for directive in self.active() if directive.detection == "mechanical"]

    def judgment_for(self, project, node):
        """Le direttive `judgment` attive radicate nel nodo `node` del progetto
        `project`."""
        territory = [f"subtree:{project}/{node}"]
        return [directive for directive in self.active()
                if directive.detection == "judgment" and directive.territory == territory]


def seat_path():
    """Il path della sede: la variabile, poi il symlink nella home; stringa
    vuota se mancano entrambi. Il symlink conta anche quando è rotto: chi lo ha
    creato si aspetta le direttive, e la sua rottura va detta."""
    declared = os.environ.get(ROOT_VARIABLE)
    if declared:
        return declared
    link = os.path.join(os.path.expanduser("~"), HOME_LINK)
    return link if os.path.lexists(link) else ""


def split_action(value):
    """`(azione, uscite)` di un `Action`; le uscite solo con `decide`."""
    if value in ("interpella", "revoke"):
        return value, []
    if not value.startswith("decide: "):
        raise Malformed("`Action` non è `decide: <uscita>`, `interpella` né `revoke`")
    exits = value[len("decide: "):].split(", ")
    for name in exits:
        if name not in EXITS:
            raise Malformed(f"`Action` nomina un'uscita che non esiste: «{name}»")
    if len(set(exits)) != len(exits):
        raise Malformed("`Action` nomina due volte la stessa uscita")
    return "decide", exits


def check_mechanical_trigger(trigger):
    seen = set()
    for part in trigger.split(" and "):
        equality = EQUALITY.match(part)
        if not equality:
            raise Malformed(f"`Trigger`: «{part}» non è un'uguaglianza `<field> = <valore>`")
        field, value = equality.groups()
        if value not in SIGNAL_VALUES.get(field, ()):
            raise Malformed(f"`Trigger`: «{part}» è fuori dal vocabolario dei field della segnalazione")
        if field in seen:
            raise Malformed(f"`Trigger`: il field `{field}` compare due volte")
        seen.add(field)


def check_rule(fields, action, exits):
    """Le regole di una direttiva che decide o interpella."""
    detection = fields["Detection"]
    if detection not in ("mechanical", "judgment"):
        raise Malformed("`Detection` non è `mechanical` né `judgment`")
    elements = fields["Territory"].split(", ")
    for element in elements:
        if not TERRITORY.match(element):
            raise Malformed(f"`Territory`: «{element}» non è un elemento ammesso")
    if not MOMENT.match(fields["Confirmation date"]):
        raise Malformed("`Confirmation date` non ha la forma YYYY-MM-DD HH:MM")
    if detection == "mechanical":
        check_mechanical_trigger(fields["Trigger"])
        if action == "decide" and len(exits) != 1:
            raise Malformed("una direttiva `mechanical` nomina una sola uscita")
        return
    if action == "interpella":
        raise Malformed("`interpella` è ammesso solo con `mechanical`")
    if len(elements) != 1 or not elements[0].startswith("subtree:"):
        raise Malformed("una direttiva `judgment` ha un `Territory` di un solo elemento `subtree:`")


def read_fields(lines):
    """`(label, field)` dalle righe di un record, nell'ordine del contratto."""
    if not lines or not lines[0].startswith("# ") or not lines[0][2:].strip():
        raise Malformed("la riga 1 non è la label `# <label>`")
    fields = {}
    position = -1
    for line in lines[1:]:
        if not line.strip():
            continue
        match = FIELD_LINE.match(line)
        if not match:
            raise Malformed("il record contiene righe che non sono field")
        name, value = match.group(1), match.group(2).strip()
        if name not in FIELDS:
            raise Malformed(f"il field `{name}` non esiste")
        if FIELDS.index(name) <= position:
            raise Malformed(f"il field `{name}` è ripetuto o fuori dall'ordine canonico")
        if not value:
            raise Malformed(f"il field `{name}` è vuoto")
        position = FIELDS.index(name)
        fields[name] = value
    return lines[0][2:].strip(), fields


def parse_record(identifier, lines, known):
    """La `Directive` di un record; `known` sono gli id che la sede contiene."""
    if not RECORD_ID.match(identifier):
        raise Malformed("il nome del file non segue `YYYY-MM-DD-HHMM-<slug>.md`")
    label, fields = read_fields(lines)
    for name in ("Action", "Words", "Session", "Date"):
        if name not in fields:
            raise Malformed(f"manca il field `{name}`")
    if not MOMENT.match(fields["Date"]):
        raise Malformed("`Date` non ha la forma YYYY-MM-DD HH:MM")
    action, exits = split_action(fields["Action"])
    for name in RULE_FIELDS:
        if action == "revoke" and name in fields:
            raise Malformed(f"una revoca non contiene il field `{name}`")
        if action != "revoke" and name not in fields:
            raise Malformed(f"manca il field `{name}`")
    if action == "revoke" and "Supersedes" not in fields:
        raise Malformed("una revoca nomina in `Supersedes` i record revocati")
    for superseded in supersedes_of(lines):
        if superseded not in known:
            raise Malformed(f"`Supersedes` nomina un record che non esiste: «{superseded}»")
    if action != "revoke":
        check_rule(fields, action, exits)
    return Directive(identifier, label, fields)


def supersedes_of(lines):
    """Gli id di `Supersedes`, letti anche da un record malformato."""
    for line in lines:
        match = FIELD_LINE.match(line)
        if match and match.group(1) == "Supersedes":
            return [name for name in (part.strip() for part in match.group(2).split(",")) if name]
    return []


def read_seat():
    path = seat_path()
    if not path:
        return Seat()
    try:
        names = sorted(name for name in os.listdir(path) if not name.startswith("."))
    except OSError:
        return Seat(path, unreachable=True)
    seat = Seat(path)
    known = {name[:-3] for name in names if name.endswith(".md")}
    for name in names:
        identifier = name[:-3] if name.endswith(".md") else ""
        try:
            with open(os.path.join(path, name), encoding="utf-8") as record_handle:
                lines = record_handle.read().splitlines()
        except (OSError, UnicodeDecodeError):
            seat.malformed.append((name, "il file non si legge come testo UTF-8"))
            continue
        seat.superseded.update(other for other in supersedes_of(lines) if other != identifier)
        try:
            seat.records[identifier] = parse_record(identifier, lines, known)
        except Malformed as violation:
            seat.malformed.append((name, str(violation)))
    return seat
