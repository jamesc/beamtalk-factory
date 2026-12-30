Title: `BT-7420: A definition of the factory that people can read`

Body:

The factory's definition in `factory/` in the form that beamtalk-willow reads since jamesc/beamtalk-willow#302. The older form goes on working; this only moves Beamtalk to the new one.

**What changes for you**

- **Two approvals by default:** the plan and the merge. A push asks only if it changes a file on the `askFor` list that the approved plan didn't name.
- **At the merge question only the merge is the yes.** "Looks good" without a merge changes nothing. Say what has to change, or that the pull request is dropped.
- **A new stage, `ship`:** after the merge the service waits for the pipeline of `main`, with no agent and nobody asked. If it fails, the reviewer finds out whether this change is the cause, and you choose: start a task that fixes it, start one that reverts it, or neither. If `main` is green again before you answer, the question goes away.
- **A task may use 5 million tokens.** After that it waits for you.
- **`factory.yaml`** says at each way of a stage where it leads and when. `docs/development/factory.md` describes the new stages.

**Before you merge**

1. **Update beamtalk-willow first,** to a build with #302. An older one refuses this definition and goes on with the last good one.
2. **Permissions:** nothing has to be added to a file that works with today's definition. If it has `keys`, `LINEAR_API_KEY` has to be in it, as today.

**A task that is open during the switch**

- It keeps the stages that it began with. One that is in `build` goes on there, pushes, asks for the merge and ends after it; it doesn't wait for the pipeline of `main`.
- The limit of 5 million tokens applies to it at once, unless it was started with a limit of its own. If it has used more already, it waits for you.
- `factory/workers/clerk` stays for these tasks. It can go once none of them is open.

**Tested** with stand-in agents and a stand-in for GitHub: all stages from the task to the green `main`; a failed pipeline, a mistake found in the review and a change wanted at the merge, which each go back to `build`; a dropped pull request; a red `main` with a new task that fixes it, with "It isn't ours", and with `main` green again before the answer; and a task in `build` while the definition was changed. `willow check` accepts it with today's example of the permissions and with the new one.

**Not tested:** real agents, the real GitHub, a write to an issue in Linear, and the new task for a revert, which is started the same way as the one for a fix.

## Changelog

none
