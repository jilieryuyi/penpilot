---
title: "Chapter 1 — Overview of Document-Processing Engines"
sub: "1"
vol: "Volume I · Document Formats and Fundamentals"
vol_short: "Volume I · Fundamentals"
order: 0
book: true
lang: en
date: "2026-11-28"
desc: "Examines the rationale for implementing a document engine, its core technical architecture, a unified document model and the classification framework used throughout the book."
tags: ["Office", "Document Engine"]
nav_next: "/en/office-kernel/ch01-format-map.html"
nav_next_title: "Chapter 2 — Document Format Families and Classification"
level: "Introductory"
prereq: "None; basic programming experience is sufficient."
goals:
  - "Assess when to implement a document kernel and when to adopt an existing software development kit (SDK)"
  - "Distinguish document-reading and document-editing pipelines, including their engineering requirements and verification criteria"
  - "Understand the three classification dimensions used in this book: parsing depth, layout model and capability level"
---

# Chapter 1 — Overview of Document-Processing Engines

> **Navigation:** [Complete contents]({{ '/en/catalog.html' | relative_url }})
> **Next:** [Chapter 2 — Document Format Families and Classification](ch01-format-map.html)

---

## 1.1 When to Implement a Document-Processing Engine {#ch-1-1}

![Figure 1-1]({{ '/en/office-kernel/assets/fig-01-1-two-orders.svg' | relative_url }})

*Figure 1-1. The two dimensions of a document engine's capability: format coverage and processing depth within a single format. This book focuses on the latter.*

Several mature options are available for opening DOCX files, including LibreOffice in headless mode, commercial software development kits (SDKs) and the Microsoft Word COM automation interface. Each option has constraints involving its runtime environment, editing granularity, format fidelity and integration model. Whether to implement a document kernel therefore needs to be assessed against the requirements of the intended product.

| Approach | Principal constraints | Engineering implications |
|---|---|---|
| Word COM / Office Interop | Requires a Windows environment with Office installed | Unsuitable for many server, container, Linux and VS Code extension scenarios |
| Headless LibreOffice | Each invocation starts a separate process. Cold-start latency is commonly measured in seconds, depending on the software version and document size. Layout may differ from Word; element-level access requires further parsing of the output. | Process startup increases document-opening latency. Fine-grained editing of an individual text run is difficult. Performance comparisons must state the software version, test document and machine; see [18.5, Pathological Baselines]({{ '/en/office-kernel/part17-architecture-perf.html#ch-18-5' | relative_url }}). |
| Commercial SDK | Licensing can be expensive; implementation details are unavailable; customization may be limited; runtime dependencies may apply | When unusual documents fail, the timing and scope of a fix may depend on the vendor. |
| Read-only rendering (PDF-to-image) | Does not provide a structured document model for editing | Pages can be displayed, but structured editing is not directly supported. |

The principal reasons to implement a document kernel in-house are **control over processing, access to editable document structure, selective inclusion of capabilities, and the ability to write modifications back to the source format**.

- **Determinism.** With fonts, metric implementations, layout parameters, rendering backends and DPI held constant, the same file should produce a deterministic layout. The term *consistency* should be defined at three distinct levels: semantic consistency (the same structure and text), geometric consistency (the same box model and line-box positions within a small tolerance), and pixel-level visual consistency (meaningful only with the same backend and DPI). Fidelity testing is based primarily on the first two levels; see [14.1]({{ '/en/office-kernel/part13-methodology.html#ch-14-1' | relative_url }}).
- **Editability.** The smallest editing unit may need to be an individual run; a black-box library that exposes only paragraphs or pages cannot provide that granularity. See [13.1]({{ '/en/office-kernel/part12-edit-product.html#ch-13-1' | relative_url }}).
- **Selective deployment.** A product that needs only DOCX processing should not have to include an entire typesetting suite and hundreds of fonts.
- **Write-back.** Data extracted from a document must be writable, and the resulting file must remain openable by the originating application. See [13.2]({{ '/en/office-kernel/part12-edit-product.html#ch-13-2' | relative_url }}).

