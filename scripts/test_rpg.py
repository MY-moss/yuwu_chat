"""Compatibility entry point for the offline integration suite."""
from pathlib import Path
import sys
import unittest

if __name__ == "__main__":
    suite = unittest.defaultTestLoader.discover(str(Path(__file__).resolve().parents[1] / "tests"))
    sys.exit(not unittest.TextTestRunner(verbosity=2).run(suite).wasSuccessful())
