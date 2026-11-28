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
| 只读 `[Content_Types].xml` 不校验 | 缺登记也能读，回写才炸 | [4.9](#ch-4-9) |
| 忽略 `External` 关系 | 去包里找超链接目标，找不到 | 检查 `TargetMode` |
| strict vs transitional 命名空间混用 | 严格模式的文档元素全"未知" | 两套命名空间都要认 |

### 工程实现分析：一个真能用的 OPC 层长什么样

上面的伪码只有 5 步，但要跑在真实文档上，`docx/opc/package.go` 里多写了三件事，
每一件都对应一类真实文件：

**① 打开时不 inflate 整包。**

```go
// OpenZip 索引 ZIP 中央目录。ECMA-376 Part 2：按 part 打开；
// 仅立即 inflate [Content_Types].xml 与 *.rels，正文/媒体保持压缩直至 PartData。
func OpenZip(z *zip.Reader) (*Package, error)

// ErrPartPending：部件只有中央目录坐标，尚未从宿主 Blob 喂入。
// ECMA-376 Part 2：按 part 打开，禁止为未点开的媒体 inflate 整包。
var ErrPartPending = errors.New("opc: part not fed")
```

⇒ 打开一份 500 MB 的 pptx，`OpenZip` 只解两个小文件。
媒体真正解压发生在 `PartData` 被调用时。这不是性能优化，是**能不能打开**的问题：
一次性 inflate 会让 32 位进程直接 OOM。

**② 类型表必须容错，因为真实包里就有缺登记。**

```go
for _, v := range []string{fileName, "/" + fileName} {
    if v == "word/numbering.xml" || v == "/word/numbering.xml" {
        return "xml", defaultNumberingOverride.ContentType
    }
}
```

`word/numbering.xml` 在 `Overrides` 里查不到时，**直接返回一个内置的默认类型**，
而不是返回空串。理由很实在：有的生成器（尤其是第三方库）确实漏写这条 Override，
而编号定义文件确实存在。严格按规范它该判包损坏，按用户预期它该正常打开。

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

为什么只有 6 条就够？因为**只有会被本引擎解码的部件名**才需要映射。
不做"全集映射"是一种自觉的克制：映射表越长，越容易把内容里恰好长得像 URL 的
普通文本改掉。

---

## 4.2 DOCX 正文结构与流式解析 {#ch-4-2}

> **前置**：[4.1](#ch-4-1) · [3.4 XML 层](part02-foundation.html#ch-3-4)
> **相关**：[4.3 四张表](#ch-4-3) · [10.2 元素模型](part09-model.html#ch-10-2) · [11.5 段落布局与行框计算](part10-layout.html#ch-11-5)


![图 4-2](assets/fig-04-2-docx-body-stream.svg)

*图 4-2　`w:body` 的四种包裹形态，以及流式解码的分批粒度（表格按行批、段落按子节点批）*

### 技术问题

`w:body` 看起来就是"一堆 `w:p`"，实际上有四种"包裹层"会把人绕死：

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

还有一类**噪声节点**：`w:proofErr`（拼写检查标记）、`w:bookmarkStart/End`、
`w:commentRangeStart/End`。它们不产生内容，但**不能丢**（丢了批注就错位）。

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

**`w:sectPr` 有两个位置**：段落内（该段是本节最后一段）与 body 末尾（最后一节）。
两者都要认，否则分节信息会漏一半。

### 实现难点与验证方法

| 陷阱 | 症状 | 验证 |
|---|---|---|
| 丢弃 `w:proofErr` | 回写后拼写波浪线位置乱 | `content_run_xml_equiv_test.go` |
| 把 `w:sdt` 当未知 | 内容控件里的文字整段消失 | `ce_export_title_test.go` |
| `w:tab` 当空格 | 制表位对不齐 | `layout_page230_tab_test.go` |
| 只认 body 末尾 `sectPr` | 多节文档页码错 | `ce_sectpr_roundtrip_test.go` |
| `w:br` 与 `w:cr` 不分 | 软换行变硬换行 | `linebreak_test.go` |

### 工程实现分析：正文流为什么必须是"流"

上面的 `walk` 是递归写法，递归就要建整棵树。真实实现里没有这么写：

```go
// bodyBlockStream 按 ISO 29500-1 §18.2.2 逐个吐出 w:body 子块，不建全书 DOM。
type bodyBlockStream struct {
    dec     *xml.Decoder
    inBody  bool
    sectPr  *base.Element   // 只留节属性，正文随手吐掉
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

⇒ **"不建全书 DOM"不是抽象口号，而是两个数字（32 / 64）与一个 struct 的字段设计。**
它带来三个可验证的后果：

1. 一份 20 万段的 docx 不会在第 3 秒就把内存打满；
2. 首屏能在"只解析了前 32 行表格"时就画出来；
3. 但代价是**不能往回走**——流只能向前，所以任何"要回头改上文"的操作
   （例如把一段拆成两段并重排编号）都必须先落成块树，不能靠流本身。

这条代价在 [13.1 结构化编辑模型](part12-edit-product.html#ch-13-1) 里会再次出现。

---

## 4.3 DOCX 核心属性表及其关联关系 {#ch-4-3}

> **前置**：[4.2](#ch-4-2)
> **相关**：[10.5 样式与颜色](part09-model.html#ch-10-5) · [10.6 文档编号体系与编号解析](part09-model.html#ch-10-6) · [11.5 段落](part10-layout.html#ch-11-5)

### 技术问题

一个 run 上"到底是什么字体"，答案分散在 **四层**里，且每层都能"部分覆盖"：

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

### toggle 语义为什么致命

```
样式 A: <w:b/>           （粗体开）
直接格式: <w:b w:val="0"/> （显式关）
```

如果实现成"读 bool 值，false 就当作没设置"，那么直接格式的"关"会被样式的"开"覆盖，
结果**该细的地方粗了**。正确做法是三态：`unset / on / off`。

同理适用于 `w:i` `w:strike` `w:caps` `w:smallCaps` `w:vanish`。

### 编号空间

```
numbering.xml
 ├─ abstractNum[0]  ← 抽象的九级定义（lvlText、numFmt、start、suff）
 ├─ abstractNum[1]
 └─ num[1]  → abstractNumId=0，可覆盖 startOverride
     └─ 段落用 w:numPr/w:numId + w:ilvl 引用
```

中文文档的特殊问题：**"一、二、三" 与 "1.1.1" 混用、编号跨文档合并**
（`docx/docs/` 里就有一份"编号空间合并和中文模板"的需求文档）。
编号错位十有八九不是排版问题，而是 `numId` 指向错了 `abstractNum`。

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

块级对象的共同特点是**引用而非内联**：文档里写的是一个 `rId`，真正的字节在另一个 part。
这带来两个后果：解析要递归、回写要维护引用完整性。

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

回写时**必须同步更新两边**：换图要同时换 svg 与 png，否则 Word 显示一个、导出另一个。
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

工作表的存储是**稀疏**的：不存在的单元格就是不存在，不是空字符串。
一旦实现成二维数组，10 万行的表会瞬间吃掉几百 MB。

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

**共享字符串表是全局的**，下标从 0 开始；删掉一个字符串会让后面所有下标错位 ——
所以回写时要么追加、要么整体重建，不能就地删。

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

单元格样式**不是内联的**，是一个整数索引：

```xml
<c r="A1" s="7"><v>1</v></c>   →  styles.xml 的 cellXfs[7]
```

`cellXfs[7]` 里再分头指向 `fonts[i]`、`fills[i]`、`borders[i]`、`numFmts[i]`。
**只要动一个字体，就要么复用已有条目，要么追加新条目**，不能改别人的 `cellXfs`。

### 公式：`<f>` 与 `<v>` 必须成对

```xml
<c r="B1"><f>A1*2</f><v>4</v></c>
```

- `<f>` 是公式文本（不带 `=`）；
- `<v>` 是**上次计算结果的缓存**。不写 `<v>`，Excel 打开会显示空白直到重算；
  写了错的 `<v>`，不重算的工具会显示错值。

所以本仓库的策略是：**保留原公式与缓存值，只在用户明确改公式时重算并同时更新两者**。

共享公式与数组公式是两个额外结构：

| 类型 | 标记 | 注意 |
|---|---|---|
| 共享公式 | `t="shared" si="0"`，主单元格带 `<f>`，从属只带 `si` | 改写主单元格会波及整组 |
| 数组公式 | `<f t="array" ref="A1:A3">` | `ref` 范围不可随意改 |
| 动态数组 | `_xlfn.` 前缀 | 函数名带前缀，别当未知函数丢掉 |

### 实现难点与验证方法

| 陷阱 | 症状 | 验证 |
|---|---|---|
| 直接改 `cellXfs[i]` | 所有用该样式的单元格一起变 | 新建条目 |
| 丢 `<v>` | 打开后公式格空白 | 保留缓存 |
| 数组公式按普通公式改 | Excel 报"不能更改数组的一部分" | 检查 `t="array"` |
| `_xlfn.` 前缀被剥 | 函数变 `#NAME?` | 原样保留 |

### 工程实现分析：共享公式的"两半"结构

上一段说"主单元格带 `<f>`，从属只带 `si`"——这句话在代码里的形状是这样的：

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

这段注释里有三个判断值得单独拎出来：

**① "组的划分与序号不在这里推断"** —— 写入函数只**照抄**调用方给的 `Si` 与 `Reference`，
不做任何"我猜这一组是哪几个格"的推断。原因：共享公式组的真实来源常常是 BIFF 的
`ShrFmla` 记录（[5.3 xls 的 XF](part04-binary-office.html#ch-5-3)），推断会和原件不一致。

**② 锚点没有正文就不写。**

```go
if formula == "" {
    // 锚点没有正文就写不成合法的共享公式组，让调用方降级成普通值。
    return ErrParameterRequired
}
```

⇒ 宁可报错让上层改走"普通公式"这条路，也不生成一个"有 `@ref` 没正文"的坏组。
这种"**宁可退回简单路径，也不产出半合法结构**"的判断，是第十七章反复出现的同一条纪律。

**③ 从属格忽略传入的 `formula`。** 注释原话："跟随格在 OOXML 里只有序号，
表达式只存在锚点一处。" 如果写入函数好心把从属格的表达式也写进去，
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

**同一个功能在三种格式里各有一套实现，这一处最典型**：只实现一种，用户就会报
"有的表图片能看见，有的看不见"（对应 `penpilot-xlsx-dispimg`、`penpilot-xlsx-cell-images` 两条记忆）。

### 锚点

`drawing.xml` 里的图片位置有两种锚：

- `twoCellAnchor`：左上/右下两个单元格 → 图片随行列缩放而变形；
- `oneCellAnchor` / `absoluteAnchor`：单点 + 固定尺寸 → 不随单元格变化。

渲染时要按锚类型分别处理，否则图片会跑位。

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

一张幻灯片上"这个文本框是什么字号"，答案要走**五层**：

```
presentation.xml
  → slide1.xml
     → slideLayout2.xml
        → slideMaster1.xml
           → theme1.xml
```

每层都能"部分定义"，最终由最近的一层生效。
这是 PPT 最核心的机制，也是最容易实现成"只读 slide"的原因。

### spTree 顺序即 z 序

```xml
<p:spTree>
  <p:nvGrpSpPr/> <p:grpSpPr/>
  <p:sp>…</p:sp>     ← 先画的在下
  <p:pic>…</p:pic>
  <p:graphicFrame>…</p:graphicFrame>
</p:spTree>
```

**数组顺序 = 绘制顺序 = z 序**，不要排序，不要用 map。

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

回写是最容易"看起来成功、实际损坏"的一步。四个必须同时维护的东西：

1. **part 内容**（改了）
2. **`_rels` 关系**（新增/删除 part 时要同步）
3. **`[Content_Types].xml`**（新 part 要登记）
4. **未知节点**（必须原样透传）

漏任何一个，Word 都可能报"文件已损坏，无法打开"。

### 实现算法：最小改动写回

```
① 打开原包（不重建！）
② 只替换被修改的 part 字节
③ 若新增 part：写字节 → 追加 rel → 追加 ContentType Override
④ 若删除 part：删字节 → 删 rel → 视情况删 Override
⑤ 原样复制其余所有 part（包括 media、未识别的 XML）
⑥ 重新打包（可以用原压缩方法，不必重压全部）
```

### round-trip 的"等价"判据

**不能断言字节相等**。合法的差异至少有五种：

| 差异 | 是否可接受 |
|---|---|
| 自闭合 `<a/>` vs `<a></a>` | 可以（语义相同） |
| 属性顺序不同 | 本仓库**不允许**（有序属性） |
| 命名空间前缀不同 | 可以（但要尽量保持） |
| 缩进/换行不同 | 可以（除 `xml:space="preserve"` 区段） |
| 未使用 part 被删除 | **不可以**（有的工具依赖） |

所以测试写法是"**结构化比较**"：解析成 DOM 后逐节点比对名称/有序属性/文本，
而不是比字节。本仓库的 `catalog_both_test.go`、`pdf_fidelity_test.go` 都是这个思路。

### 实现难点与验证方法

| 陷阱 | 症状 | 验证 |
|---|---|---|
| 重建整个包 | 丢失未识别 part，体积变小 | 差异对比 part 清单 |
| 新 part 不登记类型 | Word 报损坏 | `[Content_Types]` 断言 |
| 删 rel 不删目标 | 孤儿 part（Word 容忍，但体积浪费） | 清理 + 校验 |
| 用字节比较做测试 | 天天误报 | 结构化比较 |
| 保存时重排 `w:sectPr` | 分节错乱 | 只改必要节点 |

### 工程实现分析：两份清单，四个同步点

上文说"四个必须同时维护的东西"。在代码里它们不是四个独立的 map，而是**两份视图**：

| 视图 | 真实字段 | 谁在读 |
|---|---|---|
| OPC 索引 | `d.opcPkg`（`ContentTypes` + `Parts` + `Rels`） | 打包、写回、登记类型 |
| DOM 视图 | `d.files`（`word/document.xml`、`*.rels`、`[Content_Types].xml` 各自的解析结果） | 排版、编辑、序列化 |

两份视图不会自动一致，必须**显式同步**——这就是 `docx/opc_bridge.go` 里那两个函数存在的全部理由：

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

⇒ 先改索引 → 再把索引刷进 DOM → 然后才能在 DOM 里写下 `r:id="rId7"`。
**少这一步，DOM 里就会出现一个指向不存在关系的 `r:id`**——序列化时不报错，
Word 打开时报"内容有问题"。

#### 删除部件：一个动作，三处清理

编辑器里"删除部件"这个操作，在 `cmd/editor_ooxml_mem.go` 里是这样写的：

```go
next, err := editorOoxmlMemRebuildRemove(pkg, name)
next, rels := editorOoxmlMemDropRelsTo(next, name)
next, droppedOverride := editorOoxmlMemDropContentTypeOverride(next, name)
```

三行三件事，缺一行就在包里留一个悬空引用。而每件事内部还各有一个"想清楚了才敢写"的判断：

**① 先收齐，再重拼。**

```go
// ★ 先收齐所有需要改的 .rels，再逐个重拼：下面的重拼会返回新切片，
//   边遍历边换包会读到旧 zr 之外的内容。
type relsEdit struct{ name, text string }
var edits []relsEdit
```

ZIP 是只读的，每次"改一个条目"都得**整包重拼**并返回新切片。
若边遍历旧 `zip.Reader` 边换包，后面的条目就读到已释放的底层数据上。
这类 bug 的可怕之处在于：**多数文件上不发作**（取决于条目顺序与尺寸），只在某些包上崩。

**② 改错了就不改。**

```go
if msg := editorOoxmlMemCheckXML(out); msg != "" {
    // 改错了就整条跳过：留一个悬空关系，也好过留一段坏 XML。
    continue
}
```

两种残缺必须选一个时，选**结构性可诊断的那一个**：悬空关系只是"多了一条引用"，
而坏 XML 会让整份文档打不开。

**③ `<Default>` 一律不动。**

```go
// OPC 要求每个 Override 都必须对应一个真实存在的部件；删了部件却留着 Override，
// 严格的消费者会直接判包损坏。返回 (新包, 是否有改动)。
//
// 按扩展名生效的 `<Default>` **不动**：它可能还被别的同扩展名部件用着，
// 而且多余的 Default 在规范里是合法的。
```

⇒ **Override 是"点名"，Default 是"分类"。** 点名错了必须改；分类多了不违规。
这个非对称是 OPC 设计里最容易被抹平的一条，抹平的后果是"删一张图，把别的图也删坏"。

#### 还有三条硬拒

同一个 handler 在动手前先拦掉三种部件名，每条都给了理由原话：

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

⇒ 好的错误与成功提示都在回答同一个问题：**"你做了这个之后，还有哪几处依赖于它"**。
这正是[案例 4 残留图片](postmortems.html#pm-4) 的反面教材：当时删了字节，
没删那两份点名。

---

## 本章小结

1. OPC 层只有一份：`.rels` 定位主文档 + 类型表校验。
2. docx 的难点不在"读 `w:p`"，而在**四层样式继承 + toggle 三态 + 编号两级引用**。
3. 块级对象是"引用"，不是"内联"；回写要维护引用完整性（尤其图片的 svg/png 双写）。
4. xlsx 稀疏存储、样式是索引、公式要保留缓存值；图片有三套历史机制。
5. pptx 是五层继承 + 数组即 z 序。
6. 回写的最小改动策略：**只替换改动 part，其余原样复制**；测试用结构化比较。

下一章反向而行：钻进没有 XML 的二进制 Office：[第五章](part04-binary-office.html)。
