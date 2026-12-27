from pathlib import Path
import hashlib
import sys
import tempfile
import unittest
import zipfile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from package_release import build_source, stage_assets


class PackageTests(unittest.TestCase):
    def test_reproducible_source_contains_only_public_assets(self):
        with tempfile.TemporaryDirectory() as temp:
            first, second = (Path(temp) / x for x in ["first.zip", "second.zip"])
            build_source(first)
            build_source(second)
            self.assertEqual(hashlib.sha256(first.read_bytes()).digest(), hashlib.sha256(second.read_bytes()).digest())
            with self.assertRaises(FileExistsError):
                build_source(first)
            with zipfile.ZipFile(first) as z:
                self.assertIsNone(z.testzip())
                self.assertIn("src/backend/static/app.js", z.namelist())
                self.assertIn("src/backend/worldbooks.json", z.namelist())
                self.assertIn("LICENSE", z.namelist())
                for name in z.namelist():
                    self.assertFalse({"instance", "release", ".env", ".secret_key", "rpg_sessions.json", "usage_log.json",
                                      "feedback.json", "world_ratings.json", "world_submissions.json"} & set(Path(name).parts), name)
                    self.assertFalse(name.endswith((".db", ".exe", ".bak", ".log")), name)

    def test_windows_resource_staging_never_overwrites_existing_profile(self):
        with tempfile.TemporaryDirectory() as temp:
            stage = Path(temp) / "stage"
            stage_assets(stage)
            self.assertTrue((stage / "templates/index.html").is_file())
            self.assertFalse((stage / ".env").exists())
            with self.assertRaises(FileExistsError):
                stage_assets(stage)
