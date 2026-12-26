"""sources.thumbnails picks the project's own picture, and none over a useless one."""
import unittest
from unittest.mock import patch

from locatio.schema import Hackathon, Project
from sources.thumbnails import candidates, get, preview


def found(source, url, *links, page=b"", posts={}):
    p = Project(id=f"{source}:1", source=source, url=url, title="P", hackathon=Hackathon(source, "Ada"), links=list(links))
    with patch("sources.thumbnails.get", return_value=page):
        return list(candidates(p, posts))


class ThumbnailsTest(unittest.TestCase):
    def test_preview(self):
        self.assertEqual(preview('<meta property="og:image" content="/a.png?x=1&amp;y=2">', "https://p.dev/b/"), "https://p.dev/a.png?x=1&y=2")
        self.assertEqual(preview("<meta content='https://c.dev/it.png' name='twitter:image'>", "https://p.dev"), "https://c.dev/it.png")
        self.assertIsNone(preview('<meta property="og:image:width" content="1200">', "https://p.dev"))
        self.assertIsNone(preview('<meta property="og:image" content="https://opengraph.githubassets.com/1/a/b">', "https://p.dev"))

    def test_candidates(self):
        page = b'<meta property="og:image" content="/a.png">'
        self.assertEqual(found("x", "https://p.dev", posts={"x:1": "https://pbs/1.jpg"}, page=page)[0], "https://pbs/1.jpg")
        self.assertEqual(found("devpost", "https://devpost.com/software/p", "https://www.youtube.com/watch?t=3&v=abcdefghijk"), ["https://i.ytimg.com/vi/abcdefghijk/mqdefault.jpg"])
        self.assertEqual(found("hackernews", "https://p.dev", page=page), ["https://p.dev/a.png"])
        self.assertEqual(found("github", "https://github.com/a/p", "https://ada.dev", page=page), [])

    def test_only_web_addresses(self):
        with self.assertRaises(ValueError):
            get("file:///etc/passwd", 10)


if __name__ == "__main__":
    unittest.main()
