---
title: "Core Concepts and Technical Principles"
sub: "Preface"
vol: "Preface"
vol_short: "Preface"
order: -2
book: true
lang: en
level: "Introductory"
date: "2026-11-28"
desc: "Eight foundational concepts used throughout the book: package structure, document layout, font metrics, data models, display lists, element addressing, model collaboration, and transaction management."
tags: ["Office", "Document Engine"]
prereq: "None"
goals:
  - "Identify the document-processing layer addressed by each of the eight concepts"
  - "Understand their applicability, implementation constraints, and exceptions"
nav_next: "/en/office-kernel/part00-intro.html"
nav_next_title: "Chapter 1: Overview of Document Processing Engines"
---

# Core Concepts and Technical Principles

> **Navigation:** [Full contents]({{ '/en/catalog.html' | relative_url }})
>
> **Reading note:** These eight concepts recur across several technical areas of the book. Review their definitions before reading the main chapters to establish a consistent understanding of the terminology and design discussions that follow.

Each concept is presented in terms of its definition, relevant technical constraints, scope of applicability, and exceptions, followed by references to the corresponding sections of the main text.

---

## Concept 1: OPC Package Structure and Part Relationships {#mm-1}

OOXML files are commonly packaged in ZIP containers. The parts within a package are connected through content-type declarations and relationship files. Missing declarations or references can prevent a document from being parsed or opened correctly.

| Manifest | File | Purpose |
|---|---|---|
| Content types | `[Content_Types].xml` | Declares the MIME type associated with each part or file extension |
| Package-level relationships | `_rels/.rels` | Declares the package-level references to starting parts |
| Part relationships | `word/_rels/document.xml.rels`, etc. | Declares references between parts, such as document-to-image, header, and comment relationships |

**This structure enables raw-data pass-through through `OpenRaw`:** when a target part is modified, only that part's data needs to be replaced; other parts do not need to be decompressed and recompressed. The relevant implementation pattern is `zip.File.OpenRaw()` → `zip.Writer.CreateRaw()` (see [14.5](part13-methodology.html#ch-14-5)). For example, changing a small amount of text in a document containing 190 MB of image resources does not require those images to be re-encoded.

