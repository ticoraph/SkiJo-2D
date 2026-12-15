#!/usr/bin/env python3
"""Build the static showcase site (dist/) from the versioned extraction results.

Reads data/imported/extraction_records.jsonl and data/outputs/lift_comparison.csv only:
no network, no API key, no map image (plans are linked by their source URL).
"""

from __future__ import annotations

import argparse
import csv
import json
import shutil
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
WEB_DIR = ROOT / "web"
LIFT_FIELDS = ("comparison_status", "match_score", "map_lift_name", "map_lift_type",
               "db_lift_name", "db_lift_type", "type_match", "a_revoir", "review_reason")


def has_email(value: object) -> bool:
    return "@" in json.dumps(value, ensure_ascii=False)


def clean_lift(row: dict) -> dict:
    item = {key: row[key] for key in LIFT_FIELDS}
    item["match_score"] = float(row["match_score"]) if row["match_score"] else None
    return item


def build_plan(record: dict, lifts: list[dict]) -> dict:
    meta, extraction = record["map"], record["extraction"]
    url = meta.get("source_url") or ""
    infos = [i for i in extraction.get("other_information") or [] if not has_email(i)]
    matched = sum(1 for r in lifts if r["comparison_status"] == "matched")
    return {
        "sha256": record["sha256"],
        "title": extraction.get("plan_title") or meta.get("title") or meta.get("slug"),
        "owner": meta.get("owner_name"),
        "source": meta.get("source"),
        "source_url": url if url.startswith("http") else None,
        "map_scope": extraction.get("map_scope"),
        "confidence": extraction.get("confidence"),
        "model": record.get("model"),
        "prompt_version": record.get("prompt_version"),
        "extracted_at": record.get("extracted_at"),
        "warnings": extraction.get("warnings") or [],
        "slopes": extraction.get("slopes") or [],
        "lifts": extraction.get("lifts") or [],
        "legend": extraction.get("legend") or [],
        "activities": extraction.get("activities") or [],
        "information": infos,
        "comparison": [clean_lift(r) for r in lifts],
        "matched": matched,
        "to_review": sum(1 for r in lifts if r["a_revoir"] == "True"),
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=ROOT / "dist")
    args = parser.parse_args()

    by_plan: dict[str, list[dict]] = defaultdict(list)
    with (ROOT / "data" / "outputs" / "lift_comparison.csv").open(encoding="utf-8") as handle:
        for row in csv.DictReader(handle):
            by_plan[row["plan_sha256"]].append(row)

    records = [json.loads(line) for line in
               (ROOT / "data" / "imported" / "extraction_records.jsonl").read_text("utf-8").splitlines()
               if line.strip()]
    plans = [build_plan(r, by_plan.get(r["sha256"], [])) for r in records if r["status"] == "ok"]
    plans.sort(key=lambda p: (p["title"] or "").casefold())

    data_dir = args.output / "data"  # dist/.vercel (project link) is kept
    shutil.rmtree(data_dir, ignore_errors=True)
    data_dir.mkdir(parents=True)
    dump = lambda obj: json.dumps(obj, ensure_ascii=False, separators=(",", ":"))
    for plan in plans:
        (data_dir / f"{plan['sha256']}.json").write_text(dump(plan), encoding="utf-8")
    index = [{key: p[key] for key in ("sha256", "title", "owner", "source", "map_scope",
                                      "confidence", "matched", "to_review")}
             | {"slopes": len(p["slopes"]), "lifts": len(p["lifts"])} for p in plans]
    (data_dir / "index.json").write_text(dump(index), encoding="utf-8")
    shutil.copyfile(WEB_DIR / "index.html", args.output / "index.html")
    print(f"{len(plans)} plans dans {args.output}")


if __name__ == "__main__":
    main()
