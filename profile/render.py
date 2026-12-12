#!/usr/bin/env python3
"""Render the animated SVG cards for the AsurNikul GitHub profile README.

    GITHUB_TOKEN=... python profile/render.py      # live data from the GraphQL API
    python profile/render.py                       # public REST + page scrape, then sample data
    STATIC=1 python profile/render.py              # final frame only, no animation

Cards work inside GitHub's image sandbox: no JavaScript, CSS keyframes + SMIL only,
fonts subset per card and embedded as base64 WOFF.
"""
import base64
import datetime as dt
import io
import json
import math
import os
import random
import re
import urllib.request
from pathlib import Path

from fontTools import subset
from fontTools.ttLib import TTFont
from PIL import Image

HERE = Path(__file__).resolve().parent
OUT = HERE / 'cards'
STATIC = os.environ.get('STATIC') == '1'
TOKEN = os.environ.get('GITHUB_TOKEN', '')
USER = 'AsurNikul'
PORTFOLIO = 'https://nikulsolanki.in'

ME = {
    'name': 'Nikul Solanki',
    'roles': ['Senior Full Stack Developer', 'React Native Engineer',
              'Node.js & Express Backend Builder', 'AI-assisted: Claude Code + Cursor'],
    'location': 'Ahmedabad, Gujarat, India',
    'college': 'BCA, Gujarat University · 2021–2024',
    'learning': 'Learning: AI agents, Claude Code workflows & system design',
    'status': 'open to remote work',
    'orbit': ['react', 'nodedotjs', 'typescript', 'postgresql', 'docker', 'mongodb', 'redis', 'claude'],
}

CHAT = [
    ('Who are you?', 'Nikul, a senior full stack & React Native developer from Ahmedabad, India.'),
    ('What do you build?', 'Mobile apps end to end: React Native clients, Node.js / Express / Nest.js APIs, '
                           'PostgreSQL & MongoDB, Redis caching and Docker deploys.'),
    ("Biggest thing you've shipped?", 'Health-e, an ABHA / ABDM digital health locker with 500K+ installs.'),
    ('How do you work these days?', 'AI-assisted: Claude Code and Cursor with sharp prompt engineering and '
                                    'tight reviews. Faster, never sloppier.'),
]

RINGS = [
    ('MOBILE & FRONTEND', 'tan', ['react', 'typescript', 'javascript', 'apple', 'android', 'redux',
                                  'reactquery', 'nextdotjs', 'tailwindcss', 'expo', 'swift', 'kotlin']),
    ('BACKEND & DATA', 'sage', ['nodedotjs', 'express', 'nestjs', 'graphql', 'postgresql', 'mongodb',
                                'redis', 'prisma', 'socketdotio', 'typeorm', 'jsonwebtokens', 'sqlite']),
    ('DEVOPS, AI & TOOLS', 'butter', ['docker', 'nginx', 'githubactions', 'git', 'firebase', 'claude',
                                      'cursor', 'anthropic', 'fastlane', 'xcode', 'androidstudio', 'figma']),
]

PROJECTS = [
    dict(name='react-native-tab-strip', chip='Public', url=f'https://github.com/{USER}/react-native-tab-strip',
         desc='An animated, customizable tab bar for React Native, published on npm with smooth indicator motion.',
         lang='React Native', tech=['react', 'npm', 'typescript']),
    dict(name='animatedTopTabBar', chip='Public', url=f'https://github.com/{USER}/animatedTopTabBar',
         desc='Animated top tabs for React Native screens, packaged as a reusable npm component.',
         lang='React Native', tech=['react', 'npm', 'javascript']),
    dict(name='Health-e', chip='Production', url=PORTFOLIO,
         desc='Digital health locker & ABHA PHR app on ABDM with 500K+ installs, document scanning and offline sync.',
         lang='TypeScript', tech=['react', 'typescript', 'redux']),
    dict(name='GymVice', chip='Production', url=PORTFOLIO,
         desc='Trainer marketplace with live chat, bookings, offline workout logging and a Node.js WebSocket backend.',
         lang='TypeScript', tech=['react', 'nodedotjs', 'socketdotio']),
]

# (file key, label, url, icon). Email goes through the portfolio contact section.
LINKS = [
    ('portfolio', 'Portfolio', PORTFOLIO, 'globe'),
    ('linkedin', 'LinkedIn', 'https://www.linkedin.com/in/solankinikul/', 'linkedin'),
    ('email', 'Email', f'{PORTFOLIO}/#contact', 'gmail'),
    ('github', 'GitHub', f'https://github.com/{USER}', 'github'),
    ('npm', 'npm', 'https://www.npmjs.com/~nik_solanki', 'npm'),
    ('stackoverflow', 'Stack Overflow', 'https://stackoverflow.com/users/20278666/solanki-nikul', 'stackoverflow'),
    ('whatsapp', 'WhatsApp', f'{PORTFOLIO}/#contact', 'whatsapp'),
]

ACHIEVEMENTS = [('pull-shark', 'Pull Shark'), ('quickdraw', 'Quickdraw'), ('yolo', 'YOLO'),
                ('pair-extraordinaire', 'Pair Extraordinaire'), ('starstruck', 'Starstruck'),
                ('galaxy-brain', 'Galaxy Brain'), ('public-sponsor', 'Public Sponsor'),
                ('arctic-code-vault-contributor', 'Arctic Code Vault')]

# ---------------------------------------------------------------- palette
BG, BORDER, PANEL, PANEL2 = '#0F1012', '#26292E', '#17191C', '#1F2125'
TEXT, MUTED, DARK = '#F3EEE6', '#A29C94', '#0F1012'
TAN, BUT, SAGE, BLUSH = '#FF8A3D', '#FFD45C', '#8FD694', '#FF9EB1'
ACC = {'tan': TAN, 'butter': BUT, 'sage': SAGE, 'blush': BLUSH}
HEAT = ['#1C1E22', '#2E4429', '#4C7A38', '#8FD694', '#FFD45C', '#FF8A3D']
SOLID = [TAN, BLUSH, SAGE, BUT]


def rgb(h):
    h = h.lstrip('#')
    return [int(h[i:i + 2], 16) for i in (0, 2, 4)]


def mix(a, b, t):
    return '#' + ''.join(f'{round(x + (y - x) * t):02X}' for x, y in zip(rgb(a), rgb(b)))


def lum(h):
    r, g, b = rgb(h)
    return (0.2126 * r + 0.7152 * g + 0.0722 * b) / 255


def on_dark(h):
    return TEXT if lum(h) < 0.22 else h


def on_light(h):
    return mix(h, '#000000', 0.45) if lum(h) > 0.68 else h


def esc(s):
    return str(s).replace('&', '&amp;').replace('<', '&lt;').replace('>', '&gt;').replace('"', '&quot;')


def fmt(n):
    if n is None:
        return '—'
    return f'{n / 1000:.1f}K'.replace('.0K', 'K') if n >= 10000 else f'{n:,}'


def day(d):
    d = dt.date.fromisoformat(d) if isinstance(d, str) else d
    return f'{d:%b} {d.day}, {d.year}'


def p(t, total):
    return f'{max(0.0, min(100.0, t / total * 100)):.2f}%'


# ---------------------------------------------------------------- fonts & text
FONT_FILES = {
    'b5': ('bricolage-grotesque-latin-500-normal.woff', 'Bricolage', 500),
    'b7': ('bricolage-grotesque-latin-700-normal.woff', 'Bricolage', 700),
    'b8': ('bricolage-grotesque-latin-800-normal.woff', 'Bricolage', 800),
    'm': ('fragment-mono-latin-400-normal.woff', 'Fragment Mono', 400),
}
_METRICS = {}
for _k, (_f, _, _) in FONT_FILES.items():
    _t = TTFont(HERE / 'fonts' / _f)
    _METRICS[_k] = (_t.getBestCmap(), _t['hmtx'], _t['head'].unitsPerEm)
USED = {k: set() for k in FONT_FILES}
CSS = []


def tw(s, f='b5', size=16, ls=0):
    cmap, hm, upem = _METRICS[f]
    return sum(hm[cmap.get(ord(c), '.notdef')][0] for c in s) * size / upem + ls * len(s)


def T(x, y, s, f='b5', size=16, fill=TEXT, anchor='start', ls=0, attrs=''):
    """<text> that records its glyphs for subsetting. s may be [(text, fill), ...]."""
    parts = s if isinstance(s, list) else [(s, None)]
    for t, _ in parts:
        USED[f].update(t)
    body = ''.join(f'<tspan fill="{c}">{esc(t)}</tspan>' if c else esc(t) for t, c in parts)
    a = f' text-anchor="{anchor}"' if anchor != 'start' else ''
    l = f' letter-spacing="{ls}"' if ls else ''
    return f'<text x="{x:.1f}" y="{y:.1f}" class="{f}" font-size="{size}" fill="{fill}"{a}{l} {attrs}>{body}</text>'


def wrap(text, f, size, maxw):
    lines, cur = [], ''
    for w in text.split():
        t = f'{cur} {w}'.strip()
        if cur and tw(t, f, size) > maxw:
            lines.append(cur)
            cur = w
        else:
            cur = t
    return lines + [cur]


def font_css():
    css = []
    for k, (file, fam, wt) in FONT_FILES.items():
        if not USED[k]:
            continue
        font = TTFont(HERE / 'fonts' / file)
        opts = subset.Options()
        opts.flavor = 'woff'
        sub = subset.Subsetter(opts)
        sub.populate(text=''.join(sorted(USED[k] | {' '})))
        sub.subset(font)
        buf = io.BytesIO()
        font.flavor = 'woff'
        font.save(buf)
        b64 = base64.b64encode(buf.getvalue()).decode()
        css.append(f"@font-face{{font-family:'{fam}';font-weight:{wt};"
                   f"src:url(data:font/woff;base64,{b64}) format('woff')}}")
    css.append(".b5,.b7,.b8{font-family:'Bricolage',sans-serif}.b5{font-weight:500}.b7{font-weight:700}"
               ".b8{font-weight:800}.m{font-family:'Fragment Mono',monospace}")
    return ''.join(css)


