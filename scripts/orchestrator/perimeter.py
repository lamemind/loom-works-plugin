"""
perimeter — le letture dell'orchestrator sul perimetro orchestrabile: gate, albero,
cifre prima → dopo.

  gate    se l'orchestrator può partire: il permission mode della sessione che lo
          lancia, letto dal suo transcript o, se il transcript non lo contiene,
          dall'argomento del suo processo, e quello del progetto, letto da
          `.claude/loom-works.json`, entrambi `auto`; e `loom-deck-headless`
          sul PATH, il comando con cui l'orchestrator apre e porta avanti i membri,
          in una versione che conosce `--orchestrator`. Dice anche, senza chiudere
          il gate, se `loom-deck-spawn` sa aprire l'orchestrator successore di un
          passaggio di consegne (`HANDOFF`) e se `loom-deck-headless` sa aprire un
          membro di un altro repo (`HEADLESS_ORCHESTRATOR_ROOT`)
  tree    lo stato del perimetro orchestrabile dai file: per ogni membro Prog, Size,
          preflight, cifre di DLV e AC, prossimo passo, dipendenze aperte,
          anche verso task di altri repo, le dipendenze che non si risolvono
          (`WARN`: un id che il progetto non conosce, un repo che il registro
          dei progetti non risolve, la forma con lo spazio), `## Materiale`;
          poi le coppie di membri che non possono girare insieme, e i gruppi
          di membri aperti che si aspettano a vicenda (`CYCLE`)
  recap   le cifre di oggi accanto a quelle di partenza del giro, la riga `prima`
          che lo script del flusso scrive al primo avvio del giro

Solo letture: nessuno di questi comandi scrive un file.

Lo stato di una task si legge dalla cella Prog della tabella Tasks Overview e
dal task file, mai dai glifi del grafo: fra la promozione e il checkpoint i
glifi del grafo restano indietro. Il grafo dà solo le frecce, cioè chi dipende
da chi.

Il perimetro orchestrabile è un id solo, un'epica o una lista custom
(`Size: Custom`, o `Size: Mandate`, il nome di prima). I suoi membri non li
cerca questo script: le figlie di un'epica e la lista di una lista custom le
legge il lettore unico, `resolve-task.sh <id> --members`, e la skill le passa
dopo `--children`. Una regola sola per contare i membri. `--children` è
obbligatoria per `tree`: senza, lo script non legge i membri come zero, esce 2
e rimanda al lettore.

Un membro o una dipendenza possono stare in un altro repo (`<id>·T<n>`,
`docs/perimeter-format.md` §Task di un altro repo): lo stato si legge nel
`tasks.md` e nel task file del suo repo, e le sue dipendenze nel suo repo
(`task_refs.py`).

Uso:
  python -I perimeter.py [--project-root <radice>] gate --own-session <session id>
  python -I perimeter.py [--project-root <radice>] tree <id del perimetro orchestrabile> --children [T1 antfarm·T2 …]
  python -I perimeter.py [--project-root <radice>] recap <id del perimetro orchestrabile>

Exit: 0 ok · 1 id malformato o file mancante · 2 gate chiuso, e ogni errore di
argparse — un'opzione ignota, `--children` mancante a `tree`.
"""

import argparse
import json
import os
import re
import shutil
import subprocess
import sys

# Il modulo comune si carica dal path esplicito della cartella dello script:
# con `python -I` la cartella non entra da sola in sys.path. Nessun __pycache__:
# la cartella è la cache del plugin, che non si scrive.
sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import deliverables  # noqa: E402  (dopo l'aggiunta della cartella a sys.path)
import flow_log  # noqa: E402
import orchestrator_common  # noqa: E402
import task_refs  # noqa: E402

TASK_ID_PATTERN = re.compile(r"^T\d+$")
# Un id di task nella prosa: `T23`, `✔️T23`, `🟡T23`. Fuori `ks·T22`, l'id di
# una task di un altro progetto nel grafo di un cappello.
TASK_REFERENCE = re.compile(r"(?<![A-Za-z0-9·_])T(\d+)(?!\d)")
# Una task di un altro repo in `## Dependencies`: `factory·T41`, la forma
# attaccata, anche fra backtick o grassetto. La forma con lo spazio,
# `factory · T41`, non vale e ferma il membro: una voce come `parser · T41`
# nasconderebbe una dipendenza locale. La parola prima del `·` non è un id di
# task: in `T21 · T22` il punto separa due task del progetto. Solo in
# `## Dependencies`: nel grafo ` · ` separa i nodi di un lato della freccia.
QUALIFIED_REFERENCE = re.compile(r"(?<![\w.-])([A-Za-z0-9][\w.-]*)[*`]*·[*`]*(T\d+)(?!\d)")
SPACED_REFERENCE = re.compile(r"(?<![\w.-])(\w[\w.-]*)[*`]*(?:[ \t]+·[ \t]*|·[ \t]+)[*`]*(T\d+)(?!\d)")
DATED_HEADING = re.compile(r"^###\s.*\d{4}-\d{2}-\d{2}")
BACKTICKED = re.compile(r"`([^`]+)`")
VARIATION_SELECTOR = "️"
ORCHESTRATOR_STATE_GLYPH = "🎬"

