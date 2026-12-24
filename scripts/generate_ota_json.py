#!/usr/bin/env python3
"""Generate Evolution X Updater JSON metadata from a built OTA zip."""
import argparse
import hashlib
import json
import zipfile
from pathlib import Path


def read_ota_metadata(zip_path: Path) -> dict[str, str]:
    meta: dict[str, str] = {}
    with zipfile.ZipFile(zip_path) as zf:
        raw = zf.read("META-INF/com/android/metadata").decode("utf-8")
    for line in raw.splitlines():
        if "=" in line:
            k, v = line.split("=", 1)
            meta[k.strip()] = v.strip()
    return meta


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--zip", type=Path, required=True, help="Path to OTA .zip")
    p.add_argument("--download-url", required=True, help="Public download URL")
    p.add_argument("--version", required=True, help="Evolution X version, e.g. 12.5")
    p.add_argument("--build-type", default="Unofficial", help="Official or Unofficial")
    p.add_argument("--maintainer", default="emeraldhos3")
    p.add_argument("--out", type=Path, required=True, help="Output JSON path")
    p.add_argument("--incremental-from", default="", help="pre-build-incremental if incremental")
    args = p.parse_args()

    meta = read_ota_metadata(args.zip)
    timestamp = int(meta.get("post-timestamp", "0"))
    size = args.zip.stat().st_size
    digest = sha256_file(args.zip)

    entry = {
        "maintainer": args.maintainer,
        "currently_maintained": True,
        "oem": "Xiaomi",
        "device": "emerald",
        "filename": args.zip.name,
        "download": args.download_url,
        "timestamp": timestamp,
        "md5": "",
        "sha256": digest,
        "size": size,
        "version": args.version,
        "buildtype": args.build_type,
        "forum": "",
        "gapps": "",
        "firmware": "",
        "modem": "",
        "bootloader": "",
        "recovery": "",
        "paypal": "",
        "dt": "https://github.com/emeraldhos3/device_xiaomi_emerald",
        "common-dt": "",
        "kernel": "https://github.com/emeraldhos3/kernel_xiaomi_emerald",
    }
    if args.incremental_from:
        entry["incremental_from"] = args.incremental_from

    # Evolution X Updater expects {"response": [...]}
    # Also keep compatibility fields (url/id/datetime/romtype) alongside full metadata.
    entry.setdefault("url", args.download_url)
    entry.setdefault("id", digest)
    entry.setdefault("datetime", timestamp)
    entry.setdefault("romtype", args.build_type)

    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps({"response": [entry]}, indent=2) + "\n", encoding="utf-8")
    print(f"Wrote {args.out} ({args.zip.name}, {size} bytes, sha256={digest[:16]}...)")


if __name__ == "__main__":
    main()
