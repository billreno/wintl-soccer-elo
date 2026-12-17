#!/usr/bin/env python3
"""2027 FIFA Women's World Cup (Brazil) odds from the current Elo ratings, by Monte Carlo simulation.

Deterministic: fixed seed (2027) and a fixed number of simulations (100,000), so rebuild.py --check is byte-identical.

Model
- Start: each team's current Elo rating (after the latest match in the data).
- Ratings are updated inside each simulated tournament: play-offs with K = 40 (qualifier), World Cup matches with K = 60,
  goal-margin multiplier 1 (the simulated results have no scores). Home advantage +50 only for Brazil (host), in every
  Brazil match; all other matches are neutral.
- Play-offs (Austria v El Salvador, Venezuela v South Africa, Haiti v Ghana): single neutral match, no draws,
  P(A wins) = 1 / (1 + 10 ** ((Rb - Ra) / 400)).
- Group stage: expected score E_A = 1 / (1 + 10 ** ((Rb - Ra - hfa) / 400)).
  Draw probability P(draw) = 0.2225 * exp(-(|diff| / 504.1) ** 2), fitted by maximum likelihood to all matches in the
  data (diff = Elo difference including home advantage); P(A win) = E_A - P(draw) / 2, P(B win) = 1 - E_A - P(draw) / 2.
  3 points for a win, 1 for a draw.
- Group tiebreakers: points; then head-to-head points among the tied teams (re-applied within smaller tied sets);
  then overall "goal difference" and "goals scored" proxies: each simulated match is given a goal margin drawn from the
  historical distribution of goal margins for that result (win / draw / loss) and Elo-difference band, oriented by a
  coin flip for draws; finally lots (random).
- Top 2 of each group go to the Round of 16, bracket as drawn (M49-M62).
- Knockout matches: single match, no draws, P(A advances) = 1 / (1 + 10 ** ((Rb - Ra - hfa) / 400)).
"""
import math, random, collections

SEED = 2027
N_SIMS = 100000
DRAW_P0 = 0.2225
DRAW_SCALE = 504.1
K_PLAYOFF = 40
K_WC = 60
HFA = 50
HOST = 'Brazil'

GROUPS = [
    ('A', ['Brazil', 'New Zealand', 'North Korea', ('Austria', 'El Salvador')]),
    ('B', ['England', 'Morocco', 'Colombia', 'Denmark']),
    ('C', ['Spain', 'Australia', 'Malawi', 'Argentina']),
    ('D', ['Canada', 'China', 'Italy', ('Venezuela', 'South Africa')]),
    ('E', ['Germany', ('Haiti', 'Ghana'), 'South Korea', 'Norway']),
    ('F', ['France', 'Iceland', 'Cameroon', 'Jamaica']),
    ('G', ['Japan', 'Mexico', 'Netherlands', 'Algeria']),
    ('H', ['USA', 'Philippines', 'Ireland', 'Sweden']),
]
R16 = [('1A', '2B'), ('1C', '2D'), ('1B', '2A'), ('1D', '2C'), ('1E', '2F'), ('1G', '2H'), ('1F', '2E'), ('1H', '2G')]
QF = [(0, 1), (4, 5), (2, 3), (6, 7)]   # M57..M60 as indexes into R16
SF = [(0, 1), (2, 3)]                  # M61, M62 as indexes into QF


def expected(ra, rb, hfa):
    return 1.0 / (1.0 + 10 ** ((rb - ra - hfa) / 400.0))


def hfa_for(a, b):
    if a == HOST:
        return HFA
    if b == HOST:
        return -HFA
    return 0


def match_probs(ra, rb, hfa):
    e = expected(ra, rb, hfa)
    pd = DRAW_P0 * math.exp(-(abs(ra - rb + hfa) / DRAW_SCALE) ** 2)
    pa = e - pd / 2
    pb = 1 - e - pd / 2
    if pa < 0:  # only possible for extreme mismatches; keep probabilities valid
        pd += pa; pa = 0.0
    if pb < 0:
        pd += pb; pb = 0.0
    return pa, pd, pb


