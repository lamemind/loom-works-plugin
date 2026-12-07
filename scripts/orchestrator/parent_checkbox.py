"""
parent_checkbox — la casella che segnala la chiusura di una task, quando il
`**Parent Task**` della task nomina una task di un altro repo.

Contratto: `docs/perimeter-format.md` §La parentela fra repo. Il checkpoint che
chiude la task non scrive nel repo del parent: questo script cerca la casella
in sola lettura e stampa la frase con cui il report dice chi la spunta.

Uso:
  python -I parent_checkbox.py [--project-root <root>] <TaskID>

Una skill passa da `scripts/task/parent-checkbox.sh`, che trova l'interprete.

Stampa:

  NODE=<id>·T<n>                  la task, col progetto
  PARENT=<riferimento>            il parent, come lo nomina il task file
  OUTCOME=epica                   il parent è un'epica e contiene la casella:
                                  la spunta il suo checkpoint-perimeter
          a-mano                  la casella sta altrove nella catena degli
                                  antenati, o in un parent che non è un'epica:
                                  nessun componente la spunta
          non-trovata             nessun antenato letto contiene la casella
          non-registrato          il registro dei progetti non risolve il
                                  progetto del parent
  CHECKBOX=<path>:<riga>          la casella, quando è stata trovata
  REPORT|<frase>                  la frase del report, da copiare com'è

Exit: 0 · 1 errore d'uso, task file mancante, parent assente o di questo repo.
"""

import argparse
import os
import re
import sys

sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import ancestors  # noqa: E402  (dopo l'aggiunta della cartella a sys.path)
import orchestrator_common  # noqa: E402
import task_refs  # noqa: E402

SECTION = "acceptance criteria"


class Checkbox:
    """Una casella trovata: l'antenato che la contiene, il suo file, la riga
    contata da 1 e se la casella è già spuntata."""

    def __init__(self, reference, path, line, checked):
        self.reference = reference
        self.path = path
        self.line = line
        self.checked = checked


def checkbox_pattern(project, number, own_repo):
    """La riga di una casella: il riferimento alla task apre il testo, perché un
    riferimento più avanti è di un criterio che cita la task. Spazi attorno al
    `·`, backtick e grassetto sono ammessi: molte caselle esistenti sono scritte
    così. `T<n>` senza progetto vale solo in un file del progetto della task:
    altrove nomina un'altra task."""
    prefix = rf"{re.escape(project)}[*`]*\s*·\s*[*`]*"
    if own_repo:
        prefix = f"(?:{prefix})?"
    return re.compile(rf"^- \[([ xX])\]\s+[*`]*{prefix}{number}(?!\w)")


def find_checkbox(repos, node, reference):
    """La casella di `node` nell'Acceptance dell'antenato `reference`, `None` se
    non c'è."""
    path = repos.find_task_file(reference)
    pattern = checkbox_pattern(task_refs.project_of(node), task_refs.task_number(node),
                               own_repo=not task_refs.project_of(reference))
    inside = False
    # Le righe si contano come le conta un editor: `splitlines` spezzerebbe
    # anche su U+2028 e simili, e il report nominerebbe la riga sbagliata.
    with open(path, encoding="utf-8", errors="replace") as task_handle:
        for position, line in enumerate(task_handle, start=1):
            if line.startswith("## "):
                inside = line[3:].strip().lower().startswith(SECTION)
                continue
            match = pattern.match(line) if inside else None
            if match:
                return Checkbox(reference, path, position, match.group(1) != " ")
    return None


def is_epic(repos, reference):
    with open(repos.find_task_file(reference), encoding="utf-8", errors="replace") as task_handle:
        size = orchestrator_common.header_field(task_handle, "Size")
    return size.lower().startswith("epic")


