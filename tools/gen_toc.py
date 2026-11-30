#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
生成中英文站点的二级小节索引：_data/toc.json

用法（改完正文之后执行一次）：
    jekyll build
    python tools/gen_toc.py
    jekyll build

原理：从 Jekyll 已生成的 HTML 中提取 h2 的 id 与标题。
中文和英文页面分别扫描，但统一写入 toc.json，供 sidebar.html 按页面 URL 查找。
"""
import json
import os
import re
import sys
import glob

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SITE = os.path.join(ROOT, "_site")

LANGUAGES = [
    ("office-kernel", "office-kernel", "/office-kernel/"),
    ("en/office-kernel", "en/office-kernel", "/en/office-kernel/"),
]


def main():
    if not os.path.isdir(SITE):
        sys.exit("找不到 _site，先跑一次 jekyll build")

    pages = []
    for site_rel, source_rel, url_prefix in LANGUAGES:
        site_dir = os.path.join(SITE, site_rel)
        source_dir = os.path.join(ROOT, source_rel)
        for html_path in sorted(glob.glob(os.path.join(site_dir, "*.html"))):
            name = os.path.basename(html_path)
            source_path = os.path.join(source_dir, name[:-5] + ".md")
            if not os.path.exists(source_path):
                continue

            with open(html_path, encoding="utf-8") as fp:
                html = fp.read()

            sections = re.findall(r'<h2 id="([^"]+)">(.+?)</h2>', html)
            pages.append({
                "url": url_prefix + name,
                "sections": [
                    {
                        "id": section_id,
                        "title": re.sub(r"<[^>]+>", "", title).strip(),
                    }
                    for section_id, title in sections
                ],
            })

    pages.sort(key=lambda page: page["url"])
    out_dir = os.path.join(ROOT, "_data")
    os.makedirs(out_dir, exist_ok=True)
    out_path = os.path.join(out_dir, "toc.json")
    with open(out_path, "w", encoding="utf-8") as fp:
        json.dump({"pages": pages}, fp, ensure_ascii=False, indent=2)
        fp.write("\n")

    total = sum(len(page["sections"]) for page in pages)
    print("%d 页 / %d 条小节（中英文）-> %s" % (len(pages), total, out_path))


if __name__ == "__main__":
    main()
