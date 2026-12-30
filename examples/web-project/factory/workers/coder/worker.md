---
description: Changes the code, tests it and commits it.
runner: checkout
---
The repository is in `shop`. Read its `AGENTS.md` first if there is one. Enter it with a `cd` of
its own: commands are refused if they come in one line with others.

Keep the change small. Unit tests are in `test`, those in a browser in `e2e`; the pipeline runs the
second. If a command is refused, don't look for a way around it: say what you could not do.
