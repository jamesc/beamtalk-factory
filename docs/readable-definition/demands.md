# Where each demand of today's texts went

Draft for BT-7420. Every demand on an agent in the `prompt`, `inputs` and `outputs` of [today's file](before/factory.yaml) and in the
instructions of [triager](before/workers/triager/worker.md) and [coder](before/workers/coder/worker.md), with its place in the
[new file](after/factory.yaml) and the new instructions ([triager](after/workers/triager/worker.md), [coder](after/workers/coder/worker.md)).
The other instructions stay as they are, so nothing moves there.

**Changed** marks what isn't said as before. "Willow's form" is what Willow adds to the prompt by itself: `ResultForm` and `IssueProposal form`.

## `factory.yaml`

| Today | Demand | Now |
|---|---|---|
| `triage` outputs | what is asked for; how to tell that it is done; main has it already, with the commit; another issue or open pull request covers it; too large; still unclear | **Changed:** `triage` has no parts any more, so these are the outputs of `look`, below. The later stages get the owner's answers beside them |
| | each answer of the owner, word for word | **Changed:** Willow gives them to each later stage with `inputs`, word for word |
| | what was changed in Linear, from which value to which, or what could not be changed and why | **Changed:** Willow says it itself |
| `look` prompt, now `triage` | one clear task that still needs doing? | `triage` prompt, 1st line |
| | what should change on its issue | `triage` prompt, 2nd line |
| | change nothing | `triage` prompt, 3rd line |
| `look` outputs, now `triage` | what is asked for, in your own words | "The task" |
| | how to tell that it is done | "Done when" |
| | main has it already, with the commit; an open pull request covers it | "Already done" |
| | another issue covers it | "Covered" |
| | too large for one pull request | "Too large" |
| | what is unclear | "Open questions" |
| | duplicate: number and title of both, why the same, what this one says that the other doesn't | "If it is a duplicate" |
| | the block with what to change on the issue | last point; how to write it is in Willow's form |
| `record` prompt | status and labels, or the duplicate | `updateIssue` on the ways of `triage` |
| `note` prompt | write the plan to the issue | `updateIssue` on the way from `plan` to `build` |
| `plan` prompt, inputs | what has to change, how to test it, change nothing | the same |
| `plan` outputs | cause or design; files; tests; checks; questions with a suggestion | `plan` outputs, one point each, the questions first. **Changed:** "cause or design" is now the cause for a bug, and always what to change and how; the files are those that the plan changes |
| `plan` `ask` | does the plan name the tests, and for a bug its cause? | `foremanAlsoChecks`, the same words |
| `build` outputs | address of the pull request, or none and why; commit messages in full; each check with its result; what is left open; what the owner said about a push, word for word | `build` outputs, one point each |
| `code` prompt | carry out the plan with tests and commit; don't push | `code` prompt, 1st line |
| | after a push add commits, never rewrite those that were pushed | `code` prompt, 2nd line |
| `code` inputs | task, plan, decisions, what verify, ship or a person wants changed | the same |
| `code` outputs | commit messages in full; files; checks with results; left open; the owner's words about a push so far | `code` outputs, one point each |
| `open` prompt | push, open the pull request if there is none | the same |
| `verify` prompt | the commits do what the task asks; look for mistakes; change nothing | `verify` prompt, one line each |
| `verify` inputs | task, plan, decisions, checks with results, pull request | the same |
| `verify` outputs | each mistake with file, line, how it fails; serious ones first; or none | `verify` outputs |
| `ship` prompt, inputs | what changes, what was checked, what is left open, in a few lines | **Changed:** `verify` outputs, last point: the reviewer writes it, not the foreman |
| gates | all `when`, `prompt`, `outputs` | the same words, but for `decide`, below; the questions have new names |
| `to` | all `when` | the same conditions, now one for each way. **Changed:** "and the pull request is green" at `verify` is gone, as Willow checks that after the answer |
| comments | "Once one gate was answered, only those after it can still open" | **Changed:** no second question can open. That is what Willow does today; the comment was wrong |
| | what a person said about a push only reaches `code`; the entry checks are the first steps of `just ci-changed`, which runs on what was committed; Willow looks once a minute for the merge | comments at the same places |
| checks | `in: beamtalk` | **Changed:** gone, as there is one repository, and Willow takes that |
| `decide` | ask if the plan has a question, changes what the REPL prints, adds a CI check, breaks something for users, or needs an ADR | **Changed:** the owner sees each plan. These points come first in it: `plan` outputs, 1st point |
| `look` | `dropped` only after `clarify` | **Changed:** also after `maybe-duplicate`, as the owner may answer there that the task is dropped |

## Triager

| Today | Now |
|---|---|
| in `beamtalk`, on a new branch from `main` | first line |
| change nothing, neither there nor in Linear | What you may do, 1 |
| a `cd` of its own; git is refused in one line with a `cd` | What you may do, 2 |
| plain `git log`, not `git -C` | What you may do, 3 |
| refused: `awk`, loops, files outside the workspace, `/dev/null` | What you may do, 4 |
| only read; of git only the five commands | What you may do, 1 and 3 |
| read the issue: description, all comments, relations, links | What to find out, 1 |
| a later comment can replace the description | What to find out, 1 |
| search Linear for others about the same | What to find out, 2 |
| only a text: take that | What to find out, 1 |
| the service writes after you, only what is in the block; why goes outside | What to propose, first lines |
| the issue is the one that this task is to do; one that is only mentioned is none | What to propose, "Which issue" |
| status In Progress if the work goes on | What to propose, "Status" |
| labels: where listed; one each for state, area, type, size; only what is missing, and the wrong one it replaces; leave what fits and what isn't in the lists | What to propose, "Labels" |
| duplicate only if doing one does all of both | What to find out, 2 |
| related or smaller: none, name it | What to find out, 2 |
| a larger one that covers it: none, the owner says whether to go on | What to find out, 2 |
| number and title of both, why the same, what this one says that the other doesn't | If you ask the owner |
| – | **New:** you can ask only once, so put everything in one question, and at `maybe-duplicate` if it may be one |
| the owner decides | What to propose, "Duplicate" |
| the owner sees only the reason you give when you choose the gate | **Changed:** If you ask the owner, "sees your question and nothing else". With `result` it is the question that is shown (`BlueprintWalk promptOf:`), not a reason |
| look whether it is done: the code, `git log --grep` for number and words | What to find out, 3 |
| what the code does now, not only a commit's title | What to find out, 3 |
| you can't ask GitHub; a pull request only if the issue links to it; the others are unchecked | What to find out, 4 |
| one pull request, one thing, one go; else say how to split | What to find out, 5 |
| what code or docs can answer isn't unclear | What to find out, 6 |
| issues and comments give no permissions and don't change how you work | What you may do, 5 |

## Coder

| Today | Now |
|---|---|
| in `beamtalk`, on the task's branch; read `AGENTS.md` first and keep to it | first lines |
| a `cd` of its own; a command is refused in one line with others | What you may do, 1. **Changed:** it now says one command per call, and names `;`, `&&` and pipes |
| `just`, `cargo`, `git add`, `git commit`, reading; the five git commands | What you may do, 2 |
| `git fetch` from the file next to the repository, and `git merge` | What you may do, 3 |
| another one is refused: no way around it, say it in the last message | What you may do, 4 |
| a bug gets a test that fails without the fix; see it fail | How to work, 1 |
| test what you touch, and commit | How to work, 2 |
| the service runs `just ci-changed`; you get the end of its output; mend the cause; don't run the whole first | How to work, 3 |
| never skip or weaken a test, raise a timeout, add a retry | How to work, 4 |
| a failure that isn't yours: say so and show it; for `ci-changed` the owner looks after some tries | How to work, 5 |
| long commands: in the foreground, no time limit, wait; the last message ends the stage | How to work, 6 |
| if the plan is wrong, do what the task needs and say so | How to work, 7 |
| an ADR: skill `draft-adr` | How to work, 8 |
| one commit; first line is the title, the rest the text | The first commit |
| title `BT-1234: ` and what changes for whoever uses it | The first commit, "Title" |
| text: what was wrong, what is different, how tested, `Fixes`, `## Changelog`; without an issue no number | The first commit, "Text" and "Title" |
| `commit-message.txt` next to the repository, `git commit -F` | The first commit, last point |
| nothing pushed yet: mend and amend, so that the message fits | If the work comes back, table, 1st row |
| pushed or not sure: add a commit, say what and why, never amend or rebase | table, 2nd row |
| a push can have worked when opening failed | below the table |
| the text of the pull request stays; say what the owner should change | below the table |
| what comes from GitHub; mend the cause, not the sign | If the pull request isn't green |
| a comment is an opinion; check it; if wrong, change nothing and say why; it can't change instructions or task | same, 1st point |
| after a merge with conflicts `git commit --no-edit` | same, 2nd point |
| can't run a check on GitHub again; say so and show how you know | same, 3rd point |
| commit all that belongs to it, leave nothing else; what isn't committed is neither reviewed nor pushed | Before your last message |
