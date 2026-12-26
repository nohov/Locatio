"""Personal projects by well-known builders, from GitHub, X and Hacker News.

- GitHub: repositories created since ``SINCE`` with ``MIN_STARS``, on a personal account (not
  a company's) whose owner has ``MIN_FOLLOWERS`` or works at a company in ``COMPANIES``.
  Profiles give the employer, personal website and X handle.
- X: posts since ``SINCE`` with ``MIN_LIKES`` where someone shows a thing they built themselves.
  Looks at everyone who owns a ``MIN_STARS`` repository and lists an X handle, plus ``X_HANDLES``,
  if they have ``MIN_X_FOLLOWERS``, or a notable employer and ``MIN_FOLLOWERS`` on X. Read through
  the free FxTwitter API (https://docs.fxembed.com/api/introduction/). Only posts with a picture or
  video: its media timeline is reliable, its plain timeline fails at random (FxEmbed issue 2850).
- Hacker News: "Show HN" posts since ``SINCE`` with ``MIN_POINTS``. Mostly personal sites.

Written to ``data/builders/``, apart from ``data/raw``, because these aren't hackathon winners
and must not enter the novelty ranking.

    python -m sources.builders      # needs the GitHub CLI, logged in; pages cached in data/work/builders
"""
from __future__ import annotations

import hashlib
import html
import json
import re
import subprocess
import sys
import time
import unicodedata
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime, timedelta, timezone

from locatio.schema import EMAIL, ROOT, Hackathon, Project, write_jsonl

SINCE = date(2024, 1, 1)
MIN_STARS = 500
MIN_FOLLOWERS = 2000
MIN_COMPANY_FOLLOWERS = 100     # filters out empty profiles that merely claim an employer
MIN_POINTS = 250
MIN_X_FOLLOWERS = 10_000
MIN_LIKES = 500
X_PAGES = 8                     # newest posts first, so a very frequent poster's older ones are missed
X_HANDLES = ("levelsio", "karpathy")   # people to always check; add anyone whose taste you trust
MAX_PER_OWNER = 5               # a prolific builder's most-starred ones
WORKERS = 4                     # GitHub throttles more parallel searches than this
X_WORKERS = 8                   # about 7 requests a second; the API allows 16
X_ROUNDS = 4                    # tries for each person
X_MINUTES = 45                  # then stop, even in the middle of an outage
OUT = ROOT / "data" / "builders"
CACHE = ROOT / "data" / "work" / "builders"

COMPANIES = re.compile(
    r"(?<![\w-])(anthropic|openai|(google )?deepmind|google|x\.?ai|mistral(ai)?|deepseek(-ai)?|thinking machines|safe superintelligence|ssi|cursor|anysphere|"
    r"cognition|vercel|figma|linear|stripe|cloudflare|nvidia|tesla|spacex|neuralink|apple|meta|facebook|microsoft|github|hugging ?face|perplexity|"
    r"modal( labs)?|replit|supabase|databricks|jane street|oven(-sh)?|bun|shopify|notion|ramp|palantir|anduril|physical intelligence|netflix|"
    r"jetbrains|tailwind ?labs|astral(-sh)?|zed( industries)?|raycast|midjourney|runway|elevenlabs|black forest labs|together ?ai|groq|cerebras|"
    r"tinygrad|comma ?ai|commaai|y ?combinator|discord|browserbase|langchain|ollama|unsloth|pytorch|allen ai|ai2|stanford|mit|berkeley|cmu)(?![\w-])", re.I)
FORMER = re.compile(r"\b(ex|former|formerly|prev|previously|student)\b", re.I)

# Popular, but nothing was built: lists, courses, notes, config, prompt packs, and piracy or proxy lists.
NOT_A_PROJECT = re.compile(
    r"\bawesome\b|curated|collection of|list of|interview|roadmap|cheat ?sheet|tutorial|\bcourses?\b|\blessons?\b|\bbooks?\b|\bnotes\b|dotfiles|"
    r"\bprompts?\b|system.prompts|\bskills?\b|cursor.?rules|agent.rules|\bguide\b|handbook|curriculum|examples\b|boilerplate|starter|template|"
    r"learning resources|workshop|slides|\bpapers\b|v2ray|proxy list|free vpn|crack|keygen|activat(or|ion)|cheats?\b|iptv|leaked|homework|udemy|leetcode|"
    r"\bsample (code|repo)|for beginners?|\bclone (using|of|with|built)|portfolio|portafolio|proyectos|\btips\b|bootcamp|zero.to.hero|deprecated|no longer maintained|^archived|\barchived\.|comfyui|\bcurso\b|desde cero|pi network|make money|making money|seo\b", re.I)
