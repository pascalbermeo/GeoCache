"""Verify a private Task 5 collection without executing archived code.

Usage: python audit_archive.py ARCHIVE SHA256_SIDECAR --output RECEIPT.json
The output contains integrity counts and content hashes, not private member paths.
"""
import argparse
import hashlib
import json
from pathlib import Path, PurePosixPath
import re
import tarfile


def audit(archive, sidecar):
    expected = Path(sidecar).read_text(encoding="utf-8").split()[0]
    if not re.fullmatch(r"[0-9a-fA-F]{64}", expected):
        raise ValueError("invalid SHA256 sidecar")
    digest = hashlib.sha256()
    with Path(archive).open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    if digest.hexdigest() != expected.lower():
        raise ValueError("archive checksum mismatch")
    with tarfile.open(archive, "r:gz") as tf:
        members = tf.getmembers()
        names = [m.name for m in members]
        if len(members) > 4096 or len(set(names)) != len(names):
            raise ValueError("duplicate names or excessive member count")
        for member in members:
            path = PurePosixPath(member.name)
            if (path.is_absolute() or ".." in path.parts
                    or not member.isfile() or "\\" in member.name
                    or member.size > 128 * 1024 * 1024):
                raise ValueError("unsafe archive member")
        expanded = sum(m.size for m in members)
        if expanded > 300 * 1024 * 1024:
            raise ValueError("excessive expanded size")
        manifest_name = "collection/manifest.json"
        manifest_bytes = tf.extractfile(manifest_name).read()
        manifest = json.loads(manifest_bytes)
        expected_files = manifest["files"]
        if set(names) != set(expected_files) | {manifest_name}:
            raise ValueError("manifest does not cover exactly the payload")
        for name, record in expected_files.items():
            payload = tf.extractfile(name).read()
            if (len(payload) != record["bytes"]
                    or hashlib.sha256(payload).hexdigest() != record["sha256"]):
                raise ValueError("payload checksum or size mismatch")
    return {
        "archive_sha256": digest.hexdigest(),
        "archive_bytes": Path(archive).stat().st_size,
        "expanded_bytes": expanded,
        "archive_regular_members": len(members),
        "verified_payload_files": len(expected_files),
        "manifest_sha256": hashlib.sha256(manifest_bytes).hexdigest(),
        "integrity_passed": True,
        "collection_kind_reported": manifest["collection_kind"],
        "measurement_complete_reported": manifest["measurement_complete"],
        "matched_cost_eligible_reported": manifest["matched_cost_eligible_reported"],
        "scope": "Integrity only; scientific claims require independent audits.",
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive", type=Path)
    parser.add_argument("sha256_sidecar", type=Path)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    receipt = audit(args.archive, args.sha256_sidecar)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(receipt, indent=2) + "\n")
    print(json.dumps(receipt, indent=2))
