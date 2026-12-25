---
name: elysia-kernel-redteam
description: Authorized purple-team exploit-mitigation verification and regression workflow for Elysia inside local Firecracker, QEMU, and OVMF sandboxes.
---

# Elysia Kernel Red-Team & Purple-Team Playbook

Scope: **authorized local `elysian-realm` sandboxes only** (`elysian-redteam`, `elysian-firecracker`, `elysian-qemu-debug`, `elysian-isolation-audit`). Never run probes against external hosts or bare-metal NVRAM.

## Key Mitigation Suites

- **Memory & usercopy:** canonical/kernel-pointer `EFAULT`, `iovec` overflow `EINVAL`, `NX` and guard-page isolation, `memfd_seal`, `memfd_secret(2)` direct-map teardown, zero-fill hygiene.
- **Process & IPC isolation:** `pr_set_dumpable` / `ptrace` / `process_vm_readv` isolation, Capsicum `FdRights`, Landlock inheritance, `seccomp` / `io_uring` cBPF filtering, `futex` alignment checks.
- **Information-leak scrubbing:** `kptr_restrict` on `/proc/kallsyms`, `dmesg`/syslog, and `/proc/<pid>/maps`, plus speculation-control status checks.
- **Container escape & archive safety:** `am-i-isolated` escape self-checks and `cve-tarmageddon` traversal/link/PAX-desync regression vectors.
- **Performance fast-path audit:** Exercise newly added hot paths, pool/cache caps, overflow guards, concurrent init latches, and in-place buffer reuse paths required by the **Security-Invariant Preservation Gate for Performance Work** (`elysia-perf-profiling/SKILL.md`, Section 3).

## Wave Cadence (Quad-Pillar Rule)

Under the mandatory **Quad-Pillar Wave Composition Rule** (`elysian-swarm-driver/SKILL.md`, Section 5), every wave schedules a **dedicated purple-team audit track** alongside its feature/backlog, independent performance, and docs/benchmarks/READMEs/book sync (`DAB-586`) tracks:

- Scope audits to safe, non-destructive verification inside authorized local sandboxes (`elysian-redteam`, `elysian-firecracker`, `elysian-qemu-debug`, `elysian-isolation-audit`).
- Cover both core security surfaces and fast paths introduced during the wave (negative inputs, boundary values, concurrency races, and pool/cache caps).
- Pair every fix with 4-tool non-regression proofs (Verus, Loom DPOR, Kani with zero `kani::assume`, and Miri Tree Borrows with leak detection enabled) and keep file scopes disjoint from sibling wave tracks.
