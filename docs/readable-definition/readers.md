# What the readers got wrong

Draft for BT-7420.

Each reader got one file and nothing else, and told what happens in eleven cases: the normal way, a duplicate, a red pipeline, findings, a dropped
task and others. Each was a new agent, so this shows what an agent understands, not what you do.

| File | Wrong | Not in the file |
|---|---|---|
| Today's | after "no duplicate" the triager can ask a second question (our comment says so, and is wrong); the planner picks the way after your answer | what an agent does that can't go on; what happens if `just ci-changed` fails again and again |
| New, 1st version | the planner writes the plan again after your answer | what `with: findings` does; whose review is meant |
| New, 2nd version | no way wrong | whether a push is always asked about: two comments disagreed |
| New, 3rd version | no way wrong | what each word of `checkAs` checks |
| New, with a line for each of these words | no way wrong; each word explained rightly | whether Willow closes the pull request if you drop the task at the end; who makes the issues if you split a task |

The reviewer for lost demands found nine places worth a change. The worst: `triage` handed on questions that you had already answered; the block for Linear was gone from the
outputs; "the commit that has it" read as if there always is one; the plan for a bug asked only for the cause. All are mended.

A second reviewer compared everything again with these nine in view: all nine are fixed, and nothing that would stop a task is left but one trap, which the third fix
had made worse. The triager is now told to put everything in one question, but after `maybe-duplicate` you could not drop or split the task: no way was open for it. The same trap is in
today's file. Now `dropped` is open after both questions. The reviewer's seven other points were small. Five are mended. Two aren't so: Beamtalk's
`AGENTS.md` does want a `## Changelog` always, and the owner does see the question itself. These last changes have been through the script, but no reader has seen them.

## After your answers

A new reader got the file with the new `verify` and `ship`, and thirteen cases. No way was wrong, but the file didn't say

- what happens if you write "looks good" and don't merge: now `yesIs: merged`, and the question stays open;
- how the reviewer can say `good` if its condition names a merge that hasn't happened: now two ways, one for the result and one for the merge;
- how long Willow waits for a run on main to begin: 15 minutes;
- what happens after 12 hours: the task waits for a person, like after each time limit;
- how a task can repair main if its own entry checks fail because main is broken: there the coder gets the output and starts.

Then you asked for an approval of each plan. Another new reader got that file and eleven cases: no way wrong, and all five gaps are closed. It also said rightly that you are
asked twice in the normal way, for the plan and the merge. Still not in the file: who hears of mistakes that were found but not fixed because somebody merged earlier, and what
you can choose when a time limit is over. 

Then any stage could have an approval in one line. A new reader got our file with one more after `build` and seven cases: no way wrong, and asked how to add one to `triage` and one before the
push, it wrote both rightly. It found three sentences at the top that contradicted each other. They are mended, and no reader has seen that.

The new file is longer than today's, 332 lines instead of 254. `ship` does more than before, and the top explains the form.
