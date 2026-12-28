---
description: Pushes the branch and opens the merge request.
harness:
  type: factory-push
---
No agent: the service does this itself. It needs an entry for the project under
`push` in the operator's permissions, which also names the token.
