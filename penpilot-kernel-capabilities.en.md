# PenPilot Document Kernel: Capabilities and Support

[简体中文](penpilot-kernel-capabilities.md) | English

> This document describes the document formats currently supported by PenPilot, the operations available for each format, editing and serialization semantics, integration surfaces, and known limitations.
>
> **Source of truth:** Format registration and capability decisions are defined in the kernel repository, primarily in `capability/format.go`, `capability/capability.go`, and the corresponding format implementations. This document is descriptive; it does not replace the code-level capability definitions. In case of a discrepancy, the implementation and its tests take precedence.

## 1. Product Overview

PenPilot is a Go-based document processing kernel. It provides format detection, parsing, model mapping, layout, rendering, structured editing, document serialization, and format export for Office documents, PDF, fixed-layout documents, e-books, and comic archives.

The kernel does not depend on Microsoft Office, WPS Office, or LibreOffice. CGO is not required by the default build. Native vector retrieval can be enabled through an optional build configuration.

The processing pipeline covers the major stages of a document lifecycle:

**Detection → Parsing → Model Mapping → Layout or Page Replay → Rendering → Editing → Serialization or Export**

Each stage has a defined boundary. Formats can use dedicated parsers and content models while reusing shared layout, rendering, editing, and output components where their semantics permit.

## 2. Architectural Principles

| Principle | Requirement |
|---|---|
| Single capability definition | Format families, capability tiers, engine integration, and allowed operations are defined centrally by the capability package. |
| Registration is separate from integration | A format can be registered with a declared capability ceiling before its processing engine is integrated. |
| Capabilities follow document semantics | The flow, grid, canvas, and fixed models determine which operations are meaningful; business logic should not be scattered across extension checks. |
| Server-side authorization | The client uses server-provided capability data to render its UI, while the server independently validates every operation. |
| Structured errors | Unsupported operations return stable error codes and format, tier, and operation context so callers can respond consistently. |
| Preserve the source format where possible | When a reliable source-format writer exists, prefer serialization back to the source container. Otherwise, state the available export target explicitly. |
| Disclose conversion loss | Loss of formulas, objects, styles, or container data must be documented. A lossy conversion must not be presented as a lossless round trip. |

## 3. Processing Architecture

| Stage | Responsibilities |
|---|---|
| Format detection | Detect formats primarily from file content, magic bytes, container members, MIME declarations, and root elements; use the extension as supporting evidence. |
| Format parsing | Parse ZIP/XML packages, OLE2 and binary record streams, PDF objects, e-book containers, and graphics metafiles. |
| Model mapping | Map input into the common Office interface or a model specific to its document world. |
| Layout and page organization | Flow documents perform line breaking and pagination; grid documents calculate worksheet layout; canvas documents resolve object coordinates; fixed-page documents retain source geometry. |
| Drawing and output | Produce a device-independent display list and render it to SVG, raster images, PDF, or HTML. |
| Editing and transactions | Apply structured changes within the permitted capability scope, return change receipts, and support undo, redo, or snapshots where implemented. |
| Serialization and export | Write to the source container or produce another document format, image output, or editor-session response. |

Parsing, layout, drawing, editing, and serialization are distinct processing stages. Formats may share common stages or use specialized implementations according to their semantics.

## 4. Supported Formats and Capability Matrix

### 4.1 How to Read the Matrix

- **Document world:** flow, grid, canvas, or fixed.
- **Capability tier:** fullEdit, cellEdit, objectEdit, or inkAnnotation.
- **Engine status:** an integrated engine provides the corresponding processing path. A format without an integrated engine may be available only as a static preview, or may have no document-opening path.
- **Write-back target:** the container currently produced by the implementation. It does not imply that every source format can be serialized back to itself.

### 4.2 Format Matrix

