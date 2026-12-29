# Old and new names

Draft for BT-7420. What stands under `x-willow`, and the results and questions of our file.

| Today | New | Why |
|---|---|---|
| `result.verdicts`, a table beside `to` | `result` on each way in `to` | each condition stood twice, not always with the same words |
| `after` | `onlyAfter` | says that the way is closed before; can be a list |
| `gives` | `checkAs` | it decides what Willow checks, not what the agent gives |
| `ask` | `foremanAlsoChecks` | says who is asked |
| `checks` under two verdicts | `exitChecks` of the stage | your word, and stands once |
| `pullRequest: green` | `waitFor: [pipeline, review, no-conflict]` | says what green means, and fits GitLab |
| `whenMerged` | `asSoonAs: merged` on the way | all ways out of a stage stand in `to` |
| `answers` | `buttons` | these are buttons; the owner can also answer in words |
| `issue: {proposal, duplicate}`, `issue: {plan}` | `updateIssue: {statusAndLabelsFrom, closeAsDuplicateIfYesAt}`, `updateIssue: {commentFrom}` | `duplicate: duplicate` and `plan: plan` said nothing |
| results `has`, `closed`; `refused` | `already-done`, `is-duplicate`; `not-pushed` | readable without the table |
| `clean`, `mend` | free names; ours are `good`, `needs-changes` with `returnsFindings` | Willow has the two words built in |
| gates `duplicate`, `clarify`, `decide` with verdicts `duplicate`, `unclear`, `undecided` | `maybe-duplicate`, `needs-answer`, `needs-decision` | one name instead of two |
| – | `approvalBy`, `askIfFiles` | new |

**These stay:** `entryChecks`, `exitChecks`, `run`, `in`, `timeout`, `otherwise`, `tokens`, `plugins`, `needs`, `toDoList`, and the results `clear`, `ready`,
`done`, `dropped`, `pushed`, `declined`, `stuck`.
