#!/usr/bin/env python3
"""Write the agreed Im2GPS3k photographer split (decision-record row 12) as JSON.

Uses `photographer_folds` from geocache/router/calibration.py with the seed the team fixed on
2026-11-13, so `analysis.framework_draft crossfit --seed im2gps3k-split-2026-11-13` on the same
2,997 photos assigns every photo to the same half. Reads only IMG_ID and AUTHOR. Run from the
repository root:

  python3 -m analysis.im2gps3k_split data/g3/im2gps3k_places365.csv \
      results/im2gps3k_photographer_split_2026-11-13.json
"""
from collections import Counter
import hashlib
import json
import sys

from geocache.index.results import load_queries
from geocache.router.calibration import photographer_folds

SEED = "im2gps3k-split-2026-11-13"


def main(csv_path, out_path):
    queries, _ = load_queries(csv_path, "AUTHOR")
    folds = photographer_folds(queries, SEED)
    counts = Counter(q.photographer for q in queries)
    by_photographer = {q.photographer: folds[q.query_id] for q in queries}
    halves = {}
    for fold in (0, 1):
        names = sorted(p for p, f in by_photographer.items() if f == fold)
        halves[str(fold)] = {
            "photos": sum(counts[p] for p in names),
            "photographers": len(names),
            "photographer_photo_counts": {p: counts[p] for p in names},
        }
    with open(csv_path, "rb") as stream:
        digest = hashlib.sha256(stream.read()).hexdigest()
    record = {
        "dataset": "im2gps3k",
        "decision": "decision-record row 12; method and seed agreed 2026-11-13",
        "method": "geocache.router.calibration.photographer_folds",
        "seed": SEED,
        "source_csv": csv_path,
        "source_csv_sha256": digest,
        "photos": len(queries),
        "photographers": len(counts),
        "halves": halves,
    }
    with open(out_path, "x", encoding="utf-8") as stream:
        json.dump(record, stream, indent=1, sort_keys=False)
        stream.write("\n")
    print(f"{len(queries)} photos, {len(counts)} photographers; "
          f"half 0: {halves['0']['photos']} photos / {halves['0']['photographers']} photographers; "
          f"half 1: {halves['1']['photos']} photos / {halves['1']['photographers']} photographers")


if __name__ == "__main__":
    if len(sys.argv) != 3:
        sys.exit(__doc__)
    main(sys.argv[1], sys.argv[2])
