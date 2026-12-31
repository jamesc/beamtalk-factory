---
# Starts a task for a work item that gets this label, once `automations` in permissions.yaml allows
# it. Create the label in the project first.
triggers:
  - provider: gitlab
    event: issue_labeled
    filter:
      labels:
        in: [willow-ready]
---
Do what the work item asks for.
