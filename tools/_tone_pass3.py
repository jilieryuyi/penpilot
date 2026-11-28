# -*- coding: utf-8 -*-
import pathlib

PAIRS = {
'office-kernel/README.md': [
    ('**用词替换约定**（口语 → 出版表述）：手搓 → 自主实现 / 从零构建；实现经验 → 工程实践与经验总结；典型故障 → 典型故障 / 实现陷阱；无法正确提取的文本 → 无法正确提取的文本内容；死循环问题分析 → 死循环问题分析；把内核借出去 → 内核能力的外部集成；三类成本 → 三类工程代价。',
     '**用词约定**（口语表述 → 出版表述）：手搓 → 自主实现 / 从零构建；血泪经验 → 工程实践与实测记录；翻车点 → 典型故障；天书 → 无法正确提取的文本；死循环解剖 → 死循环问题分析；把内核借出去 → 内核能力的外部集成；三笔债 → 三类工程成本。'),
],
'office-kernel/OUTLINE.md': [
    ('| 1.1 | 为什么手搓 |', '| 1.1 | 为什么自己实现 |'),
],
'office-kernel/part00-intro.md': [
    ('### 关键认知："能看"和"能改"是两个量级', '### 「能看」与「能改」的工作量差异'),
    ('很多人以为把文档渲染出来就接近完工了 —— 其实刚到半山腰。',
     '把文档渲染出来只完成了前半程，回写与保真验证构成后半程。'),
    ('### 一个反直觉的结论', '### 读取方式对写回的影响'),
],
'about.md': [
    ('《手搓 Office 内核》的在线阅读版，用 **GitHub Pages + Jekyll** 生成，没有后端，全部内容都是仓库里的 Markdown。',
     '《文档引擎：从文件解析到排版渲染与智能编辑》的在线阅读版，用 **GitHub Pages + Jekyll** 生成，没有后端，内容全部来自仓库中的 Markdown。'),
],
'README.md': [
    ('《手搓 Office 内核》——从字节到像素，用 Go 实现一个能打开、能排版、能编辑、能回写的文档引擎。',
     '《文档引擎：从文件解析到排版渲染与智能编辑》——用 Go 实现一个能解析、能排版、能编辑、能回写的文档引擎。在线阅读版位于 `books/`。'),
],
}

for f, pairs in PAIRS.items():
    p = pathlib.Path(f)
    t = p.read_text(encoding='utf-8')
    n = 0
    for a, b in pairs:
        if a in t:
            t = t.replace(a, b); n += 1
        else:
            print('[MISS]', p.name, a[:32])
    p.write_text(t, encoding='utf-8', newline='\n')
    print('%-24s %d/%d' % (p.name, n, len(pairs)))