### The Different Complexity of Reading and Editing

Document-processing capabilities can be divided into two broad levels: reading and editing. They differ substantially in their processing pipelines, data requirements and verification methods.

```
Readable = L0 recognition + L1 container extraction + L2 semantic parsing
           + layout + drawing

Editable = readable + stable addressing + minimum editing units
           + selective part updates + preservation of unknown nodes
```

Reading generally does not modify document structure or write data back to the file, so it is usually less complex than a complete editing pipeline. The relative effort is not fixed: it depends on format coverage, fidelity requirements and interaction depth. In the reference implementation used in this book, code volume and development effort suggest an approximate 60:40 split between the two pipelines. A substantial portion of editing work is spent identifying the target object and locating it in the document structure; see [10.7, Selectors and Addresses]({{ '/en/office-kernel/part09-model.html#ch-10-7' | relative_url }}). The ratio may be very different in a project that provides only read-only DOCX preview. The measurement basis is discussed in [18.0, Engineering Evolution]({{ '/en/office-kernel/part17-architecture-perf.html#ch-18-0' | relative_url }}).

Rendering completes the reading-and-presentation pipeline. An editing system must additionally implement structural modification, file write-back and verification of the resulting document's fidelity.

### How Parsing Decisions Affect Write-Back

**The degree of normalization performed during parsing directly affects the ability to write the document back.** If a parser converts `w:sectPr` into an internal structure, discards unknown `w15:*` elements and fails to retain the original structures and extension data, it may be impossible to reconstruct the source document completely.

For this reason, the XML layer discussed in [3.4]({{ '/en/office-kernel/part02-foundation.html#ch-3-4' | relative_url }}) should preserve unknown nodes. The element model in [10.2]({{ '/en/office-kernel/part09-model.html#ch-10-2' | relative_url }}) uses an `extension` field to retain information that cannot be mapped to the unified model.

---

## 1.2 Core Technical Architecture of a Document-Processing System {#ch-1-2}

A document-processing engine handles multiple formats and processing stages. Viewed as data flows, its core work can be summarized in three pipelines:

```
Read:   bytes ──L0/L1/L2──▶ unified intermediate representation
Layout: representation ──layout──▶ geometry
        (x/y/w/h for each box; baseline for each line)
Write:  representation ──L3──▶ bytes
        (not geometry back to bytes)
```

The third pipeline requires particular attention: **the source for file write-back is the document's intermediate representation, not the layout result**. Layout describes what a document looks like at a given resolution, such as 96 DPI. Write-back must preserve what the document means. Inferring document semantics from geometry—for example, treating a visual line wrap as an explicit line-break character—can introduce structural errors. When Word opens the file and lays it out again, the inferred break becomes an unintended document break.

### The Three Pipelines Must Share an Intermediate Representation

If every input format is converted directly to every output format, the system must maintain N × M conversion paths, where N is the number of input formats and M is the number of output formats. A shared model reduces this to:

```
N Readers  →  [ Unified Intermediate Representation ]  →  M Writers
                              ↕
                         Layout Engine
```

A complete document engine generally distinguishes a semantic model, an editor model and a drawing model. They have different responsibilities and should not be collapsed into one data structure. The reference implementation in this book uses the following arrangement. The names in the table are internal identifiers in that implementation; the corresponding structures are examined in Chapter 10.

| Role | Representation | Description |
|---|---|---|
| Semantic source of truth | AST in the `docx` package (`layout_ast.go`, `ast_bridge.go`) | Retains the richest OOXML semantics; legacy formats are normalized into this representation where appropriate. See [5.5]({{ '/en/office-kernel/part04-binary-office.html#ch-5-5' | relative_url }}). |
| Front-end contract | `celement` (Canvas Editor JSON) | A flattened structure for the browser-based editor; `CeNum` accepts fractional values. See [10.4]({{ '/en/office-kernel/part09-model.html#ch-10-4' | relative_url }}). |
| Drawing intermediate layer | Display list in `display` | Device-independent drawing instructions. See [12.1]({{ '/en/office-kernel/part11-render.html#ch-12-1' | relative_url }}). |
| Output devices | `device_*`, PDF writer, SVG, bitmap and HTML | One abstraction with multiple backends. See [12.4]({{ '/en/office-kernel/part11-render.html#ch-12-4' | relative_url }}). |

