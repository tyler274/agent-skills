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
        return result

    def test_install_check_and_repeat(self):
        self.run_sync("--check", code=1)
        self.assertFalse(self.lock.exists())
        self.run_sync()
        self.run_sync("--check")
        self.assertEqual(len(list(self.root.glob(".agents/skills/*/SKILL.md"))), 2)
        self.run_sync()
        lock = json.loads(self.lock.read_bytes())
        self.assertEqual(lock, sync.source_files()[1])
        self.assertEqual(lock["profiles"], ["core"])

    def test_list_profiles_and_all_skills_valid(self):
        result = subprocess.run(
            [sys.executable, sync.__file__, "--list-profiles"],
            capture_output=True, text=True,
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        for name in (
            "core",
            "elyos-kernel",
            "elyos-boot",
            "elyos-full",
            "gamedev",
            "gamedev-full",
            "book-narration",
            "irontomb-forge",
        ):
            self.assertIn(f"{name}:", result.stdout)
        all_profiles = tuple(sync.PROFILES.keys())
        files, pin = sync.source_files(all_profiles)
        self.assertEqual(len(files), 27)
        self.assertEqual(len(pin["sha256"]), 27)

    def test_three_layer_profile_isolation_and_shared_core(self):
        elyos_full = set(sync.resolve_skills(("elyos-full",)))
        gamedev = set(sync.resolve_skills(("gamedev",)))
        gamedev_full = set(sync.resolve_skills(("gamedev-full",)))

        expected_gamedev = {
            "ef-asset-pipeline-cleanroom",
            "ef-bevy-ux-and-visual-qa",
            "ef-formal-verification",
            "ef-hair-cloth-hosiery",
            "ef-mtg-rules-and-purple-team",
            "ef-pathtrace-neural-rendering",
            "ef-perf-memory-profiling",
        }
        self.assertEqual(gamedev, expected_gamedev)
        self.assertTrue(expected_gamedev.issubset(gamedev_full))

        # Both full profiles include Layer 1 shared orchestration and CLI/MCP skills.
        shared_layer1 = {"elysian-swarm-driver", "elysian-cli-mcp-architecture"}
        self.assertTrue(shared_layer1.issubset(elyos_full))
        self.assertTrue(shared_layer1.issubset(gamedev_full))

        # Zero game bleed into elyos-full.
        self.assertEqual([s for s in elyos_full if s.startswith("ef-")], [])

        # Zero OS-only bleed into gamedev-full.
        os_only_exact = {
            "elyos-stack-driver",
            "firecracker-kernel-debug",
            "linux-driver-porting-elysia",
            "rust-linux-kernel-dev",
            "rust-uefi-secureboot-dev",
        }
        self.assertEqual(gamedev_full & os_only_exact, set())
        self.assertEqual([s for s in gamedev_full if s.startswith("elysia-")], [])

        # Verify gamedev-full installs cleanly into a consumer repo.
        self.run_sync("--profile", "gamedev-full")
        installed = {p.parent.name for p in self.root.glob(".agents/skills/*/SKILL.md")}
        self.assertEqual(installed, gamedev_full)

    def test_composable_profiles_and_lock_reuse(self):
        self.run_sync("--profile", "elyos-boot", "--profile", "book-narration")
        installed = sorted(p.parent.name for p in self.root.glob(".agents/skills/*/SKILL.md"))
        expected = sorted(sync.resolve_skills(("elyos-boot", "book-narration")))
        self.assertEqual(installed, expected)
        lock = json.loads(self.lock.read_bytes())
        self.assertEqual(lock["profiles"], ["elyos-boot", "book-narration"])
        # Re-running --check without --profile reuses recorded lockfile profiles.
        self.run_sync("--check")

    def test_comma_separated_and_unknown_profile(self):
        self.run_sync("--profile", "core,irontomb-forge")
        lock = json.loads(self.lock.read_bytes())
        self.assertEqual(lock["profiles"], ["core", "irontomb-forge"])
        self.assertTrue((self.root / ".agents/skills/linear-prompt-spec/SKILL.md").exists())
        self.run_sync("--profile", "nonexistent-profile", code=2)

    def test_upgrade_legacy_lock_without_profiles_preserves_other_skills(self):
        old = b"previous revision"
        self.skill.parent.mkdir(parents=True)
        self.skill.write_bytes(old)
        local = self.root / ".agents/skills/custom/SKILL.md"
        local.parent.mkdir()
        local.write_text("custom")
        pin = sync.source_files()[1]
        pin.pop("profiles")
        pin["revision"] = "0" * 40
        pin["sha256"][str(self.skill.relative_to(self.root))] = hashlib.sha256(old).hexdigest()
        self.lock.write_text(json.dumps(pin))
        self.run_sync()
        self.run_sync("--check")
        self.assertEqual(local.read_text(), "custom")
        self.assertNotEqual(self.skill.read_bytes(), old)
        self.assertEqual(json.loads(self.lock.read_bytes())["profiles"], ["core"])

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
