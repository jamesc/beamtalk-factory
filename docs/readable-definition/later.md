# Possible later

Draft for BT-7420.

No factory here needs these, so they aren't in the form. There is room for each:

- a policy (OPA): one more kind of check, `policy: <file>`, beside `run` and `waitFor`;
- other facts, such as a deployment: more words in `waitFor`;
- parts with types that a definition names itself: a map under `checkAs` instead of a word;
- "two of three" people, or who gets a question: a map under `approvalBy`, and `askedOf` at a question;
- a limit for a question, and what happens without an answer: `timeout` and `otherwise` there too.

Could be offered to the spec's authors one day: entry and exit checks, results on the ways, a mark for approvals.
