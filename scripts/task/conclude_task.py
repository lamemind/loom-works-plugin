"""
conclude_task — the conclusion of a task without a conversation. The contract is in the header of conclude-task.sh, which
finds Python and launches this module.
"""

import argparse
import functools
import os
import re
import subprocess
import sys
import time
from pathlib import Path

sys.dont_write_bytecode = True
SCRIPTS_DIR = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(SCRIPTS_DIR / "task"), str(SCRIPTS_DIR / "orchestrator")]

import awaiting_answer  # noqa: E402  (after the folders are in sys.path)
import orchestration_schedule  # noqa: E402
import orchestrator_common  # noqa: E402
import parent_checkbox  # noqa: E402
import perimeter  # noqa: E402
import task_refs  # noqa: E402

CONCLUDED_GLYPH = "✔️"
PROGRESS_FIELD = "- **Progress**:"
DONE_DATE = re.compile(r"Done at (\d{4}-\d{2}-\d{2})")
LOG_HEADING = "## Progress Log"
CRITERIA_HEADING = "## Acceptance Criteria"
DELIVERABLES_HEADING = "## Deliverables Checklist"
LOG_ENTRY = re.compile(r"^### Avanzamento\s+(\d+)")
OPEN_ITEM = re.compile(r"^- \[ \]\s+(\S.*)$")
DELIVERABLE_TEXT = re.compile(r"^(DLV[1-9]\d*) · (.*)$")
LIBRARY_CALL = 'source "$1" && shift && "$@"'
NOTHING_TO_COMMIT = 2
EXIT_CODES = {"concluded": 0, "already-concluded": 0, "error": 1, "stopped": 2, "push-failed": 3}


class UnfinishedConclusion(Exception):
    """The conclusion did not happen: its outcome, and the causes for the human."""

    def __init__(self, outcome, *causes):
        super().__init__("; ".join(causes))
        self.outcome = outcome
        self.causes = causes


class ConclusionRequest:
    """What the caller asks, with what the task needs to be concluded."""

    def __init__(self, project_root, task_id, reason_text):
        self.project_root = project_root
        self.task_id = task_id
        self.reason_text = reason_text
        found_path = orchestrator_common.find_task_file(project_root, task_id)
        if found_path is None:
            raise UnfinishedConclusion("error", f"il task file di {task_id} non esiste in {project_root}")
        self.task_path = Path(found_path)
        self.list_path = Path(orchestrator_common.tasks_list(project_root))
        header_lines = self.task_path.read_text(encoding="utf-8").splitlines()
        self.task_size = orchestrator_common.header_field(header_lines, "Size")
        self.is_perimeter = perimeter.is_perimeter_size(self.task_size)

    @functools.cached_property
    def declared_members(self):
        """The members with a task file or in an unknown project, and those without a task file."""
        members, missing_members, unresolved_members = orchestration_schedule.read_members(self.project_root, self.task_id)
        return members + unresolved_members, missing_members

    @functools.cached_property
    def perimeter_state(self):
        return perimeter.snapshot(self.project_root, self.task_id, self.declared_members[0])

    def member_causes(self):
        """Why the members do not allow the conclusion."""
        if not self.is_perimeter:
            return []
        if not any(self.declared_members):
            return [f"{self.task_id} non ha nessun membro"]
        return [self.open_member_cause(member) for member in perimeter.unconcluded_members(self.perimeter_state)]

    def open_member_cause(self, member):
        member_task = self.perimeter_state["tasks"][member]
        if member_task["unresolved"]:
            return f"il membro {member} non si legge: il suo progetto non è nel registro dei progetti"
        return f"il membro {member} ({member_task['title']}) non è concluso: la sua Prog è {member_task['prog']}"

    def child_patterns(self):
        """The checkboxes that the epic has for its concluded child tasks."""
        if not self.task_size.lower().startswith("epic"):
            return []
        own_project = orchestrator_common.project_id(self.project_root)
        tasks = self.perimeter_state["tasks"]
        return [parent_checkbox.checkbox_pattern(task_refs.project_of(member) or own_project,
                                                 task_refs.task_number(member), own_repo=not task_refs.project_of(member))
                for member in self.perimeter_state["members"] if tasks[member]["next"] == "chiusa"]

    def log_sentence(self, open_deliverables):
        if self.is_perimeter:
            sentence = "il perimetro orchestrabile viene concluso con `conclude-task.sh`, senza una conversazione."
        else:
            sentence = "la task viene conclusa con `conclude-task.sh`, senza una conversazione e senza altro lavoro."
        if open_deliverables:
            names = ", ".join(deliverable_id for deliverable_id, _ in open_deliverables)
            sentence += f" Deliverable non completati: {names}."
        return f"{sentence} Motivo: {self.reason_text}" if self.reason_text else sentence


