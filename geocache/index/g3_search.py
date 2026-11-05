#!/usr/bin/env python3
"""Embed test photos with G3's model, search G3's index, and compare with G3's released results.

Saves E_ (embeddings), D_ (similarity scores) and I_ (index rows) files for the test set, and writes
a report with the timings and the hardware they were measured on. Each photo's vector is three
unit-length embeddings joined together, so scores run from -3 to 3.

This replaces G3's IndexSearch.py, which needs faiss-gpu and a file of VLM predictions, and never
moves its model to the GPU. The embedding steps below are the same as in its search_index().

On PACE, scripts/pace/search.sbatch runs this.
"""
import argparse, os, platform, sys, time
from datetime import datetime, timezone

import faiss
import numpy as np
import pandas as pd
import torch
import transformers
from PIL import Image, ImageFile
from torch.utils.data import DataLoader, Dataset

ImageFile.LOAD_TRUNCATED_IMAGES = True  # G3's data loader sets this too
EMBED_DIM = 768 * 3
TOP_K = 20
LATENCY_SAMPLE = 20


class Photos(Dataset):
    def __init__(self, folder, names, processor):
        self.folder, self.names, self.processor = folder, names, processor

    def __len__(self):
        return len(self.names)

    def __getitem__(self, i):
        image = Image.open(os.path.join(self.folder, self.names[i]))
        if image.mode != "RGB":
            image = image.convert("RGB")
        return self.processor(images=image, return_tensors="pt")["pixel_values"].reshape(-1, 224, 224)


def unit(x):
    return x / x.norm(p=2, dim=-1, keepdim=True)


def embed_batch(model, images):
    projected = model.vision_projection(model.vision_model(images)[1])
    return torch.cat([unit(projected),
                      unit(model.vision_projection_else_1(projected)),
                      unit(model.vision_projection_else_2(projected))], dim=1)


def load_model(g3_code, checkpoint, device):
    sys.path.insert(0, g3_code)
    from utils.G3 import G3
    model = G3(device)
    model.load_state_dict(torch.load(checkpoint, map_location="cpu", weights_only=True))
    return model.requires_grad_(False).to(device).eval()


@torch.no_grad()
def embed(model, photos, device, batch_size, workers):
    loader = DataLoader(photos, batch_size=batch_size, shuffle=False, num_workers=workers,
                        pin_memory=device == "cuda")
    return np.concatenate([embed_batch(model, images.to(device)).cpu().numpy() for images in loader],
                          dtype=np.float32)


