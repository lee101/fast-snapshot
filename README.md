# fast-snapshot

Reuse Rust incremental builds across Git worktrees. Each worktree gets its
own executable, but Cargo sees one stable source path and one build cache.
This is an experimental development tool for small, trusted, single-binary
projects, not a compiler patch or a replacement for release builds.

## Try it

Requires macOS or Linux, Git, Python 3.11+, rustup and a nightly toolchain
with the Cranelift backend. Tested on Apple silicon.

```sh
git clone https://github.com/lee101/fast-snapshot.git
export PATH="$PWD/fast-snapshot:$PATH"
rustup toolchain install nightly --profile minimal
rustup component add rustc-codegen-cranelift-preview --toolchain nightly

cd /path/to/your/rust/repository
cargo +nightly fetch --locked
fast-snapshot check
fast-snapshot build
```

Run from the Git root. On success, the executable is at
`target/fast-snapshot/debug/<package-name>`. A failed build leaves the
last successful executable in place. Check the exit status before running it.

## How it works

1. Take an exclusive lock in the repository's common Git directory.
2. Stage the package at a fixed path. Compare bytes, not timestamps. Reuse
   identical staged files by hard link, copy changes and drop deleted files.
3. Run frozen nightly Cargo with Cranelift and debug symbols disabled.
4. For builds, atomically publish a copy of the executable in the requesting
   worktree. Release the lock so the next worktree can reuse compiler state.

Concurrent requests queue. Don't edit files during staging. The last source
snapshot and build cache stay in `fast-snapshot-v1` under
`git rev-parse --git-common-dir`. To reclaim space, remove only that
subdirectory while no builds are running. There is no automatic eviction.

## Limitations

Use only with mutually trusted worktrees. The runner copies `Cargo.toml`,
`Cargo.lock` and all of `src/`, including ignored files. Keep secrets out
of these paths. It also stages the specific runtime inputs needed by the
two benchmark projects. Other external inputs are not copied.

Use normal Cargo for workspaces, multiple binaries, build scripts, path
dependencies, symlinks, local Cargo configuration, code that depends on its
checkout path, testing and release builds. Not all unsupported cases are
detected. Compiler diagnostics may refer to the staged copy; edit the original.

## Measurements

One Apple M4 run on [rust2blood](https://github.com/lee101/rust2blood)
with a different CLI help string in each fresh worktree:

| Worktree | Stable Cargo, isolated target | Warm fast-snapshot |
| --- | ---: | ---: |
| 1 | 26.532 s | 5.564 s |
| 2 | 35.619 s | 4.106 s |
| 3 | 55.532 s | 10.520 s |

Median paired speedup: **5.28x**. Including an additional 11.157 s seed
build, the three requests took 31.347 s versus 117.683 s (**3.75x**).
The machine was under variable load. This compares whole workflows with
different caches, compiler backends and debug settings, not cold compiler
performance. The benchmark verifies each binary's help output.
For a tiny dependency-free smoke fixture, staging overhead outweighed reuse:
the same harness measured 0.73x median speedup (a slowdown).

## Test and benchmark

```sh
# From this checkout; the test uses a temporary dependency-free project.
python3 test_snapshot.py

# Optional: use a sibling checkout and prefetch its locked dependencies.
git clone --depth 1 https://github.com/lee101/rust2blood.git ../rust2blood
cargo +stable fetch --locked --manifest-path ../rust2blood/Cargo.toml
python3 worktree-bench.py build rust2blood
```

The test covers equal-size edits with identical timestamps, concurrent
requests, worktree isolation and a deleted module. The benchmark also
accepts `check` instead of `build`, and `rust-to-mojo` as a sibling fixture.

## License

[MIT](LICENSE)
