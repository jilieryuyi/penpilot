---
title: "Chapter 18 — Architecture Evolution and Performance Optimization"
sub: "18"
vol: "Volume VI · System Architecture and Performance Optimization"
vol_short: "Volume VI · Architecture and Performance"
order: 17
book: true
lang: en
date: "2026-11-28"
desc: "Examines the evolution of the document-processing engine, changes in runtime environments, large-document processing, incremental layout and performance optimization."
tags: ["Office", "Document Engine", "Architecture", "Performance"]
nav_prev: "/en/office-kernel/part16-sandbox-diff.html"
nav_prev_title: "Chapter 17 — Document Transactions, Diffs and Human–Machine Collaboration"
level: "Advanced"
prereq: "Chapters 11 and 13"
goals:
  - "Analyze the evolution of the system architecture and the reasons for changes at each stage"
  - "Understand streaming strategies and memory controls for large-document processing"
  - "Evaluate optimization results and rollback conditions through reproducible comparative experiments"
---

# Chapter 18 — Architecture Evolution and Performance Optimization

The preceding chapters introduced the principal design and implementation of the system. This chapter examines how the document-processing engine evolved, drawing on code entry points, design comments, performance reports and historical records. It explains the technical problems that motivated each change.

Unlike a static architecture description, an engineering evolution record reveals the context of design decisions, the limitations exposed by previous approaches and the effects of subsequent changes. For example, changes in the runtime environment may require responsibilities to be redistributed among modules; memory peaks during large-document processing may motivate streaming mechanisms; and incremental reflow requires its invalidation conditions and regression tests to be verified.

This chapter draws primarily on six categories of implementation materials and historical records. The code paths in the table identify the relevant implementations. The source files themselves are not bundled with the current book repository, so readers should verify them against the corresponding source-code revision.

| Record | What it documents |
|---|---|
| `examples/wasm/main.go` | WASM example entry point; runtime constraints and responsibility boundaries of the WASM era are discussed in Section 18.1 |
| `cmd/`, `editor/js/canvas-replay.js` | Principal implementation entry points for server-side document processing and browser-side drawing replay |
| `docx_perf_report.md`, `office_perf_report.md`, `xlsx_formula_perf_report.md`, `pdf_perf_report.md` | Four performance-experiment reports, including pprof results and A/B comparisons |
| `ast/dirty.go`, `edit/dirty.go` | The actual invalidation rules for incremental recalculation, including comments that record failure scenarios |
| `capability/format.go` | Compatibility layer recording capability changes across twelve stages: four layout models, four capability tiers and three opening paths |
| `cmd/debug.go`, `cmd/open.go`, `examples/wasm/` | Entry points for successive runtime forms, most of which remain in use; see Section 18.0 |

> **Architecture evolution:** The system's runtime form changed several times, involving browser-side WASM, server-side processing and incremental invalidation management. Each stage addressed a specific runtime constraint or engineering problem. The evolution is discussed in this chapter and in [Core Concept 2]({{ '/en/office-kernel/ch01-format-map.html#ch-2-2' | relative_url }}).

---

## 18.0 Architecture Evolution and Capability Dependencies {#ch-18-0}

