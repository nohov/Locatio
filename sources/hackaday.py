"""Hackaday.io contests and the Hackaday Prize: winning, finalist and honourable-mention projects.

    python -m sources.hackaday            # every contest in CONTESTS
    python -m sources.hackaday --limit 5  # first 5 contests only

Winners are announced in prose (hackaday.com articles) and in contest logs on hackaday.io, in a
different layout almost every time. CONTESTS below lists, per contest, the announcement pages that
name the winners (found once by hand; see docs/sources/hackaday.md). Each page is parsed for links
to hackaday.io projects, and every linked project gets the nearest prize label (table column,
heading, "2nd Place:"-style line, or the page's default label). Project text comes from the
project page on hackaday.io.
"""
from __future__ import annotations

import argparse
import re
import sys
import time
from dataclasses import dataclass
from datetime import date
from html import unescape

from bs4 import BeautifulSoup, Comment, NavigableString, Tag

from locatio.http import FetchError, fetch, fetch_json, set_interval
from locatio.schema import RAW_DIR, Hackathon, Project, write_jsonl

SOURCE = "hackaday"
IO = "https://hackaday.io"
WP = "https://hackaday.com/wp-json/wp/v2/posts"


@dataclass
class Page:
    """One winner announcement. ``ref`` is a hackaday.com post path (``YYYY/MM/DD/slug/``) or a
    hackaday.io contest-log path (``/contest/<id>/log/<id>``)."""
    ref: str
    label: str = "Winner"            # used when no closer label is found
    fixed: str | None = None         # "list": every project listed on its own line gets ``label``;
                                     # "all": every linked project gets ``label``
    start: str | None = None         # parse only after the first block matching this regex
    stop: str | None = None          # stop at the first block matching this regex
    exclude: tuple[int, ...] = ()    # project ids linked on the page that are not winners


@dataclass
class Contest:
    key: str                         # hackathon slug, e.g. "contest-203248" / "prize-2016"
    pages: list[Page]
    contest_id: int | None = None    # hackaday.io contest page (name, dates)
    name: str | None = None          # only when there is no contest page


P = Page
L, ALL = "list", "all"