# Teaching channels, whose repositories are lesson code, and an account whose basic apps have star counts that don't fit them.
SKIP_OWNERS = {"ahmadhassan-bted", "adrianhajdin", "hiteshchoudhary", "iam-veeramalla", "midudev", "mouredev", "krishnaik06", "navinreddy20", "codewithharry", "mschwarzmueller",
            "bradtraversy", "gustavoguanabara", "piyushgarg-dev", "burakorkmez", "sunnysavita10", "ashishps1", "codewithmosh", "wesbos", "fireship-io"}

SEARCH = """query($q:String!,$after:String){search(type:REPOSITORY,first:100,after:$after,query:$q){repositoryCount pageInfo{hasNextPage endCursor}
nodes{...on Repository{nameWithOwner name description url homepageUrl stargazerCount createdAt primaryLanguage{name} repositoryTopics(first:8){nodes{topic{name}}}
owner{__typename login ...on User{name company websiteUrl twitterUsername followers{totalCount}}}}}}}"""


def log(msg: str) -> None:
    print(f"[builders] {msg}", file=sys.stderr, flush=True)


def graphql(query: str, **variables: str) -> dict:
    """Cached, retried GitHub query through the logged-in ``gh`` CLI."""
    path = CACHE / (hashlib.sha1(json.dumps([query, variables], sort_keys=True).encode()).hexdigest() + ".json")
    if path.exists():
        return json.loads(path.read_text(encoding="utf-8"))
    args = ["gh", "api", "graphql", "-f", f"query={query}"]
    for name, value in variables.items():
        args += ["-f", f"{name}={value}"]
    for attempt in range(5):
        run = subprocess.run(args, capture_output=True, text=True, timeout=90)
        data = (json.loads(run.stdout).get("data") if run.stdout.startswith("{") else None) or {}
        if any(data.values()):   # a deleted repo gives a partial answer, which is fine
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(json.dumps(data), encoding="utf-8")
            return data
        time.sleep(5 * 2 ** attempt)
    raise RuntimeError(f"GitHub query failed: {run.stderr.strip()[:300]}")


def search_repos(start: date, end: date) -> list[dict]:
    """Every matching repository created from start to end. Search stops at 1,000 results, so longer spans are halved."""
    q = f"created:{start}..{end} stars:>={MIN_STARS} fork:false"
    found = graphql(SEARCH, q=q)["search"]
    if found["repositoryCount"] > 1000 and start < end:
        middle = start + (end - start) // 2
        return search_repos(start, middle) + search_repos(middle + timedelta(days=1), end)
    nodes = found["nodes"]
    while found["pageInfo"]["hasNextPage"]:
        found = graphql(SEARCH, q=q, after=found["pageInfo"]["endCursor"])["search"]
        nodes += found["nodes"]
    return [n for n in nodes if n]


def employer(company: str | None) -> str | None:
    """The well-known company a profile names as current, tidied for display."""
    for part in re.split(r"[,|/;&]| and |(?<=\w) (?=@)", company or ""):
        if COMPANIES.search(part) and not FORMER.search(part):
            return part.strip().lstrip("@").strip()
    return None


def is_project(name: str, text: str) -> bool:
    letters = [c for c in text if c.isalpha()]
    english = len(letters) >= 12 and sum(c.isascii() for c in letters) / len(letters) > 0.8
    return english and not NOT_A_PROJECT.search(f"{re.sub('[-_.]', ' ', name)} {text}")


def qualifies(repo: dict) -> bool:
    owner = repo["owner"]
    if owner["__typename"] != "User" or owner["login"].lower() in SKIP_OWNERS or not is_project(repo["name"], repo["description"] or ""):
        return False
    followers = owner["followers"]["totalCount"]
    return followers >= MIN_FOLLOWERS or (followers >= MIN_COMPANY_FOLLOWERS and employer(owner["company"]) is not None)


def web(url: str | None) -> str | None:
    url = (url or "").strip()
    if not url or " " in url or "." not in url or EMAIL.fullmatch(re.sub(r"^(https?://|mailto:)", "", url)):
        return None
    return url if re.match(r"https?://", url, re.I) else None if ":" in url.split("/")[0] else "https://" + url


