# Open Factory Spec runtime in Beamtalk: design

**Date:** 2026-12-21, brought in line with the code on 2026-12-23
**Status:** Phases 1 to 3 are built, the rest is not. [Phases](#phases) says what
is missing, and [Open questions](#open-questions) what is undecided.
**Spec:** [warpdotdev/open-factory-spec](https://github.com/warpdotdev/open-factory-spec) v0.2.0
**Repositories:** [jamesc/beamtalk-willow](https://github.com/jamesc/beamtalk-willow) (the runtime, and this document) and [jamesc/beamtalk-ofs](https://github.com/jamesc/beamtalk-ofs) (the spec library).

This document says how the factory is built and why. How to use it is in
[README.md](README.md).

It is for those who work on the code, so it uses the names of the code and of the spec: worker, gate, journal,
harness, turn, held. What people read says agent, question, full log, agent program, step, stuck or paused;
[docs/words.md](docs/words.md) has both, side by side.

## Summary

Build a new Beamtalk application that runs a software factory defined by an
Open Factory Spec (OFS) tree. It is a fresh project, not a continuation of
Symphony.

Three decisions follow from the investigation below:

1. **Two packages.** A pure library that loads, validates and resolves a
   factory tree, and a runtime application that executes it.
2. **Do not build on Exdura as it stands.** Its model is right but two
   measured limits rule it out for agent runs today, and a blueprint does not
   need code replay. The runtime keeps its own small journal.
3. **Move, do not share, the useful parts of Symphony.** The pieces
   around Symphony's orchestrator carry over with changes. The orchestrator
   itself does not.

Names used below: `ofs` is the library, in the `beamtalk-ofs` repository, and
`factory` is the runtime, in `beamtalk-willow`. The product is called Willow, short for Willow Run, the aircraft plant.

## What the spec requires

A factory is a directory rooted at `factory.yaml`. The runtime must handle:

| Resource | File | Meaning |
|---|---|---|
| Factory | `factory.yaml` | Repositories, defaults, secret names, network policy, optional blueprint |
| Worker | `workers/<name>/worker.md` | An agent: frontmatter settings plus a prompt body. Exactly one foreman |
| Blueprint | `factory.yaml` → `blueprint` | Stage graph with natural-language transitions, nested scopes, human gates |
| Automation | `automations/<name>/automation.md` | Triggers (provider event, webhook, cron) plus the prompt to dispatch |
| Runner | `runners/<name>.yaml` | Sandbox: OS, image, compute shape, setup commands |
| Webhook | `webhooks/<name>.yaml` | An authenticated inbound webhook source |
| Scorer | `scorers/<slug>/scorer.md` | LLM-as-judge rubric with labels, passing score and sampling rate |
| Benchmark | `benchmarks/<suite>/…` | Tasks pinned to commit SHAs, run across model configurations |
| Imports | `imports/<alias>.yaml`, `extends` | Shared components from Git repositories or Warp's catalogue |

Points that shape the design:

- Settings cascade `factory.yaml` → worker → automation. Lists and maps
  replace, they do not merge. `null` means inherit on some fields and clear on
  others.
- A stage whose worker equals its scope's worker runs inline in that worker's
  session. A stage with a different worker runs as a child run.
- Transitions are prose conditions that the scope's worker evaluates.
- Shared-component resolution is optional, but an unresolvable reference must
  be an error. A runtime that cannot enforce `hooks` must reject the run.
- There is no conformance suite. The published examples target Warp's own
  runtime, which uses a separate schema version.

## Findings

As of 2026-12-21, before anything was built. They are the reasons for the
decisions above and are not kept up to date.

### Exdura

Exdura has the right primitives: an event log per workflow, signals, durable
timers, child workflows and cancellation. As it stands it cannot host agent
runs. Two limits were confirmed by a throwaway test against a copy of the
current source (`ExduraClient connect:`, the pooled path):

| Test | Result |
|---|---|
| One workflow, one activity that sleeps 7 s | Workflow fails: `timeout error in 'runActivity:method:with:'` |
| Two workflows, each with a 2 s activity, started together | 4041 ms in total, so they ran one after the other |

The causes are structural:

- `WorkflowContext runActivity:…` makes a synchronous send to
  `WorkflowEngine scheduleActivity:…`, which makes a synchronous send to
  `ActivityWorkerPool executeActivity:…`, which makes one to the worker. Each
  uses the default 5000 ms call timeout. An agent stage runs for minutes to
  hours.
- The activity executes inside the engine actor's message handler. The engine
  handles one message at a time, so one activity runs at a time across all
  workflows, and signals, queries and new starts queue behind it.

Three further gaps, from reading the code, not from running it:

- Nothing resumes in-flight workflows when the node starts. The only callers
  of `replayWorkflow:` are inside the engine.
- An activity that was scheduled but not completed is run again from the
  start on replay. There is no heartbeat (the spec lists it; the code does
  not have it).
- `waitForSignal:timeout:` polls every 50 ms, needs a finite timeout, raises
  when it expires, and restarts its deadline on replay.

Separately, the current dev compiler (0.10.0-dev) reports two type warnings in
`workflow_context.bt`, which `beamtalk test --warnings-as-errors` treats as
failures.

**Verdict.** Not usable as-is. Fixing it means rewriting the engine core, which
is now tracked as [BT-6645](https://linear.app/beamtalk/issue/BT-6645): one
process per workflow, activities off the engine, resume at start, heartbeats.
Exdura's `SPEC.md` was rewritten as the contract for that work. A second look
at the old specification and code also found that a signal arriving during a
timer corrupts replay, so v0.2.0 is not a safe base even for short stages. The
factory should not wait for the rewrite.

There is also a design reason. Replay exists so that arbitrary workflow *code*
can be resumed. A blueprint is *data*: a graph with a current position. Its
state can be written down directly, which is much simpler than replaying it.

### Symphony

Symphony (about 2,600 lines) implements the openai/symphony service spec: poll
Linear, dispatch one agent per issue, retry, reconcile. Its unit of work is
"one issue, one agent session", and that assumption runs through the
orchestrator, the config and the dashboard. OFS needs tasks that move through
stages across several workers, so the centre of Symphony does not carry over.
The parts around the centre do.

| Symphony piece | File size (lines) | Destination | What carries over |
|---|---|---|---|
| `WorkflowLoader` (frontmatter split) | 60 | `ofs` | All of it, generalised to any resource. Require both fences, as the spec does; Symphony tolerates a missing one |
| `Config`, `DotEnv` | 486 | `factory` | Only `$VAR` resolution, the coercion helpers and `.env` loading, as the secret resolver. The typed accessors and `ResolvedConfig` are replaced by the `ofs` model |
| `WorkflowWatcher` (poll, reload, keep last good) | 110 | `factory` | All of it, watching a tree, not one file |
| `WorkspaceManager` (path sanitising, containment check, hook subprocess) | 171 | `factory` | All of it, as the local runner. Hooks become runner setup commands. Adds repository checkout |
| `AgentRunner` | 249 | `factory` | The turn loop and deadlines, as the run actor. The Linear state check between turns goes |
| `RetryPlanner`, `RetryAttempt`, `Reconciler` | 126 | `factory` | Backoff and stall detection, applied per run, not per issue |
| `CandidateFilter` | 161 | `factory` | The concurrency caps, as task admission. Issue-state eligibility goes |
| `TokenUsage` and the snapshot values | ~250 | `factory` | Re-keyed by task and stage |
| `HttpServer` dashboard | 267 | `factory` | Routing and rendering helpers; the pages are rewritten |
| `Orchestrator` | 454 | `factory` | Only the Linear polling, as one trigger source |
| `PromptRenderer` and the `liquid` dependency | 28 | Dropped | OFS prompts take declared parameters, not templates |

Already extracted and used as-is: `linear`, `yaml`, `http`. The `agents`
package is used with additions (see below).

Because Symphony is being replaced, these pieces are moved into the new
repository. Publishing them as shared packages would only be worth it if
Symphony were to stay alive alongside.

## Architecture

### `ofs`: the spec model

A library with no processes and no I/O beyond reading files. What a definition imports
is given to it as directories, see [Imports](#imports-from-other-repositories).

- **Load.** Walk the tree without following symlinks. Parse YAML files and
  Markdown-with-frontmatter files. Reject duplicate mapping keys, which the YAML
  parser itself lets through. Read the skill folders with all their files.
- **Validate.** Check each file against the field rules of the JSON Schemas,
  then the cross-file invariants in SPEC.md §5: one foreman, runner
  references exist, stage names unique, `end` reachable from `start` in every
  scope, worker containment acyclic, scorer labels straddle the passing
  score, and so on.
- **Resolve.** Apply the inheritance cascade and produce one typed, immutable
  `Factory` value in which every worker, automation and scorer carries its
  effective settings.
- **Leave to the runtime** which `harness.type` and which trigger `provider` are
  supported. `ofs` accepts any name, and the runtime checks it against what it has
  registered (`FactoryCheck`), so a new backend or provider needs no change here.
- **Report.** Every failure is a value naming the file, the path within it
  and the rule broken. All failures are returned, not only the first.

This is useful on its own as a CI check for a factory repository: `OfsCheck` is
the command for it.

Validation is hand-written typed decoding, not a general JSON Schema engine.
A JSON Schema 2020-12 validator is a project in itself and the spec's schemas
use a small part of it. The official schemas are kept as test fixtures: CI
runs an external validator over the same sample trees and compares verdicts.

### `factory`: the runtime

```text
FactorySupervisor             one for one
├── DirectoryLock             one service per data directory
├── Journal                   append-only event log per task
├── FactoryStore              loads the tree through ofs; reloads on change; keeps the last good version
├── TaskSupervisor            dynamic; restarts nothing itself
│   └── Task                  one per open task; owns the blueprint position
├── Dispatcher                starts tasks, restarts crashed ones, hands out run slots
├── Automations               asks it for a task when a schedule or a label says so
├── ServiceEntry              the file by which other programs find this service
└── DashboardSupervisor       temporary: if it gives up, the tasks go on
    ├── Dashboard             HTTP: pages and JSON API
    └── Dashboard             the same for other devices, with a login; off by default

not supervised:
Run ── RunGuard ── RunAttempt ── agent backend      one Run per agent session
```

The children find each other by registered name, so the crash of one doesn't
restart the others. Later phases add triggers of other kinds (Linear, webhooks) and a
supervisor for judge runs.

**Runs are not supervised.** What a crashed run needs is a decision, not a
restart: resume the session, enter the stage again, or give up. Its task makes it,
from the journal. So the task watches its run, the run watches the task, and a
guard for each attempt watches the run. Whichever dies, the agent is stopped.

**Tasks are not restarted by their supervisor** either: one that keeps crashing
would use up the restart limit and take all others with it. The `Dispatcher`
watches them and starts a crashed one again after a backoff. After more than
5 crashes in a row it holds the task for a person.
What it keeps of a task is one value, `OpenTask`, which goes as a whole once the task is over.

**A task that hangs holds up nobody else.** The `Dispatcher` never waits for the tasks to say how
they are: a `StatusJob`, a process of its own for each question, asks them all at once. One that
doesn't answer in time is `#silent` in that status.

**Secrets.** `SecretResolver` is no process, only functions that turn a name into
its value from the service's environment. A key can be in a variable that is called otherwise than in the definition: `KeyVariables`,
from `keys` in the permissions, says which. Agents get it by the name in the definition; masks, checks and messages go by the variable. An attempt calls them just before it
uses the values, so a task and its journal hold names only. `MissingNeeds` looks beforehand which
of them aren't set, and which programs aren't on the `PATH`; `status` names them all, but a task
can be started all the same. Just before a run or a check, the task asks the same for that one alone (`RunNeeds`).
If something is missing it is held there, with nothing in the journal, as nothing was tried. It looks again
each minute and goes on once all is there; after a restart it looks at once, since a hold is never journaled. An agent gets the
secrets of its own worker and a short list of variables, and nothing else of the
service's environment. Values that the definition declares as secrets are masked in
the journal and the log, except those of fewer than 4 characters. What a person
types in a prompt or an answer is not masked.

**Runtime settings.** The spec has no field for these, so they are environment
variables of the service (`FactorySettings`):

| Setting | Default |
|---|---|
| Agent runs at the same time (`FACTORY_MAX_RUNS`) | 4 |
| Attempts or resumes in a row without a completed turn before a task is held (`FACTORY_MAX_ATTEMPTS`) | 3 |
| Stages a task enters before it is held as a possible loop (`FACTORY_MAX_STAGES`) | 50 |
| Entry and exit checks at the same time, over all tasks (`FACTORY_MAX_CHECKS`) | 1 |
| How far checks, setup commands and git stand back for other programs, 0 to 19 (`FACTORY_NICE`) | 15 |
| Tokens that a task may use before it is held (`FACTORY_TASK_TOKENS`) | none: no limit |
| Tokens that all tasks together may use in 24 hours (`FACTORY_DAY_TOKENS`), and in 7 days (`FACTORY_WEEK_TOKENS`) | none: no limit |
| Tasks in a row that failed or got stuck before no new one starts by itself, or `off` (`FACTORY_PAUSE_AFTER_FAILED`) | 3 |
| Tasks that need a person before no new one starts by itself, or `off` (`FACTORY_PAUSE_AT_WAITING`) | 5 |
| Whether no new task starts by itself while the main branch is red, `yes` or `no` (`FACTORY_PAUSE_ON_RED_MAIN`) | `yes` |
| Harness of a worker with a `model` and no `harness` (`FACTORY_DEFAULT_HARNESS`) | `claude-code` |
| Port of the dashboard, or `off` (`FACTORY_DASHBOARD_PORT`) | 8630 |
| Whether the home page, the inbox and the task pages update without reloading, `yes` or `no` (`FACTORY_LIVE_PAGES`) | `yes` |
| Public address of the dashboard for other devices (`FACTORY_REMOTE_URL`) | none: off |
| Tailscale logins that may use it there (`FACTORY_REMOTE_LOGINS`) | none |
| Its port, for `tailscale serve` (`FACTORY_REMOTE_PORT`) | 8631 |
| File that says what agents may do (`FACTORY_PERMISSIONS`) | none: `edit` for all |
| For several factories, the file that names them, in place of `FACTORY_ROOT` and `FACTORY_PERMISSIONS` (`FACTORY_LIST`) | none: one factory |

`FACTORY_ROOT` names the definition and `FACTORY_DATA` the data directory. The service doesn't start
if there is no `factory.yaml` directly in the first.

**Several factories.** With `FACTORY_LIST` one service works for several definitions, each with its own permissions, store and
automations; journal, slots, checks and token limits are one for all. `TaskCreated` and `MissionCreated` record the `factory`, in format 21, and a task or mission
only ever gets the settings and the definition of that one. What has no `factory` in its records belongs to `olderTasks` of the list. See
[docs/factories.md](docs/factories.md), and [docs/several-factories.md](docs/several-factories.md) for the design.

**Task.** A task is one piece of work entering the factory. Its actor holds
the blueprint position and is the only writer of that task's journal. With no
blueprint, a task is a single foreman run: one stage, named after the foreman,
with the task's text as its only turn. One that
[waits for others](#tasks-that-wait-for-others) does nothing before those are done. A
task that can't go on without a person is *held*: `status` says why and what to do, and
`retry` lets it go on.

**Definition.** A start has the store look at the tree first, so an edit made a
moment ago counts. To see a change, the store reads what `ofs` takes components from, and the files
whose names are in `factory.yaml`, as prompts can lie anywhere; it neither lists nor reads the rest.
Loading does list all below the root. While the tree on disk is refused, no new task starts. Open
tasks go on with the last good version. A task's blueprint is the one it started
with; the settings of its workers are looked up each time a run starts.

**Run.** A run is one agent session for one worker. It prepares the workspace,
starts the backend registered for `harness.type`, sends turns and streams events.
A task has one run at a time. The turns of one session share a run as long as they
follow each other. When a turn of another session is due, the run is ended, and its
session is resumed once it is needed again.

**Workspace.** One directory per task, shared by all its workers, one after the
other. So a later stage finds the files of the earlier ones. The first run builds
it, with the repositories and the runners' setup commands of all workers in the
blueprint. No agent starts while another process works in it. The service
deletes no workspace by itself, whatever the outcome.

**Removing.** A person can remove a task that is over, by command or through the JSON API. The
dispatcher decides whether it may go, so that no start comes in between: not while an open
task waits for it, its mission is open, or a process runs in its workspace. The files go
first and the task's journal last, so after a crash the task is still there and can be
removed again. Only paths made from the task's id, below the data directory, are deleted, and
no link is followed. A mission's record is removed by itself, once its tasks are over.

**Journal.** One append-only file per task plus an in-memory index, the same
shape as Exdura's event store. A record is on disk before anything follows from it.
Events, with their required fields:

```text
TaskCreated       source, prompt, target (the foreman); if it has one, number; with a
                  blueprint also blueprint; if it waits for others, after: their ids and
                  numbers
DependencyFound   task, state (met, failed, dropped, or waiting again), how; if the host
                  was asked, each pull request with its state and the commit of its merge
StageEntered      stage, attempt; in a blueprint also mode (child, inline, scope, service), and
                  waits, if the service waits for the pull request in it
RunEntered        run id, worker, scope: a new session for a scope's worker is about to start.
                  This and StageEntered, if the stage has `session`: conversation (its word), and
                  continues (the run whose conversation goes on) or anew (why it doesn't)
RunStarted        run id, worker, backend, backend session id, workspace
RunTurnCompleted  run id, turn, usage, transcript reference; in a blueprint also
                  the agent's last message, the stage and the purpose of the turn
CheckStarted      stage, command, directory of the clone
CheckEnded        stage, command, directory, result (passed, failed or notRun), exit
                  status or why it didn't run, time, commit, whether the clone was clean
                  before, end of the output
                  Both have "entry" if the check is one before the stage begins, and
                  "name" if the definition gives it one
ImagesChosen        images: the ids of the images that its containers have, by name
EntryChecksSkipped  stage, why: a worker had changed the code before
IssuesRead        stage, attempt, issues: name, checksum, and the text if it is new, or why it
                  could not be read, with its address; of a work item on GitLab also `about`,
                  what the service says of who wrote it
IssueNoted        issues: name, title, address and the beginning of the description, for people; read
                  soon after the task was created if no stage has read them by then
ItemWritten       stage, what (create or plan), item: the work item that the task has now, or none; issue:
                  what is written there, what isn't and why, and what nobody knows for certain
ResultChecked     stage, attempt, verdict, by (service or foreman), decision (accept, back, owner,
                  unusable or notRun), reason, what was checked out; by the foreman also its
                  points, the findings it doubts or misses, the evidence with size and checksum,
                  worker, model and usage
PullRequestAwaited  stage, the pull requests; its time is when the time limit begins
PullRequestUpdated  stage, the pull request, commit, base, run: while it waits, the service has merged
                  the target branch into it, run that command and pushed the commit
PullRequestReady  stage, the pull request: while it waits, the service has marked it as ready, which
                  was a draft until then
DuoAsked          stage, mark, page: the service is about to ask GitLab for a session of GitLab Duo,
                  with the mark in its goal; the page has all sessions of the project. With
                  session: that one is about to get the work back in a message
DuoStarted        stage, session, page: that session has begun, or gone on. If it is missing,
                  nobody knows whether one has
MergeDecided      stage, the pull request, commit, base, grounds: the service is about to merge
                  though nobody has said yes to it
PullRequestChecked  stage, result (green, red, merged, closed or rewritten), why; if red, what
                  an agent gets: failed checks, threads, reviews, and which of them it now had
StageCompleted    stage, outputs
WayChosen         stage, result, the number of the way, to, and why each way before it was closed; if it skips
                  a stage, `skipped` with that and the condition, the labels, the limits and who decided
TransitionChosen  from, to, reason
GateOpened        stage, gate, prompt; the agent's reason if it had a choice; before a
                  push also the commit, the repository and the branch
                  if it is asked again since the pull request was closed, or opened again: `closed`
                  if since it isn't green any more, or is again: `closed` false, and `pull` with what
                  a `PullRequestChecked` has
                  if it is about a stage's result, and no gate of the blueprint: `result`
                  if a yes merges: `merge` with the pull request, commit and branch; `ownMerge`
                  if the stage that merges asks by itself, at no gate of the blueprint
GateAnswered      gate, answer, who, through (the command line, the dashboard, ...); `merged` if
                  the service wrote it since the pull request is merged
InstructionGiven  text, who, through: what a person told the foreman
InstructionPassedOn  stage, run id, the instructions that its next turn has; before each time it is sent
InstructionHandedOver  stage, run id, the instructions that its agent is given while it works; before that
InstructionRead   stage, run id, those of them that it has read in that turn
QuestionAsked     text, who, through: what a person asked about the task
QuestionPassedOn  question, run id; before each time that it is sent to an agent
QuestionAnswered  question, result (answered or failed), text, usage, backend
StopAsked         stage, who, through: a person wants the task held once that stage is over, or with `now` at once
StopEnded         how (withdrawn or went on), who, through
WentBack          from, to, reason, who, through: a person sent the held task back to a stage
TurnCut           runId, usage, stage, purpose: a turn was ended since it went far over the budget, or with `paused` since a person paused the task at once; usage is the least it used
TokensAllowed     limit, more, who, through: a person gave the task more tokens, so its budget is limit in all
TaskCompleted     outcome
TaskFailed        reason
TaskCancelled     reason
```

What a person asks for through the dashboard or the JSON API also has `who` and `through`, in
`TaskCreated`, `TaskCancelled` and a `DependencyFound` that drops a task. A retry has no event of its
own, since older builds take a kind that they don't know for damage. So the next event has
`retried`, a list of who asked. If the service ends or the task's actor crashes before that, it is lost. Of several who
cancel a task, the record names the first whose name is known. If the service itself was the first, because
the mission was cancelled, it names nobody, and `reason` says so.

Records of what a person told a task have format 6, those of questions format 7, those of a stop format 8, those of going back format 9, those of images format 11, those of more tokens format 13, and those of a turn that was ended for its tokens format 14, and those of what its issues are about format 15, and those of an instruction that reached an agent at work format 23, in a file of any format, so that an
older build refuses the file instead of cutting it there.
A task that was held because an agent had not all its MCP servers has the reason in its next event in
the same way, as `serversMissing`.

Three more keys are there for `willow review`, and no record needs them: `setup` in `TaskCreated` is the version of the
definition (the first 7 digits of its `TreeStamp`, and only if what is on disk is the one in use), `level` in `RunStarted` is the permission level of the
agent, and `heldMs` says for how many milliseconds since the last step the task was stuck or paused. What people say meanwhile
(`talkKinds`) is no step. The time before a restart of the service is lost.

A turn's record also lists what its agent wanted to do and was not allowed to.
Files of tasks that wait for others have format 3, since an older build would start those
at once. Those of tasks whose blueprint has exit checks have format 4, since an older build would
leave them out, and of those that wait for a pull request format 5. Those of tasks whose blueprint has entry checks have format 10, for
the same reason. Those of tasks with a token budget of their own (`tokens` in `TaskCreated`) have format 13. Those of tasks whose blueprint says in which form a stage is done (`x-willow: result`) have
format 12; the service refuses such a definition until it can check the results. Other tasks with a blueprint have format 2, all others format 1. Records that
can't be read are moved aside. If whole records were lost that way, the task is
held.

**Recovery.** At start, the `Dispatcher` reads the journal and starts a `Task`
actor for every task without a terminal event, at its recorded position. A
task waiting at a gate simply waits again, and so does one that waits for others. A run that was interrupted resumes
its agent session by id in the same workspace if the journal has the id and the
worker still has the same harness. Otherwise, a stage with a session of its own is
entered again with the attempt number raised, and a scope's worker goes on in a new
session. That works because each prompt holds all the facts its turn needs.

**One conversation for several runs.** Stages with the same `session` go on with the agent session
of the last run that had that word. It is still a run of its own, with its own process, so its
permissions are worked out anew. `ConversationStart` decides, before the run is entered, whether the
conversation goes on, and that is in the record. If the harness can't resume it, the stage is entered
again with a new one, and the two count as one attempt.

**A turn can run twice.** The journal says that a turn ended, not that it was
sent. If the run, its task or the service dies during a turn, the prompt is sent
again. A turn whose end is in the journal is never sent again. The prompt can't be
recorded as sent in the same step as sending it, so one of the two has to be
possible: a turn done twice, or one that is lost.

**What a person tells a task** (`InstructionGiven`) can come at any time before its end, also while it is held or
at a gate. It is only recorded; what follows is up to the walk, which computes it from the events.

- Every prompt of a stage's work has all instructions so far, quoted, with who gave them. Prompts that choose the
  way or sum up a scope don't, and an open question stays open. So no text can stand in for an answer or open the way past
  a gate.
- If one comes while the agent of a stage works, and it hasn't read it in that turn, that agent gets one more turn in its session (`#heeding`), before the exit checks.
  Not so in a stage that holds others or that the service does itself: there the next stage gets it. A task that waits
  for its pull request stops waiting for that turn, and waits anew after it.
- `InstructionPassedOn` is on disk before the turn is sent, and again before each time it is sent again, also by a `Run`
  that tries a failed turn once more. There the record may come just after.
- **While the agent works.** If the agent program takes messages during a turn (Claude Code does, Codex and GitLab Duo
  don't), the instruction goes into the turn under way, if that does the work of a stage. `InstructionHandedOver` is on disk before
  it is sent, and `InstructionRead` once the agent program says that the model has got it. Only then it counts as passed on. The program ends
  no turn with a message that it has and that isn't read. So if there is no `InstructionRead` before the
  `RunTurnCompleted`, the agent hasn't seen it, it still waits, and the one more turn of above follows. It is never both.
- If an attempt fails, or the service ends, nobody knows how much the session still has of what was handed over. Then it goes along with the prompt that is
  sent again, read or not, with an `InstructionPassedOn` as for any other. The limits of the turn stay as they are, also if the agent goes on for an instruction after its answer; if one is reached then, the turn failed and is sent again.
- Nothing that an agent writes is ever read as an instruction, and none changes a permission.

**What a person asks about a task** (`QuestionAsked`) is no part of its work. The walk only keeps it (`TaskTalk`), its
place stays, and no prompt of the task has it. `Task` starts a `QuestionJob` for it, a process of its own that owns a `Run` of one
turn, and never waits for that.

- The prompt (`QuestionPrompt`) has the task's request, the records of the journal before the question and the present status, quoted
  as data, since agents wrote much of it. It holds about 60,000 characters of records; the oldest are left out first.
- The run (`QuestionRun`) has the level `read`, whatever the worker has, no repository, skill, plugin or MCP server, only the
  secret that its harness signs in with, and an empty directory below `<FACTORY_DATA>/questions` that is deleted afterwards.
- There is one open question per task, outside `FACTORY_MAX_RUNS`, so that an answer comes also when all runs are taken.
- `QuestionPassedOn` is on disk before the question is sent. After a crash it is sent a second time with a further record, and
  after that it counts as failed. A task that ends or is cancelled stops the job.
- The answer goes to the person only. No stage, routing turn or gate reads it.

**A stop after a stage** (`StopAsked`) is part of the fold. As long as it stands, the walk answers a hold where it would enter a
stage or end the task, and nowhere else, so gates and routing come first and nothing is cut off. A retry of that hold
writes `StopEnded` and allows nothing else; a retry of any other hold leaves the wish as it is. Both survive a crash,
since the hold follows from the events.

With `now` the walk answers that hold wherever it is, except while a question is open. The task then ends the turn or
the check under way, and a retry begins it again. A push or a change of an issue that has begun comes to its end first.

**Going back** (`WentBack`) is a transition that a person chose. It is possible only while the task is held and no question
is open, to a stage that was entered, in the scope that the task is in or one around it (`backStages`). The stage is
entered with its attempt raised, and has the reason in its prompt as the reason of a person. The gates and checks from there on come
again, and it ends a wish to stop. The event is on disk before the hold is lifted.

**Missions** have none of this yet. A later step can pass an instruction to all open tasks of a mission and to those that it
starts, and answer a question from the journal of the mission and the states of its tasks. Stopping after a wave is what a wave that
wants approval does already.

**MCP servers.** An agent without a server of its worker can't do its work, so the run ends in its first turn
and the task is held; other tasks go on. Claude Code lists its servers once it has waited for them, and
Codex tells of each. One that is still connecting counts as there, and so does one that is lost in a later
turn. What the CLI says about the error isn't shown, as it can quote an address or a key. Codex
doesn't put values in for `${NAME}`, so the factory does it for that one.

**Signing in.** If nobody is signed in to an agent's CLI, no more agents of that
harness start until a person has signed in and retried one of the held tasks.

**Hot code loading.** Any class can be reloaded while tasks run, without losing a
task or running a finished turn again. So state from an older build must stay
usable: new fields have defaults, and messages keep their form. That isn't enough for what
is computed from the journal and kept in memory, since new code may make something else of the
same records. So the dashboard and the missions compute theirs again once any class was
replaced (`LoadedCode`); nobody has to raise a number for it. A task does the same with its
place in the blueprint, and has the journal do it with its entry in the index, but only while
no agent, check or push is at work for it, and once no class was replaced for a few seconds: what older and
newer classes make of the records together must decide nothing. Until then it takes no next
step. What holds it, and the question at which it waits, stay as they are. The one
exception to all this is a turn that ends while a build is loading, which may be sent again. `:sync` loads
changed dependencies too: Beamtalk packages with Beamtalk from commit `f969464` on,
Erlang packages from `1a6e639` on. It doesn't start a new child of a supervisor, so a
build that adds one needs a restart. The README lists all cases that do.

### What agents may do

Nobody is there to ask when an agent wants to do something, so the operator says
beforehand what the agents of each worker may do. That is a file outside the
definition and the data directory. A definition can't raise what its agents may do.

| Level | Meaning |
|---|---|
| `read` | Read and search. No tool that writes files, and no command that does, except those that are listed. |
| `edit` | Read and change files in the workspace, and the simple commands that Claude Code allows with that. The default. |
| `commands` | The same, and the listed commands |
| `all` | Everything |

Below `all`, single tools of the worker's own MCP servers can be
listed too.

**The levels are no sandbox.** They prevent accidents and actions nobody asked for.
An agent that may run the tests can write what the tests do, and that runs with all
the rights of the service's user, including answering at a gate. Against a hostile
agent or repository only a container or a user of its own helps. Setup commands and
MCP servers run outside the levels, so a definition has to be trusted.

For Codex, `edit` is its own sandbox: an agent runs any command, but writes only in
the workspace and has no network. A listed command runs outside the sandbox. If that
is `git`, it also runs hooks and programs that the agent has put into the clone, so
`git` shouldn't be listed for Codex.

**Reading through the service.** An agent of Claude Code or Codex gets a tool server of Willow's own, `willow`, with `issue`, `pull_request` and `job_log`. Four classes, of
which none does the work of another:

- `McpServer` (`src/mcp`) only speaks the protocol: which message wants what, and how an answer looks. It has no connection and calls no tool, so
  `willow mcp` ([docs/conversation.md](docs/conversation.md)) can use it as it is.
- `McpMailbox` carries the messages as files. The agent's program starts a shell with a short script, which puts each line into `in` and waits for the file of the same name in
  `out`. So there is no port, address or key, and it works in a container without network. Without containers a program with the same user can find the directory and ask as well, also the
  agent of another task. It gets the same answers as this agent, never more, and the question is in this agent's log. The directory is `workspaces/.desk/<workspace>/<n>`, outside of the
  workspace. The agent can write in `in` what it likes, so a file is first moved to where no agent writes, and read only if it is a plain file of at most 64 KB.
- `AgentReads` (`src/reads`) decides what may be answered, and reads it. It is made from the definition and the permissions when a run starts (`Task withReads:`). A tool takes a number,
  a key or one of the names in `places`, which are the repositories of the definition for which the operator has given a token. `job_log` takes only a job that the host lists for the
  last commit of the pull request and that has failed. It goes by `IssueTracker`, `CodeForge`, `GitLabItem`, `GitLabPull` and `GitHubPull`, so the rule of whose words count is the one of the stages.
- `AgentDesk` brings them together, one process per attempt. It ends with the attempt, keeps answers for a minute and passes on 200 questions, weighted by `AgentReads weightOf:`. It tells
  the attempt of each question, and the log has them from there, not from the agent's program: so one that an agent put into `in` itself is there too. Only the last 50 answers stay in `out`. More than
  2,000 messages or 1,000 files in `in` end it. It is no part of `mcpServers` of the
  `RunSpec`, so an agent whose program didn't start it works on without: that is no missing server.

Each tool is allowed by its whole name. A definition with a server that could be taken for `willow` gets none of this, as the leave would go to that server. The foreman's checks and the answers about a
task (`AgentPermission offline`) don't get it: they judge by what they were given, and a text from outside would reach whoever decides.

**`read`** is for agents that look and report, since all agents of a task share a workspace and
a later one may run what an earlier one changed. How it is kept, checked against the real CLIs by
`scripts/check_permissions.py` (2.1.358 and 0.180.0):

| | Claude Code | Codex |
|---|---|---|
| Files | no `Write`, `Edit` and `NotebookEdit`, also for subagents | `apply_patch` is refused |
| Shell | permission mode `default`: it asks about each command that it doesn't know to only read and about each redirection to a file, and what it asks is refused | any command, in the sandbox `read-only`: no writes anywhere, no network |
| Listed commands | run, but nothing that writes next to them, and git without `--output` | run outside the sandbox |
| MCP tools | only listed ones | only listed ones |

`git log`, `diff`, `show` and `blame` write any file with `--output`. Two rules of Claude Code that
come before what is listed refuse that, also shortened or quoted, and git behind `xargs`, which
could be given the option unseen. An operator lists nothing for it.

Not covered: what a listed command or a listed MCP tool does itself, which is the operator's
decision; the setup commands; what can be read, which is all that the service's user can; and the files
that Claude Code keeps for itself outside the workspace. Which commands only read is up to Claude
Code. It doesn't take `git log` in a checkout for one, so that has to be listed. For each listed
`git <command>` the service adds rules for `git -C <clone> <command>`, with the directories of the
task's clones written out.

**No plan mode.** Below `all`, Claude Code doesn't have the tool `EnterPlanMode`. With it an agent can
get into a mode in which a model decides whether a command may run, and not the operator's file.

`commandMinutes` in the permissions file sets `BASH_DEFAULT_TIMEOUT_MS` and
`BASH_MAX_TIMEOUT_MS` in the agent's environment, whatever the definition declares. It is the operator's to
say, as the other limits of a run are. While a command runs, Claude Code reports its progress every
30 seconds, so a long one is no stall. Codex documents no setting for this, so nothing is set there.

A permissions file from before `read` or `commandMinutes` means the same as then. An older build refuses one with `read`,
as it does any level it doesn't know.

A worker with any other harness is refused below `all`.

### Pushing finished work

The service pushes, not an agent, so that no agent needs a token. A worker with
`harness.type: factory-push` stands for the service in the blueprint. When its stage is
entered, no agent starts. A definition can only ask for that: each repository needs an
entry in the operator's permissions file, which names the token's variable. Without one the
definition is refused at load. So is every definition that names a token of that file as a
secret, and a run doesn't start if one of its secrets has the value of such a token.

1. **Look.** `PushClone` copies the objects and refs of the agent's clone into a
   repository of the service's own, and nothing else: only ordinary files, no settings and
   no links. Git doesn't run in the clone, since a repository's settings can name programs.
   A second repository fetches the default branch from the remote and then the commit from
   the copy, and git computes all ids again. The user's git settings and hooks don't count
   either. `PushLimits` bounds what an agent could blow up.
2. **Refuse** commits without common history or with a known secret in them (see "Keys" below),
   and changes of what the host runs by itself in any commit (`FlowFiles`: `.github/workflows`, or the
   files of GitLab's CI configuration), unless the entry allows them.
   What an agent can mend (`PushRefusal`) becomes the stage's output, so that the
   blueprint can send the work back; after two returns in a row, and for anything else,
   the task is held.
   So does a file outside the `paths` of the automation that started the task, in any of the commits, and there also a link or a
   submodule (`PushRules`). That automation's `ask` counts in place of the entry's `ask` and `askFor`.
   If the task came from such an automation and changes a definition in the repository (a directory with a `factory.yaml` above a changed file),
   `PushedDefinition` loads it as it was where the commits leave the default branch and as it is now, both written from the service's own clone, and compares what they
   resolve to. What runs on the machine or who can reach what, which checks are gone and where the work goes on now (`DefinitionChange`) is said by the service: first in the
   question, on top of the pull request's text, and with `[allows more]` and `[fewer checks]` at the start of its title. Back to the agent go commits that take a definition away, that leave one which
   doesn't load, and that touch what belongs to the automation alone (`OwnParts`): its file, the stages that only it leads to, and the workers that only these have. If an open pull request gets such
   a change, the service always asks, since the text above doesn't change any more. A stage that looked back also gives the names of its points, and the text then needs a line `Willow-Proposal:` with one of them.
   If the task has skipped a stage (`skips`, see `ChooseWay` and `SkippedStage`), the job measures the change in the service's own clone (`ChangeSize`, against where the branch left the
   default branch) before it asks. A change over the limits of the definition or of the entry's `withoutApproval`, one with files that would have led to the stage, or an entry without
   `withoutApproval` any more gives the result `was-needed`, and nothing is pushed. The first of these doesn't count as a return; each one after it does, until the task comes to that stage.
3. **Ask**, unless the entry says `ask: false`. Then it asks only if a commit to be pushed changes a path that the entry's `askFor`
   names (`PathPattern`), and the question names those files first. For an open pull request that means what is new to it: the files of
   the new commits, and those that the pull request changes in another way than before (`PushClone pathsOf:newTo:`), since git lists
   no file for a merge that takes one side whole. If that can't be told, all commits count. The question is a gate of the stage's own,
   with the commit, its files, its messages and the pull request's text. If a pull request
   of the branch is open, the push only adds to it and changes neither its title nor its
   text, which a person may have edited. The question then shows no title and text, but
   which commits are new and what they change. A yes to opening a new pull request also
   counts if one is open by then, but not the other way round. The job writes the
   changes of that commit down, from the service's own repository, and `willow diff` shows
   those while the question is open (`OfferedChanges`), and each commit's if there are
   several. The question names files with other contents in an earlier commit.
   It also names files and messages with the placeholder of a key (`KeyPlaceholder`), which is no secret. No agent reads the answer to
   decide on the push: `yes` or `approved` pushes, something like `ok` is asked for again,
   anything else doesn't push and becomes the stage's output.
   *Title and text* (`PullText`) are those of the oldest commit that has only one parent, then the
   other such commits, then the lines like `Co-Authored-By`. The README says what a cut leaves
   out first. `PushClone` makes them once, with the offer, and the question and the pull request
   both take them from there. If a new build makes others for a question that is open, the
   question is another too, so a yes to the old one is not enough and it asks again. The limit
   of 4000 characters is the service's own and keeps the question short; GitHub takes 65,536.
4. **Push** that commit, if a new look finds the same as was shown; else ask again. The
   branch is `factory/<task>`, never forced. Then the pull request is opened.

**Keys.** `KeySearch` asks git for all objects that the default branch lacks (`rev-list --objects`), which are those that
a push sends, and not for the changes of files: so nothing that git doesn't show, such as an odd line of a commit, gets past it. Git writes them
to a file in the task's own directory, 64 MB at a time (`cat-file --batch`), and the service searches that itself. The values stay in its
memory, as an argument or a file of patterns could be read by others. `SecretForms` makes the forms of a value and
finds them all in one pass (`binary:matches`), 4 MB at a time. A long value may be cut into lines or pieces: then parts of it are
found first, and what stands around them is compared without line ends, quotes and the like. If the search can't be done, or git wrote other than it
said, nothing is pushed. The paths, messages and authors as git shows them are searched as well, since a path
is in several objects and a message may have another encoding.

A find is an agent's to mend (`PushRefusal`), unless one of the objects is on the branch of the pull request already or the default
branch has the value in the same file or directory: that holds the task, and a person has to replace the key. An error names the secret, the file and the commit. If the file's name has the
value too, it isn't named. When GitHub's own push protection refuses the push, the agent gets what GitHub said about it, which has no value in it.

Before all that it asks the host for a pull request with this commit, open or merged. If
there is one, an earlier try got that far, and nothing more is to be done. If a person
closed it, the task is held.

Each failure says first whether the commit is pushed. If the push failed or didn't begin,
the job asks the remote for the branch, since an earlier try may have got further.

A `PushJob` does this in a process of its own. After a crash all of it is done again, which
changes nothing that was already done. A host is behind the protocol `CodeForge`.

**Which host.** `CodeForges` has them all and finds one by the `codeForge` of a repository, or by the address of a pull
request. `github.com` and `gitlab.com` are known. Another server is only what the operator's permissions file says under
`codeForges`: the definition has its name, never its address, so no definition can send a token anywhere. A repository's
name has its host in front (`RepositoryName`), except on GitHub, so entries and journals from before mean the same.
Both hosts share the requests (`ForgeApi`), the paging (`ForgeReader`), the choice among pull requests (`FoundPulls`) and
the words (`ForgeTerms`). `ForgeApi` sends the token to the configured address and follows no redirect with it.

**GitLab** differs in this:

- *The CI configuration* is not one directory. `GitLabIncludes` starts from the project's first file and follows what it
  includes from the same project. It reads commits that are on the target branch already: a file that only the agent's
  commits include needs a change in one of those, which counts itself. If a file isn't plain, all YAML files count.
- *Checks* (`GitLabPipeline`) are the jobs of `head_pipeline`, if its commit is the last one or, for merged results, has that as a
  parent. GitLab requires a whole pipeline and no names, so what only the pipeline says is a check of its own: that its
  configuration can't be read, that one which it started failed, or that more is to come.
- *Much comes late.* Pipelines start on many events, so another unfinished one of the same commit is waited for, and green takes two
  looks in a row; what the first one saw is in `SeenAnswers` and dies with the watch. Jobs behind a manual one count as passed,
  since nobody may ever start it. What GitLab wants besides (`detailed_merge_status`, `GitLabHold`) becomes `PullLook holds`: a reason to
  wait, never to send the work back. `PullVisit` knows no more than that text, so a verdict that arrives in another way could give it too.
- *Discussions* (`GitLabTalk`) are resolved with one call and answered with another. A review has neither a text nor a time in the
  API, so the reviewer's last comment that stands alone is taken for it, and a newer one makes the review new.
- *Who may write* is a member with the access level 30 or more. Notes don't say whether their author is a bot, so each is
  looked up; the login of a bot gets GitHub's `[bot]`, which no name on GitLab can have.
- *Quick actions*: an agent's line that begins with `/` would be a command, so it gets a backslash.
- *A job is run again* only if it never had a runner, or its runner failed before the script began, and only if it is the
  first of its name in the pipeline.

What stays: a pushed branch can run code in the repository's CI, and what runs outside a
sandbox, such as setup commands, MCP servers and an agent's tests, can answer the question, and read the token in the environment of the
service, or of git while that talks to GitHub.

### Writing to the task's issue

The service writes to the issue tracker, not an agent, for the same reason as with the push. A worker with `harness.type:
factory-tracker` stands for the service. What a stage of it writes, `x-willow: issue` says: `proposal: <stage>` with
`duplicate: <gate>`, or `plan: <stage>`. The walk makes an `IssueOrder` from that, a `TrackerJob` carries it out in a process
of its own, and the tracker is behind the protocol `IssueTracker`. `Linear` is the only one. `textOf:without:token:` reads the
title, the description and the comments (`IssueText`), without the comment that the service wrote itself.

**The form of a proposal.** The last message of the stage has exactly one block, and the service adds the form to the prompt:

````
```issue
{"issue": "ENG-7", "seenStatus": "Backlog", "status": "In Progress",
 "seenLabels": ["old"], "addLabels": ["bug"], "removeLabels": [],
 "priority": "High", "duplicateOf": null}
```
````

`IssueProposal` reads it. Any other key is refused, and so is an issue that the text of
the task doesn't name. That text is a person's, so nothing that an agent reads can turn the service to an issue that no person has
named. Which of the named ones the task is about, only the agent can tell: "Follow-up to ENG-5" names one and is about
none, and then the proposal is `{"issue": null}` and nothing is written. The plan's comment goes to the issue of the proposal too; a task
without a proposal gets none. A
wrong proposal goes back to the same session with the reason, before the checks and gates. That is another turn of the
stage and needs no event of its own; the third wrong one in a row holds the task. Whether Linear has the status and the labels is only
known later, and then it is said and hinders nothing else.

**What can be written:** status, labels, a relation "duplicate", one comment for each task, and if the operator allows it a priority and
an assignee. **What never:** title, description, a new
issue or label, or any other issue, apart from the relation, which Linear also shows at the original. The protocol has no
operation for them. The service sets only a status of an open kind, and changes nothing at all on a closed issue. A
duplicate needs a clear yes at the gate, in the same visit of the stage; the question names both issues as the service has read them, not as an agent tells it.

**What a person changes meanwhile** stays. The proposal says which status and labels the agent has seen. The job reads the issue
right before it writes. If the status is neither the one seen nor the one wanted, it is left; if the labels aren't those seen, and
not as wanted already, all labels are left. Linear's tools for agents show a label of a group as `Issue Type › Feature` and its API
as `Feature`, so only the last part of a label counts. The outputs say so. What an agent says it has seen can be wrong; then too little is written
and never too much. Linear has no change under a condition, so a person's change in the moment between reading and writing is overwritten.

**Priority and assignee.** Both are off until the permissions file has `setPriority: true` or `assignee: <person>`. Both are only
written to an issue that has none, so nothing that a person set is changed. The priority is a name in the proposal, and the tracker says
which names there are (`priorities`; empty for one without that field). The assignee never comes from an agent: `assignee` is no key of a proposal,
which is refused with it. The service looks the person up right before it writes, and one that isn't there or isn't clear hinders nothing else. The setting
is one name now and can become a list of rules under the same key.

**The check `issue`.** `x-willow: exitChecks: [{issue: {labels, priority, assignee}}]` is a check without a command, a repository or a
workspace. The walk hands an `IssueOrder` with the proposal of the turn that just ended to the task, and an `IssueCheckJob` reads the issue and works out with
`IssueChange` what it would be after the write. It writes nothing and asks no model. `IssueGaps` divides what is missing in two: what another proposal could
mend is a failed check, which goes back to the session of the agent; if there is only what a person or the permissions can mend, the check is
`notRun` and holds the task at once. Three failures in a row hold it as with a command. A tracker that can't be reached is asked again as before a
stage; then the task is held. No issue, an issue of another team and a proposed duplicate pass, with the reason in `why`. The result is a `CheckEnded` with `issue` as
`run` and an empty `directory`. After a restart a check that has no result starts again.

**The check `commits`.** It is made by the service like `issue`, in a `CommitsCheckJob`. The commits are read from a clone of the service's own, as for a
push: those that neither the default branch nor the task's branch at the remote has, without merges and without changes that the default branch has under another
id. A `TitleRule` has the rules of the definition and the names that count as the task's issue: what a proposal names, else each that the text of the task
has, of the operator's team if there is one. The walk makes it anew each time, and it goes into the prompt of a stage that has the check, is inside of one that has it, or
gives commits. `PushStep` gets it too, so that the text of a new pull request begins with the first commit whose title is right. A definition with the check but no
stage that pushes is refused.

**Labels, priority and assignee mean the same for each tracker.** How a tracker keeps them is a setting of the operator, not of the
check: `labels` under the tracker's entry has a `LabelRule` for a name, which is a group, a prefix or a list. A tracker that
says that it has no priorities can keep them as labels, under the name `priority`. `PlainTracker` in the tests is such a one.

**What the tracker took.** `IssueChange` works out what to write, without writing. After a change the job reads the issue again, and only what
is there then counts as written; the rest is said with what the tracker has instead. If that reading fails, also after the waits below, the
outputs say that it isn't certain, and nothing is written twice. A job that dies between writing and reading starts over: it finds everything as
it should be and has nothing to write.

**The key.** `issues: linear: {token, team}` in the operator's permissions file names the variable and the one team. The
rules are those of the token for pushing: only the service gets it, a definition that names it as a secret is
refused, no agent's secret may have its value, and it is masked everywhere. If definition and permissions don't go together, the refusal
says which one is older and what to change. `willow check` asks Linear for the team and its statuses with the key. That only reads, so
whether the key may write shows with the first task.

**After a restart.** A job first reads the issue and then writes only what differs, so doing it again changes nothing. A comment
is no such thing by itself: written and not noted, it would be there twice. So the service computes its id, a UUID, from the id
of the task, and Linear takes the id of a new comment from the client. The job looks for that id first. If the
comment is there, it is compared and changed. If it is not there, though the journal has its address, a person deleted it, and it
stays away. If a person deletes it between the writing and the note, Linear refuses the second one with that id, or takes it.

**If Linear refuses or can't be reached.** A `#resource_error` (network, 5xx, too many requests, an answer that can't be read) is tried
again after 5, 30 and 120 seconds, a refusal isn't. Then the stage is completed all the same, with what is not written in its outputs:
`text` for the agents, `issue` for pages and command line. The task is never held for it, and nothing is tried later. A job that is killed is started again,
at most `FACTORY_MAX_ATTEMPTS` times.

**Untrusted text.** The plan is an agent's, perhaps after reading what strangers wrote. `PlanComment` puts a character
without width into mentions, addresses of profiles, Linear's own tags, HTML comments and pictures, masks the secrets that the
service knows, and cuts at 30,000 characters. Names of issues stay links, and Linear may show a mention of this issue at those. The address of the
comment gets into the text of a new pull request only if it is plainly one of `https`.

**Older tasks and journals.** The blueprint of a new task has `issueWrite` at its stages, which an older build ignores, so the
format of the journal stays. A task whose blueprint lacks it and whose worker is one of the service now completes the stage without writing, and says so.

**GitLab's work items** and merge requests can be read. What is written there comes below.

- *Which ones.* `NamedItems` looks once, when the task starts, at which work items its text names (`HostItem`), and `TaskCreated` keeps their
  whole names in `items` (format 32). A definition or permissions that change later don't change that. `IssueProposal namesIn:` leaves them out, so
  `acme/shelf-2#12` is not the Linear issue SHELF-2.
- *Which project.* Only an entry of the operator under `issues` lets the service read, with the token that it names (`ItemsSection`). The token goes to the address of
  that host only, and to no agent.
- *When.* Before each stage and each try of an agent, also for a stage without a result form. Before a stage that the service does itself nothing is read, and what was read last stays known. It is done by `IssueReader` in a process of its own.
- *Whose text.* GitLab lets anybody write in a public project. `GitLabItem` asks for the role of each author, leaves out comments of those below Developer and of bots that
  aren't listed, and warns if such a person wrote the title or the description, or changed them, which GitLab's own notes say. The warning stands outside the quoted text,
  where nobody else can write it.
- *Where a text ends.* What people wrote is indented, and the lines of the service aren't, such as who wrote a comment (`IssueText isIndented`). So a description can't hold a forged comment.
- *What GitLab notes.* Any note by somebody who may not write counts as a possible change of the text, unless it is one of `GitLabItem harmless`: with a ticked checkbox GitLab notes only that.
- *Pages.* GitLab takes out of a page what the token may not see, so the header `x-next-page` says whether there is more, not the size. A page of more than 10 MB is left out, and agents are told that comments are missing.
- *Confidential* ones and internal notes need `confidential: true`.
- *Merge requests* have a `!` in their name (`HostItem isPull`), and a task that names one has format 35. `GitLabPull` reads them; `GitLabWriters` has what both share. They are material only:
  the task's issue and the line in a new merge request are always a work item. `LocalRunner` fetches `refs/merge-requests/<n>/head` into a new clone, with git's own check of
  each object (`transfer.fsckObjects`), under a ref that is no branch, so that `UntouchedCode` doesn't take it for the remote's.

*What is written* are a work item for a task that has none, and an approved plan. That is no stage of the definition, so it needs no change there:

- *Decided once.* When a person starts a task, the dispatcher puts into `TaskCreated` what applies to it (`writes`, format 39; `ItemWrites`): the project, whether a person is
  asked first, and whether plans are saved. Before each write `ItemStep` looks at the permission again, so turning it off works for tasks that go on.
- *When.* `BlueprintWalk itemToWrite` comes before the way to the next stage. A work item is created once the first stage has led on to a stage that wasn't entered yet and behind which
  something comes. The plan is that of the stage at which a person said yes, or of the last stage in it. An agent can have read the answer as a yes (`isReadAsYes`).
- *The question* of `create: ask` is a `GateOpened` with `createsItem`, at the walk's place `#offering`. No agent reads the answer: only a yes or a no counts.
- *Once.* `ItemJob` ends in one `ItemWritten`, also if nothing was written, and the walk doesn't ask for the same again. Before it creates one, it reads what the token's user has created since
  a day before the task began, and looks for the task's mark, an HTML comment in the description. GitLab's search isn't used, as it can lag behind. After an answer that got lost it looks again before it tries again.
  With more than 500 to look through it creates none, and says so.
- *The field for a plan* is an experiment of GitLab (`GitLabPlan`), and only GraphQL has it. If the token's user may not change it, GitLab reports success and changes nothing. So the answer is asked for
  the plan as it is now, and that is compared.
- *Whose plan.* The last line of a saved plan is a mark with the task's own UUID and a hash of the text above it (`ItemPlan`). Only a text that still has both is replaced. Anything else in the field stays, and the plan
  goes into a comment. A comment is the task's own only if the token's user has written it, too. Between the look and the write somebody could still save another plan: GitLab has no write that checks for that.
  Two tries at the same moment could also still write two comments, as a comment can only be looked for before it is written.
- *Untrusted text* is made harmless as for Linear, and `ForgeTerms safe:` puts a `\` before a line that GitLab would run as a command. Paths of the machine are replaced as well.
- *Closing.* `PushOffer` writes `Closes group/project#58` instead of `Work item: …` if the task is about one work item alone and the entry doesn't say `close: false`.

What else a tracker has, compared with GitLab, isn't built:

- *Status*: open and closed only, in the free edition. `TrackedIssue open` would have the one status "open", so something like "In
  Progress" has to be a label, which the operator would have to name.
- *Labels*: by name, not by id; `scoped::labels` push each other out. An unknown name creates a label, so `labels:for:token:` has to look
  first, as it does.
- *Duplicate*: the quick action `/duplicate #5` in a note links and closes; the API for links has only `relates_to`, `blocks` and
  `is_blocked_by`.
- *Names*: `group/project#5` instead of `ENG-7`. `IssueProposal namesIn:` and `team` in the permissions would depend on the tracker.

What stays: nobody checks whether a proposal is sensible, only that it is allowed. And nothing was tried with a real key yet.

### What the service trusts in a workspace

Nothing, as an agent can write anything there. Today an agent has the rights of the service's
user anyway, so this matters in full only once workers run in
[containers](docs/containers.md#3-files).

| What the service does | How |
|---|---|
| Shows the changes (`WorkspaceDiff`) | With git settings, an index and a filter for Git LFS of its own. It goes into the clone once, asks the system where it is, and stays there. A clone, a `.git` or a store of objects that is a link is refused |
| Asks what is checked out and changed, for checks (`CloneView`) | With a git directory of its own, and copies of the clone's `HEAD`, refs and index. Of its settings only those count that are words or numbers, such as `core.fileMode`. Submodules are looked at in the same way, one by one |
| Copies commits for a push (`PushClone`) | Only ordinary files, up to a size, and git reads only the copy |
| Takes commits of others into the clone (`CloneForward`) | Only before a push, if they only add to its commit and all is committed. Git runs with a directory and settings of the service's own, the task's `WorkspaceLease` is held, and the branch moves last. A note in the push directory says that it has begun, so a later push puts the files back if the service was cut off |
| Merges the target branch into a pull request's branch (`BranchUpdate`) | The service makes the merge commit itself, from the two branches as the host has them, with `git merge-tree` (git 2.38 or newer), which writes no files. A conflict changes nothing. The agent's clone gets the commit through `CloneForward`. Before the push the service makes the same commit once more and compares the two, so nothing that an agent wrote meanwhile goes out with it |
| Leaves commits of others for the agent | It moves the finished file into the workspace, which replaces a link and doesn't follow it |
| Writes skills and plugins (`WorkspaceSkills`) | While it holds the `WorkspaceLease` and nothing works in the workspace. Its own folders are deleted first; a link above them is refused |
| Makes the directory for Codex's temporary files | Then too. A link or file in its place is deleted, since Codex may write there from its sandbox |
| Deletes a workspace (`TreeRemoval`) | With `rm`, which goes into each directory and stays there. So a directory that becomes a link meanwhile leads nowhere |

What stays open:

- **Programs that left the workspace.** "Nothing works there" means that no process has its directory
  there. One that went elsewhere isn't seen, and could change files while the service writes. Only a container ends them all.
- **The changes while an agent works.** Git looks at each file and then opens it. If a directory
  becomes a link in between, a file from outside can show up in the changes, for the person who
  asked for them. No agent gets them.
- **What the index says.** For a check, git believes the clone's index, as `git status` does. An agent
  can mark a changed file there as one not to look at, and then it isn't named.
- **Other filters than Git LFS.** The program of such a filter, like `git-crypt`, comes from the
  clone's settings, so it isn't started. A file with one counts as changed once it is written again, even
  with the same contents. A clone in git's newer format `reftable` can't be read, so for a check its commit is unknown.
- **Deleting on macOS.** A test with such a swap passes there too, but how its `rm` goes through directories was not
  examined. So there it rests on nothing running.

### Checks and setup commands in containers

Not for use yet: agents still run outside, so the permissions file refuses it. See
[containers](docs/containers.md) for the design and its steps.

What a worker starts goes through `Programs`. `LocalPrograms` starts it as the service's user;
`ContainerPrograms` starts each program in a new container, with Podman and without root:

- It sees the task's workspace and home directory at the paths that they have outside, and nothing else of
  the machine. The system is the image's, and read-only. It has no rights.
- Its only way to a network is nono, in a container beside it (`NonoLine`). `NonoHosts` has the list: the places of
  packages for reading, and what the operator adds. There is no password: nono listens for itself only, and the kernel brings it
  what its one worker sends, by that one's address. nono sees each request, and the kernel lets nono reach no other port than 443 and
  no private address. If any part of this can't be set up, the program doesn't start.
- If a check failed, its output names the hosts that were refused.
- The image is named by its id. Podman never loads one.
- Of a secret it has a placeholder (`KeyPlaceholder`). nono gets the key in a file that is deleted once it listens, and adds it to
  each request to the one host that the operator listed for it (`ContainerKeys`). A key that is `visible` is given as it is. Any other is
  refused, and so are two keys for one host, and a key in a URL of a setup command. `mask:` names a placeholder.
- A start outside the workspace is refused, or if the workspace or home is a link.
- Memory and processes are limited by the kernel. If it doesn't, nothing starts. Disk space is measured.
- A check that came to such a limit, or whose container didn't start, says nothing about the work. So it counts
  as one that didn't run.
- Each container has the task's label. `stop:` removes them until Podman lists none, also after a crash. Before a
  task's files are deleted, both ways are asked whether something still runs.

How a task gets there, once the settings are on:

- Before each start of a run or a check, `ContainerLook` asks Podman whether it works for this user, can limit, and has the
  worker's image and nono's, in the version that `NonoLine` knows. The worker's has to be made from what the permissions
  file says; `ImageRegistry` only tells `willow check` whether a published one has a newer `latest`. `ContainerLook` is an actor of its own, so the task doesn't wait. If
  something lacks, the task is held, looks again by itself, and nothing runs outside of a container instead.
- The id of the image is recorded as `ImagesChosen` before the first start, and the task keeps it to its end.
  `GET /api/service` answers those of all open tasks as `images`, so that `willow image build` deletes none of them.
- `WorkerBox` says what the containers have: a check gets the hosts of its worker; the setup commands, which run once for all
  workers that share the workspace, get those of all of them, and the image and limits of the worker that comes first.
- If a check or setup command would get a secret that no container may have, or not in this way, it isn't started, and the task is
  held. `RunNeeds` says why.
- What takes the workspace first ends all containers of the task, as they are in no list of processes. `ContainerSweep` does the
  same when a run is over, `CheckGuard` when a check was killed.
- `ContainerKeeper` ends all of this data directory before any task goes on, and when the service stops. If the service is
  killed, they go on until the next start, or until their own time is over.
- The commands under `needs` aren't run, as they would look at the machine and not at the image.

The settings are the part `containers` of the permissions file and `hosts` of its workers; `ContainersSection` reads
them into `ContainerSettings`. With that part, a definition whose runner names an image that the operator doesn't list,
another `arch`, or more memory or processors than there are, is refused; less counts. The file is refused
as a whole while it has that part, as agents still run outside. For those who build this, the
variable `FACTORY_UNFINISHED_CONTAINERS=yes` lets it in. That protects nobody.

The tests use a stand-in for `podman`. `ContainerPodmanTest` tries the same with the real one, if
`FACTORY_TEST_IMAGE` has the id of an image, and `ContainerKeysPodmanTest` where a key goes, with a stand-in for the internet. `just check-containers` builds what it needs and runs it, for which it takes
some minutes. `containers.yml` does that on GitHub for pull requests that touch this part, and once a week.

### Automations

`Automations` looks every 15 seconds at the definition and at the clock of the wall. Its work has two halves.

- **What is due** is all that a trigger knows. `ScheduleTrigger` computes it from the times of the definition, without any
  state. `LabelTrigger` names the labels that count. A trigger of another kind is a class beside them, entered in `TriggerProviders`.
- **Whether and how it starts** is the same for all: allowed by the operator, not off, no run open, once, remembered, shown.

**Once.** A run has an `AutomationKey`: the automation, what caused it and the time that was due. The key is written to
`automations.json` before the `Dispatcher` is asked, and it is in the `TaskCreated` of the task. If the service dies in between, it
asks again after the restart, and the dispatcher answers the task that has this key, open or over. If the file can't be read or
written, nothing starts: without it the service couldn't know what it has started.

**The dispatcher decides.** It gets the key, never a prompt. The prompt and the place where the task begins come from the definition,
and it looks at the operator's permissions itself. From then on it is a task like any other, so there is no second way to a run, a
push or a slot. A stage as the place to begin is recorded as the start of the blueprint that the task carries, so
neither the walk through it nor an earlier build needs to know of automations.

**Whose decision.** The definition can come from a repository that others write to, and an automation spends tokens with nobody
there. So the operator's file has to name it. The entry is a map, which also says whose label in Linear counts.
A changed prompt or schedule needs no new permission, but `status` shows that it was changed.

**Labels.** Willow knows one event of a tracker, `provider: linear` with `event: issue_labeled`, and one filter,
`labels: {in: [<name>, …]}`. The spec leaves these names to the runtime. Everything else is an error at load.

- *Asking.* Linear can't reach the service, so a process of its own (`LabelReader`) asks through the protocol `IssueTracker`, once a minute for all
  automations that may start something. One request lists the open issues of the team with one of the labels. A second reads the history of
  those that changed since, and only if there are any. `LabelWatch` keeps the answer in memory, and doubles the pause up to an hour if there is none,
  or waits as long as Linear wants.
- *Which label.* The last entry in the issue's history that added the label says when it was set and by whom; without one, the issue was created
  with it. The run's `AutomationKey` has the issue and that time. So after a restart, and also without `automations.json`, a label
  that was set anew is told from one that is still there. A time that was refused is remembered in the file, for the last 1000 issues.
- *Which first.* The time from which labels count is taken from the first answer after the automation may start, by the clock of
  Linear. `LabelChoice` then takes the oldest label after that, one at a time, while fewer tasks of the automation are open than the operator allows.
- *Whose.* Only a user's own act counts, not that of an application, an integration or nobody. The operator's `people` are compared with
  the id and the mail address; the journal and the pages get the name only. A key of a person is that person to Linear. So `TrackerJob` leaves
  labels alone that start an automation of the definition, or an agent could give its own factory work through the proposal for an issue.
- *What the task gets.* The dispatcher makes its text from the name of the issue and the definition, after it has looked at the form of the name, the
  team and the label itself. Titles and descriptions aren't in it.

### Tasks that wait for others

`willow start --after 12,13` starts a task that waits for tasks of the same factory. It
has an actor and a journal, but no run, no slot and no workspace, so that its clone has
their merged work. The list is in `TaskCreated` and names tasks that existed then, so there
are no cycles.

A dependency is **met** when the task is completed and its pull requests, the last of each
repository, are merged. If its blueprint never came to a stage that pushes, its end is
enough. It has **failed** when the task failed or was cancelled, a pull request was closed
without a merge, or the task came to such a stage and ended without a pull request: its work
isn't in the default branch, so a person has to say whether that matters. Then the waiting
task is held. A person retries it, which looks again and so finds a pull request that was
reopened; lets it go on without that dependency (**dropped**); or cancels it.

The waiting task is the only writer of what was found (`DependencyFound`), and nothing
follows from a finding before it is on disk. A dependency that is met or dropped is never
looked at again. The other task's journal isn't touched, since it is closed.

The `Dispatcher` finds out, as it knows who waits for what (`AwaitedTasks`, in memory only:
the tasks say it again after a restart or a crash). It reads the other task's journal, and
asks the host in a process of its own (`MergeJob`), one at a time, through `CodeForge` and
with the token of the operator's permissions file. It asks about each task's pull requests at
most once a minute for all that wait, about those of one task every 5 seconds at most, and
about none if nobody waits. No answer, a missing token or a missing entry is neither met nor failed: it is
the reason of the waiting task, and the next question comes later each time, up to 15
minutes.

### Imports from other repositories

`imports/<alias>.yaml` takes skills from a repository of somebody else (Open Factory Spec
§4.1). `ofs` reads and checks files only; this is what the factory adds.

**Only a full commit.** A tag or a branch can move, and then what agents are told changes
without an edit of the definition. So `ofs` refuses anything but 40 hexadecimal digits.

**Who fetches when.** A look at the definition never fetches: it takes what the cache has.
If something is missing, the definition is refused with "is being fetched" as the reason,
and the store starts one process for each missing repository. When that is done, the store
looks again. Meanwhile open tasks go on with the last good version, as with any definition
that is refused, and no call to the store waits. A fetch that fails is a reason in
`status`, and is tried again after 10 seconds, then less often, up to every 5 minutes.

**The cache** is `FACTORY_DATA/imports`, one directory for each repository and commit. A
fetch works in a directory next to them and renames it when all is there. So a crash leaves
nothing that looks finished, and the next start removes the rest. A manifest has the digest
of each file and is compared at every use; what doesn't match is fetched again. The service
never deletes a finished entry, so a definition that goes back to an earlier commit needs no
network. A person may delete all of it.

**How the files get to `ofs`.** `SkillImports neededBy:` names the repositories,
`SkillImports add:to:` takes their directories, and `FactoryResolver` checks the imported
skills like any other.

**Name clashes.** The nearest skill wins: a worker's own, then one of the factory's
`skills/`, then an imported one. Two imports with a skill of the same name are an error.

**Running tasks.** A run keeps the skills it started with. The next run takes those of the
definition at that time, as with all settings of a worker. After a restart the cache has
them, so it needs no network.

**What comes from outside is not trusted.**

- Nothing of the repository runs: no checkout, so no filters; no hooks, submodules or setup.
  git only downloads the objects and hands over their bytes, and the service writes the files.
- git computes the id of all it downloads. What came must be a commit with the pinned id.
- Links and submodules are never written; one in a skill that is taken is an error. A name
  that leads out of the directory or into `.git` has the repository refused.
- Limits: 100 MB to download, 50 MB and 10,000 files in all, 2 minutes for each step, 5 MB
  for each skill.
- The login is that of the user's git settings, as for the clones of tasks. It is in no file
  of the cache. Reasons are in words of the service, as git's own can show a login.
- An imported skill can't raise what an agent may do: the rules for `allowed-tools` and
  `hooks` are those for the factory's own skills.

### Agent plugins

A worker can get plugins for Claude Code, from a repository at a full commit. The Open
Factory Spec has none, so they are declared under Willow's extension key, `x-willow`; other
runtimes ignore that. `ofs` checks the declaration. A worker with another harness than Claude
Code is refused.

**Fetching** is that of the [imports](#imports-from-other-repositories), with the same cache.
Only plugins that a worker has are fetched. `WorkerPlugins` then puts what each worker gets
into the loaded definition, by the worker's permission level. So a run needs neither the cache
nor the network, and a plugin that is refused is a problem of the definition.

**The agent gets a copy** that the factory made (`PluginReader`), never the fetched
directory. The copy has what is known to be harmless. A component that a later version of
Claude Code invents is therefore left out until somebody has looked at it.

| In the plugin | In the copy |
|---|---|
| `skills/` | yes, or those that the definition lists; without `allowed-tools` below the level `all` |
| `agents/` | yes, with a fixed list of header fields |
| `scripts/` | yes: skills refer to it. Whether an agent may run one is up to its level |
| Hooks | only at the level `all`. Below it the plugin is refused, as a hook can approve what an agent wants to run |
| MCP servers | no; the definition should show under `mcpServers` which ones run |
| Commands, language servers, monitors, output styles, themes, workflows, programs in `bin`, settings, and any other field of the manifest | the plugin is refused |
| Anything else | no, and `status` says so |

Manifest and headers are written anew, so that Claude Code reads what was checked.

**An agent of a plugin can do no more than its worker.** Claude Code asks for its calls as
for those of the worker, and keeps the worker's denied tools from it. It ignores
`permissionMode`, `hooks` and `mcpServers` in the header of such an agent; the copy doesn't
have them.

**In the workspace** the copies are `.factory-skills/plugins/<name>`, written afresh at each
attempt, like the skills.

### Dashboard, JSON API and the command `willow`

The dashboard listens on 127.0.0.1. It opens on a home page (`HomeData`), which says what
needs a person, what is in progress and what has ended. In the inbox a person answers all that
waits for them. The other pages list the tasks and missions, show the stages of a task or
the waves of a mission with what has happened, runs, tokens and journals, and start a task.
The JSON API does the same, and starts and cancels missions. **There is no login on this
port:** every program and user on the machine can use it. Requests of other web pages are
refused, and those with a header that a proxy adds.

**Other devices** use a second port on 127.0.0.1, which is off by default. `tailscale serve`
ends HTTPS, passes requests on to it, and names the user of the device in
`Tailscale-User-Login`, after deleting what the client sent under that name. So the factory needs no
passwords or sessions.

- Every request there is refused unless it has exactly one such header, with a login on the
  operator's list. The web server reads and parses the request, and then this comes before anything else, so no `Host` or path gets around it.
- `Host` must be the public address, and all but GET and HEAD need its `Origin`. Each port
  has a form token of its own.
- `TailscaleLogin` alone decides who somebody is, so another login, such as OAuth, can replace it.
- Without an address and a login the port stays closed, and `status` says what is missing.
- It is only as good as the way to it. Programs on the machine can make up the header, and
  so could any device if `tailscale serve` forwarded plain TCP. The README says so.

What waits for a person is one list (`Inbox`, `GET /api/inbox`): gates, pushes, held tasks,
questions of missions, missions at a limit, tasks that failed, and what is wrong with the service (`ServiceTrouble`). It is computed from the journals and from
what the service says of open tasks, as are the progress through the stages and what each
stage said (`TaskStory`), so it costs no turn of an agent. `StageProgress` makes the bar of stages from that: those of the
blueprint itself, each with the ones in it. While a stage that holds others runs its own checks or waits at its own gate,
the task is at that stage and at none in it. A note never says as of now what
a stage said on an earlier visit (`StageNote`): after a way back it gives the reason, from the last `PullRequestChecked` or `CheckEnded`, the
`WentBack`, or else the `TransitionChosen`. The page shows two levels and names the innermost stage under way. The JSON
keeps its flat list of the stages that do work. A form names the question that its
page showed, by task and event. An answer to another one is refused, with what was typed.
The pages can also cancel and retry a task, and pause, resume and cancel a mission, by the same calls as
the JSON API and only by POST with the form token. Cancelling is confirmed on a page of its own. The
journal has no record of a hold, so a retry also names what the task was held for, and
the resume of a mission why it was paused.

What a held task needs (`HeldTurn`) is computed from the cause of the hold (`HoldCause`) and the last `CheckEnded`, on each
look. The cause is a value beside the sentence that a person reads, and nothing is decided by that sentence. Only a
task that was held when an earlier build was updated with `:sync` has none, so `EarlierHold` reads it from that build's words.
`MachineFault` recognises a fault of the machine by the words of the programs that report it, and by the exit
status. Only whole lines that look like theirs count, near the end of the output, as a project's own tests can print the
same words. Anything else is shown as it is, without a cause.

A task that failed is closed, and a closed journal takes no records. So that nobody has seen it yet is an
empty file next to its journal, `<id>.jsonl.unseen`. `Journal` writes it just before the record
that ends the task, so a crash between the two leaves a mark without a failure, which is ignored. A failure that
can't be marked is recorded all the same, with a warning. "Seen" and "Start it again" delete it, as does removing the task. Tasks of a mission get none, as the
mission asks. What is wrong with the service is computed on each look and stored nowhere.
The pages are made in the service and have no scripts. One with a field to type in
doesn't load itself again. What an agent or a person wrote is shown as text, never as
markup, and is a link only if all of it is an address with http or https.

**The tokens of a task** (`TaskSpend`) are a fold of its journal, by stage, with the turns that chose the way on, the foreman's checks
and the answers to questions in lines of their own. It is part of `TaskState`, so the journal's index, the pages and the missions
have the same numbers, and it is made anew where that is. Limits are about `TokenCount counted`: all but what was
read from a cache. That number stands first wherever a person reads tokens (`TokenBox` on the pages, `TokenText` on the command
line), with the limit if there is one, then its parts, and the cache reads as not counted. The exact numbers are on the page of the
journal and in the JSON. A turn that nobody reported on makes the count incomplete, which is said wherever it is shown.

What a harness itself says a turn cost is `costUsd` in its `usage`, and `SpentMoney` sums it up. Claude Code gives the total of its process,
so a new one counts anew. There is no list of prices, and nothing is decided by it.

**The budget of a task** (`TokenBudget`) is what a person said for it, in `TaskCreated` or the last `TokensAllowed`, or else
the setting or `tokens` under `x-willow` in `factory.yaml`, whichever is lower, as they are now. The task compares it with its spend before each turn of an agent and each check of the foreman
(`Task hasTokensLeft`), and holds itself if nothing is left. So the hold follows from the journal, also after a
restart. More tokens are recorded before the hold is lifted, as with `WentBack`, and nothing else is allowed with
them.

A turn that uses 25 % of the limit more than that is ended (`Task isFarOver:`). What it uses comes with the agent's activity (`TurnUsage`), if
the harness reports each call of its model: Claude Code by the id of the message, without most of the output, Codex as
a running total. The run is cancelled, and `TurnCut` records what the turn used at least. That is no completed turn, so the
same prompt is sent again in the same session once there are more tokens.

**The budget of the factory** (`FactoryBudget`) is about two rolling windows of full hours. `TaskSpend` has the tokens
of its task by the hour (`SpentHours`), so the sum over the journal's index is all that the windows need: no file is
read for it, and it is right after a restart. Only for a state that an earlier build made, the file is read once:
after an update the first question for the budget reads the files of all tasks of the last seven days, one after the
other, and the journal answers nobody else meanwhile. What removed tasks have used is in `budget.json` beside their
files, written before a task's own is deleted. An entry whose task is still there doesn't count. The same file has
what people gave the factory besides the settings (`BudgetRaise`). It keeps nothing for longer than a week. If it
can't be read, the numbers say "at least" and nobody writes over it.

Each task asks for it where it asks for its own budget, before a turn or a check of the foreman, and waits until
`FactoryBudget moreFrom` if it is used up. So there is one place for people, triggers and missions. `Dispatcher
allow:by:` records a raise and then has all tasks look again. A question is answered with why no agent gets it now.

What the page says about why the work came back (`TaskRounds`) is a fold of its own, from the same
events as the notes of the stages.

**The configuration** (`/config`, `GET /api/config`) is read only: it shows the definition, what the
operator allows, and the settings. It is made of what the `FactoryStore` (`DefinitionReport`) and the
`FactorySettings` hold already, so opening it reads no files of the definition, fetches nothing and starts no program. The
store keeps the last good version and also the one that was refused, which is shown if there is
no good one. Everything passes `Redaction` before it becomes a page or JSON, and what it hides leaves a
fixed mark that doesn't tell its length. A part of an address, a command or an argument is hidden unless it is known to be
harmless. In free text that can't be done: values that the definition gives as secrets
and those of the environment are hidden there, and what has the form of a key.

**What the machine lacks** (`MachineCheck`, `POST /api/check`, `willow check`) is found out only when
somebody asks, since programs have to run for it. It takes the variables and programs of `MissingNeeds`,
and asks the agents' programs whether somebody is signed in (`SignInQuestion`), the code host whether a token may
push (`CodeForge whyNoPushTo:token:`), and the commands under `x-willow: needs` of the workers (`MachineNeeds`).
Each of these is asked in a process of its own (`MachineLook`) with a time limit, so one that hangs costs no more than itself.

- A build that doesn't know the key `x-willow` ignores it and all checks under it. So the list has the key that the definition
  uses, and how many entry and exit checks were found (`ExtensionUse`); the `FactoryStore` logs the same when it takes a
  definition. After a `:sync` to a build that has this, it reads the files again, as an earlier one may have ignored something.
- A command runs only if the operator's permissions let the worker run it, as for an exit check. A missing
  entry is a line of the list and doesn't refuse the definition: a look at the machine must not stop work.
- The host is asked as `git push` begins, and GitHub not by the `permissions` of its API: for a fine-grained token those
  are the ones of its owner. GitLab is asked for the token's scopes as well.
- What an agent's program answers can name a person, so only yes, no or unknown leaves `SignInQuestion`. What a command
  prints is masked by its runner, and the whole answer passes `Redaction`.
- No task waits for a command under `needs`. Only variables and programs hold one (`RunNeeds`).

**What goes on right now** (`AgentActivity`, `CheckActivity`) is in the status of an open task, and so in
the JSON API, on the task's page (`LiveBox`), in `willow status` and `willow watch`. It is neither in the journal nor on the disk.

- *Where it comes from.* The event sink of an attempt reads the harness's events (`StepReader`) and passes on
  notes: a tool began or ended, or the agent said something. The attempt keeps the last ones, 8 steps and one text.
  For a check, `LocalRunner` reads the end of the output file while it waits, 16 KB at most.
- *The to-do list* is what the agent reports: Codex's `turn/plan/updated`, and Claude Code's `TaskCreate` and
  `TaskUpdate`, or `TodoWrite`. Of an answer of a tool only the number of a new entry is read. If a secret could be
  split over two entries, the list is not shown. Newer models of Claude Code have these tools only if a variable is set.
  With `x-willow: toDoList: true` in the worker, its agents get that, and the prompt of a stage's work asks for the list
  (`ToDoList`). The turns that choose the way on don't ask.
- *What is left out.* A step has the tool and one field of its input, which `StepReader` names for each
  tool it knows; for any other only the tool. No unknown input is ever passed on. Of the result of a tool
  only a number of lines is, with two exceptions: what a command printed, and the lines of a change, which only the agent's log gets.
- *The log* (`LiveLog`) is only on the page of a task. It has what the steps, the output of commands and that of checks were, in their order.
  **This is more than was promised before,** when no result of a tool was ever shown. Now the output of a command
  (`Bash`, Codex's `commandExecution`) can be seen by everybody who may open the page, a login for a phone included.
  Declared secrets and what is shaped like a key are masked in it. It is kept in the memory of the task's actor only, not in
  the journal, and is not in the JSON API. What is kept on the disk is the agent's log, see below. The limits are 500 entries and 256 kB for a task, and of one output
  the last 200 lines or 8 kB. The oldest 100 entries go at once, so that a page mostly only gets more.
- *Masking* happens in the attempt and in the runner, before anything is told, and before anything is cut. Output counts
  only up to its last complete line, less a line that a declared secret of several lines may go on after. If a secret
  could be split over two texts of an agent, the second is withheld. What an agent says and an entry of its list are
  withheld as well if they begin or end with 4 or more characters of a secret's end or start, or are a part of one,
  since the rest may come later.
- *Parts of secrets in an output* (`SecretParts`). A program, a limit or the harness can cut a secret in two, and masking finds only whole
  ones. So a line is left out, with a note in its place, if it has 8 characters in a row of a secret (12 if they are only small letters), or if it begins or ends
  with 6 of a secret's end or start. Four are enough in the first and last 3 lines and beside a mark such as `[12 lines truncated]`, where text is
  likely missing; of small letters it takes two more. In a JSON text what has a harmless name such as `type` or `host` doesn't count, and
  in an address the host and plain words (`SecretValues`), as they stand in many an output; what is secret in one, such as its password, is found whole from 6 characters on, or 9 small letters, as only
  the whole value is masked. What only looks like such a text counts as a whole. Not found are shorter
  parts, a part turned into another form such as Base64, a plain word in the path of a declared address, and a secret that nobody declared and that has no known shape.
- *What it costs.* An attempt tells its task at most twice a second and a check once, each time all there is, so nothing
  piles up. An attempt whose mailbox is long gets no notes, only up to ten times the word that some are missing. They are plain messages, which an
  actor of an earlier build ignores; a cast it doesn't know would end it. Nothing waits for a reader. A log of 500 entries takes about 5 ms to
  draw; a new entry is then about 1.5 kB for the browser with all that changes beside it, and 5 kB when the oldest go. Masking an output takes at most about 0.1 s with the usual few secrets; with dozens of whole key files an attempt or a check needs some seconds once to get ready, and an attempt some seconds for an output full of short lines and marks. The agent goes on meanwhile.

**The agent's log** (`SessionLog`). Each run of a stage has a file `<FACTORY_DATA>/sessions/<task>/<name>.jsonl`, where the name
is made from the id of the run. The service writes it itself and reads none of the files that the agent programs keep. It is no journal: nothing
is decided by it, and a task goes on the same without it.

- *What is in it.* A `SessionEntry` in each line: a prompt, what the agent said, a step, its result (output or change), a call that was not allowed,
  the end of a turn, why an attempt failed or that the service stopped it, or that something is missing. A result has the key of its step. A
  second attempt of the same run goes on in the same file, with the prompt again. An entry of a kind that a build doesn't know is left out.
- *Protection.* The directories have the rights 0700 and the files 0600. No link is followed, neither to write nor to read nor to delete, and a directory that was deleted isn't made again by a writer that is still at it. An agent outside of a container
  runs as the same user and can read and change the files, as with all in the data directory; so what is read from there is
  text to show and never an instruction or a fact. `TaskFiles` has the directory of the task among its paths, so it is removed with the task and counts in the size that a removal shows.
- *Masking* is that of the log on the page, by the same code (`AgentMask`, `ShownOutput`, `SecretParts`), and happens in the attempt before the writer gets
  anything. A change is masked without the signs in front of its lines, as a secret of several lines is found only then; if one is found, the change is left out.
  What is not found is the same too: parts of fewer than 8 characters in the middle of an output (12 small letters), a part or a whole in another form such as Base64, a plain word in the path
  of a declared address, and a secret that nobody declared and that has no known shape. That weighs more here, as it stays on the disk until the task is removed.
- *Writing* (`SessionWriter`) is done by a process of its own, one for each attempt, which ends once the attempt has ended and all is written. The attempt only sends to it and never waits.
  If 500 messages are waiting, it sends no more until there are fewer. What could not be written is lost, and the next entry that can be written comes after one that says so, or that one comes when the attempt ends; if the disk is still full then, nothing says it. The files aren't synced, so if the
  machine stops the last entries can be missing. A line that was cut off then is left out.
- *Limits.* 10 MB for a run and 50 MB for a task. The last entry then says that the log ends. An output is cut to its last 32 kB and 2000 lines, a line to 4000 characters, a prompt and a
  change to their first 32 kB and 2000 lines; the entry says that. A message of more than 32 kB is not kept, only that there was one.
- *The page* (`SessionPage`, `/tasks/<task>/sessions/<name>`) has the same readers as the full log. All text goes through `Html` or `Markdown`, which makes
  the only tags there are; code and links are taken out of a text before anything else is looked for, so no tag can cross another. Links go to http and https only,
  without a referrer, and a picture is only a link. `SessionItems` puts a step and its results together and gives each item a number that stays. A part has at most
  200 items or about 400 kB. With 5,000 entries (2.5 MB) the page takes about 0.3 s.
  A table with more than 5,000 cells is shown as it was written, since a few kB of text can ask for millions of cells.
  A run can do several stages and be resumed after other runs, so `SessionLinks` goes by the stage and time of each turn, not by where the run began. `SessionLivePage` reads only the bytes that are new, once a second, and holds the log in memory while the
  page is open. The JSON API gives the entries as they are in the file.

`ServiceEntry` keeps a file for each running service in `~/.factory/services`, which
only the service's user can read. It has the port, the data directory and an id
that `GET /api/service` answers too.

`willow` is a program of its own (`cli/`, an escript), also installed under its older name `factory`. It finds the service by that
file and speaks HTTP to it: start, status, watch, diff, answer, tell, cancel, retry, open.
It needs Erlang, but neither Beamtalk nor this project's folder. At a terminal it
asks before it answers at a gate or cancels, but never in a script. The service's
own commands (`beamtalk run --connect Main main: -- ...`) also work with the
dashboard off.

**Missions** (`docs/missions.md`) are plans of many tasks. `willow mission start` sends the file to
the service, whose `Missions` carries it out; `willow mission import` writes a plan from an epic in
Linear and needs no service. A mission has a journal file of its own in `<data>/missions`, and what
comes next is computed from its events (`MissionState`). Its tasks are ordinary ones. `TaskCreated`
holds the mission's id, the task's name and the number of the try; the `Dispatcher` looks for that
key before it starts one, so that a start which is asked for again after a crash finds the task that
is there. Whether a pull request is merged is found out as for tasks that wait for others. A wave or
task with `ask: true` starts only after a person has approved it (`MissionApproval`).

### Looking back: `willow review`

`GET /api/review` folds the journals of finished tasks anew for each request, in the process of the request, and keeps nothing. A
`TaskReview` is what one task teaches, a `Review` what several have in common; both are values. `cli/` makes the text of
the JSON (`ReviewText`).

- **Way back.** A failed check, a result that the service or the foreman refused, a red pull request, `WentBack`, or a transition to an
  earlier stage. A transition that follows one of the first only says where that led. If a person answered just before it, it is theirs.
  All tokens until the next way back count for it, as `TaskRounds` has it for the page of a task.
- **Time.** A record is written when something is over, so the time before it belongs to that: a turn and a look of the foreman to the agents, `CheckEnded` to the
  checks for as long as the command ran, `PullRequestChecked` to the pull request, and all while a question is open to the person. The rest is starting agents, waiting for a
  free slot or for the turn of a check, pushing, and a service that didn't run. `StageTimes` has the same for each stage of a task (`SpentTime` decides for both), and the page counts up to now.
- **Refused calls** stand together if agent, stage and shape are the same: the program and its command, the folder, or the host. `RefusalReason` goes by the rules of
  `HarnessPermission`. In a line of several commands nobody knows which one was refused, so it names no entry for it.
- **Records.** Each point has the numbers of its events in the journals (`ReviewRecords`), so that a program can read them there.
  `until` is taken before the look, so asking `from` it misses no task, but one that ended in between can come twice. `Review version` goes up when a name goes or changes its meaning.
- **Common** is only what at least two tasks have, the ways back with the most tokens first.

It takes about 7 ms for a task of 150 kB, so 2 seconds for 300 of them. More than 500 are left out, the oldest first.

**For an agent that proposes a change.** A worker with `harness.type: factory-review` stands for the service, as with `factory-push`. Its stage
looks back at the finished tasks and has to have a `result` with two verdicts: `found`, and `quiet`, from which no agent has to start. An
automation can begin there with `stage:`, and nothing else in the blueprint has to lead there. See [docs/review.md](docs/review.md).

- **What it takes.** The tasks that ended since the last look, and at least the last ten. Fewer than 5 new ones are too few. Tasks of automations are left out, but for those that a
  label started: these are about an issue. Of more than 500 new ones the oldest are left out, and no later look takes them in. The last look is that of the last completed task of the same automation, whose outputs have `looked: {until, tasks}`; nothing else keeps it.
- **What it hands over.** The points that at least 3 tasks have in common (`ReviewPoint`), the ways back with the most tokens first, each with a name such as `back/check/just ci` and up
  to 4 entries of the full logs behind it. That is the text of the stage, up to 32,000 characters. The next agent gets it if its stage declares `inputs`, and the foreman with the work that goes by it. It isn't a file in the
  workspace: that is made anew when the first agent starts, and an agent could change it.
- **What others wrote.** Each line of an entry begins with `| `. Keys and what the service knows as a secret are masked before anything is cut, and control characters are replaced.
- **What was proposed before** stands in the pull requests and nowhere else: `CodeForge proposalsIn:token:` finds those with a line `Willow-Proposal: <name of the point>` whose branch `factory/…` is in the
  repository itself, among the newest 5000. The worker names that repository in `requiredRepos`, and the token is that of its entry under `push`. `ProposalMemory` leaves out a point with an open or a closed one. After a merge it
  is out until 5 tasks have ended that began with a definition which no task had before, and then only those tasks count. With 2 open ones the stage is `quiet`. Of a closed one the next agent gets the comments of people who may
  write to the repository; if the token may not read these, only that it was closed, and the result of the stage says so with what the token needs. This is there for github.com only.
- **At most 500 tasks** are looked at, the last ones. `looked.until` counts for all, so the older ones are never looked at. The result says how many (`looked.beyond`).
- **Whether it helped.** `looked` also has the merged ones (`merged: [{point, url, title, at}]`). `GET /api/review` without `tasks` takes them from the last look of any automation and counts for each how often its point came up before and
  since (`ProposalEffect`, `changed` in the answer). It gives no verdict: `enough` is false with fewer than 5 tasks on a side, and `others` says how many further versions of the definition fall into that time.
- `LookJob` does it in a process of its own and only reads, so after a crash it is done again. If it fails, the task waits and tries again, and is held at last. It never goes on without having looked.

### Blueprint execution

The runtime drives the graph. The agent supplies judgment only.

The graph is fixed when the task starts: `TaskCreated` holds it, and a later
change of the definition counts for new tasks only. `BlueprintWalk` computes the
next step from the journal's events alone and knows nothing of processes, so
something else could drive it later.

1. On entering a leaf stage, the task sends the stage prompt as a turn. If the
   stage is inline, it goes to the session of the scope's worker. If the stage
   names a different worker, it goes to a new session of that worker, which gets
   the task's text, why the work came to it and its own last output if it did the
   stage before. The outputs of other stages, and what people answered at earlier
   gates, it gets only if the stage declares `inputs`.
2. The agent's last message is the stage's output. The task records it, up to
   32 KiB.
3. Then come the stage's gates in their order, then its edges. If there is nothing
   to judge, nobody is asked: a gate without `when` opens, and a single edge is
   taken. Otherwise the task sends the scope's worker a short routing turn: the
   candidate gates and edges with their conditions, and a request for a JSON
   object with a choice from that list and a reason.
4. The task validates the choice against the list. Any other answer is refused and
   asked for again. After 3 refusals in a row the task is held.
5. An open gate journals `GateOpened`, and the task waits for `GateAnswered`, for as
   long as it takes, without an agent or a run slot. Nobody is notified: the
   question shows in `status`, in `willow watch` and on the dashboard. The answer
   is free text, recorded word for word with who gave it and through what. It has to
   name the question it answers, so one to an older question is refused. The
   routing turn then gets it, so an agent reads it and picks the way on. With a
   single edge there is nothing to pick. The next stage gets the answer in any case.
   After that it is there wherever the outputs of its stage are: for the routing turns,
   inline stages and stages with `inputs` of the same scope and of those inside it.
   All answers are kept, also those of earlier visits, oldest first, and the prompt
   says that a later one counts more, and which were about a result that was replaced
   since. The spec doesn't say how far an answer goes. It
   lets the scope's worker pass on `inputs` from its context, and that has the answers.
6. A nested scope is the same procedure run by the nested scope's worker.
   Reaching `end` returns to the parent. If the stage declares `outputs`, that
   worker sums them up in one more turn; else the output of the last stage counts.
   The parent then evaluates the wrapper's gates and `to`.

**Results.** (`docs/stage-contract.md`; `ResultRules` has what a definition with it needs.) If the
stages have `x-willow: result`, steps 2 to 5 are different. An agent's last message ends with a JSON object in a fenced block, with a
`verdict` of its stage's list (`ResultForm`). The prompt says so at its very end, and that a block ```` ```issue ```` comes before it. An answer that
can't be read goes back to the agent in its session with all that is wrong, and after three in a row the task is held. The object is
read from the whole message, before that is cut for the journal: the journal has the object as it is, and of a text before it that is longer than 32 KiB
the start and the end (`MessageText cutBeforeObject:to:`). A message of more than 256 KiB, or an object of more than 32 KiB, goes back to the
agent, which is told why. `StageCompleted` has the text without the object, what
only the object had in words, and the `verdict`. That opens a gate or leads to a stage, and no agent is asked. Behind a gate the
scope's worker says which verdict holds now, of those that lead to no gate. A stage with stages takes over the verdict of its last one. One of
the service without `result` passes on the one before it, and the one that pushes has `pushed`, `declined` or `refused`: a
person's plain "no" is `declined`, and other words the scope's worker reads. With `stuck` the task is held and shows what a person has to do;
after a retry the agent goes on in its session.

**What a result has to pass** (`ResultReview`). Before a result counts, these come in this order, each only once the one before has passed:

1. *The service's own look, and then the foreman's* (`CheckClaim`). Each leaves a `ResultChecked`. If the service finds something wrong, the agent
   goes on with that in its session, and the third time in a row the task is held. If the foreman says `back`, the same happens twice in a row;
   its third objection, or `owner`, is a question to a person: `GateOpened` with the gate `result` and `result: true`, which shows both views. They
   answer "As the worker says" (it counts as passed), "As the foreman says" (it goes back) or in their own words, which the agent gets; after the last two
   the foreman has two more tries. Something short that could mean either is refused. If the verdict leads to a gate anyway,
   nobody is asked twice: the foreman's view is in that question. An answer of the foreman that can't be used is no yes: it is asked
   again, and after three the task is held.
2. *A reviewer's findings* (`gives: findings`) the foreman never sends back. Any objection is a question, and "As the foreman says" drops the
   findings that it doubts and adds those it misses; the verdict follows from what is left.
3. *The checks of the verdict:* commands as in "Exit checks", then the pull request. If one ran on another commit than was looked at, all
   begins again. If the pull request is merged meanwhile, `whenMerged` says where that leads.

*The issue* (`ReadIssues`, `IssueReader`) comes before each attempt at a stage with a result, if the definition has a worker with
`factory-tracker`. The names are those in the text of the task, five at most, and once the issue is settled only that one. The text goes into the prompt as a
quote. `IssuesRead` keeps it, and only its checksum if the task has had the same text before. An issue that can't be read is said in the
prompt; if the tracker can't be reached, the service tries again and then holds the task. The foreman gets the text as it is when it
checks, and is told if that isn't the one the worker had.

*The title of the issue* (`IssueNote`, `TaskTitle`) stands wherever people see the task, from `IssuesRead` or `IssueNoted`. A task whose
text only names an issue is called by that; one with words of its own keeps them, with the issue below. `TaskSummary` is the `task` of the
first stage that gives one, and until then the beginning of the description. Nothing waits for either, and no agent gets it.

*The look* (`ResultJob`, a process of its own) comes once the run of the agent has ended, and has the workspace to itself. First `ResultLook` holds
the result against what the service can see:

| `gives` | What has to be so |
|---|---|
| `task` | the commit in `doneBy` is in the default branch, or it is an open or merged pull request; the issue in `duplicateOf` is another one, and open |
| `plan` | the files in `change` are there, and those in `new` aren't |
| `commits` | there is a commit that the service would push, and nothing is left uncommitted |
| `findings` | the files that they name are there. Lines aren't compared |

It reads commits from a clone of its own, as for a push, and compares them with the merge base. The agent's clone can't be trusted with that, since the
agent can move any ref there. If the service couldn't look (no network, say), that is no fault of the agent: it tries again, and then holds the task.

*The foreman* (`ForemanRun`) is the blueprint's worker, but only its harness and model. It starts a new session in the workspace, with a system prompt of the
factory's, only reads (`AgentPermission readOffline`, so without the tools for the network), and has no secret but its login. A run has ten minutes. `ForemanPrompt`
shows it what the service saw, then the claim. Everything that others wrote is quoted. It is told which commands haven't run yet, and why the work came back
before. `ForemanAnswer` reads its answer, which has to name what it looked for. If the service dies meanwhile, the look is made again.

*Not twice about the same commits* (`AcceptedWork`). The walk keeps what the foreman accepted last in each stage that gives commits: the verdict, the commits, and the checksum of the
issue. The service looks at each result all the same. If it finds nothing wrong and those three are as they were, it records a `ResultChecked` by
`service` with `accept`, and the foreman isn't started. That holds for two rounds in a row. It is forgotten if the foreman refuses the stage's work, and whenever
a person gives an instruction, sends the task back or answers a question, other than with yes to a push.

*What can still get past it.* A cause, a doubt or a finding that sounds right and isn't. A text in the work that talks to the foreman: it is quoted, but a model
reads it. A file that the foreman opens itself comes from the workspace, where the agent could write; what the service shows it does not. The program of the
harness needs the network, and so does the foreman's; and the sandbox of Codex can read all files of the service's user. So the check lowers the number of
wrong results that go on, and it replaces neither the commands nor a person's look at the pull request.

If a person's answer at a gate has led to a verdict with checks, they run then. `stuck` holds the task only once the look has accepted it.
With the verdict `nothing` a stage with `gives: commits` must have no new commit; the foreman then asks whether the reason holds.

**Named answers.** A gate can have `x-willow: answers`, a list of short texts. The dashboard
has a button for each, which sends the text word for word. They limit nothing: a person
can still answer in other words, and the agent that chooses the way on reads either.

**Exit checks.** A stage can have `x-willow: exitChecks`, a list of commands. They run
after step 2, before the stage's gates and edges, and for a nested scope when it has
reached `end` and summed up its `outputs`. All have to exit 0. No agent is asked.

- *Who gets a failure.* A stage with a prompt goes back to its worker in the same session, with the
  command, the exit status and the end of the output quoted as data. A stage with stages starts
  again at its `start`, as nobody in it has a turn open and only its own graph says who
  does which work; every prompt in it holds the failure until the checks have passed. Its
  own worker may have only the right to route, so it isn't asked to mend anything. After
  each new try all checks run again from the first.
- *When it stops.* Each third failure in a row, of whichever check of the stage, holds the task. A
  retry runs the checks first, since a person may have mended the cause, and allows as many again. The
  worker that gets a failure can also say in a line `CANNOT MEND: ...` that the cause is out of its
  reach, which holds the task before the checks run again. A
  check that didn't run (not found, too slow, no such clone) holds it at once and doesn't count. A
  command that starts and then exits 127, such as a script that lacks a tool, did run and failed. One that was
  under way when the service died is run again.
- *Who allows it.* `CheckStep` asks the operator's permissions for the worker that drives the stage: an entry
  that covers the command, at `commands` or `read`, or `all`. `edit` allows none. It is asked at load, where
  the definition is refused, and again before each run.
- *How it runs.* `CheckJob` starts the program without a shell, in the clone, under the same lease as an
  agent's run, so never beside one. At most `FACTORY_MAX_CHECKS` run at once; a task that waits for that has no run
  slot. It has the environment of setup commands, which includes the `variables` of the permissions file, with the
  worker's own `secrets`; those of others and the push tokens are not in it but are masked in the output. Every process has a mark in
  its environment, by which all are found and ended, also those left by a service that was killed. macOS has no
  such list, so there only the process group is ended.
- *What it says about a commit.* The commit and whether `git status` was empty, untracked files included, are read
  before the command starts. So `PushJob` can say of each check whether it passed on just the commit it pushes. It
  tells this and doesn't refuse the push: commits of a later stage are not covered by the checks of this one, and
  whether that matters is up to the blueprint and to whoever answers the question.
- *Not twice on the same commit.* When a check passes with a clean clone, `CheckEnded` also has `basis` and `passedAt`.
  `basis` is the digest that `CheckBasis` makes of everything else that the check may look at: the command, the version of the definition, the refs and the
  settings of the clone, the variables, and the programs on the `PATH` or the image. It is made before and after the command, and
  is recorded only if both are the same and the command fetched nothing. The walk keeps the passes (`EarlierPasses`) until a
  person has a hand in the task. If the check is due again, `CheckJob` takes the workspace and looks at the clone as always. With the same commit,
  a clean clone and the same `basis` it records `CheckEnded` with `passed`, `ms` 0 and *passed on this commit before* in `why`, and
  the `passedAt` of the real run, after which a pass counts for 24 hours. If anything can't be told, the check runs.

**Entry checks.** `x-willow: entryChecks` is a list of the same form, run by the same `CheckJob` with the same
permissions once the stage was entered, before its first turn, or before the first of its own stages. The walk is at
`#entering` until they have all passed.

- *What they are for.* What they find can't be the work of an agent. So a failure holds the task at once, no
  agent is asked, and a retry runs all of them again.
- *Only on code that no worker has changed.* Before the first of them `CheckJob` prepares the workspace, as a run does, and
  `UntouchedCode` compares each clone with what `LocalRunner` noted in `.ready/<key>~start` once the setup commands were done.
  If a worker has changed it, or git can't say, `EntryChecksSkipped` is recorded and the work begins.
  Else the first `CheckStarted` is recorded. From there on no worker runs before they have
  passed, so nobody looks again, and neither what a check leaves behind nor what a person mends in between counts as a change.
- *Once.* When all have passed, or were left out, the stage is in the walk's `checkedIn` for good. It is computed from the events, so
  neither a restart, nor a new attempt, nor a way back runs them again. One that was sent back before
  they had passed looks at the code anew. A task keeps the blueprint that it was started with, so one from before
  has none.
- *What isn't seen.* A second change to a file that the setup commands had changed already. A merge that a person makes
  before the first look counts as a change, unless it only moves on to a commit of the remote.

**Waiting for the pull request.** The last exit check of a stage can be `pullRequest: green`. It comes
after the commands, for the pull requests that earlier stages of the task pushed to. If none did, the stage
says so and goes on.

- *Who waits.* The walk's decision `AwaitPull` gives up the run slot, and a `PullWatch`, one actor for each
  waiting task, asks the host. It asks at once, and then after a quarter of the time in which nothing has changed,
  between 1 and 15 minutes, or later if the host says so. It keeps the host's `ETag`s, so an unchanged answer costs
  nothing of GitHub's limit. It dies with its task and holds nothing that it couldn't find out again. The journal has
  only the beginning of the wait and what came of it. Why not Exdura is in `docs/waiting-for-pull-requests.md`.
- *What is green.* `PullVisit` looks at the last commit there is. A conflict with the target branch is red at
  once. Else it waits until every check has a result; a required check that nothing has begun has none. Which
  are required comes from the host. If none is, all count, and if there is none at all for 10 minutes, that is taken for
  a repository without checks. Then no failed check, no open review thread and no review that
  asks for changes may be left. Plain comments on the pull request don't count.
- *How it goes back.* The stage is completed with a text that says that the pull request is not green. If the check has
  `otherwise`, the walk goes to that stage, past the gates and without asking the scope's worker. If not, the
  scope's worker chooses among the stage's edges, with what was found before it. Until the next push every
  prompt of a stage's work has all of it. `ofs` sees to it that `otherwise` is one of the stage's own edges,
  or a result of one. Then the stage ends with that result (`otherwiseResult`), and in a part the ways of the stage around it say where the work goes on.
- *When it stops.* Each third time in a row without green holds the task; a retry looks again and allows two more.
  So does the time limit, `timeout` or 24 hours, counted from the event in the journal; a retry gives it anew.
  Merged by a person is as good as green. Closed holds the task.
- *The target branch has moved on.* With `updateBranch` in the definition the verdict is `#behind` if the host reports a conflict, or if it wants an
  up-to-date branch and all else is green. It ends the watch and is never in the journal. The task keeps a `PullUpdate`
  in memory: an `UpdateJob` merges (`BranchUpdate`), a `CheckJob` runs the command in the agent's clone, as the worker of the stage in `otherwise`, and
  another `UpdateJob` pushes. Only then `PullRequestUpdated` is written, and the walk waits on for that commit. The time limit stays, but a first check may
  take 10 minutes again. A failed command is a red verdict. If git finds a conflict or can't do it, the verdict is the one without `updateBranch`, until
  the host sees nothing to merge any more. Whatever is cut off is done again: the same two commits give the same merge. While a person is asked,
  or if each push asks, nothing is merged.
- *The host's own rules.* `host-approvals` and `host-rules` ask the host what it still wants before a merge (`CodeForge wantsOf:token:`, `HostWants`), and only then.
  What isn't known, such as a rule that a later GitHub or GitLab adds, counts as a rule that is missing. Only people can fulfil these, so none goes to an agent. Several entries
  in `exitChecks` are looked at in their order in one wait: one counts once those before it hold, and after each push it begins with the first again.
- *A draft at first.* With `draft: true` on the stage that pushes, the watch marks the pull request as ready (`CodeForge markReady:`) once `pipeline` and
  `no-conflict` hold and only later conditions are left. It is written down (`PullRequestReady`) and done once. A draft after that is a person's, and waits for them.
- *Merging.* A stage whose worker has the harness `factory-merge` merges with a `MergeTaskJob`, if the push entry of the operator's permissions has `merge`; else it
  waits for a person's merge. It takes a `MergeQuestion` with a literal yes: that of the approval right before it, or its own at the gate `merge`. The `MergeOrder`
  has the commit and the target branch of that question. `GitHubMerge` and `GitLabMerge` look first and then order, so a repeated order does nothing. The stage ends with
  `merge` in its outputs, `merged` or `not-merged`. With `withoutApproval` in the permissions and no approval in the blueprint between push and merge (`MergeTrust`), no yes
  is needed if `UnaskedMerge` finds everything right for that commit: it looks at the pull request with all conditions, at the review (`ReviewedCommits`, computed by the walk), at the
  files under `askFor` as the host has them, and at the main branch (`CodeForge mainNow:`). Else it asks, as it does if an expected review on the host isn't there. With `reviewCheck` in the permissions a required check of GitHub Actions can be that review (`CodeForge reviewCheck:at:of:into:token:`). Right before each order the job asks the task (`Task mayMerge:on:`), which says no if a
  person wants it to stop, and writes `MergeDecided` first if there was no yes. What could go wrong is in [docs/merging.md](docs/merging.md).
- *Whose words reach an agent.* Those of people who may write to the repository, which the host is asked for each
  author, and of bots in the operator's `bots`. All else neither reaches an agent nor blocks; the status counts it. What
  reaches one is quoted as data. No text from the host is read by the service as a command: limits, permissions
  and where is pushed come from the blueprint and the operator's file.
- *A thread is handed over once.* It is new again if somebody who counts adds to it. If it is still open after
  that, the service waits for a person. If the operator allows it, the service writes there what the agent says about the thread, and resolves
  one that the agent has dealt with, once a newer commit is there (`ThreadCare`). The agent itself can't write there. While only a person can go on, the status has a `PullTurn`:
  what is to be done, and the address of each thread. The task is `#waiting` all the same, as the watch sees it when that is
  done, but Home, the inbox and the phones count it among what needs a person.
- *What it writes.* Nothing, unless the push entry says `resolve` or `rerun`. The second runs a job again of which none
  of the repository's own steps began, once.
- *Commits of others that only add to the task's.* `CloneForward` moves the clone forward before the push, and the stage ends as pushed with the last of them. No check of the task has run on that
  commit, which its text says; the pull request's own checks have to. In doubt it changes nothing.
- *Commits of others.* The branch is never forced. If it has commits that the task doesn't, or is in
  conflict, `PushClone` packs what the agent's clone lacks into a bundle next to it, as an agent has no
  access to the host. The prompt has the two git commands. A push that is refused for that reason gives the same. If the
  task's commit is no longer in the branch, somebody has rewritten it, and the task is held. The commands in the prompt
  also move `origin/<default branch>` in the clone, so that whoever compares the work with it sees only the
  task's.
- *With what right.* The step of the stage that pushed is looked up anew in the current definition and permissions, and
  its token is used. At load, the check is refused on a stage of the service's own and in a blueprint that never pushes.

**A gate that a merge opens.** A gate can have `x-willow: whenMerged`, one of its stage's own edges.

- *Who looks.* The question is open as at any gate. If the task has pushed, the decision `AwaitGate` has its pull requests, and a
  `MergeWatch`, one actor for each such task, asks the host every `mergeCheckMs`, a minute. It asks as a task with `after`
  does (`PullAnswer`), so with the token of the `push` entry and only while there is one. It dies with its task.
- *Merged.* When all are, the task writes `GateAnswered` with `merged`, by "the service". The walk then takes the
  transition to `whenMerged`, past the gates that are left and without a routing turn. A wish to stop still holds it before
  the next stage or the end.
- *Closed.* `GateOpened` is written once more for the same gate, with `closed` and a reason, so an answer to the question
  before is refused: who gave it didn't know. As that is in the journal, a restart doesn't ask again. The watch goes on, and
  says it in the same way if the pull request is opened again.
- *Not green any more.* Every 15th time the `MergeWatch` also looks at conflicts, checks and comments, with the `PullVisit` of a stage that
  waits, but `mayWrite` is off: it resolves nothing and starts nothing again. If it was green and isn't, `GateOpened` is
  written once more with the reason and, in `pull`, all that was found, as in a `PullRequestChecked`. The walk keeps that
  (`PullWait noted`), and gives it to the agent if the answer sends the work back. It is no return by itself and doesn't count as one. The commits
  that the agent's clone lacks are put next to it at that time, once. Green again is said too, after a second look a minute later, as new
  checks may not have begun. "Not known yet" is no news. What was known last is in the journal (`PullWait isGreen`), from the check of a stage or
  from such a question, so a restart doesn't ask again. After a push nothing is known, and until a look finds it green, only
  the status says how it stands.
- *What it needs for that* the task looks up in the current definition and permissions. If that fails, as before the definition is read after a
  restart, the status says why, the question for the merge goes on, and the task tries again. After a `:sync` the task starts its watch anew, so that
  one from an earlier build gets it too.
- *In the inbox* the reason is the headline as long as the walk has what was found. `OpenedGate mend` is the answer behind *Have it fixed*: the
  service's own words, without the names of checks, as it counts as the words of the person who presses it. It is nil if no agent can mend it, or if
  no way leads from the gate to a stage and back (`StageGraph leadsBackFrom:behind:`). What the agent said before is then only below the question.
  `OpenedGate pulls` are the addresses that every question of the definition has a link to.
- *Who is first.* Only the task writes its journal. A person's answer that is on its way there wins over what the
  watch found, and once an answer is there the watch is stopped.
- *Older builds* ignore the field and the marks: for them it is a gate with an answer. So the format of the
  journal is the same.

After every 50 stages entered (`FACTORY_MAX_STAGES`), the task is held as a
possible loop. A retry allows as many again. What agents and people wrote is quoted
as data in later prompts. An agent can still be talked into a wrong choice, so
routing is no safeguard.

The spec says the enclosing scope's worker drives the scope. Here the worker
makes every decision and the runtime carries them out and keeps the record.
That is my reading of "drives"; the alternative is to give the worker tools to
move itself through the graph, over an MCP server hosted by the runtime. The
turn-based form needs no MCP hosting and leaves the position authoritative in
one place, so it is what is built. The tool form can be added later without
changing the journal.

### What `agents` provides

- Model and reasoning level per session.
- A system prompt per session (the worker's Markdown body).
- MCP server configuration per session.
- The environment of the subprocess: only what it is given.
- Permissions per session, for Claude Code and Codex.
- Token usage: for Claude Code with subagents, and for both with cached input apart.
- A registry from `harness.type` to a backend: `claude-code` and `codex`
  today. Any other type is rejected when the factory is loaded.

## Scope of the first version

| Area | First version | Today |
|---|---|---|
| Factory, workers, skills, inheritance | Full | Built |
| Blueprint: stages, transitions, gates, nested scopes | Full | Built |
| `mcpServers`, `secrets` | Yes | Built |
| Runners: local workspace with setup commands | Yes | Built. Docker image and machine shape are ignored; macOS and Windows runners rejected at load |
| Automations: `schedule` | Yes | [Built](#automations). Their own model, harness, runner, secrets, MCP servers and repositories are rejected at load |
| Automations: `linear` | Yes | [Built](#automations) for `issue_labeled` with the filter `labels: {in: […]}`; other events and filters are rejected at load |
| Automations: custom webhooks | Yes | Not built: a factory with one, also a disabled one, is rejected at load |
| `networkPolicy` | No | Any non-null policy rejected at load, since it cannot be enforced |
| `hooks` | No | Rejected at load, as the spec requires |
| Scorers | Second phase | Loaded and validated; not run |
| Benchmarks | Third phase | Loaded and validated; not run |
| Imports of skills from Git | Yes | [Built](#imports-from-other-repositories) |
| Imports of all else, and `extends` | Third phase | Rejected at load |
| Plugins for Claude Code | Yes, as an extension | [Built](#agent-plugins) |
| Warp-hosted components (`warp/…`) | Never | Rejected at load |

"Rejected at load" always names the file and field.

## Phases

1. **`ofs`.** *Built.* Loader, validator, resolver, and a command that checks a tree.
   Done when the spec's own doc examples and a set of deliberately broken
   trees give the expected verdicts.
2. **Single-worker runtime.** *Built.* Factory store, journal, local runner, run actor,
   manual task start, dashboard. Done when a foreman-only factory completes a
   task and survives a restart mid-run.
3. **Blueprint.** *Built.* Stages, routing turns, child runs, gates. Done when the
   spec's triage → spec → implement → handoff example runs end to end with a
   gate answered from the dashboard.
4. **Automations.** Cron and labels in Linear, by polling, are built. Webhooks. Gates also surface as Linear
   comments.
5. **Scorers**, then **benchmarks**.
6. **Docker runners**, and **Git imports** of more than skills, which are built.

Phases 1 to 3 are the bulk of the work. Phases 4 to 6 are each smaller but
carry more operational detail.

## Decided

By the owner, on the questions this document first left open (1 to 5 on 2026-12-21, 6 and 7
on 2026-12-23, 9 to 11, 13 and 14 on 2026-12-26):

1. **Where gates surface.** On the dashboard first, and with phase 4 also as a
   comment on the Linear issue, with the reply read back as the answer. Both give the
   same `GateAnswered` event.
2. **Warp's runtime schema.** Not a goal: only factories written to the open spec.
3. **Exdura after its rewrite.** The factory keeps its own journal. Moving tasks onto
   Exdura is considered again only once
   [BT-6645](https://linear.app/beamtalk/issue/BT-6645) has landed, and only if
   retries, timers or heartbeats become painful to maintain.
4. **The n8n factory.** Out of scope.
5. **YAML duplicate keys.** `ofs` detects them itself, since yamerl keeps the last one
   without a word.
6. **Pushing finished work.** The service does it, as a step of the blueprint that the
   operator has to allow, and it asks before each push unless the operator turns that off.
7. **A login for the dashboard and the JSON API.** Not until it has to be reached from
   another machine. That came on 2026-12-26: for a phone there is a second port behind
   `tailscale serve`, which takes the login that Tailscale passes on. The first port stays on
   127.0.0.1 without one. A login of the factory's own (OAuth) is left until the dashboard has to be
   reached without `tailscale serve`.
8. **Task numbers.** People call a task by a short number. The dispatcher gives each new
   one the next, per data directory, and writes it into `TaskCreated`; there is no
   counter besides the journal, apart from `last-number`: the greatest
   number of the tasks that were removed, written before their journal is deleted. A start that fails can leave a gap. Numbers end at 99999,
   since more digits would look like a part of an id.
9. **When a dependency is met.** When its pull request is merged, not when it is opened. So
   the service goes on asking the host after that task has ended, but only while a task
   waits for it.
10. **When a dependency fails.** The tasks that wait for it are held and the owner is asked.
    They are not cancelled.
11. **What a task can wait for.** Only other tasks of the same factory for now.
12. **Skills from other repositories.** Imports of skills are built before phase 4 (decided
    2026-12-26). The other kinds of components stay in phase 6.
13. **Exit and entry checks.** The service runs them, not an agent, and only what the operator's
    permissions file allows.
14. **Waiting for a green pull request.** With the factory's own journal, not with Exdura. It merges only if the operator's
    permissions file allows it, and only after a person's yes to that very commit, unless the file and the blueprint both do without. See [docs/merging.md](docs/merging.md).

Also a consideration of the owner's, with no work planned: the factory may one day use
the GitLab Duo CLI as an agent backend and GitLab flows to run a blueprint. So
backends and trigger providers are registered by name, journal fields belong to no
one backend, and `BlueprintWalk` doesn't depend on how it is carried out.

## Open questions

None at the moment.
