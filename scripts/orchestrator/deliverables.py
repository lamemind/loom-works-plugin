"""
deliverables — the checklist of the deliverables of a task file, its Run Plan, and the scopes written over their ids.

The orchestrator addresses a deliverable with the number of its id, `- [ ] DLV<n> · <text>`, and never with its
position. The rules are those of `scripts/task/task-deliverables.sh`, with which `run-task` resolves a scope and checks
a deliverable: the format is in `docs/task-management-technical.md` §Il formato di un DLV.
"""

import re

CHECKBOX = re.compile(r"^- \[([ xX])\]")
DELIVERABLE_ID = re.compile(r"^- \[[ xX]\] DLV([1-9]\d*) · ")
REQUIRED_IDS = re.compile(r"^- \[[ xX]\] DLV[1-9]\d* · req (DLV[1-9]\d*(?:, DLV[1-9]\d*)*) · ")
RETIRED_LINE = re.compile(r"^Retired:(.*)$")
PLAN_IDS = re.compile(r"DLV[1-9]\d*(?:, *DLV[1-9]\d*)*")
RUN_NUMBER = re.compile(r"[1-9]\d*")
MODEL_NAME = re.compile(r"[A-Za-z0-9][A-Za-z0-9._:/@\[\]-]*")
EFFORT_LEVELS = ("low", "medium", "high", "xhigh", "max")
SPEC_PIECE = re.compile(r"([1-9]\d*)(?:-([1-9]\d*))?")


class ScopeError(ValueError):
    """A scope out of the grammar `1,3-5`: the reason, in one line."""


def id_numbers(text):
    return [int(number) for number in re.findall(r"DLV(\d+)", text)]


class Checklist:
    """The deliverables of a task file. `marks` maps the number of each id to whether it is checked, in the order of the
    file; `required` maps it to the ids it depends on; `retired` holds the retired ids; `missing_ids` counts the open deliverables without an id, which `run-task`
    refuses; `checked_count` and `total_count` include every deliverable, with or without an id."""

    def __init__(self, section=()):
        self.marks = {}
        self.required = {}
        self.retired = set()
        self.missing_ids = 0
        self.checked_count = 0
        self.total_count = 0
        for line in section:
            retired_line = RETIRED_LINE.match(line)
            if retired_line:
                self.retired.update(int(number) for number in id_numbers(retired_line.group(1)))
            checkbox = CHECKBOX.match(line)
            if checkbox is None:
                continue
            is_checked = checkbox.group(1) in "xX"
            self.total_count += 1
            self.checked_count += is_checked
            identifier = DELIVERABLE_ID.match(line)
            if identifier:
                number = int(identifier.group(1))
                self.marks[number] = is_checked
                required_ids = REQUIRED_IDS.match(line)
                self.required[number] = id_numbers(required_ids.group(1)) if required_ids else []
            elif not is_checked:
                self.missing_ids += 1

    @property
    def open_numbers(self):
        return [number for number, is_checked in self.marks.items() if not is_checked]

    @property
    def highest_number(self):
        return max([*self.marks, *self.retired], default=0)


