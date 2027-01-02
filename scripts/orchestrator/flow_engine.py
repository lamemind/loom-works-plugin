"""
flow_engine — il processo del flusso: porta il flusso meccanico di un giro.

A ogni giro di `--poll-seconds`, in quest'ordine:

  1. l'orchestrator: la testa di `T<id>.md` dice chi è (`Stato: attiva · <sid>`,
     `passata a <sid>`), e il registro dei vivi se è vivo. `ferma` chiude il
     processo: l'orchestrator si è fermato;
  2. il piano: riletto quando il file cambia, e verificato (`orchestration_schedule.check`);
  3. gli scanner del monitor (`watch_sessions.py`), col loro stato in
     `T<id>-watch.json`: ogni evento del perimetro orchestrabile diventa una riga del flusso.
     Gli scanner girano anche sul repo di ogni membro di un altro repo, con
     uno stato per repo, e i loro eventi portano gli id qualificati;
  4. gli ordini dell'orchestrator (`T<id>-ordini.jsonl`);
  5. i passi aperti: l'esito di ogni turno headless finito, classificato a
     lista bianca (`flow_turns`), e il passo successivo dello stesso ciclo —
     la richiesta di checkpoint dopo un run pulito;
  6. i passi nuovi: i membri pronti secondo il piano — `dopo`, risorse, nessuna
     conversazione viva sulla task, nessun passo guidato con `drive-task`, un
     checkpoint alla volta —, poi il checkpoint del perimetro orchestrabile a
     fine giro. Con ogni membro concluso e quel checkpoint terminato lo script
     ferma l'orchestrator, e il processo si chiude (`stop_orchestrator`);
  7. il keep-alive della cache dell'orchestrator.

Ogni decisione che chiede un giudizio diventa una riga `risveglio`: domande,
esiti non classificati, errori, permessi negati, un piano che non vale, un giro
che non ha più niente da lanciare, la soglia di contesto, gli eventi di una tab
dell'orchestrator. Il resto lo porta lo script, senza svegliare nessuno.

Senza un orchestrator vivo, e ammesso ai progetti del perimetro
(`orchestrator_admission.py`), lo script non apre passi e non manda messaggi: i
turni in corso finiscono, il loro esito si scrive, e i risvegli aspettano chi si
riattacca. Un membro di un altro repo si apre nel suo repo, con l'identità
`<id>·T<n>` dell'orchestrator (`docs/perimeter-format.md` §L'esecuzione nel
repo del membro). Dal gradino del 100% della soglia di contesto il giro è in chiusura:
nessun passo nuovo, ma i cicli aperti arrivano al checkpoint, e il checkpoint
del perimetro orchestrabile parte a fine giro.
"""

import os
import time
import types

import deliverables
import drive_state
import flow_deck
import flow_log
import flow_turns
import perimeter
import orchestrator_admission
import orchestrator_common
import orchestrator_state
import orchestration_schedule
import task_refs
import watch_sessions

REVERIFY_S = 600
CLOSING_STEP = 100
KEEPALIVE_MAX = 25
# Gli eventi di una tab aperta dall'orchestrator che lo svegliano: fine
# turno, domanda, permesso, chiusura, stallo.
TAB_WAKE_KINDS = ("turno", "domanda", "permesso", "fine", "ferma")
STEP_FIELDS = ("membro", "passo", "fase", "sessione", "titolo", "dlv", "turno", "genere", "corrente",
               "atteso", "avanzamenti", "motivo_checkpoint", "dettaglio")
NOT_RUNNABLE = orchestration_schedule.NOT_RUNNABLE
CLOSED = orchestration_schedule.CLOSED
# Un membro di un repo che il registro dei progetti non risolve: lo script non
# lo apre, e il giro resta aperto finché il progetto non si registra.
UNRESOLVED = "irrisolto"
ROUND_FINISHED = "fine giro"

CHECKPOINT_MESSAGE = """Checkpoint del ciclo: lancia /loom-works:checkpoint-task {member} — richiesta automatica del flusso dell'orchestrator di {head}.

{why} Il ciclo passa quindi al checkpoint in questa conversazione, che ha il contesto del run."""
CHECKPOINT_WHY = {
    "run": "Il tuo run si è chiuso con tutti i DLV del suo perimetro eseguibile spuntati.",
    "ordine": "L'orchestrator ha letto il tuo ultimo turno e lascia proseguire il ciclo.",
}


def first_line(text):
    return orchestrator_common.first_meaningful_line(text or "")[:200]


