<h1 align="center">docs-governance</h1>

<p align="center"><b>让仓库的文档不再悄悄变假</b><br/>
零依赖的确定性文档检查器 + 归档助手，同时是一个 agent skill。</p>

<p align="center">
  <a href="https://github.com/baoru0908/docs-governance/actions/workflows/ci.yml"><img src="https://github.com/baoru0908/docs-governance/actions/workflows/ci.yml/badge.svg" alt="CI"></a>
  <img src="https://img.shields.io/badge/python-3.9%2B-3776ab?logo=python&logoColor=white" alt="Python 3.9+">
  <img src="https://img.shields.io/badge/dependencies-zero-brightgreen" alt="Zero dependencies">
  <img src="https://img.shields.io/badge/checks-11%20kinds-4c8bf5" alt="11 kinds of checks">
  <img src="https://img.shields.io/badge/license-MIT-green" alt="MIT">
</p>

---

## 30 秒上手

```bash
git clone https://github.com/baoru0908/docs-governance.git
python3 docs-governance/scripts/init_docs_gov.py --root .   # 生成配置与骨架，不覆盖已有文件
python3 docs-governance/scripts/docs_lint.py  --root .      # 退出码 0 = 通过，1 = 有红项
```

零依赖、纯标准库，任何语言、任何仓库、任何 CI 都能跑。

## 它治的不是「写得难看」，是「悄悄变假」

| 症状 | 常见做法 | 真实结果 |
| --- | --- | --- |
| 代码改了，文档没改 | 靠自觉 | 读者照着操作失败，从此不信文档 |
| 同一主题四份计划各写一版 | 上 Vale / markdownlint | 红项几百条，一周后全员无视 CI |
| 方案早就落地，还在 docs/ 顶层 | 删掉 | 证据没了，下一轮从零重写一遍 |
| 断链越积越多 | 不敢开检查 | 检查器一开就红一片，只能关掉 |

这个项目的立场很硬：**结构先于文风，机器先于人**。凡是能确定性判定的（链接、锚点、真源、份数、预算、归档登记、命名），交给 CI；人只判语义。

## 三条核心判断

1. **一个主题一个家**——重复的根源不是整段照抄，而是同一主题被拆成多份各写一版。先合并真源，再谈删。
2. **能机器判的必须机器判**——写进提示词的规矩，人和 agent 都会忘；写进 CI 的才活得下去。
3. **归档不是删除**——原文进 `archive/`，顶部写取代者。删掉的证据一定会在下一轮被重写。

## 检查清单

| 类别 | 判据 | 能否进基线 |
| --- | --- | --- |
| 断链 | 仓内相对路径、引用式定义指向不存在的文件 | ✅ 棘轮 |
| 锚点 | `x.md#frag`、同页 `#frag`、HTML `id` 解析后比对标题 slug | ✅ 棘轮 |
| 单页体量 | > 800 行提示；> 1200 行须在头部写「单页理由：」；归档件免检 | ✅ 棘轮 |
| 一个主题一个家 | 两份活文档声明同一个「真源」即红 | ❌ 当轮清 |
| 份数 | `docs/` 顶层 ≤ `top_limit`；根级 `.md` 必须在白名单 | ❌ 当轮清 |
| 头部四项 | `读者 / 更新 / 真源 / 30 秒`，缺一即红（全角半角冒号都认） | ❌ 当轮清 |
| 归档纪律 | 归档件必须有 🗄️ 注记，且登记进 `archive/README.md` | ❌ 当轮清 |
| 命名 | 英文短标题、2–3 段，不带日期/空格/中文；`naming_allow` 可豁免 | ❌ 当轮清 |
| 预算 | 状态/缺口类文档的行数与字节双上限 | ❌ 当轮清 |
| 过期 | `更新` 超过 180 天的活文档逐份提示 | ❌ 提示 |
| 孤儿 | `docs/` 里没进索引的文档（聚合成一条，不逐文件刷屏） | ❌ 提示 |

## 真实输出

在一个刻意写坏的演示仓上跑（11 份 Markdown，8 条红项）：

```text
ℹ 5 份未出现在 docs/README.md（孤儿）：Big.md、GAPS.md、Plan-Old.md、SPEC.md、中文计划.md
✗ docs/Plan-Old.md 断链：../missing.md
✗ docs/Plan-Old.md 锚点不存在：SPEC.md#nope
✗ 真源重复：docs/GAPS.md 与 docs/STATUS.md 都声明「示例主题」
✗ 命名不合规：docs/中文计划.md（用英文短标题，无空格/中文/日期）
✗ 根级 md 不在白名单：EXTRA.md
✗ docs/Big.md 1306 行 > 1200 且无「单页理由：」
✗ docs/archive/Old-Thing.md 缺 🗄️ 归档注记（写原因与取代者）
✗ docs/archive/Old-Thing.md 未登记进 docs/archive/README.md

✗ 未通过：8 项 / 11 份 Markdown（另有 0 项在基线内）
```

### 基线是棘轮，不是静音键

`--update-baseline` 只把**需要多轮偿还**的漂移入账，并且每次重跑都会**自动剔除已修好的条目**：

