# try-lyren
Small experiments with Lyren, a functional systems language

Tried on 30 December 2026 on Apple silicon with Lyren
`9e61f1baaab0545d2516c70ed95019971283d3fa99079042d02769879cdbb7b7`. `./x boot` took
18 seconds and 78 MB.

| Probe | What it does | check | Recorded run | Native | Code lines | Program |
| --- | --- | --- | --- | --- | --- | --- |
| [scan](scan/scan.lyr) | Bytes below each entry of a directory, with `fs.read` alone | yes | yes | yes | 39 | 67 KB |
| [blueprint](blueprint/blueprint.lyr) | Counts the entities of a Factorio blueprint string | yes | yes | yes | 55 | 150 KB |
| [dry-run](dry-run/dry_run.lyr) | One function under a handler that prints and one that renames | yes | yes | yes | 46 | 67 KB |
| [split](split/split.lyr) | Groups lines into parts with a size proved to be within a limit | yes | yes | with a workaround | 82 | 67 KB |
| [workspaces](workspaces/workspaces.lyr) | Lists git worktrees and says which hold nothing unsaved | yes | no | yes | 942 | 1.7 MB |
| [feeds](feeds/README.md) | Reads saved RSS and Atom feeds and prints them as lines of JSON | yes | no | yes | 476 | 216 KB |

feeds was tried on 2 January 2027 with Lyren
`7772ccae687c2ac429075c647cc3abd5bded472fede5463d2f3bf1492924eded`.

portusage, which shows what runs on each listening TCP port of a Mac, has moved to
https://github.com/yamadashy/portusage.

A build takes 0.1 to 0.5 seconds. Code lines leave out comments and blank lines.

```sh
lyr=$(cat PATH_TO_LYREN/.work/boot-path)
$lyr build scan/scan.lyr --out .work/scan
.work/scan .
$lyr run blueprint/blueprint.lyr -- blueprint/sample.txt
$lyr run --host dry-run/plan.run dry-run/dry_run.lyr
$lyr run split/split.lyr -- 12 split/sample.txt
$lyr build workspaces/workspaces.lyr --out .work/workspaces
.work/workspaces            # or a folder that has REPOSITORY/NAME below it
```

`lyr run --interpret` cannot ask for arguments or files, so it stops with N35. The
`.run` files hold recorded answers for `lyr run --host`.

## Programs that must be refused

[scan/reject.lyr](scan/reject.lyr) removes a file inside the walk. Do not change its
types to make it build.

```text
scan/reject.lyr:35:11  error[N30] Calling fs.remove_file has the effect fs.write, which the type leaves out. Write / fs.read, fs.write, diverge behind the result type
```

[split/reject.lyr](split/reject.lyr) lacks the guard on the limit. N31 is called a
warning, but `check` and `build` both end with status 2 and no program is made.

```text
split/reject.lyr:65:26  warning[N31] Nothing proves that this value meets the condition of its type
```

[workspaces/reject.lyr](workspaces/reject.lyr) calls a folder removable without a look at
the numbers. This is N31 too, and no program is made.

```text
workspaces/reject.lyr:8:44  warning[N31] Nothing proves that this value meets the condition of its type
```

## Workspaces

`workspaces [ROOT]` lists the folders `ROOT/REPOSITORY/NAME`, by default those in
`~/orca/workspaces`, largest first. It only looks. A part of a run over test folders:

```text
     SIZE  LAST COMMIT  UNCOMMITTED  UNPUSHED  OPEN                  VERDICT       WORKSPACE
   2.8 MB        0 min            0         0  -                     ok to remove  repo/modules-only
   108 KB        0 min            0         1  -                     keep          repo/no-remote: 1 unpushed; a whole repository, with branches and stashes of its own; no remote branch is known
    32 KB        0 min            0         0  -                     keep          repo/js-hand: 1 ignored: index.js
    32 KB        0 min            0         0  -                     ok to remove  repo/js-compiled
    28 KB        0 min            0         0  -                     keep          repo/ignored-env: 2 ignored: secrets/, .env
    20 KB        0 min            0         0  -                     ok to remove  repo/name with space 日本語
    20 KB        0 min            0         0  chat, 5 d             ok to remove  repo/chat-5d: with its idle chat, 5 d
    20 KB        0 min            0         0  -                     ok to remove  repo/clean
    20 KB        0 min            0         0  chat, 2 d             keep          repo/chat-2d: idle chat, only 2 d
    20 KB        0 min            0         0  agent, not finished   keep          repo/chat-waiting: open in Orca: agent, not finished
    20 KB        0 min            2         0  -                     keep          repo/untracked: 2 uncommitted
    20 KB        0 min            0         1  -                     keep          repo/detached-lost: 1 unpushed; HEAD is detached
     4 KB            ?            ?         ?  -                     keep          repo/not-git: not a git folder
```

A folder is kept if any of these holds:

- It has uncommitted changes, untracked files included, or commits on `HEAD` that are on no
  remote branch.
- git ignores something in it that is not plainly rebuildable. `rebuildable` in
  [facts.lyr](workspaces/facts.lyr) has the list, such as `node_modules`, `dist`, `.venv`
  and caches. `lib` at the top counts next to a `package.json`.
  Two generated files count too, but only with evidence, as below.
