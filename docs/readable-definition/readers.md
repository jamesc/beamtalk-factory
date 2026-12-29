# What the readers got wrong

Draft for BT-7420.

Each reader got one file and nothing else, and told what happens in eleven cases: the normal way, a duplicate, a red pipeline, findings, a dropped
task and others. Each was a new agent, so this shows what an agent understands, not what you do.

| File | Wrong | Not in the file |
|---|---|---|
| Today's | after "no duplicate" the triager can ask a second question (our comment says so, and is wrong); the planner picks the way after your answer | what an agent does that can't go on; what happens if `just ci-changed` fails again and again |
| New, 1st version | the planner writes the plan again after your answer | what `with: findings` does; whose review is meant |
| New, 2nd version | no way wrong | whether a push is always asked about: two comments disagreed |
| New, as it is now | no way wrong | what each word of `checkAs` checks; whether Willow closes the pull request if you drop the task at the end |

The reviewer for lost demands found nine places worth a change. The worst: `triage` handed on questions that you had already answered; the block for Linear was gone from the
outputs; "the commit that has it" read as if there always is one; the plan for a bug asked only for the cause. All are mended, and nobody has reviewed them again.

The new file is longer than today's, 301 lines instead of 254: the lists take more lines, and the top explains the form.
