#!/usr/bin/env python3
"""Unpack a test set's photos into one folder and check that every photo in its CSV arrived.

  python3 -I extract_photos.py photos/yfcc4k.zip yfcc4k/images g3/yfcc4k_places365.csv
"""
import csv, os, shutil, sys, zipfile

def main(archive, dest, table):
    os.makedirs(dest, exist_ok=True)
    with zipfile.ZipFile(archive) as z:
        for info in z.infolist():
            name = os.path.basename(info.filename)  # also drops any folder names in the archive
            if name and not info.is_dir():
                with z.open(info) as source, open(os.path.join(dest, name), "wb") as target:
                    shutil.copyfileobj(source, target)
    csv.field_size_limit(10**9)
    with open(table, encoding="utf-8", errors="replace") as f:
        names = [row["IMG_ID"] for row in csv.DictReader(f)]
    missing = [n for n in names if not os.path.isfile(os.path.join(dest, n))]
    if missing:
        sys.exit(f"STOP: {len(missing)} of {len(names)} photos are missing, for example {missing[0]}")
    print(f"{os.path.basename(archive)}: all {len(names)} photos are in {dest}")

if __name__ == "__main__":
    main(*sys.argv[1:])
