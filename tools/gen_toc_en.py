#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
把英文版页面的二级小节索引并入 _data/toc.json。

背景：tools/gen_toc.py 从构建好的 _site/*.html 里抓 <h2 id="...">，必须先
`jekyll build`。英文目录只在有 Jekyll 的环境里才能用同一路径生成，因此这里
直接读 en/office-kernel/*.md 的 `## ` 行，自己复算 kramdown 的 id：

  1. 有显式 `{#xxx}` 就用 xxx；
  2. 否则按 kramdown 自动 id 规则：小写 → 删掉非 [字母/数字/CJK/-] → 空格折成 "-"。

写回时只替换 url 以 /en/ 开头的条目，中文那 25 条原样保留。

用法：
    python tools/gen_toc_en.py            # 写入 _data/toc.json
    python tools/gen_toc_en.py --check    # 只比对，不写盘
"""
import glob
import json
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC_DIR = os.path.join(ROOT, "en", "office-kernel")
OUT = os.path.join(ROOT, "_data", "toc.json")

H2 = re.compile(r"^##\s+(.+?)\s*$")
EXPLICIT_ID = re.compile(r"\{#([^}]+)\}")


def auto_id(title):
    """复算 kramdown 的自动 id。"""
    s = title.lower()
    s = re.sub(r"[^\w\s-]|_", "", s, flags=re.UNICODE)  # \w 在 Python 里含 CJK
    s = re.sub(r"\s+", "-", s.strip())
    return s


def parse_page(path):
    sections = []
    for line in open(path, encoding="utf-8"):
        m = H2.match(line.rstrip("\n"))
        if not m:
            continue
        raw = m.group(1)
        idm = EXPLICIT_ID.search(raw)
        if idm:
            sid = idm.group(1)
            title = EXPLICIT_ID.sub("", raw).strip()
        else:
            title = raw.strip()
            sid = auto_id(title)
        # 去掉行内强调与代码记号
        title = re.sub(r"[*`]", "", title).strip()
        if sid:
            sections.append({"id": sid, "title": title})
    return sections


def main():
    check_only = "--check" in sys.argv[1:]
    pages = []
    for f in sorted(glob.glob(os.path.join(SRC_DIR, "*.md"))):
        name = os.path.basename(f)
        pages.append({
            "url": "/en/office-kernel/" + name[:-3] + ".html",
            "sections": parse_page(f),
        })

    data = {"pages": []}
    if os.path.exists(OUT):
        data = json.load(open(OUT, encoding="utf-8"))
    kept = [p for p in data.get("pages", []) if not p["url"].startswith("/en/")]
    merged = {"pages": kept + pages}

    if check_only:
        cur = [p for p in data.get("pages", []) if p["url"].startswith("/en/")]
        print("zh kept: %d, en now: %d, en on disk: %d" %
              (len(kept), len(cur), len(pages)))
        missing = [p["url"] for p in pages if p["url"] not in {q["url"] for q in cur}]
        print("stale/missing en entries:", missing or "none")
        return 0 if not missing else 1

    with open(OUT, "w", encoding="utf-8") as fp:
        json.dump(merged, fp, ensure_ascii=False, indent=2)
    total = sum(len(p["sections"]) for p in pages)
    print("%d en pages / %d sections -> %s (zh kept: %d)" %
          (len(pages), total, OUT, len(kept)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