CONTESTS: list[Contest] = [
    # ------------------------------------------------------------------ Hackaday Prize
    Contest("prize-2014", name="2014 Hackaday Prize", pages=[
        P("2014/08/25/50-semifinalists-selected-for-next-stage-of-the-hackaday-prize/", "Semifinalist",
          L, start=r"^Semifinalists"),
        P("2014/10/13/announcing-the-five-finalists-for-the-hackaday-prize/", "Finalist", ALL,
          stop=r"^From Many, Five"),
        P("2014/11/13/satnogs-wins-the-2014-hackaday-prize/", stop=r"^2015 Hackaday Prize"),
    ]),
    Contest("prize-2015", name="2015 Hackaday Prize", pages=[
        P("2015/08/24/100-semifinalists-for-the-2015-hackaday-prize/", "Semifinalist", ALL),
        P("2015/08/24/10-best-product-finalists-announced/", "Best Product Finalist", ALL),
        P("2015/10/05/10-finalist-projects-prove-we-can-save-the-world/", "Finalist", ALL),
        P("2015/11/14/eyedriveomatic-wins-the-2015-hackaday-prize/"),
        P("2015/11/18/water-saving-agricultural-system-wins-best-product/", "Best Product", ALL),
    ]),
    Contest("prize-2016", contest_id=10144, pages=[
        P("2016/05/02/these-20-projects-won-1000-in-the-hackaday-prize/", "Finalist: Design Your Concept", L),
        P("2016/06/06/these-20-projects-just-won-1000-in-the-hackaday-prize/", "Finalist: Anything Goes", L),
        P("2016/07/18/hackaday-prize-20-projects-that-make-us-all-citizen-scientists/", "Finalist: Citizen Scientist",
          L),
        P("2016/08/29/hackaday-prize-20-projects-that-are-the-height-of-automation/", "Finalist: Automation", L),
        P("2016/10/10/these-20-projects-won-1000-for-assistive-technologies/", "Finalist: Assistive Technologies",
          L),
        P("2016/11/03/the-final-10-entries-of-the-2016-hackaday-prize/", "Top 10 Finalist", L, start=r"Finalists:"),
        P("2016/11/05/dtto-explorer-modular-robot-wins-2016-hackaday-prize/", "Winner"),
    ]),
    Contest("prize-2017", contest_id=20354, pages=[
        P("2017/05/08/these-twenty-designs-just-won-1000-in-the-hackaday-prize/", "Finalist: Design Your Concept", L),
        P("2017/06/19/twenty-iot-builds-that-just-won-1000-in-the-hackaday-prize/",
          "Finalist: Internet of Useful Things", L),
        P("2017/07/31/these-twenty-wheels-wings-and-walkers-won-1000-in-the-hackaday-prize/",
          "Finalist: Wheels, Wings, and Walkers", L),
        P("2017/08/01/these-are-the-twenty-finalists-for-the-hackaday-prize-best-product/", "Best Product Finalist",
          L),
        P("2017/09/11/these-twenty-assistive-technologies-projects-won-1000-in-the-hackaday-prize/",
          "Finalist: Assistive Technologies", L),
        P("2017/10/21/these-twenty-projects-won-1000-in-the-hackaday-prize/", "Finalist: Anything Goes", L),
        P("2017/11/11/open-source-underwater-glider-wins-2017-hackaday-prize/", "Winner"),
    ]),
    Contest("prize-2018", contest_id=47173, pages=[
        P("2018/05/02/these-twenty-amazing-projects-won-the-open-hardware-design-challenge/",
          "Finalist: Open Hardware Design", L),
        P("2018/06/12/these-twenty-amazing-projects-won-the-robotics-module-challenge/", "Finalist: Robotics Module",
          L),
        P("2018/07/24/twenty-power-harvesting-projects-headed-to-the-hackaday-prize-finals/",
          "Finalist: Power Harvesting", L),
        P("2018/09/05/twenty-projects-that-just-won-the-human-computer-interface-challenge/",
          "Finalist: Human-Computer Interface", L),
        P("2018/10/16/these-twenty-projects-won-the-musical-instrument-challenge-in-the-hackaday-prize/",
          "Finalist: Musical Instrument", L),
        P("2018/11/03/dexter-robotic-arm-wins-the-2018-hackaday-prize/", "Winner"),
    ]),
    Contest("prize-2019", contest_id=164621, pages=[
        P("2019/06/14/meet-the-bootstrap-winners-of-the-2019-hackaday-prize/", "Bootstrap Winner", L),
        P("2019/09/10/meet-the-20-finalists-in-the-2019-hackaday-prize/", "Finalist", L),
        P("2019/11/16/fieldkit-is-the-grand-prize-winner-of-the-2019-hackaday-prize/", "Winner"),
    ]),
    Contest("prize-2020", contest_id=171491, pages=[
        P("/contest/171491/log/181207-community-vote-bootstrap-winners", "Community Vote (Bootstrap) Winner", L),
        P("/contest/171491/log/183401-2020-hackaday-prize-finalists", "Finalist", L, stop=r"^By 07:00"),
        P("/contest/171491/log/186179-2020-hackaday-prize-winners", "Winner"),
        P("2020/11/07/the-byte-is-the-grand-prize-winner-of-the-2020-hackaday-prize/", "Winner"),
    ]),
    Contest("prize-2021", contest_id=179533, pages=[
        P("2021/06/28/ten-projects-won-the-rethink-displays-round-of-the-hackaday-prize/",
          "Finalist: Rethink Displays", L),
        P("2021/07/27/ten-projects-won-the-refresh-work-from-home-life-round-of-the-hackaday-prize/",
          "Finalist: Refresh Work-From-Home Life", L),
        P("2021/08/31/ten-winners-of-the-hackaday-prize-supportive-tech-challenge/",
          "Finalist: Reimagine Supportive Tech", L),
        P("2021/10/07/meet-the-winners-of-the-hackaday-prize-round-four-redefine-robots/",
          "Finalist: Redefine Robots", L),
        P("2021/11/03/here-are-the-ten-finalists-for-the-hackaday-prize-wildcard-challenge/",
          "Finalist: Reactivate Wildcard", L),
        P("/contest/179533/log/200236-top-50-finalists", "Finalist"),
        P("2021/11/20/flowio-takes-top-honors-in-the-2021-hackaday-prize/", "Winner"),
    ]),
    Contest("prize-2022", contest_id=184555, pages=[
        P("2022/05/23/2022-hackaday-prize-congratulations-to-the-planet-friendly-power-finalists/",
          "Finalist: Planet-Friendly Power", L),
        P("2022/06/28/2022-hackaday-prize-reuse-recycle-revamp-finalists/", "Finalist: Reuse, Recycle, Revamp", L),
        P("2022/08/09/2022-hackaday-prize-congratulations-to-the-winners-of-the-hack-it-back-challenge/",
          "Finalist: Hack it Back", L),
        P("2022/09/28/2022-hackaday-prize-congratulations-to-the-winners-of-the-climate-resilient-communities-challenge/",
          "Finalist: Climate Resilient Communities", L),
        P("2022/10/19/2022-hackaday-prize-congratulations-wildcard-winners/", "Finalist: Save the World Wildcard", L),
        P("/contest/184555/log/227691-top-50-finalists", "Finalist"),
        P("2022/11/05/hackaday-prize-2022-meet-the-winners-of-this-years-competition/", "Winner"),
    ]),
    Contest("prize-2023", contest_id=190152, pages=[
        P("2023/05/11/hackaday-prize-2023-meet-the-ten-re-engineering-education-finalists/",
          "Finalist: Re-engineering Education", L),
        P("2023/07/19/hackaday-prize-2023-meet-the-assistive-tech-finalists/", "Finalist: Assistive Tech", L),
        P("2023/08/04/hackaday-prize-2023-green-hacks-finalists/", "Finalist: Green Hacks", L),
        P("2023/09/05/hackaday-prize-2023-the-gearing-up-challenge-finalists/", "Finalist: Gearing Up", L),
        P("2023/10/04/hackaday-prize-2023-the-wildcard-finalists-are-here/", "Finalist: Save the World Wildcard", L),
        P("/contest/190152/log/227694-top-50-finalists", "Finalist"),
        P("2023/11/07/hackaday-prize-2023-ending-10-years-on-a-high-note/", "Winner"),
    ]),
    # ------------------------------------------------------------------ hackaday.io contests
    Contest("contest-3432", contest_id=3432, pages=[
        P("/contest/3432/log/12870-the-winners", stop=r"top 50 entrants"),
        P("2015/01/07/trinket-edc-contest-winners/"),
    ]),
    Contest("contest-9326", contest_id=9326, pages=[
        P("/contest/9326/log/32973-winners-of-the-10-pi-zeros", "Round 1 Winner (Pi Zero)", ALL),
        P("/contest/9326/log/34508-and-the-winners-are", "Grand Prize Winner", ALL),
    ]),
    Contest("contest-12641", contest_id=12641, pages=[P("/contest/12641/log/44905-first-results")]),
    Contest("contest-15532", contest_id=15532, pages=[
        P("/contest/15532/log/49182-and-the-winners-are", stop=r"^We.d like to congratulate"),
        P("2016/11/17/enlightened-raspberry-pi-contest-winners/", stop=r"^We.d like to congratulate"),
    ]),
    Contest("contest-18215", contest_id=18215, pages=[
        P("/contest/18215/log/52046-and-the-winners-are", start=r"^Grand Prize", stop=r"^Final thoughts"),
        P("2017/01/13/1-kb-challenge-and-the-winners-are/", start=r"Grand Prize", stop=r"^Final thoughts"),
    ]),
    Contest("contest-19541", contest_id=19541, pages=[
        P("2017/03/15/starfish-cat-bowling-ball-bot-and-stargate-all-claim-prizes/"),
    ]),
    Contest("contest-28283", contest_id=28283, pages=[
        P("2018/01/15/coin-cell-hacks-that-won-the-coin-cell-challenge/", stop=r"didn.t make it into this list"),
    ]),
    Contest("contest-32812", contest_id=32812, pages=[P("2018/02/28/repairs-you-can-print-contest-meet-the-winners/")]),
    Contest("contest-160135", contest_id=160135, pages=[
        P("2018/10/18/packing-a-lot-into-a-little-pcb-winners-of-the-square-inch-project/"),
    ]),
    Contest("contest-160366", contest_id=160366, pages=[P("2018/10/12/contest-results-raspberry-pis-put-on-a-show/")]),
    Contest("contest-162559", contest_id=162559, pages=[P("2019/01/15/twelve-circuit-sculptures-we-cant-stop-looking-at/")]),
    Contest("contest-163334", contest_id=163334, pages=[
        P("2019/02/27/ten-3d-printed-gadgets-that-just-cant-stay-still/", stop=r"didn.t make it into the prize pool"),
    ]),
    Contest("contest-163251", contest_id=163251, pages=[
        P("/contest/163251/log/169142-congratulations-to-our-top-4"),
        P("2019/10/09/connected-world-contest-four-top-winners-announced/"),
    ]),
    Contest("contest-163267", contest_id=163267, pages=[
        P("/contest/163267/log/164776-congratulations-winners", stop=r"^Additional congratulations"),
        P("/contest/163267/log/164776-congratulations-winners", "Free Flexible PCB Winner", ALL,
          start=r"^Additional congratulations"),
        P("2019/06/19/these-projects-bent-over-backward-to-win-the-flexible-pcb-contest/"),
    ]),
    Contest("contest-166066", contest_id=166066, pages=[
        P("2019/08/30/the-gorgeous-hardware-we-cant-take-our-eyes-away-from/"),
    ]),
    Contest("contest-168107", contest_id=168107, pages=[P("2020/01/22/winners-of-the-take-flight-with-feather-contest/")]),
    Contest("contest-168639", contest_id=168639, pages=[
        P("2020/02/13/tell-time-contest-winners-clocks-to-knock-your-socks-off/"),
    ]),
    Contest("contest-169421", contest_id=169421, pages=[
        P("2020/04/17/contest-winners-machine-learning-on-all-kinds-of-gadgets/"),
    ]),
    Contest("contest-170673", contest_id=170673, pages=[
        P("/contest/170673/log/183617-congratulations-to-the-winners", stop=r"Contest Finishers"),
    ]),
    Contest("contest-171008", contest_id=171008, pages=[
        P("/contest/171008/log/182083-congratulations-to-the-winners", "Top 3 Winner", ALL, stop=r"grab bag winners"),
        P("/contest/171008/log/182083-congratulations-to-the-winners", "Top 30 Grab Bag Winner", ALL,
          start=r"grab bag winners"),
        P("2020/08/14/tech-at-home-winners-who-made-the-best-of-their-quarantine/"),
    ]),
    Contest("contest-174093", contest_id=174093, pages=[
        P("/contest/174093/log/186247-congratulations-to-the-winners"),
        P("2020/11/20/no-wonder-these-projects-won-the-circuit-sculpture-contest/"),
    ]),
    Contest("contest-175608", contest_id=175608, pages=[
        P("/contest/175608/log/188339-congratulations-to-the-winners"),
        P("2021/01/27/goodbye-2020-contest-winners-announced/"),
    ]),
    Contest("contest-176306", contest_id=176306, pages=[
        P("/contest/176306/log/192288-congratulations-to-the-winners"),
        P("2021/05/01/winners-of-hackadays-data-loggin-contest-bluetooth-gardening-counting-cups-and-predicting-rainfall/"),
    ]),
    Contest("contest-176995", contest_id=176995, pages=[
        P("/contest/176995/log/192238-congratulations-to-the-winners"),
        P("2021/04/28/winners-of-hackadays-earth-day-contest-solar-lic-auto-return-parafoil-water-flowmeter/"),
    ]),
    Contest("contest-179304", contest_id=179304, pages=[
        P("/contest/179304/log/195393-congratulations-to-the-winners"),
        P("2021/07/17/reinvented-retro-contest-winners-announced/"),
    ]),
    Contest("contest-180664", contest_id=180664, pages=[
        P("/contest/180664/log/199974-congratulations-to-the-winners"),
        P("2021/11/04/spooky-winners-of-the-halloween-hackfest-contest/"),
    ]),
    Contest("contest-182830", contest_id=182830, pages=[
        P("/contest/182830/log/233190-congratulations-to-the-winners"),
        P("2022/01/20/congratulations-winners-of-the-2021-555-timer-contest/"),
    ]),
    Contest("contest-184314", contest_id=184314, pages=[
        P("/contest/184314/log/205759-finalists"),
        P("2022/04/28/2022-sci-fi-contest-the-winners-are-in/"),
    ]),
    Contest("contest-185414", contest_id=185414, pages=[
        P("/contest/185414/log/233189-congratulations-to-the-winners"),
        P("2022/07/13/overwhelmed-by-odd-inputs-the-contest-winners-and-more/", stop=r"^Strange Topographies"),
        P("2022/07/13/overwhelmed-by-odd-inputs-the-contest-winners-and-more/", "Honorable Mention", ALL,
          start=r"^Strange Topographies"),
    ]),
    Contest("contest-186672", contest_id=186672, pages=[
        P("/contest/186672/log/233187-congratulations-to-the-winners"),
        P("2022/10/13/2022-cyberdeck-contest-picking-the-best-of-the-best/"),
    ]),
    Contest("contest-188273", contest_id=188273, pages=[
        P("/contest/188273/log/233186-congratulations-to-the-winners"),
        P("2023/01/16/2022-fpv-contest-congratulations-to-the-winners/"),
    ]),
    Contest("contest-189286", contest_id=189286, pages=[
        P("/contest/189286/log/233184-congratulations-to-the-winners"),
        P("2023/04/13/congratulations-low-power-winners/"),
    ]),
    Contest("contest-190312", contest_id=190312, pages=[P("2023/06/21/congratulations-to-our-op-amp-challenge-winners/")]),
    Contest("contest-191511", contest_id=191511, pages=[
        P("/contest/191511/log/233182-congratulations-to-the-winners"),
        P("2023/09/07/2023-cyberdeck-challenge-the-best-decks-on-the-net/"),
    ]),
    Contest("contest-192763", contest_id=192763, pages=[
        P("/contest/192763/log/233181-congratulations-to-the-winners"),
        P("2023/11/20/2023-halloween-hackfest-this-years-spooky-winners/"),
    ]),
    Contest("contest-194809", contest_id=194809, pages=[
        P("/contest/194809/log/233179-congratulations-to-the-winners"),
        P("2024/04/30/2024-home-sweet-home-automation-the-winners-are-in/"),
    ]),
    Contest("contest-195949", contest_id=195949, pages=[
        P("/contest/195949/log/231458-congratulations-to-the-winners"),
        P("2024/07/15/congratulations-to-the-2024-business-card-challenge-winners/"),
    ]),
    Contest("contest-196871", contest_id=196871, pages=[
        P("/contest/196871/log/233180-congratulations-to-the-winners"),
        P("2024/09/18/meet-the-winners-of-the-2024-tiny-games-contest/"),
    ]),
    Contest("contest-197237", contest_id=197237, pages=[
        P("/contest/197237/log/234463-congratulations-to-the-winners"),
        P("2024/11/04/supercon-2024-badge-add-on-winners/"),
    ]),
    Contest("contest-202866", contest_id=202866, pages=[
        P("/contest/202866/log/241512-congratulations-to-the-winners"),
        P("2025/06/24/announcing-the-2025-pet-hacks-winners/"),
    ]),
    Contest("contest-203248", contest_id=203248, pages=[
        P("/contest/203248/log/243233-congratulations-to-the-winners"),
        P("2025/09/05/psst-got-a-second-here-are-the-2025-one-hertz-challenge-winners/"),
    ]),
    Contest("contest-204037", contest_id=204037, pages=[
        P("/contest/204037/log/245733-congratulations-to-the-winners"),
        P("2025/11/18/congratulations-to-the-2025-component-abuse-challenge-winners/"),
    ]),
    Contest("contest-205085", contest_id=205085, pages=[
        P("2026/05/07/congratulations-to-the-green-powered-challenge-winners/"),
    ]),
    Contest("contest-205780", contest_id=205780, pages=[P("2026/08/03/congratulations-to-the-frikkin-laser-winners/")]),
    Contest("contest-206399", contest_id=206399, pages=[
        P("2026/11/04/yesterday-has-never-looked-this-good-feast-your-eyes-on-the-2026-retrocomputing-challenge-winners/"),
    ]),
]
# Contests on hackaday.io/contests with no project winners: 4200 (Caption CERN: captions, not
# projects), 10521 (Belgrade badge demoscene) and 159585 (Hot Camera): no winner announcement found.
NO_WINNERS = {4200, 10521, 159585}