class TaskDocument:
    """The text of a task file, which keeps its line ends."""

    def __init__(self, file_text):
        self.file_text = file_text
        self.line_end = "\r" if "\r\n" in file_text else ""
        self.lines = file_text.split("\n")

    @property
    def progress(self):
        return orchestrator_common.header_field(self.lines, "Progress")

    @property
    def is_concluded(self):
        return self.progress.startswith(perimeter.normalize_glyph(CONCLUDED_GLYPH))

    def section_range(self, heading):
        """Where the lines of the section begin and end; an empty range at the end of the file when it is missing."""
        headings = awaiting_answer.find_headings(self.lines)
        section_ends = [line_index for line_index, _ in headings[1:]] + [len(self.lines)]
        for (line_index, found_heading), section_end in zip(headings, section_ends):
            if found_heading == heading:
                return line_index + 1, section_end
        return len(self.lines), len(self.lines)

    def open_items(self, heading):
        section_start, section_end = self.section_range(heading)
        item_matches = (OPEN_ITEM.match(line.rstrip()) for line in self.lines[section_start:section_end])
        return [item_match[1] for item_match in item_matches if item_match]

    def open_deliverables(self):
        """The id and the text of each open deliverable."""
        text_matches = ((DELIVERABLE_TEXT.match(text), text) for text in self.open_items(DELIVERABLES_HEADING))
        return [text_match.groups() if text_match else ("-", text) for text_match, text in text_matches]

    def concluded(self, request, done_date):
        """The document after the conclusion, and the entries that no longer wait for the human."""
        waiting_text = awaiting_answer.TaskText(self.file_text)
        removed_entries, waiting_text.entries = waiting_text.entries, []
        document = TaskDocument(waiting_text.render())
        document.set_progress(f"{CONCLUDED_GLYPH} Done at {done_date}")
        document.tick_criteria(request.child_patterns())
        document.append_log(request.log_sentence(document.open_deliverables()))
        return TaskDocument("\n".join(document.lines)), removed_entries

    def set_progress(self, progress_text):
        for line_index, line in enumerate(self.lines):
            if line.startswith(PROGRESS_FIELD):
                self.lines[line_index] = f"{PROGRESS_FIELD} {progress_text}{self.line_end}"
                return
        raise UnfinishedConclusion("error", "il task file non ha il campo Progress")

    def tick_criteria(self, checkbox_patterns):
        for line_index in range(*self.section_range(CRITERIA_HEADING)):
            if any(pattern.match(self.lines[line_index]) for pattern in checkbox_patterns):
                self.lines[line_index] = self.lines[line_index].replace("- [ ]", "- [x]", 1)

    def append_log(self, sentence):
        entry_numbers = [int(entry_match[1]) for entry_match in map(LOG_ENTRY.match, self.lines) if entry_match]
        new_lines = ["", f"### Avanzamento {max(entry_numbers, default=0) + 1}", f"- Descrizione: {sentence}"]
        if LOG_HEADING not in [heading for _, heading in awaiting_answer.find_headings(self.lines)]:
            new_lines = ["", LOG_HEADING, *new_lines]
        _, insert_place = self.section_range(LOG_HEADING)
        while insert_place > 0 and not self.lines[insert_place - 1].strip():
            insert_place -= 1
        self.lines[insert_place:insert_place] = [line + self.line_end for line in new_lines]
        if insert_place + len(new_lines) == len(self.lines):
            self.lines.append("")


