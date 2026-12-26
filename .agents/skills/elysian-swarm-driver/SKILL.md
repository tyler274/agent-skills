---
name: elysian-swarm-driver
description: Multi-repo swarm orchestration playbook for the ElyOS (Elysian-Realm) stack covering all 5 standalone repos and downstream nixos, Linear DAB-NNN traceability, the 4-tool formal verification gate (Verus, Loom, Kani, Lean 4), Miri leak-free checks, and strict signing/hygiene rules.
---

# Elysian-Realm (ElyOS) Swarm Driver

Playbook for coordinating parallel agent swarms across the **ElyOS (Elysian-Realm Operating System)** stack without duplicating PRs, dropping follow-ups, or regressing formal invariants.

## 1. Stack Repository Inventory

| Repository | Default Branch | Role |
| --- | --- | --- |
| `tyler274/elysian-realm` | `main` | Umbrella OS stack CLI, NixOS modules/packages, Book (`docs/book`), unified formal toolchain (`?dir=nix/formal-toolchain`), `elynix`, `elysian-cuda-vk`, `elysian-ai-copilot`, `elysian-proof-referee` |
| `tyler274/Elysia` | `master` | Pure-Rust kernel virtual workspace (`crates/kernel`, `crates/fs/*`, `crates/net/*`, `crates/drivers/*`, `crates/zfs/elysia-zfs`, `formal/{verus,lean}`) |
| `tyler274/PhiLia093` | `main` | `#![no_std]` UEFI bootloader (`x86_64-unknown-uefi`, `aarch64-unknown-uefi`), BLS/UKI/Secure Boot/TPM2, `memtest`, `formal/{verus,lean}` |
| `tyler274/ElyLD` | `main` | Parallel linker derived from Wild (`elyld`, `libelyld`, `elyld-hardening`, differential linker bench) |
| `tyler274/ElyMalloc` | `main3` | Hardened `MI_SECURE` allocator (`elymalloc-core`, `elymalloc-c`, `vma-core`, `vma-c`) |
| `tyler274/nixos` | `main` | Thin downstream host configuration (`cyrene.boot.usePhiLia093 = false` default) |

Always clone fresh ephemeral workspaces over **HTTPS** (`https://github.com/tyler274/<repo>.git`) onto the dedicated `agents` ZFS pool whenever `/agents/elysian/host` is mounted:

- **Clones:** `/agents/elysian/host/work/<track>` (fallback: `/tmp/<track>` only when `/agents/elysian/host` is absent).
- **Temp files:** `TMPDIR=/agents/elysian/host/tmp` (verifiers use `/agents/elysian/host/tmp/<verifier>-*`).
- **Cargo build cache:** `CARGO_TARGET_DIR=/agents/elysian/host/cache/target` (keep builds off `rpool/nixos/tmp`).
- **Nested sub-host VM disks:** `/agents/elysian/vms/` (`agents/elysian/vms` ZFS CoW clones; see `elysia-subhost-lab/SKILL.md`).
- **Shadow forge state:** `/agents/elysian/forge/` (`agents/elysian/forge` ZFS dataset with snapshot-on-push and fail-closed `findmnt` mount guard; see `irontomb-forge/SKILL.md`).
- **L1 sub-host remote dev:** Use the capability-scoped `elysian-subhost-mcp` bridge (`stdio`, `vsock`, or `/run/elysian-subhost/*.sock`) for Host Antigravity and Cyrene CI runner access into the L1 sub-host; never grant `CAP_HOST_STORAGE_MUTATE` or pass `/boot`, `/efi`, `/etc/nixos`, `/var/lib/sbctl`, `/dev/*`, or `/tmp/*` paths across the bridge.

### Shadow Dogfood Protocol (`DAB-1484` / `M29.4`)

While IronTomb and `elygit` run in shadow dogfood mode:

1. **Authoritative sources remain unchanged:** Linear, GitHub, and upstream C `git` are 100% authoritative.
2. **Hard-blocked outbound writes:** `shadow_mode = true` unconditionally blocks outbound writes back to Linear, GitHub, or upstream remotes at **both** the policy layer and the transport layer (even if a caller misconfigures `transport_outbound_enabled = true` or presents a valid HITL token).
3. **Dual-protocol MCP routing:** `elysian-acp-agent::dual_mcp` wires `irontomb-mcp` alongside `linear-mcp`. Reads are permitted on both; `ShadowWrite` is strictly confined to `irontomb-mcp`; cross-server tool spoofing is rejected fail closed.
4. **Redacted telemetry only:** Record latency, parity, and outbound-block counters through `elysian-dogfood-telemetry` (`MAX_TELEMETRY_EVENTS = 256`, `MAX_TELEMETRY_TEXT_BYTES = 4096`), which strips credentials, bearer tokens, API keys, sensitive `key=value` assignments, emails, NUL bytes, and control characters before storage.
5. **No `elygit-shadow` mutation:** `elygit-shadow` performs differential parity checks against upstream C `git` and never mutates authoritative refs.

