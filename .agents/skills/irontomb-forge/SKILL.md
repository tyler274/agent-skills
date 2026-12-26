---
name: irontomb-forge
description: Operational playbook for the Shadow Dogfood Protocol across IronTomb, irontomb-mcp, elygit-shadow, and elysian-forge-* on /agents/elysian/forge, keeping Linear, GitHub, and upstream C git 100% authoritative while shadow_mode hard-blocks outbound writes at policy and transport layers.
---

# IronTomb Forge & Shadow Dogfood Protocol (`DAB-1484` / `M29.4`)

Playbook for running IronTomb, `irontomb-mcp`, `elygit-shadow`, and `elysian-forge-{git,mirror,ci}` in **Shadow Dogfood mode** without risking drift, accidental outbound writes, or secret leakage.

## 1. Authoritative Invariants

1. **Linear, GitHub, and upstream C `git` remain 100% authoritative.** Cutover is blocked until every exit gate in `tests/irontomb-elygit-cutover-gate.json` passes and the human owner signs off.
2. **Dual-layer `shadow_mode = true` hard block:**
   - **Policy layer:** refuses `AuthoritativeOutboundWrite` and forbids `ShadowWrite` targeting authoritative `linear-mcp` or upstream git remotes.
   - **Transport layer:** independently denies outbound authoritative writes whenever `shadow_mode = true` or `transport_outbound_enabled = false`, even when a caller presents a valid HITL approval token.
3. **Never mutate authoritative refs from `elygit-shadow`:** differential parity runs compare pure-Rust `elygit` results against upstream C `git` without writing to authoritative remotes or working copies.

## 2. Storage & Mount Guard

| Purpose | Required Path |
| --- | --- |
| Ephemeral git clones | `/agents/elysian/host/work/<track>` |
| Cargo build cache (`CARGO_TARGET_DIR`) | `/agents/elysian/host/cache/target` |
| Temp scratch (`TMPDIR`) | `/agents/elysian/host/tmp` |
| Shadow forge state | `/agents/elysian/forge/` (`agents/elysian/forge`) |

Verify `/agents/elysian/forge` is mounted via `findmnt` before starting forge services or running mirror drills. Never store forge data under `/tmp` or `rpool`, and never edit `/home/luluco/code/*`, `/etc/nixos`, `/boot`, `/var/lib/sbctl`, or physical host storage devices.

## 3. Dual-Protocol MCP Wiring (`linear-mcp` + `irontomb-mcp`)

Route ACP agent sessions through `crates/elysian-acp-agent/src/dual_mcp.rs`:

- `linear-mcp`: authoritative tracker (`Read` allowed; `AuthoritativeOutboundWrite` hard-blocked in `shadow_mode`, requires `CapSet` + single-use HITL `ApprovalToken` otherwise).
- `irontomb-mcp`: shadow tracker (`Read` and `ShadowWrite` allowed; cross-server tool spoofing rejected fail closed).
- All tool arguments are sanitized through `UntrustedText::sanitize` before forwarding.

## 4. Redacted Telemetry (`elysian-dogfood-telemetry`)

Collect dogfood parity, latency, and outbound-block metrics strictly via `crates/elysian-dogfood-telemetry`:

- `#![forbid(unsafe_code)]`, `#![warn(missing_docs)]`, zero external runtime deps.
- Bounded retention (`MAX_TELEMETRY_EVENTS = 256`) and bounded note length (`MAX_TELEMETRY_TEXT_BYTES = 4096`).
- Automatically strips NUL/control bytes and redacts known token prefixes (`github_pat_`, `ghp_`, `gho_`, `ghs_`, `ghu_`, `lin_api_`, `xoxb-`, `xoxp-`, `AIza`, `AKIA`, `sk-`, `Bearer `), sensitive `key=value`/`key: value` fields, long high-entropy tokens, and email addresses before storage.
- Never log raw API tokens, bearer credentials, cookies, access codes, or personal drive serials.

## 5. Verification & Formal Gates

Before opening any PR touching `irontomb-forge`, `elygit-shadow`, `dual_mcp`, or `elysian-dogfood-telemetry`:

- **Verus:** standalone `fn main() {}` under `formal/verus/*.rs` (verify without `--crate-type=lib`), zero escapes, registered via drop-in `formal/proof-manifest.d/*.toml` (`unbound=0`). Report strictly as `N verified (0 errors)` plus cumulative repo total.
- **Kani:** `--solver cadical`, zero `kani::assume`.
- **Loom DPOR:** `RUSTFLAGS="--cfg loom" LOOM_MAX_PREEMPTIONS=2 cargo test --release -- loom_` on every crate with `Atomic*` counters or latches.
- **Miri:** Tree Borrows strict-provenance with leak detection enabled (no `-Zmiri-ignore-leaks`).
- **Hygiene:** ED25519 SSH-signed DCO 1.1 commits, 6 canonical PR headings + unchecked `## Author readiness`, bare `Refs DAB-NNN`, zero em dashes (`U+2014`), zero stale legacy brands, zero AI attribution, zero GPL/CDDL source copied into `MIT OR Apache-2.0` crates.
