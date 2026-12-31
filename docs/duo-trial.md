# Trying GitLab Duo's Developer flow by hand

For BT-7411. Before Willow can let this flow write code, some things have to be known that GitLab's documentation doesn't say. `scripts/try_duo_flow.py` finds them out, with a token and in a project of yours. It is tested with a stand-in
for GitLab. On 31 December 2026 the small task ran for the first time against the real GitLab: see [what it showed](#what-the-first-trial-showed).

## Before you begin

1. **A project for tests**, in a group that has GitLab Duo, with at least one commit. Under Settings > Repository > Protected branches, only Maintainers may push to the default branch and merge into it. The script
   stops if a Developer may.
2. **The Developer flow is turned on** for the project, see [GitLab's page](https://docs.gitlab.com/user/project/merge_requests/developer/).
3. **A personal access token of yours** with the scope `api`. If Willow has one of a person already, take that. Otherwise, on GitLab, select your avatar > Edit profile > Access > Personal access tokens > Generate token > Legacy token, with the scope `api`
   and an end in a few days. The token of a project doesn't do: a flow acts for a person. **It can do all that you can,** in every project of yours. The script sends it to GitLab only, and with it only reads, starts sessions and sends them messages.

## Run it

On a Mac or on Linux, with Python 3.9 or later, in Willow's folder:

```bash
python3 scripts/try_duo_flow.py https://gitlab.com/my-group/my-test-project --only-check
```

It asks for the token and doesn't show it. The token can also be in `GITLAB_TOKEN`. Never write it into the command: it would stay in the history of your shell.

Then the same with another option, or with none for the small task. Except for `--only-check`, each says what it will do, and begins only after your `yes`.

| Option | What it does | Can cost at most | Leaves behind |
|---|---|---|---|
| `--only-check` | looks at the project, and whose token it is | nothing | nothing |
| none | one small task, then one message to the same session | one session, two rounds | session, merge request, branch |
| `--long` | creates a session with a task of 20,000 characters, without starting it | probably nothing; GitLab doesn't say | a session that never runs |
| `--nothing`, `--impossible` | a task that is done already, or that can't be done | one session each | session, perhaps a merge request |
| `--question` | a task where the agent has to ask you | one session | session, which waits: cancel it |
| `--cancel` | the small task, which you cancel on its page | part of a session | session, perhaps a merge request |
| `--work-item 12` | the small task, for work item 12 of the project. Look afterwards whether the page of the session and that of the work item name each other | one session, two rounds | as the small task |
| `--second-session 35` | a new session for merge request 35, which the small task has made | one session | session, commits in it |
| `--narrow` | the small task with a second, narrow key; see below | one session, two rounds | as the small task |
| `--other` | the small task with the key of a project or a service account | one session, or nothing if it is refused | as the small task, or nothing |

**What a session costs isn't known.** GitLab bills each call to a model and documents no price or limit for a session. CI minutes come on top, and an automatic review if the project has one. Note the credits in GitLab's dashboard before and after.
The script can't cancel a session. After 45 minutes it stops waiting and says where you can.

## Afterwards

- **To paste back:** the lines between *from here* and *to here*. They name no project, person, branch or key. Of the messages in the session they have only how many there are and of which kinds. At the end they say whether GitLab Duo was asked to review the merge request, and whether by the owner of the token or by the flow.
- **To clean up:** the list at the end, which is only for you. Revoke a token that you made only for this.

The script never merges, approves or deletes anything.

## What the first trial showed

On 31 December 2026, with an ordinary personal token (scope `api`), the small task and one message:

- **Start:** it works over REST. The session was `created` after 20 seconds, `running` after 60 and `idle` after 81.
- **Merge request:** a draft, on a branch that begins with `duo/`, into the default branch, in the name of the token's owner. The session names it, and the token sees that. Its owner may approve it.
- **Commits:** the author is "Duo Developer", the committer is the token's owner. A pipeline ran for each.
- **A message to the idle session** works over REST. The second commit came on top of the first, and the merge request stayed a draft.
- **`idle` soon after a message is no end:** the session was still `idle` after 20 seconds, `running` after 60 and `idle` again after 101. So for two minutes after a message Willow takes that state for the old one, unless it has seen the session at work since. A restart of the service doesn't change that.
- **A second session on the same merge request:** GitLab started one itself, of the flow `recommend_reviewers/v1`, which ended after 5 seconds. Willow only asks for the session whose number it got at the start, so another one changes neither the status nor the link nor the copy.
- **No automatic review** came while it was a draft. Willow marks the draft as ready before it asks anybody for a review, and doesn't ask for one that has begun by itself within two minutes after that.

Not tried yet: whether an automatic review begins once the draft is ready, a question of the session, a long plan, a second session for the same merge request, a narrow key, the messages of a session, and a whole task in Willow.

## If you want to know whether a narrow key is enough

Make a second token: Generate token > Fine-grained token, tab User, resource *Duo Workflow*, with only the boxes Create, Read and Resume. With `--narrow` the script asks for it too, and says first what this key can't do. For that it tries to make a branch
from a commit that doesn't exist and to merge a merge request that doesn't exist, and it asks as `git push` does before it sends something. None of that can change the project, even if the key is allowed to.