# hackaday.io projects linked from announcements that are site features, not entries.
NOT_ENTRIES = {37, 80, 16353}

MONTHS = {m: i for i, m in enumerate(
    ["jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec"], 1)}
DATE = re.compile(r"\b([A-Z][a-z]+) (\d{1,2}), (\d{4})")
PROJECT = re.compile(r"(?:https?://hackaday\.io)?/project/(\d+)")
BLOCKS = {"p", "div", "li", "ul", "ol", "h1", "h2", "h3", "h4", "h5", "h6", "blockquote", "figure",
          "figcaption", "table", "tbody", "thead", "tr", "section", "article", "pre", "dl", "dt", "dd"}
HEADING = re.compile(r"^h[1-6]$")
# A short line that names a prize tier / category.
LABEL_KW = re.compile(
    r"prize|place|winner|finalist|mention|runner|\bbest\b|\bmost\b|categor|award|wildcard|vote|"
    r"\btop (\d+|three|five|ten)\b|grand|^first|^second|^third|\b\d(st|nd|rd|th)\b|\bchallenge \d", re.I)
PLACES = [
    (re.compile(r"grand prize|best all[- ]around", re.I), "Grand Prize"),
    (re.compile(r"\b(1st|first) (place|prize)\b|^first\b", re.I), "1st Place"),
    (re.compile(r"\b(2nd|second) (place|prize)\b|^second\b", re.I), "2nd Place"),
    (re.compile(r"\b(3rd|third) (place|prize)\b|^third\b", re.I), "3rd Place"),
    (re.compile(r"\b(4th|fourth) (place|prize)\b", re.I), "4th Place"),
    (re.compile(r"\b(5th|fifth) (place|prize)\b", re.I), "5th Place"),
    (re.compile(r"honou?rable mention", re.I), "Honorable Mention"),
    (re.compile(r"runners?[- ]up", re.I), "Runner-up"),
]
AWARD = re.compile(r"\b((?!(?:The|Hackaday|Grand|Our|This)\b)(?:[A-Z][\w'’-]*\s){1,3}(?:Award|Prize))\b")
LABEL_JUNK = re.compile(r"^(congratulations( as well)?( to)?( (the|our|all))?|the winners? (of|for))\s*", re.I)
# Section names that just mean "the winners".
GENERIC = re.compile(r"^((our|the) )?((top|prize) )?((three|3|four|4) )?(prize )?winners?( are)?$|"
                     r"^((our|the) )?top (three|3)$", re.I)
