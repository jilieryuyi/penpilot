---
title: "总大纲"
layout: chapter
date: 2026-11-27
book: false
tags: ["Office", "文档引擎"]
---

<div class="qr-float">{% include qr.html %}</div>


# 《手搓 Office 内核》总大纲（v1：格式优先）

> 副题：从字节到像素——用 Go 实现一个能打开、能排版、能编辑、能回写的文档引擎
>
> **v1 的改动**：按你的要求，全书从「各类文件是什么、依据哪份规范」起步，先建立格式地图，
> 再逐个家族由浅入深地拆解析。工程实现（排版 / 输出 / 编辑）后移，因为**解析错误无法靠排版补救**。

---

## 全书结构：三卷

| 卷 | 部 | 主题 | 一句话 |
|---|---|---|---|
| **上卷《格式与解析》** | 0–8 | 格式地图 → 通用地基 → 逐族解析 | 把任意字节变成统一的中间表示 |
| **中卷《模型与排版》** | 9–11 | 中间表示 → 排版 → 绘制输出 | 把模型变成几何与像素 |
| **下卷《编辑与产品化》** | 12–13 | 回写、交互、工程方法 | 把像素变回可编辑、可保存的产品 |

全书骨架对齐本仓库真实分层：

```
字节 → [第1部 格式地图] → [第2部 容器/加密/XML 地基]
     → [第3–8部 各家族解析] → [第9部 统一中间表示]
     → [第10部 排版] → [第11部 绘制/输出] → [第12部 回写/编辑/产品] → 字节
```

---

## 统一体例（每章四节）

1. **问题** —— 这一层要解决什么；不解决会出现什么症状（用真实故障现象描述）。
2. **数据结构** —— 关键 Go 类型 / JSON 契约 / 文件头字段 / 不变量。
3. **算法** —— 伪码 + 复杂度 + 退化与畸形输入。
4. **陷阱与验证** —— 真实坑，每条都对应本仓库一个测试文件或一份样本。

---

## 贯穿全书的标尺：解析四级深度（L0–L3）

每个格式都按这张梯子推进，**不许跳级**：

| 级别 | 名称 | 判据 | 产物 |
|---|---|---|---|
| **L0** | 认得 | 只看头部 N 字节（或成员名）就能判定格式与变体 | `sniffType` 返回一个枚举 |
| **L1** | 拆开 | 能列出容器内所有 part / 流 / 记录段，能按需取任意一段 | part 清单 + 偏移表 |
| **L2** | 读懂 | 能把格式语义映射到中间表示（段落、run、单元格、页对象） | 统一文档模型 |
| **L3** | 写回 | 能只改必要部分、其余原样透传，产物可被原厂软件打开 | 新字节流 |

**L1 是分水岭**：多数"打不开"其实死在 L1（找到 `document.xml`、找到 `WordDocument` 流、找到 KF8 段头），
根本不是 L2 的语义问题。所以上卷每族都先写 L1，再写 L2。

---

# 上卷《格式与解析》

## 第 0 部 导读（3 章）

| 章 | 标题 | 内容要点 |
|---|---|---|
| 0.1 | 为什么手搓 | 不用 COM / LibreOffice / 商业 SDK 的四个理由：确定性、可编辑、可裁剪、可回写；"能看"与"能改"是两个量级 |
| 0.2 | 三条主线 | 读（字节→模型）、排（模型→几何）、写（模型→字节）；为什么三条线必须共用一套中间表示 |
| 0.3 | 统一的文档抽象 | `document.Office` 六个方法就是最小闭环；哪些能力**故意**不在接口上（`ExportDocx` 等）；为什么 CBZ/PDG 不在其中 |

## 第 1 部 格式全景与规范参考（7 章）★ 当前起点

