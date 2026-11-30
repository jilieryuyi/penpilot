---
title: "第二章 文档格式体系与分类"
sub: "2"
vol: "第一卷 · 文档格式与基础原理"
vol_short: "第一卷 · 基础原理"
order: 1
book: true
date: "2026-11-27"
desc: "介绍文档文件的基本存储形态、格式分类方法、规范体系及文件格式识别流程。"
tags: ["Office", "文档引擎"]
nav_prev: "/office-kernel/part00-intro.html"
nav_prev_title: "第一章 文档处理引擎概述"
nav_next: "/office-kernel/part02-foundation.html"
nav_next_title: "第三章 文件容器、压缩与编码基础"
level: "入门"
prereq: "第一章；会用命令行查看文件头"
goals:
  - "依据字节组织方式，将常见文档格式划分为三类"
  - "建立包含文件特征、容器类型、版式类别、解析复杂度及回写能力的格式识别表"
  - "理解格式识别各步骤的判定依据，并能够使用实际文件进行验证"
---

<div class="qr-float">{% include qr.html %}</div>

# 第二章 文档格式体系与分类：从字节流到结构化文档

> 本章从文件的字节组织方式出发，介绍容器型、记录型和文本型三类基本存储形态，并梳理常见文档格式的规范依据与识别特征。对于缺少公开规范的格式，将说明可供参考的技术资料及其适用限制。章末给出格式识别表，列出文件特征、容器类型、版式类别、解析复杂度和回写能力，作为后续格式解析章节的索引。

---

## 2.1 文档文件的基本存储形态 {#ch-2-1}

分析一个未知文件时，首先应判断其字节组织方式：

![图 2-1](assets/fig-02-1-three-byte-forms.svg)

*图 2-1　三类基本存储形态：容器型、记录型与文本型*

> **文件最外层采用何种组织方式：容器、记录流还是文本？**

该判断直接影响后续读取方式、解析工具的选择及结构验证方法。

### 形态 A：容器型（container）

容器通常不定义所承载内容的文档语义，主要用于组织和存储多个相互独立的数据部件。

| 容器类型 | 典型格式 | 结构读取成本 |
|---|---|---|
| ZIP | docx / xlsx / pptx / epub / odt / cbz / pdg / OOXML 加密包 | 低（读取中央目录可枚举成员；读取内容还需按需解压） |
| CFB（OLE2 复合文档） | doc / xls / ppt / 加密后的 OOXML | 中（FAT / MiniFAT / 目录树） |
| PalmDB | mobi / azw / prc / azw3 | 低（记录表） |
| ITSF | chm / chw | 低 |
| ITOLITLS | lit | 低 |
| IFF FORM | djvu | 低 |

应当注意，**读取容器结构并不等同于解析文档语义**。
`unzip -l book.docx` 执行成功，只能说明文件符合 ZIP 归档结构，不能据此认定其为 Word 文档——
CBZ、ODT 以及扩展名被修改的 `.xlsx` 文件同样可以通过 ZIP 工具列出成员。

### 形态 B：记录型（record stream）

记录型格式通常由连续的记录构成，每条记录通过自描述头（类型与长度）标识边界。记录之间可以形成嵌套结构；格式可能不提供独立索引，也可能将索引本身组织为记录。

| 格式 | 记录单元 | 特点 |
|---|---|---|
| `.xls`（BIFF8） | `Record{id uint16, len uint16, data}` | 顺序读即可；共享字符串表在最前 |
| `.ppt` | persist 对象 + Escher 容器 | 靠偏移互相引用，必须建对象表 |
| EMF | `EMR_*`（类型 + 尺寸） | 纯回放，遇到不认识的记录按尺寸跳过 |
| WMF | 16 位记录 | 同上，但字段宽度只有一半 |
| RTF | `\控制字` + `{组}` | 文本形态的记录流，可流式解析 |

记录型格式通常依赖偏移量和长度字段定位数据。若边界信息解析错误，后续读取可能发生错位，并导致连续数据无法正确解释。因此，解析器应首先验证记录边界，并为未知记录定义明确的跳过或保留策略。

### 形态 C：文本型（text）

文件内容主要由字符数据构成，其语法和结构由相应规范定义。实际读取时仍需根据文件声明或上下文处理字符编码。

