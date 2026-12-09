---
name: docs-governance
description: "Deterministic documentation governance for any Markdown repository: audit bloat, duplicates and stale docs, enforce one source of truth per topic, check link and heading-anchor liveness, doc budgets, archive discipline and naming, then merge/archive/rename with a repeatable workflow. Use when a repo's docs keep growing or drifting, when docs contradict code or each other, when onboarding a repo to docs-as-code, when asked to clean up / archive / rename documentation, or when writing an AGENTS.md documentation section. Works for any language and any agent; does not generate product docs."
---

# Docs Governance

文档治理的执行包：**确定性检查脚本 + 归档助手 + 人读规则**。不写产品文档，只保证"该有的有、不该有的没有、写下的没烂"。

核心判断只有三条，其余都是推论：

1. **一个主题一个家**——重复不是靠查重删，而是同一主题多份文档各写一版；先合并真源，再谈删。
2. **能机器判的必须机器判**——断链、锚点、头部字段、份数、预算、归档登记、命名；人只判语义。
3. **归档不是删除**——原文进 `archive/`，顶部写取代者；删掉等于丢证据，下次还会重写一遍。

## 5 分钟上手

```bash
# 1. 生成配置与骨架（不覆盖已有文件；live_docs / budgets 自动探测已有入口）
python3 scripts/init_docs_gov.py --root /path/to/repo

# 2. 首次体检：只把断链/锚点/超体量这类存量记进基线
python3 scripts/docs_lint.py --root /path/to/repo --update-baseline

# 3. 日常/CI
python3 scripts/docs_lint.py --root /path/to/repo        # 0 通过 / 1 红

# 4. 归档一份已落地的文档（移动 + 🗄️ 注记 + 登记索引，一次做对）
python3 scripts/archive_doc.py --root /path/to/repo --file docs/Old-Plan.md \
    --reason "方案已全部落地" --successor docs/Handover.md

# 5. 归档区里的旧件只缺注记/登记（不移动）
python3 scripts/archive_doc.py --root /path/to/repo --file docs/archive/Legacy.md \
    --reason "就地冻结" --in-place
```

自测（零依赖，标准库）：

```bash
python3 -m unittest discover -s tests -v
```

配置在 `.docsgov.json`：

| 键 | 作用 |
| --- | --- |
| `live_docs` | 要管头部四项的活文档 |
| `top_limit` | `docs/` 顶层份数上限（只降不升） |
| `budgets` | 状态/缺口类文档的行数与字节硬上限 |
| `size_scope` | `docs`（默认：docs/ 下除归档外的所有单页）/ `live`（只看活文档）/ `all` |
| `baseline_kinds` | 允许记进基线的类别，默认 `link` / `anchor` / `size` |
| `naming_allow` | 显式豁免的文件名 glob（内容仓/个人笔记允许中文名时登记，工程仓保持英文短标题） |
| `exclude` | vendor / legacy / 生成文档目录 |

**基线是棘轮，不是静音键**：只收"需要多轮偿还"的漂移（断链、锚点、超体量），每次 `--update-baseline` 会把已修复的条目自动剔除；份数、命名、归档注记、头部四项**永远不进基线**，当轮必须清。

## 三个工作流

### A. 给没治理过的仓做体检（brownfield）

1. 先跑一次 `--update-baseline` 看全貌：断链/锚点/超体量入账不挡人，剩下的红项就是这轮的工作量。
2. 红项分四类处理：份数超限（先出"顶层 30 份 → N 份"清单再动手）、命名不合规（改成英文短标题）、归档无注记（补 🗄️ 或补登记）、头部缺项（按 live_docs 逐份补）。
3. 只修**活文档**的断链；归档件保持原样，只在顶部补 🗄️。
4. 批量归档用 `archive_doc.py`，不要手工搬（漏写 🗄️ 或漏登记都会被 lint 抓回）。

### B. 日常改文档

改完跑 lint；红项就地修。新增顶层文档前先想"哪份该归档"——净零是硬约束，不是建议。

### C. 季度整理（defrag 四步）

1. **查重复主题**：同一主题有几份？留最新、最全的一份做真源，其余归档并写取代者。
2. **查落地未归档**：计划里每条都完成了吗？完成 → 要点进交接文档，原文进 archive。
3. **查过期**：`更新` 超 180 天的活文档，逐份确认"还成立吗"；不成立就重写或归档，别只改日期。
4. **查孤儿**：顶层有、索引没有的文档，要么登记，要么归档。

## 决策表：遇到一份文档该做什么

| 情况 | 动作 |
| --- | --- |
| 方案已全部落地 | `archive_doc.py` 归档；要点进工程史，顶部写取代者 |
| 同主题已有更新版本 | 归档旧版；旧版独有的证据抽 3–5 行进新版 |
| 只是过程记录（逆向/调研/审计） | 结论进规格文档，原文归档 |
| 仍在途、结论会变 | 留顶层，补头部四项，进索引 |
| 两个人各写一版 | 合并成一份；冲突处标注"以 X 为准"，不并列保留 |
| 文档里引用的代码已改名 | 改链接；确需多轮偿还的进 baseline，只减不增 |
| 单页 >1200 行 | 先判断能否按职责合并；确属单一主题，头部写 `单页理由：` |

## 人读规则（写进 AGENTS.md 的部分）

见 `assets/agents-snippet.md`，可直接粘贴。完整版规则与反模式见 `references/rules.md`：
Diátaxis 四类不混写、头部四项、生命周期四阶段、命名、预算、"行数上限为什么单独用无效"。

## 与重型工具的关系

Vale（文风）、markdownlint（语法）、lychee（外链）、DocGov / staledocs / docpact（代码-文档配对漂移）各有分工，本 skill 只做**结构治理**，不重复它们。对照表与选用条件见 `references/ecosystem.md`。

## 完成标准

- `docs_lint.py` 退出码 0；红项为 0，提示项已逐条判断过。
- 顶层份数 ≤ 配置上限，且没有再新增。
- 每份归档件有 🗄️ 且登记进 archive/README。
- 活文档头部四项齐全，「更新」是真实修改日。
- 脚本自身测试全绿（`python3 -m unittest discover -s tests`）。
