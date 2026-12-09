#!/usr/bin/env python3
"""Scaffold deterministic docs governance in an existing repo.

  python3 init_docs_gov.py --root /path/to/repo [--live "docs/STATUS.md,AGENTS.md"]

Creates (never overwrites): .docsgov.json, docs/README.md, docs/archive/README.md.
Live docs and budgets are auto-detected from what the repo already has; every
auto value is printed so you can tighten it.
"""
import argparse
import json
import os
from datetime import date

TEMPLATE_INDEX = """# 文档索引

> 读者：第一次进这个仓的人 ｜ 更新：{today} ｜ 真源：文档地图
> 30 秒：想做什么看哪份；写作规矩见本节末尾。

| 文档 | 唯一职责 | 不负责 |
| --- | --- | --- |
| `README.md` | 项目入口 | 设计全量 |

## 写作规矩

1. 一条事实只住一层：现状 / 待办 / 工程史 / 对外变更各一份真源。
2. 活文档头部必须有：读者 / 更新 / 真源 / 30 秒。
3. 方案落地即归档：原文进 `archive/`，顶部写 🗄️ 与取代者。
4. 新增顶层文档必须同时归档一份（份数净零）。
"""

TEMPLATE_ARCHIVE = """# 归档区

> 读者：需要追溯历史的人 ｜ 更新：{today} ｜ 真源：归档清单
> 30 秒：这里只放已落地/被取代的原文，数字已过期，禁止当现状引用。

每份归档件顶部必须有 `> 🗄️ **归档（日期）**：原因。**取代者**：…`，并登记进下表。

| 文件 | 性质 | 现行取代者 |
| --- | --- | --- |
"""

LIVE_CANDIDATES = ["docs/STATUS.md", "docs/GAPS.md", "AGENTS.md"]
BUDGET_TARGETS = {"docs/STATUS.md": {"lines": 300, "bytes": 49152},
                  "docs/GAPS.md": {"lines": 300, "bytes": 49152}}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", default=".")
    ap.add_argument("--live", default="", help="逗号分隔的活文档相对路径；省略则按常见入口探测")
    a = ap.parse_args()
    root = os.path.abspath(a.root)
    today = date.today().isoformat()

    docs = os.path.join(root, "docs")
    os.makedirs(os.path.join(docs, "archive"), exist_ok=True)

    tops = [f for f in os.listdir(docs) if f.endswith(".md")] if os.path.isdir(docs) else []
    if a.live.strip():
        live = [x.strip() for x in a.live.split(",") if x.strip()]
    else:
        live = [p for p in LIVE_CANDIDATES if os.path.exists(os.path.join(root, p))]
    budgets = dict((p, v) for p, v in BUDGET_TARGETS.items() if os.path.exists(os.path.join(root, p)))

    cfg = {
        "docs_root": "docs",
        "index": "docs/README.md",
        "live_docs": live,
        "head_fields": ["读者", "更新", "真源", "30 秒"],
        "truth_field": "真源",
        "top_limit": max(len(tops), 15),
        "root_whitelist": ["README.md", "AGENTS.md", "CHANGELOG.md", "STATUS.md", "GAPS.md", "DEVELOPMENT.md"],
        "budgets": budgets,
        "size_warn_lines": 800,
        "size_hard_lines": 1200,
        "archive_dir": "docs/archive",
        "archive_index": "docs/archive/README.md",
        "stale_days": 180,
        "check_orphans": True,
        "baseline": ".docsgov-baseline.json",
        "baseline_kinds": ["link", "anchor", "size"],
        "size_scope": "docs",
        "exclude": ["legacy/", "vendor/", "third_party/", "node_modules/", "dist/", "build/", "target/", ".git/", "docs/reference/"],
    }
    cpath = os.path.join(root, ".docsgov.json")
    if not os.path.exists(cpath):
        with open(cpath, "w", encoding="utf-8") as f:
            json.dump(cfg, f, ensure_ascii=False, indent=2)
        print("created %s" % cpath)
        print("  live_docs: %s" % (", ".join(live) or "（未探测到，手工填）"))
        print("  budgets:   %s" % (", ".join("%s(%d 行)" % (k, v["lines"]) for k, v in budgets.items()) or "（无，手工填）"))
        print("  top_limit: %d（当前 docs/ 顶层 %d 份；收紧前先出归档清单）" % (cfg["top_limit"], len(tops)))
    else:
        print("exists  %s（跳过）" % cpath)

    for p, tpl in [(os.path.join(docs, "README.md"), TEMPLATE_INDEX),
                   (os.path.join(docs, "archive", "README.md"), TEMPLATE_ARCHIVE)]:
        if not os.path.exists(p):
            with open(p, "w", encoding="utf-8") as f:
                f.write(tpl.format(today=today))
            print("created %s" % p)
        else:
            print("exists  %s（跳过）" % p)

    print("\n下一步：")
    print("  1. python3 scripts/docs_lint.py --root . --update-baseline  # 只把断链/锚点/超体量存量入账")
    print("  2. 按红项清单清份数、命名、归档注记（这些不进基线）")
    print("  3. 把 assets/agents-snippet.md 粘进 AGENTS.md，接进 CI")


if __name__ == "__main__":
    main()
