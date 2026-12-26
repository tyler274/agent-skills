# Shared agent skills

Canonical cross-project and Elysian Realm skills live under `.agents/skills/` and are synced into consumer repositories in composable `--profile` bundles via `sync.py`. Keep repo-specific build commands, hardware notes, and PR templates in the consumer repository.

## Profiles

Run `python3 sync.py --list-profiles` to inspect every bundle:

| Profile | Skills |
| --- | --- |
| `core` (default) | `linear-delivery`, `pr-with-evidence` |
| `elyos-kernel` | `elysia-formal-concurrency`, `elysia-kernel-debugging`, `elysia-kernel-redteam`, `elysia-nested-vmm-debug`, `elysia-perf-profiling`, `elysia-time-travel-debug`, `elysia-upstream-watch`, `firecracker-kernel-debug`, `linux-driver-porting-elysia`, `rust-linux-kernel-dev` |
| `elyos-boot` | `elysia-formal-concurrency`, `firecracker-kernel-debug`, `rust-uefi-secureboot-dev` |
| `elyos-full` | `core` + `elyos-kernel` + `elyos-boot` + `elysian-semver-release`, `elysian-swarm-driver`, `linear-pr-traceability`, `linear-prompt-spec` |
| `book-narration` | `elysian-book-narration`, `linear-prompt-spec` |
| `irontomb-forge` | `linear-delivery`, `pr-with-evidence`, `linear-pr-traceability`, `linear-prompt-spec`, `elysian-semver-release` |

`--profile` is repeatable or comma-separated (for example `--profile elyos-full --profile book-narration` or `--profile core,book-narration`). Omitting `--profile` defaults to `core` on new consumers, keeping default behavior backward-compatible with `linear-delivery` and `pr-with-evidence`, and reuses the recorded `profiles` list on existing lockfiles.

## Import or update

Use Git and Python 3.10 or newer. Check out a reviewed commit of this repository. Review `sync.py` before running it. Use a feature branch in each consumer.

```sh
git switch --detach <reviewed-commit>
python3 sync.py ../voice-lab ../DabneyMoeWebsite
python3 sync.py --profile elyos-full --profile book-narration ../elysian-realm
python3 sync.py --check ../voice-lab ../elysian-realm
```

The importer reads skills from committed `HEAD`, not uncommitted edits. Commit the ordinary `.agents/skills/` files and `.agents/agent-skills.lock` together via each project's PR. A plain clone includes the synced skills without network access or a submodule checkout. The lockfile records `source`, `revision`, active `profiles`, and per-file `sha256` digests.

`--check` returns 0 for a match, 1 for drift and 2 for a conflict or error. To reproduce a consumer's version, check out the `revision` from its lock and run the check. A local edit, name collision, or symlink stops the import before any project is updated. Resolve differences upstream rather than editing generated copies. To roll back, import a previously reviewed revision through another PR.

Run `python3 -B -m unittest -v` after committing changes to the skills. The tests use temporary Git roots and do not push or contact Linear.

## Stack Status, Unsafe-Code Ratchet & Roadmap (`M23`-`M27`)

Live snapshot synced across all 8 ElyOS stack repositories (`DAB-1453`, baseline `elysian-realm/formal/unsafe-ratchet.json` at `a31c3fe2`):

| Repository | Release / Pin | Subcrate READMEs | `#![forbid(unsafe_code)]` | Unsafe Lines | Missing `SAFETY:` |
| --- | --- | ---: | ---: | ---: | ---: |
| [`Elysia`](https://github.com/tyler274/Elysia) | `master` | `134/134` | `120/134` | `11,242` | `844` |
| [`elysian-realm`](https://github.com/tyler274/elysian-realm) | `main` | `77/77` | `71/77` | `4,371` | `230` |
| [`PhiLia093`](https://github.com/tyler274/PhiLia093) | `v0.1.0-alpha.4` | `17/17` | `13/17` | `466` | `8` |
| [`ElyLD`](https://github.com/tyler274/ElyLD) | `v1.1.3` | `22/22` | `13/22` | `283` | `80` |
| [`ElyMalloc`](https://github.com/tyler274/ElyMalloc) | `v3.8.3` | `13/13` | `1/12` | `16,676` | `1,307` |

*(Companion repos: [`nixos`](https://github.com/tyler274/nixos), [`agent-skills`](https://github.com/tyler274/agent-skills), and [`irontomb`](https://github.com/tyler274/irontomb). Note `ElyMalloc`'s `unsafe-ratchet.json` baseline covers `12` audited crates; all `13` workspace subcrate `Cargo.toml` manifests carry a `README.md`.)*

### 4-Filesystem Matrix (`Elysia`)

| Filesystem | License | Status |
| --- | --- | --- |
| `elysia-zfs` | `MIT OR Apache-2.0` | Primary RW root/data filesystem |
| `fs-xfs` | `MIT OR Apache-2.0` | Active (RW v5 promotion tracked in Wave 76A) |
| `fs-f2fs` | `MIT OR Apache-2.0` | Staged in Wave 77A (`Elysia#175`) |
| `fs-bcachefs` | `MIT OR Apache-2.0` (clean-room; `bcachefs-tools` standalone `GPL-2.0-only`) | Planned in Wave 78A (`DAB-1393`) |

### Milestones (`M23`-`M27`)

- Tracked on the [Elysian Realm Public Roadmap (Project #1)](https://github.com/users/tyler274/projects/1):
  - **`M23`**: Self-hosting fixpoint & multi-host zero-touch redeploy
  - **`M24`**: Cross-vendor CUDA-over-Vulkan AI & GPU conformance
  - **`M25`**: 4-filesystem parity, `xfstests`, and cross-pollination (`elysia-zfs`, `fs-xfs`, `fs-f2fs`, `fs-bcachefs`)
  - **`M26`**: Stack-wide unsafe-code burn-down (`elysia-ostd` hoisting) & continuous ratchets
  - **`M27`**: Pure-Rust forge (`irontomb`/`elygit`), desktop agents (`Skydive`/`Zed`/`ungate`), and Living Book / Whispersync narration