PERMISSION_MODE_FIELD = re.compile(r'"permissionMode"\s*:\s*"([A-Za-z]+)"')
# Il comando del pacchetto del deck che apre e porta avanti le conversazioni
# headless. Su Windows npm lo installa come `.cmd`: `shutil.which` lo trova
# lo stesso, perché prova le estensioni di PATHEXT.
HEADLESS_COMMAND = "loom-deck-headless"
# L'opzione con cui l'orchestrator dichiara sé stesso a ogni apertura e a ogni
# risposta: la conversazione nasce con `LOOM_ORCHESTRATOR`. Un `loom-deck-headless`
# più vecchio la rifiuta con uscita 2, e l'orchestrator lo scoprirebbe al primo membro.
HEADLESS_ORCHESTRATOR_FLAG = "--orchestrator"
# L'opzione con cui l'orchestrator apre un membro di un altro repo: il deck del
# repo del membro verifica il perimetro nella root data e scrive l'identità
# `<id>·T<n>`. Un deck più vecchio rifiuta l'apertura, e il membro si ferma.
HEADLESS_ORCHESTRATOR_ROOT_FLAG = "--orchestrator-root"
HEADLESS_HELP_TIMEOUT_S = 20
# Il client dell'endpoint del deck, con cui l'orchestrator apre il successore quando
# passa le consegne (kind `orchestrator`).
SPAWN_COMMAND = "loom-deck-spawn"
USAGE_KIND_LINE = re.compile(r"^\s*<kind>\s+(.*)$", re.M)


def command_usage(command):
    """L'uso di un comando del deck (`--help`), o stringa vuota se il comando
    non parte o non risponde in tempo."""
    try:
        result = subprocess.run(
            [command, "--help"],
            stdin=subprocess.DEVNULL,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=HEADLESS_HELP_TIMEOUT_S,
        )
    except (OSError, subprocess.SubprocessError):
        return ""
    return result.stdout


def spawn_knows_orchestrator(spawn):
    """`True` se la riga `<kind>` dell'uso di `loom-deck-spawn` elenca `orchestrator`.

    La riga dei kind, e non l'uso intero: l'uso nomina l'orchestrator anche per
    `--orchestrator`, che c'è da prima del passaggio di consegne. La riga nasce dalla
    stessa tabella con cui il deck rifiuta un kind, quindi un kind elencato è un
    kind che il deck accetta."""
    match = USAGE_KIND_LINE.search(command_usage(spawn))
    return bool(match) and "orchestrator" in [kind.strip() for kind in match.group(1).split("|")]


def headless_knows_orchestrator(usage):
    """`True` se l'uso di `loom-deck-headless` nomina `--orchestrator`.

    L'uso è la sola fonte che il comando offre senza fare niente: `--help` esce
    0 e non apre nessun turno. Un comando che non parte, che non risponde in
    tempo o che non nomina l'opzione vale `False`, e il gate si chiude.
    """
    return HEADLESS_ORCHESTRATOR_FLAG in usage


def last_permission_mode(transcript):
    """The last `permissionMode` written in the transcript, `None` if there is none.

    Claude Code may omit the field in a message that holds a slash command: a
    conversation opened with one can have no mode in its transcript until a
    later message (reported with 2.1.354 and 2.1.357).
    """
    found = None
    try:
        with open(transcript, encoding="utf-8", errors="replace") as transcript_handle:
            for line in transcript_handle:
                for match in PERMISSION_MODE_FIELD.finditer(line):
                    found = match.group(1)
    except OSError:
        return None
    return found


def launch_permission_mode(session_id):
    """The `--permission-mode` argument of the live process of a conversation.

    This is the mode at launch: a later change is not visible here, so the
    transcript comes first. `None` when no live process declares a mode, or when
    two processes of the same conversation do not agree.
    """
    launch_modes = {
        orchestrator_common.process_argument(live_session.pid, "--permission-mode")
        for live_session in orchestrator_common.read_registry().sessions
        if live_session.session_id == session_id
    }
    return launch_modes.pop() if len(launch_modes) == 1 else None


def project_permission_mode(project_root):
    """Il campo `permissionMode` di `.claude/loom-works.json`; assente o
    illeggibile vale `manual`, il default con cui il deck apre le tab."""
    try:
        with open(os.path.join(project_root, orchestrator_common.PROJECT_CONFIG), encoding="utf-8") as config_handle:
            value = json.load(config_handle).get("permissionMode")
    except (OSError, ValueError, AttributeError):
        return "manual"
    return value if isinstance(value, str) and value else "manual"


