---
title: "第二章 格式全景"
sub: "2"
vol: "上卷 · 格式与解析"
order: 1
book: true
date: "2026-11-27"
desc: "先画地图再动铲子：字节形态、格式身份证与规范参考。"
tags: ["Office", "文档引擎"]
nav_prev: "/office-kernel/part00-intro.html"
nav_prev_title: "第一章 导读"
nav_next: "/office-kernel/part02-foundation.html"
nav_next_title: "第三章 通用地基"
---

<div class="qr-float">{% include qr.html %}</div>

# 第 1 章 格式全景：先画地图，再动铲子

> 本章不解析任何格式的语义，只做三件事：
> ① 给所有文件分类，② 标明每类该读哪份规范，③ 定一张"身份证表"。
> 后面每一章都只针对表里的一行展开。

---

<a id="ch-1-1"></a>
## 2.1 三种字节形态 {#ch-2-1}

拿到一个陌生文件，第一个问题不是"它是什么格式"，而是：

![图 2-1](assets/fig-02-1-three-byte-forms.svg)

*图 2-1　三种字节形态：容器型（能列目录）、记录型（只能顺着流读）、文本型（按行切）*

> **它最外层是一只壳、一条记录流，还是一段文本？**

这个判断决定了你接下来的全部工具链。

### 形态 A：容器型（container）

壳本身**不规定任何语义**，只负责"把一堆独立的小文件装在一起"。

| 壳 | 用它的格式 | 拆壳的成本 |
|---|---|---|
| ZIP | docx / xlsx / pptx / epub / odt / cbz / pdg / OOXML 加密包 | 极低（中央目录 + DEFLATE） |
| CFB（OLE2 复合文档） | doc / xls / ppt / 加密后的 OOXML | 中（FAT / MiniFAT / 目录树） |
| PalmDB | mobi / azw / prc / azw3 | 低（记录表） |
| ITSF | chm / chw | 低 |
| ITOLITLS | lit | 低 |
| IFF FORM | djvu | 低 |

容器型的关键认知：**"能打开容器"和"能读懂文档"之间隔着一整个语义层**。
`unzip -l book.docx` 成功，只能证明它是 ZIP，不能证明它是 Word 文档 ——
一本 CBZ 漫画、一个 ODT 文档、一个改了名的 `.xlsx` 也都能列出来。

### 形态 B：记录型（record stream）

一条线性字节流，靠每条记录的自描述头（类型 + 长度）串起来；记录可以嵌套成树，
但**没有索引**或索引本身就是另一种记录。

| 格式 | 记录单元 | 特点 |
|---|---|---|
| `.xls`（BIFF8） | `Record{id uint16, len uint16, data}` | 顺序读即可；共享字符串表在最前 |
| `.ppt` | persist 对象 + Escher 容器 | 靠偏移互相引用，必须建对象表 |
| EMF | `EMR_*`（类型 + 尺寸） | 纯回放，遇到不认识的记录按尺寸跳过 |
| WMF | 16 位记录 | 同上，但字段宽度只有一半 |
| RTF | `\控制字` + `{组}` | 文本形态的记录流，可流式解析 |

记录型的通病：**偏移与长度是 16 位或 32 位，出错时不会报"记录 7 坏了"，
只会读到一片垃圾**。所以这类解析器的第一段代码永远是"边界检查"，第二段是"跳过未知"。

### 形态 C：文本型（text）

字节本身就是可读字符，语法由规范定义。

- XML 家族：docx 里的各个 part、odt 的 `content.xml`、fb2、SVG
- 标记家族：HTML、Markdown
- 表格家族：CSV
- 控制字家族：RTF（形态 B 与 C 的交叉）

文本型看起来最好啃，实际上**最容易埋暗雷**：

- 属性**顺序有意义**（`w:rPr` 里 `w:b` 在 `w:i` 前后会影响部分实现）；
- 未知元素**必须原样保留**，否则回写后原厂软件会报"内容有问题"；
- 命名空间前缀可以任意（`w:` 与 `ns0:` 是同一件事）；
- 空白与自闭合写法在字节层面不等价，但在语义上等价。

