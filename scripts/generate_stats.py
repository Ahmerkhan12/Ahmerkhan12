import os
import json
import urllib.request
from datetime import datetime, timedelta, timezone
from pathlib import Path


# ==========================================
# CONFIGURATION
# ==========================================

TOKEN = os.environ["STATS_TOKEN"]
USERNAME = "Ahmerkhan12"

NOW = datetime.now(timezone.utc)
TODAY = NOW.date()
DAY = timedelta(days=1)

ASSETS = Path("assets")
ASSETS.mkdir(exist_ok=True)


# ==========================================
# GITHUB GRAPHQL API
# ==========================================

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

    with urllib.request.urlopen(
        request, timeout=30
    ) as response:
        result = json.load(response)

    if result.get("errors"):
        raise RuntimeError(result["errors"])

    return result["data"]


# ==========================================
# FETCH GITHUB ACCOUNT INFORMATION
# ==========================================

profile = graphql("""
    query {
        viewer {
            login
            createdAt
        }
    }
""")["viewer"]

if profile["login"].lower() != USERNAME.lower():
    raise RuntimeError(
        "Token belongs to a different GitHub account."
    )

joined = datetime.fromisoformat(
    profile["createdAt"].replace("Z", "+00:00")
).date()


# ==========================================
# FETCH CONTRIBUTION HISTORY
# ==========================================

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

    start = max(
        joined,
        end - timedelta(days=364)
    )

    result = graphql(query, {
        "from": f"{start}T00:00:00Z",
        "to": (
            NOW.isoformat()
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

                contributions[date] = item[
                    "contributionCount"
                ]

                colors[date] = item["color"]

    end = start - DAY


# ==========================================
# CALCULATE TOTAL CONTRIBUTIONS
# ==========================================

total = sum(contributions.values())

active_dates = sorted(
    date for date, count in contributions.items()
    if count > 0
)

first_date = (
    active_dates[0] if active_dates else None
)


# ==========================================
# CALCULATE CURRENT STREAK
# ==========================================

current_streak = 0
current_start = None
current_end = None

cursor = TODAY

if contributions.get(cursor, 0) == 0:
    cursor -= DAY

if contributions.get(cursor, 0) > 0:

    current_end = cursor

    while contributions.get(cursor, 0) > 0:

        current_streak += 1
        current_start = cursor
        cursor -= DAY


# ==========================================
# CALCULATE LONGEST STREAK
# ==========================================

longest_streak = 0
longest_start = None
longest_end = None

run_start = None
previous_date = None

for date in active_dates:

    if (
        previous_date is None
        or date - previous_date != DAY
    ):
        run_start = date

    running_streak = (
        date - run_start
    ).days + 1

    if running_streak > longest_streak:

        longest_streak = running_streak
        longest_start = run_start
        longest_end = date

    previous_date = date


# ==========================================
# DATE FORMATTING
# ==========================================

def format_date(date, include_year=False):

    if date is None:
        return ""

    result = f"{date.strftime('%b')} {date.day}"

    if include_year:
        result += f", {date.year}"

    return result


def format_range(start, end):

    if not start or not end:
        return "No active streak"

    if start == end:
        return format_date(start)

    include_year = start.year != end.year

    return (
        f"{format_date(start, include_year)}"
        f" - "
        f"{format_date(end, include_year)}"
    )


total_range = (
    f"{format_date(first_date, True)} - Present"
    if first_date
    else "No contributions"
)

current_range = format_range(
    current_start,
    current_end
)

longest_range = format_range(
    longest_start,
    longest_end
)


# ==========================================
# GENERATE CONTRIBUTION CALENDAR SVG
# ==========================================

start = TODAY - timedelta(days=364)

grid_start = start - timedelta(
    days=(start.weekday() + 1) % 7
)

last_year_total = sum(
    count
    for date, count in contributions.items()
    if start <= date <= TODAY
)

calendar_svg = [

    '<svg xmlns="http://www.w3.org/2000/svg" '
    'width="890" height="200" '
    'viewBox="0 0 890 200">',

    '<rect width="890" height="200" '
    'rx="12" fill="#1a1b26"/>',

    f'<text x="20" y="28" fill="#c0caf5" '
    f'font-size="16" font-family="Arial">'
    f'{last_year_total:,} contributions '
    f'in the last 365 days'
    f'</text>'
]


# Generate weekday labels
weekday_labels = {
    1: "Mon",
    3: "Wed",
    5: "Fri"
}

for row, label in weekday_labels.items():

    calendar_svg.append(
        f'<text x="8" y="{75 + row * 15}" '
        f'fill="#a9b1d6" font-size="9" '
        f'font-family="Arial">'
        f'{label}</text>'
    )


# Generate contribution cells
date = start
last_label_column = -5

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
        f'width="12" height="12" '
        f'rx="2" fill="{color}">'
        f'<title>{date}: '
        f'{count} contributions</title>'
        f'</rect>'
    )

    # Month labels
    if (
        (date.day == 1 or date == start)
        and column - last_label_column >= 3
    ):

        calendar_svg.append(
            f'<text x="{x}" y="53" '
            f'fill="#a9b1d6" '
            f'font-size="11" '
            f'font-family="Arial">'
            f'{date.strftime("%b")}'
            f'</text>'
        )

        last_label_column = column

    date += DAY


# Contribution intensity legend
legend_colors = [
    "#24283b",
    "#0e4429",
    "#006d32",
    "#26a641",
    "#39d353"
]

calendar_svg.append(
    '<text x="713" y="185" '
    'font-size="10" '
    'font-family="Arial" '
    'fill="#a9b1d6">Less</text>'
)

for index, color in enumerate(legend_colors):

    calendar_svg.append(
        f'<rect x="{740 + index * 15}" '
        f'y="175" width="12" height="12" '
        f'rx="2" fill="{color}"/>'
    )

calendar_svg.append(
    '<text x="820" y="185" '
    'font-size="10" '
    'font-family="Arial" '
    'fill="#a9b1d6">More</text>'
)

calendar_svg.append("</svg>")


# Save contribution calendar
(ASSETS / "contribution-calendar.svg").write_text(
    "\n".join(calendar_svg),
    encoding="utf-8"
)


# ==========================================
# GENERATE CONTRIBUTION STREAK SVG
# ==========================================

streak_svg = f"""
<svg xmlns="http://www.w3.org/2000/svg"
     width="650"
     height="220"
     viewBox="0 0 650 220">

    <!-- Background -->
    <rect
        width="650"
        height="220"
        rx="10"
        fill="#1a1b26"
    />

    <!-- Column Separators -->
    <line
        x1="216"
        y1="35"
        x2="216"
        y2="185"
        stroke="#a9b1d6"
        stroke-opacity="0.6"
        stroke-width="1"
    />

    <line
        x1="433"
        y1="35"
        x2="433"
        y2="185"
        stroke="#a9b1d6"
        stroke-opacity="0.6"
        stroke-width="1"
    />

    <g font-family="Verdana, Arial, sans-serif"
       text-anchor="middle">

        <!-- Total Contributions -->
        <text
            x="108"
            y="97"
            font-size="32"
            font-weight="bold"
            fill="#7aa2f7">
            {total:,}
        </text>

        <text
            x="108"
            y="134"
            font-size="14"
            fill="#7aa2f7">
            Total Contributions
        </text>

        <text
            x="108"
            y="164"
            font-size="10.5"
            fill="#38bdae">
            {total_range}
        </text>

        <!-- Current Streak Circle -->
        <circle
            cx="325"
            cy="85"
            r="46"
            fill="none"
            stroke="#7aa2f7"
            stroke-width="5"
        />

        <!-- Flame Background -->
        <circle
            cx="325"
            cy="36"
            r="17"
            fill="#1a1b26"
        />

        <!-- Flame Icon -->
        <g transform="translate(313, 21)">

            <path
                d="M12 0
                   C14 8 24 11 24 20
                   C24 27 19 31 12 31
                   C5 31 0 26 0 20
                   C0 12 6 10 6 5
                   C9 7 10 11 10 14
                   C15 10 14 5 12 0 Z"
                fill="#7aa2f7"
            />

            <path
                d="M12 16
                   C13 20 17 21 17 25
                   C17 28 15 30 12 30
                   C9 30 7 28 7 25
                   C7 21 11 19 12 16 Z"
                fill="#1a1b26"
            />

        </g>

        <!-- Current Streak Number -->
        <text
            x="325"
            y="97"
            font-size="32"
            font-weight="bold"
            fill="#bb9af7">
            {current_streak}
        </text>

        <text
            x="325"
            y="155"
            font-size="14"
            font-weight="bold"
            fill="#bb9af7">
            Current Streak
        </text>

        <text
            x="325"
            y="180"
            font-size="11"
            fill="#38bdae">
            {current_range}
        </text>

        <!-- Longest Streak -->
        <text
            x="542"
            y="97"
            font-size="32"
            font-weight="bold"
            fill="#7aa2f7">
            {longest_streak}
        </text>

        <text
            x="542"
            y="134"
            font-size="14"
            fill="#7aa2f7">
            Longest Streak
        </text>

        <text
            x="542"
            y="164"
            font-size="11"
            fill="#38bdae">
            {longest_range}
        </text>

    </g>

</svg>
"""


# Save contribution streak
(ASSETS / "contribution-streak.svg").write_text(
    streak_svg,
    encoding="utf-8"
)


# ==========================================
# SUCCESS MESSAGE
# ==========================================

print("====================================")
print("GitHub contribution cards generated")
print("====================================")
print(f"Calendar contributions: {last_year_total:,}")
print(f"Total contributions: {total:,}")
print(f"Current streak: {current_streak} days")
print(f"Longest streak: {longest_streak} days")
print("SVG files saved successfully.")
