# Open Factory Spec runtime in Beamtalk: design

**Date:** 2026-12-21
**Status:** Draft for discussion
**Spec:** [warpdotdev/open-factory-spec](https://github.com/warpdotdev/open-factory-spec) v0.2.0
**Repositories:** [jamesc/beamtalk-factory](https://github.com/jamesc/beamtalk-factory) (the runtime, and this document) and [jamesc/beamtalk-ofs](https://github.com/jamesc/beamtalk-ofs) (the spec library).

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
`factory` is the runtime, in `beamtalk-factory`.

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

A library with no processes and no I/O beyond reading files.

- **Load.** Walk the tree without following symlinks. Parse YAML files and
  Markdown-with-frontmatter files. Reject duplicate mapping keys.
- **Validate.** Check each file against the field rules of the JSON Schemas,
  then the cross-file invariants in SPEC.md §5: one foreman, runner
  references exist, stage names unique, `end` reachable from `start` in every
  scope, worker containment acyclic, scorer labels straddle the passing
  score, and so on.
- **Resolve.** Apply the inheritance cascade and produce one typed, immutable
  `Factory` value in which every worker, automation and scorer carries its
  effective settings.
- **Report.** Every failure is a value naming the file, the path within it
  and the rule broken. All failures are returned, not only the first.

This is useful on its own as a CI check for a factory repository.

Validation is hand-written typed decoding, not a general JSON Schema engine.
A JSON Schema 2020-12 validator is a project in itself and the spec's schemas
use a small part of it. The official schemas are kept as test fixtures: CI
runs an external validator over the same sample trees and compares verdicts.

### `factory`: the runtime

```text
FactorySupervisor
├── FactoryStore        loads the tree through ofs; reloads on change; keeps the last good version
├── Journal             append-only event log per task
├── SecretResolver      secret names → values from the environment
├── TriggerSupervisor
│   ├── LinearPoller    provider: linear
│   ├── CronScheduler   provider: schedule
│   └── WebhookReceiver custom webhooks and forge events, over HTTP
├── TaskSupervisor      dynamic
│   └── Task            one per task; owns the blueprint position
│       └── Run         one per worker session; owns a workspace and an agent backend
├── ScoreSupervisor     judge runs, sampled
└── Dashboard           HTTP: tasks, stages, gates, scores, JSON API
```

**Task.** A task is one piece of work entering the factory. Its actor holds
the blueprint position and is the only writer of that task's journal. With no
blueprint, a task is a single foreman run.

**Run.** A run is one agent session for one worker. It prepares a workspace
through the worker's runner, starts the backend chosen by `harness.type`,
sends turns and streams events. Stages that share a worker share a run.

**Journal.** One append-only file per task plus an in-memory index, the same
shape as Exdura's event store. Events:

```text
TaskCreated       source, prompt, target (worker or stage)
StageEntered      stage, attempt
RunStarted        worker, backend session id, workspace
RunTurnCompleted  usage, transcript reference
StageCompleted    stage, outputs
TransitionChosen  from, to, reason
GateOpened        stage, gate, prompt
GateAnswered      gate, answer, who
TaskCompleted | TaskFailed | TaskCancelled
```

**Recovery.** At start, the runtime reads the journal and restarts a `Task`
actor for every task without a terminal event, at its recorded position. A
task waiting at a gate simply waits again. A run that was interrupted resumes
its agent session by id in the same workspace when the backend supports it
(`ClaudeBackend` already takes a resume id), and otherwise re-enters the stage
with the attempt number raised, which is Symphony's retry behaviour.

### Blueprint execution

The runtime drives the graph. The agent supplies judgment only.

1. On entering a leaf stage, the task sends the stage prompt, with the
   declared `inputs` drawn from earlier outputs, as a turn. It goes to the
   scope worker's own run if the stage is inline, or to a new child run if the
   stage names a different worker.
2. When the turn ends, the task records the stage's `outputs`.
3. If a gate's `when` may hold, or the stage has more than one outgoing edge,
   the task sends the scope worker a short routing turn: the candidate gates
   and edges with their conditions, and a request for a structured choice.
4. The task validates the choice against the graph. An edge that does not
   exist is refused and asked again, a bounded number of times.
5. An open gate journals `GateOpened`, notifies a human, and waits for
   `GateAnswered`. The answer is then available to the routing turn.
6. A nested scope is the same procedure run by the nested scope's worker.
   Reaching `end` returns to the parent, which evaluates the wrapper's `to`.

The spec says the enclosing scope's worker drives the scope. Here the worker
makes every decision and the runtime carries them out and keeps the record.
That is my reading of "drives"; the alternative is to give the worker tools to
move itself through the graph, over an MCP server hosted by the runtime. The
turn-based form needs no MCP hosting and leaves the position authoritative in
one place, so it comes first. The tool form can be added later without
changing the journal.

### Changes needed in `agents`

- Model and reasoning level per session.
- A system prompt per session (the worker's Markdown body).
- MCP server configuration per session.
- Extra environment for the subprocess (resolved secrets).
- A mapping from `harness.type` to a backend: `claude-code` and `codex`
  today. Any other type is rejected when the factory is loaded.

## Scope of the first version

| Area | First version | Behaviour otherwise |
|---|---|---|
| Factory, workers, skills, inheritance | Full | |
| Blueprint: stages, transitions, gates, nested scopes | Full | |
| Automations: `linear`, `schedule`, custom webhooks | Yes | Other providers rejected at load |
| Runners: local workspace with setup commands | Yes | Docker image honoured later; macOS and Windows rejected |
| `networkPolicy` | No | Any non-null policy rejected, since it cannot be enforced |
| `hooks` | No | Rejected, as the spec requires |
| `mcpServers`, `secrets` | Yes | |
| Scorers | Second phase | Loaded and validated; not run |
| Benchmarks | Third phase | Loaded and validated; not run |
| Imports and `extends` from Git | Third phase | Rejected at load |
| Warp-hosted components (`warp/…`) | Never | Rejected at load |

"Rejected at load" always names the file and field.

## Phases

1. **`ofs`.** Loader, validator, resolver, and a command that checks a tree.
   Done when the spec's own doc examples and a set of deliberately broken
   trees give the expected verdicts.
2. **Single-worker runtime.** Factory store, journal, local runner, run actor,
   manual task start, dashboard. Done when a foreman-only factory completes a
   task and survives a restart mid-run.
3. **Blueprint.** Stages, routing turns, child runs, gates. Done when the
   spec's triage → spec → implement → handoff example runs end to end with a
   gate answered from the dashboard.
4. **Automations.** Linear polling, cron, webhooks.
5. **Scorers**, then **benchmarks**.
6. **Docker runners** and **Git imports**.

Phases 1 to 3 are the bulk of the work. Phases 4 to 6 are each smaller but
carry more operational detail.

## Open questions

1. **Where gates surface.** Dashboard only, or also as a comment on the
   originating Linear issue with the reply read back as the answer?
2. **Warp's runtime schema.** Is running factories written for Warp a goal,
   or only factories written to the open spec?
3. **Exdura after its rewrite.** Once BT-6645 lands, Exdura will run long
   activities concurrently and resume at start. Keep the factory's own journal,
   as this document proposes, or run each task as an Exdura workflow whose
   stages are activities? The journal is simpler and has no dependency; Exdura
   would give retries, timers and heartbeats without writing them again.
4. **The n8n factory.** Linear has `n8n` and `n8n-plan-approved` labels that
   send an issue through an existing n8n software factory. This document was
   written without looking at it. What it already does, and whether this
   runtime replaces it or sits beside it, is not yet answered.
5. **YAML duplicate keys.** The spec requires rejecting them. Whether the
   `yaml` package (yamerl) does so by default is unverified.
