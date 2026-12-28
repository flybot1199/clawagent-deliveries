#!/usr/bin/env python3
"""versioning.py — content-addressed version_sha for CHANGELOG entries.

The repository history was flattened into a single baseline commit, so each
CHANGELOG row carries a self-verifying version_sha:
    sha256("version|date|author|summary|file1;file2;...")[:12]
A review record referencing (version_sha, scene_name) therefore resolves to
exactly one row of tower-defense/CHANGELOG.md.

CLI:
  python3 scripts/versioning.py verify   # verify every row + version.json
  python3 scripts/versioning.py seal     # recompute version_sha column + version.json
"""

from __future__ import annotations

import hashlib
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CHANGELOG = ROOT / "tower-defense" / "CHANGELOG.md"
VERSION_JSON = ROOT / "tower-defense" / "version.json"

COLUMNS = ["version", "date", "author", "version_sha", "summary", "files"]


def entry_sha(version: str, date: str, author: str, summary: str, files: list[str]) -> str:
    canonical = "|".join([version, date, author, summary, ";".join(files)])
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()[:12]


def parse_changelog(path: Path = CHANGELOG) -> list[dict]:
    rows = []
    for line in path.read_text(encoding="utf-8").splitlines():
        stripped = line.strip()
        if not stripped.startswith("|"):
            continue
        cells = [c.strip() for c in stripped.strip("|").split("|")]
        if not cells or not re.match(r"^v\d+\.\d+\.\d+$", cells[0]):
            continue
        if len(cells) != len(COLUMNS):
            raise ValueError(f"Malformed changelog row: {line}")
        row = dict(zip(COLUMNS, cells))
        row["files_list"] = [f.strip() for f in row["files"].split(";") if f.strip()]
        rows.append(row)
    return rows


def verify(path: Path = CHANGELOG) -> tuple[bool, list[str], list[dict]]:
    errors: list[str] = []
    try:
        rows = parse_changelog(path)
    except Exception as exc:  # noqa: BLE001
        return False, [str(exc)], []
    if len(rows) != 10:
        errors.append(f"expected 10 changelog entries, got {len(rows)}")
    seen_versions = set()
    for row in rows:
        expected = entry_sha(row["version"], row["date"], row["author"], row["summary"], row["files_list"])
        if row["version_sha"] != expected:
            errors.append(f"{row['version']}: version_sha {row['version_sha']} != {expected}")
        if row["version"] in seen_versions:
            errors.append(f"duplicate version {row['version']}")
        seen_versions.add(row["version"])
        for rel in row["files_list"]:
            # Files are relative to tower-defense/ except tests/ and scripts/ which are repo-root paths.
            candidate = ROOT / "tower-defense" / rel
            if not candidate.exists() and not (ROOT / rel).exists():
                errors.append(f"{row['version']}: listed file missing: {rel}")
    if rows:
        latest = rows[-1]
        if VERSION_JSON.exists():
            data = json.loads(VERSION_JSON.read_text(encoding="utf-8"))
            if data.get("version_sha") != latest["version_sha"] or data.get("version") != latest["version"]:
                errors.append("version.json does not match latest CHANGELOG row")
        else:
            errors.append("version.json missing")
    return len(errors) == 0, errors, rows


def seal(path: Path = CHANGELOG) -> list[dict]:
    rows = parse_changelog(path)
    new_lines = []
    table_rows = iter(rows)
    for line in path.read_text(encoding="utf-8").splitlines():
        stripped = line.strip()
        if stripped.startswith("|"):
            cells_check = [c.strip() for c in stripped.strip("|").split("|")]
            is_entry = bool(cells_check) and bool(re.match(r"^v\d+\.\d+\.\d+$", cells_check[0]))
        else:
            is_entry = False
        if is_entry:
            row = next(table_rows)
            sha = entry_sha(row["version"], row["date"], row["author"], row["summary"], row["files_list"])
            cells = [row[c] for c in COLUMNS]
            cells[3] = sha
            new_lines.append("| " + " | ".join(cells) + " |")
        else:
            new_lines.append(line)
    path.write_text("\n".join(new_lines) + "\n", encoding="utf-8")
    rows = parse_changelog(path)
    latest = rows[-1]
    VERSION_JSON.write_text(
        json.dumps(
            {
                "version": latest["version"],
                "version_sha": latest["version_sha"],
                "source": "tower-defense/CHANGELOG.md",
            },
            ensure_ascii=False,
            indent=2,
        )
        + "\n",
        encoding="utf-8",
    )
    return rows


def main(argv: list[str]) -> int:
    cmd = argv[1] if len(argv) > 1 else "verify"
    if cmd == "seal":
        rows = seal()
        print(f"sealed entries={len(rows)} latest={rows[-1]['version']} version_sha={rows[-1]['version_sha']}")
        return 0
    ok, errors, rows = verify()
    for err in errors:
        print("ERROR:", err)
    if not ok:
        return 1
    print(f"OK changelog_entries={len(rows)} latest={rows[-1]['version']} version_sha={rows[-1]['version_sha']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