class Engine:
    def __init__(self, project_root, head, threshold=0, poll_seconds=15, stall_minutes=10,
                 keepalive_minutes=55):
        self.root = project_root
        self.head = head
        self.poll_seconds = poll_seconds
        self.keepalive_s = keepalive_minutes * 60
        self.paths = flow_log.paths(project_root, head)
        os.makedirs(self.paths["dir"], exist_ok=True)
        self.round, _ = flow_log.replay(self.paths["flow"], head)
        self.writer = flow_log.FlowWriter(self.paths["flow"], self.round.last_seq)
        self.watch_state = watch_sessions.load_state(self.paths["watch"])
        repos = {"root": project_root}
        for relative_path in watch_sessions.submodule_paths(project_root):
            repos[relative_path] = os.path.join(project_root, relative_path)
        self.settings = types.SimpleNamespace(
            project_root=project_root, repos=repos, own_session="", stall_minutes=stall_minutes, context_threshold=threshold,
            poll_seconds=poll_seconds)
        self.threshold = threshold
        self.plan = None
        self.plan_ok = False
        self.plan_signature = None
        self.plan_problem = None
        if self.round.plan is not None and self.round.plan.get("stato") == "non valido":
            self.plan_problem = self.round.plan.get("motivo")
        self.verify_due = True
        self.last_verify = 0.0
        self.members = []
        self.snapshot = None
        self.orchestrator = None
        self.orchestrator_alive = False
        self.orchestrator_admitted = False
        self.is_handover = False
        self.is_leading = False
        self.has_stopped = False
        self.marks = {}
        self.repos = task_refs.Repos(project_root)
        self.round_wakes = {row.get("firma") for row in self.round.wakes if row.get("firma")}

    def member_root(self, member):
        """La cartella del repo del membro, `None` se il suo progetto non si
        risolve."""
        return self.repos.root_of(member)

    def identity(self, member):
        """L'identità dell'orchestrator nel repo del membro: `T<n>` nel proprio
        repo, `<id>·T<n>` in quello di un membro di un altro repo, con l'`id`
        del progetto del perimetro."""
        return self.foreign_identity() if task_refs.project_of(member) else self.head

    def foreign_identity(self):
        if not self.repos.own:
            return self.head
        return f"{self.repos.own}{task_refs.SEPARATOR}{self.head}"

    def write(self, kind, **fields):
        row = self.writer.append(kind, **fields)
        self.round.apply(row)
        return row

    def write_step(self, step, **changes):
        fields = {key: step[key] for key in STEP_FIELDS if key in step}
        fields.update(changes)
        return self.write("passo", **{key: value for key, value in fields.items() if value is not None})

    def wake(self, reason, member=None, session=None, detail=None, signature=None):
        if signature is not None:
            if signature in self.round_wakes:
                return None
            self.round_wakes.add(signature)
        return self.write("risveglio", motivo=reason, membro=member, sessione=session, dettaglio=detail,
                          firma=signature)

    def hold(self, member, reason, detail=None):
        """Un membro su cui lo script non apre passi finché un ordine non lo
        libera, e il risveglio che lo dice."""
        if member in self.round.held:
            return
        self.write("fermo", membro=member, motivo=reason)
        self.wake(reason, member=member, detail=detail)

    def read_orchestrator(self):
        """Chi è l'orchestrator, dalla testa del suo stato: `False` se si è fermato."""
        try:
            head = orchestrator_state.read_head(self.paths["state"])
        except OSError:
            head = None
        if head is None or head.get("perimeter") != self.head:
            self.orchestrator = None
            return True
        if head["kind"] == "ferma":
            last_wake = self.round.last_wake(exclude_keepalive=True)
            if last_wake is not None and last_wake.get("motivo") == ROUND_FINISHED:
                # A process interrupted between the two writes of `stop_orchestrator`.
                self.withdraw_admission(head["holder"])
            return False
        self.orchestrator = head["holder"]
        self.is_handover = head["kind"] == "passata"
        self.is_leading = head["kind"] == "attiva"
        return True

    def refresh_admission(self):
        """Whether the orchestrator is still admitted to its projects. A chat reopened after another orchestrator took
        one of them is alive and not admitted: it is woken once, to tell the human. A successor is not woken, because
        it gets its admission from the entry checks that it is running."""
        self.orchestrator_admitted = False
        if not self.orchestrator_alive:
            return
        try:
            record = orchestrator_admission.current_record(self.root, self.head, self.orchestrator)
            loss_reason = orchestrator_admission.admission_loss(record)
        except orchestrator_admission.AdmissionError as error:
            record, loss_reason = None, str(error)
        self.orchestrator_admitted = not loss_reason
        if loss_reason and not self.is_handover:
            changed_at = record["changed_at"] if record is not None else loss_reason
            self.wake("progetto occupato", session=self.orchestrator, detail=loss_reason,
                      signature=f"progetto occupato:{self.orchestrator}:{changed_at}")

    def can_act(self):
        """The script opens steps and sends messages only on behalf of a live and admitted orchestrator."""
        return self.orchestrator_alive and self.orchestrator_admitted

    def closing(self):
        """Il giro è in chiusura: il contesto dell'orchestrator di adesso ha
        passato il 100% della soglia."""
        context = self.watch_state.get("context")
        live = watch_sessions.own_live
        if not self.threshold or not isinstance(context, dict) or live is None:
            return False
        return context.get("session_id") == live["session_id"] and max(context.get("said") or [0]) >= CLOSING_STEP

    def refresh_plan(self):
        path, reason = orchestration_schedule.plan_path(self.root, self.head)
        try:
            info = os.stat(path) if path else None
            signature = (info.st_mtime_ns, info.st_size) if info else None
        except OSError:
            signature = None
        if signature == self.plan_signature and self.plan_signature is not None:
            return
        self.plan_signature = signature
        self.verify_due = True

    def verify(self):
        self.verify_due = False
        self.last_verify = time.time()
        try:
            result = orchestration_schedule.check(self.root, self.head, history=False)
        except orchestration_schedule.PlanError as error:
            self.write("guasto", dove="verify", errore=str(error))
            return
        if result.plan is not None:
            self.plan = result.plan
        # Un membro di un repo non risolto resta nella lettura del perimetro: non
        # parte, e il risveglio `fermo` dice perché.
        self.members = result.members + result.unresolved
        if result.blocking:
            problem = "; ".join(result.errors + [f"{kind} {who}: {detail}" for kind, who, detail in result.diffs])
            if self.plan_ok or problem != self.plan_problem:
                self.write("piano", stato="non valido", motivo=problem)
                self.wake("piano", detail=problem, signature=f"piano:{self.plan_signature}:{problem}")
            self.plan_ok = False
            self.plan_problem = problem
            return
        last = self.round.plan or {}
        if last.get("stato") != "valido" or last.get("sha") != self.plan.sha[:12]:
            self.write("piano", stato="valido", sha=self.plan.sha[:12], membri=self.plan.ids)
        self.plan_ok = True
        self.plan_problem = None

    def refresh_snapshot(self):
        members = self.members or (self.plan.ids if self.plan else [])
        # Una lettura nuova dei repo a ogni giro: un progetto registrato a giro
        # avviato si risolve al giro dopo, senza riavviare il processo.
        self.repos = task_refs.Repos(self.root)
        self.snapshot = perimeter.snapshot(self.root, self.head, members, self.repos)
        if self.round.before is None and self.plan_ok:
            figures = {task_id: {key: self.snapshot["tasks"][task_id][key] for key in ("prog", "dlv", "ac", "title")}
                       for task_id in [self.head] + self.snapshot["members"]}
            self.write("prima", cifre=figures)

    def task(self, task_id):
        return (self.snapshot or {}).get("tasks", {}).get(task_id)

    def is_closed(self, task_id):
        task = self.task(task_id)
        if task is not None:
            return task.get("next") == "chiusa" or task.get("prog") == CLOSED
        if self.snapshot is None:
            return False
        return perimeter.progress_of(self.snapshot, task_id) == CLOSED

    def scan(self):
        self.marks = orchestrator_common.load_orchestrator_marks(self.root)
        self.settings.own_session = self.orchestrator or ""
        watch_sessions.sink = self.on_event
        started = time.time()
        for scanner in (watch_sessions.scan_sessions, watch_sessions.scan_context, watch_sessions.scan_task_files,
                        watch_sessions.scan_progress_table, watch_sessions.scan_git):
            try:
                scanner(self.watch_state, self.settings)
            except Exception as error:  # una fonte che si rompe non ferma il flusso
                self.write("guasto", dove=scanner.__name__, errore=f"{type(error).__name__}: {error}")
        self.watch_state["initialized"] = True
        self.watch_state["last_scan"] = started
        live = watch_sessions.own_live
        self.scan_elsewhere(started)
        watch_sessions.own_live = live
        self.orchestrator_alive = live is not None and bool(self.orchestrator) \
            and live["session_id"].startswith(self.orchestrator)

    def foreign_roots(self):
        """id del progetto → cartella, per ogni repo di un membro di un altro
        repo che si risolve."""
        roots = {}
        for member in self.relevant_tasks():
            project = task_refs.project_of(member)
            if project and project not in roots:
                root = self.member_root(member)
                if root is not None:
                    roots[project] = root
        return roots

    def scan_elsewhere(self, started):
        """Gli scanner del monitor sul repo di ogni membro di un altro repo:
        sessioni, task file, `tasks.md` e git di quel repo, con uno stato per
        repo in `altrove`. Senza, una tab aperta dall'utente sul membro nel suo
        repo non sarebbe una conversazione viva sulla task, e lo script aprirebbe
        un turno headless in parallelo. Gli id degli eventi escono qualificati.
        Il contesto dell'orchestrator non si misura qui: l'orchestrator vive nel
        repo del perimetro."""
        elsewhere = self.watch_state.setdefault("altrove", {})
        for project, root in self.foreign_roots().items():
            state = elsewhere.setdefault(project, {})
            for section in ("processes", "task_files", "progress", "git_refs"):
                state.setdefault(section, {})
            state.setdefault("own_processes", [])
            settings = types.SimpleNamespace(
                project_root=root, repos={project: root},
                own_session=self.orchestrator or "", stall_minutes=self.settings.stall_minutes,
                context_threshold=0, poll_seconds=self.poll_seconds)
            # Prima degli scanner: un evento di una tab aperta dall'orchestrator
            # nel repo del membro si riconosce dalla marca del suo sidecar.
            for session, mark in orchestrator_common.load_orchestrator_marks(root).items():
                if mark == self.foreign_identity():
                    self.marks[session] = self.head
            watch_sessions.sink = lambda event, project=project: self.on_event(self.qualified(event, project))
            for scanner in (watch_sessions.scan_sessions, watch_sessions.scan_task_files,
                            watch_sessions.scan_progress_table, watch_sessions.scan_git):
                try:
                    scanner(state, settings)
                except Exception as error:  # una fonte che si rompe non ferma il flusso
                    self.write("guasto", dove=f"{scanner.__name__} {project}", errore=f"{type(error).__name__}: {error}")
            state["initialized"] = True
            state["last_scan"] = started
        watch_sessions.sink = self.on_event

    def qualified(self, event, project):
        """Un evento di uno scanner sul repo `project`, con le task nella forma
        con cui le nomina il perimetro: `T5` di antfarm diventa `antfarm·T5`."""
        tasks = [self.repos.normalize(task_id, project) for task_id in event.get("task") or []]
        return dict(event, task=[task_id for task_id in tasks if task_id])

    def processes(self):
        """Ogni processo seguito dagli scanner, col suo legame nella forma del
        perimetro: quelli del repo del perimetro, poi quelli dei repo dei membri."""
        for process in self.watch_state.get("processes", {}).values():
            yield process.get("label"), process
        for project, state in self.watch_state.get("altrove", {}).items():
            for process in state.get("processes", {}).values():
                label = process.get("label") or ""
                yield (self.repos.normalize(label, project) if task_refs.is_reference(label) else label), process

    def relevant_tasks(self):
        tasks = {self.head}
        tasks.update(self.members)
        if self.plan is not None:
            tasks.update(self.plan.ids)
        return tasks

    def step_of_session(self, session):
        for member, step in self.round.open_steps().items():
            if session and step.get("sessione") == session:
                return member
        return None

    def on_event(self, event):
        kind = event["genere"]
        if kind in ("monitor", "contesto"):
            self.write("evento", genere=kind, testo=event["testo"])
            if kind == "contesto" and (event.get("gradino") or 0) >= CLOSING_STEP:
                self.wake("contesto", session=event.get("sessione"), detail=event["testo"],
                          signature=f"contesto:{event.get('sessione')}:{event.get('gradino')}")
            return
        tasks = set(event["task"]) & self.relevant_tasks()
        if not tasks:
            return
        self.write("evento", genere=kind, testo=event["testo"], task=sorted(tasks))
        if kind == "task file":
            self.verify_due = True
        session = event.get("sessione")
        if not session or kind not in TAB_WAKE_KINDS:
            return
        owner = self.step_of_session(session)
        if owner is not None:
            if kind == "ferma":
                self.wake("stallo", member=owner, session=session, detail=event["testo"])
            return
        if not event.get("headless") and self.marks.get(session) == self.head:
            self.wake("tab", member=sorted(tasks)[0], session=session, detail=event["testo"])

    def live_sessions(self, task_id):
        """Le sessioni vive sulla task, tab o turni headless, nel repo della
        task: lo stato degli scanner le tiene etichettate con la loro task."""
        return [process for label, process in self.processes() if label == task_id]

    def driving_chat(self, task_id):
        """The session id of the chat that drives a step of the task with `drive-task`, or `None`."""
        member_root = self.member_root(task_id)
        if member_root is None:
            return None
        return drive_state.open_step_holder(member_root, task_refs.task_number(task_id))

    def taken_in_tab(self, session):
        """La conversazione di un passo dello script ripresa in una tab
        dall'utente: un processo vivo non headless con quel sessionId."""
        return any(process.get("session_id") == session and not process.get("headless")
                   for _, process in self.processes())

    def apply_orders(self):
        for order in flow_log.read_orders(self.paths["orders"], self.round.orders_done):
            member, kind = order["membro"], order["ordine"]
            step = self.round.open_steps().get(member)
            outcome = "niente da fare"
            if kind == "tieni":
                if member not in self.round.held:
                    self.write("fermo", membro=member, motivo="tenuto dall'orchestrator")
                    outcome = "tenuto"
            elif kind == "abbandona":
                if step is not None:
                    self.write_step(step, fase="abbandonato", dettaglio=f"ordine {order['n']}")
                    self.release_conversation(step)
                    outcome = "passo abbandonato"
                if member in self.round.held:
                    self.write("libero", membro=member, forza=True)
                    outcome = "passo abbandonato" if step is not None else "liberato"
            elif kind == "prosegui":
                done = []
                if step is not None and step.get("fase") == "attesa":
                    done.append(self.go_on(step))
                if member in self.round.held:
                    self.write("libero", membro=member, forza=True)
                    done.append("liberato")
                outcome = ", ".join(done) or outcome
            self.write("ordine", n=order["n"], ordine=kind, membro=member, esito=outcome)

    def release_conversation(self, step):
        """The conversation of an abandoned step no longer has a manager. A failed write does not stop the flow."""
        member_root, session = self.member_root(step["membro"]), step.get("sessione")
        if member_root is None or not session:
            return
        try:
            flow_deck.release_conversation(member_root, session)
        except OSError as error:
            self.write("guasto", dove="release_conversation", errore=f"{type(error).__name__}: {error}")

    def go_on(self, step):
        """`prosegui` su un passo in attesa: l'ultimo turno vale come pulito."""
        effective = step.get("genere")
        if effective == "risposta":
            effective = step["passo"]
        if effective == "run" and step["passo"] == "run":
            self.write_step(step, fase="coda", motivo_checkpoint="ordine")
            return "checkpoint in coda"
        self.write_step(step, fase="chiuso", dettaglio="chiuso su ordine")
        return "passo chiuso"

    def follow_steps(self):
        for member, step in list(self.round.open_steps().items()):
            entry = self.plan.by_id.get(member) if self.plan is not None else None
            if entry is not None and entry.human:
                self.write_step(step, fase="abbandonato", dettaglio="membro seguito dall'umano")
                continue
            if step["fase"] == "in apertura":
                self.resolve_opening(step)
                continue
            session = step.get("sessione")
            if self.taken_in_tab(session):
                continue
            root = self.member_root(member)
            data = flow_deck.turn_status(root, session) if root is not None else None
            if data is None:
                self.write_step(step, fase="abbandonato", dettaglio="conversazione ignota al deck")
                self.wake("errore", member=member, session=session, detail="loom-deck-headless status non la conosce")
                continue
            state, outcome = data["state"], data["outcome"]
            turn = state.get("turn") or 0
            accounted = step.get("turno") or 0
            if step["fase"] == "checkpoint" and turn < (step.get("atteso") or 0):
                self.send_checkpoint(step)  # la richiesta non è partita prima di un crash
                continue
            if outcome.get("cls") == "in corso":
                if turn > accounted and step["fase"] == "attesa":
                    self.write_step(step, fase="turno", corrente=flow_turns.turn_genre(state))
                continue
            if turn > accounted:
                self.read_turn(step, data)
        for member, step in list(self.round.open_steps().items()):
            if step["fase"] == "coda":
                self.send_checkpoint(step)

    def resolve_opening(self, step):
        """Un `open` annunciato e mai confermato: il processo è morto in mezzo.
        Se il deck ha lo stato della conversazione è nata, e si adotta;
        altrimenti l'apertura non è avvenuta, e il passo si riapre da capo."""
        since = flow_log.parse_iso(step.get("ts")) or 0
        member = step["membro"]
        root = self.member_root(member)
        session = None if root is None else flow_deck.adopt_open(
            root, self.identity(member), task_refs.task_number(member), step["passo"], since)
        if session is None:
            self.write_step(step, fase="abbandonato", dettaglio="apertura non avvenuta")
        else:
            self.write_step(step, fase="turno", sessione=session, turno=0)

    def facts(self, step, data):
        """The proofs on disk, read after the outcome of the turn: the snapshot of the round can be older than the last
        write of a turn that has just finished."""
        member = step["membro"]
        marks = flow_deck.read_checklist(self.repos, member).marks
        scope = step.get("dlv") or []
        return {
            "preflight": flow_deck.read_preflight(self.repos, member),
            "scope_done": bool(scope) and all(marks.get(number) for number in scope),
            "progress_grew": flow_deck.progress_entries(self.repos, member) > (step.get("avanzamenti") or 0),
            "was_interrupted": flow_deck.was_interrupted(self.member_root(member) or self.root, step.get("sessione"), data),
        }

    def read_turn(self, step, data):
        state, outcome = data["state"], data["outcome"]
        turn = state.get("turn") or 0
        member, session = step["membro"], step.get("sessione")
        genre = flow_turns.turn_genre(state)
        text = flow_deck.final_text(data)
        verdict = flow_turns.classify(step["passo"], genre, step.get("genere"), outcome.get("cls"), text,
                                      self.facts(step, data))
        # Il testo sta nella riga: il file d'esito del deck tiene solo l'ultimo
        # turno della conversazione, e il turno dopo lo riscrive.
        self.write("turno", membro=member, sessione=session, turno=turn, genere=genre, esito=outcome.get("cls"),
                   verdetto=verdict.reason or verdict.outcome,
                   out=flow_deck.output_path(self.root, self.member_root(member) or self.root, session), testo=text)
        if verdict.outcome == "chiuso":
            self.write_step(step, fase="chiuso", turno=turn, genere=genre, corrente=None)
        elif verdict.outcome == "checkpoint":
            self.write_step(step, fase="coda", turno=turn, genere=genre, corrente=None,
                            motivo_checkpoint="run")
        else:
            self.write_step(step, fase="attesa", turno=turn, genere=genre, corrente=None)
            detail = first_line(text) or (outcome.get("reason") or "")
            if verdict.reason == flow_log.INTERRUPTED:
                detail = f"interruzione {self.round.interruptions_in_a_row(member)} di fila del passo {step['passo']}"
            self.wake(verdict.reason, member=member, session=session, detail=detail)

    def checkpoint_holder(self):
        """Il membro che tiene il checkpoint, o `None`: un checkpoint alla volta
        in tutto il perimetro orchestrabile, perché due insieme fanno gara su `tasks.md` e su
        git. Lo tiene un passo di checkpoint aperto, una richiesta di
        checkpoint in corso, un turno di checkpoint in corso, un checkpoint che
        aspetta una risposta."""
        for member, step in self.round.open_steps().items():
            if step["passo"] == "checkpoint" or step["fase"] == "checkpoint" or step.get("corrente") == "checkpoint" \
                    or (step.get("genere") == "checkpoint" and step["fase"] in ("attesa", "turno")):
                return member
        return None

    def send_checkpoint(self, step):
        member = step["membro"]
        if not self.can_act():
            return
        holder = self.checkpoint_holder()
        if holder is not None and holder != member:
            return
        # Un flusso avviato da una versione precedente può riportare un motivo che
        # qui non c'è più.
        why = CHECKPOINT_WHY.get(step.get("motivo_checkpoint"), CHECKPOINT_WHY["run"])
        # Il comando lo esegue la conversazione nel repo del membro: l'id è
        # quello del suo repo, l'orchestrator quello che lei conosce.
        message = CHECKPOINT_MESSAGE.format(member=task_refs.task_number(member), head=self.identity(member), why=why)
        expected = (step.get("turno") or 0) + 1
        root = self.member_root(member)
        step = self.write_step(step, fase="checkpoint", atteso=expected,
                               avanzamenti=flow_deck.progress_entries(self.repos, member))
        reason = flow_deck.reply(self.root, root, self.head, step["sessione"], message, self.orchestrator) \
            if root is not None else f"repo di {member} non risolto"
        if reason:
            self.write_step(step, fase="attesa", atteso=None)
            self.wake("rifiuto", member=member, session=step["sessione"], detail=reason)

    def step_kind(self, member, task):
        """Il passo da aprire su un membro, o `None` se il membro si ferma qui."""
        released = member.id in self.round.released
        if task["preflight"] == "decaduta" and not released:
            self.hold(member.id, "premessa decaduta")
            return None
        if not self.round.has_stepped(member.id) and member.step:
            open_dlv = flow_deck.read_checklist(self.repos, member.id).open_numbers
            if member.step == "preflight" and task["preflight"] != "ok":
                return "preflight"
            if member.step == "run" and open_dlv and not (
                    task["next"] == "preflight" and (task["preflight"] == "decaduta"
                                                     or perimeter.is_size_large(task["size"]))):
                return "run"
            if member.step == "checkpoint":
                return "checkpoint"
        next_step = task["next"]
        if next_step == "preflight":
            return "preflight"
        if next_step == "run":
            return "run"
        if next_step == "checkpoint":
            if released:
                return "checkpoint"
            last = self.round.steps.get(member.id)
            reason = "non chiusa" if last is not None and last.get("fase") == "chiuso" else "ciclo interrotto"
            self.hold(member.id, reason, detail="DLV tutti spuntati, Prog non ✔️")
            return None
        return None

    def cycle_open(self, task_id):
        step = self.round.open_steps().get(task_id)
        return step is not None and step["passo"] in ("run", "checkpoint")

    def after_ok(self, member):
        for dependency in member.after:
            if dependency.target == orchestration_schedule.ALL_OTHERS:
                others = [other.id for other in self.plan.members if other.id != member.id]
                if not all(self.is_closed(other) for other in others):
                    return False
                continue
            if dependency.dlv is None:
                if not self.is_closed(dependency.target):
                    return False
                continue
            if not dependency.dlv.is_checked_in(flow_deck.read_checklist(self.repos, dependency.target)):
                return False
            if dependency.target in self.plan.by_id and self.cycle_open(dependency.target):
                return False
        return True

    def outside_ok(self, member, task):
        """Le dipendenze aperte verso task fuori dal perimetro orchestrabile fermano il
        membro, salvo una voce del `dopo` per DLV sulla stessa task."""
        by_dlv = {dependency.target for dependency in member.after if dependency.dlv}
        for dependency in task.get("open_dependencies", []):
            if dependency not in self.plan.by_id and dependency != self.head and dependency not in by_dlv:
                return False
        return True

    def resources_taken(self):
        taken = set()
        for member, step in self.round.open_steps().items():
            entry = self.plan.by_id.get(member)
            if entry is not None and step["passo"] in ("run", "checkpoint"):
                taken.update(entry.resources)
        return taken

    def unblocks(self, member_id):
        return sum(1 for other in self.plan.members
                   if any(dependency.target == member_id for dependency in other.after))

    def schedule(self):
        if self.plan is None or not self.plan_ok or not self.can_act() or self.snapshot is None:
            return
        closing = self.closing()
        candidates = []
        if not closing:
            for position, member in enumerate(self.plan.members):
                if member.human or member.id in self.round.held or member.id in self.round.open_steps():
                    continue
                task = self.task(member.id)
                if task is None or task.get("next") in NOT_RUNNABLE + (UNRESOLVED,) or self.live_sessions(member.id):
                    continue
                if self.driving_chat(member.id):
                    continue
                if not self.after_ok(member) or not self.outside_ok(member, task):
                    continue
                kind = self.step_kind(member, task)
                if kind is not None:
                    candidates.append((-self.unblocks(member.id), position, member, kind))
        launched = 0
        taken = self.resources_taken()
        for _, _, member, kind in sorted(candidates, key=lambda item: item[:2]):
            if kind in ("run", "checkpoint") and taken & set(member.resources):
                continue
            if kind == "checkpoint" and self.checkpoint_holder() is not None:
                continue
            if self.open_step(member, kind):
                launched += 1
                if kind in ("run", "checkpoint"):
                    taken.update(member.resources)
        if not launched:
            self.round_end()

    def open_step(self, member, kind):
        dlv = None
        spec = None
        if kind == "run":
            checklist = flow_deck.read_checklist(self.repos, member.id)
            open_dlv = checklist.open_numbers
            chosen = [number for number in member.dlv.numbers_in(checklist) if number in open_dlv] if member.dlv else []
            # the numbers that `run-task` executes without a scope: the next run of the plan, or every open deliverable
            dlv = chosen or flow_deck.read_run_plan(self.repos, member.id, checklist).next_numbers() or open_dlv
            spec = deliverables.format_numbers(chosen) if chosen else None
        step = self.write("passo", membro=member.id, passo=kind, fase="in apertura", dlv=dlv,
                          avanzamenti=flow_deck.progress_entries(self.repos, member.id))
        return self.launch(step, spec)

    def launch(self, step, spec):
        member = step["membro"]
        root = self.member_root(member)
        if root is None:
            session, title, reason = None, None, f"repo di {member} non risolto"
        else:
            session, title, reason = flow_deck.open_step(self.root, root, self.head, task_refs.task_number(member),
                                                         step["passo"], spec, self.orchestrator)
        if reason:
            self.write_step(step, fase="abbandonato", dettaglio=reason)
            self.hold(member, "rifiuto", detail=reason)
            return False
        self.write_step(step, fase="turno", sessione=session, titolo=title, turno=0)
        return True

    def round_end(self):
        """Niente di lanciabile: con passi aperti si aspetta; con un ciclo
        chiuso dall'ultimo checkpoint del perimetro orchestrabile ne parte un
        altro; altrimenti l'orchestrator si sveglia, una volta per stato, e si
        ferma se ogni membro è concluso. Un checkpoint del perimetro
        orchestrabile trattenuto, per esempio perché il deck lo ha rifiutato,
        tiene aperto il giro."""
        if self.round.open_steps():
            return
        remaining = perimeter.unconcluded_members(self.snapshot)
        if not remaining and self.head in self.round.held:
            remaining = [self.head]
        if self.round.cycles > 0 and self.checkpoint_holder() is None and self.head not in self.round.held:
            step = self.write("passo", membro=self.head, passo="checkpoint", fase="in apertura",
                              avanzamenti=flow_deck.progress_entries(self.repos, self.head))
            self.launch(step, None)
            return
        if remaining:
            detail = ", ".join(f"{task_id} ({self.waiting_reason(task_id)})" for task_id in remaining)
            self.wake("fermo", detail=detail, signature=f"fermo:{self.round.last_step_seq}:{detail}")
        elif self.is_leading:
            self.wake(ROUND_FINISHED, detail=f"{self.round.closed_cycles} cicli chiusi",
                      signature=f"fine:{self.round.last_step_seq}")
            self.stop_orchestrator()

    def stop_orchestrator(self):
        """The round is finished, so the orchestrator stops even when its chat does not answer. The memory is written
        before the admission is withdrawn: a process launched again after an interruption finds `ferma`, and completes
        the stop."""
        try:
            self.has_stopped = orchestrator_state.write_stopped_head(self.paths["state"], self.orchestrator)
        except OSError as error:
            self.write("guasto", dove="stop_orchestrator", errore=f"{type(error).__name__}: {error}")
        if self.has_stopped:
            self.withdraw_admission(self.orchestrator)

    def withdraw_admission(self, session):
        """A failure does not stop the flow: a memory that says `ferma` already frees the projects."""
        try:
            orchestrator_admission.withdraw_admission(self.root, self.head, session)
        except (orchestrator_admission.AdmissionError, OSError) as error:
            self.write("guasto", dove="withdraw_admission", errore=f"{type(error).__name__}: {error}")

    def waiting_reason(self, task_id):
        member = self.plan.by_id.get(task_id)
        if member is not None and member.human:
            return "lo segue l'umano"
        if (self.task(task_id) or {}).get("next") == UNRESOLVED:
            return f"{perimeter.UNRESOLVED_REPO}: {task_refs.project_of(task_id)} non è nel registro dei progetti"
        if task_id in self.round.held:
            return self.round.held[task_id] or "fermo"
        if (self.task(task_id) or {}).get("next") == "epica":
            return "un perimetro orchestrabile a sé, non ancora concluso"
        if self.live_sessions(task_id):
            return "conversazione viva"
        driving_chat = self.driving_chat(task_id)
        if driving_chat:
            return f"passo guidato con drive-task dalla chat {driving_chat[:8]}"
        if self.closing():
            return "giro in chiusura"
        if member is not None and not self.after_ok(member):
            return "aspetta " + ", ".join(dependency.text for dependency in member.after)
        unknown = [f"{item['id']}, {item['cause']}" for item in (self.task(task_id) or {}).get("unknown_dependencies", [])]
        if unknown:
            return "dipendenza verso un id che il progetto non conosce: " + "; ".join(unknown)
        return "dipendenza aperta fuori dal perimetro orchestrabile"

    def keep_alive(self):
        """Un risveglio quando l'orchestrator tace da `keepalive_minutes`, la cache
        è a un'ora e ogni risveglio è stato letto; al più `KEEPALIVE_MAX` di
        fila. Il silenzio si misura dall'ultimo turno nel transcript
        dell'orchestrator, così un prompt dell'utente azzera il conto."""
        live = watch_sessions.own_live
        if not self.can_act() or live is None:
            return
        transcript = orchestrator_common.transcript_path(live["cwd"], live["session_id"])
        entry = flow_deck.read_orchestrator_transcript(self.watch_state.get("orchestrator_transcript"),
                                                       live["session_id"], transcript)
        self.watch_state["orchestrator_transcript"] = entry
        if entry.get("ttl") != "1h" or entry.get("last_turn") is None:
            return
        now = time.time()
        if now - entry["last_turn"] < self.keepalive_s:
            return
        last = self.round.last_wake()
        if last is not None and (flow_log.parse_iso(last.get("ts")) or 0) > entry["last_turn"]:
            return
        other = self.round.last_wake(exclude_keepalive=True)
        since = max((flow_log.parse_iso(other.get("ts")) or 0) if other else 0, entry.get("last_prompt") or 0)
        streak = sum(1 for row in self.round.wakes
                     if row.get("motivo") == flow_log.KEEPALIVE and (flow_log.parse_iso(row.get("ts")) or 0) > since)
        if streak >= KEEPALIVE_MAX:
            return
        self.wake(flow_log.KEEPALIVE, detail=f"{int((now - entry['last_turn']) / 60)} min di silenzio, "
                                             f"keep-alive {streak + 1} di {KEEPALIVE_MAX}")

    def tick(self):
        """Un giro intero. `False` quando il processo deve chiudersi."""
        if not self.read_orchestrator():
            return False
        self.refresh_plan()
        if self.verify_due or time.time() - self.last_verify > REVERIFY_S:
            self.verify()
        self.scan()
        self.refresh_admission()
        if self.verify_due:  # un task file del perimetro orchestrabile è cambiato in questo giro
            self.verify()
        self.refresh_snapshot()
        self.apply_orders()
        self.follow_steps()
        self.refresh_snapshot()
        self.schedule()
        if not self.has_stopped:
            self.keep_alive()
        watch_sessions.save_state(self.paths["watch"], self.watch_state)
        return not self.has_stopped
