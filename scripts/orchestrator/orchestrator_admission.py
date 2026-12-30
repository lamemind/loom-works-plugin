"""
The admission of an orchestrator: one orchestrator at a time in each project.

An orchestrator is admitted when it passes the last entry check, that is
`orchestrator_state.py check`. The admission is a record in
`~/.claude/loom-works/orchestrator-admissions.json`, one file for every project
of this machine, because two perimeters of different projects can meet in a
third one. The check and the record are a single operation under a lock, so of
two orchestrators launched at the same time only one is admitted.

The projects of a perimeter are the project of its task file and those of its
open members, read at the moment of the check. A record occupies them while its
conversation, or the successor that is taking over from it, has a live process,
the memory of the perimeter is not `ferma`, and the perimeter still has work.

A new admission revokes the older records that share a project with it: they do
not occupy it any more, but their chat can be reopened. The flow script
(`flow_engine.py`) opens steps only for an admitted orchestrator, so a reopened
one stays still until the skill is launched again.

A revoked record stays in the file as long as the memory of its perimeter names
its conversation. Without it, the reopened chat would look like an orchestrator
launched by a version of the plugin that had no admissions, whose only proof is
that memory.
"""

import contextlib
import glob
import json
import os
import time

import file_lock
import flow_log
import orchestration_schedule
import orchestrator_common
import orchestrator_state
import perimeter
import task_refs

ADMITTED, REVOKED = "admitted", "revoked"
LOCK_TIMEOUT_S = 60
REGISTRY_ATTEMPTS = 10
REGISTRY_RETRY_S = 0.2


class AdmissionError(Exception):
    """The check has no answer: the orchestrator must not start."""


class Occupant:
    """An orchestrator that occupies some of the projects of another perimeter."""

    def __init__(self, record, session_id, session_name, shared_projects):
        self.session_id = session_id
        self.session_name = session_name
        self.project_root = record["root"]
        self.perimeter_reference = task_refs.Repos(record["root"]).qualify(record["perimeter"])
        self.perimeter_title = perimeter_title(record["root"], record["perimeter"])
        self.shared_projects = shared_projects

    def winner_fields(self):
        return {"session": self.session_id, "perimeter": self.perimeter_reference, "projects": self.shared_projects}


def admissions_path():
    return os.path.join(orchestrator_common.claude_home(), "loom-works", "orchestrator-admissions.json")


@contextlib.contextmanager
def admissions_lock():
    os.makedirs(os.path.dirname(admissions_path()), exist_ok=True)
    admission_lock = file_lock.FileLock(admissions_path() + ".lock")
    try:
        if not admission_lock.acquire_within(LOCK_TIMEOUT_S):
            raise AdmissionError(f"un altro controllo tiene {admissions_path()}.lock da più di {LOCK_TIMEOUT_S} secondi")
        yield
    finally:
        admission_lock.release_lock()


def read_records():
    try:
        with open(admissions_path(), encoding="utf-8") as admissions_handle:
            return json.load(admissions_handle)["admissions"]
    except FileNotFoundError:
        return []
    except (OSError, ValueError, KeyError, TypeError) as error:
        raise AdmissionError(f"registro delle ammissioni illeggibile: {admissions_path()} ({error})") from error


def save_records(records):
    temporary_path = admissions_path() + ".tmp"
    with open(temporary_path, "w", encoding="utf-8") as admissions_handle:
        json.dump({"admissions": [record for record in records if is_needed(record)]}, admissions_handle,
                  ensure_ascii=False, indent=1)
    os.replace(temporary_path, admissions_path())


def new_record(session_id, project_root, perimeter_id, created_on, projects):
    return {"session": session_id, "root": project_root, "perimeter": perimeter_id, "created_on": created_on,
            "projects": projects, "memory_stamp": memory_stamp(project_root, perimeter_id),
            "state": ADMITTED, "changed_at": flow_log.now_iso()}


