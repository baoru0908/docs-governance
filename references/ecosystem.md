# 外部工具对照（什么时候引入什么）

> 读者：想给仓加自动化的人 ｜ 更新：2026-12-09 ｜ 真源：文档工具选型
> 30 秒：先结构后文风；本 skill 管结构，Vale/lychee 管网与文风，配对漂移工具管代码与文档一致性。

## 分层与代表工具

| 层 | 解决的问题 | 代表 | 何时引入 |
| --- | --- | --- | --- |
| 结构治理 | 份数、真源、头部、预算、归档、命名 | 本 skill `docs_lint.py` | 一开始就上，零依赖 |
| 外链存活 | http(s) 死链、重定向 | lychee、markdown-link-check | 文档有外链时 |
| 文法与文风 | 标题层级、空行、拼写、术语 | markdownlint、Vale、cspell | 团队 >2 人，或对外文档 |
| 代码-文档配对 | 代码改了文档没改（双向） | staledocs、DocGov、docpact | API/协议类文档多，且有稳定 owner |
| 站点构建校验 | 孤儿页、断链在发布层 | Docusaurus `onBrokenLinks:'throw'`、MkDocs `--strict`、Sphinx `-W` | 有文档站点 |
| 生成 | API 参考、CHANGELOG | rustdoc、typedoc、release-please、changesets | 手写重复率高的部分 |

## 三条选型原则

1. **先结构，后文风**。结构没治理，Vale 的红项会淹没真问题。
2. **能确定性判的不要用 LLM**。断链、锚点、份数、配对指纹都是确定性的；"这段话是否还符合代码"才交给模型审。
3. **配对工具需要 owner**。staledocs 的 pair ledger、DocGov 的 obligations 都要求"谁负责确认"；没有 owner 的仓上了也会被沉默。

## 与 DocGov / staledocs 的差异

- 它们强在**代码 ↔ 文档**的 drift（改代码必须改某份文档）；
- 本 skill 强在**文档 ↔ 文档**的结构（一个主题几个家、份数、归档、预算）；
- 两者可叠加：`docs_lint.py` 进 CI 管结构，staledocs/DocGov 管配对。不要用其中一个替代另一个。

## 最小组合建议

```yaml
CI:
  - python3 scripts/docs_lint.py --root .     # 结构（本 skill）
  - lychee --offline 'docs/**/*.md'           # 外链，可选
  - markdownlint-cli2 'docs/**/*.md'          # 语法，可选
```

先跑通第一个，再逐个加；每加一个都要保证"红项可修、噪音可忽略"，否则会训练全员无视 CI。