### Example: PDF and HTML Share the Same Layout Pipeline

Both outputs follow the same sequence: **model → layout → display list → device**. Only the final stage differs. A PDF device writes paths into a PDF content stream, while an SVG device writes them as elements such as `<path d="...">`. If an output format requires a separate layout implementation, the responsibility boundary between the layout layer and output device should be reconsidered.

---

## 1.3 A Unified Abstract Document Model {#ch-1-3}

Higher-level clients—such as a command-line interface, Electron application or VS Code extension—should not depend on the internal implementation of a particular file format. A unified interface is therefore needed to hide differences in the underlying parsing mechanisms.

### Interface Design

```go
type Office interface {
    GetText(opts ...TextOption) (string, error)
    GetImages() ([]Image, error)
    GetFonts() ([]Font, error)
    GetParagraphs() ([]Paragraph, error)
    GetExt() string
    GetMime() string
    IsEncrypted() bool
    Render(opts ...RenderOption) error      // WithFormat / WithAllInOne
    ExportPDF(w io.Writer) error
    ExportHTML(dir string, opts ...HTMLOption) error // WithHTMLCode / WithHTMLMode
    GetHandlers() []string
}
```

The interface methods fall into three capability groups:

| Capability group | Methods | Typical consumers |
|---|---|---|
| Metadata | `GetExt`, `GetMime`, `IsEncrypted`, `GetHandlers` | Format detection and processing-path selection before opening |
| Text and structure | `GetText`, `GetParagraphs`, `GetImages`, `GetFonts` | Search, summarization, retrieval-augmented generation (RAG) and font replacement |
| Rendering and export | `Render`, `ExportPDF`, `ExportHTML` | Document presentation and format export |

### Three Operations That Should Not Be Part of the Unified Interface

1. **`ExportDocx`.** This is an internal operation for normalizing legacy formats into OOXML; see [5.5]({{ '/en/office-kernel/part04-binary-office.html#ch-5-5' | relative_url }}). It is not meaningful for every format. Adding it to the common interface would encourage implementations to convert everything to DOCX before rendering.
2. **Write-back (`Save`).** Write-back is format-specific. DOCX supports part-level pass-through ([13.2]({{ '/en/office-kernel/part12-edit-product.html#ch-13-2' | relative_url }})); PDF generally supports incremental updates ([6.1]({{ '/en/office-kernel/part05-pdf.html#ch-6-1' | relative_url }})); the reference implementation does not support writing PPT. Forcing these behaviors into one method signature would produce numerous `ErrNotSupported` cases.
3. **`RenderPage(n)`.** The meaning of “page n” differs by layout model. In a flow document, a page is produced by layout; in a fixed-layout document, the page is an intrinsic part of the file. See [2.2]({{ '/en/office-kernel/ch01-format-map.html#ch-2-2' | relative_url }}). A single `Render(WithPages(...))` operation is more accurate than two separate methods.

### Why CBZ and PDG Are Not Full Implementations of This Interface

These formats **do not contain a text layer**. Returning an empty string from `GetText()` and an empty slice from `GetParagraphs()` is not itself an error, but callers may misinterpret the result as an empty book.

The reference implementation records these limitations in the capability matrix; see [2.5]({{ '/en/office-kernel/ch01-format-map.html#ch-2-5' | relative_url }}). The front end uses `capability.Entry` to determine which controls to expose. Missing format capabilities should be reported accurately rather than concealed by fabricated data.

