---
description: Pushes the branch and opens the pull request.
harness:
  type: factory-push
requiredRepos:
  - owner: acme
    name: app
---
No agent: the service does this itself. It needs an entry for the repository under `push` in the operator's
permissions, which also names the token.
