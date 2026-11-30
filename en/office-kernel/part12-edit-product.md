---
title: "Chapter 13 — Document Editing System Design and Implementation"
sub: "13"
vol: "Volume IV · Document Editing and Engineering Quality"
vol_short: "Volume IV · Editing and Quality"
order: 12
book: true
lang: en
date: "2026-11-28"
desc: "Covers structured document editing, interaction models, file write-back, saving and persistence, collaboration, capability gates and host integration."
tags: ["Office", "Document Engine", "Editing"]
nav_prev: "/en/office-kernel/part11-render.html"
nav_prev_title: "Chapter 12 — Document Graphics Rendering and Output Backends"
nav_next: "/en/office-kernel/part13-methodology.html"
nav_next_title: "Chapter 14 — Engineering Quality Assurance and Verification"
level: "Advanced"
prereq: "Chapters 10 and 12"
goals:
  - "Implement structured editing using text runs as the basic formatting unit"
  - "Implement interaction mechanisms such as hit testing, text selection and drag operations"
  - "Establish document write-back and fidelity verification, with explicit modification scope and preservation of unchanged content"
---

# Chapter 13 — Document Editing System Design and Implementation

The preceding chapters introduced document parsing, model construction, layout and rendering. This chapter addresses document editing, writing modifications back to files, and integrating the editing system into application environments.

The discussion begins with two questions: editing granularity and the source of data used for saving. Character-format properties are generally attached to runs, so text editing must account for run boundaries. Saving, however, must be based on the document's semantic model, not on the rendered page image. Rendering is derived from semantic content and layout parameters; it cannot replace the original document structure as the source for write-back.

> **Concept reference:** The distinction between semantic addressing and geometric addressing is described in [Core Concept 6]({{ '/en/office-kernel/mental-models.html#mm-6' | relative_url }}). Positional indexes may change when document structure changes, while page coordinates are affected by re-layout. Editing operations must select the appropriate addressing method for the task. Related failure cases are discussed in [Case 5]({{ '/en/office-kernel/postmortems.html#pm-5' | relative_url }}) and [Case 8]({{ '/en/office-kernel/postmortems.html#pm-8' | relative_url }}).

---

## 13.1 Structured Editing Model {#ch-13-1}