这四条直接决定了：**不能拿 `encoding/xml` 一把梭**（详见 3.4）。

### 形态可以叠加

现实文件常常同时是三者：

```
PDF  = 文本语法（对象、字典）+ 二进制流（Flate / DCT / JBIG2）
CHM  = 容器（ITSF）+ 记录（目录区）+ 压缩块（LZX）+ HTML 文本
EPUB = 容器（ZIP）+ XML（OPF/NAV）+ HTML/CSS 文本 + 图片二进制
docx = 容器（ZIP）+ XML + 图片二进制
```

所以解析器必须**分层**：每层只回答"下一步该看哪一段"。

---

<a id="ch-1-2"></a>
## 2.2 四种文档世界 {#ch-2-2}

格式回答"字节怎么排"，**世界**回答"页从哪来、什么操作在语义上成立"。
本仓库把世界固定为四个（`capability` 包），这是全书的第二根轴：

![图 2-2](assets/fig-02-2-four-worlds.svg)

*图 2-2　四种文档世界：固定页、容器包、网格表、文本流。世界决定入口，入口决定后面的全部难度*

| 世界 | 页从哪来 | 编辑的最小原子 | 典型误判 |
|---|---|---|---|
| **flow** 流式 | 排版引擎算出来（内容多则页多） | 段落 / run | 以为改一个字只影响一行 |
| **grid** 网格 | 工作表固定，靠滚动而非翻页 | 单元格 | 以为能"重排"表格 |
| **canvas** 画布 | 每页是一块固定尺寸的画板 | 对象（形状/图片/文本块） | 以为对象会自动避让 |
| **fixed** 固定页 | 源文件已经给定，不可重排 | 批注 / 标注 | 以为能像 Word 一样改正文 |

这一层为什么必须先确定？因为它决定三件互相牵连的事：

1. **引擎**：flow 用排版引擎，grid 用单元格绘制，canvas 用绝对定位，fixed 用页位图 + 内容流解释；
2. **能力上限**：fixed 世界最多到"只读 + 批注"（PDF 的增量修订只能追加对象，
   改不了原内容流的排版结果）；canvas 世界到"对象编辑"；grid 到"单元格编辑"；
   只有 flow 能做到"完全编辑"。
3. **操作集的包含关系**：`cellEdit` 与 `objectEdit` 互不包含，但都严格包含于 `fullEdit`。
   前端拿到的是 `allowedOps` 列表，而不是等级名 —— 否则每加一个端点就要在三个地方推导一次。

**世界 ≠ 格式家族**，这是初学者最常混的一处：

- `.docx` 与 `.pdf` 都能存文字，但前者是 flow（页是排版产物），后者是 fixed（页是既定事实）；
- `.docx` 里的表格**不是** grid 世界 —— 它是流式内容里的一种块级盒；
- `.xlsx` 里也能插图、画文本框，但它仍然是 grid 世界，因为**坐标的主语是单元格**。

---

<a id="ch-1-3"></a>
## 2.3 家族树与亲缘关系 {#ch-2-3}

```mermaid
graph TD
  A[字节] --> B{最外层形态}
  B -->|ZIP| C[OCF / OPC 包族]
  B -->|CFB| D[OLE2 族]
  B -->|PalmDB| E[Kindle 族]
  B -->|ITSF / ITOLITLS| F[Windows 帮助与 Reader]
  B -->|IFF FORM| G[DjVu]
  B -->|记录流| H[BIFF / Escher / EMF / WMF]
  B -->|文本| I[XML / HTML / MD / CSV / RTF]

  C --> C1[docx / xlsx / pptx]
  C --> C2[epub]
  C --> C3[odt / ott]
  C --> C4[cbz]
  C --> C5[pdg 的 ZIP 形态]

  D --> D1[doc / dot]
  D --> D2[xls]
  D --> D3[ppt]
  D --> D4[加密的 OOXML]

  E --> E1[mobi / azw / prc]
  E --> E2[azw3 / KF8]

  F --> F1[chm / chw]
  F --> F2[lit]

  I --> I1[fb2]
  I --> I2[html]
  I --> I3[markdown]
  I --> I4[csv]
  I --> I5[text]
```

