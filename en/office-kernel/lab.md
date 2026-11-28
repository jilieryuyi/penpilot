---
title: "Appendix G — Experiments and Practical Exercises"
sub: "Appendix G"
vol: "Appendices"
vol_short: "Appendices"
order: 19
book: true
lang: en
date: "2026-11-27"
desc: "Four progressive exercises covering package inspection, command-line verification, runtime observation and tool-interface extension."
tags: ["Office", "Document Engine"]
nav_prev: "/en/office-kernel/appendix.html"
nav_prev_title: "Appendices A–F: Terminology, Specifications and Technical Index"
nav_next: "/en/office-kernel/references.html"
nav_next_title: "Appendix H — References and Technical Specifications"
level: "Introductory"
prereq: "Chapters 1–3"
goals:
  - "Complete four exercise groups covering package inspection, command-line verification, runtime observation and tool-interface extension"
---

# Appendix G — Experiments and Practical Exercises

> **Navigation:** [English contents]({{ '/en/catalog.html' | relative_url }}) · [Appendices A–F](appendix.html)
> **Related:** [14.2 Runtime Observability and Diagnostics]({{ '/en/office-kernel/part13-methodology.html#ch-14-2' | relative_url }}) · [14.3 Performance Benchmarks and Regression Verification]({{ '/en/office-kernel/part13-methodology.html#ch-14-3' | relative_url }}) · [16.2 Tool Contracts]({{ '/en/office-kernel/part15-agent-tools.html#ch-16-2' | relative_url }})

---

This appendix contains four progressive exercise groups covering file-structure inspection, command-line verification, runtime observation and tool-interface extension. The exercises involve unpacking files, running test commands, writing diagnostic scripts and modifying code. Their purpose is to verify file-format characteristics, engine behavior, runtime state and tool-interface contracts.

| Level | Prerequisites | What is verified | Expected result |
|---|---|---|---|
| **L1 Package inspection** | Ability to unpack ZIP files | File format and package structure | Identify key parts such as `[Content_Types].xml` and understand their roles |
| **L2 Command-line verification** | Ability to run `go test` | Engine behavior | Use test assertions to verify or reject expected behavior |
| **L3 Runtime observation** | Ability to write basic Python scripts | Front-end runtime state | Diagnose unresponsive pages, rendering anomalies and keyboard-event handling |
| **L4 Tool extension** | Ability to modify relevant code | Tool interfaces and architectural contracts | Use tests to check whether a new tool satisfies system constraints |

> **Recommended order:** Complete L1 through L4 in sequence. Knowledge of package structure and processing mechanisms established in earlier exercises is the foundation for later runtime diagnosis and interface extension.

---

## L1. Inspecting ZIP and OPC Package Structures {#lab-1}

### Objective

Identify the principal components of a `.docx` file without writing code, and understand the responsibilities of each part.

### Procedure

```powershell
# 1. Copy the source file and change the extension of the copy to .zip.
#    Keep the original file unchanged.
Copy-Item .\some-file.docx $env:TEMP\lab1.zip
Expand-Archive $env:TEMP\lab1.zip -DestinationPath $env:TEMP\lab1 -Force

# 2. Inspect the directory.
Get-ChildItem $env:TEMP\lab1 -Recurse -File |
    Select-Object FullName, Length | Sort-Object Length -Descending
```

Then inspect the following three files in sequence:

```powershell
# 1. Content-type declarations: define the content type for each part.
Get-Content $env:TEMP\lab1\'[Content_Types].xml'

# 2. Relationships: which part references which other part?
Get-Content $env:TEMP\lab1\word\_rels\document.xml.rels

# 3. The document body.
Get-Content $env:TEMP\lab1\word\document.xml -TotalCount 20
```

### Verification Criteria

1. `[Content_Types].xml` contains both `<Default Extension="xml" .../>` and several `<Override PartName="/word/document.xml" .../>` declarations. The former defines a default content type for an extension; the latter defines the content type of a specific part. See [3.1]({{ '/en/office-kernel/part02-foundation.html#ch-3-1' | relative_url }}).
2. `document.xml` contains the `<w:body>` element. Paragraphs are represented by `<w:p>`; text fragments with the same formatting properties are represented by `<w:r>`; and text content is stored in `<w:t>`.
3. Relationship files exist in more than one location, including `word/_rels/` and the package-root `_rels/` directory.

### Advanced L1 Exercises