def found_sentence(repos, node, checkbox, by_epic):
    holder = repos.qualify(checkbox.reference)
    repo = task_refs.project_of(holder)
    relative = os.path.relpath(checkbox.path, repos.root_of(checkbox.reference)).replace(os.sep, "/")
    place = f"`{relative}`, riga {checkbox.line} (Acceptance di {holder})"
    if checkbox.checked:
        return f"La casella di {node} è già spuntata nel repo di {repo}: {place}."
    if by_epic:
        return f"La casella di {node} verrà spuntata dal `checkpoint-perimeter` di {holder}, nel repo di {repo}: {place}."
    return f"La casella di {node} va spuntata a mano nel repo di {repo}: {place}."


def missing_sentence(repos, node, parent, chain):
    causes = []
    if chain.ancestors:
        names = ", ".join(repos.qualify(reference) for reference in chain.ancestors)
        causes.append(f"non compare nell'Acceptance di {names}")
    stopped = ancestors.stop_warning(repos, chain)
    if stopped:
        causes.append(stopped)
    return f"La casella di {node}, che ha per parent {parent}, non è stata trovata: {'; '.join(causes)}."


def unregistered_sentence(node, parent, reason):
    return (f"La casella di {node} non è stata cercata, perché il progetto del parent {parent} non è registrato: "
            f"{reason}. Il rimedio è lanciare `loom-works init` nella cartella di quel progetto, "
            "oppure correggere il `Parent Task`.")


def search(repos, chain, node, parent):
    """`(outcome, casella o None, frase del report)`."""
    for reference in chain.ancestors:
        checkbox = find_checkbox(repos, node, reference)
        if checkbox is not None:
            # `checkpoint-perimeter` spunta le sole task che nominano l'epica
            # nel proprio `Parent Task`: un'epica più in alto non lo fa.
            by_epic = reference == chain.ancestors[0] and is_epic(repos, reference)
            return "epica" if by_epic else "a-mano", checkbox, found_sentence(repos, node, checkbox, by_epic)
    if not chain.ancestors:
        declared = repos.normalize(parent)
        if declared is not None and not repos.resolves(declared):
            return "non-registrato", None, unregistered_sentence(node, parent, chain.stop[2])
    return "non-trovata", None, missing_sentence(repos, node, parent, chain)


def command(project_root, task):
    repos = task_refs.Repos(project_root)
    if not repos.own:
        print(f"ERROR: {project_root} non dichiara un id in {orchestrator_common.PROJECT_CONFIG}", file=sys.stderr)
        return 1
    chain = ancestors.read_chain(repos, task)
    if chain is None:
        print(f"ERROR: task file di {task} non trovato in {project_root}", file=sys.stderr)
        return 1
    if not chain.ancestors and chain.stop is None:
        print(f"ERROR: {task} non dichiara un Parent Task", file=sys.stderr)
        return 1
    parent = chain.ancestors[0] if chain.ancestors else chain.stop[1]
    if repos.normalize(parent) is not None and not task_refs.project_of(repos.normalize(parent)):
        print(f"ERROR: il Parent Task di {task}, {parent}, è una task di questo repo", file=sys.stderr)
        return 1
    node = repos.qualify(task)
    outcome, checkbox, sentence = search(repos, chain, node, parent)
    print(f"NODE={node}")
    print(f"PARENT={parent}")
    print(f"OUTCOME={outcome}")
    if checkbox is not None:
        print(f"CHECKBOX={checkbox.path}:{checkbox.line}")
    print(f"REPORT|{sentence}")
    return 0


def main():
    orchestrator_common.setup_stdout()
    parser = argparse.ArgumentParser(description="La casella di una task nel repo del suo parent")
    parser.add_argument("--project-root", default="",
                        help="default: la prima cartella sopra la corrente con .claude/loom-works.json")
    parser.add_argument("task", help="l'id della task che si chiude")
    arguments = parser.parse_args()
    project_root = os.path.abspath(arguments.project_root) if arguments.project_root \
        else orchestrator_common.find_project_root(os.getcwd())
    task = task_refs.own_task(project_root, arguments.task)
    if task is None:
        print(f"ERROR: id task malformato: '{arguments.task}' (atteso T<numero> del progetto)", file=sys.stderr)
        return 1
    return command(project_root, task)


if __name__ == "__main__":
    sys.exit(main())
