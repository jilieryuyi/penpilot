---
title: "第四章 OOXML 文件格式体系与解析"
sub: "4"
vol: "第二卷 · 文档格式解析"
vol_short: "第二卷 · 格式解析"
order: 3
book: true
date: "2026-11-27"
desc: "介绍 OOXML 包结构、部件关系，以及 WordprocessingML、SpreadsheetML 和 PresentationML 的主要数据组织方式。"
tags: ["Office", "文档引擎"]
nav_prev: "/office-kernel/part02-foundation.html"
nav_prev_title: "第三章 文件容器、压缩与编码基础"
nav_next: "/office-kernel/part04-binary-office.html"
nav_next_title: "第五章 Office 二进制文件格式解析"
level: "深入"
prereq: "第三章；熟悉 XML 命名空间"
goals:
  - "解析 OPC 包、内容类型声明及部件关系，理解相关元数据之间的一致性要求"
  - "掌握 WordprocessingML 正文结构、样式体系与编号机制"
  - "理解 XLSX 核心部件的组织方式及 PPTX 样式属性的继承关系"
---

<div class="qr-float">{% include qr.html %}</div>

# 第四章 OOXML 文件格式体系与解析：从包到语义

> **导航**：[总目录]({{ '/catalog.html' | relative_url }})
> **上一章**：[第三章 文件容器、压缩与编码基础](part02-foundation.html) | **下一章**：[第五章 Office 二进制文件格式解析](part04-binary-office.html)