def command_gate(project_root, own_session):
    transcript = orchestrator_common.transcript_path(project_root, own_session)
    transcript_exists = os.path.exists(transcript)
    own_mode = last_permission_mode(transcript) if transcript_exists else None
    mode_source = "transcript"
    if transcript_exists and own_mode is None:
        own_mode = launch_permission_mode(own_session)
        mode_source = "process"
    project_mode = project_permission_mode(project_root)
    print(f"PROJECT_ROOT={project_root}")
    print(f"TASKS_LIST={orchestrator_common.tasks_list(project_root)}")
    print(f"OWN_SESSION={own_session}")
    print(f"OWN_TRANSCRIPT={transcript if os.path.exists(transcript) else '(non trovato)'}")
    print(f"OWN_MODE={own_mode or '?'}")
    print(f"OWN_MODE_SOURCE={mode_source if own_mode else '-'}")
    print(f"PROJECT_MODE={project_mode}")
    # Senza il comando l'orchestrator scoprirebbe la mancanza al primo membro, a giro
    # avviato, come un'anomalia: il gate la scopre prima di aprire niente.
    headless = shutil.which(HEADLESS_COMMAND)
    print(f"HEADLESS={headless or 'assente'}")
    # Un deck installato da prima di `--orchestrator` apre i membri senza `LOOM_ORCHESTRATOR`
    # solo se l'orchestrator non lo passa; l'orchestrator lo passa sempre, e quel deck
    # rifiuterebbe ogni apertura: anche questo si scopre qui, non al primo membro.
    usage = command_usage(headless) if headless is not None else ""
    knows_orchestrator = headless is not None and headless_knows_orchestrator(usage)
    print(f"HEADLESS_ORCHESTRATOR={'sì' if knows_orchestrator else ('no' if headless else '-')}")
    # Serve solo a un perimetro con membri di altri repo, e il gate non conosce
    # i membri: la riga lo dice, e l'orchestrator la confronta coi membri.
    knows_root = headless is not None and HEADLESS_ORCHESTRATOR_ROOT_FLAG in usage
    print(f"HEADLESS_ORCHESTRATOR_ROOT={'sì' if knows_root else ('no' if headless else '-')}")
    # Il passaggio di consegne serve solo ai giri lunghi: un deck che non sa
    # aprire il successore non ferma il lancio, e l'orchestrator lo dice in una riga.
    spawn = shutil.which(SPAWN_COMMAND)
    print(f"HANDOFF={'sì' if spawn is not None and spawn_knows_orchestrator(spawn) else 'no'}")
    open_gate = own_mode == "auto" and project_mode == "auto" and knows_orchestrator
    print(f"GATE={'ok' if open_gate else 'stop'}")
    return 0 if open_gate else 2


def normalize_glyph(glyph):
    return glyph.replace(VARIATION_SELECTOR, "").strip()


def section_lines(lines, heading):
    collected = []
    inside = False
    for line in lines:
        if line.startswith("## "):
            if inside:
                break
            inside = line[3:].strip().lower().startswith(heading.lower())
            continue
        if inside:
            collected.append(line)
    return collected


def overview_rows(tasks_md_lines):
    """id → (Prog, titolo) dalla sola tabella Tasks Overview: le tabelle che
    seguono (le cross-deps) hanno righe della stessa forma, e lette
    come task porterebbero Prog finte."""
    rows = {}
    for line in section_lines(tasks_md_lines, "Tasks Overview"):
        cells = [cell.strip() for cell in line.strip().strip("|").split("|")]
        if len(cells) >= 4 and TASK_ID_PATTERN.match(cells[0]):
            rows[cells[0]] = (cells[2], cells[3])
    return rows


def graph_edges(tasks_md_lines):
    """Le dipendenze scritte in `## Execution Plan`: (task, dipendenza, fonte).

    Due forme. Le frecce: in `A → B` la task B aspetta A; di ogni lato si
    prende l'id più vicino alla freccia, così `✔️T07 · ✔️T11 → ✔️T08 · ✔️T09`
    dà T08 dopo T11. La tabella Cross-deps: `| Task | Parent | Cross Deps |`,
    ogni id delle due colonne di destra è una dipendenza della prima.
    """
    edges = []
    for line in section_lines(tasks_md_lines, "Execution Plan"):
        stripped = line.strip()
        if stripped.startswith("|"):
            cells = [cell.strip() for cell in stripped.strip("|").split("|")]
            head = TASK_REFERENCE.findall(cells[0]) if cells else []
            if len(cells) >= 3 and len(head) == 1:
                for cell in cells[1:3]:
                    for number in TASK_REFERENCE.findall(cell):
                        edges.append((f"T{head[0]}", f"T{number}", "grafo"))
            continue
        segments = stripped.split("→")
        for left, right in zip(segments, segments[1:]):
            left_ids = TASK_REFERENCE.findall(left)
            right_ids = TASK_REFERENCE.findall(right)
            if left_ids and right_ids:
                edges.append((f"T{right_ids[0]}", f"T{left_ids[-1]}", "grafo"))
    return edges


