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
  python -I escalation.py [--project-root <root>] request <TaskID> --skill <nome>
                          [--session <sessionId>] [--guide] < sezione delle segnalazioni

Chi scrive il comando da una skill passa da `scripts/task/escalate.sh`, che
trova l'interprete.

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

  Exit: 0 antenato trovato · 3 nessun antenato con una direttiva · 1 errore
  d'uso o task file mancante.

`request` chiede la session dell'antenato a `loom-deck-escalate`, il comando del
deck che la lancia: questo script non lancia nessuna session.

  REQUEST=inviata                 l'antenato decide: con REQUEST_ID, PARENT e
                                  PARENT_ROOT
  REQUEST=nessuna                 nessun antenato con una direttiva
  REQUEST=guidata                 chi guida il passo decide, o chiede lui
                                  all'antenato: con GUIDE
  REQUEST=rifiutata               l'antenato c'è, ma la sua session non si può
                                  lanciare: le segnalazioni restano all'umano
  REPORT|<riga>                   una riga da stampare nel report, com'è

  `--session` è la session a cui torna la risposta: assente,
  `CLAUDE_CODE_SESSION_ID`. `--guide` lo passa chi guida il passo, quando
  chiede per conto della sua session.

  Exit: 0 · 1 errore d'uso o task file mancante.
"""

import argparse
import os
import re
import shutil
import sys

sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import ancestors  # noqa: E402  (dopo l'aggiunta della cartella a sys.path)
import directives  # noqa: E402
import drive_state  # noqa: E402
import flow_deck  # noqa: E402
import orchestrator_common  # noqa: E402
import orchestrator_state  # noqa: E402
import task_refs  # noqa: E402

# Le uscite che loom-works registra: una direttiva può nominare anche lo
# scarto, che qui non esiste.
EXITS = ("subito", "task", "ignora")
NO_PARENT = 3
DECK_COMMAND = "loom-deck-escalate"
REQUEST_ID = re.compile(r"^richiesta:\s*(\S+)", re.M)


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


def guide_of(project_root, task, session):
    """Chi guida il passo di `session` su `task`, stringa vuota se nessuno: un
    orchestrator, o la conversazione viva che lo tiene con `drive-task`. Chi
    guida può avere una delega sulle segnalazioni, e solo lui lo sa."""
    orchestrator = os.environ.get("LOOM_ORCHESTRATOR", "")
    if task_refs.is_reference(orchestrator):
        return f"l'orchestrator di {orchestrator}"
    path = drive_state.state_path(project_root, task)
    state = drive_state.read_state(path) if os.path.exists(path) else None
    if state is None or state["kind"] != "aperto" \
            or not orchestrator_state.same_session(state.get("step_session", ""), session):
        return ""
    # Chi guida può stare in un altro progetto: il registro si legge intero.
    live = any(orchestrator_state.same_session(state["holder"], one.session_id)
               for one in orchestrator_common.read_registry().sessions)
    return f"la conversazione {state['holder'][:8]}" if live else ""


def deck_request(decider, task, project_root, session, skill, section):
    """`(id della richiesta, None)` o `(None, motivo)`."""
    command = shutil.which(DECK_COMMAND)
    if command is None:
        return None, f"{DECK_COMMAND} non è sul PATH (npm install -g @lamemind/loom-deck@latest)"
    arguments = [command, "request", decider.task, "--root", decider.root, "--from-task", task,
                 "--from-root", project_root, "--from-session", session, "--skill", skill]
    for directive in decider.directives:
        arguments += ["--directive", directive.id]
    code, out, err = flow_deck.run_command(arguments, project_root, stdin_text=section)
    found = REQUEST_ID.search(out)
    if code == 0 and found:
        return found.group(1), None
    reason = flow_deck.last_line(err) or flow_deck.last_line(out) or f"{DECK_COMMAND} uscita {code}"
    return None, reason.removeprefix(f"{DECK_COMMAND}: ").removeprefix("richiesta rifiutata: ")


def directive_names(decider):
    names = ", ".join(f"`{directive.id}`" for directive in decider.directives)
    return f"con la direttiva {names}" if len(decider.directives) == 1 else f"con le direttive {names}"


def command_request(project_root, task, skill, session, as_guide, section):
    if not section.strip():
        print("ERROR: nessuna segnalazione su stdin", file=sys.stderr)
        return 1
    if not session:
        print("ERROR: sessione ignota: --session, o CLAUDE_CODE_SESSION_ID nell'ambiente", file=sys.stderr)
        return 1
    decider = find_decider(project_root, task)
    if decider is None:
        print(f"ERROR: task file di {task} non trovato in {project_root}", file=sys.stderr)
        return 1
    for warning in decider.warnings:
        print(f"REPORT|⚠ Direttive del triage: {warning}")
    if not decider.reference:
        print("REQUEST=nessuna")
        return 0
    guide = "" if as_guide else guide_of(project_root, task, session)
    if guide:
        print("REQUEST=guidata")
        print(f"GUIDE={guide}")
        return 0
    identifier, reason = deck_request(decider, task, project_root, session, skill, section)
    if identifier is None:
        print("REQUEST=rifiutata")
        print(f"REPORT|⚠ Le segnalazioni aspettano la tua risposta: la session di {decider.reference}, "
              f"che le deciderebbe {directive_names(decider)}, non si può lanciare: {reason}")
        return 0
    print("REQUEST=inviata")
    print(f"REQUEST_ID={identifier}")
    print(f"PARENT={decider.reference}")
    print(f"PARENT_ROOT={decider.root}")
    print(f"REPORT|📨 Segnalazioni inoltrate a {decider.reference}, che le decide {directive_names(decider)}. "
          "Se rispondi prima tu, vale la tua risposta.")
    return 0


def parse_arguments():
    parser = argparse.ArgumentParser(description="Le segnalazioni di una task scalate all'antenato che decide")
    parser.add_argument("--project-root", default="",
                        help="default: la prima cartella sopra la corrente con .claude/loom-works.json")
    subcommands = parser.add_subparsers(dest="command", required=True)
    parent_parser = subcommands.add_parser("parent")
    parent_parser.add_argument("task", help="l'id della task che ha prodotto le segnalazioni")
    request_parser = subcommands.add_parser("request")
    request_parser.add_argument("task", help="l'id della task che ha prodotto le segnalazioni")
    request_parser.add_argument("--skill", required=True, help="la skill del report")
    request_parser.add_argument("--session", default=os.environ.get("CLAUDE_CODE_SESSION_ID", ""),
                                help="la session a cui torna la risposta (default: CLAUDE_CODE_SESSION_ID)")
    request_parser.add_argument("--guide", action="store_true",
                                help="la richiesta viene da chi guida il passo")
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
    if arguments.command == "parent":
        return command_parent(project_root, task)
    sys.stdin.reconfigure(encoding="utf-8")
    return command_request(project_root, task, arguments.skill, arguments.session, arguments.guide,
                           sys.stdin.read())


if __name__ == "__main__":
    sys.exit(main())
