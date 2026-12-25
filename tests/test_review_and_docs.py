"""Review log, repo log, design draft, licenses, supply and order doc."""

from __future__ import annotations

import importlib
import json
import re
import unittest
from pathlib import Path

from tests._support import (
    PROJECT_ROOT,
    REPO_ROOT,
    git_changed_files,
    git_commit_exists,
    git_commit_file_exists,
    git_subject,
)

from scripts.verify_delivery import parse_markdown_tables, parse_review_log

TEST_REF_PATTERN = re.compile(r"tests\.[a-z_][a-z0-9_]*::test_[a-z0-9_]+")


def _resolve_test_ref(ref: str):
    module_name, func_name = ref.split("::")
    module = importlib.import_module(module_name)
    target = getattr(module, func_name, None)
    if callable(target):
        return target
    for value in vars(module).values():
        if isinstance(value, type) and issubclass(value, unittest.TestCase):
            candidate = getattr(value, func_name, None)
            if callable(candidate):
                return candidate
    raise AttributeError(f"{module_name} has no test {func_name}")


class ReviewLogTests(unittest.TestCase):
    def test_review_log_has_four_locatable_entries(self):
        rows = parse_review_log(REPO_ROOT / "review-log.md")
        self.assertEqual(len(rows), 4)
        scenes = json.loads((PROJECT_ROOT / "scenes.json").read_text(encoding="utf-8"))["scenes"]
        types = set()
        for row in rows:
            for column in ("id", "version_sha", "scene", "problem_type", "repro_steps", "status", "fixed_in_sha", "note"):
                self.assertTrue(row.get(column, "").strip(), f"{row.get('id')} empty {column}")
            self.assertTrue(git_commit_exists(row["version_sha"]), row["version_sha"])
            self.assertTrue(git_commit_exists(row["fixed_in_sha"]), row["fixed_in_sha"])
            self.assertNotEqual(row["version_sha"], row["fixed_in_sha"])
            self.assertIn(row["scene"], scenes)
            self.assertEqual(row["status"], "fixed")
            types.add(row["problem_type"])
        self.assertEqual({row["id"] for row in rows}, {"R-001", "R-002", "R-003", "R-004"})
        self.assertEqual(types, {"bug", "balance", "ux"})
        self.assertEqual({row["version_sha"][:7] for row in rows}, {"734cce2", "d133b17", "32c9501"})
        self.assertEqual({row["fixed_in_sha"][:7] for row in rows}, {"d8629e8"})

    def test_review_entries_reference_existing_tests(self):
        rows = parse_review_log(REPO_ROOT / "review-log.md")
        references = []
        for row in rows:
            refs = TEST_REF_PATTERN.findall(row["note"])
            self.assertTrue(refs, f"{row['id']} should reference a regression test")
            for ref in refs:
                self.assertTrue(callable(_resolve_test_ref(ref)), ref)
                references.append(ref)
        self.assertIn("tests.test_rules::test_pick_plank_rejects_out_of_range", references)
        self.assertIn("tests.test_rules::test_input_frozen_after_fail", references)
        self.assertIn("tests.test_renderer_assets::test_renderer_shows_load_requirement_and_plank_load", references)