| Format | Extensions | World | Tier | Engine | Current opening mode | Write-back result |
|---|---|---|---|---|---|---|
| Word OOXML | .docx .docm .dotx .dotm | flow | fullEdit | flow | Editable | .docx; OFD export available |
| Word 97–2003 | .doc .dot | flow | fullEdit | flow | Editable after conversion | .docx |
| RTF | .rtf | flow | fullEdit | flow | Editable | .rtf |
| OpenDocument Text | .odt .ott | flow | fullEdit | flow | Editable | .odt / .ott |
| EPUB | .epub | flow | fullEdit | flow | Editable | .epub |
| FictionBook | .fb2 | flow | fullEdit | flow | Editable | .fb2 |
| MOBI | .mobi .prc .azw | flow | fullEdit | flow | Editable after conversion | .docx |
| Kindle KF8 | .azw3 | flow | fullEdit | flow | Editable after conversion | .docx |
| Microsoft Reader | .lit | flow | fullEdit | flow | Editable | .docx |
| Compiled HTML Help | .chm | flow | fullEdit | flow | Editable | .docx |
| Markdown | .md .markdown .mdown .mkd | flow | fullEdit (ceiling) | — | Static, read-only preview | — |
| HTML | .html .htm | flow | fullEdit (ceiling) | — | Static, read-only preview | — |
| Plain text | .txt .text | flow | fullEdit (ceiling) | — | Static, read-only preview | — |
| Excel OOXML | .xlsx .xlsm .xltx .xltm .xlam | grid | cellEdit | grid | Cell editing | .xlsx |
| Excel 97–2003 | .xls | grid | cellEdit | grid | Cell editing | .xls (BIFF8 rebuild) |
| CSV | .csv | grid | cellEdit | grid | Cell editing | No source-format write-back; export to .xlsx |
| PowerPoint OOXML | .pptx .pptm .ppsx .ppsm .potx .potm | canvas | objectEdit | canvas | Object editing | .pptx |
| PowerPoint 97–2003 | .ppt | canvas | objectEdit | canvas | Shape-text editing | No source-format write-back; export to .pptx |
| PDF | .pdf | fixed | inkAnnotation | fixed | Reading, annotations, and forms | .pdf (incremental update) |
| OFD | .ofd | fixed | inkAnnotation | fixed | Reading, annotations, and ink | .ofd (whole-package repack); DOCX conversion available |
| DjVu | .djvu .djv | fixed | inkAnnotation | fixed | Read-only | Not supported |
| CBZ | .cbz | fixed | inkAnnotation | fixed | Read-only | Not supported |
| CBR | .cbr | fixed | inkAnnotation | fixed | Read-only | Not supported |
| SuperStar PDG | .pdg .pdz and ZIP/RAR packages | fixed | inkAnnotation | fixed | Read-only | Not supported |
| EMF | .emf | fixed | inkAnnotation | — | No document-opening path; CLI conversion available | — |
| WMF | .wmf | fixed | inkAnnotation | — | No document-opening path; CLI conversion available | — |

### 4.3 Important Qualifications

1. **A capability tier does not imply that its engine is integrated.** Markdown, HTML, and plain text are registered in the flow world with a fullEdit capability ceiling, but currently use a static preview path and do not support in-editor editing. Opening, integration, and editability must be evaluated separately through capability checks such as Openable, Integrated, and Editable.
2. **Editability does not guarantee source-format serialization.** DOC, MOBI, AZW3, LIT, and CHM are mapped to an OOXML content model when opened and produce DOCX on save. PPT and CSV also lack source-format write-back.
3. **inkAnnotation is a capability ceiling, not a claim that every format implements every operation.** PDF currently implements annotations, ink, forms, and incremental saving, while OFD implements annotations, ink, and whole-package repack write-back. DjVu, CBZ, CBR, and PDG remain primarily read-only rendering paths. Form filling is implemented for PDF only; OFD, DjVu, CBZ, CBR, and PDG do not currently integrate this capability. A formFill request for these formats is rejected with not_integrated.

## 5. Document Worlds and Capability Tiers

### 5.1 Four Document Worlds

| World | Model characteristics | Page organization | Typical formats |
|---|---|---|---|
| flow | Content is arranged in logical reading order | Lines and pages are calculated by the layout engine | DOCX, RTF, ODT, EPUB, FB2, MOBI, Markdown, HTML, TXT |
| grid | Content is organized into rows, columns, and cells | Worksheets and print pagination define pages | XLSX, XLS, CSV |
| canvas | Content consists of independently positioned objects | Slides or canvases act as pages; objects use coordinates | PPTX, PPT |
| fixed | Page geometry is defined by the source file | Source page dimensions and object positions are replayed without flow re-layout | PDF, OFD, DjVu, CBZ, CBR, PDG |

The document world determines which operations have valid semantics. A flow document does not expose grid-cell semantics; a grid document is not primarily edited as a paragraph stream; and a fixed-page document does not provide conventional flow re-layout.

### 5.2 Four Capability Tiers

