# Working from issues on GitHub

This takes you from an empty permissions file to a task that does an issue, step by step. It begins where [the example that opens a pull request](../README.md#an-example-that-opens-a-pull-request) ends: Willow can already push to your repository and ask you.

All of it was built from GitHub's documentation and tested with a stand-in. To see whether it holds for your repository, [try it by hand](github-trial.md) first. That takes a minute.

## What happens in the end

1. You give the issue a label, or say `willow start "#123"`.
2. Willow reads the issue and gives it to the agents as text. While they work, it moves the issue to *In progress*, and before the pull request to *In review*.
3. You say yes to the push. The pull request says `Closes acme/shop#123`, so its merge closes the issue.

No agent gets a key for GitHub. Only Willow writes there.

## 1. A token

On GitHub: Settings > Developer settings > Fine-grained tokens. Take the one that Willow pushes with, or make a second one for issues. Its account has to be allowed to write to the repository.

| What Willow is to do | Right |
|---|---|
| read issues and pull requests | *Issues: Read*, *Pull requests: Read* |
| create and change issues, save plans | *Issues: Read and write* |
| set the priority, in an organization with issue fields | also, for the organization, *Issue Fields: Read* |

Start with reading only. You can add the rest later.

## 2. The permissions file

```yaml
push:
  acme/shop: {token: GH_TOKEN, ask: true}
issues:
  acme/shop:
    token: GH_ISSUES_TOKEN   # leave it out to use the token of `push`
    update: true             # status, labels, priority and assignee
    create: ask              # for a task without an issue; or true, or false
    plan: true               # save the plan there once you have approved it
automations:
  ready-issues:
    tokens: 3M
    github: {repository: acme/shop, people: [ann]}
```

In a public repository everybody can read what `create` and `plan` write. Without these lines both are off. [All settings](../README.md#a-task-about-an-issue-on-github).

## 3. The definition

In `factory.yaml` of the example, two lines more:

```yaml
    implement:
      worker: coder
      x-willow: {status: In progress}
    publish:
      worker: publisher
      x-willow: {status: In review}
```

If your repository has no status of its own, use labels, and name them here as they are called there, such as `"status: doing"`. In the permissions file, under `acme/shop`, then say which labels those are: `labels: {status: {prefix: "status: "}}`.

To start by a label, a file `automations/ready-issues/automation.md`:

```markdown
---
triggers:
  - provider: github
    event: issue_labeled
    filter:
      labels:
        in: [willow-ready]
---

Do what the issue says.
```

Create the label on GitHub first. Then start the service again, as it reads the permissions file only then.

## 4. Look, then try

```bash
willow check
willow start "#123"
```

`willow check` says whether the token can read the issues. GitHub doesn't tell whether it may also write, so look at the page of the first task: it says what was changed, and what GitHub refused.

## Good to know

- **Strangers can write in a public repository.** Only comments by people who may write there reach the agents, and only their labels start anything. A title or a description by somebody else is marked. Read an issue before you give it the label.
- **Willow notifies nobody by accident.** A `@name` in the text of an agent becomes plain text, as do words such as `Fixes #7` for an issue that isn't the task's. Commit messages stay as they are, so look at them before you say yes.
- **If you change the status yourself** while a task runs, Willow leaves it alone from then on.
- **Willow doesn't read sub-issues** or *blocked by*. Say in the text of the task what matters.