1. **Delete `word/_rels/document.xml.rels`, then repackage the file as DOCX.**

   Open the file in Word and observe the error. The expected result is that Word reports a damaged or unreadable document.

   **Reason:** `[Content_Types].xml` declares the content type of each part. It does not describe dependencies between `document.xml`, `styles.xml` and other parts. Those relationships are defined in the `.rels` files.

2. **Change one Chinese character in `word/document.xml`, leave all other parts unchanged, and repackage the file.**

   Use `Get-FileHash` to calculate the content hash of each part separately rather than comparing the complete ZIP file. The content of every part other than `document.xml` should remain unchanged.

   This exercise verifies the raw-byte pass-through mechanism described in [14.5]({{ '/en/office-kernel/part13-methodology.html#ch-14-5' | relative_url }}).

3. **Inspect `docProps/core.xml` and record the order of these four elements:**

   `created → creator → lastModifiedBy → modified`.

   Then swap the positions of two elements and open the file in Word. Observe how it handles the result.

   This exercise corresponds to the element-order constraint discussed in [16.3]({{ '/en/office-kernel/part15-agent-tools.html#ch-16-3' | relative_url }}).

### Notes

- **Do not modify the original file.** Create a copy with `Copy-Item` before beginning.
- `Expand-Archive` does not preserve ZIP-entry timestamp precision completely. Do not use the modification times of extracted files to infer the original entry timestamps.
- When Windows Explorer opens a compressed file after its extension has been changed, cached behavior may interfere. Use `Expand-Archive` for extraction.

---

## L2. Verifying File Structures from the Command Line {#lab-2}

### Objective

Learn a test-driven workflow that begins with a failing test and proceeds to implementation changes. Become familiar with running tests by Go package.

### Procedure

```powershell
# 1. Check the current baseline. Continue only after the relevant tests pass.
go build -o cmd\penpilot.exe ./cmd\
go test ./docx -count=1
go test ./emf  -count=1
go test ./wmf  -count=1
```

Use `-count=1` to disable test-result caching. Otherwise, Go may reuse an earlier result, which does not verify the current code state.

```powershell
# 2. Start a read-only editor and obtain a dynamically assigned port.
.\cmd\penpilot.exe --editor --readonly --no-open --input=.\some-file.docx
# Read the service address http://127.0.0.1:<port>/ from standard output.
```

```powershell
# 3. Query the back end directly: what is on this page?
curl.exe "http://127.0.0.1:<port>/api/editor/pages?from=0&to=1"
```

### Verification Criteria

1. All `go test` commands should pass. If a failure occurs, compare it with the pre-experiment baseline first to determine whether the experiment introduced it. See the existing-failure procedure in [14.3]({{ '/en/office-kernel/part13-methodology.html#ch-14-3' | relative_url }}): record the baseline before changing the implementation.
2. Each page in the JSON returned by `/pages` contains `w/h` (page-boundary dimensions) and drawing instructions. These form the display list described in [12.1]({{ '/en/office-kernel/part11-render.html#ch-12-1' | relative_url }}).

### Advanced L2 Exercises

1. **Write a test that is guaranteed to fail** and inspect the test framework's error output:

   ```go
   func TestLab2DeliberateFailure(t *testing.T) {
       require.Equal(t, 1, 2, "Inspect the format of this assertion failure")
   }
   ```

   Check whether the output identifies the exact file and line number. Runtime diagnosis also depends on accurate error locations.

2. **Use a reasonable tolerance for floating-point assertions.** Choose a floating-point comparison (for example, a Y coordinate) and change `require.Equal` to `require.InDelta(..., 0.5)`.

   Why is a tolerance necessary? See [14.1]({{ '/en/office-kernel/part13-methodology.html#ch-14-1' | relative_url }}).

3. **Compare algorithmic complexity.** Supply 10,000 and 20,000 records to the same parsing function, then compare how execution time grows. As an initial indicator, determine whether it is closer to linear growth (approximately 2×) or quadratic growth (approximately 4×). See [14.3]({{ '/en/office-kernel/part13-methodology.html#ch-14-3' | relative_url }}).

### Notes

- Avoid running `go test ./...` during the initial experiment. The full repository test suite may take a long time and may expose pre-existing failures unrelated to the change. Run tests by package to identify the source of a failure.
- After modifying `cmd/`, run `go vet ./cmd` to check static issues before building.
- The service port is assigned dynamically. Do not hard-code it in a script; parse the actual port from standard output.

---

## L3. Runtime Observation During Document Processing {#lab-3}

### Objective

Write a short Playwright script to observe problems that can be confirmed only during actual runtime execution.

### A Scenario That Command-Line Tests Cannot Cover

For example, determine how many times the kernel actually executes the bold operation after Ctrl+B is pressed.

