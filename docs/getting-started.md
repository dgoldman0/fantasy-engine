<!-- SPDX-FileCopyrightText: 2026 Daniel Goldman -->
<!-- SPDX-License-Identifier: CC-BY-4.0 -->
# Getting started

Fantasy Engine runs each configuration as a machine of its own on your
computer. A configuration is one file that says what the machine runs: the
applications Desk opens, the machine's memory, the size of its disks, and its
network. The `fantasy-engine` command builds a configuration's volumes, the
disks the machine keeps its system and your files on, starts the machine and
opens the viewer, the window you use it through. This guide installs the
command, runs the Desktop, makes a configuration of your own, and explains
how to keep a machine's files safe.

## Installing

Fantasy Engine installs from source for now, on Linux on a 64-bit Intel or
AMD PC, or on Windows under WSL2, whose WSLg shows the viewer's window. The
[README](../README.md#installing) gives the four steps:

1. Install [uv](https://docs.astral.sh/uv/getting-started/installation/),
   which needs no administrator rights and brings Python 3.13.
2. Install git, make, a C++17 compiler, pkg-config with libslirp's and GLib's
   development files, and e2fsprogs 1.47.0 or later. On Ubuntu 24.04 and
   Debian 12 that is `sudo apt install git build-essential pkg-config
   libslirp-dev libglib2.0-dev`.
3. Clone this repository and run `uv tool install --python 3.13 --editable .`
   in it.
4. Run `fantasy-engine doctor`.

`doctor` checks each thing the command needs and prints one line for each:
`ok` with what it found, `missing` with what to do about it, or `advice` for
something the machine runs without but works better with, such as the fonts
the viewer falls back to for scripts its own font lacks. It ends with an
error status while anything is missing, so run it again after you install
what it names.

## Running a machine

```
fantasy-engine list
fantasy-engine run desktop
```

`list` shows each configuration, whether it ships with Fantasy Engine or is
your own, and whether it has been built:

```
desktop  (shipped, not built)
everyday  (shipped, not built)
publishing  (shipped, not built)
```

Everyday is the configuration for daily computing. Desk opens Pad, File
Explorer, Daybook, Streams and the Agent, and offers Grid and Library. Its
Practice binds your documents, a calendar made from the sample day, two
news feeds, a Library collection of drafts and your Bluesky account as the
place posts go. The Agent may read your documents and PDFs by name, the
agenda, the feeds and its drafts, and with the Practice assist preset it
may set a reminder or write a draft, each after you approve it. Nothing it
may do leaves the machine. The feeds are a public broadcaster's world news
and a science agency's news; Streams fetches them only when you refresh
them. New post in Streams starts a draft in Pad, which counts its
characters against Bluesky's limit; once you have signed in to Bluesky in
Streams, Post in Pad shows you the exact text and the account, and the post
goes out only when you send it.

Publishing is the configuration for writing for the web. Desk opens Pad,
Streams, File Explorer, Library (on the Drafts collection) and the Agent.
Its Practice binds your documents, editable HTML templates, a static
website served by the machine over a forwarded local port, a Library
collection of drafts seeded with sample notes, and both Website and Bluesky
destinations. The Agent may read your documents, templates, site files and
drafts, and with the Practice assist preset it may write a draft or open a
document after you approve it; nothing it may do publishes or leaves the
machine. New Website Post in Streams starts a Markdown draft in Pad whose
post step writes the HTML page, index and Atom and JSON feeds into the site
folder and serves them live on the forwarded port; New post starts a Bluesky
draft as in Everyday.

`run desktop` builds the Desktop and starts it. The first time, the command
fetches the machine's three parts at the commits this repository records and
builds their native code, which takes about a minute; later runs reuse them.
Building the Desktop's volumes takes about ten seconds more, and the machine
then starts and the viewer opens. Closing the viewer stops the machine.

A machine keeps its documents between runs. Its user volume holds your
documents, your Practice and its records, and the command builds that volume
once and never replaces it. The other volumes hold the system, and `run`
builds them again when what they were built from changes: the commits this
repository records, the configuration file, or the files its volumes start
with.
`fantasy-engine build desktop` builds without starting the machine.

Each configuration keeps its machine in one folder,
`~/.local/share/fantasy-engine/configurations/NAME/`, and the command keeps
the machine's parts in `~/.cache/fantasy-engine/`. `--data-dir` and
`--cache-dir` move those trees.

## Making your own configuration

```
fantasy-engine new mine desktop
```

`new` copies the Desktop's configuration under the name `mine` and prints
where the copy is. Edit the copy, then run it with `fantasy-engine run mine`.
The new configuration gets a user volume of its own the first time it is
built, so your machines' documents stay apart.

The file is in TOML, the format Desk's own settings use. Its tables say:

- `[configuration]`: the format, which is `format = 1`, the `title`, and a
  `description`.
- `[[practice.entry]]`: an application Desk opens in a tile when the
  machine starts, one table per application, in order, each named by its
  `component`: `org.akashic.pad`, `org.akashic.fexplorer` (File Explorer),
  `org.akashic.daybook`, `org.akashic.grid`, `org.akashic.agent`,
  `org.akashic.streams` and others. Desk offers each on its launcher too.
  `[[practice.offer]]` tables name applications Desk offers on its launcher
  without opening them. The other `practice` tables, the rules for what may
  act, are described in Akashic's `docs/runtime/practice-enroll.md`.
- `[agent] providers`: the providers the Agent offers, in order, which a
  configuration that opens or offers the Agent needs: `anthropic`, `openai`,
  or `scripted`, which answers without a network.
- `[machine]`: the machine's memory, `memory-mib`, and its full cores,
  `cores`, one to four.
- `[volumes.user]`: the user volume's size, `size-mib`. Each
  `[[volumes.user.folder]]` table names a folder of the volume, `path`, and a
  folder of your computer, `from`, whose files it starts with, as the
  Desktop's documents start with Akashic's samples. The files are copied
  when the volume is made, and never again. A plain path is relative to the
  configuration file.
- `[viewer]`: the terminal's size, `cols` and `rows`, and the viewer's
  `font-size`.
- `[network]`: `enabled` lets the machine reach the internet, and
  `local-access` also lets it reach your computer and your local network.
  A `[[network.forward]]` table with a `guest-port` lets programs on your
  computer reach the machine's web listener, which takes that port of the
  machine; see below.
- `[desk.rich-terminal]` and the other `desk` tables: values for Desk's
  system settings. The web listener's settings come from
  `[[network.forward]]` alone.

The command refuses a table or setting it does not know and names it, so a
misspelt setting never passes unnoticed. Akashic's
[configuration reference](https://github.com/dgoldman0/akashic/blob/main/docs/image/configuration.md)
describes every setting and its default.

## Keep your machine's files safe

Each configuration keeps its machine in one folder:
`~/.local/share/fantasy-engine/configurations/NAME/`. The folder holds the
machine's volumes. The user volume among them holds your documents, your
Practice and the records your applets keep. The machine has no accounts of
its own and encrypts none of those files, so whoever can read the folder can
read them all, and whoever can write to it can change what the machine runs,
down to the prompt that asks for your passphrase. Treat the folder as you
would a file of passwords.

Sign-ins are the exception. The Agent holds its provider's key or sign-in in
memory only, so you give it again each time the machine starts. An applet
that saves a sign-in to an account seals the account's tokens under the
machine's keyring, which only your passphrase opens. Desk asks you to choose
the passphrase the first time an applet has a sign-in to save, and you type
it twice; it must be at least 8 characters long. After each start, Desk asks
for the passphrase the first time an applet needs a saved sign-in, and Esc
puts the question off until an applet asks again. The keyring then stays
unlocked until you lock it or the machine stops. Unlocking takes several
seconds, and a notice shows how far it has come. Alt+K opens the keyring's
screen, where you can set the passphrase up before anything asks, unlock or
lock the keyring, or change the passphrase. A changed passphrase keeps every
saved sign-in.

Those seconds of work slow down anyone who copies the folder and tries
passphrases against the keyring, but their computer can try them far faster
than the machine can, so the passphrase's length is what keeps them out.
Choose four or more words picked at random, never a phrase someone could
guess. Nothing else opens the keyring: it keeps no second copy of its key and
asks no recovery question. If you lose the passphrase, every sign-in sealed
under it is lost. Choose Start over on the keyring's screen to set up a new
passphrase, then sign in to those accounts again; your documents and records
stay as they are.

fantasy-engine makes the folder and its files readable by your account alone,
and `run` refuses to start a machine whose files another account could read or
write. Keep them that way. Back the folder up as you would back up passwords,
and keep any copy somewhere as private as the folder itself. A copy holds the
keyring as it was when you made the copy, so it opens with the passphrase you
had then. A shared or synced folder gives the machine to everyone who can read
that folder.

While a machine runs, its server listens in your private runtime folder, and
the viewer talks only to a server that runs as you. Everything else a run
writes, its temporary files included, stays inside the configuration's
folder.

`fantasy-engine run --debug-access` lets any program that runs as you read
the machine's memory, keys included, and pause, step or reset it. Use it only
while you develop. Without it, the server also keeps its memory out of crash
dumps and closed to other programs.

`fantasy-engine build --journey` and `run --journey` build a configuration
the way the project's own journeys drive it: the Agent answers from a
script instead of an AI provider, and Streams and the Bluesky account reach
recorded answers instead of the internet. A machine built that way is for
testing, and a later `run` without `--journey` builds it again for use.

A machine reaches the internet only when its configuration turns the network
on, and it never reaches your computer or your local network unless the
configuration sets `local-access`. The Desktop's configuration turns the
network on, so the Agent can reach its providers and Streams its feeds, and
leaves local access off. With local access on, any program on the
machine can reach services there that expect only local callers, and both
the command and Desk warn about it at every start.

Nothing on your computer reaches the machine unless its configuration
forwards a port, as a configuration that serves a website does:

```toml
[network]
enabled = true

[[network.forward]]
guest-port = 80
```

The machine's web listener then takes port 80 of the machine, and `run`
takes a port on your computer's 127.0.0.1, which no other computer reaches,
and prints the address, such as `http://127.0.0.1:41234/`. Open it in a
browser on your computer; `localhost` with the same port works too. The
command keeps the port in the configuration's folder and takes it again at
every run while nothing else uses it, so the address, and the links and
feeds that name it, stay the same; when another program has taken it, `run`
takes another and says so. Any program on your computer, another account's
included, can reach the machine's port through that address, so the command
and Desk warn about it at every start.

The machine's memory lives in the server's process, and your computer may
write that memory to its swap space on the drive. Keys the machine holds can
then end up on the drive. Use encrypted swap, or no swap, on a computer where
that matters.
