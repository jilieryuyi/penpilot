---
title: "第六章 PDF 文件结构与内容解析"
sub: "6"
vol: "第二卷 · 文档格式解析"
vol_short: "第二卷 · 格式解析"
order: 5
book: true
date: "2026-11-27"
desc: "介绍 PDF 对象结构、交叉引用表、对象流、内容流、字体编码及增量更新机制。"
tags: ["Office", "文档引擎"]
nav_prev: "/office-kernel/part04-binary-office.html"
nav_prev_title: "第五章 Office 二进制文件格式解析"
nav_next: "/office-kernel/part06-ebook.html"
nav_next_title: "第七章 电子书与帮助文档格式解析"
level: "深入"
prereq: "第三章；了解 PostScript 基本概念会有帮助"
goals:
  - "理解 PDF 对象模型，以及交叉引用表、对象流与增量更新之间的关系"
  - "解析页面内容流、字体编码和 ToUnicode 映射，分析文本提取异常的原因"
  - "掌握滤镜与图像数据的处理方法，并了解异常文件的恢复策略"
---

<div class="qr-float">{% include qr.html %}</div>

# 第六章 PDF 文件结构与内容解析

> **导航**：[总目录]({{ '/catalog.html' | relative_url }})
> **上一章**：[第五章 Office 二进制文件格式解析](part04-binary-office.html) | **下一章**：[第七章 电子书](part06-ebook.html)

PDF 的基本语法由有限种对象类型构成，但完整解析还涉及对象定位、字体与字符映射、内容流解释、滤镜解码、可选内容、增量更新及线性化等机制。实际文件还可能包含错误的交叉引用偏移、缺失对象或截断的内容流。因此，解析器既要实现规范定义的处理流程，也要对可检测的结构异常提供受控的恢复机制（error recovery），并明确恢复操作的适用范围。

---

## 6.1 PDF 对象模型与交叉引用结构 {#ch-6-1}

