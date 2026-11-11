#!/usr/bin/env python3
"""Do the test photos overlap with the MP16-Pro index? Checked on GeoRanker's released files.

For each query this looks at the retrieved index photos (candidate_img_lis, candidate_gps_lis) and
asks two things: is the query's own Flickr photo id among them, and does a retrieved photo sit on
(almost) exactly the query's true coordinates. It then recomputes retrieval accuracy and the 2x2
box with the query's own photo removed from its candidate list, and compares retrieval with the
VLM separately on queries with and without a detected self-match among the retrieved candidates.
Absence from these candidates does not establish absence from the full index.

  python3 -I index_test_overlap.py im2gps3k.csv yfcc4k.csv

Files and pinned commit: see retrieval_vs_vlm.py. "Same photo" means the same long digit run
(the Flickr photo id) in the two file names; nothing is compared at the pixel level.
"""

# REVIEW NOTES
# Reviewed: 2026-11-11 (America/New_York); baseline 8fb5ad2 on main.
# Status: reviewed; calculation and filtering logic retained for current use.
# Scope: offline analysis of the expected released CSVs and their retrieved candidates.
# Evidence: walkthrough and targeted synthetic checks on 2026-11-11; no benchmark replay.
# Record: docs/ai-log/pascal-bermeo.md, PB-2026-11-11-02 through PB-2026-11-11-04.
# Cue ITO-001 (known limitation): input validation
#   Concern: nonempty rows, required fields, parseable nonempty retrieval/VLM lists and
#     numeric coordinates are assumed. Unequal image/GPS list lengths can be truncated
#     silently by zip(); empty rows or candidate lists can raise IndexError.
#   Start here: report() at rows[0], dist[0], gps(...)[0] and zip(dist, ids); gps().
#   Check: before broader reuse, validate the schema, list lengths and coordinates with
#     clear row/field errors. Preserve valid-input metrics, candidate order and test rows;
#     do not silently repair inputs or skip rows as part of validation.
# Cue ITO-002 (known limitation): filename and photographer-column conventions
#   Concern: photo_id() takes the first long digit run, which can be a numeric prefix;
#     a genuinely blank photographer header is treated as absent by if author:.
#   Start here: photo_id(); report() at author detection and if author:.
#   Check: verify actual filename conventions before adapting ID parsing; probe long
#     numeric prefixes and blank headers. The existing YFCC4k column '3' is supported.
# END REVIEW NOTES

import ast, collections, csv, math, os, re, sys

csv.field_size_limit(10**9)
THRESHOLDS = [1, 25, 200, 750, 2500]

def km(a, b):
    p1, p2 = math.radians(a[0]), math.radians(b[0])
    dp, dl = p2 - p1, math.radians(b[1] - a[1])
    h = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * 6371.0088 * math.asin(min(1.0, math.sqrt(h)))

def photo_id(name):
    runs = re.findall(r"\d{6,}", os.path.basename(str(name)))
    return runs[0] if runs else os.path.basename(str(name))

def gps(cell):
    return [(float(x[0]), float(x[1])) for x in ast.literal_eval(cell)]

def pct(k, n):
    return 100 * k / n if n else 0.0

def report(path):
    rows = list(csv.DictReader(open(path, encoding="utf-8", errors="replace")))
    n = len(rows)
    raw, dedup, vlm, own, self_hits, examples = [], [], [], [], 0, []
    for r in rows:
        truth = (float(r["LAT"]), float(r["LON"]))
        q = photo_id(r["IMG_ID"])
        ids = [photo_id(c) for c in ast.literal_eval(r["candidate_img_lis"])]
        dist = [km(truth, g) for g in gps(r["candidate_gps_lis"])]
        raw.append(dist[0])
        own.append(q in ids)
        kept = [d for d, i in zip(dist, ids) if i != q]
        dedup.append(kept[0] if kept else float("inf"))
        vlm.append(km(truth, gps(r["zs_gps_lis"])[0]))
        if q in ids:
            self_hits += 1
            if len(examples) < 3:
                examples.append((r["IMG_ID"], ast.literal_eval(r["candidate_img_lis"])[ids.index(q)],
                                 ids.index(q) + 1, dist[ids.index(q)]))

    print(f"\n=== {os.path.basename(path)}: {n} queries")
    print(f"query's own photo id among its retrieved photos: {self_hits} ({pct(self_hits, n):.2f}%)")
    for q, c, rank, d in examples:
        print(f"    query {q}  =  index photo {c}  (rank {rank}, {d * 1000:.1f} m from the truth)")
    print("top-1 retrieved photo within: " + ", ".join(
        f"{label} {pct(sum(x <= lim for x in raw), n):.2f}%" for label, lim in (("1 m", 0.001), ("10 m", 0.01), ("100 m", 0.1))))
    print("  (after removing the query's own photo: " + ", ".join(
        f"{label} {pct(sum(x <= lim for x in dedup), n):.2f}%" for label, lim in (("1 m", 0.001), ("10 m", 0.01), ("100 m", 0.1))) + ")")

    print("within km            " + "".join(f"{t:>8}" for t in THRESHOLDS))
    for name, errs in (("retrieval as released", raw), ("retrieval, own photo removed", dedup), ("VLM", vlm)):
        print(f"{name:<29}" + "".join(f"{pct(sum(e <= t for e in errs), n):8.2f}" for t in THRESHOLDS))
    for label, errs in (("as released", raw), ("own photo removed", dedup)):
        cells = [sum((v <= 25) == vr and (e <= 25) == rr for v, e in zip(vlm, errs))
                 for vr, rr in ((True, True), (True, False), (False, True), (False, False))]
        print(f"box at 25 km, {label} (VLM/retrieval): right/right {pct(cells[0], n):.1f}%  right/wrong {pct(cells[1], n):.1f}%  "
              f"wrong/right {pct(cells[2], n):.1f}%  wrong/wrong {pct(cells[3], n):.1f}%")

    for label, flag in (("own photo found among retrieved candidates", True),
                        ("own photo not found among retrieved candidates", False)):
        k = own.count(flag)
        if not k or k == n:
            continue
        print(f"{label}: {k} queries")
        for name, errs in (("  retrieval as released", raw), ("  VLM", vlm)):
            print(f"{name:<29}" + "".join(f"{pct(sum(e <= t for e, o in zip(errs, own) if o == flag), k):8.2f}" for t in THRESHOLDS))

    # yfcc4k.csv has no header for its photographer column; find it by the Flickr user id format.
    author = "AUTHOR" if "AUTHOR" in rows[0] else next(
        (c for c in rows[0] if all(re.fullmatch(r"\d+@N\d+", r[c] or "") for r in rows)), None)
    if author:
        by = collections.Counter(r[author] for r in rows)
        print(f"photographers (column {author!r}): {len(by)} for {n} queries; the 10 most frequent supply "
              f"{pct(sum(v for _, v in by.most_common(10)), n):.1f}% of the queries, the single most frequent {by.most_common(1)[0][1]}")
    else:
        print("photographers: no column of Flickr user ids found")

def main():
    if len(sys.argv) < 2:
        sys.exit(__doc__)
    for path in sys.argv[1:]:
        report(path)

if __name__ == "__main__":
    main()
