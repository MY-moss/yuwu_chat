"""Synthetic index and filename tests; never read runtime data or old commits."""
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from check_tracked_paths import audit, classify


class TrackedPathTests(unittest.TestCase):
    def test_known_path_classes(self):
        for name in (
            "src/backend/rpg_sessions.json", "a/USAGE_LOG.JSON.old",
            "a/world_ratings.json", "a/world_submissions.json", "feedback.json",
            "a/instance/other", "folder/.env.local", ".secret_key", "prod.secret_key",
            "nested/test.DB-wal", "snapshot.sqlite3-shm", "app.LOG.1.gz",
            "release/anything.txt", "dist/whatever.zip", "x.exe.sessionfix.bak",
            "folder/worldbooks.json", "agents.json", "renamed-backup.bak", ".tavern-tmp-abcd",
        ):
            with self.subTest(name=name):
                self.assertIsNotNone(classify(name))
        for name in (
            "src/backend/agents.json", "src/backend/worldbooks.json",
            "src/backend/static/feedback.js", "src/backend/CHANGELOG.json",
            "scripts/package_release.py", "src/backend/models.py", "README.md",
        ):
            with self.subTest(name=name):
                self.assertIsNone(classify(name))

    def test_index_from_nested_folder_detects_force_added_ignored_file(self):
        with tempfile.TemporaryDirectory() as temp:
            repo = Path(temp)
            git = ["git", "-C", str(repo)]
            subprocess.run([*git, "init", "-q"], check=True)
            (repo / ".gitignore").write_text("*.db\n", encoding="utf-8")
            folder = repo / "sub"
            folder.mkdir()
            (repo / "sample space.db").write_bytes(b"synthetic fixture")
            (folder / "note.txt").write_text("ordinary", encoding="utf-8")
            subprocess.run([*git, "add", "."], check=True)
            self.assertEqual(audit(folder), [])
            subprocess.run([*git, "add", "-f", "--", "sample space.db"], check=True)
            self.assertEqual(audit(folder), [("sample space.db", "database or sidecar")])
            subprocess.run([*git, "rm", "--cached", "-q", "--", "sample space.db"], check=True)
            self.assertEqual(audit(folder), [])

    def test_old_mirror_requires_matching_staged_seed(self):
        with tempfile.TemporaryDirectory() as temp:
            repo = Path(temp)
            git = ["git", "-C", str(repo)]
            subprocess.run([*git, "init", "-q"], check=True)
            a, b = repo / "src/backend/worldbooks.json", repo / "release/worldbooks.json"
            for path in (a, b):
                path.parent.mkdir(parents=True)
                path.write_text('{"synthetic": 1}', encoding="utf-8")
            subprocess.run([*git, "add", "."], check=True)
            self.assertEqual(audit(repo), [])
            b.write_text('{"synthetic": 2}', encoding="utf-8")
            # Worktree-only files are not published. Check exactly what is staged.
            self.assertEqual(audit(repo), [])
            subprocess.run([*git, "add", "--", "release/worldbooks.json"], check=True)
            self.assertEqual(audit(repo), [("release/worldbooks.json", "seed mirror differs from public source")])