### 三组必须背下来的亲缘关系

**① 同语义、不同壳（旧格式 ↔ 新格式）**

| 语义 | 新壳（ZIP + XML） | 旧壳（CFB + 二进制） |
|---|---|---|
| Word | docx / dotx / docm | doc / dot |
| Excel | xlsx / xlsm / xltx | xls |
| PowerPoint | pptx / potx / ppsx | ppt |

这意味着一半的工作量可以复用：先把旧壳转成新壳，再走同一条引擎（第 4.5 节的"归一化策略"）。

**② 同壳、不同族（都在 ZIP 里，语义毫无关系）**

docx / xlsx / pptx / epub / odt / cbz / pdg 全都是 ZIP，字节层面**看不出区别**。
必须靠"成员表"或"首个成员的 MIME"分家：

- `word/` → docx；`xl/` → xlsx；`ppt/` → pptx
- `META-INF/container.xml` 或 `mimetype = application/epub+zip` → epub
- 首成员 `mimetype` 以 `application/vnd.oasis.opendocument.text` 开头 → odt
- 成员里 `.pdg` 数量不少于其它图片 → pdg
- **以上都不满足** → 只能是 cbz（漫画包没有任何标记，只能看扩展名）

**③ 同壳、同族、不同变体**

| 变体对 | 判别信号 | 处理方式 |
|---|---|---|
| ODT / OTT | `mimetype` 尾部 `-template` | 同一条解析与写回链，**不降级** |
| CHM / CHW | 同魔数 `ITSF` | `.chw` 只有索引区没有内容区，如实报错 |
| MOBI7 / KF8 | `FileVersion=8` / `BOUNDARY` 记录 / `EXTH 121` 的值 | 分流到两个引擎 |
| `.azw` / `.prc` | 一个后缀装两种容器 | 靠内容裁定，不逼用户改名 |

---

<a id="ch-1-4"></a>
## 2.4 规范参考地图 {#ch-2-4}

> 这一节是全书最重要的"工具书索引"。**不要通读规范**，按表查章节。

| 规范 | 管什么 | 本仓库对应 | 读法建议 |
|---|---|---|---|
| **ECMA-376 / ISO/IEC 29500** | OOXML：Word / Excel / PPT / DrawingML | `docx` `xlsx` `pptx` `ooxml` | 只读 Part 1（Fundamentals）+ Part 2（OPC）；Part 4（Transitional）在遇到 `wps:`/`v:` 老标签时再查 |
| **ECMA-376 Part 2 = OPC** | 包、part、关系、内容类型 | `opc` `opc_parse.go` | 先搞清"关系是被谁引用的"，再看具体 part |
| **ISO/IEC 26300（ODF）+ ODF Packages** | ODT / OTT 的 XML 与容器 | `odt` | 先记死"`mimetype` 必须是首成员且 STORE 不压缩" |
| **W3C EPUB 3.3 + OCF** | EPUB 容器、OPF、NAV | `epub` | OCF 与 ODF 的包规则同源，差别只在 `mimetype` 与 `container.xml` |
| **ISO 32000-1:2008 / ISO 32000-2:2020** | PDF 1.7 / 2.0 | `pdf` | 当字典查，不当前后文读；重点是对象、流、字体、内容流四章 |
| **[MS-CFB]** | OLE2 复合文档 | `ole2` | 头 → FAT → 目录树，三张图就够 |
| **[MS-ODRAW]** | OfficeArt（形状/图片容器） | `pptx` `xls` 绘图组 | 只在读旧格式绘图时用 |
| **[MS-DOC]** | Word 97-2003 二进制 | `doc` | 先 FIB，再 piece table，其余按需 |
| **[MS-XLS]** | BIFF8 | `xls` | 记录 ID 表当字典 |
| **[MS-PPT]** | PowerPoint 97-2003 | `ppt` | persist 对象图是唯一难点 |
| **[MS-EMF]** / **[MS-WMF]** | 元文件记录流 | `emf` `wmf` | 记录表当字典，重点是坐标与状态栈 |
| **[MS-CAB]** | LZX 压缩 | `chm` `lit` | LZX 只出现在 CAB 与这两族里 |
| **PKWARE APPNOTE** | ZIP | 标准库 + `archive/zip` | 只需知道中央目录与数据描述符 |
| **RFC 4180** | CSV | `csv` | 一页读完，重点是引号转义 |
| **CommonMark 0.31.2 + GFM** | Markdown | `markdown` | 先读"块级优先、行内其次"的两段式 |
| **WHATWG HTML** | HTML | `html` | 只读 tokenizer 的容错规则 |
| **RTF 1.9.1** | RTF | `rtf` | 控制字表 + 目标（`\*`）语义 |
| **UAX #14** | 断行 | `docx` 排版 | 只取 CJK 与标点相关规则 |
| **OpenType spec** | 字体表结构 | `freetype` `fontapi` | `head`/`hhea`/`hmtx`/`OS2`/`cmap` 五张表 |

