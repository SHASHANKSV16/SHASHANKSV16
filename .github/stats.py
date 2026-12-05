import json, os, subprocess, urllib.parse
from pathlib import Path
owner = os.environ['PROFILE_OWNER']
def pages(endpoint):
    return json.loads(subprocess.check_output(['gh','api','--paginate','--slurp',endpoint], text=True))
repos = [r for page in pages(f'users/{owner}/repos?per_page=100&type=owner') for r in page if not r['private']]
rows=[]; all_shas=set(); langs=set()
for r in sorted(repos,key=lambda r:r['name'].lower()):
    path=r['full_name']; branches=[]; shas=set()
    if r['size'] or r['pushed_at']:
        branches=[b for page in pages(f'repos/{path}/branches?per_page=100') for b in page]
    for b in branches:
        sha=urllib.parse.quote(b['commit']['sha'],safe='')
        for page in pages(f'repos/{path}/commits?sha={sha}&per_page=100'):
            shas.update(c['sha'] for c in page)
    all_shas.update(shas)
    if r['language']: langs.add(r['language'])
    rows.append((r['name'],len(branches),len(shas)))
lines=[f'**Public repositories:** {len(repos)} · **Branches:** {sum(r[1] for r in rows)} · **Unique repository commits:** {len(all_shas)}', '', '**Primary languages:** '+(', '.join(sorted(langs)) or 'None'), '', '| Repository | Branches | Unique commits |','| --- | ---: | ---: |']
lines += [f'| [{n}](https://github.com/{owner}/{n}) | {b} | {c} |' for n,b,c in rows]
lines += ['', 'Counts include commits by all authors reachable from current public branches, including forks and shared history (deduplicated by SHA). Private repositories and deleted branches are excluded. These are not official GitHub contribution totals.']
p=Path('README.md'); s=p.read_text(); a='<!-- STATS:START -->'; z='<!-- STATS:END -->'; p.write_text(s.split(a)[0]+a+'\n'+'\n'.join(lines)+'\n'+z+s.split(z)[1])