| Tier | Description | Allowed operation set |
|---|---|---|
| fullEdit | Full editing | view, selectText, export, editText, editPara, editLayout, editCell, editObject, editMedia, annotate, ink, formFill, save |
| cellEdit | Cell editing | view, selectText, export, editCell, save |
| objectEdit | Object editing | view, selectText, export, editObject, editMedia, save |
| inkAnnotation | Annotation and form operations | view, selectText, export, annotate, ink, formFill, save |

Tiers describe operation sets and should not be interpreted as a simple linear ranking. cellEdit and objectEdit address different models and are not subsets of one another. The server sends allowedOps to the client; clients must not infer authorization from the tier name alone.

### 5.3 Operation Atoms

| Operation | Meaning |
|---|---|
| view | Read document content, page geometry, font subsets, and processing progress |
| selectText | Select and copy text |
| export | Produce a new file or rendering without modifying the source |
| editText | Insert, delete, or replace document text |
| editPara | Change paragraph alignment, spacing, lists, and styles |
| editLayout | Change document structure, sections, page settings, and style definitions |
| editCell | Change grid-cell values or formulas |
| editObject | Change canvas-object geometry, properties, and text |
| editMedia | Insert, replace, or remove images and other media |
| annotate | Add highlights, underlines, strikethroughs, or area markers |
| ink | Add vector ink paths |
| formFill | Fill PDF AcroForm fields |
| save | Serialize changes to the document; Save As is an export operation |

### 5.4 Structured Rejection Codes

| Code | Meaning | Suggested caller behavior |
|---|---|---|
| unknown_format | The format is not registered | Report that the format is unsupported, or add a format registration |
| not_integrated | The format is registered, but its required engine is not integrated | Identify the missing engine or processing path |
| tier_forbidden | The operation is not allowed by the current tier | Reject the operation and explain the permitted scope |
| no_edit_model | The current format has no corresponding editable model | Fall back to a read-only or annotation-oriented UI |
| shell_readonly | The current session was opened in read-only mode | Ask the user to reopen it in writable mode |

tier_forbidden means that an operation is outside the current capability tier. no_edit_model means that the current format or processing path lacks the required editing model. These cases must remain distinct.

## 6. Common Kernel Capabilities

Formats implementing the document.Office interface share common content-access and rendering capabilities. Format-specific behavior remains defined by each implementation.

### 6.1 Content Extraction

| Capability | Description |
|---|---|
| Text | Extract body text, headers, and footers, with filtering by text type |
| Page-based text | Extract text by page for formats such as PDF and DjVu |
| Paragraphs | GetParagraphs returns structured paragraphs with text and HTML representations |
| Images | Retrieve original bytes, MIME type, extension, and decoded image data |
| Fonts | Retrieve font names, available embedded font data, and style information |
| Metadata | Retrieve format, MIME type, encryption state, page count, and related information |

### 6.2 Rendering and Export

- Render by page, worksheet, or slide.
- Supported image outputs include PNG, JPG, GIF, BMP, TIFF, and SVG.
- DPI is configurable; the SDK default is 150, with an upper limit of 2400.
- Flow documents support continuous long-image output.
- The SDK supports page-range selection using a user-facing, one-based page notation.
- The editor loads font subsets on demand; fixed-page formats expose page geometry when opened.
- Export targets include PDF, HTML, DOCX, OFD, PPTX, EPUB, MOBI, XLSX, CSV, and images. Availability depends on the source format and its export implementation; DOCX and OFD support bidirectional high-fidelity conversion.

### 6.3 Encryption

| Format or scenario | Current support |
|---|---|
| Encrypted OOXML documents | Password decryption through WithPassword |
| PDF | User and owner passwords, plus supported key-based paths |
| DOC | RC4 / XOR obfuscation decryption |
| PPT | RC4 CryptoAPI decryption |
| XLS | Password handling through WithPassword |
| RAR comic archives with encrypted headers | Not supported; the current engine has no corresponding password path |

### 6.4 Creation, Merging, and Large Documents

- Create blank DOCX, XLSX, and PPTX documents.
- DOCX provides append operations for text, paragraphs, headings, images, tables, hyperlinks, page breaks, fields, and bookmarks.
- Merge DOCX documents; the CLI can normalize multiple input formats and merge them into a DOCX output.
- OPC containers use lazy parsing and load XML or media parts on demand.
- Preview generation can proceed page by page; layout invalidation can begin at the affected page.
- XLSX, XLS, PPTX, and PDF have format-specific incremental or specialized writing paths. Exact behavior is determined by each implementation.
- OFD is a ZIP container whose central directory sits at the end of the file, so it cannot append an incremental update the way PDF does; it can only repack the whole package. Unchanged members are copied as their original compressed streams, so "repack" is not "re-encode".