def preflight_state(lines):
    """`none` senza un blocco datato in `## Decisions`; `decaduta` se l'ultimo
    porta `premessa decaduta` (il preflight si è fermato su una premessa
    smentita e non vale come fatto); `ok` altrimenti. La stessa regola con cui
    `run-task` decide se un preflight è stato fatto."""
    headings = [line for line in section_lines(lines, "Decisions") if DATED_HEADING.match(line)]
    if not headings:
        return "none"
    return "decaduta" if "premessa decaduta" in headings[-1] else "ok"


# Una voce di `## Dependencies` che comincia con «Nessuna» (o «Nessuno»), anche
# in grassetto o in corsivo, non dichiara dipendenze.
NO_DEPENDENCY = re.compile(r"^-\s+[*_`]*\s*nessun", re.IGNORECASE)


def first_reference(line):
    """Il primo riferimento a una task nella voce: `("task", "T07")` per una
    task nominata senza prefisso, `("qualificato", "factory·T41")` per una
    task con l'`id` del suo progetto, `("spazio", "factory · T41")` per la
    forma con lo spazio, che non vale; `None` se la voce non nomina task.
    Backtick e grassetto restano fuori dal testo."""
    candidates = []
    local = TASK_REFERENCE.search(line)
    if local is not None:
        candidates.append((local.start(), "task", f"T{local.group(1)}"))
    for pattern, kind, joint in ((QUALIFIED_REFERENCE, "qualificato", "·"), (SPACED_REFERENCE, "spazio", " · ")):
        found = next((match for match in pattern.finditer(line) if not TASK_ID_PATTERN.match(match.group(1))), None)
        if found is not None:
            candidates.append((found.start(), kind, f"{found.group(1)}{joint}{found.group(2)}"))
    if not candidates:
        return None
    _, kind, text = min(candidates)
    return kind, text


def declared_dependencies(lines, repos, context=""):
    """Le task nominate in `## Dependencies`, nella forma con cui le nomina il
    perimetro, e le voci scritte con la forma con lo spazio: il primo
    riferimento di ogni voce a colonna zero, la stessa regola del lettore dei
    membri e di `Parent Task`. `context` è l'`id` del progetto del task file,
    vuoto per il proprio: un `T20` letto nel task file di un membro di antfarm
    è `antfarm·T20`.

    Il resto della voce è prosa, e può citare altre task per spiegare. Una riga
    indentata è prosa della voce sopra. Una voce che comincia con «Nessuna» non
    dichiara niente anche quando poi nomina una task («Nessuna. Non parte
    insieme a T211»): un vincolo «non insieme» è una collisione, e sta
    nel piano del perimetro orchestrabile, come risorsa. Le voci con prosa prima dell'id restano lette:
    una dipendenza vera scritta in prosa e non letta farebbe partire una task
    prima della sua base, l'errore che costa di più.

    Una task di un altro repo è una dipendenza come una del progetto. La forma
    con lo spazio torna nella seconda lista: non si risolve, e chi legge
    l'albero la vede in una riga `WARN`.
    """
    dependencies, spaced = [], []
    for line in section_lines(lines, "Dependencies"):
        if not line.startswith("-") or NO_DEPENDENCY.match(line):
            continue
        reference = first_reference(line)
        if reference is None:
            continue
        kind, text = reference
        if kind == "spazio":
            spaced.append(text)
            continue
        normalized = repos.normalize(text, context)
        if normalized is not None:
            dependencies.append(normalized)
    return dependencies, spaced


def materiale_paths(lines, folder):
    """I path di `## Materiale`, nella forma su cui si confrontano: relativi
    alla radice, `📁/` sciolto nella task folder, nessun `./` davanti. Un path
    che finisce con `/` è una cartella.

    Restituisce la lista dei path e l'insieme di quelli che la task dichiara
    solo come 📖 fonte, cioè legge e basta: un path nominato anche con un altro
    glifo non ci entra.

    Una voce 🎬 non è un path della task: punta allo stato dell'orchestrator del
    perimetro orchestrabile, in `.claude/loom/orchestrator/`, che scrive solo l'orchestrator. Non entra
    nella lista, e non si confronta con nessun membro."""
    # Solo il prefisso `./`: la folder stessa comincia con un punto
    # (`./.26-11-16-slug`), e uno strip dei caratteri lo mangerebbe.
    folder = (folder or "").strip()
    while folder.startswith("./"):
        folder = folder[2:]
    paths = []
    read_only = set()
    written = set()
    for line in section_lines(lines, "Materiale"):
        if not line.lstrip().startswith("-"):
            continue
        match = BACKTICKED.search(line)
        if not match:
            continue
        if ORCHESTRATOR_STATE_GLYPH in line[:match.start()]:
            continue
        source_only = "📖" in line[:match.start()]
        path = match.group(1).strip()
        if path.startswith("📁/"):
            if not folder:
                continue
            path = folder.rstrip("/") + "/" + path[len("📁/"):]
        for prefix in ("🏠/", "./"):
            if path.startswith(prefix):
                path = path[len(prefix):]
        if path:
            paths.append(path)
            (read_only if source_only else written).add(path)
    return paths, read_only - written


