"""Build a review queue from local atlas captions and corresponding image assets."""
import argparse
import json
from pathlib import Path, PureWindowsPath


def draft_rows(captions, images=None):
    with Path(captions).open(encoding="utf-8-sig") as stream:
        for i, line in enumerate(stream, start=1):
            if not line.strip():
                continue
            row = json.loads(line)
            meta = row.get("metadata") or {}
            if meta.get("engine") != "vision_caption" or not meta.get("image_path"):
                continue
            image = PureWindowsPath(meta["image_path"]).name
            hint = row.get("page_content", "").partition("VISUAL_DESC:")[2].strip("* \n")
            if not hint:
                continue
            yield {
                "id": f"atlas-{i:04}",
                "image": image,
                "image_available": (Path(images) / image).is_file() if images else None,
                "source": str(meta.get("source") or ""),
                "page": str(meta.get("page") or ""),
                "figure": str(meta.get("visuals") or ""),
                "specimen": "unknown",
                "caption_draft": hint[:1400],
                "observations": {},
                "reviewed": False,
            }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("captions", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--images", type=Path)
    args = parser.parse_args()
    rows = list(draft_rows(args.captions, args.images))
    if not rows:
        parser.error("No atlas caption records with image identifiers were found")
    with args.output.open("x", encoding="utf-8") as stream:
        for row in rows:
            stream.write(json.dumps(row, ensure_ascii=False) + "\n")
    print("Review rows", len(rows), "unique filenames", len({r["image"] for r in rows}))


if __name__ == "__main__":
    main()