def margin_tables(games):
    """games: iterable of (elo diff incl. home advantage, goal margin team1 - team2).
    Returns {('W'|'D'|'L', band): [margins]} with band = min(int(|diff| // 100), 6)."""
    t = collections.defaultdict(list)
    for diff, m in games:
        res = 'W' if m > 0 else ('L' if m < 0 else 'D')
        t[(res, min(int(abs(diff) // 100), 6))].append(m)
    return t


def simulate(R, margins, n=N_SIMS, seed=SEED):
    rng = random.Random(seed)
    teams = []
    slot_group = {}
    for gname, members in GROUPS:
        for m in members:
            if isinstance(m, tuple):
                teams.extend(m)
            else:
                teams.append(m)
    for t in teams:
        if t not in R:
            raise KeyError('team not in ratings: ' + t)
    cnt = {t: dict(po=0, adv=0, qf=0, sf=0, final=0, win=0, g1=0, g2=0) for t in teams}
    playoff_teams = {x for _, ms in GROUPS for m in ms if isinstance(m, tuple) for x in m}

    def pick_margin(res, diff):
        band = min(int(abs(diff) // 100), 6)
        lst = margins.get((res, band))
        while not lst and band > 0:
            band -= 1
            lst = margins.get((res, band))
        return rng.choice(lst) if lst else (0 if res == 'D' else (1 if res == 'W' else -1))

    for _ in range(n):
        r = {t: R[t] for t in teams}

        def upd(a, b, score, k, hfa):
            e = expected(r[a], r[b], hfa)
            ch = k * (score - e)
            r[a] += ch; r[b] -= ch

        # play-offs
        groups = {}
        for gname, members in GROUPS:
            row = []
            for m in members:
                if isinstance(m, tuple):
                    a, b = m
                    if rng.random() < expected(r[a], r[b], 0):
                        w, l = a, b
                    else:
                        w, l = b, a
                    upd(w, l, 1.0, K_PLAYOFF, 0)
                    cnt[w]['po'] += 1
                    row.append(w)
                else:
                    row.append(m)
            groups[gname] = row

        # group stage
        pos = {}
        for gname, row in groups.items():
            pts = {t: 0 for t in row}
            gd = {t: 0 for t in row}
            gf = {t: 0 for t in row}
            h2h = collections.defaultdict(int)  # (a, b): points a got against b
            for i in range(4):
                for j in range(i + 1, 4):
                    a, b = row[i], row[j]
                    hfa = hfa_for(a, b)
                    pa, pd, pb = match_probs(r[a], r[b], hfa)
                    x = rng.random()
                    diff = r[a] - r[b] + hfa
                    if x < pa:
                        res = 'W'; pts[a] += 3; h2h[(a, b)] += 3; upd(a, b, 1.0, K_WC, hfa)
                    elif x < pa + pd:
                        res = 'D'; pts[a] += 1; pts[b] += 1; h2h[(a, b)] += 1; h2h[(b, a)] += 1; upd(a, b, 0.5, K_WC, hfa)
                    else:
                        res = 'L'; pts[b] += 3; h2h[(b, a)] += 3; upd(a, b, 0.0, K_WC, hfa)
                    m = pick_margin(res, diff)
                    if res == 'D' and rng.random() < 0.5:
                        m = -m
                    gd[a] += m; gd[b] -= m
                    # goals scored proxy: split |m| around a base; only relative values matter, use goals from margin sign
                    if m > 0:
                        gf[a] += m
                    elif m < 0:
                        gf[b] += -m
            order = sorted(row, key=lambda t: -pts[t])
            final = []
            k = 0
            while k < 4:
                j = k
                while j < 4 and pts[order[j]] == pts[order[k]]:
                    j += 1
                tied = order[k:j]
                if len(tied) > 1:
                    tied = resolve(tied, h2h, gd, gf, r, rng)
                final.extend(tied)
                k = j
            pos['1' + gname] = final[0]
            pos['2' + gname] = final[1]
            cnt[final[0]]['g1'] += 1
            cnt[final[1]]['g2'] += 1
            cnt[final[0]]['adv'] += 1
            cnt[final[1]]['adv'] += 1

        def ko(a, b):
            hfa = hfa_for(a, b)
            w, l = (a, b) if rng.random() < expected(r[a], r[b], hfa) else (b, a)
            upd(w, l, 1.0, K_WC, hfa)
            return w

        w16 = [ko(pos[a], pos[b]) for a, b in R16]
        for t in w16:
            cnt[t]['qf'] += 1
        wq = [ko(w16[a], w16[b]) for a, b in QF]
        for t in wq:
            cnt[t]['sf'] += 1
        ws = [ko(wq[a], wq[b]) for a, b in SF]
        for t in ws:
            cnt[t]['final'] += 1
        champ = ko(ws[0], ws[1])
        cnt[champ]['win'] += 1

    out = []
    g_of = {}
    po_of = {}
    for gname, members in GROUPS:
        for m in members:
            if isinstance(m, tuple):
                for x in m:
                    g_of[x] = gname; po_of[x] = list(m)
            else:
                g_of[m] = gname
    for t in teams:
        c = cnt[t]
        e = dict(team=t, group=g_of[t], elo=round(R[t], 2), playoff=t in playoff_teams,
                 leave=c['adv'] / n, r16=c['qf'] / n, qf=c['sf'] / n, sf=c['final'] / n, final=c['win'] / n,
                 first=c['g1'] / n, second=c['g2'] / n)
        if t in playoff_teams:
            e['qualify'] = c['po'] / n
            e['playoff_vs'] = [x for x in po_of[t] if x != t][0]
        out.append(e)
    return dict(seed=seed, sims=n, draw_p0=DRAW_P0, draw_scale=DRAW_SCALE, k_playoff=K_PLAYOFF, k_wc=K_WC,
                host=HOST, groups=[dict(group=g, teams=[list(m) if isinstance(m, tuple) else m for m in ms]) for g, ms in GROUPS],
                teams=out)


def resolve(tied, h2h, gd, gf, r, rng):
    """Order a set of teams tied on points."""
    if len(tied) == 1:
        return tied
    hp = {t: sum(h2h[(t, o)] for o in tied if o != t) for t in tied}
    order = sorted(tied, key=lambda t: -hp[t])
    out = []
    k = 0
    while k < len(order):
        j = k
        while j < len(order) and hp[order[j]] == hp[order[k]]:
            j += 1
        sub = order[k:j]
        if len(sub) > 1 and len(sub) < len(tied):
            sub = resolve(sub, h2h, gd, gf, r, rng)
        elif len(sub) > 1:
            sub = sorted(sub, key=lambda t: (-gd[t], -gf[t], -r[t], rng.random()))
        out.extend(sub)
        k = j
    return out
