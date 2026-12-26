"""locatio.bar keeps top finishes at elite events and deep builds, and drops the rest."""
import unittest
from unittest.mock import patch

from locatio.bar import builders, judge, topics
from locatio.schema import Hackathon, Project

DEEP = "We wrote Verilog for the FPGA, a Kalman filter, and CUDA kernels. " + "word " * 150


def won(event, *prizes, text="", links=("https://github.com/a/b",), end="2025-10-01"):
    source = event.split(":")[0]
    return Project(id=f"{source}:p", source=source, url="https://x", title="P", hackathon=Hackathon(event, event, end=end),
                   description=text, prizes=list(prizes), links=list(links))


class BarTest(unittest.TestCase):
    def test_elite_event(self):
        self.assertTrue(judge([won("devpost:cal-hacks-12-0", "Grand Prize")]).top)
        self.assertIsNone(judge([won("devpost:cal-hacks-12-0", "Best Use of Twilio")]))
        self.assertFalse(judge([won("devpost:cal-hacks-12-0", "Best Use of Twilio", text="Runs on an FPGA.")]).top)

    def test_strong_event_needs_a_topic(self):
        self.assertIsNone(judge([won("devpost:hacktx26", "First Place")]))
        self.assertEqual(judge([won("devpost:hacktx26", "First Place", text="Runs on an FPGA.")]).event, "strong")

    def test_other_event_needs_depth_and_code(self):
        self.assertIsNone(judge([won("devpost:smallhacks", "Grand Prize")]))
        self.assertTrue(judge([won("devpost:smallhacks", "Grand Prize", text=DEEP)]))
        self.assertIsNone(judge([won("devpost:smallhacks", "Grand Prize", text=DEEP, links=())]))

    def test_no_crypto(self):
        self.assertIsNone(judge([won("ethglobal:tokyo", "Finalist", text=DEEP)]))
        self.assertIsNone(judge([won("devpost:cal-hacks-12-0", "Grand Prize", "Best Use of Solana")]))
        self.assertIsNone(judge([won("devpost:cal-hacks-12-0", "Grand Prize", text="NFTs on a blockchain")]))
        self.assertTrue(judge([won("devpost:cal-hacks-12-0", "Grand Prize", text="No blockchain needed.")]))

    def test_participation_is_not_a_win(self):
        self.assertIsNone(judge([won("devpost:treehacks-2025", "Participation Prize", text=DEEP)]))

    def test_old_events_are_out(self):
        self.assertIsNone(judge([won("devpost:treehacks-2019", "Grand Prize", end="2019-02-17")]))
        self.assertIsNone(judge([won("devpost:treehacks", "Grand Prize", end=None)]))

    def test_builders_lists_a_project_once(self):
        def own(source, url, *links):
            return Project(id=f"{source}:{url}", source=source, url=url, title="P", hackathon=Hackathon(source, "Ada"), links=list(links))

        found = [own("x", "http://www.p.dev/", "https://x.com/ada/status/1"), own("x", "https://x.com/ada/status/2"), own("hackernews", "https://github.com/ada/p"),
                 own("github", "https://p.dev", "https://github.com/ada/p"), own("hackernews", "https://q.dev"), own("x", "https://q.dev/")]
        with patch("locatio.bar.read_all", return_value=found):
            self.assertEqual([p.id for p, _ in builders()], ["github:https://p.dev", "hackernews:https://q.dev", "x:https://x.com/ada/status/2"])

    def test_topics_match_whole_words_once(self):
        self.assertEqual(topics(won("t:e", text="FPGA, Verilog; a bare-metal boot")), ["FPGA", "firmware"])
        self.assertEqual(topics(won("t:e", text="islam, unslammed")), [])


if __name__ == "__main__":
    unittest.main()
