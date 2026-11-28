---
title: "第九章 结构化文本与轻量级文档格式"
sub: "9"
vol: "第二卷 · 文档格式解析"
vol_short: "第二卷 · 格式解析"
order: 8
book: true
date: "2026-11-27"
desc: "介绍 RTF、HTML、Markdown 与纯文本格式的语法结构、解析策略及不同实现之间的兼容性问题。"
tags: ["Office", "文档引擎"]
nav_prev: "/office-kernel/part07-comic-metafile.html"
nav_prev_title: "第八章 漫画文档与图形元文件格式"
nav_next: "/office-kernel/part09-model.html"
nav_next_title: "第十章 统一文档模型设计与实现"
level: "进阶"
prereq: "第三章"
goals:
  - "理解 RTF 的分组结构、控制字及解析状态管理机制"
  - "掌握 HTML 与 Markdown 的主要语法结构及解析边界"
  - "建立可测试的异常输入处理与容错判定规则"
---

<div class="qr-float">{% include qr.html %}</div>

# 第九章 结构化文本与轻量级文档格式

> **导航**：[总目录]({{ '/catalog.html' | relative_url }})
> **上一章**：[第八章 漫画文档与图形元文件格式](part07-comic-metafile.html) | **下一章**：[第十章 统一文档模型设计与实现](part09-model.html)

前述章节主要讨论文件特征识别与容器解析。本章转向文本型格式的语法分析，涉及 RTF、HTML 和 Markdown 等格式。此类格式的内容以文本形式组织，解析器可以直接依据语法规则识别其结构，无须先处理独立的二进制容器。
实际文档可能包含不符合规范或仅被部分实现支持的语法。解析器除执行规范定义的处理外，还需根据应用场景制定兼容策略，在保留错误信息的同时，尽可能提取可用内容。

---

## 9.1 RTF 文档结构与控制字解析 {#ch-9-1}

