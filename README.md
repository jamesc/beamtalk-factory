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

```bash
just build
```

## Testing

```bash
just test
```

## Running

```bash
FACTORY_ROOT=/srv/my-factory beamtalk run .
```

starts the service in the background. Its log is `workspace.log` in the
workspace's directory under `~/.beamtalk/workspaces`; a service that could not
start at all says why in `startup.log` there.

| Variable | Meaning | Default |
|---|---|---|
| `FACTORY_ROOT` | the factory definition, the directory with `factory.yaml` | none: required |
| `FACTORY_DATA` | journal and workspaces | `.factory` |
| `FACTORY_MAX_RUNS` | agent runs at the same time | 4 |
| `FACTORY_MAX_ATTEMPTS` | attempts in a row without a completed turn before a task is held | 3 |
| `FACTORY_DEFAULT_HARNESS` | harness of a worker with a `model` and no `harness` | `claude-code` |

Until there is a command line, talk to it from `beamtalk repl`:

```beamtalk
id := FactoryService start: "Fix the login page"
FactoryService status
FactoryService cancel: id
```

- **Status** lists what is wrong with the settings or the definition, and every
  open task. A `#held` task waits for a person; its `reason` and `action` say
  why and what to do. `FactoryService retry: id` lets it go on.
- **One service per data directory**, on one machine. A second one refuses to
  start. The lock of a killed service doesn't get in the way.
- **A turn can run twice.** When an agent run or its task dies during a turn, a
  new attempt sends the prompt again in the same workspace. A turn whose end is
  in the journal is never sent again.
- **Not yet:** open tasks are not picked up again after the service itself
  restarts, and an agent doesn't get its worker's skills.
- **Workspaces are never deleted.** Each task has its own under
  `<FACTORY_DATA>/workspaces`, and it stays after the task is over, whatever the
  outcome. Remove those you no longer need by hand.

## License

Apache-2.0 -- Copyright 2026 James Casey
