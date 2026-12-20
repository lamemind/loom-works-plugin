"""
deliverables — the checklist of the deliverables of a task file, and the scopes written over their ids.

The orchestrator addresses a deliverable with the number of its id, `- [ ] DLV<n> · <text>`, and never with its
position. The rules are those of `scripts/task/task-deliverables.sh`, with which `run-task` resolves a scope and checks
a deliverable: the format is in `docs/task-management-technical.md` §Il formato di un DLV.
"""

import re

CHECKBOX = re.compile(r"^- \[([ xX])\]")
DELIVERABLE_ID = re.compile(r"^- \[[ xX]\] DLV([1-9]\d*) · ")
RETIRED_LINE = re.compile(r"^Retired:(.*)$")
SPEC_PIECE = re.compile(r"([1-9]\d*)(?:-([1-9]\d*))?")


class ScopeError(ValueError):
    """A scope out of the grammar `1,3-5`: the reason, in one line."""


class Checklist:
    """The deliverables of a task file. `marks` maps the number of each id to whether it is checked, in the order of the
    file; `retired` holds the retired ids; `missing_ids` counts the open deliverables without an id, which `run-task`
    refuses; `checked_count` and `total_count` include every deliverable, with or without an id."""

    def __init__(self, section=()):
        self.marks = {}
        self.retired = set()
        self.missing_ids = 0
        self.checked_count = 0
        self.total_count = 0
        for line in section:
            retired_line = RETIRED_LINE.match(line)
            if retired_line:
                self.retired.update(int(number) for number in re.findall(r"DLV(\d+)", retired_line.group(1)))
            checkbox = CHECKBOX.match(line)
            if checkbox is None:
                continue
            is_checked = checkbox.group(1) in "xX"
            self.total_count += 1
            self.checked_count += is_checked
            identifier = DELIVERABLE_ID.match(line)
            if identifier:
                self.marks[int(identifier.group(1))] = is_checked
            elif not is_checked:
                self.missing_ids += 1

    @property
    def open_numbers(self):
        return [number for number, is_checked in self.marks.items() if not is_checked]

    @property
    def highest_number(self):
        return max([*self.marks, *self.retired], default=0)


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
