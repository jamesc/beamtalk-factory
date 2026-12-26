# Waiting for a pull request: own journal or Exdura?

BT-7227 lets a stage end only once its pull request is green. A task may wait for that for days,
across restarts, and has to ask the code host again and again in between. The factory keeps its own
journal so far (decision 3 in [SPEC.md](../SPEC.md)), to be looked at again once
[Exdura](https://github.com/jamesc/beamtalk-exdura) was rewritten and retries or timers became painful
here. The first has happened. This page compares the two as of 2026-12-26, for the waiting, the
asking and the retries. It is from reading Exdura at `218734e` (version 0.3.0); nothing was built with it.

**Recommendation: the own journal.** Exdura could do this now, but it would replace the part that the factory
has already, and leave the part that is work.

| | Own journal | Exdura |
|---|---|---|
| Waiting without an agent or a slot | Exists: tasks wait like that for others and for an answer at a gate | Good: a parked workflow, no polling inside the engine |
| Survives a restart | The last push and what was found are in the journal. The next question comes at once, not at the planned time | The timer fires at its recorded time |
| Asking less and less often | `AwaitedTasks` does it for merges: one question at a time, spread over all tasks, longer pauses after errors. Pauses that grow while CI runs are new | A retry policy does it for each workflow. One limit for the host over all tasks is not in it, so it stays ours |
| "Held after a day without an answer" | A time in the journal, compared at each question | `waitForSignal:timeout:` or a time compared, as here |
| What a question costs | Nothing on disk if nothing changed | At least one event on disk for each question |
| Where the truth is | One file for each task | Two: the journal says where the task is, Exdura's history how its wait stands. `cancel`, `retry`, held tasks, a crash between the two and the pages have to agree on both |
| New code while tasks wait | New fields have defaults, as for all else | The workflow's code is replayed. Changed steps need a version point, or its history suspends it |
| Going back to an older build | A format number for the task's file | That, and what the older code does with Exdura's histories |
| To run and to back up | Nothing new | A second data directory with a lock, a second supervision tree, one more package to pin |

**What stays ours with either:** what green means, reading checks, reviews and conflicts from the host,
whose comments may reach an agent, how a failure goes back into the blueprint, the limit of 3 rounds, `status` and
the dashboard. That is nearly all of the issue. What Exdura would take over is about what
`AwaitedTasks` and `MergeJob` do today, 134 lines.

**What speaks for Exdura.** Its timers and retries are written once and tested hard, with kills and
power loss. In the factory, each kind of wait has its own few lines: pushes, checks, runs, signing in, missions,
merges. This adds one more. Moving only this wait would not remove any of the others. Moving
all of them means moving the task itself, so that Exdura's history is the only one. That is a rewrite of
the factory's core and of every open journal, and the walk through a blueprint gains nothing by it: it
is data with a position, and needs no replay of code.

**When to look again:** if a task has to wait for several things at once, if a third thing outside has to be asked
with rules of its own, or if a wait here loses or repeats something that a test didn't foresee.

**What was built** with the own journal (`SPEC.md`, "Waiting for the pull request"):

- The task writes an event when the wait begins and when something came of it, never for a question that changed
  nothing.
- Each waiting task has a small process of its own that asks, not the dispatcher. So a slow answer about one pull
  request holds up no other, and the pauses and the host's `ETag`s go away with the wait. A restart costs one early
  question for each task.
- The time limit counts from the beginning of the wait, which is in the journal, so a restart doesn't start it again.
