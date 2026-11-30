---
title: "Chapter 10 — Unified Document Model Design and Implementation"
sub: "10"
vol: "Volume III · Unified Models, Layout and Rendering"
vol_short: "Volume III · Models and Layout"
order: 9
book: true
lang: en
date: "2026-11-28"
desc: "Introduces document intermediate representations, semantic-model layering, element selection and stable addressing."
tags: ["Office", "Document Engine", "Document Models"]
nav_prev: "/en/office-kernel/part08-lightweight-text.html"
nav_prev_title: "Chapter 9 — Structured Text and Lightweight Document Formats"
nav_next: "/en/office-kernel/part10-layout.html"
nav_next_title: "Chapter 11 — Document Layout Engine Design and Implementation"
level: "Advanced"
prereq: "Any format-parsing chapter in Volume II"
goals:
  - "Design a unified document semantic model and define how semantic data relates to derived layout results"
  - "Design document elements, text fragments, selectors and stable-identifier mechanisms"
  - "Unify measurement units, coordinate systems and numbering schemes to prevent inconsistencies caused by multiple sources of authority"
---

# Chapter 10 — Unified Document Model Design and Implementation

This chapter moves from external file formats to the internal data representation of a document-processing system, focusing on the design of an intermediate representation (IR). Once the unified model has been defined, parsers and generators for different file formats are responsible for converting external structures into the internal semantic model and writing the internal model back to the target format.

Model design must establish a clear boundary between semantic data and layout data. Document semantics should have one authoritative source. Page coordinates and layout results are derived data calculated from semantic content and layout parameters.

---

## 10.1 Document Semantic Models and Data Layers {#ch-10-1}

