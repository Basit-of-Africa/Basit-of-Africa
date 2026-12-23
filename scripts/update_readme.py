"""Redraw the profile's cards. Standard library only.

If GitHub can't be reached, the cards stay as they are.
"""
import json
import os
import sys
import urllib.request
from collections import Counter
from pathlib import Path

import cards

ROOT = Path(__file__).resolve().parent.parent
ASSETS = ROOT / "assets"
USER = os.environ.get("GITHUB_REPOSITORY_OWNER", "Basit-of-Africa")

QUERY = """
query($login: String!, $after: String) {
  user(login: $login) {
    contributionsCollection { contributionCalendar {
      totalContributions
      weeks { contributionDays { contributionCount } }
    } }
    repositories(first: 100, after: $after, privacy: PUBLIC, isFork: false, ownerAffiliations: OWNER) {
      pageInfo { hasNextPage endCursor }
      nodes {
        name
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


def draw(name, render):
    for theme, colors in cards.THEMES.items():
        (ASSETS / f"{name}-{theme}.svg").write_text(render(colors), encoding="utf-8")


def main():
    try:
        calendar, repos = github()
    except (OSError, ValueError, KeyError, TypeError) as e:
        print(f"::error::Cards not refreshed: {e!r}")
        return 1
    sizes, colors = Counter(), {}
    for edge in (e for r in repos for e in r["languages"]["edges"]):
        sizes[edge["node"]["name"]] += edge["size"]
        colors[edge["node"]["name"]] = edge["node"]["color"]
    draw("banner", lambda t: cards.banner(calendar, t))
    draw("contributions", lambda t: cards.contributions(calendar, len(repos), t))
    if sizes:
        draw("languages", lambda t: cards.languages(sizes, colors, t))
    return 0


if __name__ == "__main__":
    sys.exit(main())