ICONS = json.loads((HERE / 'icons.json').read_text())


def icon(slug, x, y, size, color=None, extra=''):
    ic = ICONS[slug]
    return (f'<path d="{ic["path"]}" fill="{color or "#" + ic["hex"]}" '
            f'transform="translate({x - size / 2:.1f} {y - size / 2:.1f}) scale({size / 24:.4f})" {extra}/>')


def heading(title, sub, x=40, y=58):
    return (f'<rect x="{x}" y="{y - 24}" width="5" height="26" rx="2.5" fill="{TAN}"/>'
            + T(x + 16, y, title, 'b8', 30) + (T(x + 16, y + 26, sub, 'm', 13, MUTED) if sub else ''))


# ---------------------------------------------------------------- card wrapper
SAMPLE = False


def to_still(s):
    """Final frame: drop SMIL, prefix ids so the copy can live next to the animated one."""
    s = re.sub(r'<animateMotion\b[^>]*?>.*?</animateMotion>', '', s, flags=re.S)
    s = re.sub(r'<(animate|animateTransform|animateMotion|set)\b[^>]*/>', '', s)
    return s.replace('id="', 'id="s-').replace('url(#', 'url(#s-').replace('href="#', 'href="#s-')


def write_card(name, w, h, title, build, frame=True, data=True):
    for k in USED:
        USED[k].clear()
    CSS.clear()
    body = build()
    tag = T(w - 22, 28, 'SAMPLE DATA', 'm', 11, BLUSH, 'end', 1) if SAMPLE and data else ''
    still = to_still(body)
    if STATIC:
        content, base = f'<g class="S">{still}</g>', '.S *{animation:none!important}'
    else:
        content = f'<g class="A">{body}</g><g class="S">{still}</g>'
        base = ('.S{display:none}.S *{animation:none!important}.S .ao{display:none}'
                '@media (prefers-reduced-motion:reduce){.A{display:none}.S{display:inline}}')
    style = font_css() + base + ''.join(dict.fromkeys(CSS))
    fr = (f'<rect x=".5" y=".5" width="{w - 1}" height="{h - 1}" rx="18" fill="{BG}" stroke="{BORDER}"/>'
          if frame else '')
    svg = (f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}" '
           f'role="img" aria-labelledby="t"><title id="t">{esc(title)}</title><style>{style}</style>'
           f'{fr}{content}{tag}</svg>')
    (OUT / f'{name}.svg').write_text(svg)
    print(f'  {name}.svg  {len(svg) // 1024} KB')


# ---------------------------------------------------------------- data
def get(url, data=None, headers=None):
    hdr = {'User-Agent': 'profile-cards'}
    if TOKEN and 'api.github.com' in url:
        hdr['Authorization'] = f'bearer {TOKEN}'
    req = urllib.request.Request(url, data=data, headers={**hdr, **(headers or {})})
    with urllib.request.urlopen(req, timeout=30) as r:
        return r.read()


def jget(url, **kw):
    return json.loads(get(url, **kw))


GQL = """query($login:String!){user(login:$login){createdAt followers{totalCount}
repositories(first:100,ownerAffiliations:OWNER,isFork:false,privacy:PUBLIC){totalCount
 nodes{stargazerCount languages(first:10,orderBy:{field:SIZE,direction:DESC}){edges{size node{name}}}}}
repositoriesContributedTo(first:1,contributionTypes:[COMMIT,PULL_REQUEST,ISSUE,REPOSITORY]){totalCount}
pullRequests{totalCount} issues{totalCount}
contributionsCollection{totalCommitContributions contributionCalendar{totalContributions
 weeks{contributionDays{date contributionCount}}}}}}"""


def from_graphql():
    r = jget('https://api.github.com/graphql',
             data=json.dumps({'query': GQL, 'variables': {'login': USER}}).encode())
    if r.get('errors'):
        raise RuntimeError(r['errors'][0].get('message'))
    u = r['data']['user']
    langs = {}
    for n in u['repositories']['nodes']:
        for e in n['languages']['edges']:
            langs[e['node']['name']] = langs.get(e['node']['name'], 0) + e['size']
    cc = u['contributionsCollection']
    return dict(followers=u['followers']['totalCount'], repos=u['repositories']['totalCount'],
                stars=sum(n['stargazerCount'] for n in u['repositories']['nodes']),
                contributed=u['repositoriesContributedTo']['totalCount'],
                prs=u['pullRequests']['totalCount'], issues=u['issues']['totalCount'],
                commits=cc['totalCommitContributions'], created=u['createdAt'], langs=langs,
                days=[(d['date'], d['contributionCount']) for w in cc['contributionCalendar']['weeks']
                      for d in w['contributionDays']])


def scrape_calendar():
    html = get(f'https://github.com/users/{USER}/contributions').decode()
    cells = re.findall(r'data-date="([\d-]+)" id="(contribution-day-component-\d+-\d+)"', html)
    tips = dict(re.findall(r'for="(contribution-day-component-\d+-\d+)"[^>]*>(\w+) contributions? on', html))
    days = sorted((d, 0 if tips.get(i, 'No') == 'No' else int(tips[i])) for d, i in cells)
    if not days:
        raise RuntimeError('no calendar cells found')
    return days


def from_public():
    u = jget(f'https://api.github.com/users/{USER}')
    repos = [r for r in jget(f'https://api.github.com/users/{USER}/repos?per_page=100') if not r['fork']]
    langs = {}
    for r in repos:
        for k, v in jget(r['languages_url']).items():
            langs[k] = langs.get(k, 0) + v
    prs = jget(f'https://api.github.com/search/issues?q=author:{USER}+type:pr&per_page=100')
    issues = jget(f'https://api.github.com/search/issues?q=author:{USER}+type:issue&per_page=1')
    days = scrape_calendar()
    try:
        commits = jget(f'https://api.github.com/search/commits?q=author:{USER}+committer-date:>{days[0][0]}'
                       '&per_page=1')['total_count']
    except Exception:  # commit search is flaky without a token; the calendar is a fair stand-in
        commits = sum(c for _, c in days)
    return dict(followers=u['followers'], repos=u['public_repos'], stars=sum(r['stargazers_count'] for r in repos),
                contributed=len({i['repository_url'] for i in prs['items']}), prs=prs['total_count'],
                issues=issues['total_count'], commits=commits, created=u['created_at'], langs=langs, days=days)


def sample_data():
    rnd = random.Random(7)
    today = dt.date.today()
    days = [((today - dt.timedelta(days=i)).isoformat(), rnd.choice([0, 0, 1, 2, 3, 5, 8]))
            for i in range(370, -1, -1)]
    return dict(followers=42, repos=18, stars=64, contributed=9, prs=37, issues=12, commits=640,
                created='2022-05-03T00:00:00Z', langs={'TypeScript': 60, 'JavaScript': 30, 'Kotlin': 6, 'Swift': 4},
                days=days)


def scrape_achievements():
    html = get(f'https://github.com/{USER}?tab=achievements').decode()
    found = {}
    for slug, inner in re.findall(r'achievement=([a-z-]+)&amp;tab=achievements"[^>]*>(.*?)</a>', html, re.S):
        tier = re.search(r'>x(\d)<', inner)
        found[slug] = max(found.get(slug, 1), int(tier.group(1)) if tier else 1)
    return found


def avatar_img():
    img = Image.open(io.BytesIO(get(f'https://avatars.githubusercontent.com/{USER}?s=460'))).convert('RGB')
    w, h = img.size
    # the profile photo is full-body: crop to the face before tiling
    return img.crop((int(w * .24), int(h * .06), int(w * .80), int(h * .62))).resize((240, 240))


def sample_avatar():
    img = Image.new('RGB', (240, 240))
    for y in range(240):
        for x in range(240):
            img.putpixel((x, y), tuple(int(a + (b - a) * (x + y) / 480) for a, b in zip(rgb(TAN), rgb(SAGE))))
    return img


def load():
    global SAMPLE
    d = None
    for src in ([from_graphql] if TOKEN else []) + [from_public]:
        try:
            d = src()
            print(f'data: {src.__name__}')
            break
        except Exception as e:
            print(f'warn: {src.__name__} failed: {e}')
    if d is None:
        print('warn: using SAMPLE data')
        d, SAMPLE = sample_data(), True
    d['days'] = d['days'][-371:]
    d['total'] = sum(c for _, c in d['days'])
    for key, fn, fallback in [('achievements', scrape_achievements, {}), ('avatar', avatar_img, None),
                              ('npm', lambda: jget('https://api.npmjs.org/downloads/point/last-year/'
                                                   'react-native-tab-strip')['downloads'], None)]:
        try:
            d[key] = fn()
        except Exception as e:
            print(f'warn: {key} failed: {e}')
            d[key] = fallback
    if d['avatar'] is None:
        d['avatar'], SAMPLE = sample_avatar(), True
    return d


def jpeg_b64(img, size, q=82):
    buf = io.BytesIO()
    img.resize((size, size)).save(buf, 'JPEG', quality=q)
    return 'data:image/jpeg;base64,' + base64.b64encode(buf.getvalue()).decode()


def levels(counts):
    nz = sorted(c for c in counts if c)
    if not nz:
        return lambda c: 0
    qs = [nz[min(len(nz) - 1, int(len(nz) * q))] for q in (.2, .4, .6, .8)]
    return lambda c: 0 if c == 0 else 1 + sum(c > q for q in qs)


