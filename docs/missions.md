# Missions: a goal carried out by many tasks

**Status:** agreed on 2026-12-26 (BT-6864). [Steps](#steps) 1 to 3 are being built. Steps 4 to
8 stay open until a real epic has run on it.

## Summary

Some work is too large for one task: an epic, a large refactor, a security campaign. A
**mission** is a goal, a plan of tasks, and limits. The service starts the tasks in the
right order, asks when something goes wrong, and stops at its limits.

**The design:**

- **Build it small, on the factory's own journal and dispatcher.** Exdura could run the
  loop, but it saves almost no code here, and a loop that runs for weeks would be
  replayed by code that changes almost daily.
- **A mission is work, like a task's text.** Its plan is a file given at the start. The
  factory definition and the open spec don't change.
- **One plan format for all three kinds:** waves of tasks, with an optional check after
  each wave. Only the author of the plan differs: Linear, an agent, or you.
- **You approve** every plan and every change that an agent proposes. You also merge every
  pull request, so nothing asks again before each wave.
- **You say when it is done.** Checks give you the evidence.
- **First step:** start a fixed plan file, using `--after` (BT-7212). Then write that file
  from a Linear epic. Both are small and useful without the rest.

**The largest gap is not in the plan.** A task ends when its pull request is open. Nobody
then mends failing CI or a merge conflict. Ten tasks at once make that your work, so the
limit of tasks at once starts at 3 ([decision 4](#decided)).

## 1. What a mission is

| Thing | What it is | Where it lives |
|---|---|---|
| Definition | who works, and how | `FACTORY_ROOT` |
| Blueprint | the stages of one task | in the definition |
| Task | one piece of work | the journal |
| **Mission** | many tasks for one goal | the journal |

**Today** a blueprint moves *one* task through stages in *one* workspace. All tasks are
independent, and each uses the definition's only blueprint. The dispatcher decides only who
gets a run slot.

**A mission starts ordinary tasks.** Each has its own workspace, blueprint, gates and
journal, and `willow diff`, `answer` and `cancel` work on it as before. A mission never
touches a workspace and has no agent of its own.

**It is an addition of ours.** Open Factory Spec v0.2.0 has no resource above the task: its
`SPEC.md`, docs and schemas (commit `131a6e0`) don't mention missions, epics or tasks that
depend on each other. So the plan stays outside the definition, which remains portable.

**Where the plan lives:** in a file of yours, anywhere. The service copies it into the
mission's journal at the start, as it does with a blueprint. Later edits of the file change
nothing until you send it again.

*Alternatives:*

- *A blueprint with tasks as stages.* A blueprint takes one stage at a time, and its workers
  share a workspace. Changing that would break the meaning of the open spec.
- *An `x-` field in `factory.yaml`.* The spec allows those. But a definition is reused, and
  a mission is done once.
- *A mission as a special `Task`.* It would get gates and recovery for free. But a task at a
  gate does nothing else, and several places in the code rely on that. A mission has to go
  on with other tasks while a question is open.

## 2. The plan

YAML, since the definition is YAML too.

```yaml
mission: New config format
goal: >-
  The command line reads the new format, and the old parser is gone.
limits:
  atOnce: 3
  tasks: 12
  tokens: 20M
waves:
  - name: build
    tasks:
      parser:
        issue: ENG-101
        text: Build the parser for the new format.
      cli:
        after: [parser]
        text: Use the new parser in the command line.
    check: all-tests
  - name: clean
    tasks:
      remove-old:
        text: Remove the old parser.
done: all-tests
```

- **`tasks`** have a short name, a `text`, and maybe `after`, with names from the same wave.
  `issue` is only a label. The agent gets the goal and its own text, nothing of the others.
- **A wave** starts when the one before is over and its check has passed. An epic usually
  needs a single wave, with `after`.
- **A wave is over** when each of its tasks is met or you have dropped it. "Met" is as in
  BT-7212: its pull request is merged, or it ended well and never had one.
- **`check`** and **`done`** name a check. What that runs is not in the plan (see
  [6](#6-done)).
- **`ask: true`** on a wave or a task: you approve it before it starts ([3](#3-approval)).
- **Later fields:** `repository` on a task ([7](#7-several-repositories)), and `replan` (the
  campaign below).
- **Unknown fields are refused.** So are unknown names in `after`, and cycles. That is
  checked before anything starts.

**Who writes it:** you, a Linear import, or a planner agent. All three make the same file.

### How it changes while tasks run

You send a whole new version, and the service shows the difference:

```text
$ willow mission change M1 plan.yaml
M1 New config format, version 2
  + wave build: errors, after parser
  ~ remove-old: new text
  - cli: task 13 is running and will be cancelled
Change it? [y/N]
```

| The task is | A change does |
|---|---|
| not started | anything |
| under way | nothing, unless it is removed: then it is cancelled |
| merged | nothing; undoing it is a new task |

- A new text for a task that has started is refused. Use a new name.
- A pull request that is open stays open when its task is removed. You close it.
- Running tasks aren't told of a change. If one works on something outdated, cancel it.
- Each version is in the mission's journal, with who sent it.

**Tasks are created late:** only when their turn has come and there is room. Until then they
exist in the plan alone, so changing them costs nothing.

*Alternative:* create all tasks at the start and let `--after` hold them back. The first step
below does that, since it needs no new part in the service. It isn't enough for later: the
dependencies of a task are fixed, so every change of plan would cancel and create tasks, and
the dispatcher can't count pull requests that wait for you.

*Alternative:* an agent that steers freely, without a written plan. That adapts better, but
you couldn't see what comes next, or approve it.

## 3. Approval

| What | Do you approve it? |
|---|---|
| A plan you start | starting it is the approval |
| A plan from an agent | yes, always |
| A change you send | yes, in the command |
| A change from an agent | yes, always |
| The next wave, or a task | only with `ask: true` |
| Each push | as today: `ask` in your permissions file |
| Each merge | yes, on GitHub |

**Why not each wave:** a wave starts only after you merged the one before, so you have seen
it.

**`ask: true`** on a wave or a task makes the mission ask before it starts:

```yaml
waves:
  - name: clean
    ask: true            # before the first task of the wave
    tasks:
      remove-old:
        ask: true        # before this task; the others go on
        text: Remove the old format.
```

- **When:** its turn has come, and there is room for it. For a wave the one before is over
  and its check has passed. For a task all in `after` is met. The question says what would
  start and what was done so far. It takes no place of `atOnce`.
- **Answers:** `approved` or `no`, each with your words if you add some. If several questions
  are open, the answer names one with `--question`.

  | | `approved` | `no` |
  |---|---|---|
  | A wave | it starts | the mission pauses, and `resume` asks again |
  | A task | it starts, and its agent gets your words | it is left out. If others wait for it, the mission asks `again` or `without`, as after a failure; `again` then starts it |

- **An approval is for what was shown.** If the plan of that step changes before it starts,
  the mission asks again. A wave asks only before its first task, and a task only before its
  first try, since you ask for the second one yourself.
- **It is asked once.** The question is in the journal, so a restart doesn't repeat it.
- **It can't get lost unnoticed.** A changed `ask` is part of the difference that you approve
  when a plan changes, also in one from an agent. `mission import` never writes it; you add it.

**Why always a plan from an agent:** its texts become the orders of agents that may run
commands. A planner also reads issues and scan results, which strangers may have written.

**Where:** `willow approve M1`, or the inbox of the dashboard. The question shows in
`status` and `watch`, like a gate. The answers to a mission are fixed words, read by the
service and not by an agent.

## 4. Limits

| Limit | Default | At the limit |
|---|---|---|
| `atOnce` | 3 | the next task isn't started yet |
| `tasks` | twice the plan | the mission pauses |
| `tokens` | none | the mission pauses |
| `FACTORY_MAX_RUNS` | 4, as today | for all tasks together |
| `FACTORY_DAY_TOKENS`, `FACTORY_WEEK_TOKENS` | none | the mission goes on, but no new task of it starts until there are more; see [No new tasks](../README.md#no-new-tasks) |

- **`atOnce` counts tasks that aren't met or over with**, so also pull requests that wait
  for you. Otherwise a campaign would open 40 of them overnight. With 3 of 4 slots, a task
  that you start by hand still finds room.
- **`tasks`** counts everything the mission has started, repeats included.
- **`tokens` is a line, not a wall.** The journal learns a count when a turn ends. So the
  running tasks go beyond it, and an agent that was killed may not be counted. `status` says
  "at least" then, as today.
- **Which tokens:** all but those read from the cache. Those are usually most of the total,
  and cheap.
- **`20M` means** 20 million, and `500k` 500 thousand. A plain whole number does too.
- **No limit in money:** the factory knows no prices.

**Paused** means: no new task and no check starts, and running tasks go on. A mission pauses
by itself at `tasks` or `tokens`, when the goal isn't reached (see [5](#5-failure)), and
after two agent plans in a row without a merged task between them. You go on with
`willow mission resume M1`, with a higher limit if that was the cause.

There is no limit in time. Waiting for you costs nothing.

## 5. Failure

**A task fails.** That is as in BT-7212: it failed, was cancelled, or its pull request was
closed without a merge. Independent tasks go on. Those that wait for it don't start, and the
mission asks:

| Answer | What happens |
|---|---|
| `again` | a new task with the same text, and your words if you add some |
| `without` | it is dropped, and those that wait for it start |
| a new plan | `willow mission change` |

**A task is held** or waits at a gate. That isn't a failure. The mission shows it as waiting
for you, and `willow retry` or `answer` on the task works as today.

**A check fails after a wave.** The next wave doesn't start. The mission shows the end of the
output and asks:

| Answer | What happens |
|---|---|
| `repair` | a task gets the output and mends it, then the check runs again |
| `check` | the check runs again, for example if the network was down |
| `without` | go on as if it had passed; the journal says so |

It asks each time and never repairs by itself. That can come later, once you have seen how
often `repair` is the right answer.

**The goal isn't reached.** If all waves are over and `done` fails or you say no, the mission
pauses. You send another plan, have the planner propose one, or end it with
`willow mission cancel M1`. Merged work stays.

**A pull request with failing CI or a conflict.** If a stage of the blueprint has the check
`pullRequest: green`, the task mends both itself ([README](../README.md)). If not, the factory notices
neither. You mend it on the branch, or close it and answer `again`: the new task begins from the
default branch of that moment.

## 6. "Done"

**You decide.** When the last wave is over and the `done` check has passed, the mission shows
the goal, the merged pull requests, what was dropped, and the results of the checks. Your
`approve` completes it.

**A check is a command that the service runs**, without an agent, in a fresh clone of the
default branch. Exit code 0 means passed. You define it in your permissions file, next to
`push`:

```yaml
checks:
  all-tests:
    repository: acme/tool
    command: just test
```

- **Why there:** a plan can come from an agent. If it held commands, an agent could run
  anything. A plan can only name a check.
- **How:** like the setup commands today, outside the levels, with their few variables and
  without your tokens. It runs merged code as your user. It has a time limit, and its output
  is masked and cut.

*Alternatives:*

- *The CI of the default branch.* That is less work for your machine. But the service would
  have to know which of its checks count, and wait for them. It fits later as another kind of
  check. Until then, look at the CI yourself before you approve.
- *An agent as judge.* Useful for goals that no command can test, but a wrong yes looks like
  a right one. You can put "compare the result with the goal, change nothing" into a session
  of your own.

## 7. Several repositories

**Today** all non-`deferred` repositories of a factory are cloned into each workspace, or the
`requiredRepos` of the workers. A push worker is tied to exactly one repository, and there is
one blueprint. So one factory can hardly do the same work in many repositories.

**Proposal:** a task can name one repository of the definition:

```yaml
tasks:
  api-login:
    repository: acme/api
    text: ...
```

Its workspace then has this repository only, and the push goes there. Your permissions file
still needs an entry for each, or the task is refused. It is useful without missions too, as
`willow start --repository acme/api "..."`.

- **A change across two repositories** is two tasks with `after`. The second starts when the
  first is merged. They can't be merged as one.
- **A check** belongs to one repository, so a wave may name several.

*Alternative:* one service per repository works today, but then no mission sees them all.

## 8. What you see and type

```text
willow mission import ENG-100 > plan.yaml    from a Linear epic
willow mission start plan.yaml               shows it, asks, starts
willow mission plan "<goal>"                 an agent proposes one
willow mission show M1                       the plan and where it is
willow mission change M1 plan.yaml
willow mission pause M1
willow mission resume M1 --tokens 30M
willow mission cancel M1                     also its running tasks
willow approve M1                            as for a task
willow answer M1 "again: keep the old flag"
```

A mission is called `M1`, `M2` and so on, which can't be mistaken for a task's number or a
part of its id. Several questions can be open at once, so an answer then needs
`--question <n>`, as in scripts today.

```text
$ willow mission show M1
M1  running  2 of 4 done  New config format
    tasks: 3 of at most 12, tokens: 6.1M of 20M
 build
    parser  12  merged
    cli     13  merged
    errors  14  its pull request was closed without being merged
    docs        waits for errors
    question 9: errors: its pull request was closed without being merged
    to do: willow answer M1 again | without
```

- **`willow status`** gets one line per open mission, and its tasks say `M1/cli`.
- **`willow watch M1`** shows what happens in the mission and its tasks.
- **Dashboard:** a list of missions, and a page for each with the plan, the open questions
  with a form, tokens and pull requests. A list is enough. No drawn graph, no editor.

| JSON API | |
|---|---|
| `GET /api/missions` | all |
| `GET /api/missions/M1` | one |
| `POST /api/missions` | `{"plan": "<yaml>"}` |
| `POST .../M1/plan` | a new version |
| `POST .../M1/answer` | as for a task |
| `POST .../M1/pause` | also `resume`, `cancel` |

On the port for this machine it has no login, as today: every program there can start a mission.

## 9. The engine

What the loop does: look at the tasks, start the next, wait for merges and answers, run a
check, ask. Compared from the code of factory `7d5793a` and Exdura `218734e`. Nothing was
built or measured for this, so **the line counts of new code are estimates**.

### A. The factory's own journal (chosen)

One actor, `Missions`, for all open missions, and a value (`MissionState`) that computes the
next step from the recorded events, as `BlueprintWalk` does for a task. An actor per mission
isn't needed: it only starts tasks and records what became of them, and never waits. A mission
that fails there is tried again at the next tick, and the others go on. `Journal` gets a second directory for missions, so
an older build never meets their files. It has to learn a second first event
(`MissionCreated`) and which events end a mission.

**No task is started twice.** `TaskCreated` gets an optional key with mission, name and try.
The dispatcher looks for it and starts the task in one go, as it does today for "unless one
with this text is open". After a crash the mission asks again and gets the task that is there.

### B. Exdura, for the loop only

A workflow per mission. Its activities start a task, ask about a merge and run a check.
Answers, changed plans and ended tasks come as signals, and one `waitForCondition:` waits for
all of them. That fits Exdura well. Tasks keep their journal.

### Compared

**Weeks of running while the code changes**

- *Own:* the recorded events are data. New code reads them and decides anew from there. Old
  events must stay readable, which the factory already promises for tasks.
- *Exdura:* the loop's code is replayed from the first event. If a new version takes other
  steps, the mission is suspended until the code fits again. Each such change needs a version
  point, which stays until no old mission is open. If only the arguments of a step change,
  nobody notices. The factory's `main` had at least 50 commits from 22 to 26 December.

**After a crash**

- *Own:* read the events, look at the tasks, go on. A check that was running runs again.
- *Exdura:* the same result, and tested harder: its load test kills an engine with 10,000
  workflows. But two stores then have to agree, the journal on tasks and Exdura on missions.
  The key against starting twice is needed either way.

**Lines of code**

| Part | Own | Exdura |
|---|---|---|
| Plan: read, check, compare | 250 | 250 |
| The loop | 650 | 250 |
| Its state for `status` | with the loop | 200 |
| Journal, or connecting Exdura | 70 | 250 |
| Dispatcher, merges | 80 | 80 |
| **New, about** | **1,050** | **1,030** |
| New dependency | none | 10,009 |

Commands, API and dashboard come on top, the same for both. For comparison, the factory has
14,621 lines.

**What Exdura lacks for this today**

- A way to take an existing data directory to a new version. The unreleased version already
  can't open one of 0.3.0. That is fine now, but not once a mission of three weeks is in it.
- Masking of secrets, and a limit for the size of a history.
- Deleting old histories.
- A test environment for workflows: tests run a real engine.
- Carrying unread signals over a continue-as-new. An answer could get lost there. A mission of
  normal size wouldn't need one.
- Stopping a single activity, or waiting for the first of several. The loop can do without.

**Why not Exdura:** its strengths are timers, retries and sequential code with many steps. This
loop has few of those. It mostly waits for you, and has to survive changes of its own code.

**When to look again:** if missions get many timers and retries of their own, for example scans
on a schedule with deadlines. The plan format, the commands and the tasks wouldn't change.

## 10. How others do it

Read on 2026-12-26 in public documentation. None of it was tried out.

**Factory (factory.ai).** The closest relative, and its Missions are
[being deprecated](https://docs.factory.ai/missions/overview) in favour of Workstreams.

- Missions: you agree on a plan of features in milestones, and
  [validation workers run after each milestone](https://docs.factory.ai/missions/planning).
  Its estimate of agent runs is features plus twice the milestones, "a floor rather than a
  ceiling".
- The criteria for success are
  [written before the features](https://factory.ai/news/missions-architecture), and validators
  don't mend what they find. If blocked, it halts and asks the user.
- Its docs still call it an
  [open question](https://docs.factory.ai/missions/overview) whether working in parallel gives
  better results.
- [Workstreams](https://docs.factory.ai/workstreams/overview): a lead agent for an open-ended
  goal, with tasks, pull requests and shared notes. For work with a clear end,
  [`/migrate`](https://docs.factory.ai/workstreams/steer) still asks you to approve a plan
  first.
- It can send
  [failed checks and merge conflicts](https://docs.factory.ai/workstreams/pull-requests) back
  to the agent that owns the pull request.

**Devin (Cognition).**

- A coordinator starts
  [child sessions](https://docs.devin.ai/work-with-devin/advanced-capabilities), each on its
  own machine, with a limit on compute for each. By default it doesn't ask first.
- [Dynamic workflows](https://docs.devin.ai/work-with-devin/dynamic-workflows) are Python
  scripts that are replayed after an interruption, which is Exdura's model. A run may take
  seven days at most.

**GitHub security campaigns.**

- A campaign has [up to 1,000 alerts](https://docs.github.com/en/code-security/how-tos/manage-security-alerts/remediate-alerts-at-scale/creating-managing-security-campaigns),
  a due date and a responsible person.
- You can give Copilot
  [up to 25 alerts at once](https://docs.github.com/en/code-security/concepts/security-at-scale/about-security-campaigns):
  one session and one pull request for all of them. So related findings belong in one task.

**OpenHands.** Its [article on large refactors](https://openhands.dev/blog/automating-massive-refactors-with-parallel-agents)
has each agent open a pull request into a shared branch, which a person reviews and finally
merges. It expects 80 to 90 % to be automatable. The author manages about 5 agents at once.

**Claude Code agent teams.** A [shared task list with dependencies](https://code.claude.com/docs/en/agent-teams).
Marked experimental. Agents sometimes forget to mark a task as done, which blocks the others.

**What this design takes from them**

- A plan that a person approves, and checks at fixed points: Factory.
- Whoever did the work doesn't judge it: Factory.
- The service decides from recorded facts, such as a merge, whether a task is done, and not an
  agent. That avoids the forgotten marks that Claude Code's docs report.
- Few tasks at once: OpenHands, and Factory's open question.

**Not verified**

- Why Factory replaces Missions. Its docs don't say.
- How well any of these work. Success rates and savings are the makers' own claims.
- What happens inside: how a plan is stored, or what a crash of the lead does to a run.
- OpenHands' Refactor SDK: private beta, and no public reference found.

## One run of each kind

### Epic, with a task that fails

```text
$ willow mission import ENG-100 > plan.yaml
open issues below ENG-100: 4 (left out, since they are over: 1)
$ willow mission start plan.yaml         # after giving the tasks shorter names
M1 New config format: 4 tasks in 1 wave, 3 at once
Start it? [y/N] y
$ willow watch M1
10:02  parser   task 12 started
10:31  parser   task 12: pull request 88 opened
11:15  parser   merged
11:15  cli      task 13 started
11:15  errors   task 14 started
11:58  errors   task 14: pull request 90 opened
```

You don't like the approach in 90 and close it. `docs` waits for `errors`, so it doesn't
start. `cli` goes on.

```text
12:20  errors   pull request 90 was closed, not merged
       question 9: again | without, or change the plan
$ willow answer M1 "again: keep the error codes as they are"
12:21  errors   task 15 started, second try
13:05  cli      merged
13:40  errors   merged
13:40  docs     task 16 started
14:30  docs     merged
       question 14: is the goal reached?
$ willow approve M1
M1 is completed: 4 merged, 5 tasks, 7.4M tokens
```

If the service is killed at 12:21, it starts again, finds task 15 in the journal and goes on.
It doesn't start a third try.

### Large refactor, with a check that fails

```text
$ willow mission plan "Replace the logger. Same output."
task 20 is planning; it changes nothing
...
M2 question 2: approve this plan?
 1 add      1 task    check all-tests
 2 callers  6 tasks   check all-tests
 3 remove   1 task    check all-tests
$ willow approve M2
```

The plan adds the new logger, moves its callers and then removes the old one. So the default
branch works after each merge.

```text
 callers  6 of 6 merged
 check all-tests failed at 3f2a91c
   test/report_test: expected 2 lines, got 3
 question 21: repair | check | without
$ willow answer M2 repair
 repair-1    task 28 started
 repair-1    merged
 check all-tests passed at 81bc04e
 remove      task 29 started
```

*Alternative:* a branch of its own for the whole refactor, as OpenHands does. The default branch
then never sees a half-done state. But a push goes to the default branch only today, and a
branch that lives for weeks drifts away. If a refactor can't be split into steps that each
work, this design isn't for it yet.

### Security campaign

```text
$ willow mission plan "Find and fix SQL built from strings in acme/api and acme/web"
M3 question 2: approve this plan?
 round-1   7 tasks for 9 places, 2 repositories
$ willow approve M3
```

Each task is independent. Three run at once, and the next starts when you have merged one.

```text
 web-search   task 34: pull request 51 was closed
 question 12: again | without, or change the plan
$ willow answer M3 "without: that text never comes from a user"
 round-1      6 merged, 1 dropped
 the planner looks again (task 38)
 question 19: approve this change?
 round-2   1 task: api-export
$ willow approve M3
 round-2      1 merged
 the planner looks again (task 40): nothing found
 question 24: is the goal reached?
```

The planner gets what was dropped and why, so it doesn't propose it again. "Looks again" needs
`replan: true` in the plan. At the limit of tokens the mission pauses before the next task.

**In a public repository**, a pull request shows the hole before the mended version is out. A
campaign is for private repositories, or for findings that are public already.

## Left out

- **A lead agent** that steers the mission. The plan and the service do that.
- **Messages between tasks.** What a later task needs is in the merged code.
- **Missions within missions.**
- **Automatic merging, repairing and replanning** without a question.
- **Two missions that know of each other**, such as for conflicts.
- **Scans on a schedule.** They fit into phase 4 (automations) of SPEC.md.
- **Writing back to Linear.**
- **A drawn graph and a plan editor** on the dashboard.

## Steps

Each is useful by itself. S is a small pull request, M a normal one, L several. BT-7212 comes
first.

| | Step | Size | Needs |
|---|---|---|---|
| 1 | Start a plan file | S | BT-7212 |
| 2 | Import a Linear epic | S | 1 |
| 3 | The mission in the service | L | 1 |
| 4 | Change a plan | S | 3 |
| 5 | Checks | M | 3 |
| 6 | A task names its repository | M | none |
| 7 | An agent proposes a plan | M | 3, 4 |
| 8 | Campaigns: look again | S | 6, 7 |

1. **`willow mission start plan.yaml`**, in the command only. It checks the file and creates
   all tasks with `--after`. A later wave waits for all tasks of the one before. If it is cut
   short, run it again: tasks that are open or completed already are found by their text. `limits`, `check`
   and `done` are refused, not ignored. There is no `M1` yet, and a failed task is handled as
   in BT-7212.
2. **`willow mission import`** reads the open children of an epic and what blocks them, and
   writes the file. You look at it before you start it. A blocker outside the epic is an error
   that you resolve in the file. It needs a Linear key that can read, in your own shell.
3. **The loop:** the journal of missions, limits, pause, the question after a failure, the
   question at the end, `ask` on waves and tasks, `mission show`, the API and a simple page. Needs from BT-7212: asking
   whether a pull request is merged also when no task waits for it.
4. **`willow mission change`.**
5. **Checks**, after a wave and at the end, with `repair`.
6. **`repository`** for a task. Can be done at any time.
7. **`willow mission plan`.** It starts a task for one worker without the blueprint. Today a
   task always starts with the foreman, and the last message of a task without a blueprint
   isn't kept. The planner is an ordinary worker of your definition, with the level `edit`,
   and is told the names of your repositories and checks. A plan that isn't valid goes back
   to it, three times at most. Until this step is built, any agent session of yours can
   write the file.
8. **`replan: true`**, as in the campaign above.

**After step 3 it is used for a real epic** before the rest is decided.

## Decided

By the owner on 2026-12-26.

1. **Missions use the factory's own journal, not Exdura.** To be looked at again if missions
   get many timers and retries.
2. **Epics come first**, steps 1 to 3. The rest is decided after one real epic.
3. **No question before each wave**, since the owner merges everything. Each wave and each
   task can have one, with `ask: true`.
4. **An agent should look after its open pull request** (failing CI, conflicts, review
   comments). Built since, as the exit check `pullRequest: green` (BT-7227). It helps single
   tasks too, and missions with more than 3 tasks at once need it.
5. **The question before each push** can be switched off with `ask: false` in the permissions
   file, for repositories with a protected default branch. A mission never changes that
   itself. Public repositories keep the question: a push is a publication. *On 2026-12-28 the owner
   decided otherwise for their own public repository: there pushes go without a question. The default
   stays to ask. See [verdicts.md](verdicts.md#5-policies) for what that exposes.*
6. **3 tasks at once, and no default for tokens.** `show` always says what was used, and one
   real epic tells which number makes sense.
7. **"Done" is always the owner's decision**, also if all checks pass.