class RunPlan:
    """The runs of `## Run Plan`, in the order of its rows: `runs` maps the number of a run to its ids. `problems` says why
    `run-task` refuses the plan, and a plan with problems is not to be followed. Without rows there is no plan, and the
    object is false."""

    def __init__(self, section, checklist):
        self.checklist = checklist
        self.runs = {}
        self.problems = []
        for line in section:
            row = line.strip()
            if row.startswith("|"):
                self.read_row([cell.strip() for cell in row[1:-1 if row.endswith("|") else None].split("|")])
        if self.runs or self.problems:
            self.check_order()

    def __bool__(self):
        return bool(self.runs or self.problems)

    def read_row(self, cells):
        if cells[0] == "Run" or re.fullmatch(r":?-+:?", cells[0]):
            return
        if not (len(cells) == 4 and RUN_NUMBER.fullmatch(cells[0]) and PLAN_IDS.fullmatch(cells[1])
                and (not cells[2] or MODEL_NAME.fullmatch(cells[2])) and (not cells[3] or cells[3] in EFFORT_LEVELS)):
            self.problems.append(f"riga malformata: {' | '.join(cells)}")
            return
        run_number = int(cells[0])
        if run_number in self.runs:
            self.problems.append(f"il run {run_number} compare due volte")
        self.runs.setdefault(run_number, []).extend(id_numbers(cells[1]))

    def check_order(self):
        executed = []
        for number in (number for numbers in self.runs.values() for number in numbers):
            if number not in self.checklist.marks:
                self.problems.append(f"DLV{number} non è nella lista")
                continue
            if number in executed:
                self.problems.append(f"DLV{number} compare due volte")
            executed.append(number)
            if not self.checklist.marks[number]:
                self.problems.extend(f"DLV{number} dipende da DLV{required}, che il piano esegue dopo"
                                     for required in self.checklist.required[number]
                                     if not self.checklist.marks.get(required) and required not in executed)
        self.problems.extend(f"DLV{number} è aperto e non è in nessun run"
                             for number in self.checklist.open_numbers if number not in executed)

    def runs_of(self, numbers):
        """The runs that contain at least one of the ids."""
        return [run_number for run_number, planned in self.runs.items() if set(planned) & set(numbers)]

    def next_numbers(self):
        """The open ids of the first run that has some, in the order of the run."""
        for planned in self.runs.values():
            open_numbers = [number for number in planned if not self.checklist.marks.get(number, True)]
            if open_numbers:
                return open_numbers
        return []


class DeliverableScope:
    """A scope as the plan writes it, `1,3-5`. A number names an id; a range selects the ids that exist between its
    ends, so a retired id inside a range is not an error."""

    def __init__(self, text):
        if not isinstance(text, str) or not text.strip():
            raise ScopeError("perimetro eseguibile vuoto")
        self.text = text
        self.named_ids = set()
        self.id_ranges = []
        for piece in (part.strip() for part in text.split(",")):
            match = SPEC_PIECE.fullmatch(piece)
            if not match:
                raise ScopeError(f"perimetro eseguibile «{text}» malformato (forma 1,3-5)")
            first, last = int(match.group(1)), int(match.group(2) or match.group(1))
            if last < first:
                raise ScopeError(f"perimetro eseguibile «{text}»: «{piece}» non è un intervallo valido")
            if match.group(2):
                self.id_ranges.append((first, last))
            else:
                self.named_ids.add(first)

    def __str__(self):
        return ",".join([*map(str, sorted(self.named_ids)), *(f"{first}-{last}" for first, last in self.id_ranges)])

    def numbers_in(self, checklist):
        """The ids of the checklist that the scope selects, in the order of the file."""
        return [number for number in checklist.marks if number in self.named_ids
                or any(first <= number <= last for first, last in self.id_ranges)]

    def unknown_ids(self, checklist):
        """The ids that the scope names and the checklist does not have, retired ids included."""
        range_ends = {last for _, last in self.id_ranges if last > checklist.highest_number}
        return sorted((self.named_ids - set(checklist.marks)) | range_ends)

    def blocked_ids(self, checklist, execution_order=()):
        """The pairs of an open id of the scope and of an open one that it requires, which the scope does not execute
        first. Without an order the ids are executed in the one of the file."""
        numbers = self.numbers_in(checklist)
        open_numbers = [number for number in (execution_order or numbers)
                        if number in numbers and not checklist.marks[number]]
        return [(number, required) for place, number in enumerate(open_numbers)
                for required in checklist.required[number]
                if not checklist.marks.get(required) and required not in open_numbers[:place]]

    def is_checked_in(self, checklist):
        """Whether every deliverable of the scope is checked. An id that the checklist does not have never is."""
        numbers = self.numbers_in(checklist)
        return bool(numbers) and not self.unknown_ids(checklist) and all(checklist.marks[number] for number in numbers)


def format_numbers(numbers):
    """[1, 3, 4, 5] → `1,3-5`, the form that `loom-deck-headless open … run` accepts."""
    pieces = []
    for number in sorted(numbers):
        if pieces and number == pieces[-1][1] + 1:
            pieces[-1][1] = number
        else:
            pieces.append([number, number])
    return ",".join(f"{first}" if first == last else f"{first}-{last}" for first, last in pieces)