def revoke_record(record, winner_fields=None):
    record.update(state=REVOKED, changed_at=flow_log.now_iso(), winner=winner_fields)


def is_same_perimeter(record, project_root, perimeter_id):
    return record["perimeter"] == perimeter_id and \
        os.path.realpath(record["root"]) == os.path.realpath(project_root)


def find_record(records, project_root, perimeter_id, session_id):
    return next((record for record in records if is_same_perimeter(record, project_root, perimeter_id)
                 and orchestrator_state.same_session(record["session"], session_id)), None)


def memory_path(project_root, perimeter_id):
    return orchestrator_state.state_paths(project_root, perimeter_id)["state"]


def memory_stamp(project_root, perimeter_id):
    """Tells a `ferma` written before the admission, by the previous round, from the stop of this one."""
    try:
        return os.stat(memory_path(project_root, perimeter_id)).st_mtime_ns
    except OSError:
        return None


def memory_head(record):
    """The head of the memory of the perimeter, `None` when it belongs to another task or cannot be read."""
    try:
        head = orchestrator_state.read_head(memory_path(record["root"], record["perimeter"]))
    except OSError:
        return None
    if head is None or head["perimeter"] != record["perimeter"] or head["created_on"] != record["created_on"]:
        return None
    return head


def is_needed(record):
    if record["state"] == ADMITTED:
        return True
    head = memory_head(record)
    return head is not None and head["kind"] != "ferma" and any(
        orchestrator_state.same_session(session_id, record["session"]) for session_id in (head["holder"], head.get("from")))


def is_handover_to(record, head, session_id):
    """The orchestrator of the record has passed the perimeter to `session_id`."""
    return head is not None and head["kind"] == "passata" \
        and orchestrator_state.same_session(head["holder"], session_id) \
        and orchestrator_state.same_session(head.get("from") or record["session"], record["session"])


def read_live_sessions():
    """The live conversations of every project. An entry that Claude Code is rewriting is read again: a missing
    conversation would leave its projects free."""
    for _ in range(REGISTRY_ATTEMPTS):
        registry = orchestrator_common.read_registry()
        if not registry.readable:
            raise AdmissionError("registro delle sessioni illeggibile: ~/.claude/sessions")
        if not registry.unreadable:
            return registry.sessions
        time.sleep(REGISTRY_RETRY_S)
    entry_names = ", ".join(f"{process_id}.json" for process_id in sorted(registry.unreadable))
    raise AdmissionError(f"voci illeggibili nel registro delle sessioni: {entry_names} in ~/.claude/sessions")


def find_session(live_sessions, session_id):
    return next((live_session for live_session in live_sessions
                 if orchestrator_state.same_session(live_session.session_id, session_id)), None)


def leading_session(record, live_sessions):
    """The live conversation that leads the perimeter of the record, `None` when nobody does."""
    head = memory_head(record)
    if head is not None and head["kind"] == "ferma" \
            and memory_stamp(record["root"], record["perimeter"]) != record.get("memory_stamp"):
        return None
    leader_session = find_session(live_sessions, record["session"])
    if leader_session is not None:
        return leader_session
    if head is None or not is_handover_to(record, head, head["holder"]):
        return None
    # A successor goes through the entry checks in one turn: when it is idle,
    # one of them has stopped it.
    heir_session = find_session(live_sessions, head["holder"])
    return heir_session if heir_session is not None and heir_session.status != "idle" else None


def project_name(project_root):
    return orchestrator_common.project_id(project_root) or os.path.realpath(project_root)


def task_rows(project_root):
    if not os.path.isfile(orchestrator_common.tasks_list(project_root)):
        raise AdmissionError(f"lista delle task assente in {project_root}")
    return perimeter.overview_rows(task_refs.Repos(project_root).tasks_md_lines(project_root))


def perimeter_title(project_root, perimeter_id):
    try:
        return task_rows(project_root).get(perimeter_id, ("", ""))[1]
    except AdmissionError:
        return ""


