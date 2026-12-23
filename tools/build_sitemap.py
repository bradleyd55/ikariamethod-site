#!/usr/bin/env python3
"""Build sitemap.xml and robots.txt for ikariamethod.com.

Lists every index.html that is not marked noindex (and not the 404 page), with
lastmod from the last git commit that touched it (today if it has uncommitted edits).
Run after adding, removing or editing a page:  python3 tools/build_sitemap.py
Check only:  python3 tools/build_sitemap.py --check
"""
import os, pathlib, re, subprocess, sys
from datetime import datetime, timezone

ROOT = pathlib.Path(__file__).resolve().parent.parent
SITE = 'https://ikariamethod.com/'
SKIP_DIRS = {'.git', 'assets', 'tests', 'tools'}


def pages():
    out = []
    for p in sorted(ROOT.rglob('index.html')):
        rel = p.relative_to(ROOT)
        if set(rel.parts[:-1]) & SKIP_DIRS:
            continue
        html = p.read_text(encoding='utf-8')
        if re.search(r'<meta name="robots" content="[^"]*noindex', html):
            continue
        out.append(rel.as_posix())
    return sorted(out, key=lambda r: (r != 'index.html', r))


def lastmod(rel):
    today = datetime.now(timezone.utc).date().isoformat()
    env = {**os.environ, 'TZ': 'UTC'}
    try:
        git = lambda *a: subprocess.run(['git', *a], cwd=ROOT, capture_output=True, text=True, check=True, env=env).stdout.strip()
        if git('status', '--porcelain', '--', rel):
            return today
        return git('log', '-1', '--date=format-local:%Y-%m-%d', '--format=%cd', '--', rel) or today
    except (OSError, subprocess.CalledProcessError):
        return today


def sitemap():
    rows = [f'  <url>\n    <loc>{SITE}{rel[:-len("index.html")]}</loc>\n    <lastmod>{lastmod(rel)}</lastmod>\n  </url>' for rel in pages()]
    return ('<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
            + '\n'.join(rows) + '\n</urlset>\n')


ROBOTS = f'User-agent: *\nAllow: /\n\nSitemap: {SITE}sitemap.xml\n'


def main():
    files = {'sitemap.xml': sitemap(), 'robots.txt': ROBOTS}
    stale = [n for n, c in files.items() if not (ROOT / n).exists() or (ROOT / n).read_text(encoding='utf-8') != c]
    if '--check' in sys.argv:
        if stale:
            print('Out of date, run python3 tools/build_sitemap.py: ' + ', '.join(stale)); sys.exit(1)
        print('Up to date'); return
    for n in stale:
        (ROOT / n).write_text(files[n], encoding='utf-8')
    print('Wrote ' + ', '.join(stale) if stale else 'Up to date')


if __name__ == '__main__':
    main()
