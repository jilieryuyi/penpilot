# -*- coding: utf-8 -*-
"""按 _data/book.yml（唯一真源）对齐 front matter 的卷归属与短卷名。"""
import pathlib, re

MAP = {
    'part00-intro.md': ('第一卷 · 文档世界与基础原理', '第一卷 · 基础原理'),
    'ch01-format-map.md': ('第一卷 · 文档世界与基础原理', '第一卷 · 基础原理'),
    'part02-foundation.md': ('第一卷 · 文档世界与基础原理', '第一卷 · 基础原理'),
    'part03-ooxml.md': ('第二卷 · 文档格式解析', '第二卷 · 格式解析'),
    'part04-binary-office.md': ('第二卷 · 文档格式解析', '第二卷 · 格式解析'),
    'part05-pdf.md': ('第二卷 · 文档格式解析', '第二卷 · 格式解析'),
    'part06-ebook.md': ('第二卷 · 文档格式解析', '第二卷 · 格式解析'),
    'part07-comic-metafile.md': ('第二卷 · 文档格式解析', '第二卷 · 格式解析'),
    'part08-lightweight-text.md': ('第二卷 · 文档格式解析', '第二卷 · 格式解析'),
    'part09-model.md': ('第三卷 · 统一模型与排版渲染', '第三卷 · 模型与排版'),
    'part10-layout.md': ('第三卷 · 统一模型与排版渲染', '第三卷 · 模型与排版'),
    'part11-render.md': ('第三卷 · 统一模型与排版渲染', '第三卷 · 模型与排版'),
    'part12-edit-product.md': ('第四卷 · 编辑、回写与工程质量', '第四卷 · 编辑与质量'),
    'part13-methodology.md': ('第四卷 · 编辑、回写与工程质量', '第四卷 · 编辑与质量'),
    'part14-ai-bridge.md': ('第五卷 · AI 原生文档内核', '第五卷 · AI 内核'),
    'part15-agent-tools.md': ('第五卷 · AI 原生文档内核', '第五卷 · AI 内核'),
    'part16-sandbox-diff.md': ('第五卷 · AI 原生文档内核', '第五卷 · AI 内核'),
    'part17-architecture-perf.md': ('第六卷 · 架构演进与性能', '第六卷 · 架构与性能'),
    'appendix.md': ('附录', '附录'),
    'lab.md': ('附录', '附录'),
    'references.md': ('附录', '附录'),
    'mental-models.md': ('前言', '前言'),
    'postmortems.md': ('前言', '前言'),
}

for name, (vol, short) in MAP.items():
    p = pathlib.Path('office-kernel') / name
    t = p.read_text(encoding='utf-8')
    t = re.sub(r'^vol: .*$', 'vol: "%s"' % vol, t, count=1, flags=re.M)
    if re.search(r'^vol_short:', t, re.M):
        t = re.sub(r'^vol_short: .*$', 'vol_short: "%s"' % short, t, count=1, flags=re.M)
    else:
        t = re.sub(r'^(vol: .*)$', r'\1\nvol_short: "%s"' % short, t, count=1, flags=re.M)
    p.write_text(t, encoding='utf-8', newline='\n')

# book.yml：第六卷去掉「硬仗」；各卷 promise/keys 保持原有描述
p = pathlib.Path('_data/book.yml')
t = p.read_text(encoding='utf-8')
t = t.replace('name: 架构演进与性能硬仗', 'name: 架构演进与性能')
p.write_text(t, encoding='utf-8', newline='\n')
print('done')
