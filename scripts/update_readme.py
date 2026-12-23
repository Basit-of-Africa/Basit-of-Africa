"""Refresh the profile's cards and the generated parts of its README.

Standard library only. Text between <!--NAME:START--> and <!--NAME:END--> is
replaced. If a source can't be reached, what it feeds stays as it is.
"""
import html
import json
import os
import re
import sys
import urllib.request
from collections import Counter
from datetime import datetime
from pathlib import Path

import cards

ROOT = Path(__file__).resolve().parent.parent
README = ROOT / "README.md"
ASSETS = ROOT / "assets"
USER = os.environ.get("GITHUB_REPOSITORY_OWNER", "Basit-of-Africa")
METRICO = "https://metrico-ten.vercel.app/api/v1/datasets?per_page=100"
SHOW = 6
HIDE = set()  # repository names to keep out of the recent list, e.g. {"scratch"}

QUERY = """
query($login: String!, $after: String) {
  user(login: $login) {
    contributionsCollection { contributionCalendar {
      totalContributions
      weeks { contributionDays { date weekday contributionCount contributionLevel } }
    } }
    repositories(first: 100, after: $after, privacy: PUBLIC, isFork: false, ownerAffiliations: OWNER) {
      pageInfo { hasNextPage endCursor }
      nodes {
        name url description pushedAt isArchived
        primaryLanguage { name }
        languages(first: 20, orderBy: {field: SIZE, direction: DESC}) { edges { size node { name color } } }
      }
    }
  }
}"""


def load(url, body=None, headers=None):
    request = urllib.request.Request(
        url, data=json.dumps(body).encode() if body else None,
        headers={"User-Agent": "profile-readme", "Accept": "application/json", **(headers or {})})
    with urllib.request.urlopen(request, timeout=30) as r:
        return json.load(r)


def github():
    """(contribution calendar, public non-fork repositories)"""
    headers = {"Authorization": f"Bearer {os.environ['GITHUB_TOKEN']}", "Content-Type": "application/json"}
    repos, after = [], None
    while True:
        reply = load("https://api.github.com/graphql",
                     {"query": QUERY, "variables": {"login": USER, "after": after}}, headers)
        if reply.get("errors"):
            raise ValueError(reply["errors"][0]["message"])
        user = reply["data"]["user"]
        repos += user["repositories"]["nodes"]
        page = user["repositories"]["pageInfo"]
        if not page["hasNextPage"]:
            break
        after = page["endCursor"]
    repos = [r for r in repos if r["name"].lower() != USER.lower()]
    return user["contributionsCollection"]["contributionCalendar"], repos


def clean(text):
    text = html.escape(" ".join(text.split()), quote=False)
    return re.sub(r"([\\`*_\[\]|])", r"\\\1", text)


def recent(repos, written):
    """Newest repositories that the README doesn't already feature."""
    picked = sorted(
        (r for r in repos if not r["isArchived"] and r["name"] not in HIDE
         and f'"{r["url"].lower()}"' not in written.lower()),
        key=lambda r: r["pushedAt"] or "", reverse=True)[:SHOW]
    lines = []
    for r in picked:
        day = datetime.strptime(r["pushedAt"][:10], "%Y-%m-%d")
        meta = " · ".join(filter(None, [(r["primaryLanguage"] or {}).get("name"), f"{day.day} {day:%b %Y}"]))
        about = f"<br>{clean(r['description'])}" if r["description"] else ""
        lines.append(f"- **[{clean(r['name'])}]({r['url']})** · {meta}{about}")
    return "\n" + "\n".join(lines) + "\n"


def draw(name, render):
    for theme, colors in cards.THEMES.items():
        (ASSETS / f"{name}-{theme}.svg").write_text(render(colors), encoding="utf-8")


def replace(text, name, body):
    pattern = re.compile(rf"(<!--{name}:START-->).*?(<!--{name}:END-->)", re.S)
    text, n = pattern.subn(lambda m: m[1] + body + m[2], text)
    if n != 1:
        raise SystemExit(f"README needs exactly one {name} section, found {n}")
    return text


def main():
    text = README.read_text(encoding="utf-8")
    ok = True
    try:
        calendar, repos = github()
        text = replace(text, "ACTIVITY", recent(repos, replace(text, "ACTIVITY", "")))
        sizes, colors = Counter(), {}
        for edge in (e for r in repos for e in r["languages"]["edges"]):
            sizes[edge["node"]["name"]] += edge["size"]
            colors[edge["node"]["name"]] = edge["node"]["color"]
        draw("contributions", lambda t: cards.contributions(calendar, len(repos), t))
        if sizes:
            draw("languages", lambda t: cards.languages(sizes, colors, t))
    except (OSError, ValueError, KeyError, TypeError) as e:
        print(f"::error::GitHub data not refreshed: {e!r}")
        ok = False
    try:
        sourced = sum(1 for d in load(METRICO)["data"] if not d.get("demo"))
        if sourced:
            text = replace(text, "METRICO", f"{sourced} sourced datasets live")
    except (OSError, ValueError, KeyError) as e:
        print(f"::warning::Metrico count not refreshed: {e!r}")  # its downtime shouldn't fail the run
    README.write_text(text, encoding="utf-8")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