Never modify protected host working copies under the user's code directory.

## 2. Tracking, Signing & PR Governance

- **Linear**: Team `DabneyMoe` (`DAB-NNN`, project `P-DAB-15`), GitHub Project V2 `#1`. Every branch and PR maps to a real `DAB-NNN` ticket before coding begins.
- **Branches & Titles**: Lowercase `dab-<nnn>-<slug>` branch names; `[DAB-<nnn>] <type>(<scope>): <subject>` PR titles.
- **Signatures & DCO**: Every commit must be SSH-signed with the Bitwarden ED25519 key (`git verify-commit HEAD` -> `Good "git" signature`) and carry DCO 1.1 `Signed-off-by: Tyler Port <4147075+tyler274@users.noreply.github.com>`.
- **Zero AI attribution**: Never add `Co-Authored-By:` AI trailers or "Generated with" lines in commits, code, or PR descriptions.
- **6 Canonical PR Sections**: `## Traceability`, `## Summary`, `## Verification`, `## Unverified`, `## Impact`, `## Safety` (plus unchecked `## Author readiness` checkbox for the human owner).
- **Closing Gate (`linear-pr-traceability` Section 6 - No Orphaned Follow-Ups)**: Before marking any `DAB-NNN` ticket `Done`, every gap listed under `## Unverified` must be owned by a distinct **open** Linear ticket `DAB-MMM != DAB-NNN` (no self-referential `[followup-required: DAB-NNN]` tags on closing PRs).

## 3. Mandatory 4-Tool Formal Verification & Concurrency Gate

Follow the `elysia-formal-concurrency` playbook whenever touching concurrency, lock-free state machines, unbounded invariants, parsers, or mathematical specifications:

1. **Verus** (unbounded `forall N` inductive invariants): `formal/verus/*.rs`, `snake_case` module names, zero `assume`/`admit`/`unsafe`, standalone **`fn main() {}`** (verify directly **without** `--crate-type=lib`). Register every new proof via a drop-in **`formal/proof-manifest.d/*.toml`** (`unbound=0`; do not edit shared `formal/proof-manifest.toml` concurrently). Always report results strictly as **`N verified (0 errors)`** plus the cumulative repo total (never legacy slash-zero notation).
2. **Loom DPOR** (required on any new/modified `Atomic*`, `Ordering::*`, lock-free queue/ring, IRQ-to-waker bridge, or concurrent refcount): `RUSTFLAGS="--cfg loom" LOOM_MAX_PREEMPTIONS=2 cargo test --release --target x86_64-unknown-linux-gnu -p <crate> --lib loom_tests`.
3. **Kani** (bounded bit-exact Rust model checking): `--solver cadical`, **zero `kani::assume`** in harnesses.
4. **Miri** (strict-provenance Tree Borrows **with leak detection enabled**): `MIRIFLAGS="-Zmiri-tree-borrows -Zmiri-strict-provenance" cargo +nightly miri test` (do not pass `-Zmiri-ignore-leaks`).
5. **Lean 4 `4.35.0` + `lean4export` NDJSON `3.1.0`**: Consume the unified flake `github:tyler274/elysian-realm?dir=nix/formal-toolchain` (zero `pkgs.elan`). Core Lean 4 only (no Mathlib, no `sorry`/`admit`/`axiom`/`unsafe`/`implemented_by`/`extern`; allowed axioms: `Classical.choice`, `Quot.sound`, `propext`). Never invoke `leanexport --version` (it blocks on stdin).
6. **Dual-target kernel unit tests (`Elysia`)**: Use `#[cfg_attr(target_os = "none", elysia_macros::ktest)]` and `#[cfg_attr(not(target_os = "none"), test)]` instead of bare `#[test]` so `aarch64-unknown-none-softfloat` and host `usertest` both stay green.

Also run `cargo fmt --all -- --check`, `cargo clippy --all-targets -- -D warnings`, `RUSTDOCFLAGS="-D warnings -D rustdoc::broken_intra_doc_links" cargo doc --no-deps`, TCB audit, and proof ratchet scripts wherever present.

## 4. Standing Repository Rules

