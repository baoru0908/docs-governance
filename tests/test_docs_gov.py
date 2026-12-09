#!/usr/bin/env python3
"""docs-governance 脚本的自测（标准库 unittest，零依赖）。

  python3 -m unittest discover -s tests -v
"""
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
SCRIPTS = os.path.join(HERE, "..", "scripts")
LINT = os.path.join(SCRIPTS, "docs_lint.py")
ARCHIVE = os.path.join(SCRIPTS, "archive_doc.py")

HEAD = "> 读者：维护者 ｜ 更新：2026-12-09 ｜ 真源：%s\n> 30 秒：%s\n"


class Base(unittest.TestCase):
    def setUp(self):
        self.root = tempfile.mkdtemp(prefix="docsgov-")

    def tearDown(self):
        shutil.rmtree(self.root, ignore_errors=True)

    def write(self, relpath, text):
        p = os.path.join(self.root, relpath)
        os.makedirs(os.path.dirname(p), exist_ok=True)
        with open(p, "w", encoding="utf-8") as f:
            f.write(text)
        return p

    def config(self, **over):
        cfg = {
            "docs_root": "docs", "index": "docs/README.md",
            "live_docs": [], "head_fields": ["读者", "更新", "真源", "30 秒"],
            "truth_field": "真源", "top_limit": 20,
            "root_whitelist": ["README.md", "AGENTS.md", "CHANGELOG.md", "STATUS.md", "GAPS.md", "DEVELOPMENT.md"],
            "budgets": {}, "size_warn_lines": 800, "size_hard_lines": 1200,
            "archive_dir": "docs/archive", "archive_index": "docs/archive/README.md",
            "stale_days": 180, "check_orphans": False,
            "baseline": ".docsgov-baseline.json", "exclude": [],
            "size_scope": "docs", "baseline_kinds": ["link", "anchor", "size"],
        }
        cfg.update(over)
        self.write(".docsgov.json", json.dumps(cfg, ensure_ascii=False))
        self.write("docs/README.md", "# 索引\n\n| 文档 | 职责 |\n| --- | --- |\n")
        self.write("docs/archive/README.md", "# 归档区\n\n| 文件 | 性质 | 现行取代者 |\n| --- | --- | --- |\n")

    def lint(self, *args):
        p = subprocess.run([sys.executable, LINT, "--root", self.root] + list(args),
                           capture_output=True, text=True)
        return p.returncode, p.stdout + p.stderr

    def archive(self, *args):
        p = subprocess.run([sys.executable, ARCHIVE, "--root", self.root] + list(args),
                           capture_output=True, text=True)
        return p.returncode, p.stdout + p.stderr


