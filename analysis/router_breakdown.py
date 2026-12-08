#!/usr/bin/env python3
"""Why does always-retrieval beat the frozen router within 25 km? Breakdowns of Task 4 records.

Splits each Task 4 run by the router's decision, the agreement score, scene type and
photographer, and scores the exploratory rule "retrieval if agreement >= t, else VLM".
Descriptive only: every table uses the test labels. With --split, t is also chosen by
cross-fitting on the frozen photographer halves (fit on one half, score on the other).

  python3 -I analysis/router_breakdown.py \\
      --run im2gps3k IM2_RECORDS.jsonl im2gps3k_places365.csv \\
      --run yfcc4k_photographer_removed YFCC_RECORDS.jsonl yfcc4k_places365.csv \\
      --split results/im2gps3k_photographer_split_2026-11-13.json

RECORDS are Task 4 `results/evaluation/records.jsonl` files. The metadata CSVs map IMG_ID
to S3_Label (Places365 indoor/natural/urban) where present. Only totals are printed;
photographers appear only as anonymous size ranks.
"""
import argparse, collections, csv, hashlib, json, os, statistics, sys

KM = 25
DISTS = [1, 25, 100, 200, 750, 1500, 2500]
SCENE = {"0": "indoor", "1": "natural", "2": "urban"}
ERR_BINS = [(0, 1), (1, 25), (25, 100), (100, 200), (200, 750), (750, 2500), (2500, float("inf"))]
GROUPS = ("both", "ret_only", "vlm_only", "neither")
INF = float("inf")


def err(r, method):
    e = r["errors_km"][method]
    return INF if e is None else e


def agreement(r):
    a = (r.get("features") or {}).get("agreement")
    return None if a is None else int(a)


def rule(r, t):
    """Method the exploratory rule uses for record r at cutoff t."""
    a = agreement(r)
    return "retrieval" if a is not None and a >= t else "vlm"


def rule_correct(recs, t, d=KM):
    return sum(err(r, rule(r, t)) <= d for r in recs)


def best_cutoff(recs, cutoffs=range(11)):
    """Cutoff with the most photos correct within KM; ties go to the smaller cutoff."""
    return max(cutoffs, key=lambda t: (rule_correct(recs, t), -t))


def pct(k, n):
    return "%5.1f%%" % (100.0 * k / n) if n else "    -"


def sha256(path):
    digest = hashlib.sha256()
    with open(path, "rb") as handle:
        for block in iter(lambda: handle.read(1 << 20), b""):
            digest.update(block)
    return digest.hexdigest()


def load_run(records_path, metadata_path):
    with open(metadata_path, newline="", encoding="utf-8", errors="replace") as handle:
        meta = {r["IMG_ID"]: r for r in csv.DictReader(handle)}
    with open(records_path, encoding="utf-8") as handle:
        recs = [json.loads(line) for line in handle if line.strip()]
    if len({r["query_id"] for r in recs}) != len(recs):
        sys.exit("duplicate query_id in %s" % os.path.basename(records_path))
    for r in recs:
        m = meta.get(r["query_id"])
        if m is None:
            sys.exit("no metadata row for %s" % r["query_id"])
        r["scene"] = SCENE.get(m.get("S3_Label", "").split(".")[0])
        r["truth"] = (float(m["LAT"]), float(m["LON"]))
        r["R"], r["V"] = err(r, "retrieval") <= KM, err(r, "vlm") <= KM
        r["group"] = GROUPS[[(1, 1), (1, 0), (0, 1), (0, 0)].index((r["R"], r["V"]))]
    return recs


def title(text):
    print("\n## " + text)


