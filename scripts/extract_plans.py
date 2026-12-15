#!/usr/bin/env python3
"""Extract slope maps listed in a skipri manifest: read plans on S3, call the vision model, write CSV.

The manifest comes from skipri (scripts/export_slope_map_manifest.py). Plans are downloaded to
data/maps/ (ignored by git) and checked against their SHA-256. Results go to a private, ignored
folder (data/working/exports/) as CSV ``;`` + UTF-8 BOM, the format used by SkiJo-3D.

Paid: at most --limit (default 3) new plans are sent to the model. Use --all for every pending plan.
Plans already extracted with the same model and prompt version (public records or cache) are reused.

    ./.venv/bin/python scripts/extract_plans.py --dry-run
    ./.venv/bin/python scripts/extract_plans.py --limit 3
    ./.venv/bin/python scripts/extract_plans.py --slug chamonix --all
"""

from __future__ import annotations

import argparse
import asyncio
import hashlib
import os
import sys
from pathlib import Path

import pandas as pd
from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
load_dotenv(ROOT / ".env")

from resort_slope_maps.slope_map_extraction import (  # noqa: E402
    PROMPT_VERSION,
    flatten_records,
    load_published_records,
    run_extractions,
)

DEFAULT_MANIFEST = ROOT / "data" / "working" / "slope_map_manifest.csv"
DEFAULT_OUTPUT_DIR = ROOT / "data" / "working" / "exports"
PUBLISHED_PATH = ROOT / "data" / "imported" / "extraction_records.jsonl"
MAPS_DIR = ROOT / "data" / "maps"
CACHE_DIR = ROOT / "data" / "cache"


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--manifest", type=Path, default=DEFAULT_MANIFEST)
    parser.add_argument("--output-dir", type=Path, default=DEFAULT_OUTPUT_DIR)
    parser.add_argument("--slug", action="append", default=[], help="Owner slug to keep (repeatable).")
    parser.add_argument("--model", default=os.getenv("OPENAI_MODEL", "gpt-6-luna"))
    parser.add_argument("--limit", type=int, default=3, help="Max new plans sent to the model (default: 3).")
    parser.add_argument("--all", action="store_true", help="No limit: extract every pending plan.")
    parser.add_argument("--force", action="store_true", help="Ignore cache and published records.")
    parser.add_argument("--no-ocr", action="store_true", help="Skip local Tesseract OCR.")
    parser.add_argument("--dry-run", action="store_true", help="Only count what would be extracted.")
    return parser.parse_args()


def read_manifest(path: Path, slugs: list[str]) -> pd.DataFrame:
    if not path.exists():
        raise SystemExit(f"Manifeste absent : {path}\nLe générer avec skipri/scripts/export_slope_map_manifest.py")
    manifest = pd.read_csv(path, sep=";", encoding="utf-8-sig", dtype=str)
    manifest = manifest.drop_duplicates("sha256")
    if slugs:
        manifest = manifest[manifest["owner_slug"].isin(slugs)]
    manifest = manifest.assign(
        source_key=manifest["owner_slug"],
        asset_name=manifest["sha256"] + manifest["s3_key"].str.extract(r"(\.\w+)$")[0],
    )
    manifest["file_path"] = manifest["asset_name"].map(lambda name: str(MAPS_DIR / name))
    manifest["file_exists"] = manifest["file_path"].map(lambda path: Path(path).is_file())
    return manifest.reset_index(drop=True)


def published_for(model: str, shas: set[str]) -> dict[str, dict]:
    return {
        record["sha256"]: record
        for record in load_published_records(PUBLISHED_PATH)
        if record.get("status") == "ok" and record["sha256"] in shas
        and record.get("model") == model and record.get("prompt_version") == PROMPT_VERSION
    }


def download(manifest: pd.DataFrame) -> pd.DataFrame:
    """Download the missing plans from S3 and keep only those whose SHA-256 matches."""
    import boto3

    session = boto3.Session(profile_name=os.getenv("AWS_PROFILE") or None,
                            region_name=os.getenv("AWS_REGION", "eu-central-1"))
    s3 = session.client("s3")
    MAPS_DIR.mkdir(parents=True, exist_ok=True)
    for index, row in manifest[~manifest["file_exists"]].iterrows():
        try:
            payload = s3.get_object(Bucket=row["s3_bucket"], Key=row["s3_key"])["Body"].read()
        except Exception as error:  # noqa: BLE001 - report and continue
            print(f"  S3 {row['s3_key']}: {type(error).__name__}", file=sys.stderr)
            continue
        if hashlib.sha256(payload).hexdigest() != row["sha256"]:
            print(f"  S3 {row['s3_key']}: SHA-256 différent, plan ignoré", file=sys.stderr)
            continue
        Path(row["file_path"]).write_bytes(payload)
        manifest.loc[index, "file_exists"] = True
    return manifest


def write_csv(frame: pd.DataFrame, path: Path) -> None:
    frame.to_csv(path, sep=";", index=False, encoding="utf-8-sig")


def export(records: list[dict], output_dir: Path) -> None:
    output_dir.mkdir(parents=True, exist_ok=True)
    for name, frame in flatten_records(records).items():
        write_csv(frame, output_dir / f"{name}.csv")
    rows = []
    for record in records:
        extraction = record.get("extraction") or {}
        metadata = record["map"]
        rows.append({
            "plan_sha256": record["sha256"], "map_id": metadata.get("map_id"),
            "owner_kind": metadata.get("owner_kind"), "owner_slug": metadata.get("owner_slug"),
            "model": record.get("model"), "prompt_version": record.get("prompt_version"),
            "extracted_at": record.get("extracted_at"), "status": record.get("status"),
            "confidence": extraction.get("confidence"), "map_scope": extraction.get("map_scope"),
            "warnings": " | ".join(extraction.get("warnings") or []),
        })
    write_csv(pd.DataFrame(rows), output_dir / "extractions.csv")


async def main() -> None:
    args = parse_args()
    manifest = read_manifest(args.manifest, args.slug)
    done = {} if args.force else published_for(args.model, set(manifest["sha256"]))
    pending = manifest[~manifest["sha256"].isin(done)]
    limit = None if args.all else args.limit
    batch = pending.head(limit) if limit else pending
    print(f"{len(manifest)} plans au manifeste, {len(done)} déjà extraits ({args.model}, prompt v{PROMPT_VERSION}), "
          f"{len(pending)} à extraire, {len(batch)} dans ce lancement.")
    if args.dry_run or batch.empty and not done:
        return

    records = [
        {**record, "map": {**record["map"], "map_id": manifest.set_index("sha256").at[sha, "map_id"]}}
        for sha, record in done.items()
    ]
    if not batch.empty:
        batch = download(batch.copy())
        records += await run_extractions(
            batch, model=args.model, cache_dir=CACHE_DIR, use_local_ocr=not args.no_ocr, force=args.force,
        )
    failed = [record for record in records if record.get("status") != "ok"]
    export([record for record in records if record.get("status") == "ok"], args.output_dir)
    print(f"{len(records) - len(failed)} plans écrits dans {args.output_dir}; {len(failed)} en erreur.")
    for record in failed:
        print(f"  {record['map'].get('owner_slug')}: {record.get('error')}", file=sys.stderr)


if __name__ == "__main__":
    asyncio.run(main())
