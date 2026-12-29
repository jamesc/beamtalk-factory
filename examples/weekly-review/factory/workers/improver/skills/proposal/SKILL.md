---
name: proposal
description: How to write the commit message for a change to the factory. It becomes the text of the pull request.
---
The first line says what changes, in at most 70 characters. After an empty line come these parts, a few sentences each:

```text
Seen: in how many of how many finished tasks, their numbers, and what it cost.

Change: what is different now, and why that prevents it.

Could make worse: what a sceptic would say. There is always something.

How we will know: which number should go down, and where one sees it.

Your permissions file: nothing to change, or the line that would help and what it risks. Merging doesn't change it.

Willow-Proposal: the name of the point, exactly as it stands behind "Name:"
```

**Anyone may be able to read it.** Numbers, names of checks and the numbers of tasks are all the evidence it needs. Leave out:

- the output of commands, paths outside this repository, and addresses,
- the names of people, customers, machines and other repositories,
- quotes from issues, from logs and from what the owner has said,
- anything that looks like a key.

Say plainly how many tasks it was. Three tasks are a hint and no proof.
