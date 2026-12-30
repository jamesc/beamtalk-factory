# A conversation with Willow

A design for BT-7476. Nothing of it is built, and the owner decides before anything is. The code was read at `fd0f89e`. What was tried says so.

**It isn't** a stage, a planner or a foreman. It writes no code. No task depends on it: if it is off, everything continues.

## The recommendation

1. **Tools first, for the agent program you use anyway.** A page of Willow's own comes later, with the same tools.
2. **The agent reads and proposes. It never starts, instructs, answers or cancels.** It has no tool for that.
3. **Your yes is a button on a page of Willow, not a word in the conversation.** The page shows the exact text and what will happen. Later the button asks for
   a passkey: your fingerprint, face or PIN. A login isn't enough, as programs on your machine have it too.
4. **First step:** the tools that only read, a skill, and a link to Willow's start form with the text filled in. Size M.

## An example, with steps 1 to 3 built

> **You:** Should the checks have a tab of their own on the page of a task?
>
> **Agent** *(reads three files on main and tasks 9 and 12)*: I would. They push the plan off the screen. To decide: should the last lines of a failed check stay
> on the first tab? I suggest yes, since they say why a task is stuck.
>
> **You:** Yes. Newest first. Make it a task.
>
> **Agent:** No task in progress touches these files. This is the issue as I would write it: *(text)*. Nothing has been created yet. Look at it and start it here: *(link)*