```text
$ python3 scripts/docs_lint.py --root . --update-baseline
baseline: 3 条（新增 3，剔除已修复 0）-> .docsgov-baseline.json

$ python3 scripts/docs_lint.py --root .
· 存量（基线内）：docs/Plan-Old.md 断链：../missing.md
· 存量（基线内）：docs/Plan-Old.md 锚点不存在：SPEC.md#nope
· 存量（基线内）：docs/Big.md 1306 行 > 1200 且无「单页理由：」
✗ 真源重复：docs/GAPS.md 与 docs/STATUS.md 都声明「示例主题」
✗ 命名不合规：docs/中文计划.md（用英文短标题，无空格/中文/日期）
✗ 根级 md 不在白名单：EXTRA.md
✗ docs/archive/Old-Thing.md 缺 🗄️ 归档注记（写原因与取代者）
✗ docs/archive/Old-Thing.md 未登记进 docs/archive/README.md

✗ 未通过：5 项 / 11 份 Markdown（另有 3 项在基线内）
```

份数、命名、归档注记、头部四项**永远不进基线**——当轮必须清。这是给腐烂开收据和不开收据的区别。

## 归档助手：一次做对，不留半途状态

```bash
# 把已落地的文档移进归档区
python3 scripts/archive_doc.py --root . --file docs/Old-Plan.md \
    --reason "方案已全部落地" --successor docs/Handover.md

# 归档区里只缺注记的旧件（不移动）
python3 scripts/archive_doc.py --root . --file docs/archive/Legacy.md \
    --reason "就地冻结" --in-place

# 先看会做什么
python3 scripts/archive_doc.py --root . --file docs/Old-Plan.md --reason "..." --dry-run
```

一次做对三件事：移动到 `docs/archive/YYYY-MM-DD-Old-Plan.md`、在 H1 之后插入注记、往 `archive/README.md` 追加一行：

```markdown
> 🗄️ **归档（2026-12-09）**：方案已全部落地。**取代者**：`../Handover.md`。
```

取代者不存在、目标文件已存在、文件已在归档区（却没传 `--in-place`）——一律**拒绝写入并 `exit 2`**，不会改到一半。

## 配置 `.docsgov.json`

`init_docs_gov.py` 生成（不覆盖已有文件；能探测到 `docs/STATUS.md`、`docs/GAPS.md`、`AGENTS.md` 时自动填 `live_docs` 与 `budgets`）：

| 键 | 作用 |
| --- | --- |
| `live_docs` | 要管头部四项的活文档 |
| `top_limit` | `docs/` 顶层份数上限（只降不升） |
| `budgets` | 状态/缺口类文档的行数与字节硬上限 |
| `size_scope` | `docs`（默认：`docs/` 下除归档外的所有单页）/ `live` / `all` |
| `baseline_kinds` | 允许记进基线的类别，默认 `link` / `anchor` / `size` |
| `naming_allow` | 显式豁免的文件名 glob（内容仓/个人笔记允许中文名时登记） |
| `exclude` | vendor / legacy / 生成文档目录 |
| `head_fields` | 头部四项字段名，默认 `读者 / 更新 / 真源 / 30 秒` |

## 装成 agent skill

`SKILL.md` 是给 agent 读的入口（何时用、5 分钟上手、三个工作流、遇到一份文档怎么决策）：

```bash
cp -R docs-governance ~/.claude/skills/     # 或 ~/.dsh/skills/、任何读 SKILL.md 的 harness
```

`assets/agents-snippet.md` 是可直接粘进 `AGENTS.md` / `CLAUDE.md` 的规矩段（分层、四问、头部、硬门禁、命名、归档）。纯脚本用法不依赖任何 agent。

## 它不做什么

- 不生成产品文档，不写正文，不改语义。
- 不查外链存活（用 [lychee](https://github.com/lycheeverse/lychee)）、不查文法文风（用 Vale / markdownlint）、不查代码-文档配对漂移（用 staledocs / DocGov）。分层与选型见 [`references/ecosystem.md`](references/ecosystem.md)。
- 不做语义判断：「这句话是否还符合代码」是人或模型的活，不是正则的活。

## 仓库结构

```text
docs-governance/
├── SKILL.md                 # agent skill 入口：何时用、工作流、决策表
├── scripts/
│   ├── docs_lint.py         # 确定性检查器（--json / --update-baseline / --quiet）
│   ├── archive_doc.py       # 归档助手（移动 + 注记 + 登记，拒绝半途状态）
│   └── init_docs_gov.py     # 生成 .docsgov.json 与骨架
├── tests/test_docs_gov.py   # 19 个标准库 unittest 用例
├── references/
│   ├── rules.md             # 规则与反模式：可复制的治理口径
│   └── ecosystem.md         # 与 Vale / lychee / DocGov / staledocs 的分层选型
└── assets/agents-snippet.md # 粘进 AGENTS.md 的规矩段
```

## 开发

```bash
python3 -m unittest discover -s tests -v
```

19 个用例覆盖基线棘轮与剪枝、结构项永不入账、锚点解析、中文命名豁免、归档免体量、ASCII 冒号、真源重复、`archive_doc.py` 的移动/时间戳/索引/拒写/幂等/`--dry-run`。CI 在 3.9（ubuntu-22.04）与 3.12 上各跑一遍。

## 来历

从八个真实仓库的治理实践中提炼：Android 车机、键盘固件与上位机、桌面图库、硬件 PCB、笔记仓。八种身材、八套历史包袱，最后收敛成这套只有三条判断的规则集——以及本文开头的那些反模式，都是踩过的坑。

## License

[MIT](LICENSE)
