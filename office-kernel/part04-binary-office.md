---
title: "第五章 Office 二进制文件格式解析"
sub: "5"
vol: "第二卷 · 文档格式解析"
vol_short: "第二卷 · 格式解析"
order: 4
book: true
date: "2026-11-27"
desc: "介绍 OLE2/CFB 复合文档结构，以及 DOC、XLS、PPT 二进制格式中的关键数据组织方式。"
tags: ["Office", "文档引擎"]
nav_prev: "/office-kernel/part03-ooxml.html"
nav_prev_title: "第四章 OOXML 文件格式体系与解析"
nav_next: "/office-kernel/part05-pdf.html"
nav_next_title: "第六章 PDF 文件结构与内容解析"
level: "深入"
prereq: "第三章、第四章"
goals:
  - "解析 CFB 目录与数据流，并依据 FIB 及片段表还原文档文本"
  - "提取旧版 DOC、XLS 和 PPT 文件中的结构化内容"
  - "分析将旧版 Office 文档转换为 OOXML 时的信息损失及其边界"
---

<div class="qr-float">{% include qr.html %}</div>

# 第五章 Office 二进制文件格式解析与兼容处理

> **导航**：[总目录]({{ '/catalog.html' | relative_url }})
> **上一章**：[第四章 OOXML](part03-ooxml.html) | **下一章**：[第六章 PDF](part05-pdf.html)

DOC、XLS 和 PPT 均采用 OLE2/CFB 复合文件容器，但三种格式的内部数据结构并不相同，分别使用各自的目录流、索引及记录组织方式。本章将介绍其主要结构及解析方法。

