# -*- coding: utf-8 -*-
"""抽取每章的导语块（H1 之后、第一个二级标题之前），供逐章改写。"""
import pathlib, re

for p in sorted(pathlib.Path('office-kernel').glob('*.md')):
    t = p.read_text(encoding='utf-8')
    m = re.search(r'^# .+$', t, re.M)
    if not m:
        continue
    rest = t[m.end():]
    n = re.search(r'^## ', rest, re.M)
    block = rest[: n.start()] if n else rest[:1200]
    body = [l for l in block.split('\n') if l.strip() and not l.startswith('> **导航**') and not l.startswith('> **上一章**') and 'qr-float' not in l and l.strip() != '---']
    print('==== ' + p.name)
    print('\n'.join(body[:9]))
    print()
