---
title: "第七章 电子书与帮助文档格式解析"
sub: "7"
vol: "第二卷 · 文档格式解析"
vol_short: "第二卷 · 格式解析"
order: 6
book: true
date: "2026-11-27"
desc: "介绍 EPUB、MOBI/KF8 电子书格式，以及 CHM 帮助文档的容器结构、内容组织和导航机制。"
tags: ["Office", "文档引擎"]
nav_prev: "/office-kernel/part05-pdf.html"
nav_prev_title: "第六章 PDF 文件结构与内容解析"
nav_next: "/office-kernel/part07-comic-metafile.html"
nav_next_title: "第八章 漫画文档与图形元文件格式"
level: "进阶"
prereq: "第三章；第六章（PDF 的对象与流思路可复用）"
goals:
  - "解析 EPUB 的 OCF 容器、OPF 包文档及导航结构"
  - "识别 MOBI7 与 KF8/AZW3 格式，并理解其文本数据组织方式"
  - "解析 CHM/HTML Help 的目录索引及压缩数据流"
---

<div class="qr-float">{% include qr.html %}</div>

# 第七章 电子书与帮助文档格式解析

> **导航**：[总目录]({{ '/catalog.html' | relative_url }})
> **上一章**：[第六章 PDF](part05-pdf.html) | **下一章**：[第八章 漫画文档与图形元文件格式](part07-comic-metafile.html)

