#!/usr/bin/env python3
"""Index density: how many other photographers' index photos lie near each test photo?

For every test photo, counts the distinct MP16-Pro photographers with at least one index
photo within 1 km and within 25 km of the photo's true location, leaving out the photo's
own photographer (the photographer-removed filter drops those rows at search time). It then
compares retrieval, the VLM and both routers within 25 km, binned by that count. Descriptive
only: density uses the true location, so no router can use it.

  python3 -I analysis/index_density.py data/mp16pro/metadata/MP16_Pro_filtered.csv \\
      --run im2gps3k IM2_RECORDS.jsonl im2gps3k_places365.csv \\
      --run yfcc4k_photographer_removed YFCC_RECORDS.jsonl yfcc4k_places365.csv

RECORDS are Task 4 `results/evaluation/records.jsonl` files; the metadata CSVs give each
test photo's true LAT/LON by IMG_ID. Only totals are printed. `--show QUERY_ID ...` adds
the two counts for the named photos (for figures; keep that output out of the repository).
"""
import argparse, collections, csv, hashlib, json, math, os, statistics, sys

import numpy as np

EARTH_KM = 6371.0088
KM = 25
NEAR_KM = 1
BINS = [(0, 0), (1, 9), (10, 49), (50, 199), (200, 999), (1000, None)]
GROUPS = ("both", "ret_only", "vlm_only", "neither")


class Index:
    """MP16-Pro rows as (lat, lon, photographer code), sorted by latitude."""

    def __init__(self, lats, lons, authors):
        order = np.argsort(np.asarray(lats, dtype=np.float64), kind="stable")
        self.lat = np.asarray(lats, dtype=np.float64)[order]
        self.lon = np.asarray(lons, dtype=np.float64)[order]
        names = np.asarray(authors, dtype=object)[order]
        self.codes = {}
        self.author = np.fromiter((self.codes.setdefault(a, len(self.codes)) for a in names),
                                  dtype=np.int64, count=len(names))

    @classmethod
    def from_csv(cls, path):
        lats, lons, authors = [], [], []
        with open(path, newline="", encoding="utf-8") as handle:
            reader = csv.reader(handle)
            header = next(reader)
            ia, ilat, ilon = header.index("AUTHOR"), header.index("LAT"), header.index("LON")
            for row in reader:
                lats.append(float(row[ilat]))
                lons.append(float(row[ilon]))
                authors.append(row[ia])
        return cls(lats, lons, authors)

    def photographers_within(self, lat, lon, radii_km, exclude=None):
        """Distinct photographers (minus `exclude`) with a photo within each radius."""
        widest = max(radii_km)
        dlat = math.degrees(widest / EARTH_KM) + 1e-9
        lo = np.searchsorted(self.lat, lat - dlat, side="left")
        hi = np.searchsorted(self.lat, lat + dlat, side="right")
        if hi <= lo:
            return [0 for _ in radii_km]
        p1, p2 = math.radians(lat), np.radians(self.lat[lo:hi])
        dl = np.radians(self.lon[lo:hi] - lon)
        h = np.sin((p2 - p1) / 2) ** 2 + math.cos(p1) * np.cos(p2) * np.sin(dl / 2) ** 2
        dist = 2 * EARTH_KM * np.arcsin(np.minimum(1.0, np.sqrt(h)))
        own = self.codes.get(exclude)
        counts = []
        for radius in radii_km:
            near = np.unique(self.author[lo:hi][dist <= radius])
            counts.append(int(len(near) - (own is not None and own in near)))
        return counts


def bin_label(lo, hi):
    if hi is None:
        return "%s+" % format(lo, ",")
    return str(lo) if lo == hi else "%d-%d" % (lo, hi)


def bin_of(count):
    for lo, hi in BINS:
        if count >= lo and (hi is None or count <= hi):
            return (lo, hi)
    raise ValueError(count)


def right(error_km):
    return error_km is not None and error_km <= KM


def load_run(records_path, metadata_path):
    with open(metadata_path, newline="", encoding="utf-8", errors="replace") as handle:
        truth = {r["IMG_ID"]: (float(r["LAT"]), float(r["LON"])) for r in csv.DictReader(handle)}
    with open(records_path, encoding="utf-8") as handle:
        recs = [json.loads(line) for line in handle if line.strip()]
    missing = [r["query_id"] for r in recs if r["query_id"] not in truth]
    if missing:
        sys.exit("%d records have no metadata row, e.g. %s" % (len(missing), missing[0]))
    ids = [r["query_id"] for r in recs]
    if len(set(ids)) != len(ids):
        sys.exit("duplicate query_id in %s" % os.path.basename(records_path))
    for r in recs:
        r["truth"] = truth[r["query_id"]]
    return recs


