#!/usr/bin/env python3
"""Extract Bill's game list from his workbook (elo.womens.xlsx) and the published Google Sheet.

Usage:
  python3 tools/extract_bill.py --workbook /path/elo.womens.xlsx --sheet /path/published_sheet.xlsx [--out tools/data/bill_games_reextracted.csv]

The published Google Sheet can be downloaded as .xlsx from
  https://docs.google.com/spreadsheets/d/e/2PACX-1vQs7pIHvLGeF689ORQqDLgxVi5SZKTUNhAsHd11T6fs1VRlLvHXjATIJOgjex-qbxcJ1W1Ez8KHECjo/pub?output=xlsx

Bill's games:
  1968-02-23 .. 2004-12-17  published sheet, tab 'gamelog' (header on row 201; date..comp in columns A..G, K in column J)
  2005-01-27 .. 2013-12-22  workbook tab 'ELO.05-13' (header row 5; date..k in columns Q..X)
  2014-01-11 .. 2022-10-11  workbook tab 'ELO.14-22' (same layout)
Team names are normalised with tools/data/name_aliases.csv (Bill data rows), and 'Czech Republic' is shown as 'Czechia'.
The committed tools/data/bill_games.csv is the canonical list used by the build (it also carries the K / home-advantage
values Bill's workbook used and keeps Bill's row order). This script writes a fresh extraction so it can be compared
with the committed file (the script prints the differences).
Requires: openpyxl (pip install openpyxl).
"""
import argparse, csv, datetime, os, sys
import openpyxl

HERE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(HERE, 'data')
DISP = {'Czech Republic': 'Czechia'}

def aliases():
    al = {}
    for r in csv.DictReader(open(os.path.join(DATA, 'name_aliases.csv'), encoding='utf-8')):
        if r['used_for'] == 'Bill data':
            al[r['alias']] = r['site_name']
    return al

def d(x):
    if isinstance(x, datetime.datetime):
        return x.date().isoformat()
    if isinstance(x, datetime.date):
        return x.isoformat()
    return None

def rows_of(path, sheet):
    wb = openpyxl.load_workbook(path, read_only=True, data_only=True)
    return list(wb[sheet].iter_rows(values_only=True))

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--workbook', required=True)
    ap.add_argument('--sheet', required=True)
    ap.add_argument('--out', default=os.path.join(DATA, 'bill_games_reextracted.csv'))
    a = ap.parse_args()
    al = aliases()
    norm = lambda t: al.get(str(t).strip(), str(t).strip()) if t is not None else ''
    out = []
    # published sheet gamelog: columns A date, B team1, C score1, D score2, E team2, F local, G comp, J K
    for n, r in enumerate(rows_of(a.sheet, 'gamelog'), start=1):
        dt = d(r[0]) if r else None
        if not dt or r[1] in (None, ''):
            continue
        out.append(dict(source='Published sheet (gamelog)', sheet_row=n, date=dt, team1_raw=r[1], team2_raw=r[4],
                        score1=int(r[2]), score2=int(r[3]), location_raw=r[5], competition=r[6], k_article=int(r[9]) if r[9] is not None else ''))
    # workbook tabs: Q date, R team1, S score1, T score2, U team2, V local, W comp, X k
    for tab in ('ELO.05-13', 'ELO.14-22'):
        for n, r in enumerate(rows_of(a.workbook, tab), start=1):
            if len(r) < 24:
                continue
            dt = d(r[16])
            if not dt or r[17] in (None, ''):
                continue
            out.append(dict(source='elo.womens.xlsx · ' + tab, sheet_row=n, date=dt, team1_raw=r[17], team2_raw=r[20],
                            score1=int(r[18]), score2=int(r[19]), location_raw=r[21], competition=r[22], k_article='', k_workbook=int(r[23]) if r[23] is not None else ''))
    for o in out:
        o['team1'] = DISP.get(norm(o['team1_raw']), norm(o['team1_raw']))
        o['team2'] = DISP.get(norm(o['team2_raw']), norm(o['team2_raw']))
    cols = ['source', 'sheet_row', 'date', 'team1_raw', 'team2_raw', 'team1', 'team2', 'score1', 'score2', 'location_raw', 'competition', 'k_article', 'k_workbook']
    with open(a.out, 'w', newline='', encoding='utf-8') as f:
        w = csv.DictWriter(f, fieldnames=cols, lineterminator='\n', extrasaction='ignore')
        w.writeheader(); w.writerows(out)
    import collections
    print('extracted', len(out), dict(collections.Counter(o['source'] for o in out)), '->', a.out)
    ref = list(csv.DictReader(open(os.path.join(DATA, 'bill_games.csv'), encoding='utf-8')))
    key = lambda o: (o['source'], str(o['sheet_row']))
    R = {key(o): o for o in ref}
    diffs = 0
    for o in out:
        rr = R.get(key(o))
        if rr is None:
            diffs += 1; print('  not in committed list:', key(o)); continue
        for c in ('date', 'team1', 'team2', 'score1', 'score2'):
            if str(o[c]) != rr[c]:
                diffs += 1; print('  differs', key(o), c, o[c], rr[c]); break
    print('committed bill_games.csv rows', len(ref), '; differences', diffs)

if __name__ == '__main__':
    main()
