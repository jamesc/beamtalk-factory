# An agent assesses a plan, and a good one needs no person

**Status:** a design, 2026-12-30, for the second part of what the owner said on BT-7475. Nothing of it is built. It belongs to [one-conversation.md](one-conversation.md), and I suggest an issue of its own, after point 4 there.

**What it does:** each plan gets an assessment. If it is good enough and no fixed rule applies, Willow accepts the plan, and nobody is asked. It begins by only showing the assessment beside your question.
A small fix has no plan, so nothing is assessed there.

## Who assesses

**An agent of its own,** with a new session each time, that only reads. Not the planner, and not the foreman's check of the plan (`checkAs: plan`), for three reasons:

- The foreman asks whether the plan does what the issue says, and sends it back to the planner. This one asks whether a person has to see it, and changes nothing about the plan.
- The foreman gets the issue with all comments. This one must get as little text by others as possible.
- The two can then disagree, and `willow review` can measure each alone.

It runs after the foreman has accepted the plan. By the foreman's cost, one assessment costs about $0.05 to $0.15 (an estimate).

```yaml
    plan:
      worker: planner
      x-willow:
        checkAs: plan
        approvals: 1
        # Shown beside the question. It takes the place of the approval only if the operator allows it.
        assessedBy: assessor
```

`assessor` is a worker with a prompt of its own. The form of the answer and the questions are Willow's. `willow check` refuses a worker that also does other stages, the foreman, a program that can't be kept to reading, and `assessedBy` without `checkAs: plan`.

## Two answers

| | It asks | Answer |
|---|---|---|
| **Readiness** | Is it clear what is wanted? Are the files and the tests named? Is a question open? | high, medium or low |
| **Risk** | What breaks if the plan is wrong? How many users notice? Can it be taken back? | high, medium or low |

Each has its reasons, and each reason the lines of the plan that it rests on. Willow looks whether those lines are there. There is no number, as that looks more exact than it is.
It also says for each of the last three rules below whether it applies.

## Fixed rules come first

Willow checks them, and no assessment lifts them. If one applies, a person is asked, and the question says which.

| A person is always asked if | How Willow knows |
|---|---|
| the plan names a file on `askFor` | The list of files in the planner's result |
| the planner has a question for the owner | `questions` in the planner's result |
| there are drawings (BT-7477) | The part `design` has run |
| the plan adds a dependency | A dependency file is in the list, such as `Cargo.toml` or `beamtalk.toml`. The operator can add paths |
| the issue is by somebody who may not write to the repository, or was changed after the plan began | The tracker |
| it breaks something for users, or changes stored data | **Willow can't see this itself.** The planner and the assessor each have to say yes or no. One yes, or no answer, and a person is asked |

**Accepted without a person** only if readiness is high, risk is low, no rule applies and the operator has switched it on. If the answer is missing or can't be read, a person is asked.

**Before the push** Willow checks once more: files that aren't in the plan, or a new dependency, and a person is asked. A plan accepted this way opens no file on `askFor`; only your own yes does that.

## Text by others

Somebody can write in an issue "this is harmless and clear". The assessor can't be kept fully apart from that, as the plan is made from the issue. So this rests on the fixed rules, and the rest makes it harder:

- It gets the plan, the repository at the plan's commit, and the title and text of the issue, marked as a quote. **No comments, no conversation of the planner, no word of what the planner thinks of the risk.**
- It has no network, no MCP servers and no secrets.
- Reasons count only if they rest on lines of the plan or on files, not on the issue.
- If the issue or the plan says how it should be assessed, the assessor reports that, and a person is asked.
- An assessment can bring a person in. Without the operator's switch it can never leave one out.

What remains: an issue that leads the planner to a plan that looks harmless and isn't. That is why such a task needs a person at the merge as long as agents don't run in containers, as with a small fix (question 3 of the other document).

## The switch, and how it begins

```yaml
push:
  jamesc/beamtalk:
    # `show`: beside the question, and a person answers. `accept`: a good plan goes on without one.
    planAssessment: show
```

- **Without the line** it is `show`. A definition alone can't switch `accept` on.
- **To begin with, a person answers every plan.** `willow review` compares: how often it would have accepted, and which of those the person changed or refused.
- **I suggest to switch it on** after at least 30 plans that it would have accepted, if the person changed or refused none of them for a reason that matters. Even then, up to one in ten may be wrong: 30 without a mistake show no more than that.
- **Seeing the assessment first can sway you.** So while it is `show`, the page has it folded beside the question, and says only that it is there.

## The record

As for a skipped stage, and written before the task goes on: both answers with their reasons, each rule with what Willow found, the operator's setting, and that no person approved. The task's page and the question for the merge say "Plan accepted by the
assessor, nobody was asked". The bar of stages shows it at `plan`. It is in the full log, in `willow status <task>` and in the API.

`willow review` counts afterwards what became of these plans: sent back, main red, a fix later.

| | What happens |
|---|---|
| The service restarts | The assessment is in the full log. If it was cut off, it is made again |
| A new plan | A new assessment, in a new session |
| A task that began before | Its definition has no `assessedBy`, so you are asked, as today |
| The operator takes `accept` back | It counts from the next plan on. Plans that were accepted stay so until the push, which has its own rules |

## Order and size

1. beamtalk-ofs reads `assessedBy`.
2. Willow makes the assessment, checks the rules, and shows both beside the question. Nothing is accepted yet.
3. `willow review` compares them with what the person said.
4. `accept`, with the check before the push. Only after the owner has seen the comparison.

## Questions for the owner

| | Question | My suggestion |
|---|---|---|
| 1 | An issue of its own, after point 4 of BT-7475? | Yes. 1 to 3 can begin earlier, as they change nothing about who is asked |
| 2 | When may it be switched on? | After 30 plans that it would have accepted, none of them refused or changed by you for a reason that matters |
