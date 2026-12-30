# Several factories in one Willow

A design for BT-7444, which also says how issues on GitHub and GitLab (BT-7446) fit in. Steps 1 and 2 are built; [factories.md](factories.md) says how to use them. The code was read at `31a5d13`; what was tried says so.

A **factory** here is one definition (`factory.yaml` and what is beside it) with the repositories that it works on.

## The short version

**Do you need a Willow per repository? Today yes, and it works badly. This design: one Willow, with a list of factories.**

**What you write.** Each repository keeps its own `factory.yaml` next to its code. On the server you write one list, once, and a
permissions file for each factory:

```yaml
# /etc/willow/factories.yaml
factories:
  beamtalk:
    definition: jamesc/beamtalk@main           # repository and branch
    path: factory                              # the folder in it
    permissions: beamtalk.yaml                 # beside this file
    issues: {team: BT}                         # which issues in Linear are for it
  shelf:
    definition: acme/shelf@main
    path: factory
    permissions: [packages.yaml, shelf.yaml]
    issues: {team: BT, project: Shelf}
```

**What you see.** One Home, one inbox, one list of tasks, one token limit. `willow start BT-1234` looks the issue up, finds the factory
by its project in Linear, and says which one it took. For an issue on GitHub or GitLab, `willow start acme/shelf#12`, its repository says it. If none or several fit, nothing starts and you are told what to enter. With one
factory everything looks as it does now.

**What is recommended**

1. One service that knows several definitions. Not a service for each repository.
2. Each factory has its own permissions file. It names the repositories that may be fetched and **the keys that the definition may name**. The
   second is missing today, also with one factory: a definition can name any key that the service has, apart from the tokens for pushing
   and for Linear. Tried: `willow check` accepts it. So this is the first step. It is small, and useful alone.
3. The server follows the protected branch of each repository by itself. A definition that can't be used is not taken. The one before stays.
4. What repositories have in common is a repository of its own, with `imports/` and `extends` of the Open Factory Spec.
5. **Put only repositories on one list that you trust alike, until agents run in containers (BT-7262).** Whoever can merge into one of them can
   get every key on that server: a definition starts programs, and so do the checks. The permissions stop mistakes, not somebody who
   wants to break out. A repository that you trust less gets a server of its own.

**What it costs.** Eight steps: two S, four M, two L. After the first two (S, L) two repositories run in one Willow, and you say
`--factory`. After the fourth it runs by itself on the server.

### What the owner decided

On 2026-12-29 the owner said yes to this design as recommended, beginning with the security gap (step 1). So:

1. **Until containers are ready, only repositories that are trusted alike go on one list.** `docs/server.md` says so once there is a list. A
   repository that is trusted less gets a server of its own.
2. **The server may take a new definition from a protected `main` by itself**, for each repository where the operator allows it with
   `follow: true`. Everywhere else it takes `willow-server update`, as today.
3. **The factory is found from the issue:** by its team, project or label in Linear, and by its repository on GitHub and GitLab. If it is
   unclear, Willow doesn't guess.
4. **A change to the common base reaches each repository through a pull request of its own.** Each repository names a commit of the base, so
   a mistake in the base doesn't stop all of them.
5. **Finding the factory and following `main` (steps 3 and 4) come before the common base (5 and 6).** Until then a definition can be copied.

---

## What was tried: two services side by side

On one machine, main at `31a5d13`, two definitions, a stand-in for the agent program.

| Tried | What happened |
|---|---|
| Two services from the same Willow folder, each with its own `FACTORY_DATA` and port | **The second doesn't start.** `beamtalk run .` says "is already running" and ends with 0. |
| Two copies of the Willow folder, own data, the same port | Both run. The second has no dashboard, and the `willow` command can't reach it without one. |
| Two copies, own data, own port | **Works.** |
| `willow status` with both running | Exit 2, "several factories are running", with a `--data` line for each. There is no view of both. |
| `willow start` with `--data`, or in the folder of a Willow copy | Reaches the right one. The folder of *your* repository isn't enough. |
| Task numbers | Both begin at 1. "Task 1" is two tasks. |
| Two services with the same data directory | The second ends with 1, and says why. |
| Memory | About 370 MB for each service that does nothing. |

Not tried, but read in the code: the token limits, `FACTORY_MAX_RUNS` and `FACTORY_MAX_CHECKS` hold for each service alone. So two services
run two checks at once, and each check may keep all cores busy. On a server a second one can't be set up: `server/willow-server` has fixed users,
folders, port and unit names.

So today it takes a copy of Willow, a port and `--data` for each repository, on a laptop only.

## What an operator writes

### The list

`FACTORY_LIST` names the file. On the server it is `/etc/willow/factories.yaml`. **Without it, `FACTORY_ROOT` and `FACTORY_PERMISSIONS`
mean what they mean now: one factory, without a name.** Both at once is an error at the start.

