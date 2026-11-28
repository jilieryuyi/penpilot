# -*- coding: utf-8 -*-
"""栏目命名与文案口径：把统计真源与侧栏标题同步到出版物叫法。"""
import pathlib, re

# 1) 两个前置页归入「前言」分组
for name in ('mental-models.md', 'postmortems.md'):
    p = pathlib.Path('office-kernel') / name
    t = p.read_text(encoding='utf-8')
    t = t.replace('vol: "前言 · 速读与复盘"', 'vol: "前言"')
    t = re.sub(r'^vol_short: .*$', 'vol_short: "前言"', t, count=1, flags=re.M)
    t = t.replace('真实事故按同一套结构解剖，重点在“误判方向”那一节。',
                  '九个真实问题的记录：现象、误判方向、转折点与判据。')
    t = t.replace('按「症状 → 误判 → 真因 → 判据」复盘 9 个真实事故',
                  '按「现象 → 误判方向 → 转折点 → 真因 → 判据」读完 9 个真实问题')
    t = t.replace('心智模型', '基本概念')
    p.write_text(t, encoding='utf-8', newline='\n')
    print('front-matter ->', name)

# 2) book.yml 的说法
p = pathlib.Path('_data/book.yml')
t = p.read_text(encoding='utf-8')
t = t.replace('"18 章正文 · 6 卷 · 心智模型 8 · 事故解剖 9 · 附录 A–H"',
              '"18 章正文 · 6 卷 · 基本概念 8 · 开发案例 9 · 附录 A–H"')
t = t.replace('"18 章正文 + 心智模型 1 篇 + 事故解剖 1 篇 + 附录 3 页（A–F / G / H）"',
              '"18 章正文 + 基本概念 1 篇 + 开发案例 1 篇 + 附录 3 页（A–F / G / H）"')
p.write_text(t, encoding='utf-8', newline='\n')

# 3) check_stats 的词条
q = pathlib.Path('tools/check_stats.py')
s = q.read_text(encoding='utf-8')
s = s.replace('f"心智模型 {now.get(\'mental_models\')}"', 'f"基本概念 {now.get(\'mental_models\')}"')
s = s.replace('f"事故解剖 {now.get(\'postmortems\')}"', 'f"开发案例 {now.get(\'postmortems\')}"')
s = s.replace('f"心智模型 {now.get(\'mental_models\')} / 事故 {now.get(\'postmortems\')} / "',
              'f"基本概念 {now.get(\'mental_models\')} / 开发案例 {now.get(\'postmortems\')} / "')
q.write_text(s, encoding='utf-8', newline='\n')

# 4) 导航文案：章节表 → 目录
for f in ('_includes/sidebar.html', '_layouts/default.html', '404.md'):
    p = pathlib.Path(f)
    if not p.exists():
        continue
    t = p.read_text(encoding='utf-8')
    t2 = t.replace('>章节表</a>', '>目录</a>')
    if t2 != t:
        p.write_text(t2, encoding='utf-8', newline='\n')
        print('nav ->', f)
