# Willow on a server

A script makes an Ubuntu server run Willow, the factory for
[Beamtalk](https://github.com/jamesc/beamtalk), and keeps it running: after a crash, after a reboot, and through
updates. The server can be a fresh one, or one that already runs other apps, in Docker or not. You use the factory from your
laptop by SSH, and from your phone through Tailscale.

## Read this first: an agent can read the keys

**There are no containers yet, so nothing separates the agents from the service.** An agent runs as the same user,
`willow`, and can start programs that it wrote itself. So it can read all that the service can: the GitHub token and
the Linear keys in the service's environment, Claude's sign-in, and every task's files. It can also answer the questions
that are meant for you. The permissions file prevents accidents. It is no wall.

So until containers are ready:

- **Best is a server for this alone**, without files of yours and without an SSH key that opens another machine. If it has other
  apps, read the next section first.
- **Give it a GitHub token for one repository that ends after some days**, and the rulesets that
  [Beamtalk's guide](https://github.com/jamesc/beamtalk/blob/main/docs/development/factory.md#start-it) names in step 4.
- **Give it tasks only from issues whose text you trust.**

### What an agent reaches on a server with other apps

The script shuts off what it can. All of it counts for the service and for everything that it starts:

| | Without the script's limits | With them |
|---|---|---|
| **Files** of other apps | all that every user may read | none in the apps' own directories. It sees `/usr`, `/etc` and the factory's own directories, and nothing else of the disk |
| **`/etc`** | what every user may read | **the same.** If an app has a password there, take the right to read from others: `sudo chmod o-r <file>` |
| **Other apps' ports** on this machine, such as a database without a password | all | none. A port that an app has newly opened stays open to the agents for up to a minute |
| **Your other devices** in the tailnet, your home or office network, Docker's networks | all that let this server in | none but the name server |
| **The internet** | all | **all.** An agent needs it, and can send there whatever it can read |
| **From outside to a program of an agent** | open, unless a firewall is before it | shut |
| **Other users' programs** | their command lines | not visible |
| **Docker** | nothing, if the user isn't in the group `docker` | nothing. The factory doesn't start if the user is in that group, or if the socket of Docker is open to everybody: whoever may use Docker is root on the server. Docker's ports 2375 and 2376 are always shut to the agents, also if a proxy is there that only lets one read: that shows other apps' passwords too |

A program of an agent reaches others of its own at `127.0.0.1` and by the server's name, but not by the server's private address.

What stays: an agent that finds a hole in the kernel can break out of this. It also can't be told apart from the factory itself, whose
dashboard it reaches. And **another app can reach the factory** in one case: a container with `--network host` can open the
dashboard's port, and can make up a login on the second port. One in a normal Docker network can reach neither.

If an agent has to reach something of these all the same, put it in `/etc/willow/server.conf` and enter `setup` again:
`ALLOW_PORTS="5432"` for ports on this machine, `ALLOW_NET="192.168.1.20"` for addresses.

### What setup changes on the server, and what not

`sudo willow-server look` says it for your server, and changes nothing.

- **New:** the users `willow` and `willow-build`; the directories under [Where things are](#where-things-are); systemd units whose names begin with `willow`;
  a table of its own in nftables that counts for these two users only; `willow`, `factory` (the same) and `willow-server` in `/usr/local`; one line at the login if there is a warning.
- **Packages of Ubuntu that are missing**, such as a C compiler. No package is deleted, and no package source added. Some need a newer version of one that
  is there, the C library for instance, if the server isn't up to date. `look` names them. Update the server yourself before, at a time that suits your apps.
- **Left alone:** Docker with its networks and rules, your firewall, Tailscale's settings, automatic updates, and the system's Node, Python and Erlang. The agents' tools
  are in `/opt/willow/local`, and only the agents see them. No service of another app is restarted.
- **If something is there already** that isn't the script's, such as a user `willow`, it stops before it changes anything. If a port is in use, it takes the next one.

### One factory on a server

`willow-server` works for one definition. [Several repositories in one Willow](factories.md) are possible only where you start the service yourself, until `willow-server`
knows the list of factories: `update`, `back`, the backup and the clean-up know one definition and one permissions file. Also then only repositories that you trust alike belong
into one Willow, as long as agents don't run in containers.

## What you need

- **A server** with Ubuntu Server 24.04 or 26.04 LTS on Intel or AMD (x86-64), on which you may use `sudo`. **ARM isn't supported yet**, as Beamtalk has no release for
  Linux on ARM; the script says so and stops.

  | Free on it, for | Memory | Cores | Disk |
  |---|---|---|---|
  | one task at a time | 9 GB | 4 | 60 GB |
  | two tasks at a time | 16 GB, better 20 | 4, better 8 | 90 GB |

  Measured: `just ci-changed` of Beamtalk with a change in Rust and one in Erlang, under a limit of 9 GB on 4 cores, took 108 minutes, at most 6.8 GB of memory
  and 12 GB of disk. An earlier measurement of a whole task had 19 GB of disk. The agent itself comes on top, and the numbers for two tasks are an estimate from this.
- **A GitHub token** and **two Linear keys**, as in step 4 of Beamtalk's guide. The two must be different: the agents get the one that may only read.
- **Claude's sign-in.** On your laptop, where you have a browser, enter `claude setup-token`. It gives you a key that is
  good for a year and uses your subscription. Put the date in your calendar.
- **[Tailscale](https://tailscale.com)**, on the server and on your phone, if you want the dashboard there.

## Set it up

On the server, as a user who may use `sudo`:

```bash
sudo apt-get update && sudo apt-get install -y git
sudo git clone https://github.com/jamesc/beamtalk-willow.git /root/beamtalk-willow
sudo /root/beamtalk-willow/server/willow-server look
```

This lists what it would do here: how much disk and memory it takes, which packages, which ports. If you want other sizes, write them down before you continue, for example:

```bash
sudo mkdir -p /etc/willow
printf 'DISK_GB=60\nMEMORY_GB=16\n' | sudo tee /etc/willow/server.conf
```

Then:

```bash
sudo /root/beamtalk-willow/server/willow-server setup
```

It shows the same list and asks whether to go on. It takes about 3 minutes with a fast connection, and on Ubuntu 26.04 from 7 to 12, as Erlang is compiled there. If it stops in the middle, enter it again: it continues.

- **If less memory is free than the limit**, it first offers a smaller limit and one task at a time. If you keep yours, the other apps can run out of memory before the limit does anything.
- **If the machine has less than about 10 GB in all**, it says so and stops, as no task of Beamtalk could end there.
- **If another program is changing packages**, such as Ubuntu's automatic updates, it says which one, and waits for it for up to 30 minutes.

1. **Give it the keys.** It asks for each one. Nothing shows while you paste.

   ```bash
   sudo willow-server keys
   sudo systemctl restart willow
   ```

2. **Read the permissions** in `/etc/willow/permissions.yaml`. It is the example of Beamtalk's definition, and says what the agents
   may do and where the service may push. It should also have `keys` and `reads`, the only keys and repositories that
   [the definition may use](../README.md#what-the-definition-may-use): whoever can change the definition could otherwise use every key of the service. If the
   example lacks them, `setup` adds them empty. Then a definition that needs more is refused at first, and the check in the next step says what to add.
   Restart after a change.
3. **See what is missing.** This also asks GitHub, Linear and Claude whether the keys work:

   ```bash
   sudo willow-server check
   ```

4. **Put the dashboard on your phone:**

   ```bash
   sudo willow-server remote
   ```

   It shows an address and asks before it lets anybody in. If `tailscale serve` already has the port 443 for another app, that stays, and the factory gets a
   port of its own, such as `https://server.example.ts.net:8443`. `sudo willow-server remote off` turns only the factory's address off. If Tailscale isn't there, it asks
   whether to install it. What all this means is in the README, under [The dashboard on your phone](../README.md#the-dashboard-on-your-phone).
5. **Let it send messages to your phone**, if you want:

   ```bash
   sudo willow-server phone
   ```

   It makes a key for that, starts the service again and shows the address to open on the phone. See
   [Messages to your phone](../README.md#messages-to-your-phone). `sudo willow-server phone off` ends it.
6. **Give it the first task:**

   ```bash
   willow start "BT-1234"
   willow watch
   ```

`willow` is the [command](../README.md#the-command-willow) of the README, and `factory` its older name. On the server it runs as the user of the service, so it
asks for your password if `sudo` does.

**Codex**, if a worker of the definition uses it: `sudo willow-server run codex login --device-auth` shows an address and a code, which you
enter on any device. Codex shuts its commands off with a sandbox of its own, which needs the same profile as [the one of Claude Code](#commands-in-a-sandbox). `setup` writes that.

### Commands in a sandbox

[The sandbox](../README.md#commands-in-a-sandbox) for the commands of Claude Code is off until you switch it on. First see whether it works on this server:

```bash
sudo willow-server check
```

The line `sandbox` says `works`, or why it can't start. On a server that was set up before there was this line, enter `sudo willow-server update` and `sudo willow-server setup` first:
`setup` installs the package `bubblewrap`. On Ubuntu 24.04 and newer it also writes the profile
`/etc/apparmor.d/bwrap`, as Ubuntu lets no program start a sandbox otherwise. It's the one from
[Claude Code's documentation](https://code.claude.com/docs/en/sandbox-troubleshooting#add-an-apparmor-profile-for-bubblewrap), and it counts for every program on the server that uses `bwrap`. If there
is a profile for `bwrap` already, it stays as it is. `uninstall` takes away the one that `setup` wrote.

Then try it with one worker. In `/etc/willow/permissions.yaml`:

```yaml
workers:
  coder:               # its other lines stay
    level: commands
    commands: [just test]
    sandbox: true
sandbox:
  hosts: [index.crates.io, static.crates.io, repo.hex.pm, registry.npmjs.org]
  reads: [~/.cargo, ~/.rustup, ~/.config/mise, ~/.local/share/mise]
```

`reads` has what lies in the home directory of `willow` and is needed to build with Rust, Erlang and Elixir on this server; leave out what your repositories don't use, in `hosts` too.
Enter `sudo systemctl restart willow`, then `willow check --environment`: it starts Claude Code with its sandbox in a new working copy, without asking a model. To switch it off, take out
`sandbox: true` and restart.

**On another Linux** without `willow-server`, install `bubblewrap` and `socat`, and on Ubuntu 24.04 and newer write that profile yourself:

```bash
sudo tee /etc/apparmor.d/bwrap > /dev/null <<'EOF'
abi <abi/4.0>,
include <tunables/global>

profile bwrap /usr/bin/bwrap flags=(unconfined) {
  userns,
  include if exists <local/bwrap>
}
EOF
sudo systemctl reload apparmor
```

### How much it may take

- **Disk.** `/srv/willow` is a file of a fixed size, used as a disk: two thirds of what is free and at most 200 GB, or what you write as `DISK_GB`. It is taken at once. So the factory can't fill the disk of the
  other apps, nor they the factory's. To make it larger, raise `DISK_GB` and enter `setup` again. It can't be made smaller. If you mount a disk of
  its own at `/srv/willow` before `setup`, that one is used as it is.
- **Memory.** `MEMORY_GB` counts for the service, its agents and their compilers together. If they want more, the kernel ends one of *their* programs. That protects the other apps only if so much is really free: `setup` compares the two each time, and offers a smaller limit. `FACTORY_MAX_RUNS` in `/etc/willow/factory.env`
  says how many agents work at once: count 7 to 8 GB for each. Of checks one runs at a time, unless `FACTORY_MAX_CHECKS` says more.
- **Processors.** If all are busy, other apps come first: the factory has the weight 20, they have 100. If nobody else wants them, it uses all. `CPU_PERCENT=200` would keep it to two cores at any time.
  For disk speed the same weight is set, but the kernel follows it only with some schedulers, so a build can slow down an app that reads and writes much.
  Within the factory, checks and setup commands have a lower priority than the dashboard and the agents ([`FACTORY_NICE`](../README.md#the-priority-of-checks)).

## Day by day

| You want to | Enter |
|---|---|
| see what waits for you | `willow status`, or the dashboard |
| see whether all is well | `sudo willow-server check` |
| read the log | `sudo journalctl -u willow -f` |
| restart, stop, start | `sudo systemctl restart willow`, `stop`, `start` |
| replace a key | `sudo willow-server keys GH_TOKEN`, then restart |
| change a setting of the factory | edit `/etc/willow/factory.env`, then restart |
| change a size | edit `/etc/willow/server.conf`, then `sudo willow-server setup` |
| allow the agents something else | edit `/etc/willow/permissions.yaml`, then restart |
| try a command as the agents would run it | `sudo willow-server run <command>` |

What it does by itself:

- **It starts again** after a reboot, and 10 seconds after a crash. Open tasks continue. A step that an agent was in the middle of begins again. After ten
  failed starts in ten minutes it stays down, and `check` says why.
- **Each night at about 03:20** (the server's time) it writes a backup, and then deletes the tasks that have been over for some days, with their
  working copies, as [`willow remove --over 3d`](../README.md#deleting-finished-tasks) does. What an agent changed and nobody pushed goes with them. How many days is `KEEP_DAYS`: 1 if the
  factory's disk has less than 100 GB, 3 below 160 GB, else 7.
- **Every minute** it looks at the disk, and at which ports belong to other apps. If the factory's disk is 85% full, or has less than 20 GB left, or the server's own has less than 5 GB, that is a problem in `willow status`
  and on the dashboard, and you see it when you log in. So is a nightly run that failed.
  `willow remove --over 0` then deletes all finished ones. **Stuck and paused tasks keep their working copies** until you continue with them or cancel them.

**Ubuntu's own updates** aren't the script's business. Ubuntu Server installs security updates by itself, but restarts nothing for a new kernel. You can
reboot at any time: `sudo reboot`.

## Update, and go back

```bash
sudo willow-server update
```

takes the newest factory and the newest definition from `main`:

1. It builds the new factory next to the old one, with [Beamtalk's nightly build](#beamtalks-nightly-build) of the day. The service continues meanwhile. Then it asks.
2. It writes a backup, and restarts with the new factory. If that doesn't start, the one before runs again.
3. It updates the tools: those that Beamtalk's `just ci-changed` needs, Claude Code and Codex.
4. It takes the new definition, last, since that can need the newer factory. If the factory refuses it, the one before stays.

**If you use a definition of your own** and its stages have `result: verdicts:`, that is the older form. It goes on working, and `update` takes it as it is.
[The README shows the same stages in both forms](../README.md#older-form). Change it only after an `update` of the factory, as an older one refuses the new keys.
Beamtalk's own definition needs nothing from you: `update` brings the new one.

If the definition's example for the permissions has changed, it says so. Yours are never touched. If yours lack the two
lines `keys` and `reads`, add them: `sudo willow-server check` shows them, ready to copy.

```bash
sudo willow-server back
```

goes back to what ran before, first the definition and then the factory. Once more goes forward again. The tools stay as they are. Three states are kept.
If the older factory is from before `keys` and `reads` in the permissions, take these two out of `/etc/willow/permissions.yaml` first.
If it is from before `keys` with a colon (`LINEAR_API_KEY: APP_LINEAR_READ`), write `keys` as a list first, and give the variables the names in it.
If a task has records that the older factory doesn't know, that one doesn't start, and the newer one runs on: see "Going back to an older build" under
[Running](../README.md#running). To stay on a version, put `FACTORY_REF=<commit>` or `DEFINITION_REF=<commit>` in `/etc/willow/server.conf`.

**The repository was called `beamtalk-factory` until 2026-12-28.** A server from before that has nothing to change: GitHub forwards the old address, and the next `update`
brings the script with the new one. Only if you have set `FACTORY_REPO` in `/etc/willow/server.conf`, put `https://github.com/jamesc/beamtalk-willow.git` there. The clone in
`/root/beamtalk-factory`, from which the server was set up, can keep its name. Update soon all the same: if there is ever another repository
with the old name, the old script would build and run what is in that one.

That is only about where the server gets its parts. The factory itself follows no redirect when it pushes or asks GitHub. So if tasks work on this repository, the definition and
`/etc/willow/permissions.yaml` have to name `jamesc/beamtalk-willow`; restart after that.

### The older names

Until 2026-12-30 everything on a server was called `factory`: the command `factory-server`, the service, the users `factory` and `factory-build`, and the folders. Such a server gets the new names with its next update:

```bash
sudo factory-server update
```

It first builds the new version, while the service runs on. Then it asks, writes a backup, and stops the service for some seconds. Open tasks go on; a turn that an agent is in begins again.
The service starts once with the new names and the same program, and only after that with the newer one. Nothing is deleted, and the users keep their numbers.

- **If it is interrupted**, by Ctrl-C, a power cut or a full disk, enter the same again: it goes on where it was. Until the service has answered once under the new names, the old one starts, also after a reboot. After that it is the new one.
- **If something else has one of the new names**, such as a user `willow` of yours, it says so and changes nothing. Rename that first.
- **`back`** afterwards goes back to the older program. The names stay the new ones.

What is where on such a server:

| Older name | Now |
|---|---|
| `/etc/factory`, `/opt/factory`, `/var/lib/factory-server`, `/var/backups/factory` | links to the same with `willow` |
| `/srv/factory` | stays where it is, and `/srv/willow` is a link to it. Working copies, the agents' sessions and Podman's images are known by their whole path, and would not be found elsewhere. For the same reason `FACTORY_DATA` and the home directory of the user `willow` keep the older path |
| `factory-server` | goes on working, and says the new name the first time |
| `systemctl restart factory` | works, as the older name leads to the new one. The log from before is under `sudo journalctl -u factory` |
| the users `factory` and `factory-build` | gone. If you wrote the name into something yourself, such as a rule of `sudo`, put `willow` there |

A backup from before can be restored as any other. The settings `FACTORY_...` and the file `factory.env` have the same names as before on every server.

## Backup, and restoring

A backup is a file in `/var/backups/willow`: the full logs of all tasks and missions, your settings and permissions, and which versions ran. **It has
neither the keys nor the working copies.** 14 are kept.

They are on the same machine. If a directory of another one is mounted there, such as a share of a NAS, each backup can go there too:

```bash
sudo willow-server backup-to /mnt/share/willow
```

- **It never writes into an empty mount point.** It puts a file `.willow-backups` into the directory, and copies only where it finds that. If the share isn't mounted, the backup stays
  here, `willow status` says so, and the next one brings along what is missing.
- **Whoever can read the share can read the history**: the texts of your tasks and issues, what the agents wrote and changed, and who answered. Keys are masked in it, as far as the factory
  knows them. Give the directory to one account of the NAS, and let `root` of the server write there (for NFS that is `no_root_squash`, or a directory that `nobody` may write to).
- **Only backups.** The factory's own disk can't be on a share: the working copies need locks and many small files.
- `sudo willow-server backup-to off` ends it, and leaves what was copied.

Without a share, copy them to your laptop now and then:

```bash
ssh server 'sudo cat /var/backups/willow/$(sudo ls /var/backups/willow | tail -1)' > willow-backup.tar.gz
```

To put the history back:

```bash
sudo willow-server restore /var/backups/willow/<file>
```

It asks first, and moves the present history to `/srv/willow/data/before-restore-<time>`. The settings of the backup are only laid
beside yours, in `/etc/willow/restored`. On a new server: `setup`, `keys`, copy the file there, `restore`.

**Tasks that were open in the backup** continue from where it was made. If the working copy of one is gone, as on a new server, its stage begins again in a new one, without what the agent had changed and
nobody had pushed. Look at each before you let it continue, and cancel what was finished since.

## Take it away again

```bash
sudo willow-server uninstall
```

writes a last backup, and deletes the service, the users, the settings, the keys, the tools, the factory's disk with all tasks, the table in nftables and the factory's address in `tailscale serve`. Then it
asks whether to delete the packages that setup had installed, too. It leaves them if something else needs one by now. The backups stay, and so does Tailscale. End the tokens at GitHub and Linear yourself.

## Where things are

| Path | What | Who can read | Who can change |
|---|---|---|---|
| `/etc/willow/keys.env` | the keys | root | root |
| `/etc/willow/factory.env` | the factory's settings | all | root |
| `/etc/willow/permissions.yaml` | what agents may do | root, `willow` | root |
| `/etc/willow/server.conf` | the script's settings | all | root |
| `/opt/willow` | versions of the factory and of the definition, the agents' tools | all | root |
| `/srv/willow/data` | full logs and working copies | `willow` | `willow` |
| `/srv/willow/home` | the agents' home, with Rust | `willow` | `willow` |
| `/srv/willow/tmp` | the agents' `/tmp`, emptied at each start | all | all |
| `/var/lib/willow-server` | the file that is the factory's disk, warnings | root; the warnings all | root |
| `/var/backups/willow` | backups | root | root |

The script's settings, each as `NAME=value` in `/etc/willow/server.conf`:

| Name | What | Default |
|---|---|---|
| `DISK_GB`, `MEMORY_GB`, `CPU_PERCENT` | [how much it may take](#how-much-it-may-take); `DISK_GB=0` for no limit | worked out at the first setup |
| `ALLOW_PORTS`, `ALLOW_NET` | what the agents may reach all the same, with blanks between | nothing |
| `KEEP_DAYS` | how long a task stays that is over | by the size of the disk |
| `KEEP_BACKUPS`, `BACKUP_COPY` | how many, and where a copy goes | 14, nowhere |
| `KEEP_VERSIONS` | states to go back to | 3 |
| `DISK_PERCENT`, `DISK_FREE_GB` | when to warn of the factory's disk | 85, 20 |
| `KEYS` | the names that `keys` asks for | those of Beamtalk's definition |
| `FACTORY_REPO`, `FACTORY_REF`, `DEFINITION_REPO`, `DEFINITION_REF`, `DEFINITION_DIR` | where the parts come from, and which branch, tag or commit | `main` of both |

## Why it is built like this

- **systemd starts a release, not `beamtalk run .`** That command starts the service in the background and ends, so systemd wouldn't notice when the
  service ends. `beamtalk release` makes a directory with the factory and its own Erlang, whose `bin/factory foreground` is the service itself.
  A version is then one directory, and going back is one link.
- **Tasks don't get that Erlang.** It has only the libraries that the service needs, so no other project could be built with it. Checks, setup commands and agents
  find the installed one: they get the `PATH` from `willow.service`, without the directories of the release that Erlang puts first. `willow check` looks for their programs there too.
- **systemd's `LoadCredential` isn't used.** It keeps a key out of the environment, in a file that the service can read. The factory reads its keys from the
  environment, and an agent that runs as the same user could read that file as well. So it would hide nothing more than a file for root alone,
  which systemd reads before it starts the service.
- **Beside Docker, not in it.** The factory could be a container among the others. But workers are to run in containers of their own later, and starting those from inside a Docker container needs rights that are
  nearly those of root. systemd gives the limits that a container would, for files, network, memory and processors, and the user `willow` stays without rights.
- **Two users.** `willow-build` builds what root then copies to `/opt/willow`. If `willow` did, an agent could change what is
  built. If root did, the build scripts of all packages would run as root.
- <a id="beamtalks-nightly-build"></a>**Beamtalk's nightly build.** Until Beamtalk 0.12.0 is released, the factory needs [the nightly](../README.md#building). `setup` and `update` download it
  to `/opt/willow/beamtalk/nightly` each time they build a version of the factory, so you have nothing to install. It is only for building: a
  version that is built has all that it runs with, and `back` goes back to it as it was. If the newest nightly can't build the factory, `update` ends before
  it changes anything, and the service continues; try again a day later. With 0.12.0 this becomes that release.
- **What the tools run as.** Beamtalk's own `scripts/setup-cloud.sh` installs them. It runs as root for Erlang and Elixir, and as `willow` for Rust. It is made for a container that is thrown away: it would add package sources, change the `PATH` of all users and
  delete another Erlang. So it runs with the same view of the disk as the agents, where it can change `/opt/willow/local` only. It installs only what it doesn't
  find, so it isn't shown the Rust, `just`, `mise`, Erlang or Node.js that your server has for itself: the agents get their own, and yours stay as they are. That stops accidents, not root:
  **whoever can change `main` of the factory's repository or of Beamtalk can run commands as root here** at the next update.

<a id="containers"></a>
## Containers: not yet

*This place is for step 7 of [containers.md](containers.md#steps).* Once workers run in containers, an agent sees neither the keys nor the other tasks. The server then also needs
Podman, `loginctl enable-linger willow`, a timer that builds the image again, and `NoNewPrivileges=no` in the unit. Then the rules at the top of this page can be looser.

What was tried for that, on Ubuntu 24.04 with Docker 28 and Podman 4.9: Podman without root runs beside Docker. The user has a range of its own in `/etc/subuid`, limits for memory work, Docker's rules in the
firewall don't change, and the containers of both reach the internet. Containers that Podman starts are outside of `willow.slice` unless they are put there, so the limits of this page don't count for them by themselves; those
of the network do, as they go by the user.

### Try Claude's sign-in in a container

Before workers can run in containers, a real token has to reach Claude from one, once. This asks Claude one short question. It needs `setup`, but none of the keys and no running task,
and it can be done on a server with other apps: the container sees nothing of them. What it does is in [containers.md](containers.md#a-real-token-through-nono-once).

```bash
image=jamesc/beamtalk-dev
token=$(curl -fsS "https://ghcr.io/token?scope=repository:$image:pull" | jq -r .token)
digest=$(curl -fsSI -H "Authorization: Bearer $token" -H "Accept: application/vnd.oci.image.index.v1+json, application/vnd.docker.distribution.manifest.v2+json" \
  "https://ghcr.io/v2/$image/manifests/latest" | tr -d '\r' | awk 'tolower($1) == "docker-content-digest:" { print $2 }')
echo "$digest"
sudo willow-server try-sign-in "ghcr.io/$image@$digest"
```

The first lines ask the registry which digest `latest` has now; the `token` there is one that it gives to everybody. On 2026-12-28 it was
`sha256:2636c0b0d30d7f55a7481cf8c0f3bda8134673d54d6332df5ed24f30fe16b9f3`. `latest` itself is refused, as another image could be behind it at any time.

1. **It asks, then prepares Podman:** the packages `podman`, `uidmap` and `catatonit` with what they need, and "lingering", which lets the user `willow` have programs without being logged in.
   If `passwd` and `login` are older than `uidmap`, they are updated with it, and stay so.
2. **It makes the image** `tools` from the published one with Beamtalk's tools: with a fast connection the whole command took 97 seconds, and 5.3 GB of the factory's disk. The service continues meanwhile. A digest is deleted after 92 days, except that of `latest`; all are on the page of
   [beamtalk-dev](https://github.com/jamesc/beamtalk/pkgs/container/beamtalk-dev). `willow image build tools --from jamesc/beamtalk` makes the image without it, in 4 to 10 minutes and with 10 GB. Then it is `try-sign-in tools`.
3. **It asks for the token** of `claude setup-token` and shows nothing while you paste. It ends with `It works`, or with what Claude said. With a wrong token that is `401 Invalid bearer token`: everything on the way works then, and only the token doesn't.

To take away only the images and the lingering:

```bash
(cd / && sudo -u willow -H env XDG_RUNTIME_DIR=/run/user/$(id -u willow) podman system reset --force)
sudo loginctl disable-linger willow
```

`uninstall` takes all of it away, and asks about the packages.

## How sure this is

`just check-server` does all of this again but for the older names, on a machine with Docker, in about 10 minutes, and with `UBUNTU=26.04` before it on that version, in about 15. GitHub runs both each week, and the one on 24.04 for a pull request that changes the script. `scripts/check_server.sh moved` sets up a server
from before the names changed, ends its update after each step and reboots it twice, in about 10 minutes. The agent in it is a small
program that plays one, and the keys are made up.

On Ubuntu 24.04:

| | In a container with systemd | A runner of GitHub, with an app in Docker | A virtual machine, Ubuntu Server |
|---|---|---|---|
| `setup` twice, beside another app that has port 8630 | yes | yes | yes |
| `kill -9` of the service, a clean stop, open tasks continue | yes | yes | yes |
| Update, back, and an update that doesn't start | yes | yes | yes |
| Backup, restore, copies to a share that comes and goes | yes | yes | yes |
| The disk full, the nightly run | yes | yes | yes |
| `uninstall`, and all else is as before | yes | yes | yes, but for `dpkg`, which setup had updated for a package |
| Reboot | of the container | no | **yes, a real one** |
| Agents don't reach Docker's apps, and they weren't restarted | no | yes | no |
| `just ci-changed` with Beamtalk's real definition and tools | no | yes | no |
| Claude's sign-in in a container, with a made-up token | no | yes: Anthropic refused it, a stand-in took it | no |

On Ubuntu 26.04, which has `sudo` and the usual commands in Rust, on 2026-12-29:

| | In a container with systemd | A runner of GitHub, with an app in Docker | A virtual machine, Ubuntu Server |
|---|---|---|---|
| `setup` twice, `keys`, the service stays up, `uninstall` | yes | yes | yes, with an app in Docker |
| `kill -9`, open tasks, update and back, backup and restore, a full disk, the nightly run | yes | no | yes |
| Reboot | no | no | **yes, a real one** |
| `setup` while Ubuntu's automatic updates run | no | no | yes: it waited for them |
| A user whose `sudo` asks for a password | no | no | yes |
| `remote` installs Tailscale, up to its sign-in | no | yes | yes |
| Agents don't reach Docker's apps, and they weren't restarted | no | yes | yes |
| Claude's sign-in in a container, with a made-up token | no | yes: Anthropic refused it | yes: the same |

`just ci-changed` of Beamtalk and Codex's sandbox weren't tried there.

On one server in real use, `remote` and `phone` were tried on 2026-12-29 with a real tailnet and an Android phone with Chrome:
the test message arrived. In the tables above, `tailscale` and the push service were stand-ins.

What wasn't tried:

- **Messages to a phone over days**, or while it is asleep, and any other phone or browser.
- **Real accounts**: no agent of Claude or Codex worked on a server that this script had made, and no key was a real one.
- **A real NAS.** The share was a file system that was mounted and unmounted.
- **A server that has been in use for years**, with a firewall such as `ufw`, or a version of Ubuntu other than these two.
- **Weeks.** The longest run was two hours.