The link opens a page of Willow with the text and what will happen, on the laptop or the phone. Drawings: that page at [1280](https://raw.githubusercontent.com/jamesc/beamtalk-willow/dd542f3050aed10f8e5096185f0ce57ec525d223/proposal-1280.png) and [390](https://raw.githubusercontent.com/jamesc/beamtalk-willow/dd542f3050aed10f8e5096185f0ce57ec525d223/proposal-390.png) pixels,
and the later page for the conversation at [1280](https://raw.githubusercontent.com/jamesc/beamtalk-willow/dd542f3050aed10f8e5096185f0ce57ec525d223/conversation-1280.png) and [390](https://raw.githubusercontent.com/jamesc/beamtalk-willow/dd542f3050aed10f8e5096185f0ce57ec525d223/conversation-390.png).

You press *Start with passkey*. Willow creates ENG-41 and starts task 18. Later:

> **You:** How is 18 doing?
>
> **Agent:** Its plan waits for you: *(link to the question in the inbox)*. Task 17 changes one of the same files.

## 1. Where does one talk?

| | A. Tools (MCP) and a skill for Claude Code, Codex or an IDE | B. A page of Willow, with an agent on the server |
|---|---|---|
| **Effort** | M. The JSON API has the data; `willow mcp` passes it on | L, and it needs the tools of A as well |
| **Safety** | Your program mostly has a shell, the web and other connectors. Willow can't limit those | Willow starts the agent: no shell, no web, no key for Linear, only files of main and Willow's tools. It runs as the service's user until there are containers |
| **Phone** | Only the yes, unless your agent program has an app that reaches the machine | Yes |

**Both, A first.** It shows within days which questions you ask. On a server it would run as `ssh server willow mcp` (not tried).

For B, the agent panel of Beamtalk's IDE has solved a fixed list of tools without your settings, messages that never answer an open question, and resuming an older conversation.
Its rules and the package `agents` can be used again. Its pages can't: they are Phoenix, and Willow's are Beamtalk.

## 2. What may it do without asking?

| | |
|---|---|
| Read tasks, logs, diffs, the inbox, missions, the budget and issues | without asking |
| Create an issue, start a task or a mission, instruct, pause or cancel a task | proposes; you confirm each one |
| Answer a question of a task, approve a push or a plan | links to the question; you answer there, as today |
| Everything else, such as raising a limit, continuing or deleting | not at all |

**Nothing that starts or steers work is allowed for good.** For many tasks, confirm one mission: its plan names all of them.

### How text by others can't become a yes, a task or an instruction

The rules have to hold even if the agent obeys an order that stands in an issue or a log:

1. **A proposal does nothing.** Willow stores it and shows it as plain text, with links and invisible characters made visible. *Start* works only once all of it was on the screen.
2. **Willow itself writes what will happen:** factory, stages, what you will be asked, whether it merges by itself, the token limit. The agent's reason comes last, marked as its words.
3. **The yes counts for exactly what was shown.** The passkey signs one record with the kind, the text, the factory, the task it is for, the limits, the approvals, the commit of the
   definition and the expiry. If any of it differs at the start, Willow asks again. A proposal can be used once and expires after 24 hours.
4. **An issue that changes after your yes stops the task.** Agents read it again when a stage begins. Willow keeps a checksum of what you saw. If the text or a comment
   has changed, other than by Willow, the task asks you before it continues.
5. **You always see a plan.** A task from a conversation doesn't skip `plan` because of a label, a size or an agent's judgement, as text by others can cause all three. Only you can leave it out, on the page of the
   proposal. Such a task then also asks before the merge.
6. **An instruction says where it is from.** Agents at work are told today that it is "an instruction of a person, word for word". It becomes "drafted by an agent, confirmed by a
   person". If the task has reached another stage since, Willow asks you again.
7. **At most five proposals are open, and ten in an hour.** Text that makes the agent propose without end can't bury your inbox. The phone gets no message for them.

### How Willow tells your yes from the agent's

**Today it can't.** Tried with a real service and a stand-in for the agent program: a small script answered three gates.

| The script sent the answer to | Recorded as |
|---|---|
| port 8630, nothing added | a user of the JSON API |
| port 8630, calling itself `willow` | a user of willow |
| port 8631, with a made-up Tailscale header | `ann@example.com` |

On another device nobody can make up the header, but a program on your laptop has your login anyway.

**A passkey closes this.** The browser signs only after your fingerprint, face or PIN, and Willow checks the signature. Once one is registered, **every** POST needs it, except for the proposal
itself and a short list of requests that change nothing, such as `check`. `willow start` and
`willow approve` then print a link. Only an administrator of the machine can register or replace a passkey, with a code from the terminal.

### What stays open

- **An agent with a shell as the service's user goes round all of this,** the passkey included. It can read the tokens and change the service's files. Only another user or containers (BT-7262) close it.
- **A label starts a task without a proposal,** if the definition has such an automation. An agent with your Linear key can set the label, and Linear says it was you.
  So such a task has to ask for its plan as well, and a proposed issue can't have such a label.
- **With A, private code can leave.** Your agent program may have the web, and text in a log can ask it to send a diff there. Willow can't prevent that. The tools for diffs and logs are off until you switch
  them on, and mark all they return as text by others.
- **You can confirm something bad.** The plan is then your second look.

## 3. Does it speak first?

**No.** While nobody talks, no agent runs and it costs nothing. *Willow needs you* stays the only message on the phone. When you begin, the agent looks up what happened since the last time.
Later the service itself, without an agent, could put "main is red" in the inbox. For "12 is done, 13 can start" there is `--after 12`, which starts 13.

## 4. One long conversation or many?

**Many short ones.** What happened is in Willow's records, and what was decided about one thing is in its issue.

**What always holds,** such as "titles begin with the issue's number": a short file in the repository, `docs/decisions.md`. The agent proposes a task that adds a line, and reads the file from main only.
A change of this file or `AGENTS.md` always asks you before the merge, or one bad line would steer every later conversation. The file gives no permission: "no approval of merges" belongs in the definition and your permissions file.

## 5. Whose keys, permissions and budget?

- **A:** your own sign-in. Willow can't see or limit what it uses.
- **B:** the service's sign-in. It counts in the limits for a day and a week, and has a limit of its own, 2M tokens a day to begin with. At the limit the conversation pauses and tasks continue.
- **Several factories:** one conversation for all. BT-7444 allows only repositories that are trusted alike on one list. Each proposal names its factory.

## 6. Does it need a place in the definition?

**No.** The Open Factory Spec describes who works on a task, and this isn't part of one. Whether it is on, its model and its limit belong in the operator's permissions file.

## 7. The first step

**`willow mcp` with tools that only read** (status, a task, the inbox, missions, automations, the budget), **a skill of about a page, and the start form with a text from a link.** You ask in Claude Code, in a clone of
the repository, and press *Start* on the form. Nothing gets a new right. The issue is still written by you or by your agent program. **Try for two days:** how many questions got a useful answer, and how many proposals you had to rewrite.

| Step | | Size | Needs |
|---|---|---|---|
| 1 | The tools that read, the skill, the form | M | nothing |
| 2 | Proposals: rules 1, 2, 4, 6 and 7, creating an issue, the page above | L | rule 5: BT-7475 |
| 3 | The passkey, and rule 3 | M | step 2. An independent security review |
| 4 | The page for the conversation, with its limit | L | step 3. On a server with keys: containers |
| 5 | "Main is red" in the inbox. Today only a task in `ship` knows it | S | BT-7461 |

**The skill** takes from `burn-backlog`, which instructs the session that does this by hand today, what is general: write no code, look before you say that something is done, don't start what waits for
something open, keep tasks in the same files apart, record a decision at the issue, and don't look for a way round a refusal. Willow itself already
handles free slots, order, retries and pipelines. Labels, sizes, areas and the test repository are only Beamtalk's. "Merge when green" and "start the next one" are not taken over: here they are settings, or a mission that you confirmed.

## What the API lacks

It has the data for step 1. What is new since a time can be asked only task by task, which is slower.

| Missing | Step |
|---|---|
| A tool server: nothing in Willow speaks MCP. A text for the form: `/issues?new=1` takes none (tried) | 1 |
| Proposals, and "drafted by an agent" in the records, which have only `who` and `through` | 2 |
| Creating an issue: `Linear` changes and comments on issues, and creates none | 2 |
| The checksum of an issue at your yes. `IssueText sum` exists and is recorded when a stage begins | 2 |
| A task that can't skip its plan, whatever the conditions say | 2, BT-7475 |
| Any proof of who asks | 3 |
| An agent run outside a task, with its own count of tokens | 4 |

## What it needs from others

- **BT-7475** (skipping stages): its record of *who decided* must tell a person from an agent, and it needs a mark "always ask for the plan" on a task. Text or an agent may make a task stricter, never looser.
- **BT-7461** (merging without a person): the files that always ask need the decisions file and `AGENTS.md` on the list.
- **BT-7444** (several factories): the tools need its `--factory` and `/api/factories`.

An agent that hadn't seen this document tried to break the rules. Its findings added rules 4 and 6, tightened 3, 5 and 7, and led to "every POST" and to most of *What stays open*.

## For the owner to decide

1. **Tools for your agent program first, the page later?** Suggestion: yes.
2. **A passkey for every change, so that `willow start` and `willow approve` print a link?** Suggestion: yes, and switched on by you. Without it the page prevents mistakes, and no program that means harm.
3. **Does every task get at least one look by a person, at the plan or at the merge,** also those from a label or the command line? With BT-7461 and BT-7475 together a small task could have none. Suggestion: yes.
4. **May Willow create issues in Linear with its own key?** Suggestion: yes, only from a confirmed proposal and only in the team in your permissions.
5. **Is `docs/decisions.md` the right place for decisions?** Suggestion: yes. Changes to it always ask you.
