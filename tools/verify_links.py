# -*- coding: utf-8 -*-
"""校验 _site 内部锚点是否都能落到真实 id 上，并统计标题编号连续性。"""
import re
import pathlib
from collections import Counter

SITE = pathlib.Path("_site")
pages = {}
for f in SITE.rglob("*.html"):
    rel = "/" + f.relative_to(SITE).as_posix()
    pages[rel.replace("/index.html", "/")] = f

ids_cache = {}


def ids_of(path):
    if path not in ids_cache:
        ids_cache[path] = set(re.findall(r'id="([^"]+)"', path.read_text(encoding="utf-8", errors="ignore")))
    return ids_cache[path]


bad = Counter()
checked = 0
for url, f in pages.items():
    t = f.read_text(encoding="utf-8", errors="ignore")
    for m in re.finditer(r'href="(/penpilot[^"#]*)(#[^"]*)?"', t):
        target, frag = m.group(1), m.group(2)
        if not frag:
            continue
        base = target[len("/penpilot"):]
        key = base if base.endswith(".html") else base + "index.html"
        tf = SITE / key.lstrip("/")
        if not tf.exists():
            bad["miss-page:" + key] += 1
            continue
        checked += 1
        if frag[1:] not in ids_of(tf):
            bad[key + frag] += 1

print("锚点检查：共", checked, "条带锚链接，失败", sum(bad.values()))
for k, v in bad.most_common(20):
    print("  ", k, v)

print("\n各章 h2 编号：")
for f in sorted(pathlib.Path("office-kernel").glob("*.md")):
    hs = re.findall(r"^\s*##\s+(\d{1,2}\.\d{1,2})", f.read_text(encoding="utf-8"), re.M)
    if hs:
        chapters = {int(h.split(".")[0]) for h in hs}
        print("  %-28s %-6s 章号=%s 节=%d" % (f.name, hs[0], sorted(chapters), len(hs)))