def readmes(repos: list[dict]) -> dict[str, str]:
    """Opening of each README, as plain text."""
    out: dict[str, str] = {}

    def batch(chunk: list[dict]) -> None:
        parts = []
        for i, repo in enumerate(chunk):
            owner, name = repo["nameWithOwner"].split("/")
            files = " ".join(f'f{j}:object(expression:"HEAD:{f}"){{...on Blob{{text}}}}' for j, f in enumerate(("README.md", "readme.md", "Readme.md")))
            parts.append(f'r{i}:repository(owner:{json.dumps(owner)},name:{json.dumps(name)}){{{files}}}')
        data = graphql("query{" + " ".join(parts) + "}")
        for i, repo in enumerate(chunk):
            files = data.get(f"r{i}") or {}
            out[repo["nameWithOwner"]] = plain(next((f["text"] for f in files.values() if f and f.get("text")), ""))

    with ThreadPoolExecutor(WORKERS) as pool:
        list(pool.map(batch, [repos[i:i + 20] for i in range(0, len(repos), 20)]))
    return out


def plain(markdown: str, limit: int = 2500) -> str:
    text = re.sub(r"```.*?```|<!--.*?-->|!\[[^\]]*\]\([^)]*\)|<[^>]+>", " ", markdown[:20000], flags=re.S)
    text = re.sub(r"\[([^\]]*)\]\([^)]*\)|https?://\S+", r"\1", text)
    return " ".join(re.sub(r"[#*`|>]+", " ", EMAIL.sub("[email]", html.unescape(text))).split())[:limit]


def popular_repos() -> list[dict]:
    days = range(0, (date.today() - SINCE).days + 1, 20)   # 20 days usually fits under search's 1,000 results
    spans = [(SINCE + timedelta(d), min(SINCE + timedelta(d + 19), date.today())) for d in days]
    with ThreadPoolExecutor(WORKERS) as pool:
        return [repo for repos in pool.map(lambda m: search_repos(*m), spans) for repo in repos]


def github(found: list[dict]) -> list[Project]:
    by_owner: dict[str, list[dict]] = {}
    for repo in {r["nameWithOwner"]: r for r in found if qualifies(r)}.values():
        by_owner.setdefault(repo["owner"]["login"], []).append(repo)
    kept = [r for repos in by_owner.values() for r in sorted(repos, key=lambda r: -r["stargazerCount"])[:MAX_PER_OWNER]]
    log(f"github: {len(found):,} repositories with {MIN_STARS}+ stars, {len(kept):,} by well-known builders")
    text = readmes(kept)
    out = []
    for repo in kept:
        owner = repo["owner"]
        who = [owner["name"] or owner["login"], employer(owner["company"]), f"{owner['followers']['totalCount']:,} GitHub followers"]
        site, handle = web(owner["websiteUrl"]), owner["twitterUsername"]
        created = repo["createdAt"][:10]
        out.append(Project(
            id=f"github:{repo['nameWithOwner']}", source="github", url=web(repo["homepageUrl"]) or repo["url"], title=repo["name"],
            hackathon=Hackathon(f"github:{owner['login']}", ", ".join(filter(None, who)), site or f"https://github.com/{owner['login']}", created, created),
            tagline=repo["description"], description=text.get(repo["nameWithOwner"]) or None,
            tech=[x.lower() for x in [(repo["primaryLanguage"] or {}).get("name"), *(t["topic"]["name"] for t in repo["repositoryTopics"]["nodes"])] if x],
            links=[x for x in (repo["url"], site, f"https://x.com/{handle}" if handle else None) if x],
            prizes=[f"{repo['stargazerCount']:,} GitHub stars"]))
    return out


# The post opens with "I built…", "my side project…" or "Introducing…", and speaks for one person, not a company.
MADE = re.compile(
    r"(?<!stuff )(?<!things )\bI(?:'ve| have)? (?:\w+ ){0,2}?(?:built|made|created|wrote|coded|vibe.?coded|shipped|launched|released|open.?sourced|trained|designed|"
    r"hacked|reverse.engineered|ported)\b|\bmy (?:new|latest|side|weekend|hobby|pet) (?:\w+ )?(?:project|app|game|tool|library|site|website)\b|"
    r"\b(?:weekend|side) project\b|^\W*(?:introducing|announcing|presenting|meet)\b", re.I)
