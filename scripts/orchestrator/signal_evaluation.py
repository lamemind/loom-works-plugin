"""
signal_evaluation — le segnalazioni di un report confrontate con le direttive
`mechanical` dell'utente, prima che il report venga stampato.

Contratto: `triage/directives-contract.md` di factory, §La valutazione; il lato
loom-works è `docs/triage-format.md` §Le direttive. Il confronto spetta a questo
comando e non all'agente del report, che dichiara i valori senza conoscere le
direttive: per questo l'output nomina una direttiva con il solo id, senza il
trigger né le parole, e lo scenario di una decisione, che contiene le parole, lo
scrive il comando.

Uso:
  python -I signal_evaluation.py [--project-root <root>] <TaskID> --skill <nome> < dichiarazione

Una skill passa da `scripts/task/evaluate-signals.sh`, che trova l'interprete.

La dichiarazione è un blocco per segnalazione, e una riga vuota separa i blocchi:

  S1: <la segnalazione, identica al testo della sua riga nel report>
  slug: <lo slug dello scenario>
  severity: alta | media | bassa
  simplicity: alta | media | bassa
  blocking: no | sì, per <cosa blocca>
  reserved: sì | no
  path: <path relativo alla project root>     zero o più righe

Stampa:

  NODE=<id>·T<n>                  la task, col progetto
  SEAT=letta | assente | irraggiungibile
  OUTCOME|S<n>|<outcome>          uno per segnalazione, nell'ordine ricevuto:
                                  reserved · interpella <id> ·
                                  decide <uscita> <id> · conflict <id>, <id>… ·
                                  uncovered
  LINE|S<n>|<riga>                la riga da stampare sotto la segnalazione, com'è:
                                  l'uscita di una decisa, o il motivo per cui
                                  resta aperta; senza una sede letta nessun motivo
  SCENARIO=<path>                 lo scenario di una segnalazione decisa, da
                                  committare; `triage.sh` lo ha scritto
  REPORT|<riga>                   una riga da stampare nel report, com'è

Exit: 0 · 1 errore d'uso, dichiarazione malformata o task file mancante, e in
questo caso nessuna segnalazione viene decisa.
"""

import argparse
import os
import re
import subprocess
import sys

sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import ancestors  # noqa: E402  (dopo l'aggiunta della cartella a sys.path)
import directives  # noqa: E402
import orchestrator_common  # noqa: E402
import report_section  # noqa: E402
import task_refs  # noqa: E402

SIGNAL_START = re.compile(r"^(S\d+): (.*\S)\s*$")
FIELD = re.compile(r"^(slug|severity|simplicity|blocking|reserved|path):\s*(.*?)\s*$")
REQUIRED = ("slug", "severity", "simplicity", "blocking", "reserved")
SLUG = re.compile(r"^[a-z0-9][a-z0-9-]*$")
BLOCKING = re.compile(r"^sì, per \S")
TRIAGE_TIMEOUT_S = 60
SCENARIO_PATH = re.compile(r"^-> scenario scritto: (.+)$", re.M)


class BadDeclaration(Exception):
    """La dichiarazione non si legge; il messaggio dice dove."""


class Signal:
    def __init__(self, identifier, text):
        self.id = identifier
        self.text = text
        self.fields = {}
        self.paths = []

    @property
    def reserved(self):
        return self.fields["reserved"] == "sì"

    @property
    def values(self):
        """I tre field come li legge un trigger: un `blocking` fuori dalla forma
        della tabella delle segnalazioni non è né `sì` né `no`."""
        declared = self.fields["blocking"]
        blocking = "sì" if BLOCKING.match(declared) else "no" if declared == "no" else None
        return {"severity": self.fields["severity"], "simplicity": self.fields["simplicity"], "blocking": blocking}


class Outcome:
    def __init__(self, kind, exit_name="", chosen=()):
        self.kind = kind
        self.exit = exit_name
        self.directives = list(chosen)

    def __str__(self):
        identifiers = ", ".join(directive.id for directive in self.directives)
        return " ".join(part for part in (self.kind, self.exit, identifiers) if part)