def read_open_projects(project_root, perimeter_id):
    """`(projects, open members)` of a perimeter. The open members are those that keep a round of the flow script
    open: a member of a project that is not registered counts, and a closed one, one without a task file and a nested
    perimeter do not."""
    members, _, unresolved_members = orchestration_schedule.read_members(project_root, perimeter_id)
    snapshot = perimeter.snapshot(project_root, perimeter_id, members + unresolved_members)
    open_members = [member for member in snapshot["members"]
                    if snapshot["tasks"][member]["next"] not in orchestration_schedule.NOT_RUNNABLE]
    own_project = project_name(project_root)
    projects = {task_refs.project_of(member) or own_project for member in open_members} | {own_project}
    return sorted(projects), open_members


def read_other_perimeter(record):
    """`(projects, is concluded)` of the perimeter of a record. A perimeter that cannot be read is not concluded, and
    has the projects that it had at its admission."""
    project_root, perimeter_id = record["root"], record["perimeter"]
    try:
        overview_row = task_rows(project_root).get(perimeter_id)
        created_on = orchestrator_state.perimeter_created_on(project_root, perimeter_id)
        if overview_row is None or perimeter.normalize_glyph(overview_row[0]) == orchestration_schedule.CLOSED \
                or created_on not in (None, record["created_on"]):
            return [project_name(project_root)], True
        projects, open_members = read_open_projects(project_root, perimeter_id)
        return projects, not open_members
    except (AdmissionError, orchestration_schedule.PlanError, OSError):
        return record["projects"] or [project_name(project_root)], False


def unregistered_records(records, live_sessions, own_root):
    """The orchestrators launched by a version of the plugin without admissions. An orchestrator writes the head of its
    memory only after the entry checks, so that head is their proof."""
    project_roots = {orchestrator_common.find_project_root(orchestrator_common.native_path(live_session.cwd))
                     for live_session in live_sessions} | {own_root}
    found_records = []
    for project_root in sorted(project_roots):
        memory_pattern = os.path.join(glob.escape(os.path.join(project_root, orchestrator_state.STATE_DIR)), "T*.md")
        for path in sorted(glob.glob(memory_pattern)):
            try:
                head = orchestrator_state.read_head(path)
            except OSError:
                continue
            if head is None or head["kind"] == "ferma":
                continue
            leader_id = head.get("from") or head["holder"]
            if find_record(records, project_root, head["perimeter"], leader_id) is None:
                found_records.append(new_record(leader_id, project_root, head["perimeter"], head["created_on"], []))
    return found_records


def request_admission(project_root, perimeter_id, created_on, own_session):
    """Admits the orchestrator and returns an empty list, or refuses it and returns the occupants of its projects."""
    try:
        own_projects, _ = read_open_projects(project_root, perimeter_id)
    except orchestration_schedule.PlanError as error:
        raise AdmissionError(str(error)) from error
    own_record = new_record(own_session, project_root, perimeter_id, created_on, own_projects)
    with admissions_lock():
        records = read_records()
        live_sessions = read_live_sessions()
        earlier_record = find_record(records, project_root, perimeter_id, own_session)
        other_records = [record for record in records if record is not earlier_record]
        found_records = unregistered_records(records, live_sessions, project_root)
        occupants, free_records = compare_records(own_record, other_records + found_records, live_sessions)
        if occupants:
            revoke_record(own_record, occupants[0].winner_fields())
        else:
            for record, shared_projects in free_records:
                revoke_record(record, {"session": own_session, "projects": shared_projects,
                                       "perimeter": task_refs.Repos(project_root).qualify(perimeter_id)})
        revoked_records = [record for record in found_records if record["state"] == REVOKED]
        save_records(other_records + revoked_records + [own_record])
    return occupants