| 章 | 标题 | 内容要点 |
|---|---|---|
| 1.1 | 三种字节形态 | **容器型**（ZIP/CFB/PDB）、**记录型**（BIFF/Escher/EMF）、**文本型**（XML/RTF/CSV）；一个文件可以同时是三者（PDF 既是文本语法又嵌二进制流） |
| 1.2 | 四种文档世界 | `World = flow / grid / canvas / fixed`：决定"页"如何产生、哪些编辑在语义上成立；**世界 ≠ 格式家族**（docx 与 pdf 都能存文字，但一个是流式一个是固定页） |
| 1.3 | 家族树与亲缘关系 | 谁是谁的容器（docx 是 ZIP；doc 是 CFB；epub/odt/docx/cbz 同为 ZIP 但四族）、谁是谁的变体（MOBI vs KF8、ODT vs OTT、CHM vs CHW）、改名后的归属 |
| 1.4 | 规范参考地图 | 一张表说清：哪份规范管哪一段、规范里最该先读哪几节、哪些格式**没有**公开规范（MOBI/KF8/LIT/CHM 只有逆向文档） |
| 1.5 | 格式身份证表 | 全格式一览：魔数 / 扩展名 / MIME / 容器 / 压缩 / 加密 / 有否文本层 / 世界 / 难度星级 / L3 能否写回 |
| 1.6 | 判定顺序为什么不能随便排 | `sniffType` 的真实次序与四条硬约束：RAR 必须最先、FB2 必须在 `IsText` 之前、LIT/CHM 必须在 `IsHtml` 之前、OLE2 三兄弟魔数分不开只能看流表 |
| 1.7 | 先看一眼的三条命令 | hexdump 前 64 字节 / `unzip -l` 看成员 / 本仓库 `--cmd=meta` 与 `--cmd=info`；为什么调试从"看图"开始而不是从读代码开始 |

## 第 2 部 通用地基：容器、压缩、加密、XML、单位（6 章）

这一部不针对任何单一格式，但**每个格式都要用到**；顺序即依赖顺序。

| 章 | 标题 | 内容要点 |
|---|---|---|
| 2.1 | ZIP 与 OPC 包 | 中央目录 / 局部头 / 数据描述符；`[Content_Types].xml`、`_rels/.rels`、part 命名与关系类型；为什么不能硬编码 `word/document.xml` |
| 2.2 | OLE2 / CFB | 头（SectorShift 512/4096）、MSAT/FAT/MiniFAT、目录树、流边界、零长度流与截断容错；`IsDoc/IsXls/IsPpt` 的探针方式 |
| 2.3 | 文档加密 | Standard handler R2–R4、Agile（AES+HMAC）、RC4/AES 流内 `Filter`、CFB 的 Extensible encryption 为何不支持；`WithPassword` 的失败语义 |
| 2.4 | XML 层为什么不用 `encoding/xml` | 命名空间前缀爆炸、属性顺序有意义、未知节点必须原样保留、`xml:space`；自研轻量 DOM 的取舍与序列化幂等 |
| 2.5 | 压缩与编码算法 | DEFLATE / LZX / PalmDOC / HUFF-CDIC / BZZ / IW44 / JB2 的定位（谁解谁）；字符编码：GBK/GB18030、UTF-16、`fcCompressed` |
| 2.6 | 单位、度量与字体容器 | twip/EMU/pt/px/half-point/1-100mm/1-8pt；sfnt（ttf/otf/ttc/woff）表目录；为什么单位错一位会全线错位 |

## 第 3 部 OOXML 家族：从包到语义（9 章）

| 章 | 标题 | 内容要点 |
|---|---|---|
| 3.1 | OOXML 包解析最小闭环 | 读 `[Content_Types].xml` → 读 `_rels` → 定位主 part；`docx/xlsx/pptx` 三个入口共用这一层（`opc`/`opc_parse.go`） |
| 3.2 | docx：正文流 | `document.xml` → `w:p` / `w:r` / `w:t`；段落与 run 的边界、`w:proofErr` 等噪声节点、`w:sdt` 包裹 |
| 3.3 | docx：四张表 | `styles.xml`（继承链 + toggle 语义）、`numbering.xml`（编号空间）、`theme1.xml`（字体与颜色）、`settings.xml`（兼容开关） |
| 3.4 | docx：块级对象 | 表格（`tblGrid`/`vMerge`/嵌套）、图片（`a:blip` + `rId` 递归）、页眉页脚、域（`fldSimple`/`instrText`）、批注与修订 |
| 3.5 | xlsx：三张核心 part | `workbook.xml` / `worksheet.xml` / `sharedStrings.xml`；稀疏 `r`/`c` 引用、`t="s"` 与内联字符串、合并区 |
| 3.6 | xlsx：样式与公式 | `styles.xml` 的 `cellXfs` 索引语义；`<f>` 公式文本 + `<v>` 缓存值为什么必须成对保留；共享公式与数组公式 |
| 3.7 | xlsx：绘图与图表 part | `drawing*.xml` 锚点、`chart*.xml`、`DISPIMG`/`richValue`/`cellImages` 三套历史机制 |
| 3.8 | pptx：继承链 | `presentation.xml` → `slide` → `slideLayout` → `slideMaster` → `theme`；占位符、`spTree` 顺序即 z 序 |
| 3.9 | OOXML 的关系网与写回 | `rId` 重排、`[Content_Types]` 同步、未知节点透传；round-trip 的"等价"判据（自闭合 / 属性序 / 空白） |

