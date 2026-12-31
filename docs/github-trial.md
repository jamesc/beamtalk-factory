# Trying issues on GitHub by hand

For BT-7446. What Willow does with issues on GitHub was built from GitHub's documentation and tested with a stand-in, not with the real GitHub. This script tries it once, with the same code as the service. It takes about a minute.

## Before you begin

1. **A repository for tests**, with issues turned on and at least one label. A new repository has some. Best is a private one in the organization where you want to use Willow: its status and priority are shown there too.
2. **A token**, for a day or two. On GitHub: Settings > Developer settings > Personal access tokens > Fine-grained tokens > Generate new token.
   - *Resource owner:* the owner of the repository. *Repository access:* only this repository.
   - *Repository permissions:* Issues, read and write. Metadata, read, is added by itself.
   - *Organization permissions*, only for the priority: Issue Fields, read.

## Run it

On a Mac or on Linux, in Willow's folder:

```bash
bash scripts/try_git_hub_issues.sh my-name/my-test-repository
```

It says what it will do and begins only after your `yes`. Then it asks for the token and doesn't show it. Never write the token into the command: it would stay in the history of your shell.

**What it does:** it creates an issue, finds it again, saves a plan as a comment and changes that. It sets the status, adds and removes the first label of the repository, assigns the issue to you and sets the priority to *Low*. Last it creates a second issue and
marks it as a duplicate of the first, which closes it. If that label starts something in the repository, such as a workflow, that starts.

## Afterwards

- **To paste back:** the lines between *from here* and *to here*. They name no repository, person or token.
- **Look at the first issue:** your name in its text must be plain and no link. Neither issue may have notified anybody.
- **A line with `-`** is no fault of Willow: the repository has no such thing, or the token may not see it. A priority needs an organization that has turned on issue fields.
- **To clean up:** close or delete the two issues, and revoke the token.

## Only looking

To see what an agent would get of an issue that is there, with your permissions file. It only reads:

```bash
bash scripts/try_git_lab_item.sh ~/.config/factory/permissions.yaml 'github.com:my-name/my-test-repository#1'
```
