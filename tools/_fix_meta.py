import re, pathlib

p = pathlib.Path('index.md')
t = p.read_text(encoding='utf-8')
t = re.sub(r'\n\s*<div class="rm-arrow">→</div>', '', t)
p.write_text(t, encoding='utf-8', newline='\n')
print('arrows left:', 'rm-arrow' in t)

MM = ('入门', ['先要直觉：8 个类比各自对应哪一层', '知道每个类比在哪里失效'], '无')
PM = ('进阶', ['按「症状 → 误判 → 真因 → 判据」复盘 9 个真实事故', '识别自己排查时的第一反应错在哪'], '第一至三章')
for name, (lv, goals, pre) in {'mental-models.md': MM, 'postmortems.md': PM}.items():
    q = pathlib.Path('office-kernel') / name
    s = q.read_text(encoding='utf-8')
    if 'level:' in s:
        print('skip', name)
        continue
    s = s.replace('book: true\n', 'book: true\nlevel: "%s"\n' % lv, 1)
    s = s.replace('---\n\n', 'prereq: "%s"\ngoals:\n%s\n---\n\n' % (pre, '\n'.join('  - "%s"' % g for g in goals)), 1)
    q.write_text(s, encoding='utf-8', newline='\n')
    print('meta ->', name)
