# factory

A Factory for Software.

A Beamtalk application.

## Status

The runtime is being built in phases (see `SPEC.md`). `FactoryStore` loads and
watches a factory tree, and `FactoryService` runs a task on the factory's
foreman. Blueprints aren't supported yet. **Automations aren't supported yet:**
no trigger provider is registered, so a factory with an automation, enabled or not, is
refused at load.

## Building

Needs a recent nightly build of Beamtalk; CI uses the latest. One from 18 December
2026 is too old: it builds the project but refuses the `--connect` commands below.

```bash
just build
```

## Testing

```bash
just test
just kill-rounds    # kills a real service with kill -9 at random moments
```

## Running

```bash
FACTORY_ROOT=/srv/my-factory beamtalk run .
```

starts the service in the background. Its log is `workspace.log` in the
workspace's directory under `~/.beamtalk/workspaces`.

With settings that can't work, or a data directory that another service is
using, the command exits with status 1 and names a `startup.log`, which holds
the reason. A definition that doesn't load doesn't stop the service: `status`
says what is wrong, and it goes on once that is mended.

| Variable | Meaning | Default |
|---|---|---|
| `FACTORY_ROOT` | the factory definition, the directory with `factory.yaml` | none: required |
| `FACTORY_DATA` | journal and workspaces | `.factory` |
| `FACTORY_MAX_RUNS` | agent runs at the same time | 4 |
| `FACTORY_MAX_ATTEMPTS` | attempts or resumes in a row without a completed turn before a task is held | 3 |
| `FACTORY_DEFAULT_HARNESS` | harness of a worker with a `model` and no `harness` | `claude-code` |

Commands go to that service with `--connect`. One that is sent while the service
is still starting waits for it, up to 10 seconds:

```bash
beamtalk run --connect Main main: -- start "Fix the login page"   # prints the task's id
beamtalk run --connect Main main: -- status
beamtalk run --connect Main main: -- cancel <task>
beamtalk run --connect Main main: -- retry <task>
```

or, from a program or `beamtalk repl`, `FactoryService start:`, `status`,
`cancel:` and `retry:`. `beamtalk workspace stop` stops the service.

- **Status** lists what is wrong with the settings or the definition, and every
  open task. A `#held` task waits for a person; its `reason` and `action` say
  why and what to do. `retry` lets it go on, or says why it can't. `status`
  itself fails when no service is running, which is also so once it has given up
  after more than 10 crashes in a minute. `beamtalk run .` starts it again.
- **Cancel** stops the agent at once. If that can't be recorded, since the disk is
  full for example, the command says so after some seconds. The task is closed as
  soon as it can be, but goes on if the service is restarted before that.
- **One service per data directory**, on one machine. A second one refuses to
  start. The lock of a killed service doesn't get in the way.
- **After a restart**, also after `kill -9`, every open task goes on from its
  journal. An interrupted run is resumed if its session is known and the worker
  still has the same harness, or else entered again as the next attempt.
- **A busy workspace.** No agent starts while another process, such as the agent of
  a killed service or your own shell, works in the task's workspace. After 30 s
  the task gives up its slot, `status` names the process, and the task tries again
  after a while. That doesn't count as an attempt.
- **A turn can run twice.** The journal says that a turn ended, not that it was
  sent. When an agent run, its task or the service dies during a turn, the prompt
  is sent again, in the same workspace. A turn whose end is in the journal is
  never sent again.
- **Damaged journals.** Lines that can't be read are moved to
  `<task>.jsonl.corrupt`. If that is more than a last line that was cut off, they
  may have said that work was done, so the task is held: look at the file, then
  delete it and retry the task, or cancel it.
- **Secrets.** Refer to a secret by name, as `${NAME}`. Values written out in the
  `env` or `headers` of an MCP server are masked in the journal and the log. Those
  in its `args` are not: if the agent repeats one, it can end up in there.
- **Not yet:** an agent doesn't get its worker's skills.
- **Workspaces are never deleted.** Each task has its own under
  `<FACTORY_DATA>/workspaces`, and it stays after the task is over, whatever the
  outcome. Remove those you no longer need by hand.

## License

Apache-2.0 -- Copyright 2026 James Casey
