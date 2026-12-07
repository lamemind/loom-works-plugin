"""
La catena degli antenati di una task: il campo `**Parent Task**`, seguito di
task file in task file anche negli altri repo.

Contratto: `triage/directives-contract.md` di factory, §La catena degli
antenati. Un riferimento si legge nel progetto del file che lo contiene, e il
progetto di `<id>·T<n>` si risolve col registro dei progetti (`task_refs`). La
catena finisce alla task senza parent, oppure si ferma alla task il cui parent
non si può leggere: in quel caso vale la parte letta, e chi la usa nomina
l'arresto nel report.
"""

import os
import re

import orchestrator_common
import task_refs

PARENT_FIELD = re.compile(r"^\s*-?\s*\*\*Parent Task\*\*:[ \t]*(.*)$")
LEADING_REFERENCE = re.compile(r"^((?:[A-Za-z0-9][A-Za-z0-9._-]*·)?T\d+)(?!\w)")


class Chain:
    """`node` e `ancestors` sono riferimenti nella forma di `Repos.normalize`,
    dall'antenato più vicino. `stop` è `(task, riferimento, motivo)` quando la
    catena si è fermata prima della root, `None` altrimenti."""

    def __init__(self, node):
        self.node = node
        self.ancestors = []
        self.stop = None


def parent_field(path):
    """Il valore di `**Parent Task**` del task file, stringa vuota se manca."""
    with open(path, encoding="utf-8", errors="replace") as task_handle:
        for line in task_handle:
            match = PARENT_FIELD.match(line.rstrip("\r\n"))
            if match:
                return match.group(1).strip()
    return ""


def unresolved_reason(project):
    directory = orchestrator_common.load_projects().get(project)
    if directory is None:
        return f"il registro dei progetti non conosce «{project}»"
    return f"la cartella registrata per «{project}» non dichiara quell'id: {directory}"


def stop_warning(repos, chain):
    """La riga del report su una catena interrotta, stringa vuota se la catena
    è arrivata alla root."""
    if chain.stop is None:
        return ""
    node, reference, reason = chain.stop
    return f"la catena degli antenati si ferma a {repos.qualify(node)}, parent «{reference}»: {reason}"


def read_chain(repos, task):
    """La catena di `task`, `T<n>` del progetto di `repos`; `None` se il suo
    task file non c'è."""
    chain = Chain(task)
    current = task
    path = repos.find_task_file(task)
    if path is None:
        return None
    while True:
        try:
            value = parent_field(path)
        except OSError:
            value = ""
            chain.stop = (current, os.path.basename(path), "il task file non si legge")
        if not value:
            return chain
        leading = LEADING_REFERENCE.match(value)
        if not leading:
            chain.stop = (current, value, "il riferimento non ha la forma T<n> né <id>·T<n>")
            return chain
        parent = repos.normalize(leading.group(1), task_refs.project_of(current))
        if parent == task or parent in chain.ancestors:
            chain.stop = (current, leading.group(1), "il parent compare già nella catena")
            return chain
        if not repos.resolves(parent):
            chain.stop = (current, leading.group(1), unresolved_reason(task_refs.project_of(parent)))
            return chain
        path = repos.find_task_file(parent)
        if path is None:
            chain.stop = (current, leading.group(1),
                          f"il task file del parent non si trova in {repos.root_of(parent)}")
            return chain
        chain.ancestors.append(parent)
        current = parent
