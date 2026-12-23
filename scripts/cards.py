"""Draws the SVG cards shown on the profile, one file per GitHub theme."""
from html import escape

W = 840
FONT = "-apple-system,BlinkMacSystemFont,'Segoe UI','Noto Sans',Helvetica,Arial,sans-serif"
THEMES = {
    "light": dict(bg="#ffffff", line="#d1d9e0", ink="#1f2328", soft="#59636e", accent="#0a7d4f",
                  heat=["#ebedf0", "#b5e3c8", "#5cbf8a", "#1f9560", "#0a5c3a"]),
    "dark": dict(bg="#0d1117", line="#3d444d", ink="#f0f6fc", soft="#9198a1", accent="#3ecf8e",
                 heat=["#1b222b", "#0f4a31", "#15774d", "#24a76d", "#5fe3a6"]),
}
LEVELS = ["NONE", "FIRST_QUARTILE", "SECOND_QUARTILE", "THIRD_QUARTILE", "FOURTH_QUARTILE"]


def text(x, y, body, size, fill, weight=400, anchor="start"):
    return (f'<text x="{x:g}" y="{y:g}" font-size="{size}" font-weight="{weight}" '
            f'fill="{fill}" text-anchor="{anchor}">{escape(str(body))}</text>')


def card(height, label, body, t):
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {height}" width="{W}" '
            f'height="{height}" role="img" aria-label="{escape(label)}" font-family="{FONT}">'
            f'<rect x=".5" y=".5" width="{W - 1}" height="{height - 1}" rx="12" fill="{t["bg"]}" '
            f'stroke="{t["line"]}"/>{"".join(body)}</svg>\n')


def pending(t):
    return card(120, "Waiting for the first update",
                [text(W / 2, 66, "Appears after the first update", 18, t["soft"], anchor="middle")], t)


def streaks(days):
    """(current, longest) run of days with a contribution. Today may still be empty."""
    longest = run = 0
    for d in days:
        run = run + 1 if d["contributionCount"] else 0
        longest = max(longest, run)
    if days and not days[-1]["contributionCount"]:
        days = days[:-1]
    current = 0
    for d in reversed(days):
        if not d["contributionCount"]:
            break
        current += 1
    return current, longest


def contributions(calendar, repo_count, t):
    weeks = calendar["weeks"][-53:]
    current, longest = streaks([d for w in weeks for d in w["contributionDays"]])
    total = calendar["totalContributions"]
    stats = [(f"{total:,}", "contributions, past year"), (current, "day streak now"),
             (longest, "day best streak"), (repo_count, "public projects")]
    body = []
    for i, (value, name) in enumerate(stats):
        x = 32 + i * 202
        body += [text(x, 62, value, 38, t["accent"], 700), text(x, 90, name, 16, t["soft"])]
    left, step, month, last_x = 32, 14.7, None, -99
    for i, week in enumerate(weeks):
        x = left + i * step
        first = week["contributionDays"][0]["date"]
        if first[:7] != month:
            month = first[:7]
            if x - last_x > 40 and i < len(weeks) - 2:
                name = "Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec".split()[int(first[5:7]) - 1]
                body.append(text(x, 134, name, 13, t["soft"]))
                last_x = x
        for d in week["contributionDays"]:
            fill = t["heat"][LEVELS.index(d["contributionLevel"])]
            body.append(f'<rect x="{x:.1f}" y="{144 + d["weekday"] * step:.1f}" width="11.7" '
                        f'height="11.7" rx="2.5" fill="{fill}"/>')
    label = (f"{total} contributions in the last year, current streak {current} days, "
             f"best streak {longest} days, {repo_count} public projects")
    return card(272, label, body, t)


def languages(sizes, colors, t):
    """Share of code by language: the top seven, with the rest as Other."""
    total = sum(sizes.values())
    top = sorted(sizes.items(), key=lambda kv: -kv[1])[:7]
    rest = total - sum(n for _, n in top)
    if rest:
        top.append(("Other", rest))
    body = [text(32, 46, "Languages in my public projects", 20, t["ink"], 600),
            f'<clipPath id="c"><rect x="32" y="66" width="{W - 64}" height="16" rx="8"/></clipPath>',
            '<g clip-path="url(#c)">']
    x = 32
    for name, size in top:
        w = (W - 64) * size / total
        body.append(f'<rect x="{x:.2f}" y="66" width="{w:.2f}" height="16" '
                    f'fill="{escape(colors.get(name) or t["soft"])}" stroke="{t["bg"]}" stroke-width="2"/>')
        x += w
    body.append("</g>")
    for i, (name, size) in enumerate(top):
        x, y = 32 + i % 4 * 196, 118 + i // 4 * 32
        body += [f'<circle cx="{x + 6}" cy="{y - 5}" r="6" fill="{escape(colors.get(name) or t["soft"])}" '
                 f'stroke="{t["line"]}"/>',
                 text(x + 20, y, f"{name} {100 * size / total:.1f}%", 16, t["ink"])]
    label = "Languages: " + ", ".join(f"{n} {100 * s / total:.1f}%" for n, s in top)
    return card(118 + (len(top) - 1) // 4 * 32 + 28, label, body, t)
