#!/usr/bin/env python3
"""Retrieval vs VLM, query by query, on GeoRanker's released Im2GPS3k and YFCC4k files.

Prints accuracy at the standard distances, which path is closer, and the 2x2 right/wrong box.
It also scores one fixed guess for every query, to show what a coarse distance gives away.
Needs no GPU, no images and no index: each row already holds the true location, the top-20
retrieved locations and 10 zero-shot VLM guesses.

  python3 -I retrieval_vs_vlm.py im2gps3k.csv yfcc4k.csv
  python3 -I retrieval_vs_vlm.py im2gps3k.csv --km 25 200 750     # box at other distances

The two files are not kept in git (40 MB, third-party); data/README.md lists them with their
checksums. Fetch them from the pinned commit:

  BASE=https://raw.githubusercontent.com/Applied-Machine-Learning-Lab/GeoRanker/2100e9e7c4b95000e16434c7d1fd4e6a4b8424d6/dataset
  curl -sLO $BASE/im2gps3k/im2gps3k.csv
  curl -sLO $BASE/yfcc4k/yfcc4k.csv

"Retrieval" is the first of candidate_gps_lis and "VLM" is the first of zs_gps_lis. Whether the
first guess is the model's best guess is assumed, not documented in the GeoRanker README.
"""

# REVIEW NOTES
# Reviewed: 2026-11-11 (America/New_York); baseline d0028f7 on main.
# Status: reviewed; no changes required for current use.
# Scope: offline first-prediction comparison on the expected released CSV files.
# Evidence: walkthrough and targeted synthetic checks on 2026-11-10; no benchmark replay.
# Record: docs/ai-log/pascal-bermeo.md, PB-2026-11-10-02 and PB-2026-11-10-05.
# Cue RVV-001 (known limitation): input robustness
#   Concern: nonempty CSV rows, required fields and well-formed, nonempty candidate lists
#     with numeric coordinates are assumed; invalid input is not handled gracefully.
#   Start here: report() at rows[0]; first() at literal parsing, [0] and float conversion.
#   Check: inspect the CSV schema and offending row/candidate before changing metrics.
#     A header-only CSV reproduces the known IndexError in report().
# Cue RVV-002 (evaluation caveat): interpretation of baseline accuracy
#   Concern: the first VLM guess is not verified to be its best guess; released retrieval
#     candidates can include the query photo itself, inflating retrieval accuracy.
#   Start here: first(), report() at er/ev, and analysis/index_test_overlap.py.
#   Check: verify upstream VLM-guess ordering and compare as-released accuracy with the
#     overlap script's own-photo-removed results. Keep those result conventions distinct;
#     correct arithmetic alone does not establish an unbiased evaluation.
# END REVIEW NOTES

import ast, csv, math, os, sys

csv.field_size_limit(10**9)          # the candidate lists are long single cells
THRESHOLDS = [1, 25, 200, 750, 2500]
SCENES = ("indoor", "natural", "urban")
FIXED = (("Paris", (48.8566, 2.3522)), ("London", (51.5074, -0.1278)), ("New York", (40.7128, -74.0060)))

def km(a, b):
    """Great-circle distance between two (lat, lon) pairs."""
    p1, p2 = math.radians(a[0]), math.radians(b[0])
    dp, dl = p2 - p1, math.radians(b[1] - a[1])
    h = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * 6371.0088 * math.asin(min(1.0, math.sqrt(h)))

def first(cell):
    lat, lon = ast.literal_eval(cell)[0][:2]
    return float(lat), float(lon)

def region(lat, lon):
    """Four coarse boxes on raw coordinates. Good for a skew check, nothing finer."""
    if lon < -30: return "Americas"
    if lon < 60 and lat > 35: return "Europe"
    if lon < 60: return "Africa/Mid-East"
    return "Asia/Oceania"

def pct(k, n):
    return 100 * k / n if n else 0.0

def report(path, box_km):
    rows = list(csv.DictReader(open(path, encoding="utf-8", errors="replace")))
    n = len(rows)
    truth = [(float(r["LAT"]), float(r["LON"])) for r in rows]
    er = [km(t, first(r["candidate_gps_lis"])) for t, r in zip(truth, rows)]
    ev = [km(t, first(r["zs_gps_lis"])) for t, r in zip(truth, rows)]

    print(f"\n=== {os.path.basename(path)}: {n} queries")
    print("within km  " + "".join(f"{t:>8}" for t in THRESHOLDS))
    for name, errs in (("retrieval", er), ("VLM", ev),
                       ("better of 2", [min(a, b) for a, b in zip(er, ev)])):
        print(f"{name:<11}" + "".join(f"{pct(sum(e <= t for e in errs), n):8.2f}" for t in THRESHOLDS))

    closer = sum(a <= b for a, b in zip(er, ev))
    print(f"closer to the truth: retrieval {pct(closer, n):.1f}% (ties included), VLM {pct(n - closer, n):.1f}%")

    for d in box_km:
        cells = [sum((v <= d) == vr and (r <= d) == rr for v, r in zip(ev, er))
                 for vr, rr in ((True, True), (True, False), (False, True), (False, False))]
        print(f"box at {d} km (VLM/retrieval): right/right {pct(cells[0], n):.1f}%  "
              f"right/wrong {pct(cells[1], n):.1f}%  wrong/right {pct(cells[2], n):.1f}%  "
              f"wrong/wrong {pct(cells[3], n):.1f}%")

    d = box_km[0]
    if all(f"Prob_{s}" in rows[0] for s in SCENES):
        print(f"by scene (largest of Prob_indoor/natural/urban), within {d} km:")
        for s in SCENES:
            idx = [i for i, r in enumerate(rows)
                   if max(SCENES, key=lambda k: float(r[f"Prob_{k}"])) == s]
            m = len(idx)
            print(f"  {s:<8} {pct(m, n):5.1f}% of queries | retrieval {pct(sum(er[i] <= d for i in idx), m):5.1f}%  "
                  f"VLM {pct(sum(ev[i] <= d for i in idx), m):5.1f}%  "
                  f"both wrong {pct(sum(er[i] > d and ev[i] > d for i in idx), m):5.1f}%")
    else:
        print("by scene: this file has no Prob_indoor/natural/urban columns")

    counts = {}
    for lat, lon in truth:
        counts[region(lat, lon)] = counts.get(region(lat, lon), 0) + 1
    print("rough region split: " + ", ".join(f"{k} {pct(v, n):.0f}%"
                                              for k, v in sorted(counts.items(), key=lambda kv: -kv[1])))

    print("one fixed guess for every query, no photo used:")
    for name, point in FIXED:
        print(f"  {name:<9}" + "".join(f"{pct(sum(km(t, point) <= d for t in truth), n):8.2f}" for d in THRESHOLDS))

def main():
    args = sys.argv[1:]
    box_km = [25, 200]
    if "--km" in args:
        i = args.index("--km")
        box_km = [float(x) for x in args[i + 1:]]
        args = args[:i]
    if not args or not box_km:
        sys.exit(__doc__)
    for path in args:
        report(path, box_km)

if __name__ == "__main__":
    main()
