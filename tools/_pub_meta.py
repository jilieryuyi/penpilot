# -*- coding: utf-8 -*-
"""出版级改造 A：六卷归属 + 每章 学习目标/难度/前置 元数据。"""
import pathlib
import re

root = pathlib.Path('office-kernel')

VOL = {
 'part00-intro.md': '第一卷 · 文档世界与基础原理',
 'ch01-format-map.md': '第一卷 · 文档世界与基础原理',
 'part02-foundation.md': '第一卷 · 文档世界与基础原理',
 'part03-ooxml.md': '第二卷 · 文档格式解析',
 'part04-binary-office.md': '第二卷 · 文档格式解析',
 'part05-pdf.md': '第二卷 · 文档格式解析',
 'part06-ebook.md': '第二卷 · 文档格式解析',
 'part07-comic-metafile.md': '第二卷 · 文档格式解析',
 'part08-lightweight-text.md': '第二卷 · 文档格式解析',
 'part09-model.md': '第三卷 · 统一文档模型与格式转换',
 'part10-layout.md': '第四卷 · 排版与渲染引擎',
 'part11-render.md': '第四卷 · 排版与渲染引擎',
 'part12-edit-product.md': '第五卷 · 编辑、回写与工程质量',
 'part13-methodology.md': '第五卷 · 编辑、回写与工程质量',
 'part17-architecture-perf.md': '第五卷 · 编辑、回写与工程质量',
 'part14-ai-bridge.md': '第六卷 · AI 原生文档内核',
 'part15-agent-tools.md': '第六卷 · AI 原生文档内核',
 'part16-sandbox-diff.md': '第六卷 · AI 原生文档内核',
 'appendix.md': '附录',
 'lab.md': '附录',
}

