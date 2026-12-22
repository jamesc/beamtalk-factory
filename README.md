# factory

A Factory for Software.

A Beamtalk application.

## Status

The runtime is being built in phases (see `SPEC.md`). `FactoryStore` loads and
watches a factory tree, and `FactoryService` runs a task on the factory's
foreman, or through the factory's blueprint with its gates. **Automations aren't supported yet:**
no trigger provider is registered, so a factory with an automation, enabled or not, is
refused at load.

## Try it

From nothing to one finished task on your own Mac (or Linux), with Claude Code as
the agent. It uses your Claude account.

**1. Install** Erlang/OTP 28 or 29 and the nightly build of Beamtalk, which exists for
Macs with Apple silicon and for Linux on x86-64. You also need git and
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
git clone https://github.com/jamesc/beamtalk-factory.git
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
cd beamtalk-factory
export FACTORY_ROOT="$PWD/../my-factory"
beamtalk run .
```

Then give it a task. Each time you run this, it starts another one:

```bash
beamtalk run --connect Main main: -- start "Create a file hello.txt that says hello"
```

That prints the task's id, a short form of it, and the definition it uses:

```text
01a29f6c-3bc7-738d-b105-9b018d9f0914  (9f0914)  my-factory, no blueprint
```

Ask how it is going until it says `no open tasks`:

```bash
beamtalk run --connect Main main: -- status
```

**4. Look at the work.** Each task has a directory named after its id, and a
journal that ends with `TaskCompleted`, or `TaskFailed` and the reason:

```bash
cat .factory/workspaces/*/hello.txt
tail -n 1 .factory/journal/*.jsonl
```

To stop a task, use `beamtalk run --connect Main main: -- cancel <task>`. To stop
the service, use `beamtalk workspace stop`; open tasks go on at the next start.

The agent may change files in its workspace. Whatever it would have to ask
permission for, such as most shell commands, is refused for now.

### With a blueprint

A `blueprint` in `factory.yaml` splits the work into stages, and the agent decides
after each one how to go on. This one writes, looks at the result, and writes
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
      prompt: Look for mistakes in the work so far. Don't mend them.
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
turns so far:

```text
01a29f6c-3bc7-738d-b105-9b018d9f0914  (9f0914)  running  stage write  attempt 1
    came by: check -> write: The greeting has a typo.
    tokens: 10 in, 61204 cache read, 9870 cache write, 812 out, 71896 total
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

The task then waits, for as long as it takes, with no agent and no run slot:

```text
01a29f6c-3bc7-738d-b105-9b018d9f0914  (9f0914)  gate  stage write  attempt 1
    came by: check -> write: The greeting has a typo.
    tokens: 10 in, 61204 cache read, 9870 cache write, 812 out, 71896 total
    gate signoff asks: The change deletes something. Is that right?
    the agent's reason: hello.txt is replaced.
    an answer gives: 'approved', or 'revise' and what to do instead
    to do: answer 9f0914 signoff@7 <text>
```

Look at the stage's output in the journal or at its work in the task's workspace, then
answer in your own words:

```bash
beamtalk run --connect Main main: -- answer 9f0914 signoff@7 "revise: keep the old greeting too"
```

`9f0914` is the short form of the task's id. `answer`, `cancel` and `retry` take any
beginning or end of an id that only one open task has; if several have it, nothing
happens and they are listed. If only one task waits at `signoff`, `answer signoff@7
"approved"` is enough. Scripts should keep the whole id, since a new task can make a
short one ambiguous.

`signoff@7` is the question that `status` showed. A loop can come to the same gate
again with other work and a new number, so an answer has to name both, and one to an
older question is refused.

## Building

Needs the nightly build of Beamtalk of 22 December 2026 (`0.10.0-nightly+c091257`)
or a later one; `beamtalk --version` shows yours. `min-beamtalk` in `beamtalk.toml`
can only say 0.10.0, which older nightlies are too. With one of those, no git or
setup command starts.

```bash
just build
```

## Testing

```bash
just test
just kill-rounds    # kills a real service with kill -9 at random moments; about a minute
```

## Running

```bash
FACTORY_ROOT=/srv/my-factory beamtalk run .
```

starts the service in the background. Its log is `workspace.log` in the
workspace's directory under `~/.beamtalk/workspaces`.

With settings that can't work, or a data directory that another service is
using, the command exits with status 1 and names a `startup.log`, which holds
the reason. A definition that doesn't load doesn't stop the service: `status`
says what is wrong, and it goes on once that is mended. After an edit that is
refused, open tasks go on with the last good definition, but no new task starts.
A `retry` right after an edit can still use the workers' settings from before it,
for a few seconds.

| Variable | Meaning | Default |
|---|---|---|
| `FACTORY_ROOT` | the factory definition, the directory with `factory.yaml` | none: required |
| `FACTORY_DATA` | journal and workspaces | `.factory` |
| `FACTORY_MAX_RUNS` | agent runs at the same time | 4 |
| `FACTORY_MAX_ATTEMPTS` | attempts or resumes in a row without a completed turn before a task is held | 3 |
| `FACTORY_MAX_STAGES` | stages of a blueprint that a task enters before it is held as a possible loop; a retry allows as many again | 50 |
| `FACTORY_DEFAULT_HARNESS` | harness of a worker with a `model` and no `harness` | `claude-code` |
| `FACTORY_DASHBOARD_PORT` | port of the dashboard on 127.0.0.1; 0 for any free one, `off` for none | 8630 |

Commands go to that service with `--connect`. One that is sent while the service
is still starting waits for it, up to 10 seconds:

```bash
beamtalk run --connect Main main: -- start "Fix the login page"   # prints the task's id and definition
beamtalk run --connect Main main: -- status
beamtalk run --connect Main main: -- cancel <task>
beamtalk run --connect Main main: -- retry <task>
beamtalk run --connect Main main: -- answer <task> <gate>@<number> <text>
```

or, from a program or `beamtalk repl`, `FactoryService start:`, `begin:` (which also
says which definition the task uses), `status`,
`cancel:`, `retry:` and `answer:gate:text:who:through:opened:`. `beamtalk workspace stop` stops the service.

- **Status** lists what is wrong with the settings or the definition, and every
  open task. A `#held` task waits for a person; its `reason` and `action` say
  why and what to do. `retry` lets it go on, or says why it can't. If nobody
  is signed in to the agent's CLI, no more agents of that kind are started: sign
  in, then `retry` one held task, and the others follow. `status`
  itself fails when no service is running, which is also so once it has given up
  after more than 10 crashes in a minute. `beamtalk run .` starts it again.
- **Cancel** stops the agent at once. If that can't be recorded, since the disk is
  full for example, the command says so after some seconds. The task is closed as
  soon as it can be, but goes on if the service is restarted before that.
- **One service per data directory**, on one machine. A second one refuses to
  start. The lock of a killed service doesn't get in the way.
- **After a restart**, also after `kill -9`, every open task goes on from its
  journal. An interrupted run is resumed if its session is known and the worker
  still has the same harness, or else entered again as the next attempt.
- **A busy workspace.** No agent starts while another process, such as the agent of
  a killed service or your own shell, works in the task's workspace. After 30 s
  the task gives up its slot, `status` names the process, and the task tries again
  after a while. That doesn't count as an attempt.
- **A turn can run twice.** The journal says that a turn ended, not that it was
  sent. When an agent run, its task or the service dies during a turn, the prompt
  is sent again, in the same workspace. A turn whose end is in the journal is
  never sent again.
- **Blueprints.** A task keeps the blueprint it was started with; a change to the
  definition only counts for new tasks. A run's time limit (6 hours) and its three
  attempts count for each turn. Where the way on depends on a judgement,
  the agent is asked in a turn of its own and has to pick from a list. Any other
  answer is refused and asked for again; after three refusals in a row the task is
  held. What agents wrote is quoted as data in later prompts, but an agent can
  still be talked into a wrong choice, so don't take one for a safeguard.
- **One workspace for a task.** All agents of a task work in the same directory,
  one after the other: the one that decides is stopped while a stage of another
  worker runs, and goes on in its session after that. The first of them builds the
  workspace with the repositories and the runner's setup commands of all workers
  in the blueprint, so the `requiredRepos` of a worker say what is there for it,
  not what it is kept from. All secrets those setup commands need must be set from
  the start.
- **Answers at a gate.** Only an answer to the question that is open counts. The
  journal keeps it word for word, unmasked, with who gave it and through what; so
  don't put a secret in an answer. From the command line, "who" is the account
  the service runs under, if its environment names it. The agents get the answer in the same words, but it is an
  agent that reads it and picks the way on. `status` shows its choice and its reason
  after that, and `cancel` stops a task that took the wrong one.
- **A gate doesn't hold back an agent with a shell.** Whoever can run commands
  under your account can also run `answer`. Such commands of an agent are refused
  by default, so keep it so for a factory whose gates matter. The journal can't
  tell such an answer from yours.
- **What agents write is in the journal.** For a task with a blueprint, the last
  message of each turn is kept, up to 32 KiB, since later stages work from it.
  Values of the secrets that the definition declares are masked in it first. That
  can't know other secrets, such as one the agent read from a file, nor one that the agent
  splits up or encodes, nor a value of fewer than 4 characters. A choice from the list is kept even if it looks like a
  secret, since its words are those of the definition. So the journal's directory
  and files are readable by their owner only (0700 and 0600); a service that finds
  others changes them.
- **Loading a new build** into the running service: enter `:sync` in `beamtalk repl`
  at a moment when no turn is about to end. A turn that ends while the
  build is loading may not get into the journal, and then its prompt is sent
  again. Each task still ends once. Don't load the compiled files in another way,
  such as with `code:load_binary`: that skips the migration of what the running
  tasks hold, and they crash. If you can't tell when a turn ends, stop the
  service and start it with the new build.
  `:sync` doesn't load dependencies. If a new build changes one in
  `beamtalk.toml`, stop the service between turns and start it again. Open tasks
  go on; one that was held in between needs a retry.
- **Going back to an older build.** Files of tasks with a blueprint have format 2.
  A build from before blueprints doesn't start with one in the journal
  directory: finish or cancel those tasks, and move their files away first. All
  other files keep format 1.
- **Damaged journals.** Lines that can't be read are moved to
  `<task>.jsonl.corrupt`. If that is more than a last line that was cut off, they
  may have said that work was done, so the task is held: look at the file, then
  delete it and retry the task, or cancel it. A file that starts with an unknown
  format (its `v`) is left as it is, and `status` names it.
- **Skills** are written into the task's workspace directory, next to the
  checkouts and not into them, so they don't show in a checkout's `git status`:
  `.claude/skills` for Claude Code, `.agents/skills` for Codex. Each agent start
  writes them afresh.
- **Secrets.** Refer to a secret by name, as `${NAME}`. An agent gets those of its
  own worker. It can't have the name of a variable that programs need, such as
  `PATH` or `HOME`. It doesn't get any other secret that the definition declares,
  so a worker that needs one has to declare it too, also if that is the key its
  CLI signs in with. All of them are masked in the journal and the
  log, except values of fewer than 4 characters. What you type is not masked: a
  secret in a prompt or in an answer stays in the journal. Values written out in the
  `env` or `headers` of an MCP server are masked in the journal and the log. Those
  in its `args` are not: if the agent repeats one, it can end up in there.
- **An agent's environment** holds its worker's secrets and these variables of the
  service, if they are set: `PATH`, `HOME`, `LANG`, `LC_ALL`, `TERM`, `TMPDIR`,
  `TZ`, `USER`, `LOGNAME`, `SHELL`, `SSH_AUTH_SOCK`, `CLAUDE_CONFIG_DIR`,
  `CODEX_HOME`, `HTTPS_PROXY`, `HTTP_PROXY`, `ALL_PROXY` and `NO_PROXY` (also in
  lower case), `NODE_EXTRA_CA_CERTS`, `SSL_CERT_FILE` and `SSL_CERT_DIR`. Anything
  else that an agent or an MCP server needs goes under the worker's `secrets`,
  even if it is no secret, such as the settings for another API provider.
- **An agent can read files.** It runs as the service's user with that user's
  `HOME`, which is how Claude Code and Codex find their login. So it can read what
  lies in there, such as SSH keys and other logins, and any `.env` file that this
  user can read.
- **Setup commands and git** don't get the service's environment, only the
  secrets of the workers whose setup it is and these variables: `PATH`, `HOME`,
  `LANG`, `LC_ALL`, `TERM`, `TMPDIR`, `TZ`, `USER` and `SSH_AUTH_SOCK`. So a clone
  signs in with what git finds under `HOME`, such as a credential helper or an SSH
  key. A login never gets into the clone's `.git/config`.
- **Workspaces are never deleted.** Each task has its own under
  `<FACTORY_DATA>/workspaces`, and it stays after the task is over, whatever the
  outcome. Remove those you no longer need by hand.

### The dashboard

While the service runs, <http://127.0.0.1:8630/> lists its tasks with their
status, position and token usage, and has a form that starts a task. Each task
has a page with its runs, its tokens per stage and its journal. Turns in which an
agent chose the way on count as `(routing)`, not for a stage. The page of a
task that waits at a gate has the question in full and a form for the answer. An
answer from a page that shows an earlier question is refused: reload it. Apart
from that and from starting a task the pages only read. They show what the journal
holds, where secrets are masked already, and what `status` says of open tasks.

The same data is JSON, and programs can do there what the command line can:

| Request | What it does |
|---|---|
| `GET /api/service` | which service this is, and its problems |
| `GET /api/tasks?page=1` | the tasks, newest first, 25 to a page |
| `GET /api/tasks?open=true` | all open tasks, oldest first; with `&task=9f0914` the one that this part of its id names |
| `GET /api/tasks/<task>` | runs, stages and newest records; with `?after=12` the first records after number 12, and `more` if there are others |
| `GET /api/tasks/<task>/diff` | what was changed in the clones of its workspace, see below |
| `POST /api/tasks` | `{"prompt": "Fix the login page"}` starts a task; with `"ifNotOpen": true` only if no open one has the same text (409 and its `id` otherwise) |
| `POST /api/tasks/<task>/answer` | `{"gate": "signoff", "event": 8, "answer": "approved"}`; `event` is in the task's `gate` and says which question this answers |
| `POST /api/tasks/<task>/cancel` | stops and closes it |
| `POST /api/tasks/<task>/retry` | lets a held one go on |

`<task>` is the whole id. A POST needs `Content-Type: application/json` and a body,
if only `{}`:

```bash
curl -H 'Content-Type: application/json' -d '{"prompt":"Fix the login page"}' \
  http://127.0.0.1:8630/api/tasks
```

- **Token counts can be incomplete**, when an agent did not report on a turn.
  In the JSON, `usage` then has `"incomplete": true`, and its numbers are only what is known;
  they are `null` if nothing is. A later count that includes such a turn of
  another stage is listed under `(several stages)`.
- **What a token count covers.** For Claude Code it is all that the session used,
  subagents included. The parts are apart, since they cost very differently: `in`
  is input that was neither read from the cache nor written to it, `cache read` is
  usually the largest and the cheapest, and the total is the sum of all four. For
  Codex it is the total of its thread, which doesn't tell cached input apart. That,
  and turns that an older build of the factory recorded, is marked `cache not
  reported`; in the JSON the two cache figures are `null` then. Those older counts
  of Claude Code also lack its subagents.
- **At least** stands before a count of which something is missing, for example
  when Claude Code was killed in a turn: its totals can start again at zero then,
  and what that turn used isn't known.
- **The changes of a task** are the difference between each clone as it is now and
  the commit it started from, so new files and what the agent committed are in
  there. Files that `.gitignore` names are not, and a repository inside a clone,
  such as a submodule, is only named in `notShown`. A clone's `problem` says why
  something is missing. All `patch` texts together have at most 400,000 bytes
  (`truncated` says if one was cut), while `stat` lists up to 200 files. Secrets that the
  definition names are masked. The service doesn't use the git configuration of the
  clone, where an agent can enter programs to run, nor yours. For files kept in Git
  LFS it therefore shows a change where there is none. 404 also means that there is
  no workspace yet, or that an older build made it, which didn't record the commit.
- **When something can't be done**, the answer says what to do. 400: the request
  is wrong. 503 with `Retry-After`: not now, for example while the definition is
  loading. 504: no answer came, and it may have been done, so look before you try
  again.
- **Who can use it.** It listens on the loopback address only and has no login:
  every program and user on the machine can read it, the changes in the
  workspaces included, start, cancel and retry tasks and answer at a gate, and that includes an agent that is allowed to make HTTP requests. The
  journal says of such an answer only that it came through the dashboard or the JSON API. Turn it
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
- **Other web pages** can't use it through your browser: requests must name
  127.0.0.1 or localhost as `Host`, a POST from another origin is refused, the
  form needs its token and the API takes `application/json` only.
- **A port that is taken** doesn't stop the service. The log and `status` say
  so, and the dashboard appears once the port is free.

### On your own machine

- **Your personal skills come first.** In Claude Code a skill in your
  `~/.claude/skills` (or `$CLAUDE_CONFIG_DIR/skills`) replaces a worker's skill
  whose folder has the same name. The log then has a warning that names it. Only
  the folder names there are looked at. Codex offers the agent both.
- **Data inside a repository.** `FACTORY_DATA` is `.factory` in the directory
  the service starts in. If that is in a git repository, `git status` there shows
  one untracked directory, `.factory/`, with the journals, the workspaces and the
  skills in it. `git add .` would add it. Put `.factory/` into the repository's
  `.gitignore` or `.git/info/exclude`, or set `FACTORY_DATA` to a directory
  outside. (This repository ignores it.) An agent may then also find that
  repository's own skills, as both CLIs look in the parent directories up to the
  root of a repository.

## License

Apache-2.0 -- Copyright 2026 James Casey
