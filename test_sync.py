import hashlib
import json
import sys
from pathlib import Path
import subprocess
import tempfile
import unittest

import sync


class ImportTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        subprocess.run(["git", "init", "-q", self.root], check=True)
        self.skill = self.root / ".agents/skills/linear-delivery/SKILL.md"
        self.lock = self.root / sync.LOCK

    def run_sync(self, *args, code=0):
        result = subprocess.run(
            [sys.executable, sync.__file__, *args, self.root],
            capture_output=True, text=True,
        )
        self.assertEqual(result.returncode, code, result.stderr)

    def test_install_check_and_repeat(self):
        self.run_sync("--check", code=1)
        self.assertFalse(self.lock.exists())
        self.run_sync()
        self.run_sync("--check")
        self.assertEqual(len(list(self.root.glob(".agents/skills/*/SKILL.md"))), 2)
        self.run_sync()
        self.assertEqual(json.loads(self.lock.read_bytes()), sync.source_files()[1])

    def test_upgrade_preserves_other_skills(self):
        old = b"previous revision"
        self.skill.parent.mkdir(parents=True)
        self.skill.write_bytes(old)
        local = self.root / ".agents/skills/custom/SKILL.md"
        local.parent.mkdir()
        local.write_text("custom")
        pin = sync.source_files()[1]
        pin["revision"] = "0" * 40
        pin["sha256"][str(self.skill.relative_to(self.root))] = hashlib.sha256(old).hexdigest()
        self.lock.write_text(json.dumps(pin))
        self.run_sync()
        self.run_sync("--check")
        self.assertEqual(local.read_text(), "custom")
        self.assertNotEqual(self.skill.read_bytes(), old)

    def test_local_edit_stops_all_imports(self):
        self.run_sync()
        self.skill.write_text("local edit")
        other = self.root / "other"
        subprocess.run(["git", "init", "-q", other], check=True)
        self.run_sync(other, code=2)
        self.assertFalse((other / sync.LOCK).exists())
        self.assertEqual(self.skill.read_text(), "local edit")

    def test_name_collision(self):
        self.skill.parent.mkdir(parents=True)
        self.skill.write_text("unrelated")
        self.run_sync(code=2)
        self.assertFalse(self.lock.exists())

    def test_redirected_directory(self):
        (self.root / ".agents").symlink_to(self.root)
        self.run_sync(code=2)
        self.assertFalse((self.root / "skills").exists())
