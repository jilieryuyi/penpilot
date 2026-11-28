---
title: "附录 G 实验与实践"
sub: "附G"
vol: "附录"
vol_short: "附录"
order: 19
book: true
date: "2026-11-27"
desc: "通过四组递进实验，练习文件包检查、命令行验证、运行时观测及工具接口扩展。"
tags: ["Office", "文档引擎"]
nav_prev: "/office-kernel/appendix.html"
nav_prev_title: "附录 A—F：术语、规范与技术索引"
nav_next: "/office-kernel/references.html"
nav_next_title: "附录 H 参考文献与技术规范"
level: "入门"
prereq: "第一至三章"
goals:
  - "完成文件结构检查、命令行验证、运行时观测和工具接口扩展四组实验"
---

<div class="qr-float">{% include qr.html %}</div>

# 附录 G 实验与实践

> **导航**：[总目录]({{ '/catalog.html' | relative_url }}) · [附录 A–F](appendix.html)
> **相关**：[14.2 运行时观测与诊断机制](part13-methodology.html#ch-14-2) · [14.3 性能基准测试与回归验证](part13-methodology.html#ch-14-3) · [16.2 工具契约](part15-agent-tools.html#ch-16-2)

---

本附录包含四组递进式实验，分别涉及文件结构检查、命令行验证、运行时观测和工具接口扩展。实验所需操作包括文件解压、测试命令执行、诊断脚本编写及代码修改，用于验证文件格式特征、引擎行为、运行时状态和工具接口契约。

| 级别 | 所需基础 | 验证对象 | 实验结果 |
|---|---|---|---|
| **L1 文件包检查** | 能够解压 ZIP 文件 | 文件格式与包结构 | 识别 `[Content_Types].xml` 等关键部件及其作用 |
| **L2 命令行验证** | 能够执行 `go test` | 引擎行为 | 通过测试断言验证或否定预期行为 |
| **L3 运行时观测** | 能够编写基础 Python 脚本 | 前端运行时状态 | 分析页面无响应、渲染异常及键盘事件处理异常等问题 |
| **L4 工具扩展** | 能够修改相关代码 | 工具接口及架构契约 | 通过测试检查新增工具是否满足系统约束 |

> **建议顺序**：依次完成 L1 至 L4。前一阶段建立的文件结构和处理机制知识，是开展后续运行时诊断与接口扩展的基础。

---

## L1 ZIP 与 OPC 文件包结构解析实验 {#lab-1}

### 目标

在不编写代码的情况下，识别 `.docx` 文件的主要组成部分，并理解各部件的职责。

### 步骤

```powershell
# 1. 复制原文件，并将副本扩展名改为 zip（原始文件保持不变）
Copy-Item .\某文件.docx $env:TEMP\lab1.zip
Expand-Archive $env:TEMP\lab1.zip -DestinationPath $env:TEMP\lab1 -Force

# 2. 看目录
Get-ChildItem $env:TEMP\lab1 -Recurse -File |
    Select-Object FullName, Length | Sort-Object Length -Descending
```

随后依次查看以下三个文件：

```powershell
# ① 内容类型声明：定义各文件扩展名对应的内容类型
Get-Content $env:TEMP\lab1\'[Content_Types].xml'
# ② 这是"关系"：哪个部件引用哪个部件
Get-Content $env:TEMP\lab1\word\_rels\document.xml.rels
# ③ 这才是"正文"
Get-Content $env:TEMP\lab1\word\document.xml -TotalCount 20
```

### 验证标准（做对了会看到什么）

1. `[Content_Types].xml` 中既包含 `<Default Extension="xml" .../>`，也包含若干
   `<Override PartName="/word/document.xml" .../>`。这两种声明方式分别用于定义扩展名默认内容类型和指定部件的内容类型，详见 [3.1](part02-foundation.html#ch-3-1)。
2. `document.xml` 中包含 `<w:body>` 主体元素，其中段落由 `<w:p>` 表示，段落内具有相同格式属性的文本片段由 `<w:r>` 表示，文本内容存储在 `<w:t>` 元素中。
3. 关系文件目录并非只有一个，例如 `word/_rels/` 和包根目录下的 `_rels/`。

### L1 进阶练习（均根据实际故障场景改编）

1. **删除 `word/_rels/document.xml.rels`，然后重新打包为 DOCX 文件。**
   使用 Word 打开该文件，观察其错误提示。预期结果是 Word 报告文件损坏或无法读取。
   **原因**：`[Content_Types].xml` 用于声明部件的内容类型，并不描述 `document.xml` 与 `styles.xml` 等部件之间的依赖关系；这些引用关系由 `.rels` 文件定义。

2. **仅修改 `word/document.xml` 中的一个汉字，其他部件保持不变，然后重新打包。**
   使用 `Get-FileHash` 分别计算各部件的内容哈希值，而不是比较整个 ZIP 文件。除 `document.xml` 外，其余部件的内容应保持一致。
   该实验用于验证 [14.5](part13-methodology.html#ch-14-5) 所述的原始字节透传机制。

3. **查看 `docProps/core.xml`，记录以下四个元素的顺序：**
   `created → creator → lastModifiedBy → modified`。
   随后交换其中两个元素的位置，并使用 Word 打开文件，观察其处理结果。
   该实验对应 [16.3](part15-agent-tools.html#ch-16-3) 中讨论的元素顺序约束。

### 注意事项

- **不要直接修改原始文件**。实验前应使用 `Copy-Item` 创建副本。
- `Expand-Archive` 无法完整保留 ZIP 条目的时间戳精度，不应依据解压后文件的修改时间判断原始条目的新旧。
- Windows 资源管理器在重命名扩展名后打开压缩文件时，可能受到缓存影响。建议使用 `Expand-Archive` 执行解压操作。

---

## L2 基于命令行的文件结构验证实验 {#lab-2}

### 目标

掌握先编写失败用例、再修改实现的测试驱动流程，并熟悉按 Go 包执行测试的方法。

### 步骤

```powershell
# 1. 检查当前状态（所有测试通过后再继续）
go build -o cmd\penpilot.exe ./cmd\
go test ./docx -count=1
go test ./emf  -count=1
go test ./wmf  -count=1
```

此处应使用 `-count=1` 禁用测试结果缓存。否则，Go 可能直接复用先前的测试结果，无法确认本次代码状态是否通过测试。

```powershell
# 2. 起一个只读编辑器，拿到随机端口
.\cmd\penpilot.exe --editor --readonly --no-open --input=.\某文件.docx
# 从标准输出中读取服务地址 http://127.0.0.1:<port>/
```

```powershell
# 3. 直接问后端：这一页有什么
curl.exe "http://127.0.0.1:<port>/api/editor/pages?from=0&to=1"
```

### 验证标准

1. `go test` 应全部通过。若存在失败项，应先与修改前的基线结果进行比较，确认失败是否由本次实验引入。具体方法参见[仓库既有失败项](part13-methodology.html#ch-14-3)：先记录基线，再开展修改。
2. `/pages` 返回的 JSON 中，每个页面均包含 `w/h`（页面边界尺寸）及绘制指令。这些数据构成了 [12.1](part11-render.html#ch-12-1) 所述的 display list。

### L2 进阶练习

1. **编写一个预期必然失败的测试用例**，观察测试框架的错误输出：

   ```go
   func TestLab2DeliberateFailure(t *testing.T) {
       require.Equal(t, 1, 2, "我要看这条断言长什么样")
   }
   ```

   随后检查测试输出，确认是否能够根据错误信息定位到具体文件及行号。运行时诊断同样依赖准确的错误定位信息。

2. **为浮点数断言设置合理容差。** 选择一处浮点数比较（例如 y 坐标），
   把它从 `require.Equal` 改成 `require.InDelta(..., 0.5)`。
   → 为什么必须容差，见 [14.1](part13-methodology.html#ch-14-1)。

3. **开展复杂度对比测试**：向同一解析函数分别输入 1 万条和 2 万条数据，
   比较两组耗时的增长趋势，初步判断其更接近线性增长（约 2 倍）还是平方级增长（约 4 倍）。详见 [14.3](part13-methodology.html#ch-14-3)。

### 注意事项

- 实验阶段不建议直接执行 `go test ./...`。全仓测试耗时较长，且可能同时暴露与本次修改无关的既有失败项。建议按包执行，以便明确失败项的归属。
- 修改 `cmd/` 后，可先执行 `go vet ./cmd` 检查静态问题，再运行 `go build`。
- 服务端口由程序动态分配，不应在脚本中写死；应从标准输出中解析实际端口。

---

## L3 文档处理过程的运行时观测实验 {#lab-3}

### 目标

编写一个简短的 Playwright 脚本，用于观测只能通过实际运行过程确认的问题。

### 命令行测试无法覆盖的场景

例如，需要确认按下 Ctrl+B 后，内核实际执行了多少次加粗操作。

这一信息无法仅通过服务端状态获得，因为它取决于前端事件处理链路的实际执行情况。

### 脚本模板

```python
# probe.py —— 页内自检 + 进度文件 + 心跳
import json, sys
from playwright.sync_api import sync_playwright

INIT = r"""
(() => {
  if (window.__probe) return;            // ★ 幂等：每次导航都会重跑
  window.__probe = { log: [], hb: [] };
  setInterval(() => window.__probe.hb.push(Date.now()), 1000);   // 心跳

  // ★ 只记录，不改行为
  const rec = (tag, extra) => window.__probe.log.push(Object.assign({ tag, t: Date.now() }, extra || {}));
  window.addEventListener('keydown', (e) => rec('win-capture', { key: e.key }), true);

  window.__probe.dump = () => ({
    hb: window.__probe.hb.length,
    log: window.__probe.log,
  });
})();
0;   // ★★ 结尾必须有值：整段脚本的值是函数时 Playwright 会再调用它一次
"""

def main(url, out):
    with sync_playwright() as p:
        b = p.chromium.launch(headless=False)     # 非 headless 更贴近真实
        pg = b.new_page()
        pg.on("console", lambda m: print("[console]", m.type, m.text))
        pg.on("pageerror", lambda e: print("[pageerror]", e))
        pg.add_init_script(INIT)
        pg.goto(url, wait_until="commit")         # 不是 "load"，见陷阱 1

        with open(out, "w", encoding="utf-8") as f:
            def step(name):
                f.write(name + "\n"); f.flush()   # ★ 进度文件：挂死时最后一行就是元凶

            step("goto-done")
            pg.wait_for_selector("aside", timeout=20000)
            step("aside-ready")

            # 真实键鼠，不用 dispatchEvent（那是合成事件，绕过真实通路）
            pg.mouse.click(400, 300)
            step("clicked")
            pg.keyboard.press("Control+b")
            step("ctrl-b")

            data = pg.evaluate("() => window.__probe.dump()")
            json.dump(data, open(out + ".json", "w", encoding="utf-8"),
                      ensure_ascii=False, indent=1)
            step("dumped")
        b.close()

if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
```

### 验证标准

| 验证目标 | 观测指标 |
|---|---|
| 页面是否保持响应 | `hb` 计数持续增加；仅 `wait_for_timeout` 正常返回不足以证明页面仍在处理事件 |
| 键盘事件是否到达页面 | `log` 中记录的 `win-capture` 事件数量 |
| 脚本停止的位置 | 进度文件中最后成功写入的步骤标记 |

### L3 进阶练习

1. **模拟页面主线程冻结**：在页面中注入 `while(true){}`。
   观察脚本的输出、错误信息及浏览器进程状态，并检查进度文件最后记录的步骤，以确定冻结发生的位置。
   该实验对应 [14.2](part13-methodology.html#ch-14-2) 中通过进度文件定位阻塞阶段的方法。

2. **验证 `addInitScript` 是否在每次导航时重新执行**：在脚本中加入 `localStorage.removeItem('x')`，
   随后调用 `reload()`，检查已保存的 `x` 是否被删除。
   该实验用于说明诊断脚本可能改变被测应用状态，因此观测代码应尽量保持只读。

3. **比较合成键盘事件与真实键盘输入**：
   `pg.evaluate("document.querySelector('input').dispatchEvent(new KeyboardEvent('keydown',{key:'Escape'}))")`
   能够触发预期行为，而 `pg.keyboard.press("Escape")` 无法触发时，应进一步检查真实键盘事件的派发路径，而不能仅据此判断事件处理函数存在缺陷。

### 常见问题及注意事项

| 问题 | 表现及原因 |
|---|---|
| 忘了 `add_init_script` 结尾的 `0;` | `TypeError: this.foo is not a function`（脚本被当函数再调一次） |
| 用 `page.evaluate` 去取"刚点完"的同步状态 | 读到旧值（真实输入是异步派发的） |
| `sync_api` 跨线程 | `Cannot switch to a different thread` |
| 给 `page.evaluate` 传 `timeout=` | `TypeError`（这个 API 没有这个参数） |
| 页面主线程冻结后继续调用 `evaluate` | 调用可能持续阻塞，`Debugger.pause` 也无法恢复页面执行 |
| 使用静态服务器提供 `dist` 后页面无法正常加载 | 应先检查 `console` 输出；Windows 环境下 `.js` 的 MIME 类型可能被识别为 `text/plain` |

**关于最后一项的补充说明**：Python `http.server` 使用的 `mimetypes` 模块可能从 Windows 注册表读取 MIME 类型映射。在部分环境中，`.js` 可能被映射为 `text/plain`，导致浏览器拒绝执行 `<script type="module">`：

```python
import mimetypes
mimetypes.add_type("text/javascript", ".js")
mimetypes.add_type("text/css", ".css")
```

因此，页面未出现预期行为时，应先采集 `console` 和 `pageerror` 信息，再判断是否与构建产物有关。

---

## L4 工具接口扩展与能力检查实验 {#lab-4}

### 目标

为 AI 工具集增加一个只读工具，并通过测试检查新增工具对现有约束的影响。
本实验重点在于理解工具注册后需要满足的接口、权限及行为约束，而不只是确认功能能够执行。

### 准备工作

阅读 [16.2](part15-agent-tools.html#ch-16-2) 中 `aiToolFunc` 的完整字段定义，重点理解 `ReadOnly` 与 `ReadPath` 的语义区别。

### 步骤

**① 定义工具**（结构就是一个 `aiToolFunc`）：

```go
{
    Name:        "lab_demo_count_paragraphs",
    Description: "统计当前文档的段落数。只在用户问「有多少段」这类计数问题时用；不要用它读正文。",
    Properties:  map[string]aiToolParam{},
    Required:    nil,
    ReadOnly:    true,     // 「看」不需要编辑权限
    ReadPath:    false,    // ★ 它没有 path 入参，也绝不按路径读
    Run: func(env *aiToolEnv, args json.RawMessage) aiToolOutcome {
        // ① 未知字段是硬错（用 DisallowUnknownFields）
        // ② 失败时 Err 必须给出「事实」，不是「下一步动作」
        return aiToolOutcome{Result: fmt.Sprintf("当前文档共 %d 段", n)}
    },
}
```

**② 注册工具并执行测试**：

```powershell
go test ./cmd -run TestAIToolRegistryShape -count=1
```

### 验证标准：确认预期的测试失败

注册表包含一项用于校验工具数量的结构测试（当前数量为 137 个）。新增工具后，数量断言应当失败，提示需要同步更新相关契约及测试预期。

这一过程体现了测试作为设计文档的作用。工具数量断言并非为了固定数量本身，而是因为工具清单会直接影响模型可选择的操作范围及工具选择结果。新增工具应经过明确评估，并同步更新相关约束。

还应检查以下约束对应的测试结果：

| 检查项 | 对应约束 |
|---|---|
| 数量断言 | 工具清单规模经过明确评估 |
| 白名单名称有效性 | 跨版式保留的工具必须真实存在，避免工具重命名后遗漏同步 |
| `ReadPath` ⇒ `ReadOnly` | 按路径读取的工具必须保持只读属性 |
| 危险工具排除规则 | `aiToolSpecsDropDanger` 能够从默认清单中排除危险工具 |
| 描述长度与非空校验 | 工具描述属于模型输入的一部分，必须完整且有效 |

### L4 进阶练习

1. **将 `ReadPath` 设置为 `true`，同时保持 `ReadOnly` 为 `false`。**
   执行测试并记录失败的测试项及错误信息。该约束需要通过自动化测试验证，不能仅依赖代码注释。

2. **故意在 `Description` 里写"请用 list_directory 找文件"。**
   随后分析：为什么这一描述属于**工具设计缺陷**，而不仅是文字表述问题？
   → 见 [16.1](part15-agent-tools.html#ch-16-1) 的"报错文案铁律"。

3. **编写用于验证空转熔断机制的模拟模型**：使其连续 3 轮返回相同的工具调用。
   检查循环是否在第 3 轮终止，并生成可供用户识别的 `Stop` 结果。
   应使用可注入的 `aiToolModelCaller`，无需启动模拟网关。

### 注意事项

| 问题 | 表现及原因 |
|---|---|
| 直接修改数量断言以通过测试 | 测试约束被动适应实现变化，失去对工具清单的校验作用 |
| 将只读工具标记为 `ReadOnly=false` | 该工具在只读文档中不可用，无法完成预期查询 |
| 在 `Run` 中直接修改文档 | 违反工具层只负责调用编排、不直接实施文档变更的职责边界，并绕过既定回滚机制 |
| 工具描述过于简略 | 模型难以准确区分工具用途，增加误选概率 |
| 失败时仅返回 `Err: "参数错误"` | 错误信息缺少具体原因，模型可能反复尝试无效参数或重复调用工具 |

---

## 后续学习与实践方向

完成上述实验后，应能够：

- **L1** 识别 OOXML、ODF 和 EPUB 文件包的内部结构；
- **L2** 使用测试断言验证实现行为；
- **L3** 通过前端运行时观测获取事件及页面状态信息；
- **L4** 扩展工具能力，并通过测试验证接口契约及权限约束。

进一步的实践应从真实文档出发，依次完成打开、排版、内容修改、保存及重新打开等操作。
每个阶段都应记录输入条件、预期结果和实际结果，并依据相应层级的实验方法定位问题。

> 另可参阅[典型故障分析](postmortems.html)中的九个案例。各案例均按照“故障表现—初步判断—根本原因—验证依据”的结构展开，可作为本附录四组实验的补充材料。
