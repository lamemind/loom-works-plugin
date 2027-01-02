# loom-works

A Claude Code plugin that brings task management to your projects: deliverables, preflight, checkpoint and the orchestration of many tasks.

## What it does

loom-works organizes work into **tasks**:

- **Tasks** — atomic units of work tracked in `docs/tasks.md` with git-anchored progress, run in the project's own worktree (on main, or on a branch the task file declares)

## Install

The plugin is published in the `lamemind` marketplace ([`lamemind/claude-marketplace`](https://github.com/lamemind/claude-marketplace)):

```
/plugin marketplace add lamemind/claude-marketplace
/plugin install loom-works@lamemind
```

Or add directly to your project's `.claude/settings.json`:

```json
{
  "pluginConfigs": {
    "loom-works@lamemind": {}
  }
}
```

Then bootstrap the project structure:

```
/loom-works:init
```

## Skills

| Skill | Description |
|-------|-------------|
| `/loom-works:init` | Bootstrap loom-works structure on the current project, and install or re-sync the 📌 active-task widget in the global statusline (`scripts/statusline/strip.sh <script>` removes it) |
| `/loom-works:create-task` | Create a new task with automation-ready metadata |
| `/loom-works:run-task` | Execute a task's deliverables — scoped per DLV, one commit each |
| `/loom-works:checkpoint-task` | Checkpoint progress: commit the files you name, update tasks.md |
| `/loom-works:checkpoint-perimeter` | Checkpoint of an orchestrable perimeter (epic or custom list): realign its task file to what the members did and found since the last progress entry — blockers, related tasks, open decisions, perimeter analysis re-checked, status copies removed; commits only the perimeter file and tasks.md, no doc phase, no questions. `checkpoint-task` hands epics and custom lists over to it |
| `/loom-works:preflight-task` | Freeze design decisions before execution |
| `/loom-works:spawn-task` | Ask the project's running deck to open a task conversation (preflight, run with scope, recap, checkpoint) — one spawn per call, no questions |
| `/loom-works:close-session` | Ask the project's running deck to close a live conversation that `spawn-task` opened — the `claude` process ends, the tab closes, the transcript stays resumable; one session per call, no questions |
| `/loom-works:orchestrate-perimeter` | Direct an orchestrable perimeter semi-automatically — one id, an epic or a custom list (`Size: Custom`): checks the perimeter's plan (`orchestration-schedule.md`) at launch, refuses to start while another live orchestrator occupies one of the perimeter's projects, then starts the flow script (`flow.py`) detached, which opens and closes preflight, run and checkpoint of the members as headless turns following the plan, asks for the checkpoint after a clean run and launches the perimeter checkpoint at the end; once every member is concluded the flow script stops the orchestrator by itself and frees the projects; the orchestrator waits with a background Bash and wakes only for a judgement — questions, findings, interrupted turns, unclassified outcomes, a plan that no longer holds, the context threshold, the cache keep-alive —, proposes answers and sends them only on the user's go-ahead (or by itself under a delegation, which the user declares in the chat or the launch prompt carries in a `Delega: <words>` line after the id, so a job can start the orchestrator without a chat), rewrites and commits the plan on a collision; never writes to task files |
| `/loom-works:drive-task` | Move one task forward by one step from the conversation that asks for it — launches a headless preflight or run (no tab) with the context the conversation built with the user, waits for each turn to end, brings the preflight's questions or the run's reports into the chat and sends the answers, on the user's go-ahead or by itself under a delegation (`con delega`); a run carries its own checkpoint in the same headless conversation, like the orchestrator's work cycle; keeps who drives the step in `.claude/loom/drive/`, ignored by git |
| `/loom-works:prepare-perimeter` | Build an orchestrable perimeter before it starts: create a custom list (`Size: Custom`) from task ids or a description, add or remove its members, or prepare an epic — and write its plan, `orchestration-schedule.md` in the perimeter's task folder: dependencies and collisions between members (mechanical half from `perimeter.py tree` plus a model half) and the order the flow script follows; the user confirms before every commit, member task files are never touched. With the words `senza conferma` the plan of an epic, and only of an epic, is committed without a question once its check passes; otherwise the skill discards its own changes and ends with the reason |
| `/loom-works:recap-status-task` | Single-task recap: open DLV/AC, material produced, one named next step |
| `/loom-works:recap-status-epic` | Umbrella-task recap: children with DLV/AC figures, deps, two-level entry point |

## Concluding a task without a conversation

`scripts/task/conclude-task.sh <task-id>` is for a program that already holds the user's decision. It concludes an epic or a custom list whose members are all concluded, or a single task that the user decided not to complete, with the reason. It updates the task file, the list and the graph in one commit, and pushes it. A member still open, or an object marked 💎 still in the task folder, stops it before any change. Arguments, output lines and exit codes are documented in the header of the script.

## Configuration

The plugin declares no user options (`userConfig`). Every setting is per-project and lives in the project file `.claude/loom-works.json`.

### Task list location — fixed, read as a cascade

A project keeps its task list in `tasks/0-tasks.md`, with the task files next to it as `tasks/T<n>-<slug>.md`: the `0-` prefix puts the list first in every sort order. A project not yet moved keeps the list in `docs/tasks.md` and the task files in `docs/tasks/`. The plugin, the deck and the orchestrator read the two locations as a cascade: `tasks/0-tasks.md` when that file exists, `docs/tasks.md` otherwise. A `tasks/` folder without `0-tasks.md` does not count, because it may be a code folder of the project. The location is not configurable.

Skills read it with `scripts/utils/tasks-paths.sh` (`--abs` for absolute paths); scripts call `lw_tasks_list` and `lw_tasks_dir` in `scripts/utils/lib.sh`.

## Runtime dependencies

Everything under `scripts/` is bash and needs nothing beyond a POSIX shell, `git` and `jq` — with one exception, Python with the standard library only. The orchestrator and `drive-task` also need commands from the deck package.

| Dependency | Required by | Without it |
|---|---|---|
| `python3` (or `python` on Windows) | `scripts/orchestrator/flow.py` — the flow script of an orchestrator, with the scanners of `watch_sessions.py` that follow the live sessions of a project; `scripts/orchestrator/orchestration_schedule.py` — the orchestrable perimeter's plan; `scripts/orchestrator/sessions.py` — `list`/`tail` on the live sessions; `scripts/orchestrator/drive_state.py` — the entry checks of `drive-task`; `scripts/orchestrator/parent_checkbox.py` — the checkbox of a closed task in its parent's repo; `scripts/task/conclude-task.sh` — the conclusion of a task without a conversation | No orchestrator, no `prepare-perimeter`, no `drive-task`: whoever launches them reports the missing interpreter. The checkpoint that closes a task with a parent in another repo reports that it did not look for the checkbox. `conclude-task.sh` ends with an error and changes nothing. |
| `loom-deck-headless` (npm `@lamemind/loom-deck`) | `orchestrate-perimeter` — opens and continues the members' conversations without a tab | The orchestrator stops at launch: `perimeter.py gate` prints `HEADLESS=assente` and closes the gate. |
| `loom-deck-headless` ≥ 0.99.0, with `open --context` | `drive-task` — opens the step with the conversation's context in its user notes | `drive-task` stops at launch: `drive_state.py check` prints `HEADLESS_CONTEXT=no` (or `HEADLESS=assente`). |

## TTS support

loom-works emits optional audio feedback via `scripts/utils/say.sh`. Requires macOS `say` or a compatible TTS backend. Degrades silently when unavailable.

## License

[MIT](LICENSE)
