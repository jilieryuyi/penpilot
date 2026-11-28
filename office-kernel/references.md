---
title: "附录 H 参考文献与技术规范"
sub: "附H"
vol: "附录"
vol_short: "附录"
order: 20
book: true
date: "2026-11-28"
desc: "列出全书涉及的主要技术规范、开源参考实现及实验条件，并说明文献引用和版本标注方法。"
tags: ["Office", "文档引擎", "参考文献"]
level: "参考"
prereq: "无"
goals:
  - "区分技术规范要求、软件实现行为与本书实验结果三类结论来源"
  - "根据文件格式查阅相应标准文件及可复现的参考实现"
  - "优先使用标准文本、官方技术文档和可核验的项目资料作为参考来源"
nav_prev: "/office-kernel/lab.html"
nav_prev_title: "附录 G 实验台"
---

<div class="qr-float">{% include qr.html %}</div>

# 附录 H 参考文献与技术规范

本附录列出全书涉及的主要技术规范、参考实现和实验资料，并说明引用标记及版本信息的使用方法。对于涉及规范要求、软件行为或实验结果的技术结论，应明确其来源类型，以便读者核对原始资料。

## H.1 文献引用与版本标注规范

正文与表格里出现的结论，按三类来源标注，不得混用：

| 标记 | 含义 | 读者应如何理解 |
| --- | --- | --- |
| 〔规范〕 | 由标准文本明确规定或允许的行为 | 可依赖，但要注意实现偏差 |
| 〔实现〕 | 主流软件（Word、LibreOffice、Acrobat 等）或开源库的实际行为 | 属于事实描述，可能随版本变化 |
| 〔实验〕 | 本书参考实现在受控环境下测得的结论 | 附条件成立，换环境需重测 |

引用时应区分规范要求与具体软件的实现行为。例如，图片资源通常存放在 `word/media/` 目录下属于常见实现方式；OOXML 的规范约束则主要体现在部件关系及目标引用机制上，不能将常见目录布局表述为规范强制要求。

## H.2 Office 文件格式与容器规范

| 规范 | 编号 | 本书用到的地方 |
| --- | --- | --- |
| Office Open XML | ECMA-376；ISO/IEC 29500 | 第四章 OOXML（docx / xlsx / pptx）、第十三章回写 |
| OPC（Open Packaging Conventions） | ECMA-376 Part 2 | 第三章容器、第四章关系网 |
| Strict 与 Transitional 两种 conformance | ISO/IEC 29500-1 附录 | 第四章兼容性讨论 |
| Markup Compatibility and Extensibility | ECMA-376 Part 3 | 第四章扩展节点处理 |
| OpenDocument Format | ISO/IEC 26300（ODF 1.2/1.3） | 第七章转换对照 |
| OLE2 / Compound File Binary | MS-CFB | 第五章旧二进制 Office |
| Word 97-2003 二进制格式 | MS-DOC；MS-XLS；MS-PPT | 第五章 |
| RTF | MS-RTF 规范 | 第九章轻量文本 |

## H.3 PDF 与图形文件格式规范

| 规范 | 编号 | 本书用到的地方 |
| --- | --- | --- |
| PDF 1.7 | ISO 32000-1 | 第六章对象、内容流、字体 |
| PDF 2.0 | ISO 32000-2 | 第六章增量更新与对象流 |
| PDF/A | ISO 19005 系列 | 生态章节（长期归档定位） |
| PDF/UA | ISO 14289 | 生态章节（无障碍与 Tagged PDF） |
| SVG | W3C SVG 1.1 / SVG 2 | 第十二章渲染后端 |
| XPS | ECMA-388 | 生态章节（固定页面与打印路径） |
| EMF / WMF | MS-EMF；MS-WMF | 第八章元文件 |
| DjVu | DjVuLibre 文档与格式说明 | 第八章扫描文档 |

## H.4 文本编码、字体与排版规范

| 规范/技术 | 出处 | 本书用到的地方 |
| --- | --- | --- |
| Unicode 行断规则 | UAX #14 | 第十一章断行 |
| 双向文本算法 | UAX #9 | 第十一章混排与 BiDi |
| 东亚字符宽度 | UAX #11 | 第十一章 CJK 宽度 |
| 文本分段 | UAX #29 | 第十一章字素簇 |
| OpenType / TrueType | OpenType spec（Microsoft / Adobe） | 第十一章字体度量、字形 |
| 文本整形 | HarfBuzz 文档 | 第十一章复杂脚本 |
| 字体加载与栅格化 | FreeType 文档 | 第十二章渲染 |
| 断行算法 | Knuth & Plass, *Breaking Paragraphs into Lines* (1981) | 第十一章最优断行 |

## H.5 文档安全与加密规范

| 主题 | 出处 | 本书用到的地方 |
| --- | --- | --- |
| XML 外部实体攻击 | OWASP XXE Prevention Cheat Sheet | 第十四章安全测试 |
| 压缩炸弹 | 各家解压库的资源上限实践 | 第十四章安全测试 |
| 宏与嵌入对象 | MS-OFFMACRO 等 | 第十四章安全测试 |

## H.6 开源项目与参考实现

本书的实现思路受以下项目启发，读到某段代码“为什么这样做”时，可直接对照：

- **LibreOffice**：最完整的开源文档套件，格式覆盖最广，可作为〔实现〕行为的参照。
- **Apache POI**：Java 侧的 OOXML 与旧二进制读写实现，适合对照部件与字段命名。
- **pdf.js / PDFBox / MuPDF**：三种不同取舍的 PDF 解析与渲染实现。
- **docx4j / python-docx**：较高层的 OOXML 对象模型，对照“模型层该抽象到什么程度”。
- **HarfBuzz / FreeType**：文本整形与字体处理的工业级实现。

> 说明：以上项目仅作为对照参考，本书代码为独立实现；引用其行为时一律标注〔实现〕。

## H.7 实验环境与结果复现条件

〔实验〕类结论成立的前提，需同时满足：

1. **字体环境固定**：同一字体文件、同一度量实现（不同字体版本的字宽可能差 1 个单位）。
2. **布局参数固定**：页面尺寸、边距、行距、缩放比一致。
3. **渲染后端与 DPI 固定**：像素级比较只在同一后端、同一 DPI 下有意义。
4. **版本记录**：被测软件（Word / LibreOffice / Acrobat）的版本号必须写明。

离开这四条，只能主张语义一致性与几何一致性，不能主张像素一致。