def read_task(repos, reference, overviews):
    """Lo stato di una task dai file del suo repo: la Prog dalla tabella del
    suo `tasks.md`, il resto dal suo task file. Una task di un repo che il
    registro non risolve resta senza file, con `unresolved`."""
    root = repos.root_of(reference)
    overview = repo_overview(repos, root, overviews) if root is not None else {}
    progress, title = overview.get(task_refs.task_number(reference), ("?", ""))
    task = {"id": reference, "prog": normalize_glyph(progress) or "?", "title": title,
            "file": None, "size": "?", "preflight": "none", "unresolved": root is None,
            "dlv": [0, 0], "checklist": deliverables.Checklist(), "run_plan": None, "ac": [0, 0], "deps": [], "spaced": [],
            "materiale": [], "read_only": set()}
    path = repos.find_task_file(reference)
    if path is None:
        return task
    with open(path, encoding="utf-8", errors="replace") as task_handle:
        lines = task_handle.read().splitlines()
    task["file"] = os.path.relpath(path, root)
    if not task["title"] and lines and lines[0].startswith("# Task:"):
        task["title"] = lines[0][len("# Task:"):].strip()
    task["size"] = orchestrator_common.header_field(lines, "Size") or "?"
    task["preflight"] = preflight_state(lines)
    checklist = deliverables.Checklist(section_lines(lines, "Deliverables Checklist"))
    criteria = deliverables.Checklist(section_lines(lines, "Acceptance Criteria"))
    task["checklist"] = checklist
    task["run_plan"] = deliverables.RunPlan(section_lines(lines, "Run Plan"), checklist)
    task["dlv"] = [checklist.checked_count, checklist.total_count]
    task["ac"] = [criteria.checked_count, criteria.total_count]
    task["deps"], task["spaced"] = declared_dependencies(lines, repos, task_refs.project_of(reference))
    paths, read_only = materiale_paths(lines, orchestrator_common.header_field(lines, "Folder"))
    task["materiale"] = [repos.display_path(reference, path) for path in paths]
    task["read_only"] = {repos.display_path(reference, path) for path in read_only}
    return task


def repo_overview(repos, root, overviews):
    """La tabella Tasks Overview del `tasks.md` di un repo, letta una volta per
    lettura del perimetro."""
    if root not in overviews:
        overviews[root] = overview_rows(repos.tasks_md_lines(root))
    return overviews[root]


def repo_progress(repos, reference, overviews):
    """La Prog di una task nel `tasks.md` del suo repo, `?` se il repo non si
    risolve o la task non ha riga."""
    root = repos.root_of(reference)
    if root is None:
        return "?"
    row = repo_overview(repos, root, overviews).get(task_refs.task_number(reference), ("?", ""))
    return normalize_glyph(row[0]) or "?"


def progress_of(state, reference):
    """La Prog di una task qualunque, membro o no, dalla lettura `state`."""
    task = state["tasks"].get(reference)
    if task is not None:
        return task["prog"]
    return repo_progress(state["repos"], reference, state["overviews"])


def next_step(task):
    """Il prossimo passo del ciclo di una task, dai soli file: preflight se
    manca, poi run finché c'è un DLV aperto, poi checkpoint. Il branch non
    entra: dove e quando lanciare lo decide l'orchestrator, non un campo
    dell'header.

    Un preflight mancante manda a `preflight` una task 🔵 (o senza riga in
    `tasks.md`): una task 🟢 o 🟡 è già partita senza preflight, che per una
    S o una M non è obbligatorio, e il suo passo è il run o il checkpoint.
    Una task Size L senza preflight va a `preflight` a ogni Prog: `run-task`
    su una L senza preflight si rifiuta di partire. Un preflight decaduto
    manda sempre a `preflight`: `run-task` lo rifiuta a ogni Size.

    Un membro di un repo che il registro dei progetti non risolve è
    `irrisolto`: non parte, e a differenza di un membro assente tiene aperto
    il giro, perché il rimedio è registrare il progetto."""
    if task.get("unresolved"):
        return "irrisolto"
    if task["file"] is None:
        return "assente"
    if task["prog"] == normalize_glyph("✔️"):
        return "chiusa"
    # Un'epica o una lista custom fra i membri è un perimetro orchestrabile a
    # sé: non si lancia, si orchestra a parte (docs/perimeter-format.md), e i
    # suoi membri non entrano in questo albero. `mandate` è il nome di prima di
    # `custom`, letto uguale.
    if is_perimeter_size(task["size"]):
        return "epica"
    if task["preflight"] == "decaduta":
        return "preflight"
    if task["preflight"] == "none" and (task["prog"] not in STARTED or is_size_large(task["size"])):
        return "preflight"
    done, total = task["dlv"]
    if done < total:
        return "run"
    return "checkpoint"


