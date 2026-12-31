# Writing `factory.yaml`

A definition says which stages a task goes through, and what has to be true before it goes on. It is the
file `factory.yaml`, with a directory `workers` beside it that has a `worker.md` for each agent. The format is the Open Factory
Spec. Whatever only Willow knows stands under `x-willow`, and other tools ignore it.

`willow check` says what is wrong in a definition, and where.

## The smallest one

One agent, one command. The task is over once `just test` has passed. If it fails, the agent gets the output and goes on.

```yaml
schemaVersion: "0.2.0"
name: smallest
repositories:
  - {owner: acme, name: shelf}
workerDefaults:
  harness: {type: claude-code, model: sonnet}
blueprint:
  worker: foreman
  start: {to: work}
  stages:
    work:
      worker: foreman
      prompt: Do what the task says, with tests, and commit it.
      x-willow:
        exitChecks:
          - {name: Unit tests, run: just test}
      to: end
```

The commit stays in the working copy of the task, as nothing here pushes it.

## The parts of a stage

This is also their order in time. A stage has only those that it needs.

| Part | Key | What happens |
|---|---|---|
| Entry checks | `entryChecks` | Commands that have to pass before the work begins. If one fails, the agent finds out why first. |
| Work | `worker`, `prompt` | The agent does what the prompt says. `outputs` says what it hands on. |
| Questions | `gates` with `when` | The agent asks you if it finds that the `when` is so. |
| Exit checks | `checkAs`, `exitChecks` | All that has to be right before the task moves on: [who checks what](#exit-checks-and-approval). |
| Approval | `approvals` | Willow always asks you, after everything else, whether the task may go on. |

`to` says where the task goes next. `end` ends it.

### Exit checks and approval

Before a task leaves a stage, these are looked at one after the other. The pages show them as one list, *Exit checks*:

| Who | What has to be right | Key |
|---|---|---|
| the foreman | the agent's result, after Willow has looked at what needs no judgement | `checkAs`; `foremanAlsoChecks` adds a question |
| a command | it passes | `run` under `exitChecks` |
| Willow | the issue, or the titles of the commits | `issue` and `commits` under `exitChecks` |
| GitHub or GitLab | the pipeline, conflicts, reviews, approvals and other rules of the host | [`waitFor`](#what-the-pull-request-has-to-have) under `exitChecks` |

The commands always run before the waits, wherever they stand in the file. Among themselves both keep the order of the file.

**An approval on GitHub or GitLab is an exit check,** like the pipeline: the rules of the project say who has to approve and how many, and Willow only looks
whether it is there. The same holds for a review by a person that a stage waits for.

**Approval** is only what Willow itself asks, with [`approvals`](#approvals). It comes after all exit checks.

A stage of an agent without `checkAs` and `exitChecks` has none: nobody checks its result, not even the foreman.

### Which check goes where

| Check | Where | Why |
|---|---|---|
| a short one: the build, the linter, the tests of what was changed | `exitChecks` | It runs again after each fix, and the agent waits for it. |
| the long one, such as all tests | in the `prompt`, for the agent to run once before it is done, and in the CI of the pull request, with `pipeline` in `waitFor` of the stage that waits | CI runs it anyway, and has the last word before the merge. |
| the long one in a project without CI | `exitChecks`, with a `timeout` that is long enough | Nothing else would run it. |
| whether the branch builds at all | `entryChecks` | The agent hears of it before it looks for the cause in its own work. |

What an agent says about a check never counts as a pass. If a check failed by chance, the agent can say so, and it runs once more. If it fails again
without a new commit, the task needs you.

### A name for a check

```yaml
exitChecks:
  - {name: Unit tests, run: just test, timeout: 20m}
  - {name: Linter, run: just lint}
  - just build
```

`name` is optional. With it, the pages, `willow status` and your phone say *Unit tests failed* and not the command, which is one click away. The agent
always gets the command too.

- **Where:** in `entryChecks`, `exitChecks` and `updateBranch`, and in the `checks` of a verdict in [the older form](#the-older-form).
- **What it can be:** one line of at most 60 characters: letters, digits, spaces and `. , : ; ( ) / + & ' # % @ = _ -`, with a letter or digit first.
- **Two checks of a stage can't have the same one,** unless they are the same command in the same repository, before the work and after it.
  `willow check --definition <folder>` says so.
- **The jobs of a pipeline** keep the names that GitHub or GitLab give them.
- **A task that is open** goes on with the names that it began with.
- **An older Willow refuses `name`,** and the definition with it. Update Willow first, then add names.

### One conversation for several tries

If work comes back to a stage, a new agent begins, which has to look at everything again. With `session`, the agent goes on with its conversation from the last
try, so it still knows why it did something:

```yaml
    build:
      worker: coder
      prompt: Do what the issue says, and commit it.
      x-willow: {session: author}
```

- **The word** can be any. All stages with the same one share one conversation.
- **One worker:** they need the same `worker`. `willow check` refuses another one, as an agent that may do more would then go on with text by others that the
  first one has read. `foreman`, and a stage whose results are checked with `checkAs: findings`, can't have a `session`.
- **What the agent may do** is worked out anew at each try. It takes only what it remembers with it, no permission.
- **A new conversation begins** if the last one had more than 200,000 tokens, if the worker has another agent program now, and if that program can't resume it.
  Nothing else is lost then: each prompt says all that the agent needs. The page of the task says which of them it was.
- **After a restart** of the service it goes on in the same way.
- **A task that is under way** keeps the stages it began with, so `session` counts for new tasks only.

## With a pull request and a review

The foreman reads each result before it counts, so it does no stage itself. Willow pushes, not an agent.

```yaml
schemaVersion: "0.2.0"
name: reviewed
repositories:
  - {owner: acme, name: shelf}
workerDefaults:
  harness: {type: claude-code, model: sonnet}
blueprint:
  worker: foreman
  start: {to: build}
  stages:
    build:
      worker: coder
      prompt: Do what the task says, with tests, and commit it. Don't push.
      gates:
        unclear:
          when: The task can be read in two ways.
          prompt: What is meant?
          outputs: The answer, or that the task is dropped.
          x-willow:
            buttons: [Drop the task.]
      to:
        - stage: open
          when: It is done and committed.
          x-willow: {result: done}
        - stage: end
          when: You drop the task.
          x-willow: {result: dropped, onlyAfter: unclear}
      x-willow:
        checkAs: commits
        foremanAlsoChecks: Is there a test for each thing that changed?
        entryChecks:
          - {name: Build, run: just build}
        exitChecks:
          - {name: Unit tests, run: just test, timeout: 20m}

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
        - stage: end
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
            updateBranch: {name: Build, run: just build}
```

`publisher` has the harness `factory-push`. What it may push to, and whether you are asked before, is in the
[permissions](../README.md#pushing-finished-work), as are the commands that a check may run.

### Results

A result is the name of a way in `to`. The agent picks one of them, or asks one of the questions. It can always say `stuck`, and then the
task needs you. If one stage of an agent has results, each stage that the same task can come to needs them.

- **`onlyAfter`** closes a way until you have answered that question. With a list, an answer to any of them opens it.
- **`asSoonAs: merged`** is a way that Willow takes itself, once the pull request is merged. The stage needs a check that waits for the pull request, or a question that
  is open meanwhile.
- **`returnsFindings: true`** marks the result that hands back mistakes. A stage with `checkAs: findings` has exactly one result with it, and
  exactly one other that the agent can give without asking you. If the foreman finds that a mistake is none, Willow changes the one into the other.
- **A stage that pushes** has the results `pushed`, `declined` and `not-pushed`. Willow picks them. If a stage can be [skipped](#skipping-a-stage), it also has `was-needed`.
- **A stage that merges** has the results `merged` and `not-merged`. Willow picks these too.
- **A stage with stages of its own** takes over the result of its last one. Its ways say where each leads. If it has only one way,
  such as `to: end`, each leads there.
- **One way without a `result`** at such a stage takes each result that no other way names, and a part that ends without one, as a wait does. A result that sends the work back needs its own way:
  the one with `returnsFindings`, the one that an `otherwise` names, `not-merged` and `not-pushed`. Else Willow refuses the file.
- **`otherwise` can name a result** of the same stage in place of a stage. With `otherwise: needs-changes` a check that fails takes the way with that result. So a part that waits for the pull request
  can send the work [back out of its stage](#five-stages).

<a id="changing-the-issue-in-linear"></a>

### Changing the issue

`updateIssue` on a way with a `result` says what Willow changes on the task's issue before the work goes on:

```yaml
      to:
        - stage: plan
          when: The work can be planned.
          x-willow: {result: clear, updateIssue: status-and-labels}
        - stage: end
          when: You say yes to the duplicate.
          x-willow: {result: is-duplicate, onlyAfter: maybe-duplicate, updateIssue: close-as-duplicate}
```

- **`status-and-labels`** sets what the agent of the stage proposes. Willow tells it in which form. If the operator allows it, a priority and an assignee
  are set too, on an issue that has none.
- **`close-as-duplicate`** needs `onlyAfter` with one question, and your yes there: *yes*, *approved*, or a button that begins with *Yes*.
- **`add-comment`** writes what the stage hands on as a comment, with your answers. A new one replaces the old. An earlier stage has to
  have a way with one of the other two, as its proposal says which issue the task is about.

This works for issues in Linear and on GitHub, and for work items on GitLab. On GitHub and GitLab `add-comment` does nothing, as Willow
can save an approved plan there without it: on [GitHub](../README.md#a-task-about-an-issue-on-github) with `plan: true`, on [GitLab](../README.md#what-willow-writes-to-work-items) unless you turn it off.

Willow does this itself, as a short stage such as `plan-issue` on the task's page. If the issue can't be changed, that page says so, and the task goes on. It needs the
same [permission](../README.md#writing-to-the-tasks-issue) as a stage that writes to the issue, or `update: true` for [a repository on GitHub](../README.md#a-task-about-an-issue-on-github) or [a project on GitLab](../README.md#what-willow-writes-to-work-items). No agent can be named `willow` then.
To have the status follow the stages, use [`status`](#the-status-of-the-issue-by-stage). To say which labels an agent may pick, use
[`labels`](#the-labels-of-the-issue).

### The status of the issue by stage

`status` on a stage says which status the task's issue has while that stage runs. Willow sets it when the task comes to the stage. No agent
has a part in it.

```yaml
  stages:
    plan:
      x-willow: {status: Planning}
    build:
      x-willow: {status: In progress}
    verify:
      x-willow: {status: In review}
```

- **The names** are those of your Linear team, GitLab project or GitHub repository. Upper and lower case don't matter. On GitLab it is the name of a label if
  [labels stand for the status](../README.md#what-willow-writes-to-work-items), such as `"status::doing"`.
  On GitHub they are *Draft*, *Backlog*, *Todo*, *In progress* and *In review*, or [labels](../README.md#a-task-about-an-issue-on-github) where the repository has no status.
- **`willow check`** names a status that the Linear team or GitLab project doesn't have. For GitHub it doesn't look yet. The Setup
  page shows the status of each stage.
- **If the work goes back**, from `verify` to `build`, the issue is *In progress* again.
- **A stage without `status`** leaves the status as it is. A part without one has that of the stage around it. A skipped stage sets nothing.
- **If somebody changes the status** while the task runs, or closes the issue, Willow leaves it alone for the rest of the task. The task's page says so,
  and who it was. With GitLab's or GitHub's own status it only says *someone*.
  If it is the very status that the next stage names, Willow can't tell that from its own change and goes on.
- **If the task is cancelled**, or you end it at an approval or by a no to the push, the issue gets the status back that it had before. That too only
  if nobody has changed it since.
- **A status that closes the issue** can't be set here. The merge does that.
- **If it can't be set**, the task goes on, and its page says why. If the issue tracker can't be reached, Willow tries again for about
  half a minute, and then begins the stage. It doesn't come back to this status: the next stage with a `status` sets its own.
- **Which issue it is:** the one that a stage with `updateIssue` names. Until then, or without such a stage, it is the one in the text of the task:
  - Without `updateIssue`, if the text names only one.
  - With `updateIssue`, if the first line is only the name or address, such as `ENG-7` or *Work on ENG-7.*
- **A task without an issue** has no status to set. If Willow creates one for it, that gets the status at once.
- **Several tasks about one issue:** once a second task sets the status, the first one leaves it alone. If one of them is
  cancelled and its status is still there, the issue gets the earlier status back, although the other task goes on.

With `status` on any stage, Willow no longer asks an agent for a status at `updateIssue`. Labels and priority stay as they are there. It needs the same
[permission](../README.md#writing-to-the-tasks-issue) as `updateIssue`.

A task keeps the stages that it began with. So a `status` that you add counts for tasks that start afterwards.

Linear can't be told to change a status only if it is still the same. Willow looks right before it writes. If somebody moves the card in that moment, Willow's status
replaces theirs. The same holds for labels on GitLab, and for GitHub.

### The labels of the issue

At `updateIssue: status-and-labels` an agent proposes labels. `issue: labels` at the top of `factory.yaml` says from which it picks:

```yaml
x-willow:
  issue:
    labels:
      type:
        oneOf: [Bug, Feature, Chore]
        about: Bug is something that worked before. Chore is work that no user notices.
      size:
        oneOf: [S, M, L]
        about: S is up to a day, M up to three, L is more.
        required: true
      area:
        prefix: "area: "
```

- **Each entry is a group**, and an issue has at most one label of it. The labels are a list (`oneOf`), all that begin with a text (`prefix`), or
  a group in your tracker (`group`): in Linear a label group, on GitLab the scoped labels `size::…` for `group: size`. GitHub has none. With none of the three it is the group with
  the name of the entry.
- **`about`** is for the agent. Say what the labels mean and when each fits.
- **Only these labels are added or removed.** All others stay, and Willow doesn't show them to the agent. Of issues that the task's text doesn't name it shows all labels. An agent that has access to the tracker
  itself can still see them there.
- **`required: true`**: the stage that proposes isn't done before the issue has one. The agent is told which there are. After the third time in a row the task needs
  you. This is the exit check [`issue`](#checking-the-issue), which you don't have to write then.
- **What a person has changed stays.** If a label of these groups was changed since the agent looked, Willow leaves them all as they are.
- **Labels that aren't there** aren't created. `willow check` names them, and the Setup page shows the groups.
- **`status`, `priority` and `assignee`** can't be the name of a group, as they have places of their own.

Whether Willow may write at all is still up to the [permissions file](../README.md#writing-to-the-tasks-issue). If `labels` there has an entry with the same name, only labels that fit both
can be set. If the entry in the definition has none of `oneOf`, `prefix` and `group`, the one in the permissions file says which labels are meant.

Without `issue: labels` an agent can propose any label. A task keeps the groups that it began with.

### Checking the issue

The exit check `issue` looks whether the task's issue is complete:

```yaml
      x-willow:
        exitChecks:
          - issue: {labels: [type, size, area], priority: set, assignee: set}
```

`labels` wants exactly one label for each name. `priority: set` and `assignee: set` want that there is one. Leave out what you don't
need. Whether it is the *right* size or priority no check can tell; ask that with `foremanAlsoChecks`.

- **It looks before anything is written.** The issue counts as it would be with what the agent proposes. So put the check on the
  stage whose way has `updateIssue: status-and-labels`.
- **If something is missing**, the agent is told what, such as *no size label: S, M, L or XL*, and proposes again. The
  third time in a row the task needs you.
- **If only a person can change it**, the task needs you at once, and says what to do: *ENG-7 is assigned to nobody. Assign it in Linear, then try
  again.* With an `assignee` in the permissions, Willow assigns it itself.
- **A task without an issue** passes, and its page says so. So does an issue that is closed, or proposed as a duplicate.

It needs the same [permission](../README.md#writing-to-the-tasks-issue) as writing to the issue. What a name such as `size` stands for says
[`issue: labels`](#the-labels-of-the-issue) at the top of the definition. If the definition has that, `labels` here can only have its names. Without it, `labels` in the permissions file says it. No model is asked, and it takes about a second.

### Checking the titles of the commits

The exit check `commits` looks at the first line of each commit that the task made. There are two rules, and none unless you name one:

| You write | A title looks like this |
|---|---|
| `commits: issue-number` | `ENG-7: Read empty files` |
| `commits: conventional` | `fix(parser): read empty files`, by [Conventional Commits](https://www.conventionalcommits.org/en/v1.0.0/) |
| `commits: [conventional, issue-number]` | `fix(parser): read empty files (ENG-7)` |

Both rules want to stand first in the title, so with both the number goes to the end. The types can then be read by the tools that make a changelog, and
trackers find the number there too.

```yaml
      x-willow:
        checkAs: commits
        exitChecks:
          - {commits: conventional, types: [feat, fix], scopes: [parser, cli]}
          - {run: just test, timeout: 20m}
```

- **`types` and `scopes`** are what a title may have. Without `types` it is one of feat, fix, build, chore, ci, docs, perf, refactor, revert,
  style and test; without `scopes` any scope is right. A title never needs a scope. `!` before the colon, or a paragraph that begins with `BREAKING CHANGE: `, marks a change that breaks something.
- **The agent is told the rule** before it begins, also at a stage without the check whose result is commits. A wrong title goes back to it, with the commit and what is wrong.
- **Only new commits of the task count**, not merges and not what comes from the target branch. What is pushed already is not rewritten.
- **The title of the pull request** is that of the first commit that fits the rule. An open pull request keeps its title.
- **A task without an issue** needs no number.

Put it before the slow checks. It needs a stage that pushes, takes a few seconds, and asks no model.

### What is looked at before a result counts

**If work comes back that needs no change:** an agent of a stage with `checkAs: commits` can then also end with the verdict `nothing` and say why. The foreman looks whether that holds.
Nothing is pushed, and the task goes on with the stage that sent the work back, such as the one that asks about the merge. You see the reason there. A verdict `nothing` of your own has its own way.
The agent is told how the pull request stood last: pipeline, reviews, open threads and approvals.

`checkAs` says what Willow looks at. Then the foreman compares the result with the task, and `foremanAlsoChecks` is one more question
for it. The exit checks come after that. With a result that has `returnsFindings: true` no command runs, and nobody has to approve the commit on the host: the work goes back at once.
If the stage waits for the pull request, only a pipeline or a review that is still under way holds that up, and the task's page says so. An open thread doesn't: the agent gets those that it hasn't dealt with together
with the findings, also one that the foreman had kept from it, with the reason.

| `checkAs` | Willow looks whether |
|---|---|
| `task` | the commit or pull request that is said to have it already is there, and the issue that is said to be the same is open |
| `plan` | the files that the plan changes or deletes are there, and those that it adds aren't yet |
| `commits` | there is a new commit, and nothing is left uncommitted |
| `findings` | the files with mistakes are there, and the result fits the mistakes |
| `text` | nothing |

### What the pull request has to have

`waitFor` names one or more of these. The first three together are what the pages call *green*.

| `waitFor` | What has to be so |
|---|---|
| `pipeline` | the required checks have passed, or all of them if none is required |
| `review` | no review asks for changes, and no thread is open; with [`from`](#a-review-that-has-to-come) also: everybody named there has reviewed the last commit and found it good |
| `no-conflict` | the branch is not in conflict with its target |
| `host-approvals` | the approvals are there that GitHub or GitLab wants before a merge |
| `host-rules` | nothing else is in the way that GitHub or GitLab names, such as a locked file or a wrong title |

What isn't named isn't looked at, and no agent hears of it. If the pull request has no check at all because of a conflict, that counts as a failed
`pipeline`. An entry with the first three and neither of the last two also waits for what else GitLab wants before a merge, such as an approval.

If something is wrong, the task goes to `otherwise`, and the agent there gets what was found. After the third time in a row, or when `timeout` is over, the
task needs you. A new review thread begins a new row, up to six times without green in between; see [what counts](../README.md#waiting-until-the-pull-request-is-green). After the third time its page says which review threads are still open, with the last comment and what the agent said about it.

#### One after the other

A stage can have several entries with `waitFor`, each with its own `otherwise` and `timeout`:

```yaml
        exitChecks:
          - waitFor: [pipeline, no-conflict]
            otherwise: build
            updateBranch: just build
          - waitFor: review
            otherwise: build
            timeout: 12h
          - waitFor: [host-approvals, host-rules]
            timeout: 72h
```

- **The order** is that of the file. An entry is looked at once those before it are right, so here nobody is asked for an approval before the
  review is through. After each push it begins with the first one again.
- **What is missing** is on the task's page and in `willow status`. A missing approval shows with its number, such as *1 of 2 approvals are there*, and the task needs you.
  On GitLab it also says which rule wants it and who can give it, and if the person whose token Willow uses can't.
- **Approvals are counted by the host,** by its own rules: who may approve, and whether a push takes an approval away. The author often may not. On GitHub the
  number is only shown if a ruleset has it; with the older branch protection it says *an approval is missing*. These are not the
  [`approvals`](#approvals) of the definition, which Willow asks for itself.
- **`timeout`** of an entry is added to those of the entries before it, 24 hours each if there is none. Time that one didn't need is left for the next. With `from` it begins anew, see below.
- Each condition can be in one entry only, and one entry can have `updateBranch`. If the host only wants an up-to-date branch, Willow merges before the first
  entry with `host-approvals`, `host-rules` or `from`.

#### A review that has to come

`waitFor: review` alone is also right if nobody has reviewed the pull request: it only looks whether somebody asks for something. The task's page and the
merge question say *nobody has reviewed this commit* then. With `from` you name who has to have reviewed:

```yaml
        exitChecks:
          - waitFor: [pipeline, no-conflict]
            otherwise: build
          - waitFor: review
            from: [GitLabDuo]
            otherwise: build
            timeout: 2h
```

`from` has one login or a list of them, of bots or people. On GitHub the login of a bot ends in `[bot]`, such as `"copilot-pull-request-reviewer[bot]"`.

- **It is right** once each of them has reviewed **the last commit** and asks for nothing, and no thread is open. After every push all of them have to review again, also after
  Willow has merged the main branch into the pull request. So Willow does that before this entry, if it may.
- **What counts as good:** an approval, and nothing else, since a comment can also be a list of faults or say that there was no review. The one exception is Copilot on GitHub, which never approves:
  its review counts if its text says that it has reviewed, and what it asks for is in its threads. On GitLab the approval has to be newer than the last push: GitLab doesn't say which commit a review was for.
  GitLab Duo approves if it finds nothing. An approval that was dismissed, taken back or reset counts no more, and on GitHub neither does one from before the target branch was changed.
- **When a review began doesn't matter,** nor who asked for it. If one is under way, Willow waits for it and asks for no second one.
- **If something is found,** Willow waits until all of those named have answered. Then the task goes to `otherwise`, and the agent gets everything together.
- **If no review comes,** Willow asks a bot for it, 2 minutes after the wait began at the latest, and once more after half of `timeout`. That takes `requestReview: allow` in the
  [permissions file](../README.md#waiting-until-the-pull-request-is-green), since a review can cost credits. With `requestReviewWith` there it asks with a key of its own. On GitLab that has to be [a person's](../README.md#a-key-for-asking-for-reviews-on-gitlab). After `timeout` the task goes to `otherwise`, with *no good review*. That is never taken for a
  good one. The third time in a row the task needs you. Without `otherwise` it needs you at once, also if something is found: it never goes on without the reviews.
- **`timeout`** counts from the moment when the task waits for the reviews of a commit, 24 hours if there is none.
- **People** are not asked by Willow. The task needs you then, and says who has to review.
- **Whose review counts:** a bot has to be in [`bots`](../README.md#waiting-until-the-pull-request-is-green) of the permissions file, and a person needs the right to write to the repository. Otherwise the task
  says so and waits.
- **`willow check`** says for each of them whether their review counts, who asks for it, and if Willow can't ask with the key that it has. A `requestReviewWith` gets a line of its own.
- **Open threads:** the agent doesn't resolve any. It says of each what it did. Without [`resolve: true`](../README.md#waiting-until-the-pull-request-is-green) in the permissions file a person has to resolve each thread, also one that is dealt with. With it, the service resolves those of bots that the agent has dealt with, and the others stay open.
- **A bot in `bots` that has asked for changes** has to approve the last commit, also without `from`: once a newer commit is there and its checks have passed, Willow waits for its next review, up to 30 minutes, and asks
  for it as described above. If none comes, or only a comment, the task needs you. On GitLab that is so after every later push too, as long as the bot is a reviewer of the merge request. On GitHub, Willow can ask only Copilot. A person who has asked for changes is never asked by Willow; the task needs you then.
- **What Willow can't see:** on GitLab, that somebody opened the merge request before a push and approves it after that push. On GitHub, that a program looked at the commit before and sent its review without
  naming the commit: GitHub then takes the last one. And whether an approval by `github-actions[bot]` is one: code of the pull request can send it when a workflow runs that code with the right to write to pull
  requests. So don't name that bot. A [merge without your yes](merging.md) never goes by its review.

#### A draft at first

`draft: true` on the stage that pushes has it open the pull request as a draft. Reviewers and review bots leave a draft alone, so they don't look at work whose
pipeline fails.

```yaml
    publish:
      worker: publisher
      prompt: Push the commits of the working copy.
      x-willow: {draft: true}
```

- **When it becomes ready:** Willow marks it as ready once `pipeline` and `no-conflict` are right and nothing but the review and what comes after it is left. With one entry for all, that is in the
  middle of it; with several, right before the first one that has something else in it. So put these two into the first entry. Later pushes don't make it a draft again.
- **The review** has to begin by itself then, as review bots and GitLab Duo do if they are set up for that. Willow asks for one only with [`from`](#a-review-that-has-to-come). Without `from`, if the permissions file lists
  [`bots`](../README.md#waiting-until-the-pull-request-is-green), it waits up to 10 minutes for one of them to begin, unless one has reviewed the commit already.
  If a workflow of GitHub Actions writes the review, list `github-actions[bot]`.
- **If you mark it as ready earlier,** that counts. If you make it a draft again afterwards, the task waits until you mark it as ready, and needs you.
- **The token** needs no more than for opening the pull request. If the host refuses it, the task says so, and you can mark the pull request as ready yourself.
- GitHub has no drafts in private repositories of some plans. There the pull request is ready from the beginning.
- A stage has to wait for the pull request with `waitFor`, or nobody would mark it.

#### A stage that only waits

The wait can be a stage of its own, whose worker has the harness `factory-wait`. Willow waits there itself: no agent works and no slot is taken. So the
work goes back as often as needed before the next stage looks at it, and a reviewer sees only what is green.

```yaml
    ready:
      worker: watcher
      prompt: Wait until the pull request is ready.
      x-willow:
        exitChecks:
          - waitFor: [pipeline, no-conflict]
            otherwise: build
      to:
        - stage: verify
          when: The pull request is green.
        - stage: build
          when: Something has to be fixed.
```

- **The way on:** nobody chooses it. Each entry needs an `otherwise`, and `to` needs exactly one other way, for when all is green.
- **A failed check** sends the work back 10 minutes after it was first seen, or sooner if all checks are over. So two failures that come close together cost one round.
  The agent also hears which checks had no result yet. In a stage with an agent, Willow waits until all checks are over.
  If the service restarts meanwhile, the 10 minutes begin again.
- **The third time in a row** without green the task waits for you, as in any other stage.
- **An instruction** that you give meanwhile goes to the next agent.
- The stage has no gates, approvals, results or other checks.

#### When the main branch has moved on

`updateBranch` is a command. With it, Willow merges the main branch into the pull request itself, runs the command on that and pushes it, and the pipeline
does the rest. No agent starts. Without `updateBranch` an agent does the merge, and all checks of its stage run again.

- **When:** at once if the host reports a conflict and git can still merge the two. If the host only wants an up-to-date branch before a merge, once all
  else in `waitFor` is right. It isn't done just because main has moved on.
- **Which command:** a short one, such as the build. Write `updateBranch: {name: Build, run: just build, in: app, timeout: 10m}` if it needs more, as in `exitChecks`. It
  runs with the rights of the agent of the stage in `otherwise`, so it has to be among that agent's `commands` in the permissions file.
- **If there is a real conflict, or the command fails,** the task goes to `otherwise` as before. After a failed command the agent gets its
  output, and its working copy has the merge.
- **If you are asked before each push** (`ask: true` in the permissions file), Willow doesn't do it, as it would be a push without your yes.
- It takes git 2.38 or newer on the service's machine. With an older one the agent does the merge.

You can press the host's own button for this at any time. The task then takes over that commit.

Main can move on once more while a person is asked, or right before [Willow merges](#willow-merges). What happens then is up to the operator: see `updateBranch` in
[Let Willow merge](../README.md#let-willow-merge).

### Approvals

One line has the task wait for your yes at the end of a stage:

```yaml
    plan:
      worker: planner
      prompt: Plan the work.
      x-willow: {approvals: 1}
      to: build
```

Without it nobody is asked. Willow shows what the stage hands on, and the commands that passed. What you can say:

- **Yes:** the task goes where the result of the stage leads.
- **What has to change:** the stage does its work again with your words, and then you are asked again. If the stage has stages of its own and more than one of them ran, the agent that leads
  the task reads which one your words are about, and the work goes on there. What came before it stays.
- **Drop the task:** it ends.

Once something is pushed, a yes is for the commit in the question. If the branch gets another commit while the question is open, you are asked anew, and the question says why.

You aren't asked about the result with `returnsFindings`, nor about one that ends the task while another would go on.

**With words, buttons or ways of your own** it is a gate without `when`. On a stage with results that is an approval of one person, also
without `approvals`:

```yaml
      gates:
        merge:
          prompt: Merge the pull request, or say what has to change.
          outputs: The merge, or what has to change.
          x-willow: {approvals: 1, yesIs: merged}
      to:
        - stage: end
          when: There is nothing to fix.
          x-willow: {result: clean}
        - stage: end
          when: It is merged.
          x-willow: {asSoonAs: merged}
        - stage: build
          when: You want a change.
          x-willow: {result: change, onlyAfter: merge}
```

- **`onlyAfter`** gives an answer a way of its own. As soon as one way has it for this gate, Willow no longer sends the stage back to
  work or drops the task by itself.
- **A no never goes on to the merge.** That is so at each approval, and at every gate once something is pushed. Before that, a no can be the answer to a question, such as *As CSV?*, and the task goes on with it. If you say no and there is no way for that, the task needs you: try again to be asked once more, send it back to a stage, or cancel it. So give each such gate a way for a no.
- **`yesIs: merged`:** only the merge is the yes, and typing *yes* does nothing. The main button of the page is *Merge #7 on GitHub*. The question also
  shows the pipeline, reviews, open threads, conflicts and approvals, read again every 15 minutes.
- **An answer that ends the task,** such as one of a way to `end` without a merge, is a small button below and asks once more.
- **`approvals: 2`** needs two different people. Willow knows them by their Tailscale login, so a yes from the command line of the
  server doesn't count. Only *yes*, *approved* or the button counts, not other words that agree. One wish for a change stops it, and the next version needs
  both again. If `FACTORY_REMOTE_LOGINS` names too few people, no task starts, and `willow check` says so.
- **A stage of the service,** such as one that pushes, can't do its work again. So `approvals` there needs a gate with a way for each answer.
- **To have Willow merge after your yes,** see [Willow merges](#willow-merges).

**With `checkAs: plan`** the question lists the files that the plan names. After your yes the next push doesn't ask again about those that the
operator's permissions have under [`askFor`](../README.md#ask-only-for-some-files). A push after that one asks.

The [permissions](../README.md#pushing-finished-work) can have you asked before a push as well. They can't take an approval away.

Other tools don't know `approvals` and go on without asking. They do know a gate.

### Skipping a stage

With `onlyIf` on a way, Willow looks whether the way is open. Here a small fix goes to `build` without a plan:

```yaml
    triage:
      to:
        - stage: build
          when: It is a small fix, and nobody has to decide anything.
          x-willow: {result: small, onlyIf: {label: S, files: 5, lines: 100}, skips: plan}
        - stage: plan
          when: It is a small fix, and nobody has to decide anything.
          x-willow: {result: small}
```

The agent only says `small`. Willow takes the first way with that result whose `onlyIf` is true. The last one has no `onlyIf`, so there always is a way. `skips` says which
stage a way leaves out.

| In `onlyIf` | When Willow checks it | What it goes by |
|---|---|---|
| `label: S` | when the stage has ended | the labels of the task's issue in Linear or work item on GitLab, with those that the stage proposes |
| `changes: ["desktop/**"]` | when the stage has ended, and before each push | after `checkAs: plan` the files that the plan names, later those in the commits; after `checkAs: findings` the files that the task's commits have changed. One that fits is enough |
| `files: 5`, `lines: 100` | before each push | the commits of the task in Willow's own copy of the repository, of all repositories together. Added and deleted lines count, tests too |

- **All of it has to be true.** For "either this or that", write two ways.
- **It also works the other way round:** two ways with `onlyIf` lead to a stage, and the last one, without `onlyIf`, skips it.
- **If the stage turns out to be needed,** nothing is pushed: the change is larger than allowed, or it has files that would have led to the stage. The result of the stage
  that pushes is then `was-needed`, and its way says where the task goes. Let it lead to the skipped stage. Once the task has been there, the limits no longer count, also if you send it back from there before you have said yes.
- **A stage with `approvals` is only skipped if the operator allows it,** with [`withoutApproval`](../README.md#push-without-an-approval) in the permissions file. The smaller
  numbers count. Without that line a way with `onlyIf` is closed, and the task goes to the stage. A last way that skips it is open all the same, but then nothing is pushed: the result is `was-needed`.
- **Before [a merge without your yes](../README.md#let-willow-merge)** Willow measures the change once more, and asks you if the stage is needed after all.
- **`willow check` refuses** a way that leaves out a stage with an approval before the push and doesn't say so with `skips`. It looks only at results with `onlyIf` or `skips` on one of their
  ways. For all others the agent picks the result, as before: if one of them leads past an approval, nobody is asked and no limit counts.
- **Your approval for a skipped stage** is a plain yes to a question in `onlyAfter`: *yes*, *approved* or a button that begins with *Yes*. The question says so. With other words, or if the stage needs
  two people, the operator's limits count.
- **What was skipped is recorded** in the full log before the task goes on: which stage, by which condition, the labels, the limits, and who decided. The task's page shows the stage as *skipped*, with the
  reason, and `willow status <task>` says it too. Each push adds the size that Willow measured.
- **If one of the ways has `updateIssue`,** the others with the same result need the same one.

## The change compared with the issue

The task, the plan, the code and its tests can all agree with each other and still not be what the issue asks for. So the first stage with `checkAs: findings` that sees a commit compares it with
the issue. You don't have to turn that on, and it holds without a plan too:

1. Its prompt begins with the issue in its own words, with the comments that count, and then what people decided since then, by number: answers, instructions, and why they sent the task back. The task
   and the plan come after that. Without an issue, the text of the task takes its place.
2. The agent first says in one or two sentences what is asked for. Then it names each difference: the two that differ (issue, task, plan or change), the sentence that asks for it, and what was made of it.
   Something that nobody asked for is a difference too.
3. The foreman checks both.

| The difference | What happens |
|---|---|
| **The change is wrong** | It counts as something to fix, so the task goes where the result with `returnsFindings` leads. |
| **The task or the plan is wrong, and the change follows it** | Willow asks you. *Leave it as it is* counts as decided. If you say what is right, the work goes back to be fixed, and your words count more than the task and the plan. |
| **A person decided it so** | Nothing. The full log says which decision. A plain *yes* is not enough, as it doesn't say to what. |
| **The issue has changed since the task began** | Willow asks you whether the new text counts, as anybody may have written it. |

- **A later stage** such as `try` isn't asked again about the same commits. It is, if a person has said something since, or if the issue has another text.
- **If the issue has changed,** the agent gets its text of now, and the full log names the issue.
- **To turn it off,** write `sameIntent: false` in the `x-willow` of that stage, also at one with `checkAs: task` or `plan`. If you turn it off at one of two reviews, the other one makes the comparison.
- **A task that has started already** keeps the way that it began with.

The task and the plan are compared with the issue before that, at each stage with `checkAs: task` or `checkAs: plan`:

- **The foreman** compares the issue in its own words, and what people decided, with the task or the plan. While something differs that nobody has decided, it can't accept the result. The work goes back
  to the stage up to twice, and then Willow asks you.
- **What was assumed:** the agent lists what the issue leaves open and what it has chosen itself, and whether that decides what is built. You see the list first when Willow asks you something, such as at
  the approval of the plan. Your yes counts for the list too, or with more approvals the last one that is needed. The review of the change gets it as well.
- **No approval is left out on an assumption:** a way with `skips` past a stage with approvals is closed while something is assumed that decides what is built and nobody has said yes to it. If a way without a condition leads past it, nothing is pushed, and the work goes to that stage after all.
- **Nothing is merged on one either:** Willow asks before the merge then, also where the operator's file lets it merge without a yes.

What a review of the pull request asks for is compared too, before any of it goes back to be fixed. The foreman reads each open thread and each review that asks for changes, and says of each:

| The finding | What happens |
|---|---|
| **A mistake,** or something that the issue, the plan or a person asks for | It goes to the agent that fixes it, or to GitLab Duo. |
| **The issue, the plan or a person decided it otherwise** | It isn't built. The foreman has to quote the sentence, and Willow checks that it is there. The page of the task shows it. With [`resolve: true`](../README.md#waiting-until-the-pull-request-is-green) the thread gets that sentence as its answer. It stays open: you or the reviewer close it. |
| **New behaviour that nobody has decided** | Willow asks you and shows what was written. *Keep to the plan*: it isn't built, and stays open in the review. *Take it in*: it is built. You can also say in your own words what is to be built. Your answer counts from then on, also at the next comparison. If Willow has written the plan to the issue, that comment gets your answer and what the review asked for. |

- **Failed checks and conflicts** go back without that.
- **If the foreman gives no usable answer** three times, Willow shows you all the findings and asks.
- **If nothing is left to fix,** the task goes on waiting for the pull request, and its page names the open threads. If the result of the stage then sends the work back, such as after you told the reviewer to, the agent gets these threads too, with what had been decided about them.
- **After a fix** the review compares the whole change with the issue and the plan again, not only the new commits.
- **It is on** if one stage with `checkAs: findings` makes the comparison above. `sameIntent: false` at all of them turns both off.
- **If you say at the question before the merge that something is to be fixed,** that is your decision, and Willow compares nothing.

## Each point of the task, with evidence

`checkAs: findings` finds mistakes. It doesn't say that everything was done that the task asks for. With `answersPoints: true` the stage also answers each point of the task, and Willow
checks that none is missing. Here `verify` has two parts: one reads the change, one tries it out.

```yaml
    verify:
      displayName: Verify
      worker: reviewer
      start: {to: review}
      stages:
        review:
          worker: reviewer
          prompt: Look for mistakes in the commits. Change nothing.
          to:
            - stage: try
              when: There is nothing to fix.
              x-willow: {result: clean, onlyIf: {changes: ["src/**", "public/**"]}}
            - stage: end
              when: There is nothing to fix, and nothing to try.
              x-willow: {result: clean, skips: try}
            - stage: end
              when: Something has to be fixed.
              x-willow: {result: needs-changes, returnsFindings: true}
          x-willow: {checkAs: findings, answersPoints: true}
        try:
          worker: tester
          prompt: Start the program, and try what the task asks for, and what should not work.
          to:
            - {stage: end, when: It works., x-willow: {result: works}}
            - {stage: end, when: Something has to be fixed., x-willow: {result: needs-changes, returnsFindings: true}}
          x-willow: {checkAs: findings, answersPoints: true}
      to:
        - {stage: ship, when: There is nothing to fix., x-willow: {result: clean}}
        - {stage: ship, when: It works., x-willow: {result: works}}
        - {stage: build, when: Something has to be fixed., x-willow: {result: needs-changes}}
      x-willow:
        exitChecks:
          - waitFor: [pipeline, no-conflict]
            otherwise: build
```

[`examples/web-project`](../examples/web-project) has all of it, with the wait and the merge as two more parts of `verify`. The stage that pushes needs a way with `was-needed`, as [`skips`](#skipping-a-stage) says; let it lead to `verify`.

- **Where the points come from:** the stage with `checkAs: task` lists them, and Willow numbers them. Without such a stage the text of the task is the only point.
- **What the plan can't meet:** the stage with `checkAs: plan` says so, with a reason. You see it in the question of the approval. If the work goes on after your answer, that point is left out. A plan
  without an approval has to ask you.
- **The answers** are *met*, *not met* and *can't tell*. The first two need evidence: a command and what it printed, a test, a job, a file or a picture. *Can't tell* needs the reason.
  If a point has no answer or no evidence, the agent has to answer again.
- **Not met** counts as something to fix, so the task goes where `needs-changes` leads.
- **Can't tell** doesn't stop the task. A later part can still see that the point is met; it is asked only about the points that nobody has seen to be met. If that is left at the end, the merge question names it, and
  [a merge without your yes](merging.md#without-a-yes) becomes a question.
- **After a new commit** all points are open again.
- **A part of a stage** leads to another part or to `end`. The stage around it has a way for each result of its last part, and there `needs-changes` can lead back to `build`. Of the exit checks, only
  those with `waitFor` can stand at a stage with parts. They come after the last part.

### Tests that nobody ran

`tests` at the top of the file says what runs which tests: a command of an exit check, or a job of the pipeline.

```yaml
x-willow:
  tests:
    - {files: ["test/**"], run: npm test}
    - {files: ["e2e/**"], job: e2e}
```

Willow compares the files that the task has changed with it. A changed test has run if its command passed on the commit that was pushed, or if its job passed. If one has not run, the
merge question names it first, and a merge without your yes becomes a question. That is also so for a changed file that looks like a test by its name, such as `save.test.js` or
`test_save.py`, and is in no entry.

`willow check` says so if no exit check has that command, if a job is named and nothing waits for the pipeline, or if the command leaves out a folder of the entry with `--ignore` or `--exclude`. What a script or
a file such as `package.json` leaves out, Willow can't see.

### Jobs that are allowed to fail

With `answersPoints` or `tests`, Willow keeps how each job of the pull request's pipeline ended. One that failed although the pull request may be merged is named in the merge question, with how it stands on the
target branch. If it failed there too, that is all. If it passed there, or if there is nothing to compare it with, a merge without your yes becomes a question.

### Tests that need the running program

An exit check runs in the working copy, on the last commit. So one script can start the program, run the tests and stop it again:

```sh
#!/bin/sh
# scripts/e2e.sh
set -eu
port=$(node -e 's=require("net").createServer().listen(0,()=>{console.log(s.address().port);s.close()})')
PORT=$port node server.js & pid=$!
trap 'kill $pid' EXIT
curl --retry 30 --retry-delay 1 --retry-connrefused -fsS -o /dev/null "http://127.0.0.1:$port/"
BASE_URL="http://127.0.0.1:$port" npx playwright test
```

As an exit check that is `{run: sh scripts/e2e.sh, timeout: 15m}`, with that text as `run` in `tests`. The operator has to allow the command in the permissions file. The port is free when the script asks for it, so two tasks can run at
the same time.

## GitLab Duo writes the code

On GitLab a stage can leave the code to GitLab's Developer flow. It works in a pipeline on GitLab, pushes to a branch of its own and opens the merge request. Then the stage
is done, and the stages after it check the code in the task's working copy, as they do any other.

**No whole task has run against the real GitLab yet.** A [trial by hand](duo-trial.md#what-the-first-trial-showed) has shown that the start, the merge request and a message to the session work as Willow expects. The rest was built with a server that stands in for GitLab. [What is assumed](#what-is-assumed) is listed below.

```yaml
    plan:
      worker: planner
      prompt: Write a plan. Name each file.
      gates:
        sign:
          prompt: May GitLab Duo do this?
          outputs: approved, or what has to change
          x-willow:
            answers: [approved]
      to:
        - stage: build
          when: It is approved.
        - stage: plan
          when: Something has to change.
    build:
      worker: duo                 # workers/duo/worker.md has `harness: {type: factory-duo}` and one repository in `requiredRepos`
      prompt: Do what the plan says, with tests.
      to: verify                  # no stage with `factory-push`: GitLab Duo pushes itself
    verify:
      worker: reviewer
      prompt: Compare the change with the plan.
      x-willow:
        exitChecks:
          - run: just test
      to: ready
    ready:                        # Willow marks the draft as ready here
      worker: watcher             # `factory-wait`
      prompt: Wait for the merge request.
      x-willow:
        exitChecks:
          - waitFor: [pipeline, no-conflict]
            otherwise: build
      to:
        - {stage: build, when: Something has to be fixed.}
        - {stage: end, when: It is green.}
```

- **The operator allows it** in the permissions file, in the entry of the project under `push`: `developerFlow: allow`, and a person's token as `token` or as
  [`personToken`](../README.md#gitlab-duo). `ask` and `askFor` can't hold back what GitLab Duo pushes. Your yes to the plan takes their place.
- **It gets the stage's prompt and the plan** that you approved last, whole, and nothing else. Without a yes at the last question it doesn't start. An answer in other words is no yes.
- **Each session costs GitLab Credits,** billed to the person whose token it is. Willow can't see how much. It starts a second one only if you choose *Try again* after it has said that this starts one. That also holds if the service stopped while it asked, and if you
  send the task back while a session may still be running.
- **After 45 minutes** the task needs you. *Try again* gives it 45 more. Willow can't cancel a session: do that on its page, which the task links. If you cancel the task while GitLab still starts a session, Willow waits 2.5 seconds for its number. After that it cancels the task without it and says by which word to find the session.
- **If GitLab Duo has a question,** the task asks you. It shows the last message of the session as text and links the session. Your answer goes to the session as it is, at most 2,000 characters, and counts as a round. You can also answer
  on GitLab and then choose *I have answered on GitLab*. If somebody has answered there already, Willow doesn't send yours, and the task's history says so. A plan or the use of a tool that GitLab Duo wants to have approved you approve on GitLab only. Willow asks
  GitLab for sessions that don't ask, so this should be rare.
- **The session is copied into the task** at the end of each round, with all that GitLab has of it: what it was told and said, and each step with what the tool was given and answered. You find it where the sessions of the other agents are, with a link to the one on GitLab, which is there
  from the start. The [limits and masks](../README.md#what-is-kept-of-an-agents-work) are the same, but of a session that is too long the newest part stays. No agent gets the copy. GitLab deletes a session 30 days after its last activity; the copy stays until you delete the task.
  If GitLab doesn't give the messages, as an older one, or the service stops in that moment, there is no copy. The task goes on, and the page says so. A round that you cancel isn't copied.
- **Before Willow takes the code,** it looks whether the merge request is the one that this session made, is in this project, leads to the default branch, belongs to the person whose
  token it is, and has only commits by one other account that were committed for that person. If not, the task needs you. Names in commits can be faked, so this finds mistakes and not somebody who wants in.
- **Commits of others:** if you or somebody else has added commits to the branch while GitLab Duo had the work, Willow names one and the last commit of the branch. *Try again* takes all of them up to that one. If more have come since, it asks again.
  From the command line name the commit: `willow retry 14 --commit 1f0c5a77b2de`.
- **The default branch has to be protected** so that a Developer can neither push to it nor merge into it. Else Willow doesn't start. It looks at that only before the start, and
  can't see a rule that lets a single user or group push.
- **The merge always needs your yes,** also if the permissions let Willow merge others without one.
- **Too late for the code on GitLab:** changed pipelines and the size of the change are looked at once it is there. Then the task needs you. A task of an automation that may
  only change some `paths` doesn't start a session at all.
- **Ask for the yes to the plan last:** what goes to GitLab is the result of the stage whose question you answered last. Put no other question between the plan and this stage.
- **Its stage does nothing else:** no gates, approvals, results or checks, and exactly one way on. A definition has one such stage, no stage with `factory-push`, and leaves out no stages.
- **If the work comes back** to the stage, the session that made the merge request gets the reason: the words of the stage that sent it back or yours, failed checks, and comments in the merge request by those who
  may write to the project. If you have approved another plan since, it gets that too. If your last answer to the plan is no yes, it gets nothing. GitLab takes at most 2,000 characters in a message. A longer text goes to a new session, which is told to add to the same merge request.
- **Review threads:** GitLab Duo is asked to answer each thread that it gets and to resolve it. If they are resolved and there is a newer commit, the task goes on. If not, it needs you. Whether the flow has the tools for that [isn't known](duo-developer-flow.md#what-willow-does).
- **After five rounds** the task needs you before each further one. A round is a session or a message to one, since each costs. If the merge request isn't green three times in a row, the task needs you sooner.
- **The merge closes the work item**, if the task is about one alone and [the project's entry under `issues`](../README.md#what-willow-writes-to-work-items) doesn't have `close: false`. Willow does it itself here, once, when it sees the merge,
  as the text of the merge request is GitLab Duo's. If GitLab has closed the work item already, or somebody has opened it again since, it stays as it is.
- **If the merge request is merged or closed** when the work comes back, Willow sends nothing, as nothing could come of it and it would cost. The task needs you.
- **Only a merge into the default branch counts.** If somebody changed the target and merged it into another branch, the task says so and doesn't go on.
- **No limit across tasks:** Willow doesn't limit how many sessions run at the same time. Each task's first one follows from a plan that you approved.

### What is assumed

GitLab doesn't document this. The [first trial](duo-trial.md#what-the-first-trial-showed) agreed with it for one small task and one message. If it is otherwise, the task needs you and nothing is lost.

| Assumption | If it is wrong |
|---|---|
| A goal may have 20,000 characters. Willow sends no longer one | GitLab refuses it, and the task says so |
| `idle` and `finished` are the end of a round | A session that goes on after that would be looked at too early. Its merge request then has other commits later, and the wait for the pull request sees them |
| A session that is over without a merge request or a commit has not done the task | *Try again* looks once more before it starts a new one |
| A session that is over takes a message, and adds to the same merge request | The task needs you, and *Try again* starts a new session |
| Up to two minutes after a message GitLab may still say that the session is over, and after its end not yet show the new commit. Until then a new commit counts only if Willow has seen the session at work since | If nothing has come after two more minutes, the task says that there is no new commit. *Try again* looks once more first |
| A session that waits for an answer takes it by the same call as other messages. GitLab describes this only for the tool `send_duo_session_input` of its MCP server, which has the same fields | GitLab refuses it, nothing is lost, and the task links the session, where you can answer |
| The last message of such a session is its question. GitLab gives it as an experiment, since version 19.3 | The task shows another message, or says that it can't read the question. The session has all of them |
| A new session can go on with a merge request that is there | If it opens another one or adds nothing, the task needs you |
| GitLab Duo doesn't rewrite commits that are there | Willow takes nothing, and the task needs you |
| Commits have the person as committer, by name or address, and one other account as author | Willow names the commit and takes nothing until you choose *Try again* |
| The branch begins with `duo/` | Willow takes nothing and names the branch |

<a id="five-stages"></a>

## Five stages

`triage`, `plan`, `build`, `verify` and `ship` are enough for the whole way to main. `build` writes and pushes, `verify` looks at the change and merges it, and `ship` [waits for main's pipeline](#after-the-merge). The page
of a task shows the parts below their stage. `triage` and `plan` are as above. The other three:

```yaml
    build:
      worker: reviewer
      start: {to: code}
      stages:
        code:
          worker: helper
          prompt: Do what the plan says, and commit it.
          inputs: The task, the plan, and what has to be fixed if the work came back.
          to:
            - {stage: publish, when: It is committed., x-willow: {result: done}}
          x-willow: {checkAs: commits}
        publish:
          worker: pusher
          prompt: Push the branch.
          to:
            - {stage: end, when: It was pushed., x-willow: {result: pushed}}
            - {stage: code, when: It was not., x-willow: {result: not-pushed}}
            - {stage: end, when: You want none., x-willow: {result: declined}}
      to:
        - {stage: verify, when: It was pushed., x-willow: {result: pushed}}
        - {stage: end, when: You want none., x-willow: {result: declined}}
    # One part looks at the change, one merges it. Each of them can send the work back.
    verify:
      worker: reviewer
      start: {to: review}
      stages:
        review:
          worker: reviewer
          prompt: Look for mistakes.
          to:
            - {stage: merge, when: There is nothing to fix., x-willow: {result: clean}}
            - stage: end
              when: Something has to be fixed.
              x-willow: {result: needs-changes, returnsFindings: true}
            - {stage: merge, when: It is merged already., x-willow: {asSoonAs: merged}}
          x-willow:
            checkAs: findings
            approvals: 1
            exitChecks:
              - {waitFor: [pipeline, no-conflict], otherwise: needs-changes, timeout: 2h}
        merge:
          worker: merger
          prompt: Merge the pull request.
          to:
            - {stage: end, when: It is merged., x-willow: {result: merged}}
            - {stage: end, when: It is not., x-willow: {result: not-merged}}
      to:
        - {stage: build, when: Something has to be fixed., x-willow: {result: needs-changes}}
        - {stage: build, when: It was not merged., x-willow: {result: not-merged}}
        - {stage: ship, when: Anything else.}
    # ship: see "After the merge"
```

- **Back to `build`:** `review` ends with `needs-changes`, and so ends `verify`. Its way with that result leads to `build`. A red pipeline goes the same way, as `otherwise` names that result.
- **On to `ship`:** the last way of `verify` has no `result`. Here it takes `merged`.
- **Each round counts** as in a definition without parts: after three failed checks in a row a person has to look.
- **The approval is at `review`.** Its yes is the one for the merge. An approval at `verify` itself would come after the merge, so Willow asks before it anyway.
- **`inputs` at `code`** has the plan and what has to be fixed handed to the agent when the work comes back.

With GitLab Duo as the coder `build` has no parts, as it pushes itself:

```yaml
    build:
      worker: duo
      prompt: Do what the plan says, with tests.
      to: verify
```

`verify` and `ship` stay as they are. Give `review` a check of your own before the wait, such as `- {name: Unit tests, run: just test}`. [`examples/web-project`](../examples/web-project) and
[`examples/gitlab-duo`](../examples/gitlab-duo) have all five stages.

## Willow merges

Without this you merge yourself, and Willow notices it. To have Willow do it after your yes, give the merge a part of its own in `verify`, after the one with the approval, as in [Five stages](#five-stages):

```yaml
        merge:                    # in `verify`, after `review`; the whole stage is in "Five stages"
          worker: merger
          prompt: Merge the pull request.
          to:
            - {stage: end, when: It is merged., x-willow: {result: merged}}
            - {stage: end, when: It is not., x-willow: {result: not-merged}}
```

`merger` has the harness `factory-merge`. No agent works there: Willow merges with the token that the worker who pushes has.

**The operator has to allow it** with [`merge` in the permissions file](../README.md#let-willow-merge). Without that the stage waits until you have merged.

- **Your yes is for one commit.** The question of the approval ends with a line such as *With a yes, Willow merges https://github.com/acme/app/pull/7 with commit
  1f0c… into main.* If the branch gets another commit after your yes, or the pull request another target branch, Willow asks again, once the checks of that commit
  have passed. After an approval of several people it doesn't ask one of them. The task needs you then, and you can send it back to the stage with the approval.
- **Only `yes`, `approved` or the button *Yes, go on.* merges.** After any other words, buttons of your own included, and without an approval before, the part
  `merge` asks by itself, as at a question named `merge`.
- **What other words do** is up to what they ask for. The foreman reads them together with how the pull request stands:
  - *Has anybody reviewed it?* or *tell me what failed*: you get the reply, and the same question again.
  - *Wait for the pipeline* or *check that the review of ann is through*: Willow looks, waits for that for up to a day, and asks you again. If something is wrong with the pull request, the question says so.
  - *Please add a test*: the work goes back, as the definition says.
  - If it isn't clear, the foreman asks you. No agent of another stage starts for a question or a wait.
  - An answer that begins with `No,` is a change, and nobody has to read it first.
- **On the page this button reads *Merge #7*,** with the first 8 characters of the commit and the target branch beside it. *The question in full* has the whole commit.
- **The rules of GitHub or GitLab hold.** If an approval or a check is missing there, Willow says which and waits. It never uses a right to pass them by.
- **With a conflict** the result is `not-merged`, and so it is if you say no. After what the agent changes you are asked again.
- **You can still merge yourself** at any time. Willow never merges twice.

**Without your yes:** leave out the approval between the push and the merge, also in the parts of a stage and at the stages around the two, and have the operator allow it with [`withoutApproval`](../README.md#let-willow-merge). Both are needed. If
one is missing, Willow asks. It also asks if anything isn't as it should be, and says what: see the list there. So give the definition a stage with `checkAs: findings` between the push and
the merge, leave `review` out of `waitFor` unless somebody reviews on GitHub or GitLab, or a check there is the review ([`reviewCheck`](../README.md#without-your-yes)), and let the stage after the merge [wait for the main branch](#after-the-merge) with `waitFor: main-pipeline`.
- **A merge train** on GitLab is used if the operator allows it with [`mergeTrain`](../README.md#let-willow-merge). Else, and with a merge queue on GitHub, you put the pull request there, and Willow goes on once it is merged.
- **A task with several pull requests** leaves the merges to you.

What could go wrong, and what stops it, is in [Merging by Willow](merging.md).

## After the merge

Is main still good with the change in it? A stage of its own waits for main's pipeline. No agent works there and no slot is taken. The
`verify` above leads to it once the pull request is merged:

```yaml
    ship:
      worker: reviewer
      start: {to: watch}
      stages:
        watch:
          worker: watcher
          prompt: Wait until main's pipeline has passed with this change in it.
          to:
            - {stage: end, when: Main's pipeline has passed.}
            - {stage: main-is-red, when: Main's pipeline has failed.}
          x-willow:
            exitChecks:
              - {waitFor: main-pipeline, otherwise: main-is-red, timeout: 12h}
        main-is-red:
          worker: reviewer
          prompt: Find out whether this change broke main's pipeline. Change nothing.
          gates:
            what-now:
              when: Main's pipeline has failed.
              prompt: Main's pipeline has failed with this change in it. What shall happen?
              outputs: Whether it is to be fixed.
              x-willow:
                buttons: [Start a task that fixes it., It isn't ours.]
          to:
            - stage: end
              when: You want a fix.
              x-willow: {result: fix, onlyAfter: what-now, startTask: Fix what broke main.}
            - stage: end
              when: You don't.
              x-willow: {result: not-ours, onlyAfter: what-now}
            - stage: end
              when: Main's pipeline has passed after all.
              x-willow: {asSoonAs: main-pipeline}
          x-willow: {checkAs: text}
      to: end
```

`watcher` has the harness `factory-wait`: Willow itself waits, with the token that the worker who pushes has.

- **What counts:** the first run on main that ends and has the merge in it, also if a later merge started it. A cancelled run doesn't count.
  On GitHub the checks count that a merge needs, if they run on main as well, and otherwise all.
- **A check that a merge needs and that has not begun on the main branch** is waited for too, for 15 minutes from the first look at that commit. After that it is taken
  for one that only pull requests have. GitHub only.
- **If none begins within 15 minutes,** as after a change of the docs, there is nothing to wait for and the task goes on.
- **If it fails,** the stage in `otherwise` gets the logs of the failed jobs, the merges since main was last green, and main as it is now. Without
  `otherwise` no agent looks at it, and the task waits for you.
- **A forced push** that takes the merge off the branch counts as a failure as well.
- **`timeout`** is 12 hours if you leave it out. After that the task waits for you.
- **`asSoonAs: main-pipeline`** on a way takes back the stage's open question once a pipeline on main has passed.
- **`startTask`** on a way with a `result` starts a new task when the work goes that way. It goes through all stages, on a branch of its own.
  It gets the text, what the stage has found, your answer, and the addresses of the pull request and of the issue. If main is red, the
  entry checks of the new task may fail, as it is there to fix that; the agent gets what they printed. That goes for the first
  stage with entry checks. Later ones run on what the task has changed.
  Without `onlyAfter` nobody is asked first, and the new task may start another one in the same way.

Tasks that wait for this one start at its merge, and not only when main has passed.

## The older form

The table `x-willow: result:` with `verdicts` goes on working, and so do its keys. One stage can't mix both forms, but the stages of
one definition can differ.

| Older | Now |
|---|---|
| `result: verdicts:` on the stage | `result` on each way in `to` |
| `after` | `onlyAfter` |
| a verdict that leads to `gate:<name>` | nothing: each question with `when` is one |
| `gives`, `ask` | `checkAs`, `foremanAlsoChecks` |
| `checks` of a verdict | `exitChecks` of the stage |
| `pullRequest: green` | `waitFor: [pipeline, review, no-conflict]` |
| `whenMerged` | `asSoonAs: merged` on the way |
| `answers` | `buttons` |
| `issue` on a stage of its own | `updateIssue` on the way |
| the verdicts `clean` and `mend` | names of your own, and `returnsFindings: true` |
| the verdict `refused` of a push | `not-pushed` |

**Update the running factory before its definition.** An older one refuses the new keys. It also refuses a task that began with some of
them, so finish such tasks before you go back.
