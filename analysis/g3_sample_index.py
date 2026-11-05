#!/usr/bin/env python3
"""Build a small index from real rows of G3's index, without downloading its 38 GB.

Reads only the vectors G3 released as the top 20 for the first N photos of a test set, using HTTP
range requests, and keeps their real row numbers as ids. Every vector that outranks a photo's 20th
result is in this small index, so a correct embedding finds the same 20 rows in the same order as a
search of the whole index. It tests the embedding, not the speed of search.

  python3 -I analysis/g3_sample_index.py data/g3/I_g3_im2gps3k.npy 32 sample.index
"""
import sys, urllib.request
import faiss
import numpy as np

URL = "https://huggingface.co/Jia-py/G3-checkpoint/resolve/12d886fc2a1e59b3b52821acee193084420409cc/g3.index"
DIM = 2304
TOTAL = 4122119
SIZE = 37989448749
# fourcc, d, ntotal, two unused, is_trained, metric, then the length of the vector array
HEADER = 4 + 4 + 8 + 8 + 8 + 1 + 4 + 8

def read(start, length):
    request = urllib.request.Request(URL, headers={"Range": f"bytes={start}-{start + length - 1}"})
    with urllib.request.urlopen(request) as response:
        return response.read()

def main(released, n, out):
    if HEADER + TOTAL * DIM * 4 != SIZE:
        sys.exit("STOP: the file layout does not add up to the file's size")
    rows = np.unique(np.load(released, allow_pickle=False)[:int(n)])
    vectors = np.stack([np.frombuffer(read(HEADER + int(r) * DIM * 4, DIM * 4), dtype="<f4") for r in rows])
    index = faiss.IndexIDMap(faiss.IndexFlatIP(DIM))
    index.add_with_ids(vectors, rows.astype(np.int64))
    faiss.write_index(index, out)
    lengths = np.linalg.norm(vectors, axis=1)
    print(f"{len(rows)} rows from g3.index; vector lengths {lengths.min():.4f} to {lengths.max():.4f}")

if __name__ == "__main__":
    main(*sys.argv[1:])