## 7. Format-Specific Capabilities

### 7.1 Word and Other Flow Documents

**DOCX / DOCM / DOTX / DOTM**

- Parse WordprocessingML, styles, numbering, headers and footers, relationships, and media parts.
- Read body content and structures including paragraphs, character runs, tables, images, fields, bookmarks, and hyperlinks.
- Support pagination, columns, sections, page settings, Chinese line-breaking rules, and table pagination.
- Provide SVG, PNG, and JPG rendering, together with export paths for PDF, HTML, DOCX, OFD, PPTX, EPUB, and MOBI. DOCX and OFD support bidirectional high-fidelity format conversion.
- Support text, paragraph, layout, media, table, and annotation operations.
- Serialization rebuilds affected XML parts according to the implementation strategy; unchanged parts can retain their original bytes.
- Support accepting or rejecting tracked revisions.

**DOC / DOT**

- Parse OLE2 containers, FIB, CLX Piece Tables, style records, lists, tables, and media.
- Support RC4 / XOR decryption.
- Map the document to an OOXML content model on open and use the flow engine.
- Save as DOCX; binary DOC write-back is not implemented.

**RTF**

- Uses a dedicated RTF layout implementation, including columns, borders, tab stops, and images.
- Editing content is mapped through the RTF-to-DOCX model path.
- Supports writing RTF text back to an RTF file and exporting PDF, HTML, DOCX, PPTX, EPUB, and MOBI.

**ODT / OTT, EPUB, and FB2**

- Parse native containers or semantic structures and map them to the flow content model.
- EPUB chapters are organized by spine order; recognized navigation, CSS, fonts, and image resources can be retained.
- FB2 content is mapped according to semantic structures such as body and section, and FB2 documents can be rebuilt.
- ODT / OTT output is determined by the source package mimetype.
- Exact export targets and preservation behavior depend on the corresponding implementation.

**MOBI / AZW / AZW3 / LIT / CHM**

- Parse their respective containers, records, compressed data, or chapter structures and map them to the flow content model.
- MOBI parsing includes PDB, PalmDOC, and HUFF/CDIC-related data; AZW3 supports reconstruction of KF8 structures.
- LIT and CHM support chapter-content and navigation extraction.
- The current write-back target is DOCX; general serializers for these source formats are not implemented.
- CHW is an index companion file and does not contain the complete content area.

### 7.2 Spreadsheets

**XLSX / XLSM / XLTX / XLTM / XLAM**

- Workbook and worksheets: create, delete, rename, reorder, and manage visibility.
- Cells: read, write, bulk fill, and handle dates and numeric values.
- Formulas: set, retrieve, and calculate formulas; calculation can be disabled by configuration.
- Styles: fonts, fills, borders, alignment, number formats, and text wrapping.
- Structure: merged cells, row and column insertion or deletion, hidden rows and columns, freeze panes, and page breaks.
- Additional features: comments, hyperlinks, data validation, named ranges, tables, filters, sparklines, charts, print settings, and VBA project preservation.
- Support worksheet rendering, PDF/HTML/CSV export, and XLSX serialization.

**XLS**

- Parse workbooks, worksheets, shared strings, formulas, cell values, images, and fonts.
- Support cell editing and export to CSV, XLSX, PDF, and HTML.
- Write-back rebuilds BIFF8 records and packages them in an OLE2 compound document.
- Known losses remain: formulas may be reduced to cached values; rich text, comments, conditional formatting, data validation, charts, images, and pivot tables are not fully preserved.

**CSV**

- Parse rows and columns as text values; CSV has no formula, style, or chart semantics.
- Use the grid engine for viewing and cell editing.
- Source-file write-back is not available. Export edited content to XLSX when persistence is required.

### 7.3 Presentations

**PPTX / PPTM / PPSX / PPSM / POTX / POTM**

- Parse slides, masters, layouts, themes, and relationship parts.
- Support placeholder inheritance, shape text, images, and object layout.
- Support editing shape text and formatting, replacing images, adding or removing slides, reordering slides, and changing theme colors.
- Support slide rendering and PDF, HTML, and PPTX output.
- PPTX write-back uses package serialization.

**PPT**

- Parse OLE2 containers, PowerPoint record streams, slide text, fonts, and images.
- Support RC4 CryptoAPI decryption.
- Current editing support primarily covers shape text.
- Binary PPT write-back is not available. Save changes by exporting to PPTX. Conversion does not guarantee preservation of shapes, images, masters, animations, or notes.

