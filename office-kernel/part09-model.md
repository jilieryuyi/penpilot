---
title: "第十章 统一文档模型设计与实现"
sub: "10"
vol: "第三卷 · 统一模型与排版渲染"
vol_short: "第三卷 · 模型与排版"
order: 9
book: true
date: "2026-11-27"
desc: "介绍文档中间表示、语义模型分层、元素选择机制及稳定寻址方法。"
tags: ["Office", "文档引擎"]
nav_prev: "/office-kernel/part08-lightweight-text.html"
nav_prev_title: "第九章 结构化文本与轻量级文档格式"
nav_next: "/office-kernel/part10-layout.html"
nav_next_title: "第十一章 文档排版引擎设计与实现"
level: "深入"
prereq: "第二卷任一格式解析章节"
goals:
  - "设计统一的文档语义模型，并明确语义数据与排版结果之间的派生关系"
  - "设计文档元素、文本片段、选择器及稳定标识机制"
  - "统一度量单位、坐标系与编号体系，避免多份权威数据源造成不一致"
---

<div class="qr-float">{% include qr.html %}</div>

# 第十章 统一文档模型设计与实现

> **导航**：[总目录]({{ '/catalog.html' | relative_url }})
> **上一章**：[第九章 轻量文本](part08-lightweight-text.html) | **下一章**：[第十一章 文档排版引擎设计与实现](part10-layout.html)

本章由外部文件格式转向文档处理系统内部的数据表示，重点讨论中间表示（IR，Intermediate Representation）的设计。统一模型确定后，不同文件格式的解析器和生成器分别负责将外部结构转换为内部语义模型，以及将内部模型写回目标格式。

模型设计应明确语义数据与排版数据的职责边界：文档语义应具有唯一的数据来源，页面坐标和布局结果则属于由语义内容及排版参数计算得到的派生数据。

---

## 10.1 文档语义模型与数据分层 {#ch-10-1}

