---
title: "第十四章 工程质量保障与验证方法"
sub: "14"
vol: "第四卷 · 文档编辑与工程质量"
vol_short: "第四卷 · 编辑与质量"
order: 13
book: true
date: "2026-11-27"
desc: "介绍文档保真度测试、诊断探针、性能基准、回归测试及故障案例分析方法。"
tags: ["Office", "文档引擎"]
nav_prev: "/office-kernel/part12-edit-product.html"
nav_prev_title: "第十三章 文档编辑系统设计与实现"
nav_next: "/office-kernel/part14-ai-bridge.html"
nav_next_title: "第十五章 确定性文档内核与概率性模型的协同机制"
level: "进阶"
prereq: "第十一章（建议先读，再回看本章）"
goals:
  - "通过断言、诊断探针和性能基准，将质量要求转化为可重复验证的指标"
  - "建立文档保真度测试及视觉差异分析流程"
  - "制定性能预算，并通过自动化回归检查控制性能退化"
---

<div class="qr-float">{% include qr.html %}</div>

# 第十四章 工程质量保障与验证方法

> **导航**：[总目录]({{ '/catalog.html' | relative_url }})
> **上一章**：[第十三章 文档编辑系统设计与实现](part12-edit-product.html) | **下一章**：[附录](appendix.html)

前述章节介绍系统的设计与实现方法。本章讨论如何通过测试、度量和故障分析验证实现结果是否符合预期。
对于文档处理内核，排版结果和文件回写的正确性通常难以仅凭代码审查判断，需要通过可重复的测试和度量进行验证。本章介绍断言、诊断探针（probe）和性能基准（benchmark）等方法，将原本依赖人工观察的质量要求转化为可记录、可比较和可回归的指标。

---

## 14.1 文档保真度测试方法 {#ch-14-1}