TEAM = re.compile(r"\b(we|we're|we've|our|team|joining|hiring)\b", re.I)
# Writing about things, personal news, and tools for spying on people.
NOT_A_LAUNCH = re.compile(r"\b(article|breakdown|blog ?post|new post|wrote about|essay|podcast|newsletter|talk|just bought|private instagram|osint(ers)?|pre-?order|documentary|tribute|magazine|generally available|"
                          r"first 3d print|(made|wrote) a (\w+ )?(video|song)|(new|cheaper) plan)\b|\b(made|raised) \$\d", re.I)
PROJECT_LINK = re.compile(r"https?://(?!(?:[\w-]+\.)?(?:x\.com|twitter\.com|t\.co|youtu\.be|youtube\.com)\b)[^\s)]+", re.I)


failures_in_a_row = 0


def fxtwitter(path: str) -> dict | None:
    """Cached API answer, or None if it failed. Failures aren't cached, so another run picks up where this one stopped."""
    global failures_in_a_row
    cached = CACHE / "x" / (hashlib.sha1(path.encode()).hexdigest() + ".json")
    if cached.exists():
        return json.loads(cached.read_text(encoding="utf-8"))
    if failures_in_a_row >= 3 * X_WORKERS:   # it has outages lasting minutes: slow to a trickle until something works
        time.sleep(30)
    # It refuses browser User-Agents, so name the client plainly.
    request = urllib.request.Request(f"https://api.fxtwitter.com/2/{path}", headers={"User-Agent": "idea-bank/1.0"})
    try:
        with urllib.request.urlopen(request, timeout=30) as response:
            data = json.load(response)
    except (OSError, ValueError):   # its outages look like 404s, so a missing account can't be told apart
        failures_in_a_row += 1
        return None
    failures_in_a_row = 0
    cached.parent.mkdir(parents=True, exist_ok=True)
    cached.write_text(json.dumps(data), encoding="utf-8")
    return data


def media_posts(handle: str, followers: int, stop: float) -> list[dict] | None:
    """Someone's picture and video posts back to SINCE, none if they have too few followers, or None if a page didn't load."""
    posts, cursor = [], ""
    since = datetime(SINCE.year, SINCE.month, SINCE.day, tzinfo=timezone.utc).timestamp()
    for _ in range(X_PAGES):
        path = f"profile/{handle}/media?count=100" + (f"&cursor={urllib.parse.quote(cursor, safe='')}" if cursor else "")
        data = fxtwitter(path) if time.time() < stop else None
        if data is None:
            return None
        page = data.get("results") or []
        posts += page
        cursor = (data.get("cursor") or {}).get("bottom")
        if page and page[0]["author"]["followers"] < followers:
            return []
        if not page or not cursor or page[-1]["created_timestamp"] < since:
            break
    return posts


def shows_project(post: dict) -> bool:
    text = unicodedata.normalize("NFKC", post["text"]).replace("’", "'")
    return bool(
        not post.get("reposted_by") and not post.get("replying_to") and post["likes"] >= MIN_LIKES
        and datetime.fromtimestamp(post["created_timestamp"], timezone.utc).date() >= SINCE
        and MADE.search(text[:140]) and not TEAM.search(text[:280]) and not NOT_A_LAUNCH.search(text[:280]) and is_project("", text)
        and ((post.get("media") or {}).get("videos") or PROJECT_LINK.search(text)))


def headline(words: str) -> str:
    """The sentence that says what was made, with the next one when it's too short to tell ("I made a website")."""
    sentences = re.split(r"(?<=[.!?])\s+", re.sub(r"^\W*(?:introducing|announcing|presenting|meet)\b[\s:.–—-]*", "", words, flags=re.I))
    start = next((i for i, s in enumerate(sentences) if MADE.search(s.replace("’", "'"))), 0)
    title = sentences[start]
    if len(title) < 30 and MADE.search(title.replace("’", "'")):
        title = " ".join(sentences[start:start + 2])
    return title.rstrip(" :.") or words


