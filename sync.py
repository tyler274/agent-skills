"""Import the checked-out, committed skill revision into one or more Git roots."""

import argparse
import hashlib
import json
from pathlib import Path
import subprocess

SOURCE = Path(__file__).resolve().parent
SKILLS = ("linear-delivery", "pr-with-evidence")
LOCK = Path(".agents/agent-skills.lock")


def source_files():
    def git(*args):
        return subprocess.check_output(["git", *args], cwd=SOURCE)

    revision = git("rev-parse", "HEAD").decode().strip()
    files = {}
    for name in SKILLS:
        path = Path(".agents/skills") / name / "SKILL.md"
        data = git("show", f"{revision}:{path.as_posix()}")
        if not data.startswith(f"---\nname: {name}\ndescription: ".encode()):
            raise ValueError(f"Invalid skill header: {path}")
        files[path] = data
    pin = {
        "source": "https://github.com/tyler274/agent-skills",
        "revision": revision,
        "sha256": {str(p): hashlib.sha256(b).hexdigest() for p, b in files.items()},
    }
    return files, pin


def pending(root, files, pin):
    if not (root / ".git").exists() or root == SOURCE:
        raise ValueError(f"Expected a consumer Git root: {root}")
    for path in [LOCK, *files]:
        for part in [path, *path.parents]:
            if (root / part).is_symlink():
                raise ValueError(f"Refusing symlink: {root / part}")
    lock = root / LOCK
    previous = json.loads(lock.read_bytes()) if lock.exists() else {}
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


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true", help="report drift without writing")
    parser.add_argument("roots", nargs="+", type=Path)
    args = parser.parse_args()
    try:
        files, pin = source_files()
        updates = {}
        for root in args.roots:
            updates.update(pending(root.resolve(), files, pin))
        for path, data in updates.items():
            print(path)
            if not args.check:
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_bytes(data)
    except (ValueError, OSError, subprocess.CalledProcessError) as error:
        parser.error(str(error))
    print(f"{pin['revision']}: {len(updates)} changed files")
    return int(args.check and bool(updates))


if __name__ == "__main__":
    raise SystemExit(main())
