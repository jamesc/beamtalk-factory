# Willow: all changed texts, before and after

BT-7417, all four parts, grouped by where one sees them. … stands for what differs each time, such as a name or a number. If a text is seen in several places, it is listed once, where it is seen most.

All four parts are merged: #292, #314, #317 and #319. The README and the word list, docs/words.md, use the same words; their changes are in the text of #319.

## Home

With the messages about the service and about what is missing on the machine.

| Before | After |
|---|---|
| `All is there.` | `Nothing is missing.` |
| `gave no answer that the factory understands` | `gave an unexpected answer` |
| `` see to what `…` says `` | `` fix what `…` reports `` |
| `it isn't known whether all is there` | `it isn't known whether anything is missing` |
| `an earlier build read the definition; it is read again within seconds` | `an earlier build read the definition; the service reads it again within seconds` |
| `Something is wrong with the service` | `The service reports a problem` |
| `… things are wrong with the service` | `The service reports … problems` |
| `Here is what it says itself.` | `The service's messages:` |
| `A task can't go on where it needs it.` | `A task that needs it gets stuck.` |
| `A task can't go on where it needs one of them.` | `A task that needs one of them gets stuck.` |
| `check before starting stage 'x'`, `check before moving on from stage 'x'` | `entry check of stage 'x'`, `exit check of stage 'x'` |
| `; the task then goes on by itself` | `; the task then continues automatically` |
| `and goes on by itself when that is there.` | `and continues automatically once it is installed.` |

## Inbox

| Before | After |
|---|---|
| `Doesn't need you any more` | `No longer needs you` |
| `The tasks wait until then and go on by themselves.` | `The tasks wait until then, and continue automatically.` |
| `There is nothing to answer here. It goes away once the problem is fixed.` | `This can't be answered. Fix the problem and it disappears from the inbox.` |
| `This doesn't need an answer any more, so nothing was sent.` | `This no longer needs an answer, so nothing was sent.` |
| `The task is stuck for another reason now, so nothing was sent. This is the new one.` | `Nothing was sent, as the task is now stuck for another reason, shown below.` |
| `The task has gone on already, or could not start. This is how it is now.` | `The task has already continued, or could not start. Its current state is below.` |
| `Checks` (what a stuck task says about its exit checks) | `Exit checks` |
| `What you opened doesn't need you any more.` | `What you opened no longer needs you.` |
| `All clear` | `Nothing needs you` |
| `The tasks go on by themselves. New questions show up here.` | `Questions and problems of tasks appear here.` |

## A task's page

### The page itself

| Before | After |
|---|---|
| `This task is not there any more.` | `This task no longer exists.` |
| `Open the log of …` | `Open the session of …` |
| `Open the agent's log` | `Open the agent's session` |
| `Checks before starting` | `Entry checks` |
| `Checks before moving on` | `Exit checks` |
| `A check before moving on is a check of the result` | `An exit check is a check of the result` |
| `Has to be mended`, with a result | `Must be fixed` |
| `Check before starting` | `Entry check` |
| `Check before moving on` | `Exit check` |

### Whose turn it is, and what to do

| Before | After |
|---|---|
| `Your turn: probably something on this machine` | `Your turn: probably a problem on this machine` |
| `Your turn: something on this machine` | `Your turn: a problem on this machine` |
| `Look at what the check printed. No agent has changed the code yet, so fix this machine, or the branch that the task started from; then merge that branch in the task's working copy.` | `Read the check's output. No agent has changed the code yet, so the cause is this machine or the branch that the task started from. Fix the machine, or fix the branch and merge it in the task's working copy.` |
| `Look at what the check printed. If this machine is the cause, fix that first, as the agent can't. If the work is, fix it in the task's working copy, or leave it to the agent.` | `Read the check's output. If the cause is this machine, fix it: the agent can't. If it is the code, fix it in the working copy or let the agent try again.` |
| `Do what the agent says, if that is right.` | `Check the agent's advice, and follow it if you agree.` |

### Why a task is stuck

