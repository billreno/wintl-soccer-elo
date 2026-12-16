#!/usr/bin/env python3
"""Elo engine for the women's international soccer site.

Expected score of team1 = 1 / (1 + 10 ** ((R2 - R1 - HA) / 400))
  HA = +50 * home_side, home_side = +1 if team1 is at home, -1 if team2 is at home, 0 on neutral ground.
Change = K * G * (result - expected); result 1 win, 0.5 draw, 0 loss (team1's view); team2 gets the opposite change.
  G = 1 for goal margin 0 or 1, 1.5 for 2, (11 + margin) / 8 for 3 or more.
  K = k_engine of the match (Bill's workbook K): 20 friendly, 60 World Cup/Olympics, 50 continental championships,
      40 qualifiers and invitational cups, 30 other tournaments. (Two 1982 New Zealand v Taiwan games are
      'Friendly' with K 20 on the page but were rated with K 40, as in Bill's workbook.)
Starting ratings: tools/data/starting_ratings.csv (Bill's workbook values; Sweden 1700). Teams without a Bill
start (mostly Island Games / CONIFA sides) start at 100.
Ratings are stored rounded to 2 decimals; the unrounded values carry forward.
"""
import csv, os

HERE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(HERE, 'data')
HFA = 50
NEW_TEAM_START = 100.0

def goal_multiplier(d):
    a = abs(d)
    return 1 if a <= 1 else (1.5 if a == 2 else (11 + a) / 8)

def starting_ratings():
    return {r['team']: float(r['start_rating_workbook_method']) for r in csv.DictReader(open(os.path.join(DATA, 'starting_ratings.csv'), encoding='utf-8'))}

def run(games, hfa=HFA):
    """games: list of dicts with team1, team2, score1, score2, k_engine, home_side. Returns list of [o1, n1, o2, n2] and final ratings."""
    S = starting_ratings()
    R = {}
    out = []
    for g in games:
        a, b = g['team1'], g['team2']
        for t in (a, b):
            if t not in R:
                R[t] = S.get(t, NEW_TEAM_START)
        r1, r2 = R[a], R[b]
        ha = hfa * int(g['home_side'])
        e = 1 / (1 + 10 ** ((r2 - r1 - ha) / 400))
        d = int(g['score1']) - int(g['score2'])
        res = 0.5 if d == 0 else (1 if d > 0 else 0)
        ch = float(g['k_engine']) * goal_multiplier(d) * (res - e)
        out.append([round(r1, 2), round(r1 + ch, 2), round(r2, 2), round(r2 - ch, 2)])
        R[a] = r1 + ch; R[b] = r2 - ch
    return out, R
