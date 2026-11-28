---
title: "第一章 导读"
sub: "1"
vol: "第一卷 · 文档格式与基础原理"
vol_short: "第一卷 · 基础原理"
order: 0
book: true
date: "2026-11-27"
desc: "为什么自主实现内核、三条主线、全书的三个分类维度与体例。"
tags: ["Office", "文档引擎"]
nav_next: "/office-kernel/ch01-format-map.html"
nav_next_title: "第二章 格式分类"
level: "入门"
prereq: "无（具备基本编程能力即可）"
goals:
  - "说清为什么要在字节层自建内核，而不是调用现成 SDK"
  - "区分「能看」与「能改」两条数据流，及各自的判据"
  - "掌握全书共用的三个分类维度：解析深度、文档版式、能力层级"
---

<div class="qr-float">{% include qr.html %}</div>

# 第一章 导读

> **导航**：[总目录]({{ '/catalog.html' | relative_url }})
> **上一章**：— | **下一章**：[第二章 格式分类](ch01-format-map.html)

---

## 1.1 为什么自己实现 {#ch-1-1}

> **前置**：无。这是全书的第一句。
> **相关**：[1.3 统一的文档抽象](#ch-1-3) · [2.4 规范索引](ch01-format-map.html#ch-2-4)


![图 1-1](assets/fig-01-1-two-orders.svg)

*图 1-1　两条能力阶梯：往上走是「支持更多格式」，往右走是「同一种格式做更深」。本书只走右边*

### 问题

打开 `/docx` 文件这件事，现成方案一大堆：LibreOffice 无头模式、商业 SDK、Word COM 自动化。
为什么还要自己写一个内核？

因为那四类方案各自缺一块，而且缺的正好是**产品最需要**的那块：

| 方案 | 缺什么 | 直接后果 |
|---|---|---|
| Word COM / Office 互操作 | 必须在装了 Office 的 Windows 上跑 | 服务器、容器、Linux、VS Code 扩展全都用不了 |
| LibreOffice 无头 | 每次调用要起进程（冷启动量级为秒，随版本与文档规模变化）；版面与 Word 存在可见差异；按元素读取需再解析其输出 | 打不开就得等数秒；无法做"点一下改一个 run"。具体的耗时对比必须带测试条件（版本、文件、机器），见 [18.5 病态基线](part17-architecture-perf.html#ch-18-5) |
| 商业 SDK | 贵、黑盒、改不了、依赖运行时 | 遇到一个畸形样本只能等厂商修 |
| 只看不写（PDF 转图片） | 没有模型 | "能看"永远变不成"能改" |

四个词概括自研的理由：**确定性、可编辑、可裁剪、可回写**。

- **确定性**：在字体资源、度量实现、排版参数、渲染后端与 DPI 均受控的条件下，同一份文件应产生确定的布局结果。跨平台时不要把"一致"含混成一句话，而要分三级定义：语义一致性（同一结构、同一文本）、几何一致性（同一盒模型与行盒位置，允许极小容差）、像素级视觉一致性（同一后端、同一 DPI 才有意义）。保真度测试建立在第一、二级之上（[14.1](part13-methodology.html#ch-14-1)）。
- **可编辑**：最小编辑单位必须能落在一个 run 上（[13.1](part12-edit-product.html#ch-13-1)）；调一个黑盒库拿不到这个粒度。
- **可裁剪**：只要 docx 就只编 docx，不要拖着整个排版套件和 300 个字体。
- **可回写**：读出来的东西必须能写回去，且原厂软件能打开（[13.2](part12-edit-product.html#ch-13-2)）。

### 「能看」与「能改」的工作量差异

书中有两个贯穿全篇的判断，第一条是：

```
能看  = L0 认得 + L1 拆开 + L2 读懂 + 排版 + 绘制
能改  = 能看 + 稳定地址 + 最小编辑单位 + 只改必要 part + 透传未知节点
```

"能看"的工作量明显小于"能改"，但两者不是 6 : 4 这种可以类推的常数——**它取决于格式覆盖范围、保真要求和交互深度**。在本书的参考实现里，按代码量与开发工时统计，两条链路大约是 **六成对四成**；而"能改"这一侧的工作，又有一半花在"我凭什么知道该改哪里"上（[10.7 选择器与地址](part09-model.html#ch-10-7)）。换一个只做 docx 只读预览的项目，这个比例会完全反过来。口径与统计方式见 [18.0 演进谱系](part17-architecture-perf.html#ch-18-0)。
把文档渲染出来只完成了前半程，回写与保真验证构成后半程。

### 读取方式对写回的影响

**读得越"聪明"，写得越难。** 如果读的时候把 `w:sectPr` 归一化成自己的结构、
把未知的 `w15:*` 节点丢掉，那么这个文档就永远写不回去了。
所以 [3.4 XML 层](part02-foundation.html#ch-3-4) 的规则是"未知节点原样保留"，
[10.2 元素模型](part09-model.html#ch-10-2) 的规则是"放不下的东西进 `extension` 旁路"。

---

## 1.2 三条主线 {#ch-1-2}

> **前置**：[1.1 为什么自己实现](#ch-1-1)
> **相关**：[2.1 三种字节形态](ch01-format-map.html#ch-2-1) · [11.1 排版流水线](part10-layout.html#ch-11-1) · [12.1 Display list](part11-render.html#ch-12-1)

### 问题

一个文档引擎看起来无比庞大，其实只有三条数据流：

```
读：字节 ──L0/L1/L2──▶ 统一中间表示
排：中间表示 ──排版──▶ 几何（每个盒子的 x/y/w/h、每行的基线）
写：中间表示 ──L3──▶ 字节     （注意：不是从几何写回！）
```

第三条最容易搞错。**回写的数据源是中间表示，不是排版结果。**
排版结果是"这份文档在 96 dpi 下长什么样"，回写要的是"这份文档说了什么"。
试图从几何反推语义（比如"这个 run 之所以换行所以它有个换行符"）必然出错：
Word 打开后会重新排一次，你猜的换行就变成了真实的多余段落。

### 三条主线必须共用一套中间表示

否则会出现 N×M 的转换矩阵：N 个读入格式 × M 个输出格式。
共用一套模型后，矩阵塌缩成：

```
N 个 Reader  →  [ 统一中间表示 ]  →  M 个 Writer
                     ↑ ↓
                  排版引擎
```

一个完整的文档引擎通常要区分三层：语义模型、编辑器模型、绘制模型。三者服务不同目的，不该压成一个数据结构。本书的参考实现做了如下选择——**下面这些符号是参考实现的内部名字，第一次读可先跳过，等第十章再回来对照**：

| 角色 | 对应 | 说明 |
|---|---|---|
| 语义真源 | `docx` 包的 AST（`layout_ast.go`、`ast_bridge.go`） | OOXML 语义最完整，老格式一律向它归化（[5.5](part04-binary-office.html#ch-5-5)） |
| 前端契约 | `celement`（Canvas Editor JSON） | 浏览器编辑器要的扁平结构；`CeNum` 容忍小数（[10.4](part09-model.html#ch-10-4)） |
| 绘制中间层 | `display` 的 display list | 与设备无关的绘制指令（[12.1](part11-render.html#ch-12-1)） |
| 输出设备 | `device_*` / `pdf` writer / SVG / 位图 / HTML | 一个抽象、多个后端（[12.4](part11-render.html#ch-12-4)） |

### 一个具体例子：为什么"导出 PDF"和"导出 HTML"不是两条代码

两者都走 **模型 → 排版 → display list → 设备**。
差别只在最后一步：PDF 设备把路径写成 PDF 内容流，SVG 设备把路径写成 `<path d="...">`。
如果哪天你发现自己为某个输出格式单独写了一套排版逻辑，**那是架构在报警**。

---

## 1.3 统一的文档抽象 {#ch-1-3}

> **前置**：[1.2 三条主线](#ch-1-2)
> **相关**：[2.2 四种版式](ch01-format-map.html#ch-2-2) · [13.8 能力门禁](part12-edit-product.html#ch-13-8) · [2.5 格式识别表](ch01-format-map.html#ch-2-5)

### 问题

上层（CLI、Electron、VS Code 扩展）不应该知道"这是 docx 还是 mobi"。
于是需要一个最小接口，让所有格式都长得一样。

### 数据结构

```go
type Office interface {
    GetText(opts ...TextOption) (string, error)
    GetImages() ([]Image, error)
    GetFonts() ([]Font, error)
    GetParagraphs() ([]Paragraph, error)
    GetExt() string
    GetMime() string
    IsEncrypted() bool
    Render(opts ...RenderOption) error      // WithFormat / WithAllInOne
    ExportPDF(w io.Writer) error
    ExportHTML(dir string, opts ...HTMLOption) error // WithHTMLCode / WithHTMLMode
    GetHandlers() []string
}
```

六个能力，三种"轴"：

| 能力组 | 方法 | 谁需要 |
|---|---|---|
| 元信息 | `GetExt` `GetMime` `IsEncrypted` `GetHandlers` | 打开前的决策（能否解、用什么引擎） |
| 文本/结构 | `GetText` `GetParagraphs` `GetImages` `GetFonts` | 搜索、摘要、RAG、字体替换 |
| 渲染/导出 | `Render` `ExportPDF` `ExportHTML` | 看 |

### 三个"故意不在接口上"的能力

1. **`ExportDocx`**。它是"老格式向 OOXML 归化"的内部动作（[5.5](part04-binary-office.html#ch-5-5)），
   不是所有格式都该有。放在接口上会诱导实现者用"先转 docx 再渲染"的歪路。
2. **写回（`Save`）**。写回是**格式专属**的：docx 有 part 级透传（[13.2](part12-edit-product.html#ch-13-2)），
   PDF 只能增量追加（[6.1](part05-pdf.html#ch-6-1)），ppt 干脆不支持（[5.4](part04-binary-office.html#ch-5-4)）。
   硬塞进一个签名只会得到一堆 `ErrNotSupported`。
3. **`RenderPage(n)`**。表面看很自然，实际上"第 n 页"在 flow 版式里是排版的产物，
   在 fixed 版式里是文件的事实，两者语义不同（[2.2](ch01-format-map.html#ch-2-2)）。
   用 `Render(WithPages(...))` 比开两个方法诚实。

### 为什么 CBZ / PDG 不在这个接口的"完整实现"里

它们**没有文本层**。`GetText()` 返回空、`GetParagraphs()` 返回空，这不算错误，
但会让调用方产生"这本书是空的"的错觉。

本仓库的做法是在能力矩阵里如实标注（[2.5](ch01-format-map.html#ch-2-5)），
并让前端按 `capability.Entry` 决定显示什么按钮 ——
**而不是**让接口返回假数据。

> ⚠ 这里有个真实的典型故障：判断"能不能打开"必须用 `Openable()` 而不是 `Integrated()`
> （见 [13.8](part12-edit-product.html#ch-13-8)）。用错会导致 markdown / html / text
> 这些明明能打开的格式被判成"不支持"，界面上直接不给打开按钮。

### 实践切片：「能做到什么」必须单独成包

接口只说了"能读什么"，没说"能改什么"。后者在 `capability` 包里，
它的包注释原文如下，可以直接说明这一层的职责边界：

```go
// Package capability 是「某格式在编辑器里能做到什么」的唯一真源。
//
// 为什么单独成包：编辑器有多个入口（HTTP 层 /api/editor/*、CLI --editor、
// 前端工具条），任何一处各自判断「这格式支不支持」都会漏判，而漏判的后果是
// 「不该被改的文档被改写」。capability 只回答三个问题：
//
//  1. 这个格式属于哪种版式（流式 flow / 网格 grid / 画布 canvas / 固定页 fixed）；
//  2. 它能给到哪一档能力（fullEdit / cellEdit / objectEdit / inkAnnotation）；
//  3. 这一档能力允许哪些操作原子（Op）。
```

这段话里有三个可以直接搬走的判断：

**① "多个入口"本身就是独立的包级理由。**
不是因为"代码好看"，而是因为**判断点有三个**：HTTP 层、CLI、前端。
三处各写一遍 if-else，漏掉的那一处不会报错，会**默默放行**。
后果不是"功能缺失"，是"不该被改的文档被改写"——**方向是数据损坏，不是体验下降**。

**② 只回答三个问题，是一种自我约束。**
能力查询最容易变成"什么都知道一点"的万能包。这里划了边界：
版式 / 档位 / 操作集。别的东西（比如"这个格式有没有图片"）不进来。

**③ 服务端拒绝要给结构化原因，前端只是体验优化。**

```go
// 服务端 HTTP 层据此放行或拒绝（拒绝必须给出结构化原因，见 Rejection）；
// 前端据 /api/editor/info 下发的 tier/allowedOps 决定工具条——那是体验优化，
// 不是安全边界（见 openspec/changes/add-editor-pdf-support/design.md D11）。
```

**"前端不是安全边界"这句必须写进代码。** 前端隐藏工具条，同一个人两秒钟就能绕过
（直接发请求）；所以真正的闸在服务端，前端那层只是让用户少点几个必然失败的按钮。

还有一条容易被忽略的类型设计：

```go
// 等级是「操作集的包含关系」，不是强弱排序：cellEdit 与 objectEdit 互不包含，
// 但都严格包含于 fullEdit。下发给前端的是 allowedOps 而不是等级名，
// 前端不必自己推导「cellEdit 能不能改段落」。
```

⇒ 两个决定：
- **`Tier` 不是 `1 < 2 < 3`**。表格（grid 版式）和演示文稿（canvas 版式）各自能改的东西不同，
  硬排练序就会得出"表格比画布强"这种无意义的结论。
- **下发 `allowedOps` 而不是档位名**。让前端拿着 `cellEdit` 去推"能不能改段落"，
  等于把同一套规则在前端再实现一遍——两边终会不同步。

### 陷阱与验证

| 陷阱 | 症状 | 验证 |
|---|---|---|
| 接口越加越大 | 每加一个格式就改接口，所有实现跟着改 | 检查接口方法数；超过 12 个就该拆（读写分离） |
| `GetText` 返回 HTML 片段 | 搜索命中一堆 `<span>` | `docx/get_text_numbering_test.go` |
| 空文本被当成错误 | 图片书报"解析失败" | CBZ/PDG 的 `GetText` 应返回空 + nil |
| 用 `Integrated()` 判可打开 | markdown 不给打开按钮 | `capability` 的 `Openable()` 单测 |

---

## 本章小结

- 自研的四个理由：确定性、可编辑、可裁剪、可回写。
- "能看"与"能改"是两个量级；后者一半工作量在"凭什么知道改哪里"。
- 三条主线（读/排/写）必须共用一套中间表示；**回写不从几何反推**。
- 统一抽象要小而诚实：宁可在能力矩阵里标注"没有文本层"，也不要返回假数据。

下一章进入格式分类：[第二章 格式分类](ch01-format-map.html)。