### 没有公开规范的格式

这几个**必须靠逆向文档 + 样本对照**，别浪费时间找官方 PDF：

| 格式 | 事实标准来源 |
|---|---|
| MOBI7 | PalmDOC 文档 + KindleUnpack 的实现 |
| KF8 / AZW3 | KindleUnpack（`EXTH 121`、`BOUNDARY`、Frag 表都是社区逆向） |
| LIT | `convertlit` / `liblit` |
| CHM | `chmlib` + ITSF/ITSP 逆向笔记 |
| PDG（超星） | 只有页字节形态的实测结论 |

---

<a id="ch-1-5"></a>
## 2.5 格式身份证表 {#ch-2-5}

> 这张表是全书的目录骨架。**每一行对应后面某一章的 L0/L1 内容。**
> 难度按"从零实现到 L3"评估；`L3` 列写"能否写回原容器"。

| 格式 | 判据（魔数 / 结构） | 容器 | 压缩 / 编码 | 加密 | 文本层 | 世界 | 难度 | L3 |
|---|---|---|---|---|:--:|---|:--:|:--:|
| **docx** | ZIP + `word/` 成员（无魔数） | ZIP/OPC | DEFLATE | Standard/Agile | ✓ | flow | ★★☆ | ✓ |
| **doc** | `D0 CF 11 E0 A1 B1 1A E1` | CFB | 无（正文未压缩） | RC4/XOR | ✓ | flow | ★★★★ | ✗→docx |
| **xlsx** | ZIP + `xl/` 成员 | ZIP/OPC | DEFLATE | Agile | ✓ | grid | ★★★ | ✓ |
| **xls** | CFB + `Workbook`/`Book` 流 | CFB | 无 | RC4/XOR | ✓ | grid | ★★★★ | ✓（增量） |
| **pptx** | ZIP + `ppt/` 成员 | ZIP/OPC | DEFLATE | Agile | ✓ | canvas | ★★★ | ✓ |
| **ppt** | CFB + `PowerPoint Document` | CFB | 无 | RC4/XOR | ✓ | canvas | ★★★★ | ✗→pptx |
| **pdf** | `%PDF-`（允许前缀换行/BOM） | 自身语法 | Flate/LZW/DCT/JPX/JBIG2/CCITT | RC4/AES | ✓ | fixed | ★★★★★ | ✓（增量） |
| **djvu** | `AT&T` + `FORM` + `DJVU`/`DJVM` | IFF | BZZ/IW44/JB2 | — | 可选 | fixed | ★★★★ | ✗ |
| **cbz** | ZIP（**只能看扩展名**） | ZIP | DEFLATE | — | ✗ | fixed | ★ | ✗ |
| **cbr** | `Rar!\x1a\x07` | RAR | RAR 专有 | `-hp` 头加密 | ✗ | fixed | ★★ | ✗ |
| **pdg** | ZIP/RAR 里 `.pdg` 占多数，或单页位图 | ZIP/RAR | 页本身是标准位图 | — | ✗ | fixed | ★★ | ✗ |
| **epub** | ZIP + `META-INF/container.xml` 或 `mimetype` | ZIP/OCF | DEFLATE | 字体混淆 | ✓ | flow | ★★ | ✓ |
| **odt / ott** | ZIP 首成员 `mimetype` 前缀 | ZIP/OCF | DEFLATE | — | ✓ | flow | ★★ | ✓ |
| **mobi** | PDB：`BOOK`@60 + `MOBI`@64，且非 KF8 | PalmDB | PalmDOC / HUFF-CDIC | DRM（不支持） | ✓ | flow | ★★★★ | ✗→docx |
| **azw3** | PDB + `FileVersion=8` / `BOUNDARY` / `EXTH 121` 有效 | PalmDB | 同 MOBI + Frag | DRM（不支持） | ✓ | flow | ★★★★★ | ✗→docx |
| **lit** | `ITOLITLS` | ITOLITLS | LZX | DRM（不支持） | ✓ | flow | ★★★★ | ✗→docx |
| **chm** | `ITSF` | ITSF | LZX | — | ✓ | flow | ★★★★ | ✗→docx |
| **fb2** | XML 根元素 `FictionBook` + 命名空间 | XML | — | — | ✓ | flow | ★ | ✓ |
| **rtf** | `{\rtf` | 文本 | — | — | ✓ | flow | ★★ | ✓ |
| **html** | `<html` / `<!doctype` / `<div`… （前 16 字节） | 文本 | — | — | ✓ | flow | ★★ | ✗ |
| **markdown** | 前 8 KiB 内有强标记（标题/围栏/表格/引用定义） | 文本 | — | — | ✓ | flow | ★ | ✗ |
| **csv** | RFC 4180 解析成功且 >1 行 | 文本 | — | — | ✓ | grid | ★ | ✗ |
| **text** | 兜底：能当 UTF-8/GBK 文本读 | — | — | — | ✓ | flow | ☆ | ✗ |
| **emf** | 偏移 40 起 ` EMF` | 记录流 | RLE | — | 可提取 | fixed（仅 CLI） | ★★★ | ✗ |
| **wmf** | `D7 CD C6 9A`（placeable）或标准头 | 记录流 | RLE | — | 可提取 | fixed（仅 CLI） | ★★★ | ✗ |

