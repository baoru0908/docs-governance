#!/usr/bin/env python3
"""docs_lint — deterministic documentation governance for any Markdown repo.

Zero dependencies (Python 3.9+). Checks structure and drift, never prose quality.

Usage:
  python3 docs_lint.py [--root DIR] [--config FILE] [--json]
                       [--update-baseline] [--quiet]

Exit codes: 0 = pass (warnings allowed), 1 = at least one hard failure, 2 = config error.
"""

import argparse
import fnmatch
import json
import os
import re
import sys
from datetime import date, datetime

DEFAULTS = {
    "docs_root": "docs",
    "index": "docs/README.md",
    "live_docs": [],
    "head_fields": ["读者", "更新", "真源", "30 秒"],
    "truth_field": "真源",
    "top_limit": 20,
    "root_whitelist": ["README.md", "AGENTS.md", "CHANGELOG.md", "STATUS.md", "GAPS.md", "DEVELOPMENT.md"],
    "budgets": {},
    "size_warn_lines": 800,
    "size_hard_lines": 1200,
    "archive_dir": "docs/archive",
    "archive_index": "docs/archive/README.md",
    "stale_days": 180,
    "fixed_names": ["README.md", "AGENTS.md", "CHANGELOG.md", "STATUS.md", "GAPS.md", "DEVELOPMENT.md"],
    "naming_pattern": r"^[A-Za-z0-9][A-Za-z0-9._-]*\.md$",
    "naming_allow": [],
    "check_orphans": True,
    "baseline": ".docsgov-baseline.json",
    "exclude": ["legacy/", "vendor/", "third_party/", "node_modules/", "dist/", "build/", "target/", ".git/", "docs/reference/"],
    "size_scope": "docs",
    "baseline_kinds": ["link", "anchor", "size"],
}

LINK_RE = re.compile(r"\[[^\]]*\]\(([^)\s]+)(?:\s+\"[^\"]*\")?\)")
REF_RE = re.compile(r"^ {0,3}\[[^\]]+\]:\s*(\S+)", re.M)
FENCE_RE = re.compile(r"(?:```|~~~).*?(?:```|~~~)", re.S)
HEAD_RE = re.compile(r"^(#{1,6})\s+(.+?)\s*#*\s*$", re.M)
ANCHOR_ID_RE = re.compile(r"""(?:id|name)\s*=\s*["']([^"']+)["']""")
ARCHIVE_ROW_RE = re.compile(r"`([^`]+\.md)`")
KIND_SEP = "|"


def read(p):
    try:
        with open(p, encoding="utf-8") as f:
            return f.read()
    except (UnicodeDecodeError, OSError):
        return ""


def strip_code(text):
    return FENCE_RE.sub("", text)


def head_block(text, limit=120):
    return "\n".join(text.split("\n")[:limit])


def parse_head_field(text, field):
    head = head_block(text)
    m = re.search(re.escape(field) + r"\s*[：:]\s*([^\n｜|]*)", head)
    return m.group(1).strip() if m else None


def slugify(text):
    t = text.strip().lower().replace("`", "")
    t = re.sub(r"[^\w\u4e00-\u9fff\- ]", "", t, flags=re.UNICODE)
    return re.sub(r"\s+", "-", t).strip("-")


def anchors_of(text):
    """Heading slugs + explicit HTML ids, for in-page anchor liveness."""
    body = strip_code(text)
    out = set()
    for m in HEAD_RE.finditer(body):
        raw = m.group(2).strip()
        out.add(slugify(raw))
        out.add(raw.lower())
    for m in ANCHOR_ID_RE.finditer(body):
        out.add(m.group(1).lower())
    return out


def rel(root, p):
    return os.path.relpath(p, root).replace(os.sep, "/")


def iter_md(root, cfg=None):
    cfg = cfg or DEFAULTS
    excl = tuple(cfg.get("exclude") or ())
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = [d for d in dirnames if d not in (".git", "node_modules", "dist", "build", "target", ".venv")]
        for fn in filenames:
            if not fn.endswith(".md"):
                continue
            p = os.path.join(dirpath, fn)
            r = rel(root, p)
            if any(r.startswith(e) for e in excl):
                continue
            yield p


