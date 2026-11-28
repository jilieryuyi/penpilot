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

本附录由六部分组成，分别介绍技术术语、度量单位换算、文件格式识别方法、典型故障、文件包结构及故障定位索引。各部分均标注了相关正文位置，便于按主题查阅。

| 附录 | 内容 | 适用场景 |
|---|---|---|
| [A 术语表](#app-a) | 全书术语与缩写 | 查询术语及缩写含义 |
| [B 单位换算](#app-b) | twip / EMU / pt / px / mm | 核对长度单位及坐标换算 |
| [C 格式识别决策树](#app-c) | 根据文件特征识别格式 | 排查文件格式误判 |
| [D 故障速查表](#app-d) | 按类别归纳的常见故障 | 查询典型故障及其表现 |
| [E 文件包结构索引](#app-e) | 仓库目录与正文各章的对应关系 | 根据功能模块查找源码 |
| [F 故障定位索引](#app-f) | 常见现象及对应的排查方向 | 根据故障表现查找相关章节 |

---

## 附录 A 技术术语表 {#app-a}

### 容器与封装格式

| 术语 | 含义 |
|---|---|
| **OPC** | Open Packaging Conventions。基于 ZIP，并通过 `[Content_Types].xml` 和 `_rels/` 描述内容类型及部件关系 |
| **part** | 包内的一个成员文件（如 `word/document.xml`） |
| **relationship（关系）** | part 之间的有向引用，有 `Id`/`Type`/`Target`；`TargetMode="External"` 表示包外 |
| **OLE2 / CFB** | Compound File Binary。采用扇区组织方式的复合文件容器，是 `.doc`、`.xls`、`.ppt` 和 `.msi` 等格式的基础封装 |
| **stream / storage** | CFB 中分别用于存储数据流和组织层级结构的对象 |
| **SectorShift** | 扇区大小指数：9 ⇒ 512 字节，12 ⇒ 4096 字节 |
| **PalmDB / PDB** | 记录式容器，是 `.mobi`、`.azw3` 和 `.prc` 等格式采用的基础封装 |
| **Persist 对象** | `.ppt` 中的持久化对象，通过持久化对象表进行定位 |

### 文档结构

| 术语 | 含义 |
|---|---|
| **run** | 具有相同字符格式属性的连续文本片段，是常用的最小文本编辑单位 |
| **FIB** | File Information Block，`.doc` 文件的信息块，包含 `nFib`、`fcMin`、`fcClx` 等字段 |
| **CLX / PlcPcd** | `.doc` 的文本片段定位结构，用于建立 CP（字符位置）与 FC（文件偏移）之间的映射 |
| **CHPX / PAPX / STSH** | `.doc` 中分别用于描述字符属性、段落属性和样式定义的结构 |
| **SST** | Shared String Table，`.xlsx` 和 `.xls` 中用于存储共享字符串的结构 |
| **XF / XFExt** | `.xls` 中的单元格格式记录与扩展格式记录；精确 RGB 颜色信息存储在 XFExt 中 |
| **xfrm** | DrawingML 中描述对象位置、尺寸、旋转和翻转的变换属性，长度单位为 EMU |
| **spTree** | `.pptx` 中的形状树，子元素的排列顺序决定其绘制层级（z-order） |
| **placeholder（占位符）** | `.pptx` 中用于继承版式属性的机制，通常依据 `idx` 与 `type` 共同匹配 |
| **sectPr** | `.docx` 的节属性元素，可出现在段落属性中或 `body` 末尾 |
| **toggle 三态** | 布尔属性具有未设置、启用和禁用三种状态；未设置时通常遵循样式继承规则 |
| **domain / field（域）** | 文档域，例如 `PAGE`、`NUMPAGES`，其显示结果需要经过计算或更新 |
| **SDT** | Structured Document Tag（`w:sdt`），包裹式内容控件 |

### PDF

| 术语 | 含义 |
|---|---|
| **间接对象** | `N G obj … endobj`，用 `(N, G)` 寻址 |
| **xref** | 交叉引用表（或 xref stream），记录每个对象的字节偏移 |
| **trailer** | 指向 `/Root` 等；增量更新靠 `/Prev` 串起来 |
| **CTM** | Current Transformation Matrix，当前变换矩阵 |
| **CID / GID** | 字符 ID / 字形 ID。`code → CID → GID` 是三条不同的映射 |
| **ToUnicode** | PDF 字符码到 Unicode 字符的映射表，供文本提取、搜索和复制等功能使用 |
| **JBIG2 / JPX** | 二值图像 / JPEG2000 压缩 |
| **增量更新** | 保留原有文件内容，并在文件末尾追加新的交叉引用及对象数据；数字签名场景通常依赖该机制保留已签名字节范围 |

### 电子书

| 术语 | 含义 |
|---|---|
| **MOBI7 / KF8** | MOBI 的早期格式与后续格式（KF8，常见扩展名为 AZW3）；部分文件同时包含两种格式的数据 |
| **EXTH** | MOBI 的扩展头（元数据记录） |
| **Frag / Skeleton** | KF8 的正文分片结构，依据 `insertOffset` 将各片段组合为完整正文 |
| **INDX / TAGX** | MOBI 的索引结构 |
| **NAVM / DIRM** | DjVu 的导航/目录块 |
| **IW44 / JB2** | DjVu 的背景层（小波）/ 前景层（二值） |
| **LIT / CHM** | Microsoft Reader 电子书格式与 Compiled HTML Help 帮助文档格式，分别采用相应容器结构及 LZX 压缩 |

### 排版

| 术语 | 含义 |
|---|---|
| **advance** | 字符前进量，即排版时光标沿文字方向移动的距离 |
| **ascent / descent / lineGap** | 分别表示基线以上的度量、基线以下的度量及额外行间距，共同参与行高计算 |
| **hhea vs OS/2** | 字体文件中两组不同的垂直度量数据，应依据具体排版规则选用，不宜混用 |
| **断行 / 禁则 / 悬挂** | 分别指确定换行位置、限制特定字符出现在行首或行尾，以及允许标点超出文本边界的排版规则 |
| **孤行控制** | 控制段落分页时的孤行与寡行，避免仅有一行文字出现在页首或页尾 |
| **绕排（wrap）** | 文本围绕浮动对象排列的方式；具体模式由文档格式及排版规则定义 |
| **Display list** | 排版与后端之间的绘制命令序列 |
| **命中测试（hit test）** | 根据页面坐标确定对应的文本位置或文档对象 |
| **语义地址 / hitmap** | 分别用于标识文档语义位置和页面命中区域的索引体系，应保持各自语义边界 |
| **脏区（dirty rect）** | 内容发生变化后需要重新布局或绘制的区域范围 |

### 工程

| 术语 | 含义 |
|---|---|
| **幂等** | `f(f(x)) == f(x)` |
| **结构化相等** | 对解析后的文档结构进行比较，而非直接比较文件字节；可用于验证回写前后的结构一致性 |
| **round-trip** | 读入 → 写出 → 再读入 |
| **Loss（损失记录）** | 对有损转换中无法保留的信息进行明确记录，并说明具体损失项 |
| **静默排版** | 不计算页码、页眉页脚等完整分页信息的快速布局结果，不能作为最终排版结果使用 |
| **门禁（gate）** | 用于判断某种格式是否支持特定操作的能力判定机制；格式能否打开应依据 `Openable()`，而非 `Integrated()` |

---

## 附录 B 文档度量单位换算表 {#app-b}

### 长度单位换算

| 从 | 到 pt | 说明 |
|---|---|---|
| **twip** | `/ 20` | Word 常用长度单位；20 twip = 1 pt |
| **EMU** | `/ 12700` | DrawingML 长度单位；12,700 EMU = 1 pt |
| **px（96 DPI）** | `× 72 / 96 = × 0.75` | 按 96 DPI 换算的 CSS 像素 |
| **mm** | `* 72 / 25.4 ≈ * 2.8346` | 纸张尺寸常用 |
| **cm** | `* 72 / 2.54 ≈ * 28.3465` | |
| **inch** | `* 72` | |
| **半磅**（`w:sz`） | `/ 2` | `w:sz` 的值以半磅为单位：`w:sz w:val="24"` 表示 12 pt |

### 常见固定值

| 量 | 值 |
|---|---|
| A4 | 210 × 297 mm = 595.28 × 841.89 pt |
| Letter | 8.5 × 11 in = 612 × 792 pt |
| Word 默认页边距 | 上下 1 in；左右 1.25 in（部分旧版模板）或 1 in（部分新版模板） |
| 拉丁文字常见行高 | 约为字号的 1.15–1.2 倍，具体取决于字体度量及排版设置 |
| 中文文字常见行高 | 约为字号的 1.3–1.5 倍，具体取决于字体度量及排版设置 |

### 缩放比例与 DPI 换算

```
导出 DPI = 300 时，1 pt = 300/72 ≈ 4.1667 px
渲染分辨率 = DPI × 物理尺寸（inch）
屏幕分辨率 = devicePixelRatio × zoom × pt * 96/72
```

### 颜色调制参数

| 属性 | 含义 |
|---|---|
| `lumMod` / `lumOff` | 亮度乘 / 加（HSL 空间） |
| `w:themeTint` | **不是**"变亮百分比"，是按十六进制混合（公式见 OOXML 规范） |
| `w:themeShade` | 同上，变暗 |

两者采用不同的计算公式，混用可能导致颜色明暗结果偏离预期。详见 [10.5](part09-model.html#ch-10-5)。
> 颜色值统一采用 `#RRGGBB` 十六进制格式；工具不接受中文颜色名称。

---

## 附录 C 文件格式识别决策树 {#app-c}

**判定顺序会影响识别结果**。各项特征应按决策树所示顺序检查，详见 [2.6](ch01-format-map.html#ch-2-6)。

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

### 各格式的文件特征与识别依据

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

### 三项识别顺序约束

1. **FB2 的识别应先于 IsText**，避免将 XML 格式的 FB2 文件识别为普通文本；
2. **CHM 的识别应先于 IsHtml**，避免 CHM 容器中的 HTML 内容触发错误判定；
3. **IsCsv 的识别应在 IsMarkdown 之后**，避免将 Markdown 表格误判为 CSV。

---

## 附录 D 典型故障与解决方案索引 {#app-d}

本节按照 [14.4](part13-methodology.html#ch-14-4) 所述的七类问题进行归纳，可先确定故障类别，再查阅具体表现。

### ① 三态属性（未设置与显式设值的区别）

| 常见问题 | 可能表现 |
|---|---|
| toggle 属性只有 bool | 继承值被压掉/压不掉 |
| `indent == 0` 当未设置 | 首行缩进无法清零，继承值生效 |
| 样式里"显式空"被当未设置 | 清不掉上级样式 |
| 表格边框 `nil` vs `none` | 想删边框变成"用默认" |

### ② 编码与压缩标志的语义

| 常见问题 | 可能表现 |
|---|---|
| 将 `fcCompressed` 解释为压缩状态标志 | `.doc` 文本解码错误，可能出现中文乱码 |
| 未对 8 位 piece 的 FC 值执行 `fc/2` 换算 | 文件偏移计算错误 |
| `\'hh` 逐字节解 | 汉字变两个怪字符 |
| 未依据 `textEncoding` 处理 1252 或 65001 编码 | MOBI 正文出现字符解码错误 |
| CSV 保存改编码 | 用户脚本读不了 |

### ③ 索引空间与坐标映射

| 常见问题 | 可能表现 |
|---|---|
| 混用语义地址与 hitmap 索引 | 命中位置与实际文本位置不一致 |
| 使用段落序号（如第 3 段）作为持久地址 | 插入内容后，原选区定位发生偏移 |
| 在多个模块中分别实现 `A1 ↔ (row,col)` 转换 | 拖拽填充时单元格位置计算不一致 |
| 单元格地址未完整包含行、列信息 | 跨单元格选区计算错误 |
| 表格 autofit 使用页面宽度而非栏宽 | 多栏排版时表格超出所在栏的可用宽度 |

### ④ 生命周期管理（缓存与对象的有效期不一致）

| 常见问题 | 可能表现 |
|---|---|
| 排版缓存失效时未同步更新 | 命中测试仍使用过期的位置数据 |
| 字体度量缓存键直接使用浮点字号 | 缓存键不稳定，导致命中率降低 |
| 缓存键未包含可用宽度或字体回退链 | 字体或版心宽度变化后仍沿用旧的断行结果 |
| 协作日志未设置回收机制 | 日志持续累积，导致内存占用增加 |
| 将静默排版结果作为最终排版依据 | 页码及页眉页脚等信息可能不准确 |

### ⑤ 异步调用契约

| 常见问题 | 可能表现 |
|---|---|
| IPC 桥接方法未返回 Promise | 调用方执行 `.catch` 时发生异常，可能导致页面白屏 |
| 未将回退 Proxy 赋给页面实际持有的对象引用 | 回退逻辑未生效，并出现方法不存在的错误 |
| 未设置视图边界 | canvas 尺寸为 0，页面无法正常绘制 |
| 在输入法组合输入期间提交编辑操作 | 中文输入过程受到干扰，出现文本异常 |
| 命中测试后直接调用 `focus()`，未控制滚动行为 | 页面发生非预期滚动 |

### ⑥ 边界值与哨兵值处理

| 常见问题 | 可能表现 |
|---|---|
| 将 `0xFFFFFFFF` 作为 KF8 段头处理 | AZW3 解析过程发生异常 |
| KF8 识别仅使用一项判据 | 在 `FileVersion`、`BOUNDARY` 与 EXTH 121 等特征之间发生误判 |
| 未验证 `mimetype` 是否为 ZIP 首成员，仍按 STORE 方式读取 | EPUB 或 ODT 文件无法正确打开 |
| 按字符串顺序排列图片文件名 | `10.jpg` 被排在 `2.jpg` 之前，导致漫画页面顺序错误 |
| 在递归函数中复用带 `lastIndex` 状态的正则表达式 | 可能导致匹配位置异常或递归过程无法终止 |

### ⑦ 递归过程中的状态隔离

| 常见问题 | 可能表现 |
|---|---|
| 递归过程中复用模块级全局正则表达式 | 可能导致页面无响应，且未必产生明确错误信息 |
| 递归处理时未将当前样式或 CTM 状态压入栈中 | 嵌套层级增加后，后续内容的格式或变换状态异常 |
| clip 不进栈 | 后续内容被裁掉 |
| 多个并发任务共同修改单例缓存 | 处理结果出现非确定性异常 |

### 各文件格式的典型问题

| 格式 | 常见问题 | 可能表现 |
|---|---|---|
| docx | 仅处理一处 `sectPr` | 多节文档的页面设置未能正确应用 |
| DOCX | 未保留 `w:proofErr` | 拼写及语法标记显示异常 |
| docx | 将 `vMerge` 合并单元格的中间行作为分页起点 | 跨页合并单元格被错误拆分 |
| docx | 将 `floatOnly` 段落判定为空段 | 浮动图片未被输出 |
| docx | 将 `behindDoc` 对象纳入文字绕排计算 | 后续文字位置发生不必要的偏移 |
| docx | 未处理 `minorEastAsia` 字体设置 | 中文字体主题设置未能正确应用 |
| docx | 使用 `lumMod` 公式计算 `themeTint` | 主题颜色明暗结果错误 |
| XLSX | 将稀疏数据结构按密集矩阵读取 | 内存占用显著增加 |
| xlsx | 覆写 XLS 中 XF 0–14 的内置格式记录 | Excel 可能无法正常打开文件 |
| xlsx | 将共享公式、数组公式或动态数组公式按普通公式处理 | 公式计算或显示结果不正确 |
| xls | 未将 `CONTINUE` 记录拼接到 SST | 较长的共享字符串被截断 |
| xls | 仅从 XF 记录中读取精确 RGB 颜色 | 未读取 XFExt 中的扩展颜色信息，导致颜色不准确 |
| PPTX | 未处理五层属性继承关系 | 字体属性或对象位置计算错误 |
| pptx | 占位符仅依据 `idx` 或 `type` 单项匹配 | 占位符继承关系发生错配 |
| ppt | 未依据 run 长度拆分 `TextAtom` | 多段文本被合并为单一文本块 |
| PPT | 尝试直接回写原格式文件 | 可能破坏文件结构；当前实现仅支持另存为 PPTX |
| PDF | xref 偏移量存在一字节误差 | 交叉引用表无法正确定位对象，文件可能无法打开 |
| pdf | 未生成 `/ToUnicode` 映射表 | PDF 文本无法正确搜索或复制 |
| pdf | 未处理图像流中的 `Predictor` 参数 | 解码后的图像内容出现异常 |
| pdf | 通过启发式猜测内联图像的 `EI` 结束位置 | 图像数据边界判断错误，影响后续内容解析 |
| mobi | 未依据 `textLength` 截断正文数据 | 正文末尾包含无效字符 |
| MOBI | `recindex` 起始索引处理错误 | 图片资源定位异常，可能出现错位或缺失 |
| KF8 | 未依据 `insertOffset` 组合 Frag 与 Skeleton | 正文片段顺序或内容异常 |
| DjVu | 未处理 JB2 共享字典（`Djbz`/`INCL`） | 前景图层无法正确解码 |
| PDG | 按文件名而非阅读顺序排列页面 | 页面显示顺序与实际阅读顺序不一致 |
| PDG | 遇到损坏页面后直接跳过，未保留页序信息 | 后续页面的页码或索引发生偏移 |
| cbr | 未处理固实压缩、`-hp` 加密头或分卷结构 | 压缩包无法正确解码 |
| EMF | 将 `PS_NULL` 或 `BS_NULL` 解释为黑色画笔或画刷 | 图形对象出现大面积黑色填充 |
| wmf | 将 WMF 记录长度按 DWORD 单位解释 | 记录边界计算错误，可能导致解析越界 |
| rtf | `\uN` 负数不加 65536 | 生僻字乱码 |
| HTML | 未实现 `<p>` 元素的隐式闭合规则 | 多个段落被合并为单一文本块 |
| Markdown | 未区分块级与行内解析阶段 | 代码块中的 `*` 等字符被错误识别为强调标记 |

### 工程实现中的典型问题

| 常见问题 | 可能表现 |
|---|---|
| 使用字节级相等判断回写结果 | 对结构等价但序列化结果不同的文件产生误报 |
| 转换过程不满足幂等性 | 重复执行转换后，文件体积持续增加 |
| `go:embed` 指令引用空目录 | Go 编译过程失败 |
| 修改前端资源后未重新构建 Go 程序 | 嵌入资源仍为旧版本 |
| 发布构建未更新版本号 | 不同版本的安装包可能发生同名覆盖 |
| AI 直接修改 OOXML 文件而未经过文档编辑接口 | 文档模型及界面状态未同步更新 |
| 使用 `Integrated()` 判断文件是否允许打开 | Markdown、HTML、TXT 等格式可能被错误排除 |
| 将格式能力关系建模为单一线性层级 | 可能错误推断 XLSX 等格式支持对象级编辑 |
| 性能探针清理 `localStorage` | 浏览器每次导航都会重新执行 `initScript`，可能导致用户偏好设置被清除 |

---

## 附录 E 文件包结构速查表 {#app-e}

仓库根目录对应 Go module `penpilot`。下表列出主要目录及其对应章节：

### 程序入口与统一抽象

| 目录/文件 | 内容 | 章节 |
|---|---|---|
| `office.go` | `document.Office` 接口与实现派发 | [1.3](part00-intro.html#ch-1-3) |
| `source.go` | 数据源抽象（文件/内存/流） | [3.1](part02-foundation.html#ch-3-1) |
| `types.go` | 公共类型 | — |
| `capability/` | `World` / `Tier` / `Entry` / 门禁 | [13.8](part12-edit-product.html#ch-13-8) |
| `cmd/` | CLI：`detect.go`（`sniffType`）、`help.go`、命令实现 | [2.6](ch01-format-map.html#ch-2-6) |
| `open/` | 打开流程、错误归一化 | [1.3](part00-intro.html#ch-1-3) |

### 容器、压缩与编码基础模块

| 目录 | 内容 | 章节 |
|---|---|---|
| `ooxml/` | OPC 包、关系、`[Content_Types]` | [3.1](part02-foundation.html#ch-3-1) |
| `ole2/` | CFB 容器、扇区、FAT/MiniFAT、目录树 | [3.2](part02-foundation.html#ch-3-2) |
| `oleprops/` | OLE 属性流（摘要信息） | [3.2](part02-foundation.html#ch-3-2) |
| `decrypt/` | 加密判定与解密（Agile 等） | [3.3](part02-foundation.html#ch-3-3) |
| `pkcs7/` | 签名/PKCS#7 | [6.6](part05-pdf.html#ch-6-6) |
| `utils/` | 单位换算、字节工具 | [3.6](part02-foundation.html#ch-3-6) |

### 文件格式实现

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

### 文档模型、排版与渲染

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

### 前端实现与宿主集成

| 目录 | 内容 | 章节 |
|---|---|---|
| `editor/core/` | 浏览器排版/编辑内核 | [13.3](part12-edit-product.html#ch-13-3) |
| `editor/js/` | 前端脚本 | [12.7](part11-render.html#ch-12-7) |
| `ui/` | Vite + Electron 桌面端（`ui/electron/`） | [13.9](part12-edit-product.html#ch-13-9) |
| `vscode/` | VS Code 扩展（自定义编辑器） | [13.9](part12-edit-product.html#ch-13-9) |
| `dsh/` | 壳层/宿主适配（插件式） | [13.9](part12-edit-product.html#ch-13-9) |
| `examples/` | 示例 | — |
| `openspec/` `capability/` | 能力与需求规格 | [13.8](part12-edit-product.html#ch-13-8) |

### 构建脚本与性能报告

| 文件 | 内容 |
|---|---|
| `build.sh` / `build.bat` | 构建脚本（`--ui` 会先 bump 版本） |
| `ui/scripts/bump-version.mjs` | 版本号三处同步 |
| `*_perf_report.md` | 性能基线存档（docx/pdf/office/xlsx_formula） |
| `LARGE_DOCX_STREAM_ARCHITECTURE.md` | 大文档流式架构 |
| `*_test.go` | 800+ 测试，是本书技术结论及行为描述的重要验证依据 |

---

## 附录 F 故障现象与定位方法索引 {#app-f}

本节按照常见故障表现列出可能原因及对应的正文位置，可据此开展进一步排查。

| 故障表现 | 可能原因 | 相关章节 |
|---|---|---|
| 文件无法打开，并提示格式不受支持 | 格式识别顺序或文件特征判据存在错误 | [2.6](ch01-format-map.html#ch-2-6)、[附录 C](#app-c) |
| DOCX 打开后中文显示乱码 | 缺少 `minorEastAsia` 字体设置，或字符编码识别错误 | [4.3](part03-ooxml.html#ch-4-3)、[3.5](part02-foundation.html#ch-3-5) |
| HTML 文档仅显示首段，或全文被解析为一个段落 | 未实现 `<p>` 元素的隐式闭合规则 | [9.2](part08-lightweight-text.html#ch-9-2) |
| 排版后行距与预期不符 | `docGrid` 网格设置处理不当，或混用了不同的字体度量数据 | [11.5](part10-layout.html#ch-11-5)、[11.2](part10-layout.html#ch-11-2) |
| 首行缩进无法清除 | `indent == 0` 被错误地视为未设置 | [11.5](part10-layout.html#ch-11-5) |
| 行首出现不应位于行首的标点 | 未正确实现中文排版禁则 | [11.3](part10-layout.html#ch-11-3) |
| 表格细线显示不连续 | 像素对齐处理不一致 | [12.3](part11-render.html#ch-12-3) |
| 表格跨页后合并单元格被拆分 | 分页位置落在 `vMerge` 合并区域内部 | [11.6](part10-layout.html#ch-11-6) |
| 图片与文字的叠放或绕排关系异常 | `behindDoc` 对象被错误纳入文字绕排计算 | [11.7](part10-layout.html#ch-11-7) |
| 浮动图片未显示 | `floatOnly` 段落被错误判定为空段 | [11.7](part10-layout.html#ch-11-7) |
| 偶数页未显示页眉 | 缺少 `even` 页眉时，未回退使用 `default` 页眉 | [11.10](part10-layout.html#ch-11-10) |
| 页码以 `{ PAGE }` 等域代码形式显示 | 域结果未在必要时重新计算或更新 | [11.10](part10-layout.html#ch-11-10) |
| 输入单个字符后出现明显延迟 | 未执行局部失效处理，导致全文重新排版 | [11.11](part10-layout.html#ch-11-11) |
| 大型文档在特定规模下出现明显卡顿或无响应 | 内存峰值过高，或处理流程存在 O(n²) 复杂度操作 | [11.13](part10-layout.html#ch-11-13) |
| 点击位置与光标位置存在偏差 | 命中测试未采用二分查找，或坐标转换未计入缩放比例 | [13.4](part12-edit-product.html#ch-13-4)、[10.4](part09-model.html#ch-10-4) |
| 点行尾跳到下一段 | 行尾空白归属错 | [13.4](part12-edit-product.html#ch-13-4) |
| 页面发生非预期滚动 | 应用主动调用 `scroll`，或聚焦操作触发 scroll-into-view | [12.7](part11-render.html#ch-12-7)、[14.2](part13-methodology.html#ch-14-2) |
| 拖动选区至页面边缘时发生往复滚动 | 自动滚动与边界回弹逻辑相互影响 | [13.5](part12-edit-product.html#ch-13-5) |
| 拖拽填充从相邻格开始 | `A1 ↔ (row,col)` 有两份实现 | [13.5](part12-edit-product.html#ch-13-5) |
| 保存后 Word 提示文件损坏 | 文件被全量重建，或关系 ID 发生不兼容的重排 | [13.2](part12-edit-product.html#ch-13-2)、[4.9](part03-ooxml.html#ch-4-9) |
| 保存后格式漂移 | 前端把排版结果当文档 | [13.6](part12-edit-product.html#ch-13-6)、[10.1](part09-model.html#ch-10-1) |
| 连续保存后文件体积持续增加 | 转换过程不满足幂等性，重复写入了已有内容 | [10.3](part09-model.html#ch-10-3) |
| 导出的 PDF 无法搜索或复制文本 | 未生成 `/ToUnicode` 字符映射表 | [12.6](part11-render.html#ch-12-6) |
| 导出的 PDF 无法打开 | xref 偏移量计算错误 | [12.6](part11-render.html#ch-12-6)、[6.1](part05-pdf.html#ch-6-1) |
| 导出的 PDF 与屏幕显示不一致 | 前端与后端采用了不同的排版结果 | [13.3](part12-edit-product.html#ch-13-3) |
| 打印结果与屏幕显示不一致 | 打印流程使用了简化排版逻辑 | [12.8](part11-render.html#ch-12-8) |
| 页面整体白屏，且未显示错误信息 | 桥接方法未返回 Promise，或 Proxy 未赋给页面实际使用的引用 | [13.9](part12-edit-product.html#ch-13-9)、[14.2](part13-methodology.html#ch-14-2) |
| canvas 尺寸为 0 | 未设视图边界 | [13.9](part12-edit-product.html#ch-13-9) |
| 中文输入法候选框位置异常 | 隐藏的 textarea 未随文本光标更新位置 | [12.7](part11-render.html#ch-12-7) |
| 页面无响应，但未报告明确错误 | 递归过程中复用了带状态的全局正则表达式，其 `lastIndex` 影响后续匹配 | [9.3](part08-lightweight-text.html#ch-9-3) |
| Markdown、HTML 或 TXT 文件无法打开 | 打开能力门禁错误地使用了 `Integrated()` | [13.8](part12-edit-product.html#ch-13-8) |
| XLSX 图表编辑能力被错误判定为可用 | 格式能力模型采用了不恰当的线性层级 | [13.8](part12-edit-product.html#ch-13-8) |
| 文档内容已修改，但界面未反映变更 | 修改绕过文档编辑接口，未触发模型及视图状态更新 | [13.9](part12-edit-product.html#ch-13-9) |
| 部署新安装包后仍运行旧版本 | 版本号未更新，导致新旧安装包发生同名覆盖 | [13.10](part12-edit-product.html#ch-13-10) |
| 修改前端后界面仍显示旧内容 | 未重新构建 Go 程序，嵌入资源未更新 | [13.10](part12-edit-product.html#ch-13-10) |
| 探针未正常结束，且未生成结果文件 | 判据字段缺失，或页面脚本陷入循环 | [14.2](part13-methodology.html#ch-14-2) |
| 探针读取的文件版本早于磁盘上的文件 | 终端环境变量仍指向旧版可执行文件路径 | [14.2](part13-methodology.html#ch-14-2) |

---

## 全书内容索引完毕

可返回[总目录]({{ '/catalog.html' | relative_url }})，也可从[2.1 文档文件的基本存储形态](ch01-format-map.html#ch-2-1)开始重新查阅正文。
