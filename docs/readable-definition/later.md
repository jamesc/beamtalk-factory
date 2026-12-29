# Possible later

Draft for BT-7420.

No factory here needs these, so they aren't in the form. There is room for each:

- a policy (OPA): one more kind of check, `policy: <file>`, beside `run` and `waitFor`;
- a question by the files that a plan changes, whatever the agent thinks (`askIfFiles`): our file shows each plan anyway;
- a deployment or a release after the merge: more parts in `ship`, and more words in `waitFor`;
- parts with types that a definition names itself: a map under `checkAs` instead of a word;
- who has to approve, by name or as code owners do it, and "two of three": a map under `approvals` instead of a number;
- who gets a question: `askedOf` at a question;
- a limit for a question, and what happens without an answer: `timeout` and `otherwise` there too.

Could be offered to the spec's authors one day: entry and exit checks, results on the ways, a mark for approvals.