class Report(object):
    def __init__(self):
        self.problems = []
        self.warnings = []

    def fail(self, kind, key, msg):
        self.problems.append((kind, key, msg))

    def warn(self, msg):
        self.warnings.append(msg)


def load_config(root, path):
    cfg = dict(DEFAULTS)
    p = path or os.path.join(root, ".docsgov.json")
    if os.path.exists(p):
        try:
            cfg.update(json.loads(read(p)))
        except json.JSONDecodeError as e:
            print("config error: %s: %s" % (p, e), file=sys.stderr)
            sys.exit(2)
    return cfg


def is_archive(rp, cfg):
    return rp.startswith(cfg["archive_dir"].rstrip("/") + "/")


def check_links(root, cfg, rep):
    cache = {}

    def anchors(path):
        if path not in cache:
            cache[path] = anchors_of(read(path)) if os.path.exists(path) else None
        return cache[path]

    for p in iter_md(root, cfg):
        rp = rel(root, p)
        text = strip_code(read(p))
        targets = [m.group(1) for m in LINK_RE.finditer(text)] + [m.group(1) for m in REF_RE.finditer(text)]
        for raw in targets:
            if raw.startswith(("http://", "https://", "mailto:", "tel:", "data:")):
                continue
            frag = None
            target = raw
            if "#" in target:
                target, frag = target.split("#", 1)
            target = target.split("?", 1)[0]
            if not target:
                if frag and frag.lower() not in (anchors(p) or set()):
                    rep.fail("anchor", "%s#%s" % (rp, frag), "%s 锚点不存在：#%s" % (rp, frag))
                continue
            if target.startswith("/"):
                tgt = os.path.normpath(os.path.join(root, target.lstrip("/")))
            else:
                tgt = os.path.normpath(os.path.join(os.path.dirname(p), target))
            if not os.path.exists(tgt):
                rep.fail("link", "%s::%s" % (rp, target), "%s 断链：%s" % (rp, target))
                continue
            if frag and tgt.endswith(".md") and frag.lower() not in (anchors(tgt) or set()):
                rep.fail("anchor", "%s::%s#%s" % (rp, target, frag),
                         "%s 锚点不存在：%s#%s" % (rp, target, frag))


def check_heads(root, cfg, rep):
    for rp in cfg["live_docs"]:
        p = os.path.join(root, rp)
        if not os.path.exists(p):
            rep.fail("head", rp, "活文档不存在：%s（改名后同步 live_docs）" % rp)
            continue
        text = read(p)
        for f in cfg["head_fields"]:
            if not parse_head_field(text, f):
                rep.fail("head", "%s::%s" % (rp, f), "%s 头部缺「%s：」" % (rp, f))


def check_truth(root, cfg, rep):
    seen = {}
    field = cfg["truth_field"]
    for rp in cfg["live_docs"]:
        p = os.path.join(root, rp)
        if not os.path.exists(p):
            continue
        v = parse_head_field(read(p), field)
        if not v:
            continue
        norm = re.sub(r"\s+", "", v).lower()
        if norm in seen:
            rep.fail("truth", "%s::%s" % (rp, norm), "真源重复：%s 与 %s 都声明「%s」" % (rp, seen[norm], v))
        else:
            seen[norm] = rp


