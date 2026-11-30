---
title: "第三章 文件容器、压缩与编码基础"
sub: "3"
vol: "第一卷 · 文档格式与基础原理"
vol_short: "第一卷 · 基础原理"
order: 2
book: true
date: "2026-11-27"
desc: "介绍 ZIP/OPC 与 OLE2/CFB 容器结构、Office 文档加密、压缩与字符编码、XML 解析策略，以及文档度量单位和字体文件结构。"
tags: ["Office", "文档引擎"]
nav_prev: "/office-kernel/ch01-format-map.html"
nav_prev_title: "第二章 文档格式体系与分类"
nav_next: "/office-kernel/part03-ooxml.html"
nav_next_title: "第四章 OOXML 文件格式体系与解析"
level: "进阶"
prereq: "第二章"
goals:
  - "掌握 ZIP/OPC 与 OLE2/CFB 两类容器的内部结构及解析方法"
  - "理解文档加密、压缩和字符编码机制，并明确相关库的默认处理行为及其限制"
  - "掌握文档度量单位的换算关系及字体文件的基本组织结构"
---

<div class="qr-float">{% include qr.html %}</div>

# 第三章 文件容器、压缩与编码基础：ZIP、OPC 与 OLE2/CFB

> **导航**：[总目录]({{ '/catalog.html' | relative_url }})
> **上一章**：[第二章 文档格式体系与分类](ch01-format-map.html) | **下一章**：[第四章 OOXML](part03-ooxml.html)

本章介绍多种文档格式共用的基础技术，包括 ZIP/OPC 与 OLE2/CFB 容器、压缩与加密机制、XML 解析策略，以及文档度量单位和字体文件结构。DOCX、XLSX、PPTX、EPUB、ODT、CBZ 和 PDG 等格式均涉及 ZIP 容器或相关包结构，其解析流程依赖本章所述的基础机制。容器结构或关系信息处理不当，可能导致多个格式的文件同时无法正常读取；此类问题应首先从中央目录、关系文件和内容类型声明等容器信息入手排查。

