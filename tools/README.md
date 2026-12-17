# tools/

Build pipeline for the site. See ../HANDOFF.md for the full guide.

    python3 tools/rebuild.py --check   # rebuild in a temp dir and compare with the committed site files
    python3 tools/rebuild.py           # rebuild in place
    python3 tools/rebuild.py --hfa     # also re-run the home-advantage study

Requirements: Python 3.8+ standard library. extract_bill.py needs openpyxl (pip install openpyxl).

| File | Purpose |
|---|---|
| rebuild.py | entry point: merge -> corrections -> Elo -> site files |
| extract_bill.py | optional: re-extract Bill's games from his xlsx and the published sheet, compare with data/bill_games.csv |
| merge_martj42.py | Bill's games + added martj42 games -> build/games_merged.csv (checked against the canonical list) |
| apply_corrections.py | apply data/score_verification.csv -> build/games_corrected.csv |
| elo.py | Elo engine (+50 home advantage, K, goal-margin multiplier, starting ratings) |
| hfa_study.py | home-advantage study -> reports/hfa_study_rebuilt.csv |
| build_site.py | write index.html (template + data), data/*.json, matches.txt, matches.csv |
| template.html | the page with the embedded data replaced by __WINTL_DATA__ |

## data/

| File | Content |
|---|---|
| bill_games.csv | Bill's 11,564 games extracted from the published sheet (1968-2004) and his workbook (2005-2022), with raw and normalised names, K values and workbook home advantage |
| martj42_results_snapshot.csv | martj42 results.csv snapshot (commit f5b425a, 2026-12-06) |
| martj42_added_games.csv | the 3,621 martj42 games added to the site (including 10 manually added 2026 CONCACAF W Championship matches) |
| games_merged_before_corrections.csv | canonical merged list, 15,185 rows, with derived fields (location, K, k_engine, flags, home side) |
| score_verification.csv, score_corrections_applied.csv | copies of the correction files in reports/ |
| name_aliases.csv | team-name mappings for Bill's data and martj42 |
| competition_k.csv | K value by competition for martj42 games (30 if not listed) |
| starting_ratings.csv | Bill's starting ratings (Sweden 1700); other teams start at 100 |
| confederations.csv | confederation of each of the 238 teams |
| team_colors.csv | national line colours (primary, secondary) used on the charts |
