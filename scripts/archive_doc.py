#!/usr/bin/env python3
"""archive_doc — 把一份已落地的文档移进归档区，一次做对三件事。

  python3 archive_doc.py --root /path/to/repo --file docs/Old-Plan.md \
      --reason "方案已全部落地" --successor docs/Handover.md [--date YYYY-MM-DD] [--dry-run]

1. 移到 <archive_dir>/<YYYY-MM-DD>-<原名>.md
2. 顶部（H1 之后）插入 "> 🗄️ **归档（日期）**：原因。**取代者**：..."
3. 在 <archive_index> 的表格追加一行

不改正文、不删内容；目标已存在则拒写。
"""
import argparse
import json
import os
import re
import sys
from datetime import date

DEFAULT_CFG = {"archive_dir": "docs/archive", "archive_index": "docs/archive/README.md"}
H1_RE = re.compile(r"^(#[^#\n].*)$", re.M)
DATE_PREFIX_RE = re.compile(r"^\d{4}-\d{2}-\d{2}-")


def read(p):
    with open(p, encoding="utf-8") as f:
        return f.read()


def load_cfg(root):
    cfg = dict(DEFAULT_CFG)
    p = os.path.join(root, ".docsgov.json")
    if os.path.exists(p):
        try:
            cfg.update(json.loads(read(p)))
        except json.JSONDecodeError as e:
            print("config error: %s: %s" % (p, e), file=sys.stderr)
            sys.exit(2)
    return cfg


def stamp(text, day, reason, successor):
    line = "> 🗄️ **归档（%s）**：%s。**取代者**：%s。" % (day, reason, successor or "无（就地冻结）")
    m = H1_RE.search(text)
    if m:
        return text[:m.end()] + "\n\n" + line + text[m.end():]
    return line + "\n\n" + text


def index_row(name, reason, successor):
    if successor:
        return "| `%s` | %s | `%s` |" % (name, reason, successor)
    return "| `%s` | %s | — |" % (name, reason)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", default=".")
    ap.add_argument("--file", required=True, help="要归档的文档（相对 root）")
    ap.add_argument("--reason", required=True)
    ap.add_argument("--successor", default="", help="取代它的文档（相对 root），可省")
    ap.add_argument("--date", default="", help="归档日期 YYYY-MM-DD，默认今天")
    ap.add_argument("--in-place", action="store_true",
                    help="文件已在归档区：只补 🗄️ 注记与索引登记，不移动")
    ap.add_argument("--dry-run", action="store_true")
    a = ap.parse_args()

    root = os.path.abspath(a.root)
    cfg = load_cfg(root)
    day = a.date or date.today().isoformat()
    try:
        date.fromisoformat(day)
    except ValueError:
        print("bad --date: %s (want YYYY-MM-DD)" % day, file=sys.stderr)
        sys.exit(2)

    src = os.path.normpath(os.path.join(root, a.file))
    if not os.path.isfile(src):
        print("not found: %s" % a.file, file=sys.stderr)
        sys.exit(2)
    archive_abs = os.path.join(root, cfg["archive_dir"])
    inside = os.path.commonpath([src, archive_abs]) == archive_abs
    if inside and not a.in_place:
        print("already archived: %s（补注记用 --in-place）" % a.file, file=sys.stderr)
        sys.exit(2)
    if a.in_place and not inside:
        print("--in-place 只用于归档区内的文件：%s" % a.file, file=sys.stderr)
        sys.exit(2)

    name = os.path.basename(src)
    if inside:
        dst = src
    else:
        if not DATE_PREFIX_RE.match(name):
            name = "%s-%s" % (day, name)
        dst = os.path.join(archive_abs, name)
        if os.path.exists(dst):
            print("target exists: %s" % os.path.relpath(dst, root), file=sys.stderr)
            sys.exit(2)

    successor = ""
    if a.successor:
        succ_abs = os.path.normpath(os.path.join(root, a.successor))
        if not os.path.exists(succ_abs):
            print("successor not found: %s" % a.successor, file=sys.stderr)
            sys.exit(2)
        successor = os.path.relpath(succ_abs, archive_abs).replace(os.sep, "/")

    cur = read(src)
    head = "\n".join(cur.split("\n")[:20])
    new_text = cur if "🗄️" in head else stamp(cur, day, a.reason, successor)

    idx_path = os.path.join(root, cfg["archive_index"])
    idx = read(idx_path) if os.path.exists(idx_path) else (
        "# 归档区\n\n| 文件 | 性质 | 现行取代者 |\n| --- | --- | --- |\n")
    row = index_row(name, a.reason, successor)
    if name in idx:
        print("warn: %s 已在索引里" % name, file=sys.stderr)
    if not idx.endswith("\n"):
        idx += "\n"
    idx += row + "\n"

    rel_dst = os.path.relpath(dst, root).replace(os.sep, "/")
    if a.dry_run:
        print("[dry-run] %s -> %s" % (a.file, rel_dst))
        print("[dry-run] 追加索引行：%s" % row)
        return

    os.makedirs(archive_abs, exist_ok=True)
    with open(dst, "w", encoding="utf-8") as f:
        f.write(new_text)
    if not inside:
        os.remove(src)
    with open(idx_path, "w", encoding="utf-8") as f:
        f.write(idx)
    if inside:
        print("annotated: %s" % rel_dst)
    else:
        print("archived: %s -> %s" % (a.file, rel_dst))
    print("indexed:  %s" % cfg["archive_index"])


if __name__ == "__main__":
    main()
