"""Download the benchmark manifests and assemble one checked photo per query."""

import csv
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
from urllib.parse import unquote, urlsplit
import zipfile

DATA = Path("data")
G3 = "https://huggingface.co/Jia-py/G3-checkpoint/resolve/12d886fc2a1e59b3b52821acee193084420409cc"
PHOTO_PAGES = {
    "im2gps3ktest.zip": "https://www.mediafire.com/file/7ht7sn78q27o9we/im2gps3ktest.zip/file",
    "yfcc4k.zip": "https://www.mediafire.com/file/3og8y3o6c9de3ye/yfcc4k.zip/file",
}
IM2_HASH = "c3c069a7632983998efcfed52f77687bf6375984fcfb02ec0c5d21fc78ff1892"
YFCC_HASH = "2c9da12d81a75ccf269cfaeb01a4217adb089d7b4fd84c8dc22b983ba7e2c415"
CSV_HASHES = {
    "im2gps3k": "0f243d1e23cbb4ab8f0a83fa045ebae642dac2458fb94a1540db6f5f5588031d",
    "yfcc4k": "7de78c5d013d99eefa2a970707942166d08f96b4f9da403b8c3c5cab33228d32",
}


def digest(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def download(url, dest, expected):
    if dest.is_file() and digest(dest) == expected:
        return
    tmp = dest.with_name(dest.name + ".partial")
    subprocess.run(
        ["curl", "-fsSL", "--retry", "4", "--retry-all-errors", "--connect-timeout", "20",
         "--max-time", "1200", "-A", "Mozilla/5.0", "-o", str(tmp), url],
        check=True,
    )
    if digest(tmp) != expected:
        raise ValueError(f"SHA-256 mismatch: {dest.name}")
    tmp.replace(dest)


def photo_archive_url(name):
    page = subprocess.check_output(
        ["curl", "-fsSL", "--retry", "3", "--max-time", "30", "-A", "Mozilla/5.0", PHOTO_PAGES[name]]
    ).decode("utf-8", "replace")
    for url in re.findall(r'href="(https://download[^"]+)"', page):
        parsed = urlsplit(url)
        if parsed.hostname and parsed.hostname.endswith(".mediafire.com") and unquote(parsed.path).endswith("/" + name):
            return url
    raise RuntimeError(f"No download link for {name} on the original page")


def extract(dataset, archive, expected_n):
    out = DATA / dataset
    out.mkdir(exist_ok=True)
    with (DATA / f"{dataset}_places365.csv").open(newline="", encoding="utf-8") as f:
        records = list(csv.DictReader(f))
    ids = [r["IMG_ID"] for r in records]
    expected_names = set(ids)
    if len(ids) != expected_n or len(expected_names) != expected_n:
        raise ValueError(f"Unexpected manifest size or duplicate photos: {dataset}")
    with zipfile.ZipFile(archive) as z:
        photos = {}
        for entry in z.infolist():
            name = Path(entry.filename).name
            if entry.is_dir() or name not in expected_names:
                continue
            if name in photos:
                raise ValueError(f"Duplicate photo in ZIP: {name}")
            photos[name] = entry
        if set(photos) != expected_names:
            raise ValueError(f"ZIP is missing {len(expected_names - set(photos))} manifest photos")
        for name in ids:
            dest = out / name
            if dest.is_file() and dest.stat().st_size == photos[name].file_size:
                continue
            partial = dest.with_suffix(".partial")
            with z.open(photos[name]) as src, partial.open("wb") as to:
                shutil.copyfileobj(src, to)
            partial.replace(dest)
    print(f"{dataset}: {expected_n} matched photos", flush=True)


def main():
    DATA.mkdir(exist_ok=True)
    for dataset, checksum in CSV_HASHES.items():
        name = f"{dataset}_places365.csv"
        download(f"{G3}/{name}", DATA / name, checksum)
    cached = os.environ.get("GEO_IM2_ARCHIVE")
    im2 = Path(cached) if cached else DATA / "im2gps3ktest.zip"
    if cached:
        if digest(im2) != IM2_HASH:
            raise ValueError("Existing Im2GPS3k archive has the wrong checksum")
    elif not im2.is_file() or digest(im2) != IM2_HASH:
        download(photo_archive_url(im2.name), im2, IM2_HASH)
    yfcc = DATA / "yfcc4k.zip"
    if not yfcc.is_file() or digest(yfcc) != YFCC_HASH:
        download(photo_archive_url(yfcc.name), yfcc, YFCC_HASH)
    extract("im2gps3k", im2, 2997)
    extract("yfcc4k", yfcc, 4536)
    summary = {"im2gps3k": 2997, "yfcc4k": 4536,
               "archives_sha256": {"im2gps3k": IM2_HASH, "yfcc4k": YFCC_HASH},
               "manifests_sha256": CSV_HASHES}
    out = DATA / "verified.json"
    tmp = out.with_suffix(".partial")
    tmp.write_text(json.dumps(summary, indent=2) + "\n")
    os.replace(tmp, out)


if __name__ == "__main__":
    main()
