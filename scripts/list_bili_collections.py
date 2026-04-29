#!/usr/bin/env python3
import argparse
import json
from pathlib import Path

from bili_collection_utils import DEFAULT_MID, collection_dir_name, fetch_all_seasons


def main() -> None:
    parser = argparse.ArgumentParser(description="List all Bilibili collection seasons for a creator.")
    parser.add_argument("--mid", type=int, default=DEFAULT_MID)
    parser.add_argument(
        "--output",
        default="outputs/bili_collections_manifest.json",
        help="Where to save the manifest JSON.",
    )
    args = parser.parse_args()

    seasons = fetch_all_seasons(args.mid)
    manifest = {
        "mid": args.mid,
        "collection_count": len(seasons),
        "video_count": sum(int((season["meta"].get("total") or 0)) for season in seasons),
        "collections": [],
    }

    for index, season in enumerate(seasons, start=1):
        meta = season["meta"]
        manifest["collections"].append(
            {
                "index": index,
                "season_id": meta["season_id"],
                "title": meta.get("title"),
                "name": meta.get("name"),
                "total": meta.get("total"),
                "ptime": meta.get("ptime"),
                "cover": meta.get("cover"),
                "output_dir_name": collection_dir_name(meta),
            }
        )

    output_path = Path(args.output)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")

    print(f"Saved {output_path.resolve()}")
    print(f"Collections: {manifest['collection_count']}  Videos: {manifest['video_count']}")
    for item in manifest["collections"]:
        print(
            f"{item['index']:02d}\tseason_id={item['season_id']}\t"
            f"total={item['total']}\ttitle={item['title']}"
        )


if __name__ == "__main__":
    main()