本书的参考实现不直接在旧版二进制格式上执行原生编辑，而是先提取文档内容，再将其转换为 OOXML 内部表示，以复用统一的文档处理流程（见[5.5](#ch-5-5)）。这种格式归一化方案降低了多格式编辑的实现复杂度，但可能造成部分格式信息丢失。实现时应明确转换范围，并记录无法保留的内容。

> **概念对照**：容器与文档内容之间的关系见[核心概念 1](mental-models.html#mm-1)。CFB 使用 FAT 链管理数据扇区；DOC 格式中的 FIB、片段表和目录流则承担不同的数据定位职责。解析时需要分别处理容器层与文档格式层的索引结构。

---

## 5.1 DOC 文件结构概述 {#ch-5-1}

> **前置**：[3.2 OLE2](part02-foundation.html#ch-3-2)
> **相关**：[5.2 正文](#ch-5-2) · [5.5 归一化](#ch-5-5)

### 技术问题

`.doc` 的入口是 `WordDocument` 流起始位置的 **FIB**（File Information Block）。FIB 由版本相关的多个字段组构成，其整体长度并非固定为 512 字节。FIB 存在多个版本（Word 6/95/97/2000/2002/2003），字段布局有所差异。因此，解析正文及其他结构前，应先验证 FIB 基本字段、识别版本，再按对应布局读取后续字段。

### 三条流

```
WordDocument   ← FIB 在开头；同时承载正文的"碎片池"
0Table / 1Table ← 二选一，由 FIB 的 fWhichTblStm 位决定（0 → 0Table，1 → 1Table）
Data           ← 可选
```

`fWhichTblStm` 是 FIB base 区中的标志位，用于选择对应的表流。若选择错误，后续结构偏移与内容解析都会受到影响，表现可能类似编码错误。

### FIB 里最该先读的字段

| 字段 | 用途 |
|---|---|
| `nFib` | 版本号（0x00C1 = Word 97） |
| `fWhichTblStm` | 选 0Table 还是 1Table |
| `fcMin` / `ccpText` | 正文在 `WordDocument` 流的范围 |
| `fcClx` / `lcbClx` | 表流中 CLX（piece table）的位置 |
| `fEncrypted` / `fObfuscated` | 是否加密（[3.3](part02-foundation.html#ch-3-3)） |

### 实现难点与验证方法

| 陷阱 | 症状 | 验证 |
|---|---|---|
| 硬编码用 `1Table` | 一半文档内容错乱 | 读 `fWhichTblStm` |
| FIB 按 Word 2003 结构读 | 老版本字段错位 | 先读 `nFib` 分支 |
| 将 FIB 长度或正文起点硬编码为 512 字节 | 正文及后续结构偏移错误 | 按 FIB 版本解析字段组，并使用规范定义的流内偏移 |

---

## 5.2 DOC 正文结构与文本解析 {#ch-5-2}

> **前置**：[5.1](#ch-5-1) · [3.5 `fcCompressed`](part02-foundation.html#ch-3-5)
> **相关**：[4.2 docx 正文](part03-ooxml.html#ch-4-2) · [10.3 双向转换](part09-model.html#ch-10-3)

### 技术问题

`.doc` 正文并非按逻辑顺序连续存储，而是由多个 piece 组成。每个 piece 记录其在文件流中的物理位置，以及在逻辑文档中的字符位置。该结构由 CLX 中的 `PlcPcd` 描述，通常称为 **piece table**。

### 结构

```
CLX
 ├─ Prc[]                     属性修正（可选，跳过）
 └─ Pcdt
     ├─ lcb
     └─ PlcPcd
         ├─ CPs[]   ← 逻辑字符位置（n+1 个）
         └─ Pcd[]   ← n 个，每个含 fc（物理偏移）+ fCompressed
```

需要注意：`fc` 中包含标志位，物理偏移应通过 `fc & 0x3FFFFFFF` 提取。`fCompressed` 为 1 时，该 piece 使用 8 位字符编码；为 0 时使用 UTF-16LE 编码。字符数与实际读取字节数的换算应依据相应标志和偏移规则处理。

### 实现算法

```
for i in 0..n-1:
    cpStart, cpEnd = CPs[i], CPs[i+1]
    charCount = cpEnd - cpStart
    fcRaw = Pcd[i].fc
    isCompressed = (fcRaw & 0x40000000) != 0
    fc = fcRaw & 0x3FFFFFFF
    if isCompressed:
        byteOffset = fc / 2
        bytes = WordDocument[byteOffset : byteOffset + charCount]
        text = decode_using_document_code_page(bytes)
    else:
        bytes = WordDocument[fc : fc + charCount*2]
        text = utf16le_decode(bytes)
```

对于压缩 piece，必须先从原始 `fc` 中分离压缩标志位，再对低 30 位偏移执行 `/2` 换算；不能直接对包含标志位的原始值除以 2。8 位字符的具体解码还应使用文档对应的代码页，不能仅凭语言环境猜测为 CP1252 或 GBK。

### 属性：CHPX / PAPX / STSH

- **CHPX**（字符属性）：`FKP` 页里，按 `fc` 二分查找，拿到 `grpprl`（一串属性操作码）；
- **PAPX**（段落属性）：同构，多一层 `istd`（样式索引）；
- **STSH**（样式表）：`std` 数组 + `lpstd`，`basedOn` 形成继承链（同 [4.3](part03-ooxml.html#ch-4-3)）。

这些属性以操作码序列表示，由 `sprm` 及其操作数构成，并非直接对应结构化字段。解析器需要依据操作码定义表解释各项属性。

### 实现难点与验证方法

| 陷阱 | 症状 | 验证 |
|---|---|---|
| 忘记 `fc & 0x3FFFFFFF` | 偏移巨大，读不到 | 掩码 |
| 8 位 piece 不除 2 | 文字成段跳错 | `fc/2` |
| `fCompressed` 当压缩 | 乱码但版式对 | [3.5](part02-foundation.html#ch-3-5) |
| 按顺序读 piece 而不按 CP | 文字顺序错乱 | 按 CP 升序 |

### 工程实现分析：样式继承链必须自带"访问集"

前文简要介绍了 `basedOn` 继承关系。实现中通过递归解析基准样式，并使用 `seen` 集合检测循环引用：

```go
func (ss *docStylesheet) resolvePara(stds []stdRec, istd int, seen map[int]bool) ParaProps {
    if istd < 0 || istd >= len(stds) || seen[istd] {
        return defaultParaProps()
    }
    seen[istd] = true
    pp := defaultParaProps()
    if stds[istd].istdBase != nilStyle && stds[istd].istdBase != istd {
        pp = ss.resolvePara(stds, stds[istd].istdBase, seen)
    }
    if len(stds[istd].papx) > 2 {
        prls := parseGrpprl(stds[istd].papx, 2)
        applyGrpprlPara(&pp, prls)
    }
    return pp
}
```

`resolveRun` 是同一个模子：同样的 `seen`，同样的 `istdBase != istd`。

该实现包含四项边界检查与处理措施，分别用于避免以下问题：

| 防护 | 不写会怎样 |
|---|---|
| `seen[istd]` 命中就返回默认值 | **样式 A → B → A** 自环 ⇒ 栈溢出（案例 9） |
| `istd < 0 \|\| istd >= len(stds)` | `istdBase` 指向不存在的样式 ⇒ panic |
| `istdBase != istd` | **自环**（自己的基准是自己）⇒ 一次递归就无限 |
| 先递归再应用自己的 `papx` | 子样式应**覆盖**父样式，顺序反了就是父覆盖子 |

第一项与第三项检查针对不同情况：`istdBase != istd` 只能识别直接自引用，无法识别 A→B→A 这样的多节点循环；`seen` 用于检测递归路径中的重复节点，因此必须在继续递归前完成标记。

对于由文件数据驱动的递归引用（例如 `basedOn`、父节点索引或后继偏移），实现应使用访问集合检测循环，并在递归入口处验证索引范围。此类循环引用可能由不完整的模板修改或文件生成过程引入，并不一定源于恶意输入。

此外，`resolvePara` 在提前结束解析时返回 `defaultParaProps()`，而不是结构体零值。对于段落属性而言，零值可能对应不符合预期的布局参数，例如零行距或未初始化的对齐状态。

> 这与 [案例 9 样式成环](postmortems.html#pm-9) 是同一个现场；
> docx 侧的 `basedOn`（[4.3 四张表](part03-ooxml.html#ch-4-3)）是同一个问题的另一份实现。

---

## 5.3 XLS 工作簿结构与 BIFF8 解析 {#ch-5-3}

> **前置**：[3.2 OLE2](part02-foundation.html#ch-3-2) · [4.6 xlsx 样式](part03-ooxml.html#ch-4-6)
> **相关**：[5.5 归一化](#ch-5-5) · [13.5 表格编辑与交互机制](part12-edit-product.html#ch-13-5)

### 技术问题

BIFF8 采用线性记录流组织数据，每条记录包含记录标识、长度和负载（`Record{id uint16, len uint16, payload}`）。解析工作簿时，需要先建立并解析若干供后续记录引用的索引结构：

### 三张表

| 结构 | 作用 | 陷阱 |
|---|---|---|
| **SST**（共享字符串表） | 所有字符串集中存，单元格用索引引用 | 有 `CONTINUE` 记录续写，跨记录的字符串**要拼接**，且续写处可能重新写字符宽度标志 |
| **XF**（扩展格式） | 单元格格式索引 | 索引 0–14 是内置样式，不能覆盖 |
| **XFExt** | XF 的补充（精确 RGB、渐变等） | 老版本没有，缺了就用调色板 |

### 颜色：调色板 + RGB

```
BIFF8 颜色 = 调色板索引（0–55）
  → 默认调色板（56 色）
  → 可被 PALETTE 记录覆盖
  → 精确色由 XFExt 里的 RGB 给出（若存在）
```

如果只解析调色板索引而忽略 XFExt 中的精确 RGB 信息，颜色还原结果可能出现偏差。
本仓库对这条有专门处理（`penpilot-xls-xfext-colors`）。

### 公式及缓存计算结果的保留

```go
type Formula struct {
    Text   string   // 从 rgce 反编译出的公式
    Cached Value    // 同记录里的 cached value
}
```

这一处理方式与 XLSX 中 `<f>`/`<v>` 的关系类似（[4.6](part03-ooxml.html#ch-4-6)）：在不执行公式计算时，应用程序通常依赖缓存值显示结果。若暂不支持公式反编译，应保留缓存值并避免破坏原始记录。

### 绘图：`msoDrawingGroup`

`.xls` 里的图片/形状走 `MS-ODRAW`（OfficeArt），
被拆成 `MSODRAWINGGROUP` + 若干 `MSODRAWING` 记录，
每个形状用 `cObj` 里的 `FSPA` 结构定位（单位是 1/65536 pt 之类）。

### 实现难点与验证方法

| 陷阱 | 症状 | 验证 |
|---|---|---|
| SST 的 `CONTINUE` 不拼接 | 长字符串截断 | `xls` 单测 |
| 只读调色板不读 XFExt | 颜色偏差 | `penpilot-xls-xfext-colors` |
| 覆盖内置 XF | 整表格式乱 | 索引 0–14 只读 |
| 公式只写文本不写缓存 | 打开显示 `#VALUE!` | 两者都写 |

---

## 5.4 PPT 文件结构与内容解析 {#ch-5-4}

> **前置**：[3.2 OLE2](part02-foundation.html#ch-3-2)
> **相关**：[4.8 pptx 继承链](part03-ooxml.html#ch-4-8) · [11.12 画布版式](part10-layout.html#ch-11-12)

### 技术问题

`.ppt` 的主要数据组织方式是持久对象之间的引用关系，而非简单的顺序记录流。持久对象通过流内偏移和实例标识等信息定位，因此解析具体对象前，需要先建立持久对象目录。

### 入口链

```
Current User 流
 ├─ UserEditAtom（最后编辑位置）
 │    → lastSlideID、docPersistIdRef …
 └─ 沿 offsetToPersistDirectory 找到 persist 目录
      → 每个对象的偏移
```

`PowerPoint Document` 流里就是这些对象：`Document` → `SlideListWithText` → `Slide` → `Shape`。

### 文本在 atom 里

幻灯片的文字存在 **TextAtom**（`TextCharsAtom` UTF-16 / `TextBytesAtom` 8 位），
每个文本块前后的 `StyleTextPropAtom` 给出字符/段落属性，按"一段文本 + 一串属性游程"配对。

文本与属性游程按照字符数对应。若文本长度发生变化而属性游程未同步调整，二者就会失去对应关系。因此，解析时应依据 run 长度切分文本，而不是以段落为单位进行切分。

### `.ppt` 原生写回功能的实现范围

- 对象图改写需要重算大量偏移与引用；
- `Current User` 链有三层，改一处要同步三处；
- 官方工具对这种文件也常常"另存为"而不是原地改。

本项目采用只读解析策略，并通过 `--cmd=export.pptx` 将内容另存为 PPTX；原始 PPT 文件保持不变。该方案明确限定了当前实现的编辑范围。

### 实现难点与验证方法

| 陷阱 | 症状 | 验证 |
|---|---|---|
| 直接顺序解析 | 对象引用全错 | 先建 persist 表 |
| 文本按段落切 | 样式错位到下一段 | 按 run 长度切 |
| `TextBytesAtom` 当 UTF-8 | 中文变乱码 | 该 atom 是 CP1252/本地码页 |
| 承诺"能保存 ppt" | 产物被 PowerPoint 判损坏 | 明确不支持 |

---

## 5.5 多格式文档模型的统一映射策略 {#ch-5-5}

> **前置**：[5.2](#ch-5-2) · [5.3](#ch-5-3) · [5.4](#ch-5-4) · [4.9 写回](part03-ooxml.html#ch-4-9)
> **相关**：[10.1 语义真源](part09-model.html#ch-10-1) · [1.3 统一抽象](part00-intro.html#ch-1-3)


![图 5-5](assets/fig-05-1-normalize.svg)

*图 5-5　三条二进制 Reader（`.doc` / `.xls` / `.ppt`）各自解析，最终汇入同一套语义模型，再交给渲染与导出*

### 技术问题

若分别为 DOC、XLS 和 PPT 实现独立的排版引擎，将产生重复实现与长期维护成本。参考实现采用格式归一化策略：分别解析旧格式，再映射到相应的 OOXML 内部模型，以复用后续处理流程。

### 三种格式归一化路径

| 输入 | 中间形态 | 出口 |
|---|---|---|
| `.doc` | docx AST（同 [4.2](part03-ooxml.html#ch-4-2) 的 `Paragraph`/`Run`） | 渲染 / 导出 PDF / 另存 docx |
| `.xls` | xlsx 模型（工作表 + 稀疏单元格 + 样式索引） | 渲染 / 导出 xlsx |
| `.ppt` | pptx 模型（slide + spTree + 五层继承） | 渲染 / 导出 pptx |

对应方法就是接口之外的 `ExportDocx` / `ExportXLSX` / `ExportPPTX`
（它们**故意不在** `document.Office` 上，见 [1.3](part00-intro.html#ch-1-3)）。

### 信息损失的记录与说明

格式归一化可能造成信息损失，相关限制应在转换结果中明确说明：

| 损失 | 例子 |
|---|---|
| 结构降级 | `.doc` 的复杂域 → docx 的静态文本 |
| 公式降级 | `.xls` 公式无法反编译 → 只保留缓存值 |
| 特性丢失 | `.ppt` 的动画/切换 → pptx 里不写 |

转换结果应明确列出未能保留的内容及其影响，避免在未提示的情况下丢弃信息。

### 实现难点与验证方法

| 陷阱 | 症状 | 验证 |
|---|---|---|
| 归化时顺手"优化" | 原格式的怪癖被抹平，回写对不上 | 保留原值 |
| 不报损 | 用户以为 100% 转换 | 输出损失清单 |
| 各格式重复实现后续处理逻辑 | 相同缺陷需要在多个路径分别修复 | 在语义可映射的范围内复用统一模型与后续处理流程 |

---

## 本章小结

1. `.doc`：先读 FIB（`nFib` + `fWhichTblStm`），再解 piece table（`fc & mask`、`fc/2`）。
2. `.xls`：SST（含 `CONTINUE`）、XF/XFExt（调色板 + 精确 RGB）、公式缓存值。
3. `.ppt`：先建 persist 对象表，文本在 atom 里按 run 切；**不做原地保存，只另存为**。
4. 对于需要支持多种输入与输出格式的系统，统一中间模型有助于减少两两转换路径并复用渲染与导出能力；是否采用该方案仍取决于格式间的语义差异和转换成本。转换过程中无法保留的信息应明确报告。

下一章将讨论 PDF 文件结构及其内容解析：[第六章](part05-pdf.html)。