> **概念对照**：容器与文档部件之间的关系见[核心概念 1](mental-models.html#mm-1)。容器组织、压缩编码与 XML 解析分别承担不同职责，相关内容将在本章各节中说明。

---

## 3.1 ZIP 容器与 OPC 包结构 {#ch-3-1}

> **前置**：[2.1 文档文件的基本存储形态](ch01-format-map.html#ch-2-1) · [2.3 格式类别表](ch01-format-map.html#ch-2-3)
> **相关**：[4.1 OOXML 最小可用流程](part03-ooxml.html#ch-4-1) · [4.9 关系网与写回](part03-ooxml.html#ch-4-9) · [7.1 EPUB 文件结构与内容组织](part06-ebook.html#ch-7-1) · [7.2 ODT](part06-ebook.html#ch-7-2)


![图 3-1](assets/fig-03-1-opc-package.svg)

*图 3-1　OPC 包结构及其解析步骤：读取内容类型声明、解析关系并定位目标部件*

### 技术问题

仅通过 `unzip -l book.docx` 列出成员，尚不足以确认 DOCX 包结构有效。还需要验证以下三个方面：

1. **`[Content_Types].xml` 中未声明的部件类型可能导致 Word 拒绝打开文件**；
2. **`_rels/.rels` 用于确定主文档部件**，不应假定其路径必定为 `word/document.xml`；
3. **DEFLATE 之外还有 STORE**，且 OCF 规范要求 `mimetype` 必须是**首成员且 STORE 不压缩**。

### 数据结构设计

ZIP 的三段结构（`archive/zip` 已实现，知道即可）：

```
[局部文件头 + 数据]*   ← 每条：签名 50 4B 03 04、压缩方法、CRC、压缩/原始长度、文件名
[中央目录]*            ← 每条：签名 50 4B 01 02，重复一遍上述 + 偏移
[中央目录结束 EOCD]    ← 签名 50 4B 05 06，含中央目录偏移与条数
```

OPC 层的三件套：

```go
// docx/opc_parse.go（概念签名）
type OpcPackage struct {
    ContentTypes map[string]string // part 名 → ContentType
    Rels         []Relationship    // 关系：Id / Type / Target / TargetMode
    Parts        map[string][]byte
}
type Relationship struct{ ID, Type, Target string; External bool }
```

三个不变量：

1. **每个被引用的 part 都必须在 `[Content_Types].xml` 里有类型**（Default 按扩展名，Override 按路径）。
2. **关系文件本身也在包里**：`_rels/.rels`（包级）、`word/_rels/document.xml.rels`（part 级）。
3. **`TargetMode="External"` 的目标不是 part**，不能去包里找（超链接最常见的错）。

### 实现算法：定位主文档

```
① 读 _rels/.rels，找 Type 以 /officeDocument 结尾的那条 → Target（常是 word/document.xml）
② 读该 part 的 rels，按需取 styles / numbering / theme / settings / header / footer / media
③ 内部 Target 按 OPC 部件 URI 规则相对于源 part 解析；需要规范化相对路径与 `..` 段，并正确处理 URI 转义。不能直接使用文件系统路径函数替代部件 URI 解析；外部 Target 则按 URI 处理，不得作为包内路径读取。
④ 根据 `[Content_Types].xml` 查验部件类型；若缺少相应声明，应报告包结构异常，不应自行推断
```

复杂度 O(part 数)，因为都要读一遍；缓存包对象后单 part 取用 O(1)。

### 退化与畸形输入

| 现象 | 处理 |
|---|---|
| 中央目录缺失 / 偏移错（可能由写入未完成、文件截断或损坏造成） | 可尝试从局部文件头顺序恢复；必须处理数据描述符、ZIP64 等情况。恢复结果属于容错读取，不应据此认定包结构完整；边界无法可靠判定时应报错（[14.2 探针](part13-methodology.html#ch-14-2)） |
| 有数据描述符（bit 3 置位） | 长度在数据后，中央目录才是权威 |
| 成员名带 `../` 或绝对路径 | 拒绝（zip slip） |
| 大小写不一致（`Word/Document.xml`） | 按 OPC 规则**大小写敏感**，别迎合 |
| 空目录项 | 忽略，不创建零字节 part |

### 实现难点与验证方法

| 陷阱 | 症状 | 验证 |
|---|---|---|
| 硬编码 `word/document.xml` | 少数文档（改了主 part 名）打不开 | 用 `.rels` 定位，见上 |
| 忘记 `[Content_Types]` 登记 | 回写后 Word 报"文件已损坏" | [4.9](part03-ooxml.html#ch-4-9) |
| 把 `mimetype` 压缩了 | `epub`/`odt` 认不出来（`odt.IsOdtData` 读首成员原文） | [7.2](part06-ebook.html#ch-7-2) |
| 仅依据扩展名判断 ZIP 容器 | 扩展名为 `.docx` 的文件实际可能是 CBZ | [2.6 判定顺序](ch01-format-map.html#ch-2-6) |

---

## 3.2 OLE2 复合文件结构 {#ch-3-2}

> **前置**：[3.1 ZIP 与 OPC](#ch-3-1)
> **相关**：[5.1 DOC 文件结构概述](part04-binary-office.html#ch-5-1) · [5.3 `.xls`](part04-binary-office.html#ch-5-3) · [5.4 PPT 文件结构与内容解析](part04-binary-office.html#ch-5-4) · [3.3 加密](#ch-3-3)


![图 3-2](assets/fig-03-2-cfb-layers.svg)

*图 3-2　CFB 的主要寻址结构：Header、FAT、Directory 与 MiniFAT/Stream。文件签名只能识别 OLE2 容器，不能直接确定其承载的 Office 格式*

### 技术问题

`.doc/.xls/.ppt` 是同一个容器，**魔数完全相同**：

```
D0 CF 11 E0 A1 B1 1A E1
```

因此，轻量级嗅探阶段只能返回 `DocUnknown`（[2.6](ch01-format-map.html#ch-2-6)）。进一步的格式识别需要打开容器并检查其中的流名称。

### 数据结构设计

```
Header(512B)  →  SectorShift(9→512B / 12→4096B)、MiniSectorShift、FAT 扇区数、目录起始扇区
FAT           →  一张 uint32 数组：每个扇区的后继扇区号（0xFFFFFFFE = 链尾）
MiniFAT       →  小于 4096B 的流，存在 mini stream 里，用另一套扇区编号
Directory     →  红黑树形式的条目：名字(UTF-16LE, 64B) / 类型 / 起始扇区 / 长度
```

三类格式对应的关键流如下：

| 格式 | 关键流 |
|---|---|
| `.doc` | `WordDocument` + `0Table` 或 `1Table`（由 FIB 的 `fWhichTblStm` 决定） |
| `.xls` | `Workbook`（BIFF8）或 `Book`（BIFF5） |
| `.ppt` | `Current User` + `PowerPoint Document` + `Pictures` |

另外：**加密后的 OOXML 也在这里** —— 一个 CFB 里装着
`EncryptionInfo` + `EncryptedPackage`（[3.3](#ch-3-3)）。

### 实现算法

```
Open(r):
  readHeader → 校验 SectorShift ∈ {9,12}（两个都要支持）
  按 FAT 链收集目录扇区 → 遍历目录项 → 建 name→entry 表
  对每个 entry：按 length 沿 FAT（或 MiniFAT）链读满，读到 EOF 提前结束算容错成功
```

解析器还应处理以下异常或非标准情况：

1. **流长度字段大于实际可读字节**（截断文件）→ 按实际可读取的数据返回，并避免触发 panic；
2. **零长度流** → 合法（有些生成器会写空流占位）；
3. **目录树环**（损坏）→ 用 visited 集合，遇到回头就停。

### 实现难点与验证方法

| 陷阱 | 症状 | 验证 |
|---|---|---|
| 只支持 512B 扇区 | 大文件（4096B）全乱 | `ole2` 的单测覆盖两种 SectorShift |
| 未校验 `length` 即进行切片 | 截断文件可能触发 panic | 仓库 `penpilot-ole2-stream-eof.md` 记录的就是这条 |
| 把 `Book` 当成未知 | 老 xls 打不开 | 同时识别这两种流名称 |
| 在 CFB 里做全量解压 | 内存翻倍 | 大文件用流式读（[2.6](ch01-format-map.html#ch-2-6) 的 `openInput`） |

### 工程实现分析：流长度与扇区填充数据的边界

针对表中所述的截断文件问题，`ole2/stream_reader.go` 在 `Read` 方法开始处先限制本次读取长度，再执行底层读取：

```go
// MS-CFB 2.6.1：流长度由目录项的 StreamSize 定义，扇区链尾部剩下的
// 填充字节不属于该流，读它们没有任何定义。旧实现只靠 FAT 链结束来停，
// 于是「流的最后一个扇区没填满」时会把填充字节当数据吐出来。
//
// 实测的伤害（语料 179.xls / 191.xls）：Workbook 流 StreamSize 分别
// 6748 / 21332，都正好落在 BIFF 记录边界上；BIFF 扫描器于是把填充区
// 当记录头读，拿到 size=8704 之类的假长度，记录体读不满 ⇒ 整份文件
// 报 unexpected EOF 而打不开。Excel/WPS 打开同一文件完全正常。
if r.size > 0 {
    rem := r.size - r.offset
    if rem <= 0 {
        return 0, io.EOF
    }
    if int64(len(p)) > rem {
        p = p[:rem]
    }
}
```

这段注释记录了该问题的定位过程，关键步骤如下：

1. **症状是 `unexpected EOF`**，第一反应会去查"文件是不是截断了"、"FAT 链是不是断了"。
2. **问题并非读取数据不足，而是读取范围超出了流的实际长度**：CFB 的扇区链按 512B（或 4KB）对齐，
   而流的真实长度由目录项的 `StreamSize` 决定。两者不整除时，最后一个扇区尾部有填充。
3. **填充区被 BIFF 扫描器当成了记录头**：`6748` / `21332` 这两个长度正好落在记录边界上，
   随后，填充字节被误解析为下一条记录的长度（例如 8704），导致记录体读取失败。
4. **最强的判据是"别的软件能打开"**：Excel / WPS 都正常 ⇒ 文件本身没问题，
   说明当前读取方式超出了规范所定义的边界。

这一案例表明：当解析器报告 EOF，而其他兼容实现能够正常打开同一文件时，应检查读取边界及流长度的处理方式，不宜直接将问题归因于文件损坏。

顺带还有一处性能取舍，同样写在注释里：

```go
// maxSectorBatch 限制一次底层读合并的扇区数（512B*128=64KB，4KB*128=512KB）。
// 合并可以把「每扇区一次 Seek+Read」压成「每 128 扇区一次 ReadAt」，
// 这是 ole2 流读取的主要系统调用开销来源。
const maxSectorBatch = int64(128)
```

批量值 `128` 对应的读取量分别为：512B 扇区时 64 KB，4 KB 扇区时 512 KB。该值用于平衡系统调用次数与单次读取规模。之所以不采用无限合并，原因在于：
因为 CFB 的分配器**通常**连续，但**不保证**连续；合并必须逐扇区检查后继，
批次越大，遇到不连续时浪费的预检查越多。

---

## 3.3 Office 文档加密机制 {#ch-3-3}

> **前置**：[3.1](#ch-3-1) · [3.2](#ch-3-2)
> **相关**：[6.6 PDF 表单域与数字签名](part05-pdf.html#ch-6-6) · [7.4 MOBI](part06-ebook.html#ch-7-4) · [13.9 IPC 桥](part12-edit-product.html#ch-13-9)

### 技术问题

文档无法打开并不一定意味着格式解析失败，也可能是文件采用了当前流程尚未处理的加密机制。本节介绍本项目涉及的五类加密方案及其识别方式。

### 五类加密机制

| 方案 | 用在哪 | 判据 | 本仓库 |
|---|---|---|---|
| **Standard handler R2–R4** | 老 OOXML / 老 Office | CFB 里 `EncryptionInfo` 版本号 3/4 | 支持（RC4 / AES-128） |
| **Agile encryption** | Office 2010+ | `EncryptionInfo` 版本 4.4 + XML 描述 | 支持（AES + HMAC 校验） |
| **Extensible encryption** | 少数第三方 | 版本 3.2 | **不支持**，明确报错（`ole2/README.md`） |
| **PDF `/Encrypt`** | PDF | `trailer /Encrypt n 0 R`，`/Filter` 给算法 | `pdf/decrypt_StdHandler.go`、`decrypt_filterAES*.go` |
| **DRM**（MOBI/AZW3/LIT） | 电子书 | EXTH / 元数据标记 | **不支持**，应返回明确的功能限制提示，而不是误报为校验失败 |

PDF 权限字段（`/P`）是 32 位整数，其中相关位用于声明打印、修改和内容复制权限。**该字段不构成可靠的安全边界**，因为部分阅读器或处理工具可能不执行这些限制，因此应将其视为文档权限声明。

### Agile 加密的处理流程

```
1. 从 EncryptionInfo 的 XML 里取 keyData: saltValue / hashAlgorithm / spinCount
2. 迭代 hash(spinCount) 派生密钥
3. 使用 `encVerifierHash` 验证密码；密码验证失败时应立即终止解密
4. 分段解密 EncryptedPackage（4096B 一段，每段独立 IV）
```

**错误类型应准确区分**：密码验证失败应返回密码错误；遇到未实现的加密方案或缺少必要密钥信息时，应返回相应的不支持错误。
若使用错误密码继续执行解密，最终可能被误报为文件损坏，导致用户无法区分密码错误与文件本身的完整性问题。

### 实现难点与验证方法

| 陷阱 | 症状 | 验证 |
|---|---|---|
| 把"加密"当"解析失败" | 提示"不支持该格式" | `IsEncrypted()` 单独一条通路 |
| 密码错报成损坏 | 用户重下文件 | 必须有 verifier 校验步 |
| 支持 Extensible 的半成品 | 解出半个包，后续全崩 | 明确 `ErrUnsupportedEncryption` |
| 忽略 4096B 分段 | Agile 大文件只有第一段对 | 分段解密单测 |

---

## 3.4 XML 解析机制与实现选择 {#ch-3-4}

> **前置**：[3.1](#ch-3-1)
> **相关**：[4.2 docx 正文](part03-ooxml.html#ch-4-2) · [4.9 写回](part03-ooxml.html#ch-4-9) · [13.2 OOXML 文档修改与回写](part12-edit-product.html#ch-13-2)


![图 3-4](assets/fig-03-3-dom-vs-encodingxml.svg)

*图 3-4　DOM 解析与 `encoding/xml` 结构化解析的差异及其对回写行为的影响*

### 技术问题

`encoding/xml` 适合将 XML 解码为 Go 数据结构，而 OOXML 编辑通常还要求局部修改后尽可能保留未修改内容。两种处理方式在以下方面存在差异：

| # | 约束 | `encoding/xml` 的表现 |
|---|---|---|
| 1 | 在要求字节级保真时，原命名空间前缀需要保留 | 重新序列化时可能采用不同前缀；只要命名空间 URI 不变，XML 语义通常不变 |
| 2 | 在要求字节级保真或兼容特定工具链时，需要保留原属性顺序 | XML 语义不依赖属性顺序；结构化序列化可能改变属性排列 |
| 3 | 未知元素和属性可能承载扩展信息，应避免无意丢弃 | 未映射到 Go 结构体的内容通常不会自动保留 |
| 4 | `xml:space="preserve"` 要求应用层保留相应空白 | `encoding/xml` 不会自动执行文档级空白保留策略；应在应用层读取该属性并保留字符数据，必要时结合自定义解码逻辑 |
| 5 | 对未修改内容的往返保真要求 | 自闭合形式、字符转义和 XML 声明等词法细节可能发生变化 |

若无法满足这些要求，序列化结果可能丢失文档信息，或无法被原有办公软件正确读取。

### 数据结构设计

本项目采用轻量级 DOM 实现（参见 `docx/xml_dom.go`）：

```go
type Node struct {
    Name     string            // 保留原始前缀
    Attrs    []Attr            // 有序切片，不是 map
    Children []*Node
    Text     string
    // 可选：原始字节区间，用于"未改动则整段透传"
}
```

两个关键设计：

- **有序属性**：使用 `[]Attr` 而非 `map`，以便在需要时保留原文件中的属性排列；
- **原始区段保留**：修改过的节点重新序列化，未修改的节点尽可能保留原始字节。这一机制是实现 [4.9](part03-ooxml.html#ch-4-9) 所述往返一致性的关键。

### 实现算法：最小编辑

```
以修改一个 run 的字体属性为例：
  ① 定位 run 节点（不要重建整棵树）
  ② 只在 run 的 rPr 里增删/改 w:rFonts
  ③ 该节点标记 dirty
序列化：
  dirty 节点 → 由 DOM 重建
  未 dirty 节点 → 输出原始字节切片
```

时间复杂度：节点定位为 O(树规模)，序列化为 O(总字节数)。如需优化重复查询，可建立从节点路径到节点对象的索引。

### 实现难点与验证方法

| 陷阱 | 症状 | 验证 |
|---|---|---|
| 用 map 存属性 | 回写后属性顺序变，某些工具拒收 | `content_run_xml_equiv_test.go` |
| 丢弃未知节点 | 保存后丢失 `w15:*` 效果 | `content_escape_idempotent_test.go` |
| 转义处理不一致 | `&amp;` 被转换为 `&`，再次解析时产生语义偏差 | `xml_dom` 的幂等单测 |
| 未处理 `xml:space` | 行首空格在回写时丢失 | `ce_space_advance_test.go` |

---

## 3.5 压缩算法与字符编码 {#ch-3-5}

> **前置**：无（可与本节并列阅读）
> **相关**：[6.4 PDF 滤镜](part05-pdf.html#ch-6-4) · [7.4 MOBI](part06-ebook.html#ch-7-4) · [7.6 LIT/CHM](part06-ebook.html#ch-7-6) · [8.3 DjVu 页面结构与图像编码](part07-comic-metafile.html#ch-8-3)

### 技术问题

压缩算法及其应用格式不一致，是文档解析中需要单独处理的一类问题。本节列出七种常见算法及其对应格式，以便确定解码路径。

### 七种算法的分布

| 算法 | 用在哪 | 特点 | 实现位置 |
|---|---|---|---|
| **DEFLATE** | ZIP 容器系列（docx/xlsx/pptx/epub/odt/cbz/pdg） | 标准库支持 | `compress/flate` |
| **LZX** | CHM（ITSF）与 LIT（ITOLITLS） | 基于滑动窗口的压缩算法，包含多种块类型 | `chm` / `lit` |
| **PalmDOC** | MOBI7 文本 | 极简 LZ77（只有两种回溯） | `mobi/palmdoc.go` |
| **HUFF/CDIC** | MOBI 大文本 | 两级 Huffman + 字典 | `mobi/huff.go` |
| **BZZ** | DjVu 文本区 | Burrows-Wheeler + MTF + 算术编码 | `djvu` |
| **IW44** | DjVu 图像 | 小波，有损 | `djvu` |
| **JB2** | DjVu 位图 | 符号字典 + 逐次细化（ZP 算术编码） | `djvu` |

PDF 侧还要认：`FlateDecode` `LZWDecode` `ASCII85Decode` `ASCIIHexDecode` `RunLengthDecode`
以及图像专用 `DCTDecode`（JPEG）`JPXDecode`（JPEG2000）`CCITTFaxDecode` `JBIG2Decode`。

 > **JB2 与 JBIG2 应采用不同的解码实现**：两者确实同源（JBIG2 由 DjVu 的 JB2 演化而来，
> 核心都是"符号字典 + 算术编码 + 符号拼版"），但代码各走各的 —— DjVu 位图在 `djvu` 包
> （`jb2_decode.go` 解记录流、`zp.go` 是算术编码器、`page.go` 管 `Djbz`/`INCL` 字典继承），
> PDF 的 `/JBIG2Decode` 在 `pdf/filter_JBIG2Decoder.go`（底层 `pdf/internal/jbig2`）。改一边不会影响另一边。

### 字符编码：比压缩更容易失败

| 编码 | 出现位置 | 判据 |
|---|---|---|
| UTF-16LE | CFB 目录名、docx 部分字段 | BOM 或上下文 |
| **GBK / GB18030** | 中文老文档、CSV、TXT | 需要嗅探 + 回退 |
| `fcCompressed` | `.doc` 正文 piece | 一个 bit 决定 8 位还是 16 位 |
| 单字节码页 | `.doc` 的 ANSI、PDF 的 WinAnsi | 码页号在字体/文档属性里 |

需要特别说明：`.doc` 正文中的 `fcCompressed` 标志表示字符编码宽度的切换，并非通用压缩算法。
`fcCompressed = 1` 时每个字符占 1 字节，值域是 CP1252/GBK 之类；
置 0 时才是 UTF-16LE。若该标志解释错误，文档结构仍可能被正确解析，但正文字符会出现系统性乱码。

### 实现难点与验证方法

| 陷阱 | 症状 | 验证 |
|---|---|---|
| 把 `fcCompressed` 当压缩算法 | 文字乱码但版式正确 | [5.2](part04-binary-office.html#ch-5-2) |
| GBK 当 UTF-8 硬解 | 半个汉字、`锟斤拷` | 嗅探 + 失败回退 |
| LZX 块类型 3 未实现 | CHM 只有部分页正常 | `chm` 单测覆盖三种块 |
| ASCII85 的 `z` 简写漏掉 | 图像花屏 | `pdf/filter_ASCII85Decoder.go` |

---

## 3.6 文档度量单位与字体文件结构 {#ch-3-6}

> **前置**：无
> **相关**：[11.2 字体度量与文本尺寸计算](part10-layout.html#ch-11-2) · [10.4 单位与坐标](part09-model.html#ch-10-4) · [附录 B](appendix.html#app-b)

### 技术问题

Office 及相关文档格式涉及多种长度单位，各单位的定义和适用范围并不相同：

| 单位 | 基准 | 出处 |
|---|---|---|
| twip | 1/20 pt（1/1440 inch） | Word 的 `w:sz` 除外的绝大多数尺寸 |
| half-point | 1/2 pt | 字号 `w:sz` |
| eighth-point | 1/8 pt | 边框宽度 `w:sz`（边框） |
| EMU | 1/914400 inch | DrawingML / OOXML 图形 |
| pt | 1/72 inch | PDF、WMF/EMF 部分字段 |
| px | CSS 像素（96 dpi 基准） | HTML、Canvas Editor |
| 1/100 mm | 公制 | ODF、部分 PDF |
| 1/8 pt | — | 同上，注意与 eighth-point 同值不同名 |

单位换算错误会造成页面元素整体偏移或缩放，其表现可能与排版算法缺陷相似。因此，[14.1](part13-methodology.html#ch-14-1) 的保真度测试应首先核对单位定义及换算关系。

### 字体容器

| 容器 | 说明 | 解析要点 |
|---|---|---|
| ttf / otf（sfnt） | 表目录 + 表 | `head`（unitsPerEm）、`hhea`（ascent/descent/lineGap）、`hmtx`（advance）、`OS/2`、`cmap` |
| ttc | 多个 sfnt 共享表 | 先读 ttc 头拿偏移数组 |
| woff / woff2 | Web 字体，表压缩 | woff 每表 zlib；woff2 用 brotli + 变换 |
| Type1 / CFF | PDF 常用 | 字形是 charstring，不是 glyf |

三个排版必用的量：

```
基线以上 = ascent * fontSize / unitsPerEm
基线以下 = descent * fontSize / unitsPerEm
行高默认 = (ascent + descent + lineGap) * fontSize / unitsPerEm
```

**中文字体的度量差异**：部分中文字体在 `OS/2` 与 `hhea` 表中提供的 ascent/descent 数值并不一致，
不同单位的选择会直接影响行高计算结果（[11.2](part10-layout.html#ch-11-2)）。
本仓库因此把"字体度量"独立成缓存层（`docx/glyphcache/`），避免同名字体被混用。

### 实现难点与验证方法

| 陷阱 | 症状 | 验证 |
|---|---|---|
| EMU 当 twip | 图形缩小 635 倍 | `ooxml/units_test.go` |
| 直接使用 px 进行排版计算 | DPI 变化后布局结果发生偏移 | 统一在 pt/EMU 上算，最后一步才转 px |
| 字号取整 | 小字号行高塌陷 | 用 half-point 整数，别转 float pt 再回来 |
| 中文字体 `OS/2` vs `hhea` 混用 | 行距随机偏大 | `metric_font_yahei_latin_test.go` |
| 字体回退不考虑 CJK | 宋体缺失后变方框 | `docx/host_font.go` |

### 工程实现分析：单位换算常量的数据类型

`ooxml/units.go` 集中定义了单位换算常量与函数，相关实现如下：

```go
const (
    TwipsPerPt    = 20.0
    EmuPerPt      = 12700.0
    EmuPerPixel96 = 9525.0 // 914400/96
    PixelsPerPt   = 96.0 / 72.0
)

func TwipsToPt(t float64) float64 { return t / TwipsPerPt }
func EmuToPt(e float64) float64   { return e / EmuPerPt }
func PxToPt(px float64) float64   { return px * 72.0 / 96.0 }
func PtToPx(pt float64) float64   { return pt * PixelsPerPt }
```

**① 换算函数的参数类型决定了运算结果的数值类型。** 在 Go 中，未显式指定类型的常量可根据表达式上下文参与运算。对于 `t float64`，即使常量写作 `20`，`t / 20` 仍执行浮点除法，并不会因为常量外观是整数而转为整数除法。因此，是否使用 `20.0` 应以代码可读性和类型表达为依据，不应将其解释为避免该表达式发生整数除法的必要条件。

**② `EmuPerPixel96 = 9525.0` 对应精确的单位比例。** 由于 `914400 / 96 = 9525`，在 96 dpi 条件下，1 px 对应 9525 EMU。该比例本身为整数，但实际换算结果是否需要舍入，仍取决于输入值及后续计算。

**③ `PixelsPerPt = 96.0 / 72.0` 是无限小数。** $96/72 = 4/3 = 1.333\ldots$
⇒ `PxToPt` 与 `PtToPx` **不互为精确逆运算**。所以：

```go
// 避免对同一数值进行重复单位换算
bad:  px → pt → px → 排版
good: px → pt → 一直用 pt → 最后一步才回 px
```

这也解释了本节陷阱表里"统一在 pt/EMU 上算，最后一步才转 px"那条：
这并非 px 单位本身存在问题，而是因为**非精确换算会在每次往返转换中引入额外误差**。

**④ 换算函数为何采用 `float64` 而非 `int64`。**
因为输入本来就是浮点（`w:sz` 可能写成 `21.5` 表示 10.75pt 字号），
而且上游 [10.4 `CeNum`](part09-model.html#ch-10-4) 已经把"前端传来的小数"这一层挡掉了。
因此，数值处理应明确分层：输入阶段执行必要的合法性与范围检查，内部计算保留所需精度，输出阶段再按目标格式的要求进行舍入。

---

## 本章小结

1. ZIP 由局部文件头、中央目录和 EOCD 等结构组成；OPC 通过内容类型声明、关系文件与部件组织文档包。主文档应通过 `.rels` 关系定位，不应硬编码路径。
2. CFB 的三种流是 `doc/xls/ppt` 的唯一区分依据；扇区要同时支持 512 与 4096。
3. 不同格式采用不同加密机制；错误处理应区分密码错误、文件损坏与当前实现不支持的加密方案。
4. XML 编辑层应根据回写保真要求保留属性顺序、命名空间前缀和未知节点，并验证序列化过程的一致性。
5. `fcCompressed` 是编码切换不是压缩；GBK 与 UTF-8 不能硬解。
6. 文档排版涉及多种度量单位与字体容器；实现时应先统一单位体系，再进行尺寸计算与布局。

下一章将介绍 OOXML 格式及其文档语义结构：[第四章 OOXML 文件格式体系与解析](part03-ooxml.html)。
