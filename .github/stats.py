import json
import os
import subprocess
import urllib.parse

from pathlib import Path
from datetime import datetime, timezone
from collections import Counter
from html import escape

owner = os.environ['PROFILE_OWNER']


# Fetch paginated GitHub API data

def pages(endpoint):
    return json.loads(
        subprocess.check_output(
            ['gh', 'api', '--paginate', '--slurp', endpoint],
            text=True
        )
    )


# Collect public repositories

repos = [
    r
    for page in pages(f'users/{owner}/repos?per_page=100&type=owner')
    for r in page
    if not r['private']
]

rows = []
all_shas = set()
langs = set()
commit_dates = {}


# Collect repository, branch and commit statistics

for r in sorted(repos, key=lambda r: r['name'].lower()):

    path = r['full_name']
    branches = []
    shas = set()

    if r['size'] or r['pushed_at']:

        branches = [
            b
            for page in pages(
                f'repos/{path}/branches?per_page=100'
            )
            for b in page
        ]

    for b in branches:

        sha = urllib.parse.quote(
            b['commit']['sha'],
            safe=''
        )

        for page in pages(
            f'repos/{path}/commits?sha={sha}&per_page=100'
        ):

            for c in page:

                commit_sha = c['sha']

                shas.add(commit_sha)

                author = c.get('author') or {}

                if author.get('login', '').lower() == owner.lower():

                    commit_dates[commit_sha] = (
                        c['commit']['author']['date'][:10]
                    )

    all_shas.update(shas)

    if r['language']:
        langs.add(r['language'])

    rows.append(
        (r['name'], len(branches), len(shas))
    )


# Generate repository statistics

lines = [
    f'**Public repositories:** {len(repos)} · '
    f'**Branches:** {sum(r[1] for r in rows)} · '
    f'**Unique repository commits:** {len(all_shas)}',
    '',
    '**Primary languages:** ' +
    (', '.join(sorted(langs)) or 'None'),
    '',
    '| Repository | Branches | Unique commits |',
    '| --- | ---: | ---: |'
]

lines += [
    f'| [{n}](https://github.com/{owner}/{n}) | {b} | {c} |'
    for n, b, c in rows
]

lines += [
    '',
    'Counts include commits by all authors reachable '
    'from current public branches, including forks and '
    'shared history (deduplicated by SHA). '
    'Private repositories and deleted branches are excluded. '
    'These are not official GitHub contribution totals.'
]


# Update README.md

p = Path('README.md')

s = p.read_text(encoding='utf-8')

a = '<!-- STATS:START -->'
z = '<!-- STATS:END -->'

if a not in s or z not in s:
    raise ValueError('README statistics markers are missing.')

p.write_text(
    s.split(a, 1)[0]
    + a + '\n'
    + '\n'.join(lines)
    + '\n' + z
    + s.split(z, 1)[1],
    encoding='utf-8'
)


# ==========================================
# THREE-YEAR PERSONAL COMMIT ACTIVITY GRAPH
# ==========================================

today = datetime.now(timezone.utc).date()

years = [
    today.year - 2,
    today.year - 1,
    today.year
]


# Calculate monthly commit counts

monthly_counts = Counter(
    date[:7] for date in commit_dates.values()
    if date <= today.isoformat()
)

yearly_data = {
    year: [
        monthly_counts[f'{year}-{month:02d}']
        for month in range(1, 13)
    ]
    for year in years
}

yearly_totals = {
    year: sum(yearly_data[year])
    for year in years
}

total = sum(yearly_totals.values())


# Graph configuration

width = 1000
height = 420

left = 65
right = 30
top = 145
bottom = 75

plot_width = width - left - right
plot_height = height - top - bottom

baseline = top + plot_height

colors = [
    '#64748b',
    '#38bdf8',
    '#34d399'
]

months = [
    'Jan', 'Feb', 'Mar', 'Apr',
    'May', 'Jun', 'Jul', 'Aug',
    'Sep', 'Oct', 'Nov', 'Dec'
]

max_value = max(
    4,
    max(
        value
        for values in yearly_data.values()
        for value in values
    )
)