- **Crates.io READMEs (`DAB-740`)**: Every publishable crate (`publish != false`) requires a crisp, accurate, zero-em-dash `README.md` and `readme = "README.md"` in its `Cargo.toml`.
- **Clean Naming (`DAB-741`)**: Zero stale legacy project names in docs, comments, code, or book chapters (preserve explicit upstream license/origin attribution only).
- **Formatting**: Zero Unicode em dashes (`U+2014`) in new/modified READMEs, docs, PRs, and skill files.
- **License**: Clean-room `MIT OR Apache-2.0` unless an upstream crate explicitly preserves a compatible license.
- **Book & Papers Sync**: Update the relevant chapter under `docs/book/src/` in `elysian-realm` (and run `mdbook build docs/book`) whenever a wave lands a major user-visible subsystem or architectural change.
- **Protected Paths & Defaults**: Never touch protected host checkouts, `/boot`, `/efi`, `/var/lib/sbctl`, physical block devices/pools/NVRAM, or `hosts/cyrene/default.nix`. Keep `cyrene.boot.usePhiLia093 = false` as the safe default until explicit bare-metal cutover.
- **Model Stability**: Respect user-chosen worker models (do not unilaterally switch models unless quota/error recovery requires it) and never ping canceled workers.
- **Merge Gate**: Independent verifier `VERIFIED PASS` + 100% green CI required before `@shepherd` squash-merges.
- **Performance Security Gate**: Every performance PR must satisfy the **Security-Invariant Preservation Gate for Performance Work** in `elysia-perf-profiling/SKILL.md` (Section 3) before verifier sign-off or merge (guard equivalence, happens-before + Loom DPOR proof for concurrent fast paths, bounded cache/pool eviction and ABA safety, complete overwrite/zeroization on buffer reuse, and targeted purple-team fast-path testing).

## 5. Parallel Swarm Loop

### Mandatory Quad-Pillar Wave Composition Rule

Every wave going forward must include all four pillars before dispatch (no pillar may be omitted):

1. **Feature / Linear Backlog tracks:** Roadmap and implementation deliverables tied to real `DAB-NNN` Linear tickets.
2. **Dedicated Purple-Team Audit track:** Safe, non-destructive verification inside authorized local sandboxes covering both core security surfaces and newly introduced fast paths, backed by 4-tool non-regression proofs (Verus, Loom DPOR, Kani, Miri Tree Borrows; see `elysia-kernel-redteam`).
3. **Independent Performance Profiling & Optimization track:** Real measured before/after benchmarks on representative workloads (with hardware vs virtualized context stated explicitly), strictly gated by the **Security-Invariant Preservation Gate for Performance Work** (`elysia-perf-profiling/SKILL.md`, Section 3) and 4-tool formal proofs.
4. **Dedicated Docs, Benchmarks, READMEs & Book Sync track (`DAB-586`):** Keep `docs/book/` chapters, `metrics-snapshot.md`, appendices, `README.md`, `ROADMAP.md`, and published benchmark tables current on every wave so documentation and published metrics never drift (run `mdbook build docs/book` when book sources change).

### Author-vs-Auditor Separation of Duties

Never allow the author of a PR to act as its sole security, performance, or
formal-proof auditor:

- **Independent Purple-Team agent:** Audits both core subsystems and pre-merge
  PR sweeps (negative inputs, boundary values, concurrency races, faulty/malicious
  hardware vectors) in separate disjoint test files or audit reports.
- **Independent Perf agent:** Measures before/after baselines on representative
  workloads (never self-graded by the optimization author) and enforces the
  Section 3 Security-Invariant Preservation Gate (`elysia-perf-profiling`).
- **Independent Verifier agent:** Re-runs tests, guards, and the 4-tool formal
  gate on the exact PR `HEAD` before `@shepherd` merges.
- **Wave-end Release discipline:** Cut GitHub Releases via the `elysian-release-guard`
  + OIDC Trusted Publishing workflow (`elysian-semver-release`); never run
  manual `cargo publish`.

### Execution Cycle

1. **Discover** open PRs, default branch SHAs, active `/agents/elysian/host/work/` (or fallback `/tmp/`) clones, and Linear milestones before assigning work.
2. **Partition** all four pillars into tracks with strictly disjoint file scopes (avoid concurrent edits to root `Cargo.{toml,lock}`, `flake.{nix,lock}`, `SUMMARY.md`, `formal/proof-manifest.toml`, and `scripts/tcb-unsafe-audit.sh` unless sequenced; use drop-in `formal/proof-manifest.d/*.toml`).
3. **Verify** every PR across all four pillars through an independent verifier agent who re-runs checks on the exact PR `HEAD` (plus independent Purple-Team and Perf sweeps on pre-merge PR batches).
4. **Land & Release** via `@shepherd` once verified and all CI checks pass, clean up ephemeral `/agents/elysian/host/work/` (or fallback `/tmp/`) workspaces and `target/` directories, cut monotonic wave-end GitHub Releases via OIDC Trusted Publishing (`elysian-semver-release`), and transition Linear tickets only after the Section 6 closing gate passes.
