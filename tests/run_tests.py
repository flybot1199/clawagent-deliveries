#!/usr/bin/env python3
"""Zero-dependency fallback test runner (mirrors pytest node ids).

Usage: python3 -m tests.run_tests -v
Prints `tests.test_acceptance::test_xxx ... ok|FAILED|SKIPPED`.
"""
from __future__ import annotations

import importlib
import sys
import traceback
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))


def main() -> int:
    verbose = "-v" in sys.argv
    modules = ["tests.test_acceptance"]
    passed = failed = skipped = 0
    for mod_name in modules:
        mod = importlib.import_module(mod_name)
        for name in sorted(n for n in dir(mod) if n.startswith("test_")):
            fn = getattr(mod, name)
            if not callable(fn):
                continue
            try:
                fn()
            except unittest.SkipTest as exc:
                skipped += 1
                if verbose:
                    print(f"{mod_name}::{name} ... SKIPPED ({exc})")
            except Exception:  # noqa: BLE001
                failed += 1
                print(f"{mod_name}::{name} ... FAILED")
                traceback.print_exc()
            else:
                passed += 1
                if verbose:
                    print(f"{mod_name}::{name} ... ok")
    print(f"{passed} passed, {failed} failed, {skipped} skipped")
    return 0 if failed == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