- XML 类格式：docx 里的各个 part、odt 的 `content.xml`、fb2、SVG
- 标记语言类：HTML、Markdown
- 表格类：CSV
- 控制字类：RTF（形态 B 与 C 的交叉）

文本型格式通常具有较好的可读性，但解析和回写时仍需关注以下问题：

- XML 属性在规范层面不依赖排列顺序，但部分工具链会对序列化结果进行字节级比较；若需最大限度保留原文件，应记录并维持原有属性顺序；
- 未知元素和属性可能承载扩展功能。编辑器应尽可能保留无法识别的内容，避免回写时丢失原文档信息；
- 命名空间前缀本身可以改变，但前缀所绑定的命名空间 URI 必须保持一致；
- 自闭合标签与显式起止标签在相同元素名、属性和命名空间条件下语义等价；空白字符是否具有语义，则取决于元素内容模型及 `xml:space` 等规则。

由此可见，通用 XML 库的默认解析和序列化行为未必能够满足文档无损回写的要求（详见 3.4）。

### 形态可以叠加

实际文件可能同时具有上述多种组织特征：

```
PDF  = 文本语法（对象、字典）+ 二进制流（Flate / DCT / JBIG2）
CHM  = 容器（ITSF）+ 记录（目录区）+ 压缩块（LZX）+ HTML 文本
EPUB = 容器（ZIP）+ XML（OPF/NAV）+ HTML/CSS 文本 + 图片二进制
docx = 容器（ZIP）+ XML + 图片二进制
```

因此，解析器宜采用分层架构，由各层分别识别和处理相应的数据结构，并向上层提供统一的数据视图。

---

## 2.2 文档布局模型与组织方式 {#ch-2-2}

文件格式规定数据的编码与组织方式；**版式模型**描述内容的页面组织方式，以及文档数据模型所支持的语义操作。
本项目在 `capability` 包中将文档版式划分为四类。版式模型与文件格式分类相互独立，构成两个不同的分析维度：

![图 2-2](assets/fig-02-2-four-worlds.svg)

*图 2-2　四种文档版式：固定页、画布、网格与流式文档*

| 版式 | 页面形成方式 | 最小编辑单元 | 常见误判 |
|---|---|---|---|
| **flow** 流式 | 由排版引擎根据内容和版式参数生成 | 段落 / run | 误认为局部文本修改只影响所在行 |
| **grid** 网格 | 工作表区域固定，通过滚动浏览 | 单元格 | 将工作表误认为可连续分页排版的文档 |
| **canvas** 画布 | 页面由固定尺寸的画布构成 | 对象（形状/图片/文本块） | 误认为对象具有自动避让能力 |
| **fixed** 固定页 | 页面布局由源文件确定，不进行重新排版 | 批注 / 标注 | 误认为可以按流式文档方式修改正文 |

版式模型应在解析和编辑流程开始前确定，因为它直接影响以下三个方面：

1. **引擎**：flow 用排版引擎，grid 用单元格绘制，canvas 用绝对定位，fixed 用页位图 + 内容流解释；
2. **编辑能力边界**：fixed 版式不进行流式重排，但不等于只能只读或批注。PDF 等格式可在具体实现支持的范围内进行表单填写、批注、页面操作或内容对象修改；增量更新可以追加新对象并通过新版本的交叉引用结构替代旧对象，是否能够修改既有内容以及修改后的视觉效果取决于对象结构和编辑实现。canvas 通常支持对象编辑，grid 支持单元格编辑；流式文档通常支持较完整的内容与版式编辑。各类版式的实际能力仍须以格式结构和实现范围为准。
3. **操作集的包含关系**：`cellEdit` 与 `objectEdit` 互不包含，但都严格包含于 `fullEdit`。
   前端应直接依据 `allowedOps` 列表控制操作入口，避免在多个位置重复推导能力等级。

**版式模型与文件格式类别属于不同维度**，分析时应分别处理：

- `.docx` 与 `.pdf` 都能存文字，但前者是 flow（页是排版产物），后者是 fixed（页是既定事实）；
- `.docx` 里的表格**不是** grid 版式 —— 它是流式内容里的一种块级盒；
- `.xlsx` 里也能插图、画文本框，但它仍然是 grid 版式，因为**坐标的主语是单元格**。