> **Related:** [18.1 Runtime Generations](#ch-18-1) · [18.2 Large-Document Processing](#ch-18-2) · [Core Concept 2: Four Layout Models]({{ '/en/office-kernel/ch01-format-map.html#ch-2-2' | relative_url }})

![Figure 18-0]({{ '/office-kernel/assets/fig-18-0-genealogy.svg' | relative_url }})

*Figure 18-0. Fifteen stages in the evolution of system architecture and capabilities.*

### Engineering Problem

The current engine was not designed and completed in a single effort. It evolved as engineering problems were identified and addressed. The fifteen stages can be grouped along **two relatively independent axes**:

- **Capability axis** (format support and operations): DOCX → PDF → XLSX → legacy XLS → write support → editing → AI.
- **Runtime-form axis** (where computation is performed): server-side static rendering → pure front-end JavaScript → WASM → server-side Go with instruction replay → **external-host integration**.

The final stage needs separate explanation. In the first twelve stages, users accessed the kernel through the UI supplied by this project (the desktop shell or `--editor`), or obtained HTML through `--cmd=open`. From Stage 13 onward, the kernel was integrated into external hosts such as DeepSeek Harness and VS Code. The architectural boundary consequently changed: the focus moved from computation and interaction within a single process to the startup, invocation and document-change notification of external processes.

Each architectural change corresponds to an intersection between the two evolution axes. **The availability of a new technology is not, by itself, sufficient reason to change the architecture.** The existing approach must first be shown to be inadequate under a measurable requirement or constraint. The table therefore includes the condition that ended each stage. If the problem and its acceptance criterion cannot be stated clearly, the necessity of the refactoring is difficult to establish.

### Data Structure Design: Fifteen Stages

| # | Stage | Requirement at the time | Criterion that ended the stage | Implementation evidence |
|---|---|---|---|---|
| 1 | Read-only DOCX | Read Word documents and render their pages | Users began asking why PDFs could not be opened | The DOCX row in `capability/format.go` describes a reference engine for flow layout (CE editable model + OOXML write-back) |
| 2 | Add PDF | Fixed-page documents must also be viewable | PDF has no body model, so a page contains no selectable paragraphs | `WorldFixed` and `TierInkAnnotation` in `capability/format.go` |
| 3 | Add XLSX | A spreadsheet is also a document | A grid's “pages” are determined by worksheets and scrolling, not flow pagination | `render/html_export.go:29`: `SinglePage bool // disables virtual scrolling (used by xlsx: tabbed sheet view)` |
| 4 | Add legacy formats (DOC/XLS/PPT) | Too many existing files to support only new formats | A separate engine for every legacy format would make the workload grow with the number of formats | The XLS row in `capability/format.go` states that a legacy workbook is first converted to OOXML and then processed by the XLSX grid engine |
| 5 | Add write capability | Extend from read-only viewing to saving | Reading and writing are bidirectional; some legacy formats cannot be written back directly and must be saved in another format (for example, DOC/PPT/MOBI/CHM to DOCX) | The `Note` field in `capability/format.go` records write-back formats and missing serializers |
| 6 | `--debug` comparison against WPS | “Looks correct” is insufficient; differences must be measurable | No one can explain where a page differs, so rendering fixes depend on visual inspection | Comments in `cmd/debug.go:28`, `wpsCompareSupported`, `wpsXLSXExportRev = "xlsx-snap-v8"` |
| 7 | Server-rendered HTML through `--cmd=open` | Share documents with people who do not install the client | Static HTML is view-only, and converting an entire large document to HTML is slow | `cmd/open.go:19` and 15 files matching `render/html_*.go` |
| 8 | Pure front-end JavaScript parsing | Avoid a server and perform everything in the browser | **Insufficient performance and inconsistent front-end/back-end rendering** | Removed; the absence is verifiable because `ui/package.json` contains no document-format parsing library |
| 9 | WASM | Move the Go kernel into the browser unchanged to avoid two implementations | **Performance remains inadequate** (4 GiB address-space limit, SAB requires COI, no system-font access), and the same protocol still has multiple implementations | `examples/wasm/main.go` (`syscall/js`); runtime constraints summarized in Section 18.1 |
| 10 | `--editor`: server-side Go layout + LDL2 replay | Move computation to the server while retaining browser interaction | — (this runtime form remains in use) | Editor interfaces under `cmd/` and `editor/js/canvas-replay.js` |
| 11 | Complete editing capabilities | Move from “can view” to “can edit” | Four layout models cannot use one capability tier or one toolbar | Four `Tier` values in `capability/capability.go:23` |
| 12 | AI editing (model inside the document UI) | Allow a model to modify documents | A model cannot directly modify files; a tool and receipt layer is required | `cmd/editor_ai_tool_*.go` (143 files, 138 registered tools) and `editor/js/ai-drawer.js` |
| 13 | Add DeepSeek Harness plugin (dsh) | Users may use a different workspace but still need to edit documents through this kernel | The host is a hot-reloaded TypeScript plugin, but the backend is not; process lifecycle management becomes necessary | Four `cmd/dsh_bridge*.go` files, the `--dsh-bridge` flag and `dsh/plugin/` |
| 14 | Add VS Code plugin | Open DOCX files in the IDE and allow Copilot to edit them | DOCX uses `customEditors`, not `TextDocument`; the model cannot see document content on any machine by default | 15 files under `vscode/src/`, `contributes.customEditors` and `languageModelTools` |
| 15 | Add external AI (model inside the host) | Do not require users to install this project's AI drawer just to use another AI | Tool protocol belongs to the **host**; refresh protocol belongs to the **document**. They cannot be merged and require separate contracts | `cmd/editor_ai_tool_bridge.go` (two endpoints + `agent/*` aliases) → `cmd/editor_mutations_watch.go` (third SSE stream) → `editor/js/penpilot-http-host.js::connectMutationsWatch` |

One point differs from a common interpretation: **Stage 4 (legacy formats) was the first instance of architectural reuse, not the first new engine.** DOC, XLS and PPT do not each have their own layout implementation. They are converted to OOXML first and then passed to the newer engine.

This decision avoided the cost of building three additional engines, at the cost of lossy conversion. The loss is explicitly documented:

> The PPT entry states that conversion is lossy: shapes, images, master layouts, animations and notes are not preserved; only slide text and dimensions are transferred.

### Analysis of the Two Front-End Approaches and Their Limitations

The two attempts to move processing into the browser failed for different reasons. Their engineering lessons should be considered separately.

**First attempt: rewrite parsing in pure JavaScript.**

The parser was rewritten in JavaScript. The same `word/document.xml` then had two interpreters: one in Go and one in JavaScript. Both implementations had to be maintained and fixed independently, increasing the risk that their behavior would diverge. Whether rendering differences appeared still depended on their input handling, font environments and drawing rules.

The evidence in the current repository is that `ui/src` contains only 38 files, and `lib/` contains `api.js`, `prefs.js`, `aiModels.js` and `useRecents.js`. There is **no format-parsing implementation**, and `ui/package.json` has no DOCX or PDF parsing dependency.

**Second attempt: use a WASM runtime.**

Instead of rewriting the engine, the Go kernel was compiled to WASM and run in the browser. Logically, there was only one main implementation. However, the approach encountered several constraints (see [18.1](#ch-18-1)):

- A 32-bit address space imposes a **4 GiB limit**, with the practical file-import size constrained to approximately 1 GiB.
- `SharedArrayBuffer` requires cross-origin isolation (COI) headers, which are not always available from the host.
- WASM has **no system-font access**, so font loading requires separate paths.
- The “single implementation” goal was only partially achieved: font parsing was implemented independently in JavaScript (`parseEmbedFonts`) and Go (`File.ensureEmbedFonts`).

The criterion is clear: **WASM solved language duplication but did not solve implementation duplication across runtime locations.** When the same processing logic is maintained in multiple implementations, additional compatibility tests and synchronization mechanisms are required; otherwise, differences can accumulate over time.

**Third attempt: combine server-side computation with instruction replay.**

Rather than changing languages again, the architecture changed the boundary between computation and interaction:

```
Server:  parse → layout → produce LDL2 (display.Op records)
Browser: decode LDL2 → draw to canvas → return hit-test/edit intent
```

“Front-end/back-end consistency” consequently changed from a **code-alignment problem** into a **protocol problem**. LDL2 defines common byte-level semantics for drawing instructions, but different replay backends may still produce different results because of fonts, graphics APIs or device environments. Cross-backend comparison tests remain necessary.

The current server implementation performs document parsing, layout and write-back on the server. The browser receives and replays drawing instructions delivered page by page. The relevant implementation can be examined through the editor interfaces under `cmd/` and `editor/js/canvas-replay.js`.

> DOCX parsing, layout and write-back all run on the server (`penpilot --editor`). The front end replays only the drawing instructions delivered for each page. The front end no longer contains a WASM runtime and no longer unpacks OPC or exports DOCX locally.

#### Cost of the Approach: Multiple Implementations of the Same Protocol

LDL2 now has **four decoders**, including Go-embedded JavaScript, `editor/js/canvas-replay.js` and `htmlViewerJS` embedded in `render/html_viewer_assets.go`.

A single protocol can define a single set of semantics, but it cannot prevent multiple implementations from appearing. The fourth implementation (`htmlViewerJS`) handles an unknown operation name by skipping it, which differs from the behavior of the other three decoders. See the implementation notes in [18.1](#ch-18-1).

A persistent engineering problem follows: **centralizing computation does not prevent protocol implementations from being duplicated across different runtime paths.** The former is an architectural responsibility problem; the latter is a consistency-management problem. They require separate controls.

### Implementation Risks and Verification

| Pitfall | Symptom | Criterion |
|---|---|---|
| Change architecture merely because a new technology is available | The original bottleneck remains | Measure the specific problem before deciding to change |
| Maintain two implementations of the same behavior | Intermittent, difficult-to-reproduce differences | Count the implementations of each protocol (four in this project) |
| Treat “looks correct” as verification | Fixing A breaks B; convergence is impossible | Use a measurable page-by-page comparison baseline (Stage 6) |
| Treat “consistent rendering” as “correct rendering” | Both implementations are wrong in the same way | Compare against another product, such as WPS |
| Change both evolution axes at once | The cause of a regression cannot be isolated | Change capability and runtime form separately |
| Treat remnants of an old generation as active code | A change is made to a retired button | Confirm that the entry point still exists in the routing table |

### Engineering Implementation Analysis

**1. `capability/` records the earlier evolution of capabilities.**

The first eleven stages are condensed into a table in `capability/format.go`, and each field corresponds to one or more stages:

| Field | Stages | Meaning |
|---|---|---|
| Four `World` values (`flow` / `grid` / `canvas` / `fixed`) | 1–4 | Four layout models corresponding to the introduction of four format families |
| Three `Engine` values plus `StaticPreview` | 5–7 | Three opening paths: integrated engine, HTML preview or unsupported |
| Four `Tier` values | 11 | Capability differences are represented as a type |
| `Note` field | All | Records why the original decision was made |

The reason this information must live in a separate package appears in the opening comment:

> The editor has multiple entry points (HTTP `/api/editor/*`, CLI `--editor` and the front-end toolbar). If each independently decides whether a format supports an operation, one will eventually miss a case. The consequence is that **a document that should not be modified may be rewritten**.

This reflects an architectural requirement introduced by Stage 5: read-only capability checks may be performed at different entry points, but write operations require a unified capability decision.

**2. `cmd/debug.go` is the entry point for Stage 6 and remains in use.**

Its comment describes the workflow:

> `cmdDebug` picks a file (if needed), streams WPS and PenPilot page renders to disk, serves comparison HTML over HTTP, and opens the browser after the first page.

Three details show what changed:

1. The `wps/` directory is intentionally retained. WPS COM export is slow but stable for a given input MD5, so the baseline should not be recalculated every time.
2. `wpsCompareSupported` explicitly lists formats without a comparison path (DjVu, CBZ, CBR, EPUB, MOBI, AZW3, EMF and WMF), acknowledging that those formats cannot be verified through this route.
3. `wpsXLSXExportRev = "xlsx-snap-v8"` versions the export semantics because formulas containing `RAND()` produce different values on each COM recalculation and would otherwise cause permanent drift.

This was an important methodological change: **rendering correctness became a regression-testable property rather than a subjective judgment**. The fidelity gates used in later performance experiments—`render_bytes` fixed at 8,527,287 and page count remaining 121—are part of this legacy.

**3. `cmd/open.go` and 15 `render/html_*.go` files implement Stage 7 and remain active.**

The `cmdOpen` comment explains the workflow: convert `--input` to HTML under `.cache/<md5>`, write pages to disk incrementally, start an HTTP server and open the browser as soon as the first page is ready.

This implementation has not been retired. It remains as a compatibility fallback:

- The `Open` comment in `cmd/cli.go` states that formats with an integrated engine open directly in the editor, while other formats fall back to HTML preview (equivalent to `--cmd=open`).
- The comment at `render/device_htmlcanvas.go:71` describes it as “the unified HTML export backend for all formats (docx/pdf/pptx/…).”
- This rendering model (Model B: draw through Canvas and perform geometric hit testing rather than using DOM text) remains a dedicated path for copying from formats such as PDF that lack a structured body model.

Architecture evolution is therefore not a simple replacement process. It produces a layered compatibility structure in which implementations from different generations may continue to serve specific read-only format paths. Before deleting old code, verify that it is not still the only processing path for a particular format.

**4. Remnants of the two abandoned approaches: one was removed entirely; the other remains as an example.**

- **Pure front-end parsing:** `ui/src` contains 38 files, and `lib/` contains API, preferences, AI models, recents and RAG code. There is no OPC unpacking or format parsing. This generation left no implementation remnants; its absence is the evidence.
- **WASM:** `examples/wasm/main.go` remains as a minimal `syscall/js` example (`office "penpilot"` plus `ExportText` and `ExportImages`). It is the example entry point from the period when the entire kernel was compiled to WASM.

The historical status of a deleted implementation cannot be inferred from the current code structure alone. Such conclusions should be supported by both historical records and the current repository: check the design record and verify that the corresponding implementation has actually been removed.

**5. Distribution of work across the current layers.**

| Layer | File count | Current responsibility |
|---|---:|---|
| `cmd/*.go` | **501** | Entry points, engine registration, HTTP layer and AI tools |
| `editor/js/*.js` | **66** | Drawing replay and interaction (`canvas-replay.js` family) |
| `ui/src/**` | **38** | Shell UI: panels, recent files, AI drawer and Markdown rendering |

After fifteen stages, the front end primarily handles the interface, interaction and drawing replay; it no longer parses document formats. The resulting division is: **the front end handles interaction and presentation; the back end handles document parsing, layout and state management.**

> The final three stages (13–15) differ fundamentally from the first twelve. The first twelve changed **how the kernel computes**; the final three changed **who is allowed to invoke it**. This layer is examined separately in [18.8](#ch-18-8).

The following sections examine eight representative problem areas in the evolution: [18.1](#ch-18-1) runtime forms, [18.2](#ch-18-2) large documents, [18.3](#ch-18-3) incremental calculation, [18.4](#ch-18-4) memory, [18.5](#ch-18-5), [18.6](#ch-18-6) and [18.7](#ch-18-7) performance experiments, and [18.8](#ch-18-8) external-host integration.

---

## 18.1 Runtime Architecture Evolution: From WASM to the Server {#ch-18-1}

> **Prerequisite:** [2.2 Four Layout Models]({{ '/en/office-kernel/ch01-format-map.html#ch-2-2' | relative_url }}) · [12.1 Display Lists and Their Instruction Model]({{ '/en/office-kernel/part11-render.html#ch-12-1' | relative_url }})
> **Related:** [14.6 Host Isolation Across Runtime Environments]({{ '/en/office-kernel/part13-methodology.html#ch-14-6' | relative_url }}) · [13.3 Browser-Based Editing Kernel]({{ '/en/office-kernel/part12-edit-product.html#ch-13-3' | relative_url }})

### Engineering Problem

The same Go kernel had to satisfy three conflicting requirements:

1. **Zero installation:** users should be able to open a document without installing anything.
2. **Large files:** a 500-page DOCX or a 30 MB PPTX should be processable.
3. **Editing and saving:** users should not only view documents but also edit them and write changes back to the original format.

The first generation compiled the kernel to WASM and ran it in the browser to meet the zero-installation and local-processing requirements. No installation or server startup was needed, and the file remained on the local machine.

However, this approach could not satisfy the second requirement.

### Data Structure Design: Three Layers and Two Binary Protocols in the WASM Era

The WASM runtime can be understood as three layers:

```
Main thread (UI / canvas-editor)
  · consumes boot/chunk (LDC1 SoA)       ← streams the CE model
  · replays silent LDL2 ink (first screen/viewport) ← drawing instructions
  · manages shared surface height and headers / Transferables
  · FontFace + embedded-font pool (PenPilotFontPool)
        ↕ postMessage / Transferable / SAB
WASM Worker (wasm-import-worker.js)
  · PenPilotZipStream: stages parts and drives feedNeedParts
  · drives Go APIs: parseCommit / parseNext / silentLayout
        ↕ syscall/js · pinned linear-memory buffers
Go WASM (wasm/editor + docx/)
  · OPC lazyPart + streaming body decoder
  · layoutDocument / PageBox / PageToDisplay
```

One principle is explicit:

> The main thread does not run `layoutDocument` or parse `document.xml`. Go inside the Worker is the source of truth for layout and the CE AST. The main thread only ingests data and draws.

Two binary protocols address different data-transfer problems:

| Protocol | Meaning | Payload | Why binary is required |
|---|---|---|---|
| **LDC1** | Layer-Doc-CElement v1 | Streaming chunks of the CE model (SoA arrays) | Sending 200,000 elements as JSON would overwhelm CPU and then memory |
| **LDL2** | Layer-Display v2 | Drawing instructions (`display.Op`) and page boxes | Batch JSON parsing adds main-thread overhead in high-frequency replay |

`SilentWireVersion` in `display/silent_wire.go:132` is the **version gate** for these protocols. It is sent through `/api/editor/info` as `editorDocInfo.WireVersion`. If the front end and back end use different protocol versions, the front end refuses to replay the data, preventing incorrect drawing output.

### Constraint Analysis: Peak-Memory Risks of the WASM Approach

Section 6 of the architecture document contains a table titled “Memory and Ownership Model.” It records risks rather than design advantages:

| Peak-memory risk | Mitigation |
|---|---|
| Three copies: File + ArrayBuffer + WASM | The Blob path must not call `arrayBuffer()` for the entire book in advance |
| 32-bit WASM address space, 4 GiB | Import hard limit of approximately 1 GiB; `GOGC`/`GOMEMLIMIT`; frequent `ReleaseImportBuffers` |
| Silent JSON memory explosion | LDL2 Transferable; evict commands outside the viewport |

The font strategy adds three separate paths:

```
1. Embedded package fonts:
   JS parseEmbedFonts + Go File.ensureEmbedFonts
   — two independent implementations of the same responsibility

2. System fonts:
   Local Font Access → font-parse
   — WASM has no sysfont access

3. Shared fonts:
   PenPilotFontPool SAB (requires COI)
   — main thread and Worker can read the same data, but Go heap still pins
     its own copy
```

These constraints were the principal reasons for moving execution to the server. Each can be mitigated or removed through a different mechanism in a conventional server process:

- **Three copies:** the server can use one `[]byte` or `io.ReaderAt`; see `fileSource` in [2.6]({{ '/en/office-kernel/ch01-format-map.html#ch-2-6' | relative_url }}).
- **4 GiB address-space limit:** a 64-bit process is not subject to this particular limit.
- **No system-font access:** the server can read the system font directories directly.
- **SAB requires COI:** server-side shared memory does not depend on browser cross-origin isolation.
- **Two font parsers:** JavaScript and Go parse embedded fonts independently. If their behavior differs, font metrics and layout positions may diverge. Cross-language consistency therefore requires dedicated comparison tests.

### Implementation Analysis: Protocols and Responsibilities Preserved During Migration

The key distinction is between execution location and processing semantics: **the migration changed where computation ran, not the protocol semantics of its results.**

The current server implementation performs DOCX parsing, layout and write-back on the server. The browser receives and replays drawing instructions delivered page by page. The relevant implementation can be inspected through the editor interfaces under `cmd/` and `editor/js/canvas-replay.js`:

```
/api/editor/pages returns binary LDL2 (display.Op records).
editor/js/canvas-replay.js decodes the records and draws them on Canvas.
```

Comparing the two runtime forms shows that **only the executor changed**:

| Stage | WASM era | Server era | Changed? |
|---|---|---|---|
| Open file | JS Blob → staged in linear memory | Raw bytes through `POST /api/editor/upload` | Yes |
| Unpack ZIP/OPC | Go WASM `PenPilotZipStream` | Go process `zip.NewReader` | Implementation changed; semantics did not |
| Layout | Go WASM Worker | Go process | Only the address space changed |
| **Deliver drawing instructions** | **LDL2** | **LDL2** | **No** |
| Front-end replay | `canvas-replay.js` | `canvas-replay.js` | **No** |
| Fonts | Three paths (SAB sharing) | Direct system-font access + embedded fonts | Two paths removed |

Retaining LDL2 was an explicit architectural decision. It allowed the front-end drawing replay, hit testing and selection logic to remain in place. Most migration work was concentrated in the transport layer and execution entry point.

### Implementation Risks and Verification

| Pitfall | Symptom | Verification |
|---|---|---|
| Change the protocol while changing the executor | Front end replays at incorrect positions without reporting an error | Reject replay when `WireVersion` does not match |
| Migrate only part of the work | Server computes, but front end still computes locally; results diverge | Assert that the front-end build contains no WASM runtime |
| Reuse WASM memory-management assumptions on the server | Manual release logic is carried over unnecessarily or incorrectly | Server memory is managed by Go's GC; do not mechanically retain WASM `Release` calls |
| Assume the server is always faster | Cold start, port allocation and process startup may make small files slower | Use the same-process `--cmd` path for small files |

### Engineering Analysis: Four Independent Decoders for the Same Protocol

LDL2 has **four independent decoders** in the repository. This resulted from the history of different runtime forms and export paths: during the WASM era, `render/`, `display/viewer/` and `editor/js/` each needed replay functionality, while Go-side HTML export later embedded another implementation.

The work plan `openspec/changes/add-editor-pdf-support/tasks.md` records the synchronization requirement:

> There are four implementations of the same source: in addition to the two originally listed, `editor/js/canvas-replay.js` (materialized replay in `--editor` mode) belongs to the same implementation scope and must be synchronized. The fourth implementation, `htmlViewerJS` in `render/html_viewer_assets.go`, is embedded as a Go raw string and has a different structure. It skips unknown operation names, so it is maintained separately according to that file's existing comments.

Two lessons follow:

**1. Count protocol consumers, not filenames.** The JavaScript in `html_viewer_assets.go` is a Go raw string; the filename does not mention replay.

**2. The fourth decoder's behavior for unknown operations is intentionally different.** It serves static HTML exports for existing artifacts, where skipping an unknown operation is preferable to failing the entire page. **A shared implementation origin does not require identical runtime behavior in every context.** Merging all four decoders would require one implementation to support the different error-handling requirements of static HTML and interactive editing.

---

## 18.2 Segmented Parsing and Progressive Layout for Large Documents {#ch-18-2}

> **Prerequisite:** [18.1](#ch-18-1) · [11.13 Layout-Engine Performance Optimization]({{ '/en/office-kernel/part10-layout.html#ch-11-13' | relative_url }})
> **Related:** [4.2 DOCX Body Stream]({{ '/en/office-kernel/part03-ooxml.html#ch-4-2' | relative_url }}) · [Case 1]({{ '/office-kernel/postmortems.html#pm-1' | relative_url }})

![Figure 18-2]({{ '/office-kernel/assets/fig-18-2-three-stage-pipeline.svg' | relative_url }})

*Figure 18-2. The three-stage pipeline is a loop rather than a waterfall: every layout window may request another pass through `NeedParts`.*

### Engineering Problem

Consider a 121-page DOCX file of 2.6 MB, with a `word/document.xml` part of 2.86 MB. If the system first parses the entire part into a DOM, converts it into an AST, lays out the complete document and then generates drawing instructions for every page, the whole pipeline becomes a serial wait. The user sees a blank page until all stages have completed.

The performance cliff observed in testing was not simply a gradual increase in execution time: **documents with fewer than approximately 200,000 characters were processed normally, while larger documents could become unresponsive for an extended period**; see [11.13]({{ '/en/office-kernel/part10-layout.html#ch-11-13' | relative_url }}). The cause may not be algorithmic complexity alone. A processing stage may require the entire input to remain in memory at once.

### Data Structure Design: Five Independent User-Experience Constraints

The runtime requirements can be expressed as five independently verifiable goals:

| Goal | Strategy |
|---|---|
| **Fast first screen** | After parsing, immediately run `layoutDocument` for the first window and emit silent display data; do not wait for the complete IElement model |
| **Controlled peak memory** | Keep the complete ZIP package in a JS `File`/`Blob`; WASM must not call full-book `parseBegin` (except for OLE2) |
| **Accurate scroll height** | Accumulate only the heights of completed `PageBox` pages; never estimate blank placeholder pages from content density |
| **On-demand media** | Read only the ZIP central directory at open time; call `NeedParts` for `word/media/*` only when an `a:blip` is reached |
| **Fonts must not block the first screen** | Extract only the embedded `fontTable` at open time; load system fonts lazily; a full-document font-list walk must not block silent layout |

Each goal has its own observable metric:

```
Fast first screen          → time_to_first_ink
Controlled memory          → peak_live_mb
Accurate scroll height     → scrollHeight agrees with the total height of completed pages
On-demand media            → open time is independent of total media bytes
Non-blocking font loading  → open time with no embedded fonts is approximately
                              equal to open time with embedded fonts
```

This is also a basic requirement of [14.3, Performance Benchmarks]({{ '/en/office-kernel/part13-methodology.html#ch-14-3' | relative_url }}): **define separate observable metrics for separate goals rather than evaluating them with one shared measure.**

### Implementation Flow: Three Stages with Explicit Constraints

```
1. Open:
   Extract fontTable and odttf → FontFace.
   Do not scan all document characters.

2. First window:
   layoutDocument (pages 0..k) → LDL2.
   Do not wait for the complete AST.

3. Progressive height:
   parseNext loop → update the surface height from completed pages.
   Interleave NeedParts requests as required.
```

The third stage produces **two distinct types of output**:

```
With drawing data (first window / viewport pages):
    applySilentLayout / mergeSilentDisplay

Height-only progress (partial result without display data):
    update the surface height only;
    do not call ensureSilentFirstPaint again,
    or page 1 will be drawn repeatedly.
```

A critical constraint is **never to estimate the height of pages that have not yet been laid out**. A blank placeholder page is produced when the system estimates a total height from content density—for example, dividing total character count by average characters per page—to make the scroll bar appear to represent 500 pages. When the user scrolls to page 300, the page is blank because it has never been laid out.

The alternative is to accumulate the height of completed pages only. As additional pages finish layout, the scrollable region grows accordingly. This prioritizes consistency between page content and scroll position and avoids presenting blank regions for pages whose content has not yet been generated.

### Implementation Risks and Verification

| Pitfall | Symptom | Verification |
|---|---|---|
| Estimate page heights to fill the scroll surface | User scrolls to a blank page; hit-test positions are incorrect | Accumulate height only from completed `PageBox` values |
| Redraw content during height-only progress | Page 1 is repeatedly redrawn and CPU usage increases | The height-only path must not call `ensureSilentFirstPaint` |
| Inflate all media on open | A 30 MB PPTX opens much more slowly | Read only the central directory at open time |
| Scan the entire document for fonts during open | First screen stalls on large books | Extract only `fontTable`; load system fonts lazily |
| Progressive layout does not yield to scrolling | User scrolls while layout continues processing page 400 | Use `silent-priority` and `layoutInterrupt` |

### Engineering Analysis: On-Demand Loading Driven by `NeedParts`

On-demand media loading is not a one-time query. It is a loop driven by `NeedParts`:

```
silentLayout(0..1) → { NeedParts? }
                       ├─ Yes → feedNeedParts (read media through Blob.slice) → silentLayout again
                       └─ No  → postMessage silent-layout (LDL2 Transferable) → parseNext loop
```

The loop is necessary because the system can identify which media resources a page references only after that page has been laid out. Determining which page owns an image anchor in advance would require knowing the pagination position, which is itself the result of layout.

This corresponds to the multi-pass principle for floating objects in [11.7]({{ '/en/office-kernel/part10-layout.html#ch-11-7' | relative_url }}): **the layout process may generate new input requirements as it proceeds, so all resource reads cannot be scheduled before layout begins.**

The cost is that the open process may continue while the user scrolls. Entering a new page region may trigger another `feedNeedParts` request. Text may therefore appear before its images. This is a visible latency introduced by the on-demand loading strategy.

