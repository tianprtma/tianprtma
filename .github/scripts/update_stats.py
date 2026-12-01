#!/usr/bin/env python3
"""Generate Tokyo Night GitHub Stats, Top Languages, and Contribution Snake SVGs.

Uses only the Python standard library and GitHub's GraphQL API.
"""

from __future__ import annotations

import json
import math
import os
import subprocess
import sys
import urllib.error
import urllib.request
from datetime import datetime, timezone
from html import escape
from pathlib import Path

USERNAME = os.environ.get("GH_USERNAME", "tianprtma")
ASSETS_DIR = Path(__file__).resolve().parents[2] / "assets"

GRAPHQL_QUERY = """
query($login: String!) {
  user(login: $login) {
    login
    name
    followers { totalCount }
    pullRequests { totalCount }
    issues { totalCount }
    allPublicRepos: repositories(first: 1, ownerAffiliations: OWNER, privacy: PUBLIC) {
      totalCount
    }
    repositories(first: 100, ownerAffiliations: OWNER, isFork: false, privacy: PUBLIC) {
      totalCount
      nodes {
        name
        stargazerCount
        forkCount
        languages(first: 10, orderBy: {field: SIZE, direction: DESC}) {
          edges {
            size
            node {
              name
              color
            }
          }
        }
      }
    }
    contributionsCollection {
      totalCommitContributions
      totalPullRequestContributions
      totalIssueContributions
      totalRepositoryContributions
      restrictedContributionsCount
      contributionCalendar {
        totalContributions
        weeks {
          contributionDays {
            contributionCount
            contributionLevel
            date
            weekday
          }
        }
      }
    }
  }
}
"""


def resolve_token() -> str | None:
    token = os.environ.get("GITHUB_TOKEN") or os.environ.get("GH_TOKEN")
    if token:
        return token.strip()
    try:
        res = subprocess.run(
            ["gh", "auth", "token"],
            check=True,
            capture_output=True,
            text=True,
            timeout=10,
        )
        return res.stdout.strip() or None
    except (OSError, subprocess.SubprocessError):
        return None


def fetch_github_stats(username: str, token: str) -> dict:
    payload = json.dumps({"query": GRAPHQL_QUERY, "variables": {"login": username}}).encode("utf-8")
    req = urllib.request.Request(
        "https://api.github.com/graphql",
        data=payload,
        headers={
            "Authorization": f"Bearer {token}",
            "Content-Type": "application/json",
            "User-Agent": "tianprtma-profile-stats-generator",
        },
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=20) as resp:
        data = json.loads(resp.read().decode("utf-8"))
    if "errors" in data:
        raise RuntimeError(f"GitHub GraphQL error: {data['errors']}")
    return data["data"]["user"]


def format_num(n: int) -> str:
    if n >= 1_000_000:
        return f"{n / 1_000_000:.1f}M"
    if n >= 10_000:
        return f"{n / 1_000:.1f}k"
    return f"{n:,}"


def compute_rank(total_contribs: int, original_repos: int, stars: int, forks: int, prs: int) -> tuple[str, float]:
    score = (
        min(total_contribs, 500) * 0.45
        + min(original_repos, 30) * 3.0
        + min(stars, 100) * 1.5
        + min(forks, 50) * 1.5
        + min(prs, 50) * 2.0
    )
    if score >= 220:
        return "S+", 0.94
    if score >= 150:
        return "S", 0.88
    if score >= 95:
        return "A+", 0.80
    if score >= 50:
        return "A", 0.72
    if score >= 25:
        return "B+", 0.64
    return "B", 0.56