def check_top(root, cfg, rep):
    docs = os.path.join(root, cfg["docs_root"])
    if os.path.isdir(docs):
        tops = sorted(f for f in os.listdir(docs) if f.endswith(".md"))
        if len(tops) > cfg["top_limit"]:
            rep.fail("top", cfg["docs_root"], "%s/ 顶层 %d 份，超过上限 %d（新增一份先归档一份）"
                     % (cfg["docs_root"], len(tops), cfg["top_limit"]))
        fixed = set(cfg["fixed_names"])
        pat = re.compile(cfg["naming_pattern"])
        allow = list(cfg.get("naming_allow") or [])
        for f in tops:
            if f in fixed or pat.match(f):
                continue
            if any(fnmatch.fnmatch(f, g) for g in allow):
                continue
            rep.fail("naming", "%s/%s" % (cfg["docs_root"], f),
                     "命名不合规：%s/%s（用英文短标题，无空格/中文/日期）" % (cfg["docs_root"], f))
    for f in sorted(os.listdir(root)):
        if f.endswith(".md") and f not in cfg["root_whitelist"]:
            rep.fail("rootmd", f, "根级 md 不在白名单：%s" % f)


def size_targets(root, cfg):
    scope = cfg.get("size_scope", "docs")
    if scope == "live":
        cand = [os.path.join(root, x) for x in list(cfg["live_docs"]) + list(cfg["budgets"])]
    elif scope == "all":
        cand = list(iter_md(root, cfg))
    else:  # docs：docs_root 下除归档区外的全部单页，加活文档与预算项
        cand = [p for p in iter_md(root, cfg) if rel(root, p).startswith(cfg["docs_root"].rstrip("/") + "/")]
        cand += [os.path.join(root, x) for x in list(cfg["live_docs"]) + list(cfg["budgets"])]
    seen, out = set(), []
    for p in cand:
        if not os.path.exists(p):
            continue
        rp = rel(root, p)
        if rp in seen or is_archive(rp, cfg):
            continue
        seen.add(rp)
        out.append(p)
    return out


