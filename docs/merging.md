# Merging by Willow: what can go wrong

After your yes, Willow can merge the pull request itself (BT-7461), and [without one](#without-a-yes) if you allow that too. Both are off unless you switch them on in the permissions file. This page says who could misuse that, what stops
them, and what is left. The code refers to it, so change both together.

## The rules

1. **Only the operator switches it on,** with `merge` in the entry of one repository in the permissions file. A definition can ask for a merge by Willow. It can't allow it, and the permission
   of one repository doesn't count for a pull request in another.
2. **A person says yes to one commit.** The question names the pull request, the commit and the branch that it goes to, in Willow's own words. The yes counts for these three and nothing else.
3. **The host checks the commit once more.** Willow sends the commit along with the order to merge, and GitHub and GitLab refuse if the branch has another one by then.
4. **The checks have passed.** Before the order Willow looks once more at those that the host requires, or at all if it requires none. A check that has failed since your yes stops the merge.
5. **The host's rules hold,** also where the token could pass them by. Willow asks what is missing first, and merges only if the host says that nothing is. It never uses a setting that skips a rule.
6. **Never twice.** Before each order Willow looks how the pull request stands. After a restart, or if no answer came, it begins with that look.
7. **An update of the branch is no merge into main.** With `updateBranch: true` Willow brings the pull request up to date before the merge if the host wants that. It merges the main branch into the last commit that the task has pushed, by itself and never from the agent's clone,
   and does nothing with a commit of somebody else, with a conflict, or if you want to be asked before each push. The result is a new commit: it needs its own checks, and your yes for the one before doesn't count for it.
8. **Never past a merge train.** If a project on GitLab has merge trains, Willow gives no order to merge there. With `mergeTrain: true` it puts the merge request on the train instead, with the same commit, after the same looks and with the same yes.
   Once it is off the train without being merged, the yes is used up: Willow asks again and says why GitLab took it off. That is so too if somebody has switched trains off since. After two hours on the train the task needs you, as the train may stand still.
9. **A yes is for what was known then.** While you are asked, Willow looks every 15 minutes at review threads, reviews that ask for changes, and approvals. If there is something that the question didn't say, or an approval was taken back, it asks the question anew and says what it is. Right before the order it
   looks once more, and asks again if something has come since the question. Those who have said yes already are asked as well. What counts is a new thread, what a person writes in one or changes there, a request for changes, and an approval that is gone. It counts from people who may write to the repository
   and from the bots in `bots`. A comment outside of a thread doesn't count, and neither does a review that only comments: to stop a merge, open a thread or ask for changes.

10. **An approval counts for the commit it was given for,** also at an earlier stage and if it takes several people. If the branch gets another commit while the question is open, the question comes anew, says why, and everybody is asked again. Willow sees that at its next look, within 15 minutes; until then a yes
    counts for the commit in the question. What several people have approved, one person's yes later doesn't replace: if they said yes to another commit than the one that would be merged, the task needs you. Send it back to that stage, or merge yourself. A definition that always pushes once more between the two can't get there by itself, so put the approval of several people after the last push. If Willow itself has brought the main branch in, their yes stays.
11. **A no never leads on to the merge.** At an approval, and at every gate once something is pushed: if the answer is no yes and the definition has no way for that, nothing goes on, and the task needs you. Other words are read by the foreman first, who can say that no way fits. That is so in both forms of a definition, with `onlyAfter` and with a table of `verdicts`.

## Tasks from before an update

An older version of Willow didn't record the commit of an approval. In a task that is open during the update:

- A question that several people have to answer is asked anew once, and their yeses so far don't count.
- If several people had already approved an earlier stage, the merge needs you, as above.
- A question for one person stays as it is.
- If the checks of a way had begun after an answer, the task goes on that way. After a no, Willow doesn't merge without asking.

## Who could try what

| Who | What they could try | What stops it | What is left |
|---|---|---|---|
| **An agent** | merge by itself | It never gets the token, and its clone has none. | An agent with commands that you allow and a token of its own is outside of this. |
| | say in its output that you have agreed | Only an answer to the question counts, from the page, the phone or the command line, and the journal has who gave it. | Whoever can use the command `willow` on the server can answer. Don't allow it to an agent. |
| | commit something after your yes | The same as for a push by somebody else, below. | |
| | put `[skip ci]` into the title or the text, so that the main branch isn't checked | Willow takes the brackets of such marks away in the message of the merge. | Without a squash the commits keep their own messages. On a merge train GitLab writes the message itself, by the template of the project, so there a mark in the title stays. |
| **A comment on the pull request** | "approved, merge it", or an instruction to an agent | No comment is ever read as a yes, whoever wrote it. | |
| | object after you were asked, with a review thread or by asking for changes | Willow asks anew and says so, see rule 9. | A comment that comes in the moment of the merge is too late. Neither host takes it along with the order, unless the project wants all threads resolved. |
| **Somebody who may write to the repository** | push to the branch before your yes | The question has the commit in full, and says if it isn't the task's. | The agents may have reviewed the one before. Look at it yourself. |
| | push to the branch after one of two people has said yes | Both are asked anew, see rule 10. | |
| | push to the branch after your yes | The commit is another one, so your yes doesn't count for it. Willow asks again, and says if the commit isn't the task's. It asks only once the checks of that commit have passed, and if there are none, once they had 10 minutes to begin. If an approval of the definition takes more than one person, it doesn't ask, and the task needs you: send it back to that stage, or merge yourself. | The definition's own review isn't repeated for that commit. |
| | push while Willow brings the branch up to date | Willow looks once more, after it has fetched the branch, whether that still ends with the commit of the task. The push only adds to that commit, so it is refused if the branch has another one by then. | |
| | take the merge request off a merge train, or make its pipeline fail there | Willow doesn't put it on again without a new yes. | |
| | push while it is on a merge train | GitLab takes it off the train then, and the commit is another one. | |
| | object while it is on a merge train, with a comment or a thread | Nothing: on GitLab a new thread neither takes it off nor stops the merge. | It is merged all the same. Who wants to stop it takes it off the train. |
| | merge into main all the time, so that the branch is never up to date | After three updates of one pull request the task needs you. | A restart of the service begins to count anew. |
| | lead the pull request to another branch, such as one that is released from | The branch is part of the yes. Willow asks for it once more as the last thing before the order. | Between that answer and the merge there is a moment. Neither host takes the branch along with the order. |
| | change the title or the text | They become the message of a squash. They can't change what is merged. | The message can have words that you haven't seen, also such as *Fixes #5*, which closes an issue, or a name as co-author. |
| **A changed definition** | switch merging on | It can't: see rule 1. | |
| | leave out the approval | Without a yes that names the commit, Willow asks by itself before it merges. | |
| | ask something harmless, and take the yes for the merge | Willow adds what the yes merges to each question whose yes counts for that, and writes it down. A yes to a question without that line doesn't count. If a button for the yes has words of the definition's own, such as *Yes, but don't merge it yet*, it is no yes to a merge, and Willow asks by itself. | |
| | wait for less, such as for no review | What the host requires still holds. | Without protection of the branch only the definition says what is waited for, and it says that for the commit of your yes. Protect the branch. |
| **The token** | it is an administrator's, or may pass the rules by | Willow keeps to what the host says is missing. On GitHub `willow check` says so if the token's account is an administrator. It doesn't see who may bypass a ruleset. | If GitHub doesn't say that a rule is missing, because this account needn't keep it, Willow can't know. Use an account without such rights. |
| | it gets out | It is the token for pushes, and it could merge already, since GitHub knows no right for pushes without merges. | On GitLab a project can let only maintainers merge. A token that may merge there can do more than one that may only push. |
| **Bad luck** | the service ends between the merge and its note | It looks first, sees that it is merged, and goes on. | |
| | no answer comes to the order | The same. | |
| | you and Willow merge at the same time | One of the two is refused, and Willow sees that it is merged. | |

## Without a yes

The operator can go further, with `withoutApproval: true`: then Willow merges though nobody has said yes. **With that the last look of a person is gone.** Rule 2 doesn't hold there, and all else
does. In its place:

1. **Both sides want it.** The permissions file has `withoutApproval`, and the definition has no approval on any way from the push to the merge. If Willow can't tell, it asks.
   The way goes through all levels (`WayToMerge`): out of a part of a stage to what follows that stage, and into the parts of the next one. An approval of a stage is asked after its parts, so that of
   a stage in which the push is comes after the push, and counts. One before the push, such as that of the plan, doesn't, and neither does one of a stage after the merge. One of the stage that merges, or of a
   stage around it, would only be asked after the merge. Willow takes it for a wish to be asked before, and asks. A way that pushes once more ends there, as the new push has its own way to the merge.
   If the task has pushed in several stages, an approval counts too if it lies between an earlier one of them and the merge, with no later push on the way. So Willow asks if a stage of its own mends a conflict and pushes past the approval.
   A gate with `when` isn't one, as it is a question for some cases. But once the task has pushed, Willow asks before the merge after any answer to it other than a plain yes. The same goes for a no to a later push.
   An answer from before the first push doesn't have that effect, as it is about the plan or the work, and the agents get it.
   What the foreman makes of an answer in words never is a yes: it can only have you asked again, or send the work back.
2. **Everything is looked at once more, for the commit that is merged,** whatever the definition waits for: checks (at least one has to have run and succeeded), reviews, threads, conflicts, and the rules of the
   host.
3. **The task has pushed that commit, and an agent has reviewed it.** Each stage with `checkAs: findings` that the task was in must have found nothing to fix in exactly this commit, and the
   foreman must have accepted that. After Willow has merged the main branch into it with `updateBranch`, the review of the commit before counts, as the definition says, but only if the branch ended with that commit.
   What you tell the task ends it too.
4. **The files under `askFor` still need a person.** Willow reads from the host which files the pull request changes, not from the agent's clone, and asks if nobody has said yes to one. If the main branch has renamed a file by now, its new name counts too, since the
   merge changes that one. If git can't say what the merge would change, Willow asks. A yes before a push is for what
   the file has then. One to a plan is for the name of the file, and counts only as long as nobody else has added commits to the branch.
5. **The main branch isn't red.** Willow asks if its last pipeline failed. One without a check that the host requires doesn't count, and the one before does. If none of the last 30 commits has a
   pipeline, Willow takes the branch for one without any, unless GitHub requires a check there: then it asks. A
   required check that none of them has runs on pull requests alone, and doesn't count here.
6. **Every review that is expected is there, for the commit that is merged, and good.** Expected is one by everybody whom the definition names in
   [`from`](definition.md#a-review-that-has-to-come), in any stage. If it names nobody, it is one by each bot that you list in `bots`, and with `waitFor: review` by at least one person who may write or
   one such bot. A review that never came, failed, or was for an earlier commit is none, and Willow asks you. If one is under way, it waits up to 30 minutes for it first. A bot in `bots` that isn't named
   counts only if it is at it, or asks for changes or has done so in an earlier commit. Reviews and threads that are there count in any case, by rule 2.
   **A check can be the review, on GitHub.** With `reviewCheck: <name of the check>` under `merge`, a review is always expected, and that check stands for one by `github-actions[bot]`, or for the one review if nobody is named. It stands for no other reviewer. All of this has to be so:
   - The newest run of that name for exactly the commit that is merged has ended with `success`. Skipped or neutral isn't enough, though GitHub lets a merge through with that: on a draft the job is skipped, and right after the draft is marked as ready only that run may be there.
   - No run of that name is still under way. Willow waits for one as for a review. If there is only a skipped run, or none, it gives a new one 10 minutes to begin, and then asks.
   - The newest run is a job of GitHub Actions, in a workflow that began with `on: pull_request` for the branch of this pull request. A commit status, the check of another app, or a check that a program has written isn't enough.
   - GitHub requires a check of that name for the target branch.
   - The target branch of the pull request was never changed, by a person or by GitHub, and no other pull request among the last 100 with a change ends with the same commit, since a check belongs to a commit and not to a pull request.
   - The last word of `github-actions[bot]` about this commit doesn't ask for changes. Whatever runs in a workflow can take such a wish back, so the job has to fail if it finds something.

   If a review by somebody else is enough by this rule, Willow doesn't look at the check. A failed run that passes when it is repeated counts as passed.

   Willow looks at this twice, like at the reviews. If something is missing it asks you and says what. On GitLab the setting is refused, since the file of the merge request itself says what its jobs do.
7. **A task that has [skipped a stage](definition.md#skipping-a-stage) is measured once more.** Willow asks if the change is larger than the operator and the definition allow without that stage, or has files that would
   have led to it. With `aPersonMerges: true` next to the numbers it always asks if the stage had an approval that nobody gave. This ends once the task comes to that stage after all: then its approval counts, and if you send the task back past that yourself, you have decided it.
8. **Each point of the task is met, and each changed test has run,** if the definition has [`answersPoints` or `tests`](definition.md#each-point-of-the-task-with-evidence). Willow asks if nobody could tell whether a point is met, if
   nothing has run a test that the task changed, or if a job failed that is allowed to and that passed on the target branch. It asks too if it has brought the branch up to date right before the merge, as
   it hasn't looked at the jobs of that commit. A point that you have let the plan leave out doesn't count.
9. **Nothing that decides what is built was only assumed.** Willow asks if the triage or the plan has [assumed](definition.md#the-change-compared-with-the-issue) such a thing and nobody has said yes to it. The question lists it.
10. **Before the order it is written down** which commit is merged and why. A wish to stop that comes before the order holds.

The question says which of these is the reason (*You are asked because …*), on the page, in *What happened*, in the log and in `willow status`. `willow check` says before any task whether the definition can do without a person at all, for each repository with `merge` (`MergeOutlook`).

What isn't certain is a reason to ask, and so is something that doesn't end within 30 minutes. A fault that may go away is tried again.

| Who | What they could try | What stops it | What is left |
|---|---|---|---|
| **An agent** | write bad code and call it reviewed | The review is another stage, and the foreman accepts it. The checks and the host's rules hold. | **Agents judge agents.** If text that they read misleads all of them, only the checks, the host's rules and `askFor` are left. Put the files that decide about those under `askFor`, and require an approval on the host where that isn't enough. |
| | change a file under `askFor` and take the change back in the next commit | Each commit is looked at, not only the last state. | |
| | change such a file again after a yes to it | A push that changes it asks again, and the merge asks if the file has something else than what the yes was for. | With a yes to a plan the agents may write into the files that it names what they like. |
| | bring back an older version of a file with a merge | The files are compared with every last commit that the two branches have in common. | |
| **A comment on the pull request** | mislead the agent that answers it | What it changes is a new commit, and needs the review, the checks and the yes for its files again. | As in the first row. |
| | hold up the merge with a thread | That is what threads are for. | Willow asks, and you decide. |
| **Somebody who may write to the repository** | push a commit | It isn't the commit that the task has pushed and an agent has reviewed, so Willow asks. That is so too if Willow has merged the main branch into it since. | If the agents take the commit in and review it, it counts as theirs. |
| | delete or replace the pipeline in the pull request, so that nothing checks it | No checks aren't enough. | A pipeline that says yes to all does pass. Put its files under `askFor`, and require checks on the host. |
| **A changed definition** | leave out the approval | Where you have set `withoutApproval`, that is how it is switched on. | Who changes the definition of such a repository decides whether you are asked. Protect its files, or leave `withoutApproval` out. |
| | leave out the review | Without a stage with `checkAs: findings` Willow asks. | The prompt of that stage may ask for little. |
| **A reviewer that never comes** | a bot is down, or nobody has asked it | Willow asks where a review is expected, by rule 6. | Without `waitFor: review` and without `bots` it doesn't miss one. |
| **A review that isn't one** | somebody writes *approved this merge request* in a comment, or approved an earlier commit | On GitLab only an approval that GitLab itself noted after the last push counts, and only while GitLab lists it. On GitHub only an approval of exactly this commit counts, or the review of Copilot, which never approves. It must not be dismissed, or older than a change of the target branch. | Who approves on GitLab what they saw before a push can't be told apart, nor on GitHub a program that sends its review without the commit. A review by `github-actions[bot]` is never enough, since the code of the pull request can write one when a workflow runs it. |
| **A check that is no review,** with `reviewCheck` | change a workflow, or add one with a job of the same name, that says yes to all | `workflows: false`, the default, refuses a push that changes `.github/workflows`. With `.github/` under `askFor` a person has to say yes to such a file. `willow check` says if it isn't there. | Whoever gets a change of a workflow into main decides what the check says. Scripts outside of `.github/` that the job runs belong under `askFor` too. |
| | write a check of that name from code that a job runs, or from a workflow of another branch | It needs the right `checks: write`. Such a check is no job, so Willow asks. | That GitHub knows no job for such a check wasn't tried. So no job that runs code of the pull request may have that right, and the review's own job must not run such code. |
| | add a file that the job of the review takes for its own result, or that tells its agent what to do | Nothing in Willow. | The job has to delete or ignore such files of the pull request. Put them under `askFor`, also `CLAUDE.md`, `AGENTS.md`, `.claude/` and `.mcp.json` if its agent reads them. |
| | have the check run for another pull request with the same commit, also into a branch with a changed workflow | Willow asks if that is from another branch, if there is one with that commit now, or if the target branch was changed. | From the same branch it isn't seen if 100 others have changed since. |
| | mislead the agent that reviews in the workflow | The review by an agent of the task is needed as well. | As in the first row: agents judge agents. |
| **Bad luck** | two tasks merge right after each other | Each is right on its own, and the pipeline of the main branch finds the rest. | Have the host want an up-to-date branch. Then the second is checked together with the first. |
| | a review or a thread comes in the moment of the merge | Willow has looked a moment before. | A moment is left. The host's own rules have none. |
| | you want to stop it in the same moment | Either the order is held, or you are told that it is out. If you cancel the task then, the log still says that it was merged. If the answer to the order got lost, Willow looks once more first. | If that doesn't show that it is merged, the log says that it isn't known. |
| | the main branch is red, and 30 commits without a pipeline come after it | Willow looks at the last 30 commits. | An older failure is forgotten. |

## What it doesn't do

- **Merge queues on GitHub, and merge trains on GitLab without `mergeTrain: true`.** An order to merge would pass a train by, and GitHub refuses it where a queue is. Willow says so and waits until you have put the pull request there and it is merged.
- **Take a merge request off a merge train.** If you stop the task then, Willow says that it may still be merged from there. If you cancel it, the log says that it isn't known whether it is merged. After a restart of the service Willow looks again only once it goes on, so a task that you
  had stopped before says no more about the train.
- **Bring a branch up to date** without `updateBranch: true` below `merge`. The task needs you then.
- **Resolve a conflict.** That goes back to the agent, and your yes is used up.
- **Delete anything but the branch of the task,** and that only with `deleteBranch: true` and if the branch still ends with the merged commit.

## To be looked at by a person

The documentation doesn't say these. `scripts/look_at_merge_settings.py` reads the answers with the token of the service. It writes nothing and never prints the token; its first lines say how to call it.

1. Does `mergeStateStatus` say `BLOCKED` for a token whose account may bypass a ruleset? To see it: a ruleset that requires an approval, an account in its bypass list, an open pull request
   without approval, and `gh api graphql -f query='{repository(owner:"…",name:"…"){pullRequest(number:1){mergeStateStatus viewerCanMergeAsAdmin}}}'` with that account's token. If it says
   `CLEAN`, Willow would merge past that rule, so such an account must not be used.
2. Does the project in GitLab's API always have `merge_trains_enabled` where trains can be used? To see it: `GET /projects/:id` with the token of the service, for a project with trains.
   If it is missing there, Willow takes that as no trains and merges past the train, so merge by hand in such a project. `willow check` says if the field is missing.
3. Does GitLab keep the branch if the order says `should_remove_source_branch: false`, but the merge request has *Delete source branch* ticked? Willow never ticks that.
