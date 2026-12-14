#!/usr/bin/env python3
"""Render GitHub stats and top-languages SVG cards for the profile README.

Standard library only. Uses the `gh` CLI, authenticated via GH_TOKEN (or local login).
Writes dist/stats.svg and dist/languages.svg. Runs daily from .github/workflows/stats.yml.
"""
import html
import json
import os
import subprocess
from pathlib import Path

USER = os.environ.get("PROFILE_USER", "YashSingh11042004")
OUT = Path(os.environ.get("OUT_DIR", "dist"))
W, H = 440, 215
FONT = "'Segoe UI', Ubuntu, Helvetica, Arial, sans-serif"
OTHER_COLOR = "#6e7681"
GREEN = "#3fb950"

# Colors used by GitHub's linguist for common languages; fallback is grey.
LANG_COLORS = {
    "Python": "#3572A5", "TypeScript": "#3178c6", "JavaScript": "#f1e05a",
    "Go": "#00ADD8", "Rust": "#dea584", "Java": "#b07219", "HTML": "#e34c26",
    "CSS": "#563d7c", "Shell": "#89e051", "Jupyter Notebook": "#DA5B0B",
    "C++": "#f34b7d", "C": "#555555", "Dockerfile": "#384d54", "Kotlin": "#A97BFF",
    "Dart": "#00B4AB", "Ruby": "#701516", "PHP": "#4F5D95", "Swift": "#F05138",
}

QUERY = """
query($login: String!) {
  user(login: $login) {
    createdAt
    followers { totalCount }
    repositories(ownerAffiliations: OWNER, privacy: PUBLIC, isFork: false, first: 100) {
      totalCount
      nodes { name stargazerCount }
    }
    contributionsCollection {
      contributionCalendar {
        totalContributions
        weeks { contributionDays { date contributionCount } }
      }
      totalCommitContributions
      totalPullRequestContributions
      totalIssueContributions
    }
  }
}
"""


def gh(*args: str) -> str:
    return subprocess.run(["gh", *args], check=True, capture_output=True, text=True).stdout


def gh_json(*args: str):
    return json.loads(gh(*args))


def esc(text: str) -> str:
    return html.escape(str(text), quote=True)


def card_open(title: str, subtitle: str, label: str) -> list[str]:
    return [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}" role="img" aria-label="{esc(label)}">',
        "<defs>",
        '<linearGradient id="bg" x1="0" y1="0" x2="1" y2="1">',
        '<stop offset="0" stop-color="#0d1117"/>',
        '<stop offset="1" stop-color="#161b22"/>',
        "</linearGradient>",
        "</defs>",
        f'<rect x="0.5" y="0.5" width="{W - 1}" height="{H - 1}" rx="12" fill="url(#bg)" stroke="#30363d"/>',
        f'<text x="24" y="36" font-family="{FONT}" font-size="18" font-weight="700" fill="#e6edf3">{esc(title)}</text>',
        f'<text x="{W - 24}" y="36" text-anchor="end" font-family="{FONT}" font-size="11" fill="#8b949e">{esc(subtitle)}</text>',
        '<rect x="24" y="46" width="40" height="3" rx="1.5" fill="#58a6ff"/>',
    ]


def streaks(days: list[tuple[str, int]]) -> tuple[int, int]:
    """Return (current_streak, longest_streak) from ascending (date, count) pairs."""
    longest = run = 0
    for _, count in days:
        run = run + 1 if count > 0 else 0
        longest = max(longest, run)
    # Today may not have contributions yet; don't break the current streak for it.
    seq = days[:-1] if days and days[-1][1] == 0 else days
    current = 0
    for _, count in reversed(seq):
        if count > 0:
            current += 1
        else:
            break
    return current, longest


def stats_svg(s: dict) -> str:
    out = card_open("GitHub Stats", f"@{USER} · since {s['since']}", "GitHub stats")

    # Hero number + streaks.
    out.append(f'<text x="24" y="98" font-family="{FONT}" font-size="36" font-weight="700" fill="#e6edf3">{s["contributions"]:,}</text>')
    out.append(f'<text x="24" y="116" font-family="{FONT}" font-size="11" fill="#8b949e">contributions in the last year</text>')
    for x, label, value, color in [
        (246, "Current streak", f"{s['current_streak']} days", GREEN),
        (340, "Longest", f"{s['longest_streak']} days", "#d2a8ff"),
    ]:
        out.append(f'<text x="{x}" y="84" font-family="{FONT}" font-size="11" fill="#8b949e">{esc(label)}</text>')
        out.append(f'<text x="{x}" y="104" font-family="{FONT}" font-size="16" font-weight="700" fill="{color}">{esc(value)}</text>')

    # Metric tiles.
    tiles = [
        ("Commits", s["commits"], "#58a6ff"),
        ("Pull requests", s["prs"], "#d2a8ff"),
        ("Issues", s["issues"], "#f0883e"),
        ("Repos", s["repos"], "#79c0ff"),
        ("Stars", s["stars"], "#e3b341"),
    ]
    for i, (label, value, color) in enumerate(tiles):
        x = 24 + i * 80
        out.append(f'<text x="{x}" y="142" font-family="{FONT}" font-size="10.5" fill="#8b949e">{esc(label)}</text>')
        out.append(f'<text x="{x}" y="161" font-family="{FONT}" font-size="15" font-weight="700" fill="{color}">{value:,}</text>')

    # 52-week activity bars.
    weekly = s["weekly"]
    peak = max(weekly) or 1
    base_y, max_h, bar_w, step = 202, 24, 5, 7.5
    out.append(f'<line x1="24" y1="{base_y + 0.5}" x2="{W - 24}" y2="{base_y + 0.5}" stroke="#30363d" stroke-width="1"/>')
    for i, total in enumerate(weekly):
        ratio = total / peak
        h = max(2.0, max_h * ratio) if total else 1.5
        x = 25 + i * step
        opacity = 0.25 + 0.75 * ratio
        out.append(f'<rect x="{x:.1f}" y="{base_y - h:.1f}" width="{bar_w}" height="{h:.1f}" rx="1.5" fill="{GREEN}" fill-opacity="{opacity:.2f}"/>')
    out.append("</svg>")
    return "\n".join(out)


