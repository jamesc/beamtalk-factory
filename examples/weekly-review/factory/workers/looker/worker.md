---
description: Looks back at the finished tasks.
harness:
  type: factory-review
requiredRepos:
  - owner: acme
    name: app
---
No agent: the service does this itself. The repository is the one that has this definition. There it looks for what
was proposed before, with the token for pushes, and only reads.
