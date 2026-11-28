---
title: "第十八章 文档处理引擎的架构演进与性能优化"
sub: "18"
vol: "第六卷 · 系统架构与性能优化"
vol_short: "第六卷 · 架构与性能优化"
order: 17
book: true
date: "2026-11-27"
desc: "复盘卷：运行形态、大文档流水线、增量重算与四场性能战役。"
tags: ["Office", "文档引擎"]
nav_prev: "/office-kernel/part16-sandbox-diff.html"
nav_prev_title: "第十七章 文档事务管理、差异比较与人机协作"
nav_next: "/office-kernel/appendix.html"
nav_next_title: "附录 A—F：术语、规范与技术索引"
level: "深入"
prereq: "第十一章、第十三章"
goals:
  - "复原运行形态的四次迁移及其触发条件"
  - "处理大文档的流式与内存预算"
  - "用可复现的 A/B 说明每一次优化与回滚"
---

<div class="qr-float">{% include qr.html %}</div>

# 第十八章 文档处理引擎的架构演进与性能优化

> **导航**：[总目录]({{ '/catalog.html' | relative_url }})
> **上一章**：[第十七章 文档事务管理、差异比较与人机协作](part16-sandbox-diff.html)　|　**下一章**：[附录](appendix.html)

---

前面的章节说明这套实现的结构，本章说明它是如何演变成现在的结构：从留存的入口、注释与性能报告，复原每一次结构调整的触发条件。

两者的差别很明显。一份设计文档能说明内核分三层，
但不会告诉你三层最初是挤在一起的、后来被一次 4 GiB 的 OOM 撞开的。
同样，任何教科书都会说"要增量重排"，
但不会说"增量重排的失效默认值恰好是一个合法值，于是它静默失效了三个月"。

这一章有六个来源，全部是仓库里的原始档案：

