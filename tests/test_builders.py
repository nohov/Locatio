"""sources.builders keeps real projects by people with a following or a notable employer."""
import unittest
from unittest.mock import patch

from sources.builders import employer, from_post, headline, is_project, media_posts, plain, qualifies, shows_project, web


def repo(followers, company=None, name="tool", description="A fast terminal emulator", kind="User", login="ada"):
    return {"name": name, "description": description, "owner": {"__typename": kind, "login": login, "company": company, "followers": {"totalCount": followers}}}


def post(text, likes=900, video=True, **extra):
    return {"id": "1", "url": "https://x.com/ada/status/1", "text": text, "likes": likes, "created_timestamp": 1767225600, "media": {"videos": [{}] if video else []},
            "author": {"name": "Ada", "screen_name": "ada", "followers": 12000, "website": {"url": "https://ada.dev"}}, **extra}


class BuildersTest(unittest.TestCase):
    def test_employer(self):
        self.assertEqual(employer("@vercel"), "vercel")
        self.assertEqual(employer("Freelance, Google DeepMind"), "Google DeepMind")
        for other in (None, "ex-Google", "Former OpenAI", "Metacorp", "Linear Algebra Inc"[7:]):
            self.assertIsNone(employer(other), other)

    def test_qualifies(self):
        self.assertTrue(qualifies(repo(5000)))
        self.assertTrue(qualifies(repo(200, "@anthropic")))
        self.assertFalse(qualifies(repo(200, "Acme")))
        self.assertFalse(qualifies(repo(5, "@anthropic")))
        self.assertFalse(qualifies(repo(5000, kind="Organization")))
        self.assertFalse(qualifies(repo(5000, name="awesome-tools")))
        self.assertFalse(qualifies(repo(5000, login="CodeWithHarry")))

    def test_is_project(self):
        self.assertFalse(is_project("x", "Curated list of tools"))
        self.assertFalse(is_project("x", "一个很好的工具"))

    def test_shows_project(self):
        self.assertTrue(shows_project(post("I built a synth that runs on a calculator")))
        self.assertTrue(shows_project(post("I’ve finally made a tiny ray tracer https://ada.dev/rays", video=False)))
        self.assertTrue(shows_project(post("Introducing 𝚡𝚎𝚎𝚝, a renderer in safe Rust")))
        for no in (post("I built a synth that runs on a calculator", likes=20), post("I built a synth, screenshot only", video=False),
                   post("I built a synth https://youtube.com/watch", video=False), post("Introducing our new model. We trained it"),
                   post("What a beautiful landing into Phuket"), post("Try to break the stuff I built with bad data"), post("I made a technical breakdown of my game"), post("I made $82,221 in August 2026"), post("I made a quick video on harnesses"),
                   post("I built a synth on a calculator", reposted_by={"name": "Bob"}), post("I built a synth on a calculator", created_timestamp=1600000000)):
            self.assertFalse(shows_project(no), no["text"])

    def test_from_post(self):
        p = from_post(post("Introducing 𝚡𝚎𝚎𝚝: https://xeet.dev. It draws posts."), "Vercel")
        self.assertEqual((p.title, p.url, p.hackathon.name), ("xeet", "https://xeet.dev", "Ada, Vercel, 12,000 X followers"))
        self.assertEqual(p.links, ["https://x.com/ada/status/1", "https://ada.dev"])
        self.assertEqual(from_post(post("I built a synth"), None).url, "https://x.com/ada/status/1")

    def test_headline(self):
        self.assertEqual(headline("ok so. I built an infinite 3D canvas for notes. Look"), "I built an infinite 3D canvas for notes")
        self.assertEqual(headline("I made a website. It has one million checkboxes. Try it"), "I made a website. It has one million checkboxes")
        self.assertEqual(headline("Meet. Rex, now public. Any machine"), "Rex, now public")

    def test_media_posts(self):
        page = {"results": [post("a")], "cursor": {"bottom": "next"}}
        for pages, followers, expected in (([page, {"results": []}], 10000, 1), ([page], 20000, 0), ([page, None], 10000, None)):
            with patch("sources.builders.fxtwitter", side_effect=pages):
                posts = media_posts("ada", followers, float("inf"))
                self.assertEqual(posts if posts is None else len(posts), expected)

    def test_cleanup(self):
        self.assertEqual(plain("# Hi\n![a](b) [docs](https://x.y) <b>bold</b>"), "Hi docs bold")
        self.assertEqual(plain("the world&#x27;s first"), "the world's first")
        self.assertEqual(plain("mail ada@ada.dev or git@github.com"), "mail [email] or git@github.com")
        self.assertEqual(web("me.dev"), "https://me.dev")
        self.assertIsNone(web("javascript:alert(1).x"))
        self.assertIsNone(web("ada@ada.dev"))


if __name__ == "__main__":
    unittest.main()
