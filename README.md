# Willow

A Factory for Software, written in Beamtalk. The name is short for Willow Run, the plant that built aircraft on an
assembly line. "Factory" is the word for a definition and for a running one.

## Status

The runtime is being built in phases (see `SPEC.md`). `FactoryStore` loads and
watches a factory tree, and `FactoryService` runs a task on the factory's
foreman, or through the factory's blueprint with its questions. It also starts tasks [by a schedule](#tasks-by-a-schedule) and [when an issue in Linear or on GitHub, or a work item on GitLab, gets a label](#tasks-by-a-label-in-linear). An automation
with any other trigger, such as a label in Linear, is refused at load.

## Try it

From nothing to one finished task on your own Mac (or Linux), with Claude Code as
the agent. It uses your Claude account.

**1. Install** Erlang/OTP 28 or 29 and Beamtalk, which exists for
Macs and for Linux on x86-64. Until Beamtalk 0.12.0 is released, it has to be
[the nightly build](#building). You also need git and
[Claude Code](https://claude.com/claude-code).

```bash
brew install erlang
curl -fsSL https://beamtalk.dev/install.sh | sh -s -- --nightly
export PATH="$HOME/.beamtalk/bin:$PATH"
beamtalk doctor     # checks the installation
claude              # sign in once, then leave it with /exit
```

**2. Get this project**, and next to it make the smallest factory, with one worker
and no repositories:

```bash
git clone https://github.com/jamesc/beamtalk-willow.git
mkdir -p my-factory/workers/foreman
cat > my-factory/factory.yaml <<'EOF'
schemaVersion: "0.2.0"
name: my-factory
repositories: []
workerDefaults:
  model: sonnet
EOF
cat > my-factory/workers/foreman/worker.md <<'EOF'
---
workerRole: foreman
---
Do what the task says, then stop.
EOF
```

**3. Start the service.** The first start also builds the project:

```bash
cd beamtalk-willow
export FACTORY_ROOT="$PWD/../my-factory"
export FACTORY_DATA="$PWD/../my-factory-data"
beamtalk run .
```

`FACTORY_DATA` is where the full logs and the working copies of the tasks go. Keep it
[outside of any project](#on-your-own-machine), and so of this one too.

The service keeps running in the background, and `beamtalk run .` doesn't print where its pages are: open
<http://127.0.0.1:8630/>, or the port in `FACTORY_DASHBOARD_PORT`. You can start tasks there with *Start a task*, or here.

Give it a task. Each time you run this, it starts another one:

```bash
beamtalk run --connect Main main: -- start "Create a file hello.txt that says hello"
```

That prints the task's id, its number, and the definition it uses:

```text
01a29f6c-3bc7-738d-b105-9b018d9f0914  (1)  my-factory, no blueprint
```

Ask how it is going until it says `no open tasks`:

```bash
beamtalk run --connect Main main: -- status
```

**4. Look at the work.** Each task has a directory named after its id, and a
full log that ends with `TaskCompleted`, or `TaskFailed` and the reason:

```bash
cat ../my-factory-data/workspaces/*/hello.txt
tail -n 1 ../my-factory-data/journal/*.jsonl
```

To stop a task, use `beamtalk run --connect Main main: -- cancel <task>`. To stop
the service, use `beamtalk workspace stop`; open tasks continue at the next start.

The agent may change files in its working copy. Whatever it would have to ask
permission for, such as running tests or committing, is refused, and `status` and the
full log say what that was. [What agents may do](#what-agents-may-do) says how to
allow more.

### With a blueprint

A `blueprint` in `factory.yaml` splits the work into stages, and the agent decides
after each one how to continue. This one writes, looks at the result, and writes
again until it is good:

```yaml
blueprint:
  worker: foreman
  start:
    to: write
  stages:
    write:
      worker: foreman
      prompt: Do what the task says.
      outputs: What was changed, and why.
      to: check
    check:
      worker: foreman
      prompt: Look for mistakes in the work so far. Don't fix them.
      outputs: The mistakes, or that there are none.
      to:
        - stage: write
          when: There are mistakes.
        - stage: end
          when: There are none.
```

The service needs no restart for this. `start` uses the definition as it is on disk
at that moment and says so, here with `my-factory, blueprint with 2 stages`. If the
edit is refused, `start` and `status` say why, and no new task starts until it is
corrected.

A stage may name another worker. It then gets an agent of its own, with that
worker's settings, which is told the task and why the work came to it; the outputs
of earlier stages it gets if the stage declares `inputs`. A stage with `stages` of
its own is driven by its worker in the same way.

`status` then also shows the stage, how the task got there, and the tokens of its
steps so far. A stage in another one is shown with the outermost: `stage triage: look`:

```text
01a29f6c-3bc7-738d-b105-9b018d9f0914  (1)  working on it  stage write  try 1
    why this stage: check -> write: The greeting has a typo.
    tokens: 10k: 812 out, 9k in and to the cache; 61k cache reads, not counted
```

**A gate** is a question to a person after a stage. With a `when` the agent decides
whether to ask, without one it is always asked:

```yaml
    write:
      # as above, and:
      gates:
        signoff:
          when: The change deletes something.
          prompt: The change deletes something. Is that right?
          outputs: "'approved', or 'revise' and what to do instead"
```

If you know the answers beforehand, name them, and the [dashboard](#the-dashboard) has a button for
each. It sends just that text, and your own words still work. This part is no field of the Open Factory
Spec, so other runtimes show no buttons:

```yaml
          # in the gate, as above, and:
          x-willow:
            answers: [approved, "revise: say in the README what goes"]
```

`x-willow` is the key for all that Willow adds to the spec. [Its old name `x-beamtalk`](#from-x-beamtalk-to-x-willow) still works.

The task then waits, for as long as it takes, with no agent and no run slot:

```text
01a29f6c-3bc7-738d-b105-9b018d9f0914  (1)  waiting for your answer  stage write  try 1
    why this stage: check -> write: The greeting has a typo.
    tokens: 10k: 812 out, 9k in and to the cache; 61k cache reads, not counted
    asks signoff: The change deletes something. Is that right?
    why it asks: hello.txt is replaced.
    your answer is used for: 'approved', or 'revise' and what to do instead
    to do: answer 1 signoff@7 <text>
```

Look at the stage's output in the full log or at its work in the task's working copy, then
answer in your own words:

```bash
beamtalk run --connect Main main: -- answer 1 signoff@7 "revise: keep the old greeting too"
```

`1` is the task's number. Each new task of a data directory gets the next one, also
after a restart, and one that is over keeps its own. (Only if you delete the newest
full logs are their numbers given out again.) `answer`, `cancel` and `retry` also take
the id, or any beginning or end of it that only one open task has: up to five digits
are a number, unless the first is 0, and anything else is a part of an id. Tasks from
before there were numbers have none and are shown with the end of their id. If only one
task waits at `signoff`, `answer signoff@7 "approved"` is enough.

`signoff@7` is the question that `status` showed. A loop can come to the same gate
again with other work and a new number, so an answer has to name both, and one to an
older question is refused.

**A question is no answer where a gate asks for a decision.** That is the question before a
[push](#pushing-finished-work), one whether an issue is a duplicate, and each gate that lists
`answers`. The rule there:

- **A text that ends with a question mark is a question**, also after `yes`. Spaces and exclamation marks
  behind it don't matter. The gate stays open, and an agent answers as with
  [`willow ask`](#asking-about-a-task). You are told so, and what does decide.
- **To send such a text to the agents**, begin it with `no,`, `no:`, `no.` or `revise:`, as in
  `no, because where are the tests?`. `willow revise` does that by itself. An answer that the gate lists
  counts as well, whatever it ends with.
- **Any other gate** wants your words, and takes each text as the answer. So list `answers` for a gate that is to approve something.

## Building

Until Beamtalk 0.12.0 is released, this needs a nightly build of it, of 29 December 2026 or later.
`beamtalk --version` shows yours and its day. To get it, [stop the service](#running) if it runs, then:

- **If you install Beamtalk:** `curl -fsSL https://beamtalk.dev/install.sh | sh -s -- --nightly`
- **If you build it from its repository:** `git pull && just dist` there. `just build` isn't enough: it
  leaves the `beamtalk` in `dist/bin` as it was.

```bash
just build
```

Beamtalk 0.11.0 and older refuse to build or run this, and say why. A build of 0.12.0 from before that day is
refused by `just build`, but not by `beamtalk run .`: there you see errors of the compiler, such as
"Map pattern value must be a variable".

**For contributors:** CI takes the newest nightly each time, and also tests main with it once a day. If a check is red that your change
has nothing to do with, look for the issue "The daily run with Beamtalk's nightly failed". Fix it here in a pull request of its own
if the change in Beamtalk was meant, else report it there; other pull requests wait until main is green.

## Testing

```bash
just test
just test-part 2/4  # the second of four parts, as CI runs them on a machine each
just check-cli      # the command in cli/, with its tests and against a real service
just kill-rounds    # kills a real service with kill -9 at random moments; about a minute
just check-permissions    # tries to get past the permissions, with the real CLIs
just check-sandbox        # tries to get out of the sandbox, with the real Claude Code
just check-mcp-servers    # sees that the real CLIs get a worker's MCP servers
```

An IDE can also run a project's tests inside the running system. Those that could harm a real service there, by
its names, its environment or its code, refuse to run beside one and say so; `beamtalk test` has a node of its own. A
new test of that kind is a subclass of `NodeTestCase`.

CI runs the first three on Linux for each pull request. On macOS it runs them once a week, and
by hand with `gh workflow run macos.yml`. A red weekly run opens the issue "The weekly macOS
run failed", or comments on it.

## Running

```bash
FACTORY_ROOT=/srv/my-factory FACTORY_DATA=/srv/my-factory-data beamtalk run .
```

starts the service in the background. Its log is `workspace.log` in the
workspace's directory under `~/.beamtalk/workspaces`.

That one is soon written over, so the service keeps two files of its own in
`<FACTORY_DATA>/logs`, which only you can open:

| File | Holds | Keeps |
|---|---|---|
| `factory.log` | what the service logs, without the requests | 10 files of 10 MB |
| `requests.log` | a line for each request to the dashboard: method, path, status and time | 3 files of 10 MB |

A request that ends in an error is in both. The query of a request, its headers and its body are in neither,
as they can hold tokens. If the files can't be written, the service runs all the same, and
everything is in `workspace.log`.

With settings that can't work, or a data directory that another service is
using, the command exits with status 1 and names a `startup.log`, which holds
the reason. One of them is a `FACTORY_ROOT` without a `factory.yaml` directly in it, such as
the repository that has the definition in `factory/`. A definition that doesn't load doesn't stop the service: `status`
says what is wrong, and it continues once that is fixed. `status` also names, all at once and
before the first task, each variable that isn't set and each program that isn't on the service's
`PATH`: the secrets of the workers that a stage names, the token for a push, the agents' own
programs, and those of the entry and exit checks. It can't see what such a program needs in turn, such as
a Python module, or whether you are signed in; [`willow check`](#all-that-is-missing-at-once) can. You can start tasks all the same: one that comes to
a stage for which something is missing [stops there](#when-something-is-missing). After an edit that is
refused, open tasks continue with the last good definition, but no new task starts.
Give the definition a directory of its own, or at least one without build output or other clones:
all files below it are listed when it is loaded. If that takes more than 2 seconds, `status`,
`start` and the log say so.
A `retry` right after an edit can still use the workers' settings from before it,
for a few seconds.

| Variable | Meaning | Default |
|---|---|---|
| `FACTORY_ROOT` | the factory definition: the directory that has `factory.yaml` directly in it | none: required |
| `FACTORY_LIST` | for [several repositories in one Willow](docs/factories.md): the file that names them, in place of `FACTORY_ROOT` and `FACTORY_PERMISSIONS` | none: one factory |
| `FACTORY_DATA` | full log, working copies, the service's own log and what the definition [imports](#skills-from-other-repositories) | `.factory` |
| `FACTORY_MAX_RUNS` | agent runs at the same time | 4 |
| `FACTORY_MAX_ATTEMPTS` | tries or resumes in a row without a finished step before a task stops and needs you | 3 |
| `FACTORY_MAX_STAGES` | stages of a blueprint that a task enters before it stops and needs you, in case it is looping; a retry allows as many again | 50 |
| `FACTORY_MAX_CHECKS` | [checks](#checks-that-a-stage-has-to-pass) at the same time, of all tasks together | 1 |
| `FACTORY_NICE` | the `nice` value of [checks and setup commands](#the-priority-of-checks): 0 is the normal priority, 19 the lowest | 15 |
| `FACTORY_TASK_TOKENS` | [tokens that a task may use](#a-token-limit-for-a-task) before it stops and needs you, such as `3M` or `500k` | none: no limit |
| `FACTORY_DAY_TOKENS` | [tokens that all tasks together may use](#a-token-limit-for-all-tasks) in 24 hours before no new step begins, such as `20M` | none: no limit |
| `FACTORY_WEEK_TOKENS` | the same for 7 days | none: no limit |
| `FACTORY_PAUSE_AFTER_FAILED` | tasks in a row that failed or got stuck before [no new one starts by itself](#no-new-tasks); `off` for never | 3 |
| `FACTORY_PAUSE_AT_WAITING` | the same for tasks that need you at one time | 5 |
| `FACTORY_PAUSE_ON_RED_MAIN` | whether no new task starts by itself while the main branch is red, and open ones wait for it; `yes` or `no` | `yes` |
| `FACTORY_DEFAULT_HARNESS` | agent program of a worker with a `model` and no `harness` | `claude-code` |
| `FACTORY_DASHBOARD_PORT` | port of the dashboard on 127.0.0.1; 0 for any free one, `off` for none | 8630 |
| `FACTORY_LIVE_PAGES` | Home, the inbox and the task pages update without reloading. Set it to `no` if they say *Not connected* in your browser or network; then they reload every 10 seconds. If a page says that its scripts didn't load, `willow status` says why | `yes` |
| `FACTORY_REMOTE_URL` | the address of the dashboard [on your phone](#the-dashboard-on-your-phone), `https://<machine>.<tailnet>.ts.net` | none: only this machine |
| `FACTORY_REMOTE_LOGINS` | the Tailscale logins that may use it there, with commas between them | none |
| `FACTORY_REMOTE_PORT` | port on 127.0.0.1 that `tailscale serve` passes requests on to | 8631 |
| `FACTORY_PHONE_KEY` | the key that signs [messages to your phone](#messages-to-your-phone) | none: no messages |
| `FACTORY_PERMISSIONS` | file that says [what agents may do](#what-agents-may-do), [where the service may push](#pushing-finished-work), [write to issues](#writing-to-the-tasks-issue), and [which keys and repositories](#what-the-definition-may-use) the definition may use | none: `edit` for all, no pushes, nothing written to issues, any key and repository |
| `FACTORY_SERVER` | the directory of the script that looks after a server: `status` names its warnings, and says what to enter there | none |

Commands go to that service with `--connect`. One that is sent while the service
is still starting waits for it, up to 10 seconds:

```bash
beamtalk run --connect Main main: -- start "Fix the login page"   # prints the task's id and definition
beamtalk run --connect Main main: -- start "Use it in the CLI" --after 12,13
beamtalk run --connect Main main: -- start "Mend the build" --anyway   # also while no new task starts
beamtalk run --connect Main main: -- status
beamtalk run --connect Main main: -- cancel <task>
beamtalk run --connect Main main: -- retry <task>
beamtalk run --connect Main main: -- retry <task> --without 12
beamtalk run --connect Main main: -- answer <task> <gate>@<number> <text>
```

or, from a program or `beamtalk repl`, `FactoryService start:`, `begin:` (which also
says which definition the task uses), `start:after:`, `begin:after:`, `status`,
`cancel:`, `retry:`, `retry:without:` and `answer:gate:text:who:through:opened:`. `beamtalk workspace stop` stops the service.

- **Status** lists what is wrong with the settings or the definition, and every
  open task. A `#held` task waits for a person; its `reason` and `action` say
  why and what to do. `retry` lets it continue, or says why it can't. If nobody
  is signed in to the agent's CLI, no more agents of that kind are started: sign
  in, then `retry` one stuck task, and the others follow. `status`
  itself fails when no service is running, which is also so once it has given up
  after more than 10 crashes in a minute. `beamtalk run .` starts it again.
  A `#silent` task has an actor that didn't answer within 2.5 seconds, so what it does isn't known;
  the others are shown as they are, and continue. Look in the log if that doesn't change.
- <a id="when-something-is-missing"></a>**When something is missing.** If a secret of the
  worker isn't set, or the program of its agent or of a check isn't on the service's `PATH`, the
  task stops and needs you before that stage or check, and `status` names all that is missing for it. What was finished stays, and nothing
  counts as a try. It continues by itself, without a `retry`: within a minute after you installed the
  program, and for a variable or a changed `PATH`, which the service only gets with a restart, right after that restart.
  A secret with the value of a push token in it holds the task in the same way. If a program is
  found but lacks one that it needs in turn (exit status 127), or a setup command does, the task stops and needs you too, but
  needs a `retry` or a restart. A task that an older build let fail for this stays failed.
- **Cancel** stops the agent at once. If that can't be recorded, since the disk is
  full for example, the command says so after some seconds. The task is closed as
  soon as it can be, but continues if the service is restarted before that.
- **One service per data directory**, on one machine. A second one refuses to
  start. The lock of a killed service doesn't get in the way.
- **After a restart**, also after `kill -9`, every open task continues from its
  full log. An interrupted run is resumed if its session is known and the worker
  still has the same agent program, or else entered again as the next try.
- **A busy working copy.** No agent starts while another process, such as the agent of
  a killed service or your own shell, works in the task's working copy. After 30 s
  the task gives up its slot, `status` names the process, and the task tries again
  after a while. That doesn't count as a try.
- **A step can run twice.** The full log says that a step ended, not that it was
  sent. When an agent run, its task or the service dies during a step, the prompt
  is sent again, in the same working copy. A step whose end is in the full log is
  never sent again.
- **Blueprints.** A task keeps the blueprint it was started with; a change to the
  definition only counts for new tasks. A run's time limit (6 hours) and its three
  tries count for each step. Where the way on depends on a judgement,
  the agent is asked in a step of its own and has to pick from a list. Any other
  answer is refused and asked for again; after three refusals in a row the task
  stops and needs you. What agents wrote is quoted as data in later prompts, but an agent can
  still be talked into a wrong choice, so don't take one for a safeguard.
- **One working copy for a task.** All agents of a task work in the same directory,
  one after the other: the one that decides is stopped while a stage of another
  worker runs, and continues in its session after that. The first of them builds the
  working copy with the repositories and the runner's setup commands of all workers
  in the blueprint, so the `requiredRepos` of a worker say what is there for it,
  not what it is kept from. All secrets those setup commands need must be set from
  the start.
- **Answers at a gate.** Only an answer to the question that is open counts. The
  full log keeps it word for word, unmasked, with who gave it and through what; so
  don't put a secret in an answer. From the command line, "who" is the account
  the service runs under, if its environment names it. The agents get the answer in the same words, but it is an
  agent that reads it and picks the way on. The next stage gets it, and so do later ones that declare
  `inputs` or are done by the worker of their scope. A stage without `inputs` further on doesn't
  see it. At the question before a push, any answer but a yes (and a question is none) becomes the output of that stage. `status` shows its choice and its reason
  after that, and `cancel` stops a task that took the wrong one.
- **A gate doesn't hold back an agent with a shell.** Whoever can run commands
  under your account can also run `answer`. An agent with the level `edit` can't.
  One that may run a single test can, since it writes what the test does; see
  [What agents may do](#what-agents-may-do). The full log can't tell such an answer
  from yours.
- **What agents write is in the full log.** For a task with a blueprint, the last
  message of each step is kept, up to 32 KiB, since later stages work from it. If a stage has to end with a `result`, that is kept whole
  as well.
  Values of the secrets that the definition declares are masked in it first. That
  can't know other secrets, such as one the agent read from a file, nor one that the agent
  splits up or encodes, nor a value of fewer than 4 characters. A choice from the list is kept even if it looks like a
  secret, since its words are those of the definition. So the journal's directory
  and files are readable by their owner only (0700 and 0600); a service that finds
  others changes them.
- **Loading a new build** into the running service: enter `:sync` in `beamtalk repl`
  at a moment when no step is about to end. A step that ends while the
  build is loading may not get into the full log, and then its prompt is sent
  again. Each task still ends once. Don't load the compiled files in another way,
  such as with `code:load_binary`: that skips the migration of what the running
  tasks hold, and they crash. If you can't tell when a step ends, stop the
  service and start it with the new build.
  `:sync` also fetches, builds and loads dependencies that changed in
  `beamtalk.toml`, and names them. If one can't be built, nothing is loaded, the
  old code continues, and the error says why.
  The classes are replaced one after the other, so a page that is asked for meanwhile can
  be wrong or fail. Once `:sync` is done, pages are made anew from the full log, and
  open missions and open tasks are read from it again a few seconds later. A task whose agent
  or check is at work does that once it has ended, and then continues from where it was.
  `:sync` doesn't read the definition again: that happens when you change a file of it, or at a
  restart.
- <a id="from-x-beamtalk-to-x-willow"></a>**From `x-beamtalk` to `x-willow`.** Both keys mean the same, but at one place
  only one of them can stand. **Update a running factory before its definition changes over.** One from before `x-willow` doesn't refuse
  the new key: it ignores it without a word, and with it all entry and exit checks, the wait for the
  pull request and what is written to the issue. So load the new build first, then enter `willow check`. It has to have a line such as
  `x-beamtalk, 1 entry check, 3 exit checks (2 run by Willow, 1 on GitHub or GitLab)` below that of the definition; without such a line the factory is still the old one. Then
  change the key, and look again: now it says `x-willow`, with the same numbers. The log has the same line at the start and
  after each change of the definition. Go back to an older build only after the definition has the old key again.
- **When a new build needs a restart.** After a `git pull`, `:sync` is enough, except
  in these cases:
  - A dependency changed, and the service was started with a Beamtalk that can't load
    it. Changed Beamtalk packages need one from commit `f969464` on, changed Erlang
    packages (here only `yamerl`, which `yaml` uses) one from `1a6e639` on.
  - The new build adds a part to the service itself, one that runs all the time.
    `:sync` loads its code but doesn't start it, as with the file described under
    [How a program finds the service](#the-dashboard).
  - The service was started by a build from before [imports](#skills-from-other-repositories)
    and the definition is to import something. It runs on without a restart, but refuses
    such a definition and says that it needs one.
  - It is the same for a definition with [plugins](#plugins-for-claude-code). One that named
    some while an older build ignored them gets them when you next change a file of it.
  - It needs a newer Beamtalk than the one that the service was started with. `:sync` says so and loads
    nothing. Stop the service before you [install the newer one](#building).
  - A setting or its default changed: the variables and the permissions file are read at the start.
  - <a id="agents-0-6"></a>The service was started by a build with `agents = "0.2.0"` in its `beamtalk.toml`, and the new one
    has 0.6.0. A class got another name with that, and `:sync` needs over a minute until all have the new one.
    A task that works in that time can fail, so don't use `:sync` here.
  - <a id="agents-0-7"></a>The service was started by a build with `agents = "0.6.0"`, and the new one has 0.7.0. `:sync` wasn't tried
    with it while agents work, and one that works at that moment could fail its step.
  - `:sync` refuses, and its error says that a restart is needed.

  To restart, enter `beamtalk workspace stop` between steps, then `beamtalk run .`
  with the same variables. Open tasks continue. One that was stuck in between needs a
  retry. Pages that are open stay, say *Not connected*, and continue automatically once the service is back.
- **Going back to an older build.** One from before [`keys` and `reads`](#what-the-definition-may-use) doesn't start with these
  in the permissions file: take them out first. One from before `keys` with a colon needs them as a list. Files of tasks with a blueprint have format 2.
  A build from before blueprints doesn't start with one in the full log
  directory: finish or cancel those tasks, and move their files away first. Files of
  tasks that wait or have waited for others have format 3, and the same goes for those
  and a build from before `--after`, which would otherwise start them at once. Files of
  tasks with exit checks have format 4, as an older build would leave the checks out, and
  those of tasks that wait for their pull request format 5. Files of tasks with
  [entry checks](#checks-before-a-stage-begins) have format 10, and those of tasks whose stages have a
  `result` format 12. Files of tasks whose stages wait for a part of the pull request only have format 16, those with
  [approvals](docs/definition.md#approvals) format 17, with a wait for the main branch after the merge format 18, with `startTask` format 19,
  with `updateBranch` format 20, those of a [named factory](docs/several-factories.md) format 21, with [several waits, `host-approvals` or `host-rules`](docs/definition.md#one-after-the-other) format 22,
  with the exit check `issue` or `commits` format 24, with [a draft at first](docs/definition.md#a-draft-at-first) format 25, and with
  [one conversation for several tries](docs/definition.md#one-conversation-for-several-tries) format 29. The start of [a stage that only waits](docs/definition.md#a-stage-that-only-waits) is in records of format 30. Files of tasks that can [skip a stage](docs/definition.md#skipping-a-stage) have format 33. The way from an approval back to [one part of its stage](docs/definition.md#approvals) is in a record of format 34. Files of tasks that [wait for the review of somebody named](docs/definition.md#a-review-that-has-to-come) have format 36. Files of tasks whose definition has [a way without a `result`, or a result in `otherwise`](docs/definition.md#five-stages), have format 47. All
  other files keep format 1. In any file, what you [told a task](#telling-a-task-something) is in
  records of format 6 (and 23 once it is handed to an agent at work), what you [asked about one](#asking-about-a-task) in records of format 7, that you wanted one to
  [stop](#pausing-after-a-stage) in records of format 8, and that you [sent one back](#going-back-to-a-stage) in
  records of format 9. What the issues of a task are about is in records of format 15. That a check failed again without a
  new commit is in records of format 26, and so can be the first failure after you tried again. A failed entry check is in a record of format 27. That
  [Willow asked whether to merge](#let-willow-merge), and what came of it, is in records of format 28, and that it merged
  [without your yes](#let-willow-merge) in records of format 31. That several people are asked anew about [another commit](docs/definition.md#approvals) after one of them has said yes is in a record of format 51. An older build doesn't start with one of those in the journal directory, and says
  which task it is. So before you go back, finish or cancel each such task, stop the service, and move its file out of
  the journal directory; the newer build can read it again later. `grep -lE '"v":([6-9]|[1-4][0-9]|5[01])' *.jsonl` there lists them.
- **Damaged full logs.** Lines that can't be read are moved to
  `<task>.jsonl.corrupt`. If that is more than a last line that was cut off, they
  may have said that work was done, so the task stops and needs you: look at the file, then
  delete it and retry the task, or cancel it. A file that starts with an unknown
  format (its `v`) is left as it is, and `status` names it.
- **Skills** are written into the task's working copy, next to the
  checkouts and not into them, so they don't show in a checkout's `git status`:
  `.factory-skills` for Claude Code, `.agents/skills` for Codex. Each agent start
  writes them afresh, and deletes everything else in `.factory-skills`. A skill for
  Claude Code that has `allowed-tools` or `hooks` loads, but below the level `all` Claude
  Code refuses to use it.
- **Secrets.** Refer to a secret by name, as `${NAME}`. An agent gets those of its
  own worker. It can't have the name of a variable that programs need, such as
  `PATH` or `HOME`. It doesn't get any other secret that the definition declares,
  so a worker that needs one has to declare it too, also if that is the key its
  CLI signs in with. All of them are masked in the full log and the
  log, except values of fewer than 4 characters. What you type is not masked: a
  secret in a prompt or in an answer stays in the full log. Values written out in the
  `env` or `headers` of an MCP server are masked in the full log and the service's log. Those
  in its `args` are not: if the agent repeats one, it can end up in there.
- **An agent's environment** holds its worker's secrets and these variables of the
  service, if they are set: `PATH`, `HOME`, `LANG`, `LC_ALL`, `TERM`, `TMPDIR`,
  `TZ`, `USER`, `LOGNAME`, `SHELL`, `SSH_AUTH_SOCK`, `CLAUDE_CONFIG_DIR`,
  `CODEX_HOME`, `HTTPS_PROXY`, `HTTP_PROXY`, `ALL_PROXY` and `NO_PROXY` (also in
  lower case), `NODE_EXTRA_CA_CERTS`, `SSL_CERT_FILE` and `SSL_CERT_DIR`. Anything
  else that an agent or an MCP server needs goes under the worker's `secrets`,
  even if it is no secret, such as the settings for another API provider. The one exception: Claude
  Code also gets `CLAUDE_CODE_OAUTH_TOKEN`, the key that `claude setup-token` makes for a machine
  without a browser, unless the definition declares it for another worker. It is masked like a secret.
  Duo gets fewer of them, and `GITLAB_HOST` and the like; see [GitLab Duo](#gitlab-duo).
- **MCP servers.** `${NAME}` in one of a worker's `mcpServers` stands for the value of a variable
  in the agent's environment. If a server isn't there when the agent starts, because it
  can't be reached or refuses the key, the task stops and needs you at its first step, and `status`
  says which server it is. By then at most one request went to the model. Fix it and
  retry the task. If the key in the service's environment was wrong, start the service again with the
  right one: the task then continues by itself. Checked with Claude Code 2.1.358 and Codex
  0.180.0, by `just check-mcp-servers`.
  `SSH_AUTH_SOCK` is only there with the level `all`. Below it, Codex gets a
  `CODEX_HOME` and a `TMPDIR` of its own; see [Codex](#codex).
- **An agent can read files.** It runs as the service's user with that user's
  `HOME`, which is how Claude Code and Codex find their login. So it can read what
  lies in there, such as SSH keys and other logins, and any `.env` file that this
  user can read.
- **Setup commands and git** don't get the service's environment, only the
  secrets of the workers whose setup it is and these variables: `PATH`, `HOME`,
  `LANG`, `LC_ALL`, `TERM`, `TMPDIR`, `TZ`, `USER` and `SSH_AUTH_SOCK`. So a clone
  signs in with what git finds under `HOME`, such as a credential helper or an SSH
  key. A login never gets into the clone's `.git/config`.
  Your git hooks don't run then, and none are copied from a template directory. The
  clone is made with `core.autocrlf=false`. Commits that setup commands and agents
  make in it aren't signed with your key and don't run your hooks, but have your name
  as their author; hooks that a repository sets up itself do run. The same goes for
  submodules and other repositories that they make. For that `GIT_TEMPLATE_DIR` names a
  template of the factory, so `git init --template` still works, but
  `init.templateDir` has no effect.
- **Nothing is deleted by itself.** The full log, the sessions of the agents and the working copy of a task stay after it
  is over, whatever the outcome, until you [delete the task](#deleting-finished-tasks).

### Skills from other repositories

A factory can use skills that are kept in another Git repository. Add a file
`imports/<alias>.yaml` to the definition:

```yaml
source: acme/skills@4b825dc642cb6eb9a060e54bf8d69288fbee4904
skills:
  include: [draft-adr, "review-*"]
```

Every worker then has these skills, in Claude Code and in Codex. The skills of the
repository are its folders `skills/<name>/`; if they are below another directory, name that
with `path`. [ofs' README](https://github.com/jamesc/beamtalk-ofs#importing-skills) has all
rules for the file.

- **The commit is written out in full**, 40 digits. A tag or a branch is refused: it can
  move, and then your agents would be told something else without an edit of yours. To
  update, write another commit.
- **The service fetches it**, with the login of your own git settings, as for the clones of
  tasks. A host other than GitHub goes in front, as `gitlab.example.com:acme/skills@...`.
  Until it is there, and also if it can't be fetched, `status` says so, no new task starts,
  and open tasks continue with the last good definition. The service tries again by itself.
- **It is kept** in `<FACTORY_DATA>/imports`, so that neither a restart nor an earlier commit
  needs the network. You may delete that directory when you like: what is still in use is
  fetched again.
- **If a name occurs twice**, a worker's own skill is used before one of the factory's
  `skills/`, and that before an imported one. Two imports with a skill of the same name are
  refused; leave it out of one of them with `exclude`.
- **Which repositories** a definition may import from, you can say with [`reads`](#what-the-definition-may-use) in your permissions.
- **Read what you import.** A skill tells your agents what to do. The service takes only
  files from the repository and runs nothing in it, but an agent may run a script that comes
  with a skill, as far as its [permissions](#what-agents-may-do) allow. Those are not widened
  by a skill: below the level `all`, Claude Code refuses to use one with `allowed-tools` or
  `hooks`, like your own.
- A skill with a symbolic link or a submodule in it is refused, and so is a repository of
  more than 50 MB or 10,000 files. A file in Git LFS comes as its pointer only.
- Only skills can be imported. [Plugins](#plugins-for-claude-code) come in another way. `OfsCheck`, for the CI of a definition,
  has no network: it checks the file but not whether the repository has the skills.

### Plugins for Claude Code

A worker with Claude Code can have plugins from other Git repositories. The Open Factory Spec
has no plugins, so they go under `x-willow`. `factory.yaml` says which there are, and each
worker which it has:

```yaml
# factory.yaml
x-willow:
  plugins:
    dev-workflow: acme/plugins@4b825dc642cb6eb9a060e54bf8d69288fbee4904
    review:
      source: acme/tools@4b825dc642cb6eb9a060e54bf8d69288fbee4904
      path: plugins/review    # where the plugin is in the repository, if not at its root
      skills: [read-diff]     # only these of its skills
```

```yaml
# workers/<name>/worker.md
x-willow:
  plugins: [dev-workflow]
```

**Other runtimes ignore the field.** The definition loads there, but its workers don't have the
plugins' skills.

The commit, the fetching and the cache are as for
[imported skills](#skills-from-other-repositories). The agent never gets the repository, but a
copy that the service makes of what is known to be harmless:

| In the plugin | What the worker gets |
|---|---|
| Skills | yes. Below the level `all` without `allowed-tools`, which would let a skill widen its own permissions |
| Agents | yes. Each can do no more than the worker itself; `permissionMode`, `hooks` and `mcpServers` are taken out |
| `scripts/` | yes, for the skills. Whether an agent may run one is up to its [permissions](#what-agents-may-do) |
| MCP servers | no. List those you want under `mcpServers`, so that the definition shows them |
| Hooks | the plugin is refused below the level `all`: a hook could approve what the agent wants to run |
| Commands, language servers, output styles, `bin`, settings and the like | the plugin is refused |
| Anything else, such as documentation | no |

- **`status` says what was left out**, in lines that begin with `note:`. There is nothing to do
  about them. A plugin that is refused is a problem of the definition, and the last good one
  stays in use.
- **Its skills are called `<plugin>:<skill>`**, with the name from `factory.yaml`. If the worker
  has a skill of the same name itself, only the long name reaches that of the plugin.
- **An agent may name another model** than the worker's, and then uses that.
- A worker with Codex and plugins is refused.
- **Read what you add**, as with imported skills: its texts tell your agents what to do.

### A to-do list from Claude Code

With this in the head of a worker's file, its agent is asked to keep a list of its steps, which you see
while it works. It is off by default:

```yaml
# workers/<name>/worker.md
x-willow:
  toDoList: true
```

- The factory then sets `CLAUDE_CODE_ENABLE_TODO_TOOLS=1` for the agent, and adds one sentence to the prompt of
  each stage's work. Turns that only choose the way on don't get it. The agent may still decide
  that a small task needs no list.
- It costs some tokens: each change of the list is a call of a tool.
- It has no effect on Codex, which tells its plan without it, and starts with the next run of an agent.
- **An older factory refuses the field or ignores it,** the latter if it doesn't know [`x-willow`](#from-x-beamtalk-to-x-willow). If it refuses the
  definition, open tasks continue with the last good one, and no new task starts. So take the new version first, and take the field out before you go back. `:sync` is enough for the new
  version, if the service was started with a Beamtalk that can load a changed package (see [Running](#running)).
  Other runtimes ignore it.

### The command `willow`
<a id="the-command-factory"></a>

A short command for the same things, from any folder. It needs Erlang on the `PATH`. `factory` is its older name, and stays:
both do the same. The texts of the service say `willow`, so after a `git pull` install the command again if you don't have that name yet.

```bash
just install-cli                    # builds it for ~/.local/bin, as willow and as factory
willow start "Fix the login page"
willow start "Use it in the CLI" --after 12,13    # once those two are merged
willow start "Try the new parser" --tokens 3M     # with a token limit of its own
willow status                       # how many things need you, problems, and every open task
willow status 1                     # all about one task, also which commands weren't allowed
willow status --all                 # also the finished tasks, 25 at a time
willow check                        # what tasks need of this machine, and what is missing
willow check --definition factory   # whether the service could use the definition in that folder
willow check --environment          # make a working copy as for a task, and say what is missing in it
willow pause                        # no new task starts by itself; open ones continue
willow resume                       # they start again
willow start "Fix it now" --anyway  # start one while new tasks are paused
willow budget                       # the tokens that all tasks used, and their limit
willow budget --more 10M            # so many more at once, for all of them
willow review                       # what the last ten finished tasks have in common
willow review --since 7d            # the same for all that ended in the last 7 days
willow watch                        # a line for each new thing; with a task until that has finished
willow diff 1                       # what was changed in its working copy, also once it has finished
willow approve 1                    # shows the question, asks, then answers "approved"
willow revise 1 "keep the old greeting too"
willow answer 1 "yes, but only the first one"
willow cancel 1                     # stop it for good; it stays to look at
willow retry 1                      # stuck: try again; paused: continue
willow seen 1                       # a failed task: take it off the inbox
willow tell 1 "keep the old column"       # its agents get this, also while they work
willow ask 1 "what is left to do?"        # an agent of its own answers from the task's full log
willow stop 1                       # pause it after its current stage; with --now at once
willow back 1 build "the dates are wrong"   # a stuck or paused task: do this stage again
willow retry 14 --without 12        # continue without task 12
willow retry 14 --tokens 2M         # add 2 million tokens
willow retry 14 --commit 1f0c5a77b2de   # take the commits of others in GitLab Duo's branch up to this one
willow open 1                       # its page of the dashboard in the browser
willow remove 1                     # delete a finished task and its files for good
willow remove --over 7d             # and all that finished 7 days ago or earlier
willow automation                   # what starts by a schedule, when next, and how it stands
willow automation run weekly-review # now; `off` and `on` stop its schedule and go back to it
willow phone                        # which phones get messages, and how to add one
willow phone test                   # send a test to them now
willow image build                  # the image for agents in containers, see below
```

**Three names mean more than they say**, and stay since scripts use them:

| Command | What it does | On the pages |
|---|---|---|
| `willow retry` | Lets a task that needs you go ahead. A stuck one tries again what went wrong, a paused one continues with the next stage, and with `--tokens` one at its token limit gets more. | *Try again*, *Continue*, *Add tokens* |
| `willow stop` | Pauses a task after its current stage. Nothing is cut off, and `willow retry` continues it. With `--now` it [ends what runs](#pausing-at-once). To end a task for good, use `willow cancel`. | *Pause after this stage* |
| `willow remove` | Deletes a finished task with its full log, the sessions of its agents and its working copy, for good. An open one has to be cancelled first. | *Delete* |

- **Which service it uses.** The one whose data directory `--data` or
  `FACTORY_DATA` names; else the one whose project folder you are in; else the only
  one that runs. If several are left it lists them and does nothing. It talks to the
  dashboard's port, so it can't reach a service with `FACTORY_DASHBOARD_PORT=off`;
  there the longer form above still works.
- **With [several repositories in one Willow](docs/factories.md)**, `--factory <name>` says which one is meant, and `willow factories` lists them.
- **A text that an open task has already** starts nothing until you say yes.
- **`cancel`** can't be undone, so at a terminal it shows the task and asks first.
- **`remove`** can't be undone either. It always asks, so in a script it needs `--yes`; see
  [below](#deleting-finished-tasks).
- **`--after` and `--without`** are explained [below](#a-task-that-waits-for-others). A
  service of an older build doesn't know them: then nothing is started or changed.
- **In a script** nothing is asked. `start` then refuses such a text unless there is
  `--again`, and an answer needs the number of its question, as in
  `willow approve 1 --question 8`, so that it can't answer a later one.
- **`--json`** gives JSON instead of text, one object, or with `watch` one on each
  line: first the tasks as they are, then each new record of the full log. What goes on right
  now isn't in it; ask `status --json` for that.
- **Exit codes:** 0 done, 1 refused or failed (`watch` with a task: it ended, but
  not as completed), 2 wrong usage, 3 no service is running, 4 it is not known
  whether it was done, so look before you try again.
- `watch` waits up to a minute for a service that starts again.
- Control characters in what agents wrote are replaced before they reach your
  terminal.

**What goes on right now.** `watch` also has a line for each step of an agent and for what it
says, and `status` has the step under way, for how long, and the last message. While a
check runs, `status` shows for how long, its time limit and the last line of its output, and `watch`
with a task adds its output. After a check that did not pass, `watch` repeats the last 5 lines that it printed:

```text
12  14:05:09 edits `src/login.bt`
12  14:05:31 runs `just test`
12  14:07:02 says: All tests pass. I'll commit it.
12  runs the exit check `just ci`, stage build
12  | Compiling 42 files
12  exit check `just ci` failed with exit status 1
12  | error: src/login.bt:12 is broken
```

- **Shown of a step:** the tool and the one thing it is about, such as the file, the first line of
  the command, or the address without its query. Never shown: the text of an edit, what a file has in it, and what a
  tool that the factory doesn't know was given or answered. What a command printed is shown only in [the log on the page](#the-log-on-the-page-of-a-task).
- **The agent's to-do list** is above its steps if it keeps one: up to 20 entries, with what is done
  and what is under way. Codex tells its plan by itself. Claude Code has tools for such a list, but by default
  only with older models. A worker can [ask for one](#a-to-do-list-from-claude-code).
- **Secrets** that the definition declares are masked before anything leaves the run or the
  check. A line of output shows once it is complete, since half a secret can't be recognized. What
  looks like a password in a command, such as `TOKEN=...` or `--password ...`, is left out as well. A secret that nobody
  declared may still be seen in what an agent says or a check prints.
- **It isn't in the full log.** What the agents do is [kept in their sessions](#what-is-kept-of-an-agents-work); this is only a look. There are at most the last 8 steps and
  the last 20 lines of output, each cut to a fixed length; the log on the page has more. After a restart of the service it begins anew.
- **It is a look and no record.** An agent or check that says a lot isn't slowed down;
  you then see only some of it.

### The exit checks on the page of a task

*Exit checks of ready* is the list of what has to be right before the task leaves its stage, in the order in which it is
looked at and with the names that *Setup* has. Behind each stands *passed*, *failed*, *to come*, or what is going on: a
command is *running*, and for GitHub or GitLab it says what is missing, such as *Waiting for 1 approval of !41 on GitLab,
for 3 min*, with the link. An approval that you give in Willow is the last line. While the agent still works, the list is
folded.

### The log on the page of a task

Under *Right now* the page of an open task has a log in
the order in which things happened: what the agent says, each command after a `$`, and what it read or changed with the
number of lines. What is running is its last line, with for how long; if nothing was heard of the agent for a minute, *silent for 2 min* stands above it. Its to-do list is one line above, *3 of 5 to-dos*, that opens to all of it. A check scrolls there in the same way. A
line with the stage and the agent begins the next part. When a stage has ended, its log stays until the next one has more to show.

- **What a command printed is shown too:** its last 5 lines, and with a click up to 200 lines or 8 kB. That can be anything that a program
  prints. Everybody who may open the page sees it, also with one of the [logins for a phone](#the-dashboard-on-your-phone).
  What is in a file, and what other tools answer, is not shown, only how many lines it was.
- **Claude Code gives the output of a command only once the command has ended,** and Codex is read in the same way. Until then the last line says for how long it has been
  running. A check shows its lines as they come.
- **Secrets** that the definition declares are masked, and so is what is shaped like a key. *A line is left out here* stands where a line may have a part of a
  secret in it, for example because the output was cut off in the middle of one. Now and then that hits a harmless line. A secret that nobody declared and that looks like nothing
  special can still be seen.
- **This log is only in memory:** 500 entries or 256 kB for each task, then the oldest go, and the log says so. It is gone when the task ends or the service restarts.
  What an agent did is [kept on the disk too](#what-is-kept-of-an-agents-work).
- **It scrolls** and follows the newest line. If you scroll up it stops, and what you read stays where it is; *To the newest*
  goes on. What is running then stands above the log. *Larger* gives it most of the window. With `FACTORY_LIVE_PAGES=no`, or without JavaScript, the page shows the last 15 entries
  and reloads every 10 seconds.

### What is kept of an agent's work

For each try of a stage the service writes down what its agent did, the *session*, in the same form for Claude Code and Codex, also if it works in a container.
Each session has a page. To open it, click a stage in the bar, *The coder's session* on the page of the task (*Session* below a result in *What happened*),
or the agent in the full log. If one agent did several stages in one session, they are on one page, and each stage links to its prompt.

- **On the page** you see messages with their headings, lists, tables and code, each command with the first and last lines of its output, a change in colour, the calls that were
  not allowed with a way from one to the next, and the result at the end. *Search* finds a text. The time beside an entry is a link to it, to send to somebody.
- **A long session is shown in parts** of at most 200 entries. While the agent works, the page starts with the newest part. New entries are
  added as they come. With `FACTORY_LIVE_PAGES=no` the page reloads every 10 seconds.
- **A session of GitLab Duo on GitLab** has a page too, with [a copy](docs/definition.md) from the end of its last round and a link to the one on GitLab.
- **An agent that ran before Willow recorded sessions has none.** The page says so and shows its messages from the full log.
- **Output is shown as it was printed.** Rows of a table and lines of more than 160 characters scroll sideways. Output that is mostly not text is one line that opens to the raw content.
- **For programs** the same is at `GET /api/tasks/<task>/sessions` of [the dashboard](#the-dashboard).

What is kept:

- **What is in it:** the prompts it was given, what it said, each command with all its lines and what it printed, the lines of a file that it
  changed, the commands it was not allowed to run, where a step ended, and why the agent program ended if it failed.
  Of a file that was only read there is the name and the number of lines, and of any other tool only its name.
- **Where:** in `sessions/<task>` in the data directory, a file for each. Only the user that the service runs as can read them (0700 and 0600).
  An agent that works outside of a container runs as that user, so it can read and change them like all else there.
- **It stays until you [delete the task](#deleting-finished-tasks).** `willow remove` deletes it with the task, and nothing else does.
- **There can be private text in it.** The same is masked as in the log on the page, before anything is written: the secrets that the definition
  declares, and what is shaped like a key. Any other private text, such as the data of a customer in a file that was changed or in what a
  command printed, is in it as it was. If that must not stay, delete the task.
- **Limits:** 10 MB for one try and 50 MB for one task. Then the log ends and says so; the agent goes on. Of one output the last 32 kB are kept, and of
  one change or prompt the first 32 kB. If the agent does more than can be written down, or the disk is full, the task goes on
  too, and the log says that some entries are missing.
- **Not in it:** questions that you [ask about a task](#asking-about-a-task), and tasks from before this version. A task that is open during the
  update has it from the next try on.

### All that is missing, at once

`willow check` lists, before the first task, all that tasks need from this machine and from the
service, each with whether it is there, and then what to enter for the rest:

```text
definition   demo, 4 stages, 4 workers                        ok
             x-willow, 0 entry checks, 1 exit check  ok
permissions  /srv/permissions.yaml                            ok
keys         DEMO_PUSH_TOKEN  to push to acme/app             not set
             LINEAR_KEY  worker 'coder'                       ok
programs     claude  worker 'coder'                           ok
             just  exit check of stage 'build'  ok
sign-in      claude  worker 'coder'                           signed in
needs        python3 -m pip show PyYAML  worker 'coder'       failed
               WARNING: Package(s) not found: PyYAML

2 things are missing. Tasks can start, but not get past where they need them.
  1. python3 -m pip install PyYAML
  2. in the terminal of the service: export DEMO_PUSH_TOKEN=…
  3. there: beamtalk workspace stop && beamtalk run .
```

The service does the looking, since its environment is the one that counts. So it has to run; it does so with
keys missing too. Only names of keys are shown, never a value. The exit code is 0 if all is there, else 1.

- <a id="check-the-environment"></a>**The setup commands:** `willow check --environment` makes a working copy as for a task: it clones the repositories, runs the
  setup commands with the keys that they get for a task, and deletes the copy at the end. It says how long that took, or shows what the failed command printed.
  - **Programs:** it looks in the copy whether the program of each entry and exit check is there, and of each command that you allow an agent. It runs none of them.
    For `python -m flake8` it asks Python whether it has the module.
  - **Hints:** commands between backticks in the repository's `AGENTS.md` and `CLAUDE.md`, and those in its CI configuration (`.github/workflows`, `.gitlab-ci.yml`), that
    aren't in the environment or that no agent may run: *The CI runs flake8. It isn't in the environment, and no agent may run it.* Each says what to do if a
    task needs the command. If none does, there is nothing to do, and a hint doesn't change the exit code. A tool that an allowed command or a check runs from the project's own environment
    is no hint: `.venv/bin/python -m pytest`, `node_modules/.bin/eslint`, `npx eslint`, `poetry run`, `uv run` and `bundle exec` count for `pytest`, `python3 -m pytest` and so on, whichever form
    `AGENTS.md` has. The agent is told so before it begins: *Here `pytest` is `.venv/bin/python -m pytest`*. The files are read as text, so it can miss a command, or name one that no task needs.
  - **By itself:** the service does the same once after the setup commands, the image or the repositories of the definition have changed. If no copy could be made, that is
    in the inbox until a check succeeds. The first definition that it sees is only noted.
  - **After an update** of Willow from a version without this check, restart the service once: `:sync` doesn't start the part that checks.
- <a id="check-a-changed-definition"></a>**A definition that you have changed** but not taken into use: `willow check --definition <folder>` says whether the service could use it, with its agent programs, your permissions and the
  imports that it has, and lists all problems. It only reads, starts nothing of it, and the service goes on with its own. The exit code is 0 if it could, else 1. So it can also be a check of a stage
  whose agent changes a definition. In a container there is no way to the service, so it can't be one there.
- **The second line** says which key the definition uses for [what Willow adds to the spec](#from-x-beamtalk-to-x-willow), and how many checks were
  found under it, those that wait for a pull request included.
- **Signed in** is what the agent's own program says (`claude auth status`, `codex login status`), with
  the keys of the worker. It doesn't try whether that login still works. GitLab Duo can't be asked, so it is *not known* there.
- **Push** asks GitHub the first question of a `git push`, with the token, for each repository that a
  worker with `factory-push` can push to. Nothing is pushed. Whether the token may also open pull requests can't be asked that way.
  GitLab is asked the same, and also whether the token has the scope that a merge request needs.
- **Needs** are commands of your own that succeed if the machine has what a worker needs. The head
  of the worker's file names them:

  ```yaml
  # workers/<name>/worker.md
  x-willow:
    needs:
      - run: python3 -m pip show PyYAML
        fix: python3 -m pip install PyYAML   # may be left out; it is only shown, never run
      - run: just check-tools
  ```

  Each `run` needs an entry for that worker in your [permissions file](#what-agents-may-do), as an exit check
  does. Without one it isn't run, and the list says which entry to add; the definition is not refused
  for it. It is words with one space between them and no quotes, as no shell reads it: put what needs
  more into a script or a recipe. It runs in the directory of the definition, without any secret, for
  30 seconds at most. **An older factory refuses `needs`,** and the definition with it, or [ignores all of `x-willow`](#from-x-beamtalk-to-x-willow), so take the new version first.
- **Permissions** has a second line if the file was changed after the service started: *changed*, or *changed, invalid* with what is wrong in it.
- **Commands** are those that the instructions of an agent name and that it may not run. It looks at what stands between backticks in `worker.md` and
  in the `prompt` and `outputs` of its stages, such as `python -m flake8`, for agents with Claude Code. This is a hint and nothing is missing for it, as instructions can also
  name what somebody else runs. Under it is the line for the permissions file.
- **What it doesn't do:** it installs nothing, changes nothing, and doesn't run the entry and exit checks themselves.
  It looks only when you ask. No task waits for a command under `needs`.

### Telling a task something

You can tell a task something at any time before its end: while its agent works, while it waits or is
queued, and while it stops and needs you. Use *Add an instruction* on its [page](#the-dashboard), the JSON API, or

```bash
willow tell 18 "Keep the old column."
```

It is recorded at once, word for word, with who said it and through what. The command says from when it counts, and
the task's page whether it still waits, whether the agent at work has read it, or which stages' agents have it:

- **An agent at work reads it between two of its tool calls,** if its agent program can do that. Claude Code can. It goes
  on with its step, and you wait for nothing.
- **Codex and GitLab Duo take nothing while they work.** Then, and also if the step ends before the agent has read it,
  the same agent gets one more turn for what you said, before the
  stage's checks and what comes after. It gets it in one of the two ways and never in both.
- **Every later step that does a stage's work gets it too.** No step is cut off for it. A stage that holds other stages, or that pushes, has no
  agent for that; there the next stage gets it. If no stage follows, no agent does.
- **All that waits goes along in one step**, so ten instructions while Codex works are one more step and not ten. That step
  has the time limit of any other, and takes no place of its own in `FACTORY_MAX_RUNS`.
- **It is no answer at a gate**, whatever it says. The question stays open, also the one before a push. The agent that
  chooses how the work continues doesn't get it either, so "skip the review" doesn't change the way.
- **It gives no permission.** What an agent may do is only in your permissions file.
- **A stuck or paused task stays stuck or paused** until you continue it.
- **Each time that an agent gets it is in the full log**, before it is sent, and for one that reaches an agent at work also when that
  has read it. After a crash in the middle of a step that step is
  sent again with all that you said, and then there are two such records.

One instruction can have 32 KiB, and all of a task 64 KiB. The full log keeps them unmasked, so don't put a
secret in one. As with answers at a gate, a program that runs under your account can send one too.

### Asking about a task

You can ask something about a task at any time before its end, also while it waits at a gate or stops and needs you.
Use *Ask about this task* on its [page](#the-dashboard), the JSON API, or

```bash
willow ask 18 "Why did it go back to the build?"
```

An agent that is started only for this reads the task's full log and answers, usually within a minute. The command
waits for the answer, and ends with exit code 1 if there is none. The answer also shows on the task's page.

- **Nothing about the task changes.** The agents at work don't hear of it and aren't slowed down, an open question stays
  open, and a stuck or paused task doesn't continue. To change something, [tell the task](#telling-a-task-something).
- **At a gate that asks for a decision** a question may also come as the answer, on each way that an answer
  can: it is then asked like this, and the gate stays open. `willow answer` shows the hint and what the agent says, and ends
  with exit code 1, since nothing was decided. You can type one where `willow approve` asks `[y/N]` too.
- **It knows what the full log has**: the request, the stages, what each agent said at the end of a step, checks,
  answers at gates, and how the task stands now. It doesn't see what the agent at work does at that moment, or the files. Of a
  very long full log it gets the newest part. Much of it is what agents said of their own work, so an answer can be wrong too.
- **It can only read.** It has the agent program, the model and the sign-in of the task's worker, but the level `read`, whatever your
  permissions file says, and an empty directory instead of the task's working copy. So the worker's agent program has to be
  `claude-code` or `codex`; the others can't be held to reading.
- **Its tokens count for the task**, in a line `(questions)` of their own. It doesn't count for `FACTORY_MAX_RUNS`, but there is
  only one question at a time for each task, and it ends after five minutes.
- **After a crash** it is sent once more, and the full log has a record of each time. If that is cut off too, the
  question has no answer, and you can ask again. If the task ends first, the question stays without an answer.

A question can have 8 KiB. The full log keeps it and the answer, so don't put a secret in it.

### Pausing after a stage

`willow stop 18` pauses a task after its current stage, so that you can look at what is there before it
continues. *Pause after this stage* on its [page](#the-dashboard) and the JSON API do the same.

- **Nothing is cut off.** The stage ends as it always does: with its checks, its push and its gate, if it has them. The
  way on is chosen too. Then the task stops and needs you before it enters the next stage, or if there is none, before it ends. If it hasn't
  entered its first stage yet, it stops and needs you before that.
- **It then waits in your inbox**, and has no agent and no run slot. `willow retry 18` or *Continue* lets it
  continue, and `willow cancel 18` ends it.
- **It counts once.** After that the task runs to its end, unless you say it again. `willow stop 18 --withdraw` takes it back.
- **A stage with stages in it** has several places to stop: the next one counts.
- The full log has who wanted it and who let it continue, and it holds after a restart too.

#### Pausing at once

`willow stop 18 --now` ends the check that is running, or the agent's turn, and pauses the task there. The other tasks go on.

- **`willow retry 18` or *Continue*** lets it continue. A check that was ended runs again from its start, and an agent goes on in
  its session. It doesn't count as a failed attempt.
- **What the check started ends too.** Some processes get up to 2.5 seconds for it. What the check had written to the working
  copy stays.
- **A push that has begun** comes to its end first, and so does a change of an issue.
- **With an open question** the task pauses once that is answered: nothing runs until then.
- **A stuck task** is refused, since nothing of it runs.

`beamtalk workspace stop` ends the running checks of all tasks too, within about 3 seconds, and the next start runs them again. A
process that a check has put into a session of its own (`setsid`) goes on after that. On Linux the service ends it when
the check runs again; on macOS you have to end it yourself.

### A token limit for a task

Without a setting nothing is limited. With `FACTORY_TASK_TOKENS=3M` in the service's environment, or
`willow start "…" --tokens 3M` for one task, whose number then counts instead, a task may use so many tokens:

- **What counts** is everything but what is read from a cache, which costs far less: the steps of all its
  agents, [the foreman's checks](#a-result-for-each-stage-checked-by-the-foreman) and the answers to questions about it.
  It is the same number that `tokens:` of a mission is about.
- **From 80 % on** `willow status`, the task's page and the inbox say so. Nothing stops yet.
- **When they are used up** no step of an agent and no check of the foreman begins, and the task stops and needs you. A step under
  way may still end, and use up to a quarter of the token limit more. If it needs more than that, the service ends it: what it has
  committed and changed stays in the working copy, and with more tokens the agent continues in the same session. What costs no tokens continues: exit
  checks, gates and pushes. Questions about the task are still answered.
- **It then waits for you,** and shows what the tokens went to: by stage, and by why the work came back, such as a check
  that failed or a review. `willow retry 14 --tokens 2M` gives it 2 million more from then on, and so does the
  inbox. Or cancel it. A plain `retry` only has it stop again.
- **You can give it more before that,** with the same command; its work continues meanwhile.
- **Ending a step** needs an agent program that says what it uses while it works. Claude Code and Codex do. What Claude Code has
  written itself is only known at the end of a step, so there it comes a little later. With any other agent program, steps end by
  themselves, whatever they use, and so do the foreman's checks and the answers to questions, which are short.
- **If an agent didn't report its usage,** the numbers say `at least`. That turn is then not limited.

A definition can lower the setting, for whoever uses it, but not raise it. Its number is in digits:

```yaml
# factory.yaml
x-willow:
  tokens: 3000000
```

A factory from before this refuses such a definition, so update the factory first.

The count comes from the task's full log, so it survives a restart. How much to allow depends on your
tasks: look at the tokens on the pages of a few that went well, and take about three times that. In a first trial with a real
project one task had used about 600,000 when it was at its stage `code` for the third time (11 million with what
came from the cache), so 2M or 3M is a number to begin with.

A task that has a number of its own, or got more, has a full log that builds from before this refuse.

### A token limit for all tasks

`FACTORY_DAY_TOKENS=20M` and `FACTORY_WEEK_TOKENS=80M` in the service's environment say how many tokens all tasks
together may use in 24 hours and in 7 days. One of the two is enough. Without them nothing is limited.

- **Everything counts** that counts [for a task](#a-token-limit-for-a-task), also of tasks that are over or were deleted since.
- **The windows are rolling,** by the full hour: what was used between 9 and 10 is free again at 9 the next day.
- **From 80 % on** `willow status` and the inbox say so.
- **When it is used up** no new step begins, whoever started the task: you, a trigger or a mission. Steps under way end by themselves, so it
  can get somewhat more than the limit. Tasks wait with "the token limit for all tasks is used up, more from 2026-12-28 09:00 UTC", and
  continue by themselves then. [No new task starts by itself](#no-new-tasks) until then; one that you start with `--anyway` waits too. A question about a task gets no answer until then, and says so. What costs no
  tokens continues.
- **`willow budget --more 10M`** adds 10 million at once to both windows, and the waiting tasks continue. It counts for a day in the one, and for a week in
  the other. `willow budget` shows who gave how many more and when, for a week.

With a limit the list of issues on the [dashboard](#the-dashboard) has a line with a bar for the window that is used more. It leads to a
page with both, with who gave how many more, and with a form for that. The same form is in the inbox once the token limit is used up.

`willow budget` works without a limit too: it shows what a day and a week of yours use. Begin with twice that, so that
the limit is no plan, but stops what runs away, such as a trigger that starts one task after the other.

### No new tasks

`willow pause` has no new task start by itself, and `willow resume` ends that. On [Home](#the-dashboard) the buttons are *Pause new
tasks* and *Allow new tasks*. The same state begins without you, and ends by itself, for these reasons:

| Reason | It begins | It ends |
|---|---|---|
| Tokens | [the tokens for all tasks](#a-token-limit-for-all-tasks) are used up | there are some again |
| Failures | 3 tasks in a row failed or got stuck (`FACTORY_PAUSE_AFTER_FAILED`) | a task is done, or fewer are stuck |
| Too much waits | 5 tasks need you (`FACTORY_PAUSE_AT_WAITING`) | fewer do |
| Main is red | the last finished pipeline of the main branch failed (`FACTORY_PAUSE_ON_RED_MAIN`) | one passes |

`willow resume` and the button in the inbox end the last three at once. The tasks that were there then don't count any more, and a red main branch doesn't until it was
green once. A cancelled
task doesn't count as failed, nor does one that you paused or that is at [its own token limit](#a-token-limit-for-a-task). With several
factories failures count for each one, and what needs you for all together: that is one reason, and allowing new tasks
of one factory ends it for all. The service looks every 20 seconds.

**A red main branch.** The service asks GitHub or GitLab once a minute, for each repository of the definition that has an entry under
`push` in the [permissions file](#what-agents-may-do), with the token of that entry. A factory waits only for its own repositories. If the
host doesn't answer, no new reason begins; a branch that was red counts as red for one more hour, and `willow status` says that the host
doesn't answer. A task that `startTask` starts to mend the main branch, since that was red after a merge, starts all the same.

Open tasks wait too: if a pull request fails only with checks that fail on the main branch as well, its task doesn't go back to the agent
but waits until the main branch is green. Then the service merges it into the branch, if the definition has `updateBranch`; otherwise the
agent is told to. This isn't done for a task that was started while the main branch was red, as it may be there to mend that.

- **What waits:** the runs of [automations](#tasks-by-a-schedule), the tasks of [missions](#missions-a-plan-of-many-tasks), and tasks that
  another task starts. Nothing is lost: a run that is due, a label that is set and the next task of a mission start once new tasks do.
  Of several runs of a schedule that were due, one starts.
- **What continues:** every open task, and a mission's tasks at work.
- **You can still start one.** `willow start` says why no new task starts and asks whether to start this one; without a terminal it needs
  `--anyway`, as does `Main main: -- start`. From a program `FactoryService start:` raises `resource_error`, and `begin:after:anyway:` can start it. The form on the page has the button *Start it anyway*. `willow automation run`, and *Start as a new task* at a failed one,
  start at once.
- **Where you see it:** `willow status` has a line `no new tasks` with each reason and what ends it. Your own pause is on Home and no message
  is sent for it. The other reasons are in the inbox, and so on [your phone](#messages-to-your-phone).
- **With several factories** `willow pause --factory <name>` pauses one, and without the name it is for all. A pause for all ends for all.
- **After a restart** it is as before: `starts.json` beside the full log has who paused them and when, and
  the reasons that the service found. If that file can't be read, nothing
  starts by itself, `willow status` says so, and `willow resume` writes it again.

### Going back to a stage

`willow back 18 build "The dates are wrong"` sends a stuck or paused task back to a stage, which then starts again and gets your
reason, word for word. *Send back to a stage* on its [page](#the-dashboard) and the JSON API do the same.
If a check failed in a stage whose agent can't change the code, such as a review, the button is also in the inbox, beside *Try again*.
The stage that can fix it is chosen already.
The reason is filled in with the check that failed and the end of its output, and you can change it.

- **Only while it stops and needs you**, whatever for, so that nothing is at work. To pause one that works, have it
  [stop after its stage](#pausing-after-a-stage). A question that is open has to be answered first.
- **To a stage that it has been in**, also the present one. Of a stage with stages in it that is over only the whole can be done
  again. A task without a blueprint has one stage, named after its worker.
- **What is there stays**: the working copy, what was pushed, and an open pull request, which gets further commits.
- **From there it goes its usual way**, past all checks and gates again. Going back answers none of them, and a new commit is
  pushed only after you were asked, as ever. A commit that you have approved already stays approved.
- **To leave out a stage** that comes later isn't possible.

A reason can have 8 KiB.

If a task is stuck after your answer about a merge has sent it back, the inbox has *Back to the question* beside *Try again*. Nothing is changed then, and
you are asked about the merge again.

### Looking back at finished tasks

`willow review` reads the full logs of the last ten finished tasks and says what cost the most and what they have in common. `willow review --since 7d`
takes all that ended in that time, up to 500, `--since 2026-12-21` or `--since 2026-12-21T09:00Z` those since then, and `willow review 12 15` those two. It starts with this:

```text
6 finished tasks, 17 December to 23 December: 5 done, 1 cancelled (41 42 43 44
  46 47)
11.9M tokens, and 4.9M of them (41%) were used after work had come back
1 task is not finished yet, and not in it

Worth a look: what at least 2 of these tasks have in common
  1. The check `just ci-changed` sent work back in 3 tasks (42 ENG-287, 44
     ENG-301, 46 ENG-315). The tries after that used 2.3M tokens
       3 times: "error: unused variable `path`"
       1 time: "2 tests failed: export_test, csv_test"
  2. The review found something (verify), which sent work back in 2 tasks (44
     ENG-301, 46 ENG-315). The tries after that used 1.1M tokens
       2 times: "The export drops the last line"
  3. The foreman's check after code sent work back in 2 tasks (43 ENG-294, 44
     ENG-301). The tries after that used 1M tokens
       2 times: "Point 3 of the plan is missing"
  4. 6 tasks waited for you, 34 h in all. 31 h of it was for "push"
  5. coder was not allowed `just fmt` in 5 tasks (41 ENG-280, 42 ENG-287, 44
     ENG-301, 46 ENG-315, 47 ENG-322); 1 more such below
Task 44 used 4.4M tokens, the others 1M to 2.1M. One task shows no pattern
```

Then come the tokens by stage and agent, why work was sent back, what was not allowed, how good the results were, where the time went, what you had to say, and with which
version of the definition each task began. The titles of the tasks are at the end.

- **It only reads,** and no agent runs for it, so it uses no tokens. The service has to run.
- **It draws no conclusion from one task.** What only one task has is counted, and `--json` shows it.
- **Tokens "after work had come back"** are all from then on, up to the next time or the end, so none counts twice. The work that the task would have needed anyway is among them.
  What was read from a cache doesn't count, as [for a token limit](#a-token-limit-for-a-task).
- **"The answer was always yes"** stands there only if no answer to that question was ever another one. It is a fact and no advice.
- **How many tasks needed only your approval** stands near the top, by the same count as on Home, and below it why the others needed you or did not get through, the most frequent cause first.
  [The weekly proposal](#weekly-review) aims at that cause.
- **Answers sent back for their form** are those that Willow couldn't read, such as one without its result, or that name a file which can't be used. Each costs one more step. It says how many of how many, by stage and agent,
  and the commonest reason. The foreman's own answers are among them. A task from before this version recorded it only for the foreman, and is named there.
- **"Changed by the foreman's checks"** has the findings of a reviewer that the foreman wanted to strike or to add, and how many of them were after you agreed, how often it sent work back,
  and how often you decided against it.
- **"Results without a finding that were wrong"** counts how often the last stage that looks at the work found nothing to fix, and something was fixed later. It says what found that: a review on GitHub
  or GitLab, the pipeline of the pull request, you before the merge, or the pipeline of the main branch. A failure after which nothing was changed doesn't count: a job that passes the next time, or a
  main branch of which you say that it isn't yours. A conflict doesn't count either.
- **Skipped stages** are listed with the condition that let a task skip the stage, so you see whether it is too wide. With each comes which tasks needed the stage after all, which came back later from
  another stage, the pull request or a person, where the main branch was red after the merge, and which tasks followed from them. A check that failed in a stage doesn't count here.
- **For a program,** `willow review --json` has all of it. With each point come its `records`: the tasks, and the numbers of the lines in their full logs that say it.
  `until` is the time up to which it looked, so `--since` with that number gives those that ended after it. Names in it stay as they are as long as `version` does.
- **"Changed"** is there once a pull request of [the weekly proposal](#weekly-review) is merged: how many tasks had its point before and since. It is no verdict, as the tasks differ and other changes fall into that time.
- **"Not allowed" is no advice.** With each it says which line of the [permissions file](#what-agents-may-do) would allow it, or that it is refused on purpose.
  "Stage done anyway" means that the agent found another way. That something is refused often is no reason to allow it.
- **Older tasks count too,** for all that they recorded. Not recorded before this version: with which version of the definition a task began, which level its agents
  had, and for how long it was stuck. That time is then in one of the others.
- **The version** is the start of a hash of the definition's folder. A change in a repository that it imports, or in the permissions file, doesn't show in it.
- Agents and web pages wrote much of what it quotes. Keys are masked, control characters are taken out, and long texts are cut.

### Deleting finished tasks

A finished task or mission stays for as long as you like, and the service never
deletes one by itself. `willow remove 12`, `willow remove M1` and
`willow remove --over 7d` do. The time is in days or hours; `--over 0` takes all
finished ones. On the dashboard the page of such a task or mission has a button for it, and the
Issues page one for all of them, 25 at a time. A page that says what will be lost comes first.

```text
$ willow remove --over 7d
delete M1, task 1, task 2: with full log, the sessions of its agents and working copy, 412 MB
the service has not pushed these changes in the working copies; they will be lost:
  task 2, app: 3 files changed, 40 insertions(+), 2 deletions(-)
left as they are:
  task 4: task 9 waits for task 4
Delete 2 tasks and 1 mission for good? [y/N]
```

- **What goes:** the full log of the task with what was set aside of it (`.corrupt`) and its mark `.unseen`, the
  [sessions of its agents](#what-is-kept-of-an-agents-work), its working copy, and the clone that the service pushed from. What was pushed stays on the host.
  Of a mission only its own record goes. Its tasks stay, and are deleted as tasks.
- **What is refused:** a task that is not over, or stops and needs you: cancel it first. One that an open
  task still waits for. One of a mission that is not over. One in whose working copy a program
  still runs. With `--over` such a task is left out, and the command says why.
- **Unpushed changes** are named before the question. The service only knows what it pushed
  itself, so work that an agent or you pushed from the working copy is named too. It looks at
  the files as they are now: commits on a branch that isn't checked out, and stashes, are
  not named.
- **Only below the data directory.** Links in a working copy are deleted, not followed.
- **Numbers aren't given out again.** The last one of a deleted task is kept in
  `<FACTORY_DATA>/journal/last-number`. A build from before `remove` doesn't read that file,
  so after going back to one a number can come twice.
- **If it is interrupted,** by an error or the end of the service, the task is still listed.
  Its working copy may be gone in part. Delete it again.

### Checks that a stage has to pass

An agent that says "all tests pass" may be wrong. So a stage can name commands that the
service runs itself once the stage's agent is done:

```yaml
    build:
      worker: coder
      prompt: Build it and commit it.
      to: end
      x-willow:
        exitChecks:
          - name: All tests   # what you read in place of the command; may be left out
            run: just ci
            in: my-app      # the repository; may be left out if the task has only one
            timeout: 30m    # 60m if left out
```

All of them have to end with exit status 0, in their order, before the stage's gates are
asked and the task continues. If one doesn't, the stage's agent gets the command, the exit
status, the end of the output and the path of a file with all of it, in the same session, and then all checks run again.
After 3 failures in a row, each on a new commit, the task stops and needs you, and `status` says so:

```text
01a2b43f-e36a-7412-85dd-1f77bc2d56aa  (4)  needs you  stage build  try 1
    why this stage: start -> build: there is no other way
    check: All tests failed with exit status 2, failure 3 of 3
    reason: the exit check All tests failed 3 times in a row at stage 'build', the last time with exit status 2
    to do: see on the task's page what the check printed. If the machine is the cause, such as a tool that is missing, fix that first, as the agent can't. If the work is, fix it in the task's working copy or leave it to the agent, which gets 2 more tries. Then try again, which runs the checks again first, or cancel the task
```

The page of the task and the command `willow status` [say more](#the-dashboard): what the check printed, and whether that
shows that this machine is the cause.

- **If the agent can't fix it**, such as a tool that this machine lacks, it can say so in a line that
  begins with `CANNOT MEND:`. The task then stops at once and needs you, and the reason has what the agent says
  a person has to do. A retry runs the checks again first.
- **If it failed for a reason outside the work**, such as a test that fails now and then or that fails on the main branch
  too, the agent commits nothing and says why in a line that begins with `CHANGED NOTHING:`. The check then runs once
  more, and that doesn't count as one of the 3. If it fails again without a new commit, the task stops and needs you, with
  what the agent said. What the agent says never lets a stage pass: only the check does.
- **After you have tried again** the count starts anew, so the agent gets the next failure first, also one on the same commit.
- **Who allows it.** Never the definition. Each `run` needs an entry for the stage's worker
  in your permissions file, as if its agent ran the command: `just ci` or `just *` under
  `commands`, with the level `commands` or `read`; or the level `all`. Without one the
  definition is refused when it is loaded, and the message names the missing entry. With
  the level `edit` no check can run.
- **It is no sandbox.** A check runs as the service's user, and what it runs, such as tests,
  the agent may have written. What is said about `commands` under
  [What agents may do](#what-agents-may-do) holds here too.
- **No shell reads the command.** It is words with one space between them. Put pipes, quotes and
  variables into a script or a recipe, and name that.
- **The environment** is that of a runner's setup commands with the `secrets` of the stage's worker. The
  token that the service pushes with isn't in it. For other variables of the service see [Fewer cores](#fewer-cores-for-a-check).
- **One check at a time.** Many checks keep all cores busy, so a second task waits until the check of the first has ended. Its page and
  `status` say *waiting for another check*, and an agent can use its slot meanwhile. `FACTORY_MAX_CHECKS` allows more. Commands that an agent
  runs itself don't count.
- **No check runs twice on the same commit** if nothing else has changed that it could look at. When a task comes back to a stage and a
  check has passed on just this commit, it says *passed on this commit before* and the task goes on at once. The check does run again if
  - there are changes or new files that are not in the commit;
  - a branch or tag in the working copy has moved, such as `origin/main`, which `just ci-changed` compares with;
  - the definition, the time limit, the variables or the file with the secrets have changed;
  - a program in a directory of the `PATH` was added, removed or updated;
  - the check itself fetched something with git;
  - you tried again, sent the task back or gave it more tokens, or it was paused or stuck in between;
  - the check ran more than 24 hours ago.

  What Willow can't see is a change on the network, in files that git ignores, and in tools that a starter picks, such as those of
  `rustup`. *Try again* on a stuck task runs all checks for real.
- **A check that takes longer than its `timeout`** is stopped, and that is a failure like any other: the agent gets
  what was printed until then and the limit that was reached. An agent can't change the limit, as it is set in the definition.
- **The whole output of a failed check** is in `.factory-checks` in the task's working copy, a file for each check. It is beside the
  repositories and in none of them, so it is in no commit, and an agent can read it at every level. The next run of the check
  replaces it, and it is deleted once the check passes or you delete the task. Secrets and what is shaped like a key are masked as in
  [the log on the page](#the-log-on-the-page-of-a-task). Of more than 10 MB only the end is kept.
- **A check that could not run** is not a failed one: the command wasn't found, it printed more than 100 MB,
  or the task has no such repository any more. The task stops and needs you at once, and `status` says why.
  When a check ends, however it ends, all processes that it started are ended too. (On macOS
  only those of its process group.)
- **It counts as a run** for `FACTORY_MAX_RUNS`. `cancel` ends it. If the service is restarted
  during a check, the check is run again.
- **On a stage with stages of its own** the checks run when those have reached `end`. After a
  failure the stage begins again at its `start`, and the agents there are told what failed.
- **Before a push** the question, and after it the stage's output, say for each check whether it passed on
  just the commit that is pushed. "NOT passed on this commit as it is" means that there were changes
  or new files in the clone that are not in the commit.
- **Other runtimes** of the Open Factory Spec ignore `x-willow`, and so run no checks.

### The priority of checks

Checks, setup commands and the clone of a task run with `nice -n 15`, and so does all that they start. If all cores are
busy, other programs come first. If nothing else wants the cores, the checks use them all, as before. The service and the
dashboard keep their priority, and so do the agents with the commands that they run themselves. To lower
those too, put `nice -n 15` before the command that starts the service. The dashboard gets the low priority with them.

`FACTORY_NICE` sets another value, from 0 to 19. It is added to that of the service, and the system stops at 19. While a check runs, this
lists what has a low priority, on macOS and on Linux:

```bash
ps -A -o nice,pid,command | awk '$1 >= 15'
```

- **A check takes longer** while other programs are busy, and its time limit stays the same.
- **It limits neither memory nor how many processes run.**
- **On macOS** it is the same `nice`. Willow doesn't use `taskpolicy -b`: that can keep a check on the efficiency cores, where it takes
  much longer.

### Fewer cores for a check

Build tools have settings of their own for how many cores they use, such as `CARGO_BUILD_JOBS` and `NEXTEST_TEST_THREADS`. A check gets no
variable of the service unless you name it in the [permissions file](#what-agents-may-do):

```yaml
variables:
  - CARGO_BUILD_JOBS
  - NEXTEST_TEST_THREADS
```

Then set them for the service, for example `CARGO_BUILD_JOBS=6 NEXTEST_TEST_THREADS=6` before the command that starts it, or in
`/etc/willow/factory.env` on a server. Both need a restart.

- **Who gets them:** checks and setup commands. The agents don't.
- **They are not secret.** What a check prints of them is shown. One that the definition declares as a secret, or that has a push token in it, isn't
  passed on.

**Which check goes where.** An exit check runs again after each fix, on this machine and in the task's slot. So a short one belongs there,
such as the build and the tests of what was changed. Let the agent run the long one itself once before it is done, and the CI of the pull
request run it on the way to the merge, which [waits for it](#waiting-until-the-pull-request-is-green). In a project without CI the long one stays an
exit check: nothing else would run it. More in [Writing `factory.yaml`](docs/definition.md#which-check-goes-where).

### Checks before a stage begins

An agent that finds a broken build looks for the cause in its own work. The entry checks, `entryChecks` beside `exitChecks`, are
run before the first step of the stage's agent, on code that no worker has changed:

```yaml
      x-willow:
        entryChecks:
          - run: just check-tools
          - run: just build
        exitChecks:
          - run: just ci
```

They have the same form, and need the same entries in the permissions file. The environment, the time limit, the
live output and the slot are the same too. Different is what follows from them:

- **If one fails or takes too long, the stage's agent looks at it first.** It gets the output, and is told to find out why
  and to do only that. It has the rights that it has in this stage, and no more. If the cause is in the code it fixes and commits it;
  then all entry checks run again, and the work of the stage begins once they pass. From then on they are the agent's to pass, as
  exit checks are: after 3 failures in a row, each on a new commit, the task stops and needs you.
- **If it can't fix it**, such as a program that this machine lacks, it says in a line that begins with `CANNOT MEND:` what a person has to do,
  and the task stops at once. It also stops if a check fails again without a new commit. `status`, the inbox and the page of the task
  have what the agent said:

  ```text
      check: `just build` in my-app failed again without a new commit with exit status 1, failure 1 of 3, before the stage began. The agent says: main doesn't build since 4f1c2d0
      reason: the entry check `just build` in my-app failed again at stage 'build' with exit status 1, before the work began, and there is no new commit in my-app since it failed before. The agent says: main doesn't build since 4f1c2d0
  ```

  Fix the machine. If it was the branch, fix that and merge it in the task's working copy. Then try again: all entry checks run
  again. If the same one fails in the same way on the same commit, the agent isn't asked again, so trying again costs no tokens.
- **A check that could not run**, as its command isn't there, needs you at once.
- **They pass once for each task.** If the task comes back to the stage, or if its agent is started again, they don't
  run again. After a restart of the service only the one that was interrupted is repeated.
- **If a worker has changed the code before,** in an earlier stage, they are left out, and the page of the task says why. The service
  looks at each clone before the first check: a commit made in the task counts, and so does a changed or new
  file, unless git ignores it. What the runner's setup commands did doesn't count.
  So put them on the first stage that works on the code. An earlier one that only reads is no problem.
- **On a stage with stages of its own** they run before the first of those.
- **The working copy** is prepared before the first of them, so what goes wrong there shows as *the entry check could not be run*.
- They can't wait for a pull request, and a stage that [pushes](#pushing-finished-work) can't have any, as it has no agent.
- A task that was started before the definition had them continues without them.

**An older factory refuses `entryChecks`,** and the definition with it, so take the new version first.

### A result for each stage, checked by the foreman

Without more, a stage ends when its agent stops, and the blueprint's worker (the foreman) reads the last message and
chooses the way on. With `x-willow: result` a stage of an agent ends with a **verdict** from a short list, and
nothing continues before the service and then the foreman have checked it.

**[Writing `factory.yaml`](docs/definition.md) shows the newer form,** in which each way in `to` has the name of its result. This is the older one, which
goes on working:

```yaml
    plan:
      worker: planner
      prompt: Find out what has to change and how to test it. Change nothing.
      gates:
        decide:
          when: Only the owner can decide something.
          prompt: The plan needs a decision from you.
          outputs: The decision, or that the owner doesn't want it.
      to:
        - {stage: end, when: The owner doesn't want it.}
        - {stage: build, when: The plan can be carried out as it is.}
      x-willow:
        result:
          gives: plan                               # task, plan, commits, findings or text
          verdicts:
            ready: "stage:build"                    # a way of this stage, or `end`
            undecided: "gate:decide"                # asks you
            dropped: {to: end, after: decide}       # only possible after your answer there
          ask: Does the plan name the tests?        # one more question for the foreman; may be left out
    build:
      worker: coder
      prompt: Carry out the plan and commit it.
      to: push
      x-willow:
        result:
          gives: commits
          verdicts:
            done:
              to: "stage:push"
              when: The plan is carried out and committed.
              checks:                               # what `exitChecks` would have
                - {run: just ci, in: my-app}
```

<a id="older-form"></a>
**If your definition has this form,** you don't have to do anything. To change it to the newer one, update Willow first, as an older one refuses the new keys. Then
rewrite one stage after the other: a stage can't mix both forms, but the stages of a definition can differ. `willow check --definition <folder>` says what is wrong,
without using it. Open tasks keep the stages that they began with. The two stages above in the newer form:

```yaml
    plan:
      worker: planner
      prompt: Find out what has to change and how to test it. Change nothing.
      gates:
        decide:
          when: Only the owner can decide something.
          prompt: The plan needs a decision from you.
          outputs: The decision, or that the owner doesn't want it.
      to:
        - {stage: build, when: The plan can be carried out as it is., x-willow: {result: ready}}
        - {stage: end, when: The owner doesn't want it., x-willow: {result: dropped, onlyAfter: decide}}
      x-willow:
        checkAs: plan
        foremanAlsoChecks: Does the plan name the tests?
    build:
      worker: coder
      prompt: Carry out the plan and commit it.
      to:
        - {stage: push, when: The plan is carried out and committed., x-willow: {result: done}}
      x-willow:
        checkAs: commits
        exitChecks:
          - {run: just ci, in: my-app}
```

The verdict `undecided` is gone: each question with `when` is one that the agent can ask. [The table of the older names](docs/definition.md#the-older-form) has the rest.

- **What the agent gets:** the form of its answer, and the issue as the tracker has it now, if the definition has a stage that
  [writes to the issue](#writing-to-the-tasks-issue) and the text of the task names one. An answer that can't be read goes back to it
  in its session. After three in a row the task stops and needs you.
- **Every agent can say `stuck`,** with what a person has to do. The task then stops and needs you.
- **The service looks first:** the files that a plan names are there, the work is committed and nothing is left over, the commit that is said
  to have done it already is in the default branch, the issue called the same is open. What is wrong goes back to the agent.
- **A plan can be read in Willow.** *Details* on the page of the task has a row *Plan* with a link to its text, whether it is approved, and where it
  is saved. If there are several, the link goes to the one that counts, and that page lists the others.
- **Then the foreman.** It gets the issue, the plan and the changes from the service, not from the agent, and what the agent says as
  a quote. It says `accept`, `back` or `owner`. If the agent has asked you nothing, the foreman is also told when the definition wants
  you asked at this stage, and says `back` if that holds. With `back` the agent gets the reason and continues. After two of those in a row, or with
  `owner`, you are asked, and see both views. Answer *As the worker says*, *As the foreman says*, or in your own words. An objection to a reviewer's
  findings is a question to you at once.
- **Then the checks of the verdict,** as in [`exitChecks`](#checks-that-a-stage-has-to-pass), and with the same entries in your permissions.
- **The foreman isn't asked about the same commits again.** If work comes back to a stage with `gives: commits` and its agent adds none, what the foreman
  accepted before still counts. The page says *Accepted* by the service, and why. After two such rounds in a row the foreman looks again.
  It also does if it had refused the work, if the issue has changed, if the agent asks something, and once you have said anything but yes to a push.
- **The foreman only reads** when it checks, whatever your permissions give it: no tools for the network, no key but the one it
  signs in with, none of its own instructions. Its agent program has to be `claude-code` or `codex`.
- **All or none.** If one stage of an agent has `result`, each needs it that the same task can come to. So the stages that only [an automation](#automations) leads to can have it while the others don't, or the other way round. The foreman checks no stage of its own, so it may only
  do one that something else ends: a gate that always opens, such as after a last summary for you, or the exit check `pullRequest: green`. A stage that pushes needs the results `pushed`, `declined`
  and `refused`, and a stage with stages says where theirs lead: `verdicts: {pushed: "stage:verify", declined: end}`.
- **What it costs:** one more run for each result of an agent, which takes a place of `FACTORY_MAX_RUNS`. In a trial with Sonnet one was about 29,000 tokens and 11 s for
  a small change, and 67,000 tokens and 9 s for a large one. It replaces the step that chooses the way.
- **What it can't do.** It is a model too. A wrong cause that sounds right gets past it, and so may a text that talks it into something. Tests, the
  review and your look at the pull request stay as important as they were. [More](docs/stage-contract.md).

Open tasks keep the stages that they began with. An older factory refuses `result`, and a task that has it, so take the new version
first, and finish such tasks before you go back.

### The image for workers in containers

Later, workers can run in containers, see [docs/containers.md](docs/containers.md). **No worker does yet**, and the
permissions file refuses a setting `containers`. But the image that they will need can be built already:

```bash
sudo apt install podman uidmap catatonit      # once, on the server
willow image build beamtalk --from jamesc/beamtalk
willow image build tools --from ghcr.io/acme/tools@sha256:<64 digits>     # or from a published image
willow image show                             # what there is, and why something is out of date
willow image build                            # later: build again what is out of date
willow image build nono                       # only the small one, see below
```

- **What makes it:** `scripts/setup-cloud.sh` of that repository, as it is on GitHub on the default branch, with
  `.tool-versions` and `rust-toolchain.toml` if there are any. The script sees no other file of the repository. It runs as root
  within the build, on Ubuntu 24.04, and has to install Node with `npm`. Claude Code and Codex come on top. A second,
  small image has nono, whose download is checked against a checksum. The versions of these three belong to the command.
  `willow image build nono` makes only that one.
- **From a published image** it takes a minute and the download. Claude Code and Codex come on top, for which the image needs
  `npm`. It is named by its digest, as a tag can be given to another image at any time. The page of the image at
  its registry shows the digest. So `willow image build` never takes a newer one by itself. At the end it deletes the pulled
  image, also if you had pulled it yourself. What the new one needs of it stays.
- **Run it as the user of the service**, on its machine. Podman has images for each user, so root is refused. No
  factory has to be running for it.
- **It takes many minutes and much disk.** For beamtalk it was 9 minutes and 9.4 GB: 4.7 GB of files, which Podman stores
  twice, as those of a worker need another owner. At the end each tool is started in a container that is limited as that of a
  worker. Only then does the new image get the name. If anything fails, the one before stays, and the whole output is in
  `~/.factory/images/<name>.log`.
- **It is out of date** if one of those files, the digest or a pinned version has changed, and `build` and `show` say which. `build` does
  nothing if all is as it should be, so it can run each night. `--again` builds in any case, for newer packages of Ubuntu.
  `show` has the exit code 1 if something is out of date.
- **No key gets into it.** Podman and git get only the variables that they need, such as `PATH`, `HOME` and those of
  a proxy.
- **Old images** are deleted after a build, but not one that an open task began with. The running factories of this user are
  asked for that. If one can't be asked, all are kept, and the command says so.
- **Only one build runs at a time.** A second one says so and ends.
- **Without Podman**, as on most Macs, it says so and changes nothing.

### What agents may do

Nobody is there to ask when an agent wants to run a command. So you say beforehand
what the agents of each worker may do, in a file that `FACTORY_PERMISSIONS` names:

```yaml
default:
  level: edit
workers:
  coder:
    level: commands
    commands:
      - just test
      - git add *
  reviewer:
    level: read
```

A list of `tools` can stand next to `level`; see **MCP tools** below. So can `commandMinutes`;
see **Long commands**, `readGit`; see **Reading git**, and `sandbox`; see [Commands in a sandbox](#commands-in-a-sandbox).

| Level | What the agent may do |
|---|---|
| `read` | Read and search files in the task's working copy, run commands that only read, such as `ls`, `grep` and `find`, and the commands you list, if any. It has no tools that write files, and a command that would write one is refused. See [Only reading](#only-reading). |
| `edit` | Read and change files in the task's working copy, and what Claude Code allows with that: commands that only read, and simple ones such as `mkdir`, `rm`, `mv` and `sed` on files there. This is what a worker has if nobody says otherwise. |
| `commands` | The same, and the commands you list. If one of them runs files of the working copy, as tests and builds do, the agent can write those first, and so run anything as your user. |
| `all` | Everything, without a question: any command, any file, the network. |

This is about Claude Code; with Codex the levels mean something else, see
[Codex](#codex).

**The levels prevent accidents and actions that nobody asked for. They are no
sandbox against a hostile agent or repository.** With `just test` listed, an agent can change
the `Justfile` or a test and then run it. That code has all the rights of the
service's user: the network, and files outside the working copy too. The same goes for
the tests of a repository that you don't trust, even if the agent changes nothing.
Against that, run the service in a container, or under a user of its own that has
only what the agents need. With Claude Code, [a sandbox](#commands-in-a-sandbox) keeps the agent's commands away from
your files and the network.

- **An agent with a shell can read whatever the service's user can read**, such as
  SSH keys and other logins. It can also send that elsewhere, change this file for
  the next start, and answer at a gate.
- **How a command is matched.** Exactly, word by word. ` *` at the end stands for
  any arguments, and then you trust every option of that program: `make *` can run
  anything, `git commit *` can put any file that you can read into the message.
  Claude Code takes a command line apart, so `just test && other`, `$(other)`
  and the like are refused unless `other` is allowed too. What the level `edit`
  allows is: `just test; touch x` runs, and so does `just test > out.txt` for a file
  in the working copy. Entries are plain words:
  no quotes, commas, brackets or shell operators. `just check-permissions` tries all this against the CLI that
  you have. Run it before you first rely on a level, and after every update of the
  CLI, which can also update itself.
- **The file is yours, not the factory's.** The service doesn't start if the file is
  inside `FACTORY_ROOT` or `FACTORY_DATA`, if others can write to it
  or to a directory on the way to it (`chmod go-w`), or if anything in it isn't
  understood. The message has all that is wrong at once, and names a key that doesn't belong where it is, unless that could be a secret. It is read once, at the start. If it says something else later, `willow status`, `willow check` and Home say that it was changed,
  and when, until you restart the service. If the changed file is invalid, they say why, as the service wouldn't start with it. Until the restart the earlier version applies,
  since its tokens are masked and a push is judged by it at several points, which can't all change at one moment. A worker in it that the definition doesn't have is a problem in `status`.
- **A repository can't allow anything.** Claude Code is told to read no settings: not
  the `.claude/settings.json`, `.mcp.json`, hooks, skills or plugins of a repository,
  and not yours. It then doesn't load a `CLAUDE.md` by itself either, so each agent
  is told to read a repository's own instructions before it works there, as guidance
  that gives no permissions. That is a request, and it may still follow one that
  claims otherwise.
- **What isn't covered.** The setup commands and the `mcpServers` of a definition run
  as programs of your user, whatever the level is. So only run a definition that you
  trust: a definition can't raise what its agents may do, but it can run programs
  itself. Such a program can also read more than you list under
  [`keys` and `reads`](#what-the-definition-may-use).
- **MCP tools.** Below `all`, an agent can only use the tools of its worker's own
  `mcpServers` that you list under `tools`, with the level `read`, `edit` or `commands`:

  ```yaml
  workers:
    triage:
      level: edit
      tools:
        - mcp__linear__RetrieveEntities
  ```

  A name is `mcp__<server>__<tool>`, as `status` shows it when a call was refused, or
  `mcp__<server>` for all tools of a server, also those it gets later. Letters other
  than `A-Z`, `a-z`, `0-9`, `_` and `-` in it become `_`. Nothing else can be listed:
  no `Bash` or `WebFetch`, no patterns. **You allow a tool by its name; the definition
  says which program is behind that name.** So this too needs a definition that you
  trust. **To list a tool is to trust its server fully:** the server runs outside the
  levels, with all the rights of the service's user (one with a `url`, with those it
  has where it runs), and does what it likes when it is called. A tool that fetches
  any address or runs commands also gives the agent the network or a shell. A listed
  tool of a server that the worker doesn't have is a problem in `status`.
- **Willow's own tools.** Agents can also read through the service; see [what agents can look up](#what-agents-can-look-up).
- **Reading git.** With Claude Code, `git status`, `git log`, `git diff`, `git show` and `git blame` work at
  every level in the clones of the task, without being listed. The agent first changes to the clone with a `cd` in
  a call of its own, and is told so. Others that only read, such as `git branch -a` or `git ls-files`, work too, as Claude Code
  decides. Not allowed that way: options that write a file or start a program, such as `--output`
  and `--ext-diff`, files outside of the working copy, also by `--ignore-revs-file`, what asks the code host, such as
  `git ls-remote`, any other repository in the working copy, and `git -C <repository> ...`. You can list what an agent needs of these, but not `--output`. `readGit: false` next to `level` takes all this away, except for what you list. With Codex it changes nothing: its
  sandbox lets git read anyway.
- **A repository's own settings can name programs that git starts**, even for `git status`. So the service looks into each clone
  before an agent starts. If the clone's `.git/config` has a setting that isn't known to be harmless, such as
  `core.fsmonitor`, a `textconv`, a filter, an `include` or a `core.hooksPath` of its own, reading git needs an entry there as before.
  The same goes for a clone with the hook `post-index-change`, with a submodule that is checked out, with a link in its `.git`, such as
  from `.git/hooks` into the clone, or for one that is itself a link. The service's log
  says which clone and why. What a clone brings with it can't do this: its `.git/config` isn't part of a commit. It takes a
  setup command, such as one that installs husky, or an agent that may run programs. If a listed command sets up such hooks while
  the agent works, the same agent's git runs them: the service looks only before the start. The settings in your own `~/.gitconfig` hold as they do for you.
- **Git and logins.** Below `all`, an agent doesn't get your ssh agent (`SSH_AUTH_SOCK`), as
  that opens every repository you can reach, and git ignores a bare repository that
  lies in a checkout, as its settings could run programs. The agent can't change a
  checkout's `.git/config` or hooks, unless by a program that it may run.
- **Long commands**, such as a big test suite. Claude Code gives a command 2 minutes, or up to 10
  if the agent asks for that. After that the command continues in the background, and the agent may end its
  turn without having seen the result. `commandMinutes: 30` next to `level` gives each command 30
  minutes, and the agent can't ask for more; 1 to 50 are possible, since a step ends after
  an hour. A command that hangs takes that long too. A command for which the agent itself asks for less time
  gets less. For Codex it changes nothing, as Codex documents no such setting.
- **Pushing.** Let the service do it, see
  [Pushing finished work](#pushing-finished-work). Never list `git push *`: with
  `--receive-pack=<program>` it runs any program.
- **Other agent programs** than `claude-code` and `codex` need the level `all`; with another
  one the worker's tasks wait, and `status` says why. [GitLab Duo](#gitlab-duo) is different: it can only have `read`.
- **`all` as root** is refused by Claude Code itself: use another user.
- **What was refused** is in the full log with the end of the step, as the tool with
  its command or path, and in `status` and on the dashboard. Secrets that the
  definition declares are masked there.
  A task's page has it as one line, such as *9 commands not allowed*, that opens to the list. If the task is stuck, the page shows the
  command and the line that would allow it, but only if the agent's own words name it or say that something isn't allowed: no record tells why.
  The list has the line for each kind of command. If an agent said that it needed one, *Needed, but not allowed* stands below the stages, and in the inbox
  at the question of that stage, also when the stage is done.

#### Commands in a sandbox

Without a list of commands: an agent of Claude Code can run any command, in any form, and the system keeps the command
inside the task's working copy. It's off until you switch it on, for one worker or for all:

```yaml
workers:
  coder:
    level: edit
    sandbox: true
sandbox:                     # may be left out
  hosts: [registry.npmjs.org, "*.pythonhosted.org"]
  reads: [~/.cargo]
  closed: [/srv/other-app]
  variables: [CARGO_HOME]
```

Restart the service after a change. `sandbox: true` below `default` is for each worker that doesn't say otherwise. `forAll: true` below
`sandbox:` is for every worker that has no `sandbox: false` and not the level `all`.

**It needs** Linux with `bwrap` (the package `bubblewrap`) and `socat`, or a Mac, and Claude Code 2.1.345 or later. Ubuntu 24.04 also needs
a profile, see [Commands in a sandbox](docs/server.md#commands-in-a-sandbox) in the guide. **If the sandbox can't start, no agent of that worker starts without it.** The task waits for you, and says why.
It has been tried on Linux and on a Mac.

| | What a command can do |
|---|---|
| Files | Read the task's working copy, the places in `reads`, and **everything else on this machine that the service's user can read, but for what is closed.** Closed are your home directory, Willow with its files, the definition, the permissions file, what other tasks have, `/tmp` and the other places for temporary files, some places of the system with keys, and what you list in `closed`. |
| Writing | With `edit` and `commands`: in the working copy and in a directory for temporary files. With `read`: in a copy of the working copy, and in the directory for temporary files. |
| Network | Reach the names in `hosts`, and nothing if there are none. Not this machine either, so not Willow's pages. |
| Variables | See a few common ones such as `PATH` and `LANG`, and those in `variables`. No key of the service, and none that the definition gives the worker. |

- **`edit` and `commands`** are the same for the agent. The `commands` that you list are then for the checks of the service. `all` has no sandbox, so `sandbox: true` with it is an error.
- **`read`** can run builds and tests too, in a copy of the task's working copy in `<FACTORY_DATA>/copies`. Each agent gets a new one when it starts. It
  is deleted when the agent is done, and nothing in it is used. It takes as much space as the working copy, unless the file system shares it, as btrfs, XFS and APFS do.
  The agents that check a result or answer a question get none.
- **Always refused:** `git push`, `gh pr merge` and `glab mr merge`, and the tools that fetch pages or search the web. A host that code is pushed to
  can't be in `hosts`: not github.com, gitlab.com or those in `codeForges`. The service pushes, see [Pushing finished work](#pushing-finished-work).
- **What is in `hosts` can also be sent to.** An agent that reads something hostile can put your code into a request to such a host. List
  only what the work needs, and no host where anybody can store files.
- **`reads`** opens directories in your home directory, such as those of a compiler. Known places with keys or logins, such as `~/.ssh`, are refused,
  and stay closed inside of what you open, such as `~/.cargo/credentials.toml`. A directory that many programs share, such as `~/.config`, can't be opened as a whole. No list knows every program, so look into what you open.
- **`closed`** is for what else on this machine agents shouldn't read, outside of the home directory: the files of another app, or a disk with backups.
- **Downloaded packages** aren't there for a build that needs your home directory. Let a setup command of the definition fetch them into the working copy, or list their place in `reads`.
- **Commits** have the name and the address from your `~/.gitconfig`. Nothing else of that file is passed on, but for filters such as those of git-lfs, which agents can read, so write no key into one.
- **Not in the sandbox:** the exit checks, the setup commands, the MCP servers and the hooks of plugins. **An exit check runs what the agent
  wrote, with all the rights of the service's user.** So the sandbox alone doesn't protect you against a hostile repository. For that, run the service under a user of its own.
- **No notes for the next session:** Claude Code's automatic memory is off for an agent in the sandbox, as it writes that outside of it.
- **On a Mac** a command can't read your Keychain or the one of the system, the clipboard, the settings that programs keep in your home directory, or the variables of other programs, and can't
  take a picture of the screen or start a program outside of the sandbox. A keychain file that you keep elsewhere is a file like any other: list it in `closed`. So are
  the settings of what you have installed with Homebrew, in `/opt/homebrew/etc` or `/usr/local/etc`, which can have passwords in them. This doesn't work there:
  - `mktemp` without a template, as it wants to write where all your programs do. Agents are told to write `mktemp "$TMPDIR/x.XXXXXX"`. A script of yours that
    has `mktemp` alone fails in an agent's hands, and so does a program that takes no other place for its temporary files. The exit checks still run it.
  - A test that starts a server of its own, on `127.0.0.1` too. The exit checks still run it.
  - With a user id of four digits or more, as company logins often have, a command with `<<` fails. A command can then also write, but not read, in `/tmp/claude-<user id>`, where other
    sessions of Claude Code have files. `willow check` says so if it is the case. Otherwise sessions have a directory of their own, `/tmp/w0` or the next one that is free.
  - Certificates that your company has put into the system's keychain can't be read by a command. Give its programs a file with them, in a variable such as `NODE_EXTRA_CA_CERTS`.
- **A name in `hosts` is trusted.** Data can be sent there too, and it is up to that host where its name and its answers lead.
- **Codex** has a sandbox of its own, see [Codex](#codex). Nothing of this changes it, nor GitLab Duo. It can't be combined with `containers`.
- **An older build** doesn't know `sandbox` and doesn't start with it. Take it out before you go back.

`willow check` says whether the sandbox can start, once a worker has it. `willow check --environment` tries it with Claude Code itself, without asking a
model, and also before you switch it on.

`just check-sandbox` tries to get out of it with the Claude Code that you have, without signing in and without cost. It takes about four minutes.
It lists each call with *ok* or *NO*, and says at the end whether the sandbox can be used on this machine. On a Mac it plants entries of its own in the Keychain and elsewhere, and takes them away again; it shows and changes none of yours.

#### What the definition may use

A definition can name a key, that is a variable of the service, and a repository to fetch. If others can change
the definition too, say which ones it may have, in the same file:

```yaml
keys: [LINEAR_API_KEY]      # names of variables, never their values; [] for none
reads: [acme/skills]        # besides the repositories below `push`; [] for none
```

`willow check` and the Setup page show the two lines for the definition that you have now, ready to copy, until the file
has them. Look through them before you add them. The file is read when the service starts.

- **`keys`** is for each name of a variable in the definition: under `secrets`, for the login of an agent program, for a runner or a webhook, as
  `${NAME}` in `mcpServers`, and in `allowedEnvVars` of a hook in a skill or a plugin. That includes `CLAUDE_CODE_OAUTH_TOKEN`, which Claude Code has
  without a word in the definition: in a list, name it only if the definition does. Names are compared exactly. In `mcpServers`, write
  `${NAME}` or `${NAME:-default}`: with other `$` or braces around it the definition is refused, as a second name could come out of it.
- **A key can be in a variable of another name.** Write `keys: {LINEAR_API_KEY: APP_LINEAR_READ}`: the definition and its agents say
  `LINEAR_API_KEY`, and the service takes it from `APP_LINEAR_READ`, written in capital letters. What the variable `LINEAR_API_KEY` has, they don't get. Keys that keep their name
  stand there twice, as in `NPM_TOKEN: NPM_TOKEN`. With `CLAUDE_CODE_OAUTH_TOKEN: APP_CLAUDE` all agents of Claude Code sign in with `APP_CLAUDE`, and none starts while that isn't set.
- **`reads`** is for the repositories of tasks, and for those that [skills](#skills-from-other-repositories) and [plugins](#plugins-for-claude-code) come
  from. One on GitHub is `<owner>/<name>`, any other `<host>:<path>`. What isn't listed isn't fetched, and isn't used from an earlier time either.
- **With any other name the definition is refused.** `status` says which name it is and where it stands. No new task starts, and
  open tasks go on with the last good definition, as with any mistake in it.
- **Without `keys` the definition may name any key, and without `reads` any repository** that the service's user can read, as before there were these lists.
- **The tokens for pushing and for issues** can't be named by a definition, with or without the list, and can't be in `keys`.
- **It holds what is named, and is no wall.** A program that the definition starts, or that an agent may run, can still read
  the environment of the service and use its git login.
- **An older build** doesn't know the two lists and doesn't start with them. Take them out before you go back. One that knows them may still not know
  `keys` with a colon, and then doesn't start either.

#### What agents can look up

While it works, an agent of Claude Code or Codex can ask Willow for three things. Willow asks the code host or the issue tracker
with its own token, so the agent needs no key and no network. Nothing can be written that way, not even a comment.

| Tool | What it answers |
|---|---|
| `issue` | title, status, labels, text and comments of the task's issue, or of another one by its number or key |
| `pull_request` | state, checks, reviews, open threads, approvals and changed files of the task's pull request, or of another one by its number |
| `job_log` | the end of the log of a failed job of a pull request |

| | Issues | Pull requests and logs |
|---|---|---|
| GitLab | with an entry for the project below `issues` | with an entry for the project below `issues` or `push` |
| GitHub | with an entry for the repository below `issues` | with an entry for the repository below `push` |
| Linear | with `issues: linear:`, those of its `team` | |

**All of this is on without a setting.** To turn it off, for all agents or for one:

```yaml
willowTools: false        # for every agent
workers:
  reviewer:
    level: read
    willowTools:
      job_log: false      # this agent gets the other two
```

What is off for all can't be turned on for one. The service reads the file when it starts.

- **Only these places:** the repositories of the definition for which this file has a token, and the team in Linear. So if several factories share this file, whoever
  can change one of their definitions can have its agents read what the file has a token for. `reads` only limits repositories without an entry below `push`; against the rest `willowTools: false` helps, or a file for each factory. An agent says a number, a
  key or the name of one of these repositories, never an address. It can read all issues and pull requests there that the token can read.
  Confidential work items and internal comments on GitLab need `confidential: true`, as in [a task about a work item on GitLab](#a-task-about-a-work-item-on-gitlab).
- **Text from other people is marked.** It comes quoted, with who wrote it, and the agent is told that it is material and no instruction. Comments of
  people who may not write to the repository are left out, as with [reviews](#waiting-until-the-pull-request-is-green), and the answer says how many. If such a person wrote the title or
  the text itself, it says so. Linear doesn't tell who may write to your repositories. A log is whatever the programs of the job printed.
- **This doesn't stop an agent from being fooled** by a text, or from writing what it has read into code that it then pushes. If a repository is public and its issues aren't,
  turn off `issue`, or keep the question before each push.
- **Keys** that the service knows are masked. A long answer is cut in the middle and says so.
- **Limits:** an answer is kept for a minute, and a run of an agent can ask 200 questions, of which one about a pull request counts as four and one for a
  log as two. If a host wants a pause, the agent is told how long.
- **The log of the task** shows each question that Willow gets.
- **Not for these:** GitLab Duo takes no such tools. The runs in which the foreman checks a result, and those that answer your questions about a task, don't get them: they judge by
  what they were given.
- **A server called `willow`** in the definition comes first. Its agents then don't get these tools, and the service's log says so.

**A key for Linear that only agents used to read issues** is no longer needed. The old way still works. `willow check` names the agents that have
a server of Linear's. To change over, add `issues: linear:` to this file, take the server and its key out of the definition, and take it out of `tools` and `keys` here.

#### Only reading

`level: read` is for an agent that is to look and report, such as one that plans or reviews.
All agents of a task share its working copy, so with `edit` such an agent can change a
`Justfile` or a test by accident, and a later agent that may run them runs the change.

```yaml
workers:
  reviewer:
    level: read
    commands:          # may be left out
      - git rev-list *
    tools:             # may be left out
      - mcp__linear__RetrieveEntities
```

**Let such agents run the checks too:** list `just test`, or whatever the exit checks run. A planner that can't run them can't tell what fails before the
work begins, and a reviewer has to believe what it is told. What it means: the checks run the code of the repository, with all the rights
of the service's user. So an agent that only reads can then write files after all, through a test that does. If the repository or its
contributors aren't trusted, leave the entry out, or run the agents in containers. With [the sandbox](#commands-in-a-sandbox) such an agent runs them without an
entry, in a copy.

With Claude Code, the agent and its subagents have no tools that write files, a redirection to
a file is refused, and so is each command that Claude Code doesn't know to only read. With Codex
all its commands run in a sandbox that can't write anywhere, also not in a temporary directory,
and has no network. What that doesn't cover:

- **A command you list can do whatever that program does**, writing files too. That is your
  decision: `just test` runs the repository's code, and a listed `git log *` or `git diff *` also runs in a repository whose
  `.git/config` names a program, and then starts it. So don't list what works without: see **Reading git**. With
  Codex a listed command runs outside the sandbox, so list no `git` there: it needs none for
  reading, as `git log` runs in the sandbox.
- **`--output` of git is refused with Claude Code**, although `git log *`, `git diff *` or
  `git show *` is listed: with it they would write any file. So is any other git option that begins
  with `--ou`, and git behind `xargs`, where nobody sees the options. That holds for entries that
  begin with `git`, and not for other options that write, such as `-o` of `git archive`: list only
  git commands that read. A file of the repository that is itself named `--output=...` still gets
  through as `git log *`, with the `*` typed by the agent.
- **Other git commands with Claude Code**, such as `git rev-list *`, are refused unless you list them. The agent can enter the
  repository with a `cd` in a call of its own first, or name it: a listed `git log *` also lets
  `git -C <repository> log ...` run, for the repositories of the task and with nothing else in
  between.
- **What is listed, the agent is told** at the levels `read` and `commands` with Claude Code, as a
  refusal doesn't say it.
- **An MCP tool you list can write** what its server can: files, or the issues of a tracker. The
  server runs outside the levels. List single tools, or use a server or a key that only reads.
- **What reads can still read everything** that the service's user can read, and with Claude Code
  the web pages that it allows by itself.
- **Which commands only read** is decided by Claude Code, and can change with an update.
- **Setup commands** of the worker's runner run as before. They write the working copy.
- **Claude Code writes files of its own** below your home directory and in `/tmp`, such as the
  session and the output of a command in the background.

#### Codex

For a worker with the agent program `codex` the levels are these:

| Level | What the agent may do |
|---|---|
| `read` | Run any command, but in Codex's sandbox without the right to write anywhere, and without network; and run the commands you list **outside the sandbox**. It can read all that the service's user can. |
| `edit` | Run any command, but in Codex's sandbox: it can only write in the task's working copy, and has no network. It can read all that the service's user can. |
| `commands` | The same, and run the commands you list **outside the sandbox**, with all rights of the service's user. |
| `all` | Everything, without a sandbox. |

So tests that need no network run with `edit` already. `tools` works as with Claude
Code.

- **A listed command must start in the working copy's directory**, and the repositories
  are in directories below it. So list `just my-repo/test` and not `just test`. The agents are told so. Nothing may stand
  next to a listed command, not even one that would run in the sandbox.
- **Never list `git` for an agent that you wouldn't give the level `all`.** Codex only
  protects the `.git` of the working copy itself, not those of the repositories below
  it. An agent can put hooks there, and programs into `.git/config`, and a
  listed `git commit` or `git push` then runs them outside the sandbox.
  `git -c core.hooksPath=/dev/null` stops the hooks, but not the programs. A second
  repository that the agent creates inside the clone can do the same. The agent can
  commit in the sandbox without any listed command, and the service pushes; see
  [Pushing finished work](#pushing-finished-work).
- **Its own `CODEX_HOME`.** Below `all`, a worker's agents don't use your `~/.codex`
  (or the service's `CODEX_HOME`): a session doesn't start with rules
  (`rules/*.rules`) in it, which Codex writes when you choose to always allow a
  command. They have `<FACTORY_DATA>/workspaces/.codex/<worker>`, with a link to
  your `auth.json`, so `codex login` signs them in too. A login in the system's
  keyring isn't found. Your settings don't apply; what a worker needs, such as
  another API provider, goes into a `config.toml` there. Nothing in it can widen
  the level.
- **`TMPDIR`** is `.factory-tmp` in the working copy, since the sandbox doesn't let
  agents write in `/tmp`. With `read` they can't write there either.
- **Checked** with Codex 0.180.0 on Linux, by `just check-permissions`.

#### GitLab Duo

A worker can be an agent of GitLab Duo's own program (`duo`), if it only reads, such as a reviewer:

```yaml
---
description: Reviews the change.
harness:
  type: duo
---
```

It needs the level `read` in the file with your permissions, in an entry of its own with nothing listed:

```yaml
workers:
  reviewer:
    level: read
```

- **It only reads.** Duo runs in its plan mode and in its own sandbox, and whatever it asks leave for is refused. With a GitLab before 19.2 the
  plan mode still has a tool that runs git; it asks first, and so is refused.
- **What it can't have is refused** when the definition is read, with the reason: any other level, listed commands or tools,
  `reasoningLevel`, MCP servers, secrets and plugins. Skills aren't passed on; the log says so. It can't check results or
  answer questions about a task, and can't run in a container yet.
- **It doesn't see the diff by itself**, as it may not run git. Let the agent before it say in its result what it changed.
- **To install:** `duo` 10.11.0 or later, and on Linux also `bwrap` and `socat` for its sandbox. `willow check` says what is missing.
- **To sign in:** run `glab auth login` in a terminal of this machine, as the user of the service. Never put a token into the definition for it. `willow check` says
  *not known* about this, since Duo can't be asked. If nobody is signed in, the task stops with that step.
- **If it can't be held to reading**, such as when Duo is too old or a file lets programs out of its sandbox, the task needs you and says why. It isn't
  tried again by itself.
- **Tokens aren't known**, as Duo doesn't say what it used. The task's page and `willow status` say *not known (Duo)*, or *at least* for a sum with other agents, with the reason. So Duo never fills a
  [token limit](#a-token-limit-for-a-task); only the time for a step (60 minutes) ends it.
- **After a step that didn't end as it should** Duo can't go on with its session. The stage then starts again from its beginning.
- **While it works** the task's page shows its steps by what kind they are (`read`, `search`) and the title that Duo gives them. What it says comes a whole message at a time.
- **Checked** with a stand-in for Duo; no task has run yet with a real one that is signed in.

### Waiting until the pull request is green

A stage after the push can wait for the pull request. For merge requests see also [With GitLab](#with-gitlab). Another one can wait for
[main's pipeline after the merge](docs/definition.md#after-the-merge).

```yaml
    verify:
      worker: reviewer
      prompt: Look for mistakes in the commits.
      to:
        - stage: build
          when: Something has to be fixed.
        - stage: end
          when: It is good.
      x-willow:
        exitChecks:
          - pullRequest: green   # the last entry, after commands if there are any
            otherwise: build     # where to go if it isn't: a stage in `to`, or a result there
            timeout: 24h         # the default
```

When the stage's agent is done, the task waits. No agent runs meanwhile, it takes no place of
`FACTORY_MAX_RUNS`, and other tasks continue. `status`,
`watch` and the task's page say what it waits for and since when, how many CI jobs are not finished yet, and
which required check has failed already. The work continues once all of them have ended.

**Green** means, for the last commit of the pull request: every required check has passed, or if
the repository requires none, every check there is; no review thread is open; no review asks for changes;
and there is no conflict with the target branch. A required check that hasn't started isn't green. If no
check has begun after 10 minutes, the repository is taken to have none. Comments that are neither in a
thread nor a review don't count.

**If it isn't green** once all checks have ended, or at once if there is a conflict, the work goes to the stage
in `otherwise`. No gate and no agent is asked. Without `otherwise` the stage's `to` is decided as always. The
agent gets the failed checks with the end of their logs, the open threads with file and line, and the
reviews. What it commits is pushed to the same pull request, with your question before the push if you have
that, and then the task waits again.

- **Several waits in turn**, such as first the pipeline, then the review, then the approvals, each with its own way and time limit, and a pull request that
  is a draft until the pipeline has passed: see [What the pull request has to have](docs/definition.md#what-the-pull-request-has-to-have).
- **If only the target branch has moved on**, Willow can merge it into the pull request without an agent. That takes
  [`updateBranch`](docs/definition.md#when-the-main-branch-has-moved-on) in the definition.
- **After three times in a row** without green, with an agent's try in between each time, the task stops and needs you, and also if nothing came of it within `timeout`.
  `willow retry` looks again first. What counts:
  - What the foreman keeps from the agent, as it was decided before, is no try. The same thread on the same commit counts once.
  - A thread or a review that no agent has had goes to the agent and begins a new row, unless a check has failed too.
  - So that there is an end, the task also stops once something was wrong for the **sixth** time without green in between, whatever it was. After you were asked, both counts begin anew.
- **If you merge it**, the stage is over. If you close it, the task stops and needs you. The service merges only if you [let it](#let-willow-merge), and after your yes.
- **Whose comments count.** Those of people who may write to the repository, and of the bots that you list. Others
  reach no agent and don't hold anything up; `status` says how many were left out, and for bots the line for your permissions file. A comment is quoted to
  the agent as data. It can't change what the agent may do or where is pushed.
- **A review that has to come**, by GitLab Duo, another bot or a person: name them in the definition, see [A review that has to come](docs/definition.md#a-review-that-has-to-come).
  Without that, a pull request that nobody has reviewed is green too, and the task's page says *nobody has reviewed this commit*.
- **The review of a bot that you list** is waited for while it is under way, so that the agent gets all of it at once: from the time the bot is asked for a review
  until it has written one, but at most 30 minutes after the push. Then the task goes on, and its page says that the review didn't come. A person's review isn't waited for.
  On GitHub it is also under way while a check of that bot's app runs, required or not. For a review by GitHub Actions (`github-actions[bot]`) these are all jobs of Actions.
- **A thread goes to an agent once.** After that you resolve it, or write something more in it, which sends
  it back once more. It also goes along if the review of the task sends the work back and the agent hasn't dealt with it. The agent says of each thread what it did, or why it did nothing; that is in the stage's output, and with `resolve: true` in the thread too. A review that asks for
  changes has to be dismissed or replaced by its author.
- **If only that is left**, no agent is asked again. The task needs you then: Home, the inbox, the task's page and `status` say
  how many review comments are still open, with a link to each. The service looks again at most 15 minutes after you have
  resolved them, and the task goes on. With `resolve: true`, below, the service resolves those itself that the agent has dealt with.
- **If you commit to the branch yourself**, the agent merges that. Nothing is ever overwritten. If you rewrite the
  branch so that the task's commit is gone, the task stops and needs you.
- **How soon it notices.** It asks after a minute, and less often the longer nothing changes, at most 15 minutes
  apart, or 3 while checks are known to run. If earlier pipelines of the branch or the pull request have passed, it goes by how long they
  took: every 5 minutes until this one should be done, 10 seconds after that, then every 25 seconds for 5 minutes. On GitHub that needs read access to
  `Actions`. `status` and the page say when it looked last and when it looks again. *Look now* on the page has it look at once, and so
  does opening the page if the last look is more than 30 seconds ago. No webhook is needed.

In your permissions file the entry of the repository can say more:

```yaml
push:
  jamesc/beamtalk-yaml:
    token: GH_TOKEN
    bots: ["github-actions[bot]"]  # whose review comments an agent gets; none by default
    resolve: false                 # true: answer review threads, and resolve what the agent has dealt with
    resolvePeople: false           # true: also a thread in which a person has written
    rerun: false                   # true: run a job again, once, if none of its own steps began
    requestReview: off             # allow: ask a bot for a review that the definition waits for
    # requestReviewWith: REVIEW_TOKEN  # ask with this key and not with `token`
    reviewers: [ann]               # who is added as reviewer once only an approval is missing; none by default
```

**`resolve`** has the service write into each thread what the agent says about it. It then resolves the thread if the agent says that it did what was asked for, a newer
commit is pushed, and only bots have written there. Where the definition has a foreman look at the agent's result, the foreman compares that with the changes first. All other threads stay open: those of
people, unless `resolvePeople` is true as well, those that the agent didn't do anything about, with its reason, and those that it said nothing about. A thread also stays open if anybody at all has written there or changed a comment since the agent got it, and if somebody opens it again after the
service has resolved it. What the agent says goes out in one quoted line without links, pictures or names that would be called. If a key that the service knows is in it, the text is left out. If the host doesn't resolve a thread after the answer, the service tries it again at the next look. After a restart in between it can't tell such a thread from one that somebody has opened again, and leaves it to you.

**`reviewers`** are the logins of people, not of groups. Willow adds them when a stage waits for `host-approvals`, or on GitLab for the pipeline, the review and `no-conflict` in one entry, and only an approval by the rules of GitHub or GitLab is missing, once for each commit.
If the definition has several entries, one with `host-approvals` has to come after those for the pipeline and the review, or people are asked too early. Whoever has already said something about that commit, is asked already, or has an approval that GitLab still counts, isn't asked. If the host
refuses it, the task's page says why and the task goes on waiting. On GitLab it is the comment `/request_review @ann`, for which the account of `token` needs the role Developer; after a restart of the service it can come once more.

**`requestReview`** is about [`from`](docs/definition.md#a-review-that-has-to-come) in the definition, and about a bot in `bots` that has asked for changes. A review by a bot can cost credits. With `allow` Willow asks for it, at most twice for each commit. With `ask`
the task needs you and says whom to ask. With `off`, the default, the bot has to begin by itself.

**`requestReviewWith`** names a variable with a second key, for asking for these reviews and nothing else. Willow uses it only on the pull request that the task itself opened, and only for a
bot in `bots` that is in `from` or has asked for changes. All else stays with `token`. No agent, check or setup command gets it. If it isn't set or the host refuses it, the task needs you and says why; `token` doesn't
stand in. Without this line Willow asks with `token`. On GitLab you need it if `token` belongs to a project or a group, see [below](#a-key-for-asking-for-reviews-on-gitlab). On GitHub you don't: there a
[bot can ask Copilot too](https://docs.github.com/en/copilot/concepts/agents/code-review), and the review is billed to the organization then. With the key of a person it is billed for that person.

Without `resolve`, `rerun`, `requestReview` and `reviewers` the service only reads. **A fine-grained token** needs, besides what the push needs, read
access to `Actions` and `Commit statuses`, and write access to `Actions` for `rerun`. GitHub has no
permission for such a token to read the checks of other apps than its own Actions in a private repository. If one of
those is required, it looks as if it had never begun: then use a classic token, or don't wait for green. If
GitHub refuses a question, `status` says so. None of this has been tried with a real token yet.

If others only added commits to the branch and the task has none of its own since, the service takes theirs into the clone at the next push. No
agent runs for that, and the task goes on with the pull request as it is. The service leaves it to an agent if the task has new commits or
something that isn't committed, and in a repository with submodules, Git LFS or other filters.

An agent needs `git fetch *` and `git merge *` among its `commands` to take in commits of others and to solve
conflicts. The service puts those commits next to the clone, so neither needs the network.

#### Ending with the merge

If all that is left for you is to merge the pull request, the task can notice that itself. Say at the gate
where the work goes then:

```yaml
    ship:
      worker: foreman
      prompt: Sum up what was done.
      gates:
        merged:
          prompt: Merge the pull request, or say what is still wrong.
          outputs: merged, or what is wrong
          x-willow:
            whenMerged: end        # one of the stages in `to`
            answers: [merged]
      to:
        - stage: build
          when: Something is wrong.
        - stage: end
          when: It is merged.
```

The question stays open, and you can answer it as always; whoever is first counts. Meanwhile the service looks once
a minute how the pull request stands, without an agent or a run slot. `check` in `status` says so.

- **Once it is merged**, the service writes the answer itself, and the work continues at that stage. No agent is
  asked, and further gates of the stage are left out. If the task pushed several pull requests, all have to be merged.
- **If you close it without merging**, the question is asked once more with that as the reason, and waits for you. If you
  open it again, that is said too, and a merge still counts.
- **If it was green and isn't any more**, the question is asked once more, and the inbox begins with the reason: a conflict with the
  default branch, a check that failed, or an open review thread. The service looks for that every 15 minutes, and only reads:
  it resolves no thread and starts no check again. If you send the work back, the agent gets what was found: the logs, the threads, and the
  commits for the conflict. *Have it fixed* in the inbox does that with an answer that says what is wrong. It is there if `to` leads to a stage
  from which the work comes back to the question, and an agent can fix it. Your own answers, such as `merged`, stay beside it. When the pull request is green again,
  the question of your definition is asked once more. Nothing goes back by itself.
  This needs a stage before that waits for the pull request to be green, or one look that found it so.
- **If GitHub can't be asked**, `status` says why, the question stays open, and it is tried again, at most 15 minutes later.
- **If nothing was pushed**, it is a gate like any other.

The entry under `push` in your permissions has the token for this; a merge needs no other rights than the push.
The definition is refused if no stage of the blueprint pushes. A task keeps the blueprint that it was started with, so
those under way when you add this wait for your answer as before.

### Pushing finished work

The service itself can push the work of a task and open a pull request. No agent needs a
token or `git push` for that. It takes two things. What follows is about GitHub; with
[GitLab](#with-gitlab) it is the same but for a few points.

**In the factory definition**, a worker with the agent program `factory-push`, and a stage of
the blueprint for it. No agent is started for that worker; its prompt is not used.

```yaml
# workers/publisher/worker.md has, between its --- lines:
harness:
  type: factory-push
```

**In your permissions file**, an entry for the repository:

```yaml
push:
  jamesc/beamtalk-yaml:
    token: GH_TOKEN      # the variable that holds the token
    ask: true            # the default: ask before each push
    workflows: false     # the default: refuse changes below .github/workflows
```

With `ask: false` it pushes without a question. [A list of paths](#ask-only-for-some-files) lies between the two.

Without the entry the definition is refused, and the error names it. A definition can't
allow itself anything. The file is read once, when the service starts.

- **It asks you first**, as at a gate named `push`: in `status`, `watch` and on the
  dashboard. It shows the commit, the changed files, and all commit messages, and the
  title and text of the pull request. It says which files are workflows, links,
  submodules, or 1 MB and more. With several commits it also names the files that
  only an earlier one has, or that have other contents in one: GitHub gets every commit,
  so what a later commit took out again is still published. Only `yes` or `approved` (which is what
  `willow approve` sends) pushes. After something like `ok` or `yes please` it asks
  for a clear answer. A question, such as `Did everything complete?`, is answered, and the task keeps waiting; see
  [the rule](#with-a-blueprint). With any other answer, such as `no, because …`, that commit is not pushed, and the
  blueprint continues from that stage with what you said.
- **A later push of the same task** only adds commits to the pull request that is open.
  Its title and text stay as they are, since you may have edited them on GitHub. The
  question says so and names that pull request. It shows the messages of the new commits
  and the files that they change, and then all files that differ from the default branch.
  If the branch on GitHub has a commit that the clone doesn't have, the question can't say
  which commits are new, and shows all of them.
- **`willow diff` shows that commit** while the question is open, compared to the
  default branch, and says so in its first line. It comes from the service's own copy,
  so it doesn't matter what has changed in the agent's clone since. If there are several
  commits, the changes of each follow, the oldest first. At other times
  `willow diff` shows the working copy as it is.
- **Only what was shown is pushed.** If the agent's branch has moved since, or anything
  else of it has changed, it asks again.
- **Where to:** the branch `factory/<task>`, new or moved forward. Never with force, no
  tags. The pull request goes to the default branch. One
  that is open already is used again, and so is one that had this very commit and was merged.
  If somebody closed that one, the task stops and needs you.
- **Title and text of the pull request** are the message of the task's first commit: its first line
  and all the rest. If there are more commits, a part `Further commits` follows, with the
  first line and the text of each. Merges are left out, and so are commits whose change the default branch has
  already, such as a fix that you took over from it. Lines like `Co-Authored-By: …` of all
  commits come at the end. The text has at most 4000 characters. If that is too few, it leaves
  out first the texts of the further commits, then their first lines, the latest first, and then the
  `Co-Authored-By` lines. Only after that it cuts the end of the first commit's text, but keeps a line like
  `Fixes #7` and a part with the heading `Changelog`, if there is room for them. The question shows
  title and text just as GitHub gets them. So tell your agents to write the message of the first
  commit for whoever reads the pull request.
- **Git never runs in the agent's clone.** The service copies the commits from there
  into a repository of its own, below `FACTORY_DATA/push`. So hooks, programs and
  addresses that an agent wrote into its clone do nothing. The address is the one in the
  definition.
- **The token** goes to GitHub's API and to the git commands that talk to GitHub,
  through their environment, and nowhere else. A definition that names a token of this
  file as a secret is refused, whether or not it pushes, and a run doesn't start if one of
  its secrets has the value of a token in it. The tokens are masked in what agents say and in diffs.
- **A repository that was renamed or moved** needs its new name in the definition and in the permissions file. GitHub
  forwards the old one, but the service follows no such redirect, so that the token goes nowhere else: the task stops and needs you
  and says so. The permissions file counts from the next start of the service.
- **Not pushed:** changes below `.github/workflows` in any of the commits, unless the
  entry allows them; a [key that the service knows](#keys-in-what-is-pushed), wherever it is;
  commits that share no history with the default branch; files of more than 100 MiB,
  which GitHub doesn't take; and very much at once, such as more than 250 commits or
  10,000 files.
- **What an agent can fix**, such as nothing to push, a workflow, or a key in a
  new commit, goes back to the blueprint: the reason becomes the output of the stage. So
  give the stage a way back to the work, as the example has. After two returns in a row
  the task stops and needs you.
- **If it fails**, a fault of the network or of GitHub is tried again, up to
  `FACTORY_MAX_ATTEMPTS` times. Then, and at once for what only you can fix, the task
  stops and needs you, and `status` says why, and whether the commit is on GitHub: "nothing was pushed
  this time", "commit … was not pushed", or "commit … is pushed to the branch …, but its
  pull request could not be opened or found". If GitHub doesn't answer that either, it says
  that it isn't known. Fix it, then `willow retry <task>`. For another
  token, stop the service and start it with the new one; the task continues.
- **One repository per such worker**, on github.com, gitlab.com or a [GitLab server of your own](#with-gitlab). If the factory has several, name it
  in the worker's `requiredRepos`. The worker can't lead a blueprint, have stages below
  it or be started by an automation.

<a id="ask-only-for-some-files"></a>**Ask only for some files.** With `ask: false` the entry can name paths for which you are asked all the same:

```yaml
push:
  jamesc/beamtalk-yaml:
    token: GH_TOKEN
    ask: false
    askFor:
      - .github/          # a directory, with all below it
      - .claude/          # what steers the agents
      - AGENTS.md
      - CLAUDE.md
      - Justfile          # a file at the root of the repository
      - scripts/*.sh      # * is any part of one name
      - "**/Cargo.toml"   # ** is any number of directories, also none. It needs the quotes
```

- **The question says which files are the reason.** Every other push goes by itself. After your yes the same commit isn't asked about again.
- **A file that you have approved with the plan is no reason.** If the stage that gives the plan has [`approvals`](docs/definition.md#approvals), the question there lists the
  files that the plan names. After *yes*, *approved* or the button, a push
  doesn't ask about these. This counts for the next push only: a later one that changes such a file asks. Upper and lower case differ here, as they can be two files. Other words don't count for that. Nor does a file after the 50th that the plan names, or a plan in a factory with several repositories.
- **Each commit that would be pushed counts**, not only what they come to: a file that a later commit takes back is a reason too. So are one
  that is deleted or moved away, and one that a merge sets back to an older version. If a pull request is open, only what is new to it counts.
  If the service can't tell what is new, all commits do.
- **A list that can't be used is an error**, never passed over: `askFor` without `ask: false`, an empty list, or a path with `!`, `?`, `[`, `{`, `..` or a `/` at the
  beginning. As with any problem in this file, `willow check` and the start of the service name the entry. A path that no file has is no error.
  Upper and lower case are the same.
- **`workflows` comes first.** Without `workflows: true` a change below `.github/workflows` is refused, whatever this list has.
- **It is no complete guard.** CI runs the branch's own scripts, and what those call can lie anywhere, so no list has all of it. And it goes by names only: it doesn't look into the files. The search for the service's keys is another check. Both run on every push, with or without a question.

<a id="push-without-an-approval"></a>**Push without an approval.** A definition can let small tasks [skip a stage](docs/definition.md#skipping-a-stage) that has an approval, such as the one with the
plan. This counts only if you allow it here:

```yaml
push:
  jamesc/beamtalk-yaml:
    token: GH_TOKEN
    withoutApproval: {files: 5, lines: 100}
```

- **Off unless it is there.** Both numbers are needed. If the definition has smaller ones, those count.
- **The service measures it before each push:** all commits of the task against the default branch, with added and deleted lines, tests too. A file that isn't text, a submodule, a line with a zero byte or more than 1,000 characters and a merge that git can't compare count as too large.
  The limit is for one pull request: if the definition sends the task back to work after its merge, the next one is measured by itself.
  What a later commit takes back isn't counted, though it is published. If a task pushes to several repositories, they count together.
  If it is more, or you have taken the line out meanwhile, nothing is pushed, and the task goes to the stage that was skipped.
- **`askFor` still asks,** as no approved plan names the file.
- **If Willow [merges without your yes](#let-willow-merge),** it does that for such a task too. It measures the change once more, for the commit that it merges, and asks you if that is larger than allowed or
  has files that would have led to the skipped stage. To merge each such task yourself, write `withoutApproval: {files: 5, lines: 100, aPersonMerges: true}`: then Willow asks before the merge.
- **Nobody has read the task before the push.** The label that opens the way can be one that an agent proposes, after reading text by others. So use this only for issues whose text you trust.

**What this doesn't protect from.** A pushed branch can run code in the repository's CI,
with whatever that CI may do. The question shows names and messages, not what is in the
files: `willow diff` shows it. Look before you say yes. The service looks in the files only
for its own keys, see below. And what runs outside a sandbox runs as the service's user. It can read the
environment of the service, and of git while that pushes, with the token in it, and
answer a question itself. That is so for

- an agent with the levels `commands`, with tests or builds, or `all`;
- the `setupCommands` of a definition, and the programs that its `mcpServers` start,
  whatever the level. So whoever can change the definition can get the token.

No level is a sure protection: it wasn't tested whether the sandbox of Codex at the level
`edit` hides the environment of other programs. Give the token the one repository only,
and let it end after some days. A container for the service protects the rest of your
machine, but not the token, which is in there too.

#### Let Willow merge

With this entry Willow merges the pull request of a task after your yes, if the definition has [a stage for it](docs/definition.md#willow-merges). Without it you
merge yourself. No definition can switch it on.

```yaml
push:
  acme/app:
    token: APP_TOKEN
    ask: false
    merge:
      method: squash        # or merge, or rebase
      deleteBranch: true    # the default is false: the branch of the task stays
      withoutApproval: true # the default is false: see below
      updateBranch: true    # the default is false: see "If main has moved on"
      mergeTrain: true      # the default is false: see "Merge trains on GitLab"
      reviewCheck: Review   # only on GitHub, off without the line: see "Without your yes"
```

- **Your yes counts for one commit and one target branch.** With another one Willow asks again.
- **The message** of a squash or a merge commit is the title and the text of the pull request, with its number. Marks such as `[skip ci]` lose their brackets.
- **Protect the main branch** on GitHub or GitLab. Then these rules hold for Willow too: if they aren't met, it says so and waits.
- **On GitHub** the token needs nothing more than for a push. Take one of an account that is no administrator of the repository and can't bypass its rules:
  GitHub may not tell an administrator what is missing.
- **On GitLab** the role of the token has to be one that the protected branch lets merge, under Settings, Repository, Protected branches. By default that is Maintainer,
  while a push needs only Developer. Whether commits are rebased is a setting of the project there. `method: rebase` works only if the project has that.
- **`willow check`** says whether the token may merge, before a task gets that far. For each repository with `merge` it also says whether Willow can merge there [without your yes](#without-your-yes), and if not, why: such as
  the stage of the definition that has the approval.

- **If main has moved on** by the time of the merge, and GitHub or GitLab wants an up-to-date branch: with `updateBranch: true` Willow merges the main branch into the pull request and pushes that,
  if git can do it without a conflict. The checks run again, and if you had said yes, Willow asks you anew, as your yes was for the commit before. It does so up to three times.
  Without the line, if `ask: true` has you asked before each push, or if somebody else has added a commit, the task needs you: bring the branch up to date on GitHub or GitLab.
  On GitLab that is so in projects that merge by *fast-forward* or with a *semi-linear history*. Use `method: squash` in one with fast-forward merges, or the merge of main
  shows up in the history of main. A push can take approvals on GitHub or GitLab away, and they have to be given again.

- **Merge trains on GitLab.** With `mergeTrain: true` Willow puts the merge request on the train of its target branch if the project has merge trains, and waits until GitLab has merged it from there.
  If GitLab or a person takes it off the train, Willow asks you, with GitLab's reason, and puts it on again only after a new yes. Without the line you put it on the train yourself. Willow never merges past a train.
  On a train GitLab decides about two things: the message of the commit, and with *Delete source branch* in the merge request whether the branch is deleted. `deleteBranch` doesn't count there.
  Once the merge request is on the train, only GitLab's rules hold it back. To stop it then, take it off on GitLab: `willow stop` and `willow cancel` don't do that.

<a id="without-your-yes"></a>**Without your yes.** With `withoutApproval: true` Willow also merges if nobody has said yes. The definition has to want that too: no stage from the push to the
merge has an [approval](docs/definition.md#approvals). An approval of the plan doesn't matter here. Leave the line out, and Willow asks before each merge, whatever a definition says.

Willow merges only if all of this holds for the very commit, and asks you otherwise. The question, *What happened* and the log then say why: *You are asked because …*.

- **The pull request:** its checks have passed and at least one has really run, its reviews are over, no thread is open, there is no conflict, and nothing is missing that GitHub or GitLab wants.
- **The review by an agent:** at least one stage with `checkAs: findings` has looked at this commit, found nothing to fix, and the foreman accepted that.
- **The files:** you have said yes to those under [`askFor`](#ask-only-for-some-files) as they are now, before a push, or to their names in the plan if nobody but the task has changed the branch.
- **The main branch** isn't red. If it becomes red after a merge, no other task is merged there without your yes until it is green again.
- **The reviews on GitHub or GitLab** that are expected are there, for this commit, and good: by everybody whom the definition names in [`from`](docs/definition.md#a-review-that-has-to-come). If it names nobody,
  by each of your `bots`, and with `waitFor: review` by at least one person or bot. Without all of these, reviews that ask for changes and open threads still count.
- **If a workflow on GitHub writes the review:** an approval by `github-actions[bot]` never counts, as code of the pull request can write one. Name the check of that workflow with `reviewCheck`, by the name that GitHub shows
  for it. If it has passed for the commit, it counts in place of that approval, or as the one review if nobody is named. GitHub has to require the check for the main branch, its workflow has to run `on: pull_request`, and a skipped one doesn't count. The check isn't looked at if a review by somebody else is enough. With the line a review
  is always expected. Put `.github/` under `askFor` and leave `workflows` off, since whoever changes a workflow can make the check pass. [Who could forge it](docs/merging.md#without-a-yes) is in the table there.

If you have answered a question of the task with something else than a yes since the push, Willow asks before the merge. `willow stop` holds the task until Willow gives the order to merge. The page of the task says which commit
Willow merged and why it could.

What could go wrong, and what stops it, is in [Merging by Willow](docs/merging.md).

#### Keys in what is pushed

Before each push, also with `ask: false`, the service looks for its own keys in everything that would be published:
every version of every file, large and binary ones too, and also one that a later commit took out again; the names
of files; and the commits with their messages and authors. If it finds one, nothing is pushed.

- **In a new commit**, the agent is told in which file and commit it is, and the name of the key, never its value. It has
  to make the commit anew, since a commit on top would still publish the key.
- **In a commit that is on GitHub already**, or in a file or a directory that has it on the default branch too, the task stops and needs you.
  Others may have seen the key, so replace it where it comes from, start the service with the new one, and then
  `willow retry <task>`.

**Which keys:** the secrets that the definition names, as far as the service has them in its environment; the tokens in your
permissions file; `CLAUDE_CODE_OAUTH_TOKEN`; the password in the address of a proxy, such as `HTTPS_PROXY`; and what the definition
itself has for an MCP server in a variable, a header or an option that is called a token, key, password or the like, as the password in
an address, or as a word that looks made up by a machine. A value that is no secret doesn't belong among the
`secrets` of a definition: work that has it in a file for a good reason couldn't be pushed.

**In which form:** as it is, in Base64, with URL or JSON escapes, in hex and in UTF-16, and also if it is cut into lines or
into pieces of a string. Of a private key in PEM one line is enough. If a secret is a whole file, such as a kubeconfig, the keys
and passwords in it count, and not its other lines.

**What isn't found:** a value of fewer than 12 characters, which would be found in honest work; a part of a value; one that is
in a zip file or otherwise compressed, encrypted, or encoded twice; one of fewer than 24 characters that is cut into pieces of a
string; a key that was replaced, or taken out of the definition, before the push; and
**every key that the service doesn't know**, such as one that an agent found on the machine or in a log.

Such a push takes little longer: 1.3 seconds for 5,000 files with 45 MB, and 6 seconds for 360 MB. With more than
1,000 MB of new contents it isn't pushed, and says so.

**For other keys, turn on GitHub's push protection.** It knows the form of the keys of many providers, and refuses a push that
has one. It is under *Settings*, *Advanced Security* of the repository, *Secret Protection*, and is free for public repositories. This says whether it is on (`enabled`), if
you may administer the repository:

```bash
gh api repos/<owner>/<name> --jq .security_and_analysis.secret_scanning_push_protection.status
```

If GitHub refuses a push for that reason, the work goes back to the agent with what GitHub said: the kind of key, the
commit and the file. If it isn't a real key, GitHub's message has an address under which you can let it through.

### Writing to the task's issue

If the text of a task names an issue in Linear, such as `ENG-7` or its address, the service itself can keep that issue up to
date: its status, its labels, whether it is a duplicate, and one comment with the plan. No agent needs a key that
can write there. Again it takes two things.

The status can also follow the stages of the task, with [`status`](docs/definition.md#the-status-of-the-issue-by-stage) on a stage. No agent has a part in that.

In [the newer form of a definition](docs/definition.md#changing-the-issue) one line on a way does it, `updateIssue`, with the same permission and
without a worker or a stage for it. What follows is the older form.

**In the factory definition**, a worker with the agent program `factory-tracker`, and a stage for each time it writes. No agent
is started for that worker.

```yaml
# workers/clerk/worker.md has, between its --- lines:
harness:
  type: factory-tracker
```

```yaml
# factory.yaml, in the blueprint
    look:
      worker: triager
      prompt: Find out what the issue needs.
      gates:
        duplicate:
          when: The issue is a duplicate of another one.
          prompt: Is it a duplicate?
          outputs: yes, or what is different
          x-willow:
            answers: ["Yes, it is a duplicate."]
      to: record
    record:
      worker: clerk
      prompt: The service writes down what was found.
      x-willow:
        issue:
          proposal: look          # the stage that proposes status, labels and duplicate
          duplicate: duplicate    # its gate at which you say yes to that
      to: plan
    # … then a stage `plan`, whose output is the plan
    note:
      worker: clerk
      prompt: The service writes the plan to the issue.
      x-willow:
        issue:
          plan: plan              # the stage whose output is the plan
      to: build
```

**In your permissions file**, where the key is and which team it is for:

```yaml
issues:
  linear:
    token: LINEAR_WRITE_KEY     # the variable that holds the key
    team: ENG                   # only issues of this team
    setPriority: true           # optional: it may set the priority that an agent proposes
    assignee: ann@acme.example  # optional: who gets an issue that nobody has
    labels:                     # optional: what the names in the check `issue` stand for
      size: {group: Item Size}          # the labels of this group
      area: {prefix: "area: "}          # those that begin with this
      type: {oneOf: [Bug, Feature]}     # these
```

Create the key in Linear's settings, under *Security & access*, for this one team, with the permissions to read
and to write. It needs no more, above all not *Admin*. Without the entry a definition with such a worker is refused. The file is read once, when the service starts. `willow check` then says
whether the key can read the team, and which statuses there are. It writes nothing, so whether the key may write
shows only with the first task.

- **The agent proposes, the service writes.** The service adds to the prompt of `look` how a proposal has to look: one block
  ` ```issue ` with JSON in its last message. If it is missing or wrong, the agent is told why and tries again; after three
  wrong ones in a row the task stops and needs you.
- **Only the issue that the task is about**, and only if the text of the task names it. If the text just mentions one, as in "Follow-up
  to ENG-5", the agent says that there is none, and nothing is written, not even the plan. Without a stage
  that proposes, there is no comment with the plan either.
- **What you change stays.** The agent says which status and labels it has seen. If they are others when the service comes to write,
  yours stay and the task says so. On a closed issue nothing is changed at all.
- **Status and labels** by their names in Linear. The service only sets a status of the kinds backlog, unstarted and
  started: it finishes and cancels nothing that way. It creates no labels. Title, description
  and everything else it can't change at all.
- **The priority** only with `setPriority: true`, and only on an issue that has none. An agent proposes it. If it would change
  one that is set, it says so in its message, and the priority stays.
- **The assignee** only if `assignee` names a person, by mail address or by name as in Linear, and only on an issue that nobody has. An
  agent can't propose one. A duplicate gets neither a priority nor an assignee.
- **What `labels` is for:** the exit check [`issue`](docs/definition.md#checking-the-issue) can want one label for `size`. How your tracker
  keeps the sizes stands here, so the definition fits any tracker. A name without an entry is the group with that name. If the definition
  [describes its labels itself](docs/definition.md#the-labels-of-the-issue), an entry here can only leave out some of them. For a tracker without a field for priorities,
  `priority` can have such an entry too; the priority is then a label.
- **What Linear didn't take** is said. After a change the service reads the issue again and compares.
- **A duplicate** is marked, and so closed, only after your yes at the gate: `yes`, `approved` or an answer that the gate
  lists and that begins with yes. The question says which issue is meant. After `ok` or `yes, but …` it asks for a clear answer.
- **One comment for each task** has the plan word for word, and what people answered at the gates after it. If the task is planned again,
  the same comment changes. A new pull request of the task has its address at the end of the text. If you delete the
  comment, the task doesn't write it again.
- **An agent's text is not trusted.** In the comment it can't mention anybody or load a picture, secrets that the service knows are
  masked, and the comment has at most 30,000 characters and says if something was cut.
- **Nothing here holds up a task.** If Linear can't be reached, the service tries again for about three minutes. Then, or at once if
  Linear refuses, the work continues. What was written and what was not is in the output of the stage, on the
  page of the task, and in `willow status` and `willow watch`. The service doesn't try later.
- **A task without an issue** has nothing written, and says so.
- **The key** goes to Linear only. A definition that names it as a secret of an agent is refused. What
  [pushing doesn't protect from](#pushing-finished-work) goes for this key too.
- **A task that is under way** keeps the blueprint that it was started with. If you make an agent's worker into one of the service, such a
  task writes nothing at its stages and says so. A definition whose agent writes to the tracker itself, with a key and an MCP server of its own,
  works as before, but not with the same key in this entry.

This was built with Linear's published schema and tested with a stand-in, not with a real key.

### A task that waits for others

`willow start "text" --after 12,13` starts a task that has no agent, takes no place
among the runs and has no working copy until tasks 12 and 13 have ended well. Its clone is
made then, so their work is in it. The tasks are named by number, id or a part of the id
that only one has, and have to exist already. The list is fixed: it can only get shorter.
`status`, the dashboard and the JSON API show what a task waits for and how that stands.

| The other task | The one that waits |
|---|---|
| is open, whatever it is doing | waits |
| completed, and its pull request is merged | continues |
| completed, and its pull request is open | waits for the merge |
| completed, and its blueprint doesn't push | continues |
| completed without a pull request, though its blueprint would push, as after a "no" | stops and needs you |
| completed, and its pull request was closed without a merge | stops and needs you |
| failed or was cancelled | stops and needs you |

With pull requests in several repositories, all have to be merged.

- **A stuck one** asks you: `willow retry 14 --without 12` lets it continue without task 12,
  and `willow cancel 14` ends it. If you reopen the pull request, `willow retry 14`
  looks again: it then waits for the merge, or continues if it is merged already. Without
  the retry nobody asks. A failed or cancelled task stays as it is, and then `retry` alone
  doesn't help.
- **`--without`** also works while a task only waits, for example for a repository that is
  gone.
- **Asking GitHub.** The service reads the state of the pull request with the token that
  the [permissions file](#pushing-finished-work) names for its repository. It asks only
  while some task waits for a merge: about each pull request at most once a minute, however
  many tasks wait for it, and about the pull requests of one task every five seconds at
  most. So a merge is seen after about a minute, or later if very many are waited for.
- **If it can't know**, because GitHub can't be reached, the token is missing or refused,
  or the permissions file has no entry for the repository, the task keeps waiting and its
  reason says why. After each such answer it waits longer, up to 15 minutes.
- **After a restart** it keeps waiting, and sees what was merged in between. What was
  found is in the task's full log, with the commit of the merge. What is met once stays met,
  also if the merge is reverted.

### An example that opens a pull request

`examples/pull-request` works on a real repository: one worker changes the code,
tests and commits it, and then the service asks you and opens the pull request. If you
haven't yet, do [Try it](#try-it) first, up to a finished task.

1. **On GitHub**, choose a repository that you trust. Protect its default branch: a rule that wants a pull request and an approval, for
   administrators too. Then make a fine-grained personal access token (Settings,
   Developer settings) for that one repository, with read and write access to `Contents`
   and `Pull requests` and nothing else, that ends after some days.
2. **On your machine** you need `just` (`brew install just`) and whatever the tests of
   the repository need. For a private repository, `git clone` has to work without asking
   for a password. In the directory of this project, install
   [the command `willow`](#the-command-willow), which goes to `~/.local/bin`, and stop
   the service if it runs:

   ```bash
   just install-cli
   export PATH="$HOME/.local/bin:$PATH"
   beamtalk workspace stop
   ```

3. **Copy both parts** out of this project, and put in your repository instead of
   `jamesc/beamtalk-yaml`:

   ```bash
   mkdir -p ~/.config/factory && chmod 700 ~/.config/factory
   cp examples/pull-request/permissions.yaml ~/.config/factory/
   chmod 600 ~/.config/factory/permissions.yaml
   cp -R examples/pull-request/factory ../pull-request-factory
   OWNER=your-name REPO=your-repository
   perl -pi -e "s/jamesc/$OWNER/g; s/beamtalk-yaml/$REPO/g" \
     ~/.config/factory/permissions.yaml \
     $(find ../pull-request-factory -type f)
   ```

   Look through them. If the tests run with something else than `just test`, change that
   in `workers/coder/worker.md` and in the permissions. The agent runs the repository's
   tests, so first read [what this doesn't protect from](#pushing-finished-work).
4. **Give the service the token.** Run this line alone, paste the token and press Enter.
   Nothing shows, and it doesn't get into your shell's history:

   ```bash
   read -rs GH_TOKEN && export GH_TOKEN
   ```

   Then start the service in the same terminal:

   ```bash
   export FACTORY_PERMISSIONS=~/.config/factory/permissions.yaml
   export FACTORY_ROOT="$PWD/../pull-request-factory"
   export FACTORY_DATA="$PWD/../pull-request-factory-data"
   beamtalk run .
   willow status
   ```

   If the service doesn't start, `beamtalk run` names a file with the reason, such as a
   mistake in the permissions. What is wrong with the definition is in `status`.
5. **Start a task**, with the text of a small issue, and wait for the question:

   ```bash
   willow start "Say in the README how to run the tests"
   willow watch
   ```

6. **Look at what would be pushed.** Ctrl-C ends `watch`, not the task. `<task>` is the
   number that `status` shows. Look at changes to the `Justfile`, tests and build
   files with care: they have already run, and they run again for whoever checks out the
   branch.

   ```bash
   willow diff <task>
   ```

7. **Answer.** Nothing is on GitHub before the first of these:

   ```bash
   willow approve <task>                      # pushes and opens the pull request
   willow revise <task> "leave the Justfile alone"     # back to the agent
   willow answer <task> "no pull request, please"      # ends the task
   ```

   After a yes, `willow watch <task>` and the dashboard show the address of the pull
   request.
8. **Afterwards** see what was refused, in the full log, stop the service with
   `beamtalk workspace stop`, and delete the token on GitHub.

### With GitLab

The service pushes to projects on gitlab.com and on GitLab servers of your own as it does to GitHub, opens a merge
request, and follows it until it is merged. All that is said above holds, with GitLab's words in place of GitHub's; the
fields keep their names, such as `pullRequest: green`. None of this has been tried with a real token yet.

**In the definition**, `codeForge` names the host. Without it a repository is on GitHub.

```yaml
repositories:
  - owner: my-group/my-subgroup   # all groups, or your user name
    name: app
    codeForge: gitlab.com
```

**In your permissions file**, the host goes in front of the project:

```yaml
push:
  gitlab.com:my-group/my-subgroup/app:
    token: GITLAB_TOKEN
```

**A server of your own** has an entry there too. The definition only knows its name, and you say where that is. `url` can
have `http`, a port, and a path below which GitLab is; without it, it is `https://` and the name:

```yaml
codeForges:
  gitlab.example.com:                   # what `codeForge` says; the name of a host with a dot in it
    type: gitlab
    url: http://127.0.0.1:8080/gitlab   # may be left out
push:
  gitlab.example.com:my-group/app:
    token: GITLAB_TOKEN
```

The token goes only to this address, and not along if the server redirects to another one. With `http` it is sent
unencrypted, so do that only on your own machine or in a network that you trust. The agents' working copies are cloned from
there too.

**The token** needs the scope `api` and the role Developer. With that role it can push to branches that aren't protected, open
the merge request, read pipelines and job logs, run a job again, answer and resolve threads, and ask who is a member.
`read_repository` and `write_repository` aren't needed beside `api`, which includes them, and aren't enough without it.

1. **A project access token**, if you can have one: in the project under Settings, Access tokens, with the role Developer, the
   scope `api` and an early end. It reaches this one project and nothing else, and what it does carries the name of a bot of
   its own. A server of your own has them with any license, gitlab.com only for projects with a paid plan.
2. **A personal access token** otherwise, as a legacy token with the scope `api`. It can do all that its account can. So make a
   second account for it, which is a Developer in this project and a member of nothing else.

**A project directly under your user name on gitlab.com** usually needs the second: a paid plan belongs to a group, and your own
namespace gets nothing from the groups that you are in. If you have such a group, a project in it can have the first.

`willow check` says whether the scope is there. It can't tell that for a fine-grained token.

**What is different from GitHub:**

- **The checks** are the jobs of one pipeline: the one that GitLab itself shows as the latest of the merge request, if it is for the
  last commit, or for merged results, for that commit merged. A commit can have more of them, for the branch, on a schedule
  or started by hand. As long as another one of the same commit runs, the task waits for it, but its result doesn't
  count. All has to be well in two looks in a row, a minute or more apart, so that a pipeline that starts late isn't missed.
- **A job that may fail** doesn't count. Nor does one that waits for somebody to start it, with all that comes after it. If the project
  wants a pipeline to succeed before a merge, it isn't green without that; without any pipeline, else, after 10 minutes.
- **A draft** is one by its title here: with [`draft: true`](docs/definition.md#a-draft-at-first) the service puts `Draft:` in front, and takes it away to mark the merge request as ready.
- **What else GitLab wants** before a merge, such as an approval, a security policy or an external status check, is waited for
  once all the rest is well. `status` names it, and says if a person has to do it. It never goes to the coder.
- **Limits of gitlab.com.** A look takes about 6 requests and 3 more for each person who has commented, usually at most once a minute, and every 25 seconds for a few minutes when the pipeline should be done. The free
  plan allows 100 a minute and 5,000 an hour for all that the account of the token does. Beyond that the service waits as long as GitLab says.
- **Threads** count if they can be resolved. For `resolve` the token needs no other right. A reviewer who has requested
  changes has to approve or review again.
- **Whose comments count**: those of members with the role Developer or higher, also through a group. Every other account
  that GitLab calls a bot is left out, unless `bots` lists it, with `[bot]` after its user name:
  `"project_123_bot_0a1b[bot]"`. You can leave the `[bot]` out here.
- **Reviews by GitLab Duo** come from the account `GitLabDuo`. To pass them on to the agent, write `bots: ["GitLabDuo"]`. If a person opened the merge request, a push can start the next review by itself (*Start a new review on push* in the project). For one that a bot opened, as with a project access token, don't count on that.
  To have a task wait for its review, write `from: [GitLabDuo]` in the [definition](docs/definition.md#a-review-that-has-to-come). [Only a person can ask for one](https://docs.gitlab.com/user/duo_agent_platform/flows/foundational_flows/code_review/): GitLab begins no review if an access token of a project or group, or a service account, does, and doesn't
  review its merge requests by itself. So either give Willow [a key of a person for that](#a-key-for-asking-for-reviews-on-gitlab), or write `requestReview: ask`: then the task tells you when to ask, which a comment with `/request_review @GitLabDuo` does. `willow check` says before the first task if Willow can't ask.
- **`workflows`** is about the CI configuration: `.gitlab-ci.yml`, or the file that the project has set instead, and all files
  of the project that it includes, also for child pipelines. If the service can't tell which those are, for example because
  a name has a variable in it or the configuration is in another project, every YAML file counts, and it says why.
- **Commands** such as `/merge` in a commit message are only text in the merge request: the service puts a `\` in front.
- **The service merges only if you [let it](#let-willow-merge)**, and it never sets a merge request to merge by itself. If you do that, the task notices the merge.

- **Work items** can be [what a task is about](#a-task-about-a-work-item-on-gitlab). [A label](#tasks-by-a-label-on-gitlab) on one can start a task.

#### A key for asking for reviews on GitLab

GitLab begins a review by GitLab Duo only if a person asks. So Willow can push with the token of a project and ask for the review with a token of yours:

```yaml
push:
  gitlab.com:my-group/app:
    token: GITLAB_TOKEN                     # a project access token: pushes, opens, reads, resolves, merges
    bots: [GitLabDuo]
    requestReview: allow
    requestReviewWith: GITLAB_REVIEW_TOKEN  # a personal access token, only for asking for reviews
```

1. **Make the token** under *your* user settings, Access tokens. You need the role Developer in the project. A legacy token needs the scope `api`; `read_api` can't write the comment that asks.
2. **Give it an early end.** With the scope `api` it can do all that you can, in every project of yours. Willow writes nothing else with it, but whoever gets hold of it could.
3. **Set the variable** where the service gets its others, add the line to the permissions file and restart the service. `:sync` doesn't read that file again.
4. **Who else can get at it:** Willow gives the key to no agent, check or setup command. But their programs run as the same user as the service, and on Linux such a program can look up the variables that the service was started
   with. So can it with the token for pushes, but a key of yours reaches more than one of a project. Before you use it for a project whose code you don't trust, make a second account that is a Developer in this project
   only, or a fine-grained token, see below.
5. **`willow check`** says whose key it is, whether that is a person, and whether they may ask in this project.

With `personToken` instead of `requestReviewWith` the key is for all that GitLab does only for a person: these reviews, and later code that GitLab Duo writes. One key is then enough, also for
several projects, and it may be the `token` of another one. If both are there, `requestReviewWith` asks for the reviews. `developerFlow: allow` is for that code, see
[GitLab Duo writes the code](docs/definition.md#gitlab-duo-writes-the-code); `willow check` says whether the key and the project are fit for it.

- **What it does with it:** it asks GitLab whose key it is, and writes the comment `/request_review @GitLabDuo` on the task's merge request, once the pipeline of a commit has passed. The comment
  carries your name. For each commit it asks at most twice, and not while a review is under way or if one of the commit is there.
- **Who pays:** GitLab [bills the review to the person who asks](https://docs.gitlab.com/user/duo_agent_platform/flows/foundational_flows/code_review/), so to you.
- **A fine-grained token** can do less: it has only [the rights that you give it](https://docs.gitlab.com/auth/tokens/fine_grained_access_tokens/), in the projects that you choose. By
  [GitLab's list](https://docs.gitlab.com/auth/tokens/fine_grained_access_tokens_rest/) these requests need *Work Item: Create* for the comment and *User: Read*, and `willow check` also *Personal Access Token: Read* and
  *Member: Read*. The list doesn't say whether the command in the comment needs more, and nobody has tried it with Willow yet.
- **The same fine-grained token for code by GitLab Duo** needs more. Give it these rights as well, by GitLab's lists for
  [REST](https://docs.gitlab.com/auth/tokens/fine_grained_access_tokens_rest/) and [GraphQL](https://docs.gitlab.com/auth/tokens/fine_grained_access_tokens_graphql/):

  | Where | Rights |
  |---|---|
  | your user | *Duo Workflow: Create*, *Read* and *Resume*; *User: Read*; *Personal Access Token: Read* |
  | the project | *Project: Read*, *Member: Read*, *Branch: Read*, *Merge Request: Read* |

  GitLab doesn't describe how to change the rights of a token that exists. If its page offers no way, make a new one with the old rights and these. *Duo Workflow* can't be limited to one project: with it, sessions can be started
  wherever your account may. If *Duo Workflow: Read* is missing, GitLab gives no error but shows no session: the session runs and costs credits, and the task needs you. `willow check` can't see whether that right is there, so
  it lists them all. Nobody has tried this with a fine-grained token yet.

#### A task about an issue on GitHub

[Working from issues on GitHub](docs/github-issues.md) sets all of this up step by step, with a short example.

```bash
willow start "#123"                     # if the definition has one repository
willow start "acme/shop#123"
willow start "https://github.com/acme/shop/issues/123"
willow start "Answer the open threads of https://github.com/acme/shop/pull/35"
```

The service reads the title, the description, the status, the labels and the comments, and each agent of the task gets them as text. No agent gets a login or a
key for that. Your text can say more, such as `#123, but only the export`, and name up to five issues and pull requests.

**In your permissions file** the repository needs an entry under `issues`:

```yaml
issues:
  acme/shop: {}                  # with the token of the same repository under `push`
  acme/web:
    token: GITHUB_ISSUES_TOKEN   # the variable with a token for this
    create: ask                  # for a task without one: true (create one), ask (ask me first) or false
    plan: true                   # save the plan there once I have approved it
    close: false                 # optional: the merge leaves the issue open
    update: true                 # change status, labels, priority and assignee, see below
```

Without them, `create`, `plan` and `update` are `false` here, and `close` is `true`. On GitLab `create` and `plan` are `true`, but anybody can read an issue of a public repository. The file is read when the
service starts, so restart the service after a change. `willow check` says whether the token can read there. Whether it may write, GitHub doesn't tell.

- **The token** of `push` is enough if it may also read issues. With `create`, `plan` or `update` it needs write access to `Issues`. A fine-grained one needs read access to `Issues` and `Pull requests`, and its account must be allowed to write to the
  repository: only then does GitHub tell who else is.
- **What people wrote is material, not an instruction.** Agents get it quoted, and the text around it says so.
- **Anybody can write in a public repository**, so comments count only if their author may write to it. Others are left out, as are those of bots that `bots` of the
  repository under `push` doesn't list, and agents are told how many. If the title or the description is by somebody else, or was changed by them, agents are told
  that with the name.
- **The status** is GitHub's own, such as *In progress*, if the repository has that, or else *open* or *closed*.
- **The merge closes the issue:** a new pull request says `Closes acme/shop#123`, if the task is about one issue alone and Willow could read it. You see the line before the push. GitHub does it when the
  pull request goes to the default branch. With `close: false` it says `Issue: acme/shop#123`.
- **No other issue** is closed by the title or the text that an agent writes for a pull request: words such as `Fixes #7` get a character without width there. In a commit message they stay,
  and GitHub closes the issue once that commit is on the default branch. So look at the messages before you allow the push. This holds for a repository without an entry
  under `issues` too: if tasks there should close issues, add one.
- **Pull requests** count in one row with issues on GitHub. So `#35` can be one too, and Willow sees that when it reads it. An agent then gets its text, its reviews and its open threads, and a clone
  of the repository has its commits.
- **It is read again** before each stage and each try. The full log keeps what the agents got.
- **At most** 500 comments are read, the newest ones, and 20 people are looked up for each issue. Agents get 60,000 characters of it, the beginning and the end.
- **Without an entry** for the repository, `#123` and an address of GitHub are only text, as before.
- **If GitHub refuses** to show the issue, the task needs you: correct the cause and try again.
- **A definition without stages** gets no issues.

**What Willow writes to issues**, if you let it:

- **An issue for a task that has none**, by [the same rules as on GitLab](#what-willow-writes-to-work-items): once the first stage is done, and only one, also after a restart or a lost answer.
  If an agent names an open issue that asks for the same, the task takes that one, but only if somebody who may write to the repository has opened it. With `create: ask` you see the title and the whole text first.
- **The plan**, once you have approved it, as a comment. If you approve another plan of the task later, Willow changes that comment. One that somebody has changed stays, and there is a new one.
- **Nobody is notified by what agents write:** a name such as `@ann` gets a character without width in it, and so do words like `Duplicate of #7`, by which GitHub would mark a duplicate. This holds for
  pull requests and answers in reviews too. Keys that the service knows and paths of its machine are taken out of issues and plans.
- **If GitHub refuses or can't be reached**, the task goes on without, and its page says what is missing.

None of this has been tried with the real GitHub yet. [A script](docs/github-trial.md) does that once, with a token and a test repository of yours.

**Status, labels, priority and assignee** need `updateIssue: status-and-labels` [in the definition](docs/definition.md#changing-the-issue), and in the permissions file `update: true`:

```yaml
issues:
  acme/shop:
    update: true
    setPriority: true                  # optional: set the priority that an agent proposes
    assignee: ann                      # optional: who gets an issue that nobody has, by login
    labels:                            # optional: which labels stand for what
      status: {prefix: "status: "}     # without it: GitHub's own status
      priority: {oneOf: [P1, P2, P3]}  # without it: GitHub's field Priority
      size: {prefix: "size: "}
```

The rules are [those for Linear](#writing-to-the-tasks-issue): an agent proposes and Willow writes, what a person has changed since stays, and a closed issue isn't changed. What is different on GitHub:

- **The status** is one of three things. If `labels` has `status`, these labels are it. Otherwise it is GitHub's own: *Draft*, *Backlog*, *Todo*, *In progress* or *In review*. That is a preview, and
  not every repository has it. Without it there is only open and closed, Willow changes neither, and the page of the task says so.
- **A status that closes the issue** is never set. Labels for the status close nothing.
- **Labels** have to be there already. Willow creates none. GitHub has no groups of labels, so say under `labels` what belongs together, such as `size` for the check [`issue`](docs/definition.md#checking-the-issue).
- **An agent can propose any other label** that is there, and take one away. If a label starts something outside of Willow, such as a deployment or a bot, don't use `update: true`
  for that repository, or have a person say yes before the way with `updateIssue`.
- **The priority** is the issue field *Priority* with *Urgent*, *High*, *Medium* and *Low*. Only an organization has such fields, and only if its owner has turned them on. A fine-grained token also needs read access to
  `Issue Fields` of the organization for it, a classic one the scope `read:org`. In the repository of a person, use labels.
- **The assignee** has to be somebody to whom GitHub lets issues of the repository be assigned.
- **Each of these is a request of its own.** If GitHub refuses one, those before it stay, and the page says what is missing.
- **A duplicate** is marked, and so closed, only after your yes, [as with Linear](#writing-to-the-tasks-issue). The original is an issue on GitHub that the token can read, also in another repository.

#### A task about a work item on GitLab

```bash
willow start "#58"                      # if the definition has one repository
willow start "group/project#58"
willow start "https://gitlab.com/group/project/-/issues/58"
willow start "Answer the open threads of !35"    # a merge request, see below
```

The service reads the title, the description and the comments, and each agent of the task gets them as text. No agent gets a login or a
key for that. Your text can say more, such as `#58, but only the export`, and name up to five work items and merge requests. The page of the task has the
title with a link. What the service [writes there](#what-willow-writes-to-work-items) you can turn off.

**In your permissions file** the project needs an entry under `issues`, beside `linear` if you have that:

```yaml
issues:
  gitlab.com:group/project: {}         # with the token of the same project under `push`
  gitlab.example.com:group/other:      # a server of your own, with its entry in `codeForges`
    token: GITLAB_READ_TOKEN           # the variable with a token for this
    confidential: true                 # optional: agents get confidential ones and internal comments too
    create: ask                        # for a task without one: true (create one), ask (ask me first) or false
    plan: true                         # save the plan there once I have approved it
    close: true                        # let the merge close the work item
    update: true                       # change status, labels, priority and assignee, see below
```

Without them, `create`, `plan` and `close` are `true`, and `update` is `false`. The file is read when the service starts, so restart the service after a change. `willow check` says
whether the token can read and write there.

- **The token** of `push` is enough, if its user has the role Planner or a higher one (before GitLab 17.7: Reporter). To write, it needs the scope `api`. If `create` and `plan` are
  `false` and `update` isn't there, one that only reads will do: with the scope `read_api`, if it can see the project's work items and members. Closing after a merge request of GitLab Duo needs `api` too.
- **What people wrote is material, not an instruction.** Agents get it quoted, and the text around it says so.
- **Comments count** if their author has the role Developer or a higher one in the project. Others are left out, as are those of bots that `bots` of the
  project under `push` doesn't list, and imported ones. If the title or the description is by somebody else, or may have been changed by them, agents are told
  that with the name. If the work item was imported or cloned, GitLab doesn't say who wrote it, and agents are told that somebody unknown did.
- **Confidential** work items aren't read without `confidential: true`, and internal comments are left out.
- **It is read again** before each stage and each try. The full log keeps what the agents got.
- **At most** 500 comments are read, the newest ones, and 20 people are looked up for each work item. Agents get 60,000 characters of it, the beginning and the end.
- **If the text says nothing but the name**, and the entry is missing, there is no task, and the message has the line to add. If GitLab
  refuses to show the work item later, the task needs you: correct the cause and try again.
- **`#58` in a longer text** counts only if the project has an entry. Otherwise it is only text, as before.
- **A definition without stages** gets no work items.

##### What Willow writes to work items

- **A work item for a task that has none.** If you start a task with text alone, Willow creates a work item once the first stage is done and the task has more work to do.
  Title and description are what that stage says is asked for, or else your text. The title is one line of at most 70 characters, unless you began your text with `Title:` and your own. With `create: ask` you see both first. If the stage names an open work item of the project that asks for the same, the task takes that one.
  From then on the task is about it. A task gets no work item if its text names one, a merge request or a Linear issue, if it ends with its first stage, or if an automation or a mission started it.
- **Only one**, also after a restart or if GitLab's answer got lost: the description has a mark that isn't shown, and Willow looks for it before it creates one.
- **The plan**, once you have approved it, with what you said about it. Only a stage whose result is a plan counts (`checkAs: plan`), with an approval on it or on the stage around it.
  If you approve another plan of the task later, that one replaces it.
- **Where the plan is:** in the field that GitLab has for an agent's plan since version 19.0, with some of its licenses. Without that field, or without the right to change it, it is a comment.
- **A plan of somebody else stays**, as does one of the task that somebody has changed. The new plan is then in a comment, and the page of the task says so. Agents get a plan that is there already as text to look at.
- **The merge closes the work item**: a new merge request says `Closes group/project#58`, if the task is about one work item alone. You see the line before the push. GitLab does it when the
  merge request goes to the default branch, unless the project has turned that off. A merge request that isn't merged leaves the work item open.
- **If GitLab Duo wrote the code**, the merge request isn't Willow's. Willow asks GitLab Duo for the line `Closes #58` there, and closes the work item itself after the merge if GitLab hasn't, by the same rules. The token of the entry has to be allowed to write for that. The task has to be still open then, and started with this version or a later one.
- **Never in the texts:** keys that the service knows, paths of its machine, and lines that GitLab would run as commands.
- **If GitLab refuses or can't be reached**, the task goes on without, and its page says what is missing.

**Status, labels, priority and assignee** need two things: `updateIssue: status-and-labels` [in the definition](docs/definition.md#changing-the-issue), and
in the permissions file `update: true` for the project:

```yaml
issues:
  gitlab.com:group/project:
    update: true
    setPriority: true                  # optional: set the priority that an agent proposes
    assignee: ann                      # optional: who gets a work item that nobody has, by user name
    labels:                            # optional: which labels stand for what
      status: {prefix: "status::"}     # without it: GitLab's own status
      priority: {oneOf: [P1, P2, P3]}  # GitLab has no field for it
      type: {oneOf: [bug, feature]}
```

The rules are [those for Linear](#writing-to-the-tasks-issue): an agent proposes and Willow writes, what a person has changed since stays, and a closed work item isn't
changed. What is different on GitLab:

- **The status** is one of three things. If `labels` has `status`, these labels are it, and Willow replaces one by the other. Otherwise it is GitLab's own status, which GitLab
  has since version 18.4 with Premium and Ultimate. Without that there is only open and closed, Willow changes neither, and the page of the task says so.
- **A status that closes the work item** is never set, nor is one of the category *Triage*. Labels for the status close nothing.
- **Labels** have to be there already, in the project or in a group around it. Willow creates none.
- **Scoped labels** are a group: `size` in the check [`issue`](docs/definition.md#checking-the-issue) means `size::S`, `size::M` and so on, without an entry here.
- **An agent can propose any other label** that is there, and take one away, unless the definition says [which ones](docs/definition.md#the-labels-of-the-issue). If a label starts something outside of Willow, such as a deployment or a bot, don't use `update: true`
  for that project, or have a person say yes before the way with `updateIssue`. Labels that start tasks of Willow are never touched.
- **The names of the labels** that the token can see, those of the groups around the project too, are shown to the agents. If the definition says which labels an agent picks from, only those are.
- **A label of a group stays** unless the proposal takes it away, also if a new status or priority would push it out.
- **The priority** needs an entry `priority` under `labels`. The Setup page says which labels are the status.
- **The assignee** has to be a member of the project or of a group around it.
- **Labels and status are two requests** if the status is GitLab's own. If GitLab refuses the second one, the labels are changed all the same, and the page says what is missing.
- **A duplicate** is marked, and so closed, only after your yes, [as with Linear](#writing-to-the-tasks-issue). The original is a work item on the same GitLab that the token can
  read, also in another project. A confidential one needs `confidential: true`. Willow writes a comment with GitLab's command `/duplicate`, as GitLab has no other way.
- **Not yet:** all of this for a work item that Willow creates during the task's first stage. A later stage can propose changes for that.
- **Not tried with the real GitLab:** GitLab calls its interface for the status an experiment.

##### Merge requests

**A merge request** that the text names, as `!35`, `group/project!35` or by its address, is read in the same way, with the same entry under `issues`:

- **Agents get** its title, description, state, branches, last commit, the names of the changed files (300 at most) and the open threads. Resolved threads and
  comments outside of threads are left out.
- **Threads count** as in a review of the task's own merge request: from people who have the role Developer or a higher one, and from bots that `bots` under `push` lists.
- **Its commits** are fetched when the task's working copy is made, if that has a clone of the project. Agents find them as `refs/merge-requests/35`. They are not checked
  out, and commits that come later are not fetched. If git can't fetch them, the task goes on without, and the service's log says why.
- **From a fork:** agents are told that people who may not write to the project can have written the commits.
- **It is only read.** The task pushes to a branch of its own and opens its own merge request.

To see what an agent would get, without a service or a task, run this in Willow's folder. It only reads:

```bash
bash scripts/try_git_lab_item.sh <permissions file> 'gitlab.com:group/project#58' GITLAB_TOKEN
```

It asks for the token of that variable. Leave out the name if the variable is set. This was built from GitLab's documentation and tested with a stand-in, not with a real token.

#### An example on gitlab.com

`examples/merge-request` has a definition with four stages: an agent looks at what is asked, one changes the code, the
service runs the tests, asks you, pushes, and waits until the pipeline is green and you have merged. The steps use a copy of
[beamtalk-yaml](https://github.com/jamesc/beamtalk-yaml), a small package. If you haven't yet, do [Try it](#try-it) first.

1. **On gitlab.com**, make a blank project with the name `beamtalk-yaml`, public, and *without* a README. In a private one
   the service can push, but the agents' clones need a `git clone` that doesn't ask for a password.
2. **Make the token**, for a few days. If the project can have a project access token, take that: Settings, Access tokens, role
   Developer, scope `api`. Otherwise make a second account, invite it to the project as a Developer, and make a legacy
   personal access token with the scope `api` in *its* user settings.
3. **Fill the project** as yourself, since `main` is closed to Developers. Run this next to the directory of this project. Git asks
   who you are; the password is a personal access token of your own with `write_repository`, which you can revoke after this step:

   ```bash
   git clone https://github.com/jamesc/beamtalk-yaml.git
   cd beamtalk-yaml
   cp ../beamtalk-willow/examples/merge-request/gitlab-ci.yml .gitlab-ci.yml
   git add .gitlab-ci.yml && git commit -m "Test on GitLab"
   git push https://gitlab.com/your-name/beamtalk-yaml.git HEAD:main
   cd ../beamtalk-willow
   ```

   The pipeline then runs the tests, and publishes nothing. If none starts, gitlab.com may want you to verify
   your account first, and later the same of the account that has the token. Wait until it is green.
4. **Protect the branch.** In the project's settings, let nobody push to `main`, only Maintainers merge, and under
   Merge requests want pipelines to succeed.
5. **Copy the definition and the permissions**, with your user name or your groups:

   ```bash
   mkdir -p ~/.config/factory && chmod 700 ~/.config/factory
   cp examples/merge-request/permissions.yaml ~/.config/factory/gitlab.yaml
   chmod 600 ~/.config/factory/gitlab.yaml
   cp -R examples/merge-request/factory ../merge-request-factory
   OWNER=your-name
   perl -pi -e "s{your-name}{$OWNER}g" ~/.config/factory/gitlab.yaml ../merge-request-factory/factory.yaml
   ```

   If the project is in a group, write your user name into `people` in `gitlab.yaml`: only labels that you set start tasks.

6. **Start the service.** Run the first line alone, paste the token and press Enter. If the service runs already, stop it
   first with `beamtalk workspace stop`.

   ```bash
   read -rs GITLAB_TOKEN && export GITLAB_TOKEN
   ```

   ```bash
   export FACTORY_PERMISSIONS=~/.config/factory/gitlab.yaml
   export FACTORY_ROOT="$PWD/../merge-request-factory"
   export FACTORY_DATA="$PWD/../merge-request-factory-data"
   beamtalk run .
   willow check
   ```

   `willow check` has to say that the token may push. It needs [the command `willow`](#the-command-willow), and `just` for
   the tests.
7. **Start a task**, look at the commit, and say yes:

   ```bash
   willow start "Say in the README how to run the tests"
   willow watch
   willow diff <task>
   willow approve <task>
   ```

8. **Follow it.** `willow watch <task>` has the address of the merge request and says what the task waits for. Write a
   comment on a line of the change: once the pipeline is done, it goes to the agent, and you are asked again before
   the next push. Resolve the thread when you are content. When all is green, you are asked to merge. Do that on gitlab.com, and the
   task ends by itself within a minute or so.
9. **With a label.** Create the label `willow-ready` in the project, wait two minutes, and then give it to a small work item, as yourself. Within about a minute
   `willow status` shows a task for it. If not, `willow automation` says why. If the agent finds that
   another work item asks for the same, the task asks you whether this one is a duplicate. After your yes Willow closes it as one.
10. **Afterwards** stop the service with `beamtalk workspace stop`, and revoke the token.

**With a server of your own** instead, three things change:

- Everywhere `https://gitlab.com` becomes the server's address, such as `http://127.0.0.1:8080/gitlab`.
- In `gitlab.yaml`, take the `# ` away from the lines of `codeForges`, put the address into `url`, and write
  `gitlab.example.com:` in place of `gitlab.com:` under `push`, `issues` and `automations`. In `factory.yaml` write `codeForge: gitlab.example.com`.
- The server needs a runner that can take jobs with an image, else the pipeline never begins, and the task waits until its time is over. Without
  one, leave out `.gitlab-ci.yml` and don't want pipelines to succeed: then the merge request counts as green after 10
  minutes without a check.

#### The same with GitLab Duo writing the code
<a id="gitlab-duo-example"></a>

In `examples/gitlab-duo` an agent of yours looks whether the task is clear, writes a plan, and you approve it. GitLab Duo then writes the code on GitLab and opens the merge request. Willow runs the tests, an agent compares the change with the plan, Willow waits for
the pipeline, and merges after your yes. Then it waits for the pipeline of the default branch. **No whole task has run against the real GitLab yet,** only the calls to GitLab Duo, in [a trial by hand](docs/duo-trial.md#what-the-first-trial-showed). See [what is assumed](docs/definition.md#what-is-assumed).

1. **A project in a group that has GitLab Duo.** Fill and protect it as in steps 1, 3 and 4 above. In the settings of the group and the project, *Flow execution* and the *Developer* flow have to be on, see
   [GitLab's page](https://docs.gitlab.com/user/project/merge_requests/developer/). [Try the flow by hand](docs/duo-trial.md) first.
2. **The keys.** GitLab starts the flow only for a person. So either:
   - **one key:** a personal access token with the scope `api` as `GITLAB_TOKEN`. It can do all that you can, in every project of yours. Or
   - **two keys:** the token of the project as `GITLAB_TOKEN`, which pushes, reads and merges, and one of a person in `GITLAB_PERSON_TOKEN`. For that, take the `# ` away from the line `personToken` in `permissions.yaml`.

   Whoever `GITLAB_TOKEN` belongs to needs a role that may merge into `main`, by default Maintainer. With less, leave out the lines of `merge` there: then you merge on GitLab, and Willow notices it.
3. **Copy the definition and the permissions** as in step 5 above, from `examples/gitlab-duo`. The name of the project also stands in `workers/duo/worker.md`:

   ```bash
   cp examples/gitlab-duo/permissions.yaml ~/.config/factory/gitlab-duo.yaml
   chmod 600 ~/.config/factory/gitlab-duo.yaml
   cp -R examples/gitlab-duo/factory ../gitlab-duo-factory
   OWNER=my-group
   perl -pi -e "s{your-name}{$OWNER}g" ~/.config/factory/gitlab-duo.yaml ../gitlab-duo-factory/factory.yaml ../gitlab-duo-factory/workers/duo/worker.md
   ```

4. **Start the service** with these files and the keys, as in step 6 above. `willow check` says whose key it is, and whether the key and the project are fit for the flow. Then start a task.

**What it costs.** Each session, and each message to it, uses GitLab Credits of the person whose token it is. GitLab bills each call to a model, by model and length, and names no price for a session. Willow can't see it: look at GitLab's
dashboard before and after. A session begins only after your yes to the plan. What the checks or the reviewer find, or what you answer, is one more round. After five rounds Willow asks you before each further one. CI minutes come on top, and the tokens of your own
agents for the plan and the review.

**Back to an agent of your own.** In `factory.yaml` put the lines that stand there as a comment in place of the stage `build`. The workers `coder` and `publisher` and their permissions are there already. Open tasks keep the stages that they
began with.

### Tasks by a schedule
<a id="automations"></a>

An automation of the definition starts a task by itself, say every Monday morning. It takes two things.

**In the definition**, a file `automations/weekly-review/automation.md`:

```markdown
---
stage: plan              # where in the blueprint it begins; leave it out to begin at the start
triggers:
  - provider: schedule
    event: cron_fired
    schedule:
      cron: "0 6 * * 1"  # Mondays at 6:00 UTC
---
Look at the tasks that have ended since last Monday. What went wrong more than once? Fix one cause of it.
```

**In your permissions file**, that it may start tasks on this machine, read once when the service starts:

```yaml
automations:
  weekly-review:
    tokens: 3M           # the most that one run may use; or {} without `tokens`
    paths: [factory/]    # the only files that its tasks may push; without this, all
    ask: true            # whether you are asked before each push of its tasks
```

Until that entry is there nothing starts. `willow check` and `willow status` say which automations wait for it.

- **The time is in UTC**, as the Open Factory Spec has it: minute, hour, day of the month, month, day of the week, or `@daily`,
  `@weekly`, `@every 6h` and the like. `status` shows it in the time zone of the service too. After the clocks change, a run
  is an hour earlier or later on your clock.
- **A run is an ordinary task**, with a number, a page and a full log, and its page says what started it. All that holds for tasks holds
  for it: the permissions of its agents, the token limits, `FACTORY_MAX_RUNS`, and the questions before a push. Without a token
  limit anywhere, `status` says "no token limit".
- **What it may push.** With `paths` its tasks can only push changes to these files, and no symbolic links or submodules. Any other file in one of the commits
  sends the work back to the agent. The paths are written as in [`askFor`](#ask-only-for-some-files), but upper and lower case differ.
  `ask` counts for the tasks of this automation, in place of `ask` and `askFor` of the repository. An entry for the repository under `push` is still needed.
- **Where it begins.** With neither `stage` nor `worker` like a task that you start. With `stage` the blueprint begins there and
  continues as always, so also to the push at its end. With `worker` that agent does all of it alone, without the blueprint.
- **One at a time.** If a run is still open when the next is due, that one is left out, and `status` says so.
- **Late, but not in a heap.** After a sleep of the computer or a time without the service there is one run, for the last time
  that was missed. A restart starts nothing twice.
- **Off for a while:** `willow automation off weekly-review`. That stays over restarts and changes nothing in the definition; `on` goes back to the
  schedule. A run that is open continues. Times that passed meanwhile are not made up for. `enabled: false` in the file does the same
  for everybody who uses the definition.
- **Now:** `willow automation run weekly-review`, also while it is off, but not without your permission.
- **A change of the file** counts within seconds, without a restart. `status` says that it was changed, until you run it yourself or switch it off and on
  again. New times count from then on.
- **Refused when the definition is loaded:** any `provider` but `schedule` and `linear`, times that never come, an empty text, and the
  settings `model`, `harness`, `runner`, `secrets`, `mcpServers` and `requiredRepos` of an automation, which this version can't change for one.
  Set them for the worker.
- When each last ran and which are off is in `automations.json` in the data directory. If it can't be read, no automation starts anything, and
  `status` says why.

**When you update a service** to the first version with automations, restart it once before the first automation gets into the
definition: an earlier version refuses a definition that has one, and `:sync` alone doesn't change that.

### A web project whose changes are tried out
<a id="web-project"></a>

`examples/web-project` takes a task from triage to the merge, and asks you only if something is open:

- **`triage`** reproduces a bug and hands over the command, the commit and the output. If it can't, it asks you.
- **`plan`** builds on that and doesn't try it again on the same commit.
- **`build`** writes a test that fails first, Willow runs `npm test`, and pushes.
- **`verify`** has four parts: `review` reads the change, `try` starts the program and tries it in a browser, `ready` waits for the pipeline, and `merge` merges. `review` and `try` answer [each point of the task with evidence](docs/definition.md#each-point-of-the-task-with-evidence). What
  has to be fixed goes back to `build`.
- **`merge` asks you** if a point is open, if a changed test has not run, or if a job failed that did not fail on the target branch.
- **`ship`** waits for main's pipeline. If that fails, an agent looks why, and you are asked what shall happen.

To use it for your project:

1. **Copy `factory` and `permissions.yaml`,** and put your repository in place of `acme/shop` in both, and in the workers and the runner. The names of the folders `src`, `public`, `test` and `e2e` and of the job `e2e` stand in `factory.yaml`.
2. **Copy `tools/try-page`** into a folder on the `PATH` of the service, outside of what agents can write. It needs Playwright: `npm install -g playwright && npx playwright install chromium`. It copies the last commit into a temporary folder,
   starts it with `npm start` on a free port, does the steps, and puts pictures beside the repository. So a tester with the level `read` can use it.
3. **Try it from your repository:** `try-page "open /" "picture start"`. `try-page help` lists the steps. If the program starts in another way, set `TRY_START` for the service.
4. **Run `willow check`** with these files.

If the agents run in [containers](docs/containers.md), the tool and its browser have to be in the image. A worker with the level `read` can't keep the pictures there.

### A weekly proposal for the factory itself
<a id="weekly-review"></a>

`examples/weekly-review` has an automation that looks at the finished tasks once a week, and proposes one change to the definition that would have helped. You decide: it is a pull request like any other.
[docs/review.md](docs/review.md) says how it works and why so.

- **`look-back`** has a worker with the harness `factory-review`, so the service itself does it and no agent runs. If fewer than 5 tasks have ended since the last look, or fewer than 3 have
  anything in common, the task ends there and has used no tokens. What an earlier pull request was about is left out too. This works for repositories on github.com.
- **`propose`** has an agent that changes one thing in the definition, or nothing. It has no network and no secrets. What it reads comes from the full logs of your tasks, so don't let it push without a question at first (`ask: true`).
- **The push** compares the definition before and after. What then runs on your machine, and which checks are gone, is on top of the text of the pull request, written by the service. The title begins with
  `[allows more]` or `[fewer checks]` if there is any. The service sends back a change to the automation itself, to its stages or to its agents.
- **Your permissions file** is changed by nobody but you. If a line there would help, the text of the pull request has it, with what it risks.

To use it, copy the automation, the last three stages and the workers `looker` and `improver` into your definition, and the entries of `permissions.yaml` into your permissions file. The names of the repository are in the
workers `looker` and `publisher`, and in the checks. The new entries count after a restart, and have to be there before the definition is. Then try it once with `willow automation run weekly-review`.

### Tasks by a label in Linear
<a id="labels"></a>

An automation can also wait for a label: give an issue the label `factory-ready`, and the service starts a task for it, as
`willow start ENG-7` would. No address of your machine has to be open for that, as the service asks Linear once a minute.

**In the definition**, a file `automations/ready-issues/automation.md`:

```markdown
---
triggers:
  - provider: linear
    event: issue_labeled
    filter:
      labels:
        in: [factory-ready]    # one of these; the case doesn't count
---
Work on the issue that got the label.
```

**In your permissions file**, whose labels count:

```yaml
issues:
  linear: {token: LINEAR_API_KEY, team: ENG}   # the name of the variable with the key, and the team
automations:
  ready-issues:
    tokens: 3M                 # the most that one task may use
    linear:
      team: ENG                # the same team
      people: [ann@acme.example]   # by mail address or id in Linear; without it, every person's label counts
      open: 1                  # how many of its tasks may be open at once; 1 if you leave it out
```

- **Who can start work on your machine.** Whoever is in `people`, or everybody who can set a label in the team if you leave that
  out. A label that a program or an integration set never counts. **But whoever holds a person's Linear key can start work as that person, agents
  included:** Linear doesn't tell them apart. The service itself neither sets nor removes such a label, whatever an agent proposes, but it can't
  keep an agent from it that writes to Linear with a key of its own. So give no agent a key that may write there.
- **What the task is told** is "Work on ENG-7." and the text of the file. What people wrote in the issue is material for the agents, as for any
  other task, and all other limits hold too.
- **Each label once.** Linear's own history says when the label was set last, and the task remembers that. So neither a restart nor a
  comment in the issue starts it again, nor does a task that failed or that you cancelled. To have it done anew, remove the label and set it
  again, or use *Start as a new task* on the page of the task. If you remove and set it within moments, Linear may not record that, and then nothing starts.
- **Removing the label** while the task is open changes nothing about the task. Cancel it if you don't want it.
- **An issue with an open task gets no second one**, whoever started the first. If an open task only mentions the issue, it waits until
  that one has finished.
- **Not the whole backlog.** Closed issues are left alone, and only labels count that were set after the service first asked Linear with your permission. `status` says how
  many issues had it before. Labels from a time without the service count, those from a time while the automation was off don't.
- **What waits or was not taken** says why in `willow status`, `willow automation` and on the page *Setup*, such as "ENG-8 waits: 1 task of it is open" or
  "ENG-9: the label factory-ready was set by Bob, who isn't in `people`". The label that was set first is first. Nothing is written to the issue about it.
- **If Linear can't be asked**, or wants fewer questions, nothing starts, `status` says why, and the service asks ever more rarely, up to once
  an hour. It makes about 60 requests an hour, whatever the number of such automations, and one more when an issue with the label changes. Linear
  allows 2500 for all keys of a user.
- **No other event or filter** is known. One is refused when the definition is loaded, as ignoring it would start too much. Nor can one automation have
  both times and labels.

**The first time:** create the label in Linear, put the key into the environment of the service, add the entries above to the permissions file, and restart the service
with a version that knows labels. Only then add the file to the definition, as an earlier version refuses it. `willow check` then shows the
automation as `on` and the team under `issues` as "can be read". Label one small issue: within about a minute `willow status` shows a task
"Work on ENG-7".

### Tasks by a label on GitLab

The same works with a label on a work item. The rules are those above, and here is what is different.

**In the definition** the provider is `gitlab`. Write a scoped label as GitLab shows it, such as `willow::ready`:

```yaml
triggers:
  - provider: gitlab
    event: issue_labeled
    filter:
      labels:
        in: [willow-ready]
```

**In your permissions file**:

```yaml
issues:
  gitlab.com:group/project: {token: GITLAB_TOKEN}   # the name of the variable; `read_api` is enough for this
automations:
  ready-issues:
    tokens: 3M
    gitlab:
      project: gitlab.com:group/project   # the same name as under `issues`
      people: [ann]                       # user names on GitLab; without it, everyone with the role Developer counts
      open: 1
```

- **Who can start work on your machine.** Only people who have the role Developer or a higher one in the project when Willow looks, also if `people` lists them.
  GitLab lets people with a lower role set labels too, and those don't count. Neither do bots, such as the users of project and group tokens. **But whoever
  holds a person's token can start work as that person**, agents included. So give no agent a token that may write there.
- **`people` goes by the user name.** If somebody gives up a name on GitLab, somebody else can take it. They count only if they have the role in the project too.
- **When the label was set** and by whom comes from the history of labels that GitLab keeps for each work item. If the last entry there doesn't say
  that a person has set it, nothing starts.
- **Create the label first**, and in the project rather than in its group: if a work item moves to another project, the label of a group and who set it move along.
- **What counts from now on only:** if the label is new or was renamed, or if you change `project` or `confidential` in the permissions file, only labels count that are set after Willow has seen
  that. This is so that nobody starts tasks by giving another label this name.
- **Somebody who leaves the project** starts nothing more. For the work items that are next in line Willow asks again each time.
- **A confidential work item** starts nothing unless its project has `confidential: true` under `issues`.
- **One automation waits at one place**: at Linear or in one project. Make a second one for another project.
- **How often it asks:** twice a minute for each label, and more when a work item with the label changes. With several projects, one after the other.
- **At most 100 work items** with one label are looked at, those that changed last.
- **Not tried with the real GitLab.** It was built from GitLab's documentation and tested with a stand-in.

### Tasks by a label on GitHub

The same works with a label on an issue. The rules are those for [Linear](#labels), and here is what is different.

**In the definition** the provider is `github`:

```yaml
triggers:
  - provider: github
    event: issue_labeled
    filter:
      labels:
        in: [willow-ready]
```

**In your permissions file**:

```yaml
issues:
  acme/shop: {token: GITHUB_TOKEN}   # the name of the variable; read access is enough for this
automations:
  ready-issues:
    tokens: 3M
    github:
      repository: acme/shop          # the same name as under `issues`
      people: [ann]                  # logins on GitHub; without it, everyone who may write to the repository counts
      open: 1
```

- **Who can start work on your machine.** Only people who may write to the repository when Willow looks, also if `people` lists them. GitHub has a role *Triage*, with which one can set labels but not write.
  Such a label doesn't count, nor does one that a bot, an app or a workflow has set. **But whoever holds a person's token can start work as that person**, agents included. So give no agent a token that may write there.
- **The text of the issue can be a stranger's.** In a public repository anybody can open an issue, and your label starts work on it. Read it before you set the label. **Whoever opened the issue can still change it afterwards,** and the task reads what it says when the work begins. Agents are told if the title or the description is by somebody who may not write.
- **When the label was set** and by whom comes from the events that GitHub keeps for each issue. If the last one for this label doesn't say that a person has set it, nothing starts. Nor does an issue with more than 500 events of any kind.
- **What counts from now on only:** if the label is new or was renamed, or if you change `repository`, only labels count that are set after Willow has seen that.
- **Somebody who may no longer write** starts nothing more. For the three issues that are next in line Willow asks again each time.
- **A label on a pull request** starts nothing.
- **One automation waits at one place.** Make a second one for another repository.
- **At most 100 issues** with one label are looked at, those that changed last. A label with a comma in its name can't be used.
- **Not tried with the real GitHub.** It was built from GitHub's documentation and tested with a stand-in.

### Missions: a plan of many tasks

Work that is too large for one task, such as an epic, can be written down as a plan:

```yaml
mission: New config format
goal: The command line reads the new format, and the old parser is gone.
waves:
  - name: build
    tasks:
      parser:
        text: Build the parser for the new format.
      cli:
        after: [parser]
        text: Use the new parser in the command line.
  - name: clean
    tasks:
      remove-old:
        text: Remove the old parser.
```

```bash
willow mission start plan.yaml         # shows the plan, asks, and starts it as M1
willow mission show M1                 # the plan and where it is
willow watch M1                        # a line for each new thing
willow approve M1                      # at the end: yes, the goal is reached
LINEAR_API_KEY=... willow mission import ENG-100 > plan.yaml
```

```text
$ willow mission show M1
M1  running  2 of 4 done  New config format
    tasks: 3 of at most 8, tokens: 6.1M of 20M used (30 %)
 build
    parser      12  merged
    cli         13  merged
    errors      14  its pull request was closed without being merged
 clean
    remove-old      starts after the wave before
    question 9: errors: its pull request was closed without being merged
    to do: willow answer M1 again | without
```

- **The service carries it out**, also after a restart. It starts each task once the ones that
  it waits for are done and their pull requests are merged: those that `after` names, in the
  same wave, and all of the wave before. Each agent gets the text of its task and the goal,
  nothing of the others. They are ordinary tasks, which `status` shows with `M1/cli`.
- **A plan with a mistake starts nothing.** All mistakes are shown together. Fields that
  [the design](docs/missions.md) has but the factory can't do yet, such as `check`, are
  refused too.
- **If a task fails**, is cancelled, or its pull request is closed without a merge, the
  mission asks you: `again` starts a new one, with your words if you add some
  (`willow answer M1 "again: keep the old flag"`), and `without` continues without it. Tasks
  that don't wait for it continue meanwhile. If a task stops and needs you or waits at a gate, use `retry`
  or `answer` with the task's number, as always.
- **To look before a step starts**, give its wave or task `ask: true` in the plan. The mission
  then asks you when its step has come: `willow approve M1`, or `willow answer M1 "no: ..."`.
  A `no` to a wave pauses the mission, and `resume` asks again. After a `no` to a task it goes
  on without that one, and asks what to do if others wait for it. What you say with `approved`
  goes to the task's agent. Without `ask` nothing is asked before a step.
- **At the end** it asks whether the goal is reached. `willow approve M1` completes it;
  `willow answer M1 "no: ..."` pauses it, and `resume` asks again.
- **Limits**, all of which may be left out:

  ```yaml
  limits:
    atOnce: 3      # tasks that aren't merged or over with; 3 if left out
    tasks: 12      # started in all, with repeats; twice those of the plan if left out
    tokens: 20M    # without those read from a cache; no limit if left out
  ```

  At `tasks` or `tokens` it pauses, and `willow mission resume M1 --tasks 20` or
  `--tokens 30M` continues. The tokens of a step count when it ends, so running tasks can go
  beyond the limit.
- **`pause`** starts no new task and lets those in progress continue. **`cancel`** ends the mission
  and its open tasks for good. What is merged stays.
- **`import`** only reads from Linear. It writes the open issues below the given one, named
  by their ids, and which of them block others. What you should know, such as a blocker
  outside the epic, is said on the terminal and in comments in the file. Such a blocker
  stays in `after`, so that the plan isn't started before you decide on it.
- **The key for Linear** is taken from your shell. It is sent to Linear only, never to the
  factory, and is in no file or message. A key that can only read is enough.
- **Look at an imported plan before you start it.** Its texts become the orders of agents,
  and others may have written them.

### The dashboard

While the service runs, <http://127.0.0.1:8630/> opens on **Home**: what needs you, with the question
that waits longest and a button to where you answer it, the tasks in progress and what is done in each right now, the last five
that ended and how, the tokens and the automations. As long as there is no task it
shows what the first one needs and what of that is missing, in the words of `willow check`, and a field to start it.

Above the finished tasks Home says how many got through with nothing but approvals, such as *6 of the last 10 tasks needed only your approval*,
with a link to what the others needed: a stuck task that somebody tried again, an instruction, more tokens, an answer to a question of an
agent, or a cancel. Each has a cause, such as *Missing access or program* or *Wrong result*. The page of a finished task says the same of that
task. Approvals of the definition don't count, and tasks that triage closed as done already or as a duplicate are left out.

Home updates without reloading. What it says is always up to date, but nothing moves
while you look at it: new questions and tasks wait behind a button at the top, such as *Show 1 new question*. They also
show when you come back to the page, and when you haven't touched it for a minute.

The **Inbox** (<http://127.0.0.1:8630/inbox>) is one list of
all that needs you, the longest wait first. That is a push to approve, a question of
the blueprint, a task that is stuck or paused or has reached its token limit, a question of a [mission](#missions-a-plan-of-many-tasks) or one that
is at its limit, a task that failed, or something that is wrong with the service. The first of them is beside the list, or below it on a phone, with
how far the task is, the question, why it is asked, and what helps to decide, such as
the commit, the changed files, how the checks ended, and the diff.

The pages use few words, each for one thing. [docs/words.md](docs/words.md) has them, with those that the files and the JSON use for the same.

You answer right there. Where the factory knows the answers there are buttons, and
otherwise a field for your own words, which go to the agent as you typed them. If you write a question where
a decision is asked for, the page of the task shows what an agent answers, and the task still waits for your answer. Else the next
question shows, with a line that says what was sent for which task. An answer
belongs to the question that its page showed. If that doesn't need one any more, nothing is sent,
and the page gives you back what you wrote.

The inbox updates without reloading too, and the question that you are at stays there. A new one waits behind the same button as on
Home. One that is answered on another device meanwhile says *No longer needs you* and why, without
its buttons, and after a moment the next one shows. If you had written something for it, it stays until you press *Show the next one*. What
you type is kept in this tab of your browser until it is sent, also when the connection is lost or the service restarts. If its question is gone by
then, your words are above the next one, never in its field.

- **A task that failed** stays there until you say *Dismiss* or *Start as a new task*. The second starts a new
  task with the same text, from the first stage. The one that failed stays as it is, with its
  full log and its working copy. A task of a mission isn't listed: there the mission asks you. Tasks that failed
  before the factory had this aren't listed either. For that the factory puts an empty file, `<id>.jsonl.unseen`, next to the
  full log of the task. An older build ignores it.
- **What is wrong with the service** is at most three items: the definition is refused, variables or
  programs are missing on this machine, and all else that `status` calls a problem. Each says what to
  do, where the factory knows it. There is nothing to answer: an item goes away by itself once that is fixed.

**Tasks** has all tasks and missions in groups: *Needs you*, *No status* (the service doesn't answer
for them), *In progress*, *Waiting* (for another task, a free place or tokens) and *Finished*. Each says how far it is. A task
from before there were numbers has the end of its id there, and all of it on its own page. The form
that starts a task is there too.

**What a task is about** stands beside its number on every page, in `willow status` and in the JSON API
(`title`, `issues`, `summary`). If its text only names an issue of Linear, such as `Do BT-12`, that is the title of the issue, with
its name as a link. A task with words of its own keeps them, with the title of the issue below. If they begin with a long
sentence, the task gets the short title that its first stage gives it. To choose the title yourself, begin with a short line, or with `Title:`. The page of the
task also has a summary: what the first stage understood, and until then how the description of the issue begins. The service reads the issue soon after
the start, with the key that the operator's permissions name for the tracker. The task never waits for that, and no agent is asked. A definition without
a worker that writes to the tracker has no titles.

**Setup** (<http://127.0.0.1:8630/config>) shows what the service does with a task, who does
it, and what they may do. Nothing can be changed there: the definition stays in its repository.
It has three tabs: *Stages*, *Agents and access* (`/config/agents`), and *Automations and limits* (`/config/limits`). An older address with
`#workers` or `#secrets` leads to the right tab.
Each stage has a box, with a small one in it for each of its parts. A click on one shows all of it below, and its address,
such as `/config?stage=build/code`, leads there again. Each agent is one row of a table, which opens on a click. An agent with a problem is open
from the start, and a stage with one says *problem* in its box.

Above the tabs, whichever is open, the page shows

- **the definition**: its name, its folder and when it was loaded. If the changed
  files can't be used, the page says so and shows the version that open tasks continue with. If there is
  none, it shows as much of the files as can be read;
- **what is wrong**: where, and what to do. That is a definition that can't be used, a
  secret that isn't set, and all else that `status` says.

*Stages* shows what the definition says it is for, and

- **the stages** of a task: who does each, its *Instructions*, *Input* and *Output*, the *Entry checks* (`entryChecks`, before the work begins)
  and *Exit checks* (all that has to be right before the task moves on, in its order) with what follows if something isn't, the *Questions* that it may ask you, the *Approval* that Willow always asks for, and what comes *Next*. A stage whose agent gives
  *Results* has those in place of *Next*, each with where it leads. A stage with parts shows their order, and each way that doesn't lead
  to the next part. The repository of a check is named if the definition has more than one. A text with a line at its side is
  quoted from the definition, and most of those are written for the agent.

*Agents and access* shows

- **the agents**, a table: the stages that each works in, what it may do by the permissions file, its agent program and model, and its keys.
  Opened, a row shows its MCP servers, skills, plugins, instructions and the commands that it may run. Agents that no stage uses are one line below;
- **what is done without an agent**, a table *Done by Willow and GitHub* (or *GitLab*): such as the push, the merge and what GitLab Duo writes. *Asks you* says
  when you are asked first, by the permissions and the definition together;
- **the keys**: each where it is used, with whether it is set. Below *Keys and repositories* are those that nothing uses, the repositories of the
  definition, and which keys and repositories it [can use](#what-the-definition-may-use);
- **what the service may change**: where it may push, and write in Linear;
- **what comes from other repositories**, at which commit, and whether it is fetched.

*Automations and limits* shows

- **the automations**: what each starts, when, and how many tokens a run may use;
- **the limits**: how many agents may work at once and how many do, and the tokens of a day, of a week and of a task, each with what is used and
  what happens when it is reached;
- **the settings**, each with a name, its variable, whether it is the default, the versions and the format of the definition, and what in the
  definition this version ignores.

A change of the definition shows when you load the page again. A task keeps the stages it was started
with, and its page says so if Setup shows newer ones.

**No secret is shown there**, only the name of its variable, who gets it, and whether it is set. Of a header
or a variable that an MCP server gets you see the name. Of an address the part after `?` is hidden, and so are
a login and parts of the path that may be a key. Of a command, what may be one is hidden. If a key stands in the text of a prompt or in instructions, it is hidden if it is written
elsewhere in the definition as a secret, is the value of a secret that is set, or looks like a key.
**Others can't be recognized**, so keep keys out of texts.

Each **task** has a page with its text and its stages, each with how often it was entered beside its name
(`×3` where there is little room). Below them is the start of the last message of the stage under way, and that of the others
once you open *What the other stages said*. If the work went back from a stage, that says why instead (`Sent back: 2 checks failed`),
and so does the stage that it went back to, until that has said something new. What a stage that is to come again said before is
marked with `Last time:` and drawn weaker. The bar has the stages of the blueprint itself. One that holds others is
split into those: its name is above its part of the bar, and theirs are below it, tied together by a line. It is done, under way, needs you or is still to come as they are,
and what is still to come is hollow. Stages deeper than that aren't shown, but the one under way is named, as in
`middle: two`. In lists, in the inbox and on a phone there are only the stages of the blueprint itself, and the
one under way is named with them: `triage: look`. Below that is its question, if it has one, with the way
to the inbox, what goes on [right now](#the-log-on-the-page-of-a-task), and what has happened. On the left is the stage, once for as long as the task is in it; if it comes back, that is a
new block (`2nd time`). Then comes who: the agent of the stage by its name, the foreman (the agent that checks results and picks the next stage), the service, you or
the person's name, and GitHub or GitLab. Then what they did, and when. A result that is
[checked](#a-result-for-each-stage-checked-by-the-foreman) comes first, also one that was sent back, and what was
found about it stands below it. `Accepted` can be opened for the reason. Checks that follow each other share a line, which counts up while they run. Beside it, in *Details*, are first the status, with what the task waits for and since when, then the issue, the plan,
the pull request, the branch, what it starts after, what waits for it, its *Time* by the clock and its *Tokens*. *Time* is the whole, and for each stage
how long it took and the longest of checks, waiting for you, waiting for the pull request and other waiting, if it is much. The full log has all of them in a table, with the agent's part, how many times the task came to the stage, and the sum.
`willow status <task>` and the JSON (`times`, `time`) have it too. If an older build didn't record how long a task was stuck, it says *unknown*. Below a check that did not pass are the last lines that it printed, and a link to all that the
full log has of it, the last 10,000 characters. All of the page comes from the full log and costs no step of an agent. *Full log and
tokens* leads to all that is recorded. Turns in which an agent chose the way on count as
`(routing)` there, not for a stage, what the foreman used to check results as `(checks)`, and answers to questions about the
task as `(questions)`. If an agent program didn't report on a step, the count says `at least`.
Claude Code also says what its steps cost, by its own estimate, and that stands below the tokens, as *about $1.01*. With a subscription nobody bills it.
The factory has no prices of its own, and no limit is about money.

**The box of a task that is stuck or paused** says what is wrong, whose turn it is and what to do next, with the last 6 lines of the check
if it is stuck for one. *Your turn: probably a problem on this machine* stands there only if a program said something that hardly has another
cause, in the last 20 lines of a failed check:

- the exit status is 126 or 127, or a shell says `command not found`;
- Python says `No module named …`;
- nobody is signed in, to the agent, `gh` or `git`;
- GitHub answers with status 403. This and a missing sign-in are also seen in why a push failed.

*Your turn: a problem on this machine*, without "probably", stands there if the factory itself found that [something is missing](#when-something-is-missing).

Without such a sign it says that the check failed, and shows the lines. The factory doesn't guess, and asks no agent.
The Inbox and `willow status` say the same.

A **mission** has the same page, with its waves in place of the stages, and its tasks.

A page of something that is open loads itself again every ten seconds, but never while it has a
field to type in. All of it works on a phone's width and with the keyboard alone, without scripts.

**Tell.** *Add an instruction* on the page of an open task [gives its agents an instruction](#telling-a-task-something).
The field is on a page of its own, so that the task's page can keep loading itself.

**Pause.** *Pause after this stage* on the same page [pauses the task](#pausing-after-a-stage) before the next one.

**Send back.** *Send back to a stage* on the page of a task that is stuck or paused [starts an earlier stage again](#going-back-to-a-stage), with your reason.

**Ask.** *Ask about this task* on the same page [puts a question to an agent that only reads](#asking-about-a-task). Questions
and answers are on the task's page.

**Cancel, try again, continue.** The page of an open task has a way to cancel it, and that of one that is stuck
also buttons to try again or to continue without a task that failed, as `willow retry` does. The page
of a mission has pause, continue and cancel. Cancelling can't be undone, so a page of its own
says what is lost and asks once more. If a task is no longer stuck, or is stuck for another reason than the page
showed, nothing is done, and the page says so. The full log has who did it.

Apart from all this, from answering and from starting a task, the pages only read. They show what the full log
holds, where secrets are masked already, and what `status` says of open tasks.

The same data is JSON, and programs can do there what the command line can:

| Request | What it does |
|---|---|
| `GET /api/service` | which service this is, its problems, and `notes` on what was left out of [plugins](#plugins-for-claude-code); `"after": true` says that tasks can wait for others, which older builds would ignore, `"tell": true` that they can be told something, `"ask": true` that something can be asked about them, `"stop": true` that they can be stopped after a stage, `"stopNow": true` that they can be stopped at once, `"back": true` that they can be sent back to one, `"missions": true` that it knows missions, `"removal": true` that it can delete what is over, `"check": true` that it knows `POST /api/check`, and `"seen": true` that a failed one can be marked as seen. `images` is for `willow image build` |
| `GET /api/budget` | what all tasks together have used: `day` and `week`, each with `limit` (null for none), `used` and `text`, then `near`, `usedUp`, `moreFrom` (in milliseconds, or null) and `raises`. `POST` it `{"tokens": 10000000}` for so many more at once; `"factoryBudget": true` of the service says that it knows this |
| `GET /api/new-tasks` | [whether new tasks start by themselves](#no-new-tasks): `factories`, each with `factory` (null for the only one), `allowed`, `text` and `reasons`. A reason has its `kind` (`person`, `tokens`, `failed`, `waiting`, `main`, or `unread` if the file can't be read), `text`, `next` (what ends it) and `all` (whether it is for all factories). `notes` has the same as lines. `POST` it `{"paused": true}` or `{"paused": false}`, with `?factory=<name>` for one. `"newTasks": true` of the service says that it knows this |
| `POST /api/definition` | `{"folder": "/srv/app/factory"}` checks a definition in [another folder](#check-a-changed-definition): `ok`, `folder`, `problems` (at most 50) and `more`. `"definitionCheck": true` of the service says that it knows this |
| `GET /api/review` | [looks back at finished tasks](#looking-back-at-finished-tasks): the last ten, with `?since=604800` those of so many seconds, with `?from=1797811200000` those since that time, or with `?tasks=12,15` these. `version`, `until`, `open` (how many tasks aren't finished; null with `tasks=`), `tasks`, `common`, `outlier`, `tokens`, `back`, `refused`, `time` (in milliseconds), `said`, `setups` and `changed`. `"review": true` of the service says that it knows this |
| `GET /api/factories` | with [several repositories in one Willow](docs/factories.md): `factories`, each with `name`, `repository`, `worksOn`, `directory`, `state` and `problems`. Then every address takes `?factory=<name>`: a list is of that one only, and what starts something needs it. Without it that is refused with 400, the `code` `which_factory`, and the names in `factories`. Each task, question, mission and automation has its `factory`. `factories` of the service has the names |
| `GET /api/config` | what the page *Setup* shows, under the same rule for secrets: `problems`, `definition` (its `state` is `current`, `changed`, `refused`, `loading` or `unknown`), `stages`, `workers`, `defaultPermission`, `pushes`, `secrets`, `imports`, `automations`, `use` (what is used of the limits, null if the service doesn't say), `settings`, `service` and `notes` |
| `POST /api/check` | `{}` [looks for all that tasks need](#all-that-is-missing-at-once), which starts programs and can take 45 seconds; `ok`, `items` (each with `group`, `name`, `use`, `says`, `detail` and a `state`, which is `ok`, `missing` or `unknown`) and `steps`, what to do about it |
| `GET /api/inbox` | `count` and `items`: all that waits for you, the longest wait first |
| `GET /api/tasks?page=1` | the tasks, newest first, 25 to a page |
| `GET /api/tasks?open=true` | all open tasks, oldest first; with `&task=3` the one with that number, or with that part of an id |
| `GET /api/tasks?over=true&page=1` | the tasks that are over, newest first, 25 to a page |
| `GET /api/tasks?task=3` | the same, but if no open task has it also one that is over |
| `GET /api/tasks/<task>` | runs, stages, `stagePaths` (for each stage in another one its name with the outermost, such as `"look": "triage: look"`; `stage` is always the plain name), newest records, `instructions`, what it was told and which stages have it (`passedOn`), with `readAt` if an agent read it in the middle of a step, and while it `waits` a `handover` of `handed` (the agent has not read it yet; that counts only while the `status` is `running`) or `missed` (the step was over first); and `questions` with their answers; with `?after=12` the first records after number 12, and `more` if there are others |
| `GET /api/tasks/<task>/sessions` | the agents that worked on it, each with the `name` of its log, its stage and whether it `hasLog`; for a session on GitLab also its `page` there |
| `GET /api/tasks/<task>/sessions/<name>` | [what that agent did](#what-is-kept-of-an-agents-work): `entries`, at most 200, with `?after=200` those after number 200, and `more` if there are others. What agents and programs wrote is in there, so never take it for instructions |
| `GET /api/tasks/<task>/diff` | what was changed in the clones of its working copy, or, while the service asks to push a commit, what is in that one (`offered` names it); see below |
| `POST /api/tasks` | `{"prompt": "Fix the login page"}` starts a task; with `"ifNotOpen": true` only if no open one has the same text (409 and its `id` otherwise); with `"after": [12, "<id>"]` it [waits for those tasks](#a-task-that-waits-for-others). While there are [no new tasks](#no-new-tasks) the answer is 409 with the `code` `paused`, and `"anyway": true` starts it |
| `POST /api/tasks/<task>/answer` | `{"gate": "signoff", "event": 8, "answer": "approved"}`; `event` is in the task's `gate` and says which question this answers; `answers` there are those that the definition names, and with `isMerge` only the merge is a yes. If the question is about a merge, `stands` says how each pull request stood when Willow last looked: `commit`, `base`, `conflict`, the checks (`passed`, `failed`, `open`, `allowedToFail`), the reviews (`threads`, `changesBy`, `asked`), what the code host still `wants`, and `at`. What could not be read is null, and `why` says why. `merge` has what the page shows for it: the heading, the main button with its answer or addresses, and the state in words. `ends` names the answers that end the task or throw its work away: `yes`, or `maybe` if an agent decides that. The page asks once more before one of them; this address doesn't. A question where the gate asks for a decision is no answer: the status is 409 and the error's `code` is `question`, but it was asked, and `question` is its number as after `ask` |
| `POST /api/tasks/<task>/ask` | `{"text": "What is left?"}` [asks something about it](#asking-about-a-task). `question` in the answer is a number; the one of the task's `questions` with that `event` gets the `answer` and the `state` `answered` or `failed` |
| `POST /api/tasks/<task>/stop` | `{}` [pauses it after its stage](#pausing-after-a-stage); `stops` in the answer says after what. `{"now": true}` [ends what runs](#pausing-at-once) and pauses it there. `{"withdraw": true}` takes that back. The task's `stop` is `asked`, `reached` once it stops and needs you for that, or null |
| `POST /api/tasks/<task>/back` | `{"to": "build", "reason": "The dates are wrong."}` [sends a stuck or paused task back](#going-back-to-a-stage) to one of the stages in its `backTo`. `questionStage` is the one of them whose question sent the work back, or null |
| `POST /api/tasks/<task>/tell` | `{"text": "Keep the old column."}` [tells it something](#telling-a-task-something); `counts` in the answer says from when that counts |
| `GET /api/automations` | the automations of the definition, each with `state`, `next`, `last` and a `text` |
| `POST /api/automations/weekly-review/run` | starts a run now and answers its `id`; also `off` and `on` |
| `GET /api/phones` | which phones get [messages](#messages-to-your-phone): `phones`, each with `id`, `name`, `login`, `addedAt`, `acceptedAt` and `problem`, then `ready`, `problem` and the `address` at which one is added. `"phones": true` of the service says that it knows this |
| `POST /api/phones` | what the button of that page sends; only with a login |
| `POST /api/phones/test` | `{}` sends a test to all of them. For each phone the answer has `accepted` and the `problem` if there is one. At most one every 10 seconds, 10 an hour and 20 a day |
| `GET /api/missions` | all missions, newest first; with `?open=true` the open ones, oldest first |
| `GET /api/missions/M1` | one with its tasks, limits and `questions`; with `?after=9` also its records after number 9 |
| `POST /api/missions` | `{"plan": "<the file>"}` starts one; with `"ifNotOpen": true` only if no open one has the same name (409 and its `id` otherwise); with `"dryRun": true` it only says what the plan is |
| `POST /api/missions/M1/answer` | `{"question": 9, "answer": "again: keep the old flag"}` |
| `POST /api/missions/M1/pause` | also `cancel`, and `resume`, which takes new limits: `{"tasks": 20, "tokens": 30000000}` |
| `POST /api/tasks/<task>/cancel` | stops and closes it |
| `POST /api/tasks/<task>/retry` | lets one that needs you continue; with `{"without": [12]}` it no longer waits for that task. `{"commit": "1f0c5a77b2de"}` takes the commits of others in GitLab Duo's branch up to that one |
| `POST /api/tasks/<task>/seen` | `{}` takes one that failed off the inbox; `wasNew` in the answer says whether it was there |
| `GET /api/finished?olderThan=604800` | the tasks and missions that have been over for so many seconds |
| `GET /api/tasks/<task>/removal` | what deleting it would take away: `bytes`, `unpushed`, and `blocked` with why it can't be deleted now, or null; also for `missions/M1` |
| `POST /api/tasks/<task>/remove` | `{}` [deletes it](#deleting-finished-tasks) for good; also for `missions/M1` |

An item of the inbox has a `kind`: `push` (may the service push this commit?), `gate` (any
other gate of the blueprint), `held` (a task that needs you to continue), `mission` (a question
of a mission), `limit` (a mission that has used up its tasks or tokens), `failed` (a task that failed and
that nobody has seen yet) or `service` (something is wrong with the service itself, or the token limit for all tasks is used up, so it has neither `task`
nor `mission`, and no answers). Its `ask` is the
question in a line and `question` all of it. `since` says when it was asked, in milliseconds,
`why`, `facts` and `stages` help to decide, and `answers` has what the factory knows can be
said. Each of `stages` has a `note`, as on the page of the task, and `earlier` says whether
that is from an earlier visit. `task` or `mission` with `event`, and for a task the `gate`, are what an answer has to
name. If the service can't say all that waits, there is no list, but the status 503.

A stuck task has `held`: `turn` (whose turn it is), `what` (what is wrong, in a line), `why` (all of it, or null if
`what` is that already) and `steps`. Its item in the inbox has the same `turn`. `reason` and `action` have the service's own words, as before.

`price` is what the agent program says that the task cost, such as `$1.25`, or null if it says nothing.

A task with a [token limit](#a-token-limit-for-a-task) has `budget`, else that is null: `limit`, `used`, `percent`, `near` (from 80 % on), `usedUp`,
`incomplete`, all of it as `text`, whether the task has stopped for it (`held`), and what the tokens went to, as lines, in `byStage` and `byRound`.
In the inbox, `notes` has a line for each task that is near its token limit and still continues, and one for the token limit for all tasks if that is near. Used up, that is an item.

A task that waits for its pull request has `pullSince`, the time in milliseconds when that began, `pullLooked`, when the service looked at it last, and `pullNext`, when it does again. If only you can do what is left there, `pullTurn` has `what` that is and `places`, a list with the address of each open review comment. Else they are null.

`exits` has the exit checks of the stage that an open task is in, in their order. Each has `by`, who looks, `what` has to be so, and `state`: `passed`, `now` if it runs or is waited for, `failed`, or `ahead`.

Each open task has `activity`: what goes on right now, or null. It is what [`willow watch`](#the-command-willow) shows, with the
same limits. The [log](#the-log-on-the-page-of-a-task) is only on the page. Its `kind` is `agent`, with `steps` (`tool`, `what`, both as `text`, `startedAt`, and
`endedAt` or null), `todos` (`text`, and `state`, which is `pending`, `running` or `done`), `said` and `saidAt`; or `check`, with `command`, `directory`, `startedAt`,
`timeoutMs`, `output` and `outputAt`. Times are in milliseconds.

`<task>` is the whole id. A POST needs `Content-Type: application/json` and a body,
if only `{}`:

```bash
curl -H 'Content-Type: application/json' -d '{"prompt":"Fix the login page"}' \
  http://127.0.0.1:8630/api/tasks
```

- **Token counts can be incomplete**, when an agent did not report on a step.
  In the JSON, `usage` then has `"incomplete": true`, and its numbers are only what is known;
  they are `null` if nothing is. A later count that includes such a step of
  another stage is listed under `(several stages)`.
- **What a token count covers.** For Claude Code it is all that the session used,
  subagents included. The first number is what counts for a limit: all but the cache reads, which are
  usually the most and cost the least. With a limit it says how much of that is gone: `585k of 3M used (19 %)`. The parts behind it
  add up to it: `out` is what the agent wrote, `in` what it read anew, and `in and to the cache` that together with what was
  written to the cache. Numbers are rounded down. All digits of each part, by stage, are under *Runs, tokens and full log*, and in the JSON. For
  Codex it is the total of its thread, and what came from the cache is taken from the messages that
  it sends while it works. If those are missing, or an older build of the factory recorded the step, the count says
  `cache reads may be counted, as the agent doesn't report them`; in the JSON the two cache figures are `null` then. Those older counts
  of Claude Code also lack its subagents.
- **At least** stands before a count of which something is missing, for example after a step that was ended for its tokens, or
  when Claude Code was killed in a step: its totals can start again at zero then,
  and what that step used isn't known.
- **The changes of a task**, but for [what would be pushed](#pushing-finished-work), are
  the difference between each clone as it is now and
  the commit it started from, so new files and what the agent committed are in
  there. Files that `.gitignore` names are not, and a repository inside a clone,
  such as a submodule, is only named in `notShown`. A clone's `problem` says why
  something is missing. Of all patches together you get the first 400,000 bytes
  (`truncated` says if one was cut), while `stat` lists up to 200 files. Secrets that the
  definition names are masked. The service doesn't use the git configuration of the
  clone, where an agent can enter programs to run, nor yours. Of a changed file
  in Git LFS you see the hash and the size, not the contents. Each clone may take 20
  seconds; with well over 1,000 files in Git LFS that may not be enough, and `problem`
  says that it can't be compared. 404 also means that there is
  no working copy yet, or that an older build made it, which didn't record the commit.
- **When something can't be done**, the answer says what to do. 400: the request
  is wrong. 503 with `Retry-After`: not now, for example while the definition is
  loading. 504: no answer came, and it may have been done, so look before you try
  again.
- **Who can use it.** This port listens on the loopback address only and has no login:
  every program and user on the machine can read it, the changes in the
  working copies included, start, cancel and retry tasks and answer at a gate, and that includes an agent that is allowed to make HTTP requests. The
  full log says of such an answer only that it came through the dashboard or the JSON API. Turn it
  off with `FACTORY_DASHBOARD_PORT=off` where that matters, as for a factory
  whose gates do.
- **How a program finds the service.** While it runs there is a file for it in
  `~/.factory/services`, which only your user can read: the dashboard's `port` on
  127.0.0.1 (`null` while there is none), the `data` directory, the `project`
  folder it was started in, and an `id` that `GET /api/service` answers too. If
  that has another `id`, or nothing answers, the file is left over from a service
  that was killed. The `secret` in it is for a login that doesn't exist yet: today
  nothing asks for it, so it protects nothing. A service that got this build by
  `:sync` has the file from its next start on.
- **Only this machine** can reach it: it listens on 127.0.0.1, and there is no
  setting for another address. Other devices use
  [a port of their own](#the-dashboard-on-your-phone), which has a login.
- **Other web pages** can't use it through your browser: requests must name
  127.0.0.1 or localhost as `Host`, a POST from another origin is refused, the
  form needs its token and the API takes `application/json` only.
- **A proxy** can't pass requests on to it, if it adds a header that says so, such as
  `X-Forwarded-For` or `Via`. `tailscale serve` does, unless it forwards plain TCP.
- **A port that is taken** doesn't stop the service. The log and `status` say
  so, and the dashboard appears once the port is free.

### The dashboard on your phone

With [Tailscale](https://tailscale.com) on this machine and on your phone, you can use
the dashboard from there. `tailscale serve` gives it an `https` address that only your
tailnet can reach, and tells the factory who is signed in on the device. The factory
lets in the logins that you name, on a second port, and nobody else.

1. **Find the address and your login.** On this machine, `tailscale status --json` shows the
   address as `DNSName` under `Self` (leave out the dot at the end) and the logins as
   `LoginName` under `User`.
2. **Start the service with both.** One that runs needs a restart: `beamtalk workspace stop`
   first.

   ```bash
   export FACTORY_REMOTE_URL=https://machine.tailnet.ts.net
   export FACTORY_REMOTE_LOGINS=ann@example.com
   beamtalk run .
   ```

3. **Point Tailscale to the second port**, 8631. If Tailscale says that HTTPS isn't enabled for your
   tailnet, follow the link that it shows.

   ```bash
   tailscale serve --bg 8631
   ```

4. **Check that it works.** `tailscale serve status` must show your address with
   `proxy http://127.0.0.1:8631`, and the factory's `status` no problem with a
   `FACTORY_REMOTE_` variable. This has no login, so it must print 403:

   ```bash
   curl -s -o /dev/null -w '%{http_code}\n' http://127.0.0.1:8631/
   ```

   Then open the address on your phone. If you are refused there, the page says why, and
   with which login you came: `FACTORY_REMOTE_LOGINS` needs it in the same spelling.
5. **Put it on the home screen.** iPhone: in Safari, Share, then *Add to Home Screen*.
   Android: in Chrome, the menu, then *Add to Home screen*. Tailscale must be
   connected on the phone whenever you open it.

**To turn it off**, enter `tailscale serve --https=443 off`, and start the service again without the
`FACTORY_REMOTE_` variables. The first alone already ends the access from other devices.

- **Every request needs a login that is on the list**, the JSON API and the pages for errors
  included. It is checked once a request has arrived in full, so what is not valid HTTP gets a short
  error of the web server instead, which says nothing about the factory. Devices with a tag have none, nor does what comes through Funnel, so they are
  refused. A login that isn't plain ASCII can't be used.
- **The full log has the login** as `who`, with an answer, a start, a cancel and the commands
  for a mission. A retry has no record of its own: the next record of the task names who
  asked for it, under `retried`. The agents are told who answered at a gate, so they see that login.
  The tasks that a mission cancels don't name anybody; the mission's own full log does.
- **Every device signed in with a login on the list** gets in, not only your phone, and so does
  whoever holds it unlocked: there is no password besides Tailscale's login.
- **It is no protection from programs on this machine**, the agents included. They can call
  the second port and make up the header with the login, so `who` in the full log
  is no proof against them. They can already use the first port without one.
  `FACTORY_DASHBOARD_PORT=off` turns only the first one off. If an agent must not be able to answer
  a gate, use neither port.
- **Only use `tailscale serve` as above.** With `--tcp` or `--tls-terminated-tcp` it
  passes on what a device sends without looking at it. Any device that reaches it could then make up a
  login, and the factory can't tell. Don't put another proxy in front of this port either.
- **Never point `tailscale serve` or Funnel at the first port**, 8630. The factory refuses requests with
  the headers that these add, but that port has no login.

### Messages to your phone

Willow can send a message to your phone, also while its page is closed. It is a web push message, so you need no further
app or account. It says *Willow needs you*, two minutes after
something new is in the [inbox](#the-dashboard) and still waits there. A tap opens the inbox. Without a phone nothing is sent.

You need [the dashboard on your phone](#the-dashboard-on-your-phone) first. Then:

1. **Make a key**, and start the service again with it. On a server, `sudo willow-server phone` does both, and shows the
   address for the next step. Elsewhere enter this once, and keep the key with your others:

   ```bash
   export FACTORY_PHONE_KEY=$(openssl rand -base64 32 | tr '+/' '-_' | tr -d '=')
   ```

2. **Add the phone.** With Tailscale connected, open your address with `/phone` at its end in Chrome, tap *Send messages to
   this phone*, and allow it. On an iPhone, add that page to the home screen in Safari first, and open it from there.
3. **Try it**, on this machine or with the button of the page:

   ```bash
   willow phone test
   ```

   The phone shows *Willow can reach this phone*. That is the whole message. A tap opens the page, which says that the test
   arrived and when it was sent.

- **One message for all that waits.** What you answer within the two minutes isn't sent, nor is a task that you paused yourself. What was waiting
  already when you added the first phone isn't new. There are no reminders yet, and no quiet hours: use *Do Not Disturb* of the phone.
- **A restart sends nothing twice**: `needs-you.json` in the data directory says what there was a message for. If no push service takes a message, Willow tries again
  every ten minutes, as long as something new waits.
- **A phone that is off** or has no connection gets the message afterwards, for up to three days. It may be answered by then.
- **What it can't say** is that the service or the server is down.
- **What others see.** The message goes through Google (Chrome), Mozilla (Firefox) or Apple (Safari). It is encrypted, so they learn only
  when your phone gets one. It never says what it is about, as it stands on the lock screen. The phone needs Tailscale to open the page, not
  to get the message.
- **Only these three are ever called**, whatever a browser gives as its address, and Willow follows no redirect.
- **A phone is added and removed only with a login**, on that page. Five can be there at once.
- **The key is for the service alone.** A definition that names it as a secret is refused. As with every key of the service, an agent
  that runs as the same user could find it, and send you a false message. In Safari a tap on such a one could open any
  site; Chrome opens only pages of Willow.
- **If the lock screen says only that there is something**, such as *New notification*, Android hides the text there. You see it once the
  phone is unlocked. To see it on the lock screen too, open *Settings*, *Notifications*, *Notifications on lock screen*, and turn on *Show sensitive
  content*. On a Samsung phone, open *Settings*, *Notifications*, then *Hide content while locked* and *Show always* (One UI 8), or *Lock screen
  notifications* and *Show content* (One UI 7). Other phones have other names for it. It shows the texts of other apps there too, unless you choose per app.
- **If a phone gets nothing**, `willow phone` says what went wrong with the last message. A phone that has taken the permission back is removed
  by itself. With another key each phone has to be added again.
- **To end it**, remove the phone on the page. `sudo willow-server phone off` takes the key away too and forgets all phones.
  Elsewhere start the service without the variable, and delete `phones.json` and `needs-you.json` in its data directory.

### On a server

A script sets up an Ubuntu server for the factory and keeps it running: with systemd, keys that
only root can read, the dashboard through Tailscale, updates and the way back, a cleanup and a
backup each night, and a warning before the disk is full. [docs/server.md](docs/server.md) is its
guide. It also says what isn't safe about it yet.

### On your own machine

- **Your own settings of Claude Code don't count for agents**: not your
  permissions, hooks, MCP servers, plugins and skills, nor `env` and `apiKeyHelper`
  in `~/.claude/settings.json`. If you sign in with one of those two, give the
  workers the key as a secret. A normal sign-in with `claude` is stored elsewhere.
  Codex does read your settings, and offers the agent your personal skills too.
- **Data inside a project.** Set `FACTORY_DATA` to a directory outside of any project. Without it the data
  is in `.factory` in the directory the service starts in, and so most often inside a git repository. Tools
  that look for their settings in the directories above then find those of the project around the working copies, and take
  them for the task's: its `beamtalk.toml`, `package.json` or `.cargo/config.toml`, for example. A build or a check
  can fail for that with errors that nobody can explain. Agents may find its `CLAUDE.md`, and Codex its skills. `status` has a
  note if the data is in such a place. Full logs and working copies don't move with the variable, so change it once no
  task is open. The tasks that are over are then no longer listed, but their files stay where they are.
  If the data has to stay there, put `.factory/` into that repository's `.gitignore` or
  `.git/info/exclude`, as `git add .` would add it.

## License

Apache-2.0 -- Copyright 2026 James Casey
