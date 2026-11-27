---
title: "怎么读这本书"
book: "false"
date: "2026-11-27"
tags: ["Office", "文档引擎"]
---

<div class="qr-float">{% include qr.html %}</div>

# 《手搓 Office 内核》

> 副题：**从字节到像素**——用 Go 实现一个能打开、能排版、能编辑、能回写、还能交给 AI 改的文档引擎
>
> 这不是一本"API 用法书"，而是一本**逆向工程 + 引擎构造**手记：
> 每个结论背后都有本仓库的一段代码、一条测试、或者一次真实的"打不开"事故。

---

## 怎么读这本书

| 你是 | 走这条路线 |
|---|---|
| **就想搞清楚"这文件到底是什么"** | [0.1 为什么手搓](part00-intro.html#ch-0-1) → [第 1 部 格式全景](ch01-format-map.html) → [1.5 格式身份证表](ch01-format-map.html#ch-1-5) → 直接跳到你关心的那一族 |
| **要动手写解析器** | [第 1 部](ch01-format-map.html) → [第 2 部 通用地基](part02-foundation.html) → 你那一族 → [第 9 部 中间表示](part09-model.html) |
| **要做"能看"** | 同上，然后跳到 [第 10 部 排版](part10-layout.html) → [第 11 部 绘制](part11-render.html) |
| **要做"能改"** | 上面全部 + [第 12 部 回写与产品化](part12-edit-product.html) |
| **要给 AI 改文档** | [第 14 部 为什么不能直接喂 XML](part14-ai-bridge.html#ch-14-1) → [14.2 不可变寻址](part14-ai-bridge.html#ch-14-2) → [第 15 部 原子工具](part15-agent-tools.html) → [第 16 部 事务与回滚](part16-sandbox-diff.html) |
| **要做性能 / 进大厂面** | [13.5 零拷贝与缓存预算](part13-methodology.html#ch-13-5) → [13.6 多端宿主隔离](part13-methodology.html#ch-13-6) → [17.3 增量重算](part17-architecture-perf.html#ch-17-3) → [17.5 病态基线](part17-architecture-perf.html#ch-17-5) → [17.6 一字之差 8.8 倍](part17-architecture-perf.html#ch-17-6) |
| **只是踩坑了来查** | [附录 D 踩坑总表](appendix.html#app-d) → [附录 F 症状速查](appendix.html#app-f) → [事故解剖室](postmortems.html) |
| **就想马上动手** | [附录 G 动手实验台](lab.html)：L1 拆包 / L2 命令行 / L3 探针 / L4 加工具 |
| **读不下去，先要个直觉** | [心智模型集](mental-models.html)：8 个类比，每个都能直接对应到一节正文 |

---

## 全书链接地图

**上卷《格式与解析》——把任意字节变成统一的中间表示**

| 部 | 文件 | 章节 |
|---|---|---|
| 0 导读 | [part00-intro.md](part00-intro.html) | [0.1](part00-intro.html#ch-0-1) · [0.2](part00-intro.html#ch-0-2) · [0.3](part00-intro.html#ch-0-3) |
| 1 格式全景与规范参考 | [ch01-format-map.md](ch01-format-map.html) | [1.1](ch01-format-map.html#ch-1-1) · [1.2](ch01-format-map.html#ch-1-2) · [1.3](ch01-format-map.html#ch-1-3) · [1.4](ch01-format-map.html#ch-1-4) · [1.5](ch01-format-map.html#ch-1-5) · [1.6](ch01-format-map.html#ch-1-6) · [1.7](ch01-format-map.html#ch-1-7) · [1.8](ch01-format-map.html#ch-1-8) |
| 2 通用地基 | [part02-foundation.md](part02-foundation.html) | [2.1](part02-foundation.html#ch-2-1) · [2.2](part02-foundation.html#ch-2-2) · [2.3](part02-foundation.html#ch-2-3) · [2.4](part02-foundation.html#ch-2-4) · [2.5](part02-foundation.html#ch-2-5) · [2.6](part02-foundation.html#ch-2-6) |
| 3 OOXML 家族 | [part03-ooxml.md](part03-ooxml.html) | [3.1](part03-ooxml.html#ch-3-1) · [3.2](part03-ooxml.html#ch-3-2) · [3.3](part03-ooxml.html#ch-3-3) · [3.4](part03-ooxml.html#ch-3-4) · [3.5](part03-ooxml.html#ch-3-5) · [3.6](part03-ooxml.html#ch-3-6) · [3.7](part03-ooxml.html#ch-3-7) · [3.8](part03-ooxml.html#ch-3-8) · [3.9](part03-ooxml.html#ch-3-9) |
| 4 二进制 Office 逆向 | [part04-binary-office.md](part04-binary-office.html) | [4.1](part04-binary-office.html#ch-4-1) · [4.2](part04-binary-office.html#ch-4-2) · [4.3](part04-binary-office.html#ch-4-3) · [4.4](part04-binary-office.html#ch-4-4) · [4.5](part04-binary-office.html#ch-4-5) |
| 5 PDF 解析 | [part05-pdf.md](part05-pdf.html) | [5.1](part05-pdf.html#ch-5-1) · [5.2](part05-pdf.html#ch-5-2) · [5.3](part05-pdf.html#ch-5-3) · [5.4](part05-pdf.html#ch-5-4) · [5.5](part05-pdf.html#ch-5-5) · [5.6](part05-pdf.html#ch-5-6) |
| 6 电子书与帮助文档 | [part06-ebook.md](part06-ebook.html) | [6.1](part06-ebook.html#ch-6-1) · [6.2](part06-ebook.html#ch-6-2) · [6.3](part06-ebook.html#ch-6-3) · [6.4](part06-ebook.html#ch-6-4) · [6.5](part06-ebook.html#ch-6-5) · [6.6](part06-ebook.html#ch-6-6) |
| 7 漫画、扫描书与元文件 | [part07-comic-metafile.md](part07-comic-metafile.html) | [7.1](part07-comic-metafile.html#ch-7-1) · [7.2](part07-comic-metafile.html#ch-7-2) · [7.3](part07-comic-metafile.html#ch-7-3) · [7.4](part07-comic-metafile.html#ch-7-4) · [7.5](part07-comic-metafile.html#ch-7-5) |
| 8 轻量文本格式 | [part08-lightweight-text.md](part08-lightweight-text.html) | [8.1](part08-lightweight-text.html#ch-8-1) · [8.2](part08-lightweight-text.html#ch-8-2) · [8.3](part08-lightweight-text.html#ch-8-3) · [8.4](part08-lightweight-text.html#ch-8-4) |

**中卷《模型与排版》——把模型变成几何与像素**

| 部 | 文件 | 章节 |
|---|---|---|
| 9 统一中间表示 | [part09-model.md](part09-model.html) | [9.1](part09-model.html#ch-9-1) · [9.2](part09-model.html#ch-9-2) · [9.3](part09-model.html#ch-9-3) · [9.4](part09-model.html#ch-9-4) · [9.5](part09-model.html#ch-9-5) · [9.6](part09-model.html#ch-9-6) · [9.7](part09-model.html#ch-9-7) |
| 10 排版引擎 | [part10-layout.md](part10-layout.html) | [10.1](part10-layout.html#ch-10-1) · [10.2](part10-layout.html#ch-10-2) · [10.3](part10-layout.html#ch-10-3) · [10.4](part10-layout.html#ch-10-4) · [10.5](part10-layout.html#ch-10-5) · [10.6](part10-layout.html#ch-10-6) · [10.7](part10-layout.html#ch-10-7) · [10.8](part10-layout.html#ch-10-8) · [10.9](part10-layout.html#ch-10-9) · [10.10](part10-layout.html#ch-10-10) · [10.11](part10-layout.html#ch-10-11) · [10.12](part10-layout.html#ch-10-12) · [10.13](part10-layout.html#ch-10-13) |
| 11 绘制与输出后端 | [part11-render.md](part11-render.html) | [11.1](part11-render.html#ch-11-1) · [11.2](part11-render.html#ch-11-2) · [11.3](part11-render.html#ch-11-3) · [11.4](part11-render.html#ch-11-4) · [11.5](part11-render.html#ch-11-5) · [11.6](part11-render.html#ch-11-6) · [11.7](part11-render.html#ch-11-7) · [11.8](part11-render.html#ch-11-8) |

**下卷《编辑与产品化》——把像素变回可编辑、可保存的产品**

| 部 | 文件 | 章节 |
|---|---|---|
| 12 编辑、回写与产品化 | [part12-edit-product.md](part12-edit-product.html) | [12.1](part12-edit-product.html#ch-12-1) · [12.2](part12-edit-product.html#ch-12-2) · [12.3](part12-edit-product.html#ch-12-3) · [12.4](part12-edit-product.html#ch-12-4) · [12.5](part12-edit-product.html#ch-12-5) · [12.6](part12-edit-product.html#ch-12-6) · [12.7](part12-edit-product.html#ch-12-7) · [12.8](part12-edit-product.html#ch-12-8) · [12.9](part12-edit-product.html#ch-12-9) · [12.10](part12-edit-product.html#ch-12-10) |
| 13 工程方法论、性能与宿主 | [part13-methodology.md](part13-methodology.html) | [13.1](part13-methodology.html#ch-13-1) · [13.2](part13-methodology.html#ch-13-2) · [13.3](part13-methodology.html#ch-13-3) · [13.4](part13-methodology.html#ch-13-4) · [13.5](part13-methodology.html#ch-13-5) · [13.6](part13-methodology.html#ch-13-6) |

**第四卷《AI 原生内核》——让概率性的调用者安全地操作确定性文档**

> 前三卷的世界是确定性的：同样的字节，永远同样的结果。
> 第四卷多了一个**概率性的调用者**：它可能选错工具、可能打转、可能自信地胡说。
> 这一卷不讨论"怎么让 AI 更聪明"，只讨论**怎么让它改坏了能撤回**。

| 部 | 文件 | 章节 |
|---|---|---|
| 14 确定性内核 × 概率性模型 | [part14-ai-bridge.md](part14-ai-bridge.html) | [14.1 为什么不喂 XML](part14-ai-bridge.html#ch-14-1) · [14.2 不可变寻址](part14-ai-bridge.html#ch-14-2) · [14.3 降维与回编](part14-ai-bridge.html#ch-14-3) |
| 15 Agent 原子工具设计学 | [part15-agent-tools.md](part15-agent-tools.html) | [15.1 死循环三道闸](part15-agent-tools.html#ch-15-1) · [15.2 工具五字段](part15-agent-tools.html#ch-15-2) · [15.3 快慢分离](part15-agent-tools.html#ch-15-3) |
| 16 事务、Diff 与人机回环 | [part16-sandbox-diff.md](part16-sandbox-diff.html) | [16.1 事务边界](part16-sandbox-diff.html#ch-16-1) · [16.2 回滚的诚实边界](part16-sandbox-diff.html#ch-16-2) · [16.3 三本账](part16-sandbox-diff.html#ch-16-3) · [16.4 人机回环](part16-sandbox-diff.html#ch-16-4) |
**第五卷《架构与性能硬仗》——复盘：这些机制为什么长成这样**

> 前四卷讲「这套东西长什么样」，这一卷讲「它是怎么变成现在这样的」。
> 每一节都从一个**具体的失败**或**一个具体的倍数**出发：
> 一次 4 GiB 的 OOM、一张被转码三次的图、一行只差 `Data!` 的公式。

| 部 | 文件 | 章节 |
|---|---|---|
| 17 架构演进与性能硬仗 | [part17-architecture-perf.md](part17-architecture-perf.html) | [17.0 演进谱系](part17-architecture-perf.html#ch-17-0) · [17.1 WASM → 服务端](part17-architecture-perf.html#ch-17-1) · [17.2 大文档 cliff](part17-architecture-perf.html#ch-17-2) · [17.3 增量重算](part17-architecture-perf.html#ch-17-3) · [17.4 内存战役](part17-architecture-perf.html#ch-17-4) · [17.5 病态基线](part17-architecture-perf.html#ch-17-5) · [17.6 一字之差 8.8 倍](part17-architecture-perf.html#ch-17-6) · [17.7 自以为在省](part17-architecture-perf.html#ch-17-7) · [17.8 把内核借出去](part17-architecture-perf.html#ch-17-8) |
**贯穿式侧栏（不占部号，任意处可跳读）**

| 文件 | 什么时候看 |
|---|---|
| [mental-models.md](mental-models.html) —— 心智模型集（8 个） | **读某部之前**：集装箱码头 / 四种房子 / 三层档案 / 灯光单 / 门牌号 vs GPS / 手术刀+实习生 / 围挡+验收单 … |
| [postmortems.md](postmortems.html) —— 事故解剖室（9 例） | **读完之后**：按「症状 → 误判 → 真因 → 判据」写，每例都指向真章节 |

**附录**

| 文件 | 内容 |
|---|---|
| [appendix.md](appendix.html) | [A 术语表](appendix.html#app-a) · [B 单位换算](appendix.html#app-b) · [C 嗅探决策树](appendix.html#app-c) · [D 踩坑总表](appendix.html#app-d) · [E 包结构速查](appendix.html#app-e) · [F 症状速查](appendix.html#app-f) |
| [lab.md](lab.html) | **G 动手实验台**：[L1 拆包](lab.html#lab-1) · [L2 命令行](lab.html#lab-2) · [L3 探针](lab.html#lab-3) · [L4 加工具](lab.html#lab-4) |

---

## 三根轴：全书共用的坐标系统

任何一段内容，都可以用这三根轴定位；**章节之间的跳转就是沿这三根轴走**。

### 轴一：解析深度 L0–L3（"我做到哪一步了"）

| 级别 | 名称 | 判据 | 产物 |
|---|---|---|---|
| L0 | 认得 | 只看头部 N 字节或成员名 | 一个枚举值 |
| L1 | 拆开 | 能列出 part / 流 / 记录段并取任意一段 | part 清单 + 偏移表 |
| L2 | 读懂 | 能映射到统一文档模型 | 段落/run/单元格/页对象 |
| L3 | 写回 | 只改必要部分、其余透传 | 新字节流 |

> **L1 是分水岭。** 绝大多数"打不开"死在这里（找不到 `word/document.xml`、
> 找不到 `WordDocument` 流、把 EXTH 121 的哨兵当成 KF8 段头），
> 而不是 L2 的语义问题。详见 [0.2 三条主线](part00-intro.html#ch-0-2)。

### 轴二：文档世界（"页从哪来"）

`flow` 流式 / `grid` 网格 / `canvas` 画布 / `fixed` 固定页。
世界决定引擎、能力上限、以及**哪些编辑在语义上成立**。
详见 [1.2 四种文档世界](ch01-format-map.html#ch-1-2)。

### 轴三：能力层级 Tier（"允许做什么"）

`只读批注` ⊂ `完全编辑`，`对象编辑` ⊂ `完全编辑`，但
**`单元格编辑` 与 `对象编辑` 互不包含**。
所以对外暴露的是 `AllowedOps()` 列表而不是等级名。
详见 [12.8 能力矩阵与门禁](part12-edit-product.html#ch-12-8)。

---

## 交叉引用约定

本书所有内部链接都锚在 `#ch-x-y` 上，与正文小节的标题编号一一对应，**改标题不会断链**：

```markdown
[2.2 OLE2 / CFB](part02-foundation.html#ch-2-2)
[10.3 断行算法](part10-layout.html#ch-10-3)
```

每章开头有 `> 前置：…`（读它之前最好先读哪些），
结尾有 `> 相关：…`（同一条机制在别处怎么出现）。
这两行是本书的"知识图谱"，**顺着读比顺着页码读更有效**。

典型的跳跃例子：

- 只想搞懂"为什么我的中文段落右侧参差不齐" →
  [10.3 断行](part10-layout.html#ch-10-3) → [10.2 字体度量](part10-layout.html#ch-10-2) → [2.6 单位](part02-foundation.html#ch-2-6)
- 只想搞懂"回写后 Word 报文件损坏" →
  [12.2 回写 OOXML](part12-edit-product.html#ch-12-2) → [3.9 关系网](part03-ooxml.html#ch-3-9) → [2.4 XML 层](part02-foundation.html#ch-2-4)
- 只想搞懂"为什么 PDF 里的中文复制出来是乱码" →
  [5.3 PDF 字体](part05-pdf.html#ch-5-3) → [2.5 编码](part02-foundation.html#ch-2-5)

---

## 体例

每章四节：

1. **问题** —— 这一层要解决什么；不解决会出现什么症状（用真实故障现象描述）。
2. **数据结构** —— Go 类型 / JSON 契约 / 文件头字段 / 不变量。
3. **算法** —— 伪码 + 复杂度 + 退化与畸形输入。
4. **陷阱与验证** —— 每条对应一个测试文件或一份样本。

引用的代码路径都是本仓库真实路径（`docx/`、`pdf/`、`display/` …），可以照着读。

---

## 配图

全书 34 张图，编号取所在小节号（`图 10-3` 就在 §10.3 里），分两类：

| 类别 | 数量 | 存放 | 特点 |
|---|---|---|---|
| 结构图 / 流程图 / 架构图 / 时序图 | 32 张 `.svg` | `assets/` | 纯手绘矢量，无外部字体依赖，能直接用文本编辑器打开改字 |
| 渲染实拍 | 2 张 `.png` | `assets/` | 本仓库自己的排版内核画出来的页面，未经任何二次排版 |

结构图只讲一件事：一张图对应一个「不画出来讲不清」的环节，配色有固定语义
（蓝＝数据通路，橙＝注意，红＝陷阱，绿＝修复，灰＝背景/缺席，紫＝宿主与文本型）。

矢量图里有两类画法：一类是**分层结构图**（一层的职责与它上一层的关系），
一类是**过程图**——流程图（判定顺序、四关先后）、架构图（谁调谁、共用什么）、
时序图（消息的先后与往返）。过程图只画「一次真实发生过的处理」，
每一条消息、每一个分支都能在源码或章节正文里找到出处。

渲染实拍是用来堵「你怎么证明这排版真是你自己画的」这个问题的：

- **图 10-3**（§10.3 断行）：中文断行、标点不落行首、中英混排、西文单词不断开；
- **图 11-5**（§11.5 位图后端）：标题层级、粗斜体、行内代码、列表悬挂缩进、引用缩进、等宽代码块、三线表格。

复现方式（生成的中间文件不随书提交）：

```bash
# 结构图：build/bookfigs/figs_{a,b,c,d,e,f}.py 各自 import figlib.py
python build/bookfigs/figs_e.py

# 渲染实拍：Markdown → docx → PNG，两步都走本仓库的 cmd
cmd.exe --input=build/bookfigs/shots/shot-mixed.md --cmd=export.docx --output=shot-mixed.docx
cmd.exe --input=shot-mixed.docx --cmd=render --format=png --output=shot-mixed_png
```

这三份测试文档（`shot-breaklines.md` / `shot-table.md` / `shot-mixed.md`）的措辞是刻意写的：
专挑标点密集处、专挑长标识符、专挑跨页边界，目的是让排版缺陷无处可藏。

---

## 全书状态

| 部分 | 状态 |
|---|---|
| 上卷 第 0–8 部 | ✅ 已成稿 |
| 中卷 第 9–11 部 | ✅ 已成稿 |
| 下卷 第 12–13 部（13.5 / 13.6 已扩写） | ✅ 已成稿 |
| 第四卷 第 14–16 部 | ✅ 已成稿 |
| 第五卷 第 17 部（架构演进与性能战役，含实测 A/B 数据） | ✅ 已成稿 |
| 两个侧栏（心智模型 / 事故解剖室） | ✅ 已成稿 |
| 附录 A–F / 附录 G 实验台 | ✅ 已成稿 |
| 总大纲（含写作顺序与规模） | [OUTLINE.md](OUTLINE.html) |

### 三条建议读法

1. **从头读**（0 → 17）：适合要真的写一个引擎的人。
2. **倒着读**（17 → 14 → 16 → 13 → 12）：适合已经在做产品、马上要接 AI 的人。
   先看“性能天花板在哪”（第 17 部的四个倍数与三条墙），
   再看代价（事务 / 回滚 / diff 三本账），再回头补解析与排版。
3. **按症状读**：[附录 F](appendix.html#app-f) 或 [事故解剖室](postmortems.html) 找现象 →
   跳到对应章 → 顺“前置”行往上追。这条路线最快，但只适合救火。
