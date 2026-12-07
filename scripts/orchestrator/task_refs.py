"""
I riferimenti a una task — `T<n>` del progetto, `<id>·T<n>` di un altro repo —
e le letture dei repo che un perimetro orchestrabile tocca.

Contratto: `docs/perimeter-format.md` §Task di un altro repo. Un id si legge nel
repo del file che lo contiene: `T20` nel task file di un membro di antfarm è la
T20 di antfarm, e il perimetro la nomina `antfarm·T20`; `loom-works·T300` letto
in loom-works è la sua `T300`. La forma con cui il perimetro nomina una task è
quindi una sola, e due letture della stessa task danno la stessa stringa.

L'`id` di un progetto si risolve col registro dei progetti
(`orchestrator_common.project_dir`). Un `id` che non si risolve lascia il
riferimento senza cartella: chi lo legge lo tratta come una dipendenza o un
membro che non può partire, mai come la `T<n>` del progetto.

Il modulo non importa niente del plugin oltre a `orchestrator_common`: la
dipendenza va in un verso solo.
"""

import json
import os
import re

import orchestrator_common

SEPARATOR = "·"
REFERENCE = re.compile(r"^(?:([A-Za-z0-9][A-Za-z0-9._-]*)·)?(T\d+)$")


def is_reference(text):
    return bool(REFERENCE.match(text or ""))


def task_number(reference):
    """`T<n>` di un riferimento, il prefisso tolto."""
    return reference.rsplit(SEPARATOR, 1)[-1]


def project_of(reference):
    """L'`id` del progetto di un riferimento qualificato, stringa vuota per
    `T<n>`."""
    return reference.rsplit(SEPARATOR, 1)[0] if SEPARATOR in reference else ""


def number_key(reference):
    """La chiave d'ordine di un riferimento: prima le task del progetto, per
    numero, poi quelle degli altri repo, per progetto e numero."""
    project = project_of(reference)
    return (project != "", project, int(task_number(reference)[1:]))


class Repos:
    """I repo di una lettura del perimetro: il proprio, e quelli che i
    riferimenti nominano. Ogni cartella, ogni `tasks.md` e ogni risoluzione si
    leggono una volta per oggetto, perché una lettura del perimetro tocca gli
    stessi repo per ogni membro."""

    def __init__(self, project_root):
        self.root = project_root
        self.own = orchestrator_common.project_id(project_root)
        self._projects = None
        self._roots = {}
        self._docs = {}
        self._tasks_md = {}

    def normalize(self, reference, context=""):
        """`reference` letto in un file del progetto `context` (vuoto = il
        proprio) → la forma con cui lo nomina il perimetro; `None` se non è un
        riferimento a una task."""
        match = REFERENCE.match(reference or "")
        if not match:
            return None
        project = match.group(1) or context
        if not project or project == self.own:
            return match.group(2)
        return f"{project}{SEPARATOR}{match.group(2)}"

    def qualify(self, reference):
        """`<id>·T<n>`, anche per una task del progetto stesso; `T<n>` se il
        progetto non dichiara un id."""
        if project_of(reference) or not self.own:
            return reference
        return f"{self.own}{SEPARATOR}{reference}"

    def root_of(self, reference):
        """La cartella del repo della task, `None` se il suo progetto non si
        risolve."""
        project = project_of(reference)
        if not project:
            return self.root
        if project not in self._roots:
            if self._projects is None:
                self._projects = orchestrator_common.load_projects()
            self._roots[project] = orchestrator_common.project_dir(project, self._projects)
        return self._roots[project]

    def resolves(self, reference):
        return self.root_of(reference) is not None

    def docs(self, root):
        """La docs-root di un repo. Per il proprio vale la precedenza di
        `orchestrator_common.docs_root`; per un altro repo il solo campo del
        file, poi `docs`: `LOOM_DOCS_ROOT` è la via di fuga del progetto
        corrente, non di quello letto."""
        if root not in self._docs:
            if root == self.root:
                self._docs[root] = orchestrator_common.docs_root(root)
            else:
                self._docs[root] = config_docs_root(root) or "docs"
        return self._docs[root]

    def find_task_file(self, reference):
        root = self.root_of(reference)
        if root is None:
            return None
        return orchestrator_common.find_task_file(root, self.docs(root), task_number(reference))

    def tasks_md_lines(self, root):
        if root not in self._tasks_md:
            try:
                with open(os.path.join(root, self.docs(root), "tasks.md"), encoding="utf-8",
                          errors="replace") as tasks_handle:
                    self._tasks_md[root] = tasks_handle.read().splitlines()
            except OSError:
                self._tasks_md[root] = []
        return self._tasks_md[root]

    def display_path(self, reference, path):
        """Un path di un file del repo della task nella forma con cui il
        perimetro lo confronta: relativo alla radice del repo, e col prefisso
        `<id>·` per un altro repo. Lo stesso path in due repo sono due file."""
        project = project_of(reference)
        return f"{project}{SEPARATOR}{path}" if project else path


def own_task(project_root, reference):
    """`T<n>` di una task del progetto, scritta con o senza il suo id; `None`
    per una task di un altro progetto e per un testo che non è un riferimento."""
    task = Repos(project_root).normalize(reference)
    return None if task is None or project_of(task) else task


def config_docs_root(root):
    try:
        with open(os.path.join(root, orchestrator_common.PROJECT_CONFIG), encoding="utf-8") as config_handle:
            value = json.load(config_handle).get("docsRoot")
    except (OSError, ValueError, AttributeError):
        return ""
    return value if isinstance(value, str) else ""