META = {
 'part00-intro.md': ('入门', ['说清为什么要在字节层自建内核，而不是调用现成 SDK',
                              '区分「能看」与「能改」两条数据流，及各自的判据',
                              '拿到全书共用的坐标系：解析深度、文档世界、能力层级'],
                     '无（具备基本编程能力即可）'),
 'ch01-format-map.md': ('入门', ['按字节形态把常见文档格式归入三种形态',
                                '建立「格式身份证表」：魔数、容器、文档世界、难度、能否写回',
                                '理解判定顺序为什么不能随意排列，并能在真实文件上验证'],
                        '第一章；会用命令行查看文件头'),
 'part02-foundation.md': ('进阶', ['完整拆开 ZIP/OPC 与 OLE2/CFB 两类容器',
                                  '处理文档加密、压缩与编码，不踩原生扩展的坑',
                                  '建立单位、度量与字体容器的统一口径'],
                          '第二章'),
 'part03-ooxml.md': ('深入', ['解析 OPC 包、Content Types 与关系网，理解「两份账」为何必须对齐',
                              '读懂 WordprocessingML 正文流、样式表与编号',
                              '掌握 xlsx 三张核心 part 与 pptx 继承链的差异'],
                     '第三章；熟悉 XML 命名空间'),
 'part04-binary-office.md': ('深入', ['定位 CFB 目录流、按 FIB 还原片段表与文本',
                                      '读出旧版 doc/xls/ppt 的结构化内容',
                                      '明确「归一化到 OOXML」的损失边界'],
                             '第三章、第四章'),
 'part05-pdf.md': ('深入', ['建立 PDF 对象模型与 xref / 对象流 / 增量更新的关系',
                            '解读内容流、字体编码与 ToUnicode，解决复制乱码',
                            '处理滤镜、图片与损坏文件，容错优先于严格校验'],
                   '第三章；了解 PostScript 基本概念会有帮助'),
 'part06-ebook.md': ('进阶', ['解析 EPUB 的 OCF 容器、OPF 清单与 NCX 导航',
                              '区分 MOBI7 与 KF8/AZW3 的判定与文本存储',
                              '处理 CHM/HTML Help 的目录与压缩流'],
                      '第三章；第六章（PDF 的对象与流思路可复用）'),
 'part07-comic-metafile.md': ('进阶', ['处理 CBZ/CBR 的页序与命名规约',
                                      '识别 PDG 归档与 DjVu 的分层编码',
                                      '解析 EMF/WMF 的记录结构与坐标'],
                              '第三章'),
 'part08-lightweight-text.md': ('进阶', ['掌握 RTF 的组、控制字与状态栈',
                                        '在 HTML/Markdown 解析里做正确的取舍',
                                        '把「容错优先」落成可测试的判定'],
                                '第三章'),
 'part09-model.md': ('深入', ['设计只存一份的语义真源，并划清与排版派生物的关系',
                              '实现元素、run、选择器与稳定地址',
                              '统一单位、坐标与编号空间，避免两处真源'],
                     '第二卷任一格式解析章节'),
 'part10-layout.md': ('深入', ['串起排版流水线，并说明每一段的可缓存性',
                               '做对字体度量与断行：禁则、混排、超长词',
                               '处理表格、浮动、分页分节与增量的依赖'],
                      '第十章'),
 'part11-render.md': ('深入', ['定下 Display list 契约：只描述画什么，不含画到哪',
                               '让 Canvas / SVG / 位图 / PDF 后端行为一致',
                               '处理文本选择、命中与剪裁的边界'],
                      '第十一章'),
 'part12-edit-product.md': ('深入', ['以 run 为最小单元做结构化编辑',
                                     '实现命中测试、选择与拖拽的交互模型',
                                     '打通回写与保真：改了什么、没改什么都能证明'],
                            '第十章、第十二章'),
 'part13-methodology.md': ('进阶', ['把主观判断换成可回归的量：断言、探针、基准',
                                    '建立保真度测试与视觉差异比对',
                                    '给性能设预算，并让回归门禁守住它'],
                           '第十一章（建议先读，再回看本章）'),
 'part14-ai-bridge.md': ('深入', ['说清为什么不把 XML 直接喂给模型',
                                  '实现不可变寻址，让多轮操作引用不失效',
                                  '设计降维与回编：语义损失可控、可校验'],
                         '第十三章'),
 'part15-agent-tools.md': ('深入', ['用三道闸拦住空转：轮次/调用数、停滞检测、事务边界',
                                    '给每个工具定契约：输入、输出、错误、幂等、代价',
                                    '快慢分离，让一次调用只做一件事'],
                           '第十五章'),
 'part16-sandbox-diff.md': ('深入', ['划定事务边界，并诚实说明回滚的边界',
                                      '维护字节/结构/像素三本账，各自能回答什么问题',
                                      '设计人机回环：建议稿、授权与可撤销'],
                           '第十六章'),
 'part17-architecture-perf.md': ('深入', ['复原运行形态的四次迁移及其触发条件',
                                          '处理大文档的流式与内存预算',
                                          '用可复现的 A/B 说明每一次优化与回滚'],
                                '第十一章、第十三章'),
 'appendix.md': ('参考', ['六个速查工具，按需跳读'], '无'),
 'lab.md': ('入门', ['四级实验：认得字节 → 跑起来 → 加探针 → 加工具'], '第一至三章'),
}

def set_field(text, key, value_lines):
    """替换或插入一个 front matter 字段（value_lines 为完整 YAML 片段）。"""
    fm_end = text.index('\n---', 3)
    fm = text[:fm_end]
    body = text[fm_end:]
    pat = re.compile(r'^' + key + r':.*?(?=\n[A-Za-z_]+:\s|\Z)', re.M | re.S)
    block = '\n'.join(value_lines)
    if pat.search(fm):
        new_fm = pat.sub(block, fm, count=1)
    else:
        new_fm = fm + '\n' + block
    return new_fm + body

changed = 0
for name, vol in VOL.items():
    p = root / name
    t = p.read_text(encoding='utf-8')
    level, goals, prereq = META[name]
    t = set_field(t, 'vol', ['vol: "%s"' % vol])
    t = set_field(t, 'level', ['level: "%s"' % level])
    t = set_field(t, 'prereq', ['prereq: "%s"' % prereq])
    t = set_field(t, 'goals', ['goals:'] + ['  - "%s"' % g for g in goals])
    p.write_text(t, encoding='utf-8', newline='\n')
    changed += 1

print('已改写', changed, '个文件')