STATUS_TAGS = {"ongoing project", "completed project", "concept", "work in progress", "hardware",
               "software", "project", "contest"}
TAG_JUNK = re.compile(r"prize|contest|challenge|hackaday|hackfest|cyberdeck20|supercon", re.I)
EMAIL = re.compile(r"[\w.+-]+@[\w-]+(\.[\w-]+)+")


def log(*a) -> None:
    print(*a, file=sys.stderr, flush=True)


IO_INTERVAL = 3.0          # hackaday.io answers 403 for a while after sustained 1 req/s
BLOCK_WAITS = (60, 180, 600, 1200)


def get_io(path: str) -> str:
    """hackaday.io page. The site intermittently answers 404 for live pages (retried), and 403
    once a client has made many requests in a short window: then wait it out, and give up
    (exit) if the block persists rather than keep requesting."""
    url = path if path.startswith("http") else IO + path
    missing = blocked = 0
    while True:
        try:
            return fetch(url) if missing == 0 else fetch(url, max_age=0)
        except FetchError as e:
            if e.status == 404 and missing < 3 and "(cached)" not in str(e):
                missing += 1
                time.sleep(5 * missing)
            elif e.status == 403:
                if blocked == len(BLOCK_WAITS):
                    sys.exit(f"hackaday.io still answers 403 after {sum(BLOCK_WAITS)} s of back-off; "
                             "rerun later (pages fetched so far are cached)")
                log(f"  403 from hackaday.io; waiting {BLOCK_WAITS[blocked]} s")
                time.sleep(BLOCK_WAITS[blocked])
                blocked += 1
            else:
                raise


