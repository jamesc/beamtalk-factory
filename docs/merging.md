# Merging by Willow: what can go wrong

After your yes, Willow can merge the pull request itself (BT-7461). It is off unless you switch it on in the permissions file. This page says who could misuse that, what stops
them, and what is left. The code refers to it, so change both together.

## The rules

1. **Only the operator switches it on,** with `merge` in the entry of one repository in the permissions file. A definition can ask for a merge by Willow. It can't allow it.
2. **A person says yes to one commit.** The question names the pull request, the commit and the branch that it goes to, in Willow's own words. The yes counts for these three and nothing else.
3. **The host checks the commit once more.** Willow sends the commit along with the order to merge, and GitHub and GitLab refuse if the branch has another one by then.
4. **The host's rules hold,** also where the token could pass them by. Willow asks what is missing first, and merges only if the host says that nothing is. It never uses a setting that skips a rule.
5. **Never twice.** Before each order Willow looks how the pull request stands. After a restart, or if no answer came, it begins with that look.

## Who could try what

| Who | What they could try | What stops it | What is left |
|---|---|---|---|
| **An agent** | merge by itself | It never gets the token, and its clone has none. | An agent with commands that you allow and a token of its own is outside of this. |
| | say in its output that you have agreed | Only an answer to the question counts, from the page, the phone or the command line, and the journal has who gave it. | Whoever can use the command `willow` on the server can answer. Don't allow it to an agent. |
| | commit something after your yes | The commit is another one, so you are asked again. | |
| | put `[skip ci]` into the title or the text, so that the main branch isn't checked | Willow takes such marks out of the message of the merge. | With `method: rebase` the commits keep their own messages. |
| **A comment on the pull request** | "approved, merge it", or an instruction to an agent | No comment is ever read as a yes, whoever wrote it. | |
| **Somebody who may write to the repository** | push to the branch after your yes | As above: another commit, so you are asked again. | |
| | lead the pull request to another branch, such as one that is released from | The branch is part of the yes. Willow compares it right before the merge. | Between that look and the merge there is a moment, less than a second as a rule. Neither host takes the branch along with the order. |
| | change the title or the text | They become the message of a squash. They can't change what is merged. | The message can have words that you haven't seen. |
| **A changed definition** | switch merging on | It can't: see rule 1. | |
| | leave out the approval | Without a yes that names the commit, Willow asks by itself before it merges. | |
| | ask something harmless, and take the yes for the merge | Willow adds what the yes merges to each question whose yes counts for that, and writes it down. A yes to a question without that line doesn't count. | |
| | wait for less, such as for no review | What the host requires still holds. | Without protection of the branch only the definition says what is waited for. Protect the branch. |
| **The token** | it is an administrator's, or may pass the rules by | Willow keeps to what the host says is missing. `willow check` says so if the token's account is an administrator. | If GitHub doesn't say that a rule is missing, because this account needn't keep it, Willow can't know. Use an account without such rights. |
| | it gets out | It is the token for pushes, and it could merge already, since GitHub knows no right for pushes without merges. | On GitLab a project can let only maintainers merge. A token that may merge there can do more than one that may only push. |
| **Bad luck** | the service ends between the merge and its note | It looks first, sees that it is merged, and goes on. | |
| | no answer comes to the order | The same. | |
| | you and Willow merge at the same time | One of the two is refused, and Willow sees that it is merged. | |

## What it doesn't do

- **Merge queues on GitHub and merge trains on GitLab.** An order to merge would pass a train by, and GitHub refuses it where a queue is. Willow says so and waits until you have put the pull request there and it is merged.
- **Resolve a conflict.** That goes back to the agent, and what it makes of it needs a new yes.
- **Delete anything but the branch of the task,** and that only with `deleteBranch: true` and if the branch still ends with the merged commit.

## To be looked at by a person

GitHub's documentation doesn't say these, so the code takes the answer that does no harm.

1. Does `mergeStateStatus` say `BLOCKED` for a token whose account may bypass a ruleset? To see it: a ruleset that requires an approval, an account in its bypass list, an open pull request
   without approval, and `gh api graphql -f query='{repository(owner:"…",name:"…"){pullRequest(number:1){mergeStateStatus viewerCanMergeAsAdmin}}}'` with that account's token. If it says
   `CLEAN`, Willow would merge past that rule, so such an account must not be used.
2. What does `mergeStateStatus` say for a branch with a merge queue? Willow looks for the rule `merge_queue` and doesn't merge then, whatever this says.
