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

`.doc` 的入口只有一个 512 字节的 **FIB**（File Information Block），
但 FIB 有多个版本（Word 6/95/97/2000/2002/2003），字段位置随版本变化。
不先读 FIB 就动手，等于闭眼拆弹。

### 三条流

```
WordDocument   ← FIB 在开头；同时承载正文的"碎片池"
0Table / 1Table ← 二选一，由 FIB 的 fWhichTblStm 位决定（0 → 0Table，1 → 1Table）
Data           ← 可选
```

`fWhichTblStm` 是 FIB base 区的一个 bit。**读错这张表，后面全错**，
而且症状是"结构对、内容乱"——很容易误判成编码问题。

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
| 忘记 FIB 自身也在 `WordDocument` 里 | 正文偏移整体偏 512+ | 偏移是流内绝对偏移 |

---

## 5.2 DOC 正文结构与文本解析 {#ch-5-2}

> **前置**：[5.1](#ch-5-1) · [3.5 `fcCompressed`](part02-foundation.html#ch-3-5)
> **相关**：[4.2 docx 正文](part03-ooxml.html#ch-4-2) · [10.3 双向转换](part09-model.html#ch-10-3)

### 技术问题

`.doc` 的正文**不是连续存放的**。它被切成若干 piece，每片记录"在流里的位置 + 在逻辑文档中的位置"。
这套结构叫 **piece table**（物理名 `CLX` → `PlcPcd`）。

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

关键：**fc 的最低位是标志位**，真正的偏移要 `fc & 0x3FFFFFFF`；
`fCompressed` 为 1 时该 piece 是 8 位字符、且**字符数 = 字节数/2 里的字节数**（一字一字节），
为 0 时是 UTF-16LE（一字两字节）。

### 实现算法

```
for i in 0..n-1:
    cpStart, cpEnd = CPs[i], CPs[i+1]
    charCount = cpEnd - cpStart
    fc = Pcd[i].fc
    if fCompressed:
        bytes = WordDocument[fc/2 : fc/2 + charCount]   ← 注意要除以 2
        text = cp1252_or_gbk_decode(bytes)
    else:
        bytes = WordDocument[fc : fc + charCount*2]
        text = utf16le_decode(bytes)
```

`fc/2` 这一步是经典坑：因为 `fc` 以"半字节"为单位记录过偏移，
8 位 piece 的真实字节偏移是 `fc/2`。漏掉就会读到别处，症状是"每隔一段出现一段不相干的文字"。

### 属性：CHPX / PAPX / STSH

- **CHPX**（字符属性）：`FKP` 页里，按 `fc` 二分查找，拿到 `grpprl`（一串属性操作码）；
- **PAPX**（段落属性）：同构，多一层 `istd`（样式索引）；
- **STSH**（样式表）：`std` 数组 + `lpstd`，`basedOn` 形成继承链（同 [4.3](part03-ooxml.html#ch-4-3)）。

属性是**操作码流**（`sprm` + 操作数），不是结构化字段。必须有张操作码表才能解。

### 实现难点与验证方法

| 陷阱 | 症状 | 验证 |
|---|---|---|
| 忘记 `fc & 0x3FFFFFFF` | 偏移巨大，读不到 | 掩码 |
| 8 位 piece 不除 2 | 文字成段跳错 | `fc/2` |
| `fCompressed` 当压缩 | 乱码但版式对 | [3.5](part02-foundation.html#ch-3-5) |
| 按顺序读 piece 而不按 CP | 文字顺序错乱 | 按 CP 升序 |

### 工程实现分析：样式继承链必须自带"访问集"

上面一句话带过了 `basedOn` 继承链。真实实现里，这条链是**递归**的，
而递归的入口第一件事就是查 `seen`：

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

这段代码里有**四层防护**，每一层都能单独触发真实故障：

| 防护 | 不写会怎样 |
|---|---|
| `seen[istd]` 命中就返回默认值 | **样式 A → B → A** 自环 ⇒ 栈溢出（案例 9） |
| `istd < 0 \|\| istd >= len(stds)` | `istdBase` 指向不存在的样式 ⇒ panic |
| `istdBase != istd` | **自环**（自己的基准是自己）⇒ 一次递归就无限 |
| 先递归再应用自己的 `papx` | 子样式应**覆盖**父样式，顺序反了就是父覆盖子 |

其中第一、三条是**两回事**，必须都写：`istdBase != istd` 只能挡长度为一的自环，
挡不住 A→B→A；`seen` 只能挡重复，但如果**先递归后标记**，A→B→A 依然无限。

⇒ 可推广的判据：**凡是从文件里读出的“指向自己的索引”（`basedOn`、
父节点下标、下一段偏移），递归函数必须带一个访问集，并在入口处检查。**
这不是防御性编程，因为文件**真的会**这么写——不一定是恶意，
“从别的模板拷样式时改了一半”就能造出环。

同样值得记住的是末尾的**默认值兜底**：`resolvePara` 无论从哪里提前返回，
返回的都是 `defaultParaProps()` 而不是零值。因为“段落属性”的零值不是“没属性”，
而是“行距 0、缩进 0、对齐未设”这种**非法状态**。

> 这与 [案例 9 样式成环](postmortems.html#pm-9) 是同一个现场；
> docx 侧的 `basedOn`（[4.3 四张表](part03-ooxml.html#ch-4-3)）是同一个问题的另一份实现。

---

## 5.3 XLS 工作簿结构与 BIFF8 解析 {#ch-5-3}

> **前置**：[3.2 OLE2](part02-foundation.html#ch-3-2) · [4.6 xlsx 样式](part03-ooxml.html#ch-4-6)
> **相关**：[5.5 归一化](#ch-5-5) · [13.5 表格编辑与交互机制](part12-edit-product.html#ch-13-5)

### 技术问题

BIFF8 是**线性记录流**：`Record{id uint16, len uint16, payload}`。
看起来最简单，实际上有三个"必须先建表再用"的结构。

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

**只读索引不读 XFExt，颜色就会"接近但不一致"** —— 用户会说"你导出的红色浅了一点"。
本仓库对这条有专门处理（`penpilot-xls-xfext-colors`）。

### 公式：缓存值必须留

```go
type Formula struct {
    Text   string   // 从 rgce 反编译出的公式
    Cached Value    // 同记录里的 cached value
}
```

和 xlsx 的 `<f>`/`<v>` 同一个道理（[4.6](part03-ooxml.html#ch-4-6)）：
**不重算时显示缓存值**。反编译公式文本很难，但"保留缓存值 + 原样写回"能保证不破坏文件。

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

`.ppt` 是**对象图**，不是记录流：持久对象（persist object）之间靠
`(流内偏移, 实例号)` 互相引用。所以必须先把整个对象表建出来，才能解析任何一个对象。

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

**配对规则是按字符数累加的**：文本变了但属性游程没变，就会错位。
所以读的时候要严格按 run 长度切片，不要按段落切。

### 为什么 `.ppt` 的"保存"不实现

- 对象图改写需要重算大量偏移与引用；
- `Current User` 链有三层，改一处要同步三处；
- 官方工具对这种文件也常常"另存为"而不是原地改。

本仓库的选择：**只读，另存为 pptx**（`--cmd=export.pptx`），并在文档里说明
"原文件不会被修改"。这是诚实的工程取舍，不是缺陷。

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

如果为 doc/xls/ppt 各做一套排版引擎，工作量是 3 倍，而且三套引擎会逐渐分叉。
所以必须**归化**：把旧格式读成 OOXML 模型，然后走同一条路。

### 三条归化路线

| 输入 | 中间形态 | 出口 |
|---|---|---|
| `.doc` | docx AST（同 [4.2](part03-ooxml.html#ch-4-2) 的 `Paragraph`/`Run`） | 渲染 / 导出 PDF / 另存 docx |
| `.xls` | xlsx 模型（工作表 + 稀疏单元格 + 样式索引） | 渲染 / 导出 xlsx |
| `.ppt` | pptx 模型（slide + spTree + 五层继承） | 渲染 / 导出 pptx |

对应方法就是接口之外的 `ExportDocx` / `ExportXLSX` / `ExportPPTX`
（它们**故意不在** `document.Office` 上，见 [1.3](part00-intro.html#ch-1-3)）。

### 报损：必须如实

归化一定有损。三条必须**明确告诉用户**：

| 损失 | 例子 |
|---|---|
| 结构降级 | `.doc` 的复杂域 → docx 的静态文本 |
| 公式降级 | `.xls` 公式无法反编译 → 只保留缓存值 |
| 特性丢失 | `.ppt` 的动画/切换 → pptx 里不写 |

原则：**"我改了 A，但 B 没带过去" 必须写在结果里**，
而不是静默丢失让用户下次发现。

### 实现难点与验证方法

| 陷阱 | 症状 | 验证 |
|---|---|---|
| 归化时顺手"优化" | 原格式的怪癖被抹平，回写对不上 | 保留原值 |
| 不报损 | 用户以为 100% 转换 | 输出损失清单 |
| 三套引擎并行维护 | 修一个 bug 改三处 | 只留一条 |

---

## 本章小结

1. `.doc`：先读 FIB（`nFib` + `fWhichTblStm`），再解 piece table（`fc & mask`、`fc/2`）。
2. `.xls`：SST（含 `CONTINUE`）、XF/XFExt（调色板 + 精确 RGB）、公式缓存值。
3. `.ppt`：先建 persist 对象表，文本在 atom 里按 run 切；**不做原地保存，只另存为**。
4. 归一化是唯一的规模化路径：3 个 Reader → 1 套语义 → N 个出口；损失必须如实报告。

下一章面对最难的单一格式：[第六章 PDF](part05-pdf.html)。