> **前置**：[2.1 形态叠加](ch01-format-map.html#ch-2-1) · [3.5 滤镜](part02-foundation.html#ch-3-5)
> **相关**：[6.2 内容流](#ch-6-2) · [12.6 PDF 文件生成与对象写出](part11-render.html#ch-12-6)

### 技术问题

PDF 的基本对象类型有限，但对象定位涉及多种机制。不同版本和生成工具产生的文件可能采用不同结构，相关索引信息也可能存在异常。

### 基本对象类型

```
boolean   true / false
numeric   整数或实数
string    (字面量，带转义 \n \ddd) 或 <hex>
name      /Name（#XX 转义）
array     [ ... ]
dictionary << /Key value ... >>
stream    dictionary + "stream" + 字节 + "endstream"
null      null
```

间接对象以 `n g obj … endobj` 表示，间接引用以 `n g R` 表示，其中 `n` 为对象号，`g` 为代数。

### 对象定位与文件索引结构

| 途径 | 结构 | 可靠性 |
|---|---|---|
| 经典 xref 表 | `xref`、子节条目及 `trailer` | 传统 PDF 常见，条目记录对象偏移或空闲状态 |
| xref 流 | `/Type /XRef` 的流对象，使用 `/W` 指定字段宽度 | PDF 1.5 起支持，读取条目前需按其滤镜解码 |
| 对象流（ObjStm） | 在一个流中封装多个间接对象 | 对象索引通常由 xref 表或 xref 流提供 |
| **线性化** | 文件前部包含线性化参数字典及相应提示信息 | 配合线性化提示表，可支持按需获取页面所需数据 |

### 交叉引用异常的检测与恢复

```
① 尝试按 trailer 的 /startxref 读 xref
② 校验每个偏移：该位置是否真的是 "n g obj"
③ 失败 → 从文件尾向前扫描所有 "obj"，重建 xref（rebuild）
④ 仍然不完整 → 沿页面树 /Pages 走，边走边补
⑤ 页面树存在循环引用 → 使用 `visited` 集合检测并避免重复遍历
```

第 ③ 步用于处理交叉引用信息缺失或损坏、但部分间接对象仍可识别的文件。恢复时应记录重建结果及无法确认的对象，避免将不完整的索引误认为完整恢复。

### 实现难点与验证方法

| 陷阱 | 症状 | 验证 |
|---|---|---|
| 只信 xref 表 | 部分 PDF 整页空白 | 重建扫描（`linearize_read.go` / 退化 xref 修复） |
| 页面树不防环 | 打开卡死/OOM | `page_tree_cycle_test.go` |
| 对象流没解 | 字体/页面找不到 | 先解 `/ObjStm` |
| `stream` 长度不信 `/Length` | 少读或越界 | 兼容"扫到 `endstream`" |
| 忽略增量更新 | 只显示第一次保存的内容 | 后出现的同名对象覆盖前者 |

### 工程实现分析：自愈机制的真实写法

前述第 ② 步要求验证交叉引用条目所指位置是否与对象标识相符。下面的代码展示了实现中的一项检查：

```go
// 容错
// 见测试样例 "D:/ooxml-test-files/pdf/resource/PDF_A-1a/564/resulticbe852e3-....pdf"
sObjectId := strconv.FormatInt(ref.ObjectId, 10)
if len(pos.Content) < len(sObjectId) || Bytes2Str(pos.Content[:len(sObjectId)]) != sObjectId {
    pdf.tryFixRefPosition(ref)
    return pdf._readObject(ref)
}
```

这段实现有三点需要说明：

1. **校验内容与对象号是否匹配，而不只是检查偏移是否位于文件范围内。** 偏移即使处于有效范围，也可能指向其他对象或普通数据，因此还需要验证对象标识。
2. **需要先检查可读取内容的长度。** 若 `pos.Content` 短于对象号字符串，直接执行切片操作会触发越界异常。错误恢复路径本身也必须满足边界安全要求。
3. **保留可复现的测试样本。** 对应样本路径应纳入测试数据管理，并在修改索引恢复逻辑后执行回归测试，以便及时发现行为变化。

下面的代码展示了 xref 重建入口及其执行限制：

```go
var findAllObjIndex, err = regexp.Compile(`[\d]{1,}[\s]{1,}[\d]{1,}[\s]{1,}obj`)

// 此函数使用正则表达式修复 position
// 如果文件比较大，会很慢
func (pdf *Pdf) rebuildXref() {
    if pdf.rebuildRef {
        return
    }
    // 只需要修复一次即可
    pdf.rebuildRef = true
    ...
}
```

该实现通过正则表达式扫描文件内容以定位间接对象，时间开销会随文件规模增长。对于数百 MB 的文件，全文扫描可能产生明显延迟。因此，这一方法适合作为索引损坏时的恢复路径，不宜替代正常的 xref 读取流程。是否启用以及如何限制扫描范围，还应结合文件大小和资源预算确定。

`pdf.rebuildRef` 用于记录是否已经执行过重建，避免后续每次对象定位失败时重复扫描整个文件。对于异常文件，重复执行全文扫描会显著放大解析成本。

由此可以归纳出两项实现要求：

- 对成本较高的恢复操作，应设置明确的执行条件和次数限制，避免异常路径反复触发。
- 应在代码注释和技术文档中说明恢复策略的成本与适用条件，避免将其误用为常规解析路径。

---

## 6.2 PDF 内容流解析与指令解释 {#ch-6-2}

> **前置**：[6.1](#ch-6-1) · [12.1 显示列表及其指令模型](part11-render.html#ch-12-1)
> **相关**：[12.3 图形光栅化算法](part11-render.html#ch-12-3) · [6.3 字体](#ch-6-3)

### 技术问题

PDF 页面内容流由操作数和算子组成，采用后缀形式表达操作。解释器需要根据算子更新图形状态、文本状态及当前变换矩阵（CTM），这些状态共同决定页面元素的绘制结果。

### 必须实现的状态

```go
type GState struct {
    CTM        Matrix      // 当前变换
    FillColor  Color       // 填色（含图案/渐变）
    StrokeColor Color
    LineWidth  float64
    LineCap, LineJoin, MiterLimit
    Dash       []float64
    ClipPath   *Path       // 裁剪区（与 CTM 绑定时就固定了）
    Font       *Font
    FontSize   float64
    TextMatrix Matrix      // Tm
    TextLeading float64    // TL
    CharSpace, WordSpace   // Tc / Tw
    HScale     float64     // Tz
    Rise       float64     // Ts
    RenderMode int         // Tr：填充/描边/裁剪文本
}
```

`q` 用于保存当前图形状态，`Q` 用于恢复此前保存的状态。裁剪区域属于图形状态的一部分，状态恢复时也必须一并恢复；若只保存裁剪路径而未纳入状态栈管理，裁剪范围可能错误地影响后续绘制操作。

### 文本定位的两个矩阵

```
字形的页面位置由文本空间变换与当前变换共同决定。文本显示操作还会根据字宽、字体大小、水平缩放、字符间距及词间距更新文本矩阵。
```

`Td` 按给定偏移更新文本行矩阵；`TD` 除执行相应的移动外，还会设置文本行间距 `TL`；`T*` 则按当前 `TL` 移至下一文本行。实现时应分别处理三者对文本矩阵和行间距状态的影响。

### 异常输入处理

| 畸形 | 处理 |
|---|---|
| 未知算子 | 丢弃当前算子前已收集的操作数，并记录未知算子；不得把这些操作数遗留给后续算子 |
| 栈下溢（`Q` 多于 `q`） | 容错策略：记录结构异常并忽略多余的 `Q`；该行为不是对有效内容流的规范解释 |
| `BT` 未配 `ET` | 容错策略：到流末结束未闭合的文本对象，并记录异常 |
| 内联图像 `BI…ID…EI` | 单独扫描 `EI`，因为二进制里也可能出现 `EI` 三字节 |
| 除零（`Tz` 为 0） | 按 0 处理，不 panic |

上述异常处理属于解析器的恢复策略，不应与有效 PDF 内容流的规范语义混为一谈。对于未知算子，必须消费并清除该算子之前累积的操作数，避免操作数栈污染后续指令。内联图像使用 `BI`、`ID` 和 `EI` 标记数据区域，但图像数据中也可能出现与 `EI` 相同的字节序列。因此，解析器不能仅通过首次匹配 `EI` 确定数据结束位置。应优先根据宽度、高度、位深、色彩空间及滤镜等参数计算数据范围；无法可靠计算时，再采用带边界条件的扫描策略，并对结果进行验证。

### 实现难点与验证方法

| 陷阱 | 症状 | 验证 |
|---|---|---|
| clip 不进栈 | 剪裁泄漏到后续页面 | `clip_test.go`（display 层） |
| `Tm` 与 `CTM` 搞混 | 文字旋转/缩放错 | `display_xform_test.go` |
| 未知算子不清理操作数 | 后续指令错位 | `content_unknown_ops.go` |
| 未知算子不跳过 | 后续全部错位 | `content_unknown_ops.go` |

---

## 6.3 PDF 字体结构与字符映射 {#ch-6-3}

> **前置**：[6.2](#ch-6-2) · [3.6 字体容器](part02-foundation.html#ch-3-6)
> **相关**：[3.5 编码](part02-foundation.html#ch-3-5) · [12.2 字形](part11-render.html#ch-12-2)


![图 6-3](assets/fig-06-1-font-cid.svg)

*图 6-3　PDF 文字的取字链：字节 → CMap 映射为 CID → CIDToGIDMap 映射为 GID → 字形；`ToUnicode` 是另一条通往「能复制」的支路*

### 技术问题

PDF 中文文本提取异常与页面显示异常属于不同问题，需要分别检查字符映射和字形绘制所依赖的资源：

| 症状 | 缺什么 |
|---|---|
| 页面显示正常但复制或提取乱码 | 缺少或错误的 `ToUnicode` 映射，或字符编码解释不正确 |
| 文本提取正常但页面显示为方框 | 字体未嵌入，且阅读环境缺少可用替代字体，或字形映射异常 |
| 显示与提取均异常 | 可能同时存在字体资源、编码映射或 Type3 字形处理问题，需结合文件结构判断 |

### 字体类型

| 类型 | 说明 | 关键点 |
|---|---|---|
| Type1 | PostScript 字体 | 可能带 `/Encoding` 差异数组；内置 14 标准字体可不嵌入 |
| TrueType | sfnt 子集 | `/Widths` 与 `/FontDescriptor /MissingWidth` |
| Type3 | 字形是内容流 | 没有字形轮廓，只能"画"；提取文本极难 |
| Type0 / CID | 复合字体，中文日文都用它 | 两级映射：字符码 → CID → GID |
| MMType1 / CFF | 变体与紧凑格式 | CFF 字形是 charstring |

### Type 0 字体的字符与字形映射

```
字节 → (CMap: code → CID) → (CIDToGIDMap 或 内嵌 CIDFont 的 cmap) → 字形索引
                                                              ↘
                                                     ToUnicode: code → Unicode
```

- **Identity-H**：采用水平书写的恒等映射；具体字符码长度和解释方式应按所引用的 CMap 定义处理。
- **预定义 CMap**（如 `UniGB-UCS2-H`）：用于将字符码映射到 CID，解析器需要支持相应映射资源。
- **`ToUnicode`**：通过 CMap 将字符码映射到 Unicode，是文本复制与提取的重要依据；其缺失并不意味着所有文本都必然无法提取，仍需结合字体编码及其他映射信息判断。

### 字体替换

当 PDF 未嵌入所需字体时，渲染器通常需要依据字体名称、字体类别、字符覆盖范围及字形度量选择替代字体。`FontDescriptor` 中的 `Ascent`、`Descent` 和 `MissingWidth` 可作为参考信息；与候选字体比较时，还应考虑字宽及字体单位换算。替代字体的字形度量差异可能导致文本位置、换行和页面布局发生变化。

### 实现难点与验证方法

| 陷阱 | 症状 | 验证 |
|---|---|---|
| 只做 code→Glyph，不做 ToUnicode | 复制乱码 | `cid_to_unicode.go` + CMap 表 |
| Type3 当普通字体 | 文字位置全错 | 按 Type3 的 `FontMatrix` 变换 |
| 字体替换只看名字 | 位置偏移 | 度量匹配 |
| 忽略 `FontMatrix` 非 0.001 | 字形巨大或极小 | 应用矩阵 |

---

## 6.4 PDF 图像对象与滤镜解码 {#ch-6-4}

> **前置**：[3.5 压缩算法](part02-foundation.html#ch-3-5)
> **相关**：[12.3 图形光栅化算法](part11-render.html#ch-12-3) · [8.3 DjVu 页面结构与图像编码](part07-comic-metafile.html#ch-8-3)

### 技术问题

PDF 图像通常通过图像 XObject 表示，其数据可经过一个或多个滤镜编码。读取时应按照 `/Filter` 数组中声明的顺序依次解码；编码过程则按相反顺序应用相应滤镜。

```
/Filter [/ASCII85Decode /FlateDecode]   → 先 ASCII85，再 Flate
```

### 滤镜清单

| 类别 | 滤镜 |
|---|---|
| 无损通用 | `FlateDecode`、`LZWDecode`、`RunLengthDecode` |
| 文本编码 | `ASCII85Decode`、`ASCIIHexDecode` |
| JPEG 系 | `DCTDecode`、`JPXDecode` |
| 二值图像 | `CCITTFaxDecode`、`JBIG2Decode` |
| 加密 | `Crypt` |

### 图像参数

```go
type Image struct {
    Width, Height int
    BPC           int          // 每分量位数（1/2/4/8/16）
    ColorSpace    ColorSpace   // DeviceGray/RGB/CMYK/Indexed/ICCBased/Pattern
    Decode        []float64    // 反相/映射，默认 0..1
    Mask          *Image       // /Mask（位图掩码）或 /SMask（软掩码）
    Interpolate   bool
}
```

`/Decode` 数组定义样本值到目标分量范围的映射。例如，灰度图使用 `/Decode [1 0]` 时会产生反向映射效果。处理 `/SMask` 时，还需要依据 PDF 的透明度与色彩空间规则，将软掩码应用于对应图像；不能简单地将 alpha 通道与任意色彩空间的数据直接拼接。

### 预测器（Predictor）

对于采用预测器编码的 Flate 或 LZW 数据，完成滤镜解码后还需执行预测器还原。常见方式包括 TIFF Predictor 2 和 PNG Predictor 10 至 15。若遗漏该步骤，图像数据可能出现行错位、条纹或颜色异常。

### 实现难点与验证方法

| 陷阱 | 症状 | 验证 |
|---|---|---|
| 滤镜顺序搞反 | 全黑或花屏 | 按声明顺序解 |
| 忘 `/Decode` | 负片效果 | 应用映射 |
| 忘预测器 | 条纹 | `predictor.go` |
| JBIG2 当单页 | 多页图像只出第一页 | `filter_JBIG2Decoder.go` 的分段处理 |
| CMYK 未转 RGB | 颜色发暗/反色 | `icc.go` / `cie_colors.go` |

---

## 6.5 PDF 文档结构、批注与可访问性 {#ch-6-5}

> **前置**：[6.1](#ch-6-1)
> **相关**：[13.1 结构化编辑模型](part12-edit-product.html#ch-13-1) · [6.6 表单](#ch-6-6)

### 技术问题

PDF 通常采用固定版式，内容流主要描述页面元素的绘制操作，并不必然包含标题、段落或表格等语义信息。对于带标签的 PDF，相关语义结构可通过结构树及标记内容关联起来；未标记的 PDF 则未必具备完整的语义结构。

### 四个可选层

| 层 | 键 | 作用 |
|---|---|---|
| 标签树 | `/StructTreeRoot` + `/ParentTree` | 语义结构（H1/P/Table…），PDF/UA 的基础 |
| 标记内容 | `/BMC` `/BDC` `/EMC` + `/ActualText` | 把内容流片段挂到结构元素上 |
| 可选内容 | `/OCProperties` + `/OC` | 图层开关（CAD 图常见） |
| 输出意图 | `/OutputIntent` | 目标色彩空间（印刷前检查） |

`/ActualText` 可为标记内容提供替代文本，帮助文本提取器处理连字、特殊字形或被拆分的文本片段。其存在与否取决于文档生成方式，不能假定所有 PDF 均提供该信息。

### 批注

```
/Annots [ 12 0 R 13 0 R ]
  /Subtype /Highlight /Text /Square /FreeText /Widget /Link …
  /Rect [x0 y0 x1 y1]
  /AP << /N 14 0 R >>     ← 外观流（没有就得自己画）
```

批注若未提供外观流 `/AP`，阅读器可能需要根据批注类型及其属性生成显示效果；具体行为取决于阅读器实现。对于文本高亮批注，应依据 `/QuadPoints` 描述的四边形区域绘制高亮，单独使用 `/Rect` 只能提供外接矩形，无法准确表达文本行区域。

### 实现难点与验证方法

| 陷阱 | 症状 | 验证 |
|---|---|---|
| 批注只看 `/Rect` | 高亮是一个大框 | 用 `/QuadPoints` |
| 没有 `/AP` 就不画 | 批注消失 | 自己构造外观 |
| 忽略 `/ActualText` | 提取文字是碎片 | 优先取 `/ActualText` |
| `/OC` 全当真 | 隐藏图层被画出来 | 读 `/OCProperties` 的默认配置 |

---

## 6.6 PDF 表单域与数字签名 {#ch-6-6}

> **前置**：[6.5](#ch-6-5) · [3.3 加密](part02-foundation.html#ch-3-3)
> **相关**：[13.2 回写](part12-edit-product.html#ch-13-2)

### 技术问题

AcroForm 为 PDF 提供了结构化的交互表单模型。字段通常组织为树形层次，部分属性可由父字段继承。数字签名的有效性则取决于签名覆盖的字节范围、后续修订内容及文档修改权限；并非所有增量修改都会使签名立即失效，是否仍然有效需要依据签名验证结果和权限策略判断。

### 字段继承

```
/Fields [
  << /T (person) /Kids [ << /T (name) /V (张三) /FT /Tx >> ] >>
]
```

- `/FT` `(/Tx /Btn /Ch /Sig)`、`/Ff`（标志位）、`/DA`（默认外观）、`/V`（值）
  **都可以在父节点上**，子节点继承；
- `/T` 是**部分名**，完整名是路径用 `.` 连接（`person.name`）；
- 同名复选框用"同一 `/T` + 不同 `/AP` 状态"实现分组。

### 外观流

更新表单字段值后，应检查对应外观流 `/AP` 是否与新值一致。若外观流未同步更新，部分阅读器可能仍显示旧内容或空白。`/NeedAppearances` 可提示阅读器生成外观，但不同阅读器对该标志的处理并不完全一致。因此，生成文件时主动更新 `/AP`，并保留适用的默认外观信息 `/DA`，通常更有利于保持显示一致性。

### 签名

| 概念 | 说明 |
|---|---|
| `/ByteRange` | 签名覆盖的字节范围（有**两段**，中间挖掉 `/Contents`） |
| `/Contents` | PKCS#7 签名值（十六进制串） |
| `/SubFilter` | `adbe.pkcs7.detached` / `ETSI.CAdES.detached` |
| **增量更新** | 在保留原有文件内容的基础上追加新对象及交叉引用信息；已签名内容的修改还受签名覆盖范围约束 |
| **MDP** | 文档修改权限（`/DocMDP`），禁止后续修改 |
| **LTV** | 长期验证：把证书链与 CRL/OCSP 一起存进 `/DSS` |

数字签名验证需要按照 `/ByteRange` 指定的范围提取被签名字节，并使用 `/Contents` 中的签名值及相应证书链执行密码学验证。签名验证与文件解密属于不同处理流程；验证结果还应结合证书有效性、撤销状态及签名时间等信息判断。

### PDF 增量更新机制及其修改限制

PDF 支持通过增量更新追加新的对象、交叉引用信息和 trailer，从而形成新的修订版本，而不必重写此前的全部字节。对于已签名文件，后续修改是否影响签名有效性，取决于签名覆盖范围及 DocMDP 等权限约束。若对原文件进行整体重写，通常会改变签名所覆盖的字节，因而可能使原签名无法通过验证。增量更新机制本身并不意味着 PDF 只能进行只读或批注操作。

### 实现难点与验证方法

| 陷阱 | 症状 | 验证 |
|---|---|---|
| 字段名只取 `/T` 不看路径 | 重名字段互相覆盖 | 完整名拼接 |
| 填值不重建 `/AP` | 屏幕上仍空白 | 主动生成 |
| 签名后重写文件 | 签名全部失效 | 只追加 |
| `/ByteRange` 算错 | 校验永远失败 | 排除 `/Contents` 的字节区间 |

---

## 本章小结

1. 解析器应验证 xref 条目指向的对象位置，并在必要时提供受控的索引恢复机制；遍历页面树时应检测循环引用。
2. 内容流解释依赖图形状态、文本状态及变换矩阵；裁剪区域应纳入图形状态保存与恢复机制。
3. `ToUnicode` 是文本提取的重要映射依据；字体替换应综合考虑字符覆盖范围与字形度量。
4. 滤镜应按声明顺序解码，并根据参数执行预测器还原及样本值映射。
5. 结构树、`/ActualText`、`/QuadPoints` 与可选内容配置分别承担语义关联、替代文本、批注区域描述和图层控制等职责。
6. 增量更新可在保留既有修订字节的基础上追加新版本；签名有效性需结合 `/ByteRange` 与文档修改权限进行判断。

下一章进入电子书：[第七章](part06-ebook.html)。