# Le Prog di una task già partita: preflight fatto (🟢) o lavoro in corso (🟡).
STARTED = (normalize_glyph("🟢"), normalize_glyph("🟡"))


def is_perimeter_size(size):
    """An epic or a custom list, whose work is in its members."""
    return size.lower().startswith(("epic", "custom", "mandate"))


def unconcluded_members(state):
    """The members that keep their perimeter from being concluded: everyone that is not ✔️, also a nested perimeter and a
    member of a project that is not registered. A member without a task file does not count."""
    return [member for member in state["members"] if state["tasks"][member]["next"] not in ("chiusa", "assente")]


def is_size_large(size):
    """Vero per `Size: L`, la sola Size su cui `run-task` pretende il preflight.
    Un'epica e una lista custom non arrivano qui: `next_step` le ferma prima."""
    words = size.split()
    return bool(words) and words[0].upper() == "L"


# Le cause di una dipendenza con Prog `?`: la stessa attesa senza fine, rimedi
# diversi — correggere la voce, aggiungere la riga in tasks.md, registrare il
# progetto, riscrivere la voce senza lo spazio.
UNKNOWN_ID = "id assente nel progetto"
MISSING_ROW = "task file senza riga in tasks.md"
UNRESOLVED_REPO = "repo non risolto"
SPACED_FORM = "forma con lo spazio"


def unknown_cause(repos, task_id, tasks, overviews):
    """Perché il repo di `task_id`, la dipendenza di un membro, non le dà una
    Prog; `None` quando la riga nel suo tasks.md c'è. Un id con Prog `?` non
    vale ✔️, quindi resta in `blocked=` e tiene fermo il membro: la causa è ciò
    che chi legge l'albero deve correggere."""
    root = repos.root_of(task_id)
    if root is None:
        return UNRESOLVED_REPO
    if task_refs.task_number(task_id) in repo_overview(repos, root, overviews):
        return None
    if task_id in tasks:
        has_file = tasks[task_id]["file"] is not None
    else:
        has_file = repos.find_task_file(task_id) is not None
    return MISSING_ROW if has_file else UNKNOWN_ID


def paths_overlap(first, second):
    if first == second:
        return True
    return (first.endswith("/") and second.startswith(first)) or (second.endswith("/") and first.startswith(second))


