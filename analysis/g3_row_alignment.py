#!/usr/bin/env python3
"""Do the row numbers from G3's index line up with MP16-Pro's coordinates file?

Reads G3's precomputed search results (I_g3_<test>.npy: top 20 index rows per test photo) and
turns them into coordinates with MP16_Pro_filtered.csv. Needs numpy and pandas, no GPU, no photos
and no index. The checks:

  1. the file has one row per vector in g3.index (4,122,119), and every result is in range;
  2. G3's test files are in the same order as GeoRanker's, so results compare row by row;
  3. accuracy of the first result against each photo's true location;
  4. a control: the same score with the coordinates moved by a fixed number of rows. If accuracy
     depends on the rows lining up, the control falls well below check 3;
  5. how often G3's results name the same index photos as GeoRanker's released results;
  6. test photos that are themselves in the index, found by Flickr photo id.

  python3 -I analysis/g3_row_alignment.py data/mp16pro/metadata/MP16_Pro_filtered.csv data/g3 data im2gps3k yfcc4k
"""
import ast, csv, os, sys
import numpy as np
import pandas as pd

csv.field_size_limit(10**9)
THRESHOLDS = [1, 25, 200, 750, 2500]
INDEX_VECTORS = 4122119  # from the header of g3.index
CONTROL_SHIFT = 1000003

def km(lat1, lon1, lat2, lon2):
    p1, p2 = np.radians(lat1), np.radians(lat2)
    dp, dl = p2 - p1, np.radians(lon2 - lon1)
    h = np.sin(dp / 2) ** 2 + np.cos(p1) * np.cos(p2) * np.sin(dl / 2) ** 2
    return 2 * 6371.0088 * np.arcsin(np.minimum(1.0, np.sqrt(h)))

def accuracy(dist):
    return "  ".join(f"{100 * np.mean(dist <= t):6.2f}" for t in THRESHOLDS)

def query_id(name):
    return name.rsplit(".", 1)[0].split("_")[0]

def index_id(name):
    return name.rsplit(".", 1)[0].rsplit("_", 1)[-1]

def check(test, db_lat, db_lon, db_names, g3_dir, ranker_dir):
    results = np.load(os.path.join(g3_dir, f"I_g3_{test}.npy"), allow_pickle=False)
    g3 = pd.read_csv(os.path.join(g3_dir, f"{test}_places365.csv"), usecols=["IMG_ID", "LAT", "LON"])
    ranker = list(csv.DictReader(open(os.path.join(ranker_dir, f"{test}.csv"), encoding="utf-8", errors="replace")))
    print(f"\n=== {test}: results {results.shape}, G3 test file {len(g3)} rows, GeoRanker file {len(ranker)} rows")
    if len(results) != len(g3):
        print("STOP: the results and G3's test file differ in length")
        return

    print(f"result rows: min {results.min()}, max {results.max()}, in range: "
          f"{results.min() >= 0 and results.max() < len(db_lat)}")
    same_order = sum(a == b["IMG_ID"] for a, b in zip(g3["IMG_ID"], ranker))
    print(f"same photo at the same row, G3 file vs GeoRanker file: {same_order} of {len(g3)}")

    lat, lon = g3["LAT"].to_numpy(float), g3["LON"].to_numpy(float)
    top1 = results[:, 0]
    print("within km                     " + "  ".join(f"{t:6d}" for t in THRESHOLDS))
    print("G3 first result, as released  " + accuracy(km(lat, lon, db_lat[top1], db_lon[top1])))
    shifted = (top1 + CONTROL_SHIFT) % len(db_lat)
    print("control, rows shifted         " + accuracy(km(lat, lon, db_lat[shifted], db_lon[shifted])))

    # Test photos that are themselves in the index: drop the photo's own copy and take the next one.
    ids = [query_id(n) for n in g3["IMG_ID"]]
    clean, own = [], 0
    for q, row in enumerate(results):
        keep = [r for r in row if index_id(db_names[r]) != ids[q]]
        own += len(keep) < len(row)
        clean.append(keep[0])
    clean = np.array(clean)
    print(f"own photo among the top 20: {own} ({100 * own / len(g3):.2f}%)")
    print("G3 first result, own removed  " + accuracy(km(lat, lon, db_lat[clean], db_lon[clean])))

    if same_order == len(g3):
        first_same, overlap = 0, 0
        ranker_top1 = np.zeros((len(g3), 2))
        for q, r in enumerate(ranker):
            names = ast.literal_eval(r["candidate_img_lis"])
            gps = ast.literal_eval(r["candidate_gps_lis"])
            ranker_top1[q] = float(gps[0][0]), float(gps[0][1])
            mine = [db_names[x] for x in results[q]]
            first_same += mine[0] == names[0]
            overlap += len(set(mine) & set(names[:len(mine)]))
        print(f"first result names the same index photo as GeoRanker: {first_same} of {len(g3)} "
              f"({100 * first_same / len(g3):.2f}%)")
        print(f"top-20 overlap with GeoRanker: {100 * overlap / (len(g3) * results.shape[1]):.2f}%")
        print("GeoRanker first result        " + accuracy(km(lat, lon, ranker_top1[:, 0], ranker_top1[:, 1])))

def main(metadata, g3_dir, ranker_dir, *tests):
    db = pd.read_csv(metadata, usecols=["IMG_ID", "LAT", "LON"])
    print(f"{os.path.basename(metadata)}: {len(db)} rows; vectors in g3.index: {INDEX_VECTORS}; "
          f"match: {len(db) == INDEX_VECTORS}")
    print(f"missing coordinates: {int(db['LAT'].isna().sum() + db['LON'].isna().sum())}")
    db_lat, db_lon = db["LAT"].to_numpy(float), db["LON"].to_numpy(float)
    db_names = db["IMG_ID"].tolist()
    for test in tests:
        check(test, db_lat, db_lon, db_names, g3_dir, ranker_dir)

if __name__ == "__main__":
    main(*sys.argv[1:])
