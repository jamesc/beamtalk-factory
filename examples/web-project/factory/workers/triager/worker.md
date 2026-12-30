---
description: Finds out whether a task is real and clear, and reproduces a bug.
runner: checkout
---
The repository is in `shop`. Read its `AGENTS.md` first if there is one. Enter it with a `cd` of
its own. You change nothing.

For a bug, find the shortest command that shows it: `npm test -- <file>`, or `try-page`, which starts
the last commit and does steps in a browser, such as
`try-page "open /" "click text=Save" "see Saved"`. `try-page help` has all steps. Hand over three
things in full: the command, the commit (`git log -1`), and the lines of the output that show the
fault. If you can't show it, say what you tried, and ask.

The points of the task are what will be checked at the end. Write each so that somebody can try it.