This cannot be established from server state alone because it depends on the front-end event-handling path.

### Script Template

```python
# probe.py — in-page self-check, progress file and heartbeat
import json, sys
from playwright.sync_api import sync_playwright

INIT = r"""
(() => {
  if (window.__probe) return;            // Idempotent: runs again on navigation
  window.__probe = { log: [], hb: [] };
  setInterval(() => window.__probe.hb.push(Date.now()), 1000);   // Heartbeat

  // Record observations only; do not change application behavior.
  const rec = (tag, extra) => window.__probe.log.push(Object.assign({ tag, t: Date.now() }, extra || {}));
  window.addEventListener('keydown', (e) => rec('win-capture', { key: e.key }), true);

  window.__probe.dump = () => ({
    hb: window.__probe.hb.length,
    log: window.__probe.log,
  });
})();
0;   // The script must end with a value. Otherwise Playwright may call it again as a function.
"""

def main(url, out):
    with sync_playwright() as p:
        b = p.chromium.launch(headless=False)     # Closer to real usage
        pg = b.new_page()
        pg.on("console", lambda m: print("[console]", m.type, m.text))
        pg.on("pageerror", lambda e: print("[pageerror]", e))
        pg.add_init_script(INIT)
        pg.goto(url, wait_until="commit")         # Not "load"; see the pitfalls below.

        with open(out, "w", encoding="utf-8") as f:
            def step(name):
                f.write(name + "\n"); f.flush()   # The final line identifies where execution stopped.

            step("goto-done")
            pg.wait_for_selector("aside", timeout=20000)
            step("aside-ready")

            # Real keyboard and mouse input, not dispatchEvent (a synthetic event
            # that bypasses the real input path).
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

### Verification Criteria

| Verification target | Observation |
|---|---|
| Does the page remain responsive? | The `hb` count continues to increase. A successful return from `wait_for_timeout` alone does not prove that the page is still processing events. |
| Do keyboard events reach the page? | Number of `win-capture` events recorded in `log` |
| Where did the script stop? | The last successfully written step marker in the progress file |

### Advanced L3 Exercises

1. **Simulate a frozen page main thread:** inject `while(true){}` into the page. Observe script output, error messages and browser-process state. Inspect the last step in the progress file to identify where execution stopped.

   This exercise corresponds to the progress-file diagnostic method in [14.2]({{ '/en/office-kernel/part13-methodology.html#ch-14-2' | relative_url }}).

2. **Verify that `addInitScript` runs again on every navigation:** add `localStorage.removeItem('x')` to the script, call `reload()` and check whether the saved value of `x` is deleted.

   This demonstrates that diagnostic scripts can alter the state of the application under test. Observation code should remain read-only wherever possible.

3. **Compare synthetic keyboard events with real keyboard input:**

   ```python
   pg.evaluate("document.querySelector('input').dispatchEvent(new KeyboardEvent('keydown',{key:'Escape'}))")
   ```

   If this triggers the expected behavior but `pg.keyboard.press("Escape")` does not, inspect the real keyboard-event dispatch path. Do not conclude immediately that the event handler is defective.

### Common Problems and Notes

| Problem | Symptom or cause |
|---|---|
| Omit the final `0;` in `add_init_script` | `TypeError: this.foo is not a function` (the script is treated as a function and called again) |
| Use `page.evaluate` to read state immediately after a click | The previous value may be returned because real input is dispatched asynchronously |
| Use `sync_api` across threads | `Cannot switch to a different thread` |
| Pass `timeout=` to `page.evaluate` | `TypeError`; this API does not accept that parameter |
| Continue calling `evaluate` after the page main thread freezes | The call may remain blocked; `Debugger.pause` cannot restore page execution |
| Serve `dist` with a static server and the page does not load | Inspect console output first; on Windows, `.js` may be mapped to `text/plain` |

**Additional note on the last item:** Python's `http.server` uses the `mimetypes` module, which may read MIME mappings from the Windows registry. In some environments, `.js` may be mapped to `text/plain`, causing the browser to refuse to execute `<script type="module">`:

```python
import mimetypes
mimetypes.add_type("text/javascript", ".js")
mimetypes.add_type("text/css", ".css")
```

If the page does not behave as expected, collect `console` and `pageerror` information first, then determine whether the issue is related to the build output.

---

## L4. Extending Tool Interfaces and Verifying Capabilities {#lab-4}

### Objective

Add a read-only tool to the AI tool set and use tests to examine the effect of the new tool on existing constraints.

The focus is not merely on confirming that the function executes, but on understanding the interface, permission and behavioral constraints that must be satisfied after registration.

### Preparation

Read the complete `aiToolFunc` definition in [16.2]({{ '/en/office-kernel/part15-agent-tools.html#ch-16-2' | relative_url }}), paying particular attention to the semantic difference between `ReadOnly` and `ReadPath`.

### Procedure

**1. Define the tool** (the structure is an `aiToolFunc`):

```go
{
    Name:        "lab_demo_count_paragraphs",
    Description: "Counts paragraphs in the current document. Use only for count questions such as 'How many paragraphs are there?'; do not use it to read body text.",
    Properties:  map[string]aiToolParam{},
    Required:    nil,
    ReadOnly:    true,     // Reading does not require edit permission.
    ReadPath:    false,    // No path argument; this tool never reads by path.
    Run: func(env *aiToolEnv, args json.RawMessage) aiToolOutcome {
        // 1. Unknown fields are hard errors (use DisallowUnknownFields).
        // 2. An error must state facts, not prescribe the next action.
        return aiToolOutcome{Result: fmt.Sprintf("The current document contains %d paragraphs", n)}
    },
}
```

**2. Register the tool and run the test:**

```powershell
go test ./cmd -run TestAIToolRegistryShape -count=1
```

### Verification Criteria: An Expected Test Failure

The registry contains a structural test that checks the number of registered tools (currently 137). After adding a tool, the count assertion should fail and indicate that the relevant contracts and test expectations need to be reviewed and updated.

This demonstrates the role of tests as design documentation. The count assertion does not exist merely to freeze the number. The tool list directly affects the operations available to the model and its tool-selection results. A new tool should be evaluated explicitly, and relevant constraints should be updated.

Also check the tests corresponding to the following constraints:

| Check | Contract |
|---|---|
| Count assertion | The size of the tool registry has been explicitly reviewed |
| Allowlisted names exist | Tools retained for cross-format use must exist; renaming a tool must not leave stale entries |
| `ReadPath` ⇒ `ReadOnly` | A path-reading tool must remain read-only |
| Dangerous-tool exclusion | `aiToolSpecsDropDanger` removes dangerous tools from the default registry |
| Description is non-empty and within length limits | Tool descriptions are part of the model input and must be valid |

### Advanced L4 Exercises

1. **Set `ReadPath` to `true` while leaving `ReadOnly` as `false`.**

   Run the tests and record the failing test and error message. This constraint must be verified by automated tests, not only by a code comment.

2. **Intentionally add “Use list_directory to find files” to the tool's `Description`.**

   Then analyze why this is a **tool-design defect**, not merely a wording problem.

   See the “error-message rule” in [16.1]({{ '/en/office-kernel/part15-agent-tools.html#ch-16-1' | relative_url }}).

3. **Write a simulated model to verify the idle-loop circuit breaker:** make it return the same tool call for three consecutive rounds.

   Check that the loop stops on the third round and produces a `Stop` result that can be understood by the user. Use the injectable `aiToolModelCaller`; there is no need to start a mock gateway.

### Notes

| Problem | Symptom or cause |
|---|---|
| Change the count assertion directly to make the test pass | The test adapts passively to implementation changes and no longer checks the tool registry |
| Mark a read-only tool as `ReadOnly=false` | The tool becomes unavailable for read-only documents and cannot perform its intended query |
| Modify the document directly inside `Run` | Violates the responsibility boundary: the tool layer orchestrates calls but does not perform document modification directly, bypassing the established rollback mechanism |
| Tool description is too brief | The model cannot distinguish the tool's purpose accurately, increasing the chance of selecting it incorrectly |
| Return only `Err: "invalid parameters"` | The error lacks a specific reason, so the model may repeatedly try invalid parameters or invoke the tool again |

---

## Further Study and Practice

After completing these exercises, you should be able to:

- **L1:** identify the internal structures of OOXML, ODF and EPUB packages;
- **L2:** use test assertions to verify implementation behavior;
- **L3:** collect runtime event and page-state information through front-end observation;
- **L4:** extend tool capabilities and verify interface contracts and permission constraints through tests.

Further practice should begin with real documents and cover the complete sequence: open, layout, modify content, save and reopen. At each stage, record the input conditions, expected results and actual results, then use the corresponding verification method to locate problems.

> The [Typical Failure Analyses]({{ '/en/office-kernel/postmortems.html' | relative_url }}) also provide nine case studies. Each follows the structure “symptom — initial diagnosis — root cause — verification evidence” and supplements the four exercise groups in this appendix.
