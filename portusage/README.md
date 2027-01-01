# portusage

Shows what runs on each listening TCP port of this Mac, by project. The names are made up:

```text
$ portusage

shop/fix-cart                                              18m
  ● 3000       Cart - Shop           vite.js      ← Google Chrome
    3001  LAN  api                   server.ts    ← Cart - Shop
    3002       search                server.ts   by Claude

shop                                                        3d
    worker.ts  mail 4710  print 4711  stock 4712 LAN   by Codex

Mac and apps (not your projects)
    Music Box ●8090 LAN, 8091   notes 6001

● opens in a browser    LAN open to other devices    by Claude/Codex started by that agent
$ portusage 3001
3001  server.ts

  page         no page (404)
  open         http://localhost:3001/
  project      shop/fix-cart
  branch       fix/cart-total
  pid          4242
  started      Thu Dec 31 09:12:04 2026, 18m ago
  started by   npm-cli.js, zsh, login, Terminal
  started with 3000
  listens at   *:3001
  scope        network
  used by      vite.js
  server       Express
```

- **Groups.** A title is `repository/worktree`, or the repository alone for a main checkout,
  from the working directory. The project with the newest process comes first. What has
  neither a project nor a runtime such as node or python stands at the end, under
  `Mac and apps (not your projects)`.
- **●** opens in a browser: the answer was 200 with HTML, or a redirect. One to the same
  port is followed, three times at most, and gives the title. In a terminal the name is a
  link.
- **Name.** The title of the page, or the script without its ending. A name such as `server` or
  `index` says little, so the folder of the script stands for it, but not `src` or `dist`.
- **Behind it** stand the script with the value of its `--name`, and after the arrow the
  programs that are connected at this moment.
- **by Claude** or **by Codex** stands at a server if Claude Code or Codex is among the parents of
  its process, the nearest one if there are two. The names of the programs tell that, not
  their environment. Without a mark nothing is known: somebody has started the server by
  hand, or the program that did has ended, so that the parents stop at launchd. What
  stands under `Mac and apps (not your projects)` has none.
- **The age** is that of the process. It stands in the title if all rows have the same.
- **LAN.** The port accepts connections from outside. That does not say that a firewall lets
  them through, and a port without it can still be passed on by a proxy or a VPN.
- **One line for many.** Three rows or more of one script and one mark without a page share a
  line, without their users.

`portusage 3001` says the rest: why there is no page, `not web` or `no answer` within 0.8
seconds, and a user that is `unknown`, as one of another user of this Mac, or an `other
device`. Ports of other users are missing, since lsof does not show them without sudo.

The output takes 100 columns at most. In a narrow terminal the script goes first and then
the users. A terminal that has no size, or less than 40 columns, counts as one of 100. Colors
are those of the terminal, and there are none in a pipe or with `NO_COLOR`.

**Asking for a page is a request**, and some servers start something on their first one. So
each process is asked once, and the answer stays in `~/Library/Caches/portusage/answers`, a
file for the user alone: port, pid, start, outcome and title. A server without a page is
asked again until it is 30 seconds old. `portusage 3001` always asks. An entry goes when its
process is gone. Unknown lines and further columns are not read.

## Build and test

It needs a Lyren that can call `::1`, so not the one of the other probes. This is built
with `43bdbd16`.

```sh
$lyr build portusage/portusage.lyr --out .work/portusage
python3 portusage/test.py .work/portusage
```

The test starts its own servers and stops only those. A sandbox keeps portusage from
all others.

## What it starts and how long it takes

`lsof` for the sockets and working directories of all processes, `ps` for their ages,
parents and command lines, `stty` for the width and `test` to know whether the output is a
terminal. Lyren also starts a program to read `HOME` and `NO_COLOR`. For 25 ports the first
run took 1.2 seconds, since one silent server uses up its 0.8 seconds, and the next ones 0.4
to 0.5.

## What the types guarantee

- `main` has the effect `fs.write`, and of all other functions only `save` in
  [memory.lyr](memory.lyr) and the ones it calls have it. So nothing else in the program can
  write a file, and `main` writes after the output is out.
- What reads a title, an answer or the output of lsof, or lays out the text, can neither
  call, start nor read anything. [reject.lyr](reject.lyr) tries it and is refused with
  N30.
- Of a command line only the record `process` of [command.lyr](command.lyr) leaves, which
  has no field for the whole line. The output of ps goes from
  [run.lyr](run.lyr) to that file and nowhere else.

They do not guarantee:

- **Whom it calls.** `net` allows every address. [ask.lyr](ask.lyr) alone has a call, a
  caller can choose only between `four` and `six`, and the two addresses stand there. That
  no other file calls is tested.
- **What it starts.** `process` allows every program, also one that writes. run.lyr has
  the four, with fixed words. That is tested too.
- **Where it writes.** `fs.write` allows every path. The one of the file stands in memory.lyr.
- **What a text holds.** The fields are strings, so that they have the path of a script and
  the value of `--name` and no secret is the work of command.lyr. The test starts servers with
  a made-up secret and looks for it.
- That a row is right, that a title is clean and that a loop ends (`diverge`). Tests cover
  the first two.

## What did not work in Lyren

- `process.output` gives an empty text and status 0 for `lsof`. It reads the output
  when the program has closed the descriptors that it was given, and `lsof` closes them
  at its start. The operation `run_command` without `async` waits for the end. No other
  task runs meanwhile, so `ps` starts first.
- `race` over a task that fills a vec is N31 if the arena is local. One arena for the
  whole program is accepted.
- A `join` within a `join` for each port fills the call stack from some 50 ports on.
  Halves work, tried with 240.
- A native build refuses `list.at` for a list of records (N38) and a pattern that takes a
  list out of a record.
- A record of one more field than the 19 of `port` makes the native build stop with "Out of
  fuel after 75 billion steps", though the whole program is small enough. So the mark and
  whether a port belongs to an app share a field.
- `list.sort` of a record with 19 fields makes the native build stop with "Out of fuel after
  75 billion steps". Sorting before the record is made works.
- One program may have 720,896 bytes of generated code (N39), and this one is near that. A
  function that takes a function is generated once for each one it gets.
- An `option` of a pair of references does not compile (N38).
- There is no TLS and no way to ask for the width of the terminal or whether there is one.