电子书是流式排版（reflow）的典型应用。与固定版式文档不同，流式电子书主要由结构化内容、样式规则及资源引用组成，其页面数量和分页位置会随显示区域、字体及排版参数变化。页面边界由排版引擎根据当前显示条件计算，而非预先固定在文件中（见[11.8](part10-layout.html#ch-11-8)）。

---

## 7.1 EPUB 文件结构与内容组织 {#ch-7-1}

> **前置**：[3.1 ZIP 与 OPC](part02-foundation.html#ch-3-1) · [9.2 HTML 文档结构与内容解析](part08-lightweight-text.html#ch-9-2)
> **相关**：[9.3 Markdown 语法结构与解析](part08-lightweight-text.html#ch-9-3) · [13.3 编辑器内核](part12-edit-product.html#ch-13-3)

### 技术问题

EPUB 文件采用 ZIP 容器，但其内部组织遵循开放容器格式（OCF），并不采用 OOXML 所使用的 OPC 包规范：

```
mimetype                      ← 必须是第一个成员，且 STORE 不压缩，内容精确为 application/epub+zip
META-INF/container.xml        ← 指向 OPF
OEBPS/content.opf             ← 清单 + 阅读顺序 + 元数据
OEBPS/nav.xhtml               ← EPUB3 目录
OEBPS/toc.ncx                 ← EPUB2 目录（可能同时存在）
OEBPS/*.xhtml                 ← 正文
```

**两处硬约束**：`mimetype` 的"第一个 + STORE"（[3.1](part02-foundation.html#ch-3-1)），
以及 `container.xml` 是**唯一入口**（OPF 的路径不固定）。

### OPF 的四个子结构

| 结构 | 作用 | 陷阱 |
|---|---|---|
| `<metadata>` | 标题/作者/语言/标识符 | `dc:identifier` 有多个时，要靠 `<meta refines>` 找 primary |
| `<manifest>` | id → href → media-type | href 是**相对于 OPF 包文档的 URL 引用**；应按 URL/IRI 基准解析规则解析，再映射为 ZIP 成员路径，不能直接用 `path.Join` 代替 |
| `<spine>` | 阅读顺序（idref 列表） | `linear="no"` 的不算正文流程 |
| `<guide>` | 旧版阅读入口导航 | 已弃用，但部分出版物仍包含该结构 |

### EPUB 2 与 EPUB 3 的导航结构

EPUB2 用 `toc.ncx`（`navMap` → `navPoint` 嵌套），EPUB3 用 `nav.xhtml`（`<nav epub:type="toc">` 里的 `<ol>`）。

```
EPUB 2：由 spine 的 toc 属性指向 NCX
EPUB 3：由 manifest 中 properties="nav" 的项目标识导航文档
spine 决定阅读顺序；nav/NCX 提供目录层级，两者职责不同
```

仅根据 `nav.xhtml` 或 `toc.ncx` 是否存在，无法判断其是否为当前有效的导航来源。EPUB 2 通过 `spine` 的 `toc` 属性关联 NCX；EPUB 3 通过 `manifest` 项目的 `properties="nav"` 标识导航文档。`spine` 定义线性阅读顺序，导航文档描述目录层级，不能在二者不一致时简单用 `spine` 重建目录树。

### 渲染路径

EPUB 正文通常以 XHTML 或受约束的 HTML 内容组织。渲染流程需要解析文档结构与样式，再转换为内部流式文档模型。该模型可使分页、页码及页眉页脚等处理遵循统一的排版流程（[11.8](part10-layout.html#ch-11-8)）。

### 实现难点与验证方法

| 陷阱 | 症状 | 验证 |
|---|---|---|
| `mimetype` 被压缩 | 认不出是 EPUB | `epub.IsEpub` 读首成员 |
| 硬编码 `OEBPS/content.opf` | 部分书打不开 | 走 `container.xml` |
| 只读 `nav.xhtml` | 老书没有目录 | 双读 + 优先序 |
| 忽略 `linear="no"` | 封面/前言混进正文 | 读 spine 的 `linear` |
| XHTML 当 HTML 宽松解析 | 命名空间错、SVG 丢 | EPUB 是 XML，要严格 |

---

## 7.2 OpenDocument 文本格式解析 {#ch-7-2}

> **前置**：[3.1 ZIP 与 OPC](part02-foundation.html#ch-3-1)
> **相关**：[4.2 docx 正文](part03-ooxml.html#ch-4-2) · [10.3 双向转换](part09-model.html#ch-10-3)

### 技术问题

ODT 与 DOCX 均采用 ZIP 容器，并以 XML 部件组织正文和样式信息，但二者遵循不同的文档格式规范，元素、命名空间及样式继承机制并不相同。解析器可以复用通用的 XML 处理与文档模型组件，但不能将两种格式视为结构完全等价。

### 与 docx 的对应

| docx | odt | 差异 |
|---|---|---|
| `word/document.xml` | `content.xml`（`office:body/office:text`） | ODT 正文文件可包含自动样式定义；完整样式信息还可能位于独立的 `styles.xml` 部件 |
| `w:p` | `text:p` | — |
| `w:r` | `text:span` | 无属性的 run 可以省略 span |
| `w:tbl` | `table:table` | `table:table-column` 是独立的列定义 |
| `styles.xml` | `styles.xml` | ODT 有 `automatic-styles`（局部）与 `styles.xml`（全局）两层 |
| `numbering.xml` | `text:list-style` | ODF 将列表样式定义在样式相关结构中 |

### `mimetype` 与判定

`odt.IsOdtData` 不能仅依据 ZIP 文件签名作出判断，还应检查 `mimetype` 成员的内容及其存储方式。对于 ODT，`mimetype` 应声明相应的 OpenDocument 文本媒体类型。该判据用于在 ZIP 容器识别之后进一步区分具体文档格式，处理顺序见 [2.6](ch01-format-map.html#ch-2-6)。

### 大纲级别

ODT 标题元素不一定直接包含 `text:outline-level` 属性：

```xml
<text:h text:style-name="Heading_20_1">第一章</text:h>   ← 无 outline-level
```

在这种情况下，需要根据标题所引用的样式及其继承定义确定大纲级别。若解析器只读取元素自身的属性，可能遗漏由样式提供的标题层级信息。

### 实现难点与验证方法

| 陷阱 | 症状 | 验证 |
|---|---|---|
| 只按扩展名判 ODT | 别的 ZIP 当 ODT | 读 `mimetype` |
| 只读 `text:outline-level` | 目录为空 | 回退到样式名 |
| 忽略 `automatic-styles` | 局部格式丢失 | 两份样式表都合并 |
| 列宽当表格属性 | 表格列宽错 | `table:table-column` |

---

## 7.3 PalmDB 数据库结构 {#ch-7-3}

> **前置**：[3.5 压缩](part02-foundation.html#ch-3-5)
> **相关**：[7.4 MOBI7 文件结构与内容解析](#ch-7-4) · [7.5 KF8/AZW3](#ch-7-5)

### 技术问题

MOBI、AZW、AZW3 和部分 PRC 文件采用 Palm Database（PalmDB）记录容器组织数据。针对这类文件，可将数据库头、记录目录和记录读取封装为公共解析层，再由上层格式解析器处理各自的内容结构。

### 结构

```
PalmDBHeader(78B)
 ├─ name[32]          数据库名
 ├─ type[4] / creator[4]   ← "BOOK" / "MOBI" 就在这里
 ├─ numRecords uint16
 └─ ...
RecordInfoList        ← 每条 8 字节：offset uint32 + attr uint8 + uniqueID 3B
Record[0]             ← PalmDOC 头（含压缩方式、文本长度、记录数）
Record[1..]           ← 文本记录（每片通常 ≤4096 字节）
```

### 容器与内容格式的识别依据

| 判据 | 结论 |
|---|---|
| `creator == "MOBI"` @ 偏移 64 | MOBI 格式 |
| `dat[60:68] == "BOOKMOBI"` | MOBI 格式（最常见） |
| `Record[0]` 的 `compression` 字段 | 1 = 无压缩，2 = PalmDOC，17480 = HUFF/CDIC |
| 偏移 0xF2 附近是 `"TEXtREAd"` | 这是 **PalmDOC**（无 MOBI 头） |

本节列出的字段可用于进一步识别 PalmDB 容器中的 MOBI 相关数据；具体判定仍应结合记录目录及 MOBI 头部结构，不能仅凭单一字段确定完整版本。

### 实现难点与验证方法

| 陷阱 | 症状 | 验证 |
|---|---|---|
| 记录偏移当绝对位置 | 全乱 | 偏移是**文件内绝对偏移**，不是相对表 |
| 忽略 `numRecords` 与实际不符 | 越界 | 用 `min(numRecords, 可读条数)` |
| 把 PalmDOC 当归档 | 只有文字没有图 | PalmDOC 是"纯文本电子书" |

---

## 7.4 MOBI7 文件结构与内容解析 {#ch-7-4}

> **前置**：[7.3](#ch-7-3) · [3.5 PalmDOC / HUFF](part02-foundation.html#ch-3-5)
> **相关**：[7.5 KF8/AZW3](#ch-7-5)

### 技术问题

MOBI7 以文本记录为主要内容载体，同时通过独立记录或索引结构组织图片、目录及其他资源。不同生成工具和版本可能采用不同的结构变体，解析时需要依据头部字段与记录索引确定各结构的位置。

### 关键结构

| 结构 | 位置 | 作用 |
|---|---|---|
| **PalmDOC 头** | Record[0] | `compression`、`textLength`、`textRecordCount`、`recordSize` |
| **MOBI 头** | Record[0] 偏移 16 起 | `headerLength`、`textEncoding`（1252 或 65001）、`firstImageIndex`、`firstNonBookIndex`、`fullNameOffset/Length` |
| **EXTH** | MOBI 头之后 | 键值对：作者、出版商、ISBN、封面索引… |
| **INDX** | 单独记录 | 索引头；NCX 目录与"图片/位置映射"都靠它 |
| **FDST / FLIS / FCIS** | 记录里 | 流式分片信息（用于"边下边读"） |

### 文字解码

```
Record[1 .. textRecordCount] 依次解压 → 拼接 → 截断到 textLength
再按 textEncoding 解码（1252 = CP1252，65001 = UTF-8）
```

解压并拼接文本记录后，应依据 `textLength` 校验有效文本长度，避免将记录填充数据误作为正文内容。对于长度不匹配的文件，还应记录异常并按既定容错策略处理。

### 图片定位

MOBI7 正文中的图片通常通过记录索引引用独立的图片数据记录：

```
<IMG recindex="00001">  →  record = firstImageIndex + recindex - 1
```

`recindex` 的起始值及其与图片记录的对应关系应按 MOBI 规范解释。解析器需要识别正文中的图像引用，并将其解析为相应记录；若未处理这些引用，正文可能只显示文本而缺少图片。

### 实现难点与验证方法

| 陷阱 | 症状 | 验证 |
|---|---|---|
| 不截断 `textLength` | 末尾乱码 | 截断 |
| `recindex` 从 0 算 | 图片全错一张 | 从 1 开始 |
| `textEncoding` 当 UTF-8 | 西文变乱码 | 读字段 |
| EXTH 长度或尾部填充处理错误 | 后续字段错位 | 按记录长度顺序读取；仅在整个 EXTH 区块末尾处理 4 字节对齐填充 |

### 工程实现分析：记录级错误隔离机制

PalmDOC 解压过程主要处理字面数据、短距离复制和回溯复制等指令。`mobi/palmdoc.go` 在部分异常输入分支中提供了容错处理，下面的代码展示了截断数据的处理方式：

```go
case c >= 0x01 && c <= 0x08:
    n := int(c)
    if i+n > len(src) {
        // Tolerate truncated trailing literals (common when trailing-entry
        // stripping is imperfect) instead of failing the whole book.
        if i < len(src) {
            out = append(out, src[i:]...)
        }
        return out, nil          // 返回已解码内容，不返回错误
    }
```

```go
case c >= 0x80 && c <= 0xbf:
    ...
    if distance == 0 || distance > len(out) {
        // Trailing garbage / imperfect strip: stop this record, keep what we have.
        return out, nil
    }
```

这段实现体现了两项容错策略：

**① 对部分截断数据，函数可能返回已解码内容而不返回错误。** 这种策略可以提高内容可用性，但也会降低调用方感知数据异常的能力。若采用该策略，应同时提供截断状态、诊断信息或日志，避免上层将部分结果误认为完整内容。

**② 注释指出，异常可能与记录尾部裁剪不完整有关。** 当记录末尾残留不完整的压缩指令时，解压器可能在处理最后一条记录时遇到截断。是否属于可容忍的尾部数据，应结合格式约定、记录长度及解码上下文判断，不能一概视为格式允许的情况。

这一处理方式与 [3.2 CFB 流读取](part02-foundation.html#ch-3-2) 中的读取边界检查形成对照：

| 场景 | 正确反应 |
|---|---|
| 结构层（容器、索引）错 | 先怀疑自己读多了（见 3.2 的四层分工） |
| 内容层（文本流）尾部错 | 保留已解出的部分，继续（本节） |

容错策略应根据数据结构及错误影响范围确定。索引或容器结构异常可能影响后续对象定位，不宜直接忽略；局部内容记录的截断则可在明确标记不完整状态的前提下保留已解码部分。

与 `textLength` 校验配合，可以减少填充字节进入正文的情况，并对剩余的截断指令实施受控处理。实现时应保留异常诊断信息，以便区分正常的记录尾部处理与真实的数据损坏。

---

## 7.5 KF8 / AZW3 文件结构与内容解析 {#ch-7-5}

> **前置**：[7.4](#ch-7-4) · [9.2 HTML 文档结构与内容解析](part08-lightweight-text.html#ch-9-2)
> **相关**：[2.4 嗅探顺序](ch01-format-map.html#ch-2-4) · [7.6 LIT/CHM](#ch-7-6)


![图 7-5](assets/fig-07-1-kf8-combo.svg)

*图 7-5　KF8 文件的双段结构与「这就是一本 combo」需要同时成立的三条判据*

### 技术问题

部分 AZW3 文件采用兼容性双段布局，在同一 PalmDB 容器中同时包含 MOBI7 与 KF8 内容。解析器需要识别 KF8 段的边界及其索引信息，避免将旧格式数据误判为 KF8 内容。

### 三个判据（必须同时考虑）

```
① 偏移 0xF8 的 FileVersion == 8
② 存在 "BOUNDARY" 记录（Record[0] 的某字段指向它）
③ EXTH 记录 121（KF8 Boundary）的值 != 0xFFFFFFFF，且该偏移处确实是 KF8 段头
```

其中，EXTH 记录 121 的值需要按该字段的定义解释。若其值为 `0xFFFFFFFF`，表示相应边界信息未提供；不能仅凭 `FileVersion` 字段判断文件中一定存在可解析的 KF8 段。实际识别还应验证边界记录及目标位置处的数据结构。

### KF8 段的结构

```
BOUNDARY 记录 → KF8 段起点
KF8 段 = FDst 头 + FDST 记录 + 骨架（skeleton）+ 碎片（frag）
frag 表里每条：insertOffset + fragData → 拼回完整的 XHTML
```

Frag/Skeleton 机制将正文拆分为骨架内容与若干片段，再依据插入位置重建 XHTML。解析器应验证片段偏移、长度及拼接顺序，避免生成结构不完整或顺序错误的正文。

### 与 EPUB 的关系

KF8 正文采用基于 HTML/XHTML 的内容结构，并支持相应的 CSS 子集及部分专有标记。解析器应在保留原始语义的基础上处理专有元素，再将内容映射到内部流式文档模型。相关 HTML 解析基础见 [9.2](part08-lightweight-text.html#ch-9-2)。

### 实现难点与验证方法

| 陷阱 | 症状 | 验证 |
|---|---|---|
| 只看 `FileVersion` | 纯 MOBI7 被当 KF8，空白 | 三条判据同时成立 |
| 把 `0xFFFFFFFF` 当有效偏移 | 读越界 / panic | 哨兵先判 |
| Frag 按顺序拼不按 `insertOffset` | 章节乱序 | 按偏移插入 |
| `mbp:` 标签当未知元素丢 | 分页丢失 | 预转换 |

---

## 7.6 LIT 与 CHM 格式解析 {#ch-7-6}

> **前置**：[3.5 LZX](part02-foundation.html#ch-3-5)
> **相关**：[9.2 HTML 文档结构与内容解析](part08-lightweight-text.html#ch-9-2) · [8.4 WMF/EMF](part07-comic-metafile.html#ch-8-4)

### 技术问题

LIT 与 CHM 属于不同的文件格式体系，其内部结构和压缩机制并不相同。本节将二者并列介绍，是因为它们都涉及容器解析、目录或索引定位，以及 HTML 内容与资源读取等处理环节。

### LIT

```
ITOLITLS 头
 └─ 一个 CAB（Microsoft Cabinet）容器
     ├─ LZX 压缩（[3.5](part02-foundation.html#ch-3-5)）
     └─ 解出后是"LIT 内部文件系统"：
          /manifest      ← 文件清单
          / piece 表      ← 按 512B 切片的寻址表
          /*.htm 等
```

LIT 数据解包涉及 CAB 容器结构及 LZX 压缩数据处理。解析器需要正确处理压缩块类型、窗口参数和压缩单元边界；相关参数解释错误可能导致后续数据无法正确解码。

部分 LIT 文件还涉及额外的数据变换或加密处理。具体处理方式应依据文件版本及相应结构字段判断，不宜将其概括为所有 LIT 文件都必须执行的固定步骤。

### CHM

```
ITSF 头（版本 2 或 3）
 ├─ ITSP 头           ← 目录/内容两个"命名空间"
 ├─ 目录区（PMGL 页）  ← 文件名的 B 树索引
 └─ 内容区（PMGI 页）
```

基本读取流程为：解析 ITSF 头部，定位 ITSP 目录结构，遍历 PMGL 页面查找目标文件条目，再根据条目记录的数据位置与压缩信息读取并解码内容。

格式嗅探时，应优先检查 CHM 的 ITSF 文件标识，再判断普通 HTML 文本（[2.6](ch01-format-map.html#ch-2-6)）。这样可以避免将包含 HTML 片段或相关字节序列的二进制文件误判为 HTML。

### `.chw`

`.chw` 通常作为与 CHM 帮助文件配套的合并索引文件使用，并不包含完整的帮助主题正文。遇到此类文件时，应提示用户定位相应的 CHM 文件，而不是将其报告为普通的内容文档。

### 实现难点与验证方法

| 陷阱 | 症状 | 验证 |
|---|---|---|
| `ITSF` 判在 `IsHtml` 之后 | 有的 CHM 当成 HTML | 顺序见 [2.6](ch01-format-map.html#ch-2-6) |
| LZX 窗口大小读错 | 后半本书乱码 | `chm` 单测 |
| 仅解析一处 ITSP 结构 | 只能读取目录，无法访问内容 | 分别解析目录与内容相关结构 |
| `.chw` 报"不支持" | 用户以为文件坏了 | 给出正确提示 |

---

## 本章小结

1. EPUB 采用 OCF 容器组织资源，通过 OPF 描述元数据、资源清单和阅读顺序；导航结构需根据 EPUB 版本及包文档配置解析。
2. ODT 与 DOCX 可复用部分 XML 处理和文档模型组件，但需要分别实现格式映射；ODT 标题层级可能由样式继承提供。
3. 部分 MOBI 与 AZW 系列文件采用 PalmDB 记录容器；解析时应区分 PalmDOC 文本压缩、MOBI7 与 KF8 内容结构。
4. KF8 识别需要综合检查版本字段、边界记录及 EXTH 121 等信息，并验证对应数据结构。
5. LIT 与 CHM 均涉及容器、索引和 HTML 内容读取，但其容器结构与压缩机制不同，应分别实现相应的解包流程。

下一章离开文字：[第八章 漫画文档与图形元文件格式](part07-comic-metafile.html)。
