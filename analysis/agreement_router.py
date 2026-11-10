#!/usr/bin/env python3
"""How many queries could a router answer from the index, using only geographic agreement?

Score for a query = how many of the retrieved locations ranked 2..K lie within R km of the
first one. Accept (answer from the index) when the score is at or above a cutoff, else use the
VLM guess. Needs only GeoRanker's released files: no GPU, no images, no similarity scores.

  python3 -I agreement_router.py im2gps3k.csv yfcc4k.csv
"""
import ast, csv, math, os, sys

csv.field_size_limit(10**9)
THRESHOLDS = [1, 25, 200, 750, 2500]
ALPHAS = [0.05, 0.10, 0.20]

def km(a, b):
    p1, p2 = math.radians(a[0]), math.radians(b[0])
    dp, dl = p2 - p1, math.radians(b[1] - a[1])
    h = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * 6371.0088 * math.asin(min(1.0, math.sqrt(h)))

def pct(k, n):
    return 100 * k / n if n else 0.0

def photo_id(name, query):
    stem = name.rsplit(".", 1)[0]
    return stem.split("_")[0] if query else stem.rsplit("_", 1)[-1]

def load(path):
    rows = list(csv.DictReader(open(path, encoding="utf-8", errors="replace")))
    author_col = "AUTHOR" if "AUTHOR" in rows[0] else "3"
    out, dropped = [], 0
    for r in rows:
        truth = (float(r["LAT"]), float(r["LON"]))
        cands = [(float(c[0]), float(c[1])) for c in ast.literal_eval(r["candidate_gps_lis"])]
        names = ast.literal_eval(r["candidate_img_lis"])
        qid = photo_id(r["IMG_ID"], query=True)
        keep = [c for c, nm in zip(cands, names) if photo_id(nm, query=False) != qid]
        dropped += len(keep) < len(cands)
        vlm = ast.literal_eval(r["zs_gps_lis"])[0][:2]
        out.append({"truth": truth, "cands": keep, "vlm": (float(vlm[0]), float(vlm[1])),
                    "author": r[author_col]})
    return out, dropped

def score(q, k, radius):
    top = q["cands"][0]
    return sum(km(top, c) <= radius for c in q["cands"][1:k])

def cutoff_for(qs, scores, d, alpha):
    """Lowest observed cutoff with empirical accepted-set error <= alpha, or None."""
    best = None
    # Accepted-set error can rise or fall as lower-score queries join. A failing
    # cutoff does not rule out a lower one, so check every observed cutoff.
    for c in sorted(set(scores), reverse=True):
        acc = [q for q, s in zip(qs, scores) if s >= c]
        if sum(q["er"] > d for q in acc) / len(acc) <= alpha:
            best = c
    return best

def apply(qs, scores, cutoff, d):
    acc = [q for q, s in zip(qs, scores) if cutoff is not None and s >= cutoff]
    n = len(qs)
    cov = len(acc) / n
    risk = sum(q["er"] > d for q in acc) / len(acc) if acc else 0.0
    return cov, risk

def policy_acc(qs, scores, cutoff):
    n = len(qs)
    errs = [q["er"] if (cutoff is not None and s >= cutoff) else q["ev"] for q, s in zip(qs, scores)]
    return [pct(sum(e <= t for e in errs), n) for t in THRESHOLDS]

def report(path, d=25, k=10, radius=25):
    qs, dropped = load(path)
    n = len(qs)
    for q in qs:
        q["er"] = km(q["truth"], q["cands"][0])
        q["ev"] = km(q["truth"], q["vlm"])
    scores = [score(q, k, radius) for q in qs]
    print(f"\n=== {os.path.basename(path)}: {n} queries; own photo removed from the results of {dropped}")
    print(f"score = how many of results 2..{k} lie within {radius} km of result 1; 'wrong' = more than {d} km off")
    print("within km        " + "".join(f"{t:>8}" for t in THRESHOLDS))
    print("always index     " + "".join(f"{pct(sum(q['er'] <= t for q in qs), n):8.2f}" for t in THRESHOLDS))
    print("always VLM       " + "".join(f"{pct(sum(q['ev'] <= t for q in qs), n):8.2f}" for t in THRESHOLDS))

    print("\nscore  queries  index right  VLM right   (per score value)")
    for c in sorted(set(scores), reverse=True):
        grp = [q for q, s in zip(qs, scores) if s == c]
        print(f"{c:>5}  {len(grp):>7}  {pct(sum(q['er'] <= d for q in grp), len(grp)):10.1f}%  "
              f"{pct(sum(q['ev'] <= d for q in grp), len(grp)):8.1f}%")

    print("\ncutoff chosen on all queries (in-sample):")
    for a in ALPHAS:
        c = cutoff_for(qs, scores, d, a)
        cov, risk = apply(qs, scores, c, d)
        acc = policy_acc(qs, scores, c)
        print(f"  alpha {a:.2f}: cutoff {c}, answered from index {100 * cov:5.1f}%, their error {100 * risk:4.1f}% | "
              "mixed accuracy " + " ".join(f"{x:6.2f}" for x in acc))

    # Out-of-sample: choose the cutoff on half the photographers, apply it to the other half.
    authors = sorted({q["author"] for q in qs}, key=lambda a: (-sum(q["author"] == a for q in qs), a))
    side = {a: i % 2 for i, a in enumerate(authors)}
    halves = [[i for i, q in enumerate(qs) if side[q["author"]] == h] for h in (0, 1)]
    print(f"split by photographer ({len(authors)} photographers; halves of {len(halves[0])} and {len(halves[1])}):")
    for a in ALPHAS:
        res = []
        for tune, test in ((0, 1), (1, 0)):
            tq, ts = [qs[i] for i in halves[tune]], [scores[i] for i in halves[tune]]
            c = cutoff_for(tq, ts, d, a)
            cov, risk = apply([qs[i] for i in halves[test]], [scores[i] for i in halves[test]], c, d)
            res.append(f"cutoff {c}: {100 * cov:5.1f}% answered, error {100 * risk:4.1f}%")
        print(f"  alpha {a:.2f}: " + "  |  ".join(res))

def main():
    if len(sys.argv) < 2:
        sys.exit(__doc__)
    for path in sys.argv[1:]:
        report(path)

if __name__ == "__main__":
    main()
