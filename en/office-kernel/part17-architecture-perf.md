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
nav_next: "/en/office-kernel/appendix.html"
nav_next_title: "Appendices A–F — Terminology, Specifications and Technical Index"
level: "Advanced"
prereq: "Chapters 11 and 13"
goals:
  - "Analyze the evolution of the system architecture and the reasons for changes at each stage"
  - "Understand streaming strategies and memory controls for large-document processing"
  - "Evaluate optimization results and rollback conditions through reproducible comparative experiments"
---

# Chapter 18 — Architecture Evolution and Performance Optimization

The preceding chapters introduced the principal design and implementation of the system. This chapter examines how the document-processing engine evolved, drawing on code entry points, design comments, performance reports and historical records. It explains the technical problems that motivated each change.

> **Source-evidence scope:** The `cmd/`, `ui/src/` and `editor/js/` paths, file counts and line numbers cited in this chapter come from the companion document-engine source repository, not this manuscript repository. The manuscript repository does not include that source snapshot, and this chapter does not yet pin its repository URL or commit SHA. Readers therefore cannot independently verify those paths, counts or implementation-status claims from this manuscript alone. Before publication, provide the source-repository link, a fixed commit and the verification date; until then, treat these details as project records supplied by the author.

Unlike a static architecture description, an engineering evolution record reveals the context of design decisions, the limitations exposed by previous approaches and the effects of subsequent changes. For example, changes in the runtime environment may require responsibilities to be redistributed among modules; memory peaks during large-document processing may motivate streaming mechanisms; and incremental reflow requires its invalidation conditions and regression tests to be verified.

This chapter draws primarily on six categories of implementation materials and historical records. The code paths in the table identify the relevant implementations. The source files themselves are not bundled with the current book repository, so readers should verify them against the corresponding source-code revision.

> **Evidence boundary:** The four performance reports listed below are not included in this book repository. The figures in Sections 18.4–18.7 are transcribed historical measurements; this edition does not provide enough material to reproduce them independently. Until the reports, sample identities, environment details and raw measurements are archived at a stable location, treat these figures as historical observations requiring external evidence, not as benchmark results with a complete evidence chain supplied by this book.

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

![Figure 18-0]({{ '/en/office-kernel/assets/fig-18-0-genealogy.svg' | relative_url }})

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

In the source snapshot cited by this chapter, `ui/src` contains only 38 files, and `lib/` contains `api.js`, `prefs.js`, `aiModels.js` and `useRecents.js`. There is **no format-parsing implementation**, and `ui/package.json` has no DOCX or PDF parsing dependency.

**Second attempt: use a WASM runtime.**