### 7.4 PDF, OFD, and DjVu

**PDF**

- Parse xref tables, objects, dictionaries, streams, and page trees, with tolerance for selected malformed structures.
- Extract text, images, fonts, bookmarks, hyperlinks, embedded files, and form fields.
- Render pages to SVG, PNG, and JPG and retrieve page geometry.
- Support full PDF writing, incremental updates, and linearization-related paths.
- Support highlights, underlines, strikeouts, area markers, vector ink, and AcroForm form filling.
- Support XFDF / FDF import and export, as well as incremental saving.
- Flow re-layout, paragraph editing, and conventional page-layout editing are not provided.

**OFD**

- Parse ZIP containers, OFD.xml, document page indexes, and page content objects.
- Replay text, path, and image objects. Documents with a text layer allow text selection and copying.
- Support SVG, PNG, and JPG rendering, with export paths to PDF, DOCX, and HTML. OFD can be converted to DOCX, and DOCX can be exported to OFD, providing bidirectional high-fidelity conversion.
- Support highlight, underline, strikeout, squiggly, square, circle, and vector-ink annotations written to the in-package `Annots/Annot_0/Annot.xml`. The first write also registers `Annotations/@BaseLoc` in `Document.xml`.
- Support document write-back. When the annotation table is unchanged, the bytes read at open time are returned as-is (byte-identical). When it has changed, the whole package is repacked: only the annotation member (plus `Document.xml` on the first write) is replaced, every other member is copied byte for byte as its original compressed stream, member order is preserved, and new members are appended at the end.
- Before returning, the repacked output is parsed again and its page count is checked. A package that cannot be read back, or whose page count changed, fails the save instead of producing a half-written file.
- OFD form filling is not implemented; a `formFill` request for OFD is rejected with `not_integrated`. This limitation does not apply to PDF AcroForm forms.
- Known cost 1: repacking necessarily changes the package bytes, so electronic-seal digests under `Signs/` no longer match. Editing and signing are mutually exclusive; unchanged members still keep identical compressed bytes.
- Known cost 2: annotation `PageRef` uses a 1-based page ordinal, not the GB/T "page object identifier".
- Coordinate convention: in-package annotation coordinates are page-local millimeters with a top-left origin and Y pointing down; display space uses points. Conversion happens only in `ofd.MMToPt` and `ofd.PtToMM` — different units, no Y flip.

**DjVu**

- Decode IW44 / JB2 page images and render pages.
- OCR text geometry can provide an auxiliary layer for selection and copying.
- Support page metadata and export paths to PDF, HTML, and DOCX.
- No incrementally writable object model is provided; annotations, forms, and write-back are therefore unavailable.

### 7.5 Comics and SuperStar PDG

**CBZ / CBR**

- CBZ uses ZIP; CBR uses a pure-Go RAR decoding implementation.
- Pages are ordered by natural filename sorting, with one image per page.
- Support per-page SVG, PNG, and JPG rendering, including single-page output.
- Solid RAR archives require sequential decompression and have limited random-access performance. Multi-volume archives require all volumes.
- RAR archives with encrypted headers are not currently supported.
- These formats have no structured document body model and therefore do not support document editing or write-back.

**PDG / PDZ**

- Detect ZIP packages, RAR packages, and individual PDG page files.
- Organize pages according to SuperStar reading order, including covers, front matter, body pages, and appendices.
- Retain failed pages in the page index and report errors when rendering them, preventing silent page-number shifts.
- Current support covers clear-image editions. Legacy 00H / 02H encodings and mixed editions with text layers are outside the supported scope.
- Structured body editing and container write-back are not available.

### 7.6 Lightweight Text and Windows Metafiles

**HTML / Markdown / TXT**

- HTML supports DOM or fragment parsing and style handling.
- Markdown supports CommonMark / GFM and a semantic HTML output path.
- TXT is treated as unmarked text.
- These formats currently open through static preview paths and do not provide structured editing in the document editor.
- Markdown also has a separate AI text-tool path; it is independent of the document layout engine.

**EMF / WMF**

- These are graphics record streams, not paragraph-oriented document formats.
- Support SVG and raster rendering, as well as partial text extraction.
- Conversion and inspection are available through the CLI; a general document-opening path is not currently provided.

## 8. Serialization and Export

Serialization and export have different semantics:

- **Save:** persist edits to the source-format container, or rebuild a valid file in that source format.
- **Export / Save As:** convert the current document to another format and create a new file. This must not be treated as source-format write-back.

