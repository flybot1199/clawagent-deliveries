#!/usr/bin/env python3
"""verify_sources.py — validate tower-defense/SOURCES.md (acceptance #4).

Checks:
  - every distributed row has source, author, copyright, license;
  - every distributed row grants AI training / evaluation / rewrite (yes);
  - every file under tower-defense/assets/ is registered exactly once and is
    marked self-made (自研) with license proprietary;
  - every distributed path exists;
  - no credential-like secrets or private-key blocks in the manifest.

Run: python3 scripts/verify_sources.py
"""

from __future__ import annotations

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DEFAULT_PATH = ROOT / "tower-defense" / "SOURCES.md"
ASSETS_DIR = ROOT / "tower-defense" / "assets"

REQUIRED_COLUMNS = [
    "asset_id", "path", "type", "source", "author", "copyright",
    "license", "ai_training", "ai_eval", "rewrite", "distributed",
]
SECRET_PATTERNS = [
    r"sk-[A-Za-z0-9]{16,}",
    r"AKIA[0-9A-Z]{16}",
    r"-----BEGIN [A-Z ]*PRIVATE KEY-----",
    r"(?i)password\s*=",
    r"(?i)api[_-]?key\s*=",
]


def parse_table(path: Path = DEFAULT_PATH) -> tuple[list[dict], list[str]]:
    errors: list[str] = []
    rows: list[dict] = []
    lines = path.read_text(encoding="utf-8").splitlines()
    header = None
    for line in lines:
        stripped = line.strip()
        if not stripped.startswith("|"):
            continue
        cells = [c.strip() for c in stripped.strip("|").split("|")]
        if header is None:
            if "asset_id" in cells:
                header = cells
            continue
        if all(set(c) <= {"-", ":"} for c in cells):
            continue
        if len(cells) != len(header):
            errors.append(f"row has {len(cells)} cells, expected {len(header)}: {stripped[:60]}")
            continue
        rows.append(dict(zip(header, cells)))
    if header is None:
        errors.append("table header with asset_id not found")
    else:
        missing_cols = [c for c in REQUIRED_COLUMNS if c not in header]
        if missing_cols:
            errors.append("missing columns: " + ",".join(missing_cols))
    return rows, errors


def verify_sources(path: Path = DEFAULT_PATH) -> tuple[dict, list[str]]:
    errors: list[str] = []
    if not path.exists():
        return {}, [f"missing file: {path}"]
    text = path.read_text(encoding="utf-8")
    for pattern in SECRET_PATTERNS:
        if re.search(pattern, text):
            errors.append(f"forbidden secret-like pattern found: {pattern}")
    rows, parse_errors = parse_table(path)
    errors.extend(parse_errors)

    assets_on_disk = {p.name for p in ASSETS_DIR.iterdir() if p.is_file()} if ASSETS_DIR.exists() else set()
    registered_assets: list[str] = []
    distributed_rows = 0
    proprietary_assets = 0
    tools = 0
    for row in rows:
        if not row.get("asset_id"):
            errors.append("row missing asset_id")
            continue
        distributed = row.get("distributed", "").lower()
        row_type = row.get("type", "").lower()
        if distributed == "yes":
            distributed_rows += 1
            for col in ("source", "author", "copyright", "license"):
                if not row.get(col) or row.get(col) in {"-", "n/a"}:
                    errors.append(f"{row['asset_id']}: missing {col}")
            for col in ("ai_training", "ai_eval", "rewrite"):
                if row.get(col, "").lower() != "yes":
                    errors.append(f"{row['asset_id']}: {col} must be yes")
            for token in [p.strip() for p in row.get("path", "").split(";") if p.strip()]:
                if token == "-":
                    errors.append(f"{row['asset_id']}: distributed row has placeholder path")
                    continue
                candidate = ROOT / token
                if not candidate.exists():
                    errors.append(f"{row['asset_id']}: path missing: {token}")
            if row_type in {"png", "wav", "svg"}:
                if "proprietary" not in row.get("license", "").lower():
                    errors.append(f"{row['asset_id']}: self-made asset must use license proprietary")
                if "自研" not in row.get("source", ""):
                    errors.append(f"{row['asset_id']}: self-made asset source must state 自研")
                if "外部下载" not in row.get("source", ""):
                    errors.append(f"{row['asset_id']}: self-made asset source should state no external download")
                proprietary_assets += 1
            if row_type in {"png", "wav", "svg"}:
                registered_assets.extend(
                    (ROOT / p.strip()).name for p in row.get("path", "").split(";") if p.strip()
                )
        elif distributed == "no":
            tools += 1
            if not row.get("license") or row.get("license") in {"-", ""}:
                errors.append(f"{row['asset_id']}: tool row missing license")
        else:
            errors.append(f"{row['asset_id']}: distributed must be yes/no, got {distributed!r}")

    missing_assets = sorted(assets_on_disk - set(registered_assets))
    extra_assets = sorted(set(registered_assets) - assets_on_disk)
    if missing_assets:
        errors.append("assets on disk not registered: " + ",".join(missing_assets))
    if extra_assets:
        errors.append("registered assets missing on disk: " + ",".join(extra_assets))
    if len(registered_assets) != len(set(registered_assets)):
        errors.append("duplicate asset registration")

    summary = {
        "rows": len(rows),
        "distributed_rows": distributed_rows,
        "assets_on_disk": len(assets_on_disk),
        "assets_registered": len(set(registered_assets)),
        "proprietary_assets": proprietary_assets,
        "tools": tools,
    }
    return summary, errors


def main() -> int:
    summary, errors = verify_sources()
    if errors:
        for err in errors:
            print("ERROR:", err)
        return 1
    print(
        "OK distributed_rows={distributed_rows} assets_registered={assets_registered}/{assets_on_disk} "
        "proprietary_assets={proprietary_assets} tools={tools} coverage_ai_train_eval_rewrite=yes".format(**summary)
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
