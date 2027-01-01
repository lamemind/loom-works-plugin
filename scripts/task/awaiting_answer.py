"""
awaiting_answer — the entries of a task that wait for the human, in the section `## Awaiting Answer` of its task file.

  - **D1** — <the question, in one sentence>
    - **Recommendation**: <the answer that the chat recommends, and why>
    - **Blocks**: <preflight|run|checkpoint>[ · <the deliverables or the step that stops>]
    - **Asked**: YYYY-MM-DD HH:MM
    - **Chat**: <id of the chat>

`D<n>` is a question and `W<n>` a wait without a question. The id is the one shown in the chat, so two chats of a task can
have the same id, and an entry is identified by its id and its chat. The section exists only while it has an entry: the
first one creates it before the other sections, and the last one removes it.

Usage: awaiting_answer.py <task id> <task file> [options]
  --ask                        reads the entries from stdin, in the format above without `Asked` and `Chat`. An entry that
                               the chat has already asked is replaced and keeps its `Asked`
  --close <ref>[,<ref>...]     removes the entries, answered or outdated. A ref is `D1` for this chat, and `D1@<chat>`,
                               with the first characters of its id, for another one
  --close-earlier-preflights   removes the entries of the preflights of the other chats
  --chat <id>                  the chat that asks, instead of $CLAUDE_CODE_SESSION_ID
  --asked "YYYY-MM-DD HH:MM"   when the question was asked, instead of now
  --no-commit                  leaves the change to the commit of the caller

All the options of a call end in one commit, which holds the task file alone. When git refuses the commit the file goes
back to its previous text. The remaining entries are printed as `AWAITING|<id>|<chat>|<asked>|<blocks>|<question>`, then
`AWAITING_COUNT=<n>`.

Exit: 0 = committed · 1 = refused, nothing written · 3 = no commit to push
"""

import argparse
import os
import re
import subprocess
import sys
import time
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path

SECTION_HEADING = "## Awaiting Answer"
ENTRY_LINE = re.compile(r"^- \*\*([DW][1-9]\d*)\*\* — (\S.*)$")
FIELD_LINE = re.compile(r"^ {2,}- \*\*(Recommendation|Blocks|Asked|Chat)\*\*: *(\S.*)$")
CHAT_FIELDS = ("Recommendation", "Blocks")
FIELD_ORDER = (*CHAT_FIELDS, "Asked", "Chat")
BLOCKED_STEP = re.compile(r"^(preflight|run|checkpoint)( · \S.*)?$")
ENTRY_REF = re.compile(r"^([DW][1-9]\d*)(?:@([0-9A-Za-z-]+))?$")
CHAT_ID = re.compile(r"^[0-9A-Za-z-]+$")
ASKED_FORMAT = "%Y-%m-%d %H:%M"
CODE_FENCE = re.compile(r"^\s*(`{3,}|~{3,})")
LOCK_ERROR = re.compile(r"index\.lock|\.lock': File exists|cannot lock ref")
LOCK_ATTEMPTS = 30
NO_COMMIT_EXIT = 3


class RefusedChange(Exception):
    """The request is malformed, or git did not commit it."""


@dataclass
class WaitingEntry:
    entry_id: str
    question: str
    fields: dict = field(default_factory=dict)
    source_lines: list = field(default_factory=list)  # as the file has them: a hand-written line is kept

    @property
    def chat_id(self):
        return self.fields.get("Chat", "")

    @property
    def is_preflight(self):
        return self.fields.get("Blocks", "").startswith("preflight")

    def render_lines(self):
        return [f"- **{self.entry_id}** — {self.question}",
                *(f"  - **{field_name}**: {self.fields[field_name]}" for field_name in FIELD_ORDER)]

    def summary_line(self):
        values = [self.fields.get(field_name, "") for field_name in ("Chat", "Asked", "Blocks")]
        return "|".join(["AWAITING", self.entry_id, *values, self.question])