Instead of rewriting the engine, the Go kernel was compiled to WASM and run in the browser. Logically, there was only one main implementation. However, the approach encountered several constraints (see [18.1](#ch-18-1)):

- A 32-bit linear address space has a theoretical **4 GiB ceiling**, but usable memory depends on the runtime and host. In the project's historical target environment, practical file imports were limited to approximately 1 GiB; this is an implementation observation, not a general WebAssembly file-size limit.
- `SharedArrayBuffer` requires cross-origin isolation (COI) headers, which are not always available from the host.
- The WASM runtime itself does not provide direct access to the host operating system's font filesystem. A browser host can still expose available fonts through CSS and Canvas APIs, but font enumeration, file loading and embedded-font handling require separate mechanisms.
- The “single implementation” goal was only partially achieved: font parsing was implemented independently in JavaScript (`parseEmbedFonts`) and Go (`File.ensureEmbedFonts`).

The criterion is clear: **WASM solved language duplication but did not solve implementation duplication across runtime locations.** When the same processing logic is maintained in multiple implementations, additional compatibility tests and synchronization mechanisms are required; otherwise, differences can accumulate over time.

**Third attempt: combine server-side computation with instruction replay.**

Rather than changing languages again, the architecture changed the boundary between computation and interaction:

```
Server:  parse → layout → produce LDL2 (display.Op records)
Browser: decode LDL2 → draw to canvas → return hit-test/edit intent
```

“Front-end/back-end consistency” consequently changed from a **code-alignment problem** into a **protocol problem**. LDL2 defines common byte-level semantics for drawing instructions, but different replay backends may still produce different results because of fonts, graphics APIs or device environments. Cross-backend comparison tests remain necessary.

The server implementation in the cited source snapshot performs document parsing, layout and write-back on the server. The browser receives and replays drawing instructions delivered page by page. The relevant implementation can be examined through the editor interfaces under `cmd/` and `editor/js/canvas-replay.js`.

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

The historical status of a deleted implementation cannot be inferred from the cited source snapshot alone. Such conclusions should be supported by both historical records and the cited source snapshot: check the design record and verify that the corresponding implementation has actually been removed.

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

LDL2 has **four independent decoders** in the associated source repository. This resulted from the history of different runtime forms and export paths: during the WASM era, `render/`, `display/viewer/` and `editor/js/` each needed replay functionality, while Go-side HTML export later embedded another implementation.

The work plan `openspec/changes/add-editor-pdf-support/tasks.md` records the synchronization requirement:

> There are four implementations of the same source: in addition to the two originally listed, `editor/js/canvas-replay.js` (materialized replay in `--editor` mode) belongs to the same implementation scope and must be synchronized. The fourth implementation, `htmlViewerJS` in `render/html_viewer_assets.go`, is embedded as a Go raw string and has a different structure. It skips unknown operation names, so it is maintained separately according to that file's existing comments.

Two lessons follow:

**1. Count protocol consumers, not filenames.** The JavaScript in `html_viewer_assets.go` is a Go raw string; the filename does not mention replay.

**2. The fourth decoder's behavior for unknown operations is intentionally different.** It serves static HTML exports for existing artifacts, where skipping an unknown operation is preferable to failing the entire page. **A shared implementation origin does not require identical runtime behavior in every context.** Merging all four decoders would require one implementation to support the different error-handling requirements of static HTML and interactive editing.

---

## 18.2 Segmented Parsing and Progressive Layout for Large Documents {#ch-18-2}

> **Prerequisite:** [18.1](#ch-18-1) · [11.13 Layout-Engine Performance Optimization]({{ '/en/office-kernel/part10-layout.html#ch-11-13' | relative_url }})
> **Related:** [4.2 DOCX Body Stream]({{ '/en/office-kernel/part03-ooxml.html#ch-4-2' | relative_url }}) · [Case 1]({{ '/en/office-kernel/postmortems.html#pm-1' | relative_url }})

![Figure 18-2]({{ '/en/office-kernel/assets/fig-18-2-three-stage-pipeline.svg' | relative_url }})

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

## 18.3 Incremental Recalculation and Dirty-Region Propagation {#ch-18-3}

> **Prerequisite:** [11.11 Incremental Layout]({{ '/en/office-kernel/part10-layout.html#ch-11-11' | relative_url }}) · [13.1 Structured Editing Model]({{ '/en/office-kernel/part12-edit-product.html#ch-13-1' | relative_url }})
> **Related:** [17.1 Transaction Boundaries]({{ '/en/office-kernel/part16-sandbox-diff.html#ch-17-1' | relative_url }}) · [Case 2]({{ '/en/office-kernel/postmortems.html#pm-2' | relative_url }})

### Engineering Problem

The layout engine must determine which pages need to be recalculated after an editing operation. Recalculating the entire document after every modification is safe but expensive. Recalculating too small a region may leave later pages displaying stale content.

The implementation therefore records the **origin and granularity of invalidation**. The invalidation state is attached to the AST and propagated from the editing operation to the layout layer.

### Data Structure: Dirty State

```go
// ast/dirty.go
type NodeID uint64

type DirtyKind int
const (
    DirtyNone DirtyKind = iota
    DirtyParagraph
    DirtyTable
    DirtyBody
)

type DirtyState struct {
    Rev       int64
    Kind      DirtyKind
    BlockPath []int   // body block path; empty means whole body
}
```

The three fields have separate responsibilities:

| Field | Purpose | Consequence if omitted |
|---|---|---|
| `Rev` | Monotonically increasing revision number | The front end cannot tell whether a page is current or stale |
| `Kind` | Granularity of invalidation | Changing one character's bold style may trigger full-document reflow |
| `BlockPath` | Origin of invalidation | Reflow can start only from the first block |

Before editing, `PrepareEdit` assigns stable `NodeID` values to top-level blocks (the code comment describes the relationship as “Layer 3 ↔ Layer 4”). A `[]int` path is positional: after an insertion or deletion, the same index may refer to a different block. Stable node identity is needed to avoid treating an array index as a persistent identity.

### Implementation: The `DirtyImpactOf` Dispatch Table

The invalidation rules are implemented in `edit/dirty.go` by `DirtyImpactOf`. Three cases illustrate the decision logic:

```go
case InsertTable:
    // Inserting a table is a block-level operation. All body content
    // after the insertion point must be reflowed because the table's
    // height and its effect on pagination are known only after layout.
    return blockDirty(o.Path, ast.DirtyBody)
```

```go
case *SetTableBlock:
    // A table rewrite may change row/column structure (and character-stream
    // length) or only appearance (column widths, row heights or borders).
    // Both are treated as body-level changes: if table height changes,
    // later blocks must be reflowed. For appearance-only changes, the extra
    // reflow is safer than leaving stale page content on screen.
    return blockDirty(o.Path, ast.DirtyBody)
```

```go
case *ReorderBlocks:
    // The order of the whole body has changed, so reflow from block 0.
    // Use []int{0}, not nil: markDirty treats nil as "no affected block".
    // The result would be no reflow, leaving the old layout visible.
    return DirtyImpact{Path: []int{0}, Kind: ast.DirtyBody}
```

The second example reflects an important risk decision: **the consequences of under-reporting and over-reporting invalidation are asymmetric**.

| Error | Consequence | User-visible effect |
|---|---|---|
| A required reflow is not marked dirty | Old content remains displayed | The edit appears not to have taken effect |
| An unnecessary reflow is marked dirty | Additional pages are recalculated | Slightly slower, but generally correct |

For operations that may change height, the implementation therefore uses `DirtyBody`. This is a deliberate choice based on the asymmetry of error costs.

### Implementation Risks and Verification

| Pitfall | Symptom | Verification |
|---|---|---|
| A default value is also a valid business value | Silent invalidation failure; logs remain green | See the failure chain below |
| Use array indexes as persistent block identities | Dirty region points to the wrong block after insertion | `NodeID` and `PrepareEdit` |
| Mark only the current paragraph dirty | Later pagination becomes misaligned | Propagate `DirtyBody` forward |
| Reflow the body for appearance-only table changes | Some unnecessary work | Deliberate safety trade-off |
| Front end does not compare `Rev` | An old page overwrites a new page | Include `Rev` in the wire data |

### Engineering Analysis: Silent Failure Caused by `nil` and `-1` Defaults

A comment in `edit/dirty.go` records a representative silent invalidation failure:

```go
// Every operation in the table must include both value and pointer forms
// (or use value receivers so callers can pass only values). An operation's
// methods are also in the pointer method set, so both
// ed.Apply(&edit.InsertText{...}) and ed.Apply(edit.InsertText{...})
// are valid, but their runtime types differ. If one form is missing,
// execution falls through to default: Path is nil, Editor.markDirty
// silently does not advance dirtyFrom, the upper layer receives -1
// ("no page affected"), and the text changes without a page refresh.
// This was observed when cmd passed &edit.InsertText{}: dirtyFrom
// remained -1 during ordinary typing.
```

The failure chain is:

```
One operation type is missing
  → default branch
  → Path = nil
  → markDirty treats it as "no affected block"
  → dirtyFrom = -1
  → -1 means "no page affected"
  → no page is fetched again
  → the front end continues to display stale content
```

Every individual step can satisfy its local type or interface contract:

- `nil` is a valid slice value.
- `-1` is a valid sentinel.
- The `default` branch is a valid control-flow path.
- Returning HTTP 200 is valid.

**No explicit error is raised because each layer follows its own local contract. The defect arises because different layers interpret the default values inconsistently.** This is a representative Go failure mode when a default value also has a valid business meaning. It has a similar diagnostic characteristic to [Case 2: PDF Text-Extraction Anomaly]({{ '/en/office-kernel/postmortems.html#pm-2' | relative_url }}): the contract definition and the visible failure occur in different layers of the call chain.

Two safeguards are recommended:

1. **Enumerate operation types in tests.** Do not test only a few operations. Use reflection to traverse every implementation of the `Op` interface, including both value and pointer forms, and assert that `DirtyImpactOf` never returns a nil path.
2. **Make nil unreachable.** If `markDirty` receives a nil path, treat it as `DirtyBody` rather than “no impact.” Return to the asymmetric-cost principle: extra reflow costs time; missing reflow produces incorrect output.

---

## 18.4 Memory Optimization: Explaining the Reduction from 505 MB to 261 MB {#ch-18-4}

> **Prerequisite:** [18.2](#ch-18-2) · [14.5 Zero-Copy and Cache Budgets]({{ '/en/office-kernel/part13-methodology.html#ch-14-5' | relative_url }})
> **Related:** [14.3 Performance Benchmarks]({{ '/en/office-kernel/part13-methodology.html#ch-14-3' | relative_url }}) · [4.4 Block-Level Objects]({{ '/en/office-kernel/part03-ooxml.html#ch-4-4' | relative_url }})

### Engineering Problem

The benchmark in `docx_perf_report.md` uses a 121-page GPS thesis in DOCX format:

- File size: 2.66 MB.
- `word/document.xml`: 2.86 MB.
- 121 `w:sectPr` elements.
- 103 `headerReference` and 118 `footerReference` entries.
- 42 media parts.

The number that deserves particular attention is not the page count but the **221 header/footer references**. Headers and footers repeatedly refer to the same images and font metrics, so the same image resources and font measurements may be processed at multiple reference locations.

### Data Structure: Three Caches with Three Different Keys

The report records three caches, each with a different key:

| Cache | Key | Value | Budget |
|---|---|---|---|
| `decodedImageCache` | `document.Image.PartPath` (OPC part path) | `image.Image` (decoded pixels) | `64 << 20` (64 MB LRU) |
| `glyphcache` | Font + size shard | Glyph outlines/bitmaps | Per-font sharded ring FIFO |
| `silentCmdsKeepPages` | Page-number window | Drawing instructions | 8 pages |

```go
// docx/layout_image_cache.go:37
// defaultDecodedImageCacheLimit is the pixel-cache budget for one File.
// docx/layout_image_cache.go:40
const defaultDecodedImageCacheLimit = 64 << 20
```

Why must the key be `PartPath`, not `rId`? **The same `word/media/image2.jpeg` is referenced by 47 header/footer relationships.** If `rId` is used as the key, all 47 relationship IDs may cache identical pixels separately. The cache-hit rate may look high while memory usage grows by a factor of 47.

### Experiment Design: Staged A/B Comparisons and Verification Targets

| Metric | Baseline | opt1 (#1–#3) | opt2 (+#4) | opt3 (+#6) | opt4 (+#7) |
|---|---:|---:|---:|---:|---:|
| `total_alloc_mb` | 505.4 | 310.7 | 293.5 | 278.7 | **261.1** |
| `mallocs` | 3,677,272 | 3,671,263 | 2,916,159 | 2,904,321 | **2,892,651** |
| `peak_mb` | 434 | 312 | 307 | 290 | **273** |
| `pages` | 121 | 121 | 121 | 121 | **121** |

At opt1, `mallocs` remained almost unchanged (3.677M → 3.671M), while allocated bytes fell by 194 MB. This indicates that the first stage mainly reduced **large allocations**, without substantially changing the number of allocated objects.

```go
// docx/image_format.go:17
func imageFormatByContent(data []byte) string
```

The earlier implementation called `image.Decode` to obtain a string such as `"png"` or `"jpeg"`, decoding the entire image into an `image.Image` and then discarding it. Replacing this with `image.DecodeConfig`, which reads the file header only, produced:

```
image.NewYCbCr   317.69 MB → 10.57 MB   (−96.7%)
image.NewNRGBA    44.62 MB → 21.55 MB
```

**Obtaining a format identifier can therefore cause approximately 300 MB of allocations** if the entire image is decoded unnecessarily. Pprof helps locate this overhead, but without benchmark data it is difficult to determine whether resource consumption is abnormal even when functional results are correct.

### Implementation Risks and Verification

| Pitfall | Symptom | Verification |
|---|---|---|
| Use `_ms` as the main measure of gain | 784–1713 ms variation overwhelms the conclusion | Prefer `alloc`, `mallocs`, `peak` and `pages` |
| Use `rId` as the cache key | High hit rate but memory grows many times over | Key by `PartPath` |
| Cache has no upper bound | Memory grows as the user turns pages | `64 << 20` + LRU |
| Do not verify page count after optimization | A missing page appears as a performance gain | Keep `pages = 121` as a gate |
| Measure only average allocation | Peak usage is hidden | 5 ms sampling + atomic CAS for peak |

### Engineering Analysis: Remaining Memory Costs and Rejected Alternatives

Section 6 of the report explicitly lists the remaining major memory costs that are difficult to reduce through the current optimization strategy:

| Remaining cost | Share | Nature |
|---|---:|---|
| DOM created by `document.LoadXml` | ~24.3% | **Architectural:** streaming requires a change to AST construction, not a micro-optimization |
| Process-level font-file reads | ~9.5% | One-time cost; negligible when amortized |
| Layout and drawing themselves | Remaining major share | Outside the scope of this change |

The report also rejects an apparently attractive alternative:

> Memory-mapping font files could reduce heap allocation by 82.8 MB, but the benefit-to-risk ratio is not worthwhile.

Although mmap could reduce approximately 82.8 MB of heap allocation, the approach introduces constraints involving lifecycle management, cross-platform compatibility and long-lived font caches. **Performance gains must therefore be evaluated together with implementation complexity and runtime risk.**

A footnote under opt2 records another rollback:

> **The header/footer block cache in optimization #5 was implemented and later reverted**, so opt2 = 292.4 / 289.6 / …

The report does not provide a further explanation for the rollback, so no technical defect should be inferred from it. The record does show why performance experiments should preserve results for rejected or reverted approaches, preventing the same experiment from being repeated without new evidence.

## 18.5 Anomalous Baselines and Comparative Analysis in PPTX Performance Tests {#ch-18-5}

> **Prerequisite:** [18.4](#ch-18-4) · [12.1 Display Lists]({{ '/en/office-kernel/part11-render.html#ch-12-1' | relative_url }})
> **Related:** [4.7 Drawing Objects and Charts]({{ '/en/office-kernel/part03-ooxml.html#ch-4-7' | relative_url }}) · [14.3 Benchmarks]({{ '/en/office-kernel/part13-methodology.html#ch-14-3' | relative_url }})

### Engineering Problem

The first conclusion in `office_perf_report.md` is that the performance problem in these formats was not simply insufficient processing speed:

> **The baselines for `pptx` and `ppt` were pathological, not merely slow.**

This finding indicates that performance analysis should not immediately proceed to local hot-spot optimization. The usual process is “locate hot spots → implement micro-optimizations → measure the gain.” In this case, however, the principal overhead came from **incorrect behavior**. The incorrect behavior had to be fixed before the remaining performance could be evaluated.

### Data Structure: Measurements from the Anomalous Baseline

| Package | Sample | Input bytes | Baseline wall time | Baseline allocation |
|---|---|---:|---:|---:|
| `pptx` | `.ppsx` | 27,324,659 | 29,979 ms | 1,331 MB |
| `ppt` | `.ppt` | 25,340,416 | 534 ms | 1,473.8 MB |
| `xls` | `.xls` | 2,889,728 | 2,824.1 ms | 81.9 MB |
| `doc` | `.doc` | 3,140,389 | 1,266.8 ms | 373.9 MB |

Consider the `ppt` row: **a 25 MB input causes 1.47 GB of allocations**—approximately 58 times the input size. This ratio can be used as an anomaly signal. Allocation ratios vary substantially with file format, parser strategy, retained object model, decompression and decoding work. The current manuscript does not provide a cross-format sample set, so it cannot establish a general allocation range for DOM/AST parsers. The approximately 58× ratio in this sample is an investigation clue, not a universal threshold.

### Implementation Analysis: Two Amplifiers

**1. PPT: allocating a byte buffer using an incorrect length**

> The PPT path allocates a **1.44 GB oversized buffer** for a 25 MB file.

The root cause is an incorrect calculation in the container-record layer of how many bytes should be read. The key distinction is between the allocated length and the actual number of bytes read: `make` allocates and zeroes memory for the requested length immediately, even if only a small amount of data is read afterward. The allocation cost is therefore determined by the incorrect length field, not by the amount of data actually consumed.

**2. PPTX: decoding and re-encoding every image**

Pprof evidence (`build/zz_perf/pptx_prof1/`):

| Symbol | Cumulative allocation/time | Interpretation |
|---|---:|---|
| `image/png.(*Encoder).Encode` | **1,383.19 MB** | Re-encodes every image as PNG |
| `image/png.Decode` | 889.09 MB | Full image decoding |
| `image.NewNRGBA` | 820.62 MB | Decoded pixel buffers |
| `image/jpeg.Decode` | 389.84 MB | Full image decoding |
| `base64.EncodeToString` | 511.28 MB | Data URL generation |
| `flate.findMatch` | 12.53 s | PNG compression time |

Call chain: `display.EncodeAssetImage` ← `AddImageOpts` ← `AddImage` ← `pptx.slidePageToEditorDisplay` (cumulative 27.47 s).

The report summarizes the cause as follows:

> The image's only consumer is the browser display, but the server performs the complete `Decode → resample → png.Encode → base64` pipeline.

In this sample, 15 pages and 56 images caused approximately 1.3 GB of allocations. This was not merely an image-processing speed problem: the server performed decoding, resampling, PNG encoding and Base64 conversion that were not necessary for browser display. The browser could have decoded the JPEG directly. Repeated conversion increased data size and CPU cost and could also introduce image-quality loss.

### Implementation Risks and Verification

| Pitfall | Symptom | Verification |
|---|---|---|
| `alloc / input size > 20` | A triage clue from this project's sample, not a universal threshold | Assess it alongside format structure, sample size and allocation profiles |
| Allocation remains at a constant large scale regardless of input | A length field may be used incorrectly | Dump and inspect that field |
| Force all images through one encoding path | Images are transcoded unnecessarily | Permit original-byte pass-through |
| Optimize without checking for pathological behavior | Parameters are tuned around a bug | Ask whether the measured number is plausible |

### Engineering Analysis: Original-Image Pass-Through and Fallback Paths

The fix was not to “remove image processing,” but to **split the processing path**:

```go
// pptx/render_layout.go
type slideMediaImage struct {
    lazy *base.LazyImage
    raw  []byte
}
```

```go
// pptx/editor_display.go
func slideEditorImageRef(ab *display.AssetBuilder, img image.Image) string {
    if mi, ok := img.(*slideMediaImage); ok {
        if mime, raw, ok2 := display.PassthroughEncoded(mi.raw); ok2 {
            if ref := ab.AddEncoded(mime, raw); ref != "" { return ref }
        }
    }
    return ab.AddImage(img)
}
```

The check in `display.PassthroughEncoded` (`display/assets.go:204`) asks whether the bytes are already in an image format that the browser can display directly. If so, the original bytes are registered as an asset; otherwise, the normal encoding path is used.

The report identifies **three categories that must use the fallback path**:

> Rasterized chart output, rasterized EMF/WMF/SVG output, and extremely large images exceeding the absolute pixel limit must fall back to normal encoding.

Original-byte pass-through is therefore a conditional bypass, not an unconditional removal of image processing. These three categories are cases in which the source bytes are not directly usable by the browser: charts must first be rendered from vector instructions, metafiles must be rasterized on the Go side, and extremely large images must be dimension-limited.

The measured results were:

| Metric | Baseline | Final | Change |
|---|---:|---:|---|
| `wall_ms` | 29,979 | **247** | −99.2% (≈121×) |
| `total_alloc_mb` | 1,331 | **92.8** | −93.0% |
| `mallocs` | 25,245,275 | **189,690** | −99.2% |
| `num_gc` | 10 | 0.5 | — |

> The final `num_gc` value of 0.5 cannot be a count from a single run. The original report is not archived with the manuscript, so it is not possible to establish whether this is a multi-run mean or another aggregate. It is retained as a historical transcription and is not interpreted further.

**The approximately 121-fold improvement primarily came from correcting an existing logic error, not from ordinary local tuning.** The report explicitly makes this distinction in its first conclusion, so that gains from fixing incorrect behavior are not mistaken for routine optimization gains.

The third example from the same report is `xls`: **a 28-fold speedup with only a 6.2% reduction in allocations**.

> The 28-fold XLS improvement is an architectural gain: three `binary.Read` calls plus one `*bytes.Reader` per record (approximately 300,000 small objects) were replaced with one 256 KB `bufio` layer and an embedded `bytes.Reader`. Allocations changed only slightly (81.9 → 76.8 MB, because they were already relatively low), while CPU time fell by 96%.

The three sources of performance gain should therefore be distinguished:

| Category | Allocation | Time | Example |
|---|---|---|---|
| Correcting pathological behavior | Large reduction | Large reduction | Oversized 1.44 GB PPT buffer |
| Removing unnecessary conversions | Large reduction | Large reduction | PPTX image transcoding |
| Architectural change (fewer objects/system calls) | Small reduction | Large reduction | XLS `bufio` path |

If these gains are combined into a single performance-improvement figure, it becomes difficult to determine whether the next priority should be a logic defect, data-conversion overhead or architectural cost.

---

## 18.6 Comparative Performance Experiments for the XLSX Formula Engine {#ch-18-6}

> **Prerequisite:** [4.6 Styles and Formulas]({{ '/en/office-kernel/part03-ooxml.html#ch-4-6' | relative_url }}) · [18.5](#ch-18-5)
> **Related:** [14.3 Performance Benchmarks]({{ '/en/office-kernel/part13-methodology.html#ch-14-3' | relative_url }})

### Engineering Problem

`xlsx_formula_perf_report.md` records a problem whose repair cost was relatively low but whose performance impact was substantial:

```
range      (=SUM($A$1:$A$2000))       → 1,162.7 ms / 818.35 MB
rangesheet (=SUM(Data!$A$1:$A$2000))  →    17.35 ms /   4.14 MB
                                         approximately 67.0× by the displayed wall-time values / 198× by allocation; the manuscript's 8.8× figure conflicts with this calculation and requires verification against the original report
```

**The same code, the same probe and the same range differ only by the worksheet prefix `Data!`.**

The worksheet-qualified range uses an index cache; the local range rescans from the beginning on every evaluation. The report classifies this as a **structural problem, not a gap that micro-optimizations can close**.

### Data Structure: Turning the Performance Gap into a Regression Metric

The issue was discovered and kept fixed through a **control workload**:

| Workload | Shape | Purpose |
|---|---|---|
| `range` | 500 cells containing `=SUM($A$1:$A$2000)` | Local range (slow path) |
| `rangesheet` | 500 cells containing `=SUM(Data!$A$1:$A$2000)` | Worksheet-qualified range (fast path) |

The report puts the purpose directly in the probe source comment:

> **Purpose of `rangesheet`:** it is the control group for `range`. The only difference is that the formula text includes `Data!`. The difference between the two workloads represents the **upper bound of the benefit** that could be obtained by caching local ranges as well. This comment is in the probe source to prevent later developers from deleting the control.

This paired experiment turns a performance hypothesis into a measurable baseline. Without a control group, the 1.16-second result for `range` might be mistaken for the inherent cost of summing a formula range, leaving the missing local-range cache undiscovered.

### Implementation Analysis: Seven Optimizations and Their Attributed Effects

| # | Change | Measured effect | Risk |
|---|---|---|---|
| 1 | Promote `operatorPrecedence` / `operatorCalc` to package-level maps | Per-cell arithmetic: −31.5% allocation / −38% allocation count | None (extraction only) |
| 2 | Preallocate stacks in `algorithm` / `eval` | Same workload improvements | None |
| 3 | Short-circuit `hasFloat` by token type | `rangesheet` CPU −14.9% | None |
| 4 | Zero-copy single-argument `formulaSUM` (`refTokens` dual loading) | Main cause of the 97.2% allocation reduction in `rangesheet` | Low |
| 5 | Preallocate `tableCells` | Main cause of the 25.4% allocation reduction in `lookup` | None |
| 6 | Replace `tableRowNumbers` with a bitmap (`[]bool`) | Removes `map[int]struct{}` and `sort.Ints` | Low |
| 7 | Add the `rangesheet` probe tier | Makes the workload contrast a regression-gate metric | None |

The common feature of items 1 and 2 is that maps are moved from function-local scope to package-level variables. Reconstructing a `map[string]int` on every evaluation creates a fixed overhead that is easy to overlook. Even if one operation takes only hundreds of nanoseconds, repeating it 500,000 times can accumulate into hundreds of milliseconds.

### Implementation Risks and Verification

| Pitfall | Symptom | Verification |
|---|---|---|
| No control workload | The slow path is treated as normal | Two workloads with the same shape and one distinguishing suffix |
| Include worksheet construction in the timed region | The benchmark measures XML writing rather than formula evaluation | Use `DisableFormula(true)` during construction |
| Reuse the same `*File` | Later rounds hit caches and become meaningless | Create a new file for every round |
| Use a relative output path | Results are written under the package directory and cannot be found | `*_FOUT` must be an absolute path |
| Inspect only wall time | ±10% noise obscures the result | Prefer allocation and allocation-count metrics |

### Engineering Analysis: Three Measurement Constraints

Section 3.2 of the report summarizes three requirements, each intended to prevent a different source of measurement bias.

**1. Do not time worksheet construction.**

```
DisableFormula(true) → write 2,000 rows → SetDisableFormula(false) → evaluate each cell
```

If formula calculation is not disabled during construction, the measurement includes worksheet XML generation and cannot isolate the performance of the formula engine.

**2. Create a new `*File` for every round.**

`calcResults`, `calculation` and `sheetRefCells` are all **document-level caches**. Reusing the same document object may cause later rounds to hit those caches extensively, making the measurements incomparable.

The corresponding guard is a cross-round `fingerprint` check: if the number of successful results and allocation measurements do not agree, the benchmark fails immediately.

**3. Use allocation as the primary stable metric.**

> In this experiment environment, repeated `alloc` / `mallocs` measurements were relatively stable. For example, three `lookup` runs measured 1740.10 / 1740.11 / 1740.12 MB.

The contrast is clear:

```
alloc   1740.10 / 1740.11 / 1740.12 MB   ← 0.001% variation
wall    1,111.3 / 1,162.7 / 1,177.6 ms   ← 6% variation
```

A general measurement principle follows: **when running performance experiments on a shared machine, measure metric variability before evaluating the gain.** If the variability exceeds the observed improvement, that metric can identify order-of-magnitude anomalies but should not be used as proof that an optimization succeeded.

The report's conclusion for the `range` tier is deliberately conservative:

> For this tier, accept only the “6.9% reduction in mallocs”; **do not claim a time improvement**.

This distinction between evidence and conclusion is central to the credibility of the experiment. A report should not overstate the result simply because one metric shows a large improvement in another workload.

## 18.7 Three Optimization Strategies in PDF Rendering and Their Measured Effects {#ch-18-7}

> **Prerequisite:** [18.5](#ch-18-5) · [12.2 Raster and Vector Backends]({{ '/en/office-kernel/part11-render.html#ch-12-2' | relative_url }})
> **Related:** [6.4 JBIG2 / JPX]({{ '/en/office-kernel/part05-pdf.html#ch-6-4' | relative_url }}) · [14.5 Cache Budgets]({{ '/en/office-kernel/part13-methodology.html#ch-14-5' | relative_url }})

### Engineering Problem

The previous sections examined logic defects such as incorrect length calculations and unnecessary transcoding. The three problems in this section are more subtle: **each implementation was initially intended to reduce overhead, but its actual runtime cost did not match the design expectation**.

- A wrapper type was introduced to avoid one copy, but the downstream path became slower.
- Support for a rare feature caused a full-page bitmap to be allocated on every page.
- A generic interface was used uniformly, resulting in per-pixel calls through `color.Color`.

Each approach had a reasonable initial motivation. The problem was insufficient analysis of downstream execution costs, so local savings did not translate into overall performance gains.

### Data Structure: Baseline Profile of a 178-Page Scanned Document

The sample is `nvshen.pdf`: 1,316,582 bytes, 178 pages, a mixed text/image scanned-document simulation, with all 178 pages rendered to SVG.

| Metric | Before optimization | After optimization | Change |
|---|---:|---:|---:|
| Wall time per round | **34,180.7 ms** | **8,971.7 ms** | −73.8% |
| Cumulative allocation per round | **4,522.0 MB** | **1,344.8 MB** | −70.3% |
| Allocation count per round | **468,270,409** | **3,978,575** | **−99.15%** |
| GC statistic (definition pending) | 350 | 122 (steady state 57–59) | −65% |
| `peak_mb` (reported peak metric; definition pending) | 62.8 MB | 34.2 MB | −45.5% |
| **Post-GC heap usage (report metric)** | **13.96 MB** | **14.17 MB** | **Approximately unchanged** |

The final two metrics should be considered together:

- **Cumulative allocation fell by about 70%, while the post-GC heap figure in the report remained almost unchanged** (13.96 → 14.17 MB). This indicates a change in cumulative allocation behavior, not necessarily in the process's resident footprint. A post-GC heap figure must not be equated with process RSS or operating-system resident memory.
- Of the 468 million allocations before optimization, approximately **100 million were one-time objects created by per-pixel interface boxing**. They did not survive a GC cycle, but each incurred allocation and later collection costs.

The relationship between `mallocs` and post-GC heap usage can help characterize allocation behavior. A very high allocation count alongside a small post-GC heap figure (approximately 468 million allocations and 14 MB in this sample) is consistent with many short-lived objects. These two metrics alone do not identify their source; pprof data and the corresponding code paths are still required.

### Implementation: Staged A/B Tests with Attribution to Symbols

| Stage | Optimizations included | Wall time | Allocation | Allocation count | GC statistic (definition pending) |
|---|---|---:|---:|---:|---:|
| Baseline | — | 34,180.7 ms | 4,522.0 MB | 468,270,409 | 350 |
| A | #1 | 20,897.1 ms | 2,535.3 MB | 104,751,042 | 249 |
| B | #1–#3 | 16,477.5 ms | 2,510.2 MB | 103,800,627 | 170.7 |
| C | #1–#5 | 9,992.7 ms | 2,125.5 MB | 3,030,936 | 143.7 |
| D | #1–#8 | **9,858.9 ms** | **1,325.7 MB** | **3,028,287** | **79.3** |

> **Metric-definition note:** The GC column contains non-integer values such as 170.7, 143.7 and 79.3, which cannot be interpreted as counts from a single run. Because the source report and per-run records are not archived with the manuscript, the aggregation method cannot currently be verified. These figures are retained only as transcribed historical values; no GC-count reduction is inferred from them. The `peak_mb` field is also retained under the report's name because its sampling target and definition require confirmation from the original report. The preceding before/after summary reports 8,971.7 ms / 1,344.8 MB for the optimized result, whereas Stage D in this table reports 9,858.9 ms / 1,325.7 MB. These values do not match. Without the original report and per-run records, it is not possible to determine whether they represent different run batches, aggregation methods or measurement boundaries. The source must be checked before publication, and the two sets must not be presented as the same final result without an explicit explanation.

The change from B to C is particularly important: **wall time fell by 39.4%, allocation by 15.3%, and allocation count by 97.1%**. The time reduction tracks the allocation-count reduction more closely, indicating that interface boxing was a major source of overhead in this stage.

### Implementation Risks and Verification

| Pitfall | Symptom | Verification |
|---|---|---|
| Allocate first and release immediately afterward | Allocation volume is high while resident memory remains low | Inspect when allocations occur, not only total allocation |
| Use a wrapper type to avoid one copy | Downstream processing enters a generic slow path | Check whether the downstream library has a type-specific fast path |
| Use `color.Color` per pixel | Allocation count becomes abnormally high | Look for `convTnoptr` near the top of pprof |
| Evaluate only peak-memory reduction | Peak rises even though execution is faster | Peak memory is a trade-off, not the sole target |
| Test only one round | Pool reuse cannot be observed | Run multiple consecutive rounds and compare from round 2 onward |

### Engineering Analysis: Three Performance Hot Spots

**1. Allocate a 3.41 MB full-page bitmap, then release it immediately**

`render/device_svg.go`'s `BeginPage` unconditionally calls `ensureMirror()`, allocating a full-page `*image.RGBA` (approximately 3.41 MB) for every page. But `SetBackdropEnabled(false)` in `pdf/render_api.go` is called only afterward, immediately releasing the bitmap.

```
image.NewRGBA   606.98 MB (178 pages × 3.41 MB; 28.5% of total allocation)
x/image/draw.ablInterpolator.scale_RGBA_Image_Over   10.01 s cumulative (32.8%)
```

The fix has two steps, and **the second is the key**:

```go
// render/device_svg.go: make allocation lazy; do not allocate when disabled.
if !d.backdropSet || d.backdropOn { ensureMirror() } else { releaseMirror() }
```

```go
// pdf/render_api.go: move the decision before BeginPage (the completion of item #7).
SetBackdropEnabled(pageNeedsBackdrop(...))   // must run before dev.BeginPage(...)
dev.BeginPage(...)
```

This demonstrates that lazy initialization can delay or avoid some allocations, but moving the condition check before the allocation operation is what removes the unnecessary allocation from the execution path. The first change alone (item #1) reduced allocation by 38.9%; adding the second (item #7) produced a further 37.6% reduction.

**2. A wrapper type reduces copying but increases downstream cost**

`render/image_flip.go` originally used a custom `image.Image` wrapper (`flippedImage`) around the source image. Its `At()` method calculated mirrored coordinates without copying the `Pix` data. However, this introduced a new problem:

> `golang.org/x/image/draw`'s `ablInterpolator` uses a type-specialized fast path **only for `*image.RGBA` and `*image.NRGBA`**. Other types fall back to a generic path: per-pixel `At()` calls plus `color.Color` interface boxing.

The implementation intended to avoid one copy but instead introduced an interface call for every pixel sample:

| Symbol | Flat time | Cumulative time |
|---|---:|---:|
| `render.flippedImage.At` | 0.96 s | **6.57 s (21.5%)** |
| `runtime.convTnoptr` (interface boxing) | 0.92 s | **5.10 s (16.7%)** |

The fix was to **remove this optimization** and flip `Pix` directly according to the concrete image type: `flipPix4` handles images with four bytes per pixel, `flipPix1` handles grayscale images, and `flipImageGeneric` provides the general fallback. The result remains a standard `*image.NRGBA`, `*image.RGBA` or `*image.Gray`, allowing `x/image/draw` to use its specialized path again.

The resulting criterion is: **when an optimization changes the data type, inspect whether downstream code has a specialized processing path for that type.** The cost of additional interface dispatch may exceed the benefit of avoiding one memory copy.

**3. Approximately 100 million boxing operations from `At()` and type assertions**

When tinting a 1-bpp mask with a fill color, the original implementation called `src.At(x, y)` for every pixel to obtain a `color.Color`, then performed a type assertion:

```
image.(*NRGBA).At   388 MB allocation, approximately 10% CPU
178 pages × approximately 700,000 pixels ≈ 100 million calls
```

The fix branches on the dynamic type of `src`: read `Pix[off+3]` directly for `*image.NRGBA`, read `Pix[i]` for `*image.Gray`, and retain `At()` for other types. The results were:

- `tintImageMask` cumulative time: **1.91 s → 0.35 s**.
- Allocation count: **103.8 M → 3.03 M (−97.1%)**.

This illustrates a common hidden cost in Go programs: **interface-call and boxing overhead accumulates rapidly inside high-frequency loops**.

### Multi-Round Reuse: Verification Criteria

A single-round test mainly measures the throughput of one execution. **Multiple consecutive rounds are required to evaluate object-pool reuse**:

| Round | Wall time | Allocation | Allocation count | GC | Resident after GC | Peak |
|---|---:|---:|---:|---:|---:|---:|
| 1 | 8,971.7 ms | 1,344.8 MB | 3,978,575 | 122 | 14.0 MB | 34.2 MB |
| 2 | 10,031.0 ms | 1,315.5 MB | 2,553,148 | 57 | 14.1 MB | 54.0 MB |
| 3 | 10,574.0 ms | 1,316.8 MB | 2,553,138 | 59 | 14.3 MB | 55.8 MB |

Three conclusions can be drawn from this table:

1. **Allocation count falls by 35.8% in round 2** (3.98 M → 2.55 M), indicating that `sync.Pool` is effective.
2. **Resident memory after GC remains stable at 14.0–14.3 MB**, with no growth across the three rounds.
3. **The higher peak in round 2 is a trade-off, not necessarily a regression** (34.2 → 54.0 MB, while GC cycles fall from 122 to 57). A less compact heap reduces repeated allocation work. If peak memory must be reduced, adjust `GOGC` or trigger GC every two pages.

Before optimization, the test data did not show effective object reuse: approximately 100 million of the 468 million allocations were one-time objects. Repeating the test simply created the same objects again, leaving no stable set of objects for the pool to reuse.

### Fidelity Gate

All four benchmark groups share the same baseline requirement: **byte-level output must remain unchanged**.

```
render_bytes remains 8,527,287
text_bytes   remains 510
pages        remains 178
```

If any of these three metrics changes after optimization, investigate whether the difference is an expected consequence of the performance improvement or an unintended change in data processing or output.

## 18.8 External Integration of the Document Kernel: dsh, VS Code and AI Tools {#ch-18-8}

> **Related:** [18.0 Architecture Evolution](#ch-18-0) · [18.1 Runtime Generations](#ch-18-1) · [18.3 Incremental Recalculation](#ch-18-3) · [14.6 Host Isolation Across Runtime Environments]({{ '/en/office-kernel/part13-methodology.html#ch-14-6' | relative_url }})
>
> Section 14.6 discusses this boundary in terms of **keyboard shortcuts and event buses**. This section discusses it in terms of **processes and protocols**: one determines who handles a key; the other determines who is responsible for refreshing the document.

### Engineering Problem

The first twelve stages shared one assumption: **the user was using this project's UI**.

Stage 7 (`--cmd=open`) appeared to break that assumption by generating HTML for people who did not install the client. But it delivered a **one-time artifact**: once generated, it was independent of the kernel. Anyone could open it, and subsequent changes did not flow back to the kernel.

From Stage 13 onward, the assumption was genuinely broken: **the kernel runs inside someone else's host, and changes must become visible there immediately**.

Three new roles emerged, each asking a different question:

| Role | Question | Responsible contract | Contract files |
|---|---|---|---|
| Host (dsh / VS Code) | How should I **start** you, and when should I **stop** you? | Process contract | `cmd/dsh_bridge*.go`, `vscode/src/backend.js` |
| Model inside the host | Which tools can I **call**, and what parameters do they accept? | Capability contract | `cmd/editor_ai_tool_bridge.go` |
| The document's own UI | Someone changed my document. **How do I know, and how much should I redraw?** | Consistency contract | `cmd/editor_mutations_watch.go` |

These are the three contracts discussed in this section. The central decision is that **they must remain separate**.

### Data Structure: Three Tables, Three Ownership Boundaries

#### Table 1 — Process Contract

The file header of `cmd/dsh_bridge.go` describes the process chain:

```
DeepSeek Harness (Cordis plugin, TypeScript)
        │  HTTP /v1/* (this mode)
        ▼
  penpilot --dsh-bridge       ← not a separate executable; penpilot itself
        │  ① child: penpilot --no-open   (provides its HTTP interface)
        │  ② child: penpilot --cmd=…     (one-shot export / conversion)
        ▼
   penpilot (AI tools + editor sessions + capability matrix)
```

The file header of `cmd/dsh_bridge_server.go` lists all ten `/v1/*` endpoints:

| Endpoint | Purpose | Why this granularity |
|---|---|---|
| `GET /v1/health` | Service liveness, currently bound document and PenPilot address | A plugin can confirm backend state after reconnecting |
| `POST /v1/open` | Open or switch a document and bind it to the current session | A session must correspond to one document object |
| `GET /v1/session` | Current processing state (`revision` / `pageCount`) | The plugin polls every 1.5 seconds; this is the entry point for obtaining the revision |
| `GET /v1/tools` | Tool list available for this round | Passes through the backend result without additional processing |
| `POST /v1/call` | Execute one tool (which may apply changes immediately) | Shares its implementation with `/api/editor/ai/tool` |
| `POST /v1/export` | One-shot CLI conversion (**child process**) | It may be slow or crash and must not affect the editing session |
| `POST /v1/scan`, `/v1/rag/search`, `/v1/close`, `/v1/shutdown` | Directory scanning, semantic search, release and shutdown | Lifecycle and discovery |

The backend and sidecar report readiness through separate output channels:

| Process | Readiness line | Channel | Location |
|---|---|---|---|
| PenPilot backend | `penpilot:ready {…}` | **stderr** | `cmd/listen.go::editorReadyLine` |
| Sidecar | `dsh-bridge:ready {…}` | **stdout** | `cmd/dsh_bridge.go::readyPrefix` |

The two processes use different channels because **the backend's stdout is used to carry sidecar business data**: `/v1/export` reads the output of one-shot conversions. The readiness message must therefore be written to stderr. The host starts the sidecar directly, so its stdout can carry the readiness message. Sharing a channel could cause business output to interfere with protocol parsing.

#### Table 2 — Capability Contract

The first sentence in the file header of `cmd/editor_ai_tool_bridge.go` states its purpose:

> Expose all 138 AI tools **directly** to callers outside the process (the DeepSeek Harness plugin or any script), without going through a language model.

Two endpoints and one alias are provided:

```
GET  /api/editor/ai/tools?hash=&path=&planning=1   → tools available for this round
POST /api/editor/ai/tool                           → invoke a named tool directly
     aliases /api/editor/agent/{tools,tool}        ← same handler, same semantics
```

The number **138** is the total number of tools registered in the code. The number available for a particular document is dynamically filtered by `aiToolPrepareTools`, based on whether the document is editable, its format and the planning state. A DOCX session generally exposes fewer than 138 tools. The tool list must be generated by the server from the current session state; it must not be maintained as a fixed list in the host. The reasons are discussed below.

#### Table 3 — Consistency Contract

The `editorMutationFrame` structure in `cmd/editor_mutations_watch.go` contains seven fields. Each describes a different scope of document change and the corresponding UI update behavior:

| Field | Semantics | How the receiver uses it |
|---|---|---|
| `revision` | Session revision after the change (monotonically increasing) | **Deduplication:** compare against the receiver's own record |
| `source` | `edit` / `reload` / `save` / `annot` / `form` / `page-image` / `snapshot` / `initial` | Diagnostics and probes only; **business logic does not inspect it** |
| `dirtyFrom` | Zero-based first dirty page; `-1` means no page is affected | `>= 0`: refetch drawing data from `[dirtyFrom, ∞)`; `-1`: refresh panels only |
| `geometry` | Pagination geometry changed (page boxes / page count) | Rebuild the entire document view |
| `views` | Worksheet list may have changed | Tell the receiver to query again; authoritative data still comes from `/api/editor/views` |
| `reload` | The entire source has been replaced | Rebuild the entire document view; other fields are no longer relevant |
| `pageCount` | Current page count (0 means not yet laid out or unknown) | — |

### Engineering Analysis: Three Categories of Cost in External Integration

#### 1. Process Lifecycle Management: Isolating Host Hot Reloads from Backend Processes

The sidecar architecture arose from a trade-off between distribution and process management. The file-header comment records the decision:

> This was originally a separate Go module (`dsh/bridge`, `dsh-bridge.exe`) … The second option meant that **users had to manage two executables**: they might copy mismatched versions, copy only one, or fail to terminate one process. Distribution cost exceeded the benefit of a separate binary, so the implementation was merged into `penpilot --dsh-bridge`: the distribution chain contains only one executable.
>
> ★ Runtime execution **still has two process layers** (the sidecar starts `penpilot --no-open`). This provides crash isolation and ensures that “a one-shot conversion crash must not affect a document that is already open.” Users need fewer distributed files, not necessarily fewer processes.

This distinction is important: **the distribution unit and the fault-isolation unit are not the same**. The executable is unified for distribution, while two processes are retained for fault isolation.

There are three principal reasons for using a sidecar rather than having the plugin connect directly to the backend:

1. **Centralize process lifecycle management.** The host may load, unload or hot-reload the plugin. If the plugin starts the backend directly, TypeScript must implement unload handling, crash recovery and orphan-process cleanup.
2. **Centralize backend startup and invocation rules.** Readiness-message formats, default listen addresses, handling of source-text versus session-based documents, and one-shot CLI argument construction should be managed by the backend rather than scattered across TypeScript plugin code.
3. **Provide a stable calling contract for the plugin.** The `/v1/*` endpoints are designed for agents and use synchronous requests, one-shot calls and flat fields. The `/api/editor/*` endpoints are designed for the browser front end and use SSE, hash-based session identification and multiple parallel channels.

The third point expresses the principal value of the separation: **the agent-facing invocation interface is separate from the browser-facing interaction interface**. The external plugin can continue to depend on the stable `/v1/*` contract while the kernel implementation evolves.

Windows introduces an additional process-cleanup constraint:

> Windows has no catchable SIGTERM: when a parent process kills a child, it uses TerminateProcess, and the target process does not run its deferred cleanup. Therefore, “the parent died and PenPilot became an orphan” is the default behavior.

Two exit mechanisms are therefore provided:

- `POST /v1/shutdown` for normal shutdown.
- `--exit-on-stdin-eof` for abnormal termination. When the plugin exits, its standard-input pipe closes. The backend reads EOF and can determine that its parent has terminated, then perform cleanup.

#### 2. Capability Consistency: Unifying the Tool List and Execution Entry Point

The external agent and the built-in AI drawer share three implementation constraints:

1. **One source for the tool list:** `aiToolPrepareTools`, determined by document editability, file format and planning state.
2. **One source for the execution environment:** `aiToolEnvFor`, which retrieves the current session for each channel rather than using a stale cache.
3. **One execution entry point:** `aiRunPlanSteps`, preserving rollback, revision checks and per-operation fallback behavior.

The need for a unified source is illustrated by the following scenario:

> If this layer constructs its own tool list, the plugin's tools may differ from those in the built-in drawer. The symptom is: “The plugin can perform the same request, but the drawer cannot.”

This type of problem does not necessarily cause a crash. It may instead produce **different capability sets at different invocation entry points**. Each entry point can pass its own isolated tests, and only a cross-entry-point comparison reveals the inconsistency.

★ The default value of `planning` is intentionally different for the two endpoints:

> The default `planning=false` for the tool list is deliberate. When the list grows from 37 to 138 tools, a caller may be tempted to retrieve everything and choose later. But exposing editing tools to a read-only document is exactly what the existing rules prohibit. The model may try, fail and retry several times before explaining the problem. Therefore, “read-only by default” must match the chat behavior: editing must be requested explicitly.

The default for `?planning=` on the tool-list endpoint is **false**, while the default for `planning` in the execution request body is **true** (the comment explains that an external agent's default intent is to perform an operation). These defaults do not need to be identical because the consequences of an error are asymmetric: a conservative default for listing tools avoids exposing inapplicable operations, while the execution request follows the caller's intended operation mode.

**The same capability-consistency issue appears in other host integrations.**

The header comment in `vscode/src/formats.js` states:

> The only source of truth is `capability/format.go` in the repository … This file is a **read-only mirror** on the extension side … The list must be hard-coded in the manifest because the extension cannot ask the backend what it supports **before activation**.

This limitation comes from the **lifecycle constraints of host extensions**: selectors in `contributes.customEditors` must be declared in the manifest, which is read before the extension activates.

Two measures are therefore required:

1. Keep the mirror list narrow. `formats.js` explicitly excludes `md`, `html` and `txt` (StaticPreview), as well as `emf` and `wmf` (EngineNone).
2. Document the synchronization requirement so that changes to the backend capability matrix trigger corresponding updates to the extension-side mirror.

#### 3. State Synchronization: Updating the UI After External Modifications

The synchronization mechanism went through three approaches. Code comments record the scope and limitations of each.

**Attempt 1: Change the iframe `src` (`v=<hash>@<revision>`).**

`dsh/plugin/client.js` retains the history of this approach. The comment on `editorSrc` records the conclusion:

> The earlier approach used `v=<hash>@<revision>` to force a reload after external AI modifications. It has been replaced by incremental application through `/api/editor/mutations` inside the iframe (see the file-header note “revision must not be used to change src”).

The file header explains why:

> The editor inside the iframe already subscribes to PenPilot's change stream … If the host changes `src` again after that, it discards the entire page that has just been updated incrementally. The result is: “The notification clearly worked, but the page still reloaded”—a brief blank flash, lost scroll position and lost selection.
>
> Therefore, synchronization belongs to the iframe itself. The host is responsible only for attaching the iframe and switching documents.

This shows that **updating document data does not guarantee preservation of interaction state**. A forced reload may update the content but lose scroll position and the current selection. The design also records a degradation limitation: if the mutation stream fails completely, the panel does not automatically recover through a reload; the user must reopen it manually.

**Attempt 2: The host polls `/v1/session` for the revision.**

The panel polls every 1.5 seconds. The client comment explicitly limits the purpose of the request:

> The panel asks `/penpilot/session` every 1.5 seconds, but uses it **only to detect whether the document has changed**: a changed hash updates the iframe URL; a changed revision updates only the status text at the top.

A `revision` indicates that the document changed, but does not identify which pages were affected. It is therefore insufficient for partial updates. This polling mechanism remains as a fallback path; see the implementation note below.

**Attempt 3: Add a third SSE stream.**

The existing `/api/editor/events` endpoint cannot be reused because it manages the lifecycle of the layout task:

> `/api/editor/events` is the **layout pump** stream. When the front end receives the `done` frame, it calls `closeStream()`; the server then stops the pump when `len(subs)==0` (`cmd/editor_session.go::layoutPump`). In other words, after the document has finished opening, the connection is closed. Changes made during editing cannot be delivered through that connection.
>
> Keeping `/events` open just to receive a few bytes would change the lifecycle semantics of the layout pump: the pump uses “there is a subscriber” to decide whether background layout should run. The risk is disproportionate to the benefit.

The `/api/editor/views` endpoint detects changes using a worksheet-name fingerprint. This is a different data semantic from page-content invalidation and should not be merged into the same interface contract.

The new mutation stream therefore follows these constraints:

| Constraint | Reason |
|---|---|
| Do not call `subscribe()` or `startPump()`; do not broadcast heights/page/done | Avoid changing layout-pump startup and shutdown conditions |
| One **capacity-1** slot per observer | A mutation is a coalescible state, not an event log |
| Non-blocking; discard the old state before writing the new one | The client needs the latest state, and a slow client must not block the server |
| Deduplication occurs at the receiver | `revision` is monotonically increasing, so an integer comparison is sufficient; the same rule applies to local and external edits |
| Always send an initial frame (`source:"initial"`) | A reconnecting client immediately obtains the current state |
| Do not skip a frame based on the previous frame's content | Two different edits may have the same `dirtyFrom` and must still each generate a notification |

The interface uses four state fields to determine the update scope:

```
reload = true  → entire source replaced (save / reload_document / snapshot restore)
                 ⇒ rebuild the whole document

geometry = true → pagination geometry changed (page boxes / page count)
                  ⇒ rebuild the whole document

dirtyFrom >= 0  → page content changed
                  ⇒ refetch drawing data from [dirtyFrom, ∞)

dirtyFrom == -1 → no page affected (view list / metadata)
                  ⇒ refresh panels only
```

The responsibilities can be summarized as follows:

**The tool protocol describes executable capabilities and is synchronous, one-shot and backed by a single source of truth. The state-synchronization protocol describes the current document state and is asynchronous, coalescible and explicit about update scope.** Their semantics differ, so they require separate endpoints rather than combining operation invocation and UI refresh.

### Implementation Risks and Verification

| Pitfall | Symptom | Criterion |
|---|---|---|
| Change iframe `src` when `revision` changes | A document notification forces a full reload and loses scroll position and selection | Revision must not be part of the iframe-src update condition |
| Keep `/events` open indefinitely for mutation notifications | Layout-pump startup and shutdown semantics change | The new mutation stream must not call `subscribe` or `startPump` |
| Have the server record who made the change for deduplication | Different clients develop divergent semantics for “self” and “other” | Send the revision as a fact; deduplicate at the receiver |
| Maintain another tool list in the plugin | The same request works in the plugin but not the drawer | Tool lists must come from `aiToolPrepareTools` |
| Build the sidecar as a separate executable | Distribution may contain mismatched versions or incomplete process cleanup | Distribute one executable |
| Let the plugin connect directly to the backend and skip the sidecar | Hot reload leaves orphan processes holding the port | Process lifecycle must be centralized in one deferred cleanup path |
| Have the front end construct `/select` + `/edit` requests itself | Position is shifted; HTTP 200 and revision increment look normal, but the wrong text is changed | Use the tool bridge; `SelectorRange.IndexAt` accounts for TextGaps |
| Allow arbitrary `--cmd` values through `/v1/export` | One mistaken write command can replace the original file with an output file of the same name | Use the `dshExportAllowed` allowlist; a blacklist automatically opens a new hole when a write command is added |

The positional-offset problem in the second-to-last row is explained by the comment for `SelectorHit` in `celement/selector.go`:

> If the caller adds an offset counted from the text to `IndexRange[0]` manually, invisible gaps may exist between them … the result is a left-shifted position, HTTP 200, and an incremented revision, but the wrong character is changed on screen.

This shows why the capability contract must encapsulate text-position calculation: **callers should not calculate character indexes themselves**. The server should perform the location calculation and return `hits[]` from a single `select` operation, avoiding inconsistent offset algorithms in different callers.

The final row concerns the command restrictions for export. The reason is:

> The main risk here is misuse rather than privilege escalation: the caller already has the ability to modify documents through `/v1/call`, but an unconstrained export command may overwrite a file by mistake. “Convert to PDF” accidentally written as “export to a file with the same name” could replace the original document.

Because a caller in the same process already has document-modification capability, the `/v1/export` allowlist is not primarily an additional permission boundary. Its purpose is to **restrict the set of executable commands and reduce accidental overwrites**. Compared with a blacklist, an allowlist prevents newly added write commands from becoming available without review.

### Further Implementation Analysis

**1. One distributed executable, two runtime processes**

The file header describes the two-process structure: `--dsh-bridge` starts and then creates a `penpilot --no-open` child process. File consolidation and process separation solve different problems:

| Question | Answer | Reason |
|---|---|---|
| How many files must the user distribute? | **One** | Avoid mismatched versions, copying only one file or failing to terminate one executable |
| How many processes run? | **Two** | Isolate failures so that a one-shot conversion crash does not affect an open document |

The implementation also includes `--exit-on-stdin-eof` for Windows, where SIGTERM cannot be caught, and `readyPrefix` for the sidecar's stdout readiness message. The prefix remains stable so that the protocol does not depend on the executable's filename.

This demonstrates that **the distribution unit and the fault-isolation unit can be designed independently**: distribute one executable while retaining separate processes.

**2. The `agent/*` aliases: naming and caller identification**

`cmd/editor_http.go` registers an additional `agent/*` alias for the two tool endpoints. The comment explains:

> The word “ai” in a route name sends a negative signal to callers **outside the process**: “I am an AI myself; is this the entry point for the AI inside the UI?” This misunderstanding actually occurred. The caller then tried to construct `/select` + `/edit` manually and changed the wrong position because of character-stream gaps.
>
> “agent” makes it clear that this is the channel for an external agent. We do not rename “ai,” because existing plugins (dsh) and the front end already use `ai/*`; renaming it would break the contract.

This case demonstrates that route naming can affect how callers infer applicability and can indirectly cause data errors. Since existing plugins and the front end depend on `ai/*`, renaming would break compatibility. Adding `agent/*` aliases extends the interface without breaking existing callers.

**3. Responsibility table for the three SSE streams**

| Stream | Event | Lifecycle | Consumer | Question answered |
|---|---|---|---|---|
| `/api/editor/events` | open / heights / page / done | **Until done** (front end closes it) | First-screen rendering and layout progress | “How far has layout progressed?” |
| `/api/editor/views` | `views` | Persistent (stops after 5 failures) | Worksheet tab bar | “Have worksheet names changed?” |
| `/api/editor/mutations` | `mutations` | Persistent (stops after 5 failures) | UI displaying a document changed externally | “**Which pages** are stale?” |

The three streams have separate responsibilities: layout progress, worksheet-list changes and document-content change notifications. They are not reused for one another. The maintenance principle is: **when data semantics and lifecycle differ, use separate endpoints rather than adding a new responsibility to an existing endpoint**.

**4. Read-only policy for embedded VS Code views**

The comment in `vscode/src/viewer.js` states:

> The embedded view is read-only by default. “Save” in the embedded view only triggers a browser download; it does not write back to the original file. Read-only is the default so that users do not assume that closing the view will save their edits. To edit, use “Open in Browser (Editable).”

The design shifts the integration concern from whether editing features are available to whether save behavior matches user expectations. Since the Webview cannot directly write back to the original file, its save operation can only download a file. It therefore defaults to `embeddedReadonly: true`, preventing users from assuming that changes have been persisted to the source.

The same file also requires message handlers to be registered before all HTML branches, ensuring that action buttons on error pages still respond.

**5. Mirrored capability lists on the extension side**

`vscode/src/formats.js` is a manually maintained mirror of `capability/format.go`. Its comment explains why this cannot be avoided:

> The list must be hard-coded in the manifest because the extension cannot ask the backend what it supports **before activation**.

A multi-host architecture may therefore require a read-only mirror of the capability list on the extension side. The controls are to keep the mirror narrow (explicitly excluding StaticPreview and EngineNone) and require synchronization with the backend capability matrix.

**6. A fallback path is also part of the contract**

In `editor/js/penpilot-http-host.js`, `MUTATIONS_MAX_FAILS = 5`. The comment states:

> When the failure limit is reached, the system returns to its previous behavior. The dsh plugin's 1.5-second polling mechanism remains as a fallback.

The first two approaches (changing iframe `src` and polling) no longer carry the primary synchronization responsibility, but remain as fallback paths. Replacing a mechanism does not mean that every part of its implementation must be removed; some older mechanisms may still be useful for recovery and compatibility.

**7. A shared process-management contract across hosts**

The first sentence in the header of `vscode/src/backend.js` compares its design with the dsh plugin's `src/bridge.ts`:

> It follows the same approach as the dsh plugin's `src/bridge.ts`, but replaces “sidecar + `/v1/*`” with “argument-free entry point + `/api/editor/*`”:
>
> 1. Lazy startup: start the backend only when a document is actually opened, so extension activation is not delayed.
> 2. Concurrent deduplication: when two editor tabs open simultaneously, start only one process.
> 3. One readiness criterion: the `penpilot:ready {json}` line on stderr (`cmd/listen.go::editorReadyLine`).
> 4. After an unexpected exit, clear the address so the next `ensure()` automatically restarts the process.

The comment also explains why the readiness criterion should not be replaced:

> Do not use port probing or a regular expression that extracts `http://127.0.0.1:PORT/` from logs. A regular expression can obtain a random port but cannot distinguish the user-requested port from the actual port. An HTTP health check fails until the service starts and cannot distinguish “not ready yet” from “failed to start.”

Both hosts follow the same process-management principles, but their external interfaces differ. dsh provides an agent-facing bridge; VS Code manages the backend process directly through its extension. Multiple hosts can therefore share the same lifecycle constraints while using adapters appropriate to their own lifecycle and interaction models.

**8. Three runtime constraints for the sidecar process**

The sidecar implementation explicitly defines three runtime constraints:

> **Rule 1 — Listen only on loopback.** PenPilot's `/api/editor/*` endpoints have no authentication and can modify local files. This mode forwards those capabilities, so `--listen` accepts only 127.0.0.1, localhost or ::1 and rejects other addresses.
>
> **Rule 2 — Ensure complete child-process cleanup.** Whether the sidecar exits through Ctrl+C, SIGTERM or a panic, it must reap the PenPilot child process. Otherwise, the child continues holding the port, and the next startup may attach to a process that does not belong to the current session.
>
> **Rule 3 — Do not use the system proxy.** PenPilot is listening on 127.0.0.1, but Go's `http.Client` reads `HTTP_PROXY` by default. When a local proxy is enabled, a loopback request may be sent to the proxy and fail with a 502 response.

These constraints correspond to three explicit runtime risks:

- Listening beyond loopback exposes local file read/write endpoints to the local network.
- Incomplete process cleanup may cause the next startup to connect to a process left behind by another session.
- Proxy configuration can cause a 502 error that appears only on machines using a proxy.

The same threat model is restated in `cmd/editor_http.go` for all `/api/editor/*` endpoints:

> The same threat model applies to the other local `/api/editor/*` endpoints: loopback only, no authentication. Anyone who can access this port can modify local documents. Do not forward it to any network interface.

External integrations must therefore preserve an explicit security boundary. Process management, capability management and state consistency may have separate contracts, but **the trust boundary must remain consistent**. All hosts and their communication channels should be restricted to loopback addresses such as `127.0.0.1`.

---

## 18.9 Task Resource Governance and Service Runtime Boundaries {#ch-18-9}

When a document kernel expands from a single-user desktop application to server-side or multi-host environments, the performance problem is no longer limited to the latency of one parse or layout operation. It also includes resource contention between tasks, cancellation propagation, queue buildup and fault isolation. If every request shares an unbounded queue and global cache, one oversized document can consume memory and execution time needed by other sessions.

### Per-Task Budgets

Resource budgets should be explicit inputs to a document task rather than unrelated constants scattered across parsers. A budget may include:

| Budget | Constrained resource | Behavior when exceeded |
|---|---|---|
| Input | Original file and total external-resource bytes | Reject the input or require segmented ingestion |
| Decompression | Total decompressed bytes, entry count and nesting depth | Abort the task and release intermediate resources |
| Computation | CPU time, wall-clock time and parsing depth | Cancel the task and record the stage |
| Memory | Per-task peak memory and cache occupancy | Evict reconstructible caches or terminate the task |
| Output | Page count, total pixels and export size | Stop generation and return an explicit partial-result status |
| Concurrency | Per-session and global active-task counts | Queue, reject or apply backpressure |

Task budgets and service-level budgets must be layered. A task staying within its limit does not mean that the aggregate of many concurrent tasks is safe. Conversely, free memory at the process level does not imply that an individual task may consume resources without limit. The scheduler should enforce per-task quotas, per-session quotas and process-wide limits.

### Cancellation Propagation and Resource Ownership

Cancellation must propagate through the call chain to the component doing the actual work. Returning a cancellation response at the HTTP layer does not prove that ZIP decompression, image decoding, font loading or layout loops have stopped. Long-running loops should check cancellation at reasonable intervals; blocking I/O should use cancellable interfaces or bounded timeouts.

Resource release should follow ownership boundaries. Temporary files, decoded buffers and intermediate objects owned by a task should be released when that task ends. Shared font data and immutable resources should instead be managed through reference counting, lifecycle management or bounded caches. Cancellation must not indiscriminately clear global caches, because one task's cancellation could otherwise affect other sessions.

### Queue Backpressure and Cache Isolation

A server should avoid an unbounded task queue. Queue length, wait time and task weights should be observable. Once thresholds are reached, apply backpressure through rejection, delayed admission or reduced concurrency. Parsing, layout and rendering have different resource profiles; separate worker pools can prevent CPU-heavy tasks from occupying all workers and delaying lightweight queries.

Caches should also have explicit sharing scopes:

- **Process-wide shared caches:** suitable for immutable font data or format metadata that can safely be reused across sessions;
- **Session-scoped caches:** suitable for layout and semantic indexes bound to a particular document revision;
- **Task-local temporary caches:** suitable for parser intermediates and one-off rendering resources.

A session-cache key must include enough information to identify the document revision and layout environment. Caching only by file path or object ID can return stale results after external file replacement, font-environment changes or revision advancement.

### Observability and Capacity Verification

At minimum, record task queue time, parsing duration, time to first page, full-layout duration, rendering duration, peak memory, decompressed bytes, cache hit rate, cancellation rate and budget-rejection count. Metric labels should remain low-cardinality. Do not use file paths, user identifiers or arbitrary document names as Prometheus labels.

Capacity tests should cover both single-task limits and mixed workloads: for example, submit many small documents concurrently alongside a small number of large documents, then observe tail latency, queue wait, memory peaks and cancellation response time. Throughput and concurrency figures are comparable only when the workload model, runtime environment and resource limits are specified.


## Chapter Summary

1. **Migration changed where computation executes, not the semantics of processing.** The move from WASM to the server retained the LDL2 wire protocol, allowing the front-end replay logic to remain. The server must provide `WireVersion`, and the front end must validate it.
2. The principal reasons for leaving WASM are summarized by its peak-memory and runtime constraints: three data copies, a 4 GiB address-space limit, no system-font access, SAB's dependency on COI, and **multiple implementations of the same protocol**.
3. Large-document processing has five independently observable goals: first-screen latency, memory usage, scroll-region height, media loading and font loading. Each requires its own metric.
4. **Do not estimate blank placeholder pages from content density.** The scrollable region may grow as layout progresses, but pages that have not been laid out must not be presented as blank content.
5. Incremental invalidation is **declared by the operation itself**, not inferred afterward. Both `Kind` and `BlockPath` are required.
6. When defaults such as `nil` and `-1` also have valid business meanings, multiple layers may produce a silent failure even though each follows its local contract.
7. Invalidation must account for asymmetric error costs: extra layout costs time; missing layout produces incorrect pages.
8. The historical report for the DOCX sample records a reduction in cumulative allocation from **505 MB to 261 MB (approximately −48%)**, with 121 pages processed in both cases. Replacing full image decoding with `DecodeConfig` accounted for approximately 300 MB less cumulative allocation. This is a measurement for a specific sample and environment; it does not establish the same gain for DOCX files in general.
9. Performance analysis should first determine whether the baseline represents normal processing time or abnormal resource expansion. **In this project's measured samples, `alloc / input size > 20` was used as an empirical triage clue; it is not a universal threshold across formats or implementations.** The approximately 121-fold PPTX improvement primarily came from correcting a logic defect, not ordinary tuning.
10. Performance gains should be classified as correction of pathological behavior, removal of redundant data conversion, or architectural change. This makes the next optimization priority clear.
11. The 8.8-fold formula-engine difference was found through a control workload: the two formulas had the same structure and differed only in whether `Data!` was present. The purpose of the control should be recorded in the probe comment so that it is not accidentally removed.
12. For performance tests on shared machines, measure metric variability first. When variability exceeds the expected gain, the metric can identify order-of-magnitude differences but should not be used to prove that an optimization succeeded.
13. Some performance problems arise from evaluating local overhead too narrowly. **A wrapper type introduced to avoid one copy** may force the downstream code onto a generic slow path; **allocating for a rare feature in advance** may result in allocation followed immediately by release.
14. Lazy initialization can avoid allocations on paths that do not need the resource. The historical PDF sample report records a reduction in allocation count from approximately 468 million to 3.98 million and attributes part of the original cost to per-pixel interface boxing. That attribution should be checked against the original pprof data and corresponding code revision; the total allocation count alone does not establish the number of boxing operations.
15. When an external agent modifies a document, **the UI does not automatically know about it**. The built-in AI uses render frames; an external agent uses HTTP receipts. Neither path reaches the iframe directly, so a third stream is required to report state. It cannot reuse the layout stream because the layout pump runs only while it has subscribers.
16. **Deduplication belongs at the receiver, not the server.** A monotonically increasing `revision` can be compared as an integer. The server reports facts (`dirtyFrom`, `geometry`, `reload`), allowing the same stream to handle local and external changes without the server tracking who made each change.
17. “Do not distribute two files” does not mean “do not run two processes.” Merging executables reduces **distribution cost**; retaining two process layers provides **crash isolation**. The distribution unit and fault-isolation unit are different by design.

The next and final reference section is the [Appendices]({{ '/en/office-kernel/appendix.html' | relative_url }}), which consolidate measurement units, constants, format-identification decision trees and technical terminology for lookup.
