"""locatio.ui lists the rows that clear the bar and packs their pictures."""
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from locatio.bar import Verdict
from locatio.schema import Hackathon, Project
from locatio.ui import ordered, pack


class PageTest(unittest.TestCase):
    def test_ordered(self):
        row = dict(id="t:a", title="</script><b>x", tagline="", summary="A  short\nsummary", source="t", date="2026-01-02",
                   hackathons="H", prizes="", url="https://x/a", rank="", nn_title="", nn_hackathon="")
        own = Project("github:a/b", "github", "https://b.dev", "b", Hackathon("github:a", "Ada, 9,000 GitHub followers", start="2025-02-01"),
                      tagline="tool", prizes=["900 GitHub stars"], links=["https://github.com/a/b", "https://x.com/ada"])
        kept = {"t:a": Verdict("elite", True, [], "Long\nstory by a.b@c.org"), "t:b": Verdict("open", False, ["GPU"])}
        mine, second, first = ordered([row, {**row, "id": "t:b", "rank": "7"}, {**row, "id": "t:dropped"}], kept, [(own, ["GPU"])])
        self.assertEqual(mine[3:6] + mine[11:13] + mine[15:], ["2025", "Ada, 9,000 GitHub followers", "900 GitHub stars", "personal", ["https://github.com/a/b", "https://x.com/ada"], "github:a/b"])
        self.assertEqual(first[:4], ["</script><b>x", "A short summary", "t", "2026"])
        self.assertEqual(first[7], 0)
        self.assertEqual(first[10:], [[], "elite", [], "", "Long story by [email]", "t:a"])
        self.assertEqual((second[7], second[10:]), (7, [["GPU"], "", [], "", "", "t:b"]))

    def test_pack(self):
        with tempfile.TemporaryDirectory() as tmp, patch("locatio.ui.thumbnail", lambda id: Path(tmp, id)):
            Path(tmp, "b").write_bytes(b"jpeg")
            records = [[""] * 15 + ["a"], [""] * 15 + ["b"]]
            files = pack(records)
        self.assertEqual([r[13] for r in records], ["", "0.0"])
        self.assertEqual(json.loads(files[0].split(" = ")[1].rstrip(";\n")), ["anBlZw=="])


if __name__ == "__main__":
    unittest.main()