def languages_svg(langs: dict[str, int], repo_count: int) -> str:
    total = sum(langs.values()) or 1
    ranked = sorted(langs.items(), key=lambda kv: kv[1], reverse=True)
    top = ranked[:5]
    rest = sum(b for _, b in ranked[5:])
    segments = [(name, b, LANG_COLORS.get(name, OTHER_COLOR)) for name, b in top]
    if rest:
        segments.append(("Other", rest, OTHER_COLOR))
    most_used = ranked[0][0] if ranked else "n/a"

    out = card_open("Top Languages", f"most used: {most_used} · {len(langs)} languages", "Top languages")
    bar_x, bar_y, bar_w, bar_h = 24, 66, W - 48, 14
    out.append(f'<clipPath id="barclip"><rect x="{bar_x}" y="{bar_y}" width="{bar_w}" height="{bar_h}" rx="7"/></clipPath>')
    out.append('<g clip-path="url(#barclip)">')
    x = bar_x
    for name, b, color in segments:
        w = bar_w * b / total
        out.append(f'<rect x="{x:.2f}" y="{bar_y}" width="{w:.2f}" height="{bar_h}" fill="{color}"/>')
        x += w
    out.append("</g>")

    for i, (name, b, color) in enumerate(segments):
        col, row = divmod(i, 3)
        lx = 24 + col * 208
        ly = 116 + row * 30
        pct = 100 * b / total
        out.append(f'<circle cx="{lx + 5}" cy="{ly - 4}" r="5" fill="{color}"/>')
        out.append(f'<text x="{lx + 18}" y="{ly}" font-family="{FONT}" font-size="13" fill="#e6edf3">{esc(name)}</text>')
        out.append(f'<text x="{lx + 18 + 150}" y="{ly}" text-anchor="end" font-family="{FONT}" font-size="13" font-weight="700" fill="#8b949e">{pct:.1f}%</text>')

    out.append(f'<text x="24" y="{H - 14}" font-family="{FONT}" font-size="10.5" fill="#6e7681">across {repo_count} public repos (forks excluded)</text>')
    out.append("</svg>")
    return "\n".join(out)


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)

    data = gh_json("api", "graphql", "-F", f"login={USER}", "-f", f"query={QUERY}")["data"]["user"]
    cc = data["contributionsCollection"]
    repos = data["repositories"]["nodes"]

    days = [(d["date"], d["contributionCount"]) for w in cc["contributionCalendar"]["weeks"] for d in w["contributionDays"]]
    current, longest = streaks(days)
    weekly = [
        sum(d["contributionCount"] for d in w["contributionDays"])
        for w in cc["contributionCalendar"]["weeks"]
    ][-52:]

    langs: dict[str, int] = {}
    for repo in repos:
        try:
            for lang, size in gh_json("api", f"repos/{USER}/{repo['name']}/languages").items():
                langs[lang] = langs.get(lang, 0) + size
        except subprocess.CalledProcessError:
            continue  # skip repos we cannot read; the card still renders

    stats = {
        "since": data["createdAt"][:4],
        "contributions": cc["contributionCalendar"]["totalContributions"],
        "current_streak": current,
        "longest_streak": longest,
        "weekly": weekly,
        "commits": cc["totalCommitContributions"],
        "prs": cc["totalPullRequestContributions"],
        "issues": cc["totalIssueContributions"],
        "repos": data["repositories"]["totalCount"],
        "stars": sum(r["stargazerCount"] for r in repos),
    }

    (OUT / "stats.svg").write_text(stats_svg(stats), encoding="utf-8")
    (OUT / "languages.svg").write_text(languages_svg(langs, len(repos)), encoding="utf-8")
    print("stats:", {k: v for k, v in stats.items() if k != "weekly"})
    print("languages:", sorted(langs.items(), key=lambda kv: kv[1], reverse=True)[:6])


if __name__ == "__main__":
    main()
