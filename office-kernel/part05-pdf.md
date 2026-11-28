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

在本书涉及的文件格式中，PDF 解析具有较高的实现复杂度。其基本语法由若干对象类型构成，但完整解析还需处理字体、滤镜、可选内容、增量更新和线性化等机制。实际文件中也可能存在交叉引用偏移错误、对象缺失或内容流截断等问题。
因此，PDF 解析器除实现规范定义的正常处理流程外，还需要设计异常检测与恢复机制（error recovery），以提高对非规范文件的兼容能力。

---

## 6.1 PDF 对象模型与交叉引用结构 {#ch-6-1}

> **前置**：[2.1 形态叠加](ch01-format-map.html#ch-2-1) · [3.5 滤镜](part02-foundation.html#ch-3-5)
> **相关**：[6.2 内容流](#ch-6-2) · [12.6 PDF 文件生成与对象写出](part11-render.html#ch-12-6)

### 技术问题

PDF 的基本对象类型有限，但对象定位涉及多种机制。不同版本和生成工具产生的文件可能采用不同结构，相关索引信息也可能存在异常。

### 八种对象

```
boolean   true / false
numeric   整数或小数（还有 1.5e3 这种）
string    (字面量，带转义 \n \ddd) 或 <hex>
name      /Name（#XX 转义）
array     [ ... ]
dictionary << /Key value ... >>
stream    dictionary + "stream" + 字节 + "endstream"
null      null
```

间接对象是 `n g obj … endobj`，引用是 `n g R`。

### 找对象的四条路

| 途径 | 结构 | 可靠性 |
|---|---|---|
| 经典 xref 表 | `xref` + 若干 `n 20` 行 + `trailer` | 常见但偏移常错 |
| xref 流 | `/Type /XRef` 的 stream，含 `/W` 宽表 | 1.5+ 常用，需先解码 |
| 对象流（ObjStm） | 多个对象压进一个流 | 必须与 xref 配合 |
| **线性化** | 文件头有 `/Linearized` | 首段含第一页全部对象，可快速首屏 |

### 必须有的一套自愈机制

```
① 尝试按 trailer 的 /startxref 读 xref
② 校验每个偏移：该位置是否真的是 "n g obj"
③ 失败 → 从文件尾向前扫描所有 "obj"，重建 xref（rebuild）
④ 仍然不完整 → 沿页面树 /Pages 走，边走边补
⑤ 页面树有环 → visited 集合，防死循环
```

**第 ③ 步是必需品不是优化项**。实际环境中"下载中断后拼接"的 PDF 极多，
它们的 xref 表全错，但对象体几乎完好。

### 实现难点与验证方法

| 陷阱 | 症状 | 验证 |
|---|---|---|
| 只信 xref 表 | 部分 PDF 整页空白 | 重建扫描（`linearize_read.go` / 退化 xref 修复） |
| 页面树不防环 | 打开卡死/OOM | `page_tree_cycle_test.go` |
| 对象流没解 | 字体/页面找不到 | 先解 `/ObjStm` |
| `stream` 长度不信 `/Length` | 少读或越界 | 兼容"扫到 `endstream`" |
| 忽略增量更新 | 只显示第一次保存的内容 | 后出现的同名对象覆盖前者 |

### 工程实现分析：自愈机制的真实写法

上面第 ② 步"校验每个偏移：该位置是否真的是 `n g obj`"，代码里就三行：

```go
// 容错
// 见测试样例 "D:/ooxml-test-files/pdf/resource/PDF_A-1a/564/resulticbe852e3-....pdf"
sObjectId := strconv.FormatInt(ref.ObjectId, 10)
if len(pos.Content) < len(sObjectId) || Bytes2Str(pos.Content[:len(sObjectId)]) != sObjectId {
    pdf.tryFixRefPosition(ref)
    return pdf._readObject(ref)
}
```

三个细节值得注意：

1. **校验方式是"读出来的内容是不是以对象号开头"**，而不是"偏移在文件范围内"。
   后者挡不住"偏移错了但仍在范围内"——而错位偏移**绝大多数**都还在范围内，
   这才是真正的故障形态。
2. **`len(pos.Content) < len(sObjectId)` 必须单独判**，否则 `[:len]` 会越界 panic。
   在自愈路径上 panic，等于"本来只是想修一下，结果整个程序崩了"。
3. **注释里挂了一条真实测试文件路径**。这条路径比任何描述都有用：
   下次改这段代码，直接拿这份文件跑一遍就知道有没有回退。

而重建 xref 的实现写得很坦白：

```go
var findAllObjIndex, err = regexp.Compile(`[\d]{1,}[\s]{1,}[\d]{1,}[\s]{1,}obj`)

// 注意这个函数使用正则修复position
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

**"如果文件比较大，会很慢"**——作者没有假装这是个优雅的方案。
这是一个明确标注了代价的兜底：正则扫全文，几百 MB 的 PDF 会明显卡。
但它仍然必须有，理由书上文已经说了：实际环境中 xref 全错而对象体完好的文件极多。

而 `pdf.rebuildRef` 这个布尔位回答了一个容易被忽略的问题：**重建只做一次**。
不做这个标记，每一次"对象找不到"都会触发一次全文正则扫描，
一份坏文件会从"打开慢"恶化成"永远打不开"。

⇒ 两条可推广的结论：

- **兜底路径必须有"只做一次"的闸**，否则兜底会变成性能黑洞；
- **兜底的代价要写在注释里**，不能只在心里知道。写清楚了，后来人才不会
  误以为可以拿它当常规路径用。

---

## 6.2 PDF 内容流解析与指令解释 {#ch-6-2}

> **前置**：[6.1](#ch-6-1) · [12.1 显示列表及其指令模型](part11-render.html#ch-12-1)
> **相关**：[12.3 图形光栅化算法](part11-render.html#ch-12-3) · [6.3 字体](#ch-6-3)

### 技术问题

内容流是一串"操作数 + 算子"的逆波兰序列，算子有两百多个。
但真正决定画面的是**图形状态栈**与**当前变换矩阵（CTM）**。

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

`q` = push，`Q` = pop。**clip 是不可逆的**：pop 之后恢复的是"当时的 clip"，
所以实现时必须把 clip 与栈一起保存，不能只存路径。

### 文本定位的两个矩阵

```
字形的最终位置 = Tm × CTM
每次 show 之后：Tm = translate(advance × FontSize × HScale + Tc + Tw) × Tm
```

`Td` 是"相对上一行起点移动"，`TD` 是 `Td` + 设置 `TL`，`T*` 是 `0 -TL Td`。
这三个最容易互相搞混，症状是"行距一行对一行错"。

### 容错

| 畸形 | 处理 |
|---|---|
| 未知算子 | 按"它没有操作数"跳过（无法知道操作数个数 → 记录后继续） |
| 栈下溢（`Q` 多于 `q`） | 忽略多余的 `Q` |
| `BT` 未配 `ET` | 到流末自动闭合 |
| 内联图像 `BI…ID…EI` | 单独扫描 `EI`，因为二进制里也可能出现 `EI` 三字节 |
| 除零（`Tz` 为 0） | 按 0 处理，不 panic |

内联图像的边界是整个解释器**最经典的坑**：
数据里可能出现 `EI`，正确做法是按 `/W /H /BPC /CS /F` 算出长度，
算不出才退回扫描，并在扫描时要求 `EI` 前后是空白。

### 实现难点与验证方法

| 陷阱 | 症状 | 验证 |
|---|---|---|
| clip 不进栈 | 剪裁泄漏到后续页面 | `clip_test.go`（display 层） |
| `Tm` 与 `CTM` 搞混 | 文字旋转/缩放错 | `display_xform_test.go` |
| 内联图像按 `EI` 扫 | 图片被切两半 | `inline_image.go` |
| 未知算子不跳过 | 后续全部错位 | `content_unknown_ops.go` |

---

## 6.3 PDF 字体结构与字符映射 {#ch-6-3}

> **前置**：[6.2](#ch-6-2) · [3.6 字体容器](part02-foundation.html#ch-3-6)
> **相关**：[3.5 编码](part02-foundation.html#ch-3-5) · [12.2 字形](part11-render.html#ch-12-2)


![图 6-3](assets/fig-06-1-font-cid.svg)

*图 6-3　PDF 文字的取字链：字节 → CMap 映射为 CID → CIDToGIDMap 映射为 GID → 字形；`ToUnicode` 是另一条通往「能复制」的支路*

### 技术问题

"PDF 里的中文复制出来是乱码"和"PDF 里的中文显示成方框"是**两个不同的问题**：

| 症状 | 缺什么 |
|---|---|
| 能显示但复制乱码 | 缺 `ToUnicode` |
| 复制正常但显示方框 | 缺嵌入字体，且系统没有替代字体 |
| 两者都缺 | 字体是 Type3（每个字形是绘图指令） |

### 字体类型

| 类型 | 说明 | 关键点 |
|---|---|---|
| Type1 | PostScript 字体 | 可能带 `/Encoding` 差异数组；内置 14 标准字体可不嵌入 |
| TrueType | sfnt 子集 | `/Widths` 与 `/FontDescriptor /MissingWidth` |
| Type3 | 字形是内容流 | 没有字形轮廓，只能"画"；提取文本极难 |
| Type0 / CID | 复合字体，中文日文都用它 | 两级映射：字符码 → CID → GID |
| MMType1 / CFF | 变体与紧凑格式 | CFF 字形是 charstring |

### 两级映射（Type0 的核心）

```
字节 → (CMap: code → CID) → (CIDToGIDMap 或 内嵌 CIDFont 的 cmap) → 字形索引
                                                              ↘
                                                     ToUnicode: code → Unicode
```

- **Identity-H**：code 就是 CID（2 字节），最常见；
- **中文预定义 CMap**（`UniGB-UCS2-H` 等）：需要内置表；
- **`ToUnicode`** 是一个 CMap 流，映射到 Unicode 才是"能复制"的关键。

### 字体替换

当字体没有嵌入时，必须替换。替换的判据不是"名字相同"，而是**度量相近**：
先用 `FontDescriptor` 的 `Ascent`/`Descent`/`MissingWidth`，
再退到系统字体的 `unitsPerEm` 归一化比较。
随便挑一个字体，会导致**整页文字位置偏移**（因为 advance 不同）。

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

图像在 PDF 里是"XObject + 一串滤镜"。滤镜是**链式**的（可以叠多个），
解码顺序必须**反过来**（写的时候从原始数据 → 最后一个滤镜，读的时候从第一个声明开始解）。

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

**`/Decode` 是最容易被忽略的一项**：`/Decode [1 0]` 表示反相；
灰度图用 `[1 0]` 就变成负片。还有 `/SMask` 的 alpha 要和底图**在同一色彩空间**合成。

### 预测器（Predictor）

Flate/LZW 解码后往往还要跑一次预测器还原（TIFF Predictor 2 或 PNG 预测器 10–15）。
**忘了预测器，图像会横向错位或半幅条纹** —— 而且看起来像"解码坏了"。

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

PDF 是 **fixed 版式**（[2.2](ch01-format-map.html#ch-2-2)）：页面上的一切都是画出来的，
"这段文字是什么标题"并不存在于内容流里。这个信息在**结构树**里。

### 四个可选层

| 层 | 键 | 作用 |
|---|---|---|
| 标签树 | `/StructTreeRoot` + `/ParentTree` | 语义结构（H1/P/Table…），PDF/UA 的基础 |
| 标记内容 | `/BMC` `/BDC` `/EMC` + `/ActualText` | 把内容流片段挂到结构元素上 |
| 可选内容 | `/OCProperties` + `/OC` | 图层开关（CAD 图常见） |
| 输出意图 | `/OutputIntent` | 目标色彩空间（印刷前检查） |

**`/ActualText` 是文本提取的救命稻草**：连笔字、艺术字、被拆开的字，
都靠它给出"这段图形对应什么文字"。

### 批注

```
/Annots [ 12 0 R 13 0 R ]
  /Subtype /Highlight /Text /Square /FreeText /Widget /Link …
  /Rect [x0 y0 x1 y1]
  /AP << /N 14 0 R >>     ← 外观流（没有就得自己画）
```

**没有 `/AP` 时**要按 `/Subtype` 自己构造外观，否则批注"存在但看不见"。
`/Highlight` 还需要 `/QuadPoints`（四边形的四个点），只给 `/Rect` 画出来会是一个大矩形。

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

AcroForm 是 PDF 里唯一"结构化程度高到可以填"的部分，但它的字段是**树形继承**的，
而且**签名一旦存在，任何修改都会让它失效**。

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

填值之后**必须重生成 `/AP`**，否则屏幕上还是空白的。
`/NeedAppearances true` 可以让阅读器自己生成，但打印/导出时常被忽略 ——
所以本仓库的策略是**主动生成 `/AP`**，同时保留 `/DA` 以便阅读器重绘。

### 签名

| 概念 | 说明 |
|---|---|
| `/ByteRange` | 签名覆盖的字节范围（有**两段**，中间挖掉 `/Contents`） |
| `/Contents` | PKCS#7 签名值（十六进制串） |
| `/SubFilter` | `adbe.pkcs7.detached` / `ETSI.CAdES.detached` |
| **增量修订** | 签名后只能追加，不能改原字节 |
| **MDP** | 文档修改权限（`/DocMDP`），禁止后续修改 |
| **LTV** | 长期验证：把证书链与 CRL/OCSP 一起存进 `/DSS` |

校验签名是**纯字节操作**：按 `/ByteRange` 取两段拼接，用 `/Contents` 里的证书验签。
这和 [3.3](part02-foundation.html#ch-3-3) 的解密是两条独立通路。

### 为什么 PDF"只能增量修改"

固定页版式的"文档"就是那些字节。你可以**追加**一个新版本的对象与 xref，
让"最新对象"生效；但一旦重排或压缩原字节，所有签名与外部引用都会失效。
这就是 [2.2](ch01-format-map.html#ch-2-2) 里"fixed 版式最多到只读+批注"的技术原因。

### 实现难点与验证方法

| 陷阱 | 症状 | 验证 |
|---|---|---|
| 字段名只取 `/T` 不看路径 | 重名字段互相覆盖 | 完整名拼接 |
| 填值不重建 `/AP` | 屏幕上仍空白 | 主动生成 |
| 签名后重写文件 | 签名全部失效 | 只追加 |
| `/ByteRange` 算错 | 校验永远失败 | 排除 `/Contents` 的字节区间 |

---

## 本章小结

1. xref 表不可信是常态，**必须能重建**；页面树必须防环。
2. 内容流的本质是**状态栈 + 变换矩阵**；clip 不可逆，必须与栈同存。
3. `ToUnicode` 决定"能否复制"，字体替换要按度量而不是按名字。
4. 滤镜链按声明顺序解，别忘了预测器与 `/Decode`。
5. 结构树/`/ActualText`/`/QuadPoints`/`/OC` 是四个"少一个就出怪事"的可选层。
6. fixed 版式的根本限制：**只能增量追加**，这也是签名的前提。

下一章进入电子书：[第七章](part06-ebook.html)。
