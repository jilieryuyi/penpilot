# -*- coding: utf-8 -*-
"""把 front matter 里的 order 统一成整数（GH Pages 的 Jekyll 3.9 里
sort 混用 String/Integer 会直接丢条目，导致列表既不完整也不排序）。"""
import re
import pathlib

for p in pathlib.Path('office-kernel').glob('*.md'):
    t = p.read_text(encoding='utf-8')
    m = re.search(r'^order: *"(-?\d+)" *$', t, re.M)
    if not m:
        continue
    t = t[:m.start()] + 'order: ' + m.group(1) + t[m.end():]
    p.write_text(t, encoding='utf-8', newline='\n')
    print('改', p.name, '->', m.group(1))