class TestLint(Base):
    def test_clean_repo_passes(self):
        self.config(live_docs=["docs/STATUS.md"])
        self.write("docs/STATUS.md", "# 状态\n\n" + HEAD % ("项目状态", "一切正常"))
        code, out = self.lint()
        self.assertEqual(code, 0, out)

    def test_broken_link_is_red(self):
        self.config()
        self.write("docs/A.md", "# A\n\n[x](Missing.md)\n")
        code, out = self.lint()
        self.assertEqual(code, 1)
        self.assertIn("断链", out)

    def test_anchor_liveness(self):
        self.config()
        self.write("docs/A.md", "# A\n\n[ok](B.md#real-section) [bad](B.md#nope) [self](#missing)\n")
        self.write("docs/B.md", "# B\n\n## Real Section\n")
        code, out = self.lint()
        self.assertEqual(code, 1)
        self.assertIn("B.md#nope", out)
        self.assertIn("#missing", out)
        self.assertNotIn("real-section", out)

    def test_fixed_entry_development_is_whitelisted(self):
        self.config()
        self.write("DEVELOPMENT.md", "# Dev\n")
        code, out = self.lint()
        self.assertEqual(code, 0, out)

    def test_root_md_outside_whitelist_is_red(self):
        self.config()
        self.write("NOTES.md", "# notes\n")
        code, out = self.lint()
        self.assertEqual(code, 1)
        self.assertIn("根级 md 不在白名单", out)

    def test_baseline_absorbs_links_and_prunes_when_fixed(self):
        self.config()
        self.write("docs/A.md", "# A\n\n[x](Missing.md)\n")
        code, _ = self.lint("--update-baseline")
        self.assertEqual(code, 1)
        code, out = self.lint()
        self.assertEqual(code, 0, out)
        self.assertIn("存量（基线内）", out)
        self.write("docs/Missing.md", "# 补上了\n")
        code, _ = self.lint("--update-baseline")
        self.assertEqual(code, 0)
        with open(os.path.join(self.root, ".docsgov-baseline.json"), encoding="utf-8") as f:
            self.assertEqual(json.load(f), [])

    def test_baseline_never_absorbs_structure(self):
        self.config(top_limit=2)
        for i in range(4):
            self.write("docs/Plan%d.md" % i, "# P\n")
        self.write("docs/中文计划.md", "# 中文\n")
        self.write("docs/archive/Old.md", "# Old\n")
        code, out = self.lint("--update-baseline")
        self.assertEqual(code, 1)
        code, out = self.lint()
        self.assertEqual(code, 1)
        self.assertIn("超过上限", out)
        self.assertIn("命名不合规", out)
        self.assertIn("缺 🗄️", out)

    def test_size_scope_docs_checks_non_live_pages(self):
        self.config()
        self.write("docs/Big.md", "# Big\n" + "row\n" * 1300)
        code, out = self.lint()
        self.assertEqual(code, 1)
        self.assertIn("单页理由", out)
        self.write("docs/Big.md", "> 单页理由：协议表不能拆\n\n# Big\n" + "row\n" * 1300)
        code, out = self.lint()
        self.assertEqual(code, 0, out)

    def test_archive_pages_exempt_from_size(self):
        self.config()
        self.write("docs/archive/2026-01-01-Old.md",
                   "# 旧方案\n\n> 🗄️ **归档（2026-01-01）**：已落地。**取代者**：无。\n\n" + "row\n" * 3000)
        self.write("docs/archive/README.md",
                   "# 归档区\n\n| 文件 | 性质 | 现行取代者 |\n| --- | --- | --- |\n"
                   "| 2026-01-01-Old.md | 归档 | — |\n")
        code, out = self.lint()
        self.assertEqual(code, 0, out)

    def test_head_field_missing_is_red(self):
        self.config(live_docs=["docs/STATUS.md"])
        self.write("docs/STATUS.md", "# 状态\n\n只有一句话\n")
        code, out = self.lint()
        self.assertEqual(code, 1)
        self.assertIn("头部缺", out)

    def test_ascii_colon_in_head_is_accepted(self):
        self.config(live_docs=["docs/STATUS.md"])
        self.write("docs/STATUS.md",
                   "# 状态\n\n> 读者: 我 ｜ 更新: 2026-12-09 ｜ 真源: 状态 ｜ 30 秒: 正常\n")
        code, out = self.lint()
        self.assertEqual(code, 0, out)

    def test_naming_allow_exempts_declared_globs(self):
        self.config(naming_allow=["787*.md", "台账.md"])
        self.write("docs/787模拟题.md", "# 题\n")
        self.write("docs/台账.md", "# 账\n")
        self.write("docs/其他中文.md", "# 其他\n")
        code, out = self.lint()
        self.assertEqual(code, 1)
        self.assertIn("其他中文.md", out)
        self.assertNotIn("787模拟题.md", out)
        self.assertNotIn("台账.md", out)

    def test_duplicate_truth_is_red(self):
        self.config(live_docs=["docs/A.md", "docs/B.md"])
        self.write("docs/A.md", "# A\n\n" + HEAD % ("同一主题", "结论"))
        self.write("docs/B.md", "# B\n\n" + HEAD % ("同一主题", "另一版"))
        code, out = self.lint()
        self.assertEqual(code, 1)
        self.assertIn("真源重复", out)