def parse_entries(text_lines):
    """The entries of the lines, and the lines before the first one."""
    leading_lines, entries = [], []
    for line in text_lines:
        entry_match = ENTRY_LINE.match(line)
        if entry_match:
            entries.append(WaitingEntry(entry_match[1], entry_match[2].strip()))
        (entries[-1].source_lines if entries else leading_lines).append(line)
        field_match = FIELD_LINE.match(line)
        if field_match and entries:
            entries[-1].fields.setdefault(field_match[1], field_match[2].strip())
    for entry in entries:
        while not entry.source_lines[-1].strip():
            entry.source_lines.pop()
    return leading_lines, entries


def read_asked_entries(input_text):
    """The entries that a chat asks. A line out of the format is refused: it would be lost, or break the section."""
    input_lines = [line.rstrip() for line in input_text.splitlines() if line.strip()]
    for line in input_lines:
        field_match = FIELD_LINE.match(line)
        if not ENTRY_LINE.match(line) and not (field_match and field_match[1] in CHAT_FIELDS):
            raise RefusedChange(f"line out of the format, every question and every field is one line: {line}")
    leading_lines, entries = parse_entries(input_lines)
    if leading_lines or not entries:
        raise RefusedChange("no entry `- **D1** — <question>` at the beginning of the input")
    entry_ids = [entry.entry_id for entry in entries]
    if len(set(entry_ids)) != len(entry_ids):
        raise RefusedChange(f"the same id twice: {', '.join(entry_ids)}")
    for entry in entries:
        missing_fields = [field_name for field_name in CHAT_FIELDS if field_name not in entry.fields]
        if missing_fields:
            raise RefusedChange(f"{entry.entry_id} has no {', '.join(missing_fields)}")
        if not BLOCKED_STEP.match(entry.fields["Blocks"]):
            raise RefusedChange(f"Blocks of {entry.entry_id} begins with preflight, run or checkpoint, then ` · ` and "
                                f"what stops: {entry.fields['Blocks']}")
    return entries


def find_headings(text_lines):
    """The index and the text of every heading of a section, without those inside a code block."""
    headings = []
    open_fence = ""
    for line_index, line in enumerate(text_lines):
        fence_match = CODE_FENCE.match(line)
        if fence_match and not open_fence:
            open_fence = fence_match[1]
        elif fence_match and fence_match[1].startswith(open_fence):
            open_fence = ""
        elif line.startswith("## ") and not open_fence:
            headings.append((line_index, line.rstrip()))
    return headings


