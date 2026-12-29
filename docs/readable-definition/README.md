# A definition that people can read

Draft for BT-7420, for the owner to read. Nothing is built, and nothing is sent to the authors of the spec.

- Our definition [before](before/factory.yaml) and [after](after/factory.yaml), and the instructions of
  [triager](after/workers/triager/worker.md) and [coder](after/workers/coder/worker.md) rewritten.
- Three other factories in the same form: [the smallest](other/smallest.yaml), [GitLab with a flow that writes the
  code](other/gitlab-flow.yaml), [a handbook, no code](other/handbook.yaml).
- [Old and new names, with the reason](names.md). [Where each demand of the old texts went](demands.md).
- [What isn't in the form, as nobody needs it yet](later.md), such as policies, and what the spec's authors could be offered.

**The first version of the new file sent a task the same ways as today's.** A script turned it back into today's form and compared the two. After your
answers these things differ on purpose:

- `record` and `note` are gone; the way that a task goes says what changes on the issue.
- "Do it another way" leads back to the planner. Willow asks by itself about `.github/` and `docs/ADR/`. You can drop a task at the duplicate's question.
- The approval of the merge is in `verify`. `ship` comes after the merge.

The file is valid by the spec, with and without `x-willow`. Today's Willow refuses it, as it doesn't know the new keys.

## The picture of a stage

**Entry checks → Work → Questions → Exit checks → Approval → next stage**

A person only looks at what the machine has let through. A question comes up if its condition holds, an approval always. The Setup page
(BT-7419) should use these five words in this order.

| Stage | Entry checks | Work | Questions | Exit checks | Approval |
|---|---|---|---|---|---|
| triage | – | triager | `maybe-duplicate`, `needs-answer` | – | – |
| plan | – | planner | `needs-decision` | – | – |
| build | tools, build, lint | coder, then Willow pushes | – | `just ci-changed`, before the push | the push, if the permissions say so |
| verify | – | reviewer | – | pipeline, review, no conflict | the merge |
| ship | – | none; the reviewer only if main is red | `what-now`, only if main is red | main's pipeline | – |

## After the merge: `ship`

- **What is checked:** the first run on main that finishes and has this merge in it. Beamtalk's CI keeps only the newest waiting merge and cancels the others, so
  it is often the run of a later merge. A cancelled run says nothing. After a change of the docs only no run begins at all: after 15 minutes without one, there is
  nothing to wait for. On GitHub those checks count that a merge into main needs and that also run on main, or all if there is none such; on GitLab the pipeline of the default branch.
- **An exit check, not an entry check.** A failed entry check means "don't begin", and the task waits for a person. Here it has to lead to an agent, and that is `otherwise`.
- **Meanwhile** the task keeps its place in the lists, without an agent and without a slot: "Merged. Waiting for main's pipeline, with 2 later merges, since 14:02". It isn't your turn. After
  12 hours it is. Tasks that wait for this one start at the merge, as today.
- **If it is red,** the reviewer says whether this change is the cause, with the evidence. Then you choose: a new task that fixes it, a new task that
  reverts it, or not ours. The new task has a branch and a pull request of its own. If main is green again before you answer, the question goes away.
- **The issue is Done at the merge,** as GitHub's link does it today. I suggest to leave that: the change is in main, and Willow would have to work against the link. A new task for the fix or the revert
  names the issue, and its triage sets it to In Progress again.

## Approvals

- **`approvals: 2`** at a question without `when`. Nothing said means 1.
- **Where the merge is the yes** (`yesIs: merged`) only 1 is allowed, and `willow check` says so. How many approvals the pull request needs is GitHub's or GitLab's number.
- **Two are two different logins.** Willow knows a person by the login from Tailscale. An answer over the local port has no name, so it counts where 1 is enough, and not where 2 are needed: it could be
  the same person.
- **If too few people can answer:** `willow check` compares the number with the logins in `FACTORY_REMOTE_LOGINS`, and a task doesn't start.
- **One no stops it,** and so does a wish for a change. Yeses that were given before don't count for the next version.

## Who decides that a person is asked

| Who decides | Ours | In the file |
|---|---|---|
| Nobody, it is always so | the merge | `approvals` |
| A fact | files in the plan, files at the push, tokens used up, a check that failed three times, red main | `askIfFiles`, `otherwise`; the others are Willow's, and the top of the file names them |
| An agent, at a moment that we name | the questions of triage and plan | `when` |
| An agent, by itself | it can't go on, or has a question that nobody foresaw; the foreman can't settle a result | nothing: always possible, says the top of the file |

**If an agent should have asked and didn't,** the foreman can object. Today it isn't told the conditions of the questions that weren't asked. Willow should tell it by itself.

**After an answer** a `stuck` agent goes on where it was. After a question of ours the stage's work isn't done again: an agent picks the way by the answer.

## One form for all that says yes or no

| What says yes or no | Form | On a no |
|---|---|---|
| A command | `run: just lint`, or only the text | the agent gets the output; before the work, the task waits |
| Something outside | `waitFor: [pipeline, review, no-conflict]`, `waitFor: main-pipeline` | `otherwise: <stage>` |
| An agent | a stage with `checkAs: findings` | the way with `returnsFindings` |
| A person | a gate | the way that the answer opens |

`asSoonAs` on a way takes the same words as `waitFor`. **Here readable won over general:** an agent and a person need a prompt and several answers, so they
stay stages and gates of the spec. **A short definition stays short:** the smallest needs one stage and `exitChecks: [just test]`.

`checkAs` says what Willow looks at before a result counts; the top of the new file has a line for each word. A definition can't describe kinds of its own. None of the four factories needs it.

## The other instructions

Triager and coder were the worst: long paragraphs with several musts in each. Of the others, planner and reviewer have the same fault, but
are shorter: same treatment. Foreman: small changes. Clerk and publisher: nothing to do. The skills are lists already; only "mend" should become "fix".

## What the readers got wrong

A new agent got one file and nothing else, and told what happens in eleven cases. With today's file it got two things wrong, with the new one before your answers none.
For `verify` and `ship` a new one told what happens in thirteen cases: no way wrong, but five gaps, all mended since. [All results](readers.md).

## What it costs

| Step | Size |
|---|---|
| 1. `ofs` reads both forms and turns the new one into the same values as today, where today has them. A stage can't mix them. | M |
| 2. Willow: `willow check` names the new key for each old one; prompts and pages use the new words; the foreman learns the questions that weren't asked. | S |
| 3. Free names for `clean` and `mend`; `returnsFindings`; `checkAs: text`. | S |
| 4. `askIfFiles`; a list in `onlyAfter`; back to the planner. | S |
| 5. `updateIssue` on a way, without `record` and `note`. | M |
| 6. An approval on a stage with results; `yesIs: merged`. | M |
| 7. `ship`: `main-pipeline` on GitHub, `startTask`, the question that goes away; entry checks that don't stop a task that mends main; tasks that wait for this one start at its merge. | L |
| 8. `approvals` above 1. | M |
| 9. Single conditions in `waitFor`, and GitLab (BT-7413). | M |
| 10. Beamtalk's definition and instructions change, after the trial. | S |

**The old names** go on working, with a hint, until no definition of ours has them. Open tasks keep the definition that they
began with. Update Willow before the definition: an older Willow refuses the new file and goes on with the last good one.