| Source format | Source-format write-back | Main export targets | Notes |
|---|---|---|---|
| DOCX | Yes | PDF, HTML, PPTX, EPUB, MOBI, OFD | Rebuild affected parts as needed; high-fidelity DOCX → OFD conversion |
| DOC | No | DOCX, PDF, HTML, PPTX, EPUB, MOBI | Converted to OOXML |
| RTF | Yes | DOCX, PDF, HTML, PPTX, EPUB, MOBI | RTF serialization |
| ODT / OTT | Yes | DOCX, PDF, HTML, EPUB, MOBI | Output follows source mimetype |
| EPUB | Yes | PDF, HTML, DOCX, PPTX, MOBI | OCF reconstruction |
| FB2 | Yes | PDF, HTML, DOCX, PPTX, EPUB, MOBI | Its save path differs from the unified export target list |
| MOBI / AZW3 / LIT / CHM | No | DOCX, PDF, HTML, PPTX, EPUB, MOBI | Save result is DOCX |
| XLSX | Yes | CSV, PDF, HTML | Workbook serialization |
| XLS | Yes | XLSX, CSV, PDF, HTML | BIFF8 reconstruction; lossy |
| CSV | No | XLSX, PDF, HTML | Export edited content |
| PPTX | Yes | PDF, HTML | Package serialization |
| PPT | No | PPTX, PDF, HTML | Upgrade to PPTX |
| PDF | Yes | DOCX, HTML, EPUB, MOBI | Incremental update |
| OFD | Yes (File ▸ Save) | DOCX, PDF, HTML | High-fidelity OFD → DOCX conversion; native OFD save still uses whole-package repacking |
| DjVu | No | Format-specific export paths | Not included in the unified Save As target list |
| CBZ / CBR / PDG | No | Image output | No structured document-body export |

Image output uses a separate target set. Whether a format supports image export and whether multiple pages can be packaged must be verified against the corresponding command and API.

OFD's native write-back entry point is File ▸ Save and is used to persist OFD annotations and ink through whole-package repacking. Separately, the DOCX exporter now generates OFD, so both DOCX → OFD and OFD → DOCX conversion paths are available. This does not imply that every source format can be exported to OFD; availability remains limited to formats supported by the registered exporters.

## 9. Editing Models and Consistency

### 9.1 Editing Scope by World

| Document world | Main editing operations | Save semantics |
|---|---|---|
| flow | Text, paragraphs, layout, media, tables, annotations, and supported revision operations | Format-specific write-back or converted output |
| grid | Cells, formulas, styles, row and column structure, charts, and print settings | Spreadsheet-specific serialization |
| canvas | Shape text, object properties, images, slide structure, and themes | Presentation-specific serialization |
| fixed | PDF annotations, ink, and form filling; OFD annotations and ink | PDF incremental update; OFD whole-package repack; DjVu, CBZ, CBR, and PDG reject unsupported operations |

### 9.2 Server-Side Consistency

- The server validates every edit request. Client-side button visibility is not an authorization mechanism.
- Batch changes are transactional; a failed batch must not leave partially applied state.
- Receipts report the result, affected pages, and dirty regions.
- Supported formats provide undo, redo, snapshot comparison, and rollback as implemented.
- Annotation and form writes validate parameters and targets before committing changes.
- Read-only sessions expose only permitted operations such as viewing, text selection, and export.

## 10. Product Integration Surfaces

PenPilot exposes the same kernel capabilities through multiple integration surfaces.

### 10.1 CLI

The CLI covers metadata inspection, text and media extraction, rendering, export, creation, document merging, preview, and spreadsheet operations. Common command groups include info, mime, encrypted, text, paragraphs, fonts, images, render, page.count, render.page, export.*, create, and doc.merge. See cmd/README.md for the authoritative command and option reference.

### 10.2 Embedded Editor

The editor consists of the kernel, a bridge layer, the editor model, and the host shell. Its toolbar is driven by the capability tier and allowedOps returned from /api/editor/info. Save, Save As, export, and print use shared interfaces. The editor supports read-only sessions, multiple document sessions, status feedback, and on-demand font loading.

### 10.3 Desktop Application

The Electron application manages the backend process, health checks, lifecycle, and desktop file access. Configuration, sessions, logs, snapshots, and RAG indexes are stored under the user data directory. The frontend communicates with the backend through stable HTTP interfaces.

### 10.4 VS Code Extension

