#!/usr/bin/env python3
"""Build the published files from the corrected game list.

Input:  tools/build/games_corrected.csv, tools/data/confederations.csv, tools/template.html
Output: index.html, data/wintl_compact.json, data/wintl_elo.json, matches.txt, matches.csv in the repo root
        (or in --out DIR).

tools/template.html is the live page with the embedded JSON replaced by the placeholder __WINTL_DATA__.
Page/layout changes are made in tools/template.html (or copied back into it from index.html before rebuilding).
"""
import csv, io, json, os, sys, collections, argparse

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
DATA = os.path.join(HERE, 'data')
BUILD = os.path.join(HERE, 'build')
sys.path.insert(0, HERE)
from elo import run, HFA
import wc2027

FEDS = ['AFC', 'CAF', 'CONCACAF', 'CONMEBOL', 'OFC', 'UEFA']

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--out', default=ROOT)
    a = ap.parse_args()
    G = list(csv.DictReader(open(os.path.join(BUILD, 'games_corrected.csv'), encoding='utf-8')))
    merged = list(csv.DictReader(open(os.path.join(DATA, 'games_merged_before_corrections.csv'), encoding='utf-8')))
    fed = {r['team']: r['confederation'] for r in csv.DictReader(open(os.path.join(DATA, 'confederations.csv'), encoding='utf-8'))}
    elo, R = run(G)
    teams = sorted(set(g['team1'] for g in merged) | set(g['team2'] for g in merged))
    ti = {t: i for i, t in enumerate(teams)}
    comps, ci, srcs, si, locs, li = [], {}, [], {}, [], {}
    def idx(lst, mp, v):
        if v not in mp:
            mp[v] = len(lst); lst.append(v)
        return mp[v]
    # index tables follow first appearance in the merged (pre-correction) list
    for g in merged:
        idx(locs, li, g['location']); idx(comps, ci, g['competition']); idx(srcs, si, g['source'])
    rows, games = [], []
    for g, e in zip(G, elo):
        fl = int(g['flags'])
        rows.append([g['date'], ti[g['team1']], ti[g['team2']], int(g['score1']), int(g['score2']), li[g['location']],
                     ci[g['competition']], int(g['k']), si[g['source']], fl] + e)
        o = merged[int(g['orig_idx'])]
        ofl = int(o['flags'])
        ent = dict(d=g['date'], a=g['team1'], b=g['team2'], sa=int(g['score1']), sb=int(g['score2']), loc=g['location'],
                   comp=g['competition'], k=int(g['k']), k_wb=int(g['k_engine']), src=g['source'], raw=g['raw_names'],
                   neutral=bool(fl & 4), added_pre_stop=g['added_before_stop'] == '1',
                   possible_date_shift=bool(fl & 8))
        if ofl & 2:
            ent['dup'] = 'conflict'
        elif ofl & 1:
            ent['dup'] = 'repeat'
        ent['elo'] = e
        games.append(ent)
    counts = collections.Counter(g['source'] for g in G)
    order = ['martj42', 'Published sheet (gamelog)', 'elo.womens.xlsx · ELO.05-13', 'elo.womens.xlsx · ELO.14-22']
    meta = dict(first=rows[0][0], last=rows[-1][0], stop='2022-10-11', counts={k: counts[k] for k in order if k in counts},
                added_pre_stop=sum(1 for g in G if g['added_before_stop'] == '1' and g['date'] <= '2022-10-11'),
                new_team_start=100, hfa=HFA)
    margins = wc2027.margin_tables((e[0] - e[2] + HFA * int(g['home_side']), int(g['score1']) - int(g['score2'])) for g, e in zip(G, elo))
    wc = wc2027.simulate(R, margins)
    C = dict(teams=teams, fed=[FEDS.index(fed[t]) for t in teams], feds=FEDS, comps=comps, srcs=srcs, locs=locs, meta=meta, rows=rows)
    C['wc2027'] = wc  # 2027 Women's World Cup odds: read by the page
    E = dict(meta=dict(meta), games=games)
    # 2027 Women's World Cup odds (deterministic Monte Carlo simulation from the current ratings)
    E['wc2027'] = wc
    os.makedirs(os.path.join(a.out, 'data'), exist_ok=True)
    cj = json.dumps(C, separators=(',', ':'), ensure_ascii=False)
    open(os.path.join(a.out, 'data', 'wintl_compact.json'), 'w', encoding='utf-8').write(cj)
    open(os.path.join(a.out, 'data', 'wintl_elo.json'), 'w', encoding='utf-8').write(json.dumps(E, separators=(',', ':'), ensure_ascii=False))
    assert '</script' not in cj
    tpl = open(os.path.join(HERE, 'template.html'), encoding='utf-8').read()
    assert tpl.count('__WINTL_DATA__') == 1
    open(os.path.join(a.out, 'index.html'), 'w', encoding='utf-8').write(tpl.replace('__WINTL_DATA__', cj))
    # plain-text and CSV match lists: home team first (team2 is home when the location is team2)
    def mrow(r):
        neu = bool(r[9] & 4); t1, t2, loc = teams[r[1]], teams[r[2]], locs[r[5]]
        if loc == 'FInland':
            loc = 'Finland'
        if not neu and loc.lower() == t2.lower() and loc.lower() != t1.lower():
            h, hg, ag, aw = t2, r[4], r[3], t1
        else:
            h, hg, ag, aw = t1, r[3], r[4], t2
        return [r[0], h, str(hg), str(ag), aw, comps[r[6]], loc, 'yes' if neu else 'no']
    hdr = ['date', 'home_team', 'home_goals', 'away_goals', 'away_team', 'competition', 'location', 'neutral']
    for fn, dl in (('matches.txt', '\t'), ('matches.csv', ',')):
        buf = io.StringIO(); w = csv.writer(buf, delimiter=dl, lineterminator='\n'); w.writerow(hdr)
        for r in rows:
            w.writerow(mrow(r))
        open(os.path.join(a.out, fn), 'w', newline='', encoding='utf-8').write(buf.getvalue())
    top = sorted(R.items(), key=lambda x: -x[1])[:5]
    print('built', len(rows), 'matches;', 'top 5:', [(t, round(v)) for t, v in top])

if __name__ == '__main__':
    main()