def check_signal(signal):
    missing = [name for name in REQUIRED if name not in signal.fields]
    if missing:
        raise BadDeclaration(f"{signal.id}: mancano {', '.join(missing)}")
    if not SLUG.match(signal.fields["slug"]):
        raise BadDeclaration(f"{signal.id}: slug fuori formato: «{signal.fields['slug']}» (atteso [a-z0-9-])")
    if signal.fields["reserved"] not in ("sì", "no"):
        raise BadDeclaration(f"{signal.id}: reserved è «{signal.fields['reserved']}» (atteso sì oppure no)")


def read_declaration(text):
    signals = []
    for number, line in enumerate(text.splitlines(), 1):
        if not line.strip():
            continue
        start = SIGNAL_START.match(line)
        if start:
            signals.append(Signal(*start.groups()))
            continue
        field = FIELD.match(line)
        if not field or not signals:
            raise BadDeclaration(f"riga {number} non riconosciuta: «{line}»")
        name, value = field.groups()
        if name == "path":
            if value:
                signals[-1].paths.append(value)
        elif name in signals[-1].fields:
            raise BadDeclaration(f"{signals[-1].id}: {name} dichiarato due volte")
        else:
            signals[-1].fields[name] = value
    if not signals:
        raise BadDeclaration("nessuna segnalazione su stdin")
    for signal in signals:
        check_signal(signal)
    for what, names in (("id", [signal.id for signal in signals]),
                        ("slug", [signal.fields["slug"] for signal in signals])):
        repeated = sorted({name for name in names if names.count(name) > 1})
        if repeated:
            raise BadDeclaration(f"{what} ripetuto fra le segnalazioni: {', '.join(repeated)}")
    return signals


def evaluate(signal, mechanical, node, lineage):
    """L'`Outcome` di una segnalazione. `mechanical` sono le direttive attive
    dalla più vecchia; `node` e gli antenati di `lineage` sono coppie
    `(progetto, id)`."""
    if signal.reserved:
        return Outcome("reserved")
    values = signal.values
    selected = []
    for directive in mechanical:
        breadth = directive.breadth(node, lineage)
        if breadth is not None and all(values[field] == value for field, value in directive.conditions.items()):
            selected.append((breadth, directive))
    asking = [directive for _, directive in selected if directive.action == "interpella"]
    if asking:
        return Outcome("interpella", chosen=asking[:1])
    if not selected:
        return Outcome("uncovered")
    narrowest = min(breadth for breadth, _ in selected)
    deciding = [directive for breadth, directive in selected if breadth == narrowest]
    exits = {directive.exits[0] for directive in deciding}
    if len(exits) > 1:
        return Outcome("conflict", chosen=deciding)
    exit_name = exits.pop()
    if exit_name == "ignora" and not signal.paths:
        return Outcome("uncovered")
    return Outcome("decide", exit_name, deciding[:1])


def write_scenario(project_root, signal, exit_name, directive, skill):
    """`(path, None)`, o `(None, motivo)` quando `triage.sh` rifiuta lo scenario.

    `PROJECT_ROOT` si toglie perché `triage.sh` lo preferirebbe alla cartella in
    cui parte."""
    script = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "task", "triage.sh")
    arguments = ["bash", script, "scenario", "--slug", signal.fields["slug"], "--uscita", exit_name,
                 "--chi", "delega", "--delega", directive.words, "--directive", directive.id, "--mechanical",
                 "--momento", "flusso", "--skill", skill, "--gravita", signal.fields["severity"],
                 "--semplicita", signal.fields["simplicity"], "--bloccante", signal.fields["blocking"],
                 "--segnalazione", signal.text, "--no-commit"]
    if exit_name == "ignora":
        for path in signal.paths:
            arguments += ["--ancora", path]
    environment = dict(os.environ)
    environment.pop("PROJECT_ROOT", None)
    try:
        completed = subprocess.run(arguments, cwd=project_root, env=environment, stdin=subprocess.DEVNULL,
                                   capture_output=True, encoding="utf-8", errors="replace", timeout=TRIAGE_TIMEOUT_S)
    except (OSError, subprocess.SubprocessError) as error:
        return None, str(error)
    written = SCENARIO_PATH.search(completed.stdout)
    if completed.returncode == 0 and written:
        return written.group(1), None
    lines = completed.stderr.strip().splitlines() or [f"triage.sh uscita {completed.returncode}"]
    return None, lines[-1].removeprefix("[triage] ERROR: ")