# ---------------------------------------------------------------- page -> (project id, label)

@dataclass
class Block:
    text: str
    links: list[tuple[int, str]]     # (project id, link text) in order
    heading: int = 0                 # 1..6 for h1..h6
    row: bool = False                # a table row
    row_label: str | None = None     # label column(s) of a table row


def blocks(root: Tag) -> list[Block]:
    """Flatten HTML into text blocks; a table row is one block with its label cells resolved."""
    out: list[Block] = []
    cur: list = []                   # parts of the open block: str or (pid, text)

    def flush(level: int = 0) -> None:
        if cur:
            text = re.sub(r"\s+", " ", "".join(p if isinstance(p, str) else p[1] for p in cur)).strip()
            links = [p for p in cur if not isinstance(p, str)]
            if text or links:
                out.append(Block(text, links, level))
            cur.clear()

    def table(t: Tag) -> None:
        rows = t.find_all("tr")
        label_cols: set[int] = set()
        for r in rows:
            cells = r.find_all(["td", "th"])
            if not any(PROJECT.search(a.get("href", "")) for a in r.find_all("a")):
                hdr = [c.get_text(" ", strip=True).lower() for c in cells]
                if any(re.search(r"categor|place|prize|award|rank", h) for h in hdr):
                    label_cols = {i for i, h in enumerate(hdr) if re.search(r"categor|place|prize|award|rank", h)}
                    continue
            links: list[tuple[int, str]] = []
            labels, texts = [], []
            for i, c in enumerate(cells):
                cl = [(int(m.group(1)), a.get_text(" ", strip=True)) for a in c.find_all("a")
                      if (m := PROJECT.search(a.get("href", "")))]
                ct = c.get_text(" ", strip=True)
                texts.append(ct)
                if cl:
                    links += cl
                elif ct and (i in label_cols or (not label_cols and LABEL_KW.search(ct) and len(ct) < 60)):
                    labels.append(ct.rstrip(":"))
            b = Block(" ".join(texts), links, row=True, row_label=", ".join(labels) or None)
            out.append(b)

    def walk(el: Tag) -> None:
        for ch in el.children:
            if isinstance(ch, NavigableString):
                if not isinstance(ch, Comment):
                    cur.append(str(ch))
                continue
            name = ch.name
            if name == "a" and (m := PROJECT.search(ch.get("href", ""))):
                cur.append((int(m.group(1)), ch.get_text(" ", strip=True)))
            elif name == "br":
                flush()
            elif name == "table":
                flush()
                table(ch)
            elif HEADING.match(name):
                flush()
                walk(ch)
                flush(int(name[1]))
            elif name in BLOCKS:
                flush()
                walk(ch)
                flush()
            elif name not in ("script", "style", "img", "svg", "noscript", "iframe"):
                walk(ch)

    walk(root)
    flush()
    return out


