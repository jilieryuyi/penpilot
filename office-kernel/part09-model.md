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

*图 10-1　三层职责划分：格式层表示文件结构，语义层表示文档内容，排版层表示布局与几何结果。各层通过明确的转换接口交换数据*

### 技术问题

如果 XML、前端 JSON 和排版结果等多种表示都被当作文档语义的权威副本，修改后便可能出现状态不一致。因此，系统应明确语义数据的权威来源，并定义其他表示由其生成、更新和失效的规则。

### 三层分工

| 层 | 内容 | 谁是权威 |
|---|---|---|
| **格式层**（`docx` AST / `pdf` 对象） | 文件格式中的原始结构 | 解析输入及格式特有信息 |
| **语义层**（`ast` / `celement`） | 段落、文本片段、样式、表格、图片等文档对象 | **文档语义的权威表示** |
| **排版层**（`display` / layout） | 行、页、坐标及绘制指令 | **由语义数据和排版参数计算得到的派生结果** |

关键原则：

```mermaid
graph LR
  F[格式层<br/>docx/xls/pdf…] -->|Reader| S[语义层<br/>真源]
  S -->|Layout| L[排版层<br/>派生物]
  S -->|Writer| F2[回写产物]
  L -.->|绝不反向| S
  style L fill:#f3f3f3,stroke:#999
```

虚线表示排版结果不作为文档语义的反向数据源。

### 排版结果的适用边界

这一约束直接关系到模型的一致性，主要原因如下：

- 仅凭“第 3 行的 y 坐标为 72”无法判断对应段落是否为标题；字体或页面参数变化后，坐标也会改变。
- 一行中出现的三个 run 不一定对应源文档中的三个 run；排版过程可能将同一 run 拆分到多行。
- 页面边界不一定对应源文档中的分页符；分页也可能由页面容量和排版规则自动产生。

