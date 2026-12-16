"""List PDF revisions in a reference folder before a separate indexing job."""

import argparse
import hashlib
import json
from pathlib import Path


def snapshot(root):
    files = {}
    for path in sorted(root.rglob("*")):
        if path.suffix.lower() != ".pdf" or not path.is_file():
            continue
        if not path.resolve().is_relative_to(root):
            raise ValueError(f"PDF is outside the reference directory: {path.name}")
        with path.open("rb") as pdf:
            if b"%PDF-" not in pdf.read(1024):
                raise ValueError(f"Missing PDF header: {path.name}")
            pdf.seek(0)
            digest = hashlib.file_digest(pdf, "sha256").hexdigest()
        files[path.relative_to(root).as_posix()] = digest
    return files


def compare(current, previous):
    old_hashes = set(previous.values())
    by_hash = {}
    for path, digest in current.items():
        by_hash.setdefault(digest, []).append(path)
    return {
        "added": sorted(current.keys() - previous.keys()),
        "changed": sorted(path for path in current.keys() & previous.keys()
                          if current[path] != previous[path]),
        "removed": sorted(previous.keys() - current.keys()),
        "new_content": [paths[0] for digest, paths in by_hash.items() if digest not in old_hashes],
        "identical_copies": [paths for paths in by_hash.values() if len(paths) > 1],
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path)
    parser.add_argument("--previous", type=Path, help="JSON report from an earlier inventory")
    args = parser.parse_args()
    root = args.folder.resolve(strict=True)
    if not root.is_dir():
        parser.error("folder must be a directory")
    files = snapshot(root)
    previous = json.loads(args.previous.read_text(encoding="utf-8"))["files"] if args.previous else {}
    print(json.dumps({"files": files, **compare(files, previous)}, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