def render_stats_svg(user: dict) -> str:
    repos = user["repositories"]["nodes"]
    original_repos = user["repositories"]["totalCount"]
    all_public_repos = user["allPublicRepos"]["totalCount"]
    stars = sum(r["stargazerCount"] for r in repos)
    forks = sum(r["forkCount"] for r in repos)
    prs = user["pullRequests"]["totalCount"]
    cc = user["contributionsCollection"]
    commits = cc["totalCommitContributions"]
    total_contribs = cc["contributionCalendar"]["totalContributions"]

    rank_label, ring_ratio = compute_rank(total_contribs, original_repos, stars, forks, prs)
    radius = 36
    circumference = 2 * math.pi * radius
    dash_offset = circumference * (1.0 - ring_ratio)
    updated = datetime.now(timezone.utc).strftime("%Y-%m-%d")

    rows = [
        ("Yearly Contributions", format_num(total_contribs), "#7dcfff", "M12 2L14.5 9L22 9.5L16.2 14.2L18 21.5L12 17.6L6 21.5L7.8 14.2L2 9.5L9.5 9Z"),
        ("Commits (Last Year)", format_num(commits), "#7aa2f7", "M12 7a5 5 0 1 0 0 10a5 5 0 1 0 0-10zM2 12h5M17 12h5"),
        ("Public Repositories", f"{all_public_repos} ({original_repos} original)", "#bb9af7", "M4 5a2 2 0 0 1 2-2h12a2 2 0 0 1 2 2v14a2 2 0 0 1-2 2H6a2 2 0 0 1-2-2V5zM8 8h8M8 12h8M8 16h5"),
        ("Pull Requests", format_num(prs), "#9ece6a", "M6 4a2 2 0 1 0 0 4a2 2 0 1 0 0-4zM6 16a2 2 0 1 0 0 4a2 2 0 1 0 0-4zM18 16a2 2 0 1 0 0 4a2 2 0 1 0 0-4zM6 8v8M18 16V9a3 3 0 0 0-3-3h-3"),
        ("Stars & Forks", f"{format_num(stars)} ★ · {format_num(forks)} forks", "#e0af68", "M12 3l2.6 5.3l5.9.8l-4.2 4.1l1 5.8L12 16.2L6.7 19l1-5.8l-4.2-4.1l5.9-.8z"),
    ]

    rows_svg = []
    for idx, (label, val, color, icon_path) in enumerate(rows):
        y = 58 + idx * 25
        rows_svg.append(
            f"""    <g transform="translate(22, {y})">
      <g transform="translate(0, -11) scale(0.62)" fill="none" stroke="{color}" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
        <path d="{icon_path}"/>
      </g>
      <text x="22" y="1" class="label">{escape(label)}</text>
      <text x="292" y="1" text-anchor="end" class="value" fill="{color}">{escape(val)}</text>
    </g>"""
        )

    return f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 460 195" width="460" height="195" role="img" aria-label="GitHub Stats for {escape(USERNAME)}">
  <defs>
    <linearGradient id="cardBg" x1="0%" y1="0%" x2="100%" y2="100%">
      <stop offset="0%" stop-color="#0d1117"/>
      <stop offset="100%" stop-color="#151b2c"/>
    </linearGradient>
    <linearGradient id="ringGrad" x1="0%" y1="0%" x2="100%" y2="100%">
      <stop offset="0%" stop-color="#7dcfff"/>
      <stop offset="50%" stop-color="#7aa2f7"/>
      <stop offset="100%" stop-color="#bb9af7"/>
    </linearGradient>
  </defs>
  <style>
    .title {{ font-family: 'Segoe UI', -apple-system, BlinkMacSystemFont, Ubuntu, sans-serif; font-size: 15px; font-weight: 700; fill: #7aa2f7; }}
    .sub {{ font-family: 'JetBrains Mono', ui-monospace, Menlo, monospace; font-size: 10px; fill: #565f89; }}
    .label {{ font-family: 'Segoe UI', -apple-system, BlinkMacSystemFont, Ubuntu, sans-serif; font-size: 12px; font-weight: 500; fill: #a9b1d6; }}
    .value {{ font-family: 'JetBrains Mono', ui-monospace, Menlo, monospace; font-size: 12px; font-weight: 700; }}
    .rank {{ font-family: 'Segoe UI', -apple-system, BlinkMacSystemFont, Ubuntu, sans-serif; font-size: 22px; font-weight: 800; fill: #c0caf5; }}
    .rankSub {{ font-family: 'JetBrains Mono', ui-monospace, Menlo, monospace; font-size: 9px; fill: #7dcfff; letter-spacing: 0.8px; }}
  </style>

  <rect x="1" y="1" width="458" height="193" rx="14" fill="url(#cardBg)" stroke="#292e42" stroke-width="1.2"/>
  <text x="22" y="30" class="title">GitHub Overview</text>
  <text x="438" y="30" text-anchor="end" class="sub">@{escape(USERNAME)} · {updated}</text>
  <line x1="22" y1="40" x2="438" y2="40" stroke="#292e42" stroke-width="1"/>

{chr(10).join(rows_svg)}

  <g transform="translate(384, 112)">
    <circle cx="0" cy="0" r="{radius}" fill="none" stroke="#1f2438" stroke-width="7"/>
    <circle cx="0" cy="0" r="{radius}" fill="none" stroke="url(#ringGrad)" stroke-width="7"
            stroke-linecap="round"
            stroke-dasharray="{circumference:.2f}"
            stroke-dashoffset="{dash_offset:.2f}"
            transform="rotate(-90)"/>
    <text x="0" y="6" text-anchor="middle" class="rank">{escape(rank_label)}</text>
    <text x="0" y="21" text-anchor="middle" class="rankSub">ACTIVE</text>
  </g>
</svg>
"""


def render_langs_svg(user: dict) -> str:
    lang_totals: dict[str, int] = {}
    lang_colors: dict[str, str] = {}

    for repo in user["repositories"]["nodes"]:
        for edge in repo["languages"]["edges"]:
            name = edge["node"]["name"]
            color = edge["node"]["color"] or "#7aa2f7"
            size = edge["size"]
            lang_totals[name] = lang_totals.get(name, 0) + size
            lang_colors[name] = color

    total_bytes = sum(lang_totals.values()) or 1
    sorted_langs = sorted(lang_totals.items(), key=lambda x: x[1], reverse=True)
    top_langs = sorted_langs[:6]

    bar_x = 22
    bar_y = 54
    bar_w = 416
    bar_h = 12
    segments = []
    curr_x = float(bar_x)
    for idx, (name, size) in enumerate(top_langs):
        pct = size / total_bytes
        seg_w = max(pct * bar_w, 3.0) if idx < len(top_langs) - 1 else max(bar_x + bar_w - curr_x, 0.0)
        color = lang_colors.get(name, "#7aa2f7")
        segments.append(
            f'    <rect x="{curr_x:.2f}" y="{bar_y}" width="{seg_w:.2f}" height="{bar_h}" fill="{escape(color)}"/>'
        )
        curr_x += seg_w

    legend_items = []
    for idx, (name, size) in enumerate(top_langs):
        col = idx % 2
        row = idx // 2
        lx = 22 + col * 214
        ly = 95 + row * 30
        pct = (size / total_bytes) * 100
        color = lang_colors.get(name, "#7aa2f7")
        legend_items.append(
            f"""    <g transform="translate({lx}, {ly})">
      <circle cx="6" cy="-4" r="5" fill="{escape(color)}"/>
      <text x="19" y="0" class="langName">{escape(name)}</text>
      <text x="194" y="0" text-anchor="end" class="langPct">{pct:.1f}%</text>
      <rect x="19" y="7" width="175" height="3" rx="1.5" fill="#1f2438"/>
      <rect x="19" y="7" width="{max(min(pct * 1.75, 175.0), 4.0):.1f}" height="3" rx="1.5" fill="{escape(color)}"/>
    </g>"""
        )

    return f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 460 195" width="460" height="195" role="img" aria-label="Top Languages for {escape(USERNAME)}">
  <defs>
    <linearGradient id="langBg" x1="0%" y1="0%" x2="100%" y2="100%">
      <stop offset="0%" stop-color="#0d1117"/>
      <stop offset="100%" stop-color="#151b2c"/>
    </linearGradient>
    <clipPath id="barClip">
      <rect x="{bar_x}" y="{bar_y}" width="{bar_w}" height="{bar_h}" rx="6"/>
    </clipPath>
  </defs>
  <style>
    .title {{ font-family: 'Segoe UI', -apple-system, BlinkMacSystemFont, Ubuntu, sans-serif; font-size: 15px; font-weight: 700; fill: #bb9af7; }}
    .sub {{ font-family: 'JetBrains Mono', ui-monospace, Menlo, monospace; font-size: 10px; fill: #565f89; }}
    .langName {{ font-family: 'Segoe UI', -apple-system, BlinkMacSystemFont, Ubuntu, sans-serif; font-size: 12px; font-weight: 600; fill: #c0caf5; }}
    .langPct {{ font-family: 'JetBrains Mono', ui-monospace, Menlo, monospace; font-size: 11px; fill: #7dcfff; }}
  </style>

  <rect x="1" y="1" width="458" height="193" rx="14" fill="url(#langBg)" stroke="#292e42" stroke-width="1.2"/>
  <text x="22" y="30" class="title">Most Used Languages</text>
  <text x="438" y="30" text-anchor="end" class="sub">original public repos</text>
  <line x1="22" y1="40" x2="438" y2="40" stroke="#292e42" stroke-width="1"/>

  <rect x="{bar_x}" y="{bar_y}" width="{bar_w}" height="{bar_h}" rx="6" fill="#1f2438"/>
  <g clip-path="url(#barClip)">
{chr(10).join(segments)}
  </g>

{chr(10).join(legend_items)}
</svg>
"""


def render_snake_svg(user: dict, dark: bool = True) -> str:
    cal = user["contributionsCollection"]["contributionCalendar"]
    weeks = cal["weeks"]
    total = cal["totalContributions"]

    if dark:
        bg_fill = "#0d1117"
        border_stroke = "#292e42"
        text_color = "#7aa2f7"
        sub_color = "#565f89"
        palette = {
            "NONE": "#161b22",
            "FIRST_QUARTILE": "#0e4429",
            "SECOND_QUARTILE": "#006d32",
            "THIRD_QUARTILE": "#26a641",
            "FOURTH_QUARTILE": "#39d353",
        }
        snake_colors = ["#bb9af7", "#a28bf5", "#8a97f6", "#7aa2f7", "#7dcfff", "#565f89"]
    else:
        bg_fill = "#ffffff"
        border_stroke = "#d0d7de"
        text_color = "#24292f"
        sub_color = "#57606a"
        palette = {
            "NONE": "#ebedf0",
            "FIRST_QUARTILE": "#9be9a8",
            "SECOND_QUARTILE": "#40c463",
            "THIRD_QUARTILE": "#30a14e",
            "FOURTH_QUARTILE": "#216e39",
        }
        snake_colors = ["#7c3aed", "#6d28d9", "#4f46e5", "#2563eb", "#0284c7", "#94a3b8"]

    cell = 12
    gap = 3.5
    step = cell + gap
    num_weeks = len(weeks)
    grid_w = num_weeks * step - gap
    width = 880
    height = 175
    offset_x = (width - grid_w) / 2.0
    offset_y = 44.0

    # Render real contribution grid cells
    cells_svg = []
    for w_idx, week in enumerate(weeks):
        for day in week["contributionDays"]:
            d_idx = day["weekday"]
            level = day["contributionLevel"]
            fill = palette.get(level, palette["NONE"])
            x = offset_x + w_idx * step
            y = offset_y + d_idx * step
            cells_svg.append(
                f'    <rect x="{x:.1f}" y="{y:.1f}" width="{cell}" height="{cell}" rx="2.6" fill="{fill}"/>'
            )

    # Build serpentine snake path across all rows (0 -> 6, weaving left-to-right & right-to-left)
    waypoints: list[tuple[float, float]] = []
    for row in range(7):
        cols = [0, num_weeks - 1] if row % 2 == 0 else [num_weeks - 1, 0]
        for col in cols:
            cx = offset_x + col * step
            cy = offset_y + row * step
            waypoints.append((cx, cy))
    # Close loop back to start along left edge
    waypoints.append((offset_x, offset_y))

    # Build CSS keyframes proportional to segment distances
    seg_lengths = []
    for i in range(len(waypoints) - 1):
        dx = waypoints[i + 1][0] - waypoints[i][0]
        dy = waypoints[i + 1][1] - waypoints[i][1]
        seg_lengths.append(math.hypot(dx, dy))
    total_len = sum(seg_lengths) or 1.0

    kf_lines = []
    acc = 0.0
    for i, (wx, wy) in enumerate(waypoints):
        pct = (acc / total_len) * 100.0
        kf_lines.append(f"      {pct:.2f}% {{ transform: translate({wx:.1f}px, {wy:.1f}px); }}")
        if i < len(seg_lengths):
            acc += seg_lengths[i]

    duration = 18.0
    snake_segments_svg = []
    # Draw tail-to-head so head renders on top
    seg_count = len(snake_colors)
    for idx in range(seg_count - 1, -1, -1):
        delay = -(duration - idx * 0.14) if idx > 0 else 0.0
        size = cell - idx * 0.9
        inset = (cell - size) / 2.0
        color = snake_colors[idx]
        opacity = 1.0 - idx * 0.11
        snake_segments_svg.append(
            f'    <g class="snake-seg" style="animation-delay: {delay:.2f}s;">'
            f'<rect x="{inset:.2f}" y="{inset:.2f}" width="{size:.2f}" height="{size:.2f}" '
            f'rx="{max(size / 3.2, 2.0):.2f}" fill="{color}" fill-opacity="{opacity:.2f}"/>'
            f"</g>"
        )

    return f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {height}" width="{width}" height="{height}" role="img" aria-label="Contribution Snake for {escape(USERNAME)}">
  <style>
    @keyframes snakeGlide {{
{chr(10).join(kf_lines)}
    }}
    .snake-seg {{
      animation: snakeGlide {duration:.1f}s linear infinite;
    }}
    .hdr {{ font-family: 'Segoe UI', -apple-system, BlinkMacSystemFont, Ubuntu, sans-serif; font-size: 13px; font-weight: 700; fill: {text_color}; }}
    .sub {{ font-family: 'JetBrains Mono', ui-monospace, Menlo, monospace; font-size: 10.5px; fill: {sub_color}; }}
  </style>

  <rect x="1" y="1" width="{width - 2}" height="{height - 2}" rx="14" fill="{bg_fill}" stroke="{border_stroke}" stroke-width="1.2"/>
  <text x="{offset_x:.1f}" y="27" class="hdr">Contribution Grid Snake</text>
  <text x="{width - offset_x:.1f}" y="27" text-anchor="end" class="sub">{format_num(total)} contributions in the last year · @{escape(USERNAME)}</text>

  <g>
{chr(10).join(cells_svg)}
  </g>

  <g>
{chr(10).join(snake_segments_svg)}
  </g>
</svg>
"""


def main() -> int:
    token = resolve_token()
    if not token:
        print("Error: GITHUB_TOKEN or GH_TOKEN environment variable is required.", file=sys.stderr)
        return 1

    try:
        user = fetch_github_stats(USERNAME, token)
    except (urllib.error.URLError, RuntimeError, KeyError) as exc:
        print(f"Failed to fetch GitHub stats: {exc}", file=sys.stderr)
        return 1

    ASSETS_DIR.mkdir(parents=True, exist_ok=True)
    (ASSETS_DIR / "stats.svg").write_text(render_stats_svg(user), encoding="utf-8")
    (ASSETS_DIR / "langs.svg").write_text(render_langs_svg(user), encoding="utf-8")
    (ASSETS_DIR / "snake-dark.svg").write_text(render_snake_svg(user, dark=True), encoding="utf-8")
    (ASSETS_DIR / "snake-light.svg").write_text(render_snake_svg(user, dark=False), encoding="utf-8")
    print(f"Generated stats, langs, and snake SVGs for @{USERNAME}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
