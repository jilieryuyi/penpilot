---
title: "附录 G 实验与实践"
sub: "附G"
vol: "附录"
vol_short: "附录"
order: 19
book: true
date: "2026-11-27"
desc: "四级动手实验：从认得字节到写回文档，每级都能验证一件事。"
tags: ["Office", "文档引擎"]
nav_prev: "/office-kernel/appendix.html"
nav_prev_title: "附录 A—F：术语、规范与技术索引"
nav_next: "/office-kernel/references.html"
nav_next_title: "附录 H 参考文献与技术规范"
level: "入门"
prereq: "第一至三章"
goals:
  - "四级实验：认得字节 → 跑起来 → 加探针 → 加工具"
---

<div class="qr-float">{% include qr.html %}</div>

# 附录 G 实验与实践

> **导航**：[总目录]({{ '/catalog.html' | relative_url }}) · [附录 A–F](appendix.html)
> **相关**：[14.2 运行时观测与诊断机制](part13-methodology.html#ch-14-2) · [14.3 性能基准测试与回归验证](part13-methodology.html#ch-14-3) · [16.2 工具契约](part15-agent-tools.html#ch-16-2)

---

读完一本书与「真能做一件事」之间，差的是一次动手。
这四级不是难度分级，而是**门槛分级**——每级只需要一种能力（解压 / 跑测试 / 写脚本 / 改代码），各自验证一类事实（格式事实 / 引擎行为 / 运行时状态 / 架构契约）：

这四级不是难度分级，是**门槛分级**：

| 级别 | 需要什么 | 能验证什么 | 典型收获 |
|---|---|---|---|
| **L1 拆包** | 只要能解压 | 格式**事实** | 亲眼看到 `[Content_Types].xml` 长什么样 |
| **L2 命令行** | 能跑 `go test` | 引擎**行为** | 一条断言就能推翻一个猜测 |
| **L3 探针** | 会写 30 行 Python | 前端**运行时** | 冻结/白屏/按键失灵都能定性 |
| **L4 加功能** | 会改一处代码 | 架构**契约** | 加一个工具，被系统性地告知"你还漏了什么" |

>  **建议顺序**：L1 → L2 → L3 → L4。跳级最常见的后果是：
> 在 L3 花一整天调试，而真凶是 L1 那个"我以为我知道"的包结构。

---

## L1 ZIP 与 OPC 文件包结构解析实验 {#lab-1}

### 目标

在不写任何代码的前提下，说清楚一份 `.docx` 里有什么、哪个部件管什么。

### 步骤

```powershell
# 1. 复制一份，改名成 zip（别改原件）
Copy-Item .\某文件.docx $env:TEMP\lab1.zip
Expand-Archive $env:TEMP\lab1.zip -DestinationPath $env:TEMP\lab1 -Force

# 2. 看目录
Get-ChildItem $env:TEMP\lab1 -Recurse -File |
    Select-Object FullName, Length | Sort-Object Length -Descending
```

然后按顺序读三个文件（**顺序很重要**）：

```powershell
# ① 这是"目录"：每个扩展名由谁负责
Get-Content $env:TEMP\lab1\'[Content_Types].xml'
# ② 这是"关系"：哪个部件引用哪个部件
Get-Content $env:TEMP\lab1\word\_rels\document.xml.rels
# ③ 这才是"正文"
Get-Content $env:TEMP\lab1\word\document.xml -TotalCount 20
```

### 判据（做对了会看到什么）

1. `[Content_Types].xml` 里既有 `<Default Extension="xml" .../>`，又有若干
   `<Override PartName="/word/document.xml" .../>` —— **两种声明方式并存**，
   这是 [3.1](part02-foundation.html#ch-3-1) 讲的第一个坑。
2. `document.xml` 第 2–3 行就是一个巨大的 `<w:body>`，里面每一段是 `<w:p>`，
   每一段里的每一"跑"是 `<w:r>`，每跑的文字在 `<w:t>` 里。
3. 文件名以 `_rels` 结尾的目录**不止一个**（`word/_rels/`、根 `_rels/`）。

### L1 挑战题（三个，都由真实故障改编）

1. **删掉 `word/_rels/document.xml.rels`，重新打包成 docx。**
   Word 会说什么？→ 期望：提示文件损坏。
   **为什么**：`[Content_Types].xml` 只说"`document.xml` 是个 xml"，
   它不负责说"`document.xml` 依赖 `styles.xml`"。那件事在 rels 里。

2. **只改 `word/document.xml` 里的一个汉字，其余不动，重新打包。**
   用 `Get-FileHash` 比较每个条目的**内容**（不是整包）：
   除 `document.xml` 外，其它条目应完全一致。
   → 这是 [14.5](part13-methodology.html#ch-14-5) 那门"原始字节透传"的手工版。

3. **看 `docProps/core.xml`，把四个元素的顺序记下来。**
   `created → creator → lastModifiedBy → modified`。
   然后故意调换两个，看 Word 的反应。
   → 对应 [16.3](part15-agent-tools.html#ch-16-3) 的固定顺序约束。

### 陷阱

- **不要改原件**。永远先 `Copy-Item`。
- `Expand-Archive` 不保留 ZIP 里的时间戳精度，别用解压后的 mtime 判断"哪个文件新"。
- Windows 资源管理器"重命名成 .zip 再双击"有时会缓存旧内容，用 `Expand-Archive` 更可靠。

---

## L2 基于命令行的文件结构验证实验 {#lab-2}

### 目标

学会"先写会 FAIL 的用例，再改代码"这个顺序，并亲眼看到包级测试的跑法。

### 步骤

```powershell
# 1. 先看当前状态（要求全绿才往下走）
go build -o cmd\penpilot.exe ./cmd\
go test ./docx -count=1
go test ./emf  -count=1
go test ./wmf  -count=1
```

`-count=1` 不是可选项：Go 会缓存测试结果，不带这个参数时你看到的
"全部通过"可能是十分钟前的。

```powershell
# 2. 起一个只读编辑器，拿到随机端口
.\cmd\penpilot.exe --editor --readonly --no-open --input=.\某文件.docx
# 从 stdout 抓 http://127.0.0.1:<port>/
```

```powershell
# 3. 直接问后端：这一页有什么
curl.exe "http://127.0.0.1:<port>/api/editor/pages?from=0&to=1"
```

### 判据

1. `go test` 全绿（如果不是全绿，先确认这是**你**弄红的 —— 见
   [仓库既有红点](part13-methodology.html#ch-14-3)的做法：先记基线，再动手）。
2. `/pages` 返回的 JSON 里，每一页有 `w/h`（页盒尺寸）和一堆绘制指令。
   **这就是 [12.1](part11-render.html#ch-12-1) 的 display list 实物。**

### L2 挑战题

1. **写一个必然失败的用例**，看它怎么失败：

   ```go
   func TestLab2DeliberateFailure(t *testing.T) {
       require.Equal(t, 1, 2, "我要看这条断言长什么样")
   }
   ```

   然后读输出，确认你能从报错里**直接定位到文件:行号**。
   这件事看起来废话，但 L3 出问题时，"能不能从报错定位"就是唯一的分水岭。

2. **给一个真实断言加容差。** 找一个浮点比较（例如 y 坐标），
   把它从 `require.Equal` 改成 `require.InDelta(..., 0.5)`。
   → 为什么必须容差，见 [14.1](part13-methodology.html#ch-14-1)。

3. **跑一次复杂度探测**：同一个解析函数，喂 1 万条与 2 万条，
   看耗时是不是 ×2（线性）还是 ×4（平方）。→ [14.3](part13-methodology.html#ch-14-3)。

### 陷阱

- **不要 `go test ./...`**。全仓跑一遍要很久，而且会把别人的红点混进来。
  按包跑，红点归属清晰。
- `go vet ./cmd` 比 `go build` **更早**暴露包级冲突，改完 `cmd/` 先 vet。
- 端口是随机的，别硬编码；从 stdout 正则抓。

---

## L3 文档处理过程的运行时观测实验 {#lab-3}

### 目标

写一个 30 行的 Playwright 脚本，回答一个**只能在运行时回答**的问题。

### 为什么不能用 L2 的办法

因为要问的问题是："按 Ctrl+B 时，内核到底执行了几次加粗？"

这个答案在服务端完全不可见 —— 它是前端事件通路的性质。

### 模板（可直接改）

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

### 判据

| 你要验证的 | 判据 |
|---|---|
| 页面还活着 | `hb` 在涨（**不是** `wait_for_timeout` 返回了） |
| 事件通路有没有被掐 | `log` 里 `win-capture` 有几条 |
| 卡在哪一步 | 进度文件最后一行 |

### L3 挑战题

1. **故意造一个冻结**：页面里注入 `while(true){}`。
   你会观察到：脚本"没输出、不报错、进程活着"。
   然后验证**进度文件**能告诉你卡在注入之后的那一步。
   → 这是 [14.2](part13-methodology.html#ch-14-2) 的"进度文件二分"，亲眼看一次比读十遍有用。

2. **验证 `addInitScript` 每次导航重跑**：里面写一句 `localStorage.removeItem('x')`，
   然后 `reload()`，看"保存过的 x"是不是被自己抹掉了。
   → 这是真实踩过的坑：探针把被测功能自己搞坏了。

3. **对比"合成事件"与"真实按键"**：
   `pg.evaluate("document.querySelector('input').dispatchEvent(new KeyboardEvent('keydown',{key:'Escape'}))")`
   能生效、`pg.keyboard.press("Escape")` 不生效 ⇒ **不是处理函数的问题，是通路被掐**。

### 陷阱（每条都真实踩过）

| 陷阱 | 症状 |
|---|---|
| 忘了 `add_init_script` 结尾的 `0;` | `TypeError: this.foo is not a function`（脚本被当函数再调一次） |
| 用 `page.evaluate` 去取"刚点完"的同步状态 | 读到旧值（真实输入是异步派发的） |
| `sync_api` 跨线程 | `Cannot switch to a different thread` |
| 给 `page.evaluate` 传 `timeout=` | `TypeError`（这个 API 没有这个参数） |
| 主线程冻结后还想 `evaluate` | 永久挂起，`Debugger.pause` 也没用 |
| 静态服务器伺服 `dist` 白屏 | 先抓 `console`：Windows 下 `.js` 的 MIME 可能是 `text/plain` |

**最后一条的操作细节**：Python `http.server` 的 `mimetypes` 读 Windows 注册表，
本机可能把 `.js` 映射成 `text/plain`，于是 `<script type="module">` 被浏览器严格拒收：

```python
import mimetypes
mimetypes.add_type("text/javascript", ".js")
mimetypes.add_type("text/css", ".css")
```

⇒ **页面"什么都没发生"时，第一动作是接 `console` + `pageerror`，别急着怀疑构建产物。**

---

## L4 工具接口扩展与能力检查实验 {#lab-4}

### 目标

给 AI 加一个只读工具，然后看**有多少测试因此变红**。
这一级的收获不在"功能跑通"，而在"系统里有几道闸在守着我"。

### 前置

读一遍 [16.2](part15-agent-tools.html#ch-16-2) 的 `aiToolFunc` 全字段 ——
尤其 `ReadOnly` 与 `ReadPath` 的区别。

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

**② 注册，然后跑测试**：

```powershell
go test ./cmd -run TestAIToolRegistryShape -count=1
```

### 判据：你应该看到它变红

注册表有一个**形状测试**钉住工具数量（当前 137 个）。
你加了一个 ⇒ 数量断言失败 ⇒ **测试在告诉你"记得同步这条契约"**。

这一步是整本书里"测试作为设计文档"最直接的示范：
数量被钉住不是因为迷信，而是因为**工具数量是给模型看的清单长度**，
它决定模型选错的概率。加工具必须是一次**有意识的**决定。

继续看还有哪些会红：

| 会红的检查 | 它在守什么 |
|---|---|
| 数量断言 | 清单长度是有意为之 |
| 白名单名字真实性 | 跨版式保留的工具名必须真的存在（防止改名时漏改一份） |
| `ReadPath` ⇒ `ReadOnly` | 按路径读必须只读（否则"改完就丢"） |
| 危险工具不在默认清单 | `aiToolSpecsDropDanger` 真的生效 |
| 描述长度/非空 | 描述是提示词的一部分，不能空着 |

### L4 挑战题

1. **故意把 `ReadPath` 设成 `true` 而 `ReadOnly` 保持 `false`。**
   看哪条测试红、报什么。→ 这条契约靠注释是守不住的，必须靠测试。

2. **故意在 `Description` 里写"请用 list_directory 找文件"。**
   然后思考：为什么这属于**设计缺陷**而不只是措辞不好？
   → 见 [16.1](part15-agent-tools.html#ch-16-1) 的"报错文案铁律"。

3. **写一个会触发空转熔断的假模型**：让它连续 3 轮返回同一个工具调用。
   验证循环在第 3 轮停下，并产生了人能看见的 `Stop`。
   → 用可注入的 `aiToolModelCaller`，不要起假网关。

### 陷阱

| 陷阱 | 症状 |
|---|---|
| 直接改数量断言让它通过 | 你在把设计文档改成"跟着我走" |
| 把只读工具标成 `ReadOnly=false` | 只读文档下它不可用，AI 在 `--readonly` 里变成哑巴 |
| `Run` 里直接改文档 | 违反"工具只编排不落地"，回滚能力直接丧失 |
| 描述写太短 | 模型选错工具，你以为是模型笨 |
| 失败时返回 `Err: "参数错误"` | 模型开始瞎猜参数、重试、乱试（真实报障的成因） |

---

## 后续学习与实践方向

到这里你已经能：

- **L1** 读懂 OOXML / ODF / EPUB 包的内部结构；
- **L2** 用一条断言推翻一个猜测；
- **L3** 让前端自己报告运行时真相；
- **L4** 加一个能力，并听懂系统在提醒你什么。

再往上的路只有一条：**拿一份你手上最难搞的真实文档，把它打开、排版、改一处、保存、再打开。**
每一步失败都会精确落到上面四级中的某一级 —— 到那时你已经知道该用哪一把尺子。

> 附：[典型故障分析](postmortems.html) 里的九例，全部按"症状 → 误判 → 真因 → 判据"写的，
> 可以当作四级实验的**参考答案**读：每一例都说明了当时用错了哪一把尺子。
