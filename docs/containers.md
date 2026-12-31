# Containers: a task's workers in a box of their own

**Status:** accepted by the owner on 2026-12-27 (BT-7261). Steps 1 to 5 are built. Of step 6 there are placeholders for keys that are sent in a header. Nobody can use them yet. See the [steps](#steps).

## The owner's decisions

1. **nono runs *beside* a worker, in a small container of its own, not *around* it.** The epic had said "nono inside the
   container". I tried both. Beside it, nono still adds the keys and keeps the list of hosts. But no real key is in the
   worker's container, unless the operator marks one as [`visible`](#5-keys-and-hosts). Tests that use UDP work, and so
   does Codex's own sandbox. Around the worker, UDP is refused (I saw it) and Codex's sandbox fails (seen in BT-7244). *Left out for now:* a second nono around the agent, for files
   only. It would be one more wall within the container, and can be added later without changing the rest.
2. **Each program that is started gets a new container**, not each task, as the epic had said. A new one, with nono beside
   it, costs about 1.1 s. For that, nothing is ever left running, an exit check can't meet what the agent left in memory, and
   each start gets just its own keys and hosts. Files stay, as they do today.
3. **Claude signs in with the subscription's token at first.** `claude setup-token` makes it on a machine with a browser, and it
   lasts a year. An API key, paid by use, can follow if the limits are reached or to be sure of the terms:
   Anthropic's documentation names the token for "CI pipelines and scripts", but also says that the limits of a
   subscription assume "ordinary, individual usage". For the factory it is the same setting.

## Summary

- **Each agent, exit check and setup command runs in a rootless Podman container** with
  only this task's files. Rootless means that no part of it has more rights than the service's user.
- **A worker has no way to any network, except to nono.** nono lets it reach the hosts on a list, and adds the real key
  to each request to the host that the key is for. The worker has only a placeholder. The one exception is a key that the operator marks as `visible`.
- **The operator's permissions file turns it on**, for all workers or none. A definition can only ask
  for less.
- **Every task has the same tools**, from an image that `scripts/setup-cloud.sh` builds. A task keeps its image to the end.
- **The service treats a workspace as hostile:** it runs nothing in there itself.
- **A Mac keeps the present way.** So does a server without the setting.

**The largest gap:** all containers share the server's kernel. A hole in Linux is a way out. Against
that only a virtual machine per task helps, which could later stand behind the same interface.

## How sure this is

**Tried** means that I ran it, with made-up keys and a stand-in for the model. **Read** means that I only know it from
documentation. There were two places:

- **This cloud container** (kernel 6.18, 4 cores). Rootless Podman runs in it, but not as it comes: `crun` refuses its mix of old
  and new cgroups, so I used `runc`. No limits could be set here.
- **A plain Ubuntu 24.04 server in an emulated machine**, with Podman 4.9.3 from Ubuntu, `crun`, cgroup v2 and AppArmor
  on. Everything ran there without a special setting. It is too slow for timing.

| What | Result |
|---|---|
| Rootless Podman, all rights dropped, read-only system | Tried in both: works |
| nono 0.84.0 **around** a program in a container, files only and strict | Tried in both: works, but strict refuses UDP |
| nono 0.84.0 **beside** it, as a proxy | Tried in both: works. The stand-in got the real key, the worker had the placeholder |
| Claude Code 2.1.358 through that proxy, with an API key and with a subscription token | Tried here: works, also with several turns over standard input |
| Resuming a Claude session in a new container | Tried here: works, also after `kill` in the middle of a turn. Without the old home directory: "No conversation found" |
| Codex 0.180.0's own sandbox | Tried here: works in the worker's container. Its helper `bwrap` also worked on the emulated server |
| Limits for memory, processes and CPU | Tried on the emulated server: work |
| The same with Podman 5.4 on Debian 13, by hand and as a service of systemd | Tried before step 5: works, see below |
| `just ci-changed` of Beamtalk as an exit check, through nono, with only the package hosts | Tried after step 5: works, [times](#9-what-it-costs) |
| ARM, a real Claude or Codex account, a whole task of the factory | **Not tried** |

**What Podman 5 showed** (5.4.2 with `crun`, `netavark` and `pasta`, on Debian 13 here and in an emulated machine). Every attempt of
[section 10](#10-how-safe-it-is) was refused there too. These have to be built around:

- If systemd ends the whole service, the first `podman rm --force` ends the container's programs but fails, and only the second removes
  it. So `stop:` asks until Podman lists nothing.
- If the user may set no limits, Podman without root starts the container without them and goes on. So the shell in the container
  looks first whether the kernel limits it, and starts nothing if not.
- What is in `/tmp` counts as memory, and a full memory kills the whole container. So `/tmp` gets half of the limit, and a program gets
  the ordinary error "no space left".
- nono needs a home directory in which it can write. Without one it silently doesn't look into connections, so `POST` isn't refused.
  The service has to see nono's certificate before it starts the worker.
- nono looks into connections to port 443 only. On any other port it gives a host on the list an open line, and has no setting against
  that. See [section 5](#5-keys-and-hosts) for the rules that close it.
- Without a password nono listens on its own loopback address only, and has no setting against that. But rebar3 3.27, which builds
  Erlang programs, never sends one when it asks Hex. It gets the answer 407. It also trusts only the certificates that are packed
  into it, and no variable changes that, only `ssl_cacerts_path` in its own settings (tried). See
  [below](#a-way-in-without-a-password).
- rebar3 also takes no notice of `NO_PROXY`. With `HTTP_PROXY` set, five tests of Beamtalk couldn't reach their own server on
  `http://127.0.0.1` any more. nono lets port 443 through and nothing else, so a worker gets `HTTPS_PROXY` only.
- nono asks `update.nono.sh` for a newer version when it starts. `NONO_NO_UPDATE_CHECK=1` stops that.
- The service's user needs `loginctl enable-linger`, and the service `XDG_RUNTIME_DIR`. Podman doesn't start without them.

## 1. What runs where

```text
the server
├── the service (user "factory")      history, permissions, push token, keys, its own clones
└── for each start, two containers
    ├── worker    workspace + home directory; no key; no network but the line to ↓
    └── nono      the keys of this start; its list of hosts ──► the internet
```

| Program | In a container? | Workspace | Keys |
|---|---|---|---|
| Agent, and its MCP servers that are programs | yes | writable; for the level `read` a copy that is thrown away | its worker's, as placeholders |
| Exit check | yes | writable | those of its worker, but never the model's |
| Setup command | yes | writable | as today, as placeholders |
| First `git clone` | no, the service | it makes it | the login for the clone |
| Diff, push, pull requests | no, the service | reads it, see [3](#3-files) | the push token |

**Willow's own tools** ([what agents can look up](../README.md#what-agents-can-look-up)) need no network and no key. The agent and the service pass each other files in `workspaces/.desk/<workspace>`.
The agent's container gets two directories of it: `in` writable, and `out` read-only, both at the path that they have outside. `taken`, next to them, isn't mounted. The image needs `/bin/sh`, `cat`, `date`, `mv` and `sleep`.
This isn't built, as agents don't run in containers yet.

**What a placeholder is good for:** a program that wants a key finds one, and nothing of worth can leak. It is no lock. Whatever runs in
the container can use the key's rights at that host as long as the container runs, with or without the placeholder. It can't take the
key away. See [section 5](#5-keys-and-hosts).

**The two containers share a network that leads nowhere else.** The worker's Podman network is made with `--internal` and
`--disable-dns`. Without the second one the worker could still look up any name on the internet, and so
send data out in the names. I saw that happen; with both, it was refused.

**nono has a second network**, `factory-outside`, by which it reaches the internet. The kernel lets it reach only port 443 there and
the name server, and no private address. A third container sets these rules, in about 0.1 s, as soon as nono runs and long before the worker starts. It is the only
one with a right (`NET_ADMIN`, for the network that it shares with nono), and it runs nothing but `nft` from nono's image.

### A way in without a password

nono listens on its own loopback address and asks for no password. The same rules bring it what comes to its port in the worker's
network, but only from the address that the service gave this one worker. So **the wall is the network and the kernel's rules, and no
longer a password as well.** Each worker has a network and a nono of its own. From these I tried to reach a worker's nono with
Podman 5, and none could: another container of the same task, the nono of that one, Podman's own network, and the server itself. No port is
published.

For this, nono's loopback has to take packets from outside (`route_localnet`). So I also sent some straight to `127.0.0.1`, with all
rights in the worker's network, which a worker doesn't have: refused. Without the rules the same came through, so the test would show a hole.
A worker can't change its address, nor send from another one. Only it and its nono are in its network, which goes with them.

The reason is rebar3, but any program that doesn't send the password of a proxy would have failed. A worker also can't lose or
print a password that it doesn't have. Nothing of ours passes on the bytes, so nono's own rules hold for all that comes this way.
If nono ends, nobody answers there, no other way opens, and a check that fails says so.

For its certificates rebar3 gets a file of one line at `~/.config/rebar3/rebar.config`. Before each start of a program the shell in the container
writes it there, as the worker. It replaces a global configuration for rebar3 that the task itself put there. One in the image is never read, as the
home directory is the task's. A worker can change the file, and then only its own rebar3 fails. *Earlier* the file was mounted there. For that Podman
made the directories above it, as a user whose files the service can't delete, so the task's files couldn't be deleted either.

*Not done:* letting connections to Hex pass without looking into them. Then packages
could be written too.

What would have to change in rebar3: when it asks a repository of Hex, send `Proxy-Authorization` with what the address of the proxy
says, and take the file of certificates from a variable too, as Hex does with `HEX_CACERTS_PATH`.

**The clean stop** is `podman rm --force` by name. It ends everything, also what an agent started with `setsid`,
which today can outlive its run. Two things follow from what I saw:

- Killing the `podman` command doesn't end the container. So a stop always goes by name.
- Containers outlive a crash of the service. So each has a label with the data directory and the task, and the service
  removes its own when it starts, before any task goes on. This replaces the search for processes
  in a workspace, which wouldn't recognise them.

**Each container needs an init process** (`podman run --init`, which needs the package `catatonit`). Without one, the agent
itself is the first process, and nobody clears away what its programs leave behind: they are dead, but still look alive.
Four of Beamtalk's tests failed for that reason with Node as the first process. With `--init` all four passed (tried).

*Alternatives:*

- *nono around the agent*, as the epic had it. The best argument for it: it was tried at length in BT-7244, and it also
  limits files within the container. But the key is then in the agent's container, and whether the agent can see it depends on
  each line of a profile. It took the trial several rounds to get one right, and the variable with the key was at first
  passed on to the agent. I saw the same again here. UDP is refused, so 4 of Beamtalk's test modules fail for the coder. Codex needs
  its sandbox off.
- *One container per task.* The best argument: a start in a running container took 0.17 s instead of 1.1 s, and what
  a setup command installs in the system would stay. But one limit for memory would count for all, a leftover
  program could disturb the next check, and a network and keys can't differ from start to start.
- *Docker.* It is better known. But its usual service runs as root, and who may use it is as good as root.
- *A virtual machine per task* (Kata, Firecracker). This is the strongest wall. It needs a server that allows
  them, more memory and more care. It is the next step if tasks from strangers are ever to run.
- *nono alone, without containers.* This is the trial's result, and the least to install. But it gives neither the same tools nor
  limits on memory, and all tasks see each other's processes.

## 2. The interface

Small, so that Kubernetes could stand behind it, though that isn't planned:

| Message | What it does |
|---|---|
| `start:` | Starts one program and answers a handle with its exit code. It is given: the program and its arguments, the directory, the environment, the names of the keys, and a label |
| `stop:` | Ends all with this label, and answers once nothing is left |
| `leftovers` | The labels of all that still runs |
| `ended:` | Why it ended: exit code, memory, processes, time or a stop |
| `runsHere` | Whether they are programs of this machine, so that one can look for them before |
| `missing` | What this machine lacks, for `willow check` |
| `wordsForAgentIn:environment:` | The words to put before an agent's command, see below |

Two classes have it: one that starts programs as today (`LocalPrograms`), and one for Podman (`ContainerPrograms`). What is the same for all
containers of a task isn't given to `start:` but to the second class when it is made: the files, the image and the limits
(`ContainerBox`). So a start can't ask for a mount.

**What stays in `LocalRunner`:** the names of workspaces, the clone, the order of the setup commands, deadlines, the log and
the masking. Only the place where it opens a `Subprocess`, and how it kills one, move behind the interface.

**Agents** are started by the package `beamtalk-agents`, which opens the program itself. It gets one new option, words to put before the
command. With these it starts `podman run ... claude ...`, and talks to it as before.

**No key or variable is on a command line.** Podman gets the variables in a file that only the service's user can read. `--env NAME`,
without a value, would take it from Podman's own environment. But there a name such as `CONTAINER_HOST` means something to
Podman, and the names come from a definition.

*Alternative:* the whole service in a container, with today's code. That is little work and protects the server. But then the
agents are in there with the service's keys, and with each other.

## 3. Files

- **Same path inside as outside.** Only this task's workspace and home directory are there. So paths in the journal, for
  MCP settings and in Claude's sessions stay right.
- **Owner:** all files belong to the service's user, seen from both sides (`--userns=keep-id`, tried). Without that setting
  a worker could make files that the service can't delete; I did. The worker isn't root in its container either.
- **One home directory for the setup commands and checks of a task**, beside its workspace. What a setup command puts there
  has to be found by the checks of every worker, and it runs only once for a task.
- **A home directory for each agent of a task** (step 7). Sessions are in there, so resuming needs it. It is
  deleted with the workspace. The operator's own `~/.claude` and `~/.codex` are no longer used, nor
  their settings.
- **The file with a worker's MCP settings** is the only other thing that is mounted, to be read only. It has placeholders in it.
- **The system is read-only.** Writable are the workspace, the home directory and `/tmp`, which is gone afterwards.
  One of Beamtalk's tests fails for that reason: `write_new_and_set_mode_permission_denied_test` in `beamtalk_file_tests` changes the
  mode of `/etc/hosts` and expects "permission denied", but Linux answers that the system is read-only. The test is being
  changed in the Beamtalk repository to accept both. *Alternative:* a writable system, which is thrown away as well. With it
  the test passes. A worker isn't root and so can't change the system's files either way. But read-only also holds for a file whose
  rights are wrong in the image.
- **For the level `read`** the worker sees the workspace under a layer that is thrown away (tried). So `just test` can write
  its files, and yet nothing changes.

**What the service may trust in a workspace: nothing.** Today an agent has the same rights as the service, so a trick there gains
it little. With containers, such a trick would be the way out. Hence these rules:

1. The service runs no program in a workspace once a worker was in it. No `git` with the clone's own
   settings, as those can name programs. `WorkspaceDiff` and `PushClone` already work like that.
2. It follows no link in there, and reads only ordinary files, up to a size.
3. It writes there (skills, for example) only while no container that can write there runs, and never through a link.

**How rule 3 holds without a gap:** by the lock that a run already takes on its workspace, the `WorkspaceLease`. Whoever
wants to write in a workspace or start a container that can takes it first, exit checks and setup commands too. The holder first
stops all leftovers of the task, then writes, then starts the container. It gives the lock back only when `stop:` has
answered that nothing is left. A crash frees the lock while the container goes on, hence the leftovers at the beginning.
All this needs one service for each data directory, as today: a second one refuses to start.

The step that builds the runner goes through every place that touches a workspace, with a test for each.

**Caches.** Downloads that every task needs (crates, npm, Hex) are put into the image when it is built. A task can write to
them, but into a layer of its own, which is deleted with it (tried). So no task can change what another builds. The price: what isn't
in the image is loaded again for each task.

[Beamtalk's published image](#a-published-image-instead) has them in two places, and neither is used by itself:
`cp -r /opt/cache/. ~` puts the downloads into the home directory, and `cp -r /opt/clone/. .` in a fresh clone the dependencies that
Mix gets with git, of which it keeps no cache. Without a network a fresh clone needs both. So whatever fills a workspace has to copy
them before the first command of the task. The second is in the images since 2026-12-28 (BT-7329).

*Alternative:* one shared cache that all may write. It is the fastest, and the trial could write to it from
inside nono. That is one task planting code for the next.

## 4. The image

- **What is in it:** Ubuntu, what `scripts/setup-cloud.sh` installs, the caches, and Claude Code and Codex at pinned
  versions that don't update themselves. nono is in a second, tiny image, also pinned with its checksum.
- **Who builds it:** `willow image build`, on the server, as the service's user. It takes the script from the repository's default
  branch, so from code that was reviewed, never from a task's branch. No key is there during the build.
- **When again:** if the script, `.tool-versions`, `rust-toolchain.toml` or a pinned version changed. `willow check` says so. A
  timer can do it at night (BT-7264).
- **Until step 7** the setting `containers` is refused, so `image build` gets the name and the repository from the command line:
  `willow image build beamtalk --from jamesc/beamtalk`. The image keeps both as labels, along with what it was made from. So later
  `willow image build` is enough, and the service can compare the labels without building anything.
- **A task keeps the image it began with.** Its ID is in the journal. An old image is deleted once no open task has it.
- **`dockerImage` in a definition** is ignored today, and examples say `none`. From now on, `none` means the
  operator's image. Any other value has to be a name that the operator listed under `images`, or the definition is refused. It
  is never loaded from the internet because a definition says so.
- **Setup commands** can't install into the system any more: they aren't root, and the system is read-only. What they put
  into the workspace or home directory stays. The rest belongs in the image.
- **ARM:** the image is built on the server, so it fits that server. nono has a release for ARM. But there is
  no release of Beamtalk for Linux on ARM yet, so its image can't be built there. A definition with another `arch` than the server's is refused.

**Tried:** building it without root from the present script of Beamtalk (commit `b88c880`). It works, and gives an
image of 4.4 GB. One thing was special to this container: the script couldn't fetch Node through its proxy, so I added Node by hand.
`willow image build` was then tried in full in the same way, with Node installed by the script's own step: 9 minutes, and 4.7 GB of
files. With the copy for the other owner the image takes 9.4 GB. Three more traps: newer versions of npm run the script by which
Claude Code installs itself only with `--allow-scripts`, cargo's sources have to be deleted, and Podman puts the proxy's variables
into containers unless it gets `--http-proxy=false`.

A pitfall for the step that builds the image: `mise` chose the version of Erlang by a setting in root's home directory, which a worker doesn't
have. So `erl` worked in the clone but not outside it, and Beamtalk's standard library didn't build. The version has to be set for the whole
system (`/etc/mise/config.toml`), and the image sets `LANG=C.UTF-8`, which Ubuntu brings
ready-made. The build of the image ends with a trial: each tool is started as a worker, in an empty
directory.

### A published image instead

The owner decided on 2026-12-27 that there will also be a finished image with Beamtalk's tools, `ghcr.io/jamesc/beamtalk-dev` (BT-7273). It is
the same for everyone and tried before it is published. Building from `setup-cloud.sh` stays, for repositories without one.

- **The operator pins it by its digest**, as `from: ghcr.io/jamesc/beamtalk-dev@sha256:…` under [`images`](#6-settings). A tag alone is
  refused: whoever can publish could put another image behind it at any time, and it would run without your doing. With the digest, a
  stolen login of the registry changes nothing on your server.
- **Claude Code and Codex aren't in it**, as Claude Code isn't open source. `willow image build` puts them on top on the server, at the pinned versions, in a small
  layer. For that the image needs `npm`. The trial at the end is the same.
- **A newer one is your step.** `willow check` asks the registry, without an account, whether `latest` has another digest than yours. It then shows the
  command that takes it over, with the new digest. The service never does it by itself. New tasks wait until the image on the server is
  the one that the permissions file names; those that have begun keep theirs.
- **A definition only picks a name** from your list, with `dockerImage`, as above.

**The state:** the settings can say it, and `willow image build <name> --from <image>@sha256:…` makes the layer. `willow check` says
when there is a newer one. The first image has been there since 2026-12-27. The command made a worker's image from it in 55 s, with a download of
774 MB, and all tools started. It has 2.7 GB instead of 4.7. That was with `fuse-overlayfs`, so without the copy below.

**It is only there for a time.** A digest is deleted after 92 days, except the newest one. An image that you have built goes on
working, but it can't be built again from an old digest. So take a newer one at least every three months.

**The copy for the other owner can't be saved this way.** The worker has another number as its user than the service has inside of Podman, so Podman stores
all files of an image again with other owners. I put a layer of 20 MB on the image of Beamtalk, and it copied everything again, 4.7 GB. While
a new image is built, the old one and the new one are there, each twice. The only way I found around that is `fuse-overlayfs`, which changes the owners while it reads. There the first
start copied nothing. But reading the toolchain of Rust took 10.5 s instead of 3.3, also with all in memory, and `erl` took about
0.05 s longer to start. A build starts thousands of programs, so the disk is the lower price.

## 5. Keys and hosts

**A key** is a secret of a worker. Its value is where the service keeps its keys today. nono gets it in a file that only its own
container has, and which is deleted as soon as nono listens. The worker gets a placeholder, a new one for each start, which is worthless
anywhere else. It looks like `factory-placeholder-LINEAR_KEY-<32 digits>`. Where the service masks secrets, it shows
"(placeholder for LINEAR_KEY)" instead, so nobody takes it for a key. If an agent commits one, the question before the push says in which
file or that it is in a message. It is no reason to refuse the push. Files of 1 MB and more aren't searched for one.

**nono doesn't look for the placeholder.** I had written that it puts the key in the place of one. Only `nono run` does, which starts the
program itself. `nono proxy`, which we use, sets one
header on *each* request to the key's host, whatever the program sent, and on no other request (tried).
From that follows:

- **The operator says which header**, with `send` beside `host`. Without it, that is `Authorization: Bearer {key}`. `send` has the header's name and a
  value with one `{key}`, such as `"x-api-key: {key}"` or `"Authorization: Basic user:{key}"`, which the service encodes. What the
  program itself sent in that header is dropped (tried). Headers that say more than who is asking are refused, such as `Host`, `Cookie` and `Content-Length`.
- **A key in a URL or in the body doesn't work**, nor in another header than that. It arrives as the placeholder, and the host refuses it.
  A setup command that has such a key in a URL is refused before the task starts. Other forms can't be seen beforehand.
- **One key for each host and start.** With two, nono refuses all. So a program that would get two is refused before it starts. Setup
  commands get the secrets of all workers in the workspace, so this counts for all of those together. `willow check` refuses such a
  definition too. The way out is one name for both, or two workers whose runners have no setup commands.
- **The key's host can be reached**, also if it isn't under `hosts`, with all methods but `TRACE`, whose answer repeats the request. A host
  of packages stays for reading.
- **A secret that isn't under `keys` holds the task**, with a sentence that says what to write there. So does one that a variable
  under another name has the value of.
- **After a crash** between the writing of that file and nono's start it is left, for the service's user only, until the service
  starts again. It deletes them first of all, also if Podman doesn't answer.

**Who may reach what.** Below, "packages" are `index.crates.io`, `static.crates.io`, `registry.npmjs.org`, `repo.hex.pm` and
`builds.hex.pm`, only for reading (`GET`). nono looks into the connection for that. I saw it let `GET` through and refuse
`POST` and `PUT`.

| Program | Hosts |
|---|---|
| Agent with Claude Code | `api.anthropic.com`, packages, the hosts of its MCP servers |
| Agent with Codex | `api.openai.com`, packages, the hosts of its MCP servers |
| Exit check, setup command | packages |
| Any of them | what the operator adds for the worker |

- **Only port 443.** The addresses of some hosts belong to a provider that has other customers' sites on them. `registry.npmjs.org`,
  for example, is at Cloudflare, which also takes connections on ports such as 8443. On port 443 nono sees which site is asked for. On another
  it would only pass on what the worker sends, perhaps to a site of the worker's choice. So the kernel closes all
  others (tried). This also shuts out plain `http`, and a host whose name leads to a private address, such as a mirror in the
  company's own network. So a registry on another port, such as `git.example.com:8443`, can't be used, also if you list its host. For that
  nono would have to look into connections to other ports too.
- **Names only.** The operator lists hosts by name. An address, a port or a pattern such as `*.example.com` is refused.
- **GitHub isn't on the list.** The service clones and pushes. A dependency from GitHub needs an entry by the operator.
- **MCP servers with a `url`:** their key gets a placeholder in the same way, but only if the operator listed the host.
  The way is the same as for the model, but not tried with an MCP server.
- **MCP servers that are programs** run in the worker's container. If one needs its key in a form that nono can't put into a
  request, the operator has to write `visible: true` for it under `keys`, in place of the host. The agent can then read that key.
- **UDP and local ports** work, since the container has a network of its own (tried). They lead nowhere. So neither exit checks
  nor the coder's own tests need an open network, as the trial had feared.
- **Codex** keeps its own sandbox, within the container. It signs in with an API key at first. Its sign-in with a ChatGPT account
  is a file that Codex renews itself, so the agent could read it. That comes later, if it is wanted.

**Claude's sign-in without a browser.** You run `claude setup-token` once on your own computer and give the result to the service
on the server like any key. Claude Code sends the placeholder, and nono sends the token instead (tried with a made-up
token; the lifetime of a year is read). There is no login file on the server, and nothing to renew before that year is over.

One thing to build around: with a key that is refused, Claude Code tried 7 times within about 40 seconds, with ever longer
pauses, and was still at it when I stopped it. So the service tries a key itself before it starts an agent, and holds the task if it is refused.

*Alternatives:*

- *`claude /login` on the server*, where you copy an address into a browser elsewhere. It is what people do by hand. But the login is
  then a file that the agent can read.
- *A better-known proxy* such as Squid or mitmproxy. Both are older and better tested than nono, whose makers call its guarantees
  "not yet stable". But Squid only knows hosts, and placeholders for keys would be our own code in mitmproxy. If nono
  disappoints, only this one container changes.
- *Waiting until `nono proxy` replaces placeholders itself.* I found no plan for that. The nearest is an
  [issue about `nono run`](https://github.com/nolabs-ai/nono/issues/2224), read only as a summary.

## 6. Settings

In the operator's permissions file, which a definition can neither change nor see:

```yaml
containers:
  image: beamtalk
  images:
    beamtalk:
      setup: jamesc/beamtalk          # its scripts/setup-cloud.sh
    tools:                            # or a published one, always with its digest
      from: ghcr.io/acme/tools@sha256:<64 digits>
  limits: {memory: 10g, processes: 4000, disk: 40g}
  keys:                               # where each may be sent
    CLAUDE_CODE_OAUTH_TOKEN: {host: api.anthropic.com}
    LINEAR_KEY: {host: mcp.linear.app}
    API_KEY: {host: api.example.com, send: "x-api-key: {key}"}
    TOOL_KEY: {visible: true}         # no host: the agent can read this one
workers:
  coder:
    level: commands
    commands: [just ci-changed]
    hosts: [docs.rs]
```

- **With `containers`, every worker runs in one.** There is no exception per worker, as one open door is
  enough. Without it, all is as today.
- **Who gets a key** is still said in one place only, the `secrets` of a worker in the definition, also for the key that its agent signs
  in with. `keys` doesn't give a key to anybody. It says to which host nono may send it. If a worker has a secret that
  isn't listed under `keys`, its tasks are held, and the reason names the secret.
- **List a host for a key only if you trust it with the key** and it has no page that shows the headers of a request. nono passes on
  its answers as they are.
- **It never falls back.** If Podman, `catatonit`, nono or the image is missing or has another version, no task starts.
- **A definition can only ask for less:** `vcpus` and `memoryGb` of its runner count if they are lower than the limits.
  If they are higher, the definition is refused, with both numbers. The limit for `vcpus` is what the server has.
- **`image` and `images` are needed, the rest isn't.** Sizes are written like `10g` or `900m`. `hosts` counts only with `containers`.
- **The levels stay as they are.** They still keep an agent from doing what nobody asked for. But the wall is now
  the container, so `all` no longer means all of the server.

## 7. What you see

**Setting it up:**

```text
$ willow image build
beamtalk   from jamesc/beamtalk at b88c880, 8 minutes
$ willow check
containers   podman 5.4, rootless                             ok
             catatonit 0.1.7                                  ok
             nono 0.84.0                                      ok
             image beamtalk, 2 days old                       ok
             limits for memory and processes                  ok
sign-in      claude  worker 'coder'                           accepted
```

**A task at a limit** is held, as it is unlikely that trying again helps:

```text
held  stage build  attempt 1
  reason: the exit check `just ci-changed` in beamtalk needed more memory than the limit of 10 GB
  to do: raise 'memory' under 'containers' in your permissions file and restart the service, or tell the task to use less. Then retry it
```

If only a part of it ran out, such as one test, it is an ordinary failed check, and the agent is told of the limit. If an agent's own
command did, the agent sees that and goes on.

**A host that isn't on the list** doesn't hold a task. The agent sees the refusal, and the task's page lists it:

```text
refused hosts   files.pythonhosted.org  3 times, worker 'coder'
                to allow it: 'hosts' of worker 'coder' in your permissions file
```

**An error at the start:**

```text
factory: the permissions file wants containers, but podman can't set limits for this user: the memory controller is missing.
No task starts. See "A server" in the README.
```

## 8. Limits

| Limit | Default | At the limit |
|---|---|---|
| Memory | the server's, less 2 GB, divided by `FACTORY_MAX_RUNS` | the largest program is killed |
| Processes | 4000 | no new one starts |
| CPU | none; all share evenly | it is slower |
| Time | as today | as today |
| Disk | 40 GB for each task | see below |

- **What Beamtalk needs:** `just ci-changed` on a fresh clone used at most 5.1 GB, while Rust compiled; the tests stayed below
  1.4 GB. It had at most 56 processes with 335 threads, and the kernel counts threads for this limit. The files of the
  task grew to 13 GB, and to 20 GB with a change in Rust. (Measured every 5 seconds on 4 cores, so a short peak may be higher. An agent in the same container comes on top.)
- **So the default for memory is too small on a small server.** With 16 GB and `FACTORY_MAX_RUNS` at its default of 4, each
  gets 3.5 GB, less than compiling Beamtalk used here. Plan for 7 GB a run: 2 runs on 16 GB, 4 on 32 GB. `willow check` shows
  the limit that comes out.
- **How the service knows that memory ran out:** not from Podman, whose `OOMKilled` was `false` although the limit had
  killed the program. A small shell around the command reads the kernel's own count at the end (tried).
- **Disk is no hard limit.** Rootless Podman can't set one for a mounted directory. The service measures a task's files every 20 seconds and
  stops it above the limit. A fast writer can pass it before that, and a file that is deleted but still open isn't seen. So put `FACTORY_DATA` on a partition of its own, and
  then a full disk can't stop the server.

## 9. What it costs

| What | Time |
|---|---|
| Starting a program in a new container, with its network and nono beside it | 1.1 s (5 tries, 1.1 to 1.6 s) |
| The same without nono | 0.35 s (median of 12) |
| In a container that already runs | 0.17 s |
| First start of a new image | 22 s, and the image then takes 7.9 GB instead of 4.4 |
| Building the image | 8 minutes, much of it for tools that had to be compiled here |
| `just ci-changed` of Beamtalk, fresh clone, 4 cores | 90 minutes, without a container 80, see below |

**`just ci-changed` with and without a container.** Both had the same clone (Beamtalk `d0411ea`), a small change in Rust and one in the
runtime, the tools from the same image, empty caches, and nothing heavy beside them:

| | In a container | Without |
|---|---|---|
| Up to the end of the slow tests | 56 min 42 s | 51 min 57 s |
| All of it | about 90 min | 79 min 48 s |
| The 16,152 tests in Rust | 15 min 31 s | 13 min 50 s |
| Memory of all processes, measured once a minute | 5.1 GB | 3.3 GB |
| Files of the task and its home directory | 19.7 GB | 19.9 GB |

- **So it takes about a tenth longer.** Each ran once, so the last digits mean little. The difference in memory may only be the moment of measuring,
  while Rust compiled.
- **One test failed in the container:** it fetched a package from github.com, which isn't on the list. Beamtalk has mended that since
  (jamesc/beamtalk#7396). `just` stops at a failure, so the steps after it ran one by one, most of them in the run before. They all passed,
  and "about 90" is the sum.
- **The hosts on the list were enough** from empty caches: `repo.hex.pm`, crates.io and `registry.npmjs.org`. `npm audit` is refused, as it
  sends something, and nothing fails for it. `mise` would ask GitHub for versions, so the image tells it to stay offline.

An agent's run lasts minutes, so its start doesn't matter. The first start is longer since Podman changes the owner of
all files in the image once, so `willow image build` does that at its end.

## 10. How safe it is

**What I tried to do from a worker's container, with nono beside it.** On this machine, unless it says otherwise.

| Attempt | Result |
|---|---|
| Read another task's files or the service's | they aren't there |
| Write to the system or to its programs | refused |
| See the server's processes | they aren't there |
| Read the real key: variables, files, processes, nono's log, its settings and what Podman says of both containers | it isn't there |
| Get the key sent to another host: by a redirect, another `Host`, another name in the encryption, a full address in the request | that host gets the placeholder or nothing |
| Get the key sent without encryption | it isn't added, and the kernel refuses the port |
| Get another worker's key added, for a host that the operator listed for that one | refused, its nono doesn't have it |
| Have it repeated with `TRACE` | refused |
| Ask the key's host for a page that repeats the request | **it works: the worker then has the key** |
| Reach a port of the server, on `127.0.0.1` or its own address | refused, also on the emulated server |
| Reach a host that isn't on the list, directly or through nono | refused, also on the emulated server |
| Reach another port of a host on the list, as nono itself | refused, on the emulated server with Podman 5 |
| Look up a name on the internet | refused, once DNS was off; also on the emulated server |
| Leave a process behind | it ends with the container |

Without its own network, a worker in an ordinary rootless container could reach a service that listens on all addresses
of the server. So the network matters, and the container alone isn't enough.

**These become a test in the repository** that needs Podman. CI runs it with the pinned versions, and `willow check --escape` runs it on
the server. Each attempt first has to succeed where it is allowed, so that a broken test can't look like a safe one.

**What it doesn't stop:**

- **A hole in the kernel, Podman or nono.** nono had no audit that I know of. If it fails, the key and the network are open, but
  not the server's files.
- **A host that repeats what it is sent.** nono doesn't look into answers. If a page of the key's host shows the headers of the
  request, the worker reads the key there. APIs hardly do that, but the operator should list no host that does.
- **Use of the key.** An agent can't read it, but it can ask the model anything while it runs, at your cost. It doesn't even need the placeholder,
  as nono adds the key to all that goes to its host.
- **Data going out through a host on the list.** Even a `GET` can carry something in its address. The model's provider sees
  what the agent sends it. A shorter list helps, no list closes it.
- **Bad code in the pull request.** After the push it runs in the repository's CI. You review it, as today.
- **The definition's author.** Setup commands and MCP servers are now in a container too, but what a
  worker is told to do is still theirs. The operator's key for an MCP server goes to the host that the operator listed.
- **The service's user.** Whoever is that user is in charge of all containers and keys. No worker is, and Podman's own socket is never
  given to one.

## Left out

- **Kubernetes, several servers, a registry.**
- **macOS.** Podman there runs in a virtual machine, so it may work, but nobody tried.
- **Windows and `computerUse`** of a runner.
- **Containers inside containers**, for a repository whose tests need Docker.
- **Approving a host while a task runs.** nono can ask, but it would be one more question that waits.

## Steps

S is a small pull request, M a normal one, L several. The issues are those of the epic BT-7259.

| | Step | Issue | Size | Needs |
|---|---|---|---|---|
| 1 | The interface, with today's way behind it | BT-7262 | M | none |
| 2 | The words before the command, in `beamtalk-agents` | BT-7262 | S | none |
| 3 | The service trusts nothing in a workspace | BT-7262 | M | none |
| 4 | `willow image build` | BT-7262 | M | none |
| 5 | Exit checks and setup commands in a container, with nono beside it and the list of hosts | BT-7262, BT-7263 | L | 1, 3, 4 |
| 6 | Placeholders for keys | BT-7263 | M | 5 |
| 7 | Agents in a container; resuming; limits | BT-7262 | L | 2, 6 |
| 8 | The escape test and `willow check` | BT-7263 | M | 7 |
| 9 | The server: systemd, updates, cleaning up | BT-7264 | L | 7 |

- **Steps 1 to 3 change nothing that a user sees**, and are useful without the rest.
- **Until step 7 is done, `containers` in the permissions file is refused.** So nobody relies on half a wall.
- **nono comes before the agents**, which can't work without the model. This differs from the epic's order.
- **To try first on the real server**, before step 7: a real token through nono with one short question. Podman 5 and the limits for a
  service that systemd starts were tried in an emulated machine, see [above](#how-sure-this-is).

### Step 7, how a run looks then

Not built yet. This is the plan, which follows from the sections above.

1. **Start:** the service checks the image and the limits, makes a network and nono for this one start, and then runs `podman run … claude …`,
   by way of the [words before the command](#2-the-interface). That is about 1.1 s more for each start.
2. **Claude's sign-in:** you run `claude setup-token` once and give the service the token as a key. The agent only has a placeholder, and nono
   adds the token on the way to `api.anthropic.com`. There is no login file on the server.
3. **Codex's sign-in:** an API key in the same way, for `api.openai.com`. A login with ChatGPT doesn't work in a container at first, as the agent could
   read its file.
4. **A refused key:** the service tries the key itself first and holds the task if it is refused, as Claude Code can go on trying for 40 s and more.
5. **Resuming:** each agent of a task has a home directory that stays until the task's files are deleted. The session is in there, so a new container
   with the same paths goes on with it. Tried by hand with Claude Code, also after a `kill` in the middle of a turn; not yet with Codex.
6. **What the coder may write:** its workspace, its home directory and `/tmp`. It sees no other task, no file of the service, and not your
   `~/.claude` or `~/.codex`.
7. **What it may reach:** the model, the hosts of packages for reading, those of its MCP servers, and what you list. Not GitHub, as the service clones and pushes.
8. **The level `read`** sees the workspace under a layer that is thrown away. So it can run tests and changes nothing.
9. **A stop** removes the container by its name, with all that the agent started.
10. **Without `containers` in the permissions file nothing changes**, on a Mac or elsewhere: the same programs, logins and settings. The
    tests of today have to pass as they are.
11. **At its end `containers` is accepted** in the permissions file. Whoever turns it on has all workers in containers, never just some.
12. **Before it is built**, a real token has to come through nono on the real server, as follows.

### A real token through nono, once

This asks Claude one short question from a container and needs no factory. It counts for your subscription like any other question.

On your own computer, where there is a browser:

```bash
claude setup-token
```

On a server that `willow-server` has set up, it is [one line](server.md#try-claudes-sign-in-in-a-container). Elsewhere, as the user of the service, in a clone of this repository:

```bash
sudo apt install podman uidmap catatonit                 # if they aren't there
willow image build tools --from ghcr.io/jamesc/beamtalk-dev@sha256:<64 digits>     # makes that of nono too
bash scripts/try_claude_sign_in.sh tools                 # then paste the token
```

Until there is a published image, `--from jamesc/beamtalk` makes one, in about 9 minutes. At the end it says `It works`, or what Claude Code said. If the
token is refused, make a new one. If it says that nono refused a host, please note which.

- **Where the token is:** the script asks for it and doesn't show it, so it isn't in the shell's history, and it is on no command line. nono reads it from a file
  in memory, which is deleted before Claude Code starts. The script also looks whether the token is in what was printed.
- **What is left:** the images, and the network `factory-outside`. The factory will need both. To remove them as well:
  `podman network rm factory-outside` and `podman image rm localhost/factory-tools localhost/factory-nono`.
- **Tried** with a made-up token and a stand-in for Anthropic, with Podman 5.4 and with the 4.9 of Ubuntu 24.04: the token arrived there, a wrong one was refused after 3 s, and nothing else was left.
  Never with a real one.