def place(repos, reference):
    """`(progetto, T<n>)` di un riferimento, come li nomina un `Territory`."""
    qualified = repos.qualify(reference)
    return task_refs.project_of(qualified), task_refs.task_number(qualified)


def command(project_root, task, skill, text):
    try:
        signals = read_declaration(text)
    except BadDeclaration as problem:
        print(f"ERROR: dichiarazione malformata, nessuna segnalazione decisa — {problem}", file=sys.stderr)
        return 1
    repos = task_refs.Repos(project_root)
    chain = ancestors.read_chain(repos, task)
    if chain is None:
        print(f"ERROR: task file di {task} non trovato in {project_root}", file=sys.stderr)
        return 1
    seat = directives.read_seat()
    readable = not seat.absent and not seat.unreachable
    print(f"NODE={repos.qualify(task)}")
    print(f"SEAT={'letta' if readable else 'assente' if seat.absent else 'irraggiungibile'}")
    node = place(repos, task)
    lineage = [place(repos, reference) for reference in chain.ancestors]
    warnings = seat.warnings()
    stopped = ancestors.stop_warning(repos, chain) if readable else ""
    if stopped:
        warnings.append(stopped)
    left_open = False
    for signal in signals:
        outcome = evaluate(signal, seat.mechanical(), node, lineage)
        path = None
        if outcome.kind == "decide":
            directive = outcome.directives[0]
            path, reason = write_scenario(project_root, signal, outcome.exit, directive, skill)
            if path is None:
                # Una decisione senza scenario non sarebbe riconducibile alla
                # direttiva: la segnalazione prosegue come non coperta.
                outcome = Outcome("uncovered")
                warnings.append(f"{signal.id} non viene decisa con la direttiva `{directive.id}`: {reason}")
        print(f"OUTCOME|{signal.id}|{outcome}")
        if path:
            print(f"LINE|{signal.id}|{report_section.decided_line(outcome.exit, outcome.directives[0].id)}")
            print(f"SCENARIO={path}")
        elif readable:
            reason = report_section.reason_line(outcome.kind, [directive.id for directive in outcome.directives])
            print(f"LINE|{signal.id}|{reason}")
            left_open = True
    for warning in warnings:
        print(f"REPORT|⚠ Direttive del triage: {warning}")
    if left_open:
        print("REPORT|Default: senza una tua risposta nessuna uscita viene registrata.")
    return 0


def parse_arguments():
    parser = argparse.ArgumentParser(description="Le segnalazioni di un report confrontate con le direttive")
    parser.add_argument("--project-root", default="",
                        help="default: la prima cartella sopra la corrente con .claude/loom-works.json")
    parser.add_argument("task", help="l'id della task che ha prodotto le segnalazioni")
    parser.add_argument("--skill", required=True, help="la skill del report")
    return parser.parse_args()


def main():
    orchestrator_common.setup_stdout()
    arguments = parse_arguments()
    project_root = os.path.abspath(arguments.project_root) if arguments.project_root \
        else orchestrator_common.find_project_root(os.getcwd())
    task = task_refs.own_task(project_root, arguments.task)
    if task is None:
        print(f"ERROR: id task malformato: '{arguments.task}' (atteso T<numero> del progetto)", file=sys.stderr)
        return 1
    sys.stdin.reconfigure(encoding="utf-8")
    return command(project_root, task, arguments.skill, sys.stdin.read())


if __name__ == "__main__":
    sys.exit(main())