def check_size(root, cfg, rep):
    for p in size_targets(root, cfg):
        rp = rel(root, p)
        text = read(p)
        lines = text.count("\n") + 1
        budget = None
        for k, v in (cfg.get("budgets") or {}).items():
            if os.path.normpath(k.replace("\\", "/")) == rp:
                budget = v
                break
        if budget:
            cap_lines = budget.get("lines", 10 ** 9)
            cap_bytes = budget.get("bytes", 10 ** 9)
            if lines > cap_lines:
                rep.fail("size", "%s::lines" % rp, "%s %d 行，超过硬预算 %d 行" % (rp, lines, cap_lines))
            if len(text.encode("utf-8")) > cap_bytes:
                rep.fail("size", "%s::bytes" % rp, "%s %dKB，超过硬预算 %dKB"
                         % (rp, len(text.encode("utf-8")) // 1024, cap_bytes // 1024))
            continue
        if lines > cfg["size_hard_lines"] and "单页理由：" not in text:
            rep.fail("size", "%s::hard" % rp, "%s %d 行 > %d 且无「单页理由：」" % (rp, lines, cfg["size_hard_lines"]))
        elif lines > cfg["size_warn_lines"]:
            rep.warn("%s %d 行（> %d），先判断能否按职责合并" % (rp, lines, cfg["size_warn_lines"]))


def check_archive(root, cfg, rep):
    ad = os.path.join(root, cfg["archive_dir"])
    if not os.path.isdir(ad):
        return
    idx_text = read(os.path.join(root, cfg["archive_index"]))
    for f in sorted(os.listdir(ad)):
        if not f.endswith(".md") or f == "README.md":
            continue
        text = read(os.path.join(ad, f))
        if "🗄️" not in head_block(text, 20):
            rep.fail("archive", f, "%s/%s 缺 🗄️ 归档注记（写原因与取代者）" % (cfg["archive_dir"], f))
        if f not in idx_text:
            rep.fail("archive", "index::" + f, "%s/%s 未登记进 %s" % (cfg["archive_dir"], f, cfg["archive_index"]))
    for m in ARCHIVE_ROW_RE.finditer(idx_text):
        name = m.group(1)
        if name.startswith(("archive/", "../")) or "/" in name:
            continue
        if not os.path.exists(os.path.join(ad, name)):
            rep.fail("index", name, "%s 登记了不存在的 %s" % (cfg["archive_index"], name))


def check_stale(root, cfg, rep):
    today = date.today()
    for rp in cfg["live_docs"]:
        p = os.path.join(root, rp)
        if not os.path.exists(p):
            continue
        v = parse_head_field(read(p), "更新") or ""
        m = re.search(r"(\d{4}-\d{2}-\d{2})", v)
        if not m:
            rep.warn("%s 的「更新」不是日期：%s" % (rp, v or "空"))
            continue
        d = datetime.strptime(m.group(1), "%Y-%m-%d").date()
        age = (today - d).days
        if age > cfg["stale_days"]:
            rep.warn("%s 已 %d 天未实质更新（> %d），确认是否还成立" % (rp, age, cfg["stale_days"]))


def check_orphans(root, cfg, rep):
    if not cfg["check_orphans"]:
        return
    idx = read(os.path.join(root, cfg["index"]))
    if not idx:
        return
    docs = os.path.join(root, cfg["docs_root"])
    if not os.path.isdir(docs):
        return
    orphans = [f for f in sorted(os.listdir(docs))
               if f.endswith(".md") and f != "README.md" and f not in idx]
    if orphans:
        shown = "、".join(orphans[:8]) + ("…" if len(orphans) > 8 else "")
        rep.warn("%d 份未出现在 %s（孤儿）：%s" % (len(orphans), cfg["index"], shown))


def entry(kind, key):
    return "%s%s%s" % (kind, KIND_SEP, key)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", default=".")
    ap.add_argument("--config")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--update-baseline", action="store_true",
                    help="把当前 link/anchor/size 存量记入基线，并剔除已不再复现的条目")
    ap.add_argument("--quiet", action="store_true")
    a = ap.parse_args()
    root = os.path.abspath(a.root)
    cfg = load_config(root, a.config)
    allowed = set(cfg.get("baseline_kinds") or DEFAULTS["baseline_kinds"])
    bpath = cfg["baseline"]
    if not os.path.isabs(bpath):
        bpath = os.path.join(root, bpath)
    baseline = set()
    if os.path.exists(bpath):
        try:
            data = json.loads(read(bpath))
            baseline = set(data if isinstance(data, list) else list(data.keys()))
        except json.JSONDecodeError:
            baseline = set()

    rep = Report()
    check_links(root, cfg, rep)
    check_heads(root, cfg, rep)
    check_truth(root, cfg, rep)
    check_top(root, cfg, rep)
    check_size(root, cfg, rep)
    check_archive(root, cfg, rep)
    check_stale(root, cfg, rep)
    check_orphans(root, cfg, rep)

    current, live, suppressed = set(), [], []
    for kind, key, msg in rep.problems:
        e = entry(kind, key)
        if kind in allowed:
            current.add(e)
        if e in baseline or (kind in allowed and key in baseline):
            suppressed.append(msg)
        else:
            live.append(msg)

    if a.update_baseline:
        with open(bpath, "w", encoding="utf-8") as f:
            json.dump(sorted(current), f, ensure_ascii=False, indent=2)
        print("baseline: %d 条（新增 %d，剔除已修复 %d）-> %s"
              % (len(current), len(current - baseline), len(baseline - current), cfg["baseline"]))

    total_md = sum(1 for _ in iter_md(root, cfg))
    if a.json:
        print(json.dumps({"ok": not live, "problems": live, "suppressed": suppressed,
                          "warnings": rep.warnings, "markdown_files": total_md},
                         ensure_ascii=False, indent=2))
    else:
        if not a.quiet:
            for w in rep.warnings:
                print("ℹ %s" % w)
            for s in suppressed:
                print("· 存量（基线内）：%s" % s)
        for msg in live:
            print("✗ %s" % msg)
        if live:
            print("\n✗ 未通过：%d 项 / %d 份 Markdown（另有 %d 项在基线内）"
                  % (len(live), total_md, len(suppressed)))
        else:
            print("✓ 通过：%d 份 Markdown（%d 条提示，%d 条存量豁免）"
                  % (total_md, len(rep.warnings), len(suppressed)))
    sys.exit(1 if live else 0)


if __name__ == "__main__":
    main()
