# One form for every verdict, and one budget for going back

**Status:** decided by the owner on 2026-12-28 (BT-7282), [as below](#what-the-owner-decided). Nothing of it is built yet. Step 1 comes first, steps 2 to 4 wait for the trial, and OPA isn't built. The trial of the foreman's checks (BT-7270) is under way, and
[what it shows](#what-the-trial-showed) can still change this.

## The decision

- **After `verify` the service goes on looking at the pull request.** If it gets a conflict or a red check while the question to merge is open, you are asked
  anew, with the reason. This works with the definition of today, so it comes first.
- **One way to show a verdict, not one engine.** A command, the foreman, the pull request, a policy and your yes to a push are shown in one form: what it says, why, about
  which commit, by whom. The form is worked out from the records that the journal has already. The four checks of today stay as they are.
- **One count for going back,** for the whole task. A passed check doesn't set it back to zero, as it does with the counts of today. At six the task is held.
- **Policies decide at the push,** not at a stage: rules in Rego that you own can ask you or send the work back. They are designed here, but not built. A [list of paths](#a-smaller-form-a-list-of-paths) could do for now.
- **The code host is the inbox for verdicts from outside.** A scanner or another CI reports on the commit there, and the service asks for it, as it does today.
  So there is no address of our own that events are sent to.

**The definition doesn't change at all,** and neither do `ofs` and the format of the journal.

**Where this is less than the issue asks for:** there is no `policy` check in a stage, no list of needed verdicts in the definition and no receiver for events.
[Section 7](#7-what-i-left-out) says why, and what would bring each back.

**The strongest argument against it:** it works today. Three pull requests of the factory are merged in Beamtalk, and [none of them](#what-the-trial-showed) came into conflict while it waited, though two waited overnight.
No circle has been seen there either. The limit on tokens (BT-7283) already ends one, if you set it. So most of this answers questions that nobody has had so far, and one could wait with all of it until the trial is over.

## 1. What is there today

| | A command | The result of a stage | The pull request | You |
|---|---|---|---|---|
| Value | `CheckResult` | `CheckedResult` | `PullVerdict` | `GateAnswer`, `PushQuestion` |
| In | `src/check/check_result.bt` | `src/result/checked_result.bt` | `src/pull/pull_verdict.bt` | `src/push/push_question.bt` |
| Says | `passed`, `failed`, `notRun` | `accept`, `back`, `owner`, `unusable`, `notRun` | `green`, `red`, `waiting`, `merged`, `closed`, `rewritten` | your words |
| Its record | `CheckEnded` | `ResultChecked` | `PullRequestChecked` | `GateAnswered` |
| Names the commit | yes | yes, one for each clone | **no** | at the push only |
| On the task's page | "Exit check" | "Facts" or "Foreman" | "Pull request" | "Answer" |

`TaskStory tellOf:kind:` (`src/dashboard/task_story.bt`) has a line of its own for each. The JSON of a task (`TaskView asJson`) has no list of them: only `check`, the
one that runs or failed last, and `held`.

**What sends work back is counted in five places.** All five allow two returns, and the third needs you. They differ in what sets them back to zero:

| What | Where | Back to zero |
|---|---|---|
| A command failed | `BlueprintWalk maxFailedChecks` | once the stage is completed, or is entered anew |
| The facts are wrong | `ResultReview maxRounds` | once they are right, or with a new visit |
| The foreman says `back` | `ResultReview maxBacks` | with your answer, or a new visit |
| The pull request isn't green | `PullWait maxRounds` | once it is green or merged |
| A push was refused | `PushRefusal maxReturns` | with the next question or push |

An answer that can't be read has counts of its own (three times). It is about the form, not the work, and stays out of this.

**The gap:** `verify` finds a mistake, `build` mends it, all checks pass, `verify` finds one again. Each count begins anew on the way, and what `verify` finds isn't
counted at all. Only the 50 stages of `FACTORY_MAX_STAGES` end that, or the tokens, if you have set a limit.

**The other gap:** once `verify` is over, nobody looks at the pull request but for whether it is merged (`MergeWatch`). Beamtalk's own guide
says so: "At `ship` nobody looks any more."

## 2. The form

| Field | What it has |
|---|---|
| `says` | `pass`, `back`, `ask` or `none`. `none`: it couldn't be found out. That holds the task and never counts as a pass |
| `by` | `command`, `facts`, `foreman`, `reviewer`, `pull request`, `policy` or `person` |
| `what` | the command, the stage or the address that it is about |
| `why` | a line. For a policy each rule that spoke |
| `about` | the commit, by the directory of its clone. Nothing if none is known |
| `old` | whether the same check has spoken again since, or a later verdict is about another commit of that clone |
| `event` | the number of the record in the journal, where all the rest is: output, findings, evidence |

It is a `Value` that is made from a record when somebody looks, like the lines of the page today:

| Record | `pass` | `back` | `ask` | `none` |
|---|---|---|---|---|
| `CheckEnded`, but not of an entry check | `passed` | `failed` | | `notRun` |
| `ResultChecked` | `accept` | `back` | `owner` | `unusable`, `notRun` |
| `PullRequestChecked` | `green`, `merged` | `red` | `closed`, `rewritten` | |
| `StageCompleted` of a stage with `gives: findings` | `clean` | `mend` | | |
| `GateOpened` at `ship`, once more (section 3) | green again | no longer green | | |
| `GateAnswered` at the push | yes | anything else | | |
| the key `policy` in `GateOpened` or `StageCompleted` (section 5) | neither | `back` | `ask` | not written: a hold isn't in the journal today either. `held` says it |

- **`says` is what the check said, not what followed.** After the foreman's third `back` in a row you are asked, and so you are if it doubts a finding of the reviewer. The line below it in
  "What happened" shows that.
- **`old` goes by the last commit that the service knows.** An agent may have committed since. So nothing is decided by it: each check goes on comparing the commit itself.
- **`clean` and `mend` are the names of today.** The owner has agreed that a review's verdicts may get free names after the trial. Then the form goes by whether a finding has to be mended, not by the name.
- **An answer to a question of the definition is no verdict.** The service can't know whether "take the second way" is a pass. It stays an answer, as the page shows it now.
- **An entry check is none either.** It is about the machine and `main`, before there is any work.
- **The one thing to add to a record** is the commit in `PullRequestChecked`, one for each pull request. The look has it (`PullLook commit`), but `PullVerdict` doesn't hand it on yet. An older build passes over a key that it
  doesn't know, so the format stays 14. In journals from before, `about` is empty there.

**In the JSON of one task** (`GET /api/tasks/<id>`), beside what is there now:

```json
"verdicts": [
  {"says": "back", "by": "command", "what": "just ci-changed", "why": "failed with exit status 1",
   "about": {"beamtalk": "9c1b65d"}, "old": true, "event": 41},
  {"says": "pass", "by": "foreman", "what": "code", "why": "Each point of the plan is in the changes.",
   "about": {"beamtalk": "1f0c2aa"}, "old": false, "event": 47}
]
```

**With Beamtalk's definition of today** the list is short: the commands, the pull request and your answers before a push. It has no `result` yet, so there is no foreman's check, and
what `verify` finds is only a way that was chosen. The second entry above needs `result`.

**On the task's page** a table "Verdicts" has the same, those about the last commit first and the others folded away. `willow status <id>` shows the ones that aren't `old`. The lines of "What
happened" stay. This is the part "checks on the pages" of step 4 of the [stage contract](stage-contract.md#steps), so that is built here and not twice.

**The order of the checks** stays as you decided it for the [stage contract](stage-contract.md#what-the-owner-decided): facts, foreman, commands, pull request.

**Who may overrule whom** stays as it is: a program is never overruled by an agent, since the foreman isn't asked about what a command says. You can't wave a
failed command through either: you mend the cause, or cancel. An `ask` is yours to decide. *Alternative:* the issue would let you overrule a command if the definition
allows it. That is one more way past a check, and I know of no case yet that needs it.

## 3. The pull request after `verify`

*What happens in Beamtalk's definition today.* `verify` ends with `pullRequest: green`, and `ship` asks you to merge (`whenMerged: end`). Beamtalk had 250 commits on
`main` between 24 and 28 December, so a pull request that waits overnight can be in conflict by the morning. In the first three
[that didn't happen](#what-the-trial-showed). The example below is what Beamtalk's guide warns of, not something that was seen.

| Before | After |
|---|---|
| Inbox: "CI and the review on GitHub were green when this was asked. Merge the pull request". You open GitHub, and see a conflict. You come back, and write that it has to be solved | Inbox: "Not green any more: in conflict with `main`. Merge the pull request, or say what has to change". You send it back to `build` from there. The coder gets the reason with it |

- **Who looks:** the process that waits for the merge already (`MergeWatch`, one for each task). It goes on asking each minute whether it is merged. Every 15 minutes it also looks at
  conflicts, checks, threads and reviews, as `PullVisit` does for `verify`.
- **This look only reads.** The one of `verify` can resolve threads and run a job again if you allowed that, and it puts what the coder's clone lacks next to it. At `ship` none of
  that happens while you read the pull request; the last is done once, when the pull request is no longer green.
- **What it writes:** `GateOpened` once more for the same question, with the reason and all that was found. That is how a pull request that was closed is told today, and an answer
  to the question before is refused in the same way. The walk takes what was found from there, so that the coder gets logs, threads and the commands for the conflict as after `verify`, and no thread twice.
  It can't be a `PullRequestChecked`: at an open question the walk of today takes that for a fault in the journal.
- **When:** if it was green and isn't any more, and once more if it is green again. "Not known yet", as after each push to `main`, is no news. The last state is in the journal, so a restart doesn't ask again.
- **In the inbox** the reason comes first. Today the first line is the `prompt` of the definition, which would still say that all is green.
- **If the look isn't possible,** as the permissions have changed, the status says so, and the question whether it is merged goes on.
- **It asks, and doesn't send back by itself,** as you may be about to merge, and a new commit would come in between.
  *Alternative:* back to the stage in `otherwise` at once. That saves you a click, and the work could be done by the morning. For that the
  definition would have to say that you want it.
- **After the merge** nothing is looked at any more. The task is over.

## 4. One count for going back

**A return** is each time that a verdict sends work back to an agent: a command failed, the facts or the foreman sent it back, a push was refused, the pull request isn't green, or `verify` chose a way back.
The page has this list already, with the tokens of each round (`TaskRounds`). The limit has to go by the same rule, or the two would contradict each other.

- **Only the cause counts.** After one return from `verify` the work passes `build`, `note`, `code` and `open` again. That is one return, not five.
- **What you send back doesn't count,** whether with the button, with your answer at `ship` or with a no before a push.
- **At the sixth the task is held.** `willow retry` allows six more, as it is with `FACTORY_MAX_STAGES`. The question says what the returns were:

  > it went back 6 times, so it may be in a circle: 3 times by `just ci-changed`, twice by the foreman, once by `verify`

- **Why six:** two by the foreman, two by a command, one by `verify` and one by the pull request is a bad day, but not yet a circle. It is a guess. The trial has the numbers, and the page shows them today, with nothing built.
- **The five counts stay for now.** They catch the same check failing in a row, which is sooner than six. If the trial shows that the one count is enough, those for the push and
  the pull request can go first.
- **Tokens stay a budget of their own** (BT-7283). A return can cost 20,000 or 2 million, so neither number says the other. The page shows both together already, as tokens by why the work came back.

**The same reason twice.** For a command that is the count of today: whether the same test fails or another one can't be read from its output with certainty. For findings only a model can say
whether two are the same. So the foreman, when it checks `verify`, also gets what `verify` found before, and one more question: "Is one of these the same as one that the work went back for
already? Then answer `owner`." After that you are asked, as with each `owner`. This needs a definition with `result`, which Beamtalk's doesn't have yet.

## 5. Policies

**At the push,** because the service has its own clone there, because what follows exists (push, ask, send back, hold), and because it is the last moment before something leaves the machine.

**For Beamtalk it decides between never and sometimes.** The owner is fine with pushes that nobody is asked about, also to this public repository (`ask: false`). For [missions](missions.md#decided) it was decided before that public
repositories keep the question. That stays the default for everybody else.

*How it would look.* With `ask: true` you are asked before every push, with `ask: false` never. Between the two there is nothing:

```yaml
# permissions.yaml, before
push:
  jamesc/beamtalk:
    token: GH_TOKEN
    ask: true

# after
push:
  jamesc/beamtalk:
    token: GH_TOKEN
    ask: false                          # so only the rules ask
    workflows: true                     # or such a push is refused before any rule is read
    policy: /home/you/factory-rules     # a folder with .rego files
```

```rego
package willow

ask contains sprintf("it changes %s", [f.path]) if {
	some f in input.files
	some place in [".github/", "factory/", "Justfile", "AGENTS.md"]
	startswith(f.path, place)
}

back contains sprintf("%s has %d MB", [f.path, f.megabytes]) if {
	some f in input.files
	f.megabytes >= 1
}
```

| The rules give | What happens |
|---|---|
| neither `ask` nor `back` | it is pushed. With `ask: true` you are asked all the same |
| `ask` | you are asked, with each reason. Your yes is for this commit, as today |
| `back` | the agent gets the reasons, as with a push that is refused today. It counts as a return |
| an error, no answer, or `ask` or `back` is missing or no set of texts | `none`: the task is held and nothing is pushed |

**I tried it on real work:** the last 250 commits on Beamtalk's `main`, most of them one pull request each. With rules for the paths that run with secrets or steer the agents, for files that name dependencies, and for more
than 800 changed lines, you would have been asked for 96 of them, and not for 154. Without the rule for the lines it is 47.
I looked at the whole change each time. For the push of a task that already has a pull request the rules have to go by the new commits, or one approved change to `factory/` would ask at each later push.
Those are the changes as they were merged, not what agents pushed, so take it as the order of magnitude.

**The facts** are one JSON document with a `version`. The service makes them from its own clone and the journal:

```json
{"version": 1, "task": "3f9c", "askedBy": "you", "issue": "BT-7340", "repository": "jamesc/beamtalk", "target": "main",
 "commit": "1f0c2aa…", "commits": 2, "newPullRequest": true,
 "files": [{"path": "src/a.rs", "how": "M", "added": 12, "removed": 3, "megabytes": 0, "last": true, "new": true, "notes": []}],
 "verdicts": [{"says": "pass", "by": "command", "what": "just ci-changed", "onThisCommit": true}],
 "returns": 1, "tokens": 600000}
```

- **`files` has each path that any of the commits touches.** `last` is false if the change is gone again in the last one, since the commits in between are pushed too. `new` is true if one of the commits that
  aren't pushed yet touches it. `notes` has what you are shown today, such as a symbolic link or the placeholder of a key.
- **`onThisCommit`** is only true if the check ran on just this commit, with nothing uncommitted (`CheckResult about:`). The command itself ran in the agent's clone, as today.
- **New work** are the lines and sizes of each file, the open pull request if `ask` is false, and `last` and `new`. The rest is there.
- **Titles and messages aren't in it.** An agent writes them, so a rule that trusts them would let the agent decide.
- **A new field** leaves `version` as it is. If one is renamed or means something else, `version` goes up, and rules that check it fail loudly.
- **They are kept for each push,** in the factory's data, so that you can try a rule on them by hand. The changes of today are kept only if you are asked.

**Who may change the rules:** only who can change your permissions file. The folder must lie outside the factory's data, its definition and all workspaces, or the
permissions are refused at the start. The definition can't name it. The rules are read at each push, and the key `policy` in the journal has a checksum of all files in the folder,
so it says by which rules it was decided. *Alternative:* the rules in the repository, read from the commit of its default branch. Then a change to them gets a pull request and a review, which is
better in a team. But an agent could propose one, and for one person it is more to build. It can come later as a second form of `policy`.

It is no stronger than the permissions file: code that the coder runs can do whatever your user can, so also write to that folder. The checksum shows it afterwards, but doesn't prevent it.

**What I found when trying OPA** (1.23.3), and what the service therefore has to do:

| If | OPA by itself | So the service |
|---|---|---|
| there is no rule `ask` or no rule `back`, or the folder is empty | empty answer, exit status 0 | asks for both sets with `--fail`. Then the exit status is 1 |
| one of several `ask` rules is misspelt, as `aks` | the rule is silent | **can't notice it.** Only a test of the rule does (`opa test`) |
| `ask` or `back` is something else than a set, such as `false` | exit status 0 | checks the answer itself |
| a rule reads a field that doesn't exist | the rule is silent, **which looks like a pass** | gives a schema of the facts with `--schema`. That finds most of them, but not inside a function of your own or with `object.get` |
| a test has the same package as the rules | its rules count as well | leaves out files that end in `_test.rego` |
| a function gets something that it can't handle | the rule is silent | uses `--strict-builtin-errors` |
| a rule asks the network or reads the environment | it may, so it could see the service's keys | takes `http.send`, `net.lookup_ip_addr` and `opa.runtime` away with `--capabilities`, and gives it an empty environment |

**So a mistake in a rule can still look like a pass.** Rules need tests, which `opa test` runs without the factory. One answer took about 20 ms, so no server is needed.

*Alternatives.* **A list of paths,** see below. OPA is better once rules join facts, or if you have some already. **An exit check** `run: opa eval …` works today with no line of code, but it
runs in the agent's clone, has no facts, and can only send back.

### A smaller form: a list of paths

*The owner wanted it on 2026-12-28, and it is built; the [README](../README.md#ask-only-for-some-files) has the rules.* With `ask: false` the entry can name paths for which you are asked all the same:

```yaml
push:
  jamesc/beamtalk:
    token: GH_TOKEN
    ask: false
    askFor:
      - .github/            # what CI runs with secrets. Changes to workflows are refused anyway
      - factory/            # what steers the agents
      - AGENTS.md
      - CLAUDE.md
      - Justfile            # what CI and the exit checks run
      - just/
      - "**/Cargo.toml"     # what is built from elsewhere
      - "**/Cargo.lock"
      - "**/rebar.config"
      - "**/package.json"
```

**What a push without a question exposes:**

1. It is public at once, also what is taken back in a later commit. A key inside a file isn't noticed: the service looks for its secrets only in names and messages (`PushClone checkSecretsIn:`).
2. CI runs the branch's own scripts, before anybody has read them. In Beamtalk the main workflow has a token that only reads, but what a job with secrets runs from the branch could use them.
3. What guards it already: changes to `.github/workflows` are refused, the branch is never forced, `main` changes only by your merge, and the exit checks and `verify` or the foreman look at the work.

- **It covers point 2 in part, and point 1 not at all.** A script that CI calls can lie anywhere, so no list is complete.
- **What it would have asked:** 47 of the last 250 commits on `main` touch such paths. (The 96 above include those with more than 800 lines.)
- **It goes by each path that a new commit touches,** also if a later one takes it back. A name in the list that matches nothing is no error, but `willow check` could say so.
- **Against OPA:** no second program, no facts to document, no rule that is silent by mistake. It can't ask by size or send work back.

## 6. Verdicts from outside

The issue wants verdicts to arrive as events, each for one commit, with a proven sender. GitHub does most of that already:

| The issue asks for | A check or status on the commit, on GitHub |
|---|---|
| it counts for one commit, and a push makes it void | it belongs to a commit |
| the sender is proved | only who may write to the repository can set one, also a workflow in it. The service goes by the name alone, not by who set it |
| of repeated runs the last counts, and the same event twice changes nothing | the service asks how it is now, so there is nothing to count twice |
| a lost event is found by asking | it always asks |
| the stage names what it needs | the required checks of the branch, in GitHub's settings |
| a time limit that names what is missing | `timeout` of `pullRequest: green`; the task is then held and says which checks have no result |
| it works without a public address | yes |

So a security scanner, a second CI or a bot needs nothing in the factory: it sets a **commit status**, and you make that a required one. A check run of another app is read too, but not with a fine-grained token, which
Beamtalk's guide tells you to make: then it looks as if it had never begun, and the task waits until its time is over (`src/pull/git_hub_reader.bt`).

- **`neutral` and `skipped` count as passed,** as they do for GitHub. A sender that couldn't check anything has to report a failure.
- **What that loses:** the service hears of it at its next look, not at once. It only has facts that the code host has. And which checks are needed is in GitHub's settings, not in the definition.
- **On GitLab it is less:** the service reads the latest pipeline of the merge request. Of external status checks and security policies it knows only that they
  still hold the merge (`src/pull/git_lab_hold.bt`), so it waits and says so, but sends nothing back. That stays, until somebody needs it.
- **`waiting-for-pull-requests.md` says to look at Exdura again** once a task waits for several things at once. With this it doesn't: it is still one question to one host.

## 7. What I left out

| | Why | What would bring it back |
|---|---|---|
| A receiver for events (`webhooks/` in the spec, which has words for the proven sender and the id of a delivery) | A public address, a secret and a part that runs all the time, to save minutes in waits of hours. Asking has to stay anyway | Waits in which the next look is what takes long |
| A list of needed verdicts in the definition | It would say the same as the required checks, and the two would drift apart | A verdict that can't be a check on the commit |
| `policy` as a check of a stage | At the push most of it exists. As a check it needs a key in `ofs`, a record of its own and facts from an unfinished clone | Rules that often send back *after* `just ci-changed`, which may take two hours |
| One class for all four checks | They have little in common but the four words: a command has output, the pull request has threads and what was handed over. A command that fails and a red pull request also go different ways | A fifth kind with ways of its own |
| One new record `Verdict` in the journal | A new format that no older build can read, and old journals would still need the old four | the same |
| Overruling a command | No case yet | The first time that you want to |

**What becomes simpler today is little,** to be plain: the page, `willow status` and the JSON read one list instead of four forms, a policy brings no fifth form, and later two of the five counts may go. The checks themselves don't get simpler.

**The spec.** `gates` are where a person decides, and stay that. `scorers` grade finished work and decide no way, so they are no verdicts. It has no word for a check, a verdict or a budget. As nothing here is in the definition,
there is also nothing to put under `x-willow`.

## 8. Old definitions, old journals, a running factory

- **Definitions** are as they were, with `result` or without.
- **Old journals** show their verdicts in the new form at once, as it is made from the records.
- **Open tasks** are folded anew from their journal some seconds after `:sync`, so their count begins with what has happened so far. A task that has gone back often can then be held at its next return. A `retry` lets it go on.
- **An older build** can read what the new one wrote. It shows the reason of the question at `ship`, but the coder then gets only your words, as today. It refuses a permissions file with `policy`, so it can't push without asking by mistake.
- **`:sync` is enough for each step.** No step adds a part that runs all the time. New slots of `Task` and `MergeWatch` need a default and a careful first read, as `AGENTS.md` says.
  A `MergeWatch` that is waiting goes on through a `:sync` without what it needs for the new look, so the task has to start it anew then. That belongs to step 1. Only *using* `policy` needs a restart, once, as the permissions file
  is read at the start.

## What the trial showed

*Open. The owner is trying the foreman's checks on real tasks. There is only a first look so far, at the three pull requests that the factory opened in Beamtalk and that are merged:*

| | From the last commit to the merge | Commits on `main` meanwhile | In conflict with `main` | Commits of the task |
|---|---|---|---|---|
| #7391 | 9 hours, 1.5 of them green | 12 | never | 2, and a merge of `main` |
| #7407 | 17 hours, 5.5 of them green | 59 | never | 2, the second after a review |
| #7453 | 17 hours, 5.5 of them green | 58 | never | 1 |

- **For step 1 that is evidence against hurry.** Each was merged just as it was pushed last. I merged each branch, as it was at the end, with every later commit on `main` up to its merge: there was no conflict at any time. Three are few, though, and small.
- **The way back works.** The review of #7407 asked for changes three minutes after it was opened: the first commit had missed a case. 40 minutes later the mended commit was there. The work went from `verify` back to `build` once, and the second commit says what was found and tests it.
- **No count was near its limit** by what the commits show. Six is far away from that.
- **No check failed on a last commit,** and none turned red while it waited. That and the times of the reviews were looked up on GitHub by another session, the rest is from the commits.
- **Not known yet:** how often work went back before the first push. The journals have that.

*These are the questions that decide something here:*

1. **How often did work go back in each task, and by whom?** That sets the six, or shows that no count is needed beside the tokens. The page of each task has it.
2. **Did one check fail twice for the same reason? Was it a command, the foreman or `verify`?** If `verify` never repeats itself, step 4 falls away.
3. **Was the reason for each return easy to find on the page?** If it was, step 2 is worth less than I think.
4. **Did a task reach `ship`, and was the pull request still green when you merged?** That is the whole case for step 1. So far: three did, and all were still green.
5. **Once pushes go without a question: was there one that you would have wanted to see first?** Its paths belong in `askFor`.
6. **Did the foreman's `back` or `owner` ever contradict a command?** The form says that this can't matter.
7. **Did you want to wave something through that a program had refused?**

## Steps

Most useful first. S is a small pull request, M a normal one, L several.

| | Step | Size | Needs |
|---|---|---|---|
| 1 | **The pull request after `verify`:** the question to merge comes again if it is no longer green | M, at the upper end | none |
| 2 | **The form:** the list in the JSON, on the page and in `willow status`; the commit in `PullRequestChecked` | M | none. Takes over "checks on the pages" from BT-7270. Shows most once the definition has `result` |
| 3 | **One count for going back** | S | none; the number from the trial |
| 4 | **The same finding twice:** a question more for the foreman | S | a definition with `result` |
| 5 | **A [list of paths](#a-smaller-form-a-list-of-paths) for which a push asks** | S | decided: yes, built |
| | A policy with OPA | L | decided: not built |

**Decided:** step 1 now, 2 and 3 after the trial, 4 later. The first look at the trial gives no hurry for step 1, but with pushes that go by themselves and several tasks at once, more pull requests will wait for a merge.
Steps 3 and 4 can be dropped without loss if the trial shows no circles.

*Doing nothing* until the trial is over was my own suggestion after that first look: nothing here is broken in a way that loses work. It costs a look at GitHub before each merge, and a page on which the
four checks look different.

## What the owner decided

On 2026-12-28:

1. **If the pull request is no longer green while you are asked to merge, you are asked.** It isn't sent back by itself.
2. **A task is held after six returns,** until the trial says better.
3. **Pushes may go without a question,** also for the owner's own public repository (`ask: false`). This differs from what I had suggested. For everybody else the default stays to ask.
4. **If a policy is ever built, its rules lie in the operator's own folder.** OPA isn't built now.
5. **The code host is enough as the inbox for verdicts from outside.** No receiver for events.
6. **A failed command can't be waved through.**

7. **The [list of paths](#a-smaller-form-a-list-of-paths) is wanted,** as `askFor`.
