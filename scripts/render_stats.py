#!/usr/bin/env python3
"""Render custom GitHub stats and top-languages SVG cards for the profile README.

Standard library only. Uses the `gh` CLI, authenticated via GH_TOKEN (or local login).
Writes dist/stats.svg and dist/languages.svg.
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
ACCENTS = ["#58a6ff", "#3fb950", "#d2a8ff", "#f0883e", "#ff7b72"]
OTHER_COLOR = "#6e7681"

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
    followers { totalCount }
    repositories(ownerAffiliations: OWNER, privacy: PUBLIC, isFork: false, first: 100) {
      totalCount
      nodes { name stargazerCount }
    }
    contributionsCollection {
      contributionCalendar { totalContributions }
      totalCommitContributions
      totalPullRequestContributions
      totalIssueContributions
      totalPullRequestReviewContributions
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


def card_open(title: str, label: str) -> list[str]:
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
        '<rect x="24" y="46" width="40" height="3" rx="1.5" fill="#58a6ff"/>',
    ]


def stats_svg(s: dict) -> str:
    rows = [
        ("Contributions (last year)", s["contributions"], ACCENTS[0]),
        ("Commits", s["commits"], ACCENTS[1]),
        ("Pull requests", s["prs"], ACCENTS[2]),
        ("Issues", s["issues"], ACCENTS[3]),
        ("Reviews", s["reviews"], ACCENTS[4]),
        ("Public repos", s["repos"], "#79c0ff"),
        ("Total stars", s["stars"], "#e3b341"),
        ("Followers", s["followers"], "#56d364"),
    ]
    out = card_open("GitHub Stats", "GitHub stats")
    for i, (label, value, color) in enumerate(rows):
        col, row = divmod(i, 4)
        x = 24 + col * 208
        y = 80 + row * 34
        out.append(f'<text x="{x}" y="{y}" font-family="{FONT}" font-size="11.5" fill="#8b949e">{esc(label)}</text>')
        out.append(f'<text x="{x}" y="{y + 18}" font-family="{FONT}" font-size="17" font-weight="700" fill="{color}">{value:,}</text>')
    out.append("</svg>")
    return "\n".join(out)


def languages_svg(langs: dict[str, int]) -> str:
    total = sum(langs.values()) or 1
    ranked = sorted(langs.items(), key=lambda kv: kv[1], reverse=True)
    top = ranked[:5]
    rest = sum(b for _, b in ranked[5:])
    segments = [(name, b, LANG_COLORS.get(name, OTHER_COLOR)) for name, b in top]
    if rest:
        segments.append(("Other", rest, OTHER_COLOR))

    out = card_open("Top Languages", "Top languages")
    # Stacked bar across the card width.
    bar_x, bar_y, bar_w, bar_h = 24, 66, W - 48, 12
    x = bar_x
    for idx, (name, b, color) in enumerate(segments):
        w = bar_w * b / total
        if idx == 0:
            out.append(f'<clipPath id="barclip"><rect x="{bar_x}" y="{bar_y}" width="{bar_w}" height="{bar_h}" rx="6"/></clipPath>')
            out.append('<g clip-path="url(#barclip)">')
        out.append(f'<rect x="{x:.2f}" y="{bar_y}" width="{w:.2f}" height="{bar_h}" fill="{color}"/>')
        x += w
    if segments:
        out.append("</g>")

    # Legend: two columns, name + percentage.
    for i, (name, b, color) in enumerate(segments):
        col, row = divmod(i, 3)
        lx = 24 + col * 208
        ly = 110 + row * 28
        pct = 100 * b / total
        out.append(f'<circle cx="{lx + 5}" cy="{ly - 4}" r="5" fill="{color}"/>')
        out.append(f'<text x="{lx + 18}" y="{ly}" font-family="{FONT}" font-size="13" fill="#e6edf3">{esc(name)}</text>')
        out.append(f'<text x="{lx + 18 + 150}" y="{ly}" text-anchor="end" font-family="{FONT}" font-size="13" font-weight="700" fill="#8b949e">{pct:.1f}%</text>')
    out.append("</svg>")
    return "\n".join(out)


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)

    data = gh_json("api", "graphql", "-F", f"login={USER}", "-f", f"query={QUERY}")["data"]["user"]
    cc = data["contributionsCollection"]
    repos = data["repositories"]["nodes"]

    langs: dict[str, int] = {}
    for repo in repos:
        try:
            for lang, size in gh_json("api", f"repos/{USER}/{repo['name']}/languages").items():
                langs[lang] = langs.get(lang, 0) + size
        except subprocess.CalledProcessError:
            continue  # skip repos we cannot read; the card still renders

    stats = {
        "contributions": cc["contributionCalendar"]["totalContributions"],
        "commits": cc["totalCommitContributions"],
        "prs": cc["totalPullRequestContributions"],
        "issues": cc["totalIssueContributions"],
        "reviews": cc["totalPullRequestReviewContributions"],
        "repos": data["repositories"]["totalCount"],
        "stars": sum(r["stargazerCount"] for r in repos),
        "followers": data["followers"]["totalCount"],
    }

    (OUT / "stats.svg").write_text(stats_svg(stats), encoding="utf-8")
    (OUT / "languages.svg").write_text(languages_svg(langs), encoding="utf-8")
    print("stats:", stats)
    print("languages:", sorted(langs.items(), key=lambda kv: kv[1], reverse=True)[:6])


if __name__ == "__main__":
    main()
