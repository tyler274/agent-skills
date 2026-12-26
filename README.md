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
