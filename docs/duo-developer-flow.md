# A stage whose code GitLab Duo writes

**Status:** a design for BT-7411, 2026-12-30. Steps 1 to 4 are being built, each as a pull request, before the trial by hand. What the trial has to settle is an assumption until then. The Developer flow is GitLab's agent that writes code in a pipeline on GitLab and opens a merge request.
Facts with a number are from GitLab's documentation, read on 2026-12-30 ([sources](#sources)). *Trial* is the owner's trial by hand, which is in the issue. *Unknown* means that neither says it.

## The recommendation

**Build it over GitLab's REST interface, and start with an ordinary personal token.** Starting a flow that way is officially supported since GitLab 19.5 [1]; the trial used MCP, which isn't needed. If Willow has a person's token
already, no further key is needed; beside a project's token it needs one of a person. Willow then fetches the branch into the task's clone, so the later stages check the code as they do today. First do the small trial [below](#to-be-decided).

This section and the next are what you need for the decision. The rest is the detail behind them.

## To be decided

| | Recommendation |
|---|---|
| 1. Whose account? | Your own: a flow acts for whoever starts it, and the merge request is then yours. Turn Duo's flows on only in the projects that need them. A second account is safer, see [Sign-in](#sign-in) |
| 2. Which key? | One ordinary token first, with the scope `api`. The narrow one (A) later, if somebody wants it. Both ways of [setting Willow up](#sign-in), with a person's or a project's token, work |
| 3. Is it all right that code is on GitLab before Willow has checked it? | Yes, if the settings under *Trust* are in place. If not, don't build this |
| 4. Merge without asking? | No, always ask |
| 5. May the flow ask questions? | Not in the first version |
| 6. Limits | 5 rounds, 45 minutes. One session at a time in a project isn't built yet |

**The trial by hand, in a project for tests, with a personal token (kind B):**

1. Does it work over REST: start the flow, read its status and merge request, and send a message when it is `idle`?
2. Does it take a goal of 20,000 characters?
3. What is the status when nothing has to be changed, when the task can't be done, when the flow has a question, and when you cancel it?
4. Does a new session for an existing merge request continue on the same branch, and does it rewrite the branch?
5. Can you approve the merge request, and what did a round cost by the dashboard?
6. If you like: is a narrow token (A) enough, and does a project's token work too (D)?

All of this is **unknown** until then. What is built before assumes that the plan may have 20,000 characters, that a message to an idle session works over REST, and that a session which is over without a new commit has not done the task. Each assumption is in one place in
the code, and if it turns out wrong the task needs you.

## In the definition

```yaml
    build:
      worker: duo                 # workers/duo/worker.md has `harness: {type: factory-duo}`, as the publisher has `factory-push`
      prompt: Do what the approved plan says. Add tests.
      to: verify                  # no publish stage: the flow pushes and opens the merge request
    verify:                       # its first part looks at the code, the second merges
      worker: reviewer
      start: {to: review}
      stages:
        review:
          worker: reviewer
          prompt: Compare the change with the plan.
          x-willow:
            checkAs: findings
            exitChecks:
              - run: just test
              - {waitFor: [pipeline, no-conflict], otherwise: needs-changes}
          # … its results, and the part `merge`: see "Five stages" in definition.md
```

The stage of the flow has no checks of its own, as a stage that pushes has none today. So a failed check can't start another paid round by itself: it goes to the agent of `verify` first.
Its second check waits for the merge request, and there Willow marks it as ready.

- **Fits:** writing the code, and fixing it after a review or a failed pipeline, by leading back to `build`.
- **Doesn't fit:** triage, plan, review, merge; several repositories; GitHub; a project where people you don't trust can write to issues.
- **The operator has to allow it** in the permissions file, for each repository, under `push`: `developerFlow: allow`. The name is a proposal.

## What Willow does

1. **Start.** It notes in the journal that it is about to start, sends the plan as the flow's `goal` with a mark for the task, and notes the session's number. No length limit for `goal` is documented [1]. If GitLab
   refuses the text, the task needs you; Willow never cuts a plan.
   - **The work item.** If the task is about one work item of this project, the start names it (`issue_id`), so GitLab links the session to it. This can't be added later. Willow knows a work item only if the project has an entry under
     `issues`. For one elsewhere, or if the task names several, it is left out. A new session for a merge request that is there already names that too (`merge_request_id`).
   - **If GitLab doesn't find it** (404), that comes before it makes a session. So Willow starts once more without it, and the history of the task says that the link is missing. After any other refusal Willow doesn't ask twice, as a
     session may be there. By GitLab's source, a work item that the person of the key may not see is left out without a word, so Willow can't tell you then.
2. **Wait.** It asks for the session's status about every 20 seconds [2]. GitLab's callbacks aren't meant for production yet [3].
3. **Find the merge request** in the session's own list [2], and check that it is the task's ([Trust](#trust)).
4. **Take the code.** It fetches the branch into the task's clone. The next stages run the checks, and the foreman looks at their results. The stage that waits for the merge request marks it as ready. The flow makes it a draft again with each push (trial).

| GitLab says | Willow takes it as |
|---|---|
| `created`, `running` | working |
| `idle` (the normal end in the trial) or `finished`, with a new commit | ready to be checked |
| the same without a new commit, which GitLab documents as possible [4] | not done: the task needs you |
| `failed`, `stopped` | failed or cancelled: you choose between a new session and ending the task |
| waiting for input | a question: you answer it in Willow or on GitLab. Should be rare, as Willow starts the flow with "don't ask" [1] |
| waiting for an approval | the task needs you: you give the approval on GitLab |
| anything else | the task needs you |

**Sending something back.** Failed checks, findings and review comments go to the same session, which adds to the same merge request (trial). Willow first [compares the comments with the plan](definition.md#the-change-compared-with-the-issue). The message says that the plan counts, and which threads aren't to be done. A message has at most 2,000 characters, and the REST call for it is still an
experiment [5]. For a longer text Willow starts a new session for the same merge request; whether that works well is unknown. If the answer to a message is lost, Willow doesn't repeat it: the session shows whether it came there.

**Review threads.** The message asks GitLab Duo, for each thread that it was given: do what it asks for, answer in the thread what it did and in which commit, and resolve it. If it doesn't do it, it says why there and leaves the thread open. Each thread is named by its address. Those that were decided otherwise aren't named.
Afterwards Willow looks: if the threads are resolved and there is a newer commit, the task goes on. If a thread is still open, the task needs you, and what the bots in `bots` say of the newer commit stands beside it. Resolving alone is not enough: without a newer commit the task needs you too.
Willow doesn't write into these threads for GitLab Duo, and doesn't take an approval as proof that a thread was dealt with. **Unknown:** whether the Developer flow has the tools to answer and resolve threads. GitLab lists both among the tools of its agents, but not which of them this flow has. Without them the threads stay open, and you resolve them.
Don't put the account that writes GitLab Duo's commits into `bots`: Willow would take its answer in a thread for a new review comment and send it back.

**Time limit, pause, cancel.** A program has no documented way to cancel a session; there is only the button on its page [6]. So at the time limit, or when you cancel the task, Willow stops waiting, ignores what is pushed
later, and says that the flow may still be running, with the link. A pause lets the current round end and starts nothing new.

**Copy.** At the end of a round Willow reads all messages of the session over GraphQL (`latestCheckpoint { messages }`), 50 at a time from the newest on, and keeps them with the sessions of the task. That the field exists and what it has in it is known from GitLab's source only, not from its
documentation, and nobody has tried it yet: `scripts/try_duo_flow.py` counts them.

**Restart of the service.** With the session's number noted, Willow goes on asking. If it stopped before that, nobody knows whether a session began. Then the task needs you: look on GitLab for a session with the task's mark. Willow starts another one only if you say so. A message to a session that is there is different: Willow notes it before it sends it, takes it for sent after a restart, and looks for new commits. If none come within two minutes after the session is over, the task needs you.

## Sign-in

A flow always acts for a person: it can do what both that person and GitLab's service account may do [7]. Its credits are billed to whoever starts it [8]. The key belongs to that person's account.

| Way | Lasts | If it leaks |
|---|---|---|
| **A. Fine-grained personal token** with only create, read and resume for *Duo Workflow* [9] | up to a year; you renew it by hand | Somebody can start flows in every project where that account may, and so push to unprotected branches, open merge requests, spend credits, and read its sessions. The token itself has no right to push or merge; the flow has those of a Developer. It can't be limited to one project [9] |
| **B. Classic personal token** with `api` | up to a year; by hand | all that the account can do, merging and settings included |
| **C. Sign-in in the browser (OAuth), for MCP** | 2 hours; Willow renews it, and must store a new renewal key each time [10] | every MCP tool in that person's name, merging included: it isn't limited by action [11] |
| **D. Token of a project, group or service account** | up to a year | least, but probably not possible: MCP refuses project and group tokens [11], and automations need a human [4]. For REST it is unknown |

**Take B at first, on your own account:** it is one key, perhaps one that Willow has already, and nothing about it is unknown except what the trial tries. It is also the one that does most if it leaks. A is the way to reduce that later; a second account that is a Developer in only this project
reduces it too, but needs a seat, Duo access and credits.

**Willow works with a person's or with a project's token,** as it does today when it asks for reviews:

| | A person's token as `token` | A project's token as `token` |
|---|---|---|
| Pushing, opening, merging | this token | this token |
| Asking GitLab Duo for a review, and the flow | this token | a person's token beside it, `personToken: GITLAB_PERSON_TOKEN`: one for both. `requestReviewWith` still works and is used if `personToken` isn't there |
| Merge request opened by Willow itself | in the person's name | in the name of the project's bot |
| Merge request opened by the flow | in the person's name | in the person's name [7] |
| May that person approve the flow's merge request? | by default not, as its author [12] | the same. One opened by Willow they may |
| `willow check` says | "one key, of a person", and whose | "a project's key", and whose key is beside it; or that the flow needs one and has none |

So the author of a merge request alone doesn't show whether it is the task's. Willow asks GitLab whose the person's token is, expects that name on a flow's merge request, and goes by the session that it started; see [Trust](#trust).

Only the service gets these keys: no agent, check or setup command. As the README says about the review key, a program of the same user on Linux can still look them up. Let a person's token expire after 90 days; `willow check` warns before. If it is refused,
the task needs you, and no other key stands in.

## Which checks still hold

Willow can fetch the branch with its normal `token`; it does so today when others add commits to a merge request.

| Check | |
|---|---|
| exit checks with a command, foreman, `verify` with `answersPoints`, tests | **as today**, in the task's clone after the fetch |
| `checkAs: commits` | **holds**, on the fetched commits. What the flow left uncommitted can't be seen |
| limits on files and size, `askFor`, changes to workflows, search for keys | **too late to prevent the push.** The code is on GitLab, and its pipeline has begun. They can still stop the task before the merge request is ready and before the merge |
| your approval before the push (`ask`) | **not possible.** Your approval of the plan takes its place |
| only adding commits | **needs a new rule.** The flow can rewrite its branch, after a backup as `duo-developer-backup/…` [13]. Willow stops at that, and the task needs you |

Willow itself doesn't push to that branch while a round is running.

## Names in the commits

Willow takes them as GitLab sets them. The **author** of a commit is GitLab's service account, the **committer** is the person who started the flow, and the merge request is in that person's name [7]. GitLab's list of
commits, blame and `git log` show the author; the page of a commit shows both [20]. If the project squashes, the author of the new commit is by default whoever created the merge request [21]. No setting for another author is documented.

## Trust

**Who can influence the flow.** Willow puts into the goal only the approved plan, and later only findings of its own stages, of people who may write to the project, and of the bots you listed. But the flow
also reads issues, comments and code itself, so anyone who can write there can try to give it orders. GitLab checks for that, but by default only logs it [14]. If the task has a work item,
the goal says that only the approved plan counts, whatever the work item or a comment there asks for.

**The work item and the merge request.** The goal names the work item and asks for one line in the merge request's text, by the same rules as for a merge request of Willow's own: `Closes #12`, or `Related to #12` with
`close: false`. After a correction Willow asks for a title and a text that describe the whole change. These are requests to an agent, so the line can be missing, and Willow never edits that text. So it still closes the work item itself
after the merge, and writes nothing if GitLab has closed it already.

**What has to limit it, on GitLab.** `willow check` says what it can't see of this:

- The default branch is protected so that a Developer, and so the flow, can neither push to it nor merge into it.
- `.gitlab-ci.yml` and `.gitlab/duo/` have Code Owners. `.gitlab/duo/agent-config.yml` counts only from the default branch, but its setup commands run outside the sandbox and see a token [15].
- Secret pipeline variables are *protected*, and the `duo/` branches aren't, so their pipelines don't get them [16].
- *Don't run flows when the sandbox is unavailable* is on [17], and the check for hidden orders is set to *Interrupt* [14].

**How Willow knows its own.** Commits have GitLab's service account as author and the person as committer; the merge request is in the person's name [7]. Names in commits can be faked, so all of this has to be true:

- the session that Willow started lists the merge request as *created* by it;
- project and target branch are the task's, and its author is the owner of the person's token;
- each new commit has that author and that committer. Willow doesn't go by the time of a commit, as that can be faked as easily. The one exception is a commit with which Willow brought the branch up to date with the target branch between two rounds: its journal has that commit's id.

Otherwise nothing is marked as ready and the task needs you. Somebody who may push to the branch and fakes both names during a round isn't noticed. So **Willow always asks before it merges such a task**.

## Money

GitLab bills each call to a model, at a price that depends on model and length [8]. What a session used is in GitLab's dashboard and its export [18]; I found no documented way for a program to ask for it. So the page
never shows a number. Limits that work without one: **5 rounds for a task, 45 minutes for a round**. One session at a time in a project would be a third, and isn't built. GitLab's own monthly limit for the account comes on top, but takes effect late [18].
A push can also start an automatic review, billed to the merge request's author [19].

## On the pages

> **build** · GitLab Duo writes the code on GitLab · round 2 of 5 · running for 3 min, limit 45 min
> Sent back: 2 findings from *verify* · [Session on GitLab] · [Merge request group/project!35] · Credits: GitLab doesn't tell Willow

When you cancel: *Willow has stopped waiting. The flow may still be running: cancel it on its session page.*

## Steps

Each is one pull request.

| | What | Size |
|---|---|---|
| 1 | A script that you run for the trial | S |
| 2 | Start, status and message as calls to GitLab, with the stand-in server; `personToken`, and the lines in `willow check`. No stage uses the flow yet | M |
| 3 | The stage: start, wait, recognise, fetch, check, mark as ready; restart, time limit, cancel; its line on the page. **From here on you can use it** | L |
| 4 | Sending findings back, limit on rounds, rewritten branch | M |
| 5 | Showing the flow's questions and answering them in Willow | M |
| 6 | An example definition and the guide | S |

Steps 3 and 4 get a security review before the merge. **The stand-in server** has to imitate: a start that works, is refused (403, 422, 429) or loses its answer; every status and an unknown one; a session with no, one
or a foreign merge request; a message that is accepted, too long, or refused as a round is running (409); and a git repository where the flow pushes and rewrites its branch, and somebody else pushes in between.

## Sources

All below `https://docs.gitlab.com`.

1. [Flows API](https://docs.gitlab.com/api/duo_agent_platform_flows/)
2. GraphQL: [`duoWorkflowWorkflows`](https://docs.gitlab.com/api/graphql/reference/queries/), [`DuoWorkflow`](https://docs.gitlab.com/api/graphql/reference/objects/), [its states](https://docs.gitlab.com/api/graphql/reference/enums/)
3. [Webhook callbacks](https://docs.gitlab.com/user/duo_agent_platform/flows/webhook_callbacks/)
4. [Automations](https://docs.gitlab.com/user/duo_agent_platform/automations/)
5. [OpenAPI file](https://docs.gitlab.com/api/openapi/openapi_v3.yaml), `POST …/workflows/{id}/resume`. It isn't on the page of the Flows API
6. [Sessions](https://docs.gitlab.com/user/duo_agent_platform/sessions/)
7. [Composite identity](https://docs.gitlab.com/user/duo_agent_platform/composite_identity/)
8. [GitLab Credits](https://docs.gitlab.com/subscriptions/gitlab_credits/)
9. [Fine-grained tokens](https://docs.gitlab.com/auth/tokens/fine_grained_access_tokens/), and their permissions for [REST](https://docs.gitlab.com/auth/tokens/fine_grained_access_tokens_rest/) and [GraphQL](https://docs.gitlab.com/auth/tokens/fine_grained_access_tokens_graphql/)
10. [OAuth](https://docs.gitlab.com/api/oauth2/)
11. [MCP server](https://docs.gitlab.com/user/model_context_protocol/mcp_server/)
12. [Approval settings](https://docs.gitlab.com/user/project/merge_requests/approvals/settings/)
13. [Troubleshooting](https://docs.gitlab.com/user/duo_agent_platform/troubleshooting/). The flow itself: [Developer flow](https://docs.gitlab.com/user/project/merge_requests/developer/)
14. [Security threats](https://docs.gitlab.com/user/duo_agent_platform/security_threats/)
15. [How flows run](https://docs.gitlab.com/user/duo_agent_platform/flows/execution/) and [its security](https://docs.gitlab.com/user/duo_agent_platform/flows/execution/security-considerations/)
16. [Protected variables](https://docs.gitlab.com/ci/variables/)
17. [Sandbox](https://docs.gitlab.com/user/duo_agent_platform/environment_sandbox/)
18. [Dashboard and limits for credits](https://docs.gitlab.com/subscriptions/gitlab_credits_dashboard/)
19. [Code review flow](https://docs.gitlab.com/user/duo_agent_platform/flows/foundational_flows/code_review/)
20. [Commits](https://docs.gitlab.com/user/project/repository/commits/) and [blame](https://docs.gitlab.com/user/project/repository/files/git_blame/)
21. [Squash and merge](https://docs.gitlab.com/user/project/merge_requests/squash_and_merge/)
