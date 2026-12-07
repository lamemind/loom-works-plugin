"""
waiting — la coda delle conversazioni che aspettano l'utente, in ogni progetto.

  stop   hook `Stop`: legge il payload da stdin, riconosce nell'ultimo messaggio
         il motivo dell'attesa e scrive il record della conversazione
  list   stampa la coda in markdown, l'attesa più lunga in testa

Il record, i motivi e le regole di lettura stanno in `docs/waiting-format.md`.
Compass legge gli stessi record con le stesse regole (`waiting.js`): una regola
cambiata qui va cambiata anche là, e il banco `plugin-tests/waiting` esegue
entrambi i lettori sugli stessi file.

Il record viene cancellato da `waiting-hook.sh prompt`, non da qui: quell'hook
scatta a ogni messaggio, e l'avvio di Python si pagherebbe ogni volta.

Uso:
  python -I waiting.py stop < payload
  python -I waiting.py list

Exit: `stop` sempre 0, perché un hook che fallisce disturba il turno; `list` 0.
"""

import json
import os
import re
import sys
import time
from datetime import datetime, timezone

# Con `python -I` la cartella dello script non entra da sola in sys.path. Nessun
# __pycache__: la cartella è la cache del plugin, che non si scrive.
sys.dont_write_bytecode = True
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "orchestrator"))

import orchestrator_common  # noqa: E402  (dopo l'aggiunta della cartella a sys.path)
import report_section  # noqa: E402

WAITING_DIR = os.path.join(os.path.expanduser("~"), ".local", "state", "loom-works", "waiting")
RECORD_MAX_AGE_S = 30 * 24 * 60 * 60
SESSION_ID = re.compile(r"^[0-9A-Za-z-]{8,64}$")

# Un messaggio automatico può aprire un turno prima che l'utente risponda: il
# motivo che pesa di più resta, o un «ho finito, procedo?» coprirebbe un report.
REASON_RANK = {"question": 0, "preflight": 1, "report": 2}

FENCE = re.compile(r"^(```|~~~).*?^\1[^\n]*$", re.M | re.S)
STRETCH = re.compile(r"\{\{([^{}|]*)\|[^{}]*\}\}")
INLINE_CODE = re.compile(r"`[^`\n]*`")

REPORT_TITLE = re.compile(r"^.*🚦 Segnalazioni.*$", re.M)
DECIDED_MARK = "☑"
BLOCKING_ROW = re.compile(r"^\|\s*(S\d+)\b.*\|\s*sì\b[^|]*\|\s*$", re.M)

ITEM_LINE = re.compile(r"^\s*[-*]\s+\*\*([DP])(\d+)\*\*\s+—", re.M)
PREFLIGHT_MARK = re.compile(r"^#{2,4}\s.*\b(?:Domand[ae]|Propost[ae])\b|Strade viste|Smentibile con una parola", re.M)

PROSE_QUESTION = re.compile(
    r"\?(?=\s|$|[*»”\")])"
    r"|\b(?:dimmi|confermi|fammi sapere|decidi|vuoi che|se vuoi|se approvi"
    r"|resta(?:no)? a te|a te (?:la|indicare|decidere)"
    r"|aspett(?:o|a|ano)(?: ancora)? (?:te\b|(?:il|la|le|i|un|una) tu\w+))",
    re.I)


def readable_text(message):
    """Il messaggio come lo legge l'utente: senza blocchi di codice, che citano
    report e domande altrui, e con gli stretch di cc-stretch nella forma breve."""
    return STRETCH.sub(r"\1", FENCE.sub("", message.replace("\r\n", "\n"))).strip()


def report_wait(text):
    titles = list(REPORT_TITLE.finditer(text))
    if not titles:
        return None
    section = text[titles[-1].end():]
    signals = report_section.signals(section)
    if all(DECIDED_MARK in body for _, body in signals):
        return None
    to_answer = [signal for signal, body in signals if not report_section.decided_by_directive(body)]
    blocking = [signal for signal in BLOCKING_ROW.findall(section) if signal in to_answer]
    return {"reason": "report", "signals": len(to_answer), "blocking": len(blocking)}


