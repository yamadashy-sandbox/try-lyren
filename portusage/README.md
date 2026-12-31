# portusage

Shows what runs on each listening TCP port of this Mac. The rows are made up:

```text
$ portusage
PORT   WHAT             PROJECT         PAGE         SCOPE     AGE    USED BY
3000   vite.js          shop/fix-cart   Cart - Shop  this Mac  18m    Google Chrome
3001   server.ts        shop/fix-cart   404          network   18m    vite.js
4710   worker.ts mail   shop            no answer    this Mac  3d     -

5000   ControlCenter    -               403          network   6d     -
$ portusage 3001
3001  server.ts

  page         404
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

| Column | Meaning |
| --- | --- |
| WHAT | The script that a runtime such as node or python runs, with the value of its `--name`, or the name of the program |
| PROJECT | `repository/worktree`, or the repository alone for a main checkout, from the working directory |
| PAGE | The title if the answer was 200. Otherwise the status, `redirect`, `no answer` within 0.8 seconds, `not http`, or `https?` if the port answers a greeting of TLS. `not asked`: it does not listen at a loopback address |
| SCOPE | `network` means that the port accepts connections from outside. It does not say that a firewall lets them through. `this Mac` is the address alone: a proxy or a VPN on this Mac can still pass the port on |
| AGE | Since the process has started |
| USED BY | The programs connected at this moment. `unknown` is one of another user, such as a system service, and `other device` is not this Mac |

Rows with a project or a runtime come first. The table takes 100 columns. A narrower
terminal gets no USED BY, and then a shorter PAGE. Ports of other users are missing,
since lsof does not show them without sudo.

**Asking for a page is a request.** A server that starts something on its first request
does so here too.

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

Three programs: `lsof` for the sockets and working directories of all processes, `ps`
for their ages, parents and command lines, and `stty` for the width if there is a
terminal. `lsof` and `ps` run at the same time and take 0.2 to 0.3 seconds. Then all ports
are asked at the same time, 0.8 seconds at most, so one silent server decides the total:
1.2 to 1.5 seconds for 23 ports, where a zsh function with a `curl` and three more
programs for each port took 4.6 to 5.2. The Mac was busy with other work.

## What the types guarantee

- `main` lists its effects, and `fs.write` is not among them: no function of the
  program itself writes a file.
- What reads a title, an answer, the output of lsof or lays out the table can neither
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
  the three, with fixed words. That is tested too.
- **What a text holds.** The field `what` is a `string`, so that it has a file name and the
  value of `--name` and no secret is the work of command.lyr. The test starts servers with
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
- There is no TLS and no way to ask for the width of the terminal.
