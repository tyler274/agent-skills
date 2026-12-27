"""Import checked-out, committed skill profiles into one or more Git roots."""

import argparse
import hashlib
import json
from pathlib import Path
import subprocess

SOURCE = Path(__file__).resolve().parent
LOCK = Path(".agents/agent-skills.lock")
SOURCE_URL = "https://github.com/tyler274/agent-skills"

PROFILES = {
    "core": (
        "linear-delivery",
        "pr-with-evidence",
    ),
    "elyos-kernel": (
        "elysia-formal-concurrency",
        "elysia-kernel-debugging",
        "elysia-kernel-redteam",
        "elysia-nested-vmm-debug",
        "elysia-perf-profiling",
        "elysia-time-travel-debug",
        "elysia-upstream-watch",
        "firecracker-kernel-debug",
        "linux-driver-porting-elysia",
        "rust-linux-kernel-dev",
    ),
    "elyos-boot": (
        "elysia-formal-concurrency",
        "firecracker-kernel-debug",
        "rust-uefi-secureboot-dev",
    ),
    "book-narration": (
        "elysian-book-narration",
        "linear-prompt-spec",
    ),
    "irontomb-forge": (
        "elysian-semver-release",
        "linear-delivery",
        "linear-pr-traceability",
        "linear-prompt-spec",
        "pr-with-evidence",
    ),
    "gamedev": (
        "ef-asset-pipeline-cleanroom",
        "ef-bevy-ux-and-visual-qa",
        "ef-formal-verification",
        "ef-hair-cloth-hosiery",
        "ef-mtg-rules-and-purple-team",
        "ef-pathtrace-neural-rendering",
        "ef-perf-memory-profiling",
    ),
}
PROFILES["elyos-full"] = tuple(
    sorted(
        {
            *PROFILES["core"],
            *PROFILES["elyos-kernel"],
            *PROFILES["elyos-boot"],
            "elyos-stack-driver",
            "elysian-cli-mcp-architecture",
            "elysian-semver-release",
            "elysian-swarm-driver",
            "linear-pr-traceability",
            "linear-prompt-spec",
        }
    )
)
PROFILES["gamedev-full"] = tuple(
    sorted(
        {
            *PROFILES["core"],
            "elysian-cli-mcp-architecture",
            "elysian-swarm-driver",
            "linear-pr-traceability",
            *PROFILES["gamedev"],
        }
    )
)

# Backwards-compatible default skill list.
SKILLS = PROFILES["core"]


def parse_profiles(raw_profiles):
    """Normalize repeatable or comma-separated profile selections."""
    if not raw_profiles:
        return ("core",)
    selected = []
    seen = set()
    for item in raw_profiles:
        for part in item.split(","):
            name = part.strip()
            if not name:
                continue
            if name not in PROFILES:
                valid = ", ".join(sorted(PROFILES))
                raise ValueError(f"Unknown profile {name!r} (valid: {valid})")
            if name not in seen:
                seen.add(name)
                selected.append(name)
    if not selected:
        return ("core",)
    return tuple(selected)


def resolve_skills(profiles):
    """Expand normalized profile names into a sorted, deduplicated skill tuple."""
    skills = set()
    for name in profiles:
        if name not in PROFILES:
            valid = ", ".join(sorted(PROFILES))
            raise ValueError(f"Unknown profile {name!r} (valid: {valid})")
        skills.update(PROFILES[name])
    return tuple(sorted(skills))


def source_files(profiles=("core",)):
    """Load selected profile SKILL.md blobs from committed HEAD and compute lock pin."""
    normalized = parse_profiles(profiles)
    skill_names = resolve_skills(normalized)

    def git(*args):
        return subprocess.check_output(["git", *args], cwd=SOURCE)

    revision = git("rev-parse", "HEAD").decode().strip()
    files = {}
    for name in skill_names:
        path = Path(".agents/skills") / name / "SKILL.md"
        data = git("show", f"{revision}:{path.as_posix()}")
        if not data.startswith(f"---\nname: {name}\ndescription: ".encode()):
            raise ValueError(f"Invalid skill header: {path}")
        files[path] = data
    pin = {
        "source": SOURCE_URL,
        "revision": revision,
        "profiles": list(normalized),
        "sha256": {str(p): hashlib.sha256(b).hexdigest() for p, b in files.items()},
    }
    return files, pin


def read_lock(root):
    lock = root / LOCK
    if not lock.exists():
        return {}
    return json.loads(lock.read_bytes())


def pending(root, files, pin):
    if not (root / ".git").exists() or root == SOURCE:
        raise ValueError(f"Expected a consumer Git root: {root}")
    for path in [LOCK, *files]:
        for part in [path, *path.parents]:
            if (root / part).is_symlink():
                raise ValueError(f"Refusing symlink: {root / part}")
    lock = root / LOCK
    previous = read_lock(root)
    if previous and previous.get("source") != pin["source"]:
        raise ValueError(f"Unexpected source: {lock}")
    updates = {}
    for path, data in files.items():
        dest = root / path
        if dest.exists():
            current = dest.read_bytes()
            if current == data:
                continue
            expected = previous.get("sha256", {}).get(str(path))
            if hashlib.sha256(current).hexdigest() != expected:
                raise ValueError(f"Local changes or name collision: {dest}")
        updates[dest] = data
    if pin != previous:
        updates[lock] = (json.dumps(pin, indent=2) + "\n").encode()
    return updates


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true", help="report drift without writing")
    parser.add_argument(
        "--profile",
        action="append",
        dest="profiles",
        metavar="NAME",
        help="composable profile bundle (repeatable or comma-separated; default: core)",
    )
    parser.add_argument(
        "--list-profiles",
        action="store_true",
        help="list available skill profiles and exit",
    )
    parser.add_argument("roots", nargs="*", type=Path)
    args = parser.parse_args(argv)

    if args.list_profiles:
        for name in sorted(PROFILES):
            print(f"{name}: {', '.join(PROFILES[name])}")
        return 0

    if not args.roots:
        parser.error("the following arguments are required: roots")

    try:
        explicit_profiles = parse_profiles(args.profiles) if args.profiles else None
        cache = {}
        updates = {}
        revisions = set()
        for raw_root in args.roots:
            root = raw_root.resolve()
            if explicit_profiles is not None:
                profiles = explicit_profiles
            else:
                previous = read_lock(root) if (root / ".git").exists() and not (root / LOCK).is_symlink() else {}
                prev_profiles = previous.get("profiles")
                profiles = parse_profiles(prev_profiles) if prev_profiles else ("core",)
            if profiles not in cache:
                cache[profiles] = source_files(profiles)
            files, pin = cache[profiles]
            revisions.add(pin["revision"])
            updates.update(pending(root, files, pin))
        for path, data in updates.items():
            print(path)
            if not args.check:
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_bytes(data)
    except (ValueError, OSError, subprocess.CalledProcessError) as error:
        parser.error(str(error))
    rev = next(iter(revisions))
    print(f"{rev}: {len(updates)} changed files")
    return int(args.check and bool(updates))


if __name__ == "__main__":
    raise SystemExit(main())