def preflight_wait(text):
    if not PREFLIGHT_MARK.search(text):
        return None
    items = {match.groups() for match in ITEM_LINE.finditer(text)}
    if not items:
        return None
    return {"reason": "preflight", "questions": sum(1 for kind, _ in items if kind == "D")}


def question_wait(text):
    # Una segnalazione già decisa può contenere un punto di domanda.
    text = report_section.SIGNAL_LINE.sub("", text)
    paragraphs = [paragraph for paragraph in re.split(r"\n\s*\n", text) if paragraph.strip()]
    if not paragraphs or not PROSE_QUESTION.search(INLINE_CODE.sub("", paragraphs[-1])):
        return None
    return {"reason": "question"}


def wait_of(message):
    text = readable_text(message)
    return report_wait(text) or preflight_wait(text) or question_wait(text)


def record_path(session_id):
    return os.path.join(WAITING_DIR, f"{session_id}.json")


def read_json(path):
    try:
        with open(path, encoding="utf-8") as handle:
            data = json.load(handle)
    except (OSError, ValueError):
        return None
    return data if isinstance(data, dict) else None


def text_field(data, name):
    value = data.get(name)
    return value if isinstance(value, str) else ""


def read_text(path):
    try:
        with open(path, encoding="utf-8", errors="replace") as handle:
            return handle.read()
    except OSError:
        return None


def project_label(project_dir):
    config = read_json(os.path.join(project_dir, orchestrator_common.PROJECT_CONFIG)) or {}
    name = text_field(config, "name")
    if not name:
        return os.path.basename(os.path.normpath(project_dir))
    return f"{text_field(config, 'emoji')} {name}".strip()


def guide_file(project_dir, session_id, headless_state):
    """Il file di stato di chi guida un turno headless: `drive-task` o un
    orchestrator. Il record ne porta il path e non il sessionId, perché la guida
    può passare a un'altra conversazione mentre il turno aspetta."""
    loom = os.path.join(project_dir, ".claude", "loom")
    drive = os.path.join(loom, "drive", f"{text_field(headless_state, 'task')}.md")
    if f"sessionId: {session_id}" in (read_text(drive) or ""):
        return drive
    # `T<n>`, oppure `<id>·T<n>` per il perimetro orchestrabile di un altro repo.
    identifier, _, task = text_field(headless_state, "orchestrator").rpartition("·")
    if not task:
        return ""
    root = project_dir
    if identifier:
        root = text_field(headless_state, "orchestratorRoot") or orchestrator_common.project_dir(identifier)
    return os.path.join(root, ".claude", "loom", "orchestrator", f"{task}.md") if root else ""