| Before | After |
|---|---|
| `the check … before starting stage '…' could not run:` | `the entry check … could not run at stage '…':` |
| `the check … before starting stage '…' failed with exit status` | `the entry check … failed at stage '…' with exit status` |
| `a check before moving on from stage '…' failed, and` | `an exit check failed at stage '…', and` |
| `the check … before moving on from stage '…' failed … times in a row,` | `the exit check … failed … times in a row at stage '…',` |
| `the check … before moving on from stage '…' could not run:` | `the exit check … could not run at stage '…':` |
| `the check … before starting`, `the check … before moving on` | `the entry check …`, `the exit check …` |
| `see to what is missing, then try again or cancel the task; a variable or the PATH of the service changes only with a restart, after which the task goes on by itself` | `set or install what is missing, then try again or cancel the task. For a variable or the PATH, restart the service, and the task then continues automatically` |
| `The task goes on by itself after that` | `The task then continues automatically` |
| `and the task goes on by itself` | `and the task then continues automatically` |
| `the check before starting could not be run`, `the check before moving on could not be run` | `the entry check could not be run`, `the exit check could not be run` |
| `is no agent, but` | `is not an agent, but` |

### An agent's session

| Before | After |
|---|---|
| `Log of …:` | `Session of …:` |
| `This agent has no log yet. If it started before Willow kept such logs, it gets none.` | `This session has no entries yet. If it started before Willow recorded sessions, it won't get any.` |
| `This agent has no log. Either it ran before Willow kept such logs, or the log could not be written or is too large.` | `This session was not recorded: it ran before Willow recorded sessions, or it could not be written or is too large.` |
| `this agent has no log` | `this session was not recorded` |
| `Below are its messages from the full log.` | `Below are the agent's messages from the full log.` |
| `open that entry in the log.` | `open that entry in the session.` |
| `Show the whole log` | `Show the whole session` |
| `The log ends here: it has reached the limit for one agent's run or for one task. The agent went on.` | `The recording ends here: it has reached the limit for one session or for one task. The agent continued.` |

### Ask, instruct, go back, delete

| Before | After |
|---|---|
| `There is no answer; ask again if you still want one` | `No answer came. Ask again if you still need one` |
| `It approves nothing and doesn't change what agents may do.` | `An instruction doesn't answer a question or change permissions.` |
| `The task needs you, and that stays so. Its agent gets this with the next step, once you let the task continue.` | `The task still needs you. Its agent gets your instruction with the next step, once you continue the task.` |
| `which is still open. The next stage's agent gets it.` | `which is still open. The agent of the next stage gets your instruction.` |
| `gets this as soon as its current step is over.` | `gets your instruction as soon as its current step is over.` |
| `The next step that does a stage's work gets this. If none follows, no agent does.` | `The next agent that works on a stage gets your instruction. If no stage follows, no agent gets it.` |
| `The working copy stays as it is, and so does what was pushed. From there the task goes through its stages as usual, and asks its questions again.` | `The working copy and what was pushed don't change. After that stage the task goes through the next ones as usual, and asks its questions again.` |
| `the logs of its agents and its working copy` | `the sessions of its agents and its working copy` |

### Questions

| Before | After |
|---|---|
| `A question (it ends with '?') is answered and decides nothing.` | `If your text ends with '?', an agent answers it and the task keeps waiting.` |
| `This is a question, so it decides nothing. The task still waits for an answer to '…': ….` | `You asked a question, so the task is still waiting for an answer to '…': ….` |
| `Has to be mended`, above an agent's findings | `Must be fixed` |
| `the check before the start` | `the entry check` |
| `the check` | `the exit check` |


## Token use

| Before | After |
|---|---|
| `The tasks wait until then and go on by themselves.` | `The tasks wait until then, and continue automatically.` |
| `They count at once: for a day in the 24 hours, and for a week in the 7 days.` | `They are added at once: to the 24-hour limit for a day, and to the 7-day limit for a week.` |

## Setup

### The page itself

