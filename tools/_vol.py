# -*- coding: utf-8 -*-
"""上卷/中卷/下卷 → 第一卷/第二卷/第三卷（连续编号）。"""
import pathlib

ROOT = pathlib.Path('.')
TARGETS = list(ROOT.glob('office-kernel/*.md')) + [
    ROOT / 'index.md', ROOT / 'catalog.md',
    ROOT / '_data/toc.json', ROOT / 'assets/css/style.css',
]
MAP = [('上卷', '第一卷'), ('中卷', '第二卷'), ('下卷', '第三卷')]

changed = 0
for p in TARGETS:
    if not p.exists():
        continue
    t = p.read_text(encoding='utf-8')
    n = t
    for a, b in MAP:
        n = n.replace(a, b)
    if n != t:
        p.write_text(n, encoding='utf-8', newline='\n')
        changed += 1
        print('改', p)
print('文件数', changed)
