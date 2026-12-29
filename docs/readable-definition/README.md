# A definition that people can read

Draft for BT-7420, for the owner to read. Nothing is built, and nothing is sent to the authors of the spec.

- Our definition [before](before/factory.yaml) and [after](after/factory.yaml), and the instructions of
  [triager](after/workers/triager/worker.md) and [coder](after/workers/coder/worker.md) rewritten.
- Three other factories in the same form: [the smallest](other/smallest.yaml), [GitLab with a flow that writes the
  code](other/gitlab-flow.yaml), [a handbook, no code](other/handbook.yaml).
- [Old and new names, with the reason](names.md). [Where each demand of the old texts went](demands.md).
- [What isn't in the form, as nobody needs it yet](later.md), such as policies, and what the spec's authors could be offered.

The new file sends a task the same ways as the old one. A script turned it back into today's form and compared the ways,
results, questions, checks and limits: two things are new: `askIfFiles` (question 3), and that you can drop
a task at the duplicate's question too. Today no way is open for that answer.
It is valid by the spec, with and without `x-willow`. Today's Willow refuses it, as it doesn't know the new keys.

## The picture of a stage

Your four parts, and the questions. This is the order in which they happen:

**Entry checks → Work → Questions → Exit checks → Approval → next stage**

- **Approval comes after the exit checks,** so a person only looks at what the machine has let through. What is only true
  after the yes, such as "it is merged", is `asSoonAs: merged` on the way that it opens.
- **A question comes up only if its condition holds. An approval always comes.** The spec already tells them apart: a gate
  with `when`, or without. That is too easy to overlook, so an approval also says `approvalBy`.
- YAML can't show the order fully: entry and exit checks stand together under `x-willow`. The Setup page (BT-7419)
  can, and should use these five words in this order.

| Stage | Entry checks | Work | Questions | Exit checks | Approval |
|---|---|---|---|---|---|
| triage | – | triager looks (`look`), Willow updates the issue (`record`) | `maybe-duplicate`, `needs-answer` | – | – |
| plan | – | planner | `needs-decision` | – | – |
| build | tools, build, lint | Willow writes the plan to the issue (`note`), coder (`code`), Willow pushes (`open`) | – | `just ci-changed`, before the push | the push |
| verify | – | reviewer | – | pipeline, review, no conflict | – |
| ship | – | foreman sums up | – | – | `merge` |

What is odd:

- **`record` and `note` aren't stages.** They only update the issue. [As something that a stage does when it
  ends](other/triage-in-one-stage.yaml) they need no stage, no worker `clerk`, and no second list of outputs (question 1).
- **`verify` and `ship` are one stage** by your picture: review, exit checks, approval. That needs approvals
  on a stage that has results, which Willow doesn't have today (question 2).
- **The approval of the push** isn't in the file but in the permissions, as it belongs to the machine and not to the project.

## Who decides that a person is asked

| Who decides | Ours | In the file |
|---|---|---|
| Nobody, it is always so | merge | `approvalBy` |
| A fact | files at the push, tokens used up, a check that failed three times | `askIfFiles`; the others are Willow's, and the top of the file names them |
| An agent, at a moment that we name | the three questions | `when` |
| An agent, by itself | it can't go on, or has a question that nobody foresaw; the foreman can't settle a result | nothing: always possible, says the top of the file |

**What could be a fact in our three questions?** In `needs-decision`: a new CI check and an ADR, by the files in the plan. Not what
the REPL prints, nor what breaks for users. In `maybe-duplicate`: nothing, as Linear only knows duplicates that somebody has marked.
In `needs-answer`: "a larger issue covers it" if it is the parent in Linear, the rest not.

**If an agent should have asked and didn't,** the foreman can object today. But it isn't told the conditions of the
questions that weren't asked. Willow should tell it by itself; the form needs nothing for that.

**After an answer** a task goes on in one of two ways. A `stuck` agent goes on in the same stage, where it was. After a
question of ours the stage ends: its work isn't done again, and an agent picks the way by the answer. So "do it another way" at the plan goes to
the coder, with the old plan and the answer (question 4).

The definition shapes the condition, the text, the buttons and where each answer leads. Willow keeps the rest: `stuck`, the token limit, words to a
working agent. A task waits for an answer without limit.

## One form for all that says yes or no

| What says yes or no | Form | On a no |
|---|---|---|
| A command | `run: just lint`, or only the text | the agent gets the output; before the work, the task waits |
| Something outside | `waitFor: [pipeline, review, no-conflict]` | `otherwise: <stage>` |
| An agent | a stage with `checkAs: findings` | the way with `returnsFindings` |
| A person | a gate | the way that the answer opens |

The first two take the same `timeout` and `otherwise`. **Here readable won over general:** an agent and a person need a prompt and
several answers, so they stay stages and gates of the spec instead of entries in a list of checks.

**Short and long.** The smallest factory needs one stage and `exitChecks: [just test]`. Results, limits and questions come only when needed.

**Kinds of output.** `checkAs` says what Willow looks at before a result counts, `commits`, `plan`, `task`, `findings` or `text`; the top of the new file has a line for
each. With `text` only the foreman reads it. A definition can't describe kinds of its own. None of the
four factories needs it: the handbook gets by with `text`, `commits` and `findings`.

## The other instructions

Triager and coder were the worst: long paragraphs with several musts in each. Of the others, planner and reviewer have the same fault, but
are shorter: same treatment. Foreman: small changes. Clerk and publisher: nothing to do. The skills are lists already; only "mend" should become "fix".

## What the readers got wrong

A new agent got one file and nothing else, and told what happens in eleven cases. With today's file it got two things wrong, with the first new version one, with the
present one none. A new reviewer confirmed that no demand on an agent is lost. [All results](readers.md). The new file is longer: 312 lines, not 254.

## What it costs

| Step | Size |
|---|---|
| 1. `ofs` reads both forms and turns the new one into the same values as today. A stage can't mix them. | M |
| 2. Willow: `willow check` names the new key for each old one; prompts and pages use the new words; the foreman learns the questions that weren't asked. | S |
| 3. Free names for `clean` and `mend`; `returnsFindings`; `checkAs: text`. | S |
| 4. `askIfFiles`; a list in `onlyAfter`. | S |
| 5. Beamtalk's definition and instructions change, after the trial. | S |
| 6. If you say yes: questions 1, 2 and 4. | M |
| 7. Single conditions in `waitFor`, with GitLab (BT-7413). Until then only all three together. | M |
| 8. Named people in `approvalBy`. Willow knows one person today, so `owner` is all that works before. | L |

**The old names** go on working, with a hint, until no definition of ours has them. Open tasks keep the definition that they
began with. Update Willow before the definition: an older Willow refuses the new file and goes on with the last good one.

## Questions for you

1. **Shall updating the issue be something that a stage does when it ends,** so that `record` and `note` go away? I suggest yes, in step 6.
2. **Shall `verify` and `ship` become one stage?** I suggest yes, with question 1. The reviewer then also writes the few lines that you read before you merge.
3. **Shall Willow always ask you about a plan that changes `.github/` or `docs/ADR/`,** also if the planner sees no need? I suggest yes.
4. **Shall "do it another way" lead back to the planner?** Today the coder gets the old plan and your answer. I suggest yes.
5. **Results on the ways, instead of the table `results:` that you saw earlier?** I suggest the ways, as each condition then stands once.
6. **Are named people for approvals needed soon?** I suggest to wait until a second person uses Willow.
