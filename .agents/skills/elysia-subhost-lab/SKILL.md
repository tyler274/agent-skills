---
name: elysia-subhost-lab
description: Operational playbook for the L1 Elysian nested sub-host VM lab on Cyrene, covering strict /agents/elysian/{host,vms} storage isolation, ZFS CoW VM cloning, elysian-subhost-mcp capability-scoped stdio/vsock/UDS transport, and L0->L1->L2 fault-lab workflows.
---

# Elysia L1 Sub-Host Lab (`DAB-1477` / `M28.3`)

Run risky kernel, bootloader, filesystem, and nested hypervisor experiments inside an isolated L1 Elysian sub-host VM on Cyrene instead of touching the L0 host or `rpool`.

## 1. Strict Storage Isolation Policy

Keep **all** ephemeral clones, build caches, temp directories, and VM disk images off `rpool` and `/tmp` whenever `/agents/elysian/host` is mounted:

| Purpose | Required Path |
| --- | --- |
| Ephemeral git clones | `/agents/elysian/host/work/<track>` |
| Cargo build cache (`CARGO_TARGET_DIR`) | `/agents/elysian/host/cache/target` |
| Temp scratch (`TMPDIR`) | `/agents/elysian/host/tmp` |
| Verifier scratch | `/agents/elysian/host/tmp/<verifier>-*` |
| L1 / L2 VM disk images and ZFS CoW clones | `/agents/elysian/vms/` (`agents/elysian/vms`) |
| Bridge Unix domain sockets | `/run/elysian-subhost/*.sock` (`<= 107` bytes) |

Never create new clones, `CARGO_TARGET_DIR`s, or `.img` fixtures under `/tmp`. Never touch `/home/luluco/code/*`, `/etc/nixos`, `/boot`, `/efi`, `/var/lib/sbctl`, or physical host storage devices (`/dev/sd*`, `/dev/nvme*`).

## 2. Host-to-L1 MCP Bridge (`elysian-subhost-mcp`)

Use `crates/elysian-subhost-mcp` to bridge Host Antigravity or Cyrene CI runners into the L1 sub-host:

- **Transports**:
  - `stdio`: local Antigravity MCP launch over inherited pipes.
  - `vsock`: guest CIDs `3..u32::MAX-1` only (rejects `0`, `1`, `2`, `u32::MAX`) and non-privileged ports `1024..=65535`.
  - `UnixSocket`: strictly confined to `/run/elysian-subhost/` with no `..` traversal or NUL bytes.
- **Framing**: 4-byte big-endian length prefix, `1..=65_536` byte payload cap (`MAX_FRAME_BYTES`).
- **Authentication & Replay Protection**:
  - Bearer token length `32..=128` bytes verified in constant time (`ct_eq_bytes`).
  - Strict monotonic nonces (`0` and `u64::MAX` always rejected; replays/rollbacks denied).
  - Absorbing lock-free `BridgeKillSwitch` (`MAX_CONCURRENT_SESSIONS = 16`). Once tripped, all subsequent calls fail closed.
- **Least-Privilege Roles**:
  - `HostAntigravity`: status, console tail, QMP query, ZFS CoW snapshot management, scoped workspace R/W, build exec, VM lifecycle, and lab fault injection.
  - `CyreneCiRunner`: status, console tail, QMP query, ZFS CoW snapshot management, read-only workspace access, build exec, and VM lifecycle (no arbitrary writes or fault injection).
  - `LocalSubhostAgent`: status, console tail, scoped workspace R/W, and build exec only (no host-side snapshot management or VM lifecycle).
  - `Anonymous`: always rejected.
  - `CAP_HOST_STORAGE_MUTATE` (`1 << 63`): permanently forbidden for every principal.

## 3. Standard Remote Dev Loop

1. Verify `/agents/elysian/host` and `/agents/elysian/vms` are mounted via `findmnt` before cloning or launching a VM.
2. Create or clone a disposable L1 ZFS CoW dataset under `agents/elysian/vms/` (never run experiments against the golden base snapshot).
3. Query `subhost.nested_caps` over the MCP bridge; this composes directly with `elysian-nested-virt-oracle::negotiate_l2_caps` and fails closed on MMIO all-ones poison (`0xFFFF_FFFF_FFFF_FFFF`).
4. Run `cargo test`, `verus`, `kani`, `loom`, and `miri` jobs inside the L1 sub-host with `subhost.run_cargo_check` and inspect serial logs with `subhost.console_tail`.
5. On any fault-injection test, capture diagnostics, trip or stop cleanly, and roll back the disposable ZFS CoW clone under `agents/elysian/vms/`.
6. Tag any step requiring physical bare-metal peripherals as `[hardware-blocked: DAB-638]` rather than fabricating pass results.

## 4. Shadow Dogfood Protocol (`DAB-1484` / `M29.4`)

When running IronTomb or `elygit-shadow` experiments alongside the L1 sub-host lab:

- Keep shadow forge state strictly under `/agents/elysian/forge/` (verified mounted with `findmnt`); never place forge state under `/tmp` or `rpool`.
- Linear, GitHub, and upstream C `git` remain 100% authoritative. Keep `shadow_mode = true` so outbound writes are hard-blocked at both policy and transport layers.
- Connect agents via dual-protocol MCP (`linear-mcp` authoritative + `irontomb-mcp` shadow) through `elysian-acp-agent::dual_mcp`, ensuring `ShadowWrite` operations target `irontomb-mcp` exclusively.
- Emit operation latency, parity, and outbound-block telemetry exclusively through `elysian-dogfood-telemetry`, which strips tokens, API keys, credentials, emails, and control bytes prior to retention.
- See `.agents/skills/irontomb-forge/SKILL.md` for the complete IronTomb and `elygit-shadow` operational checklist.

## 5. Security Boundaries

- Do not copy GPL or CDDL source code into `MIT OR Apache-2.0` crates.
- Do not store bearer tokens, private keys, access codes, or personal drive serials in git, fixtures, or logs.
- Always pair bridge changes with standalone Verus (`fn main() {}`, zero escapes, `formal/proof-manifest.d/*.toml`), Kani (zero `kani::assume`), Loom DPOR, and Miri Tree Borrows leak-ON checks.