两条读表规则：

1. **"没有魔数"不等于"没法识别"**。docx 没有魔数，但 ZIP 成员表就是它的身份证；
   真正的难点是 cbz —— 它**在字节层面与 docx 完全同族**，只能靠扩展名。
2. **难度星级与文件大小无关**。`fb2` 只有 20 行就能到 L2；`azw3` 的 `EXTH 121`
   一个哨兵值判错，就会把能读的老书判成"打不开"。

---

<a id="ch-1-6"></a>
## 2.6 判定顺序为什么不能随便排 {#ch-2-6}

下面这段是本仓库真实的嗅探顺序（`cmd/detect.go::sniffType`，节选）：
**顺序本身就是知识**，每一行都能举出一个"排错就出错"的实例。

![图 2-6](assets/fig-02-6-sniff-order.svg)

*图 2-6　嗅探顺序：顺序本身就是知识。越靠前的判据既越无歧义，也越便宜*

```go
if cbr.IsCBR(data) {                 // ①
    if pdg.IsPDGArchive(data) { return DocPDG }
    return DocCBR
}
if document.IsPdf(data) { ... }      // ②
if document.IsDjVu(data) { ... }
if document.IsRtf(data) { ... }
if fb2.IsFb2Data(data) { ... }       // ③
if document.IsAzw3(data) { ... }
if document.IsMobi(data) { ... }
if lit.IsLitData(data) { ... }       // ④
if chm.IsChmData(data) { ... }       // ⑤
if document.IsHtml(data) { ... }
if emf.IsEMF(data) { ... }
if document.IsOle2(data) { return DocUnknown }  // ⑥
if document.IsZip(data) {            // ⑦
    if document.IsEpub(r) { ... }
    if odt.IsOdtData(data) { ... }
    if pdg.IsPDGArchive(data) { ... }
    return DocUnknown               // docx/xlsx/pptx/cbz 交给扩展名
}
if document.IsCsv(data) { ... }      // ⑧
if document.IsMarkdown(data) { ... }
if document.IsText(data) { ... }
// ⑨ placeable WMF 放在最后
```