| Before | After |
|---|---|
| `What stands there isn't shown, as it may be the value itself.` | `The entry isn't shown, as it may be the key itself.` |
| `How the service works now, and what it may do. To change it, change its files; nothing can be changed here.` | `This page is read-only. To change a setting, edit the files.` |
| `What they say can't be shown until then.` | `Their contents can't be shown until they are corrected.` |
| `This page shows what they say, though it is not in use.` | `This page shows their contents, which are not in use.` |
| `The files are in use as they are now, loaded ….` | `The current files are in use, loaded ….` |
| `How it stands with them isn't known: the service is busy, or it needs a restart for this.` | `Status unknown: the service is busy or needs a restart.` |
| `this version of the service does nothing with them` | `this version of the service ignores them` |
| `The definition names none.` | `The definition uses no keys.` |
| `It can't push anywhere. The permissions file has no entry for it.` | `The service can't push anywhere, as the permissions file has no entry for a repository.` |
| `it resolves review threads that an agent has dealt with` | `the service resolves review threads that an agent has worked on` |
| `it runs a check again that never began` | `the service reruns checks that never started` |
| `Checks before starting (the service runs them)` | `Entry checks (run by the service before the agent starts)` |
| `Checks before moving on (the service runs them)` | `Exit checks (run by the service when the work is done)` |
| `Output (for the agent; all that later stages see)` | `Output (for the agent; later stages see only this)` |
| `Waits for (no agent runs meanwhile)` | `Waits for (no agent is running)` |
| `Asks you` | `Questions` for what is asked only in some cases, `Approval` for what is asked every time |
| `Asked every time (at each question)` | (taken out, as the row `Approval` says it) |
| `Results (the agent gives one)` | `Results (chosen by the agent)` |
| `It counts once the service and then the foreman have checked it.` | `The service checks the result first, then the foreman.` |
| `Checks before moving on with this result, the service runs them:` | `Exit checks for this result, run by the service:` |
| `No agent has begun here yet.` | `No agent has started in this stage yet.` |
| `If it isn't, the next stage is picked from the ways on.` | `If it isn't, one of the next stages is chosen.` |
| `If it is merged meanwhile →` | `If it is merged before that →` |
| `no usable name; it isn't shown, as it may be a value` | `no usable name; the entry isn't shown, as it may be the key itself` |
| `A task that has entered this many stages is stopped, as it may go in circles.` | `A task is stopped after this many stages, in case it is looping.` |
| `A task that has used this many is stopped, not counting what is read from a cache.` | `A task is stopped once it has used this many. Cache reads don't count.` |
| `All tasks may use this many together in 24 hours, then they wait. Counted likewise.` | `Once all tasks together have used this many in 24 hours, they wait. Cache reads don't count.` |
| `1 check before starting` | `1 entry check` |
| `2 checks before moving on` | `2 exit checks` |

### Problems of the definition: what is wrong, and what to do

| Before | After |
|---|---|
| `Nothing: this goes on by itself.` | `Nothing to do: the service is fetching it.` |
| `Nothing at first: the service tries again every few seconds.` | `Wait a moment: the service tries again every few seconds.` |
| `It is tried again by itself.` | `The service tries again automatically.` |
| `The YAML is broken` | `The YAML is not valid` |
| `A field that doesn't exist` | `Unknown field` |
| `Check how it is spelt, or take it out.` | `Check the spelling, or remove it.` |
| `A name that nothing has` | `Unknown name` |
| `Check how it is spelt, or add what it should name.` | `Check the spelling, or add what has this name.` |
| `A file that isn't there` | `File not found` |
| `This service can't run it` | `This service doesn't support it` |
| `Nothing leads to it` | `The stages don't connect` |
| `` Name it in the `to` of a stage, or take it out. `` | ``Check the `to` of the stages: at least one path must lead from the start to `end`, and a result must lead to each way and each gate.`` |
| `It leads back to itself` | `An agent leads stages inside its own`; to do: `Give the inner stages to another agent.` |
| `The foreman is not clear` | `The foreman is not set up correctly` |
| `Give the workerRole foreman to exactly one agent.` | ``Exactly one agent must have `workerRole: foreman`. It must be the `worker` of the blueprint, and it can't have a stage inside another agent's stages.`` |
| `Something is not as it must be` | `This setting is not valid` |
| `is no agent, so nobody could mend what the check finds;` | `is not an agent, so nobody could fix what the check finds;` |
| `is no agent; put` | `is not an agent; put` |
| `is no agent, so` | `is not an agent, so` |
| `it is no valid YAML` | `it is not valid YAML` |
| `is no agent, so nobody could do the work again` | `is not an agent, so nobody could do the work again` |
| `'approvals' is no whole number of at least 1` | `'approvals' is not a whole number of at least 1` |

### Automations

| Before | After |
|---|---|
| `1 open issue had the label before, which doesn't count; set it anew to have it taken` | `1 open issue already had the label, so it is not taken; remove the label and set it again to start a task for it` |
| `… open issues had the label before, which doesn't count; set it anew to have them taken` | `… open issues already had the label, so they are not taken; remove the label and set it again to start tasks for them` |
| `is no length of time in hours` | `is not a length of time in hours` |
| `every … is no time at all` | `every … is not a length of time` |
| `'…' is no …, which goes from … to …` | `'…' is not a valid … (… to …)` |