class TaskText:
    """The text of a task file, with the section of the entries apart. The other lines keep their own line ends."""

    def __init__(self, file_text):
        self.line_end = "\r\n" if "\r\n" in file_text else "\n"
        self.other_lines = file_text.split("\n")
        section_start, section_end = self.find_section()
        section_lines = [line.rstrip("\r") for line in self.other_lines[section_start + 1:section_end]]
        self.leading_lines, self.entries = parse_entries(section_lines)
        del self.other_lines[section_start:section_end]
        self.section_place = section_start

    def find_section(self):
        """Where the section begins and ends. When it is missing, both are the place of the first heading."""
        headings = find_headings(self.other_lines)
        section_ends = [line_index for line_index, _ in headings[1:]] + [len(self.other_lines)]
        for (line_index, heading), section_end in zip(headings, section_ends):
            if heading == SECTION_HEADING:
                return line_index, section_end
        first_heading = headings[0][0] if headings else len(self.other_lines)
        return first_heading, first_heading

    def render(self):
        kept_lines = [line for line in self.leading_lines if line.strip()]
        entry_lines = [line for entry in self.entries for line in entry.source_lines]
        section_lines = []
        if kept_lines or entry_lines:
            blocks = [block for block in (kept_lines, entry_lines) if block]
            section_lines = [SECTION_HEADING, ""] + [line for block in blocks for line in (*block, "")]
        before_text = "".join(f"{line}\n" for line in self.other_lines[:self.section_place])
        section_text = "".join(f"{line}{self.line_end}" for line in section_lines)
        return before_text + section_text + "\n".join(self.other_lines[self.section_place:])

    def ask_entries(self, asked_entries, chat_id, asked_time):
        for entry in asked_entries:
            entry.fields["Chat"] = chat_id
            entry.fields["Asked"] = asked_time
            entry_key = (entry.entry_id, chat_id)
            earlier_index = next((index for index, earlier_entry in enumerate(self.entries)
                                  if (earlier_entry.entry_id, earlier_entry.chat_id) == entry_key), None)
            if earlier_index is None:
                self.entries.append(entry)
            else:
                entry.fields["Asked"] = self.entries[earlier_index].fields.get("Asked", asked_time)
                self.entries[earlier_index] = entry
            entry.source_lines = entry.render_lines()

    def close_entry(self, entry_ref, own_chat):
        """Removes the entry of the ref. Returns it, or None when no entry has that id and that chat."""
        ref_match = ENTRY_REF.match(entry_ref)
        if ref_match is None:
            raise RefusedChange(f"`{entry_ref}` is not the ref of an entry: D1, or D1@<chat>")
        entry_id, chat_prefix = ref_match.groups()
        if not chat_prefix and not own_chat:
            raise RefusedChange(f"without the id of this chat {entry_ref} needs its own: {entry_ref}@<chat>")
        found_entries = [entry for entry in self.entries if entry.entry_id == entry_id
                         and (entry.chat_id.startswith(chat_prefix) if chat_prefix else entry.chat_id == own_chat)]
        if len(found_entries) > 1:
            raise RefusedChange(f"{entry_ref} names {len(found_entries)} entries: write more characters of the chat")
        if not found_entries:
            return None
        self.entries.remove(found_entries[0])
        return found_entries[0]

    def close_earlier_preflights(self, own_chat):
        if not own_chat:
            raise RefusedChange("without the id of this chat its entries cannot be told from the earlier ones")
        closed_entries = [entry for entry in self.entries if entry.is_preflight and entry.chat_id != own_chat]
        self.entries = [entry for entry in self.entries if entry not in closed_entries]
        return closed_entries


class TaskRepository:
    """The task file in its repository, where other sessions commit at the same time."""

    def __init__(self, task_file):
        self.task_file = task_file

    def run_git(self, *git_arguments):
        git_environment = {**os.environ, "LC_ALL": "C", "LANGUAGE": "en"}  # LOCK_ERROR is in English
        return subprocess.run(["git", *git_arguments], cwd=self.task_file.parent, env=git_environment,
                              capture_output=True, encoding="utf-8", errors="replace", stdin=subprocess.DEVNULL)

    def replace_text(self, original_bytes, new_bytes, commit_message):
        """Writes and commits the file. The original text comes back when HEAD does not record the new one."""
        is_committed = False
        try:
            self.task_file.write_bytes(new_bytes)
            self.commit_file(commit_message)
            is_committed = True
        finally:
            if not is_committed and self.task_file.read_bytes() == new_bytes:
                self.task_file.write_bytes(original_bytes)

    def commit_file(self, commit_message):
        file_name = self.task_file.name
        is_new_file = self.run_git("ls-files", "--error-unmatch", "--", file_name).returncode != 0
        if is_new_file:
            self.run_git("add", "--intent-to-add", "--", file_name)
        error_text = ""
        for _ in range(LOCK_ATTEMPTS):
            completed = self.run_git("commit", "--only", "--quiet", "-m", commit_message, "--", file_name)
            if completed.returncode == 0 or self.is_recorded():
                return
            error_text = (completed.stderr + completed.stdout).strip()
            if not LOCK_ERROR.search(error_text):
                break
            time.sleep(1)
        if is_new_file:
            self.run_git("reset", "--quiet", "--", file_name)
        raise RefusedChange(f"git did not commit {file_name}, which is as before:\n{error_text}")

    def is_recorded(self):
        """Whether HEAD has the text of the file: the commit of another session can have taken it."""
        return self.run_git("diff", "--quiet", "HEAD", "--", self.task_file.name).returncode == 0


