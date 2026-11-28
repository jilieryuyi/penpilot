---
title: "阅读说明"
book: false
date: "2026-11-27"
tags: ["Office", "文档引擎"]
---

<div class="qr-float">{% include qr.html %}</div>

# 《文档引擎：从文件解析到排版渲染与智能编辑》

> 副题：**Office、PDF、电子书格式解析与编辑内核实战**
>
> 本书以文档处理引擎的设计与实现为核心，围绕文件格式解析、文档结构建模、版面计算、图形渲染、结构化编辑及文件回写等环节展开。内容以技术原理和格式规范为基础，结合数据结构、算法、代码实现、工程案例与测试验证进行说明。
> 本书不是 API 使用手册，也不以项目开发过程的流水记录为组织方式。各章按照统一的技术论述体例展开，具体结构及编写要求见下文[体例](#体例)。
> 对于涉及规范约束、实现行为或实验结果的结论，应尽可能给出相应的规范条文、源代码、测试用例或实验记录作为依据。
> 术语首次出现时，原则上采用中文名称，并在必要时注明英文原名及缩写，例如“中间表示（IR，Intermediate Representation）”，以便与技术规范和源代码对应。

---

## 阅读说明

| 你是 | 走这条路线 |
|---|---|
| **了解文件格式及其内部结构** | [1.1 为什么自主实现](part00-intro.html#ch-1-1) → [第二章 文档格式体系与分类](ch01-format-map.html) → [2.5 文档格式特征与识别依据](ch01-format-map.html#ch-2-5) → 直接跳到你关心的那一类 |
| **实现文件格式解析器** | [第二章](ch01-format-map.html) → [第三章 文件容器、压缩与编码基础](part02-foundation.html) → 你这类格式 → [第十章 中间表示](part09-model.html) |
| **实现文档显示与渲染** | 同上，然后跳到 [第十一章 排版](part10-layout.html) → [第十二章 绘制](part11-render.html) |
| **实现文档编辑与回写** | 上面全部 + [第十三章 回写与产品化](part12-edit-product.html) |
| **集成语言模型进行文档处理** | [第十五章 语言模型与原始 XML 的处理边界](part14-ai-bridge.html#ch-15-1) → [15.2 不可变寻址](part14-ai-bridge.html#ch-15-2) → [第十六章 原子工具](part15-agent-tools.html) → [第十七章 事务与回滚](part16-sandbox-diff.html) |
| **研究性能优化与系统设计** | [14.5 零拷贝与缓存预算](part13-methodology.html#ch-14-5) → [14.6 多运行环境下的宿主隔离机制](part13-methodology.html#ch-14-6) → [18.3 增量重算](part17-architecture-perf.html#ch-18-3) → [18.5 基线问题](part17-architecture-perf.html#ch-18-5) → [18.6 8.8 倍差异](part17-architecture-perf.html#ch-18-6) |
| **查阅故障案例** | [附录 D 典型故障与解决方案索引](appendix.html#app-d) → [附录 F 故障现象与定位方法索引](appendix.html#app-f) → [典型故障分析](postmortems.html) |
| **开展实践操作** | [附录 G 动手实验台](lab.html)：L1 拆包 / L2 命令行 / L3 探针 / L4 加工具 |
| **掌握基础概念与术语** | [核心概念](mental-models.html)：8 个基础概念，每个都对应到一节正文 |

---

## 全书链接总表

**第一卷《文档格式与基础原理》——文档格式、容器结构与基础度量**

| 章 | 文件 | 章节 |
|---|---|---|
| 1 文档处理引擎概述 | [part00-intro.md](part00-intro.html) | [1.1](part00-intro.html#ch-1-1) · [1.2](part00-intro.html#ch-1-2) · [1.3](part00-intro.html#ch-1-3) |
| 2 文档格式体系与分类 | [ch01-format-map.md](ch01-format-map.html) | [2.1](ch01-format-map.html#ch-2-1) · [2.2](ch01-format-map.html#ch-2-2) · [2.3](ch01-format-map.html#ch-2-3) · [2.4](ch01-format-map.html#ch-2-4) · [2.5](ch01-format-map.html#ch-2-5) · [2.6](ch01-format-map.html#ch-2-6) · [2.7](ch01-format-map.html#ch-2-7) · [2.8](ch01-format-map.html#ch-2-8) |
| 3 文件容器、压缩与编码基础 | [part02-foundation.md](part02-foundation.html) | [3.1](part02-foundation.html#ch-3-1) · [3.2](part02-foundation.html#ch-3-2) · [3.3](part02-foundation.html#ch-3-3) · [3.4](part02-foundation.html#ch-3-4) · [3.5](part02-foundation.html#ch-3-5) · [3.6](part02-foundation.html#ch-3-6) |

**第二卷《文档格式解析》——各类文档格式的结构与解析方法**

| 章 | 文件 | 章节 |
|---|---|---|
| 4 OOXML 文件格式体系与解析 | [part03-ooxml.md](part03-ooxml.html) | [4.1](part03-ooxml.html#ch-4-1) · [4.2](part03-ooxml.html#ch-4-2) · [4.3](part03-ooxml.html#ch-4-3) · [4.4](part03-ooxml.html#ch-4-4) · [4.5](part03-ooxml.html#ch-4-5) · [4.6](part03-ooxml.html#ch-4-6) · [4.7](part03-ooxml.html#ch-4-7) · [4.8](part03-ooxml.html#ch-4-8) · [4.9](part03-ooxml.html#ch-4-9) |
| 5 Office 二进制文件格式解析与兼容处理 | [part04-binary-office.md](part04-binary-office.html) | [5.1](part04-binary-office.html#ch-5-1) · [5.2](part04-binary-office.html#ch-5-2) · [5.3](part04-binary-office.html#ch-5-3) · [5.4](part04-binary-office.html#ch-5-4) · [5.5](part04-binary-office.html#ch-5-5) |
| 6 PDF 文件结构与内容解析 | [part05-pdf.md](part05-pdf.html) | [6.1](part05-pdf.html#ch-6-1) · [6.2](part05-pdf.html#ch-6-2) · [6.3](part05-pdf.html#ch-6-3) · [6.4](part05-pdf.html#ch-6-4) · [6.5](part05-pdf.html#ch-6-5) · [6.6](part05-pdf.html#ch-6-6) |
| 7 电子书与帮助文档格式解析 | [part06-ebook.md](part06-ebook.html) | [7.1](part06-ebook.html#ch-7-1) · [7.2](part06-ebook.html#ch-7-2) · [7.3](part06-ebook.html#ch-7-3) · [7.4](part06-ebook.html#ch-7-4) · [7.5](part06-ebook.html#ch-7-5) · [7.6](part06-ebook.html#ch-7-6) |
| 8 漫画文档与图形元文件格式 | [part07-comic-metafile.md](part07-comic-metafile.html) | [8.1](part07-comic-metafile.html#ch-8-1) · [8.2](part07-comic-metafile.html#ch-8-2) · [8.3](part07-comic-metafile.html#ch-8-3) · [8.4](part07-comic-metafile.html#ch-8-4) · [8.5](part07-comic-metafile.html#ch-8-5) |
| 9 结构化文本与轻量级文档格式 | [part08-lightweight-text.md](part08-lightweight-text.html) | [9.1](part08-lightweight-text.html#ch-9-1) · [9.2](part08-lightweight-text.html#ch-9-2) · [9.3](part08-lightweight-text.html#ch-9-3) · [9.4](part08-lightweight-text.html#ch-9-4) |

**第三卷《统一模型与排版渲染》——统一语义表示、版面计算与图形输出**

| 章 | 文件 | 章节 |
|---|---|---|
| 10 统一文档模型设计与实现 | [part09-model.md](part09-model.html) | [10.1](part09-model.html#ch-10-1) · [10.2](part09-model.html#ch-10-2) · [10.3](part09-model.html#ch-10-3) · [10.4](part09-model.html#ch-10-4) · [10.5](part09-model.html#ch-10-5) · [10.6](part09-model.html#ch-10-6) · [10.7](part09-model.html#ch-10-7) |
| 11 文档排版引擎设计与实现 | [part10-layout.md](part10-layout.html) | [11.1](part10-layout.html#ch-11-1) · [11.2](part10-layout.html#ch-11-2) · [11.3](part10-layout.html#ch-11-3) · [11.4](part10-layout.html#ch-11-4) · [11.5](part10-layout.html#ch-11-5) · [11.6](part10-layout.html#ch-11-6) · [11.7](part10-layout.html#ch-11-7) · [11.8](part10-layout.html#ch-11-8) · [11.9](part10-layout.html#ch-11-9) · [11.10](part10-layout.html#ch-11-10) · [11.11](part10-layout.html#ch-11-11) · [11.12](part10-layout.html#ch-11-12) · [11.13](part10-layout.html#ch-11-13) |
| 12 文档图形渲染与输出后端 | [part11-render.md](part11-render.html) | [12.1](part11-render.html#ch-12-1) · [12.2](part11-render.html#ch-12-2) · [12.3](part11-render.html#ch-12-3) · [12.4](part11-render.html#ch-12-4) · [12.5](part11-render.html#ch-12-5) · [12.6](part11-render.html#ch-12-6) · [12.7](part11-render.html#ch-12-7) · [12.8](part11-render.html#ch-12-8) |

**第四卷《编辑、回写与工程质量》——结构化编辑、文件回写与质量验证**

| 章 | 文件 | 章节 |
|---|---|---|
| 13 文档编辑系统设计与实现 | [part12-edit-product.md](part12-edit-product.html) | [13.1](part12-edit-product.html#ch-13-1) · [13.2](part12-edit-product.html#ch-13-2) · [13.3](part12-edit-product.html#ch-13-3) · [13.4](part12-edit-product.html#ch-13-4) · [13.5](part12-edit-product.html#ch-13-5) · [13.6](part12-edit-product.html#ch-13-6) · [13.7](part12-edit-product.html#ch-13-7) · [13.8](part12-edit-product.html#ch-13-8) · [13.9](part12-edit-product.html#ch-13-9) · [13.10](part12-edit-product.html#ch-13-10) |
| 14 工程质量保障与验证方法 | [part13-methodology.md](part13-methodology.html) | [14.1](part13-methodology.html#ch-14-1) · [14.2](part13-methodology.html#ch-14-2) · [14.3](part13-methodology.html#ch-14-3) · [14.4](part13-methodology.html#ch-14-4) · [14.5](part13-methodology.html#ch-14-5) · [14.6](part13-methodology.html#ch-14-6) |

**第五卷《AI 原生文档内核》——确定性文档处理与概率性模型调用的协同机制**

> 前四卷处理的对象是确定性的：同样的字节输入，得到同样的结果。
> 第五卷引入一个概率性的调用者：它可能选错工具、可能重复同一动作、也可能给出不成立的修改理由。
> 本卷重点讨论模型调用过程中的错误控制、操作撤销与状态恢复机制。

| 章 | 文件 | 章节 |
|---|---|---|
| 15 确定性文档内核与概率性模型的协同机制 | [part14-ai-bridge.md](part14-ai-bridge.html) | [15.1 原始 XML 的处理局限](part14-ai-bridge.html#ch-15-1) · [15.2 文档元素的稳定寻址](part14-ai-bridge.html#ch-15-2) · [15.3 Markdown 中间表示与结构回编](part14-ai-bridge.html#ch-15-3) |
| 16 Agent 工具接口设计与执行控制 | [part15-agent-tools.md](part15-agent-tools.html) | [16.1 工具调用循环的控制与终止](part15-agent-tools.html#ch-16-1) · [16.2 工具接口与参数设计](part15-agent-tools.html#ch-16-2) · [16.3 工具调用与修改执行的解耦](part15-agent-tools.html#ch-16-3) |
| 17 文档事务管理、差异比较与人机协作 | [part16-sandbox-diff.md](part16-sandbox-diff.html) | [17.1 批量编辑的事务边界与原子性控制](part16-sandbox-diff.html#ch-17-1) · [17.2 回滚机制的适用范围与一致性限制](part16-sandbox-diff.html#ch-17-2) · [17.3 三类差异比较](part16-sandbox-diff.html#ch-17-3) · [17.4 人机协作与建议状态管理](part16-sandbox-diff.html#ch-17-4) |

**第六卷《架构演进与性能》——系统架构演进及性能评估**

> 前五卷描述最终的结构，第六卷描述这个结构形成的顺序，以及在真实文档上测到的性能数据。
 > 本卷不再引入新的基础概念，而是结合前文介绍的机制，分析文档规模、页面数量与内存占用变化对系统性能的影响。

| 章 | 文件 | 章节 |
|---|---|---|
| 18 文档处理引擎的架构演进与性能优化 | [part17-architecture-perf.md](part17-architecture-perf.html) | [18.0 系统架构演进与功能能力依赖](part17-architecture-perf.html#ch-18-0) · [18.1 从 WASM 到服务端](part17-architecture-perf.html#ch-18-1) · [18.2 大型文档的分段解析与渐进式布局](part17-architecture-perf.html#ch-18-2) · [18.3 增量计算与布局失效管理](part17-architecture-perf.html#ch-18-3) · [18.4 内存占用优化与原因分析](part17-architecture-perf.html#ch-18-4) · [18.5 PPTX 性能测试与基线分析](part17-architecture-perf.html#ch-18-5) · [18.6 XLSX 公式计算性能对比](part17-architecture-perf.html#ch-18-6) · [18.7 PDF 渲染优化策略及效果](part17-architecture-perf.html#ch-18-7) · [18.8 文档内核的外部集成](part17-architecture-perf.html#ch-18-8) |

**贯穿式侧栏（不占章号，任意处可跳读）**

| 文件 | 什么时候看 |
|---|---|
| [mental-models.md](mental-models.html) —— 核心概念与技术原理（八项） | **读某章之前**：OPC 包结构与部件关系 / 文档布局模型及其分类 / 字体度量与文本断行 / 文档数据模型分层 / 显示列表 / 语义与几何寻址 / 内核与模型的分工 / 事务与回滚 |
| [postmortems.md](postmortems.html) —— 典型故障分析（9 例） | **读完之后**：按「症状 → 误判 → 真因 → 判据」写，每例都指向真章节 |

**附录**

| 文件 | 内容 |
|---|---|
| [appendix.md](appendix.html) | [A 术语表](appendix.html#app-a) · [B 单位换算](appendix.html#app-b) · [C 嗅探决策树](appendix.html#app-c) · [D 故障速查表](appendix.html#app-d) · [E 包结构速查](appendix.html#app-e) · [F 症状速查](appendix.html#app-f) |
| [lab.md](lab.html) | **G 动手实验台**：[L1 拆包](lab.html#lab-1) · [L2 命令行](lab.html#lab-2) · [L3 探针](lab.html#lab-3) · [L4 加工具](lab.html#lab-4) |
| [references.md](references.html) | **H 参考文献与规范清单**：规范编号、实现参考、实验复现条件 |

---

## 三个分类维度

任何一段内容都可以用这三个维度定位，章节之间的跳转也沿这三个维度进行。

### 轴一：解析深度 L0–L3（解析能力层级）

| 级别 | 名称 | 判据 | 产物 |
|---|---|---|---|
| L0 | 认得 | 只看头部 N 字节或成员名 | 一个枚举值 |
| L1 | 拆开 | 能列出 part / 流 / 记录段并取任意一段 | part 清单 + 偏移表 |
| L2 | 读懂 | 能映射到统一文档模型 | 段落/run/单元格/页对象 |
| L3 | 写回 | 只改必要部分、其余透传 | 新字节流 |

> **L1 是分水岭。** 绝大多数"打不开"死在这里（找不到 `word/document.xml`、
> 找不到 `WordDocument` 流、把 EXTH 121 的哨兵当成 KF8 段头），
> 而不是 L2 的语义问题。详见 [1.2 文档处理系统的核心技术体系](part00-intro.html#ch-1-2)。

### 轴二：文档版式（页面生成机制）

`flow` 流式 / `grid` 网格 / `canvas` 画布 / `fixed` 固定页。
版式决定引擎、能力上限、以及**哪些编辑在语义上成立**。
详见 [2.2 文档布局模型与组织方式](ch01-format-map.html#ch-2-2)。

### 轴三：能力层级 Tier（可执行操作范围）

`只读批注` ⊂ `完全编辑`，`对象编辑` ⊂ `完全编辑`，但
**`单元格编辑` 与 `对象编辑` 互不包含**。
所以对外暴露的是 `AllowedOps()` 列表而不是等级名。
详见 [13.8 功能能力矩阵与质量准入机制](part12-edit-product.html#ch-13-8)。

---

## 交叉引用约定

本书正文内部链接统一使用 `#ch-x-y` 形式的显式锚点，并与小节编号对应。修改小节标题时，应保留相应锚点，以维持交叉引用的有效性：

```markdown
[3.2 OLE2 复合文件结构](part02-foundation.html#ch-3-2)
[11.3 文本断行与换行算法](part10-layout.html#ch-11-3)
```

每章开头有 `> 前置：…`（读它之前最好先读哪些），
结尾有 `> 相关：…`（同一条机制在别处怎么出现）。
这两项信息用于标明章节之间的知识依赖关系，可作为补充阅读路径。

典型的跳跃例子：

- 只想搞懂"为什么我的中文段落右侧参差不齐" →
  [11.3 文本断行与换行算法](part10-layout.html#ch-11-3) → [11.2 字体度量](part10-layout.html#ch-11-2) → [3.6 单位](part02-foundation.html#ch-3-6)
- 只想搞懂"回写后 Word 报文件损坏" →
  [13.2 OOXML 文档修改与回写](part12-edit-product.html#ch-13-2) → [4.9 关系网](part03-ooxml.html#ch-4-9) → [3.4 XML 层](part02-foundation.html#ch-3-4)
- 只想搞懂"为什么 PDF 里的中文复制出来是乱码" →
  [6.3 PDF 字体结构与字符映射](part05-pdf.html#ch-6-3) → [3.5 编码](part02-foundation.html#ch-3-5)

---

## 体例

本书有**两级**写作模板，作用层次不同，不是两套互相矛盾的规范：

| 层级 | 模板 | 用在哪 |
|---|---|---|
| **章级** | 十二段结构 | 一章的完整知识链，见下文「每章的知识链路」。篇幅短的章节可合并段落，但不能缺环节 |
| **节级** | 四段模板 | 章内每一节（`## 4.1` 这种粒度）的展开方式，见下 |

前言里那句「原理 → 规范依据 → 数据结构与算法 → 代码 → 案例 → 故障 → 测试」是十二段的**浓缩七步**，只取主干，不是第三套规范。

每一节都按四段写：

1. **问题** —— 这一层要解决什么；不解决会出现什么症状（用真实故障现象描述，能复现的优先）。
2. **数据结构** —— Go 类型 / JSON 契约 / 文件头字段 / 不变量（invariant）。
3. **算法** —— 伪码 + 复杂度 + 退化路径与畸形输入的处理策略。
4. **陷阱与验证** —— 每条陷阱对应一个测试文件或一份样本；没有断言的地方，结论一律按「待验证」处理。

正文中的代码路径用于定位相应实现（如 `docx/`、`pdf/`、`display/` 等）；当前书稿仓库未随附完整程序源码，查阅时需结合对应版本的源码文件。

---

## 术语约定

正文原则上采用中文术语，并在必要时注明英文原名或源代码标识，以便查阅相关规范和实现。主要术语约定如下：

| 中文 | 英文 / 源码符号 | 注解 |
|---|---|---|
| 文档内核 | document kernel | 只负责「字节 ↔ 语义 ↔ 版面」的确定性部分，不含 UI 与业务 |
| 部件 | Part | OOXML 包内的逻辑单元，有固定的内容类型；不能按文件名猜用途 |
| 关系 | Relationship | Part 之间的有向引用（`.rels`），用于依据关系类型和目标定位关联部件；不应仅凭文件名推断资源关系 |
| 文本片段 | run | 具有相同字符格式属性的连续文本；常用的文本编辑单位 |
| 中间表示 | IR, intermediate representation | 各格式解析后的统一语义树；全书唯一的语义真源 |
| 文档版式模型 | document layout model | `flow` 流式 / `grid` 网格 / `canvas` 画布 / `fixed` 固定页，规定页面生成方式及相应的布局约束 |
| 解析深度 | L0–L3 | 认得 / 拆开 / 读懂 / 写回；L1 是绝大多数「打不开」的分水岭 |
| 归一化 | normalization | 将旧格式中可映射的语义转换为统一的 OOXML 兼容表示，以复用部分排版与渲染能力；转换可能有损，应记录无法映射的信息 |
| 显示列表 | Display list | 排版与后端输出之间的绘制指令序列，包含绘制内容及其几何参数，不负责执行具体的设备输出 |
| 幂等 | idempotent | 对同一输入重复执行某项操作，后续执行不再改变首次执行后的结果；具体判据应明确为字节级或结构级相等 |
| 不可变寻址 | immutable addressing | 通过稳定的元素 ID 或选择器定位文档对象，避免依赖易变的数组下标、文本偏移等位置信息 |
| 保真度 | fidelity | 回写后与原件在结构、版面、像素三个层面的偏差度量 |
| 往返保真 | round-trip fidelity | 读入 → 写回 → 再读入，未修改内容是否保持；比“能打开”更强的验收口径 |
| 人机协作 | human-in-the-loop | 模型生成修改建议，用户审核并授权执行；执行前可预览，执行后可按事务边界回滚 |

规范依据、开源实现与本书实验的引用约定见[附录 H](references.html)；全量词条见[附录 A](appendix.html#app-a)。

---

## 配图

全书 34 张图，编号取所在小节号（`图 11-3` 就在 §11.3 里），分两类：

| 类别 | 数量 | 存放 | 特点 |
|---|---|---|---|
| 结构图 / 流程图 / 架构图 / 时序图 | 32 张 `.svg` | `assets/` | 纯手绘矢量，无外部字体依赖，能直接用文本编辑器打开改字 |
| 渲染实拍 | 2 张 `.png` | `assets/` | 本仓库自己的排版内核画出来的页面，未经任何二次排版 |

**另有 3 张流程图直接以 mermaid 源码内嵌在正文**（第二章格式类别表、第十章三层关系、附录 C 嗅探决策树）。
GitHub 原生渲染 mermaid；本站则在浏览器端按需加载 `assets/js/mermaid.min.js` 渲染，只有含图表的页面才会下载这个运行时，
单图语法出错或脚本加载失败时自动降级为可读的源码块（不会出现空白）。

mermaid 块按「跨渲染器最小公共集」写，避免各端版本差异：只写 `graph LR/TD`、节点标签用引号包裹（含 `<br/>` 也放在引号内）、
样式只给 `fill` / `stroke`，值里不带空格（`stroke-dasharray` 这类多值属性不用）；不写 `%%{init}%%` 指令。

结构图应围绕单一主题展开，优先呈现仅凭文字难以清晰说明的结构或处理关系。图中颜色具有统一含义
（蓝＝数据通路，橙＝注意，红＝陷阱，绿＝修复，灰＝背景/缺席，紫＝宿主与文本型）。

矢量图里有两类画法：一类是**分层结构图**（一层的职责与它上一层的关系），
一类是**过程图**——流程图（判定顺序、四关先后）、架构图（谁调谁、共用什么）、
时序图（消息的先后与往返）。过程图仅描述有明确实现依据的处理流程，
每一条消息、每一个分支都能在源码或章节正文里找到出处。

渲染示例用于展示本书所述排版内核的实际输出效果：

- **图 11-3**（§11.3 文本断行与换行算法）：中文断行、标点不落行首、中英混排、西文单词不断开；
- **图 12-5**（§12.5 位图渲染与像素处理）：标题层级、粗斜体、行内代码、列表悬挂缩进、引用缩进、等宽代码块、三线表格。

复现方式（生成的中间文件不随书提交）：

```bash
# 结构图：build/bookfigs/figs_{a,b,c,d,e,f}.py 各自 import figlib.py
python build/bookfigs/figs_e.py

# 渲染实拍：Markdown → docx → PNG，两步都走本仓库的 cmd
cmd.exe --input=build/bookfigs/shots/shot-mixed.md --cmd=export.docx --output=shot-mixed.docx
cmd.exe --input=shot-mixed.docx --cmd=render --format=png --output=shot-mixed_png
```

三份测试文档（`shot-breaklines.md`、`shot-table.md` 和 `shot-mixed.md`）分别覆盖标点密集文本、长标识符及跨页边界等典型场景，用于检验排版算法在边界条件下的处理结果。

---

## 全书状态

> 下表由 `_data/book.yml` 的 `volumes:` 生成，卷次与章号只在那一处维护。
> 增删章节后跑一次 `python tools/check_stats.py`，本表会自动跟着变。

| 范围 | 状态 |
|---|---|
{% for v in site.data.book.volumes %}| 第{{ v.cn }}卷 第 {{ v.range }} 章 |  已成稿 |
{% endfor %}| 两个前置栏目（核心概念 / 典型故障分析） |  已成稿 |
| {{ site.data.book.now.labels.appendix }}：A–F 速查表 / G 实验台 / H 文献清单 |  已成稿 |
| 出版版目标：{{ site.data.book.target.label }}，与逐条缺口对照 | [OUTLINE.md](OUTLINE.html) |

### 阅读路径建议

1. **系统阅读**（第 1 章至第 18 章）：适合需要完整掌握文档处理引擎技术体系的读者。
2. **专题阅读**（第 18 章、第 15–17 章、第 14 章及第 13 章）：适合重点关注系统架构、性能优化及智能模型集成的读者。可先阅读性能评估与架构演进，再结合事务、回滚和差异比较机制，回顾相关解析与排版基础。
3. **按问题查阅**：可从[附录 F](appendix.html#app-f)或[典型故障分析](postmortems.html)查找相应现象，再阅读对应章节及其前置知识。本路径适用于定向查阅，不能替代系统学习。

---

## 写作规范（三层文风）

全书不追求统一成学术腔，而是把文字分成三层，各用各的语域——这是能同时保持严谨与可读的关键。

| 层次 | 用于 | 要求 | 示例 |
|---|---|---|---|
| 专业叙述 | 原理、规范、算法、架构 | 准确、客观、有出处；不用第一人称口语，不用夸张副词 | 「OOXML 使用 OPC 作为包组织机制，各 Part 通过 Relationship 建立引用；内容类型声明与关系定义必须分别处理。」 |
| 工程实践 | 代码、实验、实现步骤 | 具体、直接、可复现；给输入、给输出、给判据 | 「解析图片时不能假设它位于 `word/media/` 固定路径，应从关系表取目标 Part，并按关系类型判断对象。」 |
| 经验与故事 | 事故分析、设计取舍 | 保留个人风格与叙事张力，但结论必须落回判据 | 「这个问题最初不报任何异常：文件能打开、页面也正常。真正的代价出现在保存后——界面里删掉的图，ZIP 包里还在。」 |

**用词约定**（口语表述 → 出版表述）：手搓 → 自主实现 / 从零构建；血泪经验 → 工程实践与实测记录；翻车点 → 典型故障；天书 → 无法正确提取的文本；死循环解剖 → 死循环问题分析；把内核借出去 → 内核能力的外部集成；三笔债 → 三类工程成本。

**术语纪律**：正文不使用生活类比替代定义。每个术语首次出现时给出定义、格式依据与判据；跨章复用的八个基础概念集中在[核心概念](mental-models.html)，正文只引用，不复述。

### 每章的知识链路

每章按十二段展开：学习目标 → 技术背景与问题定义 → 核心概念与术语 → 原理与规范依据 → 数据结构与算法 → 核心代码 → 完整案例 → 常见故障 → 测试与验证 → 本章总结 → 思考题 → 参考资料。篇幅短的章节可以合并段落，但不能缺环节：**没有测试的结论一律标注「待验证」**。

### 严谨性边界

三类容易越界的表述，本书一律按下列口径写：

| 容易写成 | 本书的写法 |
|---|---|
| 「OOXML 是语义真源」 | 这是参考实现的架构选择，不是标准规定；同时给出替代方案与代价 |
| 「老格式统一归一化到 OOXML」 | 必须列出映射不上的语义与信息损失清单 |
| 「逐像素一致」 | 只在字体、度量、参数、后端、DPI 受控时成立；跨平台区分语义/几何/像素三级一致性 |
| 「某方案慢 / 快」 | 给出软件版本、文件规模、机器条件与测试方法 |
| 「能看 60%、能改 40%」 | 不给统计口径就不写比例，改为定性描述 + 可量化的案例数据 |