## 第 4 部 二进制 Office 逆向（5 章）

| 章 | 标题 | 内容要点 |
|---|---|---|
| 4.1 | `.doc` 总图 | FIB 字段地图、`WordDocument`/`0Table`/`1Table` 三条流、`fWhichTblStm`；只读 FIB 就能走一半 |
| 4.2 | `.doc` 正文 | piece table（CLX/PlcPcd）、`fcCompressed`、CHPX/PAPX 属性块、样式表（STSH） |
| 4.3 | `.xls`（BIFF8） | 记录流骨架、`SST`、`XF`/`XFExt`（56 色调色板 + 精确 RGB）、`FORMULA` 的缓存值、`msoDrawingGroup` |
| 4.4 | `.ppt` | `Current User` 链、`PowerPoint Document` 的 persist 对象、Escher 容器、文本 atom、`SlideListWithText` |
| 4.5 | 归一化策略 | 老格式统一走 `ExportDocx`/`ExportXLSX`/`ExportPPTX`，把"支持 N 种格式"降维成"3 种引擎 + N 个转换器"；哪一侧有损、如何如实报损 |

## 第 5 部 PDF 解析（6 章）

| 章 | 标题 | 内容要点 |
|---|---|---|
| 5.1 | 对象模型与 xref | 8 种对象类型、`trailer`/`/Encrypt`、xref 表 / xref 流 / 对象流、页面树环检测、退化 xref 修复、线性化读 |
| 5.2 | 内容流解释器 | 图形状态栈、CTM、路径构造与填充、文本矩阵 `Tm/Td/TJ`、Form XObject、内联图像、未知算子容错 |
| 5.3 | PDF 字体 | Type1 / TrueType / Type3 / Type0-CID；`ToUnicode`/CMap/编码表；中文 CMap 与字体替换 |
| 5.4 | PDF 图像与滤镜 | Flate/LZW/ASCII85/ASCIIHex/RunLength；DCT/JPX/JBIG2/CCITT；SMask、预测器、翻转变换 |
| 5.5 | 结构、批注与可访问性 | 标签树、`StructTreeRoot`、标注外观流、`/OC` 可选内容、`OutputIntent` |
| 5.6 | 表单与签名 | AcroForm 字段继承、FDF/`/NeedAppearances`、PKCS#7、增量修订与 MDP |

## 第 6 部 电子书与帮助文档解析（6 章）

| 章 | 标题 | 内容要点 |
|---|---|---|
| 6.1 | EPUB | OCF 容器 + `container.xml`、OPF（spine/manifest/metadata）、NAV 与 NCX 双目录、作者 CSS 的保留与内联 |
| 6.2 | ODT / OTT | ODF XML 与 docx 的语义对照（`text:h` ↔ `w:pStyle`、`text:outline-level` 继承链）、样式自动名的处理 |
| 6.3 | PalmDB 底座 | PDB 头、记录表、`BOOK`/`MOBI` 标识；同一底座上跑三种电子书，先把底座拆干净 |
| 6.4 | MOBI7 | PalmDOC 压缩、EXTH、`INDX` 索引、图像与 `FDST`/`FLIS` 分片、HTML 片段拼装 |
| 6.5 | KF8 / AZW3 | 双段（MOBI7+KF8）结构、`BOUNDARY`、`FileVersion=8`、`EXTH 121` 的**值**语义（0xFFFFFFFF 哨兵）、Frag/索引表 |
| 6.6 | LIT 与 CHM | LIT：`ITOLITLS` → LZX → 二进制标记流 → XHTML；CHM：ITSF/ITSP → 目录区 → LZX 内容区 → 主题页与 `.hhc` 目录；`.chw` 为何只有索引 |

## 第 7 部 漫画、扫描书与元文件（5 章）

| 章 | 标题 | 内容要点 |
|---|---|---|
| 7.1 | CBZ / CBR | 自然序排页、图片成员判定、页盒折算；RAR 的三条硬边界（固实 / 固实页盒 / `-hp` 加密头） |
| 7.2 | PDG（超星） | 三种页字节形态（清晰版 / 00H-02H / 文本层版）、**阅读顺序**排页表、坏页必须保留、ZIP 与 RAR 两种容器 |
| 7.3 | DjVu | `AT&T FORM` / `DIRM` 目录、BZZ 文本层、IW44 小波、JB2 位图、分块合成与页盒 |
| 7.4 | EMF | `EMR_*` 记录回放、设备上下文、`BS_NULL` 与光栅拟合、文本提取为何"覆盖度视文件而定" |
| 7.5 | WMF | 标准头 vs Aldus placeable 头、16 位记录、与 EMF 的映射关系 |

