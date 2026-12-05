import json
import os
import subprocess
import urllib.parse

from pathlib import Path
from datetime import datetime, timedelta, timezone
from collections import Counter
from html import escape

owner = os.environ['PROFILE_OWNER']


def pages(endpoint):
    return json.loads(
        subprocess.check_output(
            ['gh', 'api', '--paginate', '--slurp', endpoint],
            text=True
        )
    )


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

# Collect repository and branch statistics

for r in sorted(repos, key=lambda r: r['name'].lower()):

    path = r['full_name']
    branches = []
    shas = set()

    if r['size'] or r['pushed_at']:
        branches = [
            b
            for page in pages(f'repos/{path}/branches?per_page=100')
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


# Update README statistics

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


# Generate personal commit activity graph

today = datetime.now(timezone.utc).date()

dates = [
    today - timedelta(days=i)
    for i in range(29, -1, -1)
]

daily_counts = Counter(commit_dates.values())

values = [
    daily_counts[d.isoformat()]
    for d in dates
]

total = sum(values)

width = 900
height = 300

left = 65
right = 30
top = 85
bottom = 55

plot_width = width - left - right
plot_height = height - top - bottom

max_value = max(4, max(values))
max_value = ((max_value + 3) // 4) * 4

points = []

for i, value in enumerate(values):

    x = left + i * plot_width / (len(values) - 1)
    y = top + plot_height - value / max_value * plot_height

    points.append((x, y))

point_string = ' '.join(
    f'{x:.2f},{y:.2f}'
    for x, y in points
)

baseline = top + plot_height

area_points = (
    f'{left},{baseline} '
    + point_string
    + f' {width-right},{baseline}'
)

svg = [
    f'<svg xmlns="http://www.w3.org/2000/svg" '
    f'viewBox="0 0 {width} {height}" '
    f'width="{width}" height="{height}">',

    '<defs>',
    '<linearGradient id="area" x1="0" y1="0" x2="0" y2="1">',
    '<stop offset="0%" stop-color="#38bdf8" stop-opacity="0.45"/>',
    '<stop offset="100%" stop-color="#38bdf8" stop-opacity="0.02"/>',
    '</linearGradient>',
    '</defs>',

    '<rect width="900" height="300" rx="14" fill="#0d1117"/>',

    '<rect x="1" y="1" width="898" height="298" '
    'rx="14" fill="none" stroke="#30363d"/>',

    '<g font-family="Arial, sans-serif">',

    '<text x="450" y="30" text-anchor="middle" '
    'fill="#58a6ff" font-size="21" font-weight="bold">'
    'Commit Activity Across Public Branches</text>',

    f'<text x="450" y="56" text-anchor="middle" '
    f'fill="#c9d1d9" font-size="14">'
    f'{escape(owner)} | Last 30 days | {total} personal commits'
    f'</text>'
]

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

# Graph area and line

svg.append(
    f'<polygon points="{area_points}" fill="url(#area)"/>'
)

svg.append(
    f'<polyline points="{point_string}" '
    f'fill="none" stroke="#38bdf8" '
    f'stroke-width="2.5" stroke-linejoin="round"/>'
)

# Data points

for (x, y), value in zip(points, values):

    if value > 0:
        svg.append(
            f'<circle cx="{x}" cy="{y}" r="3.5" '
            f'fill="#ffffff" stroke="#38bdf8" '
            f'stroke-width="1.5"/>'
        )

# Date labels

for i in [0, 5, 10, 15, 20, 25, 29]:

    x = points[i][0]
    label = dates[i].strftime('%d %b')

    svg.append(
        f'<text x="{x}" y="{height-30}" '
        f'text-anchor="middle" fill="#8b949e" '
        f'font-size="11">{label}</text>'
    )

svg.extend([
    '<text x="450" y="287" text-anchor="middle" '
    'fill="#8b949e" font-size="10">'
    'Public branch history | Deduplicated by commit SHA'
    '</text>',
    '</g>',
    '</svg>'
])

assets = Path('assets')
assets.mkdir(exist_ok=True)

(assets / 'contribution-graph.svg').write_text(
    '\n'.join(svg),
    encoding='utf-8'
)

print('Repository statistics updated successfully.')
print('Contribution graph generated successfully.')