def commit_subject(task_id, asked_entries, closed_entries):
    changes = [f"{label} {', '.join(entry.entry_id for entry in entries)}"
               for label, entries in (("in attesa dell'umano", asked_entries), ("attese chiuse", closed_entries)) if entries]
    return f"task({task_id}): {'; '.join(changes)}"


def parse_arguments():
    parser = argparse.ArgumentParser(prog="awaiting-answer.sh", allow_abbrev=False)
    parser.add_argument("task_id")
    parser.add_argument("task_file", type=Path)
    parser.add_argument("--ask", action="store_true")
    parser.add_argument("--close", default="")
    parser.add_argument("--close-earlier-preflights", action="store_true")
    parser.add_argument("--chat", default=os.environ.get("CLAUDE_CODE_SESSION_ID", ""))
    parser.add_argument("--asked", default="")
    parser.add_argument("--no-commit", action="store_true")
    arguments = parser.parse_args()
    if arguments.chat and not CHAT_ID.match(arguments.chat):
        raise RefusedChange(f"`{arguments.chat}` is not the id of a chat")
    if arguments.ask and not arguments.chat:
        raise RefusedChange("a question needs its chat: --chat <id>, or CLAUDE_CODE_SESSION_ID")
    if arguments.asked:
        try:
            datetime.strptime(arguments.asked, ASKED_FORMAT)
        except ValueError:
            raise RefusedChange(f"--asked wants YYYY-MM-DD HH:MM: {arguments.asked}") from None
    return arguments


def change_entries(task_text, arguments):
    """Applies the options to the text. Returns the asked and the closed entries."""
    closed_entries = []
    for entry_ref in filter(None, (ref.strip() for ref in arguments.close.split(","))):
        closed_entry = task_text.close_entry(entry_ref, arguments.chat)
        if closed_entry:
            closed_entries.append(closed_entry)
        else:
            print(f"WARNING: {entry_ref} is not in {SECTION_HEADING}, nothing to close", file=sys.stderr)
    if arguments.close_earlier_preflights:
        closed_entries += task_text.close_earlier_preflights(arguments.chat)
    asked_entries = []
    if arguments.ask:
        asked_entries = read_asked_entries(sys.stdin.buffer.read().decode("utf-8"))
        task_text.ask_entries(asked_entries, arguments.chat, arguments.asked or time.strftime(ASKED_FORMAT))
    return asked_entries, closed_entries


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")
    exit_code = NO_COMMIT_EXIT
    try:
        arguments = parse_arguments()
        original_bytes = arguments.task_file.read_bytes()
        task_text = TaskText(original_bytes.decode("utf-8"))
        asked_entries, closed_entries = change_entries(task_text, arguments)
        new_bytes = task_text.render().encode("utf-8")
        has_changes = bool(asked_entries or closed_entries) and new_bytes != original_bytes
        if has_changes and arguments.no_commit:
            arguments.task_file.write_bytes(new_bytes)
        elif has_changes:
            subject = commit_subject(arguments.task_id, asked_entries, closed_entries)
            TaskRepository(arguments.task_file).replace_text(original_bytes, new_bytes, subject)
            print(f"-> commit: {subject}")
            exit_code = 0
    except (RefusedChange, OSError, UnicodeDecodeError) as error:
        print(f"ERROR: {error}", file=sys.stderr)
        return 1
    for entry in task_text.entries:
        print(entry.summary_line())
    print(f"AWAITING_COUNT={len(task_text.entries)}")
    return exit_code


if __name__ == "__main__":
    sys.exit(main())