def sha256(path):
    digest = hashlib.sha256()
    with open(path, "rb") as handle:
        for block in iter(lambda: handle.read(1 << 20), b""):
            digest.update(block)
    return digest.hexdigest()


def pct(k, n):
    return "%5.1f%%" % (100.0 * k / n) if n else "    -"


def report(label, recs, index):
    n = len(recs)
    for r in recs:
        r["near"], r["density"] = index.photographers_within(*r["truth"], (NEAR_KM, KM),
                                                             exclude=r["photographer"])
        e = r["errors_km"]
        r["R"], r["V"] = right(e["retrieval"]), right(e["vlm"])
        r["G"] = right(e["geocache"])
        agreement = r["features"].get("agreement") if r.get("features") else None
        r["A1"] = r["R"] if agreement is not None and agreement >= 1 else r["V"]
        r["group"] = GROUPS[[(1, 1), (1, 0), (0, 1), (0, 0)].index((r["R"], r["V"]))]

    dens = sorted(r["density"] for r in recs)
    print("\n=== %s: %d photos; distinct other photographers with an index photo nearby" % (label, n))
    print("at least one within %d km: %s;  within %d km: %s" % (
        NEAR_KM, pct(sum(r["near"] > 0 for r in recs), n), KM, pct(sum(d > 0 for d in dens), n)))
    print("within %d km: lower quartile %d, median %g, upper quartile %d, max %s" % (
        KM, dens[n // 4], statistics.median(dens), dens[(3 * n) // 4], format(dens[-1], ",")))

    print("\ncorrect within %d km, by other photographers within %d km" % (KM, KM))
    head = "%-9s %5s %7s %7s %6s %7s %7s" % ("others", "n", "ret", "VLM", "ret-VLM", "7/8", ">=1")
    print(head + "".join("%9s" % g for g in GROUPS))
    rows = collections.OrderedDict((b, []) for b in BINS)
    for r in recs:
        rows[bin_of(r["density"])].append(r)

    def line(name, rs):
        k = len(rs)
        c = collections.Counter(r["group"] for r in rs)
        ret, vlm = sum(r["R"] for r in rs), sum(r["V"] for r in rs)
        print("%-9s %5d %7s %7s %+6d %7s %7s" % (
            name, k, pct(ret, k), pct(vlm, k), ret - vlm, pct(sum(r["G"] for r in rs), k),
            pct(sum(r["A1"] for r in rs), k)) + "".join("%9d" % c[g] for g in GROUPS))

    for b, rs in rows.items():
        line(bin_label(*b), rs)
    line("all", recs)
    mid = [r for r in recs if 50 <= r["density"] <= 999]
    lead = sum(r["R"] for r in recs) - sum(r["V"] for r in recs)
    mid_lead = sum(r["R"] for r in mid) - sum(r["V"] for r in mid)
    print("50-999 others: %d photos (%s), retrieval lead %+d of %+d overall" % (
        len(mid), pct(len(mid), n), mid_lead, lead))
    print("columns: ret/VLM/7-8/>=1 = share correct for always-retrieval, always-VLM, the frozen")
    print("  router and the exploratory agreement >= 1 rule; groups = who is right (ret/VLM).")
    return {r["query_id"]: (r["near"], r["density"]) for r in recs}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("mp16_csv")
    parser.add_argument("--run", nargs=3, action="append", required=True,
                        metavar=("LABEL", "RECORDS", "METADATA"))
    parser.add_argument("--show", nargs="+", default=[], metavar="QUERY_ID")
    args = parser.parse_args(argv)

    index = Index.from_csv(args.mp16_csv)
    print("index: %s rows, %s photographers; %s sha256 %s" % (
        format(len(index.lat), ","), format(len(index.codes), ","),
        os.path.basename(args.mp16_csv), sha256(args.mp16_csv)))
    found = {}
    for label, records_path, metadata_path in args.run:
        recs = load_run(records_path, metadata_path)
        print("%s: records sha256 %s" % (label, sha256(records_path)))
        found.update({(label, q): v for q, v in report(label, recs, index).items()})
    if args.show:
        print("\nnamed photos: other photographers within %d km / %d km" % (NEAR_KM, KM))
        for q in args.show:
            hits = [(label, v) for (label, qid), v in found.items() if qid == q]
            if not hits:
                print("  %s: not in any run" % q)
            for label, (near, dense) in hits:
                print("  %s [%s]: %s / %s" % (q, label, format(near, ","), format(dense, ",")))


if __name__ == "__main__":
    main()