## 第 8 部 轻量文本格式（4 章）

| 章 | 标题 | 内容要点 |
|---|---|---|
| 8.1 | RTF | 控制字 / 组 / 目标（`\*`）、字符集与 `\uN` 回退、样式表与列表表、图片 `\pict`；为什么 RTF 值得自研排版轨 |
| 8.2 | HTML | 容错解析、`<style>` 与内联样式、表格布局、图片与 `data:` URI；为什么 CHM/EPUB 都最终落到这一层 |
| 8.3 | Markdown | CommonMark 块级/行内两段式、GFM 表格与任务列表、递归内联的正确写法（模块级全局正则会导致死循环） |
| 8.4 | CSV 与纯文本 | RFC 4180、引号/换行/编码、分隔符嗅探；纯文本的分页与"无结构即最难的排版" |

## 第 9 部 统一中间表示（7 章）

| 章 | 标题 | 内容要点 |
|---|---|---|
| 9.1 | 语义真源分层 | `docx` 是 ECMA-376 语义真源，`ast` 是编辑层，`celement` 是前端契约；为什么不能只留一份模型 |
| 9.2 | 内容元素模型 | `celement.Element` 的字段取舍：哪些属性必须落到前端，哪些只留 `extension` 旁路（图片 `drawingXml`） |
| 9.3 | 双向转换与幂等 | `docx ⇄ CE JSON` round-trip 的等价判据；单元测试怎么写"等价"而不是"相等" |
| 9.4 | 单位与坐标 | twip/EMU/pt/px 的换算表、`CeNum` 为何必须容忍小数（前端回传 `0.7407…`） |
| 9.5 | 样式、主题、颜色 | `docDefaults` → `basedOn` → 直接格式；`srgbClr`/`sysClr`/`lumMod`/`prstClr` 三套表达 |
| 9.6 | 编号空间与列表 | `abstractNum`/`num`/`ilvl`/`lvlText`；编号空间合并与中文模板；列表错位十有八九在这里 |
| 9.7 | 选择器与地址 | 稳定地址（第 3 段第 2 个 run）、`hitmap` 与选择器索引空间为何必须分开 |

## 第 10 部 排版引擎（13 章）

| 章 | 标题 | 内容要点 |
|---|---|---|
| 10.1 | 流水线总览 | pull 流 → 块盒 → 行盒 → 页 → display list；每级不变量；为什么"两遍"不可避免 |
| 10.2 | 字体与度量 | hmtx / OS-2 / ascent-descent、CJK 等宽与比例、字号取整、`glyphcache` |
| 10.3 | 断行算法 | UAX#14 简化、CJK 禁则与标点悬挂、西文连字符、无空格长串硬断、`fitprefix` 二分 |
| 10.4 | 行内布局 | run 拆分、字距/字符缩放/上下标、`ruby`、`bidi`、行内图片与基线 |
| 10.5 | 段落布局 | 缩进三型、行距三型（multiple/exact/atLeast）、`docGrid`；`indent==0` 的覆盖语义 |
| 10.6 | 表格布局 | auto/fixed 列宽、单元格边距、`vMerge` + `rowspan`、跨页拆行、嵌套表 |
| 10.7 | 浮动与绕排 | inline/floating/`floatOnly`、锚点基准、六种 wrap、`distT/B/L/R`；绕排为何必须两遍 |
| 10.8 | 分页与分节 | widow/orphan、`keepNext`/`keepLines`、分节符、偶奇页页眉、空白页补齐 |
| 10.9 | 分栏 | 多栏流、栏平衡、跨栏对象、栏内表格 |
| 10.10 | 页眉页脚与域 | 首/偶/奇页眉、`PAGE`/`NUMPAGES` 两遍求值、页码域与物理页码对应 |
| 10.11 | 增量与静默排版 | dirty rect 合并、只重排一段、`silent_layout` 只算几何不出图、前后端几何一致 |
| 10.12 | 网格与画布世界的排版 | 行高列宽/autofit/冻结；形状绝对定位与 z 序；两种世界为何不能共用流式分页 |
| 10.13 | 性能工程 | 预算模型、四级缓存（字体/字形/布局/图片）、并发边界、大文档 cliff 与 pprof |

