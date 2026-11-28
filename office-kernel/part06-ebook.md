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

电子书是流式排版（reflow）的典型应用。与固定版式文档不同，电子书通常由结构化内容和样式规则组成，页面数量及分页位置会随显示区域、字体和排版参数变化。对于流式文档，页面位置由排版过程动态计算，而不是预先存储在文件中（见[11.8](part10-layout.html#ch-11-8)）。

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
| `<manifest>` | id → href → media-type | href 是**相对于 OPF 的路径**，要做 `path.Join` |
| `<spine>` | 阅读顺序（idref 列表） | `linear="no"` 的不算正文流程 |
| `<guide>` | 旧版"从哪开始读" | 已弃用但很多书有 |

### 双目录

EPUB2 用 `toc.ncx`（`navMap` → `navPoint` 嵌套），EPUB3 用 `nav.xhtml`（`<nav epub:type="toc">` 里的 `<ol>`）。

```
优先 nav.xhtml（若有），否则 toc.ncx
两者章节结构不同时，以 spine 为准重建
```

**只读一种会漏书**：EPUB3 书里常有残留 `toc.ncx`，内容已过期。
判据不是"文件存在"，而是 `<spine toc="ncx">` 有没有引用它。

### 渲染路径

EPUB 的正文是 XHTML，所以渲染等价于"HTML → 流式排版"。
本仓库的做法是**归化成内部的流式文档模型**（不是直接套 WebView），
这样分页、页码、页眉页脚才能统一（[11.8](part10-layout.html#ch-11-8)）。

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

ODT 和 docx **几乎同构**：都是 ZIP + 一个主 `content.xml` + 样式。
差别在命名空间与几处语义。所以它可以复用 [4.2](part03-ooxml.html#ch-4-2) 的整套正文流代码。

### 与 docx 的对应

| docx | odt | 差异 |
|---|---|---|
| `word/document.xml` | `content.xml`（`office:body/office:text`） | ODT 的样式**内联在同一个文件**里（`office:automatic-styles`） |
| `w:p` | `text:p` | — |
| `w:r` | `text:span` | 无属性的 run 可以省略 span |
| `w:tbl` | `table:table` | `table:table-column` 是独立的列定义 |
| `styles.xml` | `styles.xml` | ODT 有 `automatic-styles`（局部）与 `styles.xml`（全局）两层 |
| `numbering.xml` | `text:list-style` | 编号样式直接在样式里 |

### `mimetype` 与判定

`odt.IsOdtData` 不能只看 ZIP：**必须读第一个成员的原文**（不压缩），
内容包含 `application/vnd.oasis.opendocument.text`。
这就是 [2.6](ch01-format-map.html#ch-2-6) 里 `IsZip` 之后要 `IsEpub` → `odt.IsOdtData` 的顺序原因。

### 大纲级别

ODT 的标题**不一定**带 `text:outline-level`：

```xml
<text:h text:style-name="Heading_20_1">第一章</text:h>   ← 无 outline-level
```

此时级别来自**样式名/样式定义**。只读属性会得到"全书没有大纲"，
这是 ODT 最典型的坑（`text:outline-level` 继承）。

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

MOBI / AZW3 / AZW / PRC **全都是 PalmDB 容器**。
所以这三个格式的解析应该共用一层，否则会写三遍同样的记录表解析。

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

### 分流依据

| 判据 | 结论 |
|---|---|
| `creator == "MOBI"` @ 偏移 64 | MOBI 格式 |
| `dat[60:68] == "BOOKMOBI"` | MOBI 格式（最常见） |
| `Record[0]` 的 `compression` 字段 | 1 = 无压缩，2 = PalmDOC，17480 = HUFF/CDIC |
| 偏移 0xF2 附近是 `"TEXtREAd"` | 这是 **PalmDOC**（无 MOBI 头） |

比 [2.6](ch01-format-map.html#ch-2-6) 的顺序表更细：`IsMobi` 判的正是 `BOOK`/`MOBI` 这两处。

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

MOBI7 是"文字 + 少量标记"的格式，看起来简单，但**它的图片索引与目录都在独立结构里**，
而且这些结构有十几种版本变体。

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

**必须截断到 `textLength`**：最后一条记录里常有填充字节，不截断会多出乱码尾巴。

### 图片定位

MOBI7 的图片**不是标记，而是按偏移引用**：

```
<IMG recindex="00001">  →  record = firstImageIndex + recindex - 1
```

`recindex` 从 1 开始。这行标记要自己扫（正则或简单状态机），
扫不到就"有文字没图"。

### 实现难点与验证方法

| 陷阱 | 症状 | 验证 |
|---|---|---|
| 不截断 `textLength` | 末尾乱码 | 截断 |
| `recindex` 从 0 算 | 图片全错一张 | 从 1 开始 |
| `textEncoding` 当 UTF-8 | 西文变乱码 | 读字段 |
| EXTH 长度不跳过填充 | 后续字段全错 | 每条 4 字节对齐 |

### 工程实现分析：坏一条记录，不能毁整本书

PalmDOC 的解压主循环只有四种分支（字面字节 / 短复制 / 回溯复制 / 结束），
但 `mobi/palmdoc.go` 在每个分支上都留了**容错出口**，而且注释写得比代码长：

```go
case c >= 0x01 && c <= 0x08:
    n := int(c)
    if i+n > len(src) {
        // Tolerate truncated trailing literals (common when trailing-entry
        // stripping is imperfect) instead of failing the whole book.
        if i < len(src) {
            out = append(out, src[i:]...)
        }
        return out, nil          // ← 注意：返回 nil 错误，不是 error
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

两个决定值得记住：

**① 出错返回的不是 `error`，是"已经解出来的部分 + nil"。**
这听起来违与一般判断不同——但电子书场景下判据完全不同：一条记录坏掉，用户希望看到
**这一页缺几个字**，而不是"整本 800 页打不开"。

**② 注释里点明了畸形数据的来源：`trailing-entry stripping is imperfect`。**
MOBI 有一种常见的尾部裁剪（去掉记录末尾的无用字节）并不总是精确，
于是解压器会在记录末尾撞到截断的复制指令。**这不是文件损坏，是格式本身允许的模糊地带。**

⇒ 这与 [3.2 CFB 流读取](part02-foundation.html#ch-3-2) 里那条"证明我们读多了"的判据互为镜像：

| 场景 | 正确反应 |
|---|---|
| 结构层（容器、索引）错 | 先怀疑自己读多了（见 3.2 的四层分工） |
| 内容层（文本流）尾部错 | 保留已解出的部分，继续（本节） |

**层的性质决定容错策略**：结构错了后面全错，必须怀疑；内容尾部错了只影响一小段，可以放过。

再配合本节开头那条"必须截断到 `textLength`"，
就是一个完整的防御：**先用 `textLength` 截掉填充，再对残余的截断指令宽容**。
两道防线都不做，症状是"正文末尾一段乱码兼丢字"——而这种问题几乎无法从用户侧定位。

---

## 7.5 KF8 / AZW3 文件结构与内容解析 {#ch-7-5}

> **前置**：[7.4](#ch-7-4) · [9.2 HTML 文档结构与内容解析](part08-lightweight-text.html#ch-9-2)
> **相关**：[2.4 嗅探顺序](ch01-format-map.html#ch-2-4) · [7.6 LIT/CHM](#ch-7-6)


![图 7-5](assets/fig-07-1-kf8-combo.svg)

*图 7-5　KF8 文件的双段结构与「这就是一本 combo」需要同时成立的三条判据*

### 技术问题

一个 `.azw3` 文件里**可以同时装两本书**：老的 MOBI7 段 + 新的 KF8 段。
这叫"双段"（combo）文件。判定"到底有没有 KF8 段"是本章唯一真正的难点。

### 三个判据（必须同时考虑）

```
① 偏移 0xF8 的 FileVersion == 8
② 存在 "BOUNDARY" 记录（Record[0] 的某字段指向它）
③ EXTH 记录 121（KF8 Boundary）的值 != 0xFFFFFFFF，且该偏移处确实是 KF8 段头
```

**第 ③ 条最容易看漏**：`0xFFFFFFFF` 是"**没有 KF8 段**"的哨兵值。
有些书的 `FileVersion` 是 8，但 EXTH 121 是哨兵 —— 那其实是纯 MOBI7。
反过来，只看 `FileVersion` 会把纯 MOBI7 当 KF8 解，结果是空白页。

### KF8 段的结构

```
BOUNDARY 记录 → KF8 段起点
KF8 段 = FDst 头 + FDST 记录 + 骨架（skeleton）+ 碎片（frag）
frag 表里每条：insertOffset + fragData → 拼回完整的 XHTML
```

这就是所谓的 **Frag / Skeleton** 机制：正文被切成"骨架 + 若干插入片段"，
按 `insertOffset` 拼装。拼装错一次，整个章节乱。

### 与 EPUB 的关系

KF8 的正文本质是 **XHTML + CSS 子集**（`<mbp:pagebreak>` 之类的私有标签要在预处理里转成标准元素）。
所以渲染可以复用 [9.2](part08-lightweight-text.html#ch-9-2) 的 HTML 路径。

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

这两个格式**没有血缘关系**，但结构惊人相似：
都是一个容器 + 一组"目录/索引" + 大量 HTML 页 + 图片。
放在同一节是因为**它们的解析套路可以互相借鉴**。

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

难点是 **LZX 的三种块类型**（无压缩/aligned/uncompressed）与
**CAB 的文件夹/压缩单元**结构。LZX 的窗口大小与位置槽表如果有一处偏差，
后半本书全乱。

`.lit` 还需要在解压后的数据外面剥一层"ITOLITLS 的加密位"（早期版本有简单的位反转混淆）。

### CHM

```
ITSF 头（版本 2 或 3）
 ├─ ITSP 头           ← 目录/内容两个"命名空间"
 ├─ 目录区（PMGL 页）  ← 文件名的 B 树索引
 └─ 内容区（PMGI 页）
```

流程：`ITSF → ITSP（两处）→ PMGL 目录页 → 找到目标文件偏移 → LZX 解压 → HTML`。

**`ITSF` 必须在 `IsHtml` 之前判**（[2.6](ch01-format-map.html#ch-2-6)）：
CHM 文件的前几百字节里可能碰巧出现 `<html`，先判 HTML 就会误判。

### `.chw`

`.chw` 是 CHM 的**索引文件**（只有关键词索引，没有正文主题）。
遇到它应当明确提示"这是索引文件，请打开同名 .chm"，而不是报"不支持"。

### 实现难点与验证方法

| 陷阱 | 症状 | 验证 |
|---|---|---|
| `ITSF` 判在 `IsHtml` 之后 | 有的 CHM 当成 HTML | 顺序见 [2.6](ch01-format-map.html#ch-2-6) |
| LZX 窗口大小读错 | 后半本书乱码 | `chm` 单测 |
| 忽略 ITSP 有两个 | 只能读目录不能读内容 | 两处都走 |
| `.chw` 报"不支持" | 用户以为文件坏了 | 给出正确提示 |

---

## 本章小结

1. EPUB = OCF（`mimetype` 首成员 STORE）+ OPF（manifest/spine）+ **双目录**。
2. ODT 与 docx 同构，复用正文流即可；关键坑是 `text:outline-level` 可能来自样式。
3. MOBI/AZW3 共用一个 PalmDB 底座；先分清 PalmDOC / MOBI7 / KF8。
4. KF8 判定要三条判据，尤其 **EXTH 121 的 `0xFFFFFFFF` 哨兵**。
5. LIT 与 CHM 都是"容器 + 目录 + HTML"，共用"解压后按清单取文件"的套路。

下一章离开文字：[第八章 漫画文档与图形元文件格式](part07-comic-metafile.html)。