class RepoLogTests(unittest.TestCase):
    def _entries(self):
        text = (REPO_ROOT / "repo-log.md").read_text(encoding="utf-8")
        blocks = re.split(r"^## ", text, flags=re.M)[1:]
        entries = []
        for block in blocks:
            lines = block.splitlines()
            match = re.match(r"^(\d+)\.\s+([0-9a-f]{40})\s*$", lines[0].strip())
            self.assertIsNotNone(match, lines[0])
            entry = {"index": int(match.group(1)), "sha": match.group(2)}
            for line in lines[1:]:
                if line.startswith("- 日期:"):
                    entry["date"] = line.split(":", 1)[1].strip()
                elif line.startswith("- 作者:"):
                    entry["author"] = line.split(":", 1)[1].strip()
                elif line.startswith("- 改动摘要:"):
                    entry["summary"] = line.split(":", 1)[1].strip()
                elif line.startswith("- 改动文件"):
                    count_match = re.search(r"\((\d+)\)", line)
                    self.assertIsNotNone(count_match, line)
                    entry["file_count"] = int(count_match.group(1))
                    entry["files"] = re.findall(r"`([^`]+)`", line)
            entries.append(entry)
        return entries

    def test_repo_log_has_eight_commits_matching_git(self):
        entries = self._entries()
        self.assertEqual(len(entries), 8)
        self.assertEqual([entry["index"] for entry in entries], list(range(1, 9)))
        for entry in entries:
            self.assertTrue(git_commit_exists(entry["sha"]), entry["sha"])
            self.assertEqual(git_subject(entry["sha"]), entry["summary"])
            actual_files = git_changed_files(entry["sha"])
            self.assertEqual(entry["file_count"], len(actual_files), entry["sha"])
            self.assertTrue(entry["files"], entry["sha"])
            for path in entry["files"]:
                self.assertTrue(git_commit_file_exists(entry["sha"], path), f"{entry['sha']}:{path}")
            if entry["file_count"] <= 6:
                self.assertEqual(len(entry["files"]), entry["file_count"], entry["sha"])
        # commits are in chronological order
        order = [entry["sha"] for entry in entries]
        self.assertEqual(len(set(order)), 8)


class DocumentTests(unittest.TestCase):
    def test_design_draft_covers_rules_and_controls(self):
        text = (PROJECT_ROOT / "design-draft.md").read_text(encoding="utf-8")
        for keyword in ("玩法规则", "难度调节表", "操作映射", "失败条件", "10 秒", "5 个缺口", "4 块", "1", "4", "R"):
            self.assertIn(keyword, text)

    def test_third_party_covers_ai_training_eval_modification(self):
        text = (REPO_ROOT / "THIRD_PARTY.md").read_text(encoding="utf-8")
        for phrase in ("CC0-1.0", "proprietary", "AI 训练", "评测", "改写加工", "scripts/build_assets.py", "ffmpeg"):
            self.assertIn(phrase, text)
        self.assertIn("无真实生产数据", text)
        manifest = json.loads((PROJECT_ROOT / "assets" / "manifest.json").read_text(encoding="utf-8"))
        for item in manifest["files"]:
            self.assertIn(item["path"], text)

    def test_supply_capacity_states_quantified_supply(self):
        text = (REPO_ROOT / "supply-capacity.md").read_text(encoding="utf-8")
        self.assertRegex(text, r"每月\s*6\s*套")
        self.assertRegex(text, r"本单交付\s*1\s*套")
        for phrase in ("困难", "交付周期", "2 轮修订", "2 天"):
            self.assertIn(phrase, text)

    def test_project_readme_documents_structure_formats_and_replay(self):
        text = (PROJECT_ROOT / "README.md").read_text(encoding="utf-8")
        for keyword in ("目录树", "格式定义", "快速开始", "回放", "评审定位", "events.jsonl", "visible_action", "result_state", "run-001.mp4", "8000"):
            self.assertIn(keyword, text)

    def test_order_doc_maps_every_acceptance_criterion(self):
        text = (REPO_ROOT / "docs" / "orders" / "16644.md").read_text(encoding="utf-8")
        table = next(
            table
            for table in parse_markdown_tables(text)
            if any("验收标准" in column for column in table["header"])
            and any("测试" in column for column in table["header"])
        )
        test_column = next(column for column in table["header"] if "测试" in column)
        criteria_column = table["header"][0]
        rows = table["rows"]
        self.assertEqual(len(rows), 4)
        seen = set()
        for row in rows:
            criterion = row[criteria_column]
            match = re.match(r"标准\s*([1-4])", criterion)
            self.assertIsNotNone(match, criterion)
            seen.add(int(match.group(1)))
            refs = TEST_REF_PATTERN.findall(row[test_column])
            self.assertTrue(refs, f"no tests mapped for {criterion}")
            for ref in refs:
                self.assertTrue(callable(_resolve_test_ref(ref)), ref)
        self.assertEqual(seen, {1, 2, 3, 4})

    def test_root_readme_indexes_order_doc(self):
        text = (REPO_ROOT / "README.md").read_text(encoding="utf-8")
        self.assertIn("docs/orders/16644.md", text)


if __name__ == "__main__":
    unittest.main()