## 第 11 部 绘制与输出后端（8 章）

| 章 | 标题 | 内容要点 |
|---|---|---|
| 11.1 | Display list | 记录器/重放器、变换栈、clip、gstate、稳定绘制顺序 |
| 11.2 | 字形与路径 | 轮廓提取、转曲时机、fake bold / faux italic、下划线去重 |
| 11.3 | 光栅化 | 抗锯齿、像素吸附（CJK snap）、halftone、图片缩放与 `jpeg444` |
| 11.4 | SVG 后端 | 一个 device 的最小实现、文本 vs 路径、字体回退、pt→viewBox |
| 11.5 | 位图后端 | RGBA 画布、长图（`AllInOne`）、内存上限与分块 |
| 11.6 | PDF 写出 | 对象图与 xref、字体子集（Type0/CID）、图片直通、全量与增量写 |
| 11.7 | HTML / Canvas 后端 | 浏览器内重放与 Go 渲染一致性；前端为何要独立 hit test 与光标绘制 |
| 11.8 | 打印 | 打印范围、缩放、页边距外扩、打印分页与屏幕分页的差异 |

## 第 12 部 编辑、回写与产品化（10 章）

| 章 | 标题 | 内容要点 |
|---|---|---|
| 12.1 | 编辑模型 | dirty 标记、修订（revision）、批注、SDT；最小编辑单位为何是 run 而不是字符 |
| 12.2 | 回写 OOXML | 只改必要 part、未知节点透传、rels 与 `[Content_Types]` 同步、保存阶段 |
| 12.3 | 浏览器端编辑器内核 | `editor/core`：渲染循环、页容器、虚拟滚动、命令总线 |
| 12.4 | 命中测试与选区 | hitmap、单元格命中、跨容器选区、光标绘制与 `preventScroll`、IME 合成 |
| 12.5 | 表格交互 | 单元格选择/拖拽填充/合并、A1 ↔ 行列、边缘自动滚动回弹 |
| 12.6 | 保存链路 | CE JSON 回传 → Go 重算 → 写盘；"说改好了但屏幕没变"通常是绕过了桥 |
| 12.7 | 协作 | OT 变换、并发编辑的快照与回收、`collab` 与 `capability` 的边界 |
| 12.8 | 能力矩阵与门禁 | `capability` 的 World/Tier/Op：为什么判据必须唯一，漏判的后果是"不该改的文档被改写" |
| 12.9 | Electron 外壳与 VS Code 扩展 | 进程模型、IPC 桥（必须返回 Promise）、自定义编辑器、AI 改文档必须走文档工具 |
| 12.10 | 构建与发布 | `go:embed` 前端产物、交叉编译、产物命名与版本号（同名覆盖事故） |

## 第 13 部 工程方法论（4 章）

| 章 | 标题 | 内容要点 |
|---|---|---|
| 13.1 | 保真度测试 | 基准文档集 + 几何/像素断言；为什么断言 y 坐标比断言截图稳 |
| 13.2 | 探针文化 | Playwright 页内自检脚本、进度文件二分、冻结页面里怎么取状态 |
| 13.3 | 基准与回归 | 每格式性能基线、pprof 清单、"优化前先量化" |
| 13.4 | 踩坑总表 | 全书 100+ 条陷阱的分类索引（容器/单位/继承/排版/前端/探针） |

---

## 附录

- A. 术语表（part / rel / CE / display list / silent layout / fitprefix …）
- B. 单位换算与精度表
- C. 格式嗅探决策树（一张图）
- D. 包结构速查（本仓库实际目录 ↔ 书中章节）
- E. 规范与参考资料清单（编号 + 官方链接 + "先读哪几节"）

---

## 规模与节奏

- 3 卷 / 13 部 / 约 85 章
- 每章 3000–5000 字 + 2–4 张图/表 + 1 个可复现的最小例子
- 全书约 **30 万字**

**写作顺序（已按你的要求调整）**：

1. 第 1 部（格式全景与规范参考）—— 7 章，先把"地图"画完
2. 第 2 部（通用地基）—— 6 章，所有格式共用
3. 第 3 部起逐族深入：OOXML → 二进制 Office → PDF → 电子书 → 漫画/扫描 → 轻量文本
4. 上卷完成后才进中卷（模型与排版）

---

## 已交付

- `ch01-format-map.md` —— 第 1 章正文（1.1–1.7 全节，含规范地图表与格式身份证表）