def compare(rows, released):
    """How closely results match G3's released ones: (same top 20 in order, same first, overlap)."""
    overlap = sum(len(set(a) & set(b)) for a, b in zip(rows.tolist(), released.tolist()))
    return (float(np.mean(np.all(rows == released, axis=1))),
            float(np.mean(rows[:, 0] == released[:, 0])),
            overlap / released.size)


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--test", required=True, help="test set name, used in file names")
    parser.add_argument("--g3-code", required=True, help="folder holding G3's code")
    parser.add_argument("--checkpoint", required=True, help="g3.pth")
    parser.add_argument("--index", required=True, help="g3.index")
    parser.add_argument("--test-csv", required=True, help="<test>_places365.csv")
    parser.add_argument("--photos", required=True, help="folder of test photos")
    parser.add_argument("--released", required=True, help="I_g3_<test>.npy")
    parser.add_argument("--out", required=True, help="folder for the output files")
    parser.add_argument("--device", default="cuda")
    parser.add_argument("--limit", type=int, help="use only the first N photos, for a trial run")
    parser.add_argument("--batch-size", type=int, default=64)
    parser.add_argument("--workers", type=int, default=8)
    parser.add_argument("--threads", type=int, default=int(os.environ.get("SLURM_CPUS_PER_TASK", 4)))
    args = parser.parse_args()

    names = pd.read_csv(args.test_csv, usecols=["IMG_ID"])["IMG_ID"].tolist()[:args.limit]
    released = np.load(args.released, allow_pickle=False)[:len(names)]
    missing = [n for n in names if not os.path.isfile(os.path.join(args.photos, n))]
    if missing:
        sys.exit(f"STOP: {len(missing)} of {len(names)} photos are missing, for example {missing[0]}")
    if len(released) != len(names):
        sys.exit(f"STOP: {len(names)} photos but {len(released)} rows of released results")
    os.makedirs(args.out, exist_ok=True)

    # Fail on a GPU this PyTorch cannot use before spending time on the index.
    torch.zeros(1).to(args.device)
    gpu = torch.cuda.get_device_name(0) if args.device == "cuda" else "none"
    faiss.omp_set_num_threads(args.threads)

    lines = [f"run: {datetime.now(timezone.utc):%Y-%m-%d %H:%M} UTC on {platform.node()}",
             f"GPU: {gpu}; CPU threads for search: {args.threads}",
             f"torch {torch.__version__}, transformers {transformers.__version__}, faiss {faiss.__version__}",
             f"test set: {args.test}, {len(names)} photos"]
    print("\n".join(lines), flush=True)

    def say(line):
        lines.append(line)
        print(line, flush=True)

    start = time.perf_counter()
    model = load_model(args.g3_code, args.checkpoint, args.device)
    say(f"load model: {time.perf_counter() - start:.1f} s")

    start = time.perf_counter()
    photos = Photos(args.photos, names, model.vision_processor)
    vectors = embed(model, photos, args.device, args.batch_size, args.workers)
    took = time.perf_counter() - start
    say(f"embed, batches of {args.batch_size} with {args.workers} loaders, including reading photos: "
        f"{took:.1f} s, {1000 * took / len(names):.1f} ms per photo")
    np.save(os.path.join(args.out, f"E_g3_{args.test}.npy"), vectors)

    start = time.perf_counter()
    index = faiss.read_index(args.index)
    say(f"load index: {time.perf_counter() - start:.1f} s; {index.ntotal} vectors, "
        f"{index.d} dimensions, metric {index.metric_type} (0 is inner product)")
    if index.d != EMBED_DIM or vectors.shape[1] != EMBED_DIM:
        sys.exit(f"STOP: expected {EMBED_DIM} dimensions; index {index.d}, photos {vectors.shape[1]}")

    start = time.perf_counter()
    scores, rows = index.search(vectors, TOP_K)
    took = time.perf_counter() - start
    say(f"search, all photos at once: {took:.1f} s, {1000 * took / len(names):.1f} ms per photo")
    np.save(os.path.join(args.out, f"D_g3_{args.test}.npy"), scores)
    np.save(os.path.join(args.out, f"I_g3_{args.test}.npy"), rows)

    sample = min(LATENCY_SAMPLE, len(names))
    taken = []
    for vector in vectors[:sample]:
        start = time.perf_counter()
        index.search(vector.reshape(1, -1), TOP_K)
        taken.append(1000 * (time.perf_counter() - start))
    say(f"search, one photo at a time, first {sample} photos: median {np.median(taken):.1f} ms, "
        f"slowest {max(taken):.1f} ms")

    same_all, same_first, overlap = compare(rows, released)
    say(f"first-result score: min {scores[:, 0].min():.4f}, median {np.median(scores[:, 0]):.4f}, "
        f"max {scores[:, 0].max():.4f}")
    say(f"compared with G3's released results: same top {TOP_K} in the same order {100 * same_all:.2f}%; "
        f"same first result {100 * same_first:.2f}%; top-{TOP_K} overlap {100 * overlap:.2f}%")

    report = os.path.join(args.out, f"g3_search_{args.test}.txt")
    with open(report, "w") as f:
        f.write("\n".join(lines) + "\n")
    print(f"report: {report}", flush=True)


if __name__ == "__main__":
    main()
