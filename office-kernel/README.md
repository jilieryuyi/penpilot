---
title: "怎么读这本书"
layout: chapter
date: 2026-11-27
book: false
tags: ["Office", "文档引擎"]
---

<div class="qr-float">{% include qr.html %}</div>


# 《手搓 Office 内核》

> 副题：**从字节到像素**——用 Go 实现一个能打开、能排版、能编辑、能回写的文档引擎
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
| **只是踩坑了来查** | [附录 D 踩坑总表](appendix.html#app-d) → [附录 F 症状速查](appendix.html#app-f) |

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
| 13 工程方法论 | [part13-methodology.md](part13-methodology.html) | [13.1](part13-methodology.html#ch-13-1) · [13.2](part13-methodology.html#ch-13-2) · [13.3](part13-methodology.html#ch-13-3) · [13.4](part13-methodology.html#ch-13-4) |

**附录**

| 文件 | 内容 |
|---|---|
| [appendix.md](appendix.html) | [A 术语表](appendix.html#app-a) · [B 单位换算](appendix.html#app-b) · [C 嗅探决策树](appendix.html#app-c) · [D 踩坑总表](appendix.html#app-d) · [E 包结构速查](appendix.html#app-e) · [F 症状速查](appendix.html#app-f) |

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

## 全书状态

| 部 | 状态 |
|---|---|
| 0–13 + 附录 | ✅ 已成稿 |
| 总大纲（含写作顺序与规模） | [OUTLINE.md](OUTLINE.html) |