def snapshot(project_root, head, members, repos=None):
    """Lo stato del perimetro orchestrabile dai file. `members` sono i
    riferimenti del lettore, `T<n>` o `<id>·T<n>`; `repos` una lettura dei
    repo già aperta da chi chiama, per non risolvere due volte gli stessi id."""
    repos = repos or task_refs.Repos(project_root)
    overviews = {}
    unique_members = []
    for reference in members:
        normalized = repos.normalize(reference)
        if normalized is not None and normalized not in unique_members and normalized != head:
            unique_members.append(normalized)
    tasks = {task_id: read_task(repos, task_id, overviews) for task_id in [head] + unique_members}
    # Un membro che nomina il proprio perimetro orchestrabile fra le dipendenze
    # non aspetta niente: il perimetro orchestrabile si chiude dopo i membri, e
    # contarlo terrebbe il membro fermo per sempre. Vale per la figlia che nomina
    # la sua epica. Né aspetta sé stesso: una task non può aspettare la propria
    # chiusura, quindi il suo id in `## Dependencies` è prosa, come nel grafo.
    dependencies = {task_id: [] for task_id in unique_members}
    for task_id in unique_members:
        for dependency in tasks[task_id]["deps"]:
            if dependency not in (task_id, head):
                dependencies[task_id].append((dependency, "deps"))
    # Le frecce del grafo valgono nel repo del tasks.md che le porta: ogni
    # membro prende le sue dal grafo del proprio repo.
    edges_by_root = {}
    for task_id in unique_members:
        root = repos.root_of(task_id)
        if root is None:
            continue
        if root not in edges_by_root:
            edges_by_root[root] = graph_edges(repos.tasks_md_lines(root))
        context = task_refs.project_of(task_id)
        for owner, dependency, source in edges_by_root[root]:
            dependency = repos.normalize(dependency, context)
            if repos.normalize(owner, context) == task_id and dependency not in (task_id, head):
                dependencies[task_id].append((dependency, source))
    closed = normalize_glyph("✔️")
    for task_id in unique_members:
        unique = []
        for dependency, source in dependencies[task_id]:
            if all(dependency != seen for seen, _, _ in unique):
                progress = tasks[dependency]["prog"] if dependency in tasks else repo_progress(
                    repos, dependency, overviews)
                unique.append((dependency, source, progress))
        tasks[task_id]["dependencies"] = [
            {"id": dependency, "source": source, "prog": progress} for dependency, source, progress in unique]
        # Una dipendenza che il repo non conosce resta aperta: può essere la
        # base mancante del membro, e partire senza costa più che aspettare.
        unknown = []
        for dependency, _, progress in unique:
            cause = unknown_cause(repos, dependency, tasks, overviews) if progress == "?" else None
            if cause:
                unknown.append({"id": dependency, "cause": cause})
        # La forma con lo spazio non nomina una task che si possa aspettare:
        # tiene fermo il membro finché la voce non viene riscritta.
        for text in tasks[task_id]["spaced"]:
            unknown.append({"id": text, "cause": SPACED_FORM})
        tasks[task_id]["unknown_dependencies"] = unknown
        tasks[task_id]["open_dependencies"] = [
            dependency for dependency, _, progress in unique if progress != closed] + tasks[task_id]["spaced"]
        tasks[task_id]["next"] = next_step(tasks[task_id])
    # Le coppie che non possono girare insieme, fra le sole task ancora aperte:
    # una task chiusa non riparte, e un suo conflitto non ferma nessuno.
    conflicts = []
    still_open = [task_id for task_id in unique_members if tasks[task_id]["next"] != "chiusa"]
    for index, first in enumerate(still_open):
        for second in still_open[index + 1:]:
            linked = any(item["id"] == second for item in tasks[first]["dependencies"]) or \
                any(item["id"] == first for item in tasks[second]["dependencies"])
            if linked:
                conflicts.append({"tasks": [first, second], "reason": "dipendenza"})
            # Due letture non si scontrano: un path in comune conta solo se
            # almeno una delle due task non lo dichiara come 📖 fonte.
            shared = sorted({path for path in tasks[first]["materiale"]
                             for other in tasks[second]["materiale"]
                             if paths_overlap(path, other)
                             and not (path in tasks[first]["read_only"] and other in tasks[second]["read_only"])})
            if shared:
                conflicts.append({"tasks": [first, second], "reason": "materiale: " + ", ".join(shared)})
    # I cicli fra i membri aperti: un membro chiuso non aspetta niente, e chi lo
    # aspetta è già libero, quindi rompe il ciclo che passa da lui.
    waiting = [task_id for task_id in unique_members if tasks[task_id]["prog"] != closed]
    edges = {task_id: [dependency for dependency in tasks[task_id]["open_dependencies"] if dependency in waiting]
             for task_id in waiting}
    return {"head": head, "members": unique_members, "tasks": tasks, "conflicts": conflicts,
            "cycles": cycle_groups(waiting, edges), "overview": repo_overview(repos, project_root, overviews),
            "overviews": overviews, "repos": repos}


def cycle_groups(nodes, edges):
    """I gruppi di nodi che si aspettano a vicenda, direttamente o attraverso
    gli altri: le componenti fortemente connesse del grafo (algoritmo di
    Tarjan) con almeno due nodi. `edges` va da un nodo ai nodi che aspetta.

    Un gruppo per difetto, non un ciclo elementare per riga: un gruppo con
    più cicli dentro non ha un ordine unico. I nodi di un gruppo, e i gruppi
    fra loro, seguono l'ordine di `nodes`: per l'orchestrator, l'ordine della
    lista dei membri."""
    position = {node: index for index, node in enumerate(nodes)}
    visit, lowest, stack, on_stack, groups = {}, {}, [], set(), []

    def explore(node):
        visit[node] = lowest[node] = len(visit)
        stack.append(node)
        on_stack.add(node)
        for target in edges.get(node, ()):
            if target not in position:
                continue
            if target not in visit:
                explore(target)
                lowest[node] = min(lowest[node], lowest[target])
            elif target in on_stack:
                lowest[node] = min(lowest[node], visit[target])
        if lowest[node] != visit[node]:
            return
        group = []
        while True:
            member = stack.pop()
            on_stack.discard(member)
            group.append(member)
            if member == node:
                break
        if len(group) > 1:
            groups.append(sorted(group, key=position.get))

    for node in nodes:
        if node not in visit:
            explore(node)
    return sorted(groups, key=lambda group: position[group[0]])


def figures(task):
    return f"dlv={task['dlv'][0]}/{task['dlv'][1]}|ac={task['ac'][0]}/{task['ac'][1]}"


