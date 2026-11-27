# -*- coding: utf-8 -*-
"""清理旧式 <a id="x"></a> 占位锚点（标题已带显式 {#x}），并核对没有丢失目标。"""
import re
import pathlib

stub_ids = set()
heading_ids = set()
for p in sorted(pathlib.Path("office-kernel").glob("*.md")):
    t = p.read_text(encoding="utf-8")
    heading_ids |= set(re.findall(r'\{#([\w\-]+)\}', t))
    stub_ids |= set(re.findall(r'^<a id="([^"]+)"></a>\s*$', t, re.M))

lost = stub_ids - heading_ids
print("stub 锚点:", len(stub_ids), " 标题已有:", len(heading_ids), " 无对应标题:", sorted(lost))

if not lost:
    for p in sorted(pathlib.Path("office-kernel").glob("*.md")):
        t = p.read_text(encoding="utf-8")
        new = re.sub(r'^<a id="[^"]+"></a>\s*\n', "", t, flags=re.M)
        if new != t:
            p.write_text(new, encoding="utf-8", newline="\n")
    print("已清理占位锚点")