class ProjectRepository:
    """The task file and the list in their repository, where other sessions work at the same time."""

    def __init__(self, request):
        self.request = request
        self.project_root = request.project_root
        self.own_paths = [os.path.relpath(path, self.project_root) for path in (request.task_path, request.list_path)]
        self.environment = {**os.environ, "PROJECT_ROOT": self.project_root, "GIT_TERMINAL_PROMPT": "0"}

    def run_program(self, *program_arguments):
        return subprocess.run(program_arguments, cwd=self.project_root, env=self.environment, capture_output=True,
                              encoding="utf-8", errors="replace", stdin=subprocess.DEVNULL)

    def call_library(self, *function_call):
        """Calls a function of lib.sh. What it prints goes to stderr, because stdout is the contract of the command."""
        completed = self.run_program("bash", "-c", LIBRARY_CALL, "bash", str(SCRIPTS_DIR / "utils" / "lib.sh"), *function_call)
        sys.stderr.write(completed.stdout + completed.stderr)
        return completed

    def has_changes(self, file_path):
        return bool(self.run_program("git", "status", "--porcelain", "--", file_path).stdout.strip())

    def committed_text(self, file_path):
        """The text in HEAD, or an empty one for a file that HEAD does not have."""
        return self.run_program("git", "show", f"HEAD:./{Path(file_path).as_posix()}").stdout

    def marked_objects(self):
        """The objects marked 💎 that are still in the task folder."""
        script = 'source "$1" && lw_folder_protected "$2" "$(lw_task_folder "$2")"'
        completed = self.run_program("bash", "-c", script, "bash", str(SCRIPTS_DIR / "utils" / "lib.sh"),
                                     str(self.request.task_path))
        if completed.returncode != 0:
            raise UnfinishedConclusion("error", f"il materiale 💎 non si legge: {last_line(completed)}")
        return completed.stdout.splitlines()

    def update_list(self):
        """Writes ✔️ in the row and in the graph, and returns whether the list is to be committed."""
        task_id, list_path = self.request.task_id, self.request.list_path
        original_bytes = list_path.read_bytes()
        list_progress = listed_progress(original_bytes.decode("utf-8"), task_id)
        if list_progress is None:
            print(f"WARNING: no row of {task_id} in {list_path}, Prog not updated", file=sys.stderr)
        elif not is_concluded_glyph(list_progress):
            self.call_library("lw_tasks_md_prog_set", str(list_path), task_id, CONCLUDED_GLYPH)
        self.call_library("lw_tasks_md_graph_set", str(list_path), task_id, CONCLUDED_GLYPH)
        committed_progress = listed_progress(self.committed_text(self.own_paths[1]), task_id)
        return list_path.read_bytes() != original_bytes or (
            list_progress is not None and not is_concluded_glyph(committed_progress))

    def commit_files(self, file_paths, commit_message):
        completed = self.call_library("lw_git_add_n_commit", commit_message, *file_paths)
        is_recorded = self.run_program("git", "diff", "--quiet", "HEAD", "--", *file_paths).returncode == 0
        if completed.returncode not in (0, NOTHING_TO_COMMIT) and not is_recorded:
            self.run_program("git", "reset", "--quiet", "--", *file_paths)
            raise UnfinishedConclusion("error", f"il commit non è riuscito: {last_line(completed)}")

    def head_commit(self):
        return self.run_program("git", "rev-parse", "--short", "HEAD").stdout.strip()

    def needs_push(self):
        """Whether origin lacks a commit of the two files: also one of an earlier launch whose push failed."""
        if self.run_program("git", "remote", "get-url", "origin").returncode != 0:
            return False
        return bool(self.run_program("git", "log", "-1", "--format=%h", "HEAD", "--not", "--remotes=origin", "--",
                                     *self.own_paths).stdout.strip())

    def push_commits(self):
        branch_name = self.run_program("git", "branch", "--show-current").stdout.strip()
        completed = self.call_library("lw_git_push", branch_name)
        if completed.returncode != 0:
            raise UnfinishedConclusion("push-failed", f"il push non è riuscito: {last_line(completed)}")


def last_line(completed):
    output_lines = (completed.stderr.strip() or completed.stdout.strip()).splitlines()
    return output_lines[-1].strip() if output_lines else f"exit code {completed.returncode}"


def is_concluded_glyph(progress_glyph):
    return perimeter.normalize_glyph(progress_glyph or "") == perimeter.normalize_glyph(CONCLUDED_GLYPH)


def listed_progress(list_text, task_id):
    """The Prog of the task in the list, or None without a row."""
    return perimeter.overview_rows(list_text.splitlines()).get(task_id, (None,))[0]


