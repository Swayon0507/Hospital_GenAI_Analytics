"""Download the CMS CSVs and reference documents.

Each dataset ID is resolved to its current CSV through the CMS metastore API,
so the script keeps working when CMS refreshes a file under a new URL.

    python -m hpa.download            # datasets + documents
    python -m hpa.download --docs     # documents only
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path

import requests

from . import config

TIMEOUT = 120


def resolve_csv_url(dataset_id: str) -> str:
    url = config.datasets()["metastore_url"].format(id=dataset_id)
    resp = requests.get(url, params={"show-reference-ids": "false"}, timeout=TIMEOUT)
    resp.raise_for_status()
    meta = resp.json()
    for dist in meta.get("distribution", []):
        dl = dist.get("downloadURL") or dist.get("data", {}).get("downloadURL")
        if dl and dl.lower().endswith(".csv"):
            return dl
    raise RuntimeError(f"No CSV distribution found for dataset {dataset_id}")


def fetch(url: str, dest: Path) -> str:
    dest.parent.mkdir(parents=True, exist_ok=True)
    sha = hashlib.sha256()
    with requests.get(url, stream=True, timeout=TIMEOUT) as r:
        r.raise_for_status()
        with open(dest, "wb") as f:
            for chunk in r.iter_content(chunk_size=1 << 20):
                f.write(chunk)
                sha.update(chunk)
    return sha.hexdigest()


def download_datasets() -> dict:
    manifest = {}
    for key, ds in config.datasets()["datasets"].items():
        url = resolve_csv_url(ds["id"])
        dest = config.RAW_DIR / ds["file"]
        print(f"[{key}] {ds['title']}\n    {url}")
        manifest[key] = {"id": ds["id"], "url": url, "file": ds["file"], "sha256": fetch(url, dest)}
    (config.RAW_DIR / "manifest.json").write_text(json.dumps(manifest, indent=2))
    return manifest


def download_documents() -> None:
    for doc in config.datasets().get("documents", []):
        dest = config.DOCS_DIR / doc["file"]
        print(f"[doc] {doc['name']}\n    {doc['url']}")
        fetch(doc["url"], dest)


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--docs", action="store_true", help="download reference documents only")
    args = p.parse_args(argv)
    if not args.docs:
        download_datasets()
    download_documents()
    print("Done.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