class TestArchive(Base):
    def test_archive_moves_stamps_and_indexes(self):
        self.config()
        self.write("docs/Old-Plan.md", "# 旧方案\n\n正文\n")
        self.write("docs/New.md", "# 新\n")
        code, out = self.archive("--file", "docs/Old-Plan.md", "--reason", "已落地",
                                 "--successor", "docs/New.md", "--date", "2026-12-09")
        self.assertEqual(code, 0, out)
        self.assertFalse(os.path.exists(os.path.join(self.root, "docs/Old-Plan.md")))
        dst = os.path.join(self.root, "docs/archive/2026-12-09-Old-Plan.md")
        self.assertTrue(os.path.exists(dst))
        with open(dst, encoding="utf-8") as f:
            text = f.read()
        self.assertIn("🗄️ **归档（2026-12-09）**：已落地", text)
        self.assertIn("../New.md", text)
        self.assertTrue(text.index("# 旧方案") < text.index("🗄️"))
        with open(os.path.join(self.root, "docs/archive/README.md"), encoding="utf-8") as f:
            idx = f.read()
        self.assertIn("2026-12-09-Old-Plan.md", idx)
        code, out = self.lint()
        self.assertEqual(code, 0, out)

    def test_archive_refuses_missing_successor_and_existing_target(self):
        self.config()
        self.write("docs/A.md", "# A\n")
        code, out = self.archive("--file", "docs/A.md", "--reason", "x", "--successor", "docs/Nope.md")
        self.assertEqual(code, 2)
        self.assertIn("successor not found", out)
        self.write("docs/archive/2026-12-09-A.md", "# 已存在\n")
        code, out = self.archive("--file", "docs/A.md", "--reason", "x", "--date", "2026-12-09")
        self.assertEqual(code, 2)
        self.assertIn("target exists", out)

    def test_archive_in_place_annotates_existing(self):
        self.config()
        self.write("docs/archive/Legacy.md", "# 旧件\n\n正文\n")
        code, out = self.archive("--file", "docs/archive/Legacy.md", "--reason", "就地冻结",
                                 "--in-place", "--date", "2026-12-09")
        self.assertEqual(code, 0, out)
        self.assertIn("annotated", out)
        with open(os.path.join(self.root, "docs/archive/Legacy.md"), encoding="utf-8") as f:
            text = f.read()
        self.assertEqual(text.count("🗄️"), 1)
        self.assertIn("就地冻结", text)
        code, out = self.lint()
        self.assertEqual(code, 0, out)

    def test_archive_in_place_is_idempotent(self):
        self.config()
        self.write("docs/archive/Legacy.md",
                   "# 旧件\n\n> 🗄️ **归档（2026-12-08）**：旧注记。\n")
        code, out = self.archive("--file", "docs/archive/Legacy.md", "--reason", "重跑",
                                 "--in-place", "--date", "2026-12-09")
        self.assertEqual(code, 0, out)
        with open(os.path.join(self.root, "docs/archive/Legacy.md"), encoding="utf-8") as f:
            self.assertEqual(f.read().count("🗄️"), 1)

    def test_archive_in_place_rejects_live_file(self):
        self.config()
        self.write("docs/A.md", "# A\n")
        code, out = self.archive("--file", "docs/A.md", "--reason", "x", "--in-place")
        self.assertEqual(code, 2)
        self.assertIn("--in-place 只用于归档区", out)

    def test_archive_dry_run_touches_nothing(self):
        self.config()
        self.write("docs/A.md", "# A\n")
        code, out = self.archive("--file", "docs/A.md", "--reason", "x", "--dry-run")
        self.assertEqual(code, 0, out)
        self.assertTrue(os.path.exists(os.path.join(self.root, "docs/A.md")))


if __name__ == "__main__":
    unittest.main()