### Imports, plugins and permissions

| Before | After |
|---|---|
| `is no name of a host` | `is not the name of a host` |
| `is no commit there` | `is not a commit there` |
| `whose name is no UTF-8` | `whose name is not UTF-8` |
| `it is no text` | `it is not text` |
| `is no directory in the repository` | `is not a directory in the repository` |


## Terminal

Only what the command says itself. It also shows many texts of the other groups, such as why a task is stuck.

| Before | After |
|---|---|
| `check before starting` | `entry check` |
| `check before moving on` | `exit check` |
| `is no name of an automation` | `is not the name of an automation` |
| `how it stands with the automations isn't known:` | `the status of the automations isn't known:` |
| `Nothing is decided, and the question above stays open. An agent answers yours.` | `The question above is still open. An agent answers yours.` |
| `task … is told.` | `task … has your instruction.` |
| `is no number or part of an id of a task` | `is not the number of a task or a part of its id` |
| `is no mission; they are called` | `is not a mission; they are called` |
| `… is no plan that can be started` | `… is not a plan that can be started` |
| `the logs of its agents and working copy` | `the sessions of its agents and working copy` |
| `"Often" is no reason to allow something. That stays your decision` | `Refused often doesn't mean safe to allow. You decide` |
| `is no ordinary file` | `is not an ordinary file` |
| `leaves out the checks before starting stage …:` | `leaves out the entry checks of stage …:` |

## Pushes, pull requests and trackers

### The question before a push

| Before | After |
|---|---|
| `The commit messages have the placeholder for … in them, as a container gets it in place of the key. It opens nothing.` | `The commit messages contain the placeholder for …, which a container gets in place of the key. The key itself is not in them.` |
| `Answer 'yes' to push it. With any other answer nothing is pushed, and the task goes on with what you said.` | `Answer 'yes' to push. Any other answer goes to the agents, and nothing is pushed.` |
| `The service puts what it sees, as it stands above, before that text.` | `The service puts what it found in the change, as shown above, before that text.` |
| `With anything else, such as 'no, because …', nothing is pushed and the agents get your words` | `Any other answer, such as 'no, because …', goes to the agents, and nothing is pushed` |
| `has the placeholder for … in it, which opens nothing` | `contains the placeholder for …, not the key itself` |

### What isn't accepted, or didn't work

| Before | After |
|---|---|
| `is no ordinary clone` | `is not an ordinary clone` |
| `GitHub wants no more questions for now` | `GitHub's rate limit is reached` |
| `(it is no text)` | `(it is not text)` |
| `has expired or was taken back` | `has expired or was revoked` |
| `is no pull request on GitHub` | `is not a pull request on GitHub` |
| `it has not the scope 'api', without which it can't open a merge request` | `it doesn't have the scope 'api', which it needs to open a merge request` |
| `is no merge request on` | `is not a merge request on` |
| `is no text` | `is not text` |
| `it is no pull request on` | `it is not a pull request on` |
| `is no name of a repository` | `is not the name of a repository` |
| `is no branch for a task` | `is not a branch for a task` |
| `the names of its files or its commit messages are no UTF-8` | `the names of its files or its commit messages are not UTF-8` |
| `this is no commit` | `this is not a commit` |
| `its .git is no directory` | `its .git is not a directory` |
| `(output that is no text)` | `(output that is not text)` |
| `is no issue of the team` | `is not an issue of the team` |

### What an agent or a reviewer reads

| Before | After |
|---|---|
| `…, which a person has to see to` | `…, which only a person can resolve` |
| `its title has not the form that the project wants` | `its title doesn't have the form that the project wants` |
| `Mend that.` | `Fix that.` |
| `in and mend it.` | `in and fix it.` |
| `Mend what is wrong with it.` | `Fix what is wrong with it.` |
| `Reopen it if it is not dealt with.` | `Reopen it if something is still missing.` |


## The service's own messages

In its log, and on Home if something is wrong.

| Before | After |
|---|---|
| `it is no record of automations` | `it is not a record of automations` |
| `is no record` | `is not a valid record` |
| `it is no record of a budget` | `it is not a record of a budget` |
| `the log of an agent of task … can't be written` | `the session of an agent of task … can't be written` |
