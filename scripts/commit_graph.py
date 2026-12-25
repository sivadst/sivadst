"""Draw the profile's commit history with only the Python standard library."""
import json
import sys
import time
from datetime import datetime, timedelta, timezone
from math import sqrt
from urllib.error import HTTPError
from urllib.parse import urlencode
from urllib.request import Request, urlopen

PERIODS = 18


def public_commits(start, end, order="desc"):
    # The search total includes all matches, even above the 1,000-result page limit.
    query = f"author:sivadst is:public author-date:{start}..{end}"
    url = "https://api.github.com/search/commits?" + urlencode({
        "q": query, "per_page": 1, "sort": "author-date", "order": order,
    })
    headers = {"Accept": "application/vnd.github+json", "User-Agent": "sivadst-profile"}
    try:
        with urlopen(Request(url, headers=headers), timeout=15) as response:
            data = json.load(response)
    except HTTPError as error:
        message = error.reason
        if error.headers.get_content_type() == "application/json":
            message = json.load(error).get("message", message)
        raise RuntimeError(f"GitHub search stopped ({error.code}): {message}") from None
    return None if data["incomplete_results"] else data["total_count"]


def history(today):
    """Count commits in 18 consecutive two-week windows, newest ending today (UTC)."""
    for i in reversed(range(PERIODS)):
        # Pace all searches below ten per minute, even on hosted runners.
        if i != PERIODS - 1:
            time.sleep(6.2)
        end = today - timedelta(days=14 * i)
        start = end - timedelta(days=13)
        print(f"Checking public commits for {start} to {end}", file=sys.stderr)
        count = public_commits(start, end)
        if count is None:
            # Reversing the order avoids reusing a cached partial search.
            time.sleep(10)
            count = public_commits(start, end, order="asc")
        if count is None:
            raise RuntimeError(f"Incomplete GitHub results for {start} to {end}")
        yield start, end, count


def curve(points):
    """Use slope-limited cubic segments so the curve never overshoots the counts."""
    dx = points[1][0] - points[0][0]
    dy = [b[1] - a[1] for a, b in zip(points, points[1:])]
    slopes = [dy[0]]
    for a, b in zip(dy, dy[1:]):
        slopes.append(2 * a * b / (a + b) if a * b > 0 else 0)
    slopes.append(dy[-1])

    parts = [f"M{points[0][0]} {points[0][1]:.2f}"]
    for i, (x, y) in enumerate(points[1:]):
        prev_y = points[i][1]
        parts.append(f"C{x-2*dx/3:.2f} {prev_y+slopes[i]/3:.2f} "
                     f"{x-dx/3:.2f} {y-slopes[i+1]/3:.2f} {x} {y:.2f}")
    return " ".join(parts)


def draw(rows):
    start, end = rows[0][0], rows[-1][1]
    span = f"{start:%d %b}" + (f" {start.year}" if start.year != end.year else "")
    span += f" – {end:%d %b %Y}"
    counts = [count for _, _, count in rows]
    total = f"{sum(counts):,} public commits"
    details = ". ".join(f"{a} to {b}: {n}" for a, b, n in rows)

    # A square root axis keeps quiet weeks readable alongside large peaks.
    peak = max(counts)
    root = max(3, sqrt(peak))
    tick = int(float(f"{root / 3:.1g}"))  # Round to one significant digit.
    root = max(root, 3 * tick)
    baseline = 266

    def height(n):
        return baseline - 139 * sqrt(n) / root

    points = [(80 + i * 48, height(n)) for i, n in enumerate(counts)]
    line = curve(points)
    marks = []
    for i in range(4):
        n = (i * tick) ** 2
        y = height(n)
        marks.append(f'<path d="M80 {y:.2f}H896" stroke="#30394b" stroke-dasharray="4 6"/>')
        marks.append(f'<text x="68" y="{y+6:.2f}" text-anchor="end">{n}</text>')

    for i, (x, _) in enumerate(points):
        if i % 3 == 0 or i == len(points) - 1:
            extra = ' class="detail"' if i % 6 == 3 else ''
            marks.append(f'<text{extra} x="{x}" y="305" text-anchor="middle">{rows[i][1]:%d %b}</text>')

    dots = []
    for i, (x, y) in enumerate(points):
        top = peak > 0 and i == counts.index(peak)
        color = "#ff996b" if top else "#69dbac"
        dots.append(f'<circle cx="{x}" cy="{y:.2f}" r="{6 if top else 4}" '
                    f'fill="{color}" stroke="#101725" stroke-width="2"/>')
        if top:
            dots.append(f'<text class="peak" x="{x}" y="{y-15:.2f}" fill="{color}" font-weight="bold" '
                        f'font-size="20" text-anchor="middle">{peak:,}</text>')

    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="960" height="324" viewBox="0 0 960 324"
    role="img" aria-labelledby="title desc" font-family="Arial, Helvetica, sans-serif">
  <title id="title">{total} by sivadst, {span}</title>
  <desc id="desc">Public GitHub commits by author date in UTC. Each point ends a 14-day period. Square root scale. {details}.</desc>
  <style>
    @media (max-width: 600px) {{
      .detail {{ display: none }}
      .labels, .range, .caption {{ font-size: 27px }}
      .total {{ font-size: 39px }}
      .peak {{ font-size: 28px }}
      .line {{ stroke-width: 6 }}
    }}
  </style>
  <defs>
    <linearGradient id="fill" x2="0" y2="1">
      <stop stop-color="#58dba5" stop-opacity=".32"/>
      <stop offset="1" stop-color="#58dba5" stop-opacity=".025"/>
    </linearGradient>
  </defs>
  <rect width="960" height="324" rx="16" fill="#0d1321"/>
  <path d="M34 29h7l-9 19h-7zm12 0h7l-9 19h-7zm12 0h7l-9 19h-7z" fill="#ff865c"/>
  <text class="total" x="80" y="49" fill="#fff5e6" font-size="30" font-weight="bold">{total}</text>
  <text class="range" x="928" y="47" fill="#e7d8d2" font-size="22" text-anchor="end">{span}</text>
  <text class="caption" x="80" y="80" fill="#aab5c7" font-size="18">14-day totals · Square root scale</text>
  <g class="labels" fill="#adbacd" font-size="18">
    {chr(10).join(marks)}
  </g>
  <path d="{line} V{baseline} H80Z" fill="url(#fill)"/>
  <path class="line" d="{line}" fill="none" stroke="#69dbac" stroke-width="4" stroke-linecap="round"/>
  {chr(10).join(dots)}
</svg>"""


if __name__ == "__main__":
    print(draw(list(history(datetime.now(timezone.utc).date()))))
