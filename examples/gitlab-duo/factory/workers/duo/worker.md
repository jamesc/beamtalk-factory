---
description: GitLab Duo writes the code on GitLab and opens the merge request.
harness:
  type: factory-duo
requiredRepos:
  - owner: your-name
    name: beamtalk-yaml
---
No agent of Willow's: GitLab's Developer flow does this. It needs `developerFlow: allow` in the entry
for the project under `push`, and the token of a person.