def place(text: str) -> str | None:
    for rx, name in PLACES:
        if rx.search(text):
            return name
    m = AWARD.search(text)
    return m.group(1).strip() if m else None


def clean_label(s: str) -> str:
    s = re.sub(r"\s+", " ", s).strip(" :!.-–—")
    s = LABEL_JUNK.sub("", s).strip(" :!.-–—")
    return s[:1].upper() + s[1:] if s else s


def short_label(s: str) -> str | None:
    """``s`` if it reads like a prize/category name rather than prose or a person's name."""
    s = clean_label(s)
    if (s and len(s) <= 60 and len(s.split()) <= 8 and LABEL_KW.search(s)
            and not re.search(r"[\[,]|\.$", s)):
        return s
    return None


def canon(label: str | None, default: str) -> str | None:
    if not label:
        return None
    label = place(label) or re.sub(r"^(the )?winners?: ", "", label, flags=re.I)
    return default if GENERIC.match(label) else label


def heading_label(text: str) -> str:
    """"Supernova Award: Coin Cell Railgun" -> "Supernova Award"; "Challenge 1: X" is kept whole."""
    text = clean_label(text)
    head, sep, _ = text.partition(": ")
    return head if sep and not re.match(r"(challenge|round) \d", head, re.I) else text


def extract(root: Tag, page: Page) -> list[tuple[int, str]]:
    bl = blocks(root)
    if page.start:
        i = next((i for i, b in enumerate(bl) if re.search(page.start, b.text, re.I)), None)
        bl = bl[i:] if i is not None else []
    if page.stop:
        i = next((i for i, b in enumerate(bl) if re.search(page.stop, b.text, re.I)), None)
        if i is not None:
            bl = bl[:i]
    out: list[tuple[int, str]] = []
    headings: dict[int, str] = {}    # level -> heading label
    section: str | None = None       # label implied by the current headings
    line_label: str | None = None    # last short "2nd Place:"-style line
    for k, b in enumerate(bl):
        if b.heading and not b.links:
            headings = {lv: t for lv, t in headings.items() if lv < b.heading}
            headings[b.heading] = heading_label(b.text)
            last = headings[b.heading]
            parent = next((headings[lv] for lv in sorted(headings, reverse=True)
                           if lv < b.heading and LABEL_KW.search(headings[lv])), None)
            section = last if LABEL_KW.search(last) else (f"{parent}: {last}" if parent else None)
            line_label = None
            continue
        if not b.links:
            line_label = short_label(b.text) or line_label
            continue
        nxt = bl[k + 1].text[:160] if k + 1 < len(bl) else ""   # used for heading blocks only
        for pid, ltext in b.links:
            if pid in NOT_ENTRIES or pid in page.exclude:
                continue
            rest = b.text.replace(ltext, "", 1).strip() if ltext else b.text
            standalone = len(rest) < 25
            if page.fixed:
                if standalone or page.fixed == "all":
                    out.append((pid, page.label))
                continue
            # text between the start of the link's sentence and the link: "Second prize goes to ... with"
            before = re.split(r"[.!?]\s", b.text.split(ltext)[0])[-1][-60:] if ltext and ltext in b.text else ""
            specific = (canon(b.row_label, page.label)
                        or (b.heading and place(rest))
                        or place(before) or place(ltext)
                        or (b.heading and standalone and place(nxt))
                        or canon(short_label(before) if standalone else None, page.label)
                        or canon(line_label, page.label))
            sect = canon(section, page.label)
            if specific and sect and "Mention" in sect and "Mention" not in specific:
                label = f"Honorable Mention: {specific}"
            else:
                label = specific or sect or page.label
            out.append((pid, label))
    return out


