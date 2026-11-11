"""Map fresh FAISS arrays to coordinates, preserving row order and leakage filters.

Compatible with both main's raw D_/I_ arrays and test-plan-rulings' filtered arrays.
An insufficient surviving list is explicit; it must never be padded with excluded photos.
"""
from pathlib import Path
import numpy as np

from geocache.contracts import Candidate, Query, coordinates, sha256_file


class Metadata:
    def __init__(self, photo_ids, photographers, gps):
        self.photo_ids = np.asarray(photo_ids, dtype=str)
        self.photographers = np.asarray(photographers, dtype=str)
        self.gps = np.asarray(gps, dtype=float)
        n = len(self.photo_ids)
        if n == 0 or self.photographers.shape != (n,) or self.gps.shape != (n, 2):
            raise ValueError("metadata columns have incompatible lengths")
        if np.any(self.photo_ids == "") or np.any(self.photographers == ""):
            raise ValueError("missing index photo identity or photographer")
        if not np.isfinite(self.gps).all() or np.any(np.abs(self.gps) > [90, 180]):
            raise ValueError("invalid metadata coordinates")

    def __len__(self):
        return len(self.photo_ids)

    @classmethod
    def from_csv(cls, path):
        import pandas as pd
        frame = pd.read_csv(path, usecols=["IMG_ID", "AUTHOR", "LAT", "LON"],
                            dtype={"AUTHOR": str, "IMG_ID": str}, keep_default_na=False)
        ids = [Path(name).stem.rsplit("_", 1)[-1] for name in frame["IMG_ID"]]
        return cls(ids, frame["AUTHOR"].to_numpy(), frame[["LAT", "LON"]].to_numpy(float))

    def candidates(self, scores, rows, query, spec):
        scores, rows = np.asarray(scores), np.asarray(rows)
        if scores.ndim != 1 or rows.shape != scores.shape or rows.dtype.kind not in "iu":
            raise ValueError("scores and integer rows must be matching one-dimensional arrays")
        if np.any(rows < -1) or np.any(rows >= len(self)):
            raise ValueError("index row outside metadata; check index/metadata alignment")
        valid = rows >= 0  # FAISS -1 means no neighbor, never metadata[-1].
        rows, scores = rows[valid], scores[valid]
        if len(np.unique(rows)) != len(rows) or not np.isfinite(scores).all():
            raise ValueError("duplicate neighbors or nonfinite scores")
        if np.any(np.diff(scores) > 1e-5):
            raise ValueError("expected inner-product scores in descending order")
        own = self.photo_ids[rows] == query.photo_id
        same = self.photographers[rows] == query.photographer
        drop = np.zeros(len(rows), dtype=bool)
        if spec.filter_policy in {"own", "photographer"}:
            drop |= own
        if spec.filter_policy == "photographer":
            drop |= same
        kept = [(int(r), float(s)) for r, s in zip(rows[~drop], scores[~drop])][:spec.top_k]
        candidates = [Candidate(r, s, *map(float, self.gps[r]), str(self.photo_ids[r]),
                                str(self.photographers[r])) for r, s in kept]
        return candidates, {"returned": int(len(rows)), "excluded": int(drop.sum()),
                            "surviving": len(candidates), "complete": len(candidates) == spec.top_k}


def load_queries(path, photographer_column, photos=""):
    import csv
    with open(path, newline="", encoding="utf-8") as stream:
        records = list(csv.DictReader(stream))
    queries, truth = [], []
    for record in records:
        name = record["IMG_ID"]
        # Dataset filenames must not escape the explicitly supplied image root.
        if Path(name).name != name or name in {"", ".", ".."}:
            raise ValueError("IMG_ID must be a filename")
        queries.append(Query(name, record[photographer_column], str(Path(photos) / name) if photos else ""))
        truth.append(coordinates(record["LAT"], record["LON"]))
    if not queries or len({q.query_id for q in queries}) != len(queries):
        raise ValueError("queries must be nonempty with unique IMG_ID values")
    return queries, truth


class ArraySearch:
    """Replay team-produced scores/rows. Search and embedding time remain unknown.

    Binding pins the original query table and arrays by SHA-256. It cannot establish
    that an unlabeled historical array was originally saved in that table's order.
    The binding creator must attest to that provenance in its source_note.
    """
    def __init__(self, scores_path, rows_path, query_csv, binding):
        import json
        with open(binding, encoding="utf-8") as stream:
            self.binding = json.load(stream)
        for name, path in [("scores", scores_path), ("rows", rows_path), ("queries", query_csv)]:
            if sha256_file(path) != self.binding["sha256"][name]:
                raise ValueError(f"{name} checksum differs from array binding")
        self.scores = np.load(scores_path, mmap_mode="r", allow_pickle=False)
        self.rows = np.load(rows_path, mmap_mode="r", allow_pickle=False)
        self.positions = {name: i for i, name in enumerate(self.binding["query_ids"])}
        n = len(self.positions)
        if n != len(self.binding["query_ids"]) or self.scores.ndim != 2 or self.rows.shape != self.scores.shape or self.scores.shape[0] != n:
            raise ValueError("array/query binding shape mismatch or duplicate query ids")
        if self.rows.dtype.kind not in "iu" or not self.binding.get("source_note"):
            raise ValueError("integer rows and a provenance note are required")

    def search(self, query):
        pos = self.positions[query.query_id]
        return self.scores[pos], self.rows[pos], {"embed_s": None, "search_s": None,
                                               "retrieval_mode": "saved_arrays"}
