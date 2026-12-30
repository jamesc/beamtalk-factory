# One agent from the plan to a pull request that is ready, and stages that can be skipped

**Status:** a design for BT-7475, 2026-12-30. Nothing of it is built. The owner has approved the four points; the
[questions at the end](#questions-for-the-owner) are open.

**Today** each visit to a stage starts a new session. A coder that gets work back from `verify`, and a coder after the planner, read the
code again with only notes in hand. In the first task that was measured, the coder worked five times.

| | Point | What it takes |
|---|---|---|
| 1 | The coder keeps its conversation when work comes back | A new key, `session` |
| 2 | The planner goes on as the coder after your yes | The same key. [I suggest to wait with it](#text-by-others-in-a-session-that-can-write) |
| 3 | One stay in `build` until the pull request is ready | No new key: a third stage in `build`, which `factory-wait` learns to do |
| 4 | A small task skips `plan` | A new key, `onlyIf`, and a new line in the [operator's permissions](#4-what-may-skip-the-plan) |

## 1. How the definition says it

### What plain OFS can do

OFS has one rule (its spec, 5.3): a stage whose worker is the worker of the scope around it runs in that worker's session. Any other stage is a run of its own.

| | With OFS alone | Why that isn't enough |
|---|---|---|
| Point 1 | Yes, if `verify` moves into `build`, so that the work never leaves the scope | The scope's worker reads the answers to questions in its scope. So the coder would read what you say to the reviewer's findings |
| Point 2 | No | One session means one worker, and a worker has one set of permissions. The planner would have the coder's right to write, before your yes |
| Point 3 | Yes: `code`, `open` and `ready` are stages of `build` | It is enough |
| Point 4 | The way from `triage` to `build` with its `when` | Nothing checks what the agent judged |

Point 2 needs a key in any case. The same key does point 1, and `verify` stays where it is.

### `session`

```yaml
    plan:
      worker: planner
      x-willow: {session: author}
    build:
      worker: coder
      x-willow: {session: author}
```

**Stages with the same word share one conversation,** also when a stage is entered again. The word is free. Without the key all is as today.

- **The worker of the present stage gives everything else:** permissions, keys, MCP servers, instructions, model.
- On a stage with stages it counts for those that its own worker does, here `code`. `open` and `verify` have other workers and no `session`.
- `willow check` refuses it if the workers have different agent programs, on a stage of the service, for the foreman, and on a stage with `checkAs: findings`.
  So the reviewer can't get the coder's conversation by mistake.
- Other tools ignore the key and start a new session. The stages still hand on their `outputs`, so the definition works there too.

### `onlyIf`

It stands on a way in `to`. The way is open only if all of it is so.

| In `onlyIf` | Willow checks it | On what |
|---|---|---|
| `label: S` | when the agent picks the way | the issue in the tracker, with what `triage` proposes |
| `files: 5`, `lines: 100` | before each push, and again before a merge | the commits, in Willow's own clone; added and deleted lines, tests too |

If the change is larger, Willow doesn't push. The stage that pushes gets one more result of Willow's own, `too-large`, beside `pushed`, `declined` and
`not-pushed`. Its way leads back to `plan`. The limit no longer holds once you have approved a plan.

### Beamtalk's definition

Only what changes, against [jamesc/beamtalk#7639](https://github.com/jamesc/beamtalk/pull/7639). What isn't shown stays, with its comments. `triage` gets one more way, and it is the
example of a skipped `plan`:

```yaml
    triage:
      to:
        - stage: build
          when: >-
            It is a small fix with one obvious way to do it, nobody has to decide anything, and nothing changes
            for users but that the mistake is gone.
          # Willow offers this only if the operator allows it with `withoutApproval`.
          x-willow:
            result: small
            updateIssue: status-and-labels
            onlyIf: {label: S, files: 5, lines: 100}
        - stage: plan
          when: The work can be planned.
          x-willow: {result: clear, updateIssue: status-and-labels}
        # The other three ways stay.

    plan:
      worker: planner
      prompt: Find out what has to change and how to test it. Change nothing.
      inputs: >-
        The task, what triage found with the owner's answers, an earlier plan with what was said to it, and what was
        done already if the task turned out larger than triage thought.
      # outputs as before
      to:
        - stage: build
          when: The plan can be carried out, with what the owner decided.
          x-willow: {result: ready, updateIssue: add-comment}
      x-willow:
        # One conversation with build. Until the owner's yes it can only read. This line is point 2.
        session: author
        checkAs: plan
        approvals: 1
        foremanAlsoChecks: Does the plan name the tests, and for a bug its cause?

    build:
      worker: coder
      # outputs as before
      start:
        to: code
      stages:
        code:
          worker: coder
          prompt: |
            Carry out the plan, with tests. If there is none, the task is small: do what triage says, and no more.
            Run the tests of what you changed until they pass, and commit. Don't push.
            If something has to change after a push, add commits. Never rewrite those that were pushed.
          # inputs, outputs, entryChecks, exitChecks as before
          to:
            - stage: open
              when: The work is done and committed.
              x-willow: {result: done}
        open:
          worker: publisher
          prompt: Push the branch, and open the pull request if there is none yet.
          x-willow: {draft: true}
          to:
            - stage: ready
              when: It was pushed.
              x-willow: {result: pushed}
            - stage: end
              when: The owner wants no pull request.
              x-willow: {result: declined}
            - stage: code
              when: It was not pushed. The owner wants changes first, or Willow says what has to be fixed.
              x-willow: {result: not-pushed}
            - stage: end
              when: The change is larger than a task without a plan may be.
              x-willow: {result: too-large}
        # Willow waits here, and no agent works. What is wrong goes straight back to code.
        ready:
          worker: watcher
          prompt: Wait until the pull request is ready.
          x-willow:
            exitChecks:
              - waitFor: [pipeline, no-conflict]
                otherwise: code
                updateBranch: just build
                timeout: 24h
              - waitFor: review
                otherwise: code
                timeout: 48h
          to:
            - stage: end
              when: The pipeline and the review are green, and no comment is open.
            - stage: code
              when: Something has to be fixed.
      to:
        - stage: verify
          when: The pull request is ready.
          x-willow: {result: pushed}
        - stage: end
          when: The owner wants no pull request.
          x-willow: {result: declined}
        - stage: plan
          when: The change is larger than a task without a plan may be.
          x-willow: {result: too-large}
      x-willow:
        session: author

    verify:
      # As before, but one entry is enough. It is right at once if nothing has changed since `ready`.
      x-willow:
        checkAs: findings
        exitChecks:
          - waitFor: [pipeline, review, no-conflict]
            otherwise: build
            updateBranch: just build
            timeout: 24h
```

`verify` now begins after the pipeline and not beside it, so a smooth task takes as much longer as the reviewer works. In return the reviewer
reads each version once, and only one that is green.

## 2. The four points in use

| | The service restarts | The session can't be resumed | A task that began before |
|---|---|---|---|
| **1** | The full log has the session's id, as today. A step that was cut off is sent again in the same session | A new session with the notes of today: plan, answers, last output, what has to change. The task's page says so and why | Keeps its definition, which has no `session`: a new session for each visit |
| **2** | Which stage it is, and so what the agent may do, comes from the full log. No yes there, no right to write | The coder starts new, with the approved plan. That is what happens today | The same |
| **3** | Willow looks at the pull request again. The log has when the wait began | As 1 | Goes from `build` to `verify` and waits there |
| **4** | Willow measures the commits anew before each push. Nothing is kept in memory only | Nothing changes: the limits don't depend on a session | Has no such way |

- **When a session can't be resumed:** another agent program, a new working copy, a file that the program has deleted, a program that can't do it, or one that is
  [too long](#5-long-conversations). The prompt always has the notes, since Willow only learns while starting whether the old session is there.
- **Codex** keeps its sessions in a folder for each worker (`CodexHome`), so the coder wouldn't find the planner's. For point 2 the folder gets the name of the `session`,
  and so does the home directory that [containers.md](containers.md) plans for each agent of a task.
- **An older build** refuses a task with these keys. It gets the next free format of the full log.
- **`:sync`** is enough for the update.

### Point 3: what the agent gets, and when

- **A failed job:** today Willow waits until every job has ended. In `ready` it goes back to `code` 10 minutes after the first required job has
  failed, or sooner if all have ended. So two failures that come close together cost one round.
- **A review comment:** as today, once the review is finished or its time is over, so that all of it comes at once.
- **Each round** still runs the exit checks of `code` and the foreman. It no longer runs `verify`.

### How the foreman checks a stay that lasts for hours

- It starts new for each result of `code`, and gets the issue, the plan, why the work came back, and **all changes against the main branch**, not only the last commit. So work that drifts away from the
  plan bit by bit shows.
- It never gets the conversation, only the result.
- The third time in a row without green the task needs you. That is `PullWait maxRounds` of today, and it holds for the whole stay. The one count for all ways back
  ([verdicts.md](verdicts.md), section 4) takes its place when it is built.

## 3. Permissions, and text by others

An agent that didn't know this design looked at this part, in the code of today. Where it disagrees with what was approved, this says so.

**What it rests on:** permissions are no sandbox (SPEC.md, "What agents may do"). A coder that may run `just` can change the `Justfile` and so run anything as the
service's user. The rules here stop mistakes and simple attempts. Against an agent that has been turned, only containers help, and no worker runs in one yet.

### From reading to writing

Willow works out the permissions, keys, tools and MCP servers anew each time it starts an agent program, also when it resumes a session. That is so today for both programs. What has to be added:

| Rule | Why |
|---|---|
| A process ends with its stage. The next stage starts a new one, which resumes the session | Today a running process gets the next turn if only the session's name is the same (`Task askFor:`). With a shared name the planner's process would get the coder's work, or the coder's process would plan with the right to write |
| Willow writes the right to write into the full log before the coder starts, and only after your yes | After a restart it is clear what holds |
| Back in `plan`, the agent can only read again | The stage decides, not what the session was allowed before |
| The first message of each stage says what the agent may do now | The conversation still has "change nothing" in it, or the other way round |

`scripts/check_permissions.py` gets these cases for both programs: start with read and resume with write, and the reverse, then try to write, to run a command and to use an MCP tool.
It needs a signed-in program, so it is run only when the owner says so.

### Text by others in a session that can write

**Points 1 and 3.** Review comments and the logs of failed jobs reach a coder that can write today too, marked as quotes, and comments only from people who may write
and from the listed bots. Nobody filters what a log says: a test or a dependency can print anything. New is that such text stays for all later rounds and no longer goes with the visit. What stands against it:

- Only Willow pushes. `askFor` asks before it, CI runs in GitHub's own place, and the foreman and the reviewer have never seen the conversation.
- The conversation ends at the limit on its length, and the task is held after three rounds without green.

The reviewing agent accepts this, with these rules.

**Point 2.** Here it says **no**. A comment in Linear says "when you carry this out, also run …". The planner reads it and can't do it. You approve a clean plan. The same conversation can write from then on, and
the comment is still in it. Today the coder gets the plan and the facts, but not what the planner's tools have read. You approve the plan and not the conversation, and nobody sees the difference. Before the push nothing limits what the coder runs on the machine.

I agree with that as long as agents run as the service's user. The gain is one reading of the code for each task, about $0.80 and some minutes. So my suggestion is to
build points 1, 3 and 4 now, and point 2 once workers run in containers. In the definition above it is one line, `session: author` on `plan`. That line stays out until then.

### An exemption that is too wide

A file on `askFor` that the approved plan names isn't asked about, whatever is done to it, in every push until there is a new plan. That is so today. With more rounds in one stay it matters more: a comment can lead to another change in the same file.
**Proposed:** the plan covers such a file in the first push. If a later push changes it again, Willow asks.

## 4. What may skip the plan

BT-7461 lets Willow merge without a person. A task that skips `plan` would then reach main with no person's yes at all, and "it is small" was said by an agent that has read the issue's comments. So:

| | Default |
|---|---|
| **Who allows it** | The operator, in the permissions file, for each repository. Without the line the way is closed: triage doesn't see it, and the task goes to `plan` |
| **How large** | At most 5 files and 100 lines, tests included. The smaller number counts if the definition has another. A binary file is too large |
| **Which files** | None that is on `askFor`, without a question. No plan names them, so Willow asks before the push, as today |
| **Who merges** | **A person, always,** also where BT-7461 merges alone. Each change has at least one yes from a person, for the plan or for the merge |
| **When Willow measures** | Before each push, and again when it asks for the merge, for that commit |

```yaml
push:
  jamesc/beamtalk:
    # Small tasks may skip the approval of a plan. A person still merges each of them.
    withoutApproval: {files: 5, lines: 100}
```

Of the last 500 commits on Beamtalk's main, 18 % are within 5 files and 100 lines, 12 % within 3 files and 60 lines, and 28 % within 8 files and 200 lines.

**What you see:** the task's page and the question for the merge say "No plan: small task (3 files, 41 lines)". If it became too large, the page says "7 files, more than the 5 for a task without a plan: back to
plan". `willow check` says whether the way is open. The foreman checks triage's "small" as it checks every result, but the numbers are Willow's.

## 5. Long conversations

**What is known:** one real task, BT-7337, with 5 rounds of the coder: 24 hours, about 4.6 million counted tokens, about $40 by estimate. Neither repository has the
log of a session, so nobody can say how much of that was reading again. **All that follows is an estimate** from the prices for Opus on 2026-12-10 (input $4, output $20, writing the cache for 5 minutes
$5, reading it $0.20, for a million tokens each).

A round comes back after CI, so the cache is gone, and the whole conversation is written to it once more. Then each call reads it.

| One round with 30 calls of work | New session | Resumed at 100,000 | Resumed at 200,000 | Resumed at 400,000 |
|---|---|---|---|---|
| Finding its way again: 80,000 tokens, 25 calls | $0.80 | none | none | none |
| Writing the conversation to the cache | in the line above | $0.50 | $1.00 | $2.00 |
| Reading it, 30 calls | $0.54 | $0.63 | $1.23 | $2.43 |
| **Together**, without the output of the work, which is the same | **$1.34** | **$1.13** | **$2.23** | **$4.43** |
| Counted by the token limit | 90,000 | 100,000 | 200,000 | 400,000 |

- With a cache that lasts an hour, writing costs $8 and not $5, so a resumed session at 200,000 costs $0.60 more.
- **So it saves time and lost knowledge, and hardly money.** The two cost the same at about 120,000 tokens.
- **The rule:** if the conversation has more than 200,000 tokens when a stage begins, that stage starts a new session with the notes. Willow knows the size from the last call
  that the program reports. The number is fixed in Willow until the trial says something better.
- **Within a step** the agent program sums up by itself when its window is full. Willow does nothing there.
- **The token limit** counts what is written to the cache, so each round counts the conversation once more. Five rounds at 150,000 are 750,000 of Beamtalk's 5 million.

## 6. How it fits what is being built

| Issue | What it has to do with this | Files that both change |
|---|---|---|
| BT-7413, #343 (draft) | `ready` is where the draft becomes ready: after the first entry, before the review. No change to it | `blueprint_walk.bt`, `blueprint_codec.bt`, `pull_visit.bt`, `pull_wait.bt`, `push_step.bt`, `journal_event.bt`, `task.bt`, `docs/definition.md` |
| BT-7461 (Willow merges) | It needs `verify`'s "no mistake" and green for the same commit; the entry in `verify` gives that. It leaves tasks without an approved plan to a person | `push_step.bt`, `permissions_file.bt`, `push_permission.bt`, `task.bt` |
| BT-7471, #344 (failed checks) | A failed exit check stays within the step, in the session it has. The path of the whole output works in a resumed session too | `blueprint_prompt.bt`, `blueprint_walk.bt` |
| BT-7397, #338 (a message to an agent at work) | Not needed here. Both change how a turn is sent | `task.bt`, `run.bt`, `run_attempt.bt`, `journal_event.bt` |
| BT-7445, #345 (titles of commits) | Its look at the commits before the push is where the size is measured too | `blueprint_walk.bt`, `push_clone.bt`, `push_step.bt`, `task.bt` |
| BT-7282 (one form for verdicts) | `too-large` becomes one of its verdicts, by `facts` | `task_story.bt` |
| BT-7444, #346 (several factories) | `withoutApproval` belongs to a repository, so to one factory. The folder of Codex has the factory's name already | `codex_home.bt` and `run_spec.bt`, which #342 has changed |

**The order.** First #338, #343, #344 and #345, which are open. Then these, each useful alone:

| | Pull request | Point |
|---|---|---|
| 1 | beamtalk-ofs: reads `session`, `onlyIf` and `too-large`. A definition with unknown keys is refused there, so this comes first | all |
| 2 | `session` for stages of one worker, the limit on length, and the task's page | 1 |
| 3 | `factory-wait` waits for the pull request too | 3 |
| 4 | `session` for stages of different workers, with the rules of section 3. Left out for now if question 1 is answered as I suggest | 2 |
| 5 | `onlyIf` and `withoutApproval`. If BT-7461 comes first, the rule that a person merges goes in here; if it comes later, there | 4 |
| 6 | Beamtalk's definition, after the trial | all |

**The trial** comes after 5. I propose the issues, the measuring and the cost then, and run nothing before the owner says so. By the one task that is known, a task costs up to $40, so
three issues in both ways cost up to $240.

## Questions for the owner

| | Question | My suggestion |
|---|---|---|
| 1 | You approved point 2, and the independent look says no to it while agents don't run in containers. Build it now all the same? | Later, with containers. Points 1, 3 and 4 don't need it |
| 2 | May small tasks skip the plan, and up to which size? | Yes, off until you add `withoutApproval`, 5 files and 100 lines |
| 3 | Must a person merge a task that had no approved plan, also when Willow may merge alone? | Yes, until agents run in containers |
| 4 | May `verify` begin only after the pipeline is green? A smooth task takes a few minutes longer | Yes, as the reviewer then reads each version once |
| 5 | Shall Willow ask again if a later push changes a file on `askFor` that the plan had named? | Yes. It means a few more questions |