def announcement(page: Page) -> tuple[str, list[tuple[int, str]]]:
    """(page URL, [(project id, label)])."""
    if page.ref.startswith("/contest/"):
        s = BeautifulSoup(get_io(page.ref), "lxml")
        root = s.select_one(".post-content")
        return IO + page.ref, extract(root, page) if root else []
    slug = page.ref.strip("/").split("/")[-1]
    posts = fetch_json(WP, params={"slug": slug, "_fields": "link,content"})
    if not posts:
        raise FetchError(page.ref, 404, "post not found")
    root = BeautifulSoup(posts[0]["content"]["rendered"], "lxml")
    return posts[0]["link"], extract(root, page)


# ---------------------------------------------------------------- hackathon / project pages

def iso(m: re.Match) -> str | None:
    mon = MONTHS.get(m.group(1)[:3].lower())
    return date(int(m.group(3)), mon, int(m.group(2))).isoformat() if mon else None


def contest_hackathon(c: Contest, first_url: str) -> Hackathon:
    if c.contest_id is None:
        return Hackathon(id=f"{SOURCE}:{c.key}", name=c.name or c.key, url=first_url, organizer="Hackaday")
    try:
        html = get_io(f"/contest/{c.contest_id}")
    except FetchError as e:
        log(f"  contest page {c.contest_id} unavailable ({e}); using announcement URL")
        return Hackathon(id=f"{SOURCE}:{c.key}", name=c.name or c.key, url=first_url, organizer="Hackaday")
    s = BeautifulSoup(html, "lxml")
    name = s.select_one(".headline h1") or s.select_one("h1")
    head = s.select_one(".headline")
    span = head.get_text(" ", strip=True) if head else ""
    dates = [iso(m) for m in DATE.finditer(span.replace("Februrary", "February"))]
    canon = s.find("link", rel="canonical")
    return Hackathon(
        id=f"{SOURCE}:{c.key}",
        name=name.get_text(" ", strip=True) if name else (c.name or c.key),
        url=canon["href"] if canon and canon.get("href") else f"{IO}/contest/{c.contest_id}",
        start=dates[0] if dates else None,
        end=dates[1] if len(dates) > 1 else None,
        organizer="Hackaday",
    )


