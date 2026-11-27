---
title: "第 3 部 OOXML 家族"
sub: "3"
vol: "上卷 · 格式与解析"
order: 3
book: true
date: 2026-11-27
desc: "从 zip 包到关系网，再到段落 / run 语义。"
tags: ["Office", "文档引擎"]
nav_prev: "/office-kernel/part02-foundation.html"
nav_prev_title: "第 2 部 通用地基"
nav_next: "/office-kernel/part04-binary-office.html"
nav_next_title: "第 4 部 二进制 Office"
---

<div class="qr-float">{% include qr.html %}</div>


# 第 3 部 OOXML 家族：从包到语义

> **导航**：[总目录]({{ '/catalog.html' | relative_url }})
> **上一部**：[第 2 部 通用地基](part02-foundation.html) | **下一部**：[第 4 部 二进制 Office](part04-binary-office.html)

OOXML 是本书的**语义真源**：老格式一律向它归化（[4.5](part04-binary-office.html#ch-4-5)），
前端编辑器也以它的模型为基准（[9.1](part09-model.html#ch-9-1)）。
所以这一部是全书的重量级。

---

<a id="ch-3-1"></a>
## 3.1 OOXML 包解析最小闭环

> **前置**：[2.1 ZIP 与 OPC](part02-foundation.html#ch-2-1)
> **相关**：[3.9 关系网](#ch-3-9) · [12.2 回写](part12-edit-product.html#ch-12-2)

### 问题

docx / xlsx / pptx 三个入口的**前 30 行代码应当完全一样**。
如果不一样，说明 OPC 层没抽干净，接下来每加一个格式都要复制一遍。

### 数据结构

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

### 算法：最小闭环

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

### 陷阱与验证

| 陷阱 | 症状 | 验证 |
|---|---|---|
| 每个格式各写一套 unzip | 修一个 bug 要改三处 | 抽 `opc` 层 |
| 只读 `[Content_Types].xml` 不校验 | 缺登记也能读，回写才炸 | [3.9](#ch-3-9) |
| 忽略 `External` 关系 | 去包里找超链接目标，找不到 | 检查 `TargetMode` |
| strict vs transitional 命名空间混用 | 严格模式的文档元素全"未知" | 两套命名空间都要认 |

---

<a id="ch-3-2"></a>
## 3.2 docx：正文流

> **前置**：[3.1](#ch-3-1) · [2.4 XML 层](part02-foundation.html#ch-2-4)
> **相关**：[3.3 四张表](#ch-3-3) · [9.2 元素模型](part09-model.html#ch-9-2) · [10.5 段落布局](part10-layout.html#ch-10-5)

### 问题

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

### 数据结构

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

### 算法：正文流遍历

```
walk(body):
  for node in body.Children:
    switch node.Name:
      "w:p"   → emit paragraph(node)
      "w:tbl" → emit table(node)          // 见 3.4
      "w:sdt" → walk(node.sdtContent)     // 透传包裹层，取内层
      "w:sectPr" → 记录节属性（最后一个才是文档级）
      else → 记录到 unknown（保留原字节）
```

**`w:sectPr` 有两个位置**：段落内（该段是本节最后一段）与 body 末尾（最后一节）。
两者都要认，否则分节信息会漏一半。

### 陷阱与验证

| 陷阱 | 症状 | 验证 |
|---|---|---|
| 丢弃 `w:proofErr` | 回写后拼写波浪线位置乱 | `content_run_xml_equiv_test.go` |
| 把 `w:sdt` 当未知 | 内容控件里的文字整段消失 | `ce_export_title_test.go` |
| `w:tab` 当空格 | 制表位对不齐 | `layout_page230_tab_test.go` |
| 只认 body 末尾 `sectPr` | 多节文档页码错 | `ce_sectpr_roundtrip_test.go` |
| `w:br` 与 `w:cr` 不分 | 软换行变硬换行 | `linebreak_test.go` |

---

<a id="ch-3-3"></a>
## 3.3 docx：四张表

> **前置**：[3.2](#ch-3-2)
> **相关**：[9.5 样式与颜色](part09-model.html#ch-9-5) · [9.6 编号空间](part09-model.html#ch-9-6) · [10.5 段落](part10-layout.html#ch-10-5)

### 问题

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

### 陷阱与验证

| 陷阱 | 症状 | 验证 |
|---|---|---|
| toggle 当 bool | 该细的粗了、该有的下划线没了 | `style_onoff_pagebreak_test.go` |
| `basedOn` 不递归 | 继承样式失效 | `style_lookup_test.go` |
| 主题只读 `minorHAnsi` | 中文落回默认宋体 | `theme_resolve.go` + `catalog_*` |
| `lvlText` 里的 `%1` 不替换 | 编号显示成占位符 | `content_list_marker_test.go` |
| `suff` 忽略 | 编号与文字间距不对 | `list_marker_gap_evidence_test.go` |

---

<a id="ch-3-4"></a>
## 3.4 docx：块级对象

> **前置**：[3.2](#ch-3-2)
> **相关**：[10.6 表格布局](part10-layout.html#ch-10-6) · [10.7 浮动绕排](part10-layout.html#ch-10-7) · [10.10 页眉页脚](part10-layout.html#ch-10-10)

### 问题

块级对象的共同特点是**引用而非内联**：文档里写的是一个 `rId`，真正的字节在另一个 part。
这带来两个后果：解析要递归、回写要维护引用完整性。

### 四类对象

| 对象 | 结构 | 陷阱 |
|---|---|---|
| **表格** | `w:tbl` → `w:tblPr` / `w:tblGrid` / `w:tr` → `w:tc` | `vMerge` 的 `continue` 与 `restart` 必须配对；`gridSpan` 与 `tblGrid` 列数要一致 |
| **图片** | `w:drawing` → `a:blip r:embed="rId5"` → `word/media/*` | **递归**：图片本身可能由多个 part 组成（SVG 带 fallback png、EMF 带 alt） |
| **页眉页脚** | `w:sectPr` → `w:headerReference r:id` | 首/偶/奇三套；`titlePg` 开关决定首页是否不同 |
| **域** | `w:fldSimple` 或 `fldChar begin/separate/end` + `instrText` | `PAGE` / `NUMPAGES` 要**两遍求值**（[10.10](part10-layout.html#ch-10-10)） |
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

### 陷阱与验证

| 陷阱 | 症状 | 验证 |
|---|---|---|
| `vMerge` 只处理 `restart` | 合并单元格高度错 | `ce_table_vmerge_rowspan_test.go` |
| 页眉页脚不吃 `sectPr` | 全文用同一个页眉 | `layout_even_odd_hf_test.go` |
| 域只求一遍 | 页码显示 `{ PAGE }` | `docx/field_resolve.go` |
| `w:del` 文本算进正文 | 删除的内容又出现了 | `revision_test.go` |
| 图片只换 png | Word 里还是旧图 | `image_rid_recursion_test.go` |

---

<a id="ch-3-5"></a>
## 3.5 xlsx：三张核心 part

> **前置**：[3.1](#ch-3-1)
> **相关**：[3.6 样式与公式](#ch-3-6) · [10.12 网格世界](part10-layout.html#ch-10-12) · [12.5 表格交互](part12-edit-product.html#ch-12-5)

### 问题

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

### 陷阱与验证

| 陷阱 | 症状 | 验证 |
|---|---|---|
| 用二维数组存 | 大表 OOM | 稀疏 map |
| `t="s"` 当数字 | 单元格显示成数字 | `xlsx` 单测 |
| 合并区当成独立单元格 | 导出后多出重复值 | `penpilot-xlsx-merge-interior-lines` |
| 忽略 `dimension` | 滚动范围错 | 可忽略，自己算真实范围 |

---

<a id="ch-3-6"></a>
## 3.6 xlsx：样式与公式

> **前置**：[3.5](#ch-3-5)
> **相关**：[9.5 颜色](part09-model.html#ch-9-5) · [4.3 xls 的 XF](part04-binary-office.html#ch-4-3)

### 问题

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

### 陷阱与验证

| 陷阱 | 症状 | 验证 |
|---|---|---|
| 直接改 `cellXfs[i]` | 所有用该样式的单元格一起变 | 新建条目 |
| 丢 `<v>` | 打开后公式格空白 | 保留缓存 |
| 数组公式按普通公式改 | Excel 报"不能更改数组的一部分" | 检查 `t="array"` |
| `_xlfn.` 前缀被剥 | 函数变 `#NAME?` | 原样保留 |

---

<a id="ch-3-7"></a>
## 3.7 xlsx：绘图与图表 part

> **前置**：[3.5](#ch-3-5)
> **相关**：[3.8 pptx 继承链](#ch-3-8) · [11.1 Display list](part11-render.html#ch-11-1)

### 问题

Excel 里的"图片"有**三套历史机制**并存，同版本文件里可能同时出现三种：

| 机制 | 出现年代 | 结构 | 判据 |
|---|---|---|---|
| `drawing.xml`（标准 DrawingML） | 2007+ | `xl/drawings/drawing1.xml` + rels 指向 media | 最标准 |
| `DISPIMG` | WPS 引入 | 单元格里写 `=_xlfn.DISPIMG("ID_xxx",1)`，图片存在 `cellimages.xml` | 公式前缀 |
| `richValue` / `cellImages` | Excel 365 新图片 | `metadata.xml` + `richValueRel.xml` | 需查 `metadata` 的关系 |

**这是全书最典型的"同一个功能三套实现"案例**：只实现一种，用户就会报
"有的表图片能看见，有的看不见"（对应 `penpilot-xlsx-dispimg`、`penpilot-xlsx-cell-images` 两条记忆）。

### 锚点

`drawing.xml` 里的图片位置有两种锚：

- `twoCellAnchor`：左上/右下两个单元格 → 图片随行列缩放而变形；
- `oneCellAnchor` / `absoluteAnchor`：单点 + 固定尺寸 → 不随单元格变化。

渲染时要按锚类型分别处理，否则图片会跑位。

### 陷阱与验证

| 陷阱 | 症状 | 验证 |
|---|---|---|
| 只认 `drawing.xml` | WPS 表格图片全丢 | `xlsx` 三套都要探 |
| 锚类型不分 | 图片缩放时抖动 | 按锚类型算 |
| 图片 rId 与 drawing 不同步 | 图片显示成红叉 | [3.9](#ch-3-9) |

---

<a id="ch-3-8"></a>
## 3.8 pptx：继承链

> **前置**：[3.1](#ch-3-1)
> **相关**：[10.12 画布世界](part10-layout.html#ch-10-12) · [11.2 字形与路径](part11-render.html#ch-11-2)

### 问题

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

### 陷阱与验证

| 陷阱 | 症状 | 验证 |
|---|---|---|
| 只读 slide | 字体/配色全丢 | 五层继承 |
| 重排 spTree | z 序错乱 | 保持数组顺序 |
| 占位符只按 type 配 | 双正文框内容互换 | 同时看 `idx` |
| 忽略 `p:bg` | 幻灯片背景变白 | 背景在 master/layout 上 |

---

<a id="ch-3-9"></a>
## 3.9 OOXML 的关系网与写回

> **前置**：[3.1](#ch-3-1) · [2.4 XML 层](part02-foundation.html#ch-2-4)
> **相关**：[12.2 回写 OOXML](part12-edit-product.html#ch-12-2) · [13.1 保真度测试](part13-methodology.html#ch-13-1)

### 问题

回写是最容易"看起来成功、实际损坏"的一步。四个必须同时维护的东西：

1. **part 内容**（改了）
2. **`_rels` 关系**（新增/删除 part 时要同步）
3. **`[Content_Types].xml`**（新 part 要登记）
4. **未知节点**（必须原样透传）

漏任何一个，Word 都可能报"文件已损坏，无法打开"。

### 算法：最小改动写回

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

### 陷阱与验证

| 陷阱 | 症状 | 验证 |
|---|---|---|
| 重建整个包 | 丢失未识别 part，体积变小 | 差异对比 part 清单 |
| 新 part 不登记类型 | Word 报损坏 | `[Content_Types]` 断言 |
| 删 rel 不删目标 | 孤儿 part（Word 容忍，但体积浪费） | 清理 + 校验 |
| 用字节比较做测试 | 天天误报 | 结构化比较 |
| 保存时重排 `w:sectPr` | 分节错乱 | 只改必要节点 |

---

## 本部小结

1. OPC 层只有一份：`.rels` 定位主文档 + 类型表校验。
2. docx 的难点不在"读 `w:p`"，而在**四层样式继承 + toggle 三态 + 编号两级引用**。
3. 块级对象是"引用"，不是"内联"；回写要维护引用完整性（尤其图片的 svg/png 双写）。
4. xlsx 稀疏存储、样式是索引、公式要保留缓存值；图片有三套历史机制。
5. pptx 是五层继承 + 数组即 z 序。
6. 回写的最小改动策略：**只替换改动 part，其余原样复制**；测试用结构化比较。

下一部反向而行：钻进没有 XML 的二进制 Office：[第 4 部](part04-binary-office.html)。
