# Two automations for Beamtalk's definition

Not for merging here. Patches for jamesc/beamtalk, on its main at 3ee9faa87d:

| Patch | What it adds |
|---|---|
| `ready-issues.patch` | An issue that gets the label `factory-ready` in Linear starts a task |
| `weekly-review.patch` | Each Monday one proposal for the definition, as a pull request, or none |
| `both.patch` | Both. Use this one in place of the two, as they change the same place in the example of the permissions |

```bash
git apply <this folder>/ready-issues.patch
```

**First the owner adds these lines to the permissions, then restarts Willow, and only then the patch is merged.** The patches add the same lines to the
example of the permissions.

## For `ready-issues`

The label `factory-ready` has to be there in Linear. Without these lines the definition loads, and nothing starts by a label.

```yaml
automations:
  ready-issues:
    tokens: 5M                   # the most that one of these tasks may use
    linear:
      team: BT
      people: [you@example.com]  # whose labels count: your mail address in Linear
      open: 1                    # how many of its tasks may be open at once
```

## For `weekly-review`

**Without the lines for `improver` or without `paths` Willow refuses the definition, and no new task starts.** `improver` goes under `workers`, which is there
already. If the file has `automations` already, add only what is below it.

```yaml
workers:
  improver:
    level: commands
    commands:
      - git add *
      - git commit *
      - git log *
      - git diff *
      - willow check --definition factory
automations:
  weekly-review:
    tokens: 1M          # the most that one run may use
    paths: [factory/]   # the only files that it may push
    ask: true           # you see each text before it is pushed
```

## What was tried

With stand-ins for the agents, GitHub and Linear, on Willow's code of #328 and the definition of #7634 before its merge:

- **The label:** it started a task for the issue, which went up to the question for the plan.
- **The week:** five finished tasks in which `just ci-changed` had failed once. The run found that, the agent got it and committed a change, `willow check` passed,
  Willow asked before the push, and opened the pull request after the yes.
- **The definition loads** with each patch and with both, with the lines above. On the merged definition only `both.patch` was loaded.

Not tried: real agents, the real GitHub and Linear, and a server. There the service has `/usr/local/bin` in its `PATH`, where `willow` is.