def section_text(s: BeautifulSoup, sel: str) -> str | None:
    el = s.select_one(sel)
    if not el:
        return None
    for br in el.find_all("br"):
        br.replace_with("\n")
    for blk in el.find_all(list(BLOCKS)):
        blk.insert_before("\n")
    # project text is stored HTML-escaped twice ("&amp;#x20AC;"), so one layer survives parsing
    t = re.sub(r"[ \t\r\f\v\xa0]+", " ", unescape(el.get_text("")))
    t = re.sub(r"\n\s*\n\s*(\n\s*)+", "\n\n", t)
    t = "\n".join(line.strip() for line in t.split("\n")).strip()
    return t or None


def project(pid: int, labels: list[str], hk: Hackathon) -> Project | None:
    try:
        html = get_io(f"/project/{pid}")
    except FetchError as e:
        log(f"  project {pid}: {e}")
        return None
    s = BeautifulSoup(html, "lxml")
    if "This project does not exist anymore" in html:   # deleted projects are served with status 200
        log(f"  project {pid}: deleted")
        return None
    h1 = s.select_one(".headline h1") or s.select_one("h1")
    title = h1.get_text(" ", strip=True) if h1 else None
    if not title or title == "Become a Hackaday.io member":
        log(f"  project {pid}: no title")
        return None
    canon = s.find("link", rel="canonical")
    url = canon["href"] if canon and canon.get("href", "").startswith("http") else f"{IO}/project/{pid}"
    summary = s.find("meta", attrs={"name": "description"})
    tagline = unescape(summary.get("content", "")).strip() if summary else None
    parts = [section_text(s, ".section-description .description"), section_text(s, ".section-details .post-content")]
    desc = "\n\n".join(p for p in parts if p)
    if tagline and tagline not in desc[:len(tagline) + 5]:
        desc = f"{tagline}\n\n{desc}" if desc else tagline
    desc = EMAIL.sub("", desc).strip() or None
    tags = []
    for a in s.select(".section-tags a"):
        t = a.get_text(" ", strip=True).lower()
        if t and t not in STATUS_TAGS and not TAG_JUNK.search(t) and t not in tags:
            tags.append(t)
    links = [a["href"] for a in s.select(".section-links a[href]") if a["href"].startswith("http")]
    return Project(
        id=f"{SOURCE}:{pid}",
        source=SOURCE,
        url=url,
        title=title,
        hackathon=hk,
        tagline=tagline or None,
        description=desc,
        tech=tags,
        links=list(dict.fromkeys(links)),
        prizes=labels,
    )


def indexed_contests() -> set[int]:
    ids: set[int] = set()
    for page in range(1, 20):
        found = {int(i) for i in re.findall(r'href="/contest/(\d+)-', fetch(f"{IO}/contests?page={page}&sort=date",
                                                                         max_age=86400))}
        if not found - ids:
            break
        ids |= found
    return ids


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--limit", type=int, help="only the first N contests")
    args = ap.parse_args()
    set_interval("hackaday.io", IO_INTERVAL)
    set_interval("hackaday.com", 1.0)
    known = {c.contest_id for c in CONTESTS} | NO_WINNERS
    for cid in sorted(indexed_contests() - known):
        log(f"NOTE: contest {cid} on hackaday.io/contests has no entry in CONTESTS")
    contests = CONTESTS[: args.limit] if args.limit else CONTESTS
    out: list[Project] = []
    for i, c in enumerate(contests, 1):
        winners: dict[int, list[str]] = {}
        urls = []
        for page in c.pages:
            try:
                url, found = announcement(page)
            except FetchError as e:
                log(f"  {page.ref}: {e}")
                continue
            urls.append(url)
            for pid, label in found:
                labels = winners.setdefault(pid, [])
                if label not in labels:
                    labels.append(label)
            log(f"  {page.ref}: {len(found)} links, {len({p for p, _ in found})} projects")
        hk = contest_hackathon(c, urls[0] if urls else IO)
        n = 0
        for pid, labels in winners.items():
            labels = [lb for lb in labels if lb != "Winner"] or labels
            p = project(pid, labels, hk)
            if p:
                out.append(p)
                n += 1
        log(f"[{i}/{len(contests)}] {hk.id} {hk.name!r} ({hk.start}): {n}/{len(winners)} projects")
    n = write_jsonl(RAW_DIR / f"{SOURCE}.jsonl", out)
    log(f"wrote {n} records")


if __name__ == "__main__":
    main()
