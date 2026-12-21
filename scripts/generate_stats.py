import os
import json
import urllib.request
from datetime import datetime, timedelta, timezone
from pathlib import Path

TOKEN = os.environ["STATS_TOKEN"]
USERNAME = "Ahmerkhan12"
TODAY = datetime.now(timezone.utc).date()
DAY = timedelta(days=1)

ASSETS = Path("assets")
ASSETS.mkdir(exist_ok=True)


def graphql(query, variables=None):
    request = urllib.request.Request(
        "https://api.github.com/graphql",
        data=json.dumps({
            "query": query,
            "variables": variables or {}
        }).encode(),
        headers={
            "Authorization": f"Bearer {TOKEN}",
            "Content-Type": "application/json",
            "User-Agent": "GitHub-Profile-Stats"
        }
    )

    with urllib.request.urlopen(request, timeout=30) as response:
        result = json.load(response)

    if result.get("errors"):
        raise RuntimeError(result["errors"])

    return result["data"]


# Fetch account information
profile = graphql("""
    query {
        viewer {
            login
            createdAt
        }
    }
""")["viewer"]

if profile["login"].lower() != USERNAME.lower():
    raise RuntimeError("Token belongs to a different GitHub account.")

joined = datetime.fromisoformat(
    profile["createdAt"].replace("Z", "+00:00")
).date()


# Fetch contribution history
query = """
query($from: DateTime!, $to: DateTime!) {
    viewer {
        contributionsCollection(from: $from, to: $to) {
            contributionCalendar {
                weeks {
                    contributionDays {
                        date
                        contributionCount
                        color
                    }
                }
            }
        }
    }
}
"""

contributions = {}
colors = {}

end = TODAY

while end >= joined:
    start = max(joined, end - timedelta(days=364))

    result = graphql(query, {
        "from": f"{start}T00:00:00Z",
        "to": (
            datetime.now(timezone.utc).isoformat()
            if end == TODAY
            else f"{end}T23:59:59Z"
        )
    })

    calendar = result["viewer"][
        "contributionsCollection"
    ]["contributionCalendar"]

    for week in calendar["weeks"]:
        for item in week["contributionDays"]:
            date = datetime.fromisoformat(
                item["date"]
            ).date()

            if start <= date <= end:
                contributions[date] = item["contributionCount"]
                colors[date] = item["color"]

    end = start - DAY


# Calculate total contributions
total = sum(contributions.values())


# Calculate current streak
current_streak = 0

cursor = TODAY

if contributions.get(cursor, 0) == 0:
    cursor -= DAY

while contributions.get(cursor, 0) > 0:
    current_streak += 1
    cursor -= DAY


# Calculate longest streak
longest_streak = 0
running_streak = 0
previous_date = None

for date in sorted(contributions):
    if contributions[date] > 0:
        if previous_date and date - previous_date == DAY:
            running_streak += 1
        else:
            running_streak = 1

        longest_streak = max(
            longest_streak,
            running_streak
        )

        previous_date = date

    else:
        running_streak = 0
        previous_date = None


# Generate contribution calendar SVG
start = TODAY - timedelta(days=364)

grid_start = start - timedelta(
    days=(start.weekday() + 1) % 7
)

last_year_total = sum(
    count for date, count in contributions.items()
    if start <= date <= TODAY
)

calendar_svg = [
    '<svg xmlns="http://www.w3.org/2000/svg" '
    'width="890" height="200" viewBox="0 0 890 200">',

    '<rect width="890" height="200" '
    'rx="12" fill="#1a1b26"/>',

    f'<text x="20" y="28" fill="#c0caf5" '
    f'font-size="16" font-family="Arial">'
    f'{last_year_total:,} contributions in the last 365 days'
    f'</text>'
]

date = start

while date <= TODAY:
    offset = (date - grid_start).days
    column = offset // 7
    row = offset % 7

    x = 45 + column * 15
    y = 65 + row * 15

    count = contributions.get(date, 0)
    color = colors.get(date, "#24283b")

    if count == 0:
        color = "#24283b"

    calendar_svg.append(
        f'<rect x="{x}" y="{y}" '
        f'width="12" height="12" rx="3" '
        f'fill="{color}">'
        f'<title>{date}: {count} contributions</title>'
        f'</rect>'
    )

    if date.day == 1 or date == start:
        calendar_svg.append(
            f'<text x="{x}" y="53" '
            f'fill="#a9b1d6" font-size="11" '
            f'font-family="Arial">'
            f'{date.strftime("%b")}</text>'
        )

    date += DAY

calendar_svg.append("</svg>")

(ASSETS / "contribution-calendar.svg").write_text(
    "\n".join(calendar_svg),
    encoding="utf-8"
)


# Generate contribution streak SVG
streak_svg = f"""
<svg xmlns="http://www.w3.org/2000/svg"
     width="650" height="190"
     viewBox="0 0 650 190">

    <rect width="650" height="190"
          rx="12" fill="#1a1b26"/>

    <g font-family="Arial" text-anchor="middle">

        <text x="110" y="85"
              font-size="36" font-weight="bold"
              fill="#7aa2f7">{total:,}</text>

        <text x="110" y="115"
              font-size="14" fill="#c0caf5">
            Total Contributions
        </text>

        <circle cx="325" cy="80" r="49"
                fill="none" stroke="#7aa2f7"
                stroke-width="5"/>

        <text x="325" y="92"
              font-size="36" font-weight="bold"
              fill="#bb9af7">{current_streak}</text>

        <text x="325" y="151"
              font-size="15" fill="#bb9af7">
            Current Streak
        </text>

        <text x="540" y="85"
              font-size="36" font-weight="bold"
              fill="#7aa2f7">{longest_streak}</text>

        <text x="540" y="115"
              font-size="14" fill="#c0caf5">
            Longest Streak
        </text>

    </g>
</svg>
"""

(ASSETS / "contribution-streak.svg").write_text(
    streak_svg,
    encoding="utf-8"
)

print("Contribution cards generated successfully.")