max_value = ((max_value + 3) // 4) * 4


# SVG background and title

svg = [

    f'<svg xmlns="http://www.w3.org/2000/svg" '
    f'width="{width}" height="{height}" '
    f'viewBox="0 0 {width} {height}">',

    '<rect width="1000" height="420" '
    'rx="15" fill="#0d1117"/>',

    '<rect x="1" y="1" width="998" height="418" '
    'rx="15" fill="none" stroke="#30363d"/>',

    '<g font-family="Arial, sans-serif">',

    '<text x="500" y="32" text-anchor="middle" '
    'fill="#58a6ff" font-size="23" font-weight="bold">'
    'Three-Year Commit Activity</text>',

    f'<text x="500" y="57" text-anchor="middle" '
    f'fill="#c9d1d9" font-size="14">'
    f'{escape(owner)} | {total} personal commits'
    f'</text>'
]


# Year-wise summary cards

for i, year in enumerate(years):

    x = 65 + i * 300

    year_label = (
        f'{year} YTD'
        if year == today.year
        else str(year)
    )

    svg.append(
        f'<rect x="{x}" y="75" width="270" '
        f'height="50" rx="8" fill="#161b22" '
        f'stroke="#30363d"/>'
    )

    svg.append(
        f'<text x="{x+15}" y="106" '
        f'fill="{colors[i]}" font-size="17" '
        f'font-weight="bold">{year_label}</text>'
    )

    svg.append(
        f'<text x="{x+255}" y="106" '
        f'text-anchor="end" fill="#ffffff" '
        f'font-size="17" font-weight="bold">'
        f'{yearly_totals[year]} commits</text>'
    )


# Horizontal grid lines

for i in range(5):

    value = max_value * i // 4

    y = baseline - plot_height * i / 4

    svg.append(
        f'<line x1="{left}" y1="{y}" '
        f'x2="{width-right}" y2="{y}" '
        f'stroke="#30363d" stroke-dasharray="4 4"/>'
    )

    svg.append(
        f'<text x="{left-12}" y="{y+4}" '
        f'text-anchor="end" fill="#8b949e" '
        f'font-size="12">{value}</text>'
    )


# Monthly grouped bar chart

group_width = plot_width / 12
bar_width = group_width * 0.22

for month in range(12):

    group_x = left + month * group_width

    for i, year in enumerate(years):

        # Skip future months in the current year

        if year == today.year and month + 1 > today.month:
            continue

        value = yearly_data[year][month]

        bar_height = (
            value / max_value * plot_height
        )

        x = (
            group_x
            + group_width * 0.14
            + i * bar_width
        )

        y = baseline - bar_height

        svg.append(
            f'<rect x="{x:.2f}" y="{y:.2f}" '
            f'width="{bar_width-3:.2f}" '
            f'height="{bar_height:.2f}" '
            f'rx="2" fill="{colors[i]}">'
            f'<title>{months[month]} {year}: '
            f'{value} commits</title></rect>'
        )

    svg.append(
        f'<text x="{group_x+group_width/2}" '
        f'y="{baseline+20}" text-anchor="middle" '
        f'fill="#8b949e" font-size="12">'
        f'{months[month]}</text>'
    )


# Year legend

for i, year in enumerate(years):

    x = 340 + i * 120

    svg.append(
        f'<rect x="{x}" y="378" width="12" '
        f'height="12" rx="2" fill="{colors[i]}"/>'
    )

    svg.append(
        f'<text x="{x+20}" y="389" '
        f'fill="#c9d1d9" font-size="13">'
        f'{year}</text>'
    )


# Graph footer

svg.extend([

    '<text x="500" y="410" text-anchor="middle" '
    'fill="#8b949e" font-size="11">'
    'Public branch history | Deduplicated by commit SHA'
    '</text>',

    '</g>',

    '</svg>'
])


# Create assets folder automatically

assets = Path('assets')

assets.mkdir(exist_ok=True)


# Save generated SVG graph

(assets / 'contribution-graph.svg').write_text(
    '\n'.join(svg),
    encoding='utf-8'
)


# Execution logs

print('Repository statistics updated successfully.')

print('Three-year contribution graph generated successfully.')

for year in years:
    print(f'{year}: {yearly_totals[year]} personal commits')

print(f'Total personal commits: {total}')
