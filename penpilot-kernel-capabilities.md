# PenPilot 内核功能总览

> 一份「能做什么」的完整清单：覆盖哪些格式、每个格式能做哪些操作、能导出什么、能编辑到什么程度，以及明确的边界在哪里。
>
> 权威事实来源是代码本身：格式与能力矩阵在 `capability/format.go` 与 `capability/capability.go`（路径相对内核仓库根）。本文与矩阵不一致时，以矩阵为准。

---

## 目录

1. [一句话定位](#一句话定位)
2. [设计原则：为什么不是「又一个格式转换器」](#设计原则为什么不是又一个格式转换器)
3. [内核全链路](#内核全链路)
4. [格式覆盖总表](#格式覆盖总表)
5. [四种文档世界与四档能力](#四种文档世界与四档能力)
6. [通用内核能力](#通用内核能力)
7. [分族功能场景](#分族功能场景)
   - [Word 系](#word-系)
   - [演示文稿系](#演示文稿系)
   - [表格系](#表格系)
   - [PDF / OFD / DjVu](#pdf--ofd--djvu)
   - [漫画与超星 PDG](#漫画与超星-pdg)
   - [电子书系](#电子书系)
   - [轻量文本系](#轻量文本系)
   - [Windows 元文件](#windows-元文件)
8. [另存为与写回矩阵](#另存为与写回矩阵)
9. [编辑能力场景](#编辑能力场景)
10. [产品形态与接入方式](#产品形态与接入方式)
11. [AI 原生编辑](#ai-原生编辑)
12. [排版与渲染内核](#排版与渲染内核)
13. [工程与质量保障](#工程与质量保障)
14. [明确的边界与限制](#明确的边界与限制)
15. [相关文档](#相关文档)

---

## 一句话定位

PenPilot 是一个**纯 Go 实现的文档内核**：不依赖 Microsoft Office、WPS 或 LibreOffice，不依赖 CGO（真实向量检索可选开启），把 Office 文档、PDF、版式文档、电子书、漫画压缩包统一解析成**可排版、可渲染、可编辑、可写回**的模型，并在同一套能力矩阵下同时对外提供 CLI、HTTP 编辑器、桌面客户端、VS Code 扩展、Agent 工具与多语言 SDK。

它解决的核心问题不是「把 A 格式转成 B 格式」，而是：

> 一份文件，从**读得懂**（解析）→ **画得出**（排版渲染）→ **改得了**（结构化编辑）→ **存得回**（写回原容器），全程不落到外部软件，且每一步的能力边界都在服务端被**显式判定**，而不是靠前端藏按钮。

---

## 设计原则：为什么不是「又一个格式转换器」

| 原则 | 含义 | 反例（本内核刻意不做的事） |
|---|---|---|
| 单一能力真源 | 一个格式属于哪个世界、能到哪一档、允许哪些操作，只由 `capability` 包回答 | 各入口各自 `if ext == ".docx"` 判断，漏判的后果是「不该被改的文档被改写」 |
| 已登记 ≠ 已接入 | 矩阵先登记「这是什么、上限在哪」，引擎接好后再填引擎字段 | 未接入的格式被当成「不认识」，用户拿不到可行动的原因 |
| 能力按世界判定 | `flow` / `grid` / `canvas` / `fixed` 四种世界决定「页」怎么来、哪些操作在语义上成立 | 按格式名分支，新格式上线就要改十几处 |
| 拒绝必须结构化 | 拒绝返回 `code` + `format` + `tier` + `op` + 文案，前端据此决定「禁用并说明」还是「回落预览」 | 一句 `not supported` |
| 前端隐藏 ≠ 安全边界 | 工具条按 `/api/editor/info` 下发的能力渲染，但服务端独立再判一次 | 只靠前端隐藏按钮 |
| 写回优先于转换 | 能原地写回就不改容器：`.rtf` 写回 `.rtf`、`.odt` 写回 `.odt`、`.xls` 写回 BIFF8 | 一律先转 `.docx`，用户打开发现格式变了 |
| 有损必须承认 | 每个有损点都写在矩阵注释与文档里，不假装往返无损 | 静默丢图表、丢公式、丢批注 |

---

## 内核全链路

```text
输入字节
  │
  ├─ ① 类型识别（内容嗅探优先，扩展名兜底）
  │     魔数 / 容器成员表 / MIME 成员 / 根元素命名空间 / 纯文本末位嗅探
  │
  ├─ ② 解析（每个格式一个包）
  │     ZIP + XML（OOXML / ODF / OCF / OFD）· OLE2 + 二进制记录流（doc/xls/ppt）
  │     · PDF 对象模型 · RAR/ZIP 成员表（漫画 / PDG）· 单文件 XML（FB2）· 记录流（EMF/WMF）
  │
  ├─ ③ 统一模型
  │     document.Office（文本 / 图片 / 字体 / 段落 / 渲染 / 导出）
  │     或 世界专属模型（CE 正文模型 / 网格工作表 / 画布对象树 / 固定页显示列表）
  │
  ├─ ④ 排版（layout）
  │     流式：断行、分页、表格跨页、页眉页脚、分栏、浮动、避头尾
  │     网格：行高列宽、合并、冻结、打印区域       画布：母版/版式继承 + 绝对坐标
  │     固定页：不做重排，按源文件给出的几何重放
  │
  ├─ ⑤ 绘制（display）
  │     显示列表（LDL2）：OpText / OpImage / OpPath / OpClip … 与设备无关
  │     设备后端：SVG · PNG/JPG/BMP/GIF/TIFF（栅格）· PDF · HTML Canvas · HTML 语义
  │
  ├─ ⑥ 编辑（可选，按能力档）
  │     操作原子经服务端判定 → 变更事务 → 回执（改动页 + 脏区）→ 撤销/重做
  │
  └─ ⑦ 输出
        写回原容器 / 另存为其它容器 / 导出图片 / HTTP 编辑器会话 / Agent 工具回执
```

关键点：**解析、排版、绘制、编辑、写回是五段独立可替换的管线**。所以「把 PDF 渲染成 SVG」与「把 docx 导出 PDF」共用同一套绘制设备；「编辑 docx」与「编辑 epub」共用同一套流式引擎，差别只在打开时把原容器映射成同一种内容模型。

---

## 格式覆盖总表

### 判定口径

- **世界**：`flow` 流式 / `grid` 网格 / `canvas` 画布 / `fixed` 固定页。
- **能力档**：`fullEdit` 完全编辑 / `cellEdit` 单元格编辑 / `objectEdit` 对象编辑 / `inkAnnotation` 只读批注。
- **引擎**：已接入排版引擎才是「打得开并排版」；`—` 表示该格式回落**静态 HTML 预览**（能读能复制、不能编辑），或根本没有打开通路。
- **写回产物**：保存时真正落盘的容器，可能与源格式不同（有损点见[边界](#明确的边界与限制)）。

### 总表

| 格式 | 扩展名 | 世界 | 能力档 | 引擎 | 打开形态 | 写回产物 |
|---|---|---|---|---|---|---|
| Word OOXML | `.docx` `.docm` `.dotx` `.dotm` | flow | fullEdit | flow | 可编辑 | `.docx`（原容器） |
| Word 97-2003 | `.doc` `.dot` | flow | fullEdit | flow | 可编辑（打开时升 OOXML） | `.docx` |
| RTF | `.rtf` | flow | fullEdit | flow | 可编辑（自研 RTF 排版） | `.rtf`（原容器） |
| OpenDocument 文本 | `.odt` `.ott` | flow | fullEdit | flow | 可编辑（原生直开） | `.odt` / `.ott`（按源包 `mimetype`） |
| EPUB | `.epub` | flow | fullEdit | flow | 可编辑（原生直开） | `.epub`（OCF 重建） |
| FictionBook | `.fb2` | flow | fullEdit | flow | 可编辑（原生直开） | `.fb2`（原容器） |
| MOBI | `.mobi` `.prc` `.azw` | flow | fullEdit | flow | 可编辑（打开时升 OOXML） | `.docx` |
| AZW3 (KF8) | `.azw3` | flow | fullEdit | flow | 可编辑（打开时升 OOXML） | `.docx` |
| Microsoft Reader | `.lit` | flow | fullEdit | flow | 可编辑（原生直开） | `.docx` |
| HTML 帮助 | `.chm` | flow | fullEdit | flow | 可编辑（原生直开） | `.docx` |
| Markdown | `.md` `.markdown` `.mdown` `.mkd` | flow | fullEdit（上限） | — | 静态预览，只读 | — |
| HTML | `.html` `.htm` | flow | fullEdit（上限） | — | 静态预览，只读 | — |
| 纯文本 | `.txt` `.text` | flow | fullEdit（上限） | — | 静态预览，只读 | — |
| Excel OOXML | `.xlsx` `.xlsm` `.xltx` `.xltm` `.xlam` | grid | cellEdit | grid | 单元格编辑 | `.xlsx`（增量整包序列化） |
| Excel 97-2003 | `.xls` | grid | cellEdit | grid | 单元格编辑 | `.xls`（BIFF8 重建，有损） |
| CSV | `.csv` | grid | cellEdit | grid | 单元格编辑 | 不保存（可另存 `.xlsx`） |
| PowerPoint OOXML | `.pptx` `.pptm` `.ppsx` `.ppsm` `.potx` `.potm` | canvas | objectEdit | canvas | 对象编辑 | `.pptx`（增量整包序列化） |
| PowerPoint 97-2003 | `.ppt` | canvas | objectEdit | canvas | 对象编辑（形状文本） | 不保存（可另存 `.pptx`） |
| PDF | `.pdf` | fixed | inkAnnotation | fixed | 只读 + 批注/表单 | `.pdf`（增量修订） |
| OFD 版式文档 | `.ofd` | fixed | inkAnnotation | fixed | 只读（可选中文字） | 不保存 |
| DjVu | `.djvu` `.djv` | fixed | inkAnnotation | fixed | 只读 | 不保存 |
| CBZ 漫画 | `.cbz` | fixed | inkAnnotation | fixed | 只读 | 不保存 |
| CBR 漫画 | `.cbr` | fixed | inkAnnotation | fixed | 只读 | 不保存 |
| 超星 PDG | `.pdg` `.pdz` / `.zip` `.rar` 包 | fixed | inkAnnotation | fixed | 只读 | 不保存 |
| EMF | `.emf` | fixed | inkAnnotation | — | 无打开通路（仅 CLI 转图） | — |
| WMF | `.wmf` | fixed | inkAnnotation | — | 无打开通路（仅 CLI 转图） | — |

### 读这张表要注意的三点

1. **`fullEdit` 是能力上限，不等于「已接入」**。Markdown / HTML / 纯文本的 Tier 是 `fullEdit`（它们属于流式世界，理论上可以给到完全编辑），但引擎是 `EngineNone`，实际打开走静态 HTML 预览：能读、能选中复制、不能编辑。判「能不能打开」要用 `Openable()`，判「能不能编辑」要用 `Editable()`，两者不是一回事。
2. **`.doc` / `.mobi` / `.azw3` / `.lit` / `.chm` 是「可编辑，但写回不是原格式」**。它们打开时被映射成 OOXML 包，保存产出 `.docx`；仓库里没有这些格式的序列化器（`.doc` 的二进制写回、MOBI/KF8/LIT/CHM 的打包器都不存在）。界面上会如实把产物扩展名显示为 `.docx`。
3. **`inkAnnotation` 的 `annotate` / `ink` / `formFill` / `save` 不是每个格式都兑现**。目前只有 PDF 真的实现了批注、表单与写回；OFD / DjVu / CBZ / CBR / PDG 只实现了渲染，这四个能力位按未接入**明确拒绝**（保存回 `no_edit_model`），不会静默丢改动。

---

## 四种文档世界与四档能力

### 四种世界：决定「页」从哪来

| 世界 | 含义 | 页怎么产生 | 落在这一世界的格式 |
|---|---|---|---|
| `flow` 流式 | 内容顺序铺排 | 排版算出来的（断行、分页、表格跨页） | `docx` `doc` `rtf` `odt` `epub` `fb2` `mobi` `azw3` `lit` `chm` `md` `html` `txt` |
| `grid` 网格 | 单元格坐标定位 | 「页」是工作表 + 打印分页 | `xlsx` `xls` `csv` |
| `canvas` 画布 | 对象自由定位 | 一张幻灯片 = 一页，对象按绝对坐标摆放 | `pptx` `ppt` |
| `fixed` 固定页 | 页面几何由源文件给定 | 源文件说有几百页就是几百页，不可重排 | `pdf` `ofd` `djvu` `cbz` `cbr` `pdg` `emf` `wmf` |

世界的意义不是分类标签，而是**决定哪些操作在语义上成立**：

- 流式世界没有「单元格」，所以 `editCell` 无意义。
- 网格世界没有「段落流」，所以 `editPara` 无意义。
- 固定页世界**故意**不提供重排能力：ISO 32000 的增量修订只能追加对象，把 PDF 的段落挪一下位置在语义上就是「重做一页」。

### 四档能力：决定「能改到什么程度」

等级是**操作集的包含关系**，不是强弱排序：`cellEdit` 与 `objectEdit` 互不包含，但都严格包含于 `fullEdit`。

| 档位 | 中文标签 | 允许的操作原子 |
|---|---|---|
| `fullEdit` | 完全编辑 | view · selectText · export · editText · editPara · editLayout · editCell · editObject · editMedia · annotate · ink · formFill · save |
| `cellEdit` | 单元格编辑 | view · selectText · export · editCell · save |
| `objectEdit` | 对象编辑 | view · selectText · export · editObject · editMedia · save |
| `inkAnnotation` | 只读批注 | view · selectText · export · annotate · ink · formFill · save |

下发给前端的是 `allowedOps`（操作原子数组），不是档位名。前端不需要自己推导「cellEdit 能不能改段落」，服务端也不需要信任前端。

### 十三个操作原子

| Op | 中文 | 覆盖的端点/动作 |
|---|---|---|
| `view` | 阅读 | 取页块 / 页盒 / 字体 subset / 进度 / SSE 事件流 |
| `selectText` | 选择与复制文本 | 只读世界也要显式放行 |
| `export` | 导出 | HTML / PNG / PDF / DOCX…（产物是新文件，不改原件） |
| `editText` | 改写正文 | run 级插入/删除/替换 |
| `editPara` | 调整段落格式 | 对齐 / 间距 / 列表 / 样式 |
| `editLayout` | 调整页面与版式结构 | 插入/删除块、分节、页面设置、样式表 |
| `editCell` | 修改单元格 | 值 / 公式（网格世界） |
| `editObject` | 修改画布对象 | 几何 / 属性 / 对象内文字（画布世界） |
| `editMedia` | 修改媒体 | 插入 / 替换 / 删除图片 |
| `annotate` | 添加批注标记 | 高亮 / 下划线 / 删除线 / 方框 |
| `ink` | 书写墨迹 | 矢量手写路径 |
| `formFill` | 填写表单 | PDF AcroForm 字段 |
| `save` | 写回文档 | 增量修订也算；另存为归 `export` |

### 结构化拒绝码

服务端拒绝时返回机器可读的 `code`，前端据码分支（文案可改，码不可改）：

| 码 | 含义 | 用户该做什么 |
|---|---|---|
| `unknown_format` | 格式不在矩阵里 | 回落静态预览，或先登记矩阵行 |
| `not_integrated` | 已声明但引擎未接入 | 明确告知缺的是哪个世界的引擎 |
| `tier_forbidden` | 当前档位不允许该操作 | 换格式，或只做允许的操作 |
| `no_edit_model` | 引擎在跑，但本格式没有可编辑正文模型 | 切成「只读批注」界面，而不是显示一堆禁用按钮 |
| `shell_readonly` | 本次是以壳层只读方式打开的 | 去掉 `--readonly` 重开即可 |

`tier_forbidden` 与 `no_edit_model` 必须分开：前者意味着「这个格式天生改不了这一层」，后者意味着「这个格式能改，只是不是改正文」。

---

## 通用内核能力

所有实现了 `document.Office` 的格式共享同一组能力（少数格式因格式本性缺项，表中已注明）。

```go
type Office interface {
    GetText(opts ...TextOption) (string, error)
    GetImages() ([]*Image, error)
    GetFonts() ([]*Font, error)
    GetParagraphs() ([]Paragraph, error)
    GetExt() string
    GetMime() string
    IsEncrypted() bool
    Render(opts ...RenderOption) ([][]byte, error)
    ExportPDF(w io.Writer) error
    ExportHTML(dir string, opts ...render.HTMLOption) error
}
```

### 1. 内容提取

| 能力 | 说明 |
|---|---|
| 正文 / 页眉 / 页脚 | `TEXT_DOCUMENT` / `TEXT_HEADER` / `TEXT_FOOTER`，可按位或组合过滤 |
| 按页取文 | PDF / DjVu 支持 `WithTextPages(0, 2)`，0-based |
| 结构化段落 | `GetParagraphs()` 返回实现 `String()` / `Html()` 的段落，HTML 可内联 base64 图片 |
| 图片 | 原始字节 + MIME + 扩展名 + 解码后的 `image.Image` |
| 字体 | 字体名 + 嵌入字体字节（若有）+ 类型（regular/bold/italic/boldItalic） |
| 元信息 | 扩展名、MIME、是否仍处于加密状态、页数（部分格式打开即精确） |

### 2. 渲染

| 能力 | 说明 |
|---|---|
| 分页渲染 | 默认按页/按表/按幻灯片输出 `[][]byte` |
| 图片格式 | `png` `jpg` `gif` `bmp` `tiff` `svg` |
| DPI | 可调，SDK 默认 150，上限 2400 |
| 连续长图 | 流式文档支持 `all_in_one`：整篇排成一张长图 |
| 按页选择 | SDK 支持 `"1-3,5"`（1 起闭区间，返回顺序与请求一致） |
| 逐页落盘 | 文件名 `0001.png`，目录自动创建 |
| 字体子集 | 编辑器按需请求字体 subset，避免一次性搬运大字体 |
| 页盒精确 | 固定页格式在打开时即给出精确页盒（OFD 页表、DjVu `INFO`、PDF 页树） |

### 3. 导出

| 目标 | 说明 |
|---|---|
| PDF | 各格式的 `ExportPDF`；版式文档走「逐页重放」而不是「重排成文字流」 |
| HTML（canvas 模式） | 默认：把页画成 Canvas 预览目录 |
| HTML（code 模式） | Markdown/GFM → 语义 HTML；docx 可走 Layer-3 Document AST 排版后再渲 |
| DOCX | 多数格式提供 `ExportDocx`（**不在** `document.Office` 接口上，由根包/CLI 按类型断言调用） |
| PPTX / EPUB / MOBI | 经画布/流式世界的格式化器导出 |
| XLSX / CSV | 表格族导出（`xls.ExportXLSX`、`xls.ExportCSV`、`xlsx` 整包写） |
| 图片 | 见上一节 |

### 4. 加密与密码

| 场景 | 支持 |
|---|---|
| OOXML 常规加密（OLE2 包装的 `.docx` / `.xlsx` / `.pptx`） | `WithPassword` 解密 |
| PDF | 用户密码 / 所有者密码 / 信任库 / 收件人密钥 |
| `.doc` | RC4 / XOR 混淆解密 |
| `.ppt` | RC4 CryptoAPI 解密 |
| `.xls` | `WithPassword` |
| RAR 漫画加密头（`-hp`） | **不支持**（引擎无密码通道，如实拒绝） |

### 5. 文档合并

- `docx.File.Merge(other)`：把另一份 Word 文档并入当前文档。
- CLI `doc.merge`：多文件合并为单一 DOCX，输入可以是不同格式（内部先归一到 OOXML）。
- `SimpleMerge`：面向「把一堆文档拼成一本」的浅合并入口。

### 6. 创建与追加

- `docx.New()` / `xlsx.New()` / `pptx.New()` 创建空白文档（A4 版心、宽屏母版等）。
- CLI `--cmd=create --output=new.docx|xlsx|pptx`。
- docx 提供 `AppendText` / `AppendParagraph` / `AppendHeading` / `AppendImage` / `AppendTable` / `AppendHyperlink` / `AppendPageBreak` / `AppendField` / `AppendBookmark` / `AppendContentDoc`。
- `NewFromContentDoc` / `docx.NewFromDisplayPages`：从统一内容模型或显示页直接构建 OOXML 包。

### 7. 流式与大文件

| 机制 | 说明 |
|---|---|
| OPC 惰性解析 | `docx.Parse` 只建部件索引，`document.xml` / 样式 / 页眉页脚 / 图片在首次访问时才 inflate |
| 边渲边写 | `--cmd=open` 预览逐页写入 HTML，本地 HTTP 翻页，不等全书排完 |
| 增量布局 | 编辑器按页推进布局，只对改动页及之后作废 |
| 增量写回 | `xlsx` / `xls` / `pptx` / `pdf` 保存走增量序列化，不重排整包 |
| 只导第 1 页 | 图片另存是单个响应体，菜单如实写「第 1 页」而不是假装能打包几百页 |

---

## 分族功能场景

### Word 系

#### `.docx` / `.docm` / `.dotx` / `.dotm`（Word OOXML）

| 能力 | 细节 |
|---|---|
| 解析 | WordprocessingML：`document.xml` / styles / numbering / 页眉页脚 / rels / 媒体 |
| 文本 | 正文、页眉、页脚；run 级属性保留（字体、字号、粗斜下划线、颜色、高亮） |
| 段落 | 对齐、缩进（含首行缩进为 0 的特殊处理）、行距、段前段后、样式引用、大纲级别 |
| 表格 | 行高、列宽、合并（横向 gridSpan / 纵向 vMerge）、边框、单元格底纹、跨页断行 |
| 编号与列表 | 多级编号、编号前缀格式、列表缩进；编号与段落属性的交互 |
| 图片 | DrawingML 内联图 / 浮动图、锚点相对位置、图片与首行缩进的交互、裁剪与缩放 |
| 其它对象 | 域（如 PAGE）、书签、超链接、VML 图形、OLE 对象、等宽/符号字体（Wingdings 等） |
| 排版 | 分页、分栏、多节、页面设置、避头尾（禁则）、标点挤压、表格行高与半行距 |
| 渲染 | SVG / PNG / JPG；页级与整篇长图 |
| 导出 | PDF / HTML / DOCX / PPTX / EPUB / MOBI |
| 编辑 | 字符、段落、布局、页、媒体、批注、表格结构 |
| 写回 | `Write` 只重建被改动的 XML 部件，其余部件按原字节复制 |
| 修订 | `AcceptRevisions()` / `RejectRevisions()` 接受或拒绝修订 |
| 合并 | `Merge` 并入另一份文档；`doc.merge` 命令行入口 |
| AST 路径 | Layer-3 Document AST（ECMA-376 `w:body`）排版后再渲染，可与默认 Element 路径对比 |

#### `.doc` / `.dot`（Word 97-2003）

| 能力 | 细节 |
|---|---|
| 容器 | OLE2 复合文档，MS-DOC 记录流 |
| 解析 | FIB、CLX Piece Table、样式 sprm、多节、列表、表格、页眉页脚 |
| 媒体 | PICF / OfficeArt blip 图片 |
| 域 | 如 PAGE 域 |
| 解密 | RC4 / XOR 混淆 |
| 打开 | 先转 OOXML 包，再走 docx 的流式引擎（打开期零 OOXML 字节的格式则直接映射内容模型） |
| 写回 | 产出 `.docx`（**不做**二进制 `.doc` 回写） |
| 模板后缀 | `.dot` 是同一容器上的模板标记位（FIB 的 `fDot`），正文结构逐字相同，同档打开；本轮不做模板语义，写回仍是 `.docx` |

#### `.rtf`

| 能力 | 细节 |
|---|---|
| 排版 | **自研 RTF 排版引擎直接排**：分栏、逐边边框、自定义制表位、图片都保得住 |
| 内容模型 | 编辑仍走 `rtf.Parse → ExportDocx → docx.Parse`（内容模型没有第二条路） |
| 写回 | **直写回 `.rtf` 文本本身**（序列化器在 `rtf/write_doc.go`） |
| 页面几何 | 以原文节属性为底，编辑器的页面设置改了哪项盖哪项 |
| 导出 | PDF / HTML / DOCX / PPTX / EPUB / MOBI |

### 演示文稿系

#### `.pptx` / `.pptm` / `.ppsx` / `.ppsm` / `.potx` / `.potm`

| 能力 | 细节 |
|---|---|
| 解析 | PresentationML：幻灯片、母版、版式、主题、rels |
| 布局 | 母版/版式继承：占位符位置与字体从版式继承，缺省值层层回退 |
| 文本 | 形状内文本、段落、字号、颜色；文本框自动换行 |
| 图片 | 形状内图片、裁剪 |
| 标签 | `AddTag` / `GetPageTags` / `GetAllTags` |
| 单页拆分 | `GetPpt(index)` 拆出单页演示文稿 |
| 渲染 | 按幻灯片渲染 SVG / PNG / JPG |
| 导出 | PDF / HTML / PPTX |
| 编辑 | 形状文本、形状格式、换图、追加页、删页、换序、换配色 |
| 写回 | `Write` 序列化整包，产物是含改动的 `.pptx` |

#### `.ppt`（PowerPoint 97-2003）

| 能力 | 细节 |
|---|---|
| 容器 | OLE2，MS-PPT 记录流 |
| 解析 | Current User / PowerPoint Document / Pictures 流；SlideListWithText 文本；字体集合；图片 blip |
| 解密 | RC4 CryptoAPI |
| 打开 | 先升 OOXML 演示文稿，再走 pptx 的画布引擎 |
| 编辑 | 形状文本可编辑（同 pptx 的 `shapeText` 通道） |
| 写回 | **不兑现**（原始容器是 OLE2，手里的对象写不出 `.ppt` 形态）；留住改动靠另存为 `.pptx` |
| 升级有损 | 形状/图片/母版版式/动画/备注不保留，只搬幻灯片文本与尺寸 |

### 表格系

#### `.xlsx` / `.xlsm` / `.xltx` / `.xltm` / `.xlam`（功能最完整的子包）

| 族 | 能力 |
|---|---|
| 工作簿 | 工作表增删改、重命名、可见性（含 veryHidden）、顺序、默认工作表名 |
| 单元格 | 读值 / 写值、批量写、浮点与日期、文本逸出、行高列宽 |
| 公式 | `SetCellFormula` / `GetCellFormula` / `Calc` 求值（可 `DisableFormula` 跳过计算） |
| 样式 | 字体（字样/字号/粗斜下划删除线/颜色）、填充（图案/渐变）、四边框（线型/粗细/颜色）、对齐（水平/垂直/自动换行/缩进/旋转）、数字格式 |
| 结构 | 合并单元格、插入/删除行列、隐藏行列、冻结窗格、分页符 |
| 批注 | 传统批注 + 线程批注 |
| 链接与验证 | 超链接、数据验证、下拉列表 |
| 迷你图 | Sparkline |
| 保护 | 工作表保护、工作簿保护 |
| 定义名称 | 名称 / 命名区域 |
| Table | 结构化表格 |
| 筛选 | AutoFilter |
| 图表 | DrawingML 图表绘制：柱/条/折线/面积/饼/圆环/散点/气泡/组合及伪 3D |
| 打印 | 打印区域、标题行重复、缩放、页边距、纸张方向 |
| 图片 | DrawingML 图片、单元格图片（含 `DISPIMG`） |
| VBA | 保留 / 读写 `vbaProject.bin` |
| 渲染 | 工作表渲染 SVG / PNG / JPG |
| 导出 | XLSX / CSV / PDF / HTML |
| 编辑 | 双击单元格进浮层编辑，`POST /api/editor/edit` 的 `cellSet`；服务端为真源，可撤销/重做；回执 `dirtyFrom` 只作废改动所在页及之后 |
| 写回 | `xlsx.File.Write` 序列化整包；没有改动时直出打开时的原字节 |

#### `.xls`（Excel 97-2003）

| 能力 | 细节 |
|---|---|
| 解析 | 工作簿 / 工作表 / SST / 公式与单元格值 / 图片 / 字体 |
| 导出 | CSV（整本或单表）、XLSX（升格成工作簿）、PDF、HTML |
| 编辑 | 与 xlsx 同一条 `cellSet` 通道 |
| 写回 | **已兑现**：内存模型经 `xls.FromXLSX` 重新序列化成 BIFF8 记录流，再由 `ole2.Build` 包成 OLE2 复合文档，产物是真正的 `.xls` |
| 样式保真 | 字体、字体色、填充色、四边框线型与颜色、水平垂直对齐、自动换行、缩进、旋转。颜色靠「XF 写最接近的调色板索引 + XFExt 补精确 RGB」成对落地（BIFF8 的 XF 只有 56 个调色板槽位） |
| 有损点 | 公式写回时降级成缓存值；富文本/批注/条件格式/数据验证/图表/图片/数据透视表不写出 |

#### `.csv`

| 能力 | 细节 |
|---|---|
| 解析 | 行列解析，一律文本值（无公式/样式/图表） |
| 渲染 | 经 xlsx 网格引擎，首张工作表 |
| 导出 | CSV、XLSX、PDF、HTML |
| 编辑 | 单元格可编辑（同 `cellSet`） |
| 写回 | **不兑现**（无 CE 模型）：改完需要另存为 `.xlsx` 才能留住 |

### PDF / OFD / DjVu

#### `.pdf`

| 能力 | 细节 |
|---|---|
| 对象模型 | xref（含退化 xref 容错）、字典、流、对象生成号、循环页树防护 |
| 提取 | 文本、图片、字体；按页遍历文本；字体字节导出 |
| 渲染 | 页面渲染 SVG / PNG / JPG；页盒精确 |
| 导出 | HTML、DOCX、EPUB、MOBI；PDF 自身可增量写出 |
| 结构信息 | 书签（大纲）、超链接、嵌入文件、表单字段、数字签名相关 API |
| 写出 | 全量写出、增量写出、线性化 |
| 批注 | 高亮 / 下划线 / 删除线 / 方框（显示空间坐标转 `/Rect`、`/QuadPoints`、`/InkList`） |
| 墨迹 | 矢量手写路径 |
| 表单 | AcroForm 控件枚举与填值，重建外观；导出/导入 XFDF / FDF |
| 保存 | 增量修订另存（`SavedBytes`），不覆盖原文件 |
| 边界 | 不该被当成「版式文档里的流式文档」：重排、改段落、改布局一律按档位拒绝 |
| 其它 | OCR 相关工具入口（文本层缺失时的补充手段）、简繁转换、样式批处理 |

#### `.ofd`（GB/T 33190 版式文档）

| 能力 | 细节 |
|---|---|
| 容器 | ZIP + `OFD.xml` → `Doc_N/Document.xml` 页表 → 每页 `Content.xml` 对象树 |
| 三层重放 | 文字 `TextObject` + 矢量 `PathObject` + 位图 `ImageObject`，按坐标叠出 |
| 文本层 | **真的有**：前端能选字、能复制；缩放是矢量重放，不失真 |
| 嵌入字体 | `PublicRes.xml` 声明的字体走 `@font-face` 通道；否则系统字体顶替会让票据字段串位 |
| 渲染 | 逐页 SVG / PNG / JPG |
| 导出 | PDF（逐页重放）、DOCX（`NewFromDisplayPages`）、HTML |
| 只读 | 生成/批注/表单/写回未接入；保存按 `no_edit_model` 拒绝 |
| 容器互斥 | 含 `[Content_Types].xml` 的包一律不认（与 OOXML 严格互斥）；没有 `mimetype` 成员则与 ODF 区分 |
| 未来写回语义 | 「byte 级复制其它成员 + 只重写改动那页的 Content.xml」——需要 CE 元素流按对象树回填，尚未接入 |

#### `.djvu` / `.djv`

| 能力 | 细节 |
|---|---|
| 解码 | 页位图解 IW44 / JB2，按整页位图落显示列表 |
| 文本层 | OCR 文本几何作**可选**文本层（可选中/复制，但不另落 `OpText`） |
| 页信息 | 页数与页盒在打开即精确（`INFO` 尺寸 / DPI） |
| 渲染 | SVG / PNG / JPG |
| 导出 | PDF / HTML / DOCX（按显示页重放） |
| 只读 | 没有可增量改写的对象层 ⇒ 批注 / 表单 / 保存一律拒绝，不静默丢改动 |

### 漫画与超星 PDG

#### `.cbz` / `.cbr`

| 能力 | 细节 |
|---|---|
| 容器 | ZIP（CBZ）/ RAR（CBR，纯 Go `rardecode/v2`，无 CGO） |
| 页序 | **自然序**：压缩包成员按文件名自然排序，一页 = 一张整页位图 |
| 页盒 | 按页面尺寸折算，位图等比落位 |
| 无文本层 | 格式本性，不是实现缺口 |
| 渲染 | 按页 SVG / PNG / JPG；单页 `--page=N` |
| 别名容忍 | `.cbr` 常被改名成 `.cbz` / `.zip`；CBR 有 RAR 魔数，内容与扩展名两种信号都认 |
| RAR 三条硬边界 | ① 非固实档案才能逐页随机访问；固实档案只能从头顺序解压（顺读流畅、跳页慢） ② 固实档案页盒共用第一页（漫画页尺寸几乎总一致，按 contain 落位，页盒不准只多出留白、绝不变形） ③ 加密头档案（`-hp`）在拿到密码前连成员名都读不出，引擎无密码通道故如实拒绝；多卷档案需要相邻卷齐全 |
| 只读 | 无可增量改写的对象层 ⇒ 保存按 `no_edit_model` 拒绝 |
| 导出 | 只出图；容器里没有结构化正文，故没有 PDF/DOCX 导出项 |

#### `.pdg` / `.pdz`（超星电子书）

| 能力 | 细节 |
|---|---|
| 容器 | ZIP（「打包下载」给的就是普通 `.zip`）/ RAR / 单个 `.pdg` 页文件 |
| 识别 | 不能只看扩展名：打开中央目录看成员表，`.pdg` 数 > 0 且不少于图片数就当 PDG 开 |
| 页序 | **阅读顺序**，不是文件名自然序：封面 `cov*` → 书名 `bok*` → 版权 `leg*` → 前言 `fow*` → 目录 `dir*` → 纯数字正文 `000001.pdg`… → 附录 `att*` → 封底 `bac*` / `cov002` |
| 坏页 | **保留**在页表里（扫描书的页码是页的身份，静默少一页会让「第 34 页」指向第 35 页）；渲染到它时如实报错 |
| 位图形态 | 只支持**清晰版**（2005 年后：页字节本身就是 JPEG/PNG/TIFF/BMP/GIF/WebP，绝大多数是 JPEG）。JPEG 走 `display.EncodedAsset` 原字节直通、**零转码** |
| 旧版明确拒绝 | 00H / 02H 编码（专有加密 + 专有 CCITT 行程编码）需要 `pdg-decoder.wasm`，与「纯 Go、无 WASM 运行时」前提冲突 ⇒ 拒绝并给出两条可行路（用超星阅读器导出 PDF；或换清晰版）。`meta` 的 `decodable=false` 是同一信号 |
| 文本层版 | 混合 / 文本层版（`BookContents.dat` 带可检索文本层）不在支持范围 |
| 渲染 | 按页出图；落位用 contain（等比 + 居中），避免固实 RAR 只能用第一页尺寸当全书页盒时把窄页拉变形 |
| 只读 | 保存按 `no_edit_model` 拒绝 |

### 电子书系

#### `.epub`

| 能力 | 细节 |
|---|---|
| 打开 | **原生直开**：`epub.ContentDoc` 按 spine 顺序合并正文并内联图片/CSS → docx 流式引擎，打开期零 OOXML 字节 |
| 目录 | 优先用原书 `nav` / NCX；作者没写目录才退回正文标题层级 |
| 文本 / 图片 | 正文提取、内嵌图片 |
| 渲染 | SVG / PNG / JPG |
| 导出 | PDF / HTML / DOCX / PPTX / MOBI |
| 编辑 | 流式世界完全编辑 |
| 写回 | **产出 `.epub`**：OCF 重建（逐章 XHTML + `nav.xhtml` + 原作者有 NCX 时补 `toc.ncx` + 原包 CSS/字体/图片按原路径搬运） |
| 容器判定 | 与 ODT 同为 OCF 包，靠 `mimetype` 成员前缀分家（`application/epub+zip` vs `application/vnd.oasis.opendocument.text`），**认错就会把电子书用错引擎打开** |

#### `.fb2`（FictionBook 2）

| 能力 | 细节 |
|---|---|
| 打开 | **原生直开**：`fb2.ContentDoc` 按 body/section 顺序把 FB2 语义标签映射成 XHTML → docx 流式引擎，打开期零 OOXML 字节 |
| 识别 | 单文件 XML（无容器层），按「根元素 `FictionBook` + 命名空间」判定 |
| 目录 | 取自 section/title 层级 |
| 写回 | **产出 `.fb2`**：重建 description/body/section，正文里的新增图片重新内联为 `<binary>` |
| 导出 | PDF / HTML / DOCX / PPTX / EPUB / MOBI |

#### `.mobi` / `.prc` / `.azw`（MOBI7）

| 能力 | 细节 |
|---|---|
| 解析 | PDB 容器、记录索引、PalmDOC 解压、HUFF/CDIC 字典、文本索引 |
| 打开 | 先转 OOXML 包，再走 docx 流式引擎；章节标题转大纲级别，目录落到既有大纲 |
| 写回 | 产出 `.docx`（仓库没有 MOBI 序列化器） |
| 导出 | PDF / HTML / DOCX / PPTX / EPUB / MOBI |

#### `.azw3`（Kindle KF8）

| 能力 | 细节 |
|---|---|
| 解析 | KF8 结构、FDST/SKEL/FRAG 分片、重建 XHTML 章节 |
| 打开 | 先转 OOXML 包，再走 docx 流式引擎 |
| 写回 | 产出 `.docx`（仓库没有 KF8 序列化器） |
| 导出 | 同 MOBI |

#### `.lit`（Microsoft Reader）

| 能力 | 细节 |
|---|---|
| 容器 | ITOLITLS，正文是 LZX 压缩的二进制标记流 |
| 打开 | **原生直开**：`lit.ContentDoc` 把章节反编译成 XHTML → docx 流式引擎 |
| 目录 | 取自 OPF spine |
| 写回 | 产出 `.docx`（无 LIT 序列化器）；另存后重新打开即转由 docx 引擎排版 |

#### `.chm` / `.chw`（已编译 HTML 帮助）

| 能力 | 细节 |
|---|---|
| 容器 | ITSF，正文是 LZX 压缩的内容区 |
| 打开 | **原生直开**：`chm.ContentDoc` 按 `.hhc` 目录顺序逐页读取主题页，外部 CSS 内联成行内样式，图片从容器里就地取，再拼成一本书 |
| 目录 | 优先取 `.hhc`（`#SYSTEM` 声明的那份），无 `.hhc` 时退回主题表 |
| 写回 | 产出 `.docx`（CHM 的写侧除了已停产的 `hh.exe` 没有任何读者）；另存后重新打开即转由 docx 引擎排版 |
| `.chw` | 与 `.chm` 同容器同魔数，但**只有索引、没有内容区**（正文在同名的 `.chm` 里）⇒ 如实报「这是索引同伴文件」而不是假装打不开 |

### 轻量文本系

| 格式 | 解析 | 渲染 | 导出 | 打开形态 |
|---|---|---|---|---|
| `.html` / `.htm` | DOM/片段解析，内联样式 | SVG / PNG / JPG | PDF / HTML / DOCX / PPTX / EPUB / MOBI | 静态预览，只读 |
| `.md` / `.markdown` | CommonMark / GFM | 画布预览或语义 HTML | DOCX；`code` 模式出语义 HTML | 静态预览，只读 |
| `.txt` / `.text` | 无标记正文 | SVG / PNG / JPG | PDF / DOCX 等（经内部转 docx） | 静态预览，只读 |

三者都有 `StaticPreview: true`：`Openable()` 为真、`Integrated()` 为假。差异点：

- **Markdown** 除了预览，还有一排「只对 `.md` 有效」的 AI 工具（`editor_ai_tool_md_tools.go`），那条通路与排版引擎无关。
- **HTML** 的 `code` 模式不是把页面截图，而是走语义 HTML 导出（可与 canvas 模式对比）。
- **纯文本** 没有任何结构，谈不上「编辑器内编辑」，故引擎字段如实留空。

### Windows 元文件

#### `.emf` / `.wmf`

| 能力 | 细节 |
|---|---|
| 性质 | **绘图记录流**，不是排版文档：没有段落流、没有页概念 |
| 渲染 | `emf.RenderToSVG` / `RenderToImage` / `ExtractLargestBitmap`；`wmf.RenderToSVG` / `RenderToImage` |
| 文本提取 | 经记录回放提取，覆盖度视文件而定 |
| CLI | `--cmd=to.svg` / `to.image` / `to.bitmap` / `decode` / `info`（WMF 另有 `text`） |
| 打开通路 | **没有**：`office.Parse` 无此分支，`StaticPreview` 为假，扫描清单里给「打开所在目录」而不是一个点下去必然失败的「打开文档」 |
| 登记意义 | 让拒绝原因说清「没有打开通路」，而不是只能说「不认识」 |

---

## 另存为与写回矩阵

「写回」与「另存为」是两件事：写回改的是**原容器**（或原容器的合法重建），另存为产出**新容器**。矩阵里「自身项在首位」表示该格式真的能直写回自己，不是「转成别的容器冒充原格式」。

| 源格式 | 自身（写回） | 其它另存目标 | 备注 |
|---|---|---|---|
| `docx` | ✅ `.docx` | pdf · html · pptx · epub · mobi | 只重建改动部件 |
| `doc` | ❌ | docx · pdf · html · pptx · epub · mobi | 写回产物是升格出的 OOXML 包 |
| `rtf` | ✅ `.rtf` | docx · pdf · html · pptx · epub · mobi | `rtf.WriteDocumentGeom` 直写 |
| `odt` / `ott` | ✅ `.odt` / `.ott` | docx · pdf · html · epub · mobi | 按源包 `mimetype` 定产物，模板不降级成普通文档；**没有** pptx（适配面不出演示文稿） |
| `epub` | ✅ `.epub` | pdf · html · docx · pptx · mobi | OCF 重建 |
| `fb2` | ✅（写回器） | pdf · html · docx · pptx · epub · mobi | 自身**不在** `?to=` 词表（没有 fb2 输出器），写回走文件菜单「保存」那一档 |
| `mobi` / `azw3` / `lit` / `chm` | ❌ | docx · pdf · html · pptx · epub · mobi | 写回产物是 `.docx` |
| `xlsx` | ✅ `.xlsx` | csv · pdf · html | 整包序列化 |
| `xls` | ✅ `.xls` | xlsx · csv · pdf · html | BIFF8 重建，样式保真、公式降级 |
| `csv` | ❌ | csv（导出）· xlsx · pdf · html | 编辑结果需另存 `.xlsx` |
| `pptx` | ✅ `.pptx` | pdf · html | 整包序列化 |
| `ppt` | ❌ | pptx · pdf · html | 留住改动靠另存 `.pptx` |
| `pdf` | ✅ `.pdf` | docx · html · epub · mobi | 增量修订另存；**没有** pptx |
| `ofd` | ❌ | docx · pdf · html | 写回未接入，故不列自身项 |
| `djvu` | ❌ | —（`?to=` 清单为空） | 内核层另有 `ExportPDF` / `ExportHTML` / `ExportDocx` 直调入口（按显示页重放），但不在统一另存词表里 |
| `cbz` / `cbr` / `pdg` | ❌ | —（只出图） | 容器里只有整页位图，没有可经 `document.Office` 导出的结构化正文 |

**图片另存**（`png` `jpg` `gif` `bmp` `tiff` `svg`）是独立词表，追加在容器目标之后：

- 判据是「有另存目标的格式」= 引擎已接入且拿得出 `document.Office` 渲染面。
- `djvu` / `cbz` / `cbr` / `pdg` 没有图片另存项（如上）。
- 产物是单个响应体，所以菜单如实写「第 1 页」。
- `eps` 不在表里：Go 侧没有可用的纯实现 EPS 写入器（只有读 / EPS→PDF 方向），列一个点不通的项比不列更糟。

---

## 编辑能力场景

### 流式世界（`docx` / `doc` / `rtf` / `odt` / `epub` / `fb2` / `mobi` / `azw3` / `lit` / `chm`）

| 场景 | 说明 |
|---|---|
| 改文字 | run 级插入/删除/替换；保留字符格式（字体、字号、颜色、高亮、上下标） |
| 改段落 | 对齐、缩进、行距、段前段后、样式、大纲级别、列表与编号 |
| 改布局 | 插入/删除块、分节、页面设置（纸型/边距/方向/分栏）、样式表 |
| 改媒体 | 插入/替换/删除图片；浮动图与内联图的锚点处理 |
| 表格编辑 | 单元格文本、合并/拆分、行列增删、边框底纹、行高列宽 |
| 批注 | 新增/删除批注（按格式支持） |
| 撤销/重做 | 服务端为真源，回执 `dirtyFrom` 只作废改动页及之后 |
| 增量保存 | 只重建被改动的 XML 部件 |
| 快照 | 版本化快照，可对比、可回滚 |
| 修订 | 接受/拒绝（docx） |

### 网格世界（`xlsx` / `xls` / `csv`）

| 场景 | 说明 |
|---|---|
| 单元格编辑 | 双击进浮层，`cellSet` 提交，服务端真源 |
| 批量填写 | 选区填充、下拉复制、序列 |
| 公式 | 写入公式、求值、显示缓存值 |
| 样式 | 字体、对齐、边框、填充、数字格式、换行 |
| 结构 | 合并/取消合并、插入删除行列、隐藏、冻结 |
| 图表 | 新建/改类型/改数据源/改样式 |
| 打印 | 打印区域、标题行、缩放、页边距 |
| 保存 | 走增量写回，不走 CE；`hasIncrementalSave=true`、`hasEditModel=false` |
| 撤销/重做 | 支持，回执带脏页范围 |

### 画布世界（`pptx` / `ppt`）

| 场景 | 说明 |
|---|---|
| 形状文本 | 改文字、改字号颜色、改对齐 |
| 形状格式 | 位置尺寸、填充、边框、旋转 |
| 换图 | 替换形状内图片 |
| 页操作 | 追加页、删页、换序 |
| 配色 | 换主题配色 |
| 保存 | 走增量写回；`hasIncrementalSave=true`、`hasEditModel=false` |
| 撤销/重做 | 支持，回执带脏页范围 |

### 固定页世界（`pdf`）

| 场景 | 说明 |
|---|---|
| 阅读 | 取页块、页盒、字体 subset、进度、SSE 事件流 |
| 选字复制 | PDF 有真实文本层——只不过不重排 |
| 批注 | 高亮/下划线/删除线/方框；显示空间 → PDF 用户空间坐标换算 |
| 墨迹 | 矢量手写路径 |
| 表单 | 枚举控件、填值、重建外观、导入导出 XFDF/FDF |
| 保存 | 增量修订另存；加密文档在校验之前就整批拒绝批注/表单写入 |
| 不做的事 | 重排、改段落、改布局——按档位拒绝，而不是「试试看」 |

### 编辑的一致性保障

| 机制 | 作用 |
|---|---|
| 服务端真源 | 所有变更经 `POST /api/editor/edit` 判定 + 落地，前端不持有唯一的可写状态 |
| 变更事务 | 一批改动要么全成要么全不成；回执含改动页与脏区 |
| 能力门禁 | 每个 Op 在服务端再过一遍 `capability.Allows(tier, op)` |
| 前置校验 | 批注/表单在校验全部通过之前不写入（两段式） |
| 回执结构化 | 前端据 `code` 决定「禁用并说明」还是「回落预览」 |
| 只读模式 | 壳层只读：阅读 + 选择复制 + 导出（导出不改文档），其余一律拒 |
| 快照与回滚 | 改动前后可对比、可回退，便于批量操作与 AI 事务 |

---

## 产品形态与接入方式

同一份内核，七种对外形态。

### 1. CLI（`penpilot`）

| 命令组 | 代表命令 |
|---|---|
| 元信息 | `info` / `mime` / `encrypted` |
| 提取 | `text` / `gettext` / `paragraphs` / `fonts` / `images` |
| 渲染 | `render`（全部页/表/幻灯片）、`page.count`、`render.page` |
| 导出 | `export.pdf` / `export.html` / `export.docx` / `export.pptx` / `export.epub` / `export.mobi` |
| 创建与合并 | `create`、`doc.merge` |
| 预览 | `--cmd=open`（别名 `preview`）、`--open`、`--editor` |
| 表格族 | 工作簿 / 工作表 / 单元格 / 公式 / 样式 / 合并 / 批注 / 图表 / 打印 / VBA（可链式） |
| 元文件 | `to.svg` / `to.image` / `to.bitmap` / `decode` / `info` |
| 欢迎页与检索 | 无参数启动即欢迎页；`/welcome/rag/*` |

全局开关要点：`--input` `--output` `--cmd` `--password` `--type`（强制类型）`--page` `--pages` `--filter` `--format` `--dpi` `--all-in-one` `--option` `--max-width` `--max-height` `--disable-formula` `--open` `--editor` `--readonly`。

### 2. 嵌入式编辑器

- 四层架构：内核 / 桥接 / 编辑器（canvas-editor CE 模型）/ 壳层。
- 工具条按 `/api/editor/info` 下发的 `tier` + `allowedOps` 分三档渲染，不是按扩展名硬编码。
- 支持多文档会话（`#hash=`）、`--readonly` 纯画布只读查看、文件菜单（保存 / 另存为 / 导出 / 打印）。
- 快捷键矩阵、状态栏、进度、字体按需加载。
- 保存语义：可写回的格式就地写回；浏览器环境表现为下载一份新文件；原路径不覆盖。

### 3. 桌面客户端（Electron）

- 托管后端：拉进程、健康检测、自动重启；退出时回收。
- 数据目录 `~/.penpilot`：配置 / 会话库 / 日志 / 图片 / 快照 / RAG 索引同处一棵树。
- 最近文件、新建空白文档、欢迎页、`POST /welcome/open`（服务端弹本机文件对话框，同一 HTTP 服务里打开，不另起进程/端口）。
- 与后端的契约稳定：前端只依赖 `/api/*` 与 `/welcome/*`，不依赖后端内部实现。

### 4. VS Code 扩展

- 通过 `customEditors` 接管标签页：`.docx`、`.pdf`、`.xlsx`、`.pptx`、`.epub` 等不再落入「二进制或不支持的编码」文本视图。
- 自定义编辑器是 iframe 指向 `http://127.0.0.1:<port>/editor/`，后端子进程端口从 stderr 的 `penpilot:ready` 读取。
- 注册 3 个 Language Model Tools：Copilot Agent 模式下读取当前激活文档、执行样式/表格/批注操作、保存；变更直接作用于当前 PenPilot 会话。
- OOXML 部件树 / 内存虚拟文件：纯内存改 `.docx` / `.xlsx` / `.pptx` 内部 XML 并实时刷新预览，无临时文件。
- 刻意不登记：`.md` `.html` `.txt`（VS Code 自带文本编辑器更好）、`.emf` `.wmf`（无打开通路）、旧式二进制 Office（OLE2 无 XML 部件，不做部件编辑）。

### 5. dsh 插件（Agent 桥）

| 层 | 职责 |
|---|---|
| 插件（TypeScript） | 声明 8 个工具、把参数翻成 `/v1/*` 请求、管边车生命周期 |
| 边车（`penpilot --dsh-bridge`） | 拉起/回收后端、转发 AI 工具、把 `--cmd=` 包成结构化回执 |
| 后端（`penpilot --no-open`） | 真实能力 |

- 8 个工具：`penpilot_open` / `session` / `tools` / `call` / `export` / `scan` / `rag_search` / `close`。
- 背后是 138 个文档 AI 工具，走 `GET /api/editor/ai/tools` + `POST /api/editor/ai/tool`。
- 打开文档后，该格式可用的那一小份工具会**直接注册成 harness 原生工具**（docx 会话约 80 个），模型可以直接调 `search_nodes` / `read_cell_range` / `get_pdf_page_text`。
- 与内置工具重名的（`read_file` / `write_file` / `list_directory`）不顶掉内置版，出现在 `shadowed` 里，仍可经 `penpilot_call` 走。
- **单一可执行文件，运行时仍是两个进程**：那是崩溃隔离与「一次转换崩掉不带走正开着的文档」。

### 6. 原生 SDK（`open/`）

- 稳定 C ABI（`penpilot.h`，ABI v1），SDK 只认头文件与编译好的 `.dll` / `.so` / `.dylib`，不 import 源码。
- 一个入口 `penpilot_render` 解决「把文档变成图片」，附带 `inspect`（元信息）与 `capabilities`（能力探测）。
- 已可用绑定：Python（`penpilot-sdk`）、Node.js（koffi）、Go（cgo 薄封装）、Vue（界面 + Node 渲染服务）。
- ABI v1 覆盖 34 种扩展名，格式按内容嗅探，扩展名只当提示。
- ABI v1 **不做**编辑（批注/表单/导出 docx 属后续版本）；漫画包、PDG、EMF/WMF 未开放。
- 构建限制：`-buildmode=c-shared` 需要目标平台 C 工具链，跨平台只能本机构建 / 交叉工具链 / 容器三条路。

### 7. HTTP 接口

| 端点组 | 作用 |
|---|---|
| `/api/editor/bootstrap` | 把本次要打开的文件交给页面 |
| `/api/editor/info` | 能力键：`tier` / `allowedOps` / `hasEditModel` / `hasIncrementalSave` / 页数 / 格式 |
| `/api/editor/page` / `feed` | 取页块、字体 subset、进度、SSE 事件流 |
| `/api/editor/edit` | 变更入口（`cellSet` / `shapeText` / 流式编辑…） |
| `/api/editor/annot` / `forms` | 批注与表单（固定页世界） |
| `/api/editor/save` / `export` | 写回与另存为 |
| `/api/editor/snapshot` | 快照 / 对比 / 回滚 |
| `/api/editor/ai/tools` / `tool` / `chat` | AI 工具清单、按名执行、对话抽屉 |
| `/welcome/open` / `scan` / `rag/*` | 打开、扫描、本地语义检索 |

### 8. 本地语义检索（RAG）

| 层 | 选型 |
|---|---|
| 嵌入模型 | `BAAI/bge-small-zh-v1.5` INT8 量化 ONNX（24 MB、512 维、4 层 / 8 头） |
| 推理 | ONNX Runtime（`dlopen` + C API，池化用 CLS，L2 归一化在 C 侧） |
| 向量库 | `sqlite-vec`（`vec0` 虚拟表，`float[512] distance_metric=cosine`），KNN 下推到 SQLite |
| 存储 | 单个 `index.db`（WAL），版本不匹配整库重建 |

产品细节：

- 索引目录 `PENPILOT_RAG_DIR`，缺省 `~/.penpilot/rag`；索引是可丢弃的派生数据，删掉即重建。
- 正文抽取与 `--cmd=get.text` 同一条链路，能转换的格式就一定能索引；无文本层格式（图像/漫画/DjVu）显式跳过。
- **文件名也进索引**：每篇文档第 0 块固定是文件名块，正文块从第 1 块开始。这样「正文里从不写自己名字」的报表/扫描件也能被召回。
- 摘要只喂正文块（文件名参与 IDF 会把主题词挤掉）；摘要是抽取式的，不是生成式的。
- 增量 + 分批：一次最多 8 篇，回执带 `pending`，避免长 HTTP 被宿主超时打断。
- 界面上没有「开启语义搜索」开关：默认优先语义，不可用或命中为空时静默退回文件名/路径子串匹配。
- 纯 Go 构建（`CGO_ENABLED=0`）会自动退回哈希嵌入 + gob 存储，功能可用但语义质量有限；要真模型需 `-tags ragcgo`。

---

## AI 原生编辑

PenPilot 的 AI 不是「聊天框里生成一段文字让用户复制」，而是**模型通过工具改文档**。

### 为什么必须夹一层工具

模型不能直接改文件。直接改的后果是：磁盘变了、界面不变、用户看到的是旧内容；或者改坏了无法回滚。所以：

```text
模型 → 工具调用（名称 + 参数）
     → 服务端能力判定（tier / op / planning / allowAll）
     → 变更事务
     → 结构化回执（改了什么、改了哪页、脏区在哪）
     → 界面刷新 + 可撤销
```

### 三条同源纪律

| 纪律 | 含义 |
|---|---|
| 工具清单同源 | 都走 `aiToolPrepareTools`：同一份清单，不会出现「agent 能调、抽屉不能调」 |
| 环境同源 | 都走 `aiToolEnvFor`：同一个会话、同一份文档、同一套能力键 |
| 落地同源 | 都走 `aiRunPlanSteps`：同一套事务与回执 |

### 138 个工具的分类（按能力面）

| 族 | 覆盖 |
|---|---|
| 文档结构与阅读 | 大纲、节点搜索、节点读取、元信息、范围选择 |
| 文本与段落 | 改写、替换、查找、段落格式、样式、编号 |
| 表格（流式） | 单元格读写、增删行列、合并、表头、边框 |
| 页眉页脚 | 读取、替换、分节 |
| 图片与媒体 | 插入、替换、几何、裁剪、下载网络图片 |
| 批注 | 增删改查（按格式支持） |
| 网格（电子表格） | 选区读写、公式、样式、合并、结构、填充、边框、数字格式、图表、数据透视、筛选 |
| 画布（演示） | 形状、文本、页操作、主题、换图 |
| PDF | 页文本、页图、结构、样式、表单、批注、OCR、简繁转换 |
| 文件与目录 | 读/写文件、遍历、扫描、转换、打开、保存、最近文件 |
| 导出与渲染 | 导出、渲染、另存为 |
| 计划与事务 | `planning`（只预览不落地）、`apply`（是否当场落地）、`allowAll`（放行危险操作） |
| 源文本（`.md` / `.html` / `.txt`） | 按 `path` 寻址的 Markdown/HTML 工具族，与编辑器 `hash` 会话分开 |

### 工具清单是动态的

「138」是代码里注册的工具总数。针对具体文档，可用工具数量由服务端按**文档是否可编辑、格式、planning 状态**实时筛选——docx 会话通常少于 138 项。工具清单必须由服务端按当前会话状态生成，**不能在宿主侧固定维护**，否则清单会出现「列了但调不通」或「能调但没列」。

### 事务与安全

| 机制 | 作用 |
|---|---|
| `planning` | 默认只规划不落地，先给用户看预览 |
| `apply` | 显式要求当场落地 |
| `allowAll` | 危险操作（如覆盖写）默认拒绝，需显式放行 |
| 批量回执 | 每个改动带定位信息，便于逐条确认/撤销 |
| 权限门禁 | 工具可用性跟着 capability 走，模型拿不到「这个格式不该有的工具」 |
| 不可变寻址 | 会话用 `hash` 寻址，源文本用 `path` 寻址，两者不混用 |

---

## 排版与渲染内核

### 排版管线（流式世界）

```text
内容模型（段落 / run / 表格 / 图片 / 浮动）
  → 字体度量（真实字体 metrics，非估算）
  → 断行（西文按词、中文按字 + 禁则、标点挤压）
  → 行盒 / 段落盒
  → 分页（表格跨页、孤行控制、页眉页脚让位、分栏）
  → 页几何
```

要点：

- **字体度量必须真实**：没有真实 metrics 就没有正确的行高与分页。嵌入字体优先，系统字体兜底。
- **避头尾与标点挤压**：中文文档的排版质量在这里，不在「能不能显示」。
- **表格是最难的一段**：列宽分配、行高（含半行距）、跨页断行、纵向合并跨页、边框重叠。
- **浮动对象**：锚点相对段落/页面/边距，与正文环绕。
- **固定页世界不排版**：只重放源文件给出的几何，这是语义而非偷懒。

### 显示列表（LDL2）

绘制不是「直接往 SVG 里写字符串」，而是先产出与设备无关的显示列表：

| Op | 含义 |
|---|---|
| `OpText` | 一段文字 + 字体 + 字号 + 基线位置 + 颜色 |
| `OpImage` | 位图（含原始编码直通，零转码） |
| `OpPath` | 矢量路径（填充/描边/虚线/裁剪） |
| `OpClip` | 裁剪区域 |
| 其它 | 变换、透明度、混合、链接热区 |

好处：同一份显示列表可以交给不同后端——

| 后端 | 用途 |
|---|---|
| SVG | 矢量预览、网页嵌入、无损缩放 |
| 栅格（PNG/JPG/BMP/GIF/TIFF） | 缩略图、打印、OCR 前置 |
| PDF | 导出 PDF |
| HTML Canvas | 编辑器预览 |
| 编码资产直通 | JPEG 页位图不重编码，保真且快 |

### 大文档策略

| 策略 | 说明 |
|---|---|
| 惰性部件 | OPC 包只建索引，按需 inflate |
| 渐进式布局 | 先出首屏，后台推进后续页 |
| 增量作废 | 改动只作废所在页及之后 |
| 分段解析 | 超大文档分段喂入，避免一次性占满内存 |
| 边渲边写 | 预览逐页落 HTML，翻页即取 |
| 无临时文件 | 部件编辑与预览全在内存 |

---

## 工程与质量保障

| 手段 | 作用 |
|---|---|
| 单一能力矩阵 | 格式/世界/档位/操作只有一个真源，README、CLI、扩展、dsh 全部对齐它 |
| 编译期守卫 | 关键接口用 `var _ document.Office = (*File)(nil)` 之类断言，接口漂移在编译期暴露 |
| 能力一致性测试 | 工具清单、执行入口、拒绝码三处必须对得上 |
| 能力键测试 | `hasIncrementalSave` / `hasEditModel` 分开钉住，避免语义混淆 |
| 容器判定测试 | OOXML / ODF / OCF / OFD / CBZ / PDG 的互斥判据各有测试 |
| 像素差分 | 渲染结果与基线逐像素比对，排版回归可量化 |
| 批量回归 | 语料库批扫，记录崩溃/超时/差异，按格式分桶 |
| 性能基线 | 解析、布局、渲染、导出各有耗时与内存基线，退化会被看见 |
| 结构化拒绝测试 | 每个拒绝码都有「该拒的对、该放的不拒」的用例 |
| 测试即设计文档 | 例如「工具数量断言」不是为了固定数量，而是因为清单直接决定模型可选操作范围 |

---

## 明确的边界与限制

写清楚「不做什么」，比写清楚「做什么」更重要。

### 1. 没有写回器（能编辑，但保存产物是别的容器）

`doc` → `.docx` · `mobi` / `azw3` / `lit` / `chm` → `.docx` · `ppt` → 不保存（另存 `.pptx`） · `csv` → 不保存（另存 `.xlsx`）。

原因分别是：二进制 Word 写回未实现；MOBI/KF8/LIT/CHM 没有序列化器（CHM 的写侧除已停产的 `hh.exe` 没有读者）；OLE2 的对象写不出 `.ppt` 形态；CSV 没有 CE 模型。

### 2. 完全只读的固定页格式

`ofd` `djvu` `cbz` `cbr` `pdg`：只渲染，不批注、不填表、不写回。原因是容器里没有可增量改写的对象层——不是「暂时没做」，是这些容器本身只提供整页位图或只读对象树。`ofd` 未来写回语义是「byte 级复制其它成员 + 只重写改动那页的 `Content.xml`」，需要 CE 元素流按对象树回填，尚未接入。

### 3. 明确拒绝的输入

| 输入 | 原因 |
|---|---|
| `.ods` `.odp` `.odg` | 包结构与 ODT 一样、只有 `mimetype` 不同，认错会把表格/演示按段落排出来 ⇒ 一律拒开 |
| `.fodt` | 正文不在 ZIP 里（flat XML） |
| `.odm` | 主控文档，语义不同 |
| 旧版 PDG `00H` / `02H` | 专有加密 + 专有 CCITT 行程编码，需要 WASM 解码器，与「纯 Go、无 WASM 运行时」冲突；报错里给出两条可行路 |
| PDG 混合 / 文本层版（`BookContents.dat`） | 不在支持范围 |
| 加密头 RAR 漫画（`-hp`） | 引擎无密码通道；拿到密码前连成员名都读不出 |
| 多卷 RAR 缺卷 | 需要相邻卷文件齐全 |
| `.chw` | 只有索引没有内容区，如实报「索引同伴文件」 |
| `.eps` 导出 | Go 侧没有可用的纯实现 EPS 写入器 |
| `.emf` / `.wmf` 打开 | 无打开通路；只有 CLI 转图 |

### 4. 有损转换点（写回或升级时）

| 场景 | 损失 |
|---|---|
| `.xls` 写回 | 公式降级成缓存值；富文本 / 批注 / 条件格式 / 数据验证 / 图表 / 图片 / 数据透视表不写出 |
| `.ppt` → OOXML | 形状 / 图片 / 母版版式 / 动画 / 备注不保留，只搬幻灯片文本与尺寸 |
| 固定页 → 流式（PDF/OFD → DOCX/PPTX/EPUB/MOBI） | 版面被降级成文字流；能跑通，但不保证「像样」 |
| 流式 → 网格 / 画布 | 表格语义与对象语义无法互译，只保留可见文本 |
| 固实 RAR 漫画 | 页盒共用第一页尺寸；contain 落位只多出留白，不变形 |
| `.ott` / `.odt` | 不会互相静默降级：按源包 `mimetype` 定产物 |

### 5. SDK 的能力边界（ABI v1）

只做「读 + 渲染 + 探测」：不做编辑、不做批注、不做表单、不做导出 docx。漫画包（`cbz` / `cbr`）、`pdg`、`emf` / `wmf` 在 ABI v1 未开放。

### 6. 构建边界

- 默认构建 `CGO_ENABLED=0`（纯 Go），因此 RAG 的真实 ONNX 模型默认不带；要真模型需 `-tags ragcgo` + cgo 工具链。
- 原生库 `-buildmode=c-shared` 必须有目标平台 C 工具链；缺工具链时构建脚本直接报错跳过，不吐半成品。
- Electron / VS Code 扩展依赖 `editor/dist` 前端资源（`go:embed`）；缺它会出现「无报错白屏」。

---

## 相关文档

本书内：

| 文档 | 内容 |
|---|---|
| [`office-kernel/`](office-kernel/README.md) | 正文：从文件解析到排版渲染与智能编辑的完整实现讲解 |

内核仓库内（以下路径相对内核仓库根，本文所在的书籍仓库不含这些源码）：

| 路径 | 内容 |
|---|---|
| `README.md` | 仓库总览：支持格式、统一入口、`document.Office`、各子包能力与 API |
| `capability/format.go` | **格式能力矩阵（唯一真源）**：世界 / 档位 / 引擎 / 另存目标 |
| `capability/capability.go` | 世界、档位、操作原子、拒绝码 |
| `capability/surface.go` | UI 拓扑（避免按格式名分支） |
| `cmd/README.md` | CLI 完整命令、全局参数、类型识别、From→To 转换表 |
| `editor/README.md` | 嵌入式编辑器四层架构、构建、工具条与快捷键 |
| `ui/README.md` | Electron 桌面客户端：托管后端、数据目录、打包发行 |
| `vscode/README.md` | VS Code 扩展：自定义编辑器、Copilot 工具、构建与验证 |
| `dsh/README.md` | dsh 插件与边车：8 个工具、`/v1/*` 契约、138 个 AI 工具 |
| `open/README.md` | 原生 SDK：ABI v1、四语言绑定、构建平台 |

---

> 本文随内核演进更新。若发现与代码不一致，请以内核仓库的 `capability/` 目录与各子包实现为准，并提 issue 指出需要同步的位置。
