"""Write NBA season-total leaders to sports_leaders.tex.

Place alongside base.py. Run from the project root:
    uv run python widgets/scrapers/sports_leaders.py
    uv run python widgets/scrapers/sports_leaders.py --refresh

If Basketball Reference rejects automated requests, a browser-saved page works:
    uv run python widgets/scrapers/sports_leaders.py --html-file leaders.html
"""
import argparse
import json
import pathlib
import re
from datetime import date

import requests
from bs4 import BeautifulSoup, Comment
from pylatexenc.latexencode import unicode_to_latex
from base import CACHE_DIR

BASE_URL = 'https://www.basketball-reference.com/leagues/NBA_2027_leaders.html'
CACHE_PATH = pathlib.Path(CACHE_DIR) / 'sports-leaders-2027.json'
# Exact IDs distinguish cumulative totals from *_per_g (per-game) sections.
CATEGORIES = [('pts', 'Points'), ('trb', 'Rebounds'), ('ast', 'Assists'),
              ('blk', 'Blocks'), ('stl', 'Steals')]


def get_leaders(soup):
    soup = BeautifulSoup(str(soup), 'html.parser')
    for comment in list(soup.find_all(string=lambda s: isinstance(s, Comment))):
        if 'leaders_' in comment:
            comment.replace_with(BeautifulSoup(str(comment), 'html.parser'))
    leaders = []
    for stat, label in CATEGORIES:
        section = soup.find(id='leaders_' + stat)
        if section is None:
            raise RuntimeError(f'Missing total {label.lower()} leaderboard. '
                               'The page may be blocked or its markup changed.')
        # Keep site order, taking its first listed player if leaders are tied.
        who = section.select_one('.first_place .who') or section.select_one('.who')
        player = who.select_one('a[href*="/players/"]') if who else None
        if player is None:
            raise RuntimeError(f'No player found in the {label} leaderboard.')
        name = player.get_text(' ', strip=True)
        team_tag = who.select_one('.desc') or who.select_one('a[href*="/teams/"]')
        team = team_tag.get_text(' ', strip=True) if team_tag else ''
        if not team:
            text = who.get_text(' ', strip=True)
            remainder = text.replace(name, '', 1)
            match = re.search(r'\b(?:[A-Z]{2,3}|[2-9]TM)\b', remainder)
            team = match.group(0) if match else ''
        if not name or not team:
            raise RuntimeError(f'Could not identify the {label} leader and team.')
        entry = who.find_parent(['div', 'tr'])
        value_tag = entry.select_one('.value') if entry else None
        total = value_tag.get_text(' ', strip=True) if value_tag else ''
        if not total:
            raise RuntimeError(f'Could not identify the {label} leader\'s total.')
        leaders.append({'stat': stat, 'label': label, 'name': name,
                        'team': team, 'total': total})
    return leaders


def _valid_leaders(leaders):
    return (isinstance(leaders, list) and len(leaders) == len(CATEGORIES)
            and all(isinstance(item, dict) and item.get('stat') == stat
                    and item.get('label') == label
                    and all(isinstance(item.get(key), str) and item[key].strip()
                            for key in ('name', 'team', 'total'))
                    for item, (stat, label) in zip(leaders, CATEGORIES)))


def get(cached=True, html_file=None, cache_path=CACHE_PATH):
    cache_path = pathlib.Path(cache_path)
    today = date.today().isoformat()
    if cached and html_file is None and cache_path.exists():
        try:
            data = json.loads(cache_path.read_text(encoding='utf-8'))
            if (isinstance(data, dict) and data.get('date') == today
                    and data.get('url') == BASE_URL and _valid_leaders(data.get('leaders'))):
                return data['leaders']
        except (OSError, ValueError):
            pass
    if html_file is not None:
        content = pathlib.Path(html_file).read_text(encoding='utf-8')
    else:
        response = requests.get(BASE_URL, timeout=30)
        if response.status_code == 403:
            raise RuntimeError('Basketball Reference returned HTTP 403 Forbidden. '
                               'You can save the leaders page as HTML in your browser '
                               'and use --html-file leaders.html to parse that file.')
        response.raise_for_status()
        content = response.content
    leaders = get_leaders(BeautifulSoup(content, 'html.parser'))
    if html_file is None:
        cache_path.parent.mkdir(parents=True, exist_ok=True)
        cache_path.write_text(json.dumps({'date': today, 'url': BASE_URL,
                                         'leaders': leaders}, ensure_ascii=False),
                              encoding='utf-8')
    return leaders


def render(leaders, outfile):
    if not _valid_leaders(leaders):
        raise ValueError('Expected leaders for all five statistical categories.')
    lines = [r'\textbf{Current NBA Leaders:}\vspace{-\topsep}',
             r'\begin{enumerate}']
    for item in leaders:
        lines.append(r'\item \emph{' + unicode_to_latex(item['label']) + ':} '
                     + unicode_to_latex(item['name']) + ' ('
                     + unicode_to_latex(item['team']) + ') - '
                     + unicode_to_latex(item['total']))
    lines.append(r'\end{enumerate}')
    out = '\n'.join(lines) + '\n'
    path = pathlib.Path(outfile)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(out, encoding='utf-8')
    return out


def main(cached=True, outdir=CACHE_DIR, html_file=None):
    leaders = get(cached=cached, html_file=html_file)
    outfile = pathlib.Path(outdir) / 'sports-leaders.tex'
    render(leaders, outfile)
    print(f'Saved sports leaders to: {outfile.resolve()}')
    return str(outfile.resolve())


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--refresh', action='store_true', help='Fetch fresh leaders.')
    parser.add_argument('--html-file', help='Parse a browser-saved leaders page.')
    parser.add_argument('--outdir', default=str(CACHE_DIR), help='Output directory.')
    args = parser.parse_args()
    main(cached=not args.refresh, outdir=args.outdir, html_file=args.html_file)