class TaskConclusion:
    """One launch: it reads what is already done, and executes the missing steps."""

    def __init__(self, request):
        self.request = request
        self.repository = ProjectRepository(request)
        self.original_bytes = request.task_path.read_bytes()
        self.document = TaskDocument(self.original_bytes.decode("utf-8"))
        self.removed_entries = []
        self.commit_id = ""

    def execute(self):
        """Returns the outcome."""
        is_committed = TaskDocument(self.repository.committed_text(self.repository.own_paths[0])).is_concluded
        if not is_committed:
            self.check_request()
            self.prepare_document()
        self.write_files(has_new_document=not is_committed)
        has_pushed = self.repository.needs_push()
        if has_pushed:
            self.repository.push_commits()
        return "concluded" if self.commit_id or has_pushed else "already-concluded"

    def check_request(self):
        if not self.request.is_perimeter and not self.request.reason_text:
            raise UnfinishedConclusion("error", f"{self.request.task_id} non è un'epica né una lista custom: "
                                                "per concluderla serve un motivo, con --reason-file")
        causes = self.request.member_causes()
        causes += [f"l'oggetto 💎 {marked_path} è ancora nella task folder" for marked_path in self.repository.marked_objects()]
        if causes:
            raise UnfinishedConclusion("stopped", *causes)

    def prepare_document(self):
        task_path = self.repository.own_paths[0]
        if not self.repository.has_changes(task_path):
            self.document, self.removed_entries = self.document.concluded(self.request, time.strftime("%Y-%m-%d"))
            return
        # An interrupted launch leaves exactly the text that this one would write on the date it has.
        date_match = DONE_DATE.search(self.document.progress)
        committed_text = self.repository.committed_text(task_path)
        if date_match and committed_text:
            expected_document, self.removed_entries = TaskDocument(committed_text).concluded(self.request, date_match[1])
            if expected_document.file_text.replace("\r\n", "\n") == self.document.file_text.replace("\r\n", "\n"):
                return
        raise UnfinishedConclusion("stopped", f"{task_path} ha modifiche non committate di qualcun altro")

    def write_files(self, has_new_document):
        """Writes and commits the files that change. Without a commit they come back as they were."""
        task_path, list_path = self.request.task_path, self.request.list_path
        original_contents = {task_path: self.original_bytes, list_path: list_path.read_bytes()}
        written_contents = {}
        is_done = False
        try:
            if has_new_document:
                written_contents[task_path] = self.document.file_text.encode("utf-8")
                task_path.write_bytes(written_contents[task_path])
            has_new_list = self.repository.update_list()
            written_contents[list_path] = list_path.read_bytes()
            changed_paths = [path for path, is_changed in zip(self.repository.own_paths, (has_new_document, has_new_list))
                             if is_changed]
            if changed_paths:
                self.repository.commit_files(changed_paths, f"task({self.request.task_id}): conclusa senza una conversazione")
                self.commit_id = self.repository.head_commit()
            is_done = True
        finally:
            for path, written_bytes in written_contents.items():
                if not is_done and path.read_bytes() == written_bytes:
                    path.write_bytes(original_contents[path])

    def print_report(self, outcome, causes=()):
        print(f"OUTCOME={outcome}")
        if self.commit_id:
            print(f"COMMIT={self.commit_id}")
        for cause in causes:
            print(f"REASON|{cause}")
        for criterion in self.document.open_items(CRITERIA_HEADING):
            print(f"CRITERION|{criterion}")
        for deliverable_id, text in self.document.open_deliverables():
            print(f"DELIVERABLE|{deliverable_id}|{text}")
        for entry in self.removed_entries:
            print(entry.summary_line())


class ContractParser(argparse.ArgumentParser):
    """argparse exits 2, which in the contract means stopped."""

    def error(self, message):
        raise UnfinishedConclusion("error", f"argomenti non validi: {message}")


def read_request():
    parser = ContractParser(prog="conclude-task.sh", allow_abbrev=False)
    parser.add_argument("task_id")
    parser.add_argument("--project-root", default="")
    parser.add_argument("--reason-file", type=Path)
    arguments = parser.parse_args()
    project_root = os.path.abspath(arguments.project_root or orchestrator_common.find_project_root(os.getcwd()))
    task_id = task_refs.own_task(project_root, arguments.task_id)
    if task_id is None:
        raise UnfinishedConclusion("error", f"{arguments.task_id} non è l'id di una task del progetto")
    reason_text = " ".join(arguments.reason_file.read_text(encoding="utf-8").split()) if arguments.reason_file else ""
    return ConclusionRequest(project_root, task_id, reason_text)


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")
    conclusion = None
    try:
        conclusion = TaskConclusion(read_request())
        outcome = conclusion.execute()
        conclusion.print_report(outcome)
    except UnfinishedConclusion as unfinished:
        outcome = unfinished.outcome
        if outcome == "push-failed":
            conclusion.print_report(outcome, unfinished.causes)
        else:
            print_failure(outcome, unfinished.causes)
    except (OSError, UnicodeDecodeError, orchestration_schedule.PlanError) as error:
        outcome = "error"
        print_failure(outcome, [str(error)])
    return EXIT_CODES[outcome]


def print_failure(outcome, causes):
    print(f"OUTCOME={outcome}")
    for cause in causes:
        print(f"REASON|{' '.join(cause.split())}")


if __name__ == "__main__":
    sys.exit(main())
