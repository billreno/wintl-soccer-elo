#!/usr/bin/env python3
"""Home-field advantage study: which HFA value best predicts non-neutral results?

Re-runs the full rating history for HFA = 0..200 and scores the pre-match expected results of non-neutral matches
with the Brier score (mean squared error) and log loss. Uses the merged list BEFORE the score corrections
(15,175 matches), as in the original study of 2026-12-16.
Writes reports/hfa_study_rebuilt.csv (compare with reports/hfa_study.csv).
"""
import csv, math, os, sys, collections

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
from elo import starting_ratings, goal_multiplier, NEW_TEAM_START

def run(G, hfa, mode='all'):
    S = starting_ratings(); R = {}; out = []
    for g in G:
        a, b = g['team1'], g['team2']
        for t in (a, b):
            R.setdefault(t, S.get(t, NEW_TEAM_START))
        r1, r2 = R[a], R[b]
        hs = int(g['home_side'])
        if mode == 'all':
            ha = hfa * hs
        else:  # workbook style: +100 only where Bill's workbook applied home advantage
            ha = hfa / 100 * float(g['wb_ha'])
        e = 1 / (1 + 10 ** ((r2 - r1 - ha) / 400))
        d = int(g['score1']) - int(g['score2']); res = 0.5 if d == 0 else (1 if d > 0 else 0)
        ch = float(g['k_engine']) * goal_multiplier(d) * (res - e)
        out.append((e, res)); R[a] = r1 + ch; R[b] = r2 - ch
    return out

def main():
    G = list(csv.DictReader(open(os.path.join(HERE, 'data', 'games_merged_before_corrections.csv'), encoding='utf-8')))
    bill = {int(b['bill_index']): b for b in csv.DictReader(open(os.path.join(HERE, 'data', 'bill_games.csv'), encoding='utf-8'))}
    for g in G:
        if g['kind'] == 'bill':
            g['wb_ha'] = bill[int(g['bill_index'])]['workbook_home_advantage']
        else:
            g['wb_ha'] = 0 if int(g['home_side']) == 0 else 100 * int(g['home_side'])
    cnt = collections.Counter(); prior = []
    for g in G:
        prior.append((cnt[g['team1']], cnt[g['team2']])); cnt[g['team1']] += 1; cnt[g['team2']] += 1
    nonn = [i for i, g in enumerate(G) if int(g['home_side']) != 0]
    slices = {
        'all_nonneutral_1960+': lambda i: G[i]['date'] >= '1960',
        'main_1970+_both>=5': lambda i: G[i]['date'] >= '1970' and min(prior[i]) >= 5,
        '1977+': lambda i: G[i]['date'] >= '1977',
        '1990+': lambda i: G[i]['date'] >= '1990',
        '2005+': lambda i: G[i]['date'] >= '2005',
        '2015+': lambda i: G[i]['date'] >= '2015',
    }
    def score(out, idx):
        b = ll = 0
        for i in idx:
            e, res = out[i]; b += (e - res) ** 2
            p = min(max(e, 1e-12), 1 - 1e-12); ll += -(res * math.log(p) + (1 - res) * math.log(1 - p))
        return b / len(idx), ll / len(idx)
    emp = {}
    for s, f in slices.items():
        idx = [i for i in nonn if f(i)]; w = d = l = 0
        for i in idx:
            g = G[i]; h, aw = (int(g['score1']), int(g['score2'])) if int(g['home_side']) == 1 else (int(g['score2']), int(g['score1']))
            if h > aw: w += 1
            elif h < aw: l += 1
            else: d += 1
        n = len(idx); emp[s] = (n, w / n, d / n, l / n)
    coarse = list(range(0, 201, 10))
    res = {}
    for h in coarse:
        out = run(G, h); res[h] = {s: score(out, [i for i in nonn if f(i)]) for s, f in slices.items()}
    best = {s: min(coarse, key=lambda h: res[h][s][0]) for s in slices}
    lo = min(best.values()) - 10; hi = max(best.values()) + 10
    fine = list(range(max(0, lo), hi + 1))
    for h in fine:
        out = run(G, h); res[h] = {s: score(out, [i for i in nonn if f(i)]) for s, f in slices.items()}
    bestf = {s: min(fine, key=lambda h: res[h][s][0]) for s in slices}
    bestll = {s: min(fine, key=lambda h: res[h][s][1]) for s in slices}
    print('best HFA by Brier:', bestf); print('best HFA by log loss:', bestll)
    outp = os.path.join(ROOT, 'reports', 'hfa_study_rebuilt.csv')
    with open(outp, 'w', newline='') as fh:
        w = csv.writer(fh, lineterminator='\n')
        w.writerow(['hfa'] + [f'{s}_{m}' for s in slices for m in ('brier', 'logloss')] + [f'{s}_n' for s in slices])
        for h in sorted(res):
            w.writerow([h] + [round(res[h][s][m], 6) for s in slices for m in (0, 1)] + [emp[s][0] for s in slices])
        w.writerow([])
        w.writerow(['empirical_home_results', 'slice', 'n', 'home_win', 'draw', 'home_loss'])
        for s in slices:
            w.writerow(['', s, emp[s][0]] + [round(x, 4) for x in emp[s][1:]])
        w.writerow(['best_brier'] + [bestf[s] for s in slices])
        w.writerow(['best_logloss'] + [bestll[s] for s in slices])
    print('wrote', outp)

if __name__ == '__main__':
    main()