> **Prerequisite:** [10.2 Element Model]({{ '/en/office-kernel/part09-model.html#ch-10-2' | relative_url }}) · [10.7 Index Spaces]({{ '/en/office-kernel/part09-model.html#ch-10-7' | relative_url }})
> **Related:** [13.2 Write-Back](#ch-13-2) · [13.6 Saving and Persistence](#ch-13-6)

### Engineering Problem

When text is inserted or deleted, the scope of the model change depends on the insertion position, text-run boundaries and operation type:

| Case | Minimum change |
|---|---|
| Insert within a run | Modify the run's `Text` content |
| Insert across a run boundary | Adjacent runs may be merged when formatting and semantic conditions permit |
| Delete a selection | May affect multiple runs, and may cross paragraphs or table cells |
| Modify local formatting | Split runs at selection boundaries, then update the properties of the target fragments |

### Basic Constraints of the Editing Model

```
1. Paragraph children must conform to the inline-content types defined
   by the document model (such as runs, images and fields).
2. Run-level formatting applies to the text range contained by that run.
3. If an editing operation changes the structure or formatting boundaries,
   split or merge runs accordingly while maintaining model constraints.
4. Editing operations should produce traceable change records for undo,
   redo and collaboration.
```

A run is a text fragment that carries a shared set of formatting properties. This does not mean that every edit must treat an entire run as indivisible. When only part of a run's characters are reformatted, the run should be split at the selection boundaries and the corresponding fragment updated.

### Revisions and Dirty Flags

```go
type Revision struct {
    Seq    int        // monotonically increasing
    Op     string     // insert / delete / setProps / moveNode
    Target Selector   // semantic address
    Before, After any
}
```

`dirty` and `revision` represent different kinds of state. A dirty flag identifies derived results or persisted content that must be updated. A revision records the operation type, target and before/after state. They must not replace one another: an undo operation may require re-layout without discarding the change history.

### Comments and SDTs

Comment anchors and structured document tags (`w:sdt`) may both be associated with content ranges or node structures:

```xml
<sdt><sdtPr>…</sdtPr><sdtContent>…actual content…</sdtContent></sdt>
```

Editing must follow the corresponding OOXML structure and anchor rules. Moving or rebuilding nodes must not damage comment ranges or content-control boundaries. Markers such as `w:proofErr` should also be preserved within the supported scope; see [4.2]({{ '/en/office-kernel/part03-ooxml.html#ch-4-2' | relative_url }}).

### Implementation Risks and Verification

| Pitfall | Symptom | Verification |
|---|---|---|
| Split runs excessively | Text is divided into a large number of fragments | Organize runs by formatting boundaries; split and merge appropriately during editing |
| Conflate dirty flags and change records | Derived results are not updated after undo | Maintain state and operation history separately |
| Fail to maintain ranges and node relationships | Comment or content-control information is lost or displaced | Update nodes and anchors according to OOXML structure |
| Discard auxiliary markers | Spelling or grammar markers display incorrectly | Preserve supported markers |

---

## 13.2 OOXML Document Modification and Write-Back {#ch-13-2}

> **Prerequisite:** [4.9 Write-Back]({{ '/en/office-kernel/part03-ooxml.html#ch-4-9' | relative_url }}) · [10.3 Idempotence]({{ '/en/office-kernel/part09-model.html#ch-10-3' | relative_url }})
> **Related:** [3.1 OPC]({{ '/en/office-kernel/part02-foundation.html#ch-3-1' | relative_url }}) · [5.5 Format Normalization]({{ '/en/office-kernel/part04-binary-office.html#ch-5-5' | relative_url }})

![Figure 13-2]({{ '/en/office-kernel/assets/fig-13-2-save-granularity.svg' | relative_url }})

*Figure 13-2. Three levels of save granularity and the differences that may be acceptable in a round trip.*

### Engineering Problem

Users generally expect that after modifying part of a DOCX file, other content not involved in the edit should remain as unchanged as possible. If the entire XML part is re-serialized, representation details such as attribute order, whitespace and namespace prefixes may change. Some unrecognized extension content may also fail to survive.

### Minimal-Change Strategy

```
1. On read: build the semantic model while retaining the original XML
   data or enough information to locate the original nodes.
2. On edit: record the semantic nodes that changed and the scope affected.
3. On save: where possible, update only the affected XML content and
   reuse the original representation for everything else.
```

This strategy requires the original XML or other source data needed for write-back to be retained outside the semantic model.

In this project, `Element.Extension.penpilot.*` can preserve original fragments or information not covered by the semantic model, including `vmlPict`, `sym` and `imageFormat`; see [10.2]({{ '/en/office-kernel/part09-model.html#ch-10-2' | relative_url }}).

### Three Save Granularities

| Granularity | Use | Cost |
|---|---|---|
| Local update | Text or style modification | Requires retained source data and accurate identification of affected nodes |
| Rewrite `document.xml` | Large structural changes | May change comments, whitespace and unmodeled extension content |
| Rebuild the entire package | Format conversion, such as DOC to DOCX | May lose information; the loss should be reported explicitly through a mechanism such as `Losses` |

### Five Potentially Acceptable Round-Trip Differences

The saved result does not necessarily have to be byte-for-byte identical to the source. If document semantics are unchanged, the following representation differences generally do not affect content:

1. Attribute order.
2. Namespace prefixes.
3. Self-closing tag form (`<a/>` versus `<a></a>`).
4. Whitespace and line breaks.
5. Part ordering that does not affect semantics.

Use **structural comparison** to determine whether content and relationships have been preserved, rather than relying only on byte comparison; see [10.3]({{ '/en/office-kernel/part09-model.html#ch-10-3' | relative_url }}).

### Package-Level OPC Consistency Checks

A DOCX file is not merely a collection of XML files. It is an OPC package composed of parts, content-type declarations and relationships. Therefore, a locally valid XML modification does not prove that the package remains valid. The save process should check at least the following constraints:

1. **Part reachability:** starting from the package root relationships, the main document part and its required dependencies can be located.
2. **Relationship integrity:** every internal relationship target exists as a package part. External relationships must be treated as external targets, not as package paths.
3. **Content-type consistency:** each added or replaced part has the appropriate default or override content type.
4. **Identifier scope:** relationship IDs are unique within their relationship part, and references use IDs present in the corresponding relationship table.
5. **Resource-reference integrity:** references to images, charts, themes, styles, comments and other resources are not broken by renaming or deleting parts.
6. **Reopenability:** the saved file can be unpacked and parsed again, and passes the required structural checks.

Relationship-ID uniqueness is scoped to a relationship part; it is not a package-wide global-uniqueness requirement. The same ID string may appear in different relationship parts.

A useful validation sequence has three stages: validate local XML and relationship consistency, validate package-level reference closure, and finally reopen the file through an independent read path. If validation uses only the writer's own parsing logic, a defect shared by the reader and writer may produce a false positive.

### Conditions for Selecting a Save Strategy

“Minimal change” is not an absolute rule for every editing operation. It depends on whether original parts are retained, whether modified nodes can be located reliably, and whether a local update affects other parts. The following conditions can guide the choice of save granularity:

| Condition | Preferred strategy | Main risk |
|---|---|---|
| Only existing text or properties change, and node mapping is reliable | Local update | Incorrect namespace, text escaping or node-boundary handling |
| Paragraph or table structure changes while relationships remain reusable | Rewrite affected XML parts | Loss of unmodeled nodes and extension attributes |
| Multiple parts must be added, removed or rebuilt | Package-level update | Incomplete content types, relationships or resource references |
| Cross-format conversion is required, or source-format information is unavailable | Explicit conversion/export path | Semantic degradation and irreversible loss |

The save operation should also isolate failures. A writer should not corrupt the original data held by a session before a successful commit. Write the output to a temporary target, complete package-level validation, and only then replace the final target. For overwrite operations, the temporary and final files should be on the same file system if atomic rename is relied upon. If the target environment cannot provide that guarantee, the actual commit semantics must be documented.

### Implementation Risks and Verification

| Pitfall | Symptom | Verification |
|---|---|---|
| Rebuild the entire package | Word reports that the file is corrupted | Apply a minimal patch |
| Discard original XML references | Patching is impossible | Retain them when opening |
| Compare bytes only | Tests fail frequently for harmless differences | Structural comparison |
| Reassign relationship IDs | All images disappear | Preserve rIds |

---

## 13.3 Browser-Based Document Editing Kernel {#ch-13-3}

> **Prerequisite:** [12.7 Canvas Backend]({{ '/en/office-kernel/part11-render.html#ch-12-7' | relative_url }}) · [9.3 Markdown Syntax and Parsing]({{ '/en/office-kernel/part08-lightweight-text.html#ch-9-3' | relative_url }})
> **Related:** [13.4 Hit Testing](#ch-13-4) · [13.6 Saving and Persistence](#ch-13-6)

### Engineering Problem

`editor/core` is a layout and editing kernel that runs in the browser. Go logic can interact with JavaScript through `syscall/js` or an equivalent interface. The browser-side implementation must handle presentation of layout results, coordinate conversion and text input.

### Three Responsibilities

```
1. Layout:
   Reuse back-end layout algorithms and font-metric configuration where
   possible, reducing differences between front-end display and export.

2. Coordinates:
   Convert between pt and px, and update the corresponding transformations
   after zoom or viewport changes.

3. Input:
   Receive IME events through a hidden textarea or another input proxy,
   while the editing kernel maintains caret and selection state.
```

### Why the Editor and Export Pipeline Should Share Layout Capabilities

If the front end uses browser DOM layout while the back end uses an independent Go layout implementation, differences in font metrics, line-breaking rules and pagination strategies may cause:

- The front end displays three lines while the exported PDF has four.
- Page-break positions differ.
- Users see an export that does not match the screen preview, which is difficult to explain and diagnose.

The repository therefore uses a shared-layout approach: the front end calls the same logic through WebAssembly or otherwise reuses the same layout code and configuration. Even when the algorithm is identical, differences in font environments and rendering backends may still produce local visual differences.

### Input Event Sequence

```
Input event
  → update semantic model
  → mark affected region
  → perform required incremental layout
  → redraw
  → update caret position
```

Editing should update the model first, then update layout and display from the new state. If the old state is drawn before the model change is committed, the interface may become temporarily inconsistent. During rapid input this can appear as text flicker or caret displacement.

During IME composition (`compositionstart` through `compositionend`), composition updates must be distinguished from committed text. The temporary display state may be updated during composition, with the final text committed when composition ends. If every composition event is submitted as a separate document operation, duplicate history entries, caret displacement or unnecessary layout work may result.

### Implementation Risks and Verification

| Pitfall | Symptom | Verification |
|---|---|---|
| Independent front-end and back-end layout engines | Export differs from screen | Share one implementation |
| Commit during IME composition | Chinese input becomes garbled | Commit at `compositionend` |
| Draw before updating the model | Rapid typing loses characters | Update the model first |
| Fail to recalculate coordinates after zoom | Click positions are offset | Boundary conversion |

---

## 13.4 Geometric Hit Testing and Text-Selection Management {#ch-13-4}

> **Prerequisite:** [10.7 Index Spaces]({{ '/en/office-kernel/part09-model.html#ch-10-7' | relative_url }}) · [12.7 Canvas]({{ '/en/office-kernel/part11-render.html#ch-12-7' | relative_url }})
> **Related:** [13.5 Table Editing and Interaction](#ch-13-5) · [11.11 Incremental Layout]({{ '/en/office-kernel/part10-layout.html#ch-11-11' | relative_url }})

### Engineering Problem

Hit testing maps page coordinates to a text position in the document. The final result usually needs to identify a character gap. This process involves several levels: page, line, text run and glyph.

### Algorithm

```
1. Convert viewport coordinates (px, py) to document coordinates,
   accounting for zoom, page offsets and scrolling.
2. Locate the target page from page-layout geometry, then identify
   the candidate line using line-box geometry.
3. Locate the candidate run within that line using its geometric bounds.
4. Use caret stops supplied by the layout engine, together with their
   logical text offsets, to determine the insertion position.
```

These four steps are **hierarchical location**, not “four binary searches.” In the current implementation, page, line and run levels use geometric-range checks. At the run level, the implementation scans in reverse drawing order to handle overlapping content. Character gaps should be determined from caret stops supplied by the layout engine, not by assuming a one-to-one mapping between glyphs and characters. The visual order of bidirectional text may differ from logical text order, and a ligature may represent multiple characters with one glyph. Hit testing must return a logical text offset with an explicitly defined index unit and boundary affinity.

For the line lengths commonly encountered in this project, a linear glyph scan may be sufficient for interactive performance. If prefix sums or an index structure are introduced, avoid rebuilding them for every hit test. The choice should be based on actual document sizes and performance measurements.

### The Half-Character Decision

The caret should map to the character gap nearest the click position. The region at the start of a line maps to the line start; the region to the right of the final character maps to the end of the current line. Boundary behavior should be consistent with the editor's interaction specification.

The ownership of whitespace to the right of a line's final character must be explicit. If it is mapped to the next line's start, a click near the end of the line may produce an insertion position that differs from the visual expectation.

### Selection Drawing

A selection spanning multiple lines should generally produce one highlight rectangle per line. A selection spanning multiple pages must also be split by page. Drawing order should follow the editor's layer definition; this project uses layer 4; see [12.1]({{ '/en/office-kernel/part11-render.html#ch-12-1' | relative_url }}).

### Focus and Scrolling

Hit testing itself should not implicitly change focus. A browser may adjust scrolling when an element receives focus. When focus is required, `focus({ preventScroll: true })` can be used, but application-controlled scrolling must also be checked; see [12.7]({{ '/en/office-kernel/part11-render.html#ch-12-7' | relative_url }}).

### Implementation Risks and Verification

| Pitfall | Symptom | Verification |
|---|---|---|
| Linear scan across all characters | Clicking in a long line becomes slow | Prefix sums and binary search |
| Assign line-end whitespace to the next line | Clicking at line end jumps to another paragraph | Assign it to the current line |
| Draw a selection as one large rectangle | A multi-line selection covers both ends incorrectly | One rectangle per line |
| Unconditionally focus after hit testing | Page scrolls automatically | Use `preventScroll` and inspect application scrolling |

### Engineering Analysis: What Each of the Three Hit-Testing Levels Calculates

#### 1. Run level: identify the topmost hit object in reverse order

```go
// HitTestPage finds the topmost text run at (x,y) in page coordinates (pt).
func HitTestPage(page Page, x, y float64) Hit {
    runs := page.TextRuns
    for i := len(runs) - 1; i >= 0; i-- {
        r := runs[i]
        if x >= r.X && x <= r.X+r.W && y >= r.Y && y <= r.Y+r.H {
            return Hit{Run: i, Offset: glyphOffsetAt(&r, x)}
        }
    }
    return Hit{Run: -1}
}
```

The loop `for i := len(runs) - 1; i >= 0; i--` is intentional. It follows the relationship **drawing order = z-order**: later runs are drawn on top. If hit testing starts with the earliest run, clicking floating text may select the body text underneath it.

The direction of the hit-test loop and the drawing order are two sides of the same decision.

#### 2. Character level: the midpoint determines the half-character decision

The “choose the nearer gap” rule is implemented as follows:

```go
// CaretStops are supplied by the layout engine and sorted by visual x.
// TextOffset always refers to the logical text sequence.
// One logical offset may have multiple visual stops at bidi boundaries.
if len(r.CaretStops) > 0 {
    for i := 0; i+1 < len(r.CaretStops); i++ {
        left, right := r.CaretStops[i], r.CaretStops[i+1]
        if x < (left.X+right.X)/2 {
            return left.TextOffset
        }
    }
    return r.CaretStops[len(r.CaretStops)-1].TextOffset
}
```

Two details matter:

1. The hit-test criterion should operate on caret stops ordered by visual position, rather than assuming that the glyph array maps one-to-one to logical characters. In bidirectional text, visually adjacent stops may have non-monotonic logical offsets.
2. The final position must come from the final caret stop supplied by the layout engine; it cannot be derived unconditionally as `Offset + 1`. Glyph offsets may count UTF-8 bytes, Unicode code points, UTF-16 code units or another declared unit. Ligatures, combining sequences and extended grapheme clusters also mean that one glyph step is not necessarily one user-perceived character.

If the layout engine does not provide caret stops, a proportional estimate based on run width and code-point count can only be an explicitly marked low-precision fallback. It cannot correctly handle varying glyph advances, bidirectional text, ligatures or combining sequences. The illustrative fallback is:

```go
frac := (x - r.X) / r.W
return int(float64(len([]rune(r.Text)))*frac + 0.5)
```

`len([]rune(...))` counts Unicode code points, not user-perceived grapheme clusters or UTF-16 code units. The proportional estimate avoids treating UTF-8 byte count as character count, but it does not provide the index mapping required for precise editing. Production implementations should use caret stops from the layout engine and convert logical offsets to the index space defined by the editing model.

#### 3. Page level: multi-column pages invalidate the assumption that y is monotonic

The four-step algorithm above has an unstated assumption: **text at the same y-coordinate belongs to the same line**. This holds for a single-column page, but not for a multi-column page. The comment in `display/types.go` addresses this:

```go
// ColumnIndexForX determines which column a text segment belongs to
// (left edge x, width w).
// ECMA-376 w:cols/@w:num specifies the number of columns and
// w:col/@w:w specifies column widths. First test whether the segment
// is inside a column, using the run midpoint to avoid false positives
// caused by the right edge of a left-aligned run extending beyond it.
// In a gutter or outside all columns, snap to the nearest column so
// that clicking in the gutter does not produce no result.
// If cols is empty or contains one column, always return 0.
```

This small function contains three practical decisions:

| Decision | What happens if it is not made |
|---|---|
| Use the **run midpoint** to test column membership | The right edge of a left-aligned run may extend into the right column, causing left-column text to be misclassified |
| **Snap a gutter click to the nearest column** | A click in the gutter returns -1 and the caret disappears |
| Return 0 directly when `len(cols) <= 1` | A single-column page performs an unnecessary loop |

This is a concrete example of [Core Concept 6: Semantic Addressing and Geometric Addressing]({{ '/en/office-kernel/mental-models.html#mm-6' | relative_url }}): the two address systems have separate query functions. Column index and x/y coordinates cannot be used interchangeably. Determine the column first, then perform line-box hit testing within that column.

---

## 13.5 Table Editing and Interaction Mechanisms {#ch-13-5}

> **Prerequisite:** [11.6 Table Layout and Dimension Calculation]({{ '/en/office-kernel/part10-layout.html#ch-11-6' | relative_url }}) · [13.4](#ch-13-4)
> **Related:** [4.5 XLSX]({{ '/en/office-kernel/part03-ooxml.html#ch-4-5' | relative_url }}) · [5.3 XLS]({{ '/en/office-kernel/part04-binary-office.html#ch-5-3' | relative_url }})

### Engineering Problem

Table editing involves cell location, merged regions and selection ranges. The key is to keep the mapping between logical addresses and geometric positions consistent:

```
Cell address: (row, col)          ← zero-based logical address
Row/column span: (rowSpan, colSpan) ← after merging, the logical address
                                     remains the top-left cell
```

### Consistency Across Three Addressing Layers

| Layer | Address |
|---|---|
| Semantic | `(row, col)` |
| Layout | Rectangle |
| User-visible | `A1` / `B3` |

The conversion between `A1` and `(row, col)` should be implemented by one shared interface. Otherwise, different modules may use inconsistent indexing rules.

### Drag-to-Fill

```
1. Selected starting region → extract the pattern (sequence or copy).
2. Drag direction → determine the target region.
3. Extend the pattern along that direction.
4. Edge auto-scroll → scroll when the pointer reaches the viewport edge.
```

During edge auto-scroll, scrolling changes the pointer's coordinates relative to the viewport. If subsequent hit testing continues to use the pre-scroll coordinates, repeated incorrect scrolling may occur. Recalculate coordinates after scrolling and avoid triggering another scroll decision in the same event cycle; see `penpilot-drag-edge-autoscroll-bounce.md`.

### Selecting Merged Cells

When a selection includes merged cells:

```
Every logical (row, col) covered by the selection counts as selected.
When drawing the highlight, draw each merged cell only once.
```

If the “draw once” rule is omitted, overlapping highlights may become progressively darker.

### Implementation Risks and Verification

| Pitfall | Symptom | Verification |
|---|---|---|
| Implement A1 conversion in multiple places | Fill operations are offset | One shared function |
| Do not skip the current edge-scroll cycle | Scrolling oscillates at the edge | Skip after scrolling |
| Highlight a merged cell repeatedly | Selection becomes too dark | Deduplicate |
| Use an incorrect address inside a merged cell | Edit is applied to an adjacent cell | Normalize to the top-left cell |

---

## 13.6 Document Saving and Persistence Workflow {#ch-13-6}

> **Prerequisite:** [10.1 Source of Truth]({{ '/en/office-kernel/part09-model.html#ch-10-1' | relative_url }}) · [13.2 Write-Back](#ch-13-2)
> **Related:** [10.3 Idempotence]({{ '/en/office-kernel/part09-model.html#ch-10-3' | relative_url }}) · [13.10 Build](#ch-13-10)

![Figure 13-6]({{ '/en/office-kernel/assets/fig-13-6-save-sequence.svg' | relative_url }})

*Figure 13-6. Save sequence: the front end submits operations; the back end applies them to its own semantic model, recalculates derived data and writes a minimal patch.*

### Engineering Problem

After the browser editor completes a modification, the change must be submitted to the back end and persisted. One design to avoid is using the complete document state cached by the front end as the direct basis for back-end persistence.

### Correct Sequence

```
1. The front end serializes semantic editing operations and the required
   version and target-location information.
2. The back end validates the operations and version information, then
   applies valid operations to the server-side semantic model.
3. The back end recalculates derived data (numbering, page numbers and indexes).
4. The back end writes a minimal patch according to Section 13.2.
```

This process uses the server-side model as the basis for persistence rather than directly accepting the final state submitted by the client. It helps address several conditions:

- The front end may be using a different version because the user has not refreshed.
- Derived data calculated by the front end (such as numbering and page numbers) may be stale.
- Operations and version information can be used for conflict detection and, where supported, merging; see [13.7](#ch-13-7).

### Save a Copy vs. Overwrite

The current project saves a copy beside the source file and does not overwrite the original by default. This is a product-level behavior contract. The implementation should ensure that:

- The copy name is **predictable**, so tests can assert it.
- The version number participates in naming; see the artifact-name collision issue in [13.10](#ch-13-10).
- Overwriting the original file is an operation that **requires explicit confirmation**.

### Implementation Risks and Verification

| Pitfall | Symptom | Verification |
|---|---|---|
| Front end submits the complete state | Back end receives stale derived data | Submit operations only |
| Back end does not recalculate | Numbering or page numbers are wrong | Recalculate on the back end |
| Overwrite the original directly | User loses the source document | Save a copy |
| Save without changing the version number | Old and new packages overwrite one another | Bump the version |

---

## 13.7 Multi-User Collaborative Editing {#ch-13-7}

> **Prerequisite:** [13.1 Structured Editing Model](#ch-13-1) · [13.6 Saving and Persistence](#ch-13-6)
> **Related:** [10.7 Stable IDs]({{ '/en/office-kernel/part09-model.html#ch-10-7' | relative_url }})

### Engineering Problem

Conflicts are inevitable when multiple users edit the same document concurrently. Document-editing conflicts have three characteristics:

- **High frequency:** text input may generate a large number of consecutive operations.
- **Position sensitivity:** “the fifth character” is no longer the same character after another user inserts text.
- **Structural coupling:** deleting a paragraph may affect all subsequent addresses.

### Two Basic Approaches

| Approach | Characteristics |
|---|---|
| **OT (Operational Transformation)** | A server or peer transforms operations; the transformation functions must satisfy convergence conditions |
| **CRDT** | The data structure provides merge behavior; memory and metadata overhead may be higher |

The repository's `collab/` package uses OT. This choice is related to the current operation model and server architecture. OT and CRDT involve different trade-offs in consistency conditions, operation representation, metadata management and implementation complexity. Resource overhead cannot be determined solely from document length.

### Stable Operation Identifiers

```
Unstable: insert at offset 5       ← after another insertion, 5 is no longer
                                      the same position
More stable addressing: identify the insertion point with stable text/node IDs and left/right anchors, together with a version or operation sequence; for example, `insert between left_id=17 and right_id=18`
```

Therefore, `Element.ID` in [10.2]({{ '/en/office-kernel/part09-model.html#ch-10-2' | relative_url }}) should be stable and unique in collaborative scenarios. IDs may be generated by the client or assigned by the server. The choice should consider collision probability, offline editing and the allocation protocol; neither method should be treated as the only possible solution.

### Snapshots and Log Compaction

Operation logs cannot grow indefinitely. A common strategy is:

```
1. Periodically save a snapshot and its version number.
2. Reclaim logs before the snapshot only after confirming that relevant
   clients no longer depend on the older operations.
3. New participants start from the latest snapshot.
```

Log compaction must account for clients still using older versions, reconnection windows and server retention policies. Reclaiming logs solely according to the minimum version of currently online clients may fail to support long-offline clients when they reconnect.

### Implementation Risks and Verification

| Pitfall | Symptom | Verification |
|---|---|---|
| Use offsets as operation addresses | Concurrent insertions become misaligned | Stable IDs |
| Server assigns every ID | Each keystroke requires a round trip | Generate locally where the protocol permits |
| No log compaction | Memory usage grows without bound | Snapshots and compaction |
| Compact too early | Disconnected users cannot recover | Track the minimum supported client version and retention window |

---

## 13.8 Capability Matrix and Quality Gates {#ch-13-8}

> **Prerequisite:** [1.3 Unified Interface]({{ '/en/office-kernel/part00-intro.html#ch-1-3' | relative_url }}) · [2.6 Format Sniffing]({{ '/en/office-kernel/ch01-format-map.html#ch-2-6' | relative_url }})
> **Related:** [13.9 Electron/VS Code](#ch-13-9)

![Figure 13-8]({{ '/en/office-kernel/assets/fig-13-8-capability-tiers.svg' | relative_url }})

*Figure 13-8. `Integrated()` and `Openable()` are two different gates; capabilities are registered in four tiers.*

### Engineering Problem

When a system supports multiple file formats, layout models and editing capability levels, a unified capability description and decision interface should determine whether a particular operation is supported. This avoids maintaining separate extension-based rules in multiple modules.

### Gate API

```go
type Entry struct {
    Format string; Name string; Exts []string
    World  World; Tier Tier
    Engine string; StaticPreview bool; Note string
}
func (e Entry) Integrated() bool          // has an integrated engine
func (e Entry) Openable() bool            // use this to determine whether a file can be opened
func (e Entry) AllowedOps() []string
func (e Entry) AllowedFor(op string) bool
```

### Difference Between `Openable()` and `Integrated()`

The project must distinguish these two interfaces:

| Function | Meaning | Pitfall |
|---|---|---|
| `Integrated()` | Has a dedicated Go engine | Markdown/HTML/text do not have a dedicated integrated engine but can still be opened |
| `Openable()` | The user can open the file | **The correct criterion** |

If `Integrated()` is used to determine whether a file can be opened, formats such as Markdown, HTML and plain text—which are handled through generic paths—may be rejected incorrectly. Openability should be determined by `Openable()` according to the actual supported processing path.

### `cellEdit` and `objectEdit` Are Incomparable

```
TierInkAnnotation ⊂ TierObjectEdit ⊂ TierFullEdit
TierCellEdit ⊂ TierFullEdit            ← but cellEdit ⊄ objectEdit
```

For example, some XLSX editing tiers support cell-content modification but provide only limited operations (such as moving or deleting) for charts and shapes. Actual capabilities must follow the implementation of the format adapter and capability matrix.

If the tiers are modeled as one linear hierarchy, the system may incorrectly conclude that “XLSX supports object editing.”

### Implementation Risks and Verification

| Pitfall | Symptom | Verification |
|---|---|---|
| Use `Integrated()` as the open gate | Markdown cannot be opened | Use `Openable()` |
| Make tiers linear | XLSX is incorrectly classified as supporting object editing | Keep the two branches separate |
| Branch on extension | Uppercase `.CSV` or extensionless files are missed | Use sniffing plus the capability matrix |
| Scatter gates across modules | Front end allows an operation that the back end rejects | Maintain one source of truth |

---

## 13.9 Electron and VS Code Host Integration {#ch-13-9}

> **Prerequisite:** [12.7 Canvas]({{ '/en/office-kernel/part11-render.html#ch-12-7' | relative_url }}) · [13.6 Saving](#ch-13-6)
> **Related:** [13.8 Capability Gates](#ch-13-8) · [13.10 Build](#ch-13-10)

![Figure 13-9]({{ '/en/office-kernel/assets/fig-13-9-hosts.svg' | relative_url }})

*Figure 13-9. One front end in three hosts: the kernel is shared; differences lie in process boundaries and file-system access.*

### Engineering Problem

An Electron desktop application and a VS Code extension can reuse the same front-end editing interface and core logic. Their main differences concern process models, lifecycle management, permission boundaries and file-system access interfaces.

### Two Key Constraints for Electron Integration

1. **Asynchronous IPC bridge methods must return Promises.** Calls made through `ipcRenderer.invoke` return a Promise, allowing the front end to handle asynchronous results and errors. If a test double or replacement implementation returns a synchronous value while the caller still invokes `.catch(...)`, a `TypeError` may occur and prevent the interface from initializing.

2. **View bounds must be set explicitly.** Calls such as `setEditorBounds` must take effect. Otherwise, the Canvas may have a size of zero and the application displays a blank screen; see `penpilot-black-screen.md`.

### VS Code Extension

```
1. A custom editor (CustomTextEditorProvider or CustomEditorProvider)
   hosts .docx/.xlsx files.
2. The same front end runs inside a Webview.
3. File access uses VS Code's workspace.fs, not Node's fs.
4. Copilot integration: AI modifications to a document must go through
   document tools; they must not modify the file directly.
```

The fourth item is a constraint of this project's editing pipeline. AI-generated modifications should be submitted through the document-editing interface so that model changes, derived-data updates and interface refresh remain consistent. Directly modifying OOXML files may bypass these steps and leave the editor state unsynchronized.

### Implementation Risks and Verification

| Pitfall | Symptom | Verification |
|---|---|---|
| Bridge method returns a non-Promise value | Entire interface is blank | Always return a Promise |
| Do not set view bounds | Canvas size is zero | Set bounds explicitly |
| AI modifies the file directly | Interface does not update | Use document tools |
| Webview uses Node `fs` | Remote or virtual workspaces fail | Use `workspace.fs` |

---

## 13.10 Build Pipeline and Software Release {#ch-13-10}

> **Prerequisite:** [13.9](#ch-13-9)
> **Related:** [14.3 Benchmarks]({{ '/en/office-kernel/part13-methodology.html#ch-14-3' | relative_url }})

### Engineering Problem

The build and release process must also manage front-end assets, back-end binaries, installation packages and other build artifacts.

### `go:embed` and Front-End Artifacts

```
Front-end Vite build → ui/dist → go:embed → executable
```

Three issues must be considered:

1. **`go:embed` reads files at compile time.** If the front end changes but `go build` is not run again, the executable does not contain the new assets.
2. **An empty embedded directory may not exist.** `//go:embed dist/*` fails to compile if `dist` is empty.
3. **Build order matters:** build the front end first, then Go. This may differ from the usual assumption that Go is the first build step.

### Artifact Names and Version Numbers

```
artifactName: ${name}-${version}-${os}-${arch}.${ext}
```

If the version number is not updated, different builds may produce the same filename, leading to overwrites or confusion during copying, distribution or extraction. Old files may also remain in existing directories, causing the actual runtime version to differ from the expected one.

When releasing a new version, update the version number according to the project's versioning rules and ensure that the following version fields are consistent:

```
ui/package.json        version
ui/package-lock.json   version
ui/package-lock.json   packages[""].version
```

Other `version` fields in the lock file belong to dependencies. **Do not replace them all using a regular expression.**

### Cross-Compilation

```
Back end: GOOS/GOARCH cross-compilation for each platform
Front end: platform-independent Vite artifacts
Packaging: electron-builder packages for the target platform
```

### Implementation Risks and Verification

| Pitfall | Symptom | Verification |
|---|---|---|
| Change the front end without rebuilding Go | Interface uses the old version | Chain the build scripts |
| Embedded directory is empty | Compilation fails | Include a fallback file |
| Version number is unchanged | Old and new packages overwrite one another | Bump before packaging |
| Modify the lock file using a broad regular expression | Dependency versions are changed incorrectly | Update the JSON structure |

---

## 13.11 Edit Transactions, Undo/Redo and Operation Semantics {#ch-13-11}

Editing operations change more than the currently visible content. They may affect node relationships, style inheritance, resource references, pagination and pending-save state. If the interface directly mutates several underlying objects and updates dirty flags and undo records separately, partial success, inconsistent state or unreliable recovery can result. Editing operations need explicit semantic boundaries and a transaction that manages their effects together.

### Operation Model

A user intent should be represented as a verifiable semantic operation, rather than treating mouse events or widget state as persistent document changes. An operation should describe at least:

- The target document and stable address of the target node;
- The operation type and parameters;
- The document revision or preconditions on which execution depends;
- The affected semantic objects and relationships;
- The execution result, diagnostics and optional inverse-operation data.

For example, “insert text into a paragraph” should specify the insertion position and text. Caret movement, scrolling and selection highlighting are interface state and must not be recorded as document-content changes.

### Transaction Boundaries and Atomicity

A compound edit may involve several low-level changes, such as deleting a selection, splitting text runs, inserting a new run and updating relationships. Before commit, the transaction should validate all preconditions and atomically commit the semantic model and its revision. Derived state such as indexes, pagination and layout may be rebuilt or invalidated after the commit under that revision, but readers must not observe results that are inconsistent with the new model.

If a transaction fails, the system must restore the pre-commit state. It must not leave modified nodes alongside stale indexes or resource references. Large operations may be computed in batches, but their externally visible commit boundaries must remain explicit. If partial commits are permitted, they should be defined as separate transactions rather than implicit partial success.

### Undo and Redo

Two common implementation approaches are:

| Approach | Basic mechanism | Main trade-off |
|---|---|---|
| Inverse operations | Retain enough information to restore the previous state and apply an inverse | Saves full-snapshot space, but inverse operations must be correct |
| State snapshots | Save the model or affected local state before and after an operation | Direct restoration, but higher storage cost |

A practical system may combine them: compact operation records for ordinary text edits and snapshots of the necessary scope for complex structural changes. In either case, undo records must cover affected relationships and resources, not merely the visible text.

Redo should replay a validated semantic operation or restore its deterministic result. It should not simply replay old mouse events, because event coordinates and interface state may have changed. A new document modification normally invalidates the redo branch after the current undo position; this rule must be consistent across the interaction and persistence layers.

### Relationship to Collaboration and Persistence

Undoing a local operation is not the same as undoing an operation already observed by other collaborators. In a collaborative environment, an inverse operation may conflict with subsequent edits and must be revalidated against operation semantics, revisions and conflict policies. A local undo stack must not be treated as a distributed operation log.

Saving should commit a model state that has passed transaction validation and record its corresponding revision. If edits continue while a save is in progress, the system must distinguish the saved revision from the current in-memory revision. Otherwise, completion of an older save could incorrectly clear the dirty state of newer edits.

### Verification

- Verify preconditions, successful results and rollback for each operation type;
- Verify that execute-then-undo restores the model under the defined equivalence relation;
- Verify that execute-undo-redo produces the same semantic result;
- Cover compound operations across paragraphs, cells, resource references and style inheritance;
- Verify revision and dirty-state handling when saving overlaps with editing;
- In collaborative scenarios, verify conflict detection for undo rather than treating it as a local stack rollback.

## Chapter Summary

1. A run is a basic fragment carrying local text formatting. When formatting only part of a run, split it at the selection boundaries.
2. `dirty` marks derived results or persisted content that needs updating; `revision` records document changes.
3. Write-back relies on **retaining original XML and applying a minimal patch**. Five representation differences may be acceptable in a round trip.
4. The front end and back end should reuse the same layout algorithms and configuration wherever possible, reducing differences between screen display and export.
5. Hit testing should locate positions hierarchically using page, line, run and glyph geometry. Line-end whitespace needs an explicit rule, and hit testing should not implicitly change focus.
6. Table address conversion `A1 ↔ (row, col)` should have **one implementation**. Edge auto-scroll must skip the current cycle after scrolling.
7. The save pipeline should submit validated semantic operations. The back end updates its model and recalculates affected derived data.
8. Collaborative operations should use stable node identifiers and explicit version information. The identifier-generation method is determined by the collaboration protocol.
9. Capability gates must use **`Openable()`**. `cellEdit` and `objectEdit` are incomparable.
10. IPC calls made through `ipcRenderer.invoke` should be handled as Promises. Release builds must keep artifact version information consistent.

11. Editing should use semantic operations and transactions as its boundaries, preserving atomicity for compound changes. Undo and redo must cover all affected structures and resources. Saving must distinguish the saved revision from the current in-memory revision, while collaborative undo requires separate conflict handling.

The next chapter explains how to verify that these mechanisms work correctly: [Chapter 14 — Engineering Quality Assurance and Verification]({{ '/en/office-kernel/part13-methodology.html' | relative_url }}).