> **前置**：[10.3 三个层级](part09-model.html#ch-10-3) · [11.3 文本断行与换行算法](part10-layout.html#ch-11-3)
> **相关**：[14.3 基准](#ch-14-3) · [14.4 故障速查表](#ch-14-4)


![图 14-1](assets/fig-14-1-fidelity-ladder.svg)

*图 14-1　保真度五级阶梯：越往下越容易断言，越往上越接近「人觉得对不对」*

### 技术问题

渲染结果的正确性需要采用适当的验证指标。截图比较虽然直观，但在自动化测试中存在一定局限：

- 换个字体版本就全红；
- 差一个像素就失败，而这一像素往往无关；
- 失败时看不出"哪里错了"。

### 正确做法：断言语义量而非像素

| 断言对象 | 稳定性 | 例子 |
|---|---|---|
| **y 坐标** | 高 | 第 3 行的 `Y` 应是 `72+3*14.4` |
| 行数 | 高 | 这段应排成 4 行 |
| 分页位置 | 高 | 第 2 页应从第 15 段开始 |
| 字符宽度 | 中 | `"中"` 在 12pt 宋体下约 12pt |
| 像素 | 低 | 只在视觉回归时用 |

本仓库的 `*_test.go` 里大量出现 `wantY: 123.45` 这类断言，
而不是"哪一页第几个像素是黑的"。

### 容差

浮点坐标必须带容差：

```
abs(got - want) <= 0.01   // pt
```

**不要用完全相等**。反例：`indent == 0` 的判断如果写成 `==`，
一个 `1e-17` 的浮点残差就会让它走错分支。

### 视觉回归的正确用法

只在"整体观感"上用它，且：

```
① 固定字体（把字体文件纳入仓库或固定版本）
② 固定 DPI 与缩放
③ 允许小范围差异（perceptual diff，阈值而非精确）
④ 失败时输出并排图，便于人眼判断
```

### 实现难点与验证方法

| 陷阱 | 症状 | 验证 |
|---|---|---|
| 用截图做主要断言 | 天天红、无法定位 | 断语义量 |
| 浮点直接 `==` | 随机失败 | 容差 |
| 断言"总像素数" | 过了但内容错 | 断结构化量 |
| 字体不固定 | 换机器全红 | 固定字体版本 |

---

## 14.2 运行时观测与诊断机制 {#ch-14-2}

> **前置**：[12.7 前端交互](part11-render.html#ch-12-7) · [13.4 命中测试](part12-edit-product.html#ch-13-4)
> **相关**：[14.4 故障速查表](#ch-14-4)

### 技术问题

有一类 bug **无法靠读代码发现**：

- 光标位置偏了半像素；
- 滚动位置莫名变化；
- 页面无响应（不报错）；
- 页面白屏（错误被吞）。

它们只能在真实浏览器里"**测量**"。这一节是这类测量的方法论。

### 页内自检脚本

不要用"Python/Node 侧反复 `evaluate` 轮询"的方式：
主线程一冻，`Runtime.evaluate` 就永久挂起，而你连"它冻了"都读不到。

正确做法是**把自检逻辑注入页面内**，让页面自己测完自己报：

```js
// addInitScript 注入；只发一次，不阻塞
setInterval(() => { if (!window.__probe) start(); }, 10);

function start() {
  window.__probe = 1;
  // ① 等就绪（判据要基于真实存在的字段）
  // ② 操作
  // ③ 采样
  console.log('PROBE ' + JSON.stringify(out));
}
```

外层只 `page.on("console")` 收集。**心跳**另加一条 `setInterval(log, 1000)`，
用来判定"页内还活着 / 何时冻结"。

### 判据必须先 dump 一次

实测记录：曾用 `state().silentPageCount` 当就绪判据，而**该字段根本不存在** ⇒ 恒 0 ⇒
永远等不到"连续 5 次非零且不变" ⇒ 探针静默挂死。

规则：

```
① 先 dump 一次 Object.keys(state()) 与全部字段值
② 确认哪个字段真的在动
③ 再写轮询条件（最好两个字段同时满足）
```

### 进度文件二分

探针"无输出、无异常、进程活着"时：

```
每步 log 到文件（不是只 print）
每次注入后紧跟一次 evaluate('1+1')  ← 主线程一冻这行就不返回
文件最后一行 = 出问题的那一步
```

**`wait_for_timeout` 不能证明页面活着** —— CDP 侧计时照样返回，只有 `1+1` 算出来才算活。

### 打桩的三条纪律

| 纪律 | 原因 |
|---|---|
| 异步语义的方法**一律返回 Promise** | 前端直接 `.catch`，返回 `undefined` ⇒ 白屏 |
| 兜底 Proxy 要赋值给页面真正持有的引用 | `return new Proxy(P)` 而 `window.penpilot = P` ⇒ 兜底无效 |
| `addInitScript` 每次导航都会重跑 | 里面清 `localStorage` 会把刚保存的偏好抹掉 |

### 区分"应用滚动"与"浏览器滚动"

```
打桩 scrollTop 的 get/set（并转发原生 descriptor）
打桩 focus / scrollIntoView / scrollTo / scrollBy（各带 stack）
监听 scroll 事件并记录 activeElement
```

判据：**`scrollTop` 变了但没有任何 setter/API 被调用 ⇒ 浏览器自己滚的**
（聚焦 scroll-into-view、滚动锚定）。

注意 `focus({ preventScroll: true })` **只能挡浏览器原生滚动**，
挡不住应用自己的 `scroll()` —— 曾因此在修完 `preventScroll` 后仍然复现。

### 实现难点与验证方法

| 陷阱 | 症状 | 验证 |
|---|---|---|
| 外层轮询取状态 | 页面冻结时彻底失联 | 页内自检 + console |
| 判据字段不存在 | 探针静默挂死 | 先 dump |
| 只打桩 `scrollTop` | 漏掉应用调 `scroll()` | 打全 API |
| 打桩返回非 Promise | 整页白屏 | 一律 Promise |
| initScript 清 storage | 偏好被抹 | 别在里面清 |

---

## 14.3 性能基准测试与回归验证 {#ch-14-3}

> **前置**：[11.13 性能](part10-layout.html#ch-11-13)
> **相关**：[14.1](#ch-14-1)

### 技术问题

性能优化如果没有基线，就无法判断"变快了没有"，甚至可能整体变慢而局部变快。

### 流程

```
① 建基线（go test -bench，记录 alloc 与 ns/op）
② pprof 找热点（cpu + alloc 两路）
③ 改一处
④ 重测同一基线
⑤ 数字写进报告（*_perf_report.md）
```

仓库根目录的 `docx_perf_report.md`、`pdf_perf_report.md`、`office_perf_report.md`、
`xlsx_formula_perf_report.md` 就是这套流程的存档 —— **它们是资产，不是垃圾**。

### 复杂度的快速判断

```
输入 ×2 → 时间 ×2  ⇒ 线性（好）
输入 ×2 → 时间 ×4  ⇒ 平方（要查）
输入 ×2 → 时间 ×1  ⇒ 可能被缓存掩盖（要查缓存键）
```

### 回归的守卫

```
① 大文档样本纳入测试（不必每次跑，但发布前跑）
② 设"耗时上限"断言（宽松，只为抓数量级退化）
③ 内存峰值也设上限（大文档的 cliff 常是内存而非 CPU）
```

### 实现难点与验证方法

| 陷阱 | 症状 | 验证 |
|---|---|---|
| 没基线就优化 | 不知道快没快 | 先 bench |
| 只看 ns/op | GC 停顿时好时坏 | 看 alloc + P99 |
| 用小样本外推 | 大文档仍卡 | 真实大样本 |
| 报告不写数字 | 下次重复劳动 | `*_perf_report.md` |

---

## 14.4 典型故障索引与问题定位 {#ch-14-4}

> **前置**：全书各章
> **相关**：[附录 D 完整总表](appendix.html#app-d) · [附录 F 故障现象与定位方法索引](appendix.html#app-f)

### 技术问题

同一个坑会以不同面貌反复出现。这一节按**共性**把它们归类 ——
记住类别比记住个案更有用。

### 七类坑

| 类别 | 共性 | 典型表现 |
|---|---|---|
| **① 三态** | "未设置" ≠ "设为 0/空" | toggle 的 unset/on/off；`indent=0` 被继承覆盖 |
| **② 编码切换** | 标志位表示"接下来怎么解"，不是"压了没有" | `fcCompressed`；`\'hh` 的代码页 |
| **③ 索引空间** | 两套坐标混用 | 语义地址 vs hitmap（[10.7](part09-model.html#ch-10-7)） |
| **④ 生命周期** | 缓存/对象的存活期不一致 | 排版缓存不同步失效（[11.11](part10-layout.html#ch-11-11)） |
| **⑤ 异步契约** | 调用方式与真实实现不符 | IPC 桥必须返回 Promise（[13.9](part12-edit-product.html#ch-13-9)） |
| **⑥ 边界哨兵** | 特殊值表示"不存在" | `0xFFFFFFFF` 表示"无 KF8 段"（[7.5](part06-ebook.html#ch-7-5)） |
| **⑦ 递归状态** | 共享可变状态被递归复用 | 全局正则 `lastIndex` 被重置（[9.3](part08-lightweight-text.html#ch-9-3)） |

### 三条通用排查动作

```
① 先看"这个值有没有别的合法含义"（三态/哨兵）
② 再确认"这两处用的是不是同一个坐标空间"
③ 最后查"共享可变状态有没有被复用"（递归/缓存/全局）
```

### 实现难点与验证方法

| 陷阱 | 症状 | 验证 |
|---|---|---|
| 记个案不记类别 | 同类坑反复踩 | 按类归纳 |
| 只看症状不看机制 | 修了症状根因还在 | 追到机制层 |
| 不写下来 | 半年后重踩 | 总表 + 附录 D |

---

## 14.5 内存管理优化：零拷贝、对象池与缓存控制 {#ch-14-5}

> **前置**：[3.1 ZIP/OPC](part02-foundation.html#ch-3-1) · [11.11 缓存失效](part10-layout.html#ch-11-11) · [11.x 光栅](part11-render.html#ch-12-1)
> **相关**：[17.2 回滚边界](part16-sandbox-diff.html#ch-17-2)

### 技术问题

一份 200 MB 的 docx，里面 190 MB 是图片，用户改了一个段落的对齐方式。

如果实现方式正确，这次保存应该只重新压缩 `document.xml`（几十 KB），
其余 190 MB **一个字节都不变**。如果实现方式错误，它会把 190 MB 解压再压回去：

- 白烧几百毫秒 CPU（每次按键）；
- **产物字节面目全非** —— 于是 [17.3](part16-sandbox-diff.html#ch-17-3) 的字节账彻底失效；
- 压缩器换了实现或版本时，可能压出不同结果，甚至触发下游工具的不一致。

这不是"性能优化"，这是**正确性**。

### 实现算法一：原始字节透传

```go
// 未改的条目走 CreateRaw + OpenRaw（拷贝**已压缩**字节），不解压也不重压。
func editorOoxmlMemCopyOne(zw *zip.Writer, f *zip.File) error {
    h := f.FileHeader
    raw, err := f.OpenRaw()          // 拿压缩后的原始数据
    ...
    fw, err := zw.CreateRaw(&h)      // 按原始 FileHeader 写回
    ...
    io.Copy(fw, raw)
}
```

改过的那个部件走另一条路（**必须**重压）：

```go
h.Method = zip.Deflate
// 大小/CRC 交给 zip.Writer 在 Close 时按实际写入重算（CreateHeader 会清零）。
fw, err := zw.CreateHeader(&h)
```

三个值得单独记住的细节：

**细节一：为什么把"搬一个条目"抽成函数。**
源码原话：

> 之所以要抽出来：重拼（换内容）与新增（插一条）都要把一大堆没动的条目搬过去，
> 而「搬」的写法一旦有两份，就很容易只在一处改成 `CreateRaw`、另一处退回 `CreateHeader`
> —— 那种偏差在功能上完全看不出来，**只表现为每次保存都白烧 CPU 且包字节全变**。

**细节二：新增条目必须追加到末尾。**

> OPC 不要求条目有序（`[Content_Types].xml` 排第一只是 Office 的习惯），
> 而「原地原样拷贝 + 末尾追加」是唯一能保证未改条目**字节级不变**的写法。

**细节三：同名条目必须拒绝。**

> 插入的语义是「新增」，撞名说明调用方给的随机名没起作用 ——
> 这时**默默覆盖掉已有条目**正是最难排查的那种破坏。

**收尾必检**：每次重拼后跑一次 `editorOoxmlMemCheckPackage(out)`，不通过就整次失败。
写出一份"能生成但打不开"的包，是最坏的失败形态。

**上限**：`editorOoxmlMaxPart` 同时守在**三处** —— 请求体（新内容）、请求体（整包）、
以及单个部件解压后的大小。第三处是防 zip bomb：`UncompressedSize64` 与
`io.LimitReader(rc, max+1)` 双保险。

#### 同一个原则的另一个形态：图片也走原字节

重拼包时"不改的部件字节能级不变"，推广到资源层就是：**能不能不转码**。

```go
// display/assets.go:204
// PassthroughEncoded 判定这份字节本身是否已是浏览器可直显的合法编码。
// 是 → ��原本字节入资产表；不是 → 调用方回落常规编码。
func PassthroughEncoded(raw []byte) (mime string, ok bool)
```

它在 `pptx` 上的效果是 **121 倍**：

| 指标 | 转码路径（基线） | 直通路径 | 变化 |
|---|---:|---:|---|
| `wall_ms` | 29,979 | **247** | −99.2% |
| `total_alloc_mb` | 1,331 | **92.8** | −93.0% |

pprof 直接指出了钱花在哪：`image/png.(*Encoder).Encode` 累计 **1,383.19 MB**、
`base64.EncodeToString` **511.28 MB**、`flate.findMatch` **12.53 s**。
根因可以概括为：

> 图片唯一的消费者是"让浏览器显示"，但服务端做了完整的
> `Decode → 重采样 → png.Encode → base64`。

⚠ **直通必须带判据，不是"跳过处理"**。必须回落的三类：

| 必回落 | 原因 |
|---|---|
| 图表光栅化产物 | 源是矢量指令，现画的位图本来就不在文件里 |
| EMF / WMF / SVG | 浏览器不认这些格式，必须 Go 侧光栅化 |
| 超绝对像素上限的巨图 | 要先限尺寸，否则解码就 OOM |

判定函数是 `imageFormatByContent`（`docx/image_format.go:17`）：它的前身为拿一个 MIME 字符串
而调 `image.Decode` 整图解码，换成 `bytes.TrimSpace` + `image.DecodeConfig`（只读文件头）后：

```
image.NewYCbCr   317.69 MB → 10.57 MB   （−96.7%）
image.NewNRGBA    44.62 MB → 21.55 MB
```

⇒ **一个函数只为拿一个字符串，代价是 300 MB。** 详见 [18.5](part17-architecture-perf.html#ch-18-5)。

### 实现算法二：对象池 —— 置 nil 不是洁癖

```go
var paintCmdSlicePool = sync.Pool{ New: func() any {
    s := make([]PaintCmd, 0, 32); return &s } }

func releasePaintCmds(p *[]PaintCmd) {
    for i := range *p { (*p)[i] = nil }   // ★ 逐元素置 nil
    *p = (*p)[:0]
    paintCmdSlicePool.Put(p)
}
```

对比同一文件里的另一个池：

```go
func releaseLayoutRuns(p *[]layoutRun) {
    *p = (*p)[:0]        // 不置 nil
    layoutRunSlicePool.Put(p)
}
```

**同样是 `sync.Pool`，一个置 nil 一个不置，区别在元素类型**：

- `PaintCmd` 是引用型（可能指着图片/字体/资源表），不置 nil ⇒ 池里长期钉着整页资源
  ⇒ `sync.Pool` 从"减少分配"变成"内存泄漏"；
- `layoutRun` 是值类型，不含指针 ⇒ 置 nil 既无对象可断，也没有意义。

> **通用判据**：池的释放函数要不要清元素，只看**元素里有没有引用外部对象**。
> 有就清（否则钉住整棵树），没有就不清（清了是白干）。

池的另一个前提：**取出来的切片必须先 `[:0]`**，不能假设是空的。
`sync.Pool` 的语义是"可能拿到，也可能拿到别人用过的"，任何"内容为零"的假设都是 bug。

### 实现算法三：缓存预算 —— 三道不同层级的闸

页缓存有三层，各自的判据完全不同：

| 层 | 常量 | 判据 | 满时策略 |
|---|---|---|---|
| 单次导出 | `editorCBZExportBudgetMs = 250` | **时间** | 至少出 1 页，之后按剩余预算收工 |
| 单源页缓存 | `editorCBZPageCacheMax = 8` | **条数** | FIFO |
| 会话页块 | `editorPageCacheMaxBytes = 96 << 20` | **字节** | 按"离最近视口最远"逐出 |

**为什么第一层是"时间"而不是"数量"**：

> `ExportRange` 在 `s.mu` 下被调用，一页位图的解码 + 编码可以是数百毫秒（大页扫描图），
> 一批 8 页都撞上重页就会**压住 `/pages` 的滚动请求**。
> 至少出 1 页保证有进展，之后按剩余预算提前收工，把锁还给会话层。

这是"持锁时间"作为稀缺资源来调度的典型例子：**超时预算不是为了快，是为了不解锁别人。**

**为什么第二层是 8 条 FIFO 而不是 LRU**：

> 一页显示记录本身很小（一条 `OpImage` + 资源表），位图以 data URL 挂在 `Assets` 里；
> 漫画页按落位像素（150dpi 页盒）编码后通常几百 KB，8 页量级几 MB，
> **远小于会话层的页块缓存上限（96 MB），故只做「抵消滚动时的重复解码」**，
> 不做字节级核算。FIFO 而不是 LRU：**视口滚动的访问模式本就是顺序的**。

两层缓存用两种判据，是因为它们在**两个不同的尺度上**起作用：
小缓存只需抵消"上下翻一页"的重复解码（顺序访问，FIFO 最优）；
大缓存要防总量失控（必须字节核算）。

**为什么逐出到 75% 而不是 100%**：

```go
target := editorPageCacheMaxBytes * 3 / 4
for _, c := range cands {
    if total <= target { break }
    delete(s.blocks, c.page)
    total -= c.size
}
```

如果逐出到恰好 100%，那么"再多看一页"就会立刻再触发一次逐出 —— 每翻一页付一次
全表遍历的成本。留 25% 余量是**抗抖动**，不是浪费。

**逐出与失效是两件事，不能混**：

```go
// invalidateFromLocked 废弃 [first, encodedTo) 的页块并回退编码前沿。
func (s *editorSession) invalidateFromLocked(first int) { ... s.encodedTo = first }

// evictPageCacheLocked 缓存超限时按「离最近视口最远」逐出。
func (s *editorSession) evictPageCacheLocked() { /* 只 delete，不动 encodedTo */ }
```

`invalidateFromLocked` 动 `encodedTo`（**正确性**：几何变了，之后的页块全都作废），
`evictPageCacheLocked` 不动（**只影响再回看的 CPU**）。
若逐出也回退 `encodedTo`，编码前沿会永远原地踏步。

而 `invalidateFromLocked` 本身还有一条硬约束：

> 页盒几何变化只影响「首个变化页及其之后」…… **绝不能一变就整体回零**：
> approx 追高时页高每批都在细化，**整体回零会让 `encodedTo` 永远停在 0**，
> pump 与 `/pages` 都无法前进。

"永远停在 0"是个很典型的死锁形态：每次细化都全量作废 ⇒ 永远没有一页是"稳定可用"的。

#### 第四道闸：像素缓存的字节上限

除了页缓存，图片解码后的像素也得有预算。

```go
// docx/layout_image_cache.go:40
const defaultDecodedImageCacheLimit = 64 << 20   // 64 MB，单 File 局部
```

两个要素决定了它能不能真的省下来：

**① 键必须是 `PartPath`，不能是 `rId`。**
那份 121 页的样本里有 **103 个 `headerReference` + 118 个 `footerReference`**，
而 `word/media/` 下只有 42 个文件 —— 典型情形是 **47 个页眉页脚关系全指向同一张
`word/media/image2.jpeg`**。用 `rId` 做键，47 个引用各缓存一份同样的像素：
缓存"命中率"看着很高，内存翻 47 倍。

⇒ 通用判据：**缓存的键必须是「内容的身份」，不是「引用的身份」。**
同理，同一张图在不同尺寸下重采样后的位图必须分开缓存（键里要带尺寸）。

**② 预算要按"字节"不按"条数"。**
条数无法约束内存（一条可能是 4 KB 图标，也可能是 200 MB 扫描页）；
字节预算 + LRU 才能给出上界。63 MB 与 65 MB 的图差别不大，
但 1 千个图标与 1 千张扫描页差 4 个数量级。

⇒ 这三个缓存（页块 / 字形 / 像素）的预算单位分别是
**条数（8）· 分片 FIFO · 字节（64 MB）**——
选择依据是"哪一维的分布最均匀"，而不是统一抄一个。

### 实现算法四：字体字节共享 —— 三层，只有中间那层能共享

```js
// crossOriginIsolated 时用 SharedArrayBuffer，主线程与 WASM Worker 共读同一份 SFNT，
// 避免 Transferable 掏空后再 slice 第二份；file:// 无 COI 时回退独立 ArrayBuffer。
// Go 线性内存仍各拷一份 pin（WASM 堆无法直接映射 SAB），共享发生在 JS↔Worker 通道。
```

三层分别是什么：

| 层 | 能否共享 | 原因 |
|---|---|---|
| JS 主线程 ↔ Worker | （有 COI 时） | `SharedArrayBuffer` |
| Go/WASM 线性内存 |  | WASM 堆无法直接映射 SAB，只能各拷一份 |
| `file://` 打开（无 COI） |  | 浏览器直接禁用 SAB |

判据函数把三态处理对了：

```js
function canShare() {
  if (typeof SharedArrayBuffer === 'undefined') return false;
  if (typeof crossOriginIsolated !== 'undefined' && !crossOriginIsolated) return false;
  return true;
}
```

`crossOriginIsolated` **未定义**时按"可以"处理（老浏览器/非浏览器宿主），
这是**向后兼容的乐观默认** —— 如果按"不可以"，老宿主上永远走慢路径。

而 `adopt()` 的第一句是"同 key 已存在则复用"，key 是 `family + bold + italic`。
这条**槽位键而非内容键**的设计让同一份 `embedRegular` 可以被 Regular/Bold 槽共享引用
（ECMA-376 §18.8.3.10 `w:embedRegular` 常只嵌一份 Regular）。

### 实现难点与验证方法

| 陷阱 | 症状 | 验证 |
|---|---|---|
| 只在一处用了 `CreateRaw` | 功能全对，但每次保存白烧 CPU、包字节全变 | 改一个小段落保存，比对未改条目的 CRC |
| 池释放不置 nil | 内存不降反升（钉住了整页资源） | 反复排版同一文档，看 RSS / WASM heap |
| 逐出也回退编码前沿 | 编码前沿永远不前进（页面永不出） | 断言 `encodedTo` 单调不减（除显式 invalidate） |
| 缓存上限当硬阈值 | 每加一页触发一次全表逐出 | 统计逐出次数 / 页数比 |
| 上限只守在请求体 | 单个部件解压后爆内存（zip bomb） | 构造声明 1 GB 的条目 |

---

## 14.6 多运行环境下的宿主隔离机制 {#ch-14-6}

> **前置**：[13.9 Electron/VSCode 宿主](part12-edit-product.html#ch-13-9) · [13.10 构建分层](part12-edit-product.html#ch-13-10)
> **相关**：[16.2 工具契约](part15-agent-tools.html#ch-16-2)

### 技术问题

同一份内核，要被三个宿主使用：浏览器直开（`file://` 或本地服务）、Electron 壳、VSCode Webview。
它们的能力集合不一样：

| 能力 | 浏览器 | Electron | VSCode Webview |
|---|---|---|---|
| `SharedArrayBuffer` | 需 COI | 通常可用 | 取决于配置 |
| 写回磁盘 | 需下载/保存对话框 | IPC | 扩展 API |
| 原生菜单/快捷键 | 无 | 有 | 有 |
| 文件路径 | 无真实路径 | 有 | 有（虚拟） |

问题不在"能力不同"（那是必然的），而在**同一件事有三份实现时，它们的结论必须一致**。

三份实现永远不可能靠"对齐"保持一致 —— 只能靠**只有一个出口**。

### 架构：唯派发出口 + 唯一裁决点

```js
/**
 * 一句话：**三层界面与快捷键只有这一个出口，而它自己不带任何裁决逻辑。**
 *   · 裁决永远发生在 `capability-gate.js` 的 `guard(op, what)`。
 *     本模块**不读** `allowedOps`，一行都不读。
 *   · 执行永远落在内核既有命令上（`bridge.execute(name, value)`）。
 *     本模块**不碰**编辑器模型，也不自己实现「加粗」这种动作。
 *   · 于是「同一条命令从功能区 / 悬浮层 / 属性面板 / 快捷键进来结果一致」
 *     不是靠四份实现对齐出来的，而是因为**四者最终都是同一次 `invoke(id)`**。
 */
```

这里最值得学的是**"本模块不读 allowedOps，一行都不读"**这句话的存在理由。

它不是洁癖，它防的是一种具体的腐化路径：

```
第 1 天：总线里加一句 if (allowedOps.includes(op)) 快速判断 —— 看起来是优化
第 2 天：某个面板为了"提前变灰"自己读了一次 allowedOps
第 3 天：两处判断出现分歧（一处漏了 hasFeature，一处漏了 canWriteBack）
结果：按钮亮着但点了拒、或者按钮灰了但快捷键能用
```

**裁决必须只有一处**，第二处哪怕只是"提前问一下"都是隐患。
所以 `guard(op, what)` 是唯一入口，且它自己负责给中文原因（含"为什么不能"），
总线不补文案 —— 文案分两处写，必然有一天只有一处被更新。

### 为什么快捷键也要走总线

本章有一处与一般判断不同：内核 canvas-editor **自己就带一套编辑快捷键**
（Ctrl+B/I/U/L/E/R/J、Ctrl+Z/Y …），而且它是按"可编辑"前提**直接执行**的。

不接管会怎样？用户按 Ctrl+S 会**弹出浏览器的保存对话框**；按 Ctrl+B 会**静默改了文档**。

所以本层的价值**不在重新实现这些动作**，而在**在它之前插一道能力裁决**：

> 档位不允许时，内核那一下必须在**抵达之前**就被拦掉，并给出中文原因。

这就引出了三个必须理解的取舍。

### 取舍一：放行之后仍要 `preventDefault + stopPropagation`

```js
if (ev.preventDefault) ev.preventDefault();
if (ev.stopPropagation) ev.stopPropagation();
```

源码原话：

> 裁决**放行**时本层仍然自己执行一次（`invoke` → `run` → `bridge.execute`），
> 并把事件 `preventDefault()` + `stopPropagation()`，**绝不让内核再执行一遍 ——
> 双击加粗等于没加粗**。

这是最容易忘的一条：**"拦下被拒的"直观上很好记，"拦下已放行的"才是 bug 源头。**
被拒不执行最多是"按了没反应"，已放行执行两次是"按一次加粗、再加粗回来" —— 表现为"失灵"。

配套的验证：`run` 指向的方法必须与内核快捷键绑的是**同一个**（`executeBold` 就是 `executeBold`），
这一点由 `tools/command_bus_smoke.cjs` 逐条对核。

### 取舍二：`bind: false` —— 登记但不接管

```js
if (!c || !c.bind) return;              // 只登记不接管
```

适用场景：内核已经在管、且本层没有增益可言的键（`Ctrl+F` 查找）。

为什么还要登记？为了 `list()` 与可发现性（快捷键面板、帮助）。
**"这条命令存在"与"这个键归我管"是两件事**，用 `bind` 显式分开。

### 取舍三：键位冲突的判据是"内核这个键做什么"

> 键位冲突的判据是「内核这个键**做什么**」，不是「这个键有没有被占」。
> `Ctrl+J` 被内核占为两端对齐，那是**真实功能**，本层不得为了新功能把它夺走。

这两种判据的差别在于：

- 「有没有被占」⇒ 只要冲突就换键 ⇒ 你会逐步把内核的编辑快捷键全抢光，
  用户从 Word 带来的肌肉记忆全部失效；
- 「它做什么」⇒ 只有当这个键位**在本产品里没有真实语义**时才可用。

**通用判据**：快捷键是用户资产，不是实现细节。抢一个键位的代价，等于让用户重学一次。

### 实现难点与验证方法

| 陷阱 | 症状 | 验证 |
|---|---|---|
| 放行后不 `stopPropagation` | 按一次加粗等于没加粗 | 逐条对核 `run` 与内核绑定是否同一个函数 |
| 面板自己读 `allowedOps` | 按钮亮着但点了拒 / 按钮灰了但快捷键能用 | 全局搜 `allowedOps`，只允许出现在 `capability-gate.js` |
| 用"有没有被占"判冲突 | 逐步抢光内核快捷键 | 冲突列表里每条都要能说出"它做什么" |
| 在 `file://` 下假设有 SAB | 字体池走 SAB 分支后整页崩 | 见 [14.5](#ch-14-5) 的 `canShare()` 三态 |
| 桥接方法返回 `undefined` | 首屏白屏（前端 `.catch()` 直接炸） | 所有异步语义方法必须返回 Promise |

---

## 本章小结

1. 保真度测试**断语义量**（y 坐标、行数、分页位置），截图只做辅助；浮点用容差。
2. 探针三原则：**页内自检 + 先 dump 再写判据 + 进度文件二分**。
3. 打桩三纪律：**返回 Promise**、兜底要给页面真正持有的引用、`addInitScript` 每次导航重跑。
4. 基准流程：**先基线、再 pprof、改一处、重测**；复杂度用"规模 ×2 → 时间 ×?" 判断。
5. 所有坑可归为七类：三态、编码切换、索引空间、生命周期、异步契约、边界哨兵、递归状态。
6. **零拷贝是正确性问题不只是性能**：未改的部件必须字节级不变（`CreateRaw`/`OpenRaw`），否则字节账失效。
7. **对象池要不要清元素，只看元素里有没有引用外部对象**；缓存的三层闸分别按时间、条数、字节，且逐出 ≠ 失效。
8. **多端一致性只能靠"唯一出口 + 唯一裁决点"**；快捷键放行之后仍要 `preventDefault + stopPropagation`。

第三卷到此结束。接着进入**第四卷：AI 原生内核与实现难点** ——
[第十五章](part14-ai-bridge.html) 讲确定性内核与概率性模型的桥接。