> **前置**：[1.3 统一抽象](part00-intro.html#ch-1-3) · [4.2 docx 正文](part03-ooxml.html#ch-4-2)
> **相关**：[10.3 双向转换](#ch-10-3) · [13.2 回写](part12-edit-product.html#ch-13-2)


![图 10-1](assets/fig-10-1-three-layers.svg)

*图 10-1　三层分工：格式层只认字节，语义层只认结构，排版层只认量。层与层之间不共享类型*

### 技术问题

如果文档语义同时维护在 XML、前端 JSON 和排版结果等多个副本中，各副本之间便可能出现状态不一致。因此，系统必须明确语义数据的权威来源，并规定其他表示与其之间的同步关系。

### 三层分工

| 层 | 内容 | 谁是权威 |
|---|---|---|
| **格式层**（`docx` AST / `pdf` 对象） | 原始结构 | 只读，是"输入" |
| **语义层**（`ast` / `celement`） | 段落、run、样式、表格、图片 | **真源** |
| **排版层**（`display` / layout） | 行、页、坐标 | **派生物**，随时可丢 |

关键原则：

```mermaid
graph LR
  F[格式层<br/>docx/xls/pdf…] -->|Reader| S[语义层<br/>真源]
  S -->|Layout| L[排版层<br/>派生物]
  S -->|Writer| F2[回写产物]
  L -.->|绝不反向| S
  style L fill:#f3f3f3,stroke:#999
```

**虚线那一条是整个架构最重要的一条规则**：排版结果**绝不反推语义**。

### 为什么排版结果不能反推

这一条代价最高，反例：

- 从"第 3 行 y 坐标是 72"反推"这段是不是标题" → 换个字体就错；
- 从"这一行有 3 个 run"反推"原来写了 3 个 run" → 断行可能把一个 run 拆成两行；
- 从"这里有个分页"反推"这里有分页符" → 分页可能是自动产生的。

正确方向只有一个：**语义 → 排版**。排版层可以缓存、可以丢弃、可以局部重算（[11.11](part10-layout.html#ch-11-11)），
但**不能成为编辑的数据源**。

### 实现难点与验证方法

| 陷阱 | 症状 | 验证 |
|---|---|---|
| 前端把排版结果当文档 | 保存后格式漂移 | 保存链路只传语义（[13.6](part12-edit-product.html#ch-13-6)） |
| 多个真源 | 修改后不同步 | 只保留一份 |
| 排版层持久化 | 版本升级后不一致 | 排版层可全丢重建 |

### 工程实现分析：三层在代码里各是哪个包

| 层 | 真实包/文件 | 对外形态 |
|---|---|---|
| 格式层 | `docx/` `xlsx/` `pdf/` `ooxml/` `doc/` … | 各格式自己的 AST |
| 语义层 | `ast/` `celement/` `element/` | 统一模型 + CE JSON |
| 排版层 | `display/` `render/` | display list / 位图页 |

把"谁是权威"写进代码的方式，是**统一抽象里故意少放东西**。
`document/type.go` 的 `Office` 接口只有这些方法：

```go
type Office interface {
    GetText(opts ...TextOption) (string, error)
    GetImages() ([]*Image, error)
    GetFonts() ([]*Font, error)
    GetParagraphs() ([]Paragraph, error)
    GetExt() string
    GetMime() string
    IsEncrypted() bool
    Render(opts ...RenderOption) ([][]byte, error)
    ExportPDF(w io.Writer) error
    ExportHTML(dir string, opts ...render.HTMLOption) error
}
```

**里面没有 `Save`，也没有 `ExportDocx` / `ExportPPTX`。** 这不是没来得及加。

原因就是本节的标题：三层里只有一层能当"真源"。只有 docx 有无损回写能力，
把它提上接口，等于向所有格式宣告"你也能无损保存"——而 pdf / cbr / mobi 做不到。
所以**能力差异不能用接口抹平**，只能在能做的格式上单独开方法（[13.8](part12-edit-product.html#ch-13-8) 的能力矩阵是同一个思路）。

>  对应[概念 4：文档数据模型的分层设计](mental-models.html#mm-4)。
> 接口只给"翻译稿"那一层的读法，是**故意的窄**。

---

## 10.2 CE 文档元素模型 {#ch-10-2}

> **前置**：[10.1](#ch-10-1) · [4.2 正文流](part03-ooxml.html#ch-4-2)
> **相关**：[13.3 前端内核](part12-edit-product.html#ch-13-3) · [10.7 选择器](#ch-10-7)

### 技术问题

语义模型要在"Go 后端"与"浏览器前端"之间来回传。
两边语言不同、运行时不同，所以模型必须**可序列化、可扩展、可增补**。

还有一条更硬的约束：**这份 JSON 契约不是后端设计的，是被前端内核定义的**。
`celement.Element` 的每个字段都与 canvas-editor 的 `IElement` 对齐，
JSON tag 直接用官方字段名——后端改名就等于改协议（[13.3](part12-edit-product.html#ch-13-3)）。

### 结构

`celement/types.go` 的真实定义（摘主要字段）：

```go
// Element 对齐 canvas-editor IElement 子集（JSON 字段与官方 enum 字符串一致）。
type Element struct {
    Type  string `json:"type,omitempty"`  // text / title / list / image / table / …
    Value string `json:"value"`           // ★ 无 omitempty：空串也必须发出去
    ID    string `json:"id,omitempty"`    // 稳定标识（编辑寻址用）

    // 字符样式：平铺强类型，不是 map
    Bold      bool    `json:"bold,omitempty"`
    Italic    bool    `json:"italic,omitempty"`
    Underline bool    `json:"underline,omitempty"`
    Strikeout bool    `json:"strikeout,omitempty"`
    Color     string  `json:"color,omitempty"`
    Highlight string  `json:"highlight,omitempty"`
    Font      string  `json:"font,omitempty"`
    Size      float64 `json:"size,omitempty"`

    // 段落样式（ECMA-376 w:jc / w:spacing）
    RowFlex   string  `json:"rowFlex,omitempty"`
    RowMargin float64 `json:"rowMargin,omitempty"`

    // 列表：CE 侧没有 type:'list' 的容器，见下文陷阱
    ListType  string `json:"listType,omitempty"`
    ListStyle string `json:"listStyle,omitempty"`
    ListID    string `json:"listId,omitempty"`
    ListLevel int    `json:"listLevel,omitempty"`

    // 表格（ECMA-376 w:tbl）
    Colgroup []ColGroupItem `json:"colgroup,omitempty"`
    TrList   []TableRowEl   `json:"trList,omitempty"`

    // 内联子元素：hyperlink / title / list / control
    ValueList []Element `json:"valueList,omitempty"`

    // ★ 旁路：未映射的 OOXML，写回时不丢结构
    Extension map[string]any `json:"extension,omitempty"`
}
```

三个容易被想当然否定掉的设计：

| 设计 | 换成"更通用"的写法会怎样 |
|---|---|
| `Type` 是 20 个常量字符串（`text` / `title` / `list` / `image` / `table` / `hyperlink` / `pageBreak` / `tab` / `superscript` / `checkbox` / `control` / `date` / `latex` / `block` …） | 用数字枚举就要维护一张映射表，且前端拿不到可读值 |
| 样式**平铺成强类型字段**，没有 `Props map[string]string` | map 丢类型（`Size` 变字符串）、丢补全、每处读都得断言 |
| 子元素叫 `ValueList []Element`，不是 `Children []*Element` | 值传递 vs 指针传递会改变"改副本"的语义，CE 契约按值 |

### `Extension`：唯一没有被统一的那个字段

`Extension` 是这套模型的**唯一旁路**，键全部收在 `extension.penpilot` 这一个子命名空间下
（`celement/para_ext.go` 里 `penpilotExtKey = "penpilot"`），
目的是不与前端自己的 `extension` 键撞车。真实在用的子键：

| 子键 | 保留了什么 | 定义位置 |
|---|---|---|
| `paraFormat` | `w:pStyle/@w:val` 原值等段落格式真值 | `celement/para_ext.go` |
| `runFormat` | 字符格式真值 | `celement/run_ext.go` |
| `tableFormat` | `w:tblBorders` 等表格边框真值 | `celement/table_ext.go` |
| `sym` | `<w:sym w:font w:char>` 的原始二元组 | `celement/export_run.go` |
| `imageFormat` | `wp:inline` / `wp:anchor` 环绕真值，内含 `drawingXml` 原始 drawing 片段（图片尺寸的**真源**，`Width`/`Height` 只是显示提示） | `celement/image_ext.go` |
| `vmlPict` | 原始 `<w:pict>` 片段（MS-VML 自绘图形） | `celement/image_ext.go` |
| `comment` | 批注锚点数组 | `celement/comment_ext.go` |
| `revision` | `w:ins` / `w:del` / `w:moveTo` 修订标记 | `celement/revision_ext.go` |
| `spaceWidthPx` | 字宽浮点真值（CE 优先采用） | `celement/export_run.go` |

原则：**模型认识的进强类型字段，不认识的进 `Extension` 并原样保留**。
不要为了"统一"而把专有信息抹掉 —— 抹掉就再也写不回去。

### 它到底统一了哪些格式

这里必须说清楚，否则很容易把本章读成"十几种格式都映射到同一个 `Element`"。
**事实不是这样。** 全仓库构造 `celement.Element` 的只有两个包：

| 格式 | 构造 `celement.Element`？ | 真实回路 |
|---|---|---|
| docx |  有 | `docx/ce_export*.go` → `celement.ImportDocument` / `ExportDocument` 双向 |
| xlsx |  没有 | `xlsx.File` → `buildContentDoc()` → `docx.ContentDoc` → `docx.NewFromContentDoc` |
| pptx |  没有 | `pptx.File` → `layoutSlides()` → `[]display.Page` → `docx.NewFromDisplayPages` |
| pdf |  没有 | `pdf.File` → `convert` 包注册的 `exportDocxFn`（避开 pdf↔docx 循环依赖） |
| rtf / markdown / epub |  没有 | 各自 `File` + `Paragraph`，实现的是 `document.Office` 只读接口 |

注意中间那两行的形状差得很远，这不是随手选的：

| 通道 | 中间表示 | 保住了什么 | 丢了什么 |
|---|---|---|---|
| **内容级**（xlsx） | `docx.ContentDoc`（Sections → Paras / Table） | 单元格文本、行列结构、表头 | 列宽以外的样式、图表、条件格式、公式 |
| **显示级**（pptx） | `[]display.Page`（每页一份排版结果） | 每张幻灯片的视觉位置、文字、图片（元素级，非整页光栅） | 占位符继承、母版/版式关系、动画、分组结构 |

pptx 那条其实很与一般判断不同：它**先把幻灯片排版成 display list，再用 display list 重建 docx**
（`pptx/export_docx.go` 的注释写得很白：“每幻灯片一页，元素级文本/图片（非整页光栅）”）。
这看起来像违反 10.1 的“排版不反推语义”——其实不违反：**格式转换是一次性的、允许有损的**，
而回写编辑才是必须无损的那条路。两者对“丢东西”的容忍度完全不同。

这两种通道也解释了损耗为何不可互换：走内容级丢“看起来怎么样”，走显示级丢“本来是什么”。

所以模型的分层其实是**两套统一**，各管一头：

| 统一层 | 类型 | 覆盖范围 | 能力 |
|---|---|---|---|
| **读取侧** `document.Office` | 接口（`GetText` / `GetImages` / `GetParagraphs` / `Render` / `ExportPDF` …） | 所有格式都实现 | **只读**，故意窄（[10.1](#ch-10-1)） |
| **编辑侧** `celement.Element` | struct（`Type` / `Value` / … / `Extension`） | 实际只有 docx | 可**无损回写** |

**"无损"这件事只在 docx 那条路上成立**，因为只有它同时具备 Import 与 Export 两侧
（`celement/import*.go` 与 `export*.go`）。其余格式"进得来、出不去"或"出去要换皮"，
这正是 10.1 里 `Office` 接口坚决不放 `Save` 的原因。

写映射表时最容易犯的错，是按"格式对称"填格：给每行都写上"支持"。
真实情况是不对称的——**能读 ≠ 能写，能写 ≠ 能无损写**。

### 序列化

前端与后端共用一份 JSON 结构。关键约定：

- **数字容忍字符串**：`CeNum` 接受 `12`、`"12"`、`"12.0"`、`12.0000001`（`math.Round`），
  因为 JS 浮点算出来的值回传时常带尾差（[10.4](#ch-10-4)）；
- **字段可选**：缺字段 = 用默认值，不要当错误；
- **未知字段保留**：前端传来的未知键要原样带回去。

### 实现难点与验证方法

| 陷阱 | 症状 | 验证 |
|---|---|---|
| 抹掉专有信息 | 保存后效果丢失 | `Extension.penpilot.*` 旁路 |
| 严格数字类型 | 前端回传 `12.0000001` 报错 | `CeNum`（底层 `int`，先 `math.Round`） |
| 未知字段丢弃 | 新版本前端的字段被旧后端吃掉 | 保留 |
| ID 不稳定 | 编辑后选区跳到别处 | ID 由后端分配并保持 |
| 发 `type:'list'` 容器 | 同一 `w:numId` 的 21 段变成 21 个一级列表 | CE 侧展平成普通元素 + `listId`（见 `ListID` 注释） |
| 假设所有格式都能回写 | 号称"统一模型"却只有 docx 存得回去 | 按上文两套统一层分别记账 |

---

## 10.3 双向转换机制与幂等性保证 {#ch-10-3}

> **前置**：[10.1](#ch-10-1) · [10.2](#ch-10-2)
> **相关**：[4.9 round-trip](part03-ooxml.html#ch-4-9) · [5.5 归一化](part04-binary-office.html#ch-5-5)

### 技术问题

"读进来再写回去，文件应该没变" —— 这个断言如果按字节比较，
几乎永远不会成立。所以必须定义**什么叫"没变"**。

### 三个层级的判据

| 层级 | 判据 | 用途 |
|---|---|---|
| **字节相等** | `bytes.Equal(in, out)` | 只有在"未做任何修改"时才可能成立 |
| **结构化相等** | 解析后逐节点比对名称/有序属性/文本 | **回写测试的正确判据**（[4.9](part03-ooxml.html#ch-4-9)） |
| **渲染等价** | 渲染结果像素/坐标一致 | 排版与渲染测试（[14.1](part13-methodology.html#ch-14-1)） |

### 幂等性

```
f(f(x)) == f(x)
```

对文档转换来说，要求的是**二次转换不变**：

```
docx → 模型 → docx → 模型 → docx
                    ↑ 第二次与第一次应当一致
```

这条很重要，因为它能抓住"不稳定排序"、"随机 ID"、"浮点累积误差"这类 bug。
本仓库的 `content_escape_idempotent_test.go` 就是这类测试。

### 有损转换的记账

归一化一定丢东西（[5.5](part04-binary-office.html#ch-5-5)）。问题是：**向谁交代**？

先说清楚现状，别把设计意图当成已有代码：本仓库的转换函数签名基本只有 `error`，
**没有**统一的 `Loss` / `Losses` 通道。这不是疏忽，而是上一节那张表决定的：
**只有 docx 承诺无损**，其余格式的转换本来就被定义为一次性有损操作，
不会声明一份"完整清单"。

唯一真正带结构化告警的是 **PPT 生成**那条路（不是格式转换）：

| 类型 | 位置 | 字段 |
|---|---|---|
| `DeckWarning` | `pptx/deck.go` | `{Slide, Slot, Code, Message}` |
| `DeckViolation` | `pptx/deck.go` | `{Slide, Slot, Kind, Limit, Actual, Message}`，`Kind` ∈ `too_long` / `too_many` / `too_many_slides` |

它的形态值得抄：**`Code` 可程序判定，`Message` 给人看，`Limit`/`Actual` 给出量化差额**。
三项都有，才算"可被下游消费的告警"；只给一句字符串等于没报。

两条原则仍然成立，而且比"给个 `Loss` 切片"更硬：

1. **"没丢东西"和"不知道丢了什么"是两件事**——不要用空列表假装后者是前者；
2. **走内容级的丢"长什么样"，走显示级的丢"本来是什么"**——损耗的类型由通道决定，
   不取决于代码写得够不够仔细（见上一节两条通道的对比）。
3. 若将来要补这条通道，**先补 docx 回写路径**：只有那条路上"丢没丢"才是可证伪的问题。

### 实现难点与验证方法

| 陷阱 | 症状 | 验证 |
|---|---|---|
| 用字节相等做回写测试 | 天天误报 | 结构化比较 |
| 转换不幂等 | 存两次文件越来越大 | 幂等测试 |
| 静默丢失 | 用户后来才发现 | `Losses` 记账 |
| 浮点累积 | 反复编辑后尺寸漂移 | 定点/整数单位 |

---

## 10.4 度量单位、坐标系统与数值表示 {#ch-10-4}

> **前置**：[3.6 单位](part02-foundation.html#ch-3-6) · [10.2](#ch-10-2)
> **相关**：[11.1 流水线](part10-layout.html#ch-11-1) · [13.4 命中测试](part12-edit-product.html#ch-13-4)

### 技术问题

前后端坐标系统有三个天然的错位来源：

1. **单位不同**（twip / EMU / pt / px）；
2. **浮点精度**（JS 是 float64，但中间经过 CSS 的 `px` 会带尾差）；
3. **缩放**（页面缩放后坐标要换算回文档坐标）。

### 硬约定

| 层 | 单位 | 理由 |
|---|---|---|
| 格式层 | 原样（twip/EMU/…） | 不回写就不能换单位 |
| **语义层** | **pt（float64）** | 唯一统一单位 |
| 布局层 | pt | 与语义一致，避免来回换算 |
| 前端交互 | px（CSS） | 浏览器原生 |

换算只在**边界**发生一次：

```
twip → pt:  /20
EMU  → pt:  /12700
px   → pt:  *72/96（并按 zoom 反除）
```

### `CeNum` 的由来

前端算出的 `0.7407...` 传回来后，Go 侧如果要求"精确匹配"就会失败。
所以 `celement` 用一个宽容的数字类型。**真实定义是 `int`，不是 `float64`**：

```go
// CeNum 是 CE 尺寸类字段的宽容数字。
//
// canvas-editor 的 IElement.width/height、trList.height、colgroup.width 都是 JS
// number，编辑器运行期会算出小数（实测 hadoop-guide 里 inline 图 278.73×404.75）。
// 下游全是 px 整数运算，故内部沿用整数语义，但 JSON 反序列化必须容忍小数；
// 否则前端回传保存时报：
//
//	bad CE JSON: json: cannot unmarshal number 0.7407… into Go struct field
//	Element.main.height of type int
//
// 而整个保存回路就此中断（图片尺寸在导入时另有 extension.penpilot.imageFormat.drawingXml
// 真源，这里只是显示提示，四舍五入无损）。
type CeNum int
```

注意三个细节，每一个都是从真实故障里长出来的：

1. **`int` 而不是 `float64`**：下游全是 px 整数运算，存 float 只会把误差往下游传。
   容差只放在**入口**（`UnmarshalJSON` 里 `math.Round`），内部一律整数。
2. **报错原文被写进了注释**：`cannot unmarshal number 0.7407… into Go struct field ... of type int`。
   下次谁想把它改回 `float64`，注释里就是当时的现场。
3. **"四舍五入无损"这句话有前提**：图片尺寸的**真源**不在 CE JSON 里，而在
   `extension.penpilot.imageFormat.drawingXml`。CE 里的 `width/height` 只是显示提示。
   ⇒ **同一个量在两处存在时，必须说清楚哪一处是权威**（回到 10.1 那条主线）。

这不是"凑合"，而是**跨语言协作的必需品**。代价是"精度损失要知道"：
对字号、缩进这类量，1/100 pt 的误差无感；对坐标累加，则必须用整数单位。

### 实现难点与验证方法

| 陷阱 | 症状 | 验证 |
|---|---|---|
| 语义层混用多种单位 | 排版时到处除 | 统一 pt |
| 缩放后不反算 | 点击位置偏移 | 边界换算 + 单测 |
| 严格要求数字类型 | 前端回传报错 | `CeNum` |
| 用 float 做累加坐标 | 长文档末尾漂移 | 整数单位累加 |

---

## 10.5 文档样式、主题与颜色模型 {#ch-10-5}

> **前置**：[4.3 四张表](part03-ooxml.html#ch-4-3) · [4.6 xlsx 样式](part03-ooxml.html#ch-4-6)
> **相关**：[5.3 XF/XFExt](part04-binary-office.html#ch-5-3) · [11.2 字体](part10-layout.html#ch-11-2)

### 技术问题

"这个字是什么颜色"可能经过四层变换：

```
主题色（accent1）+ 明暗调制（lumMod 60%）→ 具体 RGB
```

只取主题色的基值，颜色就会偏亮或偏暗。

### 颜色的五种表达

| 表达 | 出处 | 处理 |
|---|---|---|
| `srgbClr val="4472C4"` | DrawingML | 直接用 |
| `sysClr val="windowText"` + `lastClr` | 系统色 | 用 `lastClr` 兜底 |
| `prstClr val="red"` | 预设色名 | 查预设表 |
| `schemeClr val="accent1"` | 主题色 | 查主题 → 再应用调制 |
| `w:themeColor` + `w:themeShade/themeTint` | WordprocessingML | 十六进制调制，公式不同于 `lumMod` |

**最后一个最坑**：`w:themeTint="99"` 不是"变亮 99%"，而是
对每个通道做 `c*(256-0x99)/256 + 0x99` 之类的混合运算（具体见 OOXML 规范）。
用错公式，深色变浅色。

### 样式解析顺序

```
docDefaults → 段落样式（含 basedOn 链）→ 字符样式 → 直接格式
```

每一层只覆盖"它设置了的属性"。所以解析结果必须能区分"未设置"与"设置为零/空"
（[4.3](part03-ooxml.html#ch-4-3) 的 toggle 三态问题）。

### 实现难点与验证方法

| 陷阱 | 症状 | 验证 |
|---|---|---|
| 忽略 `lumMod/lumOff` | 颜色偏亮 | 应用调制 |
| `themeTint` 用错公式 | 深色变浅 | 按规范算 |
| `sysClr` 不看 `lastClr` | 颜色丢失 | 兜底 |
| 样式覆盖当"取最后一个" | 部分属性丢失 | 逐属性覆盖 |

---

## 10.6 文档编号体系与编号解析 {#ch-10-6}

> **前置**：[4.3 四张表](part03-ooxml.html#ch-4-3)
> **相关**：[11.5 段落布局与行框计算](part10-layout.html#ch-11-5) · [13.1 结构化编辑模型](part12-edit-product.html#ch-13-1)

### 技术问题

编号是"**两级引用 + 九级层级 + 计数器状态**"三者叠加的产物。
任何一环出错，症状都是"编号乱了"，但原因完全不同。

### 结构

```
abstractNum(id) → lvl[0..8]，每级有：
    numFmt   (decimal / lowerLetter / chineseCounting / bullet …)
    lvlText  ("%1." / "(%1)" / "第%1章")
    start    (起始值)
    suff     (编号与后续文字之间的分隔：tab / space / nothing)
    pPr      (该级段落的缩进)
num(numId) → abstractNumId + startOverride[]
段落 → w:numPr/w:numId + w:ilvl
```

### 计数器的正确性

```
每遇到一个带 numId 的段落：
    counter[numId].lvl[ilvl] += 1
    更深层级的计数器全部归零
```

`lvlText` 里的 `%1`..`%9` 引用对应层级的当前值。
**深层归零**是最容易漏的一条：漏了就会出现 "1.1、1.2、2.1 → 2.3"（第三层没重置）。

中文特有：`chineseCounting`（一二三）、`chineseCountingThousand`、
`decimalEnclosedCircle`（①②③）。这些都要放在 `numFmt` 表里，
**不能直接当 decimal 输出数字**。

### 编号跨文档合并

在"把多个文档拼成一本"的场景里，两个文档的 `numId` 会冲突。
正确做法是**重编号 abstractNum/num 并改写引用**，而不是简单合并数组。
本仓库 `docx/docs/` 里有专门的需求文档，因为这一步做错会得到
"第二章从 1 开始重新编号"或"两章编号交错"。

### 实现难点与验证方法

| 陷阱 | 症状 | 验证 |
|---|---|---|
| 深层不归零 | 编号一路涨 | 归零逻辑 |
| `numFmt` 当 decimal | 中文编号变阿拉伯数字 | numFmt 表 |
| `startOverride` 忽略 | 每节重新从 1 开始/不从 1 开始 | 读 override |
| 合并文档不重编号 | 编号交错 | 重编号 |

### 工程实现分析：列表在 CE 里根本没有"容器"

上面讲的是编号**在格式层**的模型。但到了语义层（[10.1](#ch-10-1)），
同一个列表会被**展平**——而且这一步如果搞错，症状离"编号"很远。

`celement/types.go` 里 `Element.ListID` 的注释就是这场事故的完整记录：

```go
// ListID：canvas-editor 的 listId（同一源 w:numId 的段落共享同一个值）。
//
// ★ CE 的载荷契约（core/src/editor/utils/element.ts formatElementList）把列表
// **容器**展平成「普通正文元素 + listId/listType/listStyle/listLevel」，且对
// level>0 的子元素重新 getUUID() 分配 listId；前端 exportDocument() 交出来的流里
// **永远不会出现 type:'list'**。故导出侧必须直接发这个展开形态（若仍发容器，
// 每段都会拿到一个新 UUID ⇒ 同一个 w:numId 的 21 段在编辑器里变成 21 个互不
// 相干的一级列表，每段都显示「1、」），导入侧必须先折回 TypeList 再写 numPr
//（否则真实前端往返把所有 w:numPr 丢光，实测 21 → 0）。
ListID string `json:"listId,omitempty"`
```

这段注释里有三个可以直接背下来的教训：

**① 契约不在本书里，在对方代码里。**
"前端交出来的流里永远不会出现 `type:'list'`"这是**看了前端实现**（`formatElementList`）才知道的，
不是从 OOXML 规范推出来的。跨层协作时，**对方的实现就是规范**。

**② 症状与原因隔了两层，正是最难查的那类。**
一个 `w:numId` 带 21 段的列表，回来变成 **21 个互不相干的一级列表，每段都显示「1、」**。
看到这个现象，人的第一反应是"编号计数器坏了"（去查 10.6 的深层归零），
而真因在"容器被展平后每段重新分配了 UUID"。

**③ `21 → 0` 这个数字比任何形容词都硬。**
导入侧如果没把展平形态折回 `TypeList`，往返一趟 `w:numPr` 会**全部丢光**
——实测是 21 条变 0 条。把计数写进注释，是为了让以后的人一眼知道"这行代码删不得"。

> 这与 [10.3 有损转换的记账](#ch-10-3) 是同一件事：
> 展平是**有损**的（容器结构丢了），所以必须**双向**都实现，否则损失不可恢复。

---

## 10.7 文档元素寻址与选择器设计 {#ch-10-7}

> **前置**：[10.2](#ch-10-2) · [13.4 命中测试](part12-edit-product.html#ch-13-4)
> **相关**：[13.5 表格编辑与交互机制](part12-edit-product.html#ch-13-5)

### 技术问题

"用户点了屏幕上这个位置"要变成"文档里的某个位置"，中间要经过**两套完全不同的索引空间**：

| 空间 | 单位 | 由谁维护 |
|---|---|---|
| **选择器空间**（语义） | 段落序号 / run 序号 / 字符偏移 | 语义层 |
| **hitmap 空间**（排版） | 页号 / 行号 / 矩形 | 排版层 |

**这两个空间必须分开**。混用会得到"点第一行却选中第三段"这类诡异 bug
（`penpilot-selector-index-space.md` 记录的就是它）。

### 映射关系

```
hit test：坐标 → (页, 行, 水平位置) → 反查该行属于哪个 run 的哪段 → 语义偏移
反向：语义偏移 → 查缓存的行表 → 得到矩形 → 用于画光标/选区
```

两个方向都需要**缓存**，而且缓存必须与排版结果**同生命周期**
（[11.11 增量](part10-layout.html#ch-11-11)：排版重算时缓存要一起失效）。

### 选择器的稳定性

语义地址要用**稳定 ID**，不能用"第 3 个段落"这种序号：

```
不稳定：paragraph[3].run[1].char[5]
稳定：  para_id=1841.run_id=7.offset=5
```

序号在插入/删除后会漂移；ID 不会。ID 由后端在解析时分配并**在编辑过程中保持**
（[10.2](#ch-10-2) 的 `Element.ID`）。

### 实现难点与验证方法

| 陷阱 | 症状 | 验证 |
|---|---|---|
| 两套索引混用 | 点错位置 | 分开 + 显式映射 |
| 用序号做地址 | 插入后选区跳 | 用稳定 ID |
| 缓存不同步失效 | 点了旧位置 | 与排版同寿命 |
| 表格里地址不含行列 | 跨单元格选中错 | 地址含 `(row, col)` |

---

## 本章小结

1. **语义层是真源，排版层是派生物**；排版结果绝不反推语义。
2. 统一分两套：读取侧 `document.Office`（全格式、只读、故意窄），编辑侧 `celement.Element`（实际只有 docx、可无损回写）。**能读不等于能写**。
3. 模型认识的进强类型字段，不认识的进 `Extension.penpilot.*` 并原样保留——那是可回写的代价，也是它的边界。
4. 回写测试用**结构化相等**，不用字节相等；转换必须**幂等**。
5. 语义层统一用 **pt**；`CeNum` 是跨语言协作的必需品。
6. 颜色要应用 `lumMod/lumOff` 与 `themeTint`；样式要逐属性覆盖。
7. 编号是"两级引用 + 九级层级 + 深层归零"。
8. **选择器空间与 hitmap 空间必须分开**，地址用稳定 ID。

下一章开始把语义变成页面：[第十一章 文档排版引擎设计与实现](part10-layout.html)。