> **前置**：[3.5 编码](part02-foundation.html#ch-3-5)
> **相关**：[10.3 双向转换](part09-model.html#ch-10-3) · [11.5 段落布局与行框计算](part10-layout.html#ch-11-5)

### 技术问题

RTF 使用控制字和分组结构描述带格式的文本内容。其基本语法元素较为明确，但字符编码、代码页选择及 Unicode 回退机制需要分别处理。

```
{\rtf1\ansi\deff0
 {\fonttbl{\f0\froman Times New Roman;}}
 \f0\fs24 Hello \b world\b0\par
}
```

四类元素：

| 元素 | 形式 | 说明 |
|---|---|---|
| 控制字 | `\word` | 后面可跟数字参数 `\fs24` |
| 控制符号 | `\\` `\{` `\}` `\'hh` | `\'hh` 是**单字节字符**，按当前代码页解 |
| 组 | `{ ... }` | 组内格式生效范围 |
| 目标 | `{\*\xxx ...}` | `\*` 表示"不认识就整组跳过" |

### `\uN` 的回退机制

```
\u20320?     ← 20320 是十进制 Unicode 码点，"?" 是回退字符（给不支持 \u 的阅读器看）
```

规则：`\uN` 后面**可选**跟 1 个字符作为回退。
关键坑：**如果 N 为负，要加 65536**（因为老实现按有符号 16 位存）。

另外 `\ucN` 控制"回退字符有几个"（默认 1，中文 RTF 常见 `\uc1`），
`\upr`/`\ud` 用于"按代码页另行给出替代文本"。

### 代码页

`\ansicpg936` 表示 GBK。`\'hh` 的单字节要按当前代码页累积解码 ——
**不能一个字节一个字节地当 Latin-1**，那样一个汉字会变成两个怪字符。

### `\pict` 与对象

```
{\pict\pngblip\picw100\pich100 <十六进制数据>}
```

图片是**十六进制 ASCII**。`\wmetafile` 表示 WMF、`\pngblip` PNG、`\jpegblip` JPEG。
还有 `\object`（OLE 对象）——本仓库不支持，遇到就跳过并记录。

### 表格

`\trowd` + `\cellx` 定义行与列边界，`\cell` 结束单元格，`\row` 结束行。
**列边界是累加值**（`\cellx1000\cellx2000` 表示两列，边界在 1000 与 2000 twip），
不是每列宽度。

### 实现难点与验证方法

| 陷阱 | 症状 | 验证 |
|---|---|---|
| `\uN` 负数不加 65536 | 生僻字变乱码 | 加 65536 |
| `\'hh` 逐字节解 | 汉字变两个怪符号 | 按代码页累积 |
| `{\*` 组不整组跳 | 未知目标被当正文 | 跳过整组 |
| `\cellx` 当宽度 | 表格列越来越宽 | 累加值 |
| `\bin` 后面跟二进制 | 解析器把二进制当文本 | 读长度后跳过 |

---

## 9.2 HTML 文档结构与内容解析 {#ch-9-2}

> **前置**：[9.3 Markdown 语法结构与解析](#ch-9-3)
> **相关**：[7.1 EPUB 文件结构与内容组织](part06-ebook.html#ch-7-1) · [7.6 CHM](part06-ebook.html#ch-7-6) · [12.7 HTML 后端](part11-render.html#ch-12-7)

### 技术问题

HTML 是 CHM、EPUB、Markdown 渲染、导出六个出口的**共同落点**。
所以这一节讲的不是"写个 HTML 解析器"，而是"**怎么把 HTML 变成排版树**"。

### 容错解析的四个现实

| 现实 | 例子 | 后果 |
|---|---|---|
| 标签不闭合 | `<p>a<p>b` | 必须隐式闭合 |
| 属性无引号 | `<a href=/x>` | 必须容忍 |
| 错嵌套 | `<b><i></b></i>` | 按"最近匹配"闭合 |
| 编码声明与实际不符 | `<meta charset=utf-8>` 但内容是 GBK | 要嗅探 + 声明冲突处理 |

第一条最要命：HTML 的 `<p>` 是**隐式可闭合**的，
遇到块级开始标签就自动闭合前一个。不实现这条，一篇长文会变成一个巨型 `<p>`。

### 从 DOM 到排版树

```
块级：div p h1..h6 ul ol li table blockquote pre hr
行内：span b i u s code a br img sub sup
样式：<style> 内的 CSS（要处理选择器与特指度）
```

本仓库的做法不是"完整 CSS 引擎"，而是：

```
① 解析 HTML → DOM
② 收集 CSS 规则，按选择器特指度算出每个元素的"生效属性集合"（只支持排版相关属性）
③ 把 DOM 映射成内部块/行内模型（同 [10.2](part09-model.html#ch-10-2)）
④ 交给流式排版（[11.5](part10-layout.html#ch-11-5)）
```

**不支持的 CSS 要静默忽略，不报错** —— 这是 Web 的基本契约，也是用户预期。

### 表格的自动布局

HTML 表格默认 `auto`：列宽由内容决定。这和 docx 的 `auto` 是同一个问题
（[11.6](part10-layout.html#ch-11-6)），可以共用同一套算法。
`colspan`/`rowspan` 的处理也与 `gridSpan`/`vMerge` 同构。

### 实现难点与验证方法

| 陷阱 | 症状 | 验证 |
|---|---|---|
| 不实现 `<p>` 隐式闭合 | 全篇一个段落 | 单测 |
| 不支持 `colspan/rowspan` | 表格错位 | 与 [11.6](part10-layout.html#ch-11-6) 共用 |
| 遇到不支持的 CSS 报错 | 打开即失败 | 静默忽略 |
| `<pre>` 不保留空白 | 代码块被折叠 | `white-space: pre` |
| `<img>` 无尺寸不预留空间 | 排版抖动 | 用 width/height 预留 |

---

## 9.3 Markdown 语法结构与解析 {#ch-9-3}

> **前置**：[9.2 HTML 文档结构与内容解析](#ch-9-2)
> **相关**：[13.3 前端编辑器内核](part12-edit-product.html#ch-13-3) · [8.5 WMF 图元记录与图形解析](part07-comic-metafile.html#ch-8-5)


![图 9-3](assets/fig-09-1-md-two-pass.svg)

*图 9-3　Markdown 的两段式解析，以及「递归函数里带 `lastIndex` 的全局正则会死循环」这条坑*

### 技术问题

Markdown 只有两个难点，但每一个都能让程序**死掉**或**卡死**：

1. **块级与行内是两段式解析**，顺序不能颠倒；
2. **行内解析是递归的**，而递归 + 全局正则 = 死循环。

### 两段式

```
① 块级切分：按行切出 paragraph / heading / list / code fence / blockquote / table / hr
② 行内解析：对每个块的文本片段做 emphasis / code span / link / image / autolink
```

**不能一次完成**：块级需要"整块的行信息"（比如列表项缩进），
行内需要"块的边界"（比如代码围栏里的内容不参与行内解析）。

### 整页无响应的死循环

这是本仓库真实踩过的坑（`penpilot-markdown-module.md`）：

```js
// 错：模块级全局正则
const RE = /`[^`]*`/g;
function inline(s) {
  let m;
  while ((m = RE.exec(s))) {
    // 递归调用 inline(...) 处理内部
    // ← 内层 exec 把 RE.lastIndex 重置为 0
    // ← 外层回来再从 0 开始匹配同一个 token
    // ← 死循环，冻结整个页面
  }
}
```

正确写法：

```js
function inline(s) {
  const re = new RegExp(RE.source, 'g');   // 每次新建，lastIndex 独立
  let m;
  while ((m = re.exec(s))) { ... }
}
```

**为什么生产构建下特别难查**：它不报错，只是卡死。
dev 模式下 React 的 "Too many re-renders" 保护帮不上忙，
因为它不是渲染循环，是**纯计算死循环**。
诊断方法见 [14.2](part13-methodology.html#ch-14-2)：进度文件二分 + 每步 `1+1` 探活。

### CommonMark 的两个易错点

| 点 | 说明 |
|---|---|
| 强调的"左/右邻接"规则 | 不是"更长的星号优先"，而是看前后字符是否空白/标点 |
| 列表的懒续行 | 列表项后面的无缩进行仍属该项 |

简化实现可以覆盖 95% 的文档，但**必须知道自己在简化什么**，
并在 [9.2](#ch-9-2) 的 HTML 出口保持兼容。

### 实现难点与验证方法

| 陷阱 | 症状 | 验证 |
|---|---|---|
| 模块级全局正则递归 | 页面无响应（不报错） | 每次 `new RegExp` |
| 一次扫完块级+行内 | 代码块里的 `*` 被当强调 | 两段式 |
| 强调只看星号个数 | `**a*b**` 错 | 左右邻接规则 |
| 列表懒续行不支持 | 多段落列表项被切开 | 实现懒续行 |

### 工程实现分析：两条管线，一套语义

上面那个死循环发生在**前端**（浏览器里的 Markdown 预览）。而 Go 侧解析
Markdown 时走的是完全不同的路。`markdown/file.go` 的类型注释把这条线画得很清楚：

```go
// File is a Markdown document (.md / .markdown / .mdown).
//
// 独立管线：CommonMark/GFM（goldmark AST）→ ContentDoc → 布局/Device；
// 不再经 HTML DOM。实现 document.Office。
type File struct {
    document.Office
    src string           // original markdown source (UTF-8)
    cd  *docx.ContentDoc // 解析后的中间文档（Parse 时构建）
    ...
}
```

三个词值得单独拎出来：

**① `goldmark`**。不手写正则。这与上面那个死循环是同一条教训的两个面：
手写 Markdown 正则的复杂度不在"能不能匹配 `**粗体**`"，而在
**强调的左右邻接规则、列表懒续行、代码围栏嵌套**这些边界上。
用一个符合 spec 的解析器，等于把这些边界交给已经处理过它们的人。

**② `不再经 HTML DOM`**。这是本仓库一个明确的架构选择：
常见做法是 `Markdown → HTML → 浏览器渲染/再解析`，这里是
`Markdown → ContentDoc → 布局/Device`，**跳过了 HTML 这一跳**。

省掉这一跳换来两件事：
- 不用为"HTML 到排版树"写一套容错解析（[9.2](#ch-9-2) 那四个现实问题全部消失）；
- 表格、图片这类结构直接进 `docx.ContentDoc`，与 docx 走同一套布局代码。

代价也有：**HTML 里那些 Markdown 表达不了的东西，这里就没法支持**。这是自觉的取舍。

**③ `src string // original markdown source (UTF-8)`**。
原文**必须留着**。因为 Markdown 是有损中间格式：一旦只留 ContentDoc，
就没法做"切回源码编辑"、也没法在导出 docx 时保留原文的换行风格。
这与 [10.3 有损转换的记账](part09-model.html#ch-10-3) 是同一条纪律。

> **两条管线必须一套语义**：前端 canvas 渲染与后端 HTML 导出如果对同一个
> `**a*b**` 给出不同结果，用户就会说"预览和导出的不一样"。
> 所以仓库里有 `markdown/canvas_html_parity_test.go`（canvas token 对齐 HTML code style）
> 与 `markdown/docx_parity_test.go`（Markdown→DOCX 的 `w:docDefaults` 对齐 HTML）。
> **"对齐"这种事只有写成测试才会一直成立**。

---

## 9.4 CSV 数据格式与纯文本处理 {#ch-9-4}

> **前置**：[3.5 编码](part02-foundation.html#ch-3-5) · [2.6 嗅探](ch01-format-map.html#ch-2-6)
> **相关**：[4.5 xlsx 稀疏](part03-ooxml.html#ch-4-5) · [13.5 表格编辑与交互机制](part12-edit-product.html#ch-13-5)

### 技术问题

CSV 只有一条标准（RFC 4180），但真实 CSV 有**四种方言**，
而判定"这是不是 CSV"比解析它更难。

### 四种方言

| 分隔符 | 常见地区/场景 |
|---|---|
| `,` | 标准 |
| `;` | 欧洲（因为逗号是小数点） |
| `\t` | TSV，常叫 `.csv` |
| `|` | 老系统导出 |

引号规则：字段里有分隔符/引号/换行时用 `"` 包裹，内部 `"` 写两次 `""`。

### 嗅探：`IsCsv` 怎么做

不能只看扩展名。实用判据：

```
① 取前 N 行（比如 30 行）
② 对每种候选分隔符，统计每行的字段数
③ 若某分隔符下"字段数 ≥ 2 且各行列数一致（或高频一致）"→ 判为 CSV
④ 纯文本（无分隔符、单列）→ 不判 CSV
```

这条判据要**在 `IsMarkdown` 之后、`IsText` 之前**（[2.6](ch01-format-map.html#ch-2-6)）：
Markdown 表格也含 `|`，先判 CSV 会把 Markdown 吃掉。

### 编码

CSV 的编码问题是全书最多的：

```
UTF-8 BOM  → 明确
UTF-8 无 BOM → 需要嗅探
GBK        → 中文环境极常见
UTF-16LE   → Excel 导出的 "Unicode 文本"
```

策略：**先试 UTF-8，失败回退 GBK**，并在结果里**记录实际使用的编码**
（用户在保存时要按原编码写回，否则别人的脚本会挂）。

### 纯文本

`.txt` 的"格式"其实只有三件事：

1. **编码**（同上）；
2. **换行符**（`\r\n` / `\n` / `\r`）；
3. **是否固定宽度排版**（等宽字体、制表符有意义）。

第 3 条决定渲染方式：用等宽字体 + 保留空格（与 [9.2](#ch-9-2) 的 `<pre>` 同一处理）。

### 实现难点与验证方法

| 陷阱 | 症状 | 验证 |
|---|---|---|
| 先判 CSV 再判 Markdown | Markdown 表格变 CSV | 顺序见 [2.6](ch01-format-map.html#ch-2-6) |
| 只认 `,` | 欧洲 CSV 成一列 | 四方言嗅探 |
| GBK 当 UTF-8 | 锟斤拷 | 嗅探 + 回退 + 记录 |
| 保存时改编码 | 用户脚本读不了 | 按原编码写回 |
| 引号内换行不处理 | 一条记录变两条 | RFC 4180 状态机 |

---

## 本章小结

1. RTF：四类元素 + `\uN` 回退（负数加 65536）+ 按代码页累积解 `\'hh`。
2. HTML：**容错解析**是底线（`<p>` 隐式闭合），CSS 只做排版相关子集，不支持的静默忽略。
3. Markdown：两段式（块级 → 行内）；**递归行内正则必须每次 `new RegExp`**，否则无响应页面。
4. CSV：四种方言 + 嗅探判据 + 编码回退并记录；纯文本的三件事是编码、换行、是否等宽。

到这里"读"的部分基本齐了。下一章开始搭**全书的中枢**：[第十章 统一文档模型设计与实现](part09-model.html)。
