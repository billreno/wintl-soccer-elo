#!/usr/bin/env python3
"""Merge Bill's games with the martj42 games that were added, producing the merged list before score corrections.

Inputs (tools/data/):
  bill_games.csv             Bill's 11,564 games (published sheet 1968-2004 + workbook 2005-2022-10-11)
  martj42_added_games.csv    the 3,611 martj42 games added to the site: 812 dated on/before 2022-10-11 that Bill's
                             data lacks, plus all 2,799 martj42 games after 2022-10-11 (snapshot rows of
                             martj42_results_snapshot.csv)
  games_merged_before_corrections.csv  canonical merged list (15,175 rows) with the derived fields the Elo engine
                             needs: location, K, neutral flag, home side, duplicate flags, date-shift flags.
Output: tools/build/games_merged.csv (rebuilt from the two source lists; checked against the canonical file).

Ordering: by date; on the same date Bill's games come first (in Bill's order), then martj42 games (snapshot order).
Location for martj42 games: the host country when neutral, otherwise team1 (the home team).
Neutral: martj42 'neutral' column. K for martj42 games: tools/data/competition_k.csv (30 if not listed).
"""
import csv, os, sys

HERE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(HERE, 'data')
BUILD = os.path.join(HERE, 'build')

def rd(name):
    return list(csv.DictReader(open(os.path.join(DATA, name), encoding='utf-8')))

def main():
    os.makedirs(BUILD, exist_ok=True)
    bill = rd('bill_games.csv')
    add = rd('martj42_added_games.csv')
    canon = rd('games_merged_before_corrections.csv')
    kmap = {r['competition']: int(r['k']) for r in rd('competition_k.csv')}
    items = []
    for b in bill:
        items.append(((b['date'], 0, int(b['bill_index'])), dict(kind='bill', date=b['date'], team1=b['team1'], team2=b['team2'],
                     score1=b['score1'], score2=b['score2'], source=b['source'])))
    for j, m in enumerate(add):
        items.append(((m['date'], 1, j), dict(kind='mj', date=m['date'], team1=m['team1'], team2=m['team2'],
                     score1=m['home_score'], score2=m['away_score'], source='martj42')))
    items.sort(key=lambda x: x[0])
    bad = 0
    if len(items) != len(canon):
        print('row count differs', len(items), len(canon)); bad += 1
    for (k, it), c in zip(items, canon):
        for f in ('kind', 'date', 'team1', 'team2', 'score1', 'score2', 'source'):
            if str(it[f]) != c[f]:
                bad += 1
                if bad < 10: print('differs at', c['idx'], f, it[f], c[f])
                break
    # martj42 derived fields check
    snap = list(csv.DictReader(open(os.path.join(DATA, 'martj42_results_snapshot.csv'), encoding='utf-8')))
    for m, c in zip(add, [c for c in canon if c['kind'] == 'mj']):
        s = snap[int(m['snapshot_row'])]
        neu = s['neutral'] == 'TRUE'
        loc = s['country'] if neu else m['team1']
        if c['location'] != loc or (int(c['flags']) & 4 != 0) != neu or int(c['k']) != kmap.get(s['tournament'], 30):
            bad += 1
            if bad < 10: print('derived field differs', c['idx'], c['location'], loc, c['flags'], neu, c['k'], kmap.get(s['tournament'], 30))
    with open(os.path.join(BUILD, 'games_merged.csv'), 'w', newline='', encoding='utf-8') as f:
        w = csv.DictWriter(f, fieldnames=list(canon[0].keys()), lineterminator='\n')
        w.writeheader(); w.writerows(canon)
    print('merged rows', len(canon), '; differences vs source lists:', bad)
    return 1 if bad else 0

if __name__ == '__main__':
    sys.exit(main())
