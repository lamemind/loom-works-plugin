"""
escalation — le segnalazioni di una task scalate all'antenato che può deciderle.

L'antenato che decide è il più vicino alla task, lungo la catena dei
`**Parent Task**`, fra quelli che hanno nella sede delle direttive una
direttiva `judgment` attiva radicata in sé. La task stessa è esclusa: la
session che ha prodotto le segnalazioni non le decide. Contratto:
`triage/directives-contract.md` di factory; il lato loom-works è
`docs/escalation-format.md`.

Uso:
  python -I escalation.py [--project-root <root>] parent <TaskID>

`parent` stampa l'antenato che decide e le sue direttive, e non scrive niente:

  NODE=<id>·T<n>                  la task, col progetto
  SEAT=<path> | assente           la sede delle direttive
  WARN|<testo>                    una riga da riportare nel report
  CHAIN=<id>·T<n> <id>·T<n> …     gli antenati letti, dal più vicino
  PARENT=<id>·T<n> | nessuno      l'antenato che decide
  PARENT_ROOT=<cartella>          il suo repo
  DIRECTIVE=<id>                  una direttiva, con le quattro righe sotto;
                                  si ripetono per ogni direttiva dell'antenato
  LABEL= · TRIGGER= · EXITS= · WORDS=

Exit: 0 antenato trovato · 3 nessun antenato con una direttiva · 1 errore d'uso
o task file mancante.
"""

import argparse
import os
import sys

sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import ancestors  # noqa: E402  (dopo l'aggiunta della cartella a sys.path)
import directives  # noqa: E402
import orchestrator_common  # noqa: E402
import task_refs  # noqa: E402

# Le uscite che loom-works registra: una direttiva può nominare anche lo
# scarto, che qui non esiste.
EXITS = ("subito", "task", "ignora")
NO_PARENT = 3


class Decider:
    """L'antenato che decide le segnalazioni di una task, o la sua assenza
    (`reference` vuoto), con ciò che la ricerca ha letto."""

    def __init__(self, node, seat):
        self.node = node
        self.seat = seat
        self.chain = []
        self.reference = ""
        self.root = ""
        self.task = ""
        self.directives = []
        self.warnings = []


def usable_exits(directive):
    return [name for name in directive.exits if name in EXITS]


def qualified(repos, reference):
    """`<id>·T<n>`, anche per una task del progetto stesso."""
    if task_refs.project_of(reference):
        return reference
    return f"{repos.own}{task_refs.SEPARATOR}{reference}" if repos.own else reference


def find_decider(project_root, task):
    """Il `Decider` di `task`; `None` se il suo task file non c'è."""
    repos = task_refs.Repos(project_root)
    chain = ancestors.read_chain(repos, task)
    if chain is None:
        return None
    seat = directives.read_seat()
    decider = Decider(qualified(repos, task), seat)
    decider.chain = [qualified(repos, reference) for reference in chain.ancestors]
    if seat.absent:
        return decider
    if seat.unreachable:
        decider.warnings.append(f"la sede delle direttive è dichiarata ma non si legge: {seat.path}")
        return decider
    for name, rule in seat.malformed:
        decider.warnings.append(f"il record `{name}` delle direttive non viene applicato: {rule}")
    if chain.stop is not None:
        node, reference, reason = chain.stop
        decider.warnings.append(f"la catena degli antenati si ferma a {qualified(repos, node)}, "
                                f"parent «{reference}»: {reason}")
    for reference in chain.ancestors:
        name = qualified(repos, reference)
        project, number = task_refs.project_of(name), task_refs.task_number(name)
        declared = seat.judgment_for(project, number) if project else []
        if not declared:
            continue
        for directive in declared:
            if not usable_exits(directive):
                decider.warnings.append(f"la direttiva `{directive.id}` nomina solo lo scarto, "
                                        "che loom-works non registra")
        usable = [directive for directive in declared if usable_exits(directive)]
        # Un antenato più lontano non decide al posto del più vicino: senza
        # uscite usabili le segnalazioni restano all'umano.
        if usable:
            decider.reference, decider.task = name, number
            decider.root, decider.directives = repos.root_of(reference), usable
        break
    return decider


def print_decider(decider):
    print(f"NODE={decider.node}")
    print(f"SEAT={decider.seat.path or 'assente'}")
    for warning in decider.warnings:
        print(f"WARN|{warning}")
    print(f"CHAIN={' '.join(decider.chain)}")
    print(f"PARENT={decider.reference or 'nessuno'}")
    if not decider.reference:
        return
    print(f"PARENT_ROOT={decider.root}")
    for directive in decider.directives:
        print(f"DIRECTIVE={directive.id}")
        print(f"LABEL={directive.label}")
        print(f"TRIGGER={directive.trigger}")
        print(f"EXITS={', '.join(usable_exits(directive))}")
        print(f"WORDS={directive.words}")


def command_parent(project_root, task):
    decider = find_decider(project_root, task)
    if decider is None:
        print(f"ERROR: task file di {task} non trovato in {project_root}", file=sys.stderr)
        return 1
    print_decider(decider)
    return 0 if decider.reference else NO_PARENT


def parse_arguments():
    parser = argparse.ArgumentParser(description="Le segnalazioni di una task scalate all'antenato che decide")
    parser.add_argument("--project-root", default="",
                        help="default: la prima cartella sopra la corrente con .claude/loom-works.json")
    subcommands = parser.add_subparsers(dest="command", required=True)
    parent_parser = subcommands.add_parser("parent")
    parent_parser.add_argument("task", help="l'id della task che ha prodotto le segnalazioni")
    return parser.parse_args()


def main():
    orchestrator_common.setup_stdout()
    arguments = parse_arguments()
    project_root = os.path.abspath(arguments.project_root) if arguments.project_root \
        else orchestrator_common.find_project_root(os.getcwd())
    match = task_refs.REFERENCE.match(arguments.task)
    task = task_refs.Repos(project_root).normalize(arguments.task) if match else None
    if task is None or task_refs.project_of(task):
        print(f"ERROR: id task malformato: '{arguments.task}' (atteso T<numero> del progetto)", file=sys.stderr)
        return 1
    return command_parent(project_root, task)


if __name__ == "__main__":
    sys.exit(main())
