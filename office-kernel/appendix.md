---
title: "附录 A—F：术语、规范与技术索引"
sub: "附A–F"
vol: "附录"
vol_short: "附录"
order: 18
book: true
date: "2026-11-27"
desc: "汇总全书术语、度量单位、文件格式识别方法、典型故障及源码结构索引。"
tags: ["Office", "文档引擎"]
nav_prev: "/office-kernel/part17-architecture-perf.html"
nav_prev_title: "第十八章 文档处理引擎的架构演进与性能优化"
nav_next: "/office-kernel/lab.html"
nav_next_title: "附录 G 实验与实践"
level: "参考"
prereq: "无"
goals:
  - "使用术语、单位换算、格式识别及故障索引，按需查阅相关技术信息"
---

<div class="qr-float">{% include qr.html %}</div>

# 附录

> **导航**：[总目录]({{ '/catalog.html' | relative_url }})
> **上一章**：[第十八章 文档处理引擎的架构演进与性能优化](part17-architecture-perf.html)

本附录汇总六类参考资料，包括技术术语、度量单位换算、文件格式识别、故障分析、文件包结构及故障定位索引。各项资料均标注相关正文位置，可根据实际需要查阅。

| 附录 | 内容 | 什么时候用 |
|---|---|---|
| [A 术语表](#app-a) | 全书术语与缩写 | 看到不认识的词 |
| [B 单位换算](#app-b) | twip / EMU / pt / px / mm | 坐标算错 |
| [C 嗅探决策树](#app-c) | 从字节到格式的一张图 | 判错格式 |
| [D 故障速查表](#app-d) | 按类归纳的常见故障 | 遇到异常现象 |
| [E 包结构速查](#app-e) | 仓库目录 ↔ 章节 | 想读源码 |
| [F 症状速查](#app-f) | 常见现象及对应的排查方向 | 根据故障现象查找可能原因 |

---

## 附录 A 技术术语表 {#app-a}

### 容器与打包

| 术语 | 含义 |
|---|---|
| **OPC** | Open Packaging Conventions。ZIP + `[Content_Types].xml` + `_rels/` 三件套 |
| **part** | 包内的一个成员文件（如 `word/document.xml`） |
| **relationship（关系）** | part 之间的有向引用，有 `Id`/`Type`/`Target`；`TargetMode="External"` 表示包外 |
| **OLE2 / CFB** | Compound File Binary。扇区式容器，`.doc/.xls/.ppt/.msi` 的底座 |
| **stream / storage** | CFB 里的"文件" / "目录" |
| **SectorShift** | 扇区大小指数：9 ⇒ 512 字节，12 ⇒ 4096 字节 |
| **PalmDB / PDB** | 记录式容器，`.mobi/.azw3/.prc` 的底座 |
| **Persist 对象** | `.ppt` 里的持久化对象，用对象表寻址 |

### 文档结构

| 术语 | 含义 |
|---|---|
| **run** | 一段共享同一组格式的连续字符。**最小编辑单位** |
| **FIB** | File Information Block，`.doc` 的文件信息块（`nFib`/`fcMin`/`fcClx` 等） |
| **CLX / PlcPcd** | `.doc` 的"片段表"，把 CP（字符位置）映射到 FC（文件偏移） |
| **CHPX / PAPX / STSH** | `.doc` 的字符属性 / 段落属性 / 样式表 |
| **SST** | Shared String Table，xlsx/xls 的共享字符串表 |
| **XF / XFExt** | `.xls` 的单元格格式记录 / 扩展格式记录（精确 RGB 在 XFExt 里） |
| **xfrm** | DrawingML 的变换（位置 + 尺寸 + 旋转 + 翻转），单位 EMU |
| **spTree** | pptx 的形状树，**数组顺序即 z 序** |
| **placeholder（占位符）** | pptx 的继承机制，靠 `idx` 与 `type` 双匹配 |
| **sectPr** | docx 的节属性，可能出现在段落里或 body 末尾 |
| **toggle 三态** | 布尔属性有三种：未设置 / 开 / 关。"未设置"会继承 |
| **domain / field（域）** | 如 `PAGE`、`NUMPAGES`，需要求值 |
| **SDT** | Structured Document Tag（`w:sdt`），包裹式内容控件 |

### PDF

| 术语 | 含义 |
|---|---|
| **间接对象** | `N G obj … endobj`，用 `(N, G)` 寻址 |
| **xref** | 交叉引用表（或 xref stream），记录每个对象的字节偏移 |
| **trailer** | 指向 `/Root` 等；增量更新靠 `/Prev` 串起来 |
| **CTM** | Current Transformation Matrix，当前变换矩阵 |
| **CID / GID** | 字符 ID / 字形 ID。`code → CID → GID` 是三条不同的映射 |
| **ToUnicode** | 让 PDF 可搜索/可复制的映射表。**不写就只能看不能搜** |
| **JBIG2 / JPX** | 二值图像 / JPEG2000 压缩 |
| **增量更新** | 保留原字节，在末尾追加。签名必须如此 |

### 电子书

| 术语 | 含义 |
|---|---|
| **MOBI7 / KF8** | 老式 MOBI 格式 / 新版（AZW3）格式；一个文件可同时含两者 |
| **EXTH** | MOBI 的扩展头（元数据记录） |
| **Frag / Skeleton** | KF8 的正文分片机制，按 `insertOffset` 重新拼装 |
| **INDX / TAGX** | MOBI 的索引结构 |
| **NAVM / DIRM** | DjVu 的导航/目录块 |
| **IW44 / JB2** | DjVu 的背景层（小波）/ 前景层（二值） |
| **LIT / CHM** | 微软的电子书 / 帮助文档格式，都以 `ITSF`/`ITOLITLS` + LZX 压缩为底 |

### 排版

| 术语 | 含义 |
|---|---|
| **advance** | 字符前进宽度 |
| **ascent / descent / lineGap** | 基线以上 / 以下 / 行间附加，决定行高 |
| **hhea vs OS/2** | 两套度量来源，**不能混用** |
| **断行 / 禁则 / 悬挂** | 找断点 / 禁止断的位置 / 允许标点伸出边界 |
| **孤行控制** | 不允许单行独占页首或页尾（widow / orphan） |
| **绕排（wrap）** | 文字绕开浮动对象；六种模式 |
| **Display list** | 排版与后端之间的绘制命令序列 |
| **命中测试（hit test）** | 坐标 → 语义位置 |
| **语义地址 / hitmap** | 两套索引空间，**必须分开** |
| **脏区（dirty rect）** | 需要重排/重绘的最小范围 |

### 工程

| 术语 | 含义 |
|---|---|
| **幂等** | `f(f(x)) == f(x)` |
| **结构化相等** | 解析后比对，而非字节比对。**回写测试的正确判据** |
| **round-trip** | 读入 → 写出 → 再读入 |
| **Loss（损失记账）** | 有损转换必须如实列出丢了什么 |
| **静默排版** | 不算页码/页眉页脚的快速布局，**不是真值** |
| **门禁（gate）** | 判断某格式是否允许某操作；用 `Openable()` 而非 `Integrated()` |

---

## 附录 B 文档度量单位换算表 {#app-b}

### 长度

| 从 | 到 pt | 说明 |
|---|---|---|
| **twip** | `/ 20` | Word 内部单位；1 pt = 20 twip |
| **EMU** | `/ 12700` | DrawingML；1 pt = 12700 EMU |
| **px（96 DPI）** | `* 72 / 96 = * 0.75` | 浏览器 CSS 像素 |
| **mm** | `* 72 / 25.4 ≈ * 2.8346` | 纸张尺寸常用 |
| **cm** | `* 72 / 2.54 ≈ * 28.3465` | |
| **inch** | `* 72` | |
| **1/100 pt**（`w:sz`，半磅） | `/ 2` | `w:sz` 是半磅：`w:sz w:val="24"` ⇒ 12 pt |

### 常见固定值

| 量 | 值 |
|---|---|
| A4 | 210 × 297 mm = 595.28 × 841.89 pt |
| Letter | 8.5 × 11 in = 612 × 792 pt |
| Word 默认页边距 | 上下 1 in、左右 1.25 in（旧版）/ 1 in（新版） |
| 单倍行高（拉丁） | ≈ 1.15–1.2 × 字号（取决于字体度量） |
| 单倍行高（中文常见） | ≈ 1.3–1.5 × 字号 |

### 缩放与 DPI

```
导出 DPI = 300 时，1 pt = 300/72 ≈ 4.1667 px
渲染分辨率 = DPI × 物理尺寸（inch）
屏幕分辨率 = devicePixelRatio × zoom × pt * 96/72
```

### 颜色调制（易错）

| 属性 | 含义 |
|---|---|
| `lumMod` / `lumOff` | 亮度乘 / 加（HSL 空间） |
| `w:themeTint` | **不是**"变亮百分比"，是按十六进制混合（公式见 OOXML 规范） |
| `w:themeShade` | 同上，变暗 |

> ★ 两者公式不同，混用会让深色变浅色。详见 [10.5](part09-model.html#ch-10-5)。
> 配色一律用 `#RRGGBB` 十六进制；中文颜色名会被工具当场拒绝。

---

## 附录 C 文件格式识别决策树 {#app-c}

**顺序即正确性** —— 换顺序就会误判。对应 [2.6](ch01-format-map.html#ch-2-6)。

```mermaid
graph TD
  S[读入头部 N 字节] --> A{RAR 头?}
  A -->|是| A1{PDG 归档?}
  A1 -->|是| PDG[DocPDG]
  A1 -->|否| CBR[DocCBR]
  A -->|否| B{"%PDF- ?"}
  B -->|是| PDF[DocPDF]
  B -->|否| C{"FORM + AT&T ?"}
  C -->|是| DJVU[DocDjVu]
  C -->|否| D{"{\\rtf ?"}
  D -->|是| RTF[DocRTF]
  D -->|否| E{FB2 特征?}
  E -->|是| FB2[DocFB2]
  E -->|否| F{"BOOK@60 / MOBI@64?"}
  F -->|是| MOBI{FileVersion==8<br/>或 BOUNDARY<br/>或 EXTH121 → KF8}
  MOBI -->|是| AZW3[DocAZW3]
  MOBI -->|否| MOBI7[DocMOBI]
  F -->|否| G{"ITOLITLS ?"}
  G -->|是| LIT[DocLIT]
  G -->|否| H{"ITSF ?"}
  H -->|是| CHM[DocCHM]
  H -->|否| I{"<html / <!DOCTYPE ?"}
  I -->|是| HTML[DocHTML]
  I -->|否| J{"data[40:44]==' EMF' ?"}
  J -->|是| EMF[DocEMF]
  J -->|否| K{"D0CF11E0A1B11AE1 ?"}
  K -->|是| OLE2[DocUnknown<br/>doc/xls/ppt 需再看流]
  K -->|否| L{"504B0304 ?"}
  L -->|是| M{epub?}
  M -->|是| EPUB[DocEPUB]
  M -->|否| N{odt?}
  N -->|是| ODT[DocODT]
  N -->|否| O[DocUnknown<br/>再看 OOXML 内容]
  L -->|否| P{"D7CDC69A ?"}
  P -->|是| WMF[DocWMF]
  P -->|否| Q{CSV 嗅探通过?}
  Q -->|是| CSV[DocCSV]
  Q -->|否| R{Markdown 特征?}
  R -->|是| MD[DocMD]
  R -->|否| T[DocText]
```

### 各判定的"魔数或特征"

| 格式 | 判据 |
|---|---|
| ZIP | `50 4B 03/05/07` |
| OLE2 | `D0 CF 11 E0 A1 B1 1A E1` |
| PDF | `%PDF-`（允许 `\012` 与 UTF-8 BOM 前缀） |
| DjVu | `AT&T` + 后面的 `FORM` |
| RTF | `{\rtf` |
| LIT | `ITOLITLS` |
| CHM | `ITSF` |
| EMF | `data[40:44] == " EMF"` |
| WMF（placeable） | `D7 CD C6 9A`（`0x9AC6CDD7`） |
| PDB/MOBI | `BOOK` @60 或 `MOBI` @64 |
| FB2 | XML 内容特征（**必须在 IsText 之前**） |

### 三条硬约束

1. **FB2 必须在 IsText 之前** —— 否则 XML 被当纯文本；
2. **CHM 必须在 IsHtml 之前** —— 否则 CHM 内嵌 HTML 特征抢判；
3. **IsCsv 在 IsMarkdown 之后** —— 否则 Markdown 表格被当 CSV。

---

## 附录 D 典型故障与解决方案索引 {#app-d}

按 [14.4 的七类](part13-methodology.html#ch-14-4)归纳。**先看类别，再看个案。**

### ① 三态（"未设置" ≠ "设为 0/空"）

| 坑 | 症状 |
|---|---|
| toggle 属性只有 bool | 继承值被压掉/压不掉 |
| `indent == 0` 当未设置 | 首行缩进无法清零，继承值生效 |
| 样式里"显式空"被当未设置 | 清不掉上级样式 |
| 表格边框 `nil` vs `none` | 想删边框变成"用默认" |

### ② 编码切换（标志位表示"怎么解"，不是"压了没有"）

| 坑 | 症状 |
|---|---|
| `fcCompressed` 当"是否压缩" | `.doc` 中文乱码 |
| 8 位 piece 的 `fc/2` 不做 | 偏移全错 |
| `\'hh` 逐字节解 | 汉字变两个怪字符 |
| `textEncoding` 1252/65001 忽略 | MOBI 乱码 |
| CSV 保存改编码 | 用户脚本读不了 |

### ③ 索引空间（两套坐标混用）

| 坑 | 症状 |
|---|---|
| 语义地址 vs hitmap 混用 | 点第一行选第三段 |
| 用序号（第 3 段）做地址 | 插入后选区跳走 |
| `A1 ↔ (row,col)` 多处各写一份 | 拖拽填充错位 |
| 单元格地址不含行列 | 跨单元格选中错 |
| 表格 autofit 用页宽而非栏宽 | 多栏下表格溢出 |

### ④ 生命周期（缓存/对象存活期不一致）

| 坑 | 症状 |
|---|---|
| 排版缓存不同步失效 | 点了旧位置 |
| 字体度量缓存键用浮点 size | 命中率极低 |
| 缓存键漏"宽度/回退链" | 改了字体还用旧断行 |
| 协作日志无回收 | 内存爆 |
| 静默排版结果当真值 | 页码错 |

### ⑤ 异步契约

| 坑 | 症状 |
|---|---|
| IPC 桥方法返回非 Promise | 整页白屏（`.catch` of undefined） |
| 兜底 Proxy 没赋给页面真正持有的引用 | 兜底无效，报"方法不存在" |
| 不设视图边界 | canvas 0 尺寸 ⇒ 白屏 |
| IME 组合期提交编辑 | 中文输入错乱 |
| hit test 后无脑 `focus()` | 页面自动滚动 |

### ⑥ 边界哨兵

| 坑 | 症状 |
|---|---|
| `0xFFFFFFFF` 当 KF8 段头 | AZW3 解析崩溃 |
| KF8 三判据只用一个 | 误判（`FileVersion` / `BOUNDARY` / EXTH 121） |
| `mimetype` 不是首成员仍按 STORE 读 | EPUB/ODT 打不开 |
| 排序按字符串（`10.jpg` < `2.jpg`） | 漫画页序错 |
| 递归函数里带 `lastIndex` 的正则 | 死循环冻页面 |

### ⑦ 递归状态（共享可变状态被复用）

| 坑 | 症状 |
|---|---|
| 模块级全局正则递归 | 页面无响应（不报错） |
| 全局的当前样式/当前 CTM 不进栈 | 深层后格式错乱 |
| clip 不进栈 | 后续内容被裁掉 |
| 单例缓存被并发改 | 随机错乱 |

### 格式专有坑

| 格式 | 坑 | 症状 |
|---|---|---|
| docx | `sectPr` 只认一处 | 多节页边距错 |
| docx | 丢 `w:proofErr` | 拼写标记错乱 |
| docx | `vMerge` 中间行当页首 | 合并格被拆开 |
| docx | `floatOnly` 当空段 | 图片消失 |
| docx | `behindDoc` 参与绕排 | 文字被推开 |
| docx | 缺 `minorEastAsia` | 中文字体不生效 |
| docx | `themeTint` 用 `lumMod` 公式 | 深色变浅 |
| xlsx | 稀疏存储当密集读 | 内存爆 |
| xlsx | XF 0–14 被覆写 | Excel 报错 |
| xlsx | 共享/数组/动态数组公式当普通公式 | 值错 |
| xls | `CONTINUE` 不拼 SST | 长字符串截断 |
| xls | XF 里找精确 RGB | 颜色不对（在 XFExt） |
| pptx | 忽略五层继承 | 字体/位置全错 |
| pptx | `idx`/`type` 单匹配 | 占位符错配 |
| ppt | `TextAtom` 不按 run 长度切 | 文字成块 |
| ppt | 试图原地保存 | 文件损坏（只能另存 pptx） |
| pdf | xref 偏移差一字节 | 整份打不开 |
| pdf | 不写 `/ToUnicode` | 不能搜索复制 |
| pdf | 不处理 `Predictor` | 图像花屏 |
| pdf | 内联图 `EI` 边界靠猜 | 后续内容解析崩 |
| mobi | `textLength` 不截断 | 尾部垃圾字符 |
| mobi | `recindex` 从 0 开始 | 图片错位/缺失 |
| kf8 | Frag/Skeleton 不按 `insertOffset` 拼 | 正文错乱 |
| djvu | JB2 共享字典（`Djbz`/`INCL`）不读 | 前景层乱码 |
| pdg | 阅读顺序不是文件名序 | 页序错 |
| pdg | 坏页直接跳过 | 页码错位 |
| cbr | 固实压缩/`-hp` 头/分卷 | 解不开 |
| emf | `PS_NULL`/`BS_NULL` 当黑色 | 整块黑 |
| wmf | 记录长度当 DWORD | 解析越界 |
| rtf | `\uN` 负数不加 65536 | 生僻字乱码 |
| html | 不实现 `<p>` 隐式闭合 | 全篇一段 |
| markdown | 单阶段解析 | 代码块里的 `*` 被当强调 |

### 工程坑

| 坑 | 症状 |
|---|---|
| 用字节相等做回写测试 | 天天误报 |
| 转换不幂等 | 存两次文件越来越大 |
| `go:embed` 空目录 | 编译失败 |
| 改前端不重编 Go | 界面是老版本 |
| 出包不 bump 版本号 | 新旧包同名互相覆盖 |
| AI 直接改 OOXML 文件 | "说改好了但屏幕没变" |
| 用 `Integrated()` 做开门禁 | markdown/html/txt 打不开 |
| 层级做成线性链 | 误以为 xlsx 支持对象编辑 |
| 探针里清 `localStorage` | 偏好被抹（initScript 每次导航重跑） |

---

## 附录 E 文件包结构速查表 {#app-e}

仓库根 = Go module `penpilot`。目录 ↔ 章节对应：

### 入口与统一抽象

| 目录/文件 | 内容 | 章节 |
|---|---|---|
| `office.go` | `document.Office` 接口与实现派发 | [1.3](part00-intro.html#ch-1-3) |
| `source.go` | 数据源抽象（文件/内存/流） | [3.1](part02-foundation.html#ch-3-1) |
| `types.go` | 公共类型 | — |
| `capability/` | `World` / `Tier` / `Entry` / 门禁 | [13.8](part12-edit-product.html#ch-13-8) |
| `cmd/` | CLI：`detect.go`（`sniffType`）、`help.go`、命令实现 | [2.6](ch01-format-map.html#ch-2-6) |
| `open/` | 打开流程、错误归一化 | [1.3](part00-intro.html#ch-1-3) |

### 容器、压缩与编码基础

| 目录 | 内容 | 章节 |
|---|---|---|
| `ooxml/` | OPC 包、关系、`[Content_Types]` | [3.1](part02-foundation.html#ch-3-1) |
| `ole2/` | CFB 容器、扇区、FAT/MiniFAT、目录树 | [3.2](part02-foundation.html#ch-3-2) |
| `oleprops/` | OLE 属性流（摘要信息） | [3.2](part02-foundation.html#ch-3-2) |
| `decrypt/` | 加密判定与解密（Agile 等） | [3.3](part02-foundation.html#ch-3-3) |
| `pkcs7/` | 签名/PKCS#7 | [6.6](part05-pdf.html#ch-6-6) |
| `utils/` | 单位换算、字节工具 | [3.6](part02-foundation.html#ch-3-6) |

### 格式类别

| 目录 | 格式 | 章节 |
|---|---|---|
| `docx/` | docx（含 `glyphcache/`、`docs/` 需求文档） | [4.2](part03-ooxml.html#ch-4-2)–[4.4](part03-ooxml.html#ch-4-4) |
| `xlsx/` | xlsx | [4.5](part03-ooxml.html#ch-4-5)–[4.7](part03-ooxml.html#ch-4-7) |
| `pptx/` | pptx | [4.8](part03-ooxml.html#ch-4-8) |
| `doc/` | `.doc` 二进制 | [5.1](part04-binary-office.html#ch-5-1)–[5.2](part04-binary-office.html#ch-5-2) |
| `xls/` | `.xls` 二进制 | [5.3](part04-binary-office.html#ch-5-3) |
| `ppt/` | `.ppt` 二进制 | [5.4](part04-binary-office.html#ch-5-4) |
| `pdf/` | PDF（对象、字体、滤镜、表单） | [第六章](part05-pdf.html) |
| `epub/` `odt/` `fb2/` | 电子书 | [7.1](part06-ebook.html#ch-7-1)–[7.2](part06-ebook.html#ch-7-2) |
| `mobi/` `azw3/` | PalmDB 系（含 `palmdoc.go`、`huff.go`） | [7.3](part06-ebook.html#ch-7-3)–[7.5](part06-ebook.html#ch-7-5) |
| `lit/` `chm/` | LIT / CHM | [7.6](part06-ebook.html#ch-7-6) |
| `cbz/` `cbr/` | 漫画 | [8.1](part07-comic-metafile.html#ch-8-1) |
| `pdg/` | PDG 扫描书 | [8.2](part07-comic-metafile.html#ch-8-2) |
| `djvu/` | DjVu | [8.3](part07-comic-metafile.html#ch-8-3) |
| `emf/` `wmf/` | 元文件 | [8.4](part07-comic-metafile.html#ch-8-4)–[8.5](part07-comic-metafile.html#ch-8-5) |
| `rtf/` `html/` `markdown/` `csv/` `text/` | 轻量文本 | [第九章](part08-lightweight-text.html) |
| `comic/` `ebook/` `office/`（根 `office.go`） | 格式聚合层 | — |

### 模型、排版、渲染

| 目录 | 内容 | 章节 |
|---|---|---|
| `ast/` | 文档 AST、编辑、批注、修订、表格 | [10.1](part09-model.html#ch-10-1) |
| `celement/` | 前后端共享模型（`CeNum` 等） | [10.2](part09-model.html#ch-10-2) |
| `document/` | `Office` 接口定义 | [1.3](part00-intro.html#ch-1-3) |
| `display/` | 排版产物、Display list、静默排版 | [11.1](part10-layout.html#ch-11-1)、[12.1](part11-render.html#ch-12-1) |
| `render/` | 渲染后端（位图/SVG 等） | [第十二章](part11-render.html) |
| `fontapi/` `fontreq/` `freetype/` | 字体访问与度量 | [11.2](part10-layout.html#ch-11-2) |
| `image/` `imageapi/` | 图像解码（含 SVG 重编码） | [12.3](part11-render.html#ch-12-3) |
| `cssinline/` | CSS 内联（HTML 导出） | [9.2](part08-lightweight-text.html#ch-9-2) |
| `convert/` | 格式转换（归一路线） | [5.5](part04-binary-office.html#ch-5-5) |
| `edit/` | 编辑操作与回写 | [13.1](part12-edit-product.html#ch-13-1) |
| `collab/` | 协作（OT） | [13.7](part12-edit-product.html#ch-13-7) |
| `resource/` | 资源/主题/语言包 | [10.5](part09-model.html#ch-10-5) |
| `rag/` | 检索增强（文本切分与索引） | — |
| `tools/` `readerx/` | 辅助工具 | — |

### 前端与集成

| 目录 | 内容 | 章节 |
|---|---|---|
| `editor/core/` | 浏览器排版/编辑内核 | [13.3](part12-edit-product.html#ch-13-3) |
| `editor/js/` | 前端脚本 | [12.7](part11-render.html#ch-12-7) |
| `ui/` | Vite + Electron 桌面端（`ui/electron/`） | [13.9](part12-edit-product.html#ch-13-9) |
| `vscode/` | VS Code 扩展（自定义编辑器） | [13.9](part12-edit-product.html#ch-13-9) |
| `dsh/` | 壳层/宿主适配（插件式） | [13.9](part12-edit-product.html#ch-13-9) |
| `examples/` | 示例 | — |
| `openspec/` `capability/` | 能力与需求规格 | [13.8](part12-edit-product.html#ch-13-8) |

### 构建与报告

| 文件 | 内容 |
|---|---|
| `build.sh` / `build.bat` | 构建脚本（`--ui` 会先 bump 版本） |
| `ui/scripts/bump-version.mjs` | 版本号三处同步 |
| `*_perf_report.md` | 性能基线存档（docx/pdf/office/xlsx_formula） |
| `LARGE_DOCX_STREAM_ARCHITECTURE.md` | 大文档流式架构 |
| `*_test.go` | 800+ 测试，**是本书断言的真实来源** |

---

## 附录 F 故障现象与定位方法索引 {#app-f}

**只想知道"哪坏了"就从这里进。**

| 你看到的症状 | 最可能的原因 | 去哪 |
|---|---|---|
| 文件打不开，提示"格式不支持" | 嗅探顺序错 / 魔数判据错 | [2.6](ch01-format-map.html#ch-2-6)、[附录 C](#app-c) |
| docx 打开后中文全是乱码 | `minorEastAsia` 缺失 / 编码判错 | [4.3](part03-ooxml.html#ch-4-3)、[3.5](part02-foundation.html#ch-3-5) |
| 打开只有第一段或全篇一段 | `<p>` 隐式闭合没实现 | [9.2](part08-lightweight-text.html#ch-9-2) |
| 排版后行距怎么调都不对 | `docGrid` 网格 / 三套度量混用 | [11.5](part10-layout.html#ch-11-5)、[11.2](part10-layout.html#ch-11-2) |
| 首行缩进改不掉 | `indent == 0` 被当未设置 | [11.5](part10-layout.html#ch-11-5) |
| 行首出现逗号 | 禁则未实现 | [11.3](part10-layout.html#ch-11-3) |
| 表格细线时有时无 | 像素吸附 | [12.3](part11-render.html#ch-12-3) |
| 表格跨页后合并格断开 | 拆点落在 `vMerge` 中间 | [11.6](part10-layout.html#ch-11-6) |
| 图片被文字压住/文字被推开 | `behindDoc` 参与绕排 | [11.7](part10-layout.html#ch-11-7) |
| 图片消失 | `floatOnly` 当空段 | [11.7](part10-layout.html#ch-11-7) |
| 偶数页没有页眉 | `even` 缺失未回退 `default` | [11.10](part10-layout.html#ch-11-10) |
| 页码显示 `{ PAGE }` | 域只求一遍 | [11.10](part10-layout.html#ch-11-10) |
| 输入一个字卡几百毫秒 | 无脏区，全文重排 | [11.11](part10-layout.html#ch-11-11) |
| 大文档超过某个规模就卡死 | 内存峰值 / 某处 O(n²) | [11.13](part10-layout.html#ch-11-13) |
| 点击位置与光标差半个字 | hit test 未二分 / 坐标未反算 zoom | [13.4](part12-edit-product.html#ch-13-4)、[10.4](part09-model.html#ch-10-4) |
| 点行尾跳到下一段 | 行尾空白归属错 | [13.4](part12-edit-product.html#ch-13-4) |
| 页面自己滚动了一下 | 应用自身 `scroll` / 聚焦 scroll-into-view | [12.7](part11-render.html#ch-12-7)、[14.2](part13-methodology.html#ch-14-2) |
| 拖到边缘选择时上下震 | 自动滚动回弹 | [13.5](part12-edit-product.html#ch-13-5) |
| 拖拽填充从相邻格开始 | `A1 ↔ (row,col)` 有两份实现 | [13.5](part12-edit-product.html#ch-13-5) |
| 保存后 Word 报"文件损坏" | 全量重建 / 关系 ID 重排 | [13.2](part12-edit-product.html#ch-13-2)、[4.9](part03-ooxml.html#ch-4-9) |
| 保存后格式漂移 | 前端把排版结果当文档 | [13.6](part12-edit-product.html#ch-13-6)、[10.1](part09-model.html#ch-10-1) |
| 存两次文件越来越大 | 转换不幂等 | [10.3](part09-model.html#ch-10-3) |
| 导出的 PDF 不能搜索/复制 | 没写 `/ToUnicode` | [12.6](part11-render.html#ch-12-6) |
| 导出的 PDF 打不开 | xref 偏移错 | [12.6](part11-render.html#ch-12-6)、[6.1](part05-pdf.html#ch-6-1) |
| 导出 PDF 与屏幕不一致 | 前后端两套排版 | [13.3](part12-edit-product.html#ch-13-3) |
| 打印与屏幕不一致 | 打印用了简化排版 | [12.8](part11-render.html#ch-12-8) |
| 整页白屏（无错误提示） | 桥接方法非 Promise / Proxy 没赋上 | [13.9](part12-edit-product.html#ch-13-9)、[14.2](part13-methodology.html#ch-14-2) |
| canvas 尺寸为 0 | 未设视图边界 | [13.9](part12-edit-product.html#ch-13-9) |
| 中文输入法候选框飘到角落 | 隐藏 textarea 未跟随光标 | [12.7](part11-render.html#ch-12-7) |
| 页面无响应但不报错 | 递归 + 全局正则 `lastIndex` | [9.3](part08-lightweight-text.html#ch-9-3) |
| markdown/html/txt 打不开 | 门禁用 `Integrated()` | [13.8](part12-edit-product.html#ch-13-8) |
| 以为 xlsx 能编辑图表 | 层级做成线性链 | [13.8](part12-edit-product.html#ch-13-8) |
| AI 说改好了但屏幕没变 | AI 直接改 OOXML 文件 | [13.9](part12-edit-product.html#ch-13-9) |
| 拷贝新包到别的机器还是旧的 | 版本号没 bump，同名覆盖 | [13.10](part12-edit-product.html#ch-13-10) |
| 改了前端界面还是老样子 | 没重新 `go build`（embed） | [13.10](part12-edit-product.html#ch-13-10) |
| 探针静默挂死、结果文件不出现 | 判据字段不存在 / 页内死循环 | [14.2](part13-methodology.html#ch-14-2) |
| 探针拿到的文件比磁盘旧 | 终端里残留的旧 exe 路径环境变量 | [14.2](part13-methodology.html#ch-14-2) |

---

## 全书完

回到 [总目录]({{ '/catalog.html' | relative_url }})，或从 [2.1 文档文件的基本存储形态](ch01-format-map.html#ch-2-1) 重新走一遍。