def grid(days):
    """(col, row, date, count) on a Sunday-first week grid."""
    off = (dt.date.fromisoformat(days[0][0]).weekday() + 1) % 7
    return [((i + off) // 7, (i + off) % 7, d, c) for i, (d, c) in enumerate(days)]


def streaks(days):
    i = len(days) - 1
    if days[i][1] == 0:
        i -= 1
    end, cur = i, 0
    while i >= 0 and days[i][1] > 0:
        cur, i = cur + 1, i - 1
    cur_rng = (days[i + 1][0], days[end][0]) if cur else None
    best, best_rng, run = 0, None, 0
    for j, (d, c) in enumerate(days):
        run = run + 1 if c else 0
        if run > best:
            best, best_rng = run, (days[j - run + 1][0], d)
    return cur, cur_rng, best, best_rng


assert streaks([('a', 1), ('b', 0), ('c', 2), ('d', 3), ('e', 0)]) == (2, ('c', 'd'), 2, ('c', 'd'))
assert levels([0, 1, 5, 9])(0) == 0 and levels([0, 1, 5, 9])(9) >= levels([0, 1, 5, 9])(1)


# ---------------------------------------------------------------- shared pieces
def typewriter(x, y, texts, f, size, fill, per=4.0, type_t=1.6, erase_t=0.4, hold_end=0.7, cur=TAN, key='tw'):
    total = per * len(texts)
    out, cur_ev, first_w = [], [], 0
    for i, s in enumerate(texts):
        ws = [tw(s[:k], f, size) for k in range(len(s) + 1)]
        n, t0 = len(s), i * per
        ev = [(t0 + type_t * k / n, ws[k]) for k in range(1, n + 1)]
        es = t0 + per - hold_end - erase_t
        ev += [(es + erase_t * (n - k) / n, ws[k]) for k in range(n - 1, -1, -1)]
        cur_ev += ev
        seq = [(0, 0)] + ev + [(total, 0)]
        kt = ';'.join(f'{t / total:.4f}' for t, _ in seq)
        vals = ';'.join(f'{v:.1f}' for _, v in seq)
        first_w = first_w or ws[n]
        out.append(f'<clipPath id="{key}{i}"><rect x="{x}" y="{y - size * 1.05}" height="{size * 1.5}" '
                   f'width="{ws[n] if i == 0 else 0:.1f}"><animate attributeName="width" values="{vals}" '
                   f'keyTimes="{kt}" dur="{total}s" calcMode="discrete" repeatCount="indefinite"/></rect></clipPath>'
                   + T(x, y, s, f, size, fill, attrs=f'clip-path="url(#{key}{i})"'))
    seq = [(0, 0)] + cur_ev + [(total, 0)]
    out.append(f'<rect class="blink" x="{x + first_w + 2:.1f}" y="{y - size * .8:.1f}" width="{size * .55:.1f}" '
               f'height="{size:.1f}" fill="{cur}"><animate attributeName="x" '
               f'values="{";".join(f"{x + v + 2:.1f}" for _, v in seq)}" '
               f'keyTimes="{";".join(f"{t / total:.4f}" for t, _ in seq)}" dur="{total}s" calcMode="discrete" '
               f'repeatCount="indefinite"/></rect>')
    CSS.append('.blink{animation:blink 1s steps(1) infinite}@keyframes blink{50%{opacity:0}}')
    return ''.join(out)


def small_icon(kind, x, y, c=TAN):
    g = {
        'pin': f'<path d="M0-9a6.5 6.5 0 0 1 6.5 6.5C6.5 2.5 0 9 0 9s-6.5-6.5-6.5-11.5A6.5 6.5 0 0 1 0-9z" fill="{c}"/>'
               f'<circle cy="-2.6" r="2.4" fill="{BG}"/>',
        'cap': f'<path d="M-10-2L0-7 10-2 0 3z" fill="{c}"/><path d="M-6 0v5c0 2 12 2 12 0V0L0 3z" fill="{c}"/>'
               f'<path d="M9-1.5v6" stroke="{c}" stroke-width="1.5"/>',
        'spark': f'<path d="M0-9L2.2-2.2 9 0 2.2 2.2 0 9-2.2 2.2-9 0-2.2-2.2z" fill="{c}"/>',
    }[kind]
    return f'<g transform="translate({x} {y})">{g}</g>'


def shine(x, y, h, i, key):
    CSS.append('.sh{animation:sh 6s ease-in-out infinite}'
               '@keyframes sh{0%{transform:translateX(0)}35%,100%{transform:translateX(900px)}}')
    return (f'<defs><linearGradient id="shg" x1="0" x2="1"><stop offset="0" stop-color="#fff" stop-opacity="0"/>'
            f'<stop offset=".5" stop-color="#fff" stop-opacity=".45"/><stop offset="1" stop-color="#fff" stop-opacity="0"/>'
            f'</linearGradient></defs><g clip-path="url(#{key})"><rect class="sh ao" x="{x - 160:.1f}" y="{y - 40}" '
            f'width="90" height="{h + 80}" fill="url(#shg)" transform="skewX(-20)" '
            f'style="animation-delay:{i * 1.5:.1f}s"/></g>')


PB_CSS = '.pb{transform-box:fill-box;animation:pb 1.4s cubic-bezier(.2,.8,.2,1) both}@keyframes pb{from{transform:scaleX(0)}}'


def arc(cx, cy, rx, ry, a1, a2, sweep=1):
    large = 1 if abs(a2 - a1) > math.pi else 0
    return f'A{rx} {ry} 0 {large} {sweep} {cx + rx * math.cos(a2):.2f} {cy + ry * math.sin(a2):.2f}'


def pt(cx, cy, rx, ry, a, dy=0):
    return f'{cx + rx * math.cos(a):.2f} {cy + ry * math.sin(a) + dy:.2f}'


# ---------------------------------------------------------------- cards
def header():
    cx, cy, R = 232, 232, 118
    o = [f'<defs><clipPath id="av"><circle cx="{cx}" cy="{cy}" r="{R}"/></clipPath>'
         f'<linearGradient id="ring" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="{TAN}"/>'
         f'<stop offset=".5" stop-color="{BUT}"/><stop offset="1" stop-color="{SAGE}"/></linearGradient>'
         f'<linearGradient id="scan" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#fff" stop-opacity="0"/>'
         f'<stop offset=".5" stop-color="#fff" stop-opacity=".45"/><stop offset="1" stop-color="#fff" stop-opacity="0"/>'
         f'</linearGradient></defs>']
    weeks = {}
    for col, _, _, c in grid(D['days']):
        weeks[col] = weeks.get(col, 0) + c
    wk = [weeks[k] for k in sorted(weeks)][-52:]
    mx, lv = max(wk) or 1, levels(wk)
    for i, v in enumerate(wk):
        a = -math.pi / 2 + i * 2 * math.pi / 52
        r0, L = R + 27, 5 + 22 * (v / mx) ** .6
        o.append(f'<line class="hb" x1="{cx + r0 * math.cos(a):.1f}" y1="{cy + r0 * math.sin(a):.1f}" '
                 f'x2="{cx + (r0 + L) * math.cos(a):.1f}" y2="{cy + (r0 + L) * math.sin(a):.1f}" '
                 f'stroke="{HEAT[lv(v)] if v else "#2A2D33"}" stroke-width="4" stroke-linecap="round" '
                 f'pathLength="1" style="animation-delay:{i * .03:.2f}s"/>')
    CSS.append('.hb{stroke-dasharray:1;animation:hb 14s ease-out infinite both}'
               '@keyframes hb{0%{stroke-dashoffset:1}12%,88%{stroke-dashoffset:0}100%{stroke-dashoffset:1}}')
    o.append(f'<circle cx="{cx}" cy="{cy}" r="{R + 12}" fill="none" stroke="{BORDER}" stroke-width="5"/>'
             f'<circle class="spin" cx="{cx}" cy="{cy}" r="{R + 12}" fill="none" stroke="url(#ring)" '
             f'stroke-width="5" stroke-linecap="round" stroke-dasharray="70 18"/>'
             f'<circle cx="{cx}" cy="{cy}" r="{R}" fill="#1C1E22"/>'
             f'<image class="ph" href="{jpeg_b64(D["avatar"], 240)}" x="{cx - R}" y="{cy - R}" width="{2 * R}" '
             f'height="{2 * R}" clip-path="url(#av)"/>')
    CSS.append(f'.spin{{transform-origin:{cx}px {cy}px;animation:spin 16s linear infinite}}'
               '@keyframes spin{to{transform:rotate(360deg)}}'
               '.ph{animation:ph 14s ease-in-out infinite}'
               '@keyframes ph{0%,32%{opacity:0}42%,78%{opacity:1}84%,100%{opacity:0}}')
    n, tile = 24, 2 * R / 24
    small = D['avatar'].resize((n, n))
    rnd = random.Random(42)
    for gy in range(n):
        for gx in range(n):
            tx, ty = cx - R + gx * tile, cy - R + gy * tile
            if math.hypot(tx + tile / 2 - cx, ty + tile / 2 - cy) > R - 3:
                continue
            a, dist = rnd.uniform(0, 2 * math.pi), rnd.uniform(140, 340)
            c = '#{:02X}{:02X}{:02X}'.format(*small.getpixel((gx, gy)))
            o.append(f'<rect class="tl" x="{tx:.1f}" y="{ty:.1f}" width="{tile + .4:.1f}" height="{tile + .4:.1f}" '
                     f'fill="{c}" style="--dx:{dist * math.cos(a):.0f}px;--dy:{dist * math.sin(a):.0f}px;'
                     f'--r:{rnd.randint(-180, 180)}deg;animation-delay:{rnd.uniform(0, .9):.2f}s"/>')
    CSS.append('.tl{opacity:0;transform-box:fill-box;transform-origin:center;'
               'animation:tl 14s cubic-bezier(.2,.7,.2,1) infinite both}'
               '@keyframes tl{0%{opacity:0;transform:translate(var(--dx),var(--dy)) rotate(var(--r))}'
               '18%{opacity:1;transform:none}32%{opacity:1}42%{opacity:0;transform:none}'
               '78%{opacity:0;transform:none}84%{opacity:1;transform:none}'
               '100%{opacity:0;transform:translate(var(--dx),var(--dy)) rotate(var(--r))}}')
    o.append(f'<g clip-path="url(#av)"><rect class="sc ao" x="{cx - R}" y="{cy - 40}" width="{2 * R}" height="80" '
             f'fill="url(#scan)"/></g>')
    CSS.append('.sc{opacity:0;animation:sc 14s ease-in-out infinite}'
               '@keyframes sc{0%,46%{opacity:0;transform:translateY(-170px)}48%{opacity:1}'
               '60%{opacity:1;transform:translateY(170px)}62%,100%{opacity:0;transform:translateY(170px)}}')
    ro = 198
    o.append(f'<circle cx="{cx}" cy="{cy}" r="{ro}" fill="none" stroke="{BORDER}" stroke-dasharray="3 7"/>')
    g = [f'<g><animateTransform attributeName="transform" type="rotate" from="0 {cx} {cy}" to="360 {cx} {cy}" '
         f'dur="60s" repeatCount="indefinite"/>']
    for k, slug in enumerate(ME['orbit']):
        a = -math.pi / 2 + k * 2 * math.pi / len(ME['orbit'])
        x, y = cx + ro * math.cos(a), cy + ro * math.sin(a)
        g.append(f'<g><animateTransform attributeName="transform" type="rotate" from="0 {x:.1f} {y:.1f}" '
                 f'to="-360 {x:.1f} {y:.1f}" dur="60s" repeatCount="indefinite"/>'
                 f'<circle cx="{x:.1f}" cy="{y:.1f}" r="18" fill="{PANEL}" stroke="{BORDER}"/>'
                 + icon(slug, x, y, 19, on_dark('#' + ICONS[slug]['hex'])) + '</g>')
    o.append(''.join(g) + '</g>')
    bw = tw(ME['status'], 'm', 12) + 36
    o.append(f'<g transform="translate({cx + 52} {cy + 104})"><rect width="{bw:.0f}" height="28" rx="14" fill="{PANEL}" '
             f'stroke="{BORDER}"/><circle class="pulse" cx="15" cy="14" r="4.5" fill="{SAGE}"/>'
             + T(26, 18.5, ME['status'], 'm', 12, TEXT) + '</g>')
    CSS.append('.pulse{transform-box:fill-box;transform-origin:center;animation:pulse 1.6s ease-in-out infinite}'
               '@keyframes pulse{50%{opacity:.4;transform:scale(1.5)}}')
    x0 = 500
    o.append(T(x0, 92, [('~/github ', SAGE), ('$ ', MUTED), ('whoami', TEXT)], 'm', 18))
    o.append(T(x0 - 3, 168, ME['name'], 'b8', 70))
    o.append(T(x0, 214, '>', 'm', 22, TAN))
    o.append(typewriter(x0 + 22, 214, ME['roles'], 'm', 22, TEXT, key='role'))
    for i, (ic, s) in enumerate([('pin', ME['location']), ('cap', ME['college']), ('spark', ME['learning'])]):
        y = 262 + i * 33
        o.append(small_icon(ic, x0 + 9, y - 6) + T(x0 + 28, y, s, 'b5', 18, TEXT if i == 0 else MUTED))
    o.append(f'<rect x="{x0}" y="352" width="740" height="1" fill="{BORDER}"/>')
    for i, (v, label) in enumerate([(D['followers'], 'FOLLOWERS'), (D['stars'], 'STARS'),
                                    (D['repos'], 'PUBLIC REPOS'), (D['total'], 'CONTRIBUTIONS / YR')]):
        x = x0 + i * 185
        o.append(f'<g class="fu" style="animation-delay:{.2 + i * .15:.2f}s">' + T(x, 400, fmt(v), 'b8', 34)
                 + T(x, 424, label, 'm', 11, MUTED, ls=1.5) + '</g>')
    CSS.append('.fu{animation:fu .8s cubic-bezier(.2,.8,.2,1) both}'
               '@keyframes fu{from{opacity:0;transform:translateY(12px)}}')
    return ''.join(o)


def about():
    W, maxw = 1280, 620
    o = [f'<defs><clipPath id="mini"><circle cx="64" cy="54" r="24"/></clipPath></defs>'
         f'<image href="{jpeg_b64(D["avatar"], 64)}" x="40" y="30" width="48" height="48" clip-path="url(#mini)"/>'
         f'<circle cx="82" cy="72" r="6" fill="{SAGE}" stroke="{BG}" stroke-width="3"/>',
         T(104, 50, ME['name'], 'b7', 20), T(104, 74, 'online · usually replies in a commit', 'm', 13, MUTED),
         T(W - 40, 62, 'ABOUT ME', 'm', 12, MUTED, 'end', 2),
         f'<rect x="0" y="100" width="{W}" height="1" fill="{BORDER}"/>']
    y, loop, step = 132, 22.0, 2.35
    for i, text in enumerate(t for pair in CHAT for t in pair):
        left = i % 2 == 0
        lines = wrap(text, 'b5', 18, maxw - 40)
        bw = max(tw(l, 'b5', 18) for l in lines) + 40
        bh = len(lines) * 27 + 22
        x = 40 if left else W - 40 - bw
        fill, tc = (PANEL2, TEXT) if left else (TAN, DARK)
        tail_x = x if left else x + bw - 18
        a = .9 + i * step
        o.append(f'<g class="bb q{i}" style="transform-origin:{"left" if left else "right"} bottom">'
                 f'<rect x="{x:.1f}" y="{y}" width="{bw:.1f}" height="{bh}" rx="18" fill="{fill}"/>'
                 f'<rect x="{tail_x:.1f}" y="{y + bh - 18}" width="18" height="18" rx="4" fill="{fill}"/>'
                 + ''.join(T(x + 20, y + 33 + k * 27, l, 'b5', 18, tc) for k, l in enumerate(lines)) + '</g>')
        ix = 40 if left else W - 40 - 72
        o.append(f'<g class="ty ao t{i}"><rect x="{ix}" y="{y}" width="72" height="40" rx="20" fill="{fill}"/>'
                 + ''.join(f'<circle class="dt" cx="{ix + 22 + k * 14}" cy="{y + 20}" r="4.5" fill="{tc}" '
                           f'style="animation-delay:{k * .15:.2f}s"/>' for k in range(3)) + '</g>')
        CSS.append(f'.q{i}{{animation:q{i} {loop}s ease-out infinite both}}'
                   f'@keyframes q{i}{{0%,{p(a, loop)}{{opacity:0;transform:translateY(10px) scale(.96)}}'
                   f'{p(a + .35, loop)},{p(20.8, loop)}{{opacity:1;transform:none}}{p(21.4, loop)},100%{{opacity:0}}}}'
                   f'.t{i}{{animation:t{i} {loop}s linear infinite both}}'
                   f'@keyframes t{i}{{0%,{p(a - 1.1, loop)}{{opacity:0}}{p(a - 1.0, loop)},{p(a - .05, loop)}'
                   f'{{opacity:1}}{p(a, loop)},100%{{opacity:0}}}}')
        y += bh + 16
    CSS.append('.bb{transform-box:fill-box}.ty{opacity:0}'
               '.dt{animation:dt 1s ease-in-out infinite}'
               '@keyframes dt{0%,60%,100%{transform:none}30%{transform:translateY(-5px)}}')
    about.H = y + 18
    return ''.join(o)


def stack():
    W, H, cy = 1280, 470, 300
    o = [f'<defs><radialGradient id="cr" cx=".36" cy=".3" r=".78"><stop offset="0" stop-color="#FFFFFF"/>'
         f'<stop offset=".45" stop-color="#F1EBE1"/><stop offset="1" stop-color="#B7AD9E"/></radialGradient>'
         f'<radialGradient id="rim" r=".5"><stop offset=".72" stop-color="#5B5247" stop-opacity="0"/>'
         f'<stop offset="1" stop-color="#5B5247" stop-opacity=".45"/></radialGradient>'
         f'<radialGradient id="shd" r=".5"><stop offset="0" stop-color="#000" stop-opacity=".55"/>'
         f'<stop offset="1" stop-color="#000" stop-opacity="0"/></radialGradient>']
    for _, _, tools in RINGS:
        for s in tools:
            o.append(f'<g id="b-{s}"><ellipse cy="31" rx="20" ry="5" fill="url(#shd)"/>'
                     f'<circle r="26" fill="url(#cr)"/><circle r="26" fill="url(#rim)"/>'
                     + icon(s, 0, 1, 26, on_light('#' + ICONS[s]['hex']))
                     + '<ellipse cx="-9" cy="-13" rx="9" ry="4.5" fill="#fff" opacity=".8" '
                       'transform="rotate(-32 -9 -13)"/></g>')
    o.append(f'<clipPath id="cb"><rect width="{W}" height="{cy}"/></clipPath>'
             f'<clipPath id="cf"><rect y="{cy}" width="{W}" height="{H - cy}"/></clipPath></defs>')
    o.append(heading('Tech Stack', f'{sum(len(t) for _, _, t in RINGS)} tools I ship with, on three spinning rings'))
    for r, (name, ck, tools) in enumerate(RINGS):
        col, cx, rx, ry, dr = ACC[ck], 225 + r * 415, 165, 60, 1 if r % 2 == 0 else -1
        o.append(T(cx, cy - ry - 66, name, 'm', 12, col, 'middle', 2))
        items, N, dur = [], 36, 28
        for i, s in enumerate(tools):
            ph, tr, sc, op = 2 * math.pi * i / len(tools), [], [], []
            for k in range(N + 1):
                th = ph + dr * 2 * math.pi * k / N
                dep = (math.sin(th) + 1) / 2
                tr.append(f'{cx + rx * math.cos(th):.1f} {cy + ry * math.sin(th):.1f}')
                sc.append(f'{.6 + .5 * dep:.3f}')
                op.append(f'{.42 + .58 * dep:.2f}')
            items.append(f'<g transform="translate({tr[0]}) scale({sc[0]})" opacity="{op[0]}">'
                         f'<animateTransform attributeName="transform" type="translate" values="{";".join(tr)}" '
                         f'dur="{dur}s" repeatCount="indefinite"/>'
                         f'<animateTransform attributeName="transform" type="scale" additive="sum" '
                         f'values="{";".join(sc)}" dur="{dur}s" repeatCount="indefinite"/>'
                         f'<animate attributeName="opacity" values="{";".join(op)}" dur="{dur}s" '
                         f'repeatCount="indefinite"/><use href="#b-{s}"/></g>')
        body = ''.join(items)
        o.append(f'<g clip-path="url(#cb)">{body}</g>'
                 f'<ellipse cx="{cx}" cy="{cy}" rx="{rx}" ry="{ry}" fill="{col}" fill-opacity=".05" '
                 f'stroke="{col}" stroke-opacity=".45" stroke-width="1.5"/>'
                 f'<g clip-path="url(#cf)">{body}</g>')
    return ''.join(o)


def stats():
    y0 = 320
    m = [('COMMITS', D['commits']), ('PRS', D['prs']), ('ISSUES', D['issues']), ('STARS', D['stars']),
         ('REPOS', D['repos']), ('CONTRIB', D['contributed'])]
    mx = max(v for _, v in m) or 1
    o = [heading('GitHub Stats', 'live from the GitHub API')]
    w, sp, dx, dy, xs = 32, 58, 14, 9, 46
    o.append(f'<path d="M{xs - 14} {y0} L{xs + 6 * sp} {y0} L{xs + 6 * sp + dx} {y0 - dy} L{xs - 14 + dx} {y0 - dy}Z" '
             f'fill="#16181B" stroke="{BORDER}"/>')
    for i, (label, v) in enumerate(m):
        x, c = xs + i * sp, [TAN, BUT, SAGE, BLUSH][i % 4]
        h = 22 + 160 * math.log10(v + 1) / math.log10(mx + 1)
        o.append(f'<g class="gb" style="transform-origin:{x}px {y0}px;animation-delay:{i * .12:.2f}s">'
                 f'<path d="M{x + w} {y0}l{dx} {-dy}v{-h:.1f}l{-dx} {dy}z" fill="{mix(c, "#000000", .38)}"/>'
                 f'<path d="M{x} {y0 - h:.1f}h{w}l{dx} {-dy}h{-w}z" fill="{mix(c, "#FFFFFF", .35)}"/>'
                 f'<rect x="{x}" y="{y0 - h:.1f}" width="{w}" height="{h:.1f}" fill="{c}"/></g>'
                 f'<g class="pop" style="animation-delay:{i * .12:.2f}s">'
                 + T(x + w / 2 + dx / 2, y0 - h - dy - 10, fmt(v), 'b7', 16, TEXT, 'middle') + '</g>'
                 + T(x + w / 2, y0 + 24, label, 'm', 10, MUTED, 'middle', 1))
    CSS.append('.gb{animation:gb 9s cubic-bezier(.2,.8,.2,1) infinite both}'
               '@keyframes gb{0%{transform:scaleY(0)}14%,88%{transform:scaleY(1)}100%{transform:scaleY(0)}}'
               '.pop{animation:pop 9s ease-out infinite both}'
               '@keyframes pop{0%,12%{opacity:0;transform:translateY(8px)}18%,88%{opacity:1;transform:none}100%{opacity:0}}')
    score = D['commits'] + 3 * D['prs'] + D['issues'] + 4 * D['stars'] + 2 * D['followers'] + D['repos']
    rank = next(r for t, r in [(2000, 'S'), (1000, 'A+'), (500, 'A'), (250, 'A-'), (100, 'B+'), (0, 'B')] if score >= t)
    cx, cy = 520, 200
    o.append(f'<defs><radialGradient id="gold" cx=".38" cy=".32" r=".8"><stop offset="0" stop-color="#FFF2C2"/>'
             f'<stop offset=".5" stop-color="{BUT}"/><stop offset="1" stop-color="#C98A1E"/></radialGradient></defs>'
             f'<ellipse cx="{cx}" cy="{cy + 82}" rx="46" ry="7" fill="#000" opacity=".45"/>'
             f'<g class="coin"><circle cx="{cx}" cy="{cy}" r="62" fill="#9C6A14"/>'
             f'<circle cx="{cx}" cy="{cy - 3}" r="62" fill="url(#gold)"/>'
             f'<circle cx="{cx}" cy="{cy - 3}" r="50" fill="none" stroke="#B8801C" stroke-width="2.5" stroke-dasharray="2 4"/>'
             + T(cx, cy + 13, rank, 'b8', 44, '#6B4A0E', 'middle') + '</g>'
             + T(cx, cy + 112, 'RANK', 'm', 11, MUTED, 'middle', 2))
    CSS.append(f'.coin{{transform-origin:{cx}px {cy}px;animation:coin 6s ease-in-out infinite}}'
               '@keyframes coin{0%,82%{transform:scaleX(1)}89%{transform:scaleX(0)}96%,100%{transform:scaleX(1)}}')
    return ''.join(o)


def languages():
    langs = sorted(D['langs'].items(), key=lambda kv: -kv[1])
    if len(langs) > 5:
        langs = langs[:5] + [('Other', sum(v for _, v in langs[5:]))]
    langs = langs or [('No code yet', 1)]
    tot = sum(v for _, v in langs)
    cols = [TAN, BUT, SAGE, BLUSH, '#E8DCCB', '#7C766F']
    cx, cy, rx, ry, irx, iry, th = 205, 225, 150, 80, 74, 40, 26
    o = [heading('Most Used Languages', 'by bytes across public repos')]
    sl, a = [], math.pi / 2 - (langs[0][1] / tot) * math.pi
    for i, (n, v) in enumerate(langs):
        b = a + 2 * math.pi * v / tot
        sl.append((i, n, v, a, b))
        a = b
    walls_in, walls_out, tops = [], [], []
    for i, n, v, a1, a2 in sl:
        c = cols[i % 6]
        for k in range(-1, 3):
            lo, hi = max(a1, 2 * k * math.pi + math.pi), min(a2, 2 * k * math.pi + 2 * math.pi)
            if hi > lo:
                walls_in.append((i, f'<path d="M{pt(cx, cy, irx, iry, lo)} {arc(cx, cy, irx, iry, lo, hi)} '
                                    f'L{pt(cx, cy, irx, iry, hi, th)} {arc(cx, cy + th, irx, iry, hi, lo, 0)}Z" '
                                    f'fill="{mix(c, "#000000", .55)}"/>'))
            lo, hi = max(a1, 2 * k * math.pi), min(a2, 2 * k * math.pi + math.pi)
            if hi > lo:
                walls_out.append((i, f'<path d="M{pt(cx, cy, rx, ry, lo)} {arc(cx, cy, rx, ry, lo, hi)} '
                                     f'L{pt(cx, cy, rx, ry, hi, th)} {arc(cx, cy + th, rx, ry, hi, lo, 0)}Z" '
                                     f'fill="url(#wall{i})"/>'))
        b2 = a2 if a2 - a1 < 2 * math.pi - 1e-6 else a2 - 1e-3
        tops.append((i, f'<path d="M{pt(cx, cy, rx, ry, a1)} {arc(cx, cy, rx, ry, a1, b2)} '
                        f'L{pt(cx, cy, irx, iry, b2)} {arc(cx, cy, irx, iry, b2, a1, 0)}Z" fill="{c}" '
                        f'stroke="{BG}" stroke-width="1.5"/>'))
    o.append('<defs>' + ''.join(
        f'<linearGradient id="wall{i}" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="{mix(cols[i % 6], "#000000", .25)}"/>'
        f'<stop offset="1" stop-color="{mix(cols[i % 6], "#000000", .6)}"/></linearGradient>' for i, *_ in sl) + '</defs>')
    o.append(f'<ellipse cx="{cx}" cy="{cy + th + 14}" rx="{rx}" ry="{ry * .5}" fill="#000" opacity=".4"/>')
    for layer in (walls_in, walls_out, tops):
        for i, el in layer:
            el = f'<g class="sl" style="animation-delay:{i * .15:.2f}s">{el}</g>'
            o.append(f'<g class="lift">{el}</g>' if i == 0 and len(sl) > 1 else el)
    CSS.append('.sl{animation:sl 1s cubic-bezier(.3,1.4,.5,1) both}@keyframes sl{from{opacity:0;transform:translateY(-40px)}}'
               '.lift{animation:lift 4s ease-in-out 1.5s infinite}@keyframes lift{0%,100%{transform:none}50%{transform:translateY(-12px)}}')
    for i, n, v, *_ in sl:
        y = 140 + i * 36
        o.append(f'<rect x="405" y="{y - 12}" width="13" height="13" rx="3" fill="{cols[i % 6]}"/>'
                 + T(428, y, n, 'b5', 16) + T(598, y, f'{v / tot * 100:.1f}%', 'm', 13, MUTED, 'end'))
    return ''.join(o)


def streak():
    cur, cr, best, br = streaks(D['days'])
    o = [f'<rect x="426" y="40" width="1" height="170" fill="{BORDER}"/><rect x="853" y="40" width="1" height="170" fill="{BORDER}"/>']
    for x, v, label, rng in [(213, D['total'], 'Total Contributions', f'{day(D["days"][0][0])} – Present'),
                             (1067, best, 'Longest Streak', f'{day(br[0])} – {day(br[1])}' if br else 'No streak yet')]:
        o.append(T(x, 118, fmt(v), 'b8', 46, TEXT, 'middle') + T(x, 156, label, 'b7', 17, TEXT, 'middle')
                 + T(x, 184, rng, 'm', 12, MUTED, 'middle'))
    frac = max(.06, min(1, cur / best)) if best else .06
    o.append(f'<circle cx="640" cy="104" r="52" fill="none" stroke="{BORDER}" stroke-width="8"/>'
             f'<circle class="rg" cx="640" cy="104" r="52" fill="none" stroke="{TAN}" stroke-width="8" '
             f'stroke-linecap="round" pathLength="100" stroke-dasharray="{frac * 100:.1f} 100" transform="rotate(-90 640 104)"/>'
             f'<circle cx="640" cy="52" r="15" fill="{BG}"/>'
             f'<defs><linearGradient id="fl" x1="0" y1="1" x2="0" y2="0"><stop offset="0" stop-color="{TAN}"/>'
             f'<stop offset="1" stop-color="{BUT}"/></linearGradient></defs>'
             f'<g class="flame"><path d="M640 34c5 7 11 11 11 19a11 11 0 0 1-22 0c0-5 3-8 5-11 1 4 3 5 4 5 0-5 0-9 2-13z" fill="url(#fl)"/>'
             f'<path d="M640 50c3 3 5 5 5 8a5 5 0 0 1-10 0c0-3 3-5 5-8z" fill="{BUT}"/></g>'
             + T(640, 120, fmt(cur), 'b8', 40, TEXT, 'middle') + T(640, 194, 'Current Streak', 'b7', 17, TAN, 'middle')
             + T(640, 220, f'{day(cr[0])} – {day(cr[1])}' if cr else 'Start one today', 'm', 12, MUTED, 'middle'))
    CSS.append('.rg{animation:rg 1.6s cubic-bezier(.2,.8,.2,1) both}@keyframes rg{from{stroke-dasharray:0 100}}'
               '.flame{transform-origin:640px 64px;animation:flame 1.1s ease-in-out infinite alternate}'
               '@keyframes flame{to{transform:scale(1.1,.92)}}')
    return ''.join(o)


def tetris():
    W, H, L = 1280, 410, 16.0
    cells = grid(D['days'])
    ncol = cells[-1][0] + 1
    gw = ncol * 20 - 4
    x0, y0, rail = (W - gw) // 2 + 14, 196, 108
    lv = levels([c for *_, c in cells])
    o = [heading('Contribution Tetris', f'{fmt(D["total"])} contributions in the last year')]
    seen = set()
    for col, row, d, _ in cells:
        if row == 0 and d[:7] not in seen and int(d[8:]) <= 7:
            seen.add(d[:7])
            o.append(T(x0 + col * 20, y0 - 12, f'{dt.date.fromisoformat(d):%b}', 'm', 11, MUTED))
    for row, name in [(1, 'Mon'), (3, 'Wed'), (5, 'Fri')]:
        o.append(T(x0 - 10, y0 + row * 20 + 12, name, 'm', 11, MUTED, 'end'))
    o.append(f'<rect x="{x0 - 16}" y="{rail}" width="{gw + 32}" height="4" rx="2" fill="#3A3D42"/>'
             f'<rect x="{x0 - 16}" y="{rail}" width="4" height="{y0 - rail - 26}" fill="#3A3D42"/>'
             f'<rect x="{x0 + gw + 12}" y="{rail}" width="4" height="{y0 - rail - 26}" fill="#3A3D42"/>')
    mask, cl = [], []

    def t_of(c):
        return .3 + c * (7.5 / ncol)
    for col, row, d, c in cells:
        x, y = x0 + col * 20, y0 + row * 20
        mask.append(f'<rect x="{x}" y="{y}" width="16" height="16" rx="4" fill="#fff"/>')
        o.append(f'<rect x="{x}" y="{y}" width="16" height="16" rx="4" fill="none" stroke="#1A1C20"/>')
        cl.append(f'<rect class="cl c{col}" x="{x}" y="{y}" width="16" height="16" rx="4" fill="{HEAT[lv(c)]}" '
                  f'style="--h:{-(y - rail + 10)}px"/>')
    o += cl
    for col in range(ncol):
        t, c0 = t_of(col), 12.0 + col * .012
        CSS.append(f'.c{col}{{animation:c{col} {L}s cubic-bezier(.5,0,.7,1) infinite both}}'
                   f'@keyframes c{col}{{0%,{p(t, L)}{{opacity:0;transform:translateY(var(--h))}}'
                   f'{p(t + .01, L)}{{opacity:1;transform:translateY(var(--h))}}{p(t + .42, L)}{{transform:none}}'
                   f'{p(t + .52, L)}{{transform:translateY(-4px)}}{p(t + .62, L)},{p(c0, L)}{{opacity:1;transform:none}}'
                   f'{p(c0 + .35, L)}{{opacity:1;transform:scale(1.35)}}{p(c0 + .7, L)},100%{{opacity:0;transform:scale(0)}}}}')
    CSS.append('.cl{transform-box:fill-box;transform-origin:center}')
    o.append(f'<defs><mask id="cm" maskUnits="userSpaceOnUse" x="0" y="0" width="{W}" height="{H}">{"".join(mask)}</mask>'
             f'<linearGradient id="swg" x1="0" x2="1"><stop offset="0" stop-color="#fff" stop-opacity="0"/>'
             f'<stop offset=".5" stop-color="#fff" stop-opacity=".5"/><stop offset="1" stop-color="#fff" stop-opacity="0"/>'
             f'</linearGradient></defs><g mask="url(#cm)"><rect class="sw ao" x="{x0 - 160}" y="{y0}" width="140" '
             f'height="140" fill="url(#swg)"/></g>')
    CSS.append(f'.sw{{animation:sw {L}s linear infinite}}@keyframes sw{{0%,{p(8.4, L)}{{opacity:0;transform:none}}'
               f'{p(8.5, L)}{{opacity:1}}{p(11.4, L)}{{opacity:1;transform:translateX({gw + 180}px)}}'
               f'{p(11.5, L)},100%{{opacity:0;transform:translateX({gw + 180}px)}}}}')
    tl = t_of(ncol - 1)
    o.append(f'<g class="crane"><rect x="{x0 - 8}" y="{rail - 12}" width="32" height="14" rx="3" fill="{BUT}"/>'
             f'<circle cx="{x0 - 1}" cy="{rail + 3}" r="3" fill="#3A3D42"/><circle cx="{x0 + 17}" cy="{rail + 3}" r="3" fill="#3A3D42"/>'
             f'<rect x="{x0 + 7}" y="{rail + 2}" width="2" height="30" fill="{MUTED}"/>'
             f'<path d="M{x0 + 1} {rail + 40}l3-8h10l3 8" fill="none" stroke="{MUTED}" stroke-width="2"/>'
             f'<rect class="blk" x="{x0}" y="{rail + 38}" width="16" height="16" rx="4" fill="{TAN}"/></g>')
    CSS.append(f'.crane{{animation:crane {L}s linear infinite}}@keyframes crane{{0%,{p(t_of(0), L)}{{transform:none}}'
               f'{p(tl, L)},{p(12, L)}{{transform:translateX({(ncol - 1) * 20}px)}}{p(15, L)},100%{{transform:none}}}}'
               f'.blk{{animation:blk {L}s steps(1) infinite}}@keyframes blk{{{p(tl, L)}{{opacity:0}}{p(15, L)}{{opacity:1}}}}')
    bcol, brow, bd, bc = max(cells, key=lambda c: c[3])
    if bc:
        bx, by = x0 + bcol * 20 + 8, y0 + brow * 20
        label = f'{bc} on {dt.date.fromisoformat(bd):%b} {int(bd[8:])}'
        lw = tw(label, 'm', 12) + 20
        lx = min(max(bx - lw / 2, 20), W - 20 - lw)
        o.append(f'<g class="tip"><rect x="{lx:.1f}" y="{by - 38}" width="{lw:.1f}" height="26" rx="8" fill="{TEXT}"/>'
                 f'<path d="M{bx - 6} {by - 13}h12l-6 7z" fill="{TEXT}"/>' + T(lx + 10, by - 20.5, label, 'm', 12, DARK) + '</g>')
        CSS.append(f'.tip{{animation:tip {L}s infinite both}}@keyframes tip{{0%,{p(8, L)}{{opacity:0}}'
                   f'{p(8.4, L)},{p(11.6, L)}{{opacity:1}}{p(12, L)},100%{{opacity:0}}}}')
    tc, tr = cells[-1][0], cells[-1][1]
    o.append(f'<rect class="pl" x="{x0 + tc * 20 - 3}" y="{y0 + tr * 20 - 3}" width="22" height="22" rx="6" fill="none" '
             f'stroke="{TAN}" stroke-width="2"/>')
    CSS.append('.pl{transform-box:fill-box;transform-origin:center;animation:pl 1.6s ease-out infinite}'
               '@keyframes pl{from{opacity:1;transform:scale(.8)}to{opacity:0;transform:scale(1.5)}}')
    ly = y0 + 7 * 20 + 30
    o.append(T(x0, ly, f'{sum(1 for *_, c in cells if c)} active days · today pulses', 'm', 12, MUTED))
    lx = x0 + gw - 6 * 20 - 40
    o.append(T(lx - 8, ly, 'Less', 'm', 11, MUTED, 'end')
             + ''.join(f'<rect x="{lx + i * 20}" y="{ly - 12}" width="16" height="16" rx="4" fill="{c}"/>'
                       for i, c in enumerate(HEAT)) + T(lx + 6 * 20 + 4, ly, 'More', 'm', 11, MUTED))
    return ''.join(o)


def activity():
    W = 1280
    last = D['days'][-60:]
    mx = max(c for _, c in last) or 1
    x0, yF, step, maxh, ddx, ddy = 120, 300, 1000 / (len(last) - 1), 150, 34, -24
    pts = [(x0 + i * step, yF - (6 + maxh * c / mx)) for i, (_, c) in enumerate(last)]
    o = [heading('Contribution Activity', f'{sum(c for _, c in last)} contributions in the last 60 days'),
         f'<defs><linearGradient id="rf" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="{TAN}" stop-opacity=".95"/>'
         f'<stop offset="1" stop-color="{TAN}" stop-opacity=".12"/></linearGradient></defs>']
    for k in range(-2, 3):
        fx, fy = ddx * k / 2, ddy * k / 2
        o.append(f'<line x1="{x0 + fx:.1f}" y1="{yF + fy:.1f}" x2="{x0 + 1000 + fx:.1f}" y2="{yF + fy:.1f}" stroke="{BORDER}"/>')
    for i in range(0, len(last), 5):
        x = x0 + i * step
        o.append(f'<line x1="{x - ddx:.1f}" y1="{yF - ddy:.1f}" x2="{x + ddx:.1f}" y2="{yF + ddy:.1f}" stroke="{BORDER}"/>')
    for i in range(0, len(last), 10):
        o.append(T(x0 + i * step, yF + 46, f'{dt.date.fromisoformat(last[i][0]):%b} {int(last[i][0][8:])}', 'm', 11, MUTED, 'middle'))
    rb = ['<g class="rb">']
    for i in range(len(pts) - 1):
        (ax, ay), (bx, by) = pts[i], pts[i + 1]
        c = mix(BUT, TAN, ((yF - ay) + (yF - by)) / 2 / (maxh + 6))
        rb.append(f'<path d="M{ax:.1f} {ay:.1f}L{bx:.1f} {by:.1f}l{ddx} {ddy}L{ax + ddx:.1f} {ay + ddy:.1f}Z" '
                  f'fill="{c}" stroke="{c}" stroke-width=".6"/>')
    rb.append(f'<path d="M{x0} {yF}' + ''.join(f'L{x:.1f} {y:.1f}' for x, y in pts) + f'L{pts[-1][0]:.1f} {yF}Z" fill="url(#rf)"/>'
              f'<path d="M' + 'L'.join(f'{x:.1f} {y:.1f}' for x, y in pts) + f'" fill="none" stroke="{BUT}" stroke-width="2"/>')
    ridge = 'M' + 'L'.join(f'{x + ddx / 2:.1f} {y + ddy / 2:.1f}' for x, y in pts)
    rb.append(f'<circle class="ao" r="6" fill="{TEXT}" stroke="{TAN}" stroke-width="3">'
              f'<animateMotion dur="10s" repeatCount="indefinite" path="{ridge}"/></circle></g>')
    o += rb
    CSS.append(f'.rb{{transform-origin:0 {yF}px;animation:rb 12s cubic-bezier(.2,.8,.2,1) infinite both}}'
               '@keyframes rb{0%{transform:scaleY(0)}15%,90%{transform:scaleY(1)}100%{transform:scaleY(0)}}')
    mi = max(range(len(last)), key=lambda i: last[i][1])
    if last[mi][1]:
        px, py = pts[mi][0] + ddx / 2, pts[mi][1] + ddy / 2
        label = f'peak {last[mi][1]} · {dt.date.fromisoformat(last[mi][0]):%b} {int(last[mi][0][8:])}'
        lw = tw(label, 'm', 12) + 20
        lx = min(max(px - lw / 2, 20), W - 20 - lw)
        o.append(f'<g class="pk"><line x1="{px:.1f}" y1="{py - 10:.1f}" x2="{px:.1f}" y2="{py - 24:.1f}" stroke="{TEXT}"/>'
                 f'<rect x="{lx:.1f}" y="{py - 50:.1f}" width="{lw:.1f}" height="26" rx="8" fill="{TEXT}"/>'
                 + T(lx + 10, py - 32.5, label, 'm', 12, DARK) + '</g>')
        CSS.append('.pk{animation:pk 12s infinite both}@keyframes pk{0%,14%{opacity:0;transform:translateY(8px)}'
                   '20%,88%{opacity:1;transform:none}95%,100%{opacity:0}}')
    return ''.join(o)


METALS = {3: ('GOLD', ['#8A5A12', '#FFD45C', '#FFF2C2', '#C98A1E', '#8A5A12']),
          2: ('SILVER', ['#6E7177', '#D8D6D1', '#FFFFFF', '#9A9DA3', '#6E7177']),
          1: ('BRONZE', ['#5A2F14', '#D9874A', '#F6C9A0', '#9C5A2B', '#5A2F14']),
          0: ('—', ['#2A2C30', '#4A4D52', '#6A6E73', '#3A3D42', '#2A2C30'])}


def trophies():
    years = dt.date.today().year - int(D['created'][:4])
    m = [('Commits', D['commits'], (50, 300, 1000)), ('Stars', D['stars'], (5, 50, 200)),
         ('Pull Requests', D['prs'], (5, 30, 100)), ('Repos', D['repos'], (5, 20, 50)),
         ('Followers', D['followers'], (10, 50, 200)), ('Issues', D['issues'], (3, 20, 80)),
         ('Years', years, (1, 3, 5))]
    rows = []
    for label, v, th in m:
        tier = sum(v >= t for t in th)
        nxt = th[tier] if tier < 3 else None
        rows.append((tier, 1 if nxt is None else v / nxt, label, v, nxt))
    rows.sort(key=lambda r: (-r[0], -r[1]))
    o = [heading('Trophy Cabinet', 'auto-ranked from live stats'), '<defs>']
    for t, (_, stops) in METALS.items():
        o.append(f'<linearGradient id="mt{t}" x1="0" x2="1" spreadMethod="reflect">'
                 + ''.join(f'<stop offset="{i / 4}" stop-color="{c}"/>' for i, c in enumerate(stops))
                 + '<animateTransform attributeName="gradientTransform" type="translate" values="-.5 0;.5 0;-.5 0" '
                   'dur="5s" repeatCount="indefinite"/></linearGradient>')
    o.append(f'<linearGradient id="spot" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#fff" stop-opacity=".16"/>'
             f'<stop offset="1" stop-color="#fff" stop-opacity="0"/></linearGradient>'
             f'<linearGradient id="ped" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#22252A"/>'
             f'<stop offset="1" stop-color="#131417"/></linearGradient></defs>')
    for i, (tier, prog, label, v, nxt) in enumerate(rows):
        cx, name = 112 + i * 176, METALS[tier][0]
        g, dark = f'url(#mt{tier})', mix(METALS[tier][1][0], '#000000', .2)
        o.append(f'<path d="M{cx - 12} 96h24l58 166h-140z" fill="url(#spot)"/>'
                 f'<rect x="{cx - 14}" y="88" width="28" height="8" rx="3" fill="#3A3D42"/>'
                 f'<ellipse cx="{cx}" cy="262" rx="30" ry="5" fill="#000" opacity=".5"/>'
                 f'<g class="fl" style="animation-delay:{-i * .55:.2f}s">'
                 f'<path d="M{cx - 33} 140c-23 0-23 32 7 38M{cx + 33} 140c23 0 23 32-7 38" fill="none" stroke="{g}" stroke-width="6"/>'
                 f'<path d="M{cx - 34} 128h68c0 46-12 70-34 74-22-4-34-28-34-74z" fill="{g}"/>'
                 f'<ellipse cx="{cx}" cy="128" rx="34" ry="7" fill="{dark}"/>'
                 f'<rect x="{cx - 6}" y="200" width="12" height="20" fill="{g}"/>'
                 f'<rect x="{cx - 24}" y="219" width="48" height="10" rx="3" fill="{g}"/>'
                 f'<rect x="{cx - 30}" y="228" width="60" height="10" rx="3" fill="{dark}"/>'
                 + T(cx, 168, name, 'b8', 11 if len(name) > 4 else 14, dark, 'middle', 1) + '</g>'
                 f'<rect x="{cx - 58}" y="262" width="116" height="84" fill="url(#ped)"/>'
                 f'<ellipse cx="{cx}" cy="262" rx="58" ry="11" fill="#2A2D33"/>'
                 + T(cx, 298, label, 'b7', 15, TEXT, 'middle')
                 + T(cx, 317, f'{fmt(v)} / {fmt(nxt)}' if nxt else f'{fmt(v)} · maxed', 'm', 12, MUTED, 'middle')
                 + f'<rect x="{cx - 40}" y="328" width="80" height="5" rx="2.5" fill="#2A2D33"/>'
                 f'<rect class="pb" x="{cx - 40}" y="328" width="{80 * min(1, prog):.1f}" height="5" rx="2.5" '
                 f'fill="{METALS[tier][1][1]}"/>')
    CSS.append('.fl{animation:fl 4s ease-in-out infinite}@keyframes fl{0%,100%{transform:none}50%{transform:translateY(-8px)}}'
               + PB_CSS)
    return ''.join(o)


GLYPHS = {
    'pull-shark': 'M-16 6C-6 4 3-6 6-18c4 10 8 18 12 24zM-20 12q5-5 10 0t10 0 10 0 10 0',
    'quickdraw': 'M4-20L-12 4H0l-4 16L12-4H0z',
    'yolo': 'M-13-13h26v26h-26zM-6-6h.1M6 6h.1M0 0h.1M6-6h.1M-6 6h.1',
    'pair-extraordinaire': 'M-14-8a6 6 0 1 0 12 0a6 6 0 1 0-12 0M2-8a6 6 0 1 0 12 0a6 6 0 1 0-12 0'
                           'M-18 14c0-9 20-9 20 0M-2 14c0-9 20-9 20 0',
    'starstruck': 'M0-18l5 11 12 1-9 8 3 12L0 8l-11 6 3-12-9-8 12-1z',
    'galaxy-brain': 'M-9 0a9 9 0 1 0 18 0a9 9 0 1 0-18 0M-21 5c6 4 36-6 42-12',
    'public-sponsor': 'M0 15C-18 3-16-12-6-12c3 0 5 2 6 4 1-2 3-4 6-4 10 0 12 15-6 27z',
    'arctic-code-vault-contributor': 'M0-18v36M-15.6-9l31.2 18M-15.6 9l31.2-18M-5-14l5 5 5-5M-5 14l5-5 5 5',
}
FILLED = {'quickdraw', 'starstruck', 'public-sponsor'}


def achievements():
    found = D['achievements']
    names = dict(ACHIEVEMENTS)
    order = ([s for s in found] + [s for s, _ in ACHIEVEMENTS if s not in found])[:8]
    o = [heading('GitHub Achievements', f'{len(found)} earned · the rest are on the way')]
    R, cy = 54, 168
    for i, s in enumerate(order):
        cx, earned = 100 + i * 154, s in found
        c = SOLID[i % 4] if earned else '#1C1E22'
        hexp = ' '.join(f'{cx + R * math.cos(math.radians(60 * k - 90)):.1f},{cy + R * math.sin(math.radians(60 * k - 90)):.1f}'
                        for k in range(6))
        gc = DARK if earned else MUTED
        d = GLYPHS.get(s, GLYPHS['starstruck'])
        glyph = (f'<path d="{d}" fill="{gc}"/>' if s in FILLED or s not in GLYPHS else
                 f'<path d="{d}" fill="none" stroke="{gc}" stroke-width="3" stroke-linecap="round" stroke-linejoin="round"/>')
        o.append(f'<g class="hx" style="animation-delay:{i * .12:.2f}s"><g class="fp" style="animation-delay:{1 + i * 1.1:.1f}s">'
                 f'<polygon points="{hexp}" fill="#000" opacity=".35" transform="translate(0 6)"/>'
                 f'<polygon points="{hexp}" fill="{c}" stroke="{mix(c, "#FFFFFF", .35) if earned else BORDER}" stroke-width="3"/>'
                 f'<g transform="translate({cx} {cy}) scale(1.25)" opacity="{1 if earned else .45}">{glyph}</g></g></g>')
        tier = found.get(s, 0)
        if tier > 1:
            o.append(f'<rect x="{cx + 22}" y="{cy + 28}" width="34" height="22" rx="11" fill="{BG}" stroke="{c}" stroke-width="2"/>'
                     + T(cx + 39, cy + 43, f'x{tier}', 'm', 12, c, 'middle'))
        o.append(T(cx, cy + R + 32, names.get(s, s.replace('-', ' ').title()), 'b7', 14, TEXT if earned else MUTED, 'middle')
                 + T(cx, cy + R + 52, 'EARNED' if earned else 'LOCKED', 'm', 10, SAGE if earned else '#6E6963', 'middle', 1.5))
    CSS.append('.hx,.fp{transform-box:fill-box;transform-origin:center}'
               '.hx{animation:hx 1s cubic-bezier(.3,1.5,.5,1) both}@keyframes hx{from{opacity:0;transform:rotate(-180deg) scale(.2)}}'
               '.fp{animation:fp 9s ease-in-out infinite}@keyframes fp{0%,86%{transform:none}91%{transform:scaleX(0)}96%,100%{transform:none}}')
    return ''.join(o)


def impact():
    npm = D['npm']
    cards = [('PRODUCTION USERS', '500K+', 'Health-e · ABHA health locker', 'react', .95),
             ('YEARS SHIPPING', '5+', 'React Native, React & Node.js', 'nodedotjs', .8),
             ('PRODUCTS SHIPPED', '9', 'health · fitness · edu · retail', 'android', .75),
             ('NPM DOWNLOADS', fmt(npm), 'react-native-tab-strip · 12 mo', 'npm', min(1, (npm or 0) / 1000))]
    o = [heading('Impact', 'the numbers behind the work')]
    w, h, y = 290, 170, 112
    for i, (label, val, cap, ic, prog) in enumerate(cards):
        x, c = 40 + i * (w + 13.33), SOLID[i]
        o.append(f'<clipPath id="ic{i}"><rect x="{x:.1f}" y="{y}" width="{w}" height="{h}" rx="16"/></clipPath>'
                 f'<g class="fc" style="animation-delay:{-i * .7:.1f}s"><rect x="{x:.1f}" y="{y}" width="{w}" height="{h}" rx="16" fill="{c}"/>'
                 f'<g clip-path="url(#ic{i})" opacity=".12">{icon(ic, x + w - 55, y + h - 40, 150, DARK)}</g>'
                 + T(x + 22, y + 36, label, 'm', 12, DARK, ls=1.5) + T(x + 20, y + 100, val, 'b8', 52, DARK)
                 + T(x + 22, y + 128, cap, 'b5', 15, mix(DARK, c, .25))
                 + f'<rect x="{x + 22:.1f}" y="{y + h - 24}" width="{w - 44}" height="6" rx="3" fill="{DARK}" opacity=".15"/>'
                 f'<rect class="pb" x="{x + 22:.1f}" y="{y + h - 24}" width="{(w - 44) * prog:.1f}" height="6" rx="3" fill="{DARK}" opacity=".75"/>'
                 + shine(x, y, h, i, f'ic{i}') + '</g>')
    CSS.append('.fc{animation:fc 5s ease-in-out infinite}@keyframes fc{0%,100%{transform:none}50%{transform:translateY(-4px)}}'
               + PB_CSS)
    return ''.join(o)


def project(pr, i):
    def build():
        W, H, c = 630, 200, SOLID[i]
        o = [f'<clipPath id="pc"><rect width="{W}" height="{H}" rx="18"/></clipPath>',
             f'<rect width="{W}" height="{H}" rx="18" fill="{c}"/>',
             f'<g clip-path="url(#pc)" opacity=".1">{icon(pr["tech"][0], W - 70, 60, 170, DARK)}</g>',
             f'<path d="M28 30h16a3 3 0 0 1 3 3v20a3 3 0 0 0-3-3H28zM28 30v20M32 36h10M32 41h10" fill="none" '
             f'stroke="{DARK}" stroke-width="2" stroke-linejoin="round"/>',
             T(60, 50, pr['name'], 'b7', 22, DARK)]
        cx = 60 + tw(pr['name'], 'b7', 22) + 14
        cw = tw(pr['chip'], 'm', 12) + 20
        o.append(f'<rect x="{cx:.1f}" y="33" width="{cw:.1f}" height="24" rx="12" fill="none" stroke="{DARK}" stroke-opacity=".55"/>'
                 + T(cx + 10, 49.5, pr['chip'], 'm', 12, DARK))
        for k, line in enumerate(wrap(pr['desc'], 'b5', 16, 570)[:2]):
            o.append(T(28, 92 + k * 24, line, 'b5', 16, mix(DARK, c, .2)))
        o.append(f'<circle cx="34" cy="162" r="6" fill="{DARK}"/>' + T(48, 167, pr['lang'], 'b5', 14, DARK))
        for k, s in enumerate(reversed(pr['tech'])):
            x = W - 28 - 34 - k * 42
            o.append(f'<rect x="{x}" y="145" width="34" height="34" rx="9" fill="{DARK}" fill-opacity=".12"/>'
                     + icon(s, x + 17, 162, 18, DARK))
        o.append(shine(0, 0, H, i, 'pc'))
        return ''.join(o)
    return build


def button(label, kind, i):
    def build():
        W, H = 200, 64
        o = [f'<defs><filter id="glow" x="-20%" y="-200%" width="140%" height="500%"><feGaussianBlur stdDeviation="2.5"/></filter></defs>',
             f'<rect x=".5" y=".5" width="{W - 1}" height="{H - 1}" rx="14" fill="{BG}" stroke="{BORDER}"/>']
        if kind == 'globe':
            o.append(f'<g fill="none" stroke="{TAN}" stroke-width="1.8"><circle cx="36" cy="30" r="10"/>'
                     f'<ellipse cx="36" cy="30" rx="4.5" ry="10"/><path d="M26 30h20"/></g>')
        elif kind == 'linkedin':  # not in simple-icons any more: drawn badge
            o.append(f'<rect x="25" y="19" width="22" height="22" rx="5" fill="#0A66C2"/>' + T(36, 35, 'in', 'b8', 14, '#FFFFFF', 'middle'))
        else:
            o.append(icon(kind, 36, 30, 22, on_dark('#' + ICONS[kind]['hex'])))
        size = 16
        while tw(label, 'b7', size) > 124:
            size -= 1
        o.append(T(58, 36, label, 'b7', size))
        for sw, extra in [(4, ' filter="url(#glow)"'), (2, ' stroke-linecap="round"')]:
            o.append(f'<line class="ul" x1="24" y1="52" x2="176" y2="52" stroke="{TAN}" stroke-width="{sw}"{extra} '
                     f'style="animation-delay:{i * .3:.1f}s"/>')
        CSS.append('.ul{transform-origin:100px 52px;animation:ul 3s ease-in-out infinite}'
                   '@keyframes ul{0%,100%{opacity:.35;transform:scaleX(.4)}50%{opacity:1;transform:scaleX(1)}}')
        return ''.join(o)
    return build


def footer():
    msg = "Thanks for stopping by — let's build something that scales."
    x = (1280 - tw('$ ' + msg, 'm', 22)) / 2
    return (T(x, 64, '$', 'm', 22, SAGE)
            + typewriter(x + tw('$ ', 'm', 22), 64, [msg], 'm', 22, TEXT, per=9, type_t=3.4, erase_t=.6,
                         hold_end=.4, key='ft'))


# ---------------------------------------------------------------- main
def main():
    global D
    D = load()
    OUT.mkdir(exist_ok=True)
    write_card('header', 1280, 460, f'{ME["name"]}: {ME["roles"][0]}', header)
    about()  # measure the chat height first
    write_card('about', 1280, about.H, 'About me, as a chat', about, data=False)
    write_card('stack', 1280, 470, 'Tech stack on three spinning rings', stack, data=False)
    write_card('stats', 630, 400, 'GitHub stats', stats)
    write_card('languages', 630, 400, 'Most used languages', languages)
    write_card('streak', 1280, 250, 'Contribution streak', streak)
    write_card('tetris', 1280, 410, 'Contribution calendar as Tetris', tetris)
    write_card('activity', 1280, 380, 'Contribution activity, last 60 days', activity)
    write_card('trophies', 1280, 380, 'Trophy cabinet', trophies)
    write_card('achievements', 1280, 330, 'GitHub achievements', achievements)
    write_card('impact', 1280, 316, 'Impact numbers', impact)
    for i, pr in enumerate(PROJECTS):
        write_card(f'project-{i + 1}', 630, 200, f'{pr["name"]}: {pr["desc"]}', project(pr, i), frame=False, data=False)
    for i, (key, label, _, kind) in enumerate(LINKS):
        write_card(f'link-{key}', 200, 64, label, button(label, kind, i), frame=False, data=False)
    write_card('footer', 1280, 110, "Thanks for stopping by — let's build something that scales.", footer, data=False)


if __name__ == '__main__':
    main()