**Scope and constraints:** Content-type declarations, relationship entries, and actual parts must remain consistent. When deleting a part, remove or update every relationship that targets it. Deleting only one side of the reference can cause Word to report that the file is damaged. See [Case 4](postmortems.html#pm-4).

**Main text:** [3.1 ZIP Containers and OPC Package Structure](part02-foundation.html#ch-3-1)

---

## Concept 2: Document Layout Models and Their Classification {#mm-2}

Documents can be classified into four layout models according to how content is arranged and objects are positioned. The classification is not based on file extensions; it is based on **how page layout and object positions respond when content changes**.

| Layout | Representative formats | Behavior when content is added |
|---|---|---|
| **flow** | DOCX, RTF, HTML | Content is arranged continuously in reading order. Subsequent content is reflowed when earlier content is added or its dimensions change. Page size, margins, and line spacing constrain layout. |
| **grid** | XLSX | Content is organized in rows and columns. Cell dimensions are controlled by row heights and column widths. Overflow behavior depends on cell formatting and the state of adjacent cells. |
| **canvas** | PPTX | Objects are positioned primarily by page coordinates rather than by global reflow of a continuous text stream. Stacking order is determined by rules such as element order in the shape tree. |
| **fixed** | PDF, CBZ, PDG | Page layout is fixed by the source file and is generally presented as page content. Editing may add annotations or overlays, but this is not equivalent to reflowing the original content structure. |

**Different layout models require different update mechanisms.** A text change in a `flow` document may reflow subsequent content; a change in a `grid` document is usually limited to the affected cells and their layout region; objects on a `canvas` are updated primarily through their own coordinates and dimensions ([11.12](part10-layout.html#ch-11-12)).

**Scope and exceptions:** A single file may contain content with different layout characteristics. For example, shape text (`a:txBody`) in PPTX has line-wrapping behavior similar to `flow`, while a PDF Form XObject can be treated as a local drawing region. Layout characteristics can therefore be nested; file type alone is not a sufficient classification criterion.

**Main text:** [2.2 Document Layout Models and Their Organization](ch01-format-map.html#ch-2-2), [11.12](part10-layout.html#ch-11-12)

---

## Concept 3: Font Metrics and Text Line-Breaking {#mm-3}

Latin text and Chinese text follow different line-breaking rules, but both must ultimately be handled by a unified line-box layout calculation.

- **Latin text:** Horizontal glyph advances are generally obtained from the font's `hmtx` table and should be calculated from font metrics. `hmtx`, `hhea`, and `OS/2` describe different aspects of font metrics. Mixing their values can produce incorrect line heights or glyph positions. In the experiments documented in this book, the observed discrepancy was approximately 2 pt ([11.2](part10-layout.html#ch-11-2)).
- **Chinese text:** In addition to glyph widths, line-start and line-end restrictions must be enforced. For example, punctuation such as `，。）》` should not appear at the beginning of a line, while characters such as `（《` should not appear at the end. Common techniques include punctuation compression and punctuation hanging: the former reduces the width occupied by punctuation; the latter permits punctuation to extend beyond the line boundary ([11.3](part10-layout.html#ch-11-3)).

**These rules also affect the calculation of `balanceSBCS`.** Under the relevant specification, `U+0020` may require width balancing under certain conditions when adjacent to CJK characters. Consequently, the actual width of consecutive spaces used for alignment can depend on neighboring characters. One incident documented in this book involved a telephone number shifting approximately 26 pt to the left and overlapping an icon. See [Case 1](postmortems.html#pm-1).

**Scope and constraints:** Line breaking must account for grapheme clusters rather than treating each Unicode code point as an independent unit. Hyphens, zero-width spaces, and emoji variation sequences must also be handled; a single visible character may consist of multiple code points.

**Main text:** [11.2](part10-layout.html#ch-11-2), [11.3](part10-layout.html#ch-11-3)

---

## Concept 4: Layered Document Data Models {#mm-4}

The document is represented internally in three layers, each with a defined responsibility and access boundary.

| Layer | Representation | Responsibility |
|---|---|---|
| Semantic layer | DOCX package and its XML parts | Authoritative source of document content and structure; editing results must ultimately be reflected here |
| Editing layer | `ast` / `edit` | Manages editing operations and their state, including dirty flags, revisions, and comments |
| Contract layer | `celement` | Exposes a read-only document view and editing-operation contracts to the front end; the front end does not access the semantic layer directly |

**Data-flow constraint:** Semantic structures in the document package are successively projected into editing-layer state and contract-layer data for the front end. Layout output must not be used as the reverse source of semantic structure. For example, text that visually appears to be a heading does not necessarily have heading semantics in the document model ([10.1](part09-model.html#ch-10-1)).

**Scope and constraints:** The contract layer may return editing operations through `CE JSON`, but it must not write rendered output back as semantic data. Replacing the original semantic structure with layout or rendering output can cause formatting loss or changes in the document's appearance after saving.

**Main text:** [10.1 Layering the Semantic Source of Truth](part09-model.html#ch-10-1)

---

## Concept 5: Display Lists and Multi-Backend Rendering {#mm-5}

The layout stage does not output final pixels. It produces a display list consisting of drawing instructions in the form `Op{Kind, BBox, Params}`.

- The layout engine determines each `Op` type, position, color, and associated parameters.
- Backends for bitmap rendering, PDF export, and printing consume the same display list to generate their respective outputs.

**This design provides a unified representation of drawing instructions across output targets.** Sharing one display list across multiple backends helps reduce semantic differences between their implementations ([12.1](part11-render.html#ch-12-1)). An `Op` stores geometry in points (`pt`) and transformation matrices rather than fixed pixels, allowing it to be consumed by backends with different canvas sizes and DPI settings.

**Scope and constraints:** Each backend still requires target-specific adaptation. Bitmap rendering requires pixel alignment; PDF export involves font subsetting; print output must account for the target DPI. Sharing a display list therefore does not guarantee identical final pixels. Consistency must be validated at the appropriate level for the comparison being performed ([17.2](part16-sandbox-diff.html#ch-17-2)).

**Main text:** [12.1](part11-render.html#ch-12-1)

---

## Concept 6: Semantic Addressing and Geometric Addressing {#mm-6}

Document locations can be represented in two ways with different semantics; the two forms are not interchangeable.

| Type | Example | Characteristics |
|---|---|---|
| Semantic address | The second run in the third paragraph | Can identify semantic content and support references across operations while the relevant document structure remains unchanged |
| Geometric address | A page region in the hit map, such as a line at y=412 | Depends on the current layout state and may become invalid after reflow; primarily used for pointer hit-testing and selection |

**The two address types should be queried and converted through separate interfaces.** Treating a geometric position as a semantic address can cause the selected content to differ from the content at the clicked location ([10.7](part09-model.html#ch-10-7)).

**Scope and constraints:** Semantic addresses constructed from structural positions such as paragraph indices can also change after editing. Inserting a paragraph earlier in the document, for example, changes the original third paragraph into the fourth. Stable cross-operation references require immutable node IDs ([15.2](part14-ai-bridge.html#ch-15-2)).

**Main text:** [10.7](part09-model.html#ch-10-7), [13.4](part12-edit-product.html#ch-13-4)

---

## Concept 7: Responsibilities of the Deterministic Kernel and Probabilistic Models {#mm-7}

The document kernel executes operations according to explicit rules, whereas a language model produces probabilistic outputs from its inputs. They have different responsibilities and must not replace one another.

- The model generates structured parameters, such as a `selector` and a color value, to describe the target object and desired property.
- The kernel executes the modification and checks document structure before writing the file (`editorOoxmlMemCheckPackage`).
- The model does not directly modify OOXML text or file structures.

**Constraining input types reduces ambiguity.** For example, `batch_update_styles` accepts color values only in `#RRGGBB` format. This avoids multiple representations of a term such as “yellow,” including `yellow`, `#FFFF00`, and `#ff0` ([Chapter 16](part15-agent-tools.html)).

**Scope and constraints:** A model may still generate a large number of operations in a single call or repeat the same operation over multiple turns. The system therefore needs limits on operations per step, maximum call rounds, and a circuit breaker for stalled execution ([16.1](part15-agent-tools.html#ch-16-1)).

**Main text:** [Chapter 15](part14-ai-bridge.html), [Chapter 16](part15-agent-tools.html)

---

## Concept 8: Transaction Management and Rollback {#mm-8}

Batch editing should be committed as a transaction. The basic sequence is to create a snapshot, execute operations, validate document structure, and then either persist the changes or roll them back.

- `BeginBatch` creates a compensating snapshot for recovery.
- Before commit, `editorOoxmlMemCheckPackage` checks the XML structure, part relationships, and content-type declarations.
- If validation fails, `RollbackBatch` restores the data covered by the snapshot.

**Compensating rollback is not equivalent to a complete undo.** `RollbackBatch` covers only the data that can be restored from its snapshot, such as the body block tree and character-stream mapping. Changes spanning multiple parts—for example, comments written to `comments.xml` or headers written to `header1.xml`—are outside this rollback scope and require compensating handling by the relevant tools during execution ([17.1](part16-sandbox-diff.html#ch-17-1)).

**Scope and constraints:** Once a change has been written to the package, it cannot be restored from a snapshot unless the relevant original data was retained. `PictureSnapshot` records original bytes before modification and provides a recovery basis for the corresponding resources.

**Main text:** [17.1](part16-sandbox-diff.html#ch-17-1), [13.2](part12-edit-product.html#ch-13-2)

---

## Concept Index

| Reading topic | Recommended reference |
|---|---|
| Chapters 2–3: formats and containers | [Concept 1: OPC Package Structure and Part Relationships](#mm-1) |
| Chapters 2 and 11: layout and typesetting | [Concept 2: Document Layout Models and Their Classification](#mm-2) |
| Chapter 11: line breaking and metrics | [Concept 3: Font Metrics and Text Line-Breaking](#mm-3) |
| Chapter 10: model layering | [Concept 4: Layered Document Data Models](#mm-4) |
| Chapter 12: rendering output | [Concept 5: Display Lists and Multi-Backend Rendering](#mm-5) |
| Chapters 10 and 13: addressing and hit-testing | [Concept 6: Semantic Addressing and Geometric Addressing](#mm-6) |
| Chapters 15–17: AI collaboration and transactions | [Concept 7: Responsibilities of the Deterministic Kernel and Probabilistic Models](#mm-7); [Concept 8: Transaction Management and Rollback](#mm-8) |
