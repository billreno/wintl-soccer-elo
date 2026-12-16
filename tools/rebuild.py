#!/usr/bin/env python3
"""Rebuild the published site from the committed source data.

  python3 tools/rebuild.py            rebuild and overwrite index.html, data/*.json, matches.txt, matches.csv
  python3 tools/rebuild.py --check    rebuild into a temporary folder and compare with the files in the repo
  python3 tools/rebuild.py --hfa      also re-run the home-advantage study (reports/hfa_study_rebuilt.csv)

Steps: merge Bill's games with the added martj42 games -> apply the verified score corrections ->
compute Elo (+50 home advantage) -> write the site files (data injected into tools/template.html).

Requirements: Python 3.8+ and only the standard library. tools/extract_bill.py (optional, only needed to
re-extract Bill's games from his xlsx and the published sheet) needs openpyxl: pip install openpyxl.
"""
import argparse, filecmp, os, shutil, subprocess, sys, tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
OUTS = ['index.html', 'data/wintl_compact.json', 'data/wintl_elo.json', 'matches.txt', 'matches.csv']

def run(script, *args):
    subprocess.run([sys.executable, os.path.join(HERE, script), *args], check=True, cwd=ROOT)

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--check', action='store_true')
    ap.add_argument('--hfa', action='store_true')
    a = ap.parse_args()
    run('merge_martj42.py')
    run('apply_corrections.py')
    if a.check:
        tmp = tempfile.mkdtemp(prefix='wintl-rebuild-')
        run('build_site.py', '--out', tmp)
        ok = True
        for f in OUTS:
            same = os.path.exists(os.path.join(ROOT, f)) and filecmp.cmp(os.path.join(tmp, f), os.path.join(ROOT, f), shallow=False)
            print(('identical  ' if same else 'DIFFERENT  ') + f)
            ok = ok and same
        shutil.rmtree(tmp)
        if a.hfa:
            run('hfa_study.py')
        sys.exit(0 if ok else 1)
    run('build_site.py')
    if a.hfa:
        run('hfa_study.py')

if __name__ == '__main__':
    main()
