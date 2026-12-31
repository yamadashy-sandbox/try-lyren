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
| [portusage](portusage/README.md) | What runs on each listening TCP port of this Mac, with a newer Lyren | yes | no | yes | 1,640 | 1,439 KB |

A build takes 0.1 to 0.3 seconds. Code lines leave out comments and blank lines.

```sh
lyr=$(cat PATH_TO_LYREN/.work/boot-path)
$lyr build scan/scan.lyr --out .work/scan
.work/scan .
$lyr run blueprint/blueprint.lyr -- blueprint/sample.txt
$lyr run --host dry-run/plan.run dry-run/dry_run.lyr
$lyr run split/split.lyr -- 12 split/sample.txt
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