> **A representative failure:** Whether a file can be opened must be determined with `Openable()`, not `Integrated()`. Using the latter can cause formats such as Markdown, HTML and plain text—which are openable—to be reported as unsupported, leaving the user without an Open control. See [13.8]({{ '/en/office-kernel/part12-edit-product.html#ch-13-8' | relative_url }}).

### Engineering Analysis: Treat Format Capabilities as an Independent Module

The unified interface describes reading and presentation. Editing capabilities are managed separately by the `capability` package. Its package comments define the responsibility boundary:

```go
// Package capability is the single source of truth for what an editor
// is allowed to do with a given document format.
//
// The editor has several entry points (HTTP /api/editor/*, CLI --editor,
// and front-end toolbars). Duplicating format checks across these entry
// points creates inconsistent decisions and may allow unsafe rewrites.
//
// capability answers three questions:
// 1. Which layout model applies: flow, grid, canvas or fixed?
// 2. Which capability tier applies: fullEdit, cellEdit, objectEdit
//    or inkAnnotation?
// 3. Which atomic operations (Op) are allowed at that tier?
```

This design reflects three considerations.

**1. Multiple entry points justify a shared capability module.** The HTTP layer, CLI and front end all need to make capability decisions. If each maintains its own rules, inconsistencies can allow operations that should not be available. The risk is not merely inconsistent behavior; it includes unintended modification and potential document corruption.

**2. Limiting the module to three questions keeps its boundary explicit.** A capability package can easily become a general-purpose module that knows a little about everything. Here its scope is deliberately limited to layout model, capability tier and allowed operations. Questions such as whether a format contains images belong elsewhere.

**3. The server makes the final authorization decision.** The server uses capability data to allow or reject an operation and should return a structured rejection reason. The front end uses the `tier` and `allowedOps` returned by `/api/editor/info` to decide which toolbar controls to show. That check improves usability; it is not a security boundary.

**Client-side validation cannot replace server-side authorization.** Hiding a toolbar control does not prevent a caller from constructing a request directly. The server must perform the final capability check and reject disallowed operations.

One additional type-design detail is easy to overlook:

```go
// Tiers describe operation-set inclusion, not a simple linear ranking.
// cellEdit and objectEdit are incomparable, but both are strict subsets
// of fullEdit. Send allowedOps to the front end rather than requiring
// it to infer permissions from a tier name.
```

This leads to two design decisions:

- **Do not interpret `Tier` as a simple linear hierarchy.** Spreadsheet documents (grid) and presentations (canvas) support different editing operations. A linear ranking would incorrectly compare unlike capabilities.
- **Send `allowedOps`, not only the tier name.** If the front end receives `cellEdit` and independently infers whether paragraph editing is permitted, it duplicates server rules and increases the risk of disagreement between client and server.

### Implementation Risks and Verification

| Pitfall | Symptom | Verification |
|---|---|---|
| The interface grows without control | Adding a format requires changes to every implementation | Review the method count; more than 12 methods is a signal to consider separating read and write interfaces |
| `GetText` returns HTML fragments | Search results contain many `<span>` elements | `docx/get_text_numbering_test.go` |
| Empty text is treated as an error | Image-only books are reported as parsing failures | CBZ/PDG `GetText` should return an empty value and `nil` |
| `Integrated()` is used to determine openability | Markdown files do not show an Open control | Unit tests for `capability.Openable()` |

---

## Chapter Summary

- The principal reasons for implementing a document kernel include deterministic processing, fine-grained editing, selective deployment and reliable file write-back.
- Reading and editing differ in implementation complexity. Editing additionally requires stable structural addressing and strict control over the scope of modifications.
- The read, layout and write pipelines must share an intermediate representation. **Write-back must not be reconstructed from geometry.**
- A unified interface must describe the actual capabilities of each format. Formats without a text layer should be identified in a capability matrix rather than represented by misleading placeholder data.

The next chapter examines document format families and their classification: [Chapter 2 — Document Format Families and Classification](ch01-format-map.html).