数据依赖方向应为**语义数据 → 排版计算**。排版结果可以缓存、丢弃或局部重算（[11.11](part10-layout.html#ch-11-11)），
但不应取代语义模型成为文档编辑的数据源。

### 实现难点与验证方法

| 陷阱 | 症状 | 验证 |
|---|---|---|
| 将排版结果作为文档内容保存 | 回写结果偏离源文档语义 | 保存链路以语义模型为依据（[13.6](part12-edit-product.html#ch-13-6)） |
| 多份权威副本 | 修改后出现状态分歧 | 明确唯一的语义权威表示 |
| 将排版缓存作为持久化语义数据 | 排版规则升级后缓存与模型不一致 | 支持丢弃缓存并重新计算 |

### 工程实现分析：三层在代码里各是哪个包

| 层 | 真实包/文件 | 对外形态 |
|---|---|---|
| 格式层 | `docx/` `xlsx/` `pdf/` `ooxml/` `doc/` … | 各格式自己的 AST |
| 语义层 | `ast/` `celement/` `element/` | 统一模型 + CE JSON |
| 排版层 | `display/` `render/` | display list / 位图页 |

代码层面可以通过限制统一接口的职责范围，明确不同数据表示的权威关系。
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

该接口未定义 `Save`、`ExportDocx` 或 `ExportPPTX` 等通用写入方法。这一设计反映了不同格式在写入能力上的差异。

原因在于三层模型中，只有语义层承担文档内容的权威表示；而在当前实现中，只有 DOCX 路径具备相应的导入与回写机制。
若将写入能力定义为所有格式共同具备的接口契约，便容易掩盖 PDF、CBR、MOBI 等格式在当前实现中的能力限制，也可能造成对无损保存能力的误判。
因此，接口不应抹平格式之间的能力差异；应由具备相应能力的格式实现提供专用操作（参见 [13.8](part12-edit-product.html#ch-13-8) 的能力矩阵）。

对应[概念 4：文档数据模型的分层设计](mental-models.html#mm-4)。接口仅提供跨格式读取所需的公共能力，以避免将格式特有的写入能力误定义为通用能力。

---

## 10.2 CE 文档元素模型 {#ch-10-2}

> **前置**：[10.1](#ch-10-1) · [4.2 正文流](part03-ooxml.html#ch-4-2)
> **相关**：[13.3 前端内核](part12-edit-product.html#ch-13-3) · [10.7 选择器](#ch-10-7)

### 技术问题

语义模型需要在 Go 后端与浏览器前端之间传递。由于两端使用不同的语言和运行时，模型应具备明确的序列化契约，并允许在兼容性约束下扩展字段。

此外，JSON 契约还受到前端内核数据结构的约束：
`celement.Element` 的字段按项目当前集成方式与 canvas-editor 的 `IElement` 子集对应，JSON tag 沿用其字段名称。因此，后端字段重命名可能构成协议变更（[13.3](part12-edit-product.html#ch-13-3)）。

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

以下三项设计均服务于当前前后端协议及实现约束：

| 设计 | 采用其他表示方式可能产生的影响 |
|---|---|
| `Type` 使用字符串类型表示元素种类（`text` / `title` / `list` / `image` / `table` / `hyperlink` / `pageBreak` / `tab` / `superscript` / `checkbox` / `control` / `date` / `latex` / `block` …） | 若改用数字枚举，则需要维护额外的映射关系，且降低 JSON 数据的可读性 |
| 样式属性采用强类型字段，而非 `Props map[string]string` | 通用 map 难以在静态类型层面约束属性类型，并增加读取时的类型检查成本 |
| 子元素字段为 `ValueList []Element`，而非 `Children []*Element` | 值类型与指针类型具有不同的复制和修改语义；当前 CE 数据契约采用值类型切片 |

### `Extension`：扩展信息的承载方式

`Extension` 用于承载当前强类型字段尚未覆盖的格式信息，键全部收在 `extension.penpilot` 这一个子命名空间下
（`celement/para_ext.go` 里 `penpilotExtKey = "penpilot"`），
以避免与前端已有的 `extension` 数据键发生命名冲突。真实在用的子键：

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

原则是：模型已明确支持的属性进入强类型字段；尚未纳入统一模型、但回写时需要保留的信息进入 `Extension`。是否能够原样回写，仍取决于对应格式的导入和导出实现。

### 它到底统一了哪些格式

需要区分统一读取接口与统一编辑模型，避免将其理解为所有格式均映射到同一种 `Element` 结构。
实际实现并非如此。 全仓库构造 `celement.Element` 的只有两个包：

| 格式 | 构造 `celement.Element`？ | 真实回路 |
|---|---|---|
| docx |  有 | `docx/ce_export*.go` → `celement.ImportDocument` / `ExportDocument` 双向 |
| xlsx |  没有 | `xlsx.File` → `buildContentDoc()` → `docx.ContentDoc` → `docx.NewFromContentDoc` |
| pptx |  没有 | `pptx.File` → `layoutSlides()` → `[]display.Page` → `docx.NewFromDisplayPages` |
| pdf |  没有 | `pdf.File` → `convert` 包注册的 `exportDocxFn`（避开 pdf↔docx 循环依赖） |
| rtf / markdown / epub |  没有 | 各自 `File` + `Paragraph`，实现的是 `document.Office` 只读接口 |

其中，内容级与显示级两种转换路径采用了不同的中间表示：

| 通道 | 中间表示 | 保住了什么 | 丢了什么 |
|---|---|---|---|
| **内容级**（xlsx） | `docx.ContentDoc`（Sections → Paras / Table） | 单元格文本、行列结构、表头 | 列宽以外的样式、图表、条件格式、公式 |
| **显示级**（pptx） | `[]display.Page`（每页一份排版结果） | 每张幻灯片的视觉位置、文字、图片（元素级，非整页光栅） | 占位符继承、母版/版式关系、动画、分组结构 |

PPTX 转 DOCX 的实现路径是：先将幻灯片转换为 display list，再根据该 display list 构建 DOCX 文档
（`pptx/export_docx.go` 的注释将其概括为“每幻灯片一页，元素级文本/图片（非整页光栅）”。）
这一路径与 10.1 所述的“排版结果不作为语义数据源”并不矛盾。此处的 display list 是跨格式转换所采用的中间表示，转换本身允许发生信息损失；它并不用于替代源文档的语义模型，也不构成原格式的无损回写路径。

两种路径保留的信息不同：内容级表示侧重文本和结构，可能无法保留完整的视觉样式；显示级表示侧重元素的布局结果，通常无法恢复母版、占位符等源格式语义关系。

因此，当前实现包含两种职责不同的统一机制：

| 统一层 | 类型 | 覆盖范围 | 能力 |
|---|---|---|---|
| **读取侧** `document.Office` | 接口（`GetText` / `GetImages` / `GetParagraphs` / `Render` / `ExportPDF` …） | 所有格式都实现 | **只读**，故意窄（[10.1](#ch-10-1)） |
| **编辑侧** `celement.Element` | struct（`Type` / `Value` / … / `Extension`） | 实际只有 docx | 可**无损回写** |

在当前代码实现中，只有 DOCX 路径同时具备导入与导出机制，因此相关的保真能力主要针对该路径进行验证
（`celement/import*.go` 与 `export*.go`）。其他格式则可能仅支持读取，或需要经过有损转换才能生成目标格式。
这也是 10.1 中 `Office` 接口未定义通用 `Save` 方法的原因。

编制格式能力矩阵时，不应根据格式名称或转换方向推定能力对称。
实际能力通常并不对称：**可读取不代表可写入，可写入也不代表能够无损回写**。

### 序列化

前后端通过同一 JSON 数据结构交换模型数据，主要约定如下：

- **数值输入兼容**：`CeNum` 接受 `12`、`"12"`、`"12.0"`、`12.0000001`（`math.Round`），
  以兼容 JavaScript 浮点运算后回传的数值表示（[10.4](#ch-10-4)）；
- **可选字段**：缺少字段时按约定使用默认值，不应一概视为数据错误；
- **未知字段**：对需要跨版本透传的未知字段，应保留其原始数据，避免旧版本后端丢弃新版本前端增加的信息。

### 实现难点与验证方法

| 陷阱 | 症状 | 验证 |
|---|---|---|
| 抹掉专有信息 | 保存后效果丢失 | `Extension.penpilot.*` 旁路 |
| 严格数字类型 | 前端回传 `12.0000001` 报错 | `CeNum`（底层 `int`，先 `math.Round`） |
| 未知字段被丢弃 | 新版本前端写入的字段在旧版本后端处理后丢失 | 保留未知字段 |
| ID 不稳定 | 编辑后选区跳到别处 | ID 由后端分配并保持 |
| 发 `type:'list'` 容器 | 同一 `w:numId` 的 21 段变成 21 个一级列表 | CE 侧展平成普通元素 + `listId`（见 `ListID` 注释） |
| 假设所有格式都能回写 | 号称"统一模型"却只有 docx 存得回去 | 按上文两套统一层分别记账 |

---

## 10.3 双向转换机制与幂等性保证 {#ch-10-3}

> **前置**：[10.1](#ch-10-1) · [10.2](#ch-10-2)
> **相关**：[4.9 round-trip](part03-ooxml.html#ch-4-9) · [5.5 归一化](part04-binary-office.html#ch-5-5)

### 技术问题

“读取后再写回，文件应保持不变”这一要求若采用字节级比较，
通常无法作为通用判据。因此，需要明确不同层次的等价性定义。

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

对于可重复执行的转换流程，可以进一步检验其**转换稳定性**：

```
docx → 模型 → docx → 模型 → docx
                    ↑ 第二次与第一次应当一致
```

该测试有助于发现排序不稳定、标识符随机变化以及浮点误差累积等问题。
本仓库的 `content_escape_idempotent_test.go` 就是这类测试。

### 有损转换的记账

格式归一化可能造成信息损失（[5.5](part04-binary-office.html#ch-5-5)）。工程实现需要明确损失是否可检测、如何记录，以及由哪个转换环节负责报告。

首先应区分现有实现与后续设计建议：本仓库的转换函数签名基本只有 `error`，
当前转换函数主要通过 `error` 返回执行错误，尚未建立统一的 `Loss` / `Losses` 信息通道。
**只有 docx 承诺无损**，其余格式的转换本来就被定义为一次性有损操作，
因此，当前实现并未对所有转换路径提供统一、完整的信息损失清单。

当前具有结构化告警数据的实现主要位于 **PPT 生成**路径，而非通用格式转换路径：

| 类型 | 位置 | 字段 |
|---|---|---|
| `DeckWarning` | `pptx/deck.go` | `{Slide, Slot, Code, Message}` |
| `DeckViolation` | `pptx/deck.go` | `{Slide, Slot, Kind, Limit, Actual, Message}`，`Kind` ∈ `too_long` / `too_many` / `too_many_slides` |

该告警结构具有可借鉴之处：`Code` 用于程序识别，`Message` 用于说明问题，`Limit` 与 `Actual` 则提供可比较的量化信息。
同时提供机器可识别的类型、可读说明和必要的量化数据，才能支持下游程序进行分类处理；仅返回自由文本，难以形成稳定的程序化契约。

设计信息损失报告机制时，应注意以下原则：

1. **未发生信息损失与未检测到信息损失并不等价**。空列表只能表示当前未报告损失，不能在缺少检测机制时证明转换完全无损。
2. 内容级与显示级转换保留的信息不同，其潜在损失类型也不同；
   损失范围应结合中间表示的表达能力进行判断，而不能仅依据转换代码是否完整来推断。
3. 若后续增加统一的信息损失报告机制，应先明确各转换路径的可验证范围，再为具备明确保真目标的 DOCX 回写路径建立可检验的损失判据。

### 转换契约与信息损失分类

格式转换不应只以“函数执行成功”作为完成条件。调用方还需要知道转换结果满足什么保真目标、哪些信息经过了归一化，以及哪些内容无法表达或无法确认是否保留。转换结果至少应区分三个方面：

- **执行状态**：解析、验证和写入流程是否完成；
- **保真状态**：目标格式能否表达相关源语义，本次转换是否达到约定等级；
- **损失记录**：哪些内容被丢弃、近似映射、降级处理，或因缺少解析能力而未能确认。

这三个方面不能合并为一个布尔值。转换成功只说明流程完成，不代表源文档的全部语义均已保留。

可按下表建立损失分类。分类应针对具体格式和转换路径，不应将所有未知节点视为同一种损失：

| 类别 | 含义 | 典型情况 | 建议处理 |
|---|---|---|---|
| dropped | 内容被明确丢弃 | 目标格式没有对应对象，策略选择忽略 | 记录对象类型、源位置和原因 |
| approximated | 以近似方式表达 | 复杂环绕转换为简化环绕 | 记录映射规则及可能的视觉影响 |
| unsupported | 当前实现不支持处理 | 遇到未实现的图表类型 | 保留原始部件或明确拒绝转换 |
| unverified | 无法证明是否保留 | 未识别扩展节点经过重建流程 | 标记验证缺口，不得报告为无损 |
| normalized | 表示形式发生规范化 | 单位、颜色或样式被归一化 | 只有语义等价得到验证时，才不计为实质损失 |

损失报告可采用结构化记录，例如：

~~~go
type ConversionLoss struct {
    Code       string
    Severity   string
    SourcePart string
    SourcePath string
    TargetPath string
    Message    string
}
~~~

该结构仅表示接口设计建议，并非对当前仓库已有 API 的描述。实际实现还应为代码和严重级别定义稳定枚举，避免将任意文本作为程序判断依据。若某类信息可以原样保留但尚未参与统一建模，应优先保留源数据，而不是仅生成告警后将内容丢弃。

**保真目标应由调用方明确指定。** 归档转换可能要求保留可提取文本和附件；在线预览可能只要求视觉近似；可编辑文档转换则通常需要保留段落、样式、表格和对象关系。不同目标对应不同验收判据，不能用同一组测试结果覆盖所有场景。

### 转换稳定性与误差预算

幂等性测试适用于可重复执行且目标明确的转换步骤，但并非所有跨格式转换都应满足严格的字节级幂等。对于涉及单位换算、字体替代或格式能力差异的路径，应分别观察：

1. **结构稳定性**：重复转换后，节点数量、关系拓扑及关键属性是否继续变化；
2. **数值稳定性**：尺寸、位置和字体度量是否出现逐轮累积偏差；
3. **视觉稳定性**：在固定字体和渲染环境下，页面布局是否持续漂移；
4. **损失稳定性**：同一输入重复转换时，损失类型和数量是否发生非预期变化。

数值误差应根据属性语义设置预算。页面尺寸、对象位置、字号和颜色不适合共享一个统一容差。对需要精确往返的属性，应采用可逆单位表示或保留源值；对允许近似的属性，则应在测试中记录容差及其依据。

### 实现难点与验证方法

| 陷阱 | 症状 | 验证 |
|---|---|---|
| 用字节相等做回写测试 | 天天误报 | 结构化比较 |
| 转换不幂等 | 存两次文件越来越大 | 幂等测试 |
| 未报告的信息损失 | 转换结果缺少可追溯说明 | 建立与转换路径对应的损失报告机制 |
| 浮点累积 | 反复编辑后尺寸漂移 | 定点/整数单位 |

---

## 10.4 度量单位、坐标系统与数值表示 {#ch-10-4}

> **前置**：[3.6 单位](part02-foundation.html#ch-3-6) · [10.2](#ch-10-2)
> **相关**：[11.1 流水线](part10-layout.html#ch-11-1) · [13.4 命中测试](part12-edit-product.html#ch-13-4)

### 技术问题

前后端坐标换算主要涉及以下三个因素：

1. **单位不同**（twip / EMU / pt / px）；
2. **浮点精度**（JS 是 float64，但中间经过 CSS 的 `px` 会带尾差）；
3. **缩放**（页面缩放后坐标要换算回文档坐标）。

### 单位约定

| 层 | 单位 | 理由 |
|---|---|---|
| 格式层 | 保留原始单位（twip/EMU/…） | 单位转换应在明确的模型边界内执行，并在回写时恢复目标格式要求的单位 |
| **语义层** | **pt（float64）** | 唯一统一单位 |
| 布局层 | pt | 与语义一致，避免来回换算 |
| 前端交互 | px（CSS） | 浏览器原生 |

单位转换应集中在系统边界执行，并明确转换方向：

```
twip → pt:  /20
EMU  → pt:  /12700
px   → pt:  *72/96（并按 zoom 反除）
```

### `CeNum` 的由来

前端回传的尺寸值可能包含小数。若 Go 侧直接反序列化为整数且不处理小数输入，便可能导致 JSON 解码失败。
因此，`celement` 为相关字段定义了兼容小数输入的数值类型。其底层类型为 `int`，而非 `float64`：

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

这里需要区分三个实现细节：

1. **`int` 而不是 `float64`**：下游全是 px 整数运算，存 float 只会把误差往下游传。
   容差只放在**入口**（`UnmarshalJSON` 里 `math.Round`），内部一律整数。
2. **错误信息保留在注释中**：`cannot unmarshal number 0.7407… into Go struct field ... of type int`。
   该信息用于说明这一类型设计所针对的具体反序列化问题。
3. **四舍五入是否造成信息损失取决于权威数据源**：图片尺寸的**真源**不在 CE JSON 里，而在
   `extension.penpilot.imageFormat.drawingXml`。CE 里的 `width/height` 只是显示提示。
   因此，同一属性若同时存在于语义字段和扩展数据中，必须明确其权威来源及同步规则（参见 10.1）。

这种处理方式用于适配前后端的数据类型差异，但也引入了精度约束：
字号、缩进等属性是否允许舍入，应由其精度要求决定；对于需要连续累加的坐标和尺寸，应采用明确的定点或整数单位策略，避免误差累积。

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

文档中的颜色值可能需要经过主题解析和颜色调制后，才能得到最终显示颜色。例如：

```
主题色（accent1）+ 明暗调制（lumMod 60%）→ 具体 RGB
```

只取主题色的基值，颜色就会偏亮或偏暗。

### 颜色的五种表达

| 表达 | 出处 | 处理 |
|---|---|---|
| `srgbClr val="4472C4"` | DrawingML | 按 sRGB 分量解析 |
| `sysClr val="windowText"` + `lastClr` | 系统色 | 在无法解析系统颜色时参考 `lastClr` |
| `prstClr val="red"` | 预设色名 | 查预设表 |
| `schemeClr val="accent1"` | 主题色 | 查主题 → 再应用调制 |
| `w:themeColor` + `w:themeShade/themeTint` | WordprocessingML | 十六进制调制，公式不同于 `lumMod` |

其中，`w:themeColor` 相关属性需要特别注意：`w:themeTint="99"` 不能简单解释为“亮度增加 99%”，其处理方式是
按照 OOXML 规定的通道混合规则计算颜色值；具体算法应以相应规范定义为准。
若使用了不匹配的计算规则，最终颜色可能与源文档中的显示效果不一致。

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
| 未处理 `sysClr` 的 `lastClr` | 系统颜色无法解析时可能丢失颜色信息 | 参考 `lastClr` 进行回退处理 |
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
更新某一级计数器时，还需按编号定义重置相应的更深层级计数器；遗漏该步骤可能导致新上级编号下的子级序号延续旧值。

中文特有：`chineseCounting`（一二三）、`chineseCountingThousand`、
`decimalEnclosedCircle`（①②③）。这些编号格式应按各自的 `numFmt` 类型处理，不能统一按十进制数字输出。

### 编号跨文档合并

在"把多个文档拼成一本"的场景里，两个文档的 `numId` 会冲突。
合并时应为冲突的 `abstractNum` 和 `num` 标识符重新分配编号，并同步更新相关引用，而不能仅合并定义数组。
本仓库 `docx/docs/` 里有专门的需求文档，因为这一步做错会得到
"第二章从 1 开始重新编号"或"两章编号交错"。

### 实现难点与验证方法

| 陷阱 | 症状 | 验证 |
|---|---|---|
| 深层不归零 | 编号一路涨 | 归零逻辑 |
| `numFmt` 当 decimal | 中文编号变阿拉伯数字 | numFmt 表 |
| `startOverride` 忽略 | 每节重新从 1 开始/不从 1 开始 | 读 override |
| 合并文档不重编号 | 编号交错 | 重编号 |

### 工程实现分析：CE 模型的列表结构表示

以上描述的是格式层的编号结构。转换到语义层时（[10.1](#ch-10-1)），列表容器会按前端数据契约展开为段落元素及其列表属性。若展开和还原逻辑不一致，问题可能表现为列表结构丢失，而不只是编号计数错误。

`celement/types.go` 中 `Element.ListID` 的注释记录了当前实现对这一数据契约的处理方式：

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

这一实现说明了三个值得注意的问题：

**① 跨端数据契约需要以实际接口实现为依据。**
“前端导出的数据流不包含 `type:'list'`”是根据当前前端实现（`formatElementList`）得出的结论，并非 OOXML 规范的要求。实际集成时，应同时核对外部格式规范和前后端接口契约。

**② 数据结构转换错误可能在下游表现为编号异常。**
一个 `w:numId` 带 21 段的列表，回来变成 **21 个互不相干的一级列表，每段都显示「1、」**。
出现这一现象时，问题未必来自计数器更新逻辑，也可能源于列表容器展开后，列表标识符被错误地重新分配。

**③ 往返测试应检查列表属性是否完整保留。**
导入侧如果没把展平形态折回 `TypeList`，往返一趟 `w:numPr` 会**全部丢光**
——实测是 21 条变 0 条。将测试数据和结果记录在注释中，有助于说明相关转换逻辑所保护的行为。

> 这与 [10.3 有损转换的记账](#ch-10-3) 所讨论的问题相关：列表展开会改变原有容器结构，因此导入和导出两端必须采用相互匹配的转换规则，才能在约定范围内恢复列表语义。

---

## 10.7 文档元素寻址与选择器设计 {#ch-10-7}

> **前置**：[10.2](#ch-10-2) · [13.4 命中测试](part12-edit-product.html#ch-13-4)
> **相关**：[13.5 表格编辑与交互机制](part12-edit-product.html#ch-13-5)

### 技术问题

将用户在屏幕上的点击位置映射到文档内容，需要经过两种职责不同的索引空间：

| 空间 | 单位 | 由谁维护 |
|---|---|---|
| **选择器空间**（语义） | 段落序号 / run 序号 / 字符偏移 | 语义层 |
| **hitmap 空间**（排版） | 页号 / 行号 / 矩形 | 排版层 |

这两种索引空间应分别维护，并通过明确的映射关系连接。若混用，可能出现屏幕位置与文档元素不对应的问题（参见 `penpilot-selector-index-space.md`）。

### 映射关系

```
hit test：坐标 → (页, 行, 水平位置) → 反查该行属于哪个 run 的哪段 → 语义偏移
反向：语义偏移 → 查缓存的行表 → 得到矩形 → 用于画光标/选区
```

两个方向的映射均可通过缓存提高查询效率；缓存的有效期应与其所依赖的排版结果保持一致
（[11.11 增量](part10-layout.html#ch-11-11)：排版重算时缓存要一起失效）。

### 选择器的稳定性

语义地址应优先使用稳定标识符，而不应仅依赖“第 3 个段落”一类位置序号：

```
不稳定：paragraph[3].run[1].char[5]
稳定：  para_id=1841.run_id=7.offset=5
```

序号可能因插入或删除操作发生变化。标识符可用于维持对象身份，但其稳定性取决于编辑和重建流程是否正确维护。当前实现由后端在解析时分配 ID，并在编辑过程中保持该标识符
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

1. **语义层是文档内容的权威表示，排版层是派生结果**；排版结果不应取代语义模型。
2. 当前实现包含两种统一机制：读取侧 `document.Office` 面向多种格式提供只读接口；编辑侧 `celement.Element` 目前主要用于 DOCX 路径。**可读取不代表可写入，可写入也不代表无损回写**。
3. 已纳入模型的属性使用强类型字段表示；需要保留但尚未统一建模的信息通过 `Extension.penpilot.*` 承载。其回写能力取决于相应格式的导入和导出实现。
4. 回写测试应根据目标定义选择结构化等价或渲染等价判据；对于设计为可重复执行的转换流程，应验证其稳定性。
5. 当前实现以 **pt** 作为语义层统一度量单位；`CeNum` 用于兼容前端小数输入与后端整数存储之间的差异。
6. 颜色要应用 `lumMod/lumOff` 与 `themeTint`；样式要逐属性覆盖。
7. 编号是"两级引用 + 九级层级 + 深层归零"。
8. **选择器索引与 hitmap 索引应分别维护**，语义地址应使用稳定 ID，并通过映射关系关联排版位置。

下一章开始把语义变成页面：[第十一章 文档排版引擎设计与实现](part10-layout.html)。