def build_record(payload, wait, now):
    """Il record della conversazione, o `None` per un processo a cui nessuno può
    rispondere: un `claude -p` che non è un turno di `loom-deck-headless`."""
    session_id = payload["session_id"]
    start_dir = os.environ.get("CLAUDE_PROJECT_DIR") or text_field(payload, "cwd") or os.getcwd()
    project_dir = orchestrator_common.find_project_root(orchestrator_common.native_path(start_dir))
    headless = os.environ.get("CLAUDE_CODE_ENTRYPOINT") == "sdk-cli"
    record = {
        "sessionId": session_id,
        "promptId": text_field(payload, "prompt_id"),
        "since": datetime.fromtimestamp(now, timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "headless": headless,
        "project": project_label(project_dir),
        "projectDir": project_dir,
    }
    if headless:
        state = read_json(os.path.join(project_dir, ".claude", "loom", "headless", f"{session_id}.json"))
        if state is None:
            return None
        record["task"] = text_field(state, "task")
        record["tasksFile"] = os.path.join(project_dir, orchestrator_common.docs_root(project_dir), "tasks.md")
        record["guideFile"] = guide_file(project_dir, session_id, state)
    else:
        bindings = orchestrator_common.load_task_bindings(project_dir)
        record["task"] = bindings.get(session_id) or os.environ.get("LOOM_TASK", "")
    record.update(wait)
    return record


def carry_over(record, previous):
    """Il record nuovo quando l'utente non ha ancora risposto al precedente:
    l'attesa è cominciata allora."""
    merged = dict(record, since=text_field(previous, "since") or record["since"])
    if REASON_RANK.get(previous.get("reason"), -1) > REASON_RANK[record["reason"]]:
        for field in ("signals", "blocking", "questions"):
            merged.pop(field, None)
            if field in previous:
                merged[field] = previous[field]
        merged["reason"] = previous["reason"]
    return merged


def write_record(record):
    os.makedirs(WAITING_DIR, mode=0o700, exist_ok=True)
    path = record_path(record["sessionId"])
    draft = f"{path}.{os.getpid()}.tmp"
    with open(draft, "w", encoding="utf-8", newline="\n") as handle:
        json.dump(record, handle, ensure_ascii=False, indent=2)
        handle.write("\n")
    os.replace(draft, path)


def prune_old_records(now):
    for name in os.listdir(WAITING_DIR):
        path = os.path.join(WAITING_DIR, name)
        try:
            if now - os.path.getmtime(path) > RECORD_MAX_AGE_S:
                os.unlink(path)
        except OSError:
            pass


def command_stop():
    payload = json.loads(sys.stdin.buffer.read().decode("utf-8", "replace"))
    session_id = payload.get("session_id")
    if not isinstance(session_id, str) or not SESSION_ID.match(session_id):
        return
    now = time.time()
    previous = read_json(record_path(session_id))
    # Un altro hook `Stop` può far proseguire il turno: il record scritto al primo
    # Stop descrive un messaggio che non è più l'ultimo.
    if previous and previous.get("promptId") and previous["promptId"] == payload.get("prompt_id"):
        os.unlink(record_path(session_id))
        previous = None
    wait = wait_of(text_field(payload, "last_assistant_message"))
    record = build_record(payload, wait, now) if wait else None
    if record is None:
        return
    write_record(carry_over(record, previous) if previous else record)
    prune_old_records(now)


class LiveTab:
    def __init__(self, entry):
        self.session_id = entry["sessionId"]
        self.name = text_field(entry, "name")
        self.cwd = entry["cwd"]
        self.status = text_field(entry, "status")
        self.waiting_for = text_field(entry, "waitingFor")
        since = entry.get("statusUpdatedAt")
        self.status_since = since / 1000.0 if isinstance(since, (int, float)) else time.time()

    @property
    def asks(self):
        """Ferma su una domanda o su un permesso. `dialog open` è un menu che
        l'utente ha lasciato aperto: nessuno aspetta una risposta."""
        return self.status == "waiting" and self.waiting_for != "dialog open"


def live_tabs():
    registry_dir = os.path.join(orchestrator_common.claude_home(), "sessions")
    tabs = {}
    try:
        names = os.listdir(registry_dir)
    except OSError:
        return tabs
    for name in names:
        stem = name[:-5]
        if not name.endswith(".json") or not stem.isdigit():
            continue
        entry = orchestrator_common.parse_registry_entry(read_text(os.path.join(registry_dir, name)) or "")
        if entry is None or orchestrator_common.process_class(entry) != "tab":
            continue
        if orchestrator_common.process_is_alive(int(stem), entry["procStart"]) is not False:
            tabs[entry["sessionId"]] = LiveTab(entry)
    return tabs


def same_session(first, second):
    """Uno stato scritto da una skill può portare il sessionId corto."""
    return len(first) >= 8 and len(second) >= 8 and (first.startswith(second) or second.startswith(first))


GUIDE_LINE = re.compile(r"^Stato:\s*(?:(?:aperto|attiva|in passaggio)\s*·|passata a)\s*([0-9A-Za-z-]+)", re.M)


def guide_tab(record, tabs):
    path = text_field(record, "guideFile")
    match = GUIDE_LINE.search(read_text(path) or "") if path else None
    if match is None:
        return None
    return next((tab for tab in tabs.values() if same_session(tab.session_id, match.group(1))), None)


def task_is_closed(record):
    """✔️ nella tabella di `tasks.md`, oppure una riga che la prune ha tolto."""
    task, path = text_field(record, "task"), text_field(record, "tasksFile")
    text = read_text(path) if task and path else None
    if text is None:
        return False
    row = re.search(rf"^\|\s*{re.escape(task)}\s*\|(.*)$", text, re.M)
    return row is None or "✔" in "|".join(row.group(1).split("|")[:2])


def waiting_queue():
    """Le voci della coda, l'attesa più lunga in testa: una per conversazione."""
    tabs = live_tabs()
    queue = []
    for tab in tabs.values():
        if not tab.asks:
            continue
        project_dir = orchestrator_common.find_project_root(tab.cwd)
        title_task = re.search(r"\bT\d+\b", tab.name)
        task = orchestrator_common.load_task_bindings(project_dir).get(tab.session_id)
        queue.append({"sessionId": tab.session_id, "since": tab.status_since, "reason": "ask", "headless": False,
                      "project": project_label(project_dir), "task": task or (title_task and title_task.group(0)) or "",
                      "tab": tab})
    asking = {entry["sessionId"] for entry in queue}
    try:
        names = sorted(os.listdir(WAITING_DIR))
    except OSError:
        names = []
    for name in names:
        record = read_json(os.path.join(WAITING_DIR, name)) if name.endswith(".json") else None
        if record is None or name[:-5] != record.get("sessionId") or record["sessionId"] in asking:
            continue
        try:
            since = datetime.strptime(text_field(record, "since"), "%Y-%m-%dT%H:%M:%SZ")
        except ValueError:
            continue
        tab = tabs.get(record["sessionId"])
        if tab is None:
            if not record.get("headless") or task_is_closed(record):
                continue
            tab = guide_tab(record, tabs)
        queue.append(dict(record, since=since.replace(tzinfo=timezone.utc).timestamp(), tab=tab))
    return sorted(queue, key=lambda entry: (entry["since"], entry["sessionId"]))


def counted(number, singular, plural):
    return f"{number} {singular if number == 1 else plural}"


def reason_text(entry):
    reason = entry.get("reason")
    if reason == "ask":
        return "domanda o permesso"
    if reason == "report":
        text = f"report: {counted(entry.get('signals', 0), 'segnalazione', 'segnalazioni')}"
        blocking = entry.get("blocking", 0)
        return f"{text}, {blocking} {'blocca' if blocking == 1 else 'bloccano'}" if blocking else text
    if reason == "preflight":
        questions = entry.get("questions", 0)
        return f"preflight: {counted(questions, 'domanda', 'domande')}" if questions else "preflight: proposte"
    return "domanda in prosa"


def wait_text(seconds):
    minutes = max(0, int(seconds // 60))
    if minutes < 60:
        return f"{minutes}m"
    if minutes < 24 * 60:
        return f"{minutes // 60}h {minutes % 60}m"
    return f"{minutes // (24 * 60)}g {minutes // 60 % 24}h"


def answer_place(entry):
    tab = entry["tab"]
    if tab is None:
        return f"da riprendere dal deck: {entry['sessionId'][:8]}"
    name = tab.name or tab.session_id[:8]
    return f"guida: {name}" if tab.session_id != entry["sessionId"] else name


def cell(text):
    return text.replace("|", "\\|").replace("\n", " ").strip() or "—"


def command_list():
    queue = waiting_queue()
    if not queue:
        print("Nessuna conversazione ti aspetta.")
        return
    now = time.time()
    print(counted(len(queue), "conversazione ti aspetta", "conversazioni ti aspettano") + ".\n")
    print("| Progetto | Task | Motivo | Attesa | Dove si risponde |")
    print("| --- | --- | --- | --- | --- |")
    for entry in queue:
        cells = (text_field(entry, "project"), text_field(entry, "task"), reason_text(entry),
                 wait_text(now - entry["since"]), answer_place(entry))
        print("| " + " | ".join(cell(text) for text in cells) + " |")


def main():
    orchestrator_common.setup_stdout()
    command = sys.argv[1] if len(sys.argv) == 2 else ""
    if command == "stop":
        try:
            command_stop()
        except (OSError, ValueError, KeyError, AttributeError, TypeError) as error:
            print(f"waiting: {error}", file=sys.stderr)
        return 0
    if command == "list":
        command_list()
        return 0
    print(__doc__.strip(), file=sys.stderr)
    return 2


if __name__ == "__main__":
    sys.exit(main())
