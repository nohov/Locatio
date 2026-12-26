"""Runs the page's search checks, tests/test_search.mjs, when Node is installed."""
import shutil
import subprocess
import unittest
from pathlib import Path


class SearchTest(unittest.TestCase):
    @unittest.skipUnless(shutil.which("node"), "needs Node")
    def test_search(self):
        run = subprocess.run(["node", "--no-warnings", str(Path(__file__).with_suffix(".mjs"))], capture_output=True, text=True, timeout=30)
        self.assertEqual(run.returncode, 0, run.stderr)


if __name__ == "__main__":
    unittest.main()