> **Prerequisite:** [1.3 Unified Abstract Model]({{ '/en/office-kernel/part00-intro.html#ch-1-3' | relative_url }}) · [4.2 DOCX Body Structure]({{ '/en/office-kernel/part03-ooxml.html#ch-4-2' | relative_url }})
> **Related:** [10.3 Bidirectional Conversion](#ch-10-3) · [13.2 Write-Back]({{ '/en/office-kernel/part12-edit-product.html#ch-13-2' | relative_url }})

![Figure 10-1]({{ '/en/office-kernel/assets/fig-10-1-three-layers.svg' | relative_url }})

*Figure 10-1. Three responsibility layers: the format layer represents file structures, the semantic layer represents document content, and the layout layer represents layout and geometric results. Data is exchanged through explicit conversion interfaces.*

### Engineering Problem

If XML, front-end JSON and layout results are all treated as authoritative copies of document semantics, modifications can leave these representations in inconsistent states. The system must therefore identify the authoritative source of semantic data and define how other representations are generated, updated and invalidated.

### Responsibilities of the Three Layers

| Layer | Content | Authority |
|---|---|---|
| **Format layer** (`docx` AST / `pdf` objects) | Original structures in the file format | Input parsing and format-specific information |
| **Semantic layer** (`ast` / `celement`) | Document objects such as paragraphs, text fragments, styles, tables and images | **Authoritative representation of document semantics** |
| **Layout layer** (`display` / layout) | Lines, pages, coordinates and drawing instructions | **Derived results calculated from semantic data and layout parameters** |

The key principle is:

```mermaid
graph LR
  F[Format layer<br/>docx/xls/pdf…] -->|Reader| S[Semantic layer<br/>source of truth]
  S -->|Layout| L[Layout layer<br/>derived data]
  S -->|Writer| F2[Written output]
  L -.->|Never reverse this dependency| S
  style L fill:#f3f3f3,stroke:#999
```

The dashed arrow indicates that layout results are not a reverse source of document semantics.

### Limits on the Use of Layout Results

This constraint is essential to model consistency for several reasons:

- A coordinate such as “the third line has a y-position of 72” does not reveal whether the corresponding paragraph is a heading. The coordinate changes when the font or page parameters change.
- Three runs on one line do not necessarily correspond to three runs in the source document. Layout may split one source run across multiple lines.
- A page boundary does not necessarily correspond to a page break in the source document. Pagination may be generated automatically from page capacity and layout rules.

The data-dependency direction must be **semantic data → layout calculation**. Layout results can be cached, discarded or partially recalculated; see [11.11]({{ '/en/office-kernel/part10-layout.html#ch-11-11' | relative_url }}). They must not replace the semantic model as the data source for document editing.

### Implementation Risks and Verification

| Pitfall | Symptom | Verification |
|---|---|---|
| Persist layout results as document content | Written output deviates from the source document's semantics | Base the save path on the semantic model; see [13.6]({{ '/en/office-kernel/part12-edit-product.html#ch-13-6' | relative_url }}) |
| Maintain multiple authoritative copies | State diverges after modification | Define one authoritative semantic representation |
| Persist layout caches as semantic data | Cache becomes inconsistent after layout-rule changes | Allow caches to be discarded and recalculated |

### Engineering Analysis: Which Packages Implement the Three Layers?

| Layer | Actual packages/files | External representation |
|---|---|---|
| Format layer | `docx/`, `xlsx/`, `pdf/`, `ooxml/`, `doc/`, etc. | Format-specific ASTs |
| Semantic layer | `ast/`, `celement/`, `element/` | Unified model and CE JSON |
| Layout layer | `display/`, `render/` | Display list and bitmap pages |

The authority relationships among these representations can be made explicit by limiting the responsibilities of the unified interface. The `Office` interface in `document/type.go` contains only the following methods:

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

The interface does not define generic write methods such as `Save`, `ExportDocx` or `ExportPPTX`. This reflects differences in write capability among file formats.

Only the DOCX path in the current implementation has the corresponding import and write-back mechanisms. If write capability were defined as a common contract for all formats, it would conceal the limitations of PDF, CBR, MOBI and other formats in the current implementation, and could lead users to assume that lossless saving is available.

The interface should therefore not erase differences in format capability. Format-specific operations should be exposed by implementations that actually support them; see the capability matrix in [13.8]({{ '/en/office-kernel/part12-edit-product.html#ch-13-8' | relative_url }}).

This corresponds to [Core Concept 4: Layered Document Data Models]({{ '/en/office-kernel/mental-models.html#mm-4' | relative_url }}). The interface exposes only the common capabilities needed for cross-format reading, avoiding the misrepresentation of format-specific write operations as universal capabilities.

---

## 10.2 The CE Document Element Model {#ch-10-2}

> **Prerequisite:** [10.1](#ch-10-1) · [4.2 Body Stream]({{ '/en/office-kernel/part03-ooxml.html#ch-4-2' | relative_url }})
> **Related:** [13.3 Front-End Kernel]({{ '/en/office-kernel/part12-edit-product.html#ch-13-3' | relative_url }}) · [10.7 Selectors](#ch-10-7)

### Engineering Problem

The semantic model must be exchanged between a Go back end and a browser-based front end. Because the two sides use different languages and runtimes, the model needs an explicit serialization contract and a way to extend fields subject to compatibility constraints.

The JSON contract is also constrained by the front-end kernel's data structures. The fields of `celement.Element` correspond to a subset of canvas-editor's `IElement` under the current integration. JSON tags follow the corresponding field names. Renaming a back-end field may therefore constitute a protocol change; see [13.3]({{ '/en/office-kernel/part12-edit-product.html#ch-13-3' | relative_url }}).

### Structure

The following excerpt from `celement/types.go` shows the principal fields:

```go
// Element aligns with the canvas-editor IElement subset
// (JSON fields use the corresponding enum strings).
type Element struct {
    Type  string `json:"type,omitempty"`  // text / title / list / image / table / …
    Value string `json:"value"`           // no omitempty: an empty string must also be sent
    ID    string `json:"id,omitempty"`    // stable identifier for editing and addressing

    // Character styles: flattened, strongly typed fields, not a map.
    Bold      bool    `json:"bold,omitempty"`
    Italic    bool    `json:"italic,omitempty"`
    Underline bool    `json:"underline,omitempty"`
    Strikeout bool    `json:"strikeout,omitempty"`
    Color     string  `json:"color,omitempty"`
    Highlight string  `json:"highlight,omitempty"`
    Font      string  `json:"font,omitempty"`
    Size      float64 `json:"size,omitempty"`

    // Paragraph styles (ECMA-376 w:jc / w:spacing).
    RowFlex   string  `json:"rowFlex,omitempty"`
    RowMargin float64 `json:"rowMargin,omitempty"`

    // Lists: CE has no type:'list' container; see the discussion below.
    ListType  string `json:"listType,omitempty"`
    ListStyle string `json:"listStyle,omitempty"`
    ListID    string `json:"listId,omitempty"`
    ListLevel int    `json:"listLevel,omitempty"`

    // Tables (ECMA-376 w:tbl).
    Colgroup []ColGroupItem `json:"colgroup,omitempty"`
    TrList   []TableRowEl   `json:"trList,omitempty"`

    // Inline child elements: hyperlink / title / list / control.
    ValueList []Element `json:"valueList,omitempty"`

    // Side channel: retain OOXML not yet mapped into the unified model.
    Extension map[string]any `json:"extension,omitempty"`
}
```

Three design decisions serve the current front-end/back-end protocol and implementation constraints:

| Design | Possible consequences of an alternative |
|---|---|
| `Type` uses strings for element kinds (`text`, `title`, `list`, `image`, `table`, `hyperlink`, `pageBreak`, `tab`, `superscript`, `checkbox`, `control`, `date`, `latex`, `block`, etc.) | Numeric enums require an additional mapping and make JSON less readable |
| Style properties use strongly typed fields rather than `Props map[string]string` | A generic map cannot constrain property types statically and requires more runtime type checks |
| Child elements use `ValueList []Element` rather than `Children []*Element` | Value and pointer types have different copy and mutation semantics; the current CE data contract uses a value slice |

### `Extension`: Carrying Additional Information

`Extension` carries format information that is not yet covered by strongly typed fields but must be retained for write-back. All keys are placed under the `extension.penpilot` sub-namespace (`penpilotExtKey = "penpilot"` in `celement/para_ext.go`) to avoid collisions with existing front-end `extension` keys.

| Sub-key | Information retained | Definition |
|---|---|---|
| `paraFormat` | Original values such as `w:pStyle/@w:val` | `celement/para_ext.go` |
| `runFormat` | Character-format values | `celement/run_ext.go` |
| `tableFormat` | Table-border values such as `w:tblBorders` | `celement/table_ext.go` |
| `sym` | Original pair `<w:sym w:font w:char>` | `celement/export_run.go` |
| `imageFormat` | Wrapping information from `wp:inline` / `wp:anchor`, including the original `drawingXml` fragment. This is the **source of truth for image dimensions**; `Width`/`Height` are display hints only. | `celement/image_ext.go` |
| `vmlPict` | Original `<w:pict>` fragment (MS-VML drawing) | `celement/image_ext.go` |
| `comment` | Comment-anchor array | `celement/comment_ext.go` |
| `revision` | Revision markers `w:ins` / `w:del` / `w:moveTo` | `celement/revision_ext.go` |
| `spaceWidthPx` | Floating-point glyph-width value (preferred by CE) | `celement/export_run.go` |

The principle is that attributes explicitly supported by the model use strongly typed fields. Information not yet incorporated into the unified model but required for write-back is carried in `Extension`. Whether it can be written back unchanged still depends on the import and export implementation for the corresponding format.

### Which Formats Does the Model Actually Unify?

The unified reading interface must be distinguished from the unified editing model. They should not be interpreted as meaning that every format maps to the same `Element` structure.

In fact, only two packages in the repository construct `celement.Element` values:

| Format | Constructs `celement.Element`? | Actual path |
|---|---|---|
| DOCX | Yes | `docx/ce_export*.go` → `celement.ImportDocument` / `ExportDocument`, bidirectionally |
| XLSX | No | `xlsx.File` → `buildContentDoc()` → `docx.ContentDoc` → `docx.NewFromContentDoc` |
| PPTX | No | `pptx.File` → `layoutSlides()` → `[]display.Page` → `docx.NewFromDisplayPages` |
| PDF | No | `pdf.File` → `exportDocxFn` registered by the `convert` package, avoiding a pdf↔docx circular dependency |
| RTF / Markdown / EPUB | No | Each has its own `File` and `Paragraph` and implements the read-only `document.Office` interface |

The content-level and display-level conversion paths use different intermediate representations:

| Path | Intermediate representation | What it preserves | What it loses |
|---|---|---|---|
| **Content-level** (XLSX) | `docx.ContentDoc` (Sections → Paras / Table) | Cell text, row/column structure and headers | Styles beyond column widths, charts, conditional formatting and formulas |
| **Display-level** (PPTX) | `[]display.Page` (one layout result per page) | Visual positions, text and images on each slide (element-level, not a full-page raster) | Placeholder inheritance, master/layout relationships, animations and grouping structure |

The PPTX-to-DOCX path first converts slides into a display list, then builds a DOCX document from that display list. The comment in `pptx/export_docx.go` summarizes it as “one page per slide, element-level text/images (not a full-page raster).”

This does not contradict the rule in Section 10.1 that layout results are not a semantic source of truth. Here, the display list is an intermediate representation used for cross-format conversion. The conversion is allowed to be lossy; the display list does not replace the source document's semantic model and does not provide a lossless write-back path to the original format.

The two paths preserve different information. A content-level representation focuses on text and structure but may not preserve complete visual styling. A display-level representation focuses on layout results and generally cannot recover source-format semantic relationships such as masters and placeholders.

The current implementation therefore contains two distinct forms of unification:

| Unified layer | Type | Coverage | Capability |
|---|---|---|---|
| **Reading side:** `document.Office` | Interface (`GetText` / `GetImages` / `GetParagraphs` / `Render` / `ExportPDF`, etc.) | Implemented by all supported formats | **Read-only**, deliberately narrow; see [10.1](#ch-10-1) |
| **Editing side:** `celement.Element` | Struct (`Type` / `Value` / … / `Extension`) | Currently used primarily by the DOCX path | Has import and export paths; fidelity must be established against a defined support scope and test results |

In the current codebase, only DOCX has both import and export mechanisms. Fidelity is therefore primarily validated for that path (`celement/import*.go` and `export*.go`). Other formats may be read-only or may require lossy conversion to generate another format. This is also why the `Office` interface in Section 10.1 does not define a generic `Save` method.

A format-capability matrix must not infer symmetric capabilities from a format name or conversion direction. Actual capabilities are often asymmetric: **being readable does not imply being writable, and being writable does not imply lossless write-back**.

### Serialization

The front end and back end exchange model data through the same JSON structure. The principal conventions are:

- **Numeric-input compatibility:** `CeNum` accepts `12`, `"12"`, `"12.0"` and `12.0000001` (using `math.Round`), accommodating numeric representations returned after JavaScript floating-point operations; see [10.4](#ch-10-4).
- **Optional fields:** a missing field uses its defined default and should not automatically be treated as invalid data.
- **Unknown fields:** unknown fields that must pass through across versions should be retained so that an older back end does not discard information added by a newer front end.

### Implementation Risks and Verification

| Pitfall | Symptom | Verification |
|---|---|---|
| Discard format-specific information | Information disappears after saving | Use the `Extension.penpilot.*` side channel |
| Require strict numeric types | Front-end value `12.0000001` is rejected | `CeNum` (integer internally, rounded with `math.Round` at the boundary) |
| Discard unknown fields | Fields added by a newer front end disappear after an older back end processes them | Preserve unknown fields |
| Unstable IDs | Selection jumps to another element after editing | IDs are assigned by the back end and retained |
| Send a `type:'list'` container | Twenty-one paragraphs sharing one `w:numId` become twenty-one first-level lists | Flatten to ordinary elements plus `listId` on the CE side; see the `ListID` comment |
| Assume every format supports write-back | A “unified model” is claimed, but only DOCX can be saved | Account separately for the two unified layers described above |

---

## 10.3 Bidirectional Conversion and Idempotence {#ch-10-3}

> **Prerequisite:** [10.1](#ch-10-1) · [10.2](#ch-10-2)
> **Related:** [4.9 Round-Trip Equivalence]({{ '/en/office-kernel/part03-ooxml.html#ch-4-9' | relative_url }}) · [5.5 Format Normalization]({{ '/en/office-kernel/part04-binary-office.html#ch-5-5' | relative_url }})

### Engineering Problem

The requirement that “a file should remain unchanged after reading and writing it back” generally cannot use byte-level comparison as a universal criterion. Different levels of equivalence must therefore be defined explicitly.

### Three Levels of Equivalence

| Level | Criterion | Use |
|---|---|---|
| **Byte equality** | `bytes.Equal(in, out)` | May hold only when no modification has been made |
| **Structural equality** | Compare node names, attribute names and values, text, and ordered child nodes; attribute order is not a semantic difference | **A baseline criterion for write-back tests**; see [4.9]({{ '/en/office-kernel/part03-ooxml.html#ch-4-9' | relative_url }}) |
| **Rendering equivalence** | Pixel or coordinate consistency in rendered output | Layout and rendering tests; see [14.1]({{ '/en/office-kernel/part13-methodology.html#ch-14-1' | relative_url }}) |

### Idempotence

```
f(f(x)) == f(x)
```

For a conversion pipeline that can be executed repeatedly, its **conversion stability** can also be tested:

```
DOCX → model → DOCX → model → DOCX
                  ↑ The second result should agree with the first.
```

This test helps detect unstable ordering, randomly changing identifiers and accumulated floating-point errors. The repository's `content_escape_idempotent_test.go` is an example of this type of test.

### Accounting for Lossy Conversion

Format normalization may lose information; see [5.5]({{ '/en/office-kernel/part04-binary-office.html#ch-5-5' | relative_url }}). An engineering implementation must define whether losses can be detected, how they are recorded and which conversion stage is responsible for reporting them.

First, distinguish the current implementation from a possible future design. The signatures of most conversion functions in this repository return only `error`. They primarily report execution failures; there is not yet a unified `Loss` / `Losses` information channel.

The current implementation primarily provides an import, editing and export path for DOCX. However, the existence of bidirectional conversion does not by itself establish losslessness. Its fidelity scope must be defined through an explicit sample set, property coverage and round-trip tests. Conversions involving other formats may be lossy. The current implementation therefore does not provide a unified, complete information-loss inventory for every conversion path.

The principal implementation with structured warning data currently exists in the **PPT generation** path, not in the general format-conversion path:

| Type | Location | Fields |
|---|---|---|
| `DeckWarning` | `pptx/deck.go` | `{Slide, Slot, Code, Message}` |
| `DeckViolation` | `pptx/deck.go` | `{Slide, Slot, Kind, Limit, Actual, Message}`; `Kind` ∈ `too_long` / `too_many` / `too_many_slides` |

This warning structure offers useful design ideas: `Code` supports programmatic identification, `Message` explains the issue, and `Limit` and `Actual` provide comparable quantitative information.

A downstream program can classify and process warnings only when machine-readable types, human-readable explanations and necessary quantitative data are all available. Free-form text alone is not a stable programmatic contract.

The following principles should guide the design of an information-loss reporting mechanism:

1. **No reported loss is not equivalent to no information loss.** An empty list means only that no loss has been reported; without a detection mechanism, it does not prove that the conversion is lossless.
2. Content-level and display-level conversions preserve different information and therefore have different potential loss categories. The loss scope must be evaluated against the expressive capability of the intermediate representation, not inferred from whether the conversion code appears complete.
3. If a unified loss-reporting mechanism is added later, first define the verifiable scope of each conversion path. Then establish testable loss criteria for the DOCX write-back path, which has an explicit fidelity target.

### Conversion Contracts and Loss Classification

A format conversion should not be considered complete merely because the function returned successfully. Callers also need to know the fidelity target, which information was normalized, and which content could not be represented or verified. A conversion result should distinguish at least three aspects:

- **Execution status:** whether parsing, validation and writing completed without an execution error.
- **Fidelity status:** whether the target format can represent the relevant source semantics and whether the agreed fidelity level was achieved.
- **Loss records:** which content was dropped, approximated, downgraded or left unverified because the parser did not understand it.

These aspects should not be collapsed into a single Boolean value. A successful conversion means that the process completed; it does not prove that all source semantics were preserved.

A practical loss taxonomy is shown below. The categories should be applied to a specific format and conversion path; unknown nodes should not all be treated as the same kind of loss.

| Category | Meaning | Typical case | Suggested handling |
|---|---|---|---|
| dropped | Content was explicitly discarded | The target has no corresponding object and the selected policy ignores it | Record the object type, source location and reason |
| approximated | Content was represented approximately | Complex text wrapping is mapped to a simpler mode | Record the mapping rule and possible visual impact |
| unsupported | The current implementation cannot process the feature | An unimplemented chart type is encountered | Preserve the original part or reject the conversion explicitly |
| unverified | Preservation cannot be established | An unrecognized extension passes through a reconstruction path | Mark the verification gap; do not report losslessness |
| normalized | The representation was normalized | Units, colors or styles were normalized | Do not count it as substantive loss unless semantic equivalence is verified |

A structured record could take the following form:

~~~go
type ConversionLoss struct {
    Code       string
    Severity   string
    SourcePart string
    SourcePath string
    TargetPath string
    Message    string
}
~~~

This is a proposed interface shape, not a description of an API already implemented in the repository. A production implementation should define stable enumerations for codes and severity levels, and should not use arbitrary message text for programmatic decisions. If information can be preserved in its original form but is not yet represented by the unified model, retaining the source data is preferable to reporting a warning and discarding the content.

**The caller should specify the fidelity target.** An archival conversion may require extractable text and attachments to survive; an online preview may require only visual approximation; an editable-document conversion usually needs to preserve paragraphs, styles, tables and object relationships. These targets require different acceptance criteria and cannot be covered by one set of test results.

### Conversion Stability and Error Budgets

Idempotence tests are useful for repeatable conversion steps with a well-defined target, but not every cross-format conversion should satisfy strict byte-level idempotence. For paths involving unit conversion, font substitution or differences in format capabilities, evaluate the following independently:

1. **Structural stability:** whether node counts, relationship topology and key properties continue to change after repeated conversion.
2. **Numeric stability:** whether dimensions, positions and font metrics accumulate drift across iterations.
3. **Visual stability:** whether page layout continues to drift under fixed fonts and rendering conditions.
4. **Loss stability:** whether the types and counts of reported losses change unexpectedly for the same input.

Numerical error budgets should be defined according to property semantics. Page dimensions, object positions, font sizes and colors should not share one universal tolerance. For properties that require exact round-tripping, use reversible unit representations or retain the source value. For properties that permit approximation, record the tolerance and its rationale in the test.

### Implementation Risks and Verification

| Pitfall | Symptom | Verification |
|---|---|---|
| Use byte equality for write-back tests | Frequent false failures | Structural comparison |
| Conversion is not idempotent | Repeated saves make the file progressively larger | Idempotence tests |
| Fail to report information loss | Conversion results lack traceable explanations | Design a loss-reporting mechanism for each conversion path |
| Accumulated floating-point error | Dimensions drift after repeated editing | Fixed-point or integer units |

---

## 10.4 Measurement Units, Coordinate Systems and Numeric Representation {#ch-10-4}

> **Prerequisite:** [3.6 Measurement Units]({{ '/en/office-kernel/part02-foundation.html#ch-3-6' | relative_url }}) · [10.2](#ch-10-2)
> **Related:** [11.1 Layout Pipeline]({{ '/en/office-kernel/part10-layout.html#ch-11-1' | relative_url }}) · [13.4 Hit Testing]({{ '/en/office-kernel/part12-edit-product.html#ch-13-4' | relative_url }})

### Engineering Problem

Coordinate conversion between the front end and back end involves three main factors:

1. **Different units:** twip / EMU / pt / px.
2. **Floating-point precision:** JavaScript uses float64, but passing through CSS pixels may introduce small residual errors.
3. **Zoom:** after page zooming, coordinates must be converted back to document coordinates.

### Unit Conventions

| Layer | Unit | Rationale |
|---|---|---|
| Format layer | Preserve original units (twip/EMU/…) | Convert only at explicit model boundaries and restore the target format's required unit during write-back |
| **Semantic layer** | **pt (float64)** | The single unified unit |
| Layout layer | pt | Matches the semantic layer and avoids repeated conversion |
| Front-end interaction | px (CSS) | Native browser unit |

Unit conversion should be centralized at system boundaries, with the conversion direction made explicit:

```
twip → pt:  /20
EMU  → pt:  /12700
px   → pt:  *72/96 (and divide by zoom)
```

### Why `CeNum` Exists

Dimensions returned by the front end may contain fractional values. If the Go side deserializes them directly into integers without handling fractional input, JSON decoding may fail.

The `celement` package therefore defines a numeric type that accepts fractional input for relevant fields. Its underlying type is `int`, not `float64`:

```go
// CeNum is a tolerant numeric type for CE dimension fields.
//
// canvas-editor's IElement.width/height, trList.height and colgroup.width
// are JavaScript numbers. The editor may produce fractional values at
// runtime (an inline image in hadoop-guide was measured at 278.73×404.75).
// Downstream operations use integer px arithmetic, so the internal
// representation retains integer semantics while JSON decoding accepts
// fractional input. Otherwise, saving data returned by the front end fails:
//
//   bad CE JSON: json: cannot unmarshal number 0.7407… into Go struct field
//   Element.main.height of type int
//
// The save pipeline then stops. Image dimensions have a separate source
// of truth at import time: extension.penpilot.imageFormat.drawingXml.
// Width/height here are display hints only, so rounding is lossless
// with respect to the authoritative image dimensions.
type CeNum int
```

Three implementation details must be distinguished:

1. **Use `int`, not `float64`.** Downstream operations use integer px arithmetic; storing floats would propagate error to later stages. Tolerance is applied only at the **input boundary** (using `math.Round` in `UnmarshalJSON`). Internally, values remain integers.
2. **The error message is retained in the comment.** `cannot unmarshal number 0.7407… into Go struct field ... of type int` records the specific deserialization problem this type is designed to address.
3. **Whether rounding loses information depends on the authoritative source.** The source of truth for image dimensions is not the CE JSON. It is `extension.penpilot.imageFormat.drawingXml`. The CE `width` and `height` fields are display hints only. When the same property exists in both a semantic field and extension data, the authoritative source and synchronization rule must be explicit; see Section 10.1.

This approach accommodates differences between front-end and back-end numeric types, but it also imposes precision constraints. Whether font size, indentation and other properties may be rounded depends on their precision requirements. Coordinates and dimensions that are accumulated continuously should use an explicit fixed-point or integer-unit strategy to avoid cumulative error.

### Implementation Risks and Verification

| Pitfall | Symptom | Verification |
|---|---|---|
| Mix units in the semantic layer | Conversion divisions appear throughout layout code | Standardize on pt |
| Do not reverse zoom during conversion | Click positions are offset | Boundary conversion and unit tests |
| Require strict numeric types | Front-end values fail to deserialize | Use `CeNum` |
| Accumulate coordinates as floating-point values | Drift appears near the end of long documents | Accumulate in integer units |

---

## 10.5 Document Styles, Themes and Color Models {#ch-10-5}

> **Prerequisite:** [4.3 DOCX Property Tables]({{ '/en/office-kernel/part03-ooxml.html#ch-4-3' | relative_url }}) · [4.6 XLSX Styles]({{ '/en/office-kernel/part03-ooxml.html#ch-4-6' | relative_url }})
> **Related:** [5.3 XF/XFExt]({{ '/en/office-kernel/part04-binary-office.html#ch-5-3' | relative_url }}) · [11.2 Fonts]({{ '/en/office-kernel/part10-layout.html#ch-11-2' | relative_url }})

### Engineering Problem

A document color may need to be resolved through a theme and color modifiers before the final display color can be obtained. For example:

```
Theme color (accent1) + luminance modifier (lumMod 60%) → concrete RGB
```

Reading only the base theme color can produce a result that is too light or too dark.

### Five Color Representations

| Representation | Source | Handling |
|---|---|---|
| `srgbClr val="4472C4"` | DrawingML | Parse the sRGB components |
| `sysClr val="windowText"` + `lastClr` | System color | Use `lastClr` as a fallback when the system color cannot be resolved |
| `prstClr val="red"` | Preset color name | Look up the preset-color table |
| `schemeClr val="accent1"` | Theme color | Resolve the theme, then apply modifiers |
| `w:themeColor` + `w:themeShade/themeTint` | WordprocessingML | Uses hexadecimal modifiers; its formula differs from `lumMod` |

The `w:themeColor` properties require particular care. `w:themeTint="99"` cannot simply be interpreted as “increase brightness by 99%.” The color is calculated using the channel-mixing rules defined by OOXML. The algorithm must follow the relevant specification. Applying an incompatible formula can produce a color that differs from the source document's appearance.

### Style Resolution Order

```
docDefaults → paragraph style (including the basedOn chain)
            → character style
            → direct formatting
```

Each layer overrides only the properties it explicitly sets. The resolved result must therefore distinguish “unset” from “set to zero or empty,” as in the three-state toggle issue discussed in [4.3]({{ '/en/office-kernel/part03-ooxml.html#ch-4-3' | relative_url }}).

### Implementation Risks and Verification

| Pitfall | Symptom | Verification |
|---|---|---|
| Ignore `lumMod/lumOff` | Color is too bright | Apply the modifiers |
| Use the wrong formula for `themeTint` | Dark colors become light incorrectly | Follow the specification |
| Ignore `lastClr` in `sysClr` | Color information may be lost when the system color cannot be resolved | Use `lastClr` as a fallback |
| Resolve style overrides by simply taking the last value | Some properties disappear | Override property by property |

---

## 10.6 Document Numbering Systems and Resolution {#ch-10-6}

> **Prerequisite:** [4.3 DOCX Property Tables]({{ '/en/office-kernel/part03-ooxml.html#ch-4-3' | relative_url }})
> **Related:** [11.5 Paragraph Layout and Line-Box Calculation]({{ '/en/office-kernel/part10-layout.html#ch-11-5' | relative_url }}) · [13.1 Structured Editing Models]({{ '/en/office-kernel/part12-edit-product.html#ch-13-1' | relative_url }})

### Engineering Problem

Numbering is the combined result of **two-level references, nine hierarchical levels and counter state**. An error in any one of these areas may appear simply as “numbering is wrong,” even though the underlying causes differ.

### Structure

```
abstractNum(id) → lvl[0..8], each with:
    numFmt   (decimal / lowerLetter / chineseCounting / bullet …)
    lvlText  ("%1." / "(%1)" / "Chapter %1")
    start    (starting value)
    suff     (separator between number and following text: tab / space / nothing)
    pPr      (indentation for the level)
num(numId) → abstractNumId + startOverride[]
paragraph → w:numPr/w:numId + w:ilvl
```

### Counter Correctness

```
For each paragraph with a numId:
    determine the starting value from the numbering definition and overrides
    update the counter for the current ilvl
    reset only deeper levels that must restart under the applicable rules
```

The `%1` through `%9` placeholders in `lvlText` refer to the current values at the corresponding levels.

When a counter at one level is updated, determine which deeper levels must restart under the applicable numbering rules, including the semantics of `lvlRestart`; do not reset every deeper level unconditionally. The implementation must also account for starting values such as `start` and `startOverride`. Omitting the applicable restart behavior can cause child numbering to continue from the previous parent.

Chinese-specific formats include `chineseCounting` (一二三), `chineseCountingThousand` and `decimalEnclosedCircle` (①②③). These formats must be handled according to their respective `numFmt` types; they must not all be emitted as ordinary decimal numbers.

### Merging Numbering Across Documents

When multiple documents are combined into one book, their `numId` values may conflict. During merging, conflicting `abstractNum` and `num` identifiers must be reassigned, and all corresponding references must be updated. Simply concatenating the definition arrays is insufficient.

The repository contains a dedicated requirement document under `docx/docs/`. An error at this stage may cause numbering in the second chapter to restart at 1 or cause numbering from two chapters to interleave.

### Implementation Risks and Verification

| Pitfall | Symptom | Verification |
|---|---|---|
| Do not reset deeper levels | Numbering continues to increase | Verify reset logic |
| Treat every `numFmt` as decimal | Chinese numbering becomes Arabic numerals | Use the numFmt table |
| Ignore `startOverride` | A section incorrectly restarts at 1 or fails to restart | Read overrides |
| Do not renumber when merging documents | Numbering sequences interleave | Reassign identifiers |

### Engineering Analysis: List Representation in the CE Model

The preceding discussion describes the numbering structure at the format layer. When converting it into the semantic layer (Section 10.1), list containers are flattened into paragraph elements and list properties according to the front-end data contract. If flattening and reconstruction are inconsistent, the result may be loss of list structure rather than merely an incorrect counter.

The comment for `Element.ListID` in `celement/types.go` records how the current implementation handles this contract:

```go
// ListID: canvas-editor's listId. Paragraphs from the same source w:numId
// share the same value.
//
// The CE payload contract (core/src/editor/utils/element.ts formatElementList)
// flattens a list container into ordinary body elements plus
// listId/listType/listStyle/listLevel. For level > 0, child elements receive
// a new getUUID() listId. The data returned by front-end exportDocument()
// therefore never contains type:'list'.
//
// The export side must send this flattened form. If it sends containers,
// every paragraph receives a new UUID, and 21 paragraphs sharing one
// w:numId become 21 unrelated first-level lists, each displaying "1.".
// The import side must first reconstruct TypeList and then write numPr;
// otherwise, a real front-end round trip drops every w:numPr
// (observed result: 21 → 0).
ListID string `json:"listId,omitempty"`
```

Three issues are worth noting.

**1. Cross-platform data contracts must be based on the actual interface implementation.** The statement that the front-end data stream does not contain `type:'list'` is derived from the current front-end implementation (`formatElementList`); it is not an OOXML requirement. During integration, both the external format specification and the front-end/back-end contract must be checked.

**2. A data-structure conversion error may appear downstream as a numbering error.** A list containing 21 paragraphs with one `w:numId` may return as **21 unrelated first-level lists, each displaying “1.”** When this occurs, the problem may not be in counter-update logic. The list identifier may have been reassigned incorrectly after the list container was flattened.

**3. Round-trip tests must verify that list properties are retained.** If the import side fails to reconstruct the flattened representation as `TypeList`, a round trip drops **all** `w:numPr` values; the observed result was 21 becoming 0. Recording test data and results in code comments helps document the behavior that the conversion logic is intended to protect.

> This is related to [10.3, Accounting for Lossy Conversion](#ch-10-3): flattening a list changes the original container structure, so the import and export sides must use matching conversion rules to restore list semantics within the defined scope.

---

## 10.7 Document Element Addressing and Selector Design {#ch-10-7}

> **Prerequisite:** [10.2](#ch-10-2) · [13.4 Hit Testing]({{ '/en/office-kernel/part12-edit-product.html#ch-13-4' | relative_url }})
> **Related:** [13.5 Spreadsheet Editing and Interaction]({{ '/en/office-kernel/part12-edit-product.html#ch-13-5' | relative_url }})

### Engineering Problem

Mapping a user's click on the screen to document content requires two index spaces with different responsibilities:

| Space | Units | Maintained by |
|---|---|---|
| **Selector space** (semantic) | Paragraph index / run index / character offset | Semantic layer |
| **Hit-map space** (layout) | Page number / line number / rectangle | Layout layer |

These index spaces must be maintained separately and connected through an explicit mapping. Character offsets also require an explicit unit: Go string indexes are byte-based, Go `range` iterates Unicode code points, while JavaScript string indexes use UTF-16 code units. Without a defined conversion, non-BMP characters (including some emoji) can shift caret and selection positions across the front-end/back-end boundary. Mixing the index spaces can also cause the selected document element to differ from the element at the clicked screen position; see `penpilot-selector-index-space.md`.

### Mapping Relationship

```
Hit testing:
coordinates → (page, line, horizontal position)
            → identify the run and segment on that line
            → semantic offset

Reverse mapping:
semantic offset → cached line table
                → rectangle
                → caret/selection drawing
```

Both directions can be accelerated through caching. The cache lifetime must match the validity of the layout result on which it depends. When layout is recalculated, the cache must be invalidated as well; see [11.11, Incremental Layout]({{ '/en/office-kernel/part10-layout.html#ch-11-11' | relative_url }}).

### Selector Stability

Semantic addresses should prefer stable identifiers rather than relying only on positional indexes such as “the third paragraph”:

```
Unstable: paragraph[3].run[1].char[5]
Stable:   para_id=1841.run_id=7.offset=5
```

Indexes may change when content is inserted or deleted. Identifiers can preserve object identity, but their stability depends on whether editing and reconstruction correctly maintain them. In the current implementation, the back end assigns IDs during parsing and retains them during editing; see `Element.ID` in [10.2](#ch-10-2).

### Implementation Risks and Verification

| Pitfall | Symptom | Verification |
|---|---|---|
| Mix the two index spaces | Click selects the wrong position | Keep them separate and define explicit mapping |
| Use positional indexes as addresses | Selection jumps after insertion | Use stable IDs |
| Fail to invalidate caches consistently | Click targets an old position | Match cache lifetime to layout lifetime |
| Omit row and column from table addresses | Selection crosses into the wrong cell | Include `(row, col)` in the address |

---

## 10.8 Model Invariants and Consistency Validation {#ch-10-8}

A unified document model must define more than element types and fields. It must also specify the constraints that every valid document instance is required to satisfy. These constraints are known as model invariants. If invariants are maintained only implicitly by parsers or editors, new format adapters, batch-edit APIs and serializers can easily develop inconsistent behavior.

### Core Invariants

| Constraint | Example invariant | Risk when violated |
|---|---|---|
| Identity uniqueness | Element IDs are unique within their defined scope, and references resolve unambiguously | An edit operation targets the wrong object |
| Tree structure | A child has one valid parent; illegal cycles are rejected; container-child types are compatible | Traversal, serialization or recursive editing fails |
| Ordering semantics | Paragraphs, table rows, cells and text fragments retain meaningful order | Content order changes |
| Relationship closure | References to images, charts, hyperlinks and comment anchors resolve, or are explicitly marked external/unresolved | Saved files contain dangling references |
| Style resolution | Inheritance chains terminate; cycles are detected; direct and inherited formatting follow a defined precedence | The same content receives inconsistent presentation |
| Text boundaries | Selector offsets explicitly define whether they count bytes, Unicode code points, UTF-16 code units or grapheme clusters, with conversions and valid boundaries specified | Caret, selection and edit positions drift |
| Extension data | Unknown extension data has a defined namespace and preservation policy | Unknown attributes are silently overwritten or discarded |

Distinguish format requirements, invariants of the unified model and product policies. For example, resolvable relationship targets are a model-integrity requirement; whether unknown extensions are preserved is a compatibility policy. These concerns should not be conflated.

### Validation Stages and Responsibilities

A single full validation at save time is insufficient. Different stages have different information available, so validation should be layered:

1. **Parsing:** validate basic input structure, resource references, nesting depth and required fields. Content permitted by the format but not yet supported by the model should follow an explicit extension-preservation or downgrade path.
2. **Editing:** validate local preconditions for each operation, such as target existence, parent-child compatibility and reference updates.
3. **Transaction commit:** check consistency of affected objects and relationships so that a batch cannot leave a partially updated state.
4. **Serialization:** validate output-format constraints, including identifier scope, required relationships, content types and target-format expressibility.
5. **Reopening:** verify the saved result through an independent read path, reducing the risk that reader and writer share the same defect and produce a false positive.

Large documents may use incremental validation followed by full validation according to policy. Incremental validation must establish that it covers the dependency closure affected by the change. If the impact cannot be determined, validation should expand to a wider scope rather than assume that unchecked areas remain valid.

### Validation Results Should Be More Than a Boolean

Production systems need to distinguish errors, warnings and cases that could not be verified. A traceable validation result should include a rule identifier, severity, object address, error origin and whether processing may continue. The following is an illustrative interface shape, not a type currently implemented in the repository:

~~~go
type ValidationIssue struct {
    RuleID   string
    Severity string
    Address  string
    Message  string
}

type ValidationReport struct {
    Valid  bool
    Issues []ValidationIssue
}
~~~

The Valid field can only describe the outcome of rules that were actually executed; it cannot replace coverage information. If some extension nodes were not recognized, the report should identify the unverified scope. “Validation passed” must not be interpreted as “all semantics were verified.”

### Testing Strategy

Model invariants are well suited to a combination of unit, property-based and mutation testing:

- For every element type, construct minimal valid and invalid samples.
- Serialize and deserialize randomly generated valid models, then compare their structures.
- Verify identity uniqueness and relationship closure after insert, delete, move and merge operations.
- Generate cycles in style-inheritance chains and verify that detection terminates.
- Round-trip unknown extension fields and confirm that the declared preservation policy is followed.
- Apply mutation testing to the validator and ensure that removing a critical check causes a test failure.

A test report should state which rules were executed, which were skipped because of format or capability limits, and which model version was used. This allows “model is valid”, “format is writable” and “round-trip fidelity is achieved” to remain separate, verifiable conclusions.


## 10.9 Model Evolution and Compatibility Migrations {#ch-10-9}

A unified document model evolves as format coverage, editing capabilities and product requirements change. Adding fields, extending enumerations, restructuring nodes or changing semantic interpretation can affect persisted data, front-end/back-end contracts and the ability to reopen historical documents. Model versioning therefore cannot rely solely on the current Go struct definitions. It must be an identifiable, verifiable and migratable part of the protocol.

### Version Boundaries

At least four version dimensions should be distinguished:

| Version dimension | Managed scope | Typical changes |
|---|---|---|
| File-format version | External specifications and extensions | OOXML specification versions, namespaces or extension parts |
| Internal model version | Nodes and attributes in the document IR | New node types, attribute types or relationships |
| Transport-protocol version | Front-end/back-end JSON contract | Field names, nullability, enumeration values and defaults |
| Persistence version | Data stored on disk or in a database | Indexes, metadata and migration records |

These versions are related, but should not be collapsed into a single number. A file conforming to a particular external format version is not necessarily restricted to one internal model version. Likewise, a transport-protocol upgrade does not automatically require a change to document semantics.

### Compatibility Categories

Compatibility claims must identify both direction and caller:

- **Backward read compatibility**: a new version can read data produced by an older version.
- **Forward read compatibility**: an older version can safely preserve or explicitly reject newer data rather than silently discarding it.
- **Write compatibility**: output continues to satisfy the target protocol or format constraints.
- **Semantic compatibility**: field meanings and defaults do not change in ways that callers cannot detect.

Adding an optional field is generally easier to make compatible than changing the meaning of an existing field. Making an optional field mandatory, changing the meaning of an enumeration value, or reusing an old field for different semantics are high-risk protocol changes. Successful JSON parsing alone does not establish semantic compatibility.

### Migration Strategy

Migration should use explicit, testable version paths rather than temporary compatibility checks scattered throughout business logic. A typical flow is:

```text
Read data
  → Identify source version
  → Check whether the version is supported
  → Apply migrations in order
  → Validate model invariants after migration
  → Deliver the current-version model
```

Migration functions should be deterministic where possible and state whether they mutate data in place. When unknown fields must be preserved, they should be carried forward as opaque data. If an older or newer version cannot safely interpret a field, it must not silently map that field to an approximate semantic equivalent. On failure, retain the original input or a transactional copy so that partially migrated data is not exposed.

### Verification and Release Requirements

Every model-version change should include at least:

1. A field-level and semantic change log between versions;
2. Migration tests using samples from older versions;
3. Preservation or rejection tests for unknown fields, enumerations and nodes;
4. Model-invariant checks before and after migration;
5. Chained-migration and repeated-execution tests;
6. Front-end/back-end protocol compatibility tests.

If a migration is not idempotent, its execution boundary must be explicit, with version markers or transaction records preventing accidental reapplication. Content that cannot be migrated automatically should produce a diagnosable compatibility error rather than a superficially successful but semantically incomplete document.

The version registry, migration chain and validation report described here are model-governance design requirements. Whether the repository already provides a complete migration framework must be established from its implementation and tests.

## Chapter Summary

1. **The semantic layer is the authoritative representation of document content; the layout layer contains derived results.** Layout results must not replace the semantic model.
2. The current implementation has two forms of unification: the reading-side `document.Office` provides a read-only interface across formats; the editing-side `celement.Element` is currently used primarily by the DOCX path. **Being readable does not imply being writable, and being writable does not imply lossless write-back.**
3. Attributes already supported by the model use strongly typed fields. Information that must be retained but is not yet unified is carried through `Extension.penpilot.*`. Write-back capability depends on the import and export implementation for the corresponding format.
4. Write-back tests should use structural or rendering equivalence according to the target requirement. Conversion pipelines designed for repeated execution should be tested for stability.
5. The current implementation uses **pt** as the unified measurement unit in the semantic layer. `CeNum` accommodates fractional values from the front end and integer storage in the back end.
6. Colors require `lumMod/lumOff` and `themeTint` processing; style overrides must be applied property by property.
7. Numbering combines **two-level references, nine hierarchy levels and deeper-level counter resets**.
8. **Selector indexes and hit-map indexes must be maintained separately.** Semantic addresses should use stable IDs and connect to layout positions through explicit mappings.

9. **The internal model version is distinct from the external file-format and transport-protocol versions.** Migrations should follow explicit version paths and verify preservation or rejection of unknown information, as well as failure handling.

The next chapter turns semantic content into pages: [Chapter 11 — Document Layout Engine Design and Implementation]({{ '/en/office-kernel/part10-layout.html' | relative_url }}).