def print_tree(state):
    head = state["tasks"][state["head"]]
    print(f"PERIMETRO|{head['id']}|prog={head['prog']}|size={head['size']}|{figures(head)}|title={head['title']}")
    for task_id in state["members"]:
        task = state["tasks"][task_id]
        print(f"TASK|{task_id}|prog={task['prog']}|size={task['size']}"
              f"|preflight={task['preflight']}|{figures(task)}|next={task['next']}"
              f"|blocked={','.join(task['open_dependencies']) or '-'}|title={task['title']}")
        if task["dependencies"]:
            listed = " · ".join(f"{item['id']} {item['prog']} ({item['source']})" for item in task["dependencies"])
            print(f"DEPS|{task_id}|{listed}")
        for item in task["unknown_dependencies"]:
            print(f"WARN|{task_id}|{item['id']}|{item['cause']}")
        if task["materiale"]:
            print(f"MATERIALE|{task_id}|{' · '.join(task['materiale'])}")
    for conflict in state["conflicts"]:
        print(f"CONFLICT|{conflict['tasks'][0]}|{conflict['tasks'][1]}|{conflict['reason']}")
    for group in state["cycles"]:
        print("CYCLE|" + "|".join(group))


def command_tree(project_root, arguments):
    if not TASK_ID_PATTERN.match(arguments.head):
        print(f"ERROR: id task malformato: '{arguments.head}' (atteso T<numero>)", file=sys.stderr)
        return 1
    for task_id in arguments.children:
        if not task_refs.is_reference(task_id):
            print(f"ERROR: membro malformato: '{task_id}' (atteso T<numero> o <id>·T<numero>)", file=sys.stderr)
            return 1
    state = snapshot(project_root, arguments.head, arguments.children)
    if state["tasks"][arguments.head]["file"] is None:
        print(f"ERROR: task file di {arguments.head} non trovato", file=sys.stderr)
        return 1
    print_tree(state)
    return 0


def command_recap(project_root, head):
    """Le cifre di oggi accanto a quelle di partenza del giro: la riga `prima`
    del flusso (`flow_log`), che lo script scrive al primo avvio del giro,
    con un piano valido. I membri sono quelli di quella riga: un membro
    entrato dopo non ha un «prima»."""
    if not TASK_ID_PATTERN.match(head):
        print(f"ERROR: id task malformato: '{head}' (atteso T<numero>)", file=sys.stderr)
        return 1
    flow_path = flow_log.paths(project_root, head)["flow"]
    state, _ = flow_log.replay(flow_path, head)
    before = (state.before or {}).get("cifre")
    if not isinstance(before, dict) or head not in before:
        print(f"PRIMA=assente ({os.path.relpath(flow_path, project_root)}: nessuna riga prima, il giro non è partito)")
        return 0
    print(f"PRIMA={state.before.get('ts')}")
    members = [task_id for task_id in before if task_id != head]
    state = snapshot(project_root, head, members)
    for task_id in [head] + members:
        then = before[task_id]
        now = state["tasks"][task_id]
        print(f"RECAP|{task_id}|prog={then['prog']}→{now['prog']}"
              f"|dlv={then['dlv'][0]}/{then['dlv'][1]}→{now['dlv'][0]}/{now['dlv'][1]}"
              f"|ac={then['ac'][0]}/{then['ac'][1]}→{now['ac'][0]}/{now['ac'][1]}"
              f"|title={now['title'] or then['title']}")
    return 0


MEMBERS_HINT = ("i membri del perimetro orchestrabile li legge il lettore unico, "
                "resolve-task.sh <id> --members, e si passano dopo --children")


class SubcommandParser(argparse.ArgumentParser):
    """Il parser dei sottocomandi: a un `--children` mancante aggiunge dove si
    leggono i membri. Senza i membri `tree` vedrebbe un perimetro orchestrabile vuoto, e
    argparse da solo dice che manca l'opzione, non dove si prendono i valori."""

    def error(self, message):
        if "--children" in message:
            message = f"{message} — {MEMBERS_HINT}"
        super().error(message)


def parse_arguments():
    parser = argparse.ArgumentParser(description="Letture dell'orchestrator sul perimetro orchestrabile")
    parser.add_argument("--project-root", default="",
                        help="default: la prima cartella sopra la corrente con .claude/loom-works.json")
    subcommands = parser.add_subparsers(dest="command", required=True, parser_class=SubcommandParser)
    gate_parser = subcommands.add_parser("gate")
    gate_parser.add_argument("--own-session", required=True, help="session id della sessione dell'orchestrator")
    tree_parser = subcommands.add_parser("tree")
    tree_parser.add_argument("head", help="il perimetro orchestrabile: un'epica o una lista custom")
    tree_parser.add_argument("--children", nargs="*", required=True,
                             help="i membri, dal lettore unico resolve-task.sh --members")
    recap_parser = subcommands.add_parser("recap")
    recap_parser.add_argument("head", help="il perimetro orchestrabile: un'epica o una lista custom")
    return parser.parse_args()


def main():
    orchestrator_common.setup_stdout()
    arguments = parse_arguments()
    project_root = os.path.abspath(arguments.project_root) if arguments.project_root \
        else orchestrator_common.find_project_root(os.getcwd())
    if arguments.command == "gate":
        return command_gate(project_root, arguments.own_session)
    if arguments.command == "tree":
        return command_tree(project_root, arguments)
    return command_recap(project_root, arguments.head)


if __name__ == "__main__":
    sys.exit(main())