| 档案 | 记录了什么 |
|---|---|
| [`LARGE_DOCX_STREAM_ARCHITECTURE.md`](../../LARGE_DOCX_STREAM_ARCHITECTURE.md) | **WASM 时代**的完整架构（主线程 / WASM Worker / Go WASM 三层）与内存约束 |
| [`editor/README.md`](../../editor/README.md) | **服务端时代**的架构宣告："前端已无 WASM 运行时" |
| `docx_perf_report.md` · `office_perf_report.md` · `xlsx_formula_perf_report.md` · `pdf_perf_report.md` | 四场可复现的性能战役，含 pprof 证据与 A/B 表 |
| `ast/dirty.go` · `edit/dirty.go` | 增量重算的**真实**失效表，注释里记着故障现场 |
| [`capability/format.go`](../../capability/format.go) | **十二段能力的化石层**：四种版式、四档能力、三种打开通路压在同一张表里 |
| `cmd/debug.go` · `cmd/open.go` · `examples/wasm/` | 每一代运行形态的入口，大多还在服役（[18.0](#ch-18-0) 逐个看） |

>  **核心概念**：一栋楼的三次改建。
> 第一次把地下室做成仓库（WASM 塞进浏览器），第二次把仓库搬到隔壁厂房（服务端），
> 第三次才开始给每个房间装独立电闸（增量失效）。
> 每次改建都不是"因为新技术更好"，而是"**旧的撑不住了，而且撑不住的位置很具体**"。
> 详见 [模型 2：四种房子](mental-models.html#mm-2)。

---

## 18.0 系统架构演进与功能能力的依赖关系 {#ch-18-0}

> **相关**：[18.1 三代运行形态](#ch-18-1) · [18.2 大文档 cliff](#ch-18-2) · [模型 2：四种房子](mental-models.html#mm-2)


![图 18-0](assets/fig-18-0-genealogy.svg)

*图 18-0　十五段演进谱系：每一段都是被上一段的失败逼出来的，顺序不是设计出来的*

### 技术问题

这一章开头说过：这份内核不是设计出来的，是被推着走出来的。
把十五段摊开看，会发现它们其实是**两条互相独立的轴**：

- **能力轴**（能读什么 → 能不能改）：docx → pdf → xlsx → xls 格式 → 写 → 编辑 → AI；
- **运行形态轴**（谁在算）：服务端静态渲染 → 纯前端 JS → WASM → 服务端 Go + 指令回放 → **借给别人的壳**。

最后那个形态值得单独标出来：前十二段里，用户要么用我们的 UI（桌面壳 / `--editor`），
要么拿一份 HTML 走（`--cmd=open`）；第十三段之后，用户用的是**别人的 UI**
（DeepSeek Harness、VS Code），我们的内核只是被挂进去的一个后端。
这一步把"架构"的边界条件整个换了：不再是"我的进程怎么算"，而是"别人的进程怎么起我、怎么问我、怎么知道我改过了"。

每次改版都是这两条轴上的一个交叉点。而**触发改版的从来不是"新技术可用"，是"某个具体指标垮了"** ——
这也是为什么本节每一行都要写出"结束它的判据"：如果写不出那个判据，那次改版就只是一次重写。

### 数据结构设计：十五段谱系

| # | 阶段 | 那一刻的诉求 | 结束它的判据 | 现役遗迹（可查） |
|---|---|---|---|---|
| 1 | 只读 docx | 把 Word 文档读出来、画出页面 | 用户拿 PDF 来问"为什么打不开" | `capability/format.go` docx 行自称"流式版式的参考引擎（CE 可编辑模型 + OOXML 写回）" |
| 2 | + PDF | 固定页也要能看 | PDF 没有正文模型 ⇒ 一个"页"里没有段落可选中 | `capability/format.go` 的 `WorldFixed` + `TierInkAnnotation` 两值 |
| 3 | + XLSX | 网格也是文档 | 网格的"页"由工作表与滚动决定，不是排版分页 | `render/html_export.go:29` `SinglePage bool // disables virtual scrolling (used by xlsx: tabbed sheet view)` |
| 4 | + 老格式（doc/xls/ppt） | 存量文件太多，不能只支持新格式 | 每种老格式单写一套引擎 = 工作量随格式数量成倍增长 | `capability/format.go` xls 行原话："打开时先转 OOXML 工作簿，再走 xlsx 的网格引擎" |
| 5 | + 写能力 | 只读不够，要能存 | 读是单向、写是双向 ⇒ 立刻撞上"原格式写不回去"（`.doc` / `.ppt` / `.mobi` / `.chm` 只能另存 `.docx`） | `capability/format.go` 里那些 `Note` 的句式："写回产出 .docx（仓库没有 XXX 序列化器）" |
| 6 | `--debug` 对拍 WPS | "看起来对"不够，要能量出差异 | 没人说得清"这一页差在哪" ⇒ 修渲染全靠肉眼 | `cmd/debug.go:28` 注释；`wpsCompareSupported`；`wpsXLSXExportRev = "xlsx-snap-v8"` |
| 7 | `--cmd=open` 服务端渲染 HTML（view） | 要给别人看，对方不装客户端 | 静态 HTML 只能看不能改；大文档全量转 HTML 慢 | `cmd/open.go:19` + `render/html_*.go` 共 15 个文件 |
| 8 | 纯前端 JS 解析 | 不想装服务端，全部在浏览器里做 | **性能不行 + 前后端渲染不一致** | 已全部删除；只剩"缺席"可查（`ui/package.json` 无任何解析库） |
| 9 | WASM | 把 Go 内核**原样**搬进浏览器，避免两份实现 | **性能还是不行**（4 GiB 墙 / SAB 需 COI / 无 sysfont），且同协议仍是两份实现 | `examples/wasm/main.go`（`syscall/js`）；`LARGE_DOCX_STREAM_ARCHITECTURE.md` |
| 10 | `--editor`：服务端 Go 排版 + LDL2 回放 | 把"算"搬回服务端，但交互必须留在浏览器 | ——（这一代还在服役） | `editor/README.md:5-7` |
| 11 | 补齐编辑能力 | 从"能看"到"能改" | 四种版式不能用同一档能力，一套工具条服务不了四种文档 | `capability/capability.go:23` 的 `Tier` 四档 |
| 12 | AI 编辑（模型在文档里） | 让模型直接改文档 | 模型不能直接改文件 ⇒ 必须夹一层工具与回执 | `cmd/editor_ai_tool_*.go`（**143 个文件**，工具表 138 条）；`editor/js/ai-drawer.js` |
| 13 | + DeepSeek Harness 插件（dsh） | 用户的工作台不是我们的壳，但他要**在我们的内核上**改文档 | 宿主是被热重载的 TS 插件，后端不是 ⇒ 进程生命周期没人管 | `cmd/dsh_bridge*.go`（4 个）+ `--dsh-bridge` 旗标；`dsh/plugin/` |
| 14 | + VS Code 插件 | IDE 里的 `.docx` 双击能看、Copilot 能改 | `.docx` 走 `customEditors` ⇒ **不是 `TextDocument`**，模型在任何机器上都看不见内容 | `vscode/src/`（15 个文件）+ `contributes.customEditors` + `languageModelTools` |
| 15 | + 外部 AI（模型在宿主体内） | 别让用户为了用一个 AI 去装我们的 AI 抽屉 | 工具协议属于**宿主**、刷新协议属于**文档**，两者不能合并 ⇒ 必须各留一条契约 | `cmd/editor_ai_tool_bridge.go`（两条端点 + `agent/*` 别名）→ `cmd/editor_mutations_watch.go`（第三条 SSE）→ `editor/js/penpilot-http-host.js::connectMutationsWatch` |

这张表有一个与一般判断不同的地方：**第 4 段（老格式）是第一次"架构复用"**，而不是第一次"写新引擎"。
`.doc` / `.xls` / `.ppt` 都没有各自的排版实现 —— 它们都走"先升 OOXML，再进新引擎"。
这条决定省下了三套引擎，代价是**升级有损**，而损失被诚实地写进了注释：

> `ppt` 行：升级有损（形状/图片/母版版式/动画/备注不保留，只搬幻灯片文本与尺寸）

### 实现算法：两次"往前端搬"，两次都失败，但原因不同

这是整本书最值得记住的一段演进。它失败的方式不一样，所以**教训也不一样**。

**第一次：纯前端 JS 解析 —— 死于"两份实现"**

把解析器用 JS 重写一遍。于是同一个 `word/document.xml` 有两套解释器：Go 一套、JS 一套。
两份都得维护，两份都会各自修 bug，而**"渲染不一致"是必然结果**，不是偶发 bug。

判据：今天 `ui/src` 只剩 **38 个文件**，`lib/` 里是 `api.js` / `prefs.js` / `aiModels.js` / `useRecents.js` ——
**一行格式解析都没有**，`ui/package.json` 的 `dependencies` 里也没有任何 docx / pdf 解析库。

**第二次：WASM —— 死于"位置重复"加一堵内存墙**

这次聪明了：不重写，把 Go 内核**原样**编译到 WASM，逻辑上只有一份实现。
但 `LARGE_DOCX_STREAM_ARCHITECTURE.md` 记下了它真实的天花板（[18.1](#ch-18-1) 有全表）：

- 32 位地址空间 ⇒ **4 GiB 硬顶**，导入上限被压到 ~1 GiB；
- `SharedArrayBuffer` 需要 COI（跨源隔离）头，宿主不一定给；
- WASM **没有 sysfont** ⇒ 字体要另走三条轨；
- 而"只有一份实现"也只做到了一半：字体解析是 **JS `parseEmbedFonts` + Go `File.ensureEmbedFonts` 各解各的**。

⇒ 判据很清楚：**WASM 解决了"语言重复"，没解决"位置重复"。**
只要同一件事在两个地方做，就一定会漂移 —— 换了运行时也躲不过。

**第三次（成功）：服务端算 + 指令回放 —— 死于两次失败之后才找对切法**

这次没有再换语言，而是**换切口**：把"算"和"交互"切开。

```
服务端：解析 → 排版 → 产出 LDL2（display.Op 记录）
浏览器：解码 LDL2 → 画到 canvas → 回传点选/编辑意图
```

于是"前后端一致"从一个**代码对齐问题**变成了一个**协议问题**：
只要 LDL2 的字节语义唯一，两边就不可能画出不同的东西。
`editor/README.md` 对这件事的表述只有两句，但两句都是判决书：

> docx 解析/排版/写回**全在服务端**（`penpilot --editor`），前端只回放按页下发的绘制指令
> 前端已无 WASM 运行时，也不再本地解包 OPC / 本地导出 docx。

#### 代价：这条正确路线也有它的疤

同一份 LDL2 现在有**四份解码器**（Go 内嵌 JS、`editor/js/canvas-replay.js`、`render/html_viewer_assets.go` 里的 `htmlViewerJS` 等）。
协议的"唯一"保证了**语义**可以唯一，但挡不住**实现**变多 ——
而第四份（`htmlViewerJS`）对未知 op 名的语义是"跳过"，与前三份**并不相同**。
详见 [18.1 的实践切片](#ch-18-1)。

⇒ 一条反复出现的规律：**每解决一次"哪边算"，就会生出一次"哪边抄"**。
前者是架构问题，后者是工程纪律问题，不能用前者替代后者。

### 实现难点与验证方法

| 陷阱 | 症状 | 判据 |
|---|---|---|
| 用"新技术更好"当改版理由 | 改完发现瓶颈根本不在那 | 先测出垮掉的**具体指标**，再决定动不动 |
| 同一件事两处实现 | "偶尔不一致"，无报错、无法复现 | 数一遍同协议有几份实现（本项目数到 4 份） |
| 把"看起来对"当验证 | 修好 A 弄坏 B，永远收敛不了 | 需要逐页可量化的对拍基线（第 6 段） |
| 把"渲染一致"当"渲染正确" | 两份都错，且错得一模一样 | 对拍对象必须是**另一个产品**（WPS） |
| 一次改版同时动两条轴 | 出问题无法归因 | 能力轴与运行形态轴分开动 |
| 用旧一代的遗迹当现役代码 | 改了一个早已废弃的按钮 | 先确认该入口是否还在路由表里 |

### 工程实现分析

**① `capability/` 是前十一（十二）段演进的化石层**

读 `capability/format.go` 能看到前十一段被压进一张表，且每一层都能对应回某一代：

| 字段 | 对应第几段 | 说明 |
|---|---|---|
| `World` 四值（`flow`/`grid`/`canvas`/`fixed`） | 1~4 | 四种版式就是四类格式的引入顺序 |
| `Engine` 三值 + `StaticPreview` | 5~7 | 三种"能打开"通路：真引擎 / HTML 预览 / 都不行 |
| `Tier` 四档 | 11 | "能力不是一套"这件事被写成了类型 |
| `Note` 字段 | 全部 | 几乎每条都在写"当初为什么这么选" |

而它为什么必须单独成包，注释第一句就是答案：

> 为什么单独成包：编辑器有多个入口（HTTP 层 `/api/editor/*`、CLI `--editor`、前端工具条），
> 任何一处各自判断「这格式支不支持」都会漏判，而漏判的后果是**「不该被改的文档被改写」**。

⇒ 这是第 5 段（加写能力）留下的疤：**只读时代可以各自判断，写时代不行。**

**② `cmd/debug.go` 是第 6 段的入口，而且还在服役**

注释原话：

> cmdDebug picks a file (if needed), streams WPS + penpilot page renders to disk,
> serves compare HTML over HTTP, and opens the browser after the first page.

三个细节说明这段演进到底改了什么：

1. **`wps/` 目录刻意不删**（`Keep wps/ when present — WPS COM export is slow and stable for a given input md5`）
   —— 对拍一次 WPS 很慢，而**基线不该每次重算**；
2. `wpsCompareSupported` 明确列出**没有对拍路径**的格式
   （djvu / cbz / cbr / epub / mobi / azw3 / emf / wmf）—— 承认"这段验证不到"；
3. `wpsXLSXExportRev = "xlsx-snap-v8"` —— 因为含 `RAND()` 的公式每次 COM 重算都不同，会**永久漂移**，
   所以导出语义本身要版本化。

⇒ 这是全项目最重要的一次方法论升级：**"渲染对不对"从主观变成可回归**。
后来四场性能战役的保真门禁（`render_bytes` 恒为 8,527,287、`pages` 121 → 121）都是这一段的遗产。

**③ `cmd/open.go` + 15 个 `render/html_*.go` 是第 7 段，仍然在跑**

`cmdOpen` 的注释说清了它是什么：把 `--input` 转成 HTML 落到 `.cache/<md5>`，逐页流式写盘，起 HTTP，第一页就绪就开浏览器。

关键在于它**没被淘汰**，反而沉淀成了兜底：

- `cmd/cli.go` 的 `Open` 注释：已接入引擎的格式直接进编辑器，**其余回落 HTML 预览**（等价 `--cmd=open`）；
- `render/device_htmlcanvas.go:71` 注释叫它 **"This is the unified HTML export backend for all formats (docx/pdf/pptx/…)"**；
- 它自己的选择模型（model-B：canvas 画 + 几何命中，不做 DOM 文本）在 PDF 这类"无正文模型"格式上**至今是唯一的复制通道**。

⇒ 演化不是替换，是**分层沉积**：每一代都留下一个"只读兜底"。
这也是为什么删代码比加代码更难 —— 你删掉的可能正是某一类格式唯一的通路。

**④ 两次废案的遗骸：一份被删光，一份只剩示例**

- **纯前端解析**：`ui/src` 38 个文件，`lib/` 只有 api / prefs / aiModels / recents / RAG —— **没有一处 OPC 解包或格式解析**。
  这一代连遗骸都不剩，只剩"缺席"本身可查。
- **WASM**：`examples/wasm/main.go` 还在，是个 `syscall/js` 的最小示例
  （`office "penpilot"` + `ExportText` / `ExportImages`），是那一代"把整个内核编到 WASM"的入口活化石；
  完整架构留在 `LARGE_DOCX_STREAM_ARCHITECTURE.md`。

⇒ 一条考古纪律：**被删掉的那一代，只能用"现在没有它"来证明它曾有。**
所以本节所有"失败"的结论都不是猜的，而是两种可查证据交叉出来的：
一是档案里的原话，二是"本该在那里的东西不在"。

**⑤ 规模对比：算力真的搬走了**

| 层 | 文件数 | 它现在是干什么的 |
|---|---:|---|
| `cmd/*.go` | **501** | 全部入口 + 引擎注册 + HTTP 层 + AI 工具 |
| `editor/js/*.js` | **66** | 只做回放与交互（`canvas-replay.js` 一组） |
| `ui/src/**` | **38** | 外壳：面板、最近文件、AI 抽屉、Markdown 渲染 |

十五段演进之后，**前端只剩 38 个文件，而且没有一个在做格式解析**。
这就是两次"往前端搬"失败后最终接受的分工：**前端负责"手感"，后端负责"真相"**。

> 最后三步（13~15）与前十二步有一处根本不同：前十二步改的是"内核怎么算"，
> 后三步改的是"**谁有权调它**"。这一层在 [18.8](#ch-18-8) 单独拆开。

> 接下来的八节，是按"这条谱系上最疼的八处"拆开的深挖：
> [18.1](#ch-18-1) 运行形态本身 → [18.2](#ch-18-2) 大文档 → [18.3](#ch-18-3) 增量 →
> [18.4](#ch-18-4) 内存 → [18.5](#ch-18-5) / [18.6](#ch-18-6) / [18.7](#ch-18-7) 三场性能战役 →
> [18.8](#ch-18-8) 把内核借出去。

---

## 18.1 运行架构演进：从 WASM 到服务端 {#ch-18-1}

> **前置**：[2.2 四种版式](ch01-format-map.html#ch-2-2) · [12.1 显示列表及其指令模型](part11-render.html#ch-12-1)
> **相关**：[14.6 多运行环境下的宿主隔离机制](part13-methodology.html#ch-14-6) · [13.3 浏览器端文档编辑内核](part12-edit-product.html#ch-13-3)

### 技术问题

同一个 Go 内核，要同时满足三个互相冲突的诉求：

1. **零安装**：用户双击就打开，不装任何东西；
2. **大文件**：500 页 docx、30 MB 的 pptx 要能开；
3. **可改可存**：不只是看，要能编辑并写回原格式。

第一代选择了"把内核编译成 WASM 塞进浏览器"。这个选择在当时是**唯一**能满足第 1 条的：
不用装、不用起服务、文件根本不离开本机。

它撑不住的是第 2 条。

### 数据结构设计：WASM 时代的三层与两类线协议

`LARGE_DOCX_STREAM_ARCHITECTURE.md` §2 留了一张完整的角色图，三层职责是：

```
主线程（UI / canvas-editor）
  · 消费 boot/chunk（LDC1 SoA）      ← CE 模型流式下发
  · 回放 LDL2 静默墨水（首屏/视口）   ← 绘制指令
  · 台面高度 Shared Header / Transferable
  · FontFace + 嵌入字体池（PenPilotFontPool）
        ↕ postMessage / Transferable / SAB
WASM Worker（wasm-import-worker.js）
  · PenPilotZipStream：按 part stage / feedNeedParts
  · 驱动 Go API：parseCommit / parseNext / silentLayout
        ↕ syscall/js · 线性内存 pin
Go WASM（wasm/editor + docx/）
  · OPC lazyPart + body 流式 Decoder
  · layoutDocument / PageBox / PageToDisplay
```

其中一条原则写得非常硬：

> **主线程不跑 `layoutDocument` / 不解析 `document.xml`；Worker 内 Go 是排版与 CE AST 真源；主线程只 ingest + 绘制。**

这里有两条**线协议**，各自解决一种传输问题：

| 协议 | 全称语义 | 传什么 | 为什么必须二进制 |
|---|---|---|---|
| **LDC1** | Layer-Doc-CElement v1 | CE 模型（SoA 数组）流式分块 | 20 万个元素走 JSON 会先炸 CPU 再炸内存 |
| **LDL2** | Layer-Display v2 | 绘制指令（`display.Op`）+ 页盒 | 每帧都要整批回放，JSON 解析在 60 fps 下不可能 |

`display/silent_wire.go:132` 的 `const SilentWireVersion = silentWireVersion` 是这两条协议的
**版本闸**——它随 `/api/editor/info` 下发（`editorDocInfo.WireVersion`），
让前端在协议不匹配时**拒绝回放**而不是画出乱码。

### 约束：那张"峰值风险"表就是搬家理由

文档 §6 有一张表，标题是"内存与所有权模型"。它列的不是设计优点，是**风险**：

| 峰值风险 | 对策 |
|---|---|
| File + ArrayBuffer + WASM 三份 | Blob 路径禁止提前 `arrayBuffer()` 全书 |
| 32 位 WASM 4GiB | 导入硬上限 ~1GiB；`GOGC`/`GOMEMLIMIT`；勤 `ReleaseImportBuffers` |
| 静默 JSON 爆内存 | LDL2 Transferable；视口外 Cmds 淘汰 |

再叠上 §7 的字体三轨：

```
① 包内嵌入   JS parseEmbedFonts + Go File.ensureEmbedFonts  —— 「各解各的」（同协议两份实现）
② 系统面     Local Font Access → font-parse                  —— WASM 无 sysfont
③ 共享       PenPilotFontPool SAB（需 COI）                   —— 主线程与 Worker 共读；
                                                                Go 堆仍各 pin 一份
```

把这张表和这三轨读成"**为什么后来搬走了**"的判据，不算过度解读：
它列的每一条，在一个普通进程里都不存在。

- "三份拷贝" —— 服务端只有一份 `[]byte` / `io.ReaderAt`（[2.6 的 `fileSource`](ch01-format-map.html#ch-2-6)）；
- "4 GiB 硬顶" —— 64 位进程没有；
- "无 sysfont" —— 服务端直接读系统字体目录；
- "SAB 需 COI" —— 不需要跨源隔离就能共享内存；
- "**同协议两份实现**" —— 这是最贵的一条：字体解析逻辑要在 JS 与 Go 各写一遍，
  两边一旦不一致，量宽结果不同 ⇒ 排版错位，而且**没有任何测试能跨语言比对**。

### 实现算法：搬家搬的是什么，没搬的是什么

这是本节最值得记住的地方：**搬家搬的是"谁算"，不是"算什么"**。

`editor/README.md` 的开头是新的架构宣告：

```
docx 解析/排版/写回**全在服务端**（`penpilot --editor`），前端只回放按页下发的绘制指令：
`/api/editor/pages` 返回 LDL2 二进制（`display.Op` 记录），`js/canvas-replay.js` 解码后画到画布。
前端已无 WASM 运行时，也不再本地解包 OPC / 本地导出 docx。
```

对比上一节的 WASM 图，可以看到**只有执行者变了**：

| 环节 | WASM 时代 | 服务端时代 | 变了吗 |
|---|---|---|---|
| 打开文件 | JS `Blob` → stage 进线性内存 | `POST /api/editor/upload` 原始字节 | 变了 |
| 解 ZIP / OPC | Go WASM `PenPilotZipStream` | Go 进程 `zip.NewReader` | 换了实现，语义不变 |
| 排版 | Go WASM Worker | Go 进程 | 只换了地址空间 |
| **下发绘制指令** | **LDL2** | **LDL2** | **没变** |
| 前端回放 | `canvas-replay.js` | `canvas-replay.js` | **没变** |
| 字体 | 三轨（SAB 共享） | 直接读系统字体 + 包内嵌入 | 少了两轨 |

⇒ 保留 LDL2 是个**决策**，不是巧合：它让前端那一层（回放、命中、选区）一行都不用重写。
换执行者的成本被压到了"改一个传输层"。

### 实现难点与验证方法

| 陷阱 | 症状 | 验证 |
|---|---|---|
| 换执行者时顺手改了协议 | 前端回放画错位置，且不报错 | `WireVersion` 不匹配必须拒绝回放 |
| 只搬一半 | 服务端算了，前端还在本地算一遍，两边不一致 | 断言前端构建产物里没有 WASM 运行时 |
| 忘了 WASM 的 `ReleaseImportBuffers` 语义 | 搬到服务端后仍按"手动释放"设计，泄漏 | 服务端靠 GC，别手抄 `Release` 调用 |
| 假定服务端一定更快 | 冷启动 + 端口 + 进程拉起，小文件反而慢 | 小文件走同一进程内的 `--cmd` 路径 |

### 工程实现分析：同源实现有四份，改动要数清楚

LDL2 这条线协议在仓库里有**四个**独立解码器。这不是偷懒，是历史：
WASM 时代 `render/`、`display/viewer/`、`editor/js/` 各有一处需要回放，
Go 侧导出 HTML 时又内嵌了一份。

`openspec/changes/add-editor-pdf-support/tasks.md` 把这件事记成了一条施工纪律：

> 实测同源实现共四份：任务点名的两份之外，`editor/js/canvas-replay.js`（`--editor` 模式的物化回放）
> 也在同一实现范围内，故一并同步……第四份 `render/html_viewer_assets.go::htmlViewerJS`
> 是 Go raw string 内嵌且**结构不同**（对未知 op 名是「跳过」语义），按该文件既有注释单独维护。

两件事值得学：

**① "四份"不是靠 grep 文件名找到的，是靠"谁消费同一份 wire"找到的。**
`html_viewer_assets.go` 里那段 JS 是个 Go raw string，文件名完全不提 replay。

**② 第四份的行为差异是**有意的**：对未知 op 名"跳过"而不是报错。**
因为它服务的是静态 HTML 导出（给旧产物看），跳过未知 op 比整页失败合理。
⇒ **同源不等于同语义**。把四份合并成一份，就会逼出一个必须兼容两种矛盾需求的函数。

---

## 18.2 大型文档的分段解析与渐进式布局 {#ch-18-2}

> **前置**：[18.1](#ch-18-1) · [11.13 排版引擎的性能优化](part10-layout.html#ch-11-13)
> **相关**：[4.2 正文流](part03-ooxml.html#ch-4-2) · [案例 1](postmortems.html#pm-1)


![图 18-2](assets/fig-18-2-three-stage-pipeline.svg)

*图 18-2　三段流水线是回环不是瀑布：每排一窗都要回头问一次 `NeedParts`*

### 技术问题

121 页、2.6 MB 的 docx 不算大。但把 `word/document.xml`（2.86 MB）
解析成完整 DOM → 转 AST → 全书排版 → 生成全部页的绘制指令，这条链是**串行**的，
用户在第 3 秒之前看到的是白屏。

真实出现的 cliff 形态比"慢"更糟：**20 万字符以内正常，超过就卡死**（[11.13](part10-layout.html#ch-11-13)）。
卡死的原因往往不是算法复杂度，而是某一个环节**必须一次性持有全部数据**。

### 数据结构设计：五个目标，五条互不干扰的约束

`LARGE_DOCX_STREAM_ARCHITECTURE.md` §1 的设计目标表，是全文档里少见的"把用户体验拆成可分别验证的五件事"：

| 目标 | 做法 |
|---|---|
| **首屏快** | Parse 后立刻 `layoutDocument` → 静默首窗 display；**不等**全书 IElement |
| **峰值内存可控** | 整包 ZIP 留在 JS `File`/`Blob`；WASM **禁止**全书 `parseBegin`（OLE2 除外） |
| **滚动台面真高** | 仅已排 `PageBox` 增高；**禁止密度估计空白页**撑滚动条 |
| **媒体按需** | `word/media/*` 打开时只记中央目录；点到 `a:blip` 再 `NeedParts` 喂入 |
| **字体不挡首屏** | 打开只抽 `fontTable` 嵌入面；系统字体懒装；**全书 walk fontlist 不挡静默** |

这五条之所以能拆开，是因为它们**各自有独立的可观测指标**：

```
首屏快        → time_to_first_ink
内存可控      → peak_live_mb
台面真高      → 滚动到底时 scrollHeight 与实际页数一致
媒体按需      → 打开耗时与 media 总字节数无关
字体不挡首屏  → 无嵌入字体文件的打开耗时 ≈ 有字体文件的打开耗时
```

⇒ 这一条是 [14.3 基准](part13-methodology.html#ch-14-3) 的前提：
**指标不可独立观测的目标，写法上就会互相打结。**

### 实现算法：三段流水线 + 一个不许做的优化

```
① 打开      抽 fontTable + odttf → FontFace     （不扫全书字符）
② 首窗      layoutDocument(第 0..k 页) → LDL2    （不等全书 AST）
③ 追高      parseNext 循环 → 已排页高写回台面    （穿插 NeedParts）
```

关键在第 ③ 步的**两种产物要分开**：

```
有墨水（首窗 / 视口补页） → applySilentLayout / mergeSilentDisplay
纯追高（partial 且无 display）→ 只加台面，禁止再 ensureSilentFirstPaint
                              （否则第 1 页反复重绘）
```

而"**禁止密度估计空白页**"是这份文档里最像实测记录的一条。空白页指：
为了让滚动条看起来像 500 页，用 `总字符数 / 平均每页字符数` 估一个高度。
用户拖到第 300 页，发现是空白 —— 因为那页根本没排过。

它的替代方案是"**只给已排的页加高度**"，代价是滚动条会**变长**（页数渐增）。
这是个明确取舍：**"滚动条长度会变"比"滚到空白页"好受得多。**

### 实现难点与验证方法

| 陷阱 | 症状 | 验证 |
|---|---|---|
| 用估算页高撑台面 | 滚到空白页；点击落点全错 | 台面高度只由已排 `PageBox` 累加 |
| 追高时也画墨水 | 第 1 页反复重绘，CPU 打满 | 追高路径禁止 `ensureSilentFirstPaint` |
| 打开时 inflate 全部 media | 30 MB pptx 打开慢十倍 | 打开只读中央目录 |
| 打开时扫全书字符收字体 | 大书首屏卡死 | 只抽 `fontTable`，系统面懒装 |
| 视口滚动不抢占 | 用户滚了，追高还在排第 400 页 | `silent-priority` → `layoutInterrupt` |

### 工程实现分析：`NeedParts` 是一个回环，不是一个请求

媒体按需的实现不是"先问一次要什么"，而是一个**循环**。§3 的流程图里它长这样：

```
silentLayout(0..1) → { NeedParts? }
                       ├─ 是 → feedNeedParts（从 Blob slice 媒体）→ 回到 silentLayout
                       └─ 否 → postMessage silent-layout（LDL2 Transferable）→ parseNext 循环
```

为什么必须是回环：**只有排到那一页，才知道那一页要哪几张图**。
试图提前算出来，就得先知道每张图的锚点在哪页 —— 而"锚点在第几页"正是排版的结果。

⇒ 这是 [11.7 浮动对象](part10-layout.html#ch-11-7) "必须多遍"在 I/O 层的镜像：
**排版会不断产生新的输入需求**，所以"取输入"不能是前置步骤。

代价是**打开耗时会随滚动增长**（每次滚到新区域可能触发一次 `feedNeedParts`）。
这条代价被写进了设计的可见行为里：滚动时偶尔能看到"先出文字、后出图"。
这不是 bug，是取舍。

---

## 18.3 增量计算与布局失效管理 {#ch-18-3}

> **前置**：[11.11 增量排版](part10-layout.html#ch-11-11) · [10.2 CE 文档元素模型](part09-model.html#ch-10-2)
> **相关**：[13.1 结构化编辑模型](part12-edit-product.html#ch-13-1) · [案例 9](postmortems.html#pm-9)

### 技术问题

[11.11](part10-layout.html#ch-11-11) 说了原则："高度未变是递归终止条件"。
但原则落到代码上有一个很硬的问题：**谁来判断"该从哪一块开始重排"？**

答案不是"算出来"，而是"**每个编辑操作自己声明**"。
因为"这次改动影响多大范围"是**操作的性质**，不是可以事后推断的。

### 数据结构设计：两个类型就够

```go
// ast/dirty.go:3
// NodeID is a stable identifier for AST nodes (Layer 3 incremental layout).
type NodeID uint64

// ast/dirty.go:14
// DirtyKind describes what needs re-layout after a mutation.
type DirtyKind int

const (
    DirtyNone DirtyKind = iota
    DirtyParagraph
    DirtyTable
    DirtyBody
)

// ast/dirty.go:24
// DirtyState tracks incremental layout invalidation on the document AST.
type DirtyState struct {
    Rev       int64
    Kind      DirtyKind
    BlockPath []int   // body block path; empty means whole body
}
```

三个字段各自解决一件事：

| 字段 | 作用 | 不写会怎样 |
|---|---|---|
| `Rev` | 单调递增的版本号 | 前端无法判断"拿到的页是新是旧" |
| `Kind` | 失效的**粒度** | 改一个字的加粗也整篇重排 |
| `BlockPath` | 失效的**起点** | 只能从第 0 块重排 |

`PrepareEdit` 在编辑前给顶层块分配稳定 `NodeID`（注释：`Layer 3 ↔ Layer 4`）——
因为 `[]int` 路径在下一次插入/删除后会指向**另一个块**，
必须有一个不随数组下标漂移的身份。

### 实现算法：一张 switch 表，29 个 case

增量失效的全部智慧在 `edit/dirty.go` 的 `DirtyImpactOf` 里。摘三段：

```go
case InsertTable:
    // ★ 插表格是**块级**插入：整块正文从插入点往后都要重新排（表格有多高、
    //   会不会被推到下一页，只有排一遍才知道）⇒ DirtyBody 而不是 DirtyParagraph。
    return blockDirty(o.Path, ast.DirtyBody)
```

```go
case *SetTableBlock:
    // 表格改写既可能改行列结构（字符流长度变化），也可能只改外观（列宽/行高/框线）。
    // 两者都按**块级**处理：表格高度一变，后面的块全要重排；只改外观时多排
    // 一块也只是多传几页，比「改了却没重排、用户看到旧墨」安全得多。
    return blockDirty(o.Path, ast.DirtyBody)
```

```go
case *ReorderBlocks:
    // 整篇块序都变了 ⇒ 从第 0 块起重排。路径给 []int{0} 而不是 nil：
    // nil 会被 markDirty 当成「不影响任何块」，于是排版一页都不重算，
    // 用户看到的是重排后的文件里还印着重排前的旧墨。
    return DirtyImpact{Path: []int{0}, Kind: ast.DirtyBody}
```

第二段的判断是最值得抄的：**两个方向错一个更严重**。

| 错法 | 后果 | 用户感知 |
|---|---|---|
| 该重排却标了"不脏" | 显示旧内容 | **数据看起来没改**（最糟） |
| 不该重排却标了"脏" | 多重排几页 | 略慢（可接受） |

所以凡是"**可能**改了高度"的操作，一律升到 `DirtyBody`。
这不是保守，是**代价不对称**下的正确选择。

### 实现难点与验证方法

| 陷阱 | 症状 | 验证 |
|---|---|---|
| 失效默认值是个合法值 | 静默失效，日志全绿 | 见下方实践切片 |
| `BlockPath` 用数组下标做身份 | 插入块后脏区指错地方 | `NodeID` + `PrepareEdit` |
| 只标当前段 | 后面分页错位 | `DirtyBody` 向后传播 |
| 表格只改外观也全重排 | 慢一点，但不会出错 | 有意的取舍 |
| 前端不比对 `Rev` | 旧页覆盖新页 | wire 带 `Rev` |

### 工程实现分析：`nil` 和 `-1` 是两个"合法但致命"的默认值

`edit/dirty.go` 的 `DirtyImpactOf` 函数注释，是全仓库最值得原样抄进任何代码评审的一条：

```go
// ★ 表里每个 op 必须把「值形式」与「指针形式」**两种**都写上（或者用值接收者
// 让调用方只能传值）。原因：Op 的方法集在指针上同样成立（值接收者的方法会进
// 指针的方法集），所以 `ed.Apply(&edit.InsertText{...})` 和 `Apply(edit.InsertText{...})`
// 都是合法写法、运行时类型却不同。漏掉一种就掉进 default：Path 为 nil ⇒
// Editor.markDirty 静默不累加 dirtyFrom ⇒ 上层拿到 -1（「无页受影响」）⇒
// 文本改了而页面不重取 —— 用户看到旧墨，日志与状态码全程无异常。
// 实测踩过：cmd 侧写 &edit.InsertText{} 时，普通打字的 dirtyFrom 恒 -1。
```

拆开看，这是一条**四跳的静默故障链**：

```
漏写一种类型
  → 走 default 分支
  → Path = nil
  → markDirty 认为「不影响任何块」，不累加
  → 上层收到 dirtyFrom = -1
  → -1 被解释成「无页受影响」
  → 不重取页
  → 前端继续显示旧墨水
```

每一跳都"合法"：

- `nil` 是合法切片值；
- `-1` 是合法的"无"标记；
- `default` 分支是合法的兜底；
- 返回 `200 OK` 是合法的。

**没有任何一环会报错，因为它们全都按各自的契约正确执行了。**
这就是 Go 里"默认值恰好是个合法值"这类 bug 的共同形态 —— 与
[案例 2 的 PDF 无法正确提取的文本](postmortems.html#pm-2) 同源：**契约在对方代码里，症状隔两层**。

两条防法：

1. **让测试穷举类型**。不是"测几个操作"，而是反射遍历`Op` 接口的**所有实现**
   （含值形式与指针形式），断言 `DirtyImpactOf` 都不返回 `nil` Path。
2. **让 `nil` 不可达**。`markDirty` 收到 `nil` Path 时按 `DirtyBody` 处理，
   而不是按"无影响"处理 —— 回到"代价不对称"：**重排多了只会慢，重排漏了会错**。

---

## 18.4 内存占用优化：505 MB 至 261 MB 的原因分析 {#ch-18-4}

> **前置**：[18.2](#ch-18-2) · [14.5 零拷贝与缓存预算](part13-methodology.html#ch-14-5)
> **相关**：[14.3 性能基准测试与回归验证](part13-methodology.html#ch-14-3) · [4.4 块级对象](part03-ooxml.html#ch-4-4)

### 技术问题

`docx_perf_report.md` 的基准文档是那份 121 页的 GPS 论文 docx：
2.66 MB / `word/document.xml` 2.86 MB / 121 个 `w:sectPr` /
**103 个 `headerReference` + 118 个 `footerReference`** / 42 个 media 部件。

这条数据里最刺眼的不是 121 页，是 **221 个页眉页脚引用**。
页眉页脚会反复引用同一批图片和同一批字体度量 —— 这是典型的"看起来没问题、实测每个引用都重做一遍"。

### 数据结构设计：三级缓存，三种键

报告落地的三个缓存，键的选择各不相同：

| 缓存 | 键 | 值 | 预算 |
|---|---|---|---|
| `decodedImageCache` | `document.Image.PartPath`（OPC 部件路径） | `image.Image`（已解码像素） | `64 << 20`（64 MB LRU） |
| `glyphcache` | 字体 + 字号分片 | 字形轮廓/位图 | 环形 FIFO，按字体分片 |
| `silentCmdsKeepPages` | 页号窗口 | 绘制指令 | 8 页 |

```go
// docx/layout_image_cache.go:37
// defaultDecodedImageCacheLimit 是单个 File 的图片像素缓存预算。
// docx/layout_image_cache.go:40
const defaultDecodedImageCacheLimit = 64 << 20
```

为什么键必须是 `PartPath` 而不是 `rId`：**同一个 `word/media/image2.jpeg` 会被 47 个 hf rels 引用**。
用 `rId` 做键，47 个 `rId` 各缓存一份同样的像素 —— 缓存"命中率"看着很高，实际内存翻 47 倍。

### 实现算法：三段 A/B，每段只回答一个问题

| 指标 | 基线 | opt1（#1#2#3） | opt2（+#4） | opt3（+#6） | opt4（+#7） |
|---|---:|---:|---:|---:|---:|
| `total_alloc_mb` | 505.4 | 310.7 | 293.5 | 278.7 | **261.1** |
| `mallocs` | 3,677,272 | 3,671,263 | 2,916,159 | 2,904,321 | **2,892,651** |
| `peak_mb` | 434 | 312 | 307 | 290 | **273** |
| `pages` | 121 | 121 | 121 | 121 | **121** |

注意 `mallocs` 在 opt1 几乎没动（3.677M → 3.671M）而 `alloc` 掉了 194 MB。
这说明第一段优化砍的是**大块分配**，不是对象数量：

```go
// docx/image_format.go:17
func imageFormatByContent(data []byte) string
```

它的前身为了拿到 `"png"`/`"jpeg"` 这个字符串，调 `image.Decode` 把整图解成 `image.Image` 然后丢弃。
换成 `image.DecodeConfig`（只读文件头）之后：

```
image.NewYCbCr   317.69 MB → 10.57 MB   （−96.7%）
image.NewNRGBA    44.62 MB → 21.55 MB
```

⇒ **一个函数只为拿一个字符串，代价是 300 MB。** 这类问题 pprof 一眼可见，
但在没有 baseline 的情况下永远发现不了 —— 因为"能跑对"。

### 实现难点与验证方法

| 陷阱 | 症状 | 验证 |
|---|---|---|
| 用 `_ms` 判断收益 | 784~1713 ms 摆动，结论全是噪声 | 只认 `alloc` / `mallocs` / `peak` / `pages` |
| 缓存键用 `rId` | 命中率高但内存翻几十倍 | 键用 `PartPath` |
| 缓存无上限 | 大文档越翻越胖 | `64 << 20` + LRU |
| 优化后不校验页数 | 少排一页也"变快了" | `pages` 恒为 121 作为门禁 |
| 只测平均分配 | 掩盖峰值 | 5 ms 采样 + atomic CAS 取峰 |

### 工程实现分析：三面墙，和一次诚实的回滚

报告 §6 明确写了**压不下去的部分**，这部分比收益数字更有教育意义：

| 剩余大头 | 占比 | 性质 |
|---|---:|---|
| `document.LoadXml` 的 DOM | ~24.3% | **架构性**：要流式就得改 AST 构建方式，不是微优化 |
| 进程级字体读盘 | ~9.5% | 一次性成本，摊销后无意义 |
| 排版/绘制本身 | 余下大头 | 不在本次改动面内 |

并且明确否决了一个看起来划算的方案：

> 对字体文件做 mmap 可削 **82.8 MB** 堆分配，但收益/风险比不划算。

82.8 MB 不是小数目，它被否掉的理由是**风险**（mmap 的生命周期、跨平台、
以及字体缓存本来就要长期持有）。⇒ **"能优化"与"该优化"是两个判断。**

更值得记的是 opt2 那一行下面的脚注：

> **#5 页眉页脚 blocks 缓存实施后又回滚**，故 opt2 = 292.4 / 289.6 / …

页眉页脚缓存听起来天经地义（221 个引用！），实现了、测了、**回滚了**。
报告没有解释原因，但这个事实本身是纪律：**A/B 表里保留失败项**，
否则下一个人会把同一个想法再实现一遍。

---

## 18.5 PPTX 性能测试中的异常基线与对比分析 {#ch-18-5}

> **前置**：[18.4](#ch-18-4) · [12.1 显示列表及其指令模型](part11-render.html#ch-12-1)
> **相关**：[4.7 绘图与图表](part03-ooxml.html#ch-4-7) · [14.3 基准](part13-methodology.html#ch-14-3)

### 技术问题

`office_perf_report.md` 的第一条结论就是与一般判断不同的：

> **`pptx` 与 `ppt` 的基线是"病态"而非"慢"。**

这句话值得单独成章，因为它推翻了性能优化的默认剧本。
默认剧本是"找热点 → 微优化 → 测收益"，而这里的热点指向的是一个**逻辑错误**。

### 数据结构设计：一个"病态"的度量

| 包 | 样本 | 字节数 | 基线 wall | 基线 alloc |
|---|---|---:|---:|---:|
| `pptx` | `.ppsx` | 27,324,659 | 29,979 ms | 1,331 MB |
| `ppt` | `.ppt` | 25,340,416 | 534 ms | 1,473.8 MB |
| `xls` | `.xls` | 2,889,728 | 2,824.1 ms | 81.9 MB |
| `doc` | `.doc` | 3,140,389 | 1,266.8 ms | 373.9 MB |

盯住 `ppt` 这一行：**25 MB 的输入，1.47 GB 的分配**。
分配量是输入体积的 **58 倍**。这个比值本身就是判据 ——
正常的解析器分配量通常是输入的 3~10 倍（DOM/AST 的固有开销），
58 倍只能意味着"有东西被放大了"。

### 实现算法：两个放大器的分析

**① ppt：`make([]byte, 荒谬长度)`**

> ppt 在 25 MB 文件上分配 **1.44 GB 虚长缓冲**。

根因是容器记录层把"该读多少字节"算错了。注意"虚长缓冲"这个词：
`make` 立刻按那个长度分配（并清零），所以哪怕后面只读了几百字节，内存已经花掉了。
⇒ 这类 bug 的**分配量不随实际数据量变化**，它随"那个算错的字段"变化。

**② pptx：整图解码再重编码**

pprof 证据（`build/zz_perf/pptx_prof1/`）：

| 符号 | 累计 | 说明 |
|---|---:|---|
| `image/png.(*Encoder).Encode` | **1,383.19 MB** | 把每张图重新编码成 PNG |
| `image/png.Decode` | 889.09 MB | 整图解码 |
| `image.NewNRGBA` | 820.62 MB | 解码后的像素缓冲 |
| `image/jpeg.Decode` | 389.84 MB | 整图解码 |
| `base64.EncodeToString` | 511.28 MB | data URL |
| `flate.findMatch` | 12.53 s | PNG 压缩耗时 |

调用链：`display.EncodeAssetImage` ← `AddImageOpts` ← `AddImage` ←
`pptx.slidePageToEditorDisplay`（累计 27.47 s）。

报告里那句归纳必须原样引用：

> 根因一句话：**图片唯一的消费者是"让浏览器显示"，但服务端做了完整的
> `Decode → 重采样 → png.Encode → base64`。**

⇒ 15 页 56 张图 → 1.3 GB。这不是"图片处理慢"，是**把无损中转做成了有损中转**：
浏览器能解 JPEG，服务端却先把 JPEG 解成像素、再压成 PNG、再 base64 ——
体积变大、质量下降、CPU 占用急剧上升，三输。

### 实现难点与验证方法

| 陷阱 | 症状 | 验证 |
|---|---|---|
| alloc / 输入体积 > 20 | 一定有放大 | 先算这个比值 |
| 分配量与输入无关、恒为常数级 | 某个长度字段被当成了长度 | dump 那个字段 |
| "统一走同一条编码路径" | 图片被无谓转码 | 允许原字节直通 |
| 只优化不判病态 | 给 bug 调参 | 先问"这个数字正常吗" |

### 工程实现分析：原字节直通要留一条"回落"

修法不是"取消图片处理"，而是**分流**：

```go
// pptx/render_layout.go
type slideMediaImage struct{ lazy *base.LazyImage; raw []byte }
```

```go
// pptx/editor_display.go
func slideEditorImageRef(ab *display.AssetBuilder, img image.Image) string {
    if mi, ok := img.(*slideMediaImage); ok {
        if mime, raw, ok2 := display.PassthroughEncoded(mi.raw); ok2 {
            if ref := ab.AddEncoded(mime, raw); ref != "" { return ref }
        }
    }
    return ab.AddImage(img)
}
```

`display.PassthroughEncoded`（`display/assets.go:204`）的判断是"这份字节本身是不是
浏览器能直接显示的合法编码"。是 → 原字节入库；不是 → 回落常规编码。

报告写明了**哪三类必须回落**：

> 只有图表光栅化产物、EMF/WMF/SVG 光栅化结果、超过绝对像素上限的巨图才回落到常规编码。

⇒ "直通"的正确形态是**带判据的旁路**，不是"跳过处理"。
这三类恰好是"**源码不是浏览器格式**"的：
图表是矢量指令现画的、元文件要 Go 侧光栅化、巨图要限尺寸 ——
它们的字节根本不能直接给浏览器。

结果：

| 指标 | 基线 | 最终 | 变化 |
|---|---:|---:|---|
| `wall_ms` | 29,979 | **247** | −99.2%（≈121×） |
| `total_alloc_mb` | 1,331 | **92.8** | −93.0% |
| `mallocs` | 25,245,275 | **189,690** | −99.2% |
| `num_gc` | 10 | 0.5 | — |

**121 倍不是优化出来的，是把一个错误拿掉之后剩下的真实水平。**
报告自己把这一点写在结论第 1 条，避免读者得出"这个团队特别会调优"的错误结论。

同源的第三个例子是 `xls`：**28× 提升，分配只降 6.2%**。

> `xls` 的 28× 是纯架构收益：`binary.Read` × 3 + 每记录一个 `*bytes.Reader`
> （30 万个小对象）→ 单层 256 KB `bufio` + 内嵌 `bytes.Reader`。
> 分配量几乎不变（81.9 → 76.8 MB，本来就是紧的），但 CPU 掉了 96%。

⇒ 三种收益来源要分开记：

| 类型 | 分配 | 时间 | 例子 |
|---|---|---|---|
| 修病态 | 暴跌 | 暴跌 | ppt 1.44 GB 虚长缓冲 |
| 去掉无谓中转 | 暴跌 | 暴跌 | pptx 图片转码 |
| 纯架构（减少对象数/系统调用） | 微降 | 暴跌 | xls `bufio` 化 |

把三者混成一句"性能提升 100 倍"，下一次就没人知道该往哪儿改。

---

## 18.6 XLSX 公式计算引擎的性能对比实验 {#ch-18-6}

> **前置**：[4.6 样式与公式](part03-ooxml.html#ch-4-6) · [18.5](#ch-18-5)
> **相关**：[14.3 性能基准测试与回归验证](part13-methodology.html#ch-14-3)

### 技术问题

`xlsx_formula_perf_report.md` 的核心发现，是本项目里"最便宜也最贵"的一个 bug：

```
range      （=SUM($A$1:$A$2000)）        → 1,162.7 ms / 818.35 MB
rangesheet （=SUM(Data!$A$1:$A$2000)）   →    17.35 ms /   4.14 MB
                                          8.8× 时间 / 198× 分配
```

**同一份代码、同一个探针、同一个区间，只差一个表名前缀 `Data!`。**

带表名的区间进了索引缓存；本地区间每次都从零重扫。
报告把它定性为"**结构性问题，不是微优化能追上的差值**"。

### 数据结构设计：让"差异"变成可回归的门控指标

这个 bug 之所以能被发现并被守住，靠的是一个**对照组档位**：

| workload | 形状 | 存在的意义 |
|---|---|---|
| `range` | 500 格 `=SUM($A$1:$A$2000)` | 本地区间（慢路径） |
| `rangesheet` | 500 格 `=SUM(Data!$A$1:$A$2000)` | 表名区间（快路径） |

报告把这句话写进了**探针源码的注释**：

> **`rangesheet` 存在的意义**：它是 `range` 的对照组：唯一差别是公式文本多了 `Data!`。
> 两档差值 = 「把本地区间也缓存起来」能拿到的**收益上限**。
> 这条注释已写进探针源码，**避免后来人删掉它**。

⇒ 这是一个把假设转成基准的干净例子：
没有对照组，`range` 的 1.16 s 会被当成"SUM 就是这么慢"而长期存在。

### 实现算法：七项改动，收益各归各的档

| # | 改动 | 实测收益 | 风险 |
|---|---|---|---|
| 1 | `operatorPrecedence` / `operatorCalc` 提为包级 map | 逐格算术 −31.5% 分配 / −38% 次数 | 零（纯提取） |
| 2 | `algorithm` / `eval` 内栈预分配 | 同上 | 零 |
| 3 | `hasFloat` 按 Token 类型短路 | `rangesheet` CPU −14.9% | 零 |
| 4 | `formulaSUM` 单参数零拷贝（`refTokens` 双载） | `rangesheet` 分配 −97.2% 的主因 | 低 |
| 5 | `tableCells` 预分配 | `lookup` 分配 −25.4% 的主因 | 零 |
| 6 | `tableRowNumbers` 改位图（`[]bool`） | 消除 `map[int]struct{}` + `sort.Ints` | 低 |
| 7 | 新增 `rangesheet` 探针档位 | 让 8.8× 变成可回归的门控指标 | 零 |

注意第 1、2 项：**把 map 从函数里提到包级**。
每次求值重建一个 `map[string]int` 是典型的"看不见的常量开销"——
单次几百纳秒，50 万次就是几百毫秒。

### 实现难点与验证方法

| 陷阱 | 症状 | 验证 |
|---|---|---|
| 没有对照组 | 慢路径被当成"正常水平" | 同形状、差一个后缀的两档 |
| 把建表算进测量 | 测的是"写 XML"不是"算公式" | 建表期 `DisableFormula(true)` |
| 复用同一个 `*File` | 后几轮全走缓存，读数无意义 | 每轮新建 |
| 输出路径用相对路径 | 结果落到包目录，找不到 | `*_FOUT` 必须绝对路径 |
| 只看 wall | ±10% 噪声吃掉结论 | 只认 alloc / mallocs |

### 工程实现分析：三条测量口径，每条都在防一种自欺

报告 §3.2 的标题是"三个必须讲清的口径"，逐条读会发现它们各自堵住一类错误结论：

**① 建表不计时**

```
DisableFormula(true) → 写 2000 行 → SetDisableFormula(false) → 逐格求值
```

不这么做，测的是"生成 worksheet XML 的速度"，而公式引擎慢不慢完全看不出来。

**② 每轮新建 `*File`**

`calcResults` / `calculation` / `sheetRefCells` 全是 **doc 级**缓存。
复用同一个 doc，第 2 轮开始全命中缓存 —— 读数会好看到荒谬。
配套的护栏是 `fingerprint` 跨轮校验：`ok` 数与 `alloc` 不一致就直接报错。

**③ 只信 alloc / mallocs**

> **只有 alloc / mallocs 是硬指标** —— 这两个逐位稳定
> （例如 `lookup` 三次实测 1740.10 / 1740.11 / 1740.12 MB）。

把三个数字摆在一起就很清楚：

```
alloc        1740.10 / 1740.11 / 1740.12 MB   ← 抖动 0.001%
wall         1,111.3 / 1,162.7 / 1,177.6 ms   ← 抖动 6%
```

⇒ 一条可以搬走的判据：**在共享机器上，先确认你的指标抖不抖，再谈收益。**
抖动比收益大的指标，只能用来"排除数量级错误"，不能用来宣称优化成功。

报告里最诚实的一句是给 `range` 档的结论：

> 该档只认「malloc −6.9%」，**不宣称时间收益**。

这句话的存在，比任何一次 8.8 倍的提升都更能说明这套方法可信。

---

## 18.7 PDF 渲染中的三类优化策略及其实际效果 {#ch-18-7}

> **前置**：[18.5](#ch-18-5) · [12.2 光栅与矢量后端](part11-render.html#ch-12-2)
> **相关**：[6.4 JBIG2 / JPX](part05-pdf.html#ch-6-4) · [14.5 缓存预算](part13-methodology.html#ch-14-5)

### 技术问题

前两节的敌人是**逻辑错误**（长度算错、无谓转码）。这一节的敌人更难对付：
**它们都是带着"为了省"的理由写下的代码**。

- "省一次拷贝" → 用包装类型代替真翻转；
- "支持一个罕见特性" → 每页都先分配一张整页位图；
- "统一用接口" → 逐像素走 `color.Color`。

这三处的共同点是：**理由在当时是成立的**。它们不是错误代码，是**代价判断错了**。

### 数据结构设计：178 页扫描文档的基线画像

样本 `nvshen.pdf`：1,316,582 字节 / 178 页 / 图文混排扫描仿真，渲染全 178 页到 SVG。

| 指标 | 优化前 | 优化后 | 变化 |
|---|---:|---:|---|
| 单轮墙钟 | **34,180.7 ms** | **8,971.7 ms** | −73.8% |
| 单轮累计分配 | **4,522.0 MB** | **1,344.8 MB** | −70.3% |
| 单轮分配次数 | **468,270,409** | **3,978,575** | **−99.15%** |
| 单轮 GC | 350 | 122（稳态 57~59） | −65% |
| 峰值驻留堆 | 62.8 MB | 34.2 MB | −45.5% |
| **GC 后真实驻留** | **13.96 MB** | **14.17 MB** | **持平** |

最后两行是一对，必须一起读：

- **分配总量降 70%，但 GC 后的真实驻留几乎没变**（13.96 → 14.17 MB）。
  这说明瓶颈**从来不是"占着多少内存"，而是"造了多少垃圾"**。
- 优化前 4.68 亿次分配里，**约 1 亿次是逐像素接口装箱产生的一次性垃圾** ——
  它们活不过一个 GC 周期，但每一次都要付分配 + 后续清扫的钱。

⇒ 一条判据：**看 `mallocs` 和"GC 后驻留"的比值**。
比值极高（这里是 4.68 亿次 / 14 MB）意味着"全是过路垃圾"，优化方向是**减少分配次数**，不是减少常驻内存。

### 实现算法：分阶段 A/B，每阶段归因到符号

| 阶段 | 含哪些优化 | 墙钟 | 分配 | 分配次数 | GC |
|---|---|---:|---:|---:|---:|
| 基线 | — | 34,180.7 ms | 4,522.0 MB | 468,270,409 | 350 |
| A | #1 | 20,897.1 ms | 2,535.3 MB | 104,751,042 | 249 |
| B | #1~#3 | 16,477.5 ms | 2,510.2 MB | 103,800,627 | 170.7 |
| C | #1~#5 | 9,992.7 ms | 2,125.5 MB | 3,030,936 | 143.7 |
| D | #1~#8 | **9,858.9 ms** | **1,325.7 MB** | **3,028,287** | **79.3** |

盯住 B → C 这一段：**时间 −39.4%、分配只 −15.3%、分配次数 −97.1%**。
时间与分配量脱钩、只跟分配**次数**同步 —— 这是"接口装箱"的指纹。

### 实现难点与验证方法

| 陷阱 | 症状 | 验证 |
|---|---|---|
| 先分配再释放 | 分配量看着大，驻留却很小 | 看"分配时点"而非总量 |
| 包装类型"省一次拷贝" | 下游全部落泛型慢路径 | 查下游有没有类型特化 |
| 逐像素 `color.Color` | `mallocs` 数量级异常 | `convTnoptr` 在 pprof 前排 |
| 只看峰值降没降 | 峰值升了但其实更快 | 峰值是**权衡**，不是目标 |
| 单轮测复用 | 看不出池有没有生效 | 连续多轮，看第 2 轮起 |

### 工程实现分析：三个与一般判断不同的热点

**① 每页先分配一张 3.41 MB 的整页位图，然后立刻释放**

`render/device_svg.go` 的 `BeginPage` 无条件 `ensureMirror()`，
为每页分配一张整页 `*image.RGBA`（约 3.41 MB）；而 `pdf/render_api.go` 里的
`SetBackdropEnabled(false)` 在这之后才调用，**立刻又把它释放掉**。

```
image.NewRGBA   606.98 MB（178 页 × 3.41 MB，占总分配 28.5%）
x/image/draw.ablInterpolator.scale_RGBA_Image_Over   10.01 s cum（32.8%）
```

修法分两步，**第二步才是关键**：

```go
// render/device_svg.go：惰性化——没开启就不分配
if !d.backdropSet || d.backdropOn { ensureMirror() } else { releaseMirror() }
```

```go
// pdf/render_api.go：把判定**提前到** BeginPage 之前（项 #7 的收尾）
SetBackdropEnabled(pageNeedsBackdrop(...))   // ← 必须在 dev.BeginPage(...) 之前
dev.BeginPage(...)
```

⇒ 这条教训很硬：**惰性化只省了分配，把判定提前才让分配根本不发生。**
只做前半步（项 #1）拿到 −38.9%；补上后半步（项 #7）再拿 −37.6% 的分配。

**② "省一次拷贝"的包装类型，让下游全部变慢**

`render/image_flip.go` 原来用一个自定义 `image.Image`（`flippedImage`）包住原图，
在 `At()` 里做镜像坐标换算，想省掉翻转时的一次 `Pix` 搬运。问题是：

> `golang.org/x/image/draw` 的 `ablInterpolator` **只对 `*image.RGBA` / `*image.NRGBA`
> 走类型特化快路径**，其它类型一律落到泛型路径：逐像素 `At()` + `color.Color` 接口装箱。

于是"省一次拷贝"变成了"每一次采样都多一次接口调用"：

| 符号 | flat | cum |
|---|---:|---:|
| `render.flippedImage.At` | 0.96 s | **6.57 s（21.5%）** |
| `runtime.convTnoptr`（接口装箱） | 0.92 s | **5.10 s（16.7%）** |

修法是**删掉这个优化**：按真实类型直接翻转 `Pix`
（`flipPix4` 每像素 4 字节 / `flipPix1` 灰度 / `flipImageGeneric` 兜底），
产出的仍是标准 `*image.NRGBA` / `*image.RGBA` / `*image.Gray`，让 `x/image/draw` 重新走快路径。

⇒ 判据：**优化如果改变了类型，先确认下游有没有针对该类型的特化。**
"少一次内存操作"永远打不过"少一次接口分发"。

**③ 一亿次装箱：`At()` + 类型断言**

把 1bpc 蒙版按填充色涂色时逐像素 `src.At(x, y)` 取 `color.Color` 再断言：

```
image.(*NRGBA).At   388 MB 分配，约 10% CPU
178 页 × 约 70 万像素 ≈ 1 亿次
```

修法是按 `src` 的动态类型分支（`*image.NRGBA` 直接读 `Pix[off+3]`、`*image.Gray` 直接读 `Pix[i]`、
其余保留 `At()` 兜底）：`tintImageMask` cum **1.91 s → 0.35 s**，
分配次数 **103.8 M → 3.03 M（−97.1%）**。

⇒ 这是 Go 里最典型的一类隐形开销：**接口不是零成本的，它在热循环里按次收费。**

### 实现难点与验证方法：多轮复用的判据

单轮只能看吞吐；**连续多轮才能看出池有没有生效**：

| 轮次 | 墙钟 | 分配 | 分配次数 | GC | GC 后驻留 | 峰值 |
|---|---:|---:|---:|---:|---:|---:|
| 1 | 8,971.7 ms | 1,344.8 MB | 3,978,575 | 122 | 14.0 MB | 34.2 MB |
| 2 | 10,031.0 ms | 1,315.5 MB | 2,553,148 | 57 | 14.1 MB | 54.0 MB |
| 3 | 10,574.0 ms | 1,316.8 MB | 2,553,138 | 59 | 14.3 MB | 55.8 MB |

三条判据都用这张表：

1. **分配次数第 2 轮降 35.8%**（3.98 M → 2.55 M）⇒ `sync.Pool` 生效了；
2. **GC 后驻留恒定 14.0~14.3 MB** ⇒ 无泄漏（三轮不增长）；
3. **峰值第 2 轮"上升"是权衡不是退步**（34.2 → 54.0 MB，GC 122 → 57 次）：
   堆更松散，换来分配路径上的连续 CPU。要压峰值就调 `GOGC` 或每 2 页强制 GC。

⇒ 而优化前那张表**根本画不出复用曲线**：4.68 亿次分配里约 1 亿次是一次性垃圾，
多跑几轮只会重复堆积 —— **优化前不存在"可复用的东西"**。

### 保真门禁

四组基准共用同一条底线：**字节级不变**。

```
render_bytes 恒 8,527,287
text_bytes   恒 510
pages        恒 178
```

任何一次优化只要这三个数字有一个变了，就不是优化，是**改了行为**。

---

## 18.8 文档内核的外部集成：dsh、VS Code 与 AI 工具 {#ch-18-8}

> **相关**：[18.0 演进谱系](#ch-18-0) · [18.1 三代运行形态](#ch-18-1) · [18.3 增量重算](#ch-18-3) · [14.6 多运行环境下的宿主隔离机制](part13-methodology.html#ch-14-6)
>
> [14.6](part13-methodology.html#ch-14-6) 讲的是同一条边界在**键盘与事件总线**上的处理；
> 本节讲的是它在**进程与协议**上的处理 —— 一个管"谁接管按键"，一个管"谁负责刷新"。

### 技术问题

前十二段有一条共同的前提：**用户用的是我们的 UI**。

第 7 段（`--cmd=open`）看似打破了它 —— 把结果做成 HTML，发给不装客户端的人看。
但它交付的是一份**一次性产物**：生成完就和内核没关系了，谁打开都行，改了也不会回来。

第十三段起，前提被真正打破：**别人的壳里跑我们的内核，改完还得立刻看见。**
于是冒出三个新角色，每个角色问的都不是同一个问题：

| 角色 | 它问的问题 | 谁来回答 | 契约文件 |
|---|---|---|---|
| 宿主（dsh / VS Code） | 我该怎么**起**你、什么时候**杀**你 | 进程契约 | `cmd/dsh_bridge*.go`、`vscode/src/backend.js` |
| 宿主里的模型 | 我能**发**哪些工具、参数长什么样 | 能力契约 | `cmd/editor_ai_tool_bridge.go` |
| 文档自己的 UI | 别人改了我的文档，我**怎么知道**、该重绘多少 | 一致性契约 | `cmd/editor_mutations_watch.go` |

本节的全部内容，就是这三份契约；而它的核心判决是：**这三件事必须分成三份。**

### 数据结构设计：三张表，三种所有权

#### 表一 · 进程契约

`cmd/dsh_bridge.go` 的文件头直接画了这条链：

```
DeepSeek Harness（Cordis 插件，TS）
        │  HTTP /v1/*（本模式）
        ▼
  penpilot --dsh-bridge        ← 不是独立 exe，就是 penpilot 自己
        │  ① 子进程：penpilot --no-open   （拿它的 HTTP 面）
        │  ② 子进程：penpilot --cmd=…     （一次性导出 / 转换）
        ▼
   penpilot（AI 工具 + 编辑器会话 + 能力矩阵）
```

`cmd/dsh_bridge_server.go` 的文件头把 10 条 `/v1/*` 一次列全：

| 端点 | 作用 | 为什么在这个粒度上 |
|---|---|---|
| `GET /v1/health` | 存活 + 当前钉住的文档 + penpilot 地址 | 插件重连后要能自证，不靠猜 |
| `POST /v1/open` | 打开（或换）文档，**钉住**会话 | "哪个文档"必须有唯一答案 |
| `GET /v1/session` | 当前进度（`revision` / `pageCount`） | 插件每 1.5s 问一次，是 revision 的唯一出口 |
| `GET /v1/tools` | 这一轮可用的工具清单 | 原样透传后端，不在这里加工 |
| `POST /v1/call` | 执行一个工具（可当场落地） | 与 `/api/editor/ai/tool` 同源 |
| `POST /v1/export` | 一次性 CLI 转换（**子进程**） | 慢、可能要崩，不能碰会话 |
| `POST /v1/scan` / `rag/search` / `close` / `shutdown` | 目录扫描 / 语义检索 / 释放 / 退出 | 生命周期与发现 |

而"就绪"这件事需要**两条不同的行**：

| 侧 | 就绪行 | 流向 | 位置 |
|---|---|---|---|
| penpilot 后端 | `penpilot:ready {…}` | **stderr** | `cmd/listen.go::editorReadyLine` |
| 边车 | `dsh-bridge:ready {…}` | **stdout** | `cmd/dsh_bridge.go::readyPrefix` |

为什么一个走 stderr、一个走 stdout？因为**后端的 stdout 是边车的业务通道**
（`/v1/export` 要拿它的一次性输出），协议行只能让到 stderr；
而边车是被宿主直接 spawn 的，stdout 干净可用。
⇒ 两个"就绪"不能走同一个通道，否则子进程的业务输出会把协议行冲掉。

#### 表二 · 能力契约

`cmd/editor_ai_tool_bridge.go` 的文件头第一句就是它的定位：

> 把 138 个 AI 工具**直接**暴露给进程外的调用方
> （DeepSeek Harness 插件 / 任何脚本），不经过大模型。

两条端点，外加一份**别名**：

```
GET  /api/editor/ai/tools?hash=&path=&planning=1     → 这一轮可以发哪些工具
POST /api/editor/ai/tool                             → 点名一个工具，直接落地
     别名 /api/editor/agent/{tools,tool}              ← 同一 handler、同一语义
```

★ "138"是**代码里工具表的总数**；一份具体文档能发多少是 `aiToolPrepareTools` 过滤后的结果
（能不能改、什么格式、要不要 planning 都会改变它），在 docx 上远少于 138。
清单必须由服务端**现算**，不能在宿主里写死 —— 理由见下文债二。

#### 表三 · 一致性契约

`cmd/editor_mutations_watch.go` 的 `editorMutationFrame` 只有七个字段，
但每个字段对应一种**不同粒度的重绘**：

| 字段 | 语义 | 接收端拿它做什么 |
|---|---|---|
| `revision` | 落笔之后的会话修订号（单调递增） | **判重**：和自己账本比一次 |
| `source` | `edit` / `reload` / `save` / `annot` / `form` / `page-image` / `snapshot` / `initial` | 只为探针与报障，**业务逻辑不看** |
| `dirtyFrom` | 0 基首脏页；`-1` = 无页影响 | `≥0` ⇒ 只重取 `[dirtyFrom, ∞)` 的墨；`-1` ⇒ 只刷面板 |
| `geometry` | 分页几何（页盒 / 页数）变了 | 整篇重来 |
| `views` | 工作表清单可能变了 | 只是"去看一眼"（真源仍是 `/api/editor/views`） |
| `reload` | 整源已换 | 整篇重来（其它字段失去意义） |
| `pageCount` | 当前页数（0 = 还没排完 / 未知） | — |

### 实现算法：三类成本，每笔都是上一版没被检验的假设

#### 债一 · 进程债：宿主会被热重载，你的后端不会

边车这个形态本身就是一次**分发事故的产物**。文件头把取舍写得比任何架构 PPT 都清楚：

> 这里原本是一个独立 Go module（`dsh/bridge`，`dsh-bridge.exe`）……第二条换来的是
> **用户要管两个 exe**（拷错版本、只拷一个、杀进程时漏一个）。分发成本 > 单发收益，
> 所以合并成 `penpilot --dsh-bridge`：整条链只出现一个可执行文件。
> ★ 进程**仍然是两层**（边车再起 `penpilot --no-open`）：为的是崩溃隔离与
> 「一次转换崩掉不带走正开着的文档」。用户要的是「不要两个文件」，不是「不要两个进程」。

⇒ 这句话把两件看起来矛盾的事一次说清了：**分发单位**与**故障单位**不是同一个东西。
合并分发单位（一个 exe），保留故障单位（两个进程）。

为什么必须有边车这一层，而不是插件直连后端？三条理由（注释原文）：

1. **进程生命周期归一处管** —— 插件被 harness 加载/卸载/热重载，后端一旦由它拉起，
   "卸载时机 / 崩溃重启 / 孤儿进程"三件事都得在 TypeScript 里各做一遍；
2. **penpilot 的知识只写一次** —— 就绪行格式、默认监听地址、源文本与会话型文档的分叉、
   一次性 CLI 的参数拼装，这些都属于"penpilot 怎么用"，不该散进一个 TS 文件；
3. **插件可以只认识一份稳定的契约** —— `/v1/*` 是面向 agent 的形状（同步、单发、字段扁平），
   `/api/editor/*` 是给浏览器前端用的（SSE、按 hash 定位会话、十几条并行通道）。

第 3 条是这一段真正的架构价值：**把"给 agent 的口"与"给浏览器的口"隔开，
将来内核换实现时，插件里一行都不用改。**

而 Windows 上还有一笔额外的账：

> Windows 没有「可捕获的 SIGTERM」：父进程 kill 子进程 = TerminateProcess，
> 目标进程连 defer 都不跑。所以「父进程死了，penpilot 变孤儿」是默认行为。

两条显式通道因此必须存在：`POST /v1/shutdown`（正常路径）与
`--exit-on-stdin-eof`（崩溃/被强杀时的唯一保险 —— 管道的另一端随插件进程一起消失，
读到 EOF 就等于"父进程没了"）。

#### 债二 · 能力债：工具清单只能有一个真源

外部 agent 与内置 AI 抽屉的关系，文件头点了三条"必须守住"的同源纪律：

1. **工具清单同一个来源** `aiToolPrepareTools`（能不能改 × 文档格式 × planning）；
2. **环境同一个来源** `aiToolEnvFor`（每条通道都现取会话，不吃缓存）；
3. **落地同一个入口** `aiRunPlanSteps`（回滚 / 修订号 / 逐条降级都照旧）。

为什么必须同源，注释给了一条极其具体的判据：

> 若这里自己拼一份清单，插件拿到的工具集就会与内置抽屉不一致 ——
> 症状是「同一个诉求，用插件能做、用抽屉不能做」。

⇒ 这是容易被忽视的一类故障：**不是崩溃，是"能做的集合不一样"。**
测试永远测不出来，因为两边各自都是"正确"的。

★ 还有一处**故意的缺省值不一致**，两个端点的方向相反：

> `planning` 缺省 false 是刻意的：清单一变长（37→138），调用方就会想「先全拿下来慢慢挑」。
> 但只读文档发编辑工具正是既有纪律明确禁止的那件事（模型会先试、失败、再试，
> 三轮之后才开始解释）。所以「默认只读」与 chat 完全同口径，要写就显式要。

清单端点 `?planning=` 缺省 **false**；而调用体里的 `planning` 缺省 **true**
（注释："外部 agent 的默认意图是动手"）。两个方向不必对齐，因为**出错的代价不对称**：
看一眼能做什么时保守，错了只是清单短一截、调用方再问一次；
而拦住一个真想改的 agent，代价是它开始瞎试 —— 而瞎试的最后一步通常就是绕过工具桥。

**而这笔债的利息，会在第二个宿主上以另一种形式再收一次。**

`vscode/src/formats.js` 的头注释：

> ★ 唯一真源是仓库里的 `capability/format.go`……这个文件是它在扩展侧的**只读镜像**……
> 清单必须写死在 manifest 里，扩展在**激活前**没法去问后端「你支持什么」。

⇒ 一句"激活前不能提问"就把真相原则顶回去了。这不是偷懒，是**宿主的生命周期决定的**：
`contributes.customEditors` 的 selector 必须在 manifest 里，而 manifest 在扩展激活之前就被读了。
所以能做的只有两件事 ——
①把镜像写窄（`formats.js` 明确排除 `md`/`html`/`txt`（StaticPreview）与 `emf`/`wmf`（EngineNone））；
②把同步纪律写进注释（"矩阵里增删了格式，这里要跟着改"）。

#### 债三 · 刷新债：改完文档，UI 怎么知道

这是三类成本里唯一**试错了三次**的。三次都被记在代码注释里，正好构成一条完整的失败链。

**尝试一：换 iframe 的 `src`（`v=<hash>@<revision>`）**

`dsh/plugin/client.js` 把它作为"曾经这么做、现在不这么做"的反例留着，而且**两处注释互相指认**：

一处记结论（`editorSrc` 的注释）：

> ★ 曾用 `v=<hash>@<revision>` 强制重载来同步外部 AI 的改动，现已被 iframe
> 内的 `/api/editor/mutations` 增量落地取代（见文件头「revision 不能用来换 src」）。

另一处（文件头）记原因：

> iframe 里那份编辑器自己连着 penpilot 的变更流……宿主若在这之后再换一次 src，
> 等于把刚增量画好的东西整页丢掉重来，表现就是「通知明明生效了，却还是强制刷新了
> 一遍」（白屏闪一下、滚动位置丢、选区丢）。
> 所以同步责任归 iframe 自己；宿主只负责「挂上」与「换文档」两件事。

⇒ 判据很清楚：**"同步成功"和"表现成同步成功"是两件事。** 强制重载也能同步，
但它把用户的上下文（滚动、选区）当成了同步的代价。而且这条注释连代价也一起承认了：
变更流彻底挂掉时面板不再靠重载自愈，只能手动重开一次。

**尝试二：宿主轮询 `/v1/session` 看 revision**

面板每 1.5 秒问一次，但客户端注释立刻划清了它的权责：

> 面板每 1.5 秒问一次 `/penpilot/session`，但**只拿它判「换没换文档」**：
> hash 变了才换 iframe 地址；revision 变了只更新顶部那条信息文字。

⇒ revision 能回答"变没变"，不能回答"**哪几页**脏了"。整篇重来的信息量被扔掉了。
（而它作为**降级兜底**必须留着，见实践切片 ⑥。）

**尝试三：第三条 SSE 流**

为什么不能复用 `/api/editor/events`，文件头的论证是全书少见的"反向推理"：

> `/api/editor/events` 是**排版泵**的流，前端收到 done 帧就 `closeStream()`；
> 服务端随后因 `len(subs)==0` 让泵退出（`cmd/editor_session.go::layoutPump`）。
> 换言之「文档打开完了」之后那条连接**已经断了**，编辑期的广播都发给空表。
> 若为收这几个字节而让 `/events` 常开，排版泵的启停语义会跟着变
> （泵靠「有订阅者就开跑」决定要不要后台排版），风险与收益完全不成比例。

为什么不能复用 `/api/editor/views`：那条流按"工作表名指纹"判变，
与"哪几页的墨旧了"是两件事，塞不进同一个契约。

于是新流的**设计约束**倒着长出来（每条都有理由，不是风格问题）：

| 约束 | 理由 |
|---|---|
| 不 `subscribe()`、不 `startPump()`、不广播 heights/page/done | 一碰排版泵，启停语义就跟着变 |
| 每个观察者一个**容量 1** 的槽 | mutation 是可合并**状态**，不是事件 |
| 非阻塞、先丢旧再放新 | 慢客户端只该看到"最新那份状态" |
| 判重不在服务端做 | `revision` 单调递增，接收端一个整数比较就够；同一条流对"自己""别人"完全同构 |
| 首帧必发（`source:"initial"`） | **重连即自愈** |
| **无条件**推，不做"和上一帧一样就跳过" | 两笔不同编辑即便 `dirtyFrom` 相同也必须各推一次 |

最后把"怎么落地"做成一张四级判决表 —— 这是把一个"要不要刷新"的模糊问题，
变成一次确定的四选一：

```
reload   = true  → 整源已换（保存 / reload_document / 快照恢复）⇒ 整篇重来
geometry = true  → 分页几何变了（页盒 / 页数）                 ⇒ 整篇重来
dirtyFrom >= 0   → 页内改动                                    ⇒ 只重取 [dirtyFrom, ∞) 的墨
dirtyFrom == -1  → 无页影响（清单 / 元信息）                   ⇒ 只刷新面板
```

⇒ 三类成本合起来可以这样表述：

**工具协议问"我能做什么"（同步、一次性、必须唯一真源）；
刷新协议问"现在是什么样"（异步、可合并、必须带粒度）。
这两件事共用同一个端点，就只能在"重绘一次"和"重载一次"之间二选一。**

### 实现难点与验证方法

| 陷阱 | 症状 | 判据 |
|---|---|---|
| 用 `revision` 换 iframe `src` | "通知明明生效了，却整页白闪重载" | 换 `src` 的输入里**不该**出现 revision |
| 让 `/events` 常开以收改动 | 后台排版行为漂移（泵的启停语义被改了） | 新流必须"不 subscribe / 不 startPump" |
| 服务端记"谁改的"来做判重 | 多端语义分叉，"自己"与"别人"走两条路 | 只报 revision，判重在接收端 |
| 在插件里再写一份工具清单 | 同一诉求"插件能做、抽屉不能做" | 清单只能来自 `aiToolPrepareTools` |
| 边车独立成 exe | 拷错版本 / 只拷一个 / 杀进程漏一个 | 一条链只应出现一个可执行文件 |
| 插件直连后端（跳过边车） | 热重载后留孤儿进程，绑着端口 | 进程生命周期必须收敛在一条 defer |
| 前端自己拼 `/select` + `/edit` | 位置偏左、`HTTP 200`、修订号照涨，只有字是错的 | 必须走工具桥（`SelectorRange.IndexAt` 会补 TextGaps） |
| `/v1/export` 接受任意 `--cmd` | 一次误写把原稿换成同名文件 | 必须**白名单**（`dshExportAllowed`）：黑名单下每加一条写命令就自动多一个洞 |

倒数第二行值得展开一句。`celement/selector.go` 的 `SelectorHit` 注释里写着设计者自己的反面教材：

> 调用方拿 `IndexRange[0] + 文本里数出来的偏移` 自己加，而两者之间夹着看不见的空洞……
> 结果一路偏左、HTTP 200、修订号照涨，只有被改错的字在屏幕上。

⇒ 这正是"能力契约"存在的理由：**只要允许调用方自己算下标，就一定会算错，
而且错得没有报错。** 于是把落点计算收进服务端，一次 `select` 直接给出 `hits[]`。

最后一行同理，而且它的注释把性质说透了：

> 越权不是安全问题（调用方本来就能通过 `/v1/call` 改文档），而是**事故**问题：
> 「转成 pdf」误写成「导出成同名文件」会把原稿换掉。

⇒ 在"同一进程内已经能改文档"的前提下，把 `/v1/export` 收成白名单
收的不是权限，是**可犯错的表面积**。所以它坚持白名单而不是黑名单：
黑名单下每加一条写命令就自动多一个洞，白名单相反。

### 工程实现分析

**① 一个 exe，两个角色，两条就绪行**

文件头把两层结构写得明白（`--dsh-bridge` 再起 `penpilot --no-open`），
而合并的理由与分层的理由**不在同一个维度上**：

| 问题 | 答案 | 理由 |
|---|---|---|
| 用户要拷几个文件？ | **1 个** | 拷错版本 / 只拷一个 / 杀进程漏一个 —— 分发成本 > 单发收益 |
| 运行时查几个进程？ | **2 个** | 崩溃隔离：一次转换崩掉不带走正开着的文档 |

配套的两个细节都能在代码里指到：`--exit-on-stdin-eof`（Windows 无可捕获 SIGTERM 时的唯一保险）
与 `readyPrefix`（stdout 就绪行，前缀**刻意不改**："线上契约与 exe 叫什么无关"）。

⇒ "合并"与"分层"同时成立，是"**分发单位 ≠ 故障单位**"最实在的一次兑现。

**② `agent/*` 别名：契约的名字也是架构的一部分**

`cmd/editor_http.go` 给两条工具端点额外注册了一份 `agent/*` 别名，注释原话：

> 路由名里的 "ai" 对**进程外**的调用方是个负面信号 ——
> 「我自己就是 AI，这是给界面里那个 AI 用的入口吧」是真实发生过的误判，
> 于是调用方绕去拼 `/select` + `/edit`，踩着字符空洞把位置改错。
> "agent" 这个名字才说得清「这是给我（进程外 agent）的通道」。
> 不换成把 "ai" 改掉：既有插件（dsh）与前端都在用 `ai/*`，改名就是断约。

⇒ 一次纯粹的命名问题，导致了**真实的数据损坏路径**（绕过工具桥自己算下标）。
而解法不是改名，是**加别名** —— 因为契约一旦发布，"改"就等于"断"。

**③ 三条 SSE 流的职责表**

| 流 | 事件名 | 生命周期 | 谁消费 | 回答的问题 |
|---|---|---|---|---|
| `/api/editor/events` | open / heights / page / done | **到 done 为止**（前端主动 close） | 首屏与排版进度 | "排到哪了" |
| `/api/editor/views` | `views` | 常开（失败 5 次放手） | 工作表标签栏 | "工作表名变了吗" |
| `/api/editor/mutations` | `mutations` | 常开（失败 5 次放手） | 被外部改动的那份 UI | "**哪几页**的墨旧了" |

三者**互不复用**，而且每条的注释都在解释"为什么不复用上一条"。
这是本项目里"宁可多一个端点，也不要给旧端点加语义"最一致的一处。

**④ VS Code 的嵌入视图为什么默认只读**

`vscode/src/viewer.js` 注释原话：

> 默认只读：嵌入视图里的「保存」只会走浏览器下载，写不回原文件；默认给只读，
> 让用户不会以为「改完关掉就存上了」。要编辑请用「在浏览器中打开（可编辑）」。

⇒ 这一条把"宿主集成的难点"从"能不能做"拉到了"**保存的语义能不能兑现**"：
webview 里没有写盘的通道，能点的"保存"只会下一份文件 ——
于是宁可一开始就不给编辑（默认值就是判决书，`embeddedReadonly: true`）。
而同文件里还有一条同样性质的纪律：消息处理必须在**所有** HTML 分支之前注册，
因为失败页上也有按钮，而"这恰恰是用户最需要帮助的时刻"。

**⑤ 镜像清单：债二的利息，只能付不能免**

`vscode/src/formats.js` 是 `capability/format.go` 的手工镜像，
而且它的注释把"为什么免不掉"写在最前面：

> 清单必须写死在 manifest 里，扩展在**激活前**没法去问后端「你支持什么」。

⇒ 于是所有"多宿主"架构都会留下一份这样的镜像。
能做的是把镜像**写窄**（显式排除 StaticPreview 与 EngineNone 两类）
并加上同步纪律，做不到"不写"。

**⑥ 降级路径也是契约**

`editor/js/penpilot-http-host.js` 里 `MUTATIONS_MAX_FAILS = 5`，注释：

> 放手之后行为与今天完全一致（dsh 插件自己的 1.5s 轮询是兜底）。

⇒ 前两次失败的尝试（换 src / 轮询）**没有白做**：它们降级成了今天方案的后备。
所以"被取代"不等于"被删除" —— 这与 [18.0](#ch-18-0) 里"演化是分层沉积"是同一条规律
在客户端侧的复现。

**⑦ 同一份进程契约，两个宿主两个形态**

`vscode/src/backend.js` 的文件头第一句就在做对照：

> 与 dsh 插件的 `src/bridge.ts` 是同一套路数，只是把「sidecar + `/v1/*`」换成了
> 「无参入口 + `/api/editor/*`」：
> 1. 懒启动（第一次真要打开文档时才起，不拖慢扩展激活）；
> 2. 并发去重（两个编辑器标签同时打开时只起一个进程）；
> 3. 就绪判据只有一条：stderr 上的 `penpilot:ready {json}` 行（`cmd/listen.go::editorReadyLine`）；
> 4. 意外退出后清掉地址，下一次 `ensure()` 自动重启。

而且它连"判据不能换"的理由都写了（这段几乎是可迁移到任何本地子进程集成的通则）：

> ★ 不要改用「探端口」或「正则抓日志里的 `http://127.0.0.1:PORT/`」来判就绪：
> 正则只能拿到随机端口，分不清「用户要的端口」与「实际用的端口」；
> 而 HTTP 探活会在服务起来之前一直失败，无法区分「还没起来」与「起不来」。

⇒ 四条纪律在两个宿主上一字不差，只是"给外面看的那层壳"不同：dsh 要有 `bridge`（**面向 agent 的壳**），
VS Code 不需要（它只要一个编辑器）。这就是 [18.0](#ch-18-0) 里"第 4 段是第一次架构复用"
在客户端侧的复现：**同一份知识被两个宿主消费，靠的不是抽象层，是把纪律各写一遍并注明同源。**

**⑧ 三条硬纪律，每条都对应一个真实症状**

边车文件的正文部分把三条纪律单列出来，措辞本身就是判据：

> 纪律一 · **只监听回环**。penpilot 的 `/api/editor/*` 无鉴权、能改本机文件；
> 本模式转发这些能力，所以 `--listen` 只接受 127.0.0.1 / localhost / ::1，写死拒绝别的。
>
> 纪律二 · **杀进程要杀干净**。Ctrl+C / SIGTERM / 边车自己 panic 退出时都必须回收
> penpilot 子进程，否则它会一直占着端口，下次启动表现为「attach 到了一个不属于这次的进程」。
>
> 纪律三 · **不用系统代理**。penpilot 就在 127.0.0.1 上，而 Go 的 `http.Client`
> 默认读 `HTTP_PROXY`。机内代理一开，本机回环请求会被送到代理去（直接 502）。

三条都不是"最佳实践"，而是三个具体症状：
越界监听 = 本机文件读写接口暴露到局域网；
杀不干净 = 下一次 attach 到**别人**的进程（"看起来一切正常"那类最难查的 bug）；
代理 = 502，且只在开了代理的机器上复现。

同一条威胁模型在 `cmd/editor_http.go` 里被重申过一次（面向所有 `/api/editor/*`）：

> ★ 与本机其它 `/api/editor/*` 同一威胁模型：只监听 127.0.0.1、无鉴权 ——
> 能访问这个端口就等于能改本机文档，不要再把它转发到任何网卡上。

⇒ 于是"把内核借出去"这件事有一条**不可让**的边界：所有权可以分（进程 / 能力 / 一致性三份契约），
**信任边界不能分**。三个宿主、四条通道，全都在 127.0.0.1 之内。

---

## 本章小结

1. **搬家搬的是"谁算"，不是"算什么"**：WASM → 服务端保留了 LDL2 线协议，
   前端回放一行没改；代价是 `WireVersion` 必须下发并强制校验。
2. WASM 文档里那张"峰值风险"表，就是搬家的理由清单：
   三份拷贝 / 4 GiB 硬顶 / 无 sysfont / SAB 需 COI / **同一协议两份实现**。
3. 大文档的五个目标是**可分别观测**的：首屏、内存、台面、媒体、字体。
   指标不可独立观测，写法上就会互相打结。
4. **禁止密度估计的空白页**：滚动条变长是可接受的代价，滚到空白页不是。
5. 增量失效是**操作自己声明的性质**，不是事后算出来的；`Kind` 与 `BlockPath` 缺一不可。
6. 失效的默认值（`nil` / `-1`）恰好是合法值时，会出现**四跳静默故障**，
   每个环节都"按契约正确执行"。
7. 代价不对称就选保守：多排一块只是慢，漏排一块是错。
8. docx 内存战役：**505 → 261 MB（−48%），页数恒为 121**；
   一面 `DecodeConfig` 拿掉 300 MB，一面剩余的 24% 是 DOM 架构性成本。
9. 先判断基线是"慢"还是"病态"：**alloc / 输入体积 > 20 就是放大信号**；
   pptx 的 121 倍来自拿掉一个错误，不是调优。
10. 收益要分三类记（修病态 / 去无谓中转 / 纯架构），否则下次没人知道往哪儿改。
11. 公式引擎的 8.8 倍靠**对照组档位**发现：同形状、只差一个 `Data!`；
    对照组的意义要写进探针注释，防后来人删掉。
12. 共享机器上先测指标抖动，再谈收益；抖动大于收益的指标只能用来排数量级。
13. 最贵的 bug 常常带着"为了省"的理由：**"省一次拷贝"的包装类型**会让下游全部落到泛型慢路径，
    **"支持罕见特性"的前置分配**会变成"先分配后释放"。
14. 惰性化只省分配，**把判定提前才让分配不发生**；接口在热循环里按次收费
   （178 页 ≈ 1 亿次装箱 ⇒ `mallocs` 468 M → 3.98 M）。
15. 外部 agent 改完文档，**界面不会自己知道**：内置 AI 走 render 帧，进程外 agent 走 HTTP 回执 ——
   两条路都不通到 iframe ⇒ 必须有第三条"只报状态"的流。而它不能复用排版流，
   因为排版泵靠"有订阅者就开跑"决定要不要后台排版。
16. **判重放接收端，不放服务端**：`revision` 单调递增，一个整数比较就够；
   服务端只报事实（`dirtyFrom` / `geometry` / `reload`），于是同一条流对"自己"与"别人"
   完全同构，多端收敛不需要服务端记"谁干的"。
17. "不要两个文件" ≠ "不要两个进程"：合并 exe 是为**分发成本**，
   保留两层进程是为**崩溃隔离**。同一个产品里，分发单位与故障单位本来就不是一回事。

下一站是[附录](appendix.html)：把书里散落的单位、魔数、决策树、术语集中成可查的表。
