#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
生成左侧目录的二级小节索引：_data/toc.json

用法（改完正文之后执行一次）：
    jekyll build
    python tools/gen_toc.py
    jekyll build

原理：正文里每个 `## 3.1 xxx` 会被 kramdown 生成 `<h2 id="31-xxx">`，
脚本把已经构建好的 HTML 里的这些 id + 标题抓出来，写进 _data/toc.json，
侧边栏 sidebar.html 再按页面 url 取对应的小节列表。
"""
import json
import os
import re
import sys
import glob

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SITE = os.path.join(ROOT, "_site")
SRC_DIR = os.path.join(ROOT, "office-kernel")

def main():
    if not os.path.isdir(SITE):
        sys.exit("找不到 _site，先跑一次 jekyll build")
    pages = []
    for f in sorted(glob.glob(os.path.join(SITE, "office-kernel", "*.html"))):
        name = os.path.basename(f)
        if not os.path.exists(os.path.join(SRC_DIR, name[:-5] + ".md")):
            continue
        text = open(f, encoding="utf-8").read()
        secs = re.findall(r'<h2 id="([^"]+)">(.+?)</h2>', text)
        pages.append({
            "url": "/office-kernel/" + name,
            "sections": [
                {"id": i, "title": re.sub(r"<[^>]+>", "", t).strip()}
                for i, t in secs
            ],
        })
    out_dir = os.path.join(ROOT, "_data")
    os.makedirs(out_dir, exist_ok=True)
    out = os.path.join(out_dir, "toc.json")
    with open(out, "w", encoding="utf-8") as fp:
        json.dump({"pages": pages}, fp, ensure_ascii=False, indent=2)
    total = sum(len(p["sections"]) for p in pages)
    print("%d 页 / %d 条小节 -> %s" % (len(pages), total, out))

if __name__ == "__main__":
    main()