- Orca has a terminal open there, or an agent that has not finished, or one that finished
  less than 3 days ago.
- It has submodules checked out, or files that git was told not to compare
  (`assume-unchanged`, `skip-worktree`). It is a whole repository and no linked worktree.
- Something could not be found out: git or `du` failed, no remote branch is known, it is no
  git folder, or Orca gave no complete answer.

A folder whose only open thing is a chat that ended 3 days ago or more can go, and the row
says that the chat goes with it. A chat has ended if each word that Orca has for the state of
the agent says so, nobody stopped it, and it has no agents of its own. Any other word, such as
one for a question or a permission, keeps the folder. The time is the later one of
`updatedAt` of its agents and `lastActivityAt` of the worktree in `orca worktree ps --json`.
Without either one, or with one that is still to come, the folder stays. An agent that ended
its turn with a question in plain words counts as finished, since Orca says so.

[evidence.lyr](workspaces/evidence.lyr) looks for what shows that a build made a file:

- `index.js` at the top: there is a `src/index.ts`, and either `tsconfig.json` compiles `src`
  into the top folder, or the `build` script in `package.json` has `--file index.js`. The next
  build would write over a file made by hand there.
- `stats.html`: it has the title of a report of `rollup-plugin-visualizer`, and the
  `package.json` beside it has that plugin.

What it cannot see: "on a remote branch" is as of the last fetch, since a fetch would write.
Things can change after the look. Orca's paths are compared without regard to the case of A
to Z, but not between the two Unicode forms of é. Links, and repository folders whose name
starts with a point, are left out.

### What is proved and what is not

- **Proved:** `remove`, the value for "ok to remove", takes three numbers that are all 0: the
  uncommitted changes, the unpushed commits and the other reasons to keep. The row that says
  so needs that value. Code that leaves out the check of any of them does not build.
- **Not proved:** that the numbers are right. They come from git, and the code that reads
  its answers is only tested. Other code could also write `remove (0, 0, 0)` with made-up
  zeros. A private type inside the public one would prevent that, but this Lyren refuses it
  as `unsupported visibility`.
- **In the types:** [facts.lyr](workspaces/facts.lyr), [verdict.lyr](workspaces/verdict.lyr)
  and [table.lyr](workspaces/table.lyr) can neither run a program nor touch a file.
  [places.lyr](workspaces/places.lyr) and [evidence.lyr](workspaces/evidence.lyr) can only
  read files. `process` is in the types of
  [ask.lyr](workspaces/ask.lyr) and of `main` and `list_all`, which call it.
- **Not in the types:** `process` says that a program runs, and not which one or what it
  does. That the commands only read is a matter of reading `ask.lyr`, which is short for that
  reason. It exports no way to pass a command. But nothing stops `main` from importing
  `env.std.process` itself, as its type has the effect already.

git gets `--no-optional-locks`, no fsmonitor and no lazy fetch. A run over the test folders
left every file and time as it was.

### What it took

- `du` in 8 lanes took 3.3 seconds for 41 GB in 860,000 files, one after the other 12.3, and
  a walk in Lyren (`scan`) 6.8. So it calls `du`, which also gives the space on the disk and
  not the length of the files. The whole command takes about 7 seconds.
- A handler cannot answer an operation with `async`, so running programs at the same time
  rules out an effect of its own in place of `process`.
- Each place that waits for a program costs the generator much room. With one per question
  the program was over its limit of 524,288 bytes (N39), so there is one loop.
- Close to that limit the build ends with `Out of fuel after 50 billion steps` after 0.3
  seconds. The Unicode tables behind `text.nfc` were enough for that.
- A chain of about nine `with_argument` is over the limit on frame words (N39).
- A text inside a constructor, as in `some (told "")`, is no pattern for a borrowed value
  (N31). A guard is.

## What split found out about proofs

- `refine` takes constants only. A run-time limit works if it is a component of the
  refined value, as in `refine (u32, u32) (| (limit, used) -> used ≤ limit)`. A type
  with a parameter or a local `refine` is N31, `unsupported type`.
- `refine u32 (| n -> n ≤ limit)` is not enough. The guard `used + size ≤ limit` proves
  it for a sum that has wrapped: [wrap.lyr](split/trials/wrap.lyr) accepts 1000 +
  4294967295 as 999. State the condition without a sum, as `size ≤ limit - used` with
  `used ≤ limit`, and that guard is refused.
- Guards that prove the stronger condition: `size ≤ limit - used`, `checked.add`, or a
  sum of numbers that are known to be small.
- The type speaks of numbers and not of texts. A part is a range of the file here, so
  that its size is the length of what is printed. That the parts cover the file in order
  is tested and not proved.
- `(limit, 0)` is not proved if `limit` comes out of a pattern such as `ok limit`
  ([matched_zero.lyr](split/trials/matched_zero.lyr)). As a function input
  [it is](split/trials/input_zero.lyr).
- A single clause that opens a refined product passes `check` but is N38 in a native
  build ([native_pattern.lyr](split/trials/native_pattern.lyr)). A `let` that opens it
  [builds](split/trials/native_let.lyr).

## What did not work in Lyren

Found while writing [portusage](https://github.com/yamadashy/portusage) with Lyren `43bdbd16`:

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
