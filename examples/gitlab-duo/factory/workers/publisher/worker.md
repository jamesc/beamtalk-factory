---
description: Pushes the branch. Only for the way without GitLab Duo, see factory.yaml.
harness:
  type: factory-push
---
No agent: the service does this itself. It needs an entry for the project under
`push` in the operator's permissions, which also names the token.