---

## 2.3 文档格式的分类与演进关系 {#ch-2-3}

```mermaid
graph LR
  A[字节] --> B{最外层形态}
  B -->|ZIP| C["OCF / OPC 包<br/>docx · xlsx · pptx · epub<br/>odt · ott · cbz · pdg"]
  B -->|CFB| D["OLE2 容器<br/>doc · dot · xls · ppt<br/>加密的 OOXML"]
  B -->|PalmDB| E["Kindle 格式<br/>mobi · azw · prc · azw3 / KF8"]
  B -->|ITSF / ITOLITLS| F["Windows 帮助与 Reader<br/>chm · chw · lit"]
  B -->|IFF FORM| G["DjVu"]
  B -->|记录流| H["BIFF / Escher / EMF / WMF"]
  B -->|文本| I["XML · HTML · Markdown<br/>CSV · RTF · fb2"]
```

### 三组常见的格式关联关系

**① 同语义、不同壳（旧格式 ↔ 新格式）**

| 语义 | 新壳（ZIP + XML） | 旧壳（CFB + 二进制） |
|---|---|---|
| Word | docx / dotx / docm | doc / dot |
| Excel | xlsx / xlsm / xltx | xls |
| PowerPoint | pptx / potx / ppsx | ppt |

在满足转换条件时，可先将旧格式转换为对应的新格式，再复用后续处理流程（见 [5.5 多格式文档模型的统一映射策略](part04-binary-office.html#ch-5-5)）。

**② 同一容器格式承载不同文档类型**

docx、xlsx、pptx、epub、odt、cbz 和 pdg 均可能采用 ZIP 容器，仅凭 ZIP 文件头无法区分具体格式。
应进一步检查 ZIP 成员名称、目录结构以及 `mimetype` 等标识：

- `word/` → docx；`xl/` → xlsx；`ppt/` → pptx
- `META-INF/container.xml` 或 `mimetype = application/epub+zip` → epub
- 首成员 `mimetype` 以 `application/vnd.oasis.opendocument.text` 开头 → odt
- 成员里 `.pdg` 数量不少于其它图片 → pdg
- **以上条件均不满足** → 可结合文件扩展名将其识别为 CBZ。该格式缺少统一、可靠的内部标识。

**③ 同一容器类别中的格式变体**

| 变体对 | 判别信号 | 处理方式 |
|---|---|---|
| ODT / OTT | `mimetype` 尾部 `-template` | 同一条解析与写回链，**不降级** |
| CHM / CHW | 均以 `ITSF` 为文件标识 | `.chw` 缺少内容区，应返回相应错误 |
| MOBI7 / KF8 | `FileVersion=8` / `BOUNDARY` 记录 / `EXTH 121` 的值 | 分流到两个引擎 |
| `.azw` / `.prc` | 一个后缀装两种容器 | 靠内容裁定，不要求用户修改文件扩展名 |

---

## 2.4 文档格式规范与标准体系 {#ch-2-4}

> 本节列出本书涉及的主要格式规范与技术资料，并说明其适用范围及建议查阅内容。

| 规范或资料 | 适用范围 | 本仓库对应模块 | 建议查阅重点 |
|---|---|---|---|
| **ECMA-376 / ISO/IEC 29500** | OOXML：Word / Excel / PPT / DrawingML | `docx` `xlsx` `pptx` `ooxml` | 只读 Part 1（Fundamentals）+ Part 2（OPC）；Part 4（Transitional）在遇到 `wps:`/`v:` 老标签时再查 |
| **ECMA-376 Part 2 = OPC** | 包、part、关系、内容类型 | `opc` `opc_parse.go` | 先理解关系部件与目标部件之间的引用方式，再分析具体部件 |
| **ISO/IEC 26300（ODF）+ ODF Packages** | ODT / OTT 的 XML 与容器 | `odt` | 重点核对 `mimetype` 成员的位置及其存储方式：该成员应位于首位且不得压缩 |
| **W3C EPUB 3.3 + OCF** | EPUB 容器、OPF、NAV | `epub` | 重点查阅 OCF 对 ZIP 容器、`mimetype` 和 `container.xml` 的要求，并与 ODF 包规范分别核对 |
| **ISO 32000-1:2008 / ISO 32000-2:2020** | PDF 1.7 / 2.0 | `pdf` | 作为技术参考资料按主题查阅，重点关注对象、流、字体与内容流相关章节 |
| **[MS-CFB]** | OLE2 复合文档 | `ole2` | 重点掌握文件头、FAT 与目录结构之间的关系 |
| **[MS-ODRAW]** | OfficeArt（形状/图片容器） | `pptx` `xls` 绘图组 | 只在读旧格式绘图时用 |
| **[MS-DOC]** | Word 97-2003 二进制 | `doc` | 优先掌握 FIB 与 piece table 的结构及关联 |
| **[MS-XLS]** | BIFF8 | `xls` | 按需查阅记录 ID 定义 |
| **[MS-PPT]** | PowerPoint 97-2003 二进制格式 | `ppt` | 重点理解 persist 对象及其引用关系 |
| **[MS-EMF]** / **[MS-WMF]** | 元文件记录流 | `emf` `wmf` | 记录表当字典，重点是坐标与状态栈 |
| **[MS-CAB]** | CAB 归档格式及相关压缩机制 | `chm` `lit` | 结合 CHM、LIT 的具体容器结构理解 LZX 的使用方式 |
| **PKWARE APPNOTE** | ZIP | 标准库 + `archive/zip` | 只需知道中央目录与数据描述符 |
| **RFC 4180** | CSV | `csv` | 一页读完，重点是引号转义 |
| **CommonMark 0.31.2 + GFM** | Markdown | `markdown` | 先读"块级优先、行内其次"的两段式 |
| **WHATWG HTML** | HTML | `html` | 只读 tokenizer 的容错规则 |
| **RTF 1.9.1** | RTF | `rtf` | 控制字表 + 目标（`\*`）语义 |
| **UAX #14** | 断行 | `docx` 排版 | 只取 CJK 与标点相关规则 |
| **OpenType spec** | 字体表结构 | `freetype` `fontapi` | `head`/`hhea`/`hmtx`/`OS2`/`cmap` 五张表 |

### 没有公开规范的格式

以下格式缺少完整、公开且可直接采用的规范。分析时通常需要结合已有逆向资料、开源实现和实际样本进行交叉验证：

| 格式 | 事实标准来源 |
|---|---|
| MOBI7 | PalmDOC 文档 + KindleUnpack 的实现 |
| KF8 / AZW3 | KindleUnpack（`EXTH 121`、`BOUNDARY`、Frag 表都是社区逆向） |
| LIT | `convertlit` / `liblit` |
| CHM | `chmlib` + ITSF/ITSP 逆向笔记 |
| PDG（超星） | 只有页字节形态的实测结论 |

---

## 2.5 文档格式特征与识别依据 {#ch-2-5}

本表汇总本书涉及的文件格式及其主要技术特征，并与后续章节的基础解析内容（L0/L1）对应。
> 难度星级是本书作者对从零实现至表中所列能力的工程工作量估计，不属于格式规范定义，也不是跨项目基准；`L3` 列表示是否支持写回原容器。

| 格式 | 判据（魔数 / 结构） | 容器 | 压缩 / 编码 | 加密 | 文本层 | 版式 | 难度 | L3 |
|---|---|---|---|---|:--:|---|:--:|:--:|
| **docx** | ZIP + `word/` 成员（无魔数） | ZIP/OPC | DEFLATE | Standard/Agile |  | flow | ★★☆ |  |
| **doc** | `D0 CF 11 E0 A1 B1 1A E1` | CFB | 无（正文未压缩） | RC4/XOR |  | flow | ★★★★ | →docx |
| **xlsx** | ZIP + `xl/` 成员 | ZIP/OPC | DEFLATE | Agile |  | grid | ★★★ |  |
| **xls** | CFB + `Workbook`/`Book` 流 | CFB | 无 | RC4/XOR |  | grid | ★★★★ | （增量） |
| **pptx** | ZIP + `ppt/` 成员 | ZIP/OPC | DEFLATE | Agile |  | canvas | ★★★ |  |
| **ppt** | CFB + `PowerPoint Document` | CFB | 无 | RC4/XOR |  | canvas | ★★★★ | →pptx |
| **pdf** | 文件头标识 `%PDF-`（部分读取器可能容忍前置字节；不应将其视为规范格式特征） | 自身语法 | Flate/LZW/DCT/JPX/JBIG2/CCITT | RC4/AES |  | fixed | ★★★★★ | （增量） |
| **djvu** | `AT&T` + `FORM` + `DJVU`/`DJVM` | IFF | BZZ/IW44/JB2 | — | 可选 | fixed | ★★★★ |  |
| **cbz** | ZIP + 图片成员；扩展名可作为辅助信号（无专用强制魔数） | ZIP | DEFLATE | — |  | fixed | ★ |  |
| **cbr** | `Rar!\x1a\x07` | RAR | RAR 专有 | `-hp` 头加密 |  | fixed | ★★ |  |
| **pdg** | ZIP/RAR 里 `.pdg` 占多数，或单页位图 | ZIP/RAR | 页本身是标准位图 | — |  | fixed | ★★ |  |
| **epub** | ZIP + `META-INF/container.xml`；有效 OCF 包还应满足 `mimetype` 约束 | ZIP/OCF | STORE（`mimetype`）+ DEFLATE（其他成员可选） | 字体混淆 |  | flow | ★★ |  |
| **odt / ott** | ZIP 首成员 `mimetype`，内容标识对应 ODF 文本文档或模板 | ZIP/OCF | STORE（`mimetype`）+ DEFLATE（其他成员可选） | — |  | flow | ★★ |  |
| **mobi** | PDB：`BOOK`@60 + `MOBI`@64，且非 KF8 | PalmDB | PalmDOC / HUFF-CDIC | DRM（不支持） |  | flow | ★★★★ | →docx |
| **azw3** | PDB + `FileVersion=8` / `BOUNDARY` / `EXTH 121` 有效 | PalmDB | 同 MOBI + Frag | DRM（不支持） |  | flow | ★★★★★ | →docx |
| **lit** | `ITOLITLS` | ITOLITLS | LZX | DRM（不支持） |  | flow | ★★★★ | →docx |
| **chm** | `ITSF` | ITSF | LZX | — |  | flow | ★★★★ | →docx |
| **fb2** | XML 根元素 `FictionBook` + 命名空间 | XML | — | — |  | flow | ★ |  |
| **rtf** | `{\rtf` | 文本 | — | — |  | flow | ★★ |  |
| **html** | `<html` / `<!doctype` / `<div`… （前 16 字节） | 文本 | — | — |  | flow | ★★ |  |
| **markdown** | 前 8 KiB 内有强标记（标题/围栏/表格/引用定义） | 文本 | — | — |  | flow | ★ |  |
| **csv** | RFC 4180 解析成功且 >1 行 | 文本 | — | — |  | grid | ★ |  |
| **text** | 兜底：能当 UTF-8/GBK 文本读 | — | — | — |  | flow | ☆ |  |
| **emf** | 偏移 40 起 ` EMF` | 记录流 | RLE | — | 可提取 | fixed（仅 CLI） | ★★★ |  |
| **wmf** | `D7 CD C6 9A`（placeable）或标准头 | 记录流 | RLE | — | 可提取 | fixed（仅 CLI） | ★★★ |  |

表中的判据是本项目用于初步分流的识别信号，不等同于完整的格式有效性验证。命中 ZIP 文件头、成员名或文本前缀，只能形成候选类型；后续仍须验证容器边界、必需部件、关系引用及具体内容结构。对于依赖扩展名的格式，扩展名也不能替代内容检查。

阅读本表时需注意以下两点：

1. **缺少专用魔数并不意味着无法识别格式**。docx 没有魔数，但 ZIP 成员表就是它的识别依据；
   CBZ 的识别则更具特殊性：它与 DOCX 均可采用 ZIP 容器，二者的外层字节结构并无本质区别，通常需要结合扩展名及内部成员特征进行判断。
2. **难度星级与文件大小无关**。`fb2` 只有 20 行就能到 L2；`azw3` 的 `EXTH 121`
   一个哨兵值判错，就会把能读的老书判成"打不开"。

---

## 2.6 文件格式识别的判定顺序与依据 {#ch-2-6}

以下代码节选自本仓库的格式嗅探实现（`cmd/detect.go::sniffType`），展示了当前判定顺序及各项判据的优先级。调整判定顺序可能改变识别结果，相关原因见下文。

![图 2-6](assets/fig-02-6-sniff-order.svg)

*图 2-6　格式嗅探顺序及各类判据的优先级*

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

格式嗅探顺序应考虑以下约束：

**① 优先识别 RAR 容器。**
`.cbr` 在市面上常被改名成 `.cbz`、`.zip`，甚至干脆没有扩展名。RAR 的签名
`Rar!\x1a\x07` 是全表里最独特的，优先识别 RAR，可避免将相关文件分派至错误的解析流程。
同时 RAR 里装的若全是 `.pdg`，必须当场分流到 PDG —— **同为 RAR 容器，页序语义不同**
（漫画按文件名自然序，PDG 按阅读顺序 `cov→bok→leg→fow→dir→正文→att→bac`）。

**② 随后识别 PDF、DjVu 和 RTF。**
它们都是"自身即格式"，不依赖容器。RTF 早于所有文本判定，因为
`{\rtf` 的字节也完全可能是合法纯文本的开头。

**③ FB2 的判定应先于 `IsAzw3`、`IsMobi` 和 `IsText`。**
FB2 是**单文件 XML**，本质就是纯文本；若先执行 `IsText`，FB2 文件可能被优先识别为普通文本文件。
判据必须是"根元素名 + FB2 命名空间"两个信号同时成立，否则会误伤普通 XML。

**④ LIT 和 CHM 的判定应先于 `IsHtml`、`IsOle2`、`IsZip` 和 `IsText`。**
这是因为容器格式的特征判定应先于对其内部内容类型的判断。
CHM 里装的帮助页就是 HTML 字节，先跑 `IsHtml` 会把 CHM 当网页；
而 LIT 的魔数在偏移 0，位置越靠前越不会被二进制字节误伤。

**⑤ OLE2 文件头不足以确定具体的 Office 文件格式。**
`doc` / `xls` / `ppt` 的容器布局完全相同（都是 CFB），**只看魔数分不出来**。
若要进一步区分格式，必须调用 `ole2.Open` 并检查容器内的流名称（`WordDocument` / `Workbook` / `PowerPoint Document`），
该操作已超出轻量级嗅探的职责范围，不宜仅为纠正异常扩展名而在此阶段执行。因此，轻量级嗅探阶段返回未知类型；后续再结合扩展名和容器内部的流名称进行识别。

**⑥ ZIP 分支内部也有次序：epub → odt → pdg → 未知。**
三者都靠成员表判断，互不重叠；都不满足就退回扩展名（docx/xlsx/pptx/cbz）。

**⑦ CSV、Markdown 与纯文本判定应按识别特征的明确程度安排顺序。**
例如，`a,b\n1,2` 既是合法文本，也可能符合 CSV 结构；若先按纯文本处理，后续便无法识别其表格组织方式。

### 两处刻意破例：用内容纠正扩展名

系统总体采用扩展名优先的策略，但在以下两种情况下，需要依据文件内容修正扩展名所暗示的格式：

| 破例 | 判据 | 处理 |
|---|---|---|
| `.xls/.doc/.ppt` 里其实是 ZIP | ZIP 魔数 | 改派给同名 OOXML 兄弟（只做这一个方向，因为它无歧义） |
| `.azw/.prc` 装的可能是 KF8 | `FileVersion=8` 等 | 分派至 `azw3` 解析流程，无需修改文件扩展名 |

对于反向情况（例如 `.xlsx` 文件实际采用 CFB 容器），系统不进行自动改派。仅凭 OLE2 魔数无法区分 DOC、XLS 与 PPT，贸然推断可能产生新的误判。

### 工程实现分析：嗅探读取范围与数据源管理

上面两张表（判定顺序 + 两处破例）在代码里落在 `source.go`。这个文件不大，
其中通过常量和注释明确限定了格式嗅探阶段的数据读取范围：

```go
// fileHeadProbe 是类型嗅探愿意读取的前缀长度。
//
// 大多数固定签名可在前 32 字节内判定；PalmDB/PDB 头部判据需要至少读取到偏移 78 字节。
// 64 KiB 是给 FB2/HTML 这类「前部特征」留足余量；
// 真正需要全文的判据（CSV 列一致性、Markdown/Text 编码统计）走 Bytes()。
```

这段注释体现了三项设计考虑：

**① 64 KiB 是根据判据所需的读取范围设定的上限。**
注释把每个格式的判据长度逐个列出来（`PDB 78` 是最长的一个），
因此，开发者可以根据各格式判据所需的字节范围复核该值是否合理。

**② "需要全文的判据"被显式分流出去了。**
CSV 的列一致性、Markdown/Text 的编码统计，本质上**无法用前缀判定**——
你必须看完整个文件才知道每一行是不是同样的列数。
若将全文判据与魔数判据放在同一读取路径中，可能导致嗅探阶段为判断 CSV 等格式而读取大量数据。

**③ 判据的读取成本应与其识别可靠性一并评估。**
这也是 [2.6](#ch-2-6) 决策顺序的隐性依据：越靠前的判据不只"更无歧义"，
同时，通常具有较低的读取成本。

与此配套，`fileSource` 为各格式解析器提供统一的数据源抽象：

```go
// fileSource 是「原始文档源」的统一表示：一次规范化，多处复用。
//
// 关键点：*os.File 进来时只保存 io.ReaderAt + size，打开阶段不复制内容；
// head / all 都是惰性物化的缓存。Reader() 返回的顺序读视图自带独立游标，
// 所以「先嗅探、再构造」两条路径可以共用同一份源。
```

其中三个设计要点分别解决以下问题：

| 词 | 解决什么 |
|---|---|
| `io.ReaderAt + size` | 打开 1 GB 的 PDF 时**不复制 1 GB 到内存**，只记两个字段 |
| `head` / `all` 惰性物化 | 嗅探只看 64 KiB；真需要全文（`Bytes()`）才物化，且**只物化一次** |
| `Reader()` 自带独立游标 | 嗅探把游标移到末尾后，构造阶段再 `Reader()` 仍是从头读 |

这一设计也体现了[概念 1：OPC 包结构与部件关系](mental-models.html#mm-1)所强调的统一数据入口原则：
**入口处把"字节源"这件事做完一次，后面所有层都不再关心它从哪来**。
如果缺少这一层，各格式解析器就需要分别处理 `io.Reader`、`[]byte` 与文件输入；加密文件还会引入额外的数据源管理逻辑。

---

## 2.7 文件格式识别与检查工具 {#ch-2-7}

排查格式识别问题时，建议先检查文件特征与容器结构，再进入代码分析。可按以下顺序执行：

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

使用上述命令时，还应注意以下两点：

- 在 Windows 环境中，`tar -tf` 通常更便于直接使用：Windows 自带 `tar`，不会因为路径编码或
  `__MACOSX` 之类噪声改变输出格式。
- **`--cmd=meta` 的 `decodable=false` 是"能打开但解不开"的信号**，不是"不支持格式"。
  PDG 的 00H/02H 编码就是这个典型：容器认得、页数得对、单页解码被明确拒绝。

---

## 2.8 本章小结 {#ch-2-8}

1. 先分**形态**（容器 / 记录 / 文本），再问格式；三者可以叠加。
2. 再定**版式**（flow / grid / canvas / fixed），它决定引擎、能力上限与操作集；
   版式与格式类别是两条独立的分类轴。
3. 认出**亲缘关系**：同语义换壳（doc↔docx）、同容器不同类别（ZIP 七兄弟）、同类格式的变体（ODT/OTT）。
4. 规范**按表查**，不通读；五类格式没有公开规范，只能靠逆向实现对照。
5. 判定顺序**是知识不是实现细节**：RAR 最先、FB2 抢在文本前、LIT/CHM 抢在 HTML 前、
   OLE2 三兄弟只能看流表。

下一章将介绍 ZIP 与 OPC。两者是多种容器型文档格式共同依赖的基础，
docx、xlsx、pptx、epub、odt、cbz 与 pdg 等格式的基础解析均涉及这一层。