| Key | Meaning |
|---|---|
| the name | `[a-z0-9-]`. It is on pages, in commands and in the log. A new name is a new factory |
| `definition` | `[host:]owner/repository[@branch]`, the form that the spec has for `source` of an import; or a folder, beginning with `/` or `./`. Only `willow-server` fetches. A service that you start yourself takes folders only |
| `path` | the folder with `factory.yaml` in that repository. It is needed, and can't be a link or the root: a push that changes it always asks |
| `follow` | `true`: the server takes new commits of the branch by itself; without it, only with `update` |
| `permissions` | a file, or a list of files. In a list each top-level key of a later file replaces the whole key of an earlier one, as in the spec's `extends` of settings |
| `issues` | which issues are for it. In Linear: `team`, `project`, `label`. On GitHub and GitLab: nothing for its own repositories, or `repository` and `label`. A list if there are several; see [How a task finds its factory](#how-a-task-finds-its-factory) |
| `limits` | may be left out: `runs`, `tokensPerDay`, `tokensPerWeek` for this factory, below those for all |
| `formerly` | the name that this factory had before, so that its tasks and automations stay with it |
| `trackers` | beside `factories`: the key with which Willow finds the factory of an issue in Linear; see [Trackers and their keys](#trackers-and-their-keys) |
| `olderTasks` | beside `factories`: the factory that tasks and automations from before the list belong to |

The list is read when the service starts, as the permissions are. Changing it takes a restart. Open tasks go on after one, as they do today.
It lies where the permissions lie, and the same check applies: not in a definition, not in the data folder, not writable by others.

### Permissions for each factory

The file has the form of today, with two new keys. Workers are named without a factory in it, so with one file for all a `coder` with many rights
in one repository would have them in each.

```yaml
# /etc/willow/shelf.yaml
keys: {LINEAR_API_KEY: SHELF_LINEAR_READ}     # what the definition calls it: the variable it is in
reads: [acme/factory-base]                    # repositories besides those below `push`
push:
  acme/shelf:
    token: SHELF_TOKEN
    ask: false                                # the plan and the merge are asked, not each push
    askFor: [.github/]
```

- **`keys`** lists every name that the definition may have under `secrets`, in `auth` of a harness, for a runner or webhook, **and as `${NAME}` in
  `mcpServers`**. Any other name makes the definition refused, and the message says which. That includes `CLAUDE_CODE_OAUTH_TOKEN`: each agent of
  Claude Code has it without a declaration, so a definition could send it to an MCP server of its own.
- `keys: [NAME]` is short for the same name on both sides. With the long form two factories that share a base say the same name and get different
  values. The long form comes with step 2; one factory doesn't need it.
- **`reads`** lists what may be fetched: clones, and what skills, plugins and bases come from. It is asked before the cache is, since that would
  answer without asking the host. Today the definition alone decides, and each fetch uses the git login of the service. Tried: a definition
  that adds a second private repository passes `willow check`.
- **Tokens for pushing and for issues** can't be the variable behind a key or in `variables`, whichever factory they belong to.
- **The keys of all factories are masked** in what agents say, and **searched for** in what the service pushes and writes to pull requests and issues.
  That needs a list of its own: today a masked name is also taken from the agent's environment, which would sign out the other factories.
- **A repository can be below `push` in one factory only.** Otherwise the stricter of two files would mean nothing.
- **The folder of a definition is always in `askFor`** for the factory that pushes there, without being written.
- **With a list, a missing `keys` or `reads` means none.** Without a list it means what it does today, and `willow check` shows the line to add.
- **An agent's key for a tracker should only read.** Linear takes who writes with a person's key for that person, also when a label is set that starts a task.

### Which commit a definition is from

| Way | What speaks against it |
|---|---|
| A. By hand, with `willow-server update`, as today | Somebody has to log in after each merge. With ten repositories that is the main chore |
| **B. The server follows the branch** | Whoever can merge there decides what the factory does, within the permissions |
| C. As B, and a person says yes to each new commit in the inbox | The merge was that yes already. One more question for each change |

**B, with `follow: true` for each repository.** Who can merge can already run code on the server: the checks run the repository's own `Justfile`. What B adds
is that a definition is used minutes after the merge, with its setup commands, its MCP programs and its stages, up to taking out the question
about the plan. It can't widen the permissions, as those aren't in the repository.

- A timer runs `willow-server definitions` every five minutes. It fetches each branch, and puts a new commit into
  `/opt/willow/definitions/<name>/<commit>`: only the folder `path`, without git, owned by root. The service only reads there. So an agent can't change
  the copy, and a working copy never counts as a definition, also when a task works on the repository that the definition is from.
- **The bases that a definition imports lie beside it, in the same way.** Willow's own cache for imports is in the data folder, where agents can write.
  That is a risk for skills and plugins already, and would be a large one for stages.
- **It fetches with a token of its own** that can only read, from a file that only root can read. The service's git login is in a home folder
  that agents can change. A public repository needs none.
- Fetching and unpacking run as a user without rights, with a limit on size and time, and old commits are deleted. Root only moves the result. Today's `fetch`
  runs as root, takes the whole tree and keeps each commit; that is fine by hand, not every five minutes.
- It tries the new commit before it counts, and only then moves the link. No restart. `willow check --definition` isn't enough for that: it doesn't fetch imports, so a
  newer base would be refused for ever, and it asks the running service with its one set of permissions. It has to work without the service, with
  the permissions of one factory.
- If it is refused, the one before stays **and new tasks go on starting with it**. *Needs you* says: "shelf: the definition at `1a2b3c4` can't be
  used, so `9f8e7d6` still counts", and why. It goes away with the next good commit.
- A branch that was rewritten (the new commit doesn't have the old one behind it) isn't taken by itself. It needs `update`. For that the fetch needs the history without
  the files (`--filter=tree:0`; tried). With `--depth 1`, as today, each merge would look rewritten.
- `willow-server back --factory shelf` goes back one commit and **stays there** until `update --factory shelf`.
- **You say that the branch is protected, by writing `follow: true`.** `willow check` shows what GitHub or GitLab tells it about that. It can't know who holds
  which token, so it can only warn.
- The tools script (`scripts/setup-cloud.sh`) runs partly as root, so it stays with `update`, by hand, and for the one factory that `server.conf` names. Others get what
  mise finds in their `.tool-versions`.

## How a task finds its factory

| Way | What speaks against it |
|---|---|
| A. You always say it: `--factory shelf` | It has to be known and typed. Fine as the first step |
| **B. A rule: where the issue is, says it** | An issue in Linear without a project fits only a rule for the whole team |
| C. The foreman of a central factory decides | Costs tokens, can be wrong, and text in an issue could steer it to another repository |

**B, and A always goes first.** What says it depends on the tracker:

| | Linear | GitHub | GitLab |
|---|---|---|---|
| You enter | `willow start BT-1234` | `willow start acme/shelf#12` | `willow start gitlab.com:acme-gmbh/tools/depot#7` |
| or the address of the issue | yes | yes | yes |
| The factory is the one | whose rule has its team, project or label | that pushes to that repository | that pushes to that repository |
| What you write for that | `issues: {team: BT, project: Shelf}` | nothing | nothing |
| If the issues of several factories are in one place | a project or a label for each | `issues: {repository: acme/plans, label: shelf}` | the same, with the host in front |
| Willow has to ask the tracker first | for a project or label | only for a label | only for a label |

The order:

1. `--factory`, or the choice on the page.
2. If the text names one issue: the rules in the list, then the repository that the issue is in. A rule fits if all that it says is so. One with a label beats one with a project
   or repository, and that beats one with a team only. A repository is below `push` in one factory only, so without a rule there is never a choice.
3. If the text names no issue: the repository of the folder that you are in, if one factory pushes to it. There `'#12'` is enough for an issue (in quotes, as the shell takes `#` for a comment).
4. If there is one factory only, that one.

Without a host, `owner/repository#12` means the one repository of that name that a factory pushes to or has a rule for, on whichever host. If there are two, you are asked.

Otherwise nothing starts, and the exit code is 2:

```text
$ willow start BT-1234
1f0c…  (57)  shelf, stage plan          # its project is Shelf

$ willow start acme/crate#12
20d7…  (58)  crate, stage plan          # its repository

$ willow start BT-1240
willow: BT-1240 fits no factory: team BT, no project. Nothing was started. Say which:
  willow start --factory beamtalk BT-1240
  willow start --factory shelf BT-1240
```

- If the tracker has to be asked and doesn't answer, nothing is guessed: it says so, and `--factory` works.
- An issue that was moved to another repository gets a new number there. Willow doesn't follow that by itself: it says where the issue is now.
- Today the name of an issue is looked for as letters, a hyphen and a number. That also finds a `SHELF-2` in `acme/shelf-2#12` (tried with the same pattern). So the longer form has to be looked for first.
- The factory is written into the task when it starts, and never changes. If the issue moves to another project or repository, the task stays.
- "The same text is already open" compares the factory too.
- **Automations** belong to the factory whose definition has them, and run with its permissions. With a common base two have the same name, so the factory
  goes into the record of what started a task. Today the name alone decides whether a run is still open, and the second would never run.
- **The label that starts a task** works alike for all three trackers. For GitHub and GitLab it is looked for in the repositories of the factory. It starts a task only in the factory that the rule above finds. So two repositories with the same base and the same label don't
  both begin. An issue that fits none is listed under *Needs you*, once. Until that rule is built (step 3), a label may be in one factory only.
- Who can change the project of an issue can choose among your factories, agents with a writing key included. `people` holds for the label as today, and doesn't
  help against a program that has the key of one of them.
- **In a public repository anybody can write an issue.** So by default a label starts a task only if somebody set it who may write to the repository (BT-7446), and
  the text of the issue is material for the agents, not an order.

### Trackers and their keys

| Way | What speaks against it |
|---|---|
| A. All in each permissions file, as today | To find the factory, Willow has to ask before it knows whose key to take |
| B. One key for all, in the list | Then each factory can write to the issues of all others |
| **C. Once: a key that only reads, to find the factory. For each: the key that writes** | Two keys for Linear |

**C.** Once for all, in the list, and only if a rule in Linear has a project or a label:

```yaml
trackers:
  linear: {token: LINEAR_FIND_KEY}            # only reads, for the teams in the rules
```

GitHub and GitLab need nothing here: the name of the issue says the repository. For a rule with `repository` and `label`, the token of that factory reads the label.

For each factory, in its permissions, what the service may write to. The form is that of `push`:

```yaml
issues:
  linear: {token: LINEAR_WRITE_KEY, team: BT}
  acme/shelf: {token: SHELF_ISSUES}           # GitHub
  gitlab.com:acme-gmbh/tools/depot: {}        # GitLab; without `token`, the one below `push`
```

| Written | Once | For each factory |
|---|---|---|
| The key to find a factory in Linear | `trackers` in the list | |
| Which issues are for it | | `issues` in the list; nothing for issues in its own repository |
| Where the service may write, and with which token | | `issues` in the permissions |
| The address of a GitLab server of your own | in a permissions file that several name, as `packages.yaml` in the example | or in its own |
| How a field is kept that the tracker doesn't have, such as `priority: [P1, P2, P3]` as labels | the same | the same |
| `people`, whose label counts | the same | the same |
| The key with which an *agent* reads issues | | `keys`, and only if it reads them itself |

- **A factory writes to the issues that its rule finds, and to no others.** Today the team alone is the limit, so two factories with the same team could write to each other's issues.
- **One token for pushes and issues of a repository is enough** on GitHub and GitLab: the service has both anyway, and agents get neither. On GitLab the scope `api`, which a push needs already, covers issues. On
  GitHub the token needs the right to write issues as well. BT-7446 has to check both. Reading work items on GitLab is built: the entry `<host>:<path>` without a `token` uses the one below `push`, and
  `read_api` is enough for a token of its own.
- **Agents need no key** if the service gives them the text of the issue. That is what I suggest for GitHub and GitLab, as it is one key less that a program can read.
- The form of `priority:` and what else is kept as labels belongs to BT-7446. This design only says where it stands: in the permissions, since it decides which labels the service may set.

## What happens to running tasks

| What changes | Tasks that are open | New tasks |
|---|---|---|
| The definition | Keep their stages. The next agent has the new prompt and settings, as today | Have the new one |
| It can't be used | Go on with the one before | Start with the one before. Today, with a folder, none starts; that stays for folders |
| The first one can't be used, so there is none before | There are none | None starts in this factory. The others don't notice |
| It is taken off the list | After the restart: *Stuck*, "shelf isn't on the list. Put it back, or cancel the task." Nothing of it runs, no agent, no push, no look at its pull request | None |
| Its permissions file is wrong | The service doesn't start and names file and key, as today. `willow-server` tries it before a restart | |
| The name changes | Stay, if `formerly` has the old name. Otherwise as if taken off | Have the new name |

Taken off is strict on purpose: without an entry there are no permissions, and a task without permissions must do nothing.

**A task that waits for one in another factory** is told by that factory's token when the pull request is merged. If that factory is off the list, the waiting task
needs you and says so. Otherwise it would wait for ever.

**An agent program that isn't signed in** stops new agents for all today, whoever's key it was. With keys for each factory it has to stop only those with the same key.
Otherwise one wrong key in one definition stops all.

A wrong permissions file stops all factories. The alternative, starting without that one, would leave its tasks still with only a notice. At a restart
by hand an error is seen at once; at an automatic one the file hasn't changed.

## What you see

With one factory nothing changes: no name, no new column, the same JSON. This is what a list with two or more adds.

| Where | Two to ten factories |
|---|---|
| Home, Inbox, tasks | The same lists, all factories together. Each line has the name of its factory. A choice at the top shows one only |
| Task page | The name, and the commit of the definition |
| Start | A choice, *Find it from the issue* first |
| Setup | One line for each: name, repository, commit, *Working* or what is wrong. A click shows today's page for it |
| `willow status` | All tasks, with the name. Above them only the factories with a problem. `--factory` shows one |
| `willow factories` (new) | The lines of Setup |
| `willow inbox`, `tasks`, `start`, `check`, `budget` | Take `--factory`. `willow show 57` needs none, as numbers count through all |
| JSON | `factory` with each task, question and automation |
| A message to a phone (BT-7424) | The name in front |

`factory` as a word for people goes into [words.md](words.md) with step 2. Today *the service* is said for the program, which can stay.

## What is shared, and what isn't

| For all together | For each factory |
|---|---|
| Inbox, tasks, numbers, the full logs, missions | Definition, permissions, keys |
| `FACTORY_MAX_RUNS`, `FACTORY_MAX_CHECKS`, the token limits for a day and a week | The same as `limits`, if you want it |
| The login of the agent program, and so its usage limits | Which issues are for it, automations and their records |
| The user, the home folder, caches of tools | Working copies: each task has its own already |

Slots go to tasks in the order in which they ask. So a factory with ten tasks can keep one with one task waiting; `limits: {runs: 2}` prevents that.

## How far apart the factories are

**Without containers they aren't, for somebody who means it.** A definition starts programs: the setup commands of a runner, and MCP servers with a `command`. They run as
the user of the service, whatever the level of the agent ([README](../README.md), "What isn't covered"). So do the checks and what an agent with commands starts.

| Somebody wants, from factory B | By naming it in the definition, or by mistake | With a program, from B's definition, its code or its agent |
|---|---|---|
| a key of A | Stopped: `keys` | **Open.** It can read the environment of the service, which runs as the same user |
| the login of the agent program, which all share | Stopped: `${NAME}` in `mcpServers` counts as a key | **Open** |
| to read A's private repository | Stopped: `reads`, for clones, skills, plugins and bases | **Open.** The git login of the service, and A's working copies |
| to write to A's issues | Stopped: `issues` of B's file, and B's rule | **Open**, with A's token from the environment |
| to push to A's repository | Stopped: `push` of B's file | **Open**, with A's token from the environment |
| to answer A's questions, such as the one about a plan | Stopped | **Open**, through the dashboard's port on this machine |
| to change A's definition or permissions | Stopped | On the server stopped: they are root's, if bases are too. But it can merge with a token, if the branch isn't protected |
| to change what A's next check runs | Stopped | **Open.** Shared caches, `~/.gitconfig`, `~/.claude`, A's working copies |
| to start a task in A, or change what it is told | Stopped, if agents have keys for the tracker that only read | **Open**, with a writing key from the environment |
| to stop A | Stopped: `limits`, and a wrong key stops only those that use it | **Open**, it can end the service |

The right column is so today, within one factory. New is that it reaches from one repository to another. Who can only write the text of an issue has to talk an agent with commands into
it; the levels and the question about the plan stand in between, but they are no wall either.

A list of allowed setup commands and MCP programs in the permissions wouldn't change that: the checks run what the repository's `Justfile` says.

| Way to a wall | What speaks against it |
|---|---|
| **A. Containers, steps 7 to 9 of [containers.md](containers.md)** | Not done; step 7 alone is an L. An agent then sees its own working copy and its own keys. Setup commands, checks and MCP programs have to go in there too |
| B. A user of the system for each factory, in one service | Needs a helper with root to start agents, and all that for something that A makes unnecessary |
| C. A second Willow on the same server, with its own user, port and folders | Two inboxes and two limits. `willow-server` can't do it today: an M |
| D. A server of its own | Costs a server. Works today |

**A. Until then D, or C if you have such a repository now.** If containers never come, a list is right only for repositories that you trust alike. Two things stay with containers too:

- **Give each repository a token of its own** that reaches only it (a fine-grained one at GitHub, a project token at GitLab). `willow check` says if two
  factories name the same variable for pushing. That is allowed, since a small setup may want it.
- **Who can change the base can change what all agents are told and run**, once a repository takes the newer commit. Its branch needs the same protection.

## A task that needs two repositories

| Way | What speaks against it |
|---|---|
| **A. As today: a factory may have several repositories in its definition** | All its agents see all of them |
| **B. Two tasks, one in each factory, the second after the first is merged** | They can't be merged as one |
| C. One task that moves from one factory to another | Two permissions, two sets of keys and one working copy: the mix that this design avoids |

**A for repositories that always change together, B for the rest.** With one service, `--after` works across factories, as all tasks are in one log. A mission belongs
to one factory at first. In step 8 it names one for each task:

```yaml
tasks:
  api:
    factory: depot
    text: Add the field `size` to the answer.
  page:
    factory: shelf
    after: api
    text: Show the size.
```

This replaces `repository:` in [missions.md](missions.md#7-several-repositories) where the repositories have factories of their own.

## One service or several

| Way | What speaks against it |
|---|---|
| **A. One service, several definitions** | One crash or restart touches all. The most work in the code, see below |
| B. A service for each, and a page and a command over them | Limits for tokens and checks need a coordinator of their own. Ports, 370 MB and an update for each. No mission over two of them. With a user for each it would be a real wall |
| C. One definition with all repositories | Works today. But one set of stages, one permissions file and all keys in one place, and it doesn't lie next to the code |

**A.** What was asked for, one inbox and one limit, is what B has to build again. What A already has: tasks survive a crash of the service, and `FactoryStore`, which reads a
definition, can exist several times. What A gives up is the wall that B with a user for each would be, until containers are done. If you trust the
repositories so little that this decides it, B is right, and the common page is then what has to be built.

## What repositories have in common

| Way | What speaks against it |
|---|---|
| **A. `imports/` and `extends`, section 4.1 of the spec** | `ofs` has to learn it; today it refuses all but `skills` |
| B. Copy the files, and a check that says when they differ | Ten pull requests for each change, with the whole text in each |
| C. A base on the server that Willow lays under each definition | Our own invention. `factory.yaml` alone doesn't say what happens, and no other tool can read it |

**A.** From the spec: `extends` for settings, workers and the whole blueprint. Three points it leaves open, and what I suggest:

- **Checks of its own for each package.** An import can't fill in `x-willow`, so not the exit checks either. Suggestion: the base says `just ci`, and each
  repository says in its `Justfile` what that is. That needs no new key. A repository with other *stages* writes its own blueprint and takes only the
  workers and settings from the base.
- **Where a shared blueprint lies.** The spec names only `settings/<name>.yaml`. Suggestion: `blueprints/<name>.yaml`.
- **How permissions name an imported worker.** The spec calls it `@base/coder`, and so should they; today such a name isn't allowed there. A file
  `workers/@base/coder/worker.md` in the repository replaces the imported worker in place, with other MCP servers for example. It then counts as the repository's own: Willow
  refuses it unless the permissions have `overrides: true` for that name.

A base is taken at a full commit, as skills are today. It gets no rights by that: the keys and repositories of the factory that uses it count.

## Examples

All were checked with the spec's schemas. Two were also checked with `willow check --definition` of today: the one on GitLab, and the base written out as one definition.
That says that they can be loaded. No task was run with them. `your-model` stands for the name of a model.

### Beamtalk

Its definition, [`factory/`](https://github.com/jamesc/beamtalk/tree/main/factory) in its repository, **stays as it is**. Its permissions get two lines:

```yaml
# /etc/willow/beamtalk.yaml, added to what is there
keys: [LINEAR_API_KEY]
reads: []
```

### Two small packages with the same base

The names are made up. **The base**, a repository `acme/factory-base`:


`acme/factory-base: settings/common.yaml`

```yaml
workerDefaults:
  harness: {type: claude-code, model: your-model}
```


`acme/factory-base: workers/foreman/worker.md`

```markdown
---
workerRole: foreman
description: Checks each result and picks the next stage
---
You lead the work on one task. Read each result before it counts.
```


`acme/factory-base: workers/planner/worker.md`

```markdown
---
description: Finds out what has to change
---
You read the code and write a plan. You change nothing.
```


`acme/factory-base: workers/coder/worker.md`

```markdown
---
description: Writes the code
---
You write code and tests, and commit. You never push.
```


`acme/factory-base: workers/reviewer/worker.md`

```markdown
---
description: Looks for mistakes
---
You look for mistakes in a pull request. You change nothing.
```


`acme/factory-base: workers/publisher/worker.md`

```markdown
---
description: The service, which pushes
harness: {type: factory-push}
---
The service pushes the branch.
```


`acme/factory-base: blueprints/package.yaml`

```yaml
worker: foreman
start: {to: plan}
stages:
  plan:
    worker: planner
    prompt: Find out what has to change and how to test it. Change nothing.
    outputs: The cause or the design, the files, the tests to write, and each open question.
    to:
      - stage: approve
        when: There is something to change.
        x-willow: {result: planned}
      - stage: end
        when: There is nothing to change.
        x-willow: {result: nothing-to-do}
    x-willow: {checkAs: plan}

  approve:
    worker: planner
    prompt: Repeat the plan in full.
    gates:
      go:
        when: Always. A person says yes to each plan.
        prompt: Is this the right plan?
        outputs: Yes, or what has to be different, or that the task is dropped.
        x-willow: {buttons: ["Yes, go ahead.", Drop the task.]}
    to:
      - stage: build
        when: The answer is yes.
        x-willow: {result: approved, onlyAfter: go}
      - stage: plan
        when: Something has to be different.
        x-willow: {result: changes, onlyAfter: go}
      - stage: end
        when: The task is dropped.
        x-willow: {result: dropped, onlyAfter: go}
    x-willow: {checkAs: text}

  build:
    worker: coder
    prompt: Carry out the plan with tests, and commit it. Don't push.
    to:
      - stage: open
        when: It is done and committed.
        x-willow: {result: done}
    x-willow:
      checkAs: commits
      entryChecks: [just build]
      exitChecks:
        - {run: just ci, timeout: 30m}

  open:
    worker: publisher
    prompt: Push the branch, and open the pull request if there is none yet.
    to:
      - stage: review
        when: It was pushed.
        x-willow: {result: pushed}
      - stage: end
        when: You want no pull request.
        x-willow: {result: declined}
      - stage: build
        when: It was not pushed, as something has to change first.
        x-willow: {result: not-pushed}

  review:
    worker: reviewer
    prompt: Look for mistakes in the commits of the pull request. Change nothing.
    to:
      - stage: merge
        when: There is no mistake that has to be fixed.
        x-willow: {result: good}
      - stage: build
        when: There is a mistake that has to be fixed.
        x-willow: {result: needs-changes, returnsFindings: true}
      - stage: end
        when: The pull request is merged.
        x-willow: {asSoonAs: merged}
    x-willow:
      checkAs: findings
      exitChecks:
        - waitFor: [pipeline, review, no-conflict]
          otherwise: build
          timeout: 72h

  merge:
    worker: reviewer
    prompt: Say in a few lines what the pull request changes and what was checked.
    gates:
      merged:
        when: Always. A person merges.
        prompt: Merge the pull request, or say what has to change.
        outputs: What has to change, or that it is dropped.
        x-willow: {buttons: [The pull request is dropped.]}
    to:
      - stage: build
        when: Something has to change.
        x-willow: {result: changes, onlyAfter: merged}
      - stage: end
        when: The pull request is dropped.
        x-willow: {result: dropped, onlyAfter: merged}
      - stage: end
        when: The pull request is merged.
        x-willow: {asSoonAs: merged}
    x-willow: {checkAs: text}
```


Once the approval of BT-7420 (pull request 288) is in, `approve` and `merge` can get shorter with it.

**The first package** has two files:


`acme/shelf: factory/imports/base.yaml`

```yaml
source: acme/factory-base@4b1d0c6a7e2f93855d0e6b1fa27c4498e3d15a60
settings: {include: [common]}
workers: {include: [foreman, planner, coder, reviewer, publisher]}
blueprints: {include: [package]}
```


`acme/shelf: factory/factory.yaml`

```yaml
schemaVersion: "0.2.0"
name: shelf
repositories:
  - {owner: acme, name: shelf}
extends: base/common
blueprint:
  extends: base/package
```


**The second** has a coder that needs one key more:


`acme/crate: factory/imports/base.yaml`

```yaml
source: acme/factory-base@4b1d0c6a7e2f93855d0e6b1fa27c4498e3d15a60
settings: {include: [common]}
workers: {include: [foreman, planner, coder, reviewer, publisher]}
blueprints: {include: [package]}
```


`acme/crate: factory/factory.yaml`

```yaml
schemaVersion: "0.2.0"
name: crate
repositories:
  - {owner: acme, name: crate}
extends: base/common
blueprint:
  extends: base/package
  workers: {coder: coder}
```


`acme/crate: factory/workers/coder/worker.md`

```markdown
---
extends: base/coder
secrets: [INDEX_TOKEN]   # its tests read a private index
---
```


**The permissions**: what both have in common, and a file for each.

```yaml
# /etc/willow/packages.yaml
default: {level: read}
workers:
  "@base/coder":
    level: commands
    commands: [just *, git add *, git commit *, git status *, git log *, git diff *, git show *,
               git fetch *, git merge *]
  coder:
    level: commands
    commands: [just *, git add *, git commit *, git status *, git log *, git diff *, git show *,
               git fetch *, git merge *]
  "@base/reviewer":
    level: read
    commands: [git status *, git log *, git diff *, git show *]
reads: [acme/factory-base]
issues:
  linear: {token: LINEAR_WRITE_KEY, team: BT}
```

```yaml
# /etc/willow/shelf.yaml
keys: []
push:
  acme/shelf: {token: SHELF_TOKEN, ask: false, askFor: [.github/, Justfile]}
```

```yaml
# /etc/willow/crate.yaml
keys: {INDEX_TOKEN: CRATE_INDEX_TOKEN}
push:
  acme/crate: {token: CRATE_TOKEN, ask: false, askFor: [.github/, Justfile]}
```

`willow check` says today if the permissions name an agent that the definition doesn't have. With a file for several factories it says so only if none of them has it.

### A repository on GitLab

No base, so all is in one place. Today's Willow can use this one.


`gitlab.com:acme-gmbh/tools/depot: factory/factory.yaml`

```yaml
schemaVersion: "0.2.0"
name: depot
repositories:
  - {owner: acme-gmbh/tools, name: depot, codeForge: gitlab.com}
workerDefaults:
  harness: {type: claude-code, model: your-model}
blueprint:
  worker: foreman
  start: {to: plan}
  stages:
    plan:
      worker: planner
      prompt: Find out what has to change and how to test it. Change nothing.
      outputs: The cause or the design, the files, the tests to write, and each open question.
      to:
        - stage: approve
          when: There is something to change.
          x-willow: {result: planned}
        - stage: end
          when: There is nothing to change.
          x-willow: {result: nothing-to-do}
      x-willow: {checkAs: plan}

    approve:
      worker: planner
      prompt: Repeat the plan in full.
      gates:
        go:
          when: Always. A person says yes to each plan.
          prompt: Is this the right plan?
          outputs: Yes, or what has to be different, or that the task is dropped.
          x-willow: {buttons: ["Yes, go ahead.", Drop the task.]}
      to:
        - stage: build
          when: The answer is yes.
          x-willow: {result: approved, onlyAfter: go}
        - stage: plan
          when: Something has to be different.
          x-willow: {result: changes, onlyAfter: go}
        - stage: end
          when: The task is dropped.
          x-willow: {result: dropped, onlyAfter: go}
      x-willow: {checkAs: text}

    build:
      worker: coder
      prompt: Carry out the plan with tests, and commit it. Don't push.
      to:
        - stage: open
          when: It is done and committed.
          x-willow: {result: done}
      x-willow:
        checkAs: commits
        entryChecks: [just build]
        exitChecks:
          - {run: just ci, timeout: 30m}

    open:
      worker: publisher
      prompt: Push the branch, and open the pull request if there is none yet.
      to:
        - stage: review
          when: It was pushed.
          x-willow: {result: pushed}
        - stage: end
          when: You want no pull request.
          x-willow: {result: declined}
        - stage: build
          when: It was not pushed, as something has to change first.
          x-willow: {result: not-pushed}

    review:
      worker: reviewer
      prompt: Look for mistakes in the commits of the pull request. Change nothing.
      to:
        - stage: merge
          when: There is no mistake that has to be fixed.
          x-willow: {result: good}
        - stage: build
          when: There is a mistake that has to be fixed.
          x-willow: {result: needs-changes, returnsFindings: true}
        - stage: end
          when: The pull request is merged.
          x-willow: {asSoonAs: merged}
      x-willow:
        checkAs: findings
        exitChecks:
          - waitFor: [pipeline, review, no-conflict]
            otherwise: build
            timeout: 72h

    merge:
      worker: reviewer
      prompt: Say in a few lines what the pull request changes and what was checked.
      gates:
        merged:
          when: Always. A person merges.
          prompt: Merge the pull request, or say what has to change.
          outputs: What has to change, or that it is dropped.
          x-willow: {buttons: [The pull request is dropped.]}
      to:
        - stage: build
          when: Something has to change.
          x-willow: {result: changes, onlyAfter: merged}
        - stage: end
          when: The pull request is dropped.
          x-willow: {result: dropped, onlyAfter: merged}
        - stage: end
          when: The pull request is merged.
          x-willow: {asSoonAs: merged}
      x-willow: {checkAs: text}
```


Its `workers` are those of the base above. The permissions:

```yaml
# /etc/willow/depot.yaml
keys: []
reads: []
default: {level: read}
workers:
  coder:
    level: commands
    commands: [just *, git add *, git commit *, git status *, git log *, git diff *, git show *,
               git fetch *, git merge *]
  reviewer:
    level: read
    commands: [git status *, git log *, git diff *, git show *]
push:
  gitlab.com:acme-gmbh/tools/depot:
    token: DEPOT_TOKEN
    ask: false
    askFor: [.gitlab-ci.yml, Justfile]
issues:
  gitlab.com:acme-gmbh/tools/depot: {}
```

### The whole list

```yaml
# /etc/willow/factories.yaml
factories:
  beamtalk:
    definition: jamesc/beamtalk@main
    follow: true
    path: factory
    permissions: beamtalk.yaml
    issues: {team: BT}
  shelf:
    definition: acme/shelf@main
    follow: true
    path: factory
    permissions: [packages.yaml, shelf.yaml]
    issues: {team: BT, project: Shelf}
  crate:
    definition: acme/crate@main
    follow: true
    path: factory
    permissions: [packages.yaml, crate.yaml]
    issues: {team: BT, project: Crate}
    limits: {runs: 1}
  depot:
    definition: gitlab.com:acme-gmbh/tools/depot@main
    path: factory
    permissions: depot.yaml          # no rule: its issues are in its own repository
trackers:
  linear: {token: LINEAR_FIND_KEY}
olderTasks: beamtalk
```

## From today's installations

**A laptop:** nothing to do. Without `FACTORY_LIST` all is as before, and no record gets a new form.

**The server:** nothing to do either. `willow-server update` keeps one factory from `server.conf`. `sudo willow-server factories add shelf acme/shelf` makes
the list: it writes the present factory into it as `beamtalk`, with its permissions file where it is and `olderTasks: beamtalk`, and takes `FACTORY_ROOT` out of `factory.env`. Then comes the
new one, with a permissions file to fill in. It asks for its keys, checks all, and restarts. It takes everything back if the service doesn't start.

**Tasks and automations from before** have no factory in their records. They belong to `olderTasks`, also what was switched off and which labels were seen. If that is
missing and there are such tasks, the service doesn't start and shows the line. It isn't guessed, as a wrong guess gives a task another repository's permissions.

**Going back to an older build** gets harder in two places:

- **Once `keys` or `reads` is in a permissions file** (step 1): a build before that refuses the file. Take the lines out first. `willow-server back` says so.
- **Once there is a list:** tasks of a named factory have a newer format, so an older build doesn't start at all while such a file is in the journal, finished tasks included. That is wanted,
  as it would run them in the wrong factory. To go back, enter `willow-server factories off`: it needs all tasks since then to be over, moves their logs aside, and
  restores `factory.env`. `back` refuses until then.
- The backup and the clean-up of old versions know one definition and one permissions file today. Both must know the list before `factories add` is there.

## What it costs in the code

Counted in `src` without comments:

| What assumes one | Lines | Files | What happens to it |
|---|---|---|---|
| `settings permissions` | 47 | 21 | 20 lines in 11 files belong to a task and **stay**: the dispatcher gives each task the settings of its factory. 27 in 10 files change |
| the store of the definition | 25 | 9 | 1 is the task's and stays. The rest asks for the store of a factory |
| `settings forges`, made from the permissions | 9 | 6 | as the permissions |
| `settings root` | 8 | 7 | as the permissions |
| the name `#factory_store` | 8 | 5 | one name for each factory, made from the list. These lines are also in the 25 |
| the name `#factory_automations` | 4 | 3 | one actor and one file for each factory |
| what finds a run of an automation by its name | 3 places | 3 | compare the factory too |
| the pause without a sign-in | 1 class | 1 | by agent program and key |
| `server/willow-server` | 1444 | 1 | one repository, one folder, one permissions file; also in the backup and the clean-up |

What needs nothing: the lock, the working copies, the token budget, the limits for runs and checks. They are one for all. `FactoryStore` can already exist several times.

| # | Step | Size | What you have then |
|---|---|---|---|
| 1, done | `keys` as a list of names, and `reads`, checked when a definition loads; `willow check` shows the lines to add. See [What the definition may use](../README.md#what-the-definition-may-use) | S | One factory whose definition can't name a key or repository that you didn't give it |
| 2, done | The list with folders; a store, settings and automations for each; `factory` in the task; `--factory`; the long form of `keys`; masks over all; waiting for a task of another factory; the pause by key; the name on pages and in commands. A label in two factories is refused, a mission has one factory | L | Two repositories in one Willow, one inbox, one limit |
| 3 | The factory from the issue, the label or your folder; `trackers` | M | `willow start BT-1234`, and `willow start acme/shelf#12` starts in the right factory. Reading and writing issues there comes with BT-7446 |
| 4 | The server: `factories add` and `off`, a check without the service, the timer, a token to fetch with, `back` for each, backup | L | It runs by itself with several repositories |
| 5 | `ofs`: `extends` for settings and workers. Willow: fetch them, beside the definition on the server | M | A common base for agents |
| 6 | `ofs`: `blueprint.extends`, with `workers`, `staffing` and `gateOverrides` | M | A package's definition is two short files |
| 7 | `limits` for each factory | S | A busy repository doesn't hold up the others |
| 8 | A factory for each task of a mission | M | A change over two repositories in one mission |

- 1 needs nothing. 3, 4, 7 and 8 need 2. 5 and 6 help with one factory too; on the server they need the part of 4 that fetches beside the definition.
- BT-7446 (issues on GitHub and GitLab) needs none of these steps, and none of them needs it. Both change `issues` in the permissions, so its first part, the places outside `src/tracker` that name
  Linear, should be in before step 3.
- Step 2 is large because a half of it can't be used. It can be two pull requests: first the dispatcher gives each task its settings and store, with one factory and
  no change to see; then the list.
- Steps 2 and later wait for BT-7315 and BT-7420, which change `Task`, `Dispatcher` and the journal. BT-7417 changes the texts of 141 files, so
  pages come after it. Step 1 touches the permissions and the check of a definition only.
- The sizes are estimates, seen against each other: L is more than twice an M.

## What stays open

An independent review doubted the design and tried to break out of one factory into another, by reading the code. Its findings are worked in. These points stay:

- **There is no wall before containers.** The owner decided what goes for until then (point 1 of the decisions); this design doesn't solve it.
- **What GitHub and GitLab tell a token with few rights about the protection of a branch** wasn't tried.
- **Claude Code and `${NAME}` in `mcpServers`** was tried with version 2.1.358. It puts in the value of any variable that the agent has, also of one in the default of another,
  `${OTHER:-${NAME}}`. For an MCP server with an address that version leaves out `CLAUDE_CODE_OAUTH_TOKEN` by itself, and doesn't pass it on to MCP programs. An earlier or later one
  may do otherwise, so the name counts as a key like any other. It also gives a hook in the head of a skill the variables of its `allowedEnvVars`; `keys` holds for those too.
- **The counts are from before pull requests 283, 285 and 286**, which are merged by now. 276, 284, 287 and 288 are still open. Count again before step 2, above all in
  `Task` and `Dispatcher`.
- **What a token needs for issues on GitHub and GitLab** wasn't tried; that is for BT-7446. This part was added after the independent review, which didn't see it.
- **The places that the spec leaves open** (where a shared blueprint lies) should be asked there before step 6.
- **Whether the `limits` of a factory need tokens at all**, or `runs` is enough, shows when two factories have run for a while.
