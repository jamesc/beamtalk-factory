# Trying GitLab Duo's Developer flow by hand

For BT-7411. Before Willow can let this flow write code, some things have to be known that GitLab's documentation doesn't say. `scripts/try_duo_flow.py` finds them out, with your keys and in a project of yours. It is tested with a stand-in
for GitLab, not with a real key.

## Before you begin

1. **A project for tests**, in a group that has GitLab Duo, with at least one commit. Under Settings > Repository > Protected branches, only Maintainers may push to the default branch and merge into it. The script
   stops if a Developer may.
2. **The Developer flow is turned on** for the project, see [GitLab's page](https://docs.gitlab.com/user/project/merge_requests/developer/).
3. **Two keys.** On GitLab select your avatar > Edit profile > Access > Personal access tokens > Generate token > Fine-grained token. Let both expire in a few days.

| | Tab and resource | Boxes |
|---|---|---|
| **Flow key**: the one that is tried | User: *Duo Workflow* | Create, Read, Resume. Nothing else |
| **Reading key**: looks at the result, as Willow's normal key would | Group and project: *Project*, *Branch*, *Merge Request*, with access to only the test project | Read for each of the three |

## Run it

On a Mac or on Linux, with Python 3.9 or later, in Willow's folder:

```bash
python3 scripts/try_duo_flow.py https://gitlab.com/my-group/my-test-project --only-check
```

It asks for both keys and doesn't show them. They can also be in `GITLAB_FLOW_KEY` and `GITLAB_READ_KEY`. Never write a key into the command: it would stay in the history of your shell.

Then the same with another option, or with none for the small task. Except for `--only-check`, each says what it will do, and begins only after your `yes`.

| Option | What it does | Can cost at most | Leaves behind |
|---|---|---|---|
| `--only-check` | looks at the project, and at what the flow key can and can't do | nothing | nothing |
| none | one small task, then one message to the same session | one session, two rounds | session, merge request, branch |
| `--long` | creates a session with a task of 20,000 characters, without starting it | probably nothing; GitLab doesn't say | a session that never runs |
| `--nothing`, `--impossible` | a task that is done already, or that can't be done | one session each | session, perhaps a merge request |
| `--question` | a task where the agent has to ask you | one session | session, which waits: cancel it |
| `--cancel` | the small task, which you cancel on its page | part of a session | session, perhaps a merge request |
| `--second-session 35` | a new session for merge request 35, which the small task has made | one session | session, commits in it |
| `--other` | the small task with the key of a project or a service account | one session, or nothing if it is refused | as the small task, or nothing |

**What a session costs isn't known.** GitLab bills each call to a model and documents no price or limit for a session. CI minutes come on top, and an automatic review if the project has one. Note the credits in GitLab's dashboard before and after.
The script can't cancel a session. After 45 minutes it stops waiting and says where you can.

## Afterwards

- **To paste back:** the lines between *from here* and *to here*. They name no project, person, branch or key.
- **To clean up:** the list at the end, which is only for you. Revoke both keys.

The script never merges, approves or deletes anything. To see what the flow key can't do, it tries to make a branch from a commit that doesn't exist and to merge a merge request that doesn't exist, and it asks as
`git push` does before it sends something. None of that can change the project, even if the key is allowed to.
