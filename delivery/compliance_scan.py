"""Static compliance scan for secrets, PII and build-machine absolute paths."""

from __future__ import annotations

import json
import re
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent

TEXT_SUFFIXES = {".py", ".json", ".jsonl", ".md", ".txt", ".svg", ".html", ".jsonld"}

SECRET_PATTERNS = {
    "aws_access_key": re.compile(r"AKIA[0-9A-Z]{16}"),
    "private_key": re.compile(r"-----BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY-----"),
    "github_token": re.compile(r"\bgh[pousr]_[A-Za-z0-9]{20,}\b"),
    "api_token_sk": re.compile(r"\bsk-[A-Za-z0-9]{20,}\b"),
    "password_assignment": re.compile(r"(?i)password\s*[:=]\s*['\"]?[^\s'\"]+"),
}

PII_PATTERNS = {
    "email": re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b"),
    "cn_id_card": re.compile(r"(?<!\d)\d{17}[\dXx](?!\d)"),
    "cn_phone": re.compile(r"(?<!\d)1[3-9]\d{9}(?!\d)"),
}

ABS_PATH_PATTERN = re.compile(r"/(?:tmp|home|Users)/[A-Za-z0-9._-]+")
HEX_TOKEN_PATTERN = re.compile(r"[0-9a-f]{32,}")

DEFAULT_SCAN_ROOTS = [
    "delivery/16753",
    "delivery/catalog",
    "game",
    "config",
    "viewer",
    "schemas",
]
DOC_SCAN_ROOTS = ["docs"]


def _iter_text_files(root):
    root = Path(root)
    files = []
    if root.is_file():
        files.append(root)
    elif root.is_dir():
        for path in sorted(root.rglob("*")):
            if path.is_file() and path.suffix.lower() in TEXT_SUFFIXES:
                files.append(path)
    return files


def scan_text(text, rel_path=""):
    findings = []
    for rule, pattern in SECRET_PATTERNS.items():
        for match in pattern.finditer(text):
            findings.append({"file": rel_path, "rule": rule, "match": match.group(0)[:24]})
    cleaned = HEX_TOKEN_PATTERN.sub("", text)
    for rule, pattern in PII_PATTERNS.items():
        for match in pattern.finditer(cleaned):
            findings.append({"file": rel_path, "rule": rule, "match": match.group(0)[:24]})
    for match in ABS_PATH_PATTERN.finditer(text):
        findings.append({"file": rel_path, "rule": "absolute_path", "match": match.group(0)})
    return findings


def scan_paths(roots=None, repo_root=None):
    repo_root = Path(repo_root) if repo_root else REPO_ROOT
    roots = DEFAULT_SCAN_ROOTS + DOC_SCAN_ROOTS if roots is None else roots
    findings = []
    scanned = 0
    for rel_root in roots:
        target = repo_root / rel_root
        if not target.exists():
            continue
        for path in _iter_text_files(target):
            rel = path.relative_to(repo_root).as_posix()
            text = path.read_text(encoding="utf-8", errors="replace")
            scanned = scanned + 1
            findings.extend(scan_text(text, rel))
    return {"ok": not findings, "files_scanned": scanned, "findings": findings}


def main():
    print(json.dumps(scan_paths(), ensure_ascii=False, sort_keys=True, indent=2))


if __name__ == "__main__":
    main()
