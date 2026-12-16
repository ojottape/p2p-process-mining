"""Download the BPI Challenge 2019 event log from 4TU.ResearchData.

Source: https://doi.org/10.4121/uuid:d06aff4b-79f0-45e6-8ec8-e19730c248f1
The file is about 730 MB. It is saved to data/raw/ and checked against the
MD5 published by 4TU.

Usage:
    uv run python scripts/download.py
"""

import hashlib
import sys
import urllib.request
from pathlib import Path

URL = (
    "https://data.4tu.nl/file/35ed7122-966a-484e-a0e1-749b64e3366d/"
    "864493d1-3a58-47f6-ad6f-27f95f995828"
)
MD5 = "4eb909242351193a61e1c15b9c3cc814"
TARGET = Path(__file__).resolve().parents[1] / "data" / "raw" / "BPI_Challenge_2019.xes"
CHUNK = 1024 * 1024


def md5sum(path: Path) -> str:
    digest = hashlib.md5()
    with path.open("rb") as f:
        while block := f.read(CHUNK):
            digest.update(block)
    return digest.hexdigest()


def download() -> Path:
    if TARGET.exists() and md5sum(TARGET) == MD5:
        print(f"Already downloaded: {TARGET}")
        return TARGET

    TARGET.parent.mkdir(parents=True, exist_ok=True)
    partial = TARGET.with_suffix(".xes.part")
    with urllib.request.urlopen(URL) as response, partial.open("wb") as out:
        total = int(response.headers.get("Content-Length", 0))
        done = 0
        while block := response.read(CHUNK):
            out.write(block)
            done += len(block)
            if total:
                print(f"\r{done / 1e6:7.1f} / {total / 1e6:.1f} MB", end="", flush=True)
    print()

    actual = md5sum(partial)
    if actual != MD5:
        partial.unlink()
        sys.exit(f"MD5 mismatch: expected {MD5}, got {actual}")
    partial.replace(TARGET)
    print(f"Saved {TARGET}")
    return TARGET


if __name__ == "__main__":
    download()