在本书的参考实现中，OOXML 抽象语法树（AST）作为文档语义处理的主要内部表示。旧版 Office 二进制格式在解析后转换为相应的内部结构（见[5.5](part04-binary-office.html#ch-5-5)），编辑器模型也以该表示为基础（见[10.1](part09-model.html#ch-10-1)）。这一安排属于系统架构层面的选择，并非 OOXML 标准的要求；其设计依据、替代方案及实现代价将在第 10.1 节讨论。
OOXML 包结构及其关系信息同时影响文档读取和修改结果的回写，是保证格式兼容性与内容完整性的关键环节。

> **概念对照**：OOXML 包的组成及部件寻址方式见[核心概念 1](mental-models.html#mm-1)。`[Content_Types].xml` 用于声明部件类型，`_rels` 文件用于描述部件之间的关系。两类信息需要保持一致；第 4.9 节及故障案例 4（[已删除图片仍在包内](postmortems.html#pm-4)）将进一步分析相关问题。

---

## 4.1 OOXML 包结构解析流程 {#ch-4-1}

> **前置**：[3.1 ZIP 与 OPC](part02-foundation.html#ch-3-1)
> **相关**：[4.9 关系网](#ch-4-9) · [13.2 回写](part12-edit-product.html#ch-13-2)

### 技术问题

DOCX、XLSX 和 PPTX 均基于 OPC 包结构。三个格式的解析入口应复用包读取、内容类型解析和关系管理等通用逻辑；若这些步骤分别实现，将增加代码重复，并提高后续维护成本。

### 数据结构设计

```go
type Package struct {
    Zip   *zip.Reader
    Types map[string]string       // part → content type
    Rels  map[string][]Rel        // 源 part（"" 表示包级）→ 关系
    Names map[string]bool         // 全部 part 名
}
func (p *Package) MainPart() (string, error)   // 走 _rels/.rels
func (p *Package) Rel(src, typSuffix string) (string, error)
```

本仓库对应 `docx/opc_parse.go` 与 `docx/opc/`，三个格式共用。

### 实现算法：最小可用流程

```
① zip.OpenReader
② 读 [Content_Types].xml → Default(扩展名→类型) + Override(路径→类型)
③ 读 _rels/.rels → 找 /officeDocument → mainPart
④ mainPart 决定走哪条分支：
     word/document.xml → docx
     xl/workbook.xml   → xlsx
     ppt/presentation.xml → pptx
⑤ 若 mainPart 以 .bin 结尾且存在 EncryptionInfo → 加密包，先解密（2.3）
```

**第 ⑤ 步是很多人漏的**：加密的 docx 的 `[Content_Types].xml` 里可能仍写着
`application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml`，
但实际内容是被 AES 包起来的 CFB。判据要看包结构，不看扩展名。

### 实现难点与验证方法

| 陷阱 | 症状 | 验证 |
|---|---|---|
| 每个格式各写一套 unzip | 修一个 bug 要改三处 | 抽 `opc` 层 |
| 读取 `[Content_Types].xml` 后未校验声明 | 缺少类型声明的问题可能在回写或目标应用打开文件时暴露 | [4.9](#ch-4-9) |
| 忽略 `External` 关系 | 去包里找超链接目标，找不到 | 检查 `TargetMode` |
| strict vs transitional 命名空间混用 | 严格模式的文档元素全"未知" | 两套命名空间都要认 |

### 工程实现分析：一个真能用的 OPC 层长什么样

上述伪代码概括了基本流程。为适应实际文档，`docx/opc/package.go` 还处理了以下三类情况：

**① 打开时不 inflate 整包。**

```go
// OpenZip 索引 ZIP 中央目录。ECMA-376 Part 2：按 part 打开；
// 仅立即 inflate [Content_Types].xml 与 *.rels，正文/媒体保持压缩直至 PartData。
func OpenZip(z *zip.Reader) (*Package, error)

// ErrPartPending：部件只有中央目录坐标，尚未从宿主 Blob 喂入。
// ECMA-376 Part 2：按 part 打开，禁止为未点开的媒体 inflate 整包。
var ErrPartPending = errors.New("opc: part not fed")
```

因此，打开一份 500 MB 的 PPTX 时，`OpenZip` 只解压上述两个小文件，媒体数据在调用 `PartData` 时按需解压。该策略不仅影响性能，也关系到大文件能否在内存受限的 32 位进程中正常处理。

**② 类型表必须容错，因为真实包里就有缺登记。**

```go
for _, v := range []string{fileName, "/" + fileName} {
    if v == "word/numbering.xml" || v == "/word/numbering.xml" {
        return "xml", defaultNumberingOverride.ContentType
    }
}
```

当 `word/numbering.xml` 未出现在 `Overrides` 中时，实现会返回内置的默认类型，而不是空字符串。部分第三方生成工具可能遗漏该 Override，但仍生成编号定义文件。此处采用兼容性处理，使解析器能够读取这类非规范但常见的文档；回写时仍需补齐必要的类型声明。

> 这与 [4.9](#ch-4-9) 的回写纪律不矛盾：**读**可以宽容（缺登记也能读懂），
> **写**必须补齐（见 4.9 的"新增 part 要登记"）。两者是同一个问题的两面。

**③ Strict 与 Transitional 的映射是查表，不是分支。**

```go
// namespaceStrictToTransitional maps Strict OOXML namespace URIs to Transitional
// equivalents so encoding/xml can decode parts from either variant (ECMA-376).
func namespaceStrictToTransitional(content []byte) []byte
```

实现里只有 **6 条**替换（`purl.oclc.org/ooxml/...` → `schemas.openxmlformats.org/...`）：
relationships、officeDocument、chart、comments、image、spreadsheetml/main。

当前仅映射 6 类命名空间，是因为映射范围限定为本引擎实际解码的部件。对未处理的命名空间进行全面替换，可能误改 XML 内容中恰好具有相似形式的普通文本。

---

## 4.2 DOCX 正文结构与流式解析 {#ch-4-2}

> **前置**：[4.1](#ch-4-1) · [3.4 XML 层](part02-foundation.html#ch-3-4)
> **相关**：[4.3 四张表](#ch-4-3) · [10.2 元素模型](part09-model.html#ch-10-2) · [11.5 段落布局与行框计算](part10-layout.html#ch-11-5)


![图 4-2](assets/fig-04-2-docx-body-stream.svg)

*图 4-2　`w:body` 的四种包裹形态，以及流式解码的分批粒度（表格按行批、段落按子节点批）*

### 技术问题

`w:body` 并非仅由 `w:p` 段落构成，还可能包含以下块级元素及其嵌套结构：

```
w:body
 ├─ w:p                    普通段落
 ├─ w:tbl                  表格
 ├─ w:sdt                  内容控件（可包段落，也可包表格）
 ├─ w:customXml            已弃用但仍存在
 └─ w:p 里的 w:r
      ├─ w:t               文本
      ├─ w:tab / w:br      制表 / 换行
      ├─ w:drawing         图形（图片、形状、图表）
      ├─ w:fldSimple       简单域
      └─ w:instrText       复杂域指令（与 w:fldChar 三件套配合）
```

正文中还可能包含不直接生成可见内容、但具有结构意义的节点，例如 `w:proofErr`（拼写检查标记）、`w:bookmarkStart/End` 和 `w:commentRangeStart/End`。这些节点应在解析与回写过程中予以保留，否则可能导致书签或批注范围发生偏移。

### 数据结构设计

```go
type Paragraph struct {
    PPr  *ParaProps   // 对齐、缩进、行距、编号、分节
    Runs []Run
}
type Run struct {
    RPr  *RunProps    // 字体、字号、粗斜下划线、颜色、高亮
    Text string
    Kind RunKind      // Text / Tab / Break / Drawing / Field / Instr
}
```

### 实现算法：正文流遍历

```
walk(body):
  for node in body.Children:
    switch node.Name:
      "w:p"   → emit paragraph(node)
      "w:tbl" → emit table(node)          // 见 4.4
      "w:sdt" → walk(node.sdtContent)     // 透传包裹层，取内层
      "w:sectPr" → 记录节属性（最后一个才是文档级）
      else → 记录到 unknown（保留原字节）
```

**`w:sectPr` 可能出现在两个位置**：段落属性中（表示该段落结束当前节）以及 `w:body` 末尾（表示文档最后一节）。解析器需要同时处理这两种位置，避免遗漏分节属性。

### 实现难点与验证方法

| 陷阱 | 症状 | 验证 |
|---|---|---|
| 丢弃 `w:proofErr` | 回写后拼写波浪线位置乱 | `content_run_xml_equiv_test.go` |
| 把 `w:sdt` 当未知 | 内容控件里的文字整段消失 | `ce_export_title_test.go` |
| `w:tab` 当空格 | 制表位对不齐 | `layout_page230_tab_test.go` |
| 只认 body 末尾 `sectPr` | 多节文档页码错 | `ce_sectpr_roundtrip_test.go` |
| `w:br` 与 `w:cr` 不分 | 软换行变硬换行 | `linebreak_test.go` |

### 工程实现分析：正文流式处理的必要性

上述 `walk` 以递归方式遍历节点，通常需要构建较完整的树结构。实际实现采用流式解析，以控制中间数据的内存占用：

```go
// bodyBlockStream 按 ISO 29500-1 §18.2.2 逐个吐出 w:body 子块，不建全书 DOM。
type bodyBlockStream struct {
    dec     *xml.Decoder
    inBody  bool
    sectPr  *base.Element   // 保留节属性；正文节点按流式方式处理
    tblChrome *ast.Table
    ...
}
```

配套两个批次上限，注释把理由写得很直白：

```go
// ceTableRowBatch：CE Next 每次最多折这么多 w:tr（ECMA-376 17.4），避免一次攒整表 AST。
const ceTableRowBatch = 32

// xmlParaChildBatch：一次最多解码这么多 w:p 子元（ECMA-376 17.3.1 w:r），
// 避免超长段落一次 decodeXMLElement 整棵子树。
const xmlParaChildBatch = 64
```

上述设计通过批次上限和状态字段控制解析粒度，主要产生以下影响：

1. 对包含大量段落的 DOCX，可避免一次性构建完整正文树所带来的内存峰值；
2. 在满足上层渲染条件时，可在表格尚未全部解析完成前处理已读取的行；
3. 其限制是流式解析通常只能向前遍历。需要回溯或跨段落调整的编辑操作（例如拆分段落并重新计算编号）必须先将相关内容转换为可随机访问的块级结构。

这条代价在 [13.1 结构化编辑模型](part12-edit-product.html#ch-13-1) 里会再次出现。

---

## 4.3 DOCX 核心属性表及其关联关系 {#ch-4-3}

> **前置**：[4.2](#ch-4-2)
> **相关**：[10.5 样式与颜色](part09-model.html#ch-10-5) · [10.6 文档编号体系与编号解析](part09-model.html#ch-10-6) · [11.5 段落](part10-layout.html#ch-11-5)

### 技术问题

一个 run 的最终字体属性并非由单一节点决定，而是由以下四层样式信息共同确定；各层均可能只定义部分属性：

```
docDefaults（文档默认）
  → 段落样式 w:pStyle（含 basedOn 继承链）
    → 字符样式 w:rStyle
      → 直接格式 w:rPr
```

四张表各管一摊：

| part | 管什么 | 最容易错的地方 |
|---|---|---|
| `styles.xml` | 样式定义与继承链 | **toggle 语义**：`w:b val="0"` 是"关"，不是"没设置" |
| `numbering.xml` | 编号/项目符号 | `abstractNum` 与 `num` 是两级，`ilvl` 九级 |
| `theme1.xml` | 主题字体与配色 | `minorHAnsi` 与 `minorEastAsia` 是**两个**字体 |
| `settings.xml` | 兼容开关 | `doNotExpandShiftReturn`、`compatSetting` 影响断行 |

### toggle 属性的继承语义与处理要求

```
样式 A: <w:b/>           （粗体开）
直接格式: <w:b w:val="0"/> （显式关）
```

如果将属性解析为普通布尔值，并把 `false` 一律视为未设置，直接格式中的显式关闭状态就可能被上层样式覆盖。实现时应保留三种状态：`unset / on / off`。

同理适用于 `w:i` `w:strike` `w:caps` `w:smallCaps` `w:vanish`。

### 编号空间

```
numbering.xml
 ├─ abstractNum[0]  ← 抽象的九级定义（lvlText、numFmt、start、suff）
 ├─ abstractNum[1]
 └─ num[1]  → abstractNumId=0，可覆盖 startOverride
     └─ 段落用 w:numPr/w:numId + w:ilvl 引用
```

中文文档中常见的复杂情况包括中文序号与多级阿拉伯数字编号混用，以及跨文档合并时的编号空间冲突。相关需求见 `docx/docs/` 中的编号空间合并说明。编号显示异常时，应检查 `numId` 与 `abstractNum` 的引用关系，不能直接归因于排版计算。

### 实现难点与验证方法

| 陷阱 | 症状 | 验证 |
|---|---|---|
| toggle 当 bool | 该细的粗了、该有的下划线没了 | `style_onoff_pagebreak_test.go` |
| `basedOn` 不递归 | 继承样式失效 | `style_lookup_test.go` |
| 主题只读 `minorHAnsi` | 中文落回默认宋体 | `theme_resolve.go` + `catalog_*` |
| `lvlText` 里的 `%1` 不替换 | 编号显示成占位符 | `content_list_marker_test.go` |
| `suff` 忽略 | 编号与文字间距不对 | `list_marker_gap_evidence_test.go` |

---

## 4.4 DOCX 块级内容及对象解析 {#ch-4-4}

> **前置**：[4.2](#ch-4-2)
> **相关**：[11.6 表格布局算法与尺寸计算](part10-layout.html#ch-11-6) · [11.7 浮动绕排](part10-layout.html#ch-11-7) · [11.10 页眉页脚](part10-layout.html#ch-11-10)

### 技术问题

本节涉及的部分块级对象通过关系 ID 引用其他部件，实际数据存储在独立的 part 中。因此，解析时需要沿关系定位目标部件；修改或删除对象时，则必须同步维护相关引用。

### 四类对象

| 对象 | 结构 | 陷阱 |
|---|---|---|
| **表格** | `w:tbl` → `w:tblPr` / `w:tblGrid` / `w:tr` → `w:tc` | `vMerge` 的 `continue` 与 `restart` 必须配对；`gridSpan` 与 `tblGrid` 列数要一致 |
| **图片** | `w:drawing` → `a:blip r:embed="rId5"` → `word/media/*` | **递归**：图片本身可能由多个 part 组成（SVG 带 fallback png、EMF 带 alt） |
| **页眉页脚** | `w:sectPr` → `w:headerReference r:id` | 首/偶/奇三套；`titlePg` 开关决定首页是否不同 |
| **域** | `w:fldSimple` 或 `fldChar begin/separate/end` + `instrText` | `PAGE` / `NUMPAGES` 要**两遍求值**（[11.10](part10-layout.html#ch-11-10)） |
| **批注/修订** | `comments.xml` + `commentRangeStart/End`；`w:ins` / `w:del` | 范围标记不连续出现时会错位；`w:del` 里的文字不能当正文 |

### 图片的 rId 递归

```
w:drawing
 └─ a:graphicData
     └─ pic:pic
         └─ pic:blipFill
             └─ a:blip r:embed="rId5"
                 ├── 常态：rId5 → media/image1.png
                 └── 变体：rId5 → media/image1.svg
                          同时 a:extLst 里有 fallback rId6 → image1.png
```

回写时需要同步更新 SVG 与其 PNG 备用图像。若只替换其中一种资源，Word 中的显示结果与其他转换或导出工具的结果可能不一致。
本仓库对应 `docx/ce_image_sync.go` 与 `image_rid_recursion_test.go`。

### 实现难点与验证方法

| 陷阱 | 症状 | 验证 |
|---|---|---|
| `vMerge` 只处理 `restart` | 合并单元格高度错 | `ce_table_vmerge_rowspan_test.go` |
| 页眉页脚不吃 `sectPr` | 全文用同一个页眉 | `layout_even_odd_hf_test.go` |
| 域只求一遍 | 页码显示 `{ PAGE }` | `docx/field_resolve.go` |
| `w:del` 文本算进正文 | 删除的内容又出现了 | `revision_test.go` |
| 图片只换 png | Word 里还是旧图 | `image_rid_recursion_test.go` |

---

## 4.5 XLSX 核心部件与工作簿结构 {#ch-4-5}

> **前置**：[4.1](#ch-4-1)
> **相关**：[4.6 样式与公式](#ch-4-6) · [11.12 网格版式](part10-layout.html#ch-11-12) · [13.5 表格编辑与交互机制](part12-edit-product.html#ch-13-5)


![图 4-5](assets/fig-04-5-xlsx-sparse.svg)

*图 4-5　稀疏工作表：只有出现过的单元格才落盘；共享字符串表只追加，所以文本要按索引取*

### 技术问题

XLSX 工作表采用稀疏存储方式：文件中只记录实际存在的单元格，未出现的单元格不等同于值为空字符串。若在内存中无条件构建完整二维数组，大规模工作表会产生较高的内存开销。

```xml
<sheetData>
  <row r="1"><c r="A1" t="s"><v>0</v></c></row>
  <row r="5000"><c r="C5000"><v>3.14</v></c></row>
</sheetData>
```

### 三种单元格值

| `t` | 含义 | `<v>` 里是什么 |
|---|---|---|
| 缺省 | 数字 | 数字字面量 |
| `s` | 共享字符串 | `sharedStrings.xml` 的索引 |
| `str` | 公式字符串结果 | 字符串 |
| `inlineStr` | 内联字符串 | `<is><t>…</t></is>` |
| `b` | 布尔 | `0` / `1` |
| `e` | 错误 | `#DIV/0!` 等 |

**共享字符串表由工作簿内多个单元格共同引用**，索引从 0 开始。删除某个条目会影响后续索引，因此回写时应采用追加条目或整体重建并同步更新引用的方式，不宜直接删除中间条目。

### 实现难点与验证方法

| 陷阱 | 症状 | 验证 |
|---|---|---|
| 用二维数组存 | 大表 OOM | 稀疏 map |
| `t="s"` 当数字 | 单元格显示成数字 | `xlsx` 单测 |
| 合并区当成独立单元格 | 导出后多出重复值 | `penpilot-xlsx-merge-interior-lines` |
| 忽略 `dimension` | 滚动范围错 | 可忽略，自己算真实范围 |

---

## 4.6 XLSX 样式系统与公式计算 {#ch-4-6}

> **前置**：[4.5](#ch-4-5)
> **相关**：[10.5 颜色](part09-model.html#ch-10-5) · [5.3 xls 的 XF](part04-binary-office.html#ch-5-3)

### 技术问题

单元格通过整数索引引用样式定义，而不是在单元格节点中内联保存完整样式：

```xml
<c r="A1" s="7"><v>1</v></c>   →  styles.xml 的 cellXfs[7]
```

`cellXfs[7]` 里再分头指向 `fonts[i]`、`fills[i]`、`borders[i]`、`numFmts[i]`。
修改字体属性时，应复用兼容的现有样式条目，或创建新的样式条目；直接修改被多个单元格引用的 `cellXfs` 项会同时影响这些单元格。

### 公式及其缓存计算结果

```xml
<c r="B1"><f>A1*2</f><v>4</v></c>
```

- `<f>` 是公式文本（不带 `=`）；
- `<v>` 用于保存公式的缓存计算结果。该元素可以缺省；若文件未提供缓存值，未执行公式重算的读取工具可能无法显示计算结果。若缓存值与公式不一致，不执行重算的工具则可能显示旧值或错误值。

因此，本项目默认保留原公式及其已有缓存结果；只有在用户明确修改公式且计算引擎能够处理该公式时，才重新计算并更新缓存值。对于暂不支持的公式，应避免生成看似有效但实际不准确的缓存结果。

共享公式与数组公式是两个额外结构：

| 类型 | 标记 | 注意 |
|---|---|---|
| 共享公式 | `t="shared" si="0"`，主单元格带 `<f>`，从属只带 `si` | 改写主单元格会波及整组 |
| 数组公式 | `<f t="array" ref="A1:A3">` | `ref` 范围不可随意改 |
| 动态数组 | `_xlfn.` 前缀 | 函数名带前缀，别当未知函数丢掉 |

### 实现难点与验证方法

| 陷阱 | 症状 | 验证 |
|---|---|---|
| 直接修改 `cellXfs[i]` | 所有用该样式的单元格一起变 | 新建条目 |
| 无故丢弃已有 `<v>` | 依赖缓存值的读取工具可能无法显示结果 | 保留原缓存；公式变更后按能力重新计算 |
| 数组公式按普通公式改 | Excel 报"不能更改数组的一部分" | 检查 `t="array"` |
| `_xlfn.` 前缀被剥 | 函数变 `#NAME?` | 原样保留 |

### 工程实现分析：共享公式的锚点与从属单元格

前文说明，主单元格包含 `<f>`，从属单元格仅包含 `si`。对应的数据结构如下：

```go
// SharedFormulaOptions 描述共享公式组里的一个单元格（ECMA-376 18.3.1.40 的
// <f @t="shared"> / @ref / @si）。
//
// 共享公式把一条表达式拆成两半：锚点的 <f> 带覆盖范围 @ref 与表达式正文，组内
// 其余单元格只写序号 @si 且没有正文。组的划分与序号**不在这里推断** —— BIFF 的
// ShrFmla 记录（MS-XLS 2.5.198.141）已经把范围和顺序给定，调用方照原样传进来。
type SharedFormulaOptions struct {
    Si        int    // 组序号，写进 @si
    Reference string // 组的 A1 范围，只在锚点上有意义（写进 @ref）
    Anchor    bool   // true = 本格是锚点，写正文与 @ref
    AlwaysCalc bool  // true = 写 ca="1"
}
```

这段注释体现了三个需要关注的实现约束：

**① "组的划分与序号不在这里推断"** —— 写入函数只**照抄**调用方给的 `Si` 与 `Reference`，
不根据单元格内容推断公式组的成员范围。原因：共享公式组的真实来源常常是 BIFF 的
`ShrFmla` 记录（[5.3 xls 的 XF](part04-binary-office.html#ch-5-3)），推断会和原件不一致。

**② 锚点没有正文就不写。**

```go
if formula == "" {
    // 锚点没有正文就写不成合法的共享公式组，让调用方降级成普通值。
    return ErrParameterRequired
}
```

因此，锚点缺少公式正文时，应返回错误并由上层决定是否改用普通公式表示，不应生成缺少必要内容的共享公式结构。这体现了实现中的一项基本原则：**优先采用可验证的简单表示，避免生成不完整或不符合规范的结构**。

**③ 从属单元格不写入传入的 `formula`。** 注释原话："跟随格在 OOXML 里只有序号，
表达式只存在锚点一处。" 如果写入函数同时将表达式写入从属单元格，
Excel 会认为这个组不一致，重算时整组报错。

---

## 4.7 XLSX 绘图对象与图表结构 {#ch-4-7}

> **前置**：[4.5](#ch-4-5)
> **相关**：[4.8 pptx 继承链](#ch-4-8) · [12.1 显示列表及其指令模型](part11-render.html#ch-12-1)

### 技术问题

Excel 里的"图片"有**三套历史机制**并存，同版本文件里可能同时出现三种：

| 机制 | 出现年代 | 结构 | 判据 |
|---|---|---|---|
| `drawing.xml`（标准 DrawingML） | 2007+ | `xl/drawings/drawing1.xml` + rels 指向 media | 最标准 |
| `DISPIMG` | WPS 引入 | 单元格里写 `=_xlfn.DISPIMG("ID_xxx",1)`，图片存在 `cellimages.xml` | 公式前缀 |
| `richValue` / `cellImages` | Excel 365 新图片 | `metadata.xml` + `richValueRel.xml` | 需查 `metadata` 的关系 |

这三种机制在文件结构和资源引用方式上均有差异。若解析器只支持其中一种，便可能出现部分工作簿中的图片无法显示的问题（参见 `penpilot-xlsx-dispimg` 与 `penpilot-xlsx-cell-images` 相关记录）。

### 锚点

`drawing.xml` 里的图片位置有两种锚：

- `twoCellAnchor`：由起止两个锚点确定位置和范围；默认情况下，对应行列尺寸变化会影响对象大小，具体行为还受 `editAs` 属性影响；
- `oneCellAnchor`：以单个单元格锚定位置，并由显式尺寸确定对象大小；
- `absoluteAnchor`：使用绝对坐标和显式尺寸定位，不依赖单元格锚点。

渲染时应结合锚点类型及 `editAs` 属性确定对象的位置和尺寸，不能仅根据锚点数量推断其缩放行为。

### 实现难点与验证方法

| 陷阱 | 症状 | 验证 |
|---|---|---|
| 只认 `drawing.xml` | WPS 表格图片全丢 | `xlsx` 三套都要探 |
| 锚类型不分 | 图片缩放时抖动 | 按锚类型算 |
| 图片 rId 与 drawing 不同步 | 图片显示成红叉 | [4.9](#ch-4-9) |

---

## 4.8 PPTX 样式继承与属性解析 {#ch-4-8}

> **前置**：[4.1](#ch-4-1)
> **相关**：[11.12 画布版式](part10-layout.html#ch-11-12) · [12.2 字形与路径](part11-render.html#ch-12-2)

### 技术问题

幻灯片中文本框的最终字号可能由五层结构共同决定：

```
presentation.xml
  → slide1.xml
     → slideLayout2.xml
        → slideMaster1.xml
           → theme1.xml
```

各层可以分别定义部分属性，最终值需要按照相应的继承规则解析。若忽略布局、母版和主题层级，便无法完整还原文本框的字体与格式属性。

### spTree 顺序即 z 序

```xml
<p:spTree>
  <p:nvGrpSpPr/> <p:grpSpPr/>
  <p:sp>…</p:sp>     ← 先画的在下
  <p:pic>…</p:pic>
  <p:graphicFrame>…</p:graphicFrame>
</p:spTree>
```

`spTree` 中元素的顺序决定绘制顺序及 z 序。解析与回写时应保留该顺序，不应使用会丢失顺序语义的数据结构。

### 占位符

```
slide 上 <p:ph type="title"/>  →  layout 上同名 ph  →  master 上同名 ph
```

`idx` 与 `type` 两个键都要匹配；只匹配 `type` 会在"两个正文占位符"时错配。

### 实现难点与验证方法

| 陷阱 | 症状 | 验证 |
|---|---|---|
| 只读 slide | 字体/配色全丢 | 五层继承 |
| 重排 spTree | z 序错乱 | 保持数组顺序 |
| 占位符只按 type 配 | 双正文框内容互换 | 同时看 `idx` |
| 忽略 `p:bg` | 幻灯片背景变白 | 背景在 master/layout 上 |

---

## 4.9 OOXML 部件关系管理与文档回写 {#ch-4-9}

> **前置**：[4.1](#ch-4-1) · [3.4 XML 层](part02-foundation.html#ch-3-4)
> **相关**：[13.2 OOXML 文档修改与回写](part12-edit-product.html#ch-13-2) · [14.1 文档保真度测试方法](part13-methodology.html#ch-14-1)

### 技术问题

回写过程需要同时维护以下四类信息，以确保包结构与引用关系完整：

1. **part 内容**（改了）
2. **`_rels` 关系**（新增/删除 part 时要同步）
3. **`[Content_Types].xml`**（新 part 要登记）
4. **未知节点**（在不理解其语义时应保留其内容与结构；若无法安全保留，须明确报告保真度损失）

其中任一项处理不当，都可能导致 Word 无法正常打开生成的文件。对于未知 XML 节点，保留其语义内容不等于要求序列化后的字节、属性排列或命名空间前缀完全不变。

### 实现算法：最小改动写回

```
① 打开原包（不重建！）
② 只替换被修改的 part 字节
③ 若新增 part：写入字节 → 追加 rel → 确保 `[Content_Types].xml` 中存在适用的类型声明（必要时新增 `Default` 或 `Override`）
④ 若删除 part：删字节 → 删 rel → 视情况删 Override
⑤ 保留其余所有未修改 part（包括 media）；对需要重新序列化的未知 XML，应尽可能保留节点、属性和值
⑥ 重新打包（可以用原压缩方法，不必重压全部）
```

### round-trip 的"等价"判据

往返处理后的文件不宜直接以字节完全相等作为判据。以下差异在满足相应条件时可以接受：

| 差异 | 是否可接受 |
|---|---|
| 自闭合 `<a/>` vs `<a></a>` | 可以（语义相同） |
| 属性顺序不同 | 可以；XML 属性顺序不具有语义意义 |
| 命名空间前缀不同 | 可以（但要尽量保持） |
| 缩进/换行不同 | 可以（除 `xml:space="preserve"` 区段） |
| 未使用 part 被删除 | **不可以**（有的工具依赖） |

所以测试写法是"**结构化比较**"：解析成 DOM 后逐节点比对名称/有序属性/文本，
而不是比字节。比较 XML 时不应把属性排列顺序作为语义差异；本仓库的 `catalog_both_test.go`、`pdf_fidelity_test.go` 应分别按其实际比较对象解释，不能据此推导 XML 属性有序。

### 实现难点与验证方法

| 陷阱 | 症状 | 验证 |
|---|---|---|
| 重建整个包 | 丢失未识别 part，体积变小 | 差异对比 part 清单 |
| 新 part 不登记类型 | Word 报损坏 | `[Content_Types]` 断言 |
| 删 rel 不删目标 | 孤儿 part（Word 容忍，但体积浪费） | 清理 + 校验 |
| 用字节比较做测试 | 天天误报 | 结构化比较 |
| 保存时重排 `w:sectPr` | 分节错乱 | 只改必要节点 |

### 工程实现分析：OPC 索引与 DOM 视图的同步

前文列出的四类信息在实现中并非由四个独立映射表分别维护，而是组织为两份相互关联的视图：

| 视图 | 真实字段 | 谁在读 |
|---|---|---|
| OPC 索引 | `d.opcPkg`（`ContentTypes` + `Parts` + `Rels`） | 打包、写回、登记类型 |
| DOM 视图 | `d.files`（`word/document.xml`、`*.rels`、`[Content_Types].xml` 各自的解析结果） | 排版、编辑、序列化 |

两份视图之间不会自动保持一致，因此需要显式同步。`docx/opc_bridge.go` 中的两个函数用于完成这一操作：

```go
// syncOPCRelationships copies a .rels part from the OPC index into d.files.
func (d *File) syncOPCRelationships(relsPath string) error

// syncOPCContentTypes copies [Content_Types].xml from the OPC index into d.files.
func (d *File) syncOPCContentTypes() error
```

典型调用链（`docx/ce_hooks.go` 里加超链接）：

```go
rid, err := rm.AddExternal("word/document.xml", opc.RelTypeHyperlink, url)
if err != nil { return nil, err }
if err := d.syncOPCRelationships("word/_rels/document.xml.rels"); err != nil {
    return nil, err
}
```

正确顺序是先更新 OPC 索引，再将关系信息同步至 DOM，最后在 DOM 中写入 `r:id="rId7"`。若遗漏同步步骤，DOM 中就可能出现指向不存在关系的 ID。此类错误未必会在序列化阶段暴露，但可能导致 Word 在打开文件时报告内容异常。

#### 删除部件时的关联清理

`cmd/editor_ooxml_mem.go` 中的部件删除操作按以下步骤执行：

```go
next, err := editorOoxmlMemRebuildRemove(pkg, name)
next, rels := editorOoxmlMemDropRelsTo(next, name)
next, droppedOverride := editorOoxmlMemDropContentTypeOverride(next, name)
```

三行三件事，缺一行就在包里留一个悬空引用。而每件事内部还各有一个"想清楚了才敢写"的判断：

**① 收集待修改关系，再重建归档。**

```go
// ★ 先收齐所有需要改的 .rels，再逐个重拼：下面的重拼会返回新切片，
//   边遍历边换包会读到旧 zr 之外的内容。
type relsEdit struct{ name, text string }
var edits []relsEdit
```

Go 标准库中的 `zip.Reader` 用于读取归档内容，并不提供原位修改条目的能力。实现通常需要重新构建归档。若在遍历旧 `zip.Reader` 的过程中替换底层数据，后续读取可能访问失效的数据区域。该问题可能受条目顺序和数据大小影响，因此需要通过明确的数据生命周期管理避免。

**② 修改结果未通过校验时不写入。**

```go
if msg := editorOoxmlMemCheckXML(out); msg != "" {
    // 改错了就整条跳过：留一个悬空关系，也好过留一段坏 XML。
    continue
}
```

在这段实现所处理的异常场景中，如果无法安全完成 XML 修改，应避免写入格式错误的 XML，并保留可诊断的关系状态。具体取舍仍需结合调用方的错误处理策略，不能将悬空关系视为普遍可接受的结果。

**③ 删除部件时保留仍然有效的 `<Default>` 声明。**

```go
// OPC 要求每个 Override 都必须对应一个真实存在的部件；删了部件却留着 Override，
// 严格的消费者会直接判包损坏。返回 (新包, 是否有改动)。
//
// 按扩展名生效的 `<Default>` **不动**：它可能还被别的同扩展名部件用着，
// 而且多余的 Default 在规范里是合法的。
```

可以将两者区分为：`Override` 针对具体部件声明内容类型，`Default` 则按文件扩展名声明默认类型。删除部件时，应移除不再适用的 `Override`；`Default` 可能仍被其他同扩展名部件使用，不能仅因某个部件被删除而一并移除。

#### 不允许删除的关键部件

同一处理函数在执行删除前，会拒绝删除以下三类关键部件：

```go
case "[content_types].xml":
    http.Error(w, "不能删 [Content_Types].xml：OPC 必需的骨架部件，删了整份文档就打不开了", ...)
case "_rels/.rels":
    http.Error(w, "不能删 _rels/.rels：包根关系，删了整份文档就打不开了", ...)
}
if main := editorOoxmlMemPickMain(editorOoxmlMemFormatOf(sess), parts); strings.EqualFold(main, name) {
    http.Error(w, fmt.Sprintf("不能删主部件 %s：它就是这份文档本身（要换内容请用「替换部件内容…」）", main), ...)
}
```

最后返回给用户的提示也把"清理了什么"写清楚：

> 已把这个部件从内存包里删掉……同时清掉了 `[Content_Types].xml` 里对应的 `<Override>`；
> 这些 `.rels` 里指向它的 `<Relationship>`：……，**否则包里会留下悬空引用（Word 会报「内容有问题」）**。

错误信息和操作结果提示应明确列出受影响的关联部件及实际清理范围。[案例 4：残留图片](postmortems.html#pm-4) 展示了仅删除资源数据、未同步清理相关声明和关系所造成的问题。

---

## 本章小结

1. OPC 包通过根关系部件定位主文档，并依据内容类型表校验部件类型。
2. DOCX 解析的关键不只是读取 `w:p`，还包括**四层样式继承、toggle 属性的三态语义及编号的两级引用关系**。
3. 块级对象是"引用"，不是"内联"；回写要维护引用完整性（尤其图片的 svg/png 双写）。
4. xlsx 稀疏存储、样式是索引、公式要保留缓存值；图片有三套历史机制。
5. pptx 是五层继承 + 数组即 z 序。
6. 回写的最小改动策略：**只替换改动 part，其余原样复制**；测试用结构化比较。

下一章将转向不以 XML 为主要存储形式的 Office 二进制格式：[第五章](part04-binary-office.html)。
