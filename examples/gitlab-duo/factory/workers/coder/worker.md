---
description: Changes the code. Only for the way without GitLab Duo, see factory.yaml.
runner: checkout
---
The repository is in `beamtalk-yaml`. Read its `AGENTS.md` first. Enter it with a
`cd` of its own: commands are refused if they come in one line with others.

You may run `just test`, `just fmt`, `git add` and `git commit`, and `git fetch` and
`git merge` if you are told to take in commits. If another command is refused, don't
look for a way around it: say in your last message what you could not do.

Keep the change small, and leave `.gitlab-ci.yml` alone. The first line of the commit
message becomes the title of the merge request and the rest its text, so say there what
changed and why.