def report(label, recs, halves=None):
    n = len(recs)
    print("\n=== %s: %d photos" % (label, n))
    invalid = sum(r["errors_km"]["vlm"] is None for r in recs)
    print("VLM answers without coordinates (counted wrong): %d" % invalid)

    title("A. Photos correct at each distance (km)")
    print("%-16s" % "method" + "".join("%7d" % d for d in DISTS))
    for name, pick in (("retrieval", lambda r: "retrieval"), ("VLM", lambda r: "vlm"),
                       ("frozen router", lambda r: "geocache"), ("agreement >= 1", lambda r: rule(r, 1)),
                       ("oracle", lambda r: "oracle")):
        print("%-16s" % name + "".join("%7d" % sum(err(r, pick(r)) <= d for r in recs) for d in DISTS))
    router_us = [r["timings"]["router_s"] * 1e6 for r in recs
                 if (r.get("timings") or {}).get("router_s") is not None]
    if router_us:
        print("router decision time (records' timings.router_s): median %.0f us over %d photos" % (
            statistics.median(router_us), len(router_us)))

    title("B. Who is right within %d km, by the frozen router's decision" % KM)
    print("%-12s %6s" % ("route", "n") + "".join("%10s" % g for g in GROUPS))
    for route in ("retrieval", "vlm", "unresolved"):
        rs = [r for r in recs if r["route"] == route]
        if rs or route != "unresolved":
            c = collections.Counter(r["group"] for r in rs)
            print("%-12s %6d" % (route, len(rs)) + "".join("%10d" % c[g] for g in GROUPS))
    c = collections.Counter(r["group"] for r in recs)
    print("%-12s %6d" % ("all", n) + "".join("%10d" % c[g] for g in GROUPS))

    title("C. By agreement score (neighbours 2-10 within 25 km of neighbour 1)")
    print("agr     n  router-kept  ret@25  VLM@25  ret-VLM  ret@200 VLM@200  ret@750 VLM@750")
    for a in [None] + list(range(10)):
        rs = [r for r in recs if agreement(r) == a]
        if not rs:
            continue
        k = len(rs)
        acc = lambda m, d: sum(err(r, m) <= d for r in rs)
        print("%3s %5d  %11s  %6s  %6s  %+7d  %7s %7s  %7s %7s" % (
            "-" if a is None else a, k, pct(sum(r["route"] == "retrieval" for r in rs), k),
            pct(acc("retrieval", 25), k), pct(acc("vlm", 25), k), acc("retrieval", 25) - acc("vlm", 25),
            pct(acc("retrieval", 200), k), pct(acc("vlm", 200), k),
            pct(acc("retrieval", 750), k), pct(acc("vlm", 750), k)))

    title("D. Error distance, all %d photos" % n)
    label_of = lambda lo, hi: ("<%g" % hi) if lo == 0 else (">%g" % lo if hi == INF else "%g-%g" % (lo, hi))
    print("%-10s" % "method" + "".join("%11s" % label_of(*b) for b in ERR_BINS) + "   median")
    for m in ("retrieval", "vlm"):
        errs = [err(r, m) for r in recs]
        print("%-10s" % m + "".join("%11s" % pct(sum(lo <= e < hi for e in errs), n) for lo, hi in ERR_BINS)
              + "  %7.0f" % statistics.median(errs))
    print("errors under 10 m: retrieval %d, VLM %d" % (
        sum(err(r, "retrieval") < 0.01 for r in recs), sum(err(r, "vlm") < 0.01 for r in recs)))

    if any(r["scene"] for r in recs):
        title("E. Scene type (Places365 top level), correct within %d km and at 750 km" % KM)
        print("scene        n   ret@25  VLM@25  frz@25   ret@750 VLM@750 frz@750  router-kept")
        for sc in ("indoor", "natural", "urban"):
            rs = [r for r in recs if r["scene"] == sc]
            k = len(rs)
            acc = lambda m, d: pct(sum(err(r, m) <= d for r in rs), k)
            print("%-8s %5d   %6s  %6s  %6s   %6s  %6s  %6s   %10s" % (
                sc, k, acc("retrieval", 25), acc("vlm", 25), acc("geocache", 25),
                acc("retrieval", 750), acc("vlm", 750), acc("geocache", 750),
                pct(sum(r["route"] == "retrieval" for r in rs), k)))
    else:
        title("E. Scene type: no S3_Label column in this metadata")

    by_p = collections.defaultdict(list)
    for r in recs:
        by_p[r["photographer"]].append(r)
    big = sorted(by_p.values(), key=len, reverse=True)
    title("F. Photographer concentration (%d photographers)" % len(big))
    for name, rs in (("10 largest", [r for g in big[:10] for r in g]),
                     ("all others", [r for g in big[10:] for r in g])):
        k = len(rs)
        print("%-11s n=%4d  ret@25 %s  VLM@25 %s  frozen@25 %s" % (
            name, k, pct(sum(r["R"] for r in rs), k), pct(sum(r["V"] for r in rs), k),
            pct(sum(err(r, "geocache") <= KM for r in rs), k)))
    coords = collections.Counter(r["truth"] for r in recs)
    print("photos whose exact true coordinates match another test photo: %d (%s)" % (
        sum(coords[r["truth"]] > 1 for r in recs), pct(sum(coords[r["truth"]] > 1 for r in recs), n)))

    title("G. Most reused VLM answers")
    answers = collections.Counter(tuple(r["predictions"]["vlm"]) for r in recs
                                  if r["predictions"].get("vlm") is not None)
    print("distinct VLM coordinates: %d for %d photos" % (len(answers), n))
    for coord, k in answers.most_common(5):
        hit = sum(r["V"] for r in recs if r["predictions"].get("vlm") is not None
                  and tuple(r["predictions"]["vlm"]) == coord)
        print("  %5d x (%g, %g): %d correct within %d km" % (k, coord[0], coord[1], hit, KM))

    title("H. Rule: retrieval if agreement >= t, else VLM (t = 1 is the exploratory rule)")
    print("t   " + "".join("%7d" % d for d in DISTS) + "  VLM calls  wrong kept retrieval")
    for t in range(11):
        kept = [r for r in recs if rule(r, t) == "retrieval"]
        print("%2d  " % t + "".join("%7d" % rule_correct(recs, t, d) for d in DISTS)
              + "  %9d  %d of %d" % (n - len(kept), sum(not r["R"] for r in kept), len(kept)))
    print("t chosen on this run's own labels (in-sample): %d" % best_cutoff(recs))

    if halves:
        title("I. Cross-fit on the frozen photographer halves")
        total = 0
        for fit, score in ((0, 1), (1, 0)):
            fit_recs = [r for r in recs if r["photographer"] in halves[fit]]
            score_recs = [r for r in recs if r["photographer"] in halves[score]]
            t = best_cutoff(fit_recs)
            got = rule_correct(score_recs, t)
            total += got
            print("fit on half %d (%d photos): t = %d; on half %d (%d photos): %d correct within %d km" % (
                fit, len(fit_recs), t, score, len(score_recs), got, KM))
        assigned = sum(r["photographer"] in halves[0] or r["photographer"] in halves[1] for r in recs)
        print("cross-fit total: %d of %d photos in the halves (%s)" % (total, assigned, pct(total, assigned)))


def load_halves(path):
    with open(path, encoding="utf-8") as handle:
        split = json.load(handle)
    halves = []
    for k in ("0", "1"):
        half = split["halves"][k]
        counts = half["photographer_photo_counts"]
        if len(counts) != half["photographers"] or sum(counts.values()) != half["photos"]:
            sys.exit("split half %s does not match its own totals" % k)
        halves.append(set(counts))
    if halves[0] & halves[1]:
        sys.exit("split halves share photographers")
    return split["dataset"], halves


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--run", nargs=3, action="append", required=True,
                        metavar=("LABEL", "RECORDS", "METADATA"))
    parser.add_argument("--split", help="frozen photographer split JSON; used for the run whose label matches its dataset")
    args = parser.parse_args(argv)
    split_dataset, halves = load_halves(args.split) if args.split else (None, None)
    for label, records_path, metadata_path in args.run:
        recs = load_run(records_path, metadata_path)
        print("\n%s: records sha256 %s" % (label, sha256(records_path)))
        report(label, recs, halves if label == split_dataset else None)


if __name__ == "__main__":
    main()