def compare_records(own_record, other_records, live_sessions):
    """`(occupants, free records)`: the admitted records that share a project with `own_record`, divided by whether they
    occupy it. A free record comes with the shared projects."""
    occupants, free_records = [], []
    for record in other_records:
        if record["state"] != ADMITTED or orchestrator_state.same_session(record["session"], own_record["session"]):
            continue
        other_projects, is_concluded = read_other_perimeter(record)
        shared_projects = sorted(set(own_record["projects"]) & set(other_projects))
        if not shared_projects:
            continue
        is_predecessor = is_same_perimeter(record, own_record["root"], own_record["perimeter"]) \
            and is_handover_to(record, memory_head(record), own_record["session"])
        leader_session = None if is_concluded or is_predecessor else leading_session(record, live_sessions)
        if leader_session is None:
            free_records.append((record, shared_projects))
        else:
            occupants.append(Occupant(record, leader_session.session_id, leader_session.name, shared_projects))
    return occupants, free_records


def withdraw_admission(project_root, perimeter_id, own_session):
    """An orchestrator stopped at its launch does not occupy its projects, even when an earlier launch was admitted."""
    with admissions_lock():
        records = read_records()
        own_record = find_record(records, project_root, perimeter_id, own_session)
        if own_record is None or own_record["state"] != ADMITTED:
            return False
        revoke_record(own_record)
        save_records(records)
    return True


def is_revoked(project_root, perimeter_id, session_id):
    record = find_record(read_records(), project_root, perimeter_id, session_id)
    return record is not None and record["state"] == REVOKED


def holder_occupant(project_root, perimeter_id, head):
    """The live orchestrator that holds the memory of the same perimeter, as the occupant of all its projects."""
    try:
        projects, _ = read_open_projects(project_root, perimeter_id)
    except orchestration_schedule.PlanError:
        projects = [project_name(project_root)]
    record = new_record(head["holder"], project_root, perimeter_id, head["created_on"], projects)
    holder_session = find_session(read_live_sessions(), head["holder"])
    return Occupant(record, head["holder"], holder_session.name if holder_session else "", projects)


def refusal_lines(occupants):
    lines = []
    for occupant in occupants:
        project_list = ", ".join(occupant.shared_projects)
        title = f" ({occupant.perimeter_title})" if occupant.perimeter_title else ""
        name = f" «{occupant.session_name}»" if occupant.session_name else ""
        subject = f"Il progetto {project_list} è occupato" if len(occupant.shared_projects) == 1 \
            else f"I progetti {project_list} sono occupati"
        lines.append(f"OCCUPATO|{','.join(occupant.shared_projects)}|{occupant.perimeter_reference}"
                     f"|{occupant.session_id}|{occupant.project_root}")
        lines.append(f"MESSAGGIO|{subject} dall'orchestrator di {occupant.perimeter_reference}{title}, "
                     f"nella conversazione {occupant.session_id}{name}.")
    lines.append("MESSAGGIO|Le strade sono due: aspettare che ogni progetto torni libero, oppure fermare nella sua chat "
                 "ogni orchestrator nominato. Poi l'utente rilancia la skill.")
    return lines


def current_record(project_root, perimeter_id, session_id):
    """The record of an orchestrator, read under the lock: a check in progress may have found its chat closed and be
    about to revoke it."""
    with admissions_lock():
        return find_record(read_records(), project_root, perimeter_id, session_id)


def admission_loss(record):
    """Why the orchestrator of the record cannot open steps, or an empty string when it is admitted."""
    if record is not None and record["state"] == ADMITTED:
        return ""
    winner = (record or {}).get("winner")
    if not winner:
        return "l'orchestrator non ha un'ammissione valida: non apre altri passi finché l'umano non rilancia la skill"
    return (f"{', '.join(winner['projects'])}: il progetto è passato all'orchestrator di {winner['perimeter']}, "
            f"conversazione {winner['session']}; questo orchestrator non apre altri passi finché l'umano non rilancia la skill")