def from_post(post: dict, company: str | None) -> Project:
    text = unicodedata.normalize("NFKC", post["text"])
    link = PROJECT_LINK.search(text)
    url = link.group().rstrip(".,!") if link else post["url"]
    words = " ".join(re.sub(r":?\s*https?://\S+", ". ", text).split()).replace(" .", ".")
    title = headline(words)
    author = post["author"]
    who = [author["name"], company, f"{author['followers']:,} X followers"]
    created = datetime.fromtimestamp(post["created_timestamp"], timezone.utc).date().isoformat()
    return Project(
        id=f"x:{post['id']}", source="x", url=url, title=title if len(title) <= 100 else title[:99].rsplit(" ", 1)[0] + "…",
        hackathon=Hackathon(f"x:{author['screen_name']}", ", ".join(filter(None, who)), f"https://x.com/{author['screen_name']}", created, created),
        tagline=words, links=list(dict.fromkeys(x for x in (post["url"], web((author.get("website") or {}).get("url"))) if x)),
        prizes=[f"{post['likes']:,} likes on X"])


def x(found: list[dict]) -> list[Project]:
    people: dict[str, str | None] = {h: None for h in X_HANDLES}
    for owner in sorted((repo["owner"] for repo in found if repo["owner"]["__typename"] == "User"), key=lambda o: -o["followers"]["totalCount"]):
        handle = (owner.get("twitterUsername") or "").lower()
        if re.fullmatch(r"\w{1,15}", handle) and owner["login"].lower() not in SKIP_OWNERS:
            people[handle] = employer(owner["company"])

    stop = time.time() + X_MINUTES * 60
    timelines: dict[str, list[dict]] = {}
    for _ in range(X_ROUNDS):
        todo = [h for h in people if h not in timelines]
        with ThreadPoolExecutor(X_WORKERS) as pool:
            loaded = pool.map(lambda h: media_posts(h, MIN_FOLLOWERS if people[h] else MIN_X_FOLLOWERS, stop), todo)
            timelines |= {h: posts for h, posts in zip(todo, loaded) if posts is not None}
        log(f"x: {len(timelines):,} of {len(people):,} people checked")
    out = []
    for handle, posts in timelines.items():
        best = sorted({p["id"]: p for p in posts if shows_project(p)}.values(), key=lambda p: -p["likes"])
        out += [from_post(p, people[handle]) for p in best[:MAX_PER_OWNER]]
    log(f"x: {sum(bool(p) for p in timelines.values()):,} have the following, {sum(map(len, timelines.values())):,} posts read, {len(out):,} show a project; "
        f"{len(people) - len(timelines):,} people didn't load (gone, or an outage: run again to retry them)")
    return out


def hackernews() -> list[Project]:
    out = []
    now = int(time.time())
    for year in range(SINCE.year, date.today().year + 1):
        start, end = (int(datetime(y, 1, 1, tzinfo=timezone.utc).timestamp()) for y in (year, year + 1))
        url = ("https://hn.algolia.com/api/v1/search_by_date?tags=show_hn&hitsPerPage=1000"
               f"&numericFilters=points%3E={MIN_POINTS},created_at_i%3E={start},created_at_i%3C{min(end, now)}")
        with urllib.request.urlopen(url, timeout=60) as response:
            hits = json.load(response)["hits"]
        for hit in hits:
            title = re.sub(r"^Show HN:\s*", "", hit["title"], flags=re.I)
            name, _, pitch = re.sub(r"\s+[-–—]+\s+", "\0", title, count=1).partition("\0")
            if not is_project("", title):
                continue
            post = f"https://news.ycombinator.com/item?id={hit['objectID']}"
            created = hit["created_at"][:10]
            out.append(Project(
                id=f"hackernews:{hit['objectID']}", source="hackernews", url=hit.get("url") or post, title=name,
                hackathon=Hackathon(f"hackernews:{hit['author']}", f"{hit['author']} on Hacker News", post, created, created),
                tagline=pitch or None, description=plain(hit.get("story_text") or "") or None,
                links=list(dict.fromkeys(x for x in (hit.get("url"), post) if x)), prizes=[f"{hit['points']:,} Hacker News points"]))
    log(f"hackernews: {len(out):,} Show HN posts with {MIN_POINTS}+ points")
    return out


def main() -> None:
    found = popular_repos()
    for name, projects in (("hackernews", hackernews), ("github", lambda: github(found)), ("x", lambda: x(found))):
        log(f"wrote {write_jsonl(OUT / f'{name}.jsonl', projects()):,} to data/builders/{name}.jsonl")


if __name__ == "__main__":
    main()
