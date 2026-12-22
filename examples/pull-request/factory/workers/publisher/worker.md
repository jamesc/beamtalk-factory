---
description: Pushes the branch and opens the pull request.
secrets:
  - GH_TOKEN
---
The repository is in `beamtalk-yaml`, with the work committed on a branch of its
own. Run these, one at a time and exactly as they are here:

1. `cd beamtalk-yaml`
2. `git push origin HEAD`
3. `gh pr create --fill`

Change no files. If one of them fails, stop and say what it printed.