四条硬约束：

**① RAR 必须最先。**
`.cbr` 在市面上常被改名成 `.cbz`、`.zip`，甚至干脆没有扩展名。RAR 的签名
`Rar!\x1a\x07` 是全表里最独特的，先认它才能把漫画/PDG 书送对引擎。
同时 RAR 里装的若全是 `.pdg`，必须当场分流到 PDG —— **同为 RAR 容器，页序语义不同**
（漫画按文件名自然序，PDG 按阅读顺序 `cov→bok→leg→fow→dir→正文→att→bac`）。

**② PDF / DjVu / RTF 紧跟其后。**
它们都是"自身即格式"，不依赖容器。RTF 早于所有文本判定，因为
`{\rtf` 的字节也完全可能是合法纯文本的开头。

**③ FB2 必须排在 `IsAzw3` / `IsMobi` 之前，更必须排在 `IsText` 之前。**
FB2 是**单文件 XML**，本质就是纯文本；一旦先跑 `IsText`，它永远会被当成 `.txt` 吞掉。
判据必须是"根元素名 + FB2 命名空间"两个信号同时成立，否则会误伤普通 XML。

**④ LIT 与 CHM 必须排在 `IsHtml` / `IsOle2` / `IsZip` / `IsText` 之前。**
两个理由一样：**先认容器，再认内容**。
CHM 里装的帮助页就是 HTML 字节，先跑 `IsHtml` 会把 CHM 当网页；
而 LIT 的魔数在偏移 0，位置越靠前越不会被二进制字节误伤。

**⑤ OLE2 只能返回"未知"。**
`doc` / `xls` / `ppt` 的容器布局完全相同（都是 CFB），**只看魔数分不出来**。
要真判就得上 `ole2.Open` 看流表（`WordDocument` / `Workbook` / `PowerPoint Document`），
那是解析级动作 —— 不值得为一个畸形文件名付。所以这一层如实返回未知，交给扩展名 + 后续流表探针。

**⑥ ZIP 分支内部也有次序：epub → odt → pdg → 未知。**
三者都靠成员表判断，互不重叠；都不满足就退回扩展名（docx/xlsx/pptx/cbz）。

**⑦ CSV → Markdown → Text 是同一条"越来越弱"的降级链。**
顺序反了，`a,b\n1,2` 这种文件会被当成纯文本，表格结构就丢了。

### 两处刻意破例：用内容纠正扩展名

原则是"扩展名优先"，但有两处必须看内容，因为**扩展名宣称的容器在字节上被证伪**：

| 破例 | 判据 | 处理 |
|---|---|---|
| `.xls/.doc/.ppt` 里其实是 ZIP | ZIP 魔数 | 改派给同名 OOXML 兄弟（只做这一个方向，因为它无歧义） |
| `.azw/.prc` 装的可能是 KF8 | `FileVersion=8` 等 | 改派给 `azw3` 引擎，不逼用户改名 |

反方向（`.xlsx` 里其实是 CFB）**刻意不做**：三种 OLE2 流只看魔数分不出来，
猜错只会把用户引到另一句同样错误的报错上。

### 实践切片：嗅探有预算，源只有一份

上面两张表（判定顺序 + 两处破例）在代码里落在 `source.go`。这个文件不大，
但它把"嗅探到底允许花多少代价"写成了常量与注释：

```go
// fileHeadProbe 是类型嗅探愿意读取的前缀长度。
//
// 所有魔数判据都在前 32 字节内（ZIP 4 / OLE2 8 / PDF 32 / RTF 5 / DjVu 16 /
// PDB 78），64 KiB 只是给 FB2/HTML 这类「前部特征」留足余量；
// 真正需要全文的判据（CSV 列一致性、Markdown/Text 编码统计）走 Bytes()。
```

这段注释能读出三层判断：

**① 64 KiB 不是一个拍脑袋的数字，它是"魔数最长者 + 余量"。**
注释把每个格式的判据长度逐个列出来（`PDB 78` 是最长的一个），
所以任何人都能复核"64 KiB 够不够"，而不是相信一个魔法常数。

