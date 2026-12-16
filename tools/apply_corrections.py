#!/usr/bin/env python3
"""Apply the verified score corrections to the merged game list.

Inputs:
  tools/build/games_merged.csv (or tools/data/games_merged_before_corrections.csv)  15,175 rows
  reports/score_verification.csv   74 Bill-vs-martj42 score disagreements, each checked against outside sources
Output:
  tools/build/games_corrected.csv  15,165 rows, with the original row index (orig_idx) kept

Rules (as applied on 2026-12-16, commit 5893a44):
  martj42_correct   use the verified score; also use the verified date when it differs
  both_wrong        1979-07-22 England v Switzerland: delete (wrong opponent; the real match England 2-0 Switzerland
                    1979-07-23 is already on the site). Otherwise use verified date and score.
  bill_correct      keep Bill's score
  different_match   Bill's row is a different match. Verification rows 20-26 and 48-49 also had a martj42-added copy
                    of Bill's match under a wrong date: that copy is deleted, and for rows 20-26 Bill's row is
                    re-dated to the correct date.
  Then rows are re-sorted by date (stable), and the repeat?/conflict? flags (flag bits 1 and 2) are recomputed
  within Bill's data.
"""
import csv, os, sys, collections, datetime

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
DATA = os.path.join(HERE, 'data')
BUILD = os.path.join(HERE, 'build')

DUPMAP = {20: ('2004-06-12', True), 21: ('2004-07-25', True), 22: ('2004-07-25', True), 23: ('2004-07-25', True),
          24: ('2004-07-11', True), 25: ('2004-07-11', True), 26: ('2004-07-10', True),
          48: ('2018-05-07', False), 49: ('2018-04-09', False)}

def main():
    src = os.path.join(BUILD, 'games_merged.csv')
    if not os.path.exists(src):
        src = os.path.join(DATA, 'games_merged_before_corrections.csv')
    G = list(csv.DictReader(open(src, encoding='utf-8')))
    for i, g in enumerate(G):
        g['orig_idx'] = i
        g['flags'] = int(g['flags'])
    VER = list(csv.DictReader(open(os.path.join(DATA, 'score_verification.csv'), encoding='utf-8')))

    def find(date, t1, t2):
        return [g for g in G if g['date'] == date and {g['team1'], g['team2']} == {t1, t2}]

    def score_for(g, t1):
        return f"{g['score1']}-{g['score2']}" if g['team1'] == t1 else f"{g['score2']}-{g['team1'] and g['score1']}"

    delete = set()
    log = []
    for k, v in enumerate(VER):
        m = [g for g in find(v['bill_date'], v['team1'], v['team2']) if g['kind'] == 'bill' and score_for(g, v['team1']) == v['bill_score']]
        assert len(m) == 1, (k, v, len(m))
        g = m[0]; assert g['team1'] == v['team1']
        ver = v['verdict']
        if ver == 'martj42_correct':
            g['score1'] = v['verified_score1']; g['score2'] = v['verified_score2']
            if v['verified_date'] != v['bill_date']:
                g['date'] = v['verified_date']
        elif ver == 'both_wrong':
            if v['bill_date'] == '1979-07-22':
                delete.add(g['orig_idx'])
            else:
                assert not find('1994-10-19', 'Papua New Guinea', 'Australia')
                g['date'] = v['verified_date']; g['score1'] = v['verified_score1']; g['score2'] = v['verified_score2']
        elif ver == 'different_match' and k in DUPMAP:
            dd, redate = DUPMAP[k]
            cands = [x for x in find(dd, v['team1'], v['team2']) if x['kind'] == 'mj' and x['added_before_stop'] == '1']
            cands = [x for x in cands if score_for(x, v['team1']) == v['bill_score']]
            assert len(cands) == 1, (k, len(cands))
            delete.add(cands[0]['orig_idx'])
            if redate:
                g['date'] = dd
        log.append(k)
    keep = [g for g in G if g['orig_idx'] not in delete]
    keep.sort(key=lambda g: (g['date'], g['orig_idx']))
    for g in keep:
        g['flags'] &= ~3
    c = collections.defaultdict(list)
    for g in keep:
        if g['kind'] == 'bill':
            c[(g['date'], frozenset((g['team1'], g['team2'])))].append(g)
    for key, gs in c.items():
        if len(gs) > 1:
            sc = {tuple(sorted([(x['team1'], x['score1']), (x['team2'], x['score2'])])) for x in gs}
            for x in gs:
                x['flags'] |= (2 if len(sc) > 1 else 1)
    os.makedirs(BUILD, exist_ok=True)
    cols = list(G[0].keys())
    with open(os.path.join(BUILD, 'games_corrected.csv'), 'w', newline='', encoding='utf-8') as f:
        w = csv.DictWriter(f, fieldnames=cols, lineterminator='\n')
        w.writeheader()
        for g in keep:
            w.writerow(g)
    print('verification rows', len(VER), '; deleted', len(delete), '; kept', len(keep))

if __name__ == '__main__':
    main()
