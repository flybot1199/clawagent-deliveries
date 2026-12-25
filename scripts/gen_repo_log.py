#!/usr/bin/env python3
"""Generate ``repo-log.md`` from the real git history of this delivery branch.

Takes the first ``--count`` commits after the repository baseline commit
(``初始化交付仓库 README``) so the generated file is idempotent even when
later delivery-packaging commits exist.
"""

from __future__ import annotations

import argparse
import subprocess
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
BASELINE_MARKER = "初始化交付仓库 README"
LISTED_FILES_LIMIT = 6


def git(*args: str) -> str:
    return subprocess.run(
        ["git", *args], cwd=REPO_ROOT, capture_output=True, text=True, check=True
    ).stdout


def find_baseline() -> str:
    output = git("log", "--reverse", "--format=%H%x1f%s", "HEAD")
    for line in output.splitlines():
        sha, _, subject = line.partition("\x1f")
        if BASELINE_MARKER in subject:
            return sha
    raise SystemExit("baseline commit not found")


def collect(count: int) -> list[dict]:
    baseline = find_baseline()
    output = git("log", "--reverse", "--format=%H%x1f%aI%x1f%an%x1f%s", f"{baseline}..HEAD")
    entries: list[dict] = []
    for line in output.splitlines():
        if not line.strip():
            continue
        sha, date, author, subject = line.split("\x1f", 3)
        files = [
            item.strip()
            for item in git("show", "--name-only", "--format=", sha).splitlines()
            if item.strip()
        ]
        entries.append({"sha": sha, "date": date, "author": author, "subject": subject, "files": files})
    if len(entries) < count:
        raise SystemExit(f"only {len(entries)} commits after baseline, need {count}")
    return entries[:count]


def render(entries: list[dict]) -> str:
    lines = [
        "# 版本历史（repo-log.md）",
        "",
        "本文件由 `python3 scripts/gen_repo_log.py` 依据当前分支的真实 git 历史生成：",
        f"取基线提交（{BASELINE_MARKER}）之后的前 {len(entries)} 条工程提交；SHA、日期、作者、摘要与改动文件",
        "均可用 `git show <sha>` 逐条复核。",
        "",
    ]
    for index, entry in enumerate(entries, start=1):
        files = entry["files"]
        listed = ", ".join(f"`{path}`" for path in files[:LISTED_FILES_LIMIT])
        if len(files) > LISTED_FILES_LIMIT:
            listed += f", ...（完整列表：git show --name-only {entry['sha'][:7]}）"
        lines.extend(
            [
                f"## {index}. {entry['sha']}",
                f"- 日期: {entry['date']}",
                f"- 作者: {entry['author']}",
                f"- 改动摘要: {entry['subject']}",
                f"- 改动文件 ({len(files)}): {listed}",
                "",
            ]
        )
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--count", type=int, default=8)
    parser.add_argument("--out", default=str(REPO_ROOT / "repo-log.md"))
    args = parser.parse_args(argv)
    entries = collect(args.count)
    out = Path(args.out)
    out.write_text(render(entries), encoding="utf-8")
    print(f"wrote {out.relative_to(REPO_ROOT)} ({len(entries)} commits)")
    for index, entry in enumerate(entries, start=1):
        print(f"  {index}. {entry['sha'][:7]} {entry['subject']} [{len(entry['files'])} files]")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