**② "需要全文的判据"被显式分流出去了。**
CSV 的列一致性、Markdown/Text 的编码统计，本质上**无法用前缀判定**——
你必须看完整个文件才知道每一行是不是同样的列数。
把它们和魔数判据混在一个函数里，就会出现"嗅探时读了 500 MB 只为判断是不是 CSV"。

**③ 判据的**代价**必须与判据的**可信度**一起考虑。**
这也是 [2.6](#ch-2-6) 决策顺序的隐性依据：越靠前的判据不只"更无歧义"，
也"更便宜"。

与之配套的是 `fileSource`——全书所有格式共用的"同一个源"：

```go
// fileSource 是「原始文档源」的统一表示：一次规范化，多处复用。
//
// 关键点：*os.File 进来时只保存 io.ReaderAt + size，打开阶段不复制内容；
// head / all 都是惰性物化的缓存。Reader() 返回的顺序读视图自带独立游标，
// 所以「先嗅探、再构造」两条路径可以共用同一份源。
```

三个词各自解决一个具体问题：

| 词 | 解决什么 |
|---|---|
| `io.ReaderAt + size` | 打开 1 GB 的 PDF 时**不复制 1 GB 到内存**，只记两个字段 |
| `head` / `all` 惰性物化 | 嗅探只看 64 KiB；真需要全文（`Bytes()`）才物化，且**只物化一次** |
| `Reader()` 自带独立游标 | 嗅探把游标移到末尾后，构造阶段再 `Reader()` 仍是从头读 |

⇒ 这一条是 [模型一：集装箱码头](mental-models.html#mm-1) 的原始出处：
**入口处把"字节源"这件事做完一次，后面所有层都不再关心它从哪来**。
没有这一层，每个格式解析器都要自己处理 `io.Reader` / `[]byte` / 文件三种情况，
加密文件还要再来一遍。

---

<a id="ch-1-7"></a>
## 2.7 先看一眼：四条命令 {#ch-2-7}

调试格式问题的正确起点是**看图**，不是读代码。顺序固定：

```powershell
# 1) 前 64 字节：魔数、版本、异常前缀（BOM / 换行 / 垃圾头）
Format-Hex -Path .\sample.docx -Count 64

# 2) 若是 ZIP：列成员表（不解压，毫秒级）
tar -tf .\sample.docx

# 3) 本仓库统一入口：格式、MIME、是否加密
.\penpilot.exe --input=.\sample.pdf --cmd=info

# 4) 固定页格式（PDF/DjVu/CBZ/CBR/PDG）：页表与坏页
.\penpilot.exe --input=.\sample.pdg --cmd=meta
```

配套的两条经验：

- **`tar -tf` 比 `unzip -l` 可靠**：Windows 自带 `tar`，不会因为路径编码或
  `__MACOSX` 之类噪声改变输出格式。
- **`--cmd=meta` 的 `decodable=false` 是"能打开但解不开"的信号**，不是"不支持格式"。
  PDG 的 00H/02H 编码就是这个典型：容器认得、页数得对、单页解码被明确拒绝。

---

<a id="ch-1-8"></a>
## 2.8 本章小结 {#ch-2-8}

1. 先分**形态**（容器 / 记录 / 文本），再问格式；三者可以叠加。
2. 再定**世界**（flow / grid / canvas / fixed），它决定引擎、能力上限与操作集；
   世界与格式家族是两根独立的轴。
3. 认出**亲缘关系**：同语义换壳（doc↔docx）、同壳异族（ZIP 七兄弟）、同族变体（ODT/OTT）。
4. 规范**按表查**，不通读；五族没有公开规范，只能靠逆向实现对照。
5. 判定顺序**是知识不是实现细节**：RAR 最先、FB2 抢在文本前、LIT/CHM 抢在 HTML 前、
   OLE2 三兄弟只能看流表。

下一章进入第三章：先啃所有容器族共用的 ZIP / OPC，
因为 docx、xlsx、pptx、epub、odt、cbz、pdg 七个格式的 L1 全都建立在这一层之上。
