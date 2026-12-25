"""Shared helpers for the unittest suite."""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
PROJECT_ROOT = REPO_ROOT / "bridge-crossing"
TRAJECTORY_DIR = REPO_ROOT / "trajectory"

for _path in (str(PROJECT_ROOT), str(REPO_ROOT)):
    if _path not in sys.path:
        sys.path.insert(0, _path)


def git(*args: str) -> subprocess.CompletedProcess:
    return subprocess.run(
        ["git", *args], cwd=REPO_ROOT, capture_output=True, text=True
    )


def git_commit_exists(sha: str) -> bool:
    return git("cat-file", "-e", f"{sha}^{{commit}}").returncode == 0


def git_subject(sha: str) -> str:
    return git("show", "-s", "--format=%s", sha).stdout.strip()


def git_changed_files(sha: str) -> list[str]:
    output = git("show", "--name-only", "--format=", sha).stdout
    return [line.strip() for line in output.splitlines() if line.strip()]


def git_commit_file_exists(sha: str, path: str) -> bool:
    return git("cat-file", "-e", f"{sha}:{path}").returncode == 0
