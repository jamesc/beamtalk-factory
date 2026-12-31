# Several repositories in one Willow

One Willow can work for several repositories, each with its own `factory.yaml`, permissions and keys. You get one Home, one inbox, one
list of tasks and one token limit. Each such set is a **factory** and has a name. With one factory you need nothing of this page.

Why it is built like this, and what is still to come, is in [several-factories.md](several-factories.md).

## Read this first: only repositories that you trust alike

**Put only repositories into one Willow that you trust alike. Agents don't run in containers yet, so nothing separates the factories from
somebody who wants to break out.** Whoever can merge into one of the repositories can get every key and token of that Willow, also those of the
others: a definition starts programs, and so do the checks, and all of them run as your user. An agent can get them too, for example if a text that it reads
misleads it: it runs as your user as well, and can read the environment of the service.

What Willow does keep apart protects against mistakes, not against that:

- An agent gets the keys of its own factory only, and never a token for pushes or issues.
- The service pushes to a repository only for the factory that has it in its permissions, and a repository can be in those of one factory only.
- The keys and tokens of all factories are masked in what agents say, and searched for in what is pushed or written to issues.
- A push that changes the definition of any factory on the list always asks you.

A repository that you trust less gets a machine or a server of its own.

## Add a second repository

You have a Willow that works for `acme/crate`, and want it to work for `acme/shelf` too.

1. **Give `acme/shelf` a definition**: a folder with `factory.yaml`, such as `factory/` in that repository. Clone the repository to this machine, to a folder where no
   agent works, such as `/srv/shelf`. Willow reads the files there; `git pull` in it is how a new version gets in. Willow notices it without a restart.
2. **Write what it may do** into a [permissions file](../README.md#what-agents-may-do) of its own, such as `~/.config/willow/shelf.yaml`:

   ```yaml
   workers:
     coder: {level: commands, commands: [just test]}
   keys: {LINEAR_API_KEY: SHELF_LINEAR_READ}   # what the definition calls it: the variable it is in
   reads: []                                   # repositories to fetch, besides those below push
   push:
     acme/shelf:
       token: SHELF_TOKEN                      # may write to this repository only
       ask: true
   ```

   **Here `keys` and `reads` have to be complete.** Without `keys` the definition may have no key, and without `reads` it may fetch only the repositories below
   `push`. That goes for the file of `acme/crate` too: `willow check` shows both lines for it while it is still your only factory.
3. **Write the list**, `~/.config/willow/factories.yaml`:

   ```yaml
   factories:
     crate:
       definition: /srv/crate        # the clone
       path: factory                 # the folder with factory.yaml in it
       permissions: crate.yaml       # beside this file
     shelf:
       definition: /srv/shelf
       path: factory
       permissions: shelf.yaml
   olderTasks: crate                 # whose the tasks are that you have already
   ```

   Nobody else may be able to write to it: `chmod go-w ~/.config/willow/*`.
4. **Start the service with the list.** Set `FACTORY_LIST=~/.config/willow/factories.yaml`, take `FACTORY_ROOT` and `FACTORY_PERMISSIONS` away, set the variables of the new
   keys and tokens, and start the service again. `FACTORY_DATA` stays as it is. Open tasks continue.
5. **Look whether something is missing:** `willow factories` has a line for each factory, and `willow check --factory shelf` says what it still needs.
6. **Start a task** with `willow start --factory shelf "Sort the shelves by name"`, or choose the factory on the page.

If something in the list is wrong, the service doesn't start and says all that is wrong at once. A definition that can't be used stops only its own factory:
no new task starts there, and the others continue.

## The list

| Key | Meaning |
|---|---|
| the name | small letters, digits and hyphens. It is on the pages, in commands and in the full log. **A new name is a new factory**, unless `formerly` has the old one |
| `definition` | a folder on this machine that begins with `/` or `./`, where `.` is the folder of the list |
| `path` | the folder with `factory.yaml` in it, as seen from `definition`. For `/srv/my-factory/factory.yaml` write `definition: /srv` and `path: my-factory`. It can't be a link. Several factories can have the same `definition` with another `path` |
| `permissions` | a file, or a list of files. In a list each key at the left edge of a later file takes the place of the whole key of an earlier one |
| `formerly` | the name that this factory had before, so that its tasks and automations stay with it |
| `olderTasks` | beside `factories`: the factory to which the tasks and automations from before the list belong |

- The list and the permissions are read when the service starts. A change counts after a restart.
- **`olderTasks` is needed if there are tasks or automations from before the list.** The service doesn't start without it, and shows the line. **Leave it as it is
  then.** With another factory there, those tasks would get the permissions of another repository, so the service doesn't start with that either. If the factory gets a new
  name, write the new name there and the old one as its `formerly`.
- A factory that you take off the list keeps its tasks. They don't continue, and each says why. Once it is back on the list, they do.
- A label in Linear or on GitLab can start tasks of one factory only.
- Limits are for all factories together: `FACTORY_MAX_RUNS`, `FACTORY_MAX_CHECKS`, and the tokens of a day and a week. All agents of one program share its sign-in, unless
  `keys` gives a factory its own key for it.

## What is different then

| Where | |
|---|---|
| Home, Inbox, Tasks | The name of the factory on each line, and a choice at the top that shows one factory only |
| Start a task | asks for which factory |
| Setup | a line for each factory, and behind it the page of that one |
| `willow start`, `mission start`, `automation run`, `off` and `on` | need `--factory <name>`. Without it nothing starts, and the names are listed |
| `willow status`, `check`, `automation` and the like | are about all, or with `--factory` about one |
| `willow status 57` and other commands with the number of a task | as before: the numbers count through all factories. With `--factory` it has to be a task of that one |
| The JSON API | `?factory=<name>` at any address, and `factory` in each task, question, mission and automation |

A task can wait for one of another factory with `--after`. A mission belongs to one factory.

## Going back to one factory

1. Finish or cancel the tasks of the other factories.
2. Take `FACTORY_LIST` away, set `FACTORY_ROOT` and `FACTORY_PERMISSIONS` as before, and start the service again.

The tasks that were started with the list stay to look at. An open one doesn't continue, as it has no permissions then.

**A build from before the list doesn't start** while the full log of a task from the time of the list is in `FACTORY_DATA/journal`, or that of a mission in `FACTORY_DATA/missions`. It
says which file. Move those files to another folder first.

## On a server: not yet

`willow-server` knows one definition and one permissions file, also when it updates, backs up and restores. So don't set `FACTORY_LIST` in its `factory.env`. A second
repository gets a server of its own until `willow-server` knows the list.