The extension uses customEditors for supported document types and connects to a local PenPilot service. Integrated Language Model Tools can read the active document, perform supported edits, and save changes in the current PenPilot session. OOXML part editing uses an in-memory virtual file system and does not require temporary files. Markdown, HTML, and TXT remain with VS Code's native text editor.

### 10.5 dsh Agent Plugin

The dsh plugin connects to the PenPilot backend through a sidecar and provides entry points for document opening, session management, tool discovery, tool invocation, export, scanning, RAG search, and shutdown. The server generates the available tools dynamically according to the document format, session, and capability state. Hosts must not assume a fixed tool list.

### 10.6 Native SDK

The native SDK exposes a stable C ABI (currently ABI v1) through a header and platform dynamic libraries. Existing integrations include Python, Node.js, Go, and Vue. ABI v1 focuses on rendering, metadata inspection, and capability discovery; it does not expose the full editing, annotation, or form workflows. Consult the SDK documentation for its supported-format scope.

### 10.7 HTTP API

| Interface | Responsibility |
|---|---|
| /api/editor/bootstrap | Initialize an editor session |
| /api/editor/info | Return format, capability tier, allowed operations, and session information |
| /api/editor/page, feed | Page data, font subsets, progress, and event streams |
| /api/editor/edit | Structured editing entry point |
| /api/editor/annot, forms | Annotation and form operations |
| /api/editor/save, export | Serialization and export |
| /api/editor/snapshot | Snapshot, comparison, and rollback |
| /api/editor/ai/tools, tool, chat | AI tool discovery, execution, and conversation |
| /welcome/open, scan, rag/* | Document opening, scanning, and local retrieval |

API parameters, response structures, and compatibility guarantees are defined by the corresponding implementation and API documentation.

## 11. AI-Native Document Operations

PenPilot exposes AI document operations through controlled tool calls. A model can read a document, prepare a change plan, and submit operations through the kernel; it does not bypass the kernel to modify an active document file directly.

A typical execution path is:

**Model request → Tool argument validation → Capability and permission checks → Change transaction → Structured receipt → Session refresh**

### 11.1 Tool Organization

AI tools cover document structure and reading, text and paragraphs, tables, headers and footers, images and media, annotations, spreadsheets, presentations, PDF, file management, export and rendering, and transaction control.

The number of tools registered in code is not the number available in an individual session. The server generates the effective tool list according to the document format, editing model, session state, and planning state.

### 11.2 Execution Controls

| Mechanism | Semantics |
|---|---|
| planning | Build an operation plan or preview without committing changes |
| apply | Explicitly request execution of the planned operations |
| allowAll | Explicitly authorize high-risk operations; permissions must not be broadened by default |
| Structured receipts | Return operation results, location data, and context for confirmation or rollback |
| Capability enforcement | Both tool discovery and execution are constrained by capability checks |
| Addressing separation | Document sessions and source-text tools use their respective addressing conventions and must not be mixed |

Tool discovery, execution environment, and transaction handling must use the same underlying definitions. This prevents tools from being advertised but unavailable, or execution paths from bypassing capability checks.

## 12. Layout and Rendering

### 12.1 Flow Layout

Flow layout includes content-model parsing, font metrics, line breaking, line and paragraph box calculation, pagination, and page-geometry generation. Chinese typography requires line-start and line-end constraints and punctuation compression. Table layout also handles column-width allocation, row heights, page breaks, and merged cells.

Floating objects are positioned relative to anchors, pages, or margins and participate in layout according to their wrapping rules. Fixed-page documents do not pass through flow layout; their source-defined page geometry is replayed.

### 12.2 Display Lists and Rendering Backends

The drawing stage first produces a device-independent display list, which is then consumed by different output backends. Display-list operations include text, images, paths, clipping, transforms, and transparency.

| Backend | Purpose |
|---|---|
| SVG | Vector preview and web embedding |
| PNG / JPG / BMP / GIF / TIFF | Raster preview, thumbnails, and printing |
| PDF | Document export |
| HTML Canvas | Editor page display |
| Encoded asset passthrough | Preserve original image encoding where applicable and avoid unnecessary transcoding |

### 12.3 Large-Document Handling

Lazy package parsing, progressive layout, incremental invalidation, segmented parsing, and page-by-page output are used to control memory consumption and first-page latency. Avoidance of temporary files and incremental serialization depend on the format and execution path.

## 13. Engineering and Quality Assurance

| Mechanism | Objective |
|---|---|
| Single capability matrix | Keep format, world, tier, engine, and operation definitions consistent |
| Compile-time interface assertions | Detect critical interface incompatibilities during compilation |
| Capability consistency tests | Verify agreement between tool discovery, execution paths, and rejection codes |
| Capability-key tests | Distinguish editing-model availability from incremental-save support |
| Container detection tests | Verify format boundaries for OOXML, ODF, OCF, OFD, CBZ, and PDG |
| Rendering regression tests | Detect layout and drawing changes through image comparison |
| Corpus regression tests | Record crashes, timeouts, and output differences by format |
| Performance baselines | Track time and memory for parsing, layout, rendering, and export |
| Rejection-path tests | Verify unsupported operations are rejected and supported operations are not incorrectly blocked |

## 14. Support Boundaries and Known Limitations

### 14.1 Source-Format Write-Back Limitations

- DOC, MOBI, AZW3, LIT, and CHM currently save as DOCX.
- PPT does not support source-format write-back; export edited content to PPTX.
- CSV does not support source-file write-back; export edited content to XLSX.
- DjVu, CBZ, CBR, and PDG do not currently support document write-back.
- Native OFD save supports whole-package repacking for annotations and ink, but repacking changes the package bytes and invalidates electronic-seal digests. DOCX ↔ OFD conversion is a separate cross-format workflow and should not be confused with annotation write-back to the original OFD package.

### 14.2 Unsupported or Explicitly Rejected Inputs

| Input | Reason or handling |
|---|---|
| ODS / ODP / ODG | Outside the currently supported document models; similar container structure alone is not sufficient to parse them as ODT |
| FODT | Flat XML is outside the current ODT ZIP parsing path |
| ODM | Master-document semantics differ |
| Legacy PDG 00H / 02H | Proprietary encoding is not integrated into the current pure-Go decoder |
| Mixed or text-layer PDG editions | Outside the current support scope |
| RAR with encrypted headers (-hp) | No corresponding password-processing path |
| Incomplete multi-volume RAR | All required volumes must be present |
| CHW | Index-only companion file; content resides in the corresponding CHM |
| EPS export | No suitable pure-Go EPS writer is currently available |
| EMF / WMF document opening | CLI conversion is available, but there is no general document-opening path |

### 14.3 Lossy Conversion

| Scenario | Known impact |
|---|---|
| XLS write-back | Formulas may be reduced to cached values; some rich text, comments, validation, charts, images, and pivot tables are not preserved |
| PPT to PPTX | Shapes, images, masters, animations, and notes may be lost; current conversion primarily retains slide text and dimensions |
| Fixed-page to flow conversion | Page layout is generally mapped into flow content. DOCX ↔ OFD now has a high-fidelity conversion path, although complex objects, font substitution, and semantic differences can still affect individual documents |
| Flow to grid or canvas conversion | Semantics cannot be mapped completely between different models; only visible text may remain |
| Solid RAR comics | Random access is limited; page dimensions may be normalized using the first page box |
| OFD repack write-back | Package bytes change, so electronic-seal digests no longer match; unchanged members keep identical compressed bytes |
| Other cross-format conversions | Preservation of fonts, styles, objects, and metadata depends on the source, target, and converter implementation |

### 14.4 SDK and Build Constraints

- ABI v1 primarily covers reading, rendering, and capability inspection; it is not equivalent to the complete kernel API.
- The default pure-Go build uses CGO_ENABLED=0. Real ONNX-based RAG inference requires the ragcgo build tag and the corresponding toolchain.
- Building a native library with buildmode=c-shared requires a C toolchain for the target platform.
- The Electron and VS Code extensions depend on the built editor/dist assets. Release packages must include the generated frontend resources.

## 15. Related Documentation

### Book Repository

| Document | Description |
|---|---|
| office-kernel/README.md | Design and implementation of the document kernel |

### Kernel Repository

The following paths are relative to the PenPilot kernel repository root:

| Path | Description |
|---|---|
| README.md | Project overview, supported formats, and public APIs |
| capability/format.go | Format capability matrix |
| capability/capability.go | Document worlds, tiers, operation atoms, and rejection codes |
| capability/surface.go | Product UI capability topology |
| cmd/README.md | CLI commands and options |
| editor/README.md | Embedded editor |
| ui/README.md | Electron desktop application |
| vscode/README.md | VS Code extension |
| dsh/README.md | Agent plugin and sidecar |
| open/README.md | Native SDK and ABI |

---

This document describes the current implementation. Supported formats, capability tiers, and operation permissions may change as the code evolves. For integration work, verify the capability matrix, format implementation, API definitions, and relevant tests together.
