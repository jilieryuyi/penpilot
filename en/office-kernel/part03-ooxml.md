---
title: "Chapter 4 — OOXML Formats and Parsing"
sub: "4"
vol: "Volume II · Document Format Parsing"
vol_short: "Volume II · Format Parsing"
order: 3
book: true
lang: en
date: "2026-11-28"
desc: "Examines OPC package structure and relationships, together with the principal data organization of WordprocessingML, SpreadsheetML and PresentationML."
tags: ["Office", "Document Engine", "OOXML"]
nav_prev: "/en/office-kernel/part02-foundation.html"
nav_prev_title: "Chapter 3 — File Containers, Compression and Encoding"
nav_next: "/en/office-kernel/part04-binary-office.html"
nav_next_title: "Chapter 5 — Parsing Binary Office Formats"
level: "Advanced"
prereq: "Chapter 3; familiarity with XML namespaces"
goals:
  - "Parse OPC packages, content-type declarations and part relationships, and understand the consistency requirements among them"
  - "Understand the DOCX body structure, style system and numbering mechanism in WordprocessingML"
  - "Understand the organization of core XLSX parts and the inheritance of PPTX style properties"
---

# Chapter 4 — OOXML Formats and Parsing: From Package to Semantics

In the reference implementation used in this book, the OOXML abstract syntax tree (AST) is the primary internal representation for document semantics. Legacy Office binary formats are converted into corresponding internal structures after parsing; see [5.5]({{ '/en/office-kernel/part04-binary-office.html#ch-5-5' | relative_url }}). The editor model is also based on this representation; see [10.1]({{ '/en/office-kernel/part09-model.html#ch-10-1' | relative_url }}). This is an architectural choice, not a requirement of the OOXML standard. Its rationale, alternatives and implementation costs are discussed in Section 10.1.

OOXML package structure and relationship data affect both document reading and the write-back of modifications. Correct handling is essential to format compatibility and content integrity.

> **Concept reference:** The composition of an OOXML package and the addressing of its parts are described in [Core Concept 1: OPC Package Structure and Part Relationships]({{ '/en/office-kernel/mental-models.html#mm-1' | relative_url }}). `[Content_Types].xml` declares part types, while files under `_rels` describe relationships between parts. These two forms of metadata must remain consistent. Section 4.9 and [Case 4: An Image Remains in the Package After Deletion]({{ '/en/office-kernel/postmortems.html#pm-4' | relative_url }}) examine related failure modes.

---

## 4.1 OOXML Package Parsing Workflow {#ch-4-1}

> **Prerequisite:** [3.1 ZIP Containers and OPC Packages]({{ '/en/office-kernel/part02-foundation.html#ch-3-1' | relative_url }})
> **Related:** [4.9 Relationship Management](#ch-4-9) · [13.2 Write-Back]({{ '/en/office-kernel/part12-edit-product.html#ch-13-2' | relative_url }})

### Engineering Problem

DOCX, XLSX and PPTX all use the OPC package structure. Their parsing entry points should share the common logic for reading packages, parsing content types and managing relationships. Implementing these steps independently for each format increases code duplication and maintenance costs.

### Data Structures

```go
type Package struct {
    Zip   *zip.Reader
    Types map[string]string       // part → content type
    Rels  map[string][]Rel        // source part ("" means package-level) → relationships
    Names map[string]bool         // all part names
}
func (p *Package) MainPart() (string, error)   // resolve through _rels/.rels
func (p *Package) Rel(src, typSuffix string) (string, error)
```

The corresponding implementation in this repository is `docx/opc_parse.go` and `docx/opc/`; all three formats share this layer.

### Minimal Parsing Workflow

```
1. zip.OpenReader
2. Read [Content_Types].xml:
   Default (extension → type) + Override (path → type)
3. Read _rels/.rels and locate /officeDocument → mainPart
4. Dispatch according to mainPart:
   word/document.xml      → DOCX
   xl/workbook.xml        → XLSX
   ppt/presentation.xml   → PPTX
5. If mainPart ends in .bin and EncryptionInfo exists,
   the package is encrypted and must be decrypted first (Section 2.3).
```

**Step 5 is often overlooked.** The `[Content_Types].xml` of an encrypted DOCX may still declare

```
application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml
```

but the actual payload is a CFB container encrypted with AES. Detection must be based on package structure, not the filename extension.

### Implementation Risks and Verification

| Pitfall | Symptom | Verification |
|---|---|---|
| Each format implements its own ZIP extraction | A bug fix must be repeated in three places | Extract a shared `opc` layer |
| Declarations are not validated after reading `[Content_Types].xml` | Missing declarations surface only during write-back or when the target application opens the file | [4.9](#ch-4-9) |
| Ignore `External` relationships | The parser searches the package for a hyperlink target and cannot find it | Inspect `TargetMode` |
| Mix Strict and Transitional namespaces | Elements in Strict documents are all treated as unknown | Recognize both namespace families |

### Engineering Analysis: Requirements for a Practical OPC Layer

The pseudocode above describes the basic workflow. The implementation in `docx/opc/package.go` also handles three practical conditions.

**1. Do not inflate the entire package when opening it.**

```go
// OpenZip indexes the ZIP central directory. Under ECMA-376 Part 2,
// only [Content_Types].xml and *.rels are inflated immediately.
// Body and media parts remain compressed until PartData is called.
func OpenZip(z *zip.Reader) (*Package, error)

// ErrPartPending means the central directory contains the part's location,
// but its data has not yet been supplied by the host Blob.
var ErrPartPending = errors.New("opc: part not fed")
```

When opening a 500 MB PPTX, `OpenZip` therefore decompresses only the two small categories of metadata. Media data is decompressed on demand when `PartData` is called. This strategy affects not only performance but also whether large files can be processed by memory-constrained 32-bit processes.

**2. The content-type table must tolerate omissions found in real packages.**

```go
for _, v := range []string{fileName, "/" + fileName} {
    if v == "word/numbering.xml" || v == "/word/numbering.xml" {
        return "xml", defaultNumberingOverride.ContentType
    }
}
```

If `word/numbering.xml` is absent from `Overrides`, the implementation returns a built-in default type rather than an empty string. Some third-party generators omit this Override while still producing the numbering-definition part. This compatibility behavior allows the parser to read a common, non-conforming package. The required content-type declaration must nevertheless be added during write-back.

This does not conflict with the write-back rule in [4.9](#ch-4-9): **reading may be permissive** (a missing declaration can be tolerated when the part is recognizable), while **writing must restore the required declaration**. These are two sides of the same issue.

**3. Strict-to-Transitional namespace conversion is table-driven, not a general branch.**

```go
// namespaceStrictToTransitional maps Strict OOXML namespace URIs to
// Transitional equivalents so encoding/xml can decode either variant.
func namespaceStrictToTransitional(content []byte) []byte
```

The implementation performs only **six replacements**, from `purl.oclc.org/ooxml/...` to `schemas.openxmlformats.org/...`: relationships, officeDocument, chart, comments, image and spreadsheetml/main.

Only these six namespace families are mapped because the scope is limited to parts actually decoded by this engine. Replacing every namespace that resembles a known pattern could inadvertently modify ordinary text whose content happens to contain a similar string.

---

## 4.2 DOCX Body Structure and Streaming Parsing {#ch-4-2}

> **Prerequisite:** [4.1](#ch-4-1) · [3.4 XML Parsing]({{ '/en/office-kernel/part02-foundation.html#ch-3-4' | relative_url }})
> **Related:** [4.3 Core Property Tables](#ch-4-3) · [10.2 Element Model]({{ '/en/office-kernel/part09-model.html#ch-10-2' | relative_url }}) · [11.5 Paragraph Layout and Line-Box Calculation]({{ '/en/office-kernel/part10-layout.html#ch-11-5' | relative_url }})

![Figure 4-2]({{ '/en/office-kernel/assets/fig-04-2-docx-body-stream.svg' | relative_url }})

*Figure 4-2. Four wrapper forms that may occur under `w:body`, and the batch sizes used by streaming decoding (tables by row; paragraphs by child element).*

### Engineering Problem

The `w:body` element does not contain only `w:p` paragraphs. It may also contain the following block-level elements and nested structures:

```
w:body
 ├─ w:p                    paragraph
 ├─ w:tbl                  table
 ├─ w:sdt                  content control (may wrap a paragraph or table)
 ├─ w:customXml            deprecated but still present
 └─ w:p / w:r
      ├─ w:t               text
      ├─ w:tab / w:br       tab / line break
      ├─ w:drawing          drawing (image, shape or chart)
      ├─ w:fldSimple        simple field
      └─ w:instrText        complex-field instruction (with w:fldChar markers)
```

The body may also contain nodes that do not directly generate visible content but still carry structural meaning, including `w:proofErr` (spelling markers), `w:bookmarkStart/End` and `w:commentRangeStart/End`. These nodes must be retained during parsing and write-back; otherwise bookmark or comment ranges may shift.

### Data Structures

```go
type Paragraph struct {
    PPr  *ParaProps   // alignment, indentation, line spacing, numbering, section
    Runs []Run
}
type Run struct {
    RPr  *RunProps    // font, size, bold/italic/underline, color, highlight
    Text string
    Kind RunKind      // Text / Tab / Break / Drawing / Field / Instr
}
```

### Algorithm: Traversing the Body Stream

```
walk(body):
  for node in body.Children:
    switch node.Name:
      "w:p"       → emit paragraph(node)
      "w:tbl"     → emit table(node)          // Section 4.4
      "w:sdt"     → walk(node.sdtContent)     // unwrap and process its content
      "w:sectPr"  → record section properties
      otherwise   → record as unknown and preserve original bytes
```

**`w:sectPr` can occur in two locations:** inside paragraph properties, where it marks the end of that section, and at the end of `w:body`, where it describes the final section of the document. A parser must handle both locations to avoid losing section properties.

### Implementation Risks and Verification

| Pitfall | Symptom | Verification |
|---|---|---|
| Discard `w:proofErr` | Spelling underlines move after write-back | `content_run_xml_equiv_test.go` |
| Treat `w:sdt` as unknown | Text inside content controls disappears | `ce_export_title_test.go` |
| Treat `w:tab` as a space | Tab stops no longer align | `layout_page230_tab_test.go` |
| Recognize only the final body-level `sectPr` | Page numbering is wrong in multi-section documents | `ce_sectpr_roundtrip_test.go` |
| Conflate `w:br` and `w:cr` | A soft line break becomes a hard break | `linebreak_test.go` |

### Engineering Analysis: Why the Body Is Parsed as a Stream

The recursive `walk` algorithm normally requires a relatively complete tree. The actual implementation uses streaming parsing to control intermediate memory use:

```go
// bodyBlockStream emits each w:body child block under ISO 29500-1 §18.2.2.
// It does not construct a DOM for the entire document.
type bodyBlockStream struct {
    dec       *xml.Decoder
    inBody    bool
    sectPr    *base.Element // retain section properties while processing body nodes
    tblChrome *ast.Table
    ...
}
```

Two batch limits make the parsing granularity explicit:

```go
// ceTableRowBatch: CE Next emits at most this many w:tr rows at a time
// (ECMA-376 17.4), avoiding accumulation of an entire table AST.
const ceTableRowBatch = 32

// xmlParaChildBatch: decode at most this many w:p children at once
// (ECMA-376 17.3.1 w:r), avoiding a full subtree decode for a long paragraph.
const xmlParaChildBatch = 64
```

These limits and state fields control parsing granularity and have three principal effects:

1. For DOCX files with many paragraphs, they avoid the memory peak caused by constructing the complete body tree at once.
2. When the upper rendering layer permits it, rows can be processed before the entire table has been parsed.
3. Streaming parsers generally move forward only. Editing operations that require backtracking or changes across paragraphs—for example, splitting a paragraph and recalculating numbering—must first convert the relevant content into a block structure that supports random access.

This is one of the trade-offs discussed again in [13.1, Structured Editing Models]({{ '/en/office-kernel/part12-edit-product.html#ch-13-1' | relative_url }}).

---

## 4.3 DOCX Property Tables and Their Relationships {#ch-4-3}

> **Prerequisite:** [4.2](#ch-4-2)
> **Related:** [10.5 Styles and Colors]({{ '/en/office-kernel/part09-model.html#ch-10-5' | relative_url }}) · [10.6 Numbering Systems and Resolution]({{ '/en/office-kernel/part09-model.html#ch-10-6' | relative_url }}) · [11.5 Paragraph Layout]({{ '/en/office-kernel/part10-layout.html#ch-11-5' | relative_url }})

### Engineering Problem

The final font properties of a run are not determined by a single node. They are resolved from four layers of style information, each of which may define only some of the properties:

```
docDefaults
  → paragraph style w:pStyle (including the basedOn inheritance chain)
    → character style w:rStyle
      → direct formatting w:rPr
```

The four principal parts have distinct responsibilities:

| Part | Responsibility | Common source of errors |
|---|---|---|
| `styles.xml` | Style definitions and inheritance | **Toggle semantics:** `w:b val="0"` means “off,” not “unset.” |
| `numbering.xml` | Numbering and bullets | `abstractNum` and `num` are two levels; `ilvl` has nine levels. |
| `theme1.xml` | Theme fonts and colors | `minorHAnsi` and `minorEastAsia` are **two different font references**. |
| `settings.xml` | Compatibility switches | `doNotExpandShiftReturn` and `compatSetting` affect line breaking. |

### Toggle Inheritance Semantics

```
Style A:          <w:b/>             (bold on)
Direct formatting: <w:b w:val="0"/>  (explicitly off)
```

If an implementation parses the property as an ordinary Boolean and treats every `false` value as unset, an explicit off value in direct formatting may be overridden by an inherited style. The implementation must preserve three states: `unset / on / off`.

The same principle applies to `w:i`, `w:strike`, `w:caps`, `w:smallCaps` and `w:vanish`.

### Numbering Namespace

```
numbering.xml
 ├─ abstractNum[0]  ← abstract nine-level definition (lvlText, numFmt, start, suff)
 ├─ abstractNum[1]
 └─ num[1] → abstractNumId=0; may override startOverride
      └─ paragraphs refer to it through w:numPr/w:numId + w:ilvl
```

Complex cases in Chinese documents include the combination of Chinese sequence markers and multilevel Arabic numbering, as well as numbering-ID collisions when documents are merged. Requirements for merging numbering spaces are documented under `docx/docs/`. When numbering appears incorrectly, inspect the references between `numId` and `abstractNum` before attributing the problem to layout computation.

### Implementation Risks and Verification

| Pitfall | Symptom | Verification |
|---|---|---|
| Treat toggle properties as Boolean values | Text that should be regular becomes bold, or an underline disappears | `style_onoff_pagebreak_test.go` |
| Do not recurse through `basedOn` | Inherited styles are lost | `style_lookup_test.go` |
| Read only `minorHAnsi` from the theme | Chinese text falls back to the default SimSun font | `theme_resolve.go` + `catalog_*` |
| Fail to substitute `%1` in `lvlText` | Numbering displays a placeholder | `content_list_marker_test.go` |
| Ignore `suff` | Spacing between the number and text is wrong | `list_marker_gap_evidence_test.go` |

---

## 4.4 DOCX Block Content and Object Parsing {#ch-4-4}

> **Prerequisite:** [4.2](#ch-4-2)
> **Related:** [11.6 Table Layout and Dimension Calculation]({{ '/en/office-kernel/part10-layout.html#ch-11-6' | relative_url }}) · [11.7 Floating-Object Text Wrapping]({{ '/en/office-kernel/part10-layout.html#ch-11-7' | relative_url }}) · [11.10 Headers and Footers]({{ '/en/office-kernel/part10-layout.html#ch-11-10' | relative_url }})

### Engineering Problem

Some block-level objects discussed in this section reference other parts through relationship IDs; their actual data is stored in separate parts. The parser must follow relationships to locate the target part. When an object is modified or deleted, the corresponding references must also be updated.

### Five Object Categories

| Object | Structure | Common pitfall |
|---|---|---|
| **Table** | `w:tbl` → `w:tblPr` / `w:tblGrid` / `w:tr` → `w:tc` | `vMerge` values `continue` and `restart` must be paired; `gridSpan` must agree with the column structure in `tblGrid`. |
| **Image** | `w:drawing` → `a:blip r:embed="rId5"` → `word/media/*` | **Recursive references:** one image may involve multiple parts, such as SVG with a PNG fallback or EMF with alternate content. |
| **Header/footer** | `w:sectPr` → `w:headerReference r:id` | There are first-page, even-page and odd-page variants; `titlePg` determines whether the first page differs. |
| **Field** | `w:fldSimple` or `fldChar begin/separate/end` plus `instrText` | `PAGE` and `NUMPAGES` require **two-pass evaluation**; see [11.10]({{ '/en/office-kernel/part10-layout.html#ch-11-10' | relative_url }}). |
| **Comments/revisions** | `comments.xml` plus `commentRangeStart/End`; `w:ins` / `w:del` | Discontinuous range markers can become misaligned; text inside `w:del` must not be treated as current body text. |

### Recursive Image Relationships Through rId

```
w:drawing
 └─ a:graphicData
     └─ pic:pic
         └─ pic:blipFill
             └─ a:blip r:embed="rId5"
                 ├── common case: rId5 → media/image1.png
                 └── variant:     rId5 → media/image1.svg
                                  a:extLst also contains fallback
                                  rId6 → image1.png
```

Write-back must update both the SVG and its PNG fallback. If only one resource is replaced, Word may display a different result from other conversion or export tools. The corresponding implementation is in `docx/ce_image_sync.go` and `image_rid_recursion_test.go`.

### Implementation Risks and Verification

| Pitfall | Symptom | Verification |
|---|---|---|
| Handle only `vMerge restart` | Merged-cell height is incorrect | `ce_table_vmerge_rowspan_test.go` |
| Ignore `sectPr` when resolving headers and footers | The same header is used throughout the document | `layout_even_odd_hf_test.go` |
| Evaluate fields only once | Page number displays as `{ PAGE }` | `docx/field_resolve.go` |
| Include `w:del` text in the body | Deleted content reappears | `revision_test.go` |
| Replace only the PNG resource | Word continues to show the old image | `image_rid_recursion_test.go` |

---

## 4.5 XLSX Core Parts and Workbook Structure {#ch-4-5}

> **Prerequisite:** [4.1](#ch-4-1)
> **Related:** [4.6 Styles and Formulas](#ch-4-6) · [11.12 Grid Layout]({{ '/en/office-kernel/part10-layout.html#ch-11-12' | relative_url }}) · [13.5 Spreadsheet Editing and Interaction]({{ '/en/office-kernel/part12-edit-product.html#ch-13-5' | relative_url }})

![Figure 4-5]({{ '/en/office-kernel/assets/fig-04-5-xlsx-sparse.svg' | relative_url }})

*Figure 4-5. A sparse worksheet: only cells that exist are stored. The shared-string table is append-oriented, so text values must be resolved by index.*

### Engineering Problem

XLSX worksheets use sparse storage. The file records only cells that actually exist; a cell that is absent is not equivalent to a cell whose value is an empty string. Building a complete two-dimensional array unconditionally in memory can impose a substantial cost for large worksheets.

```xml
<sheetData>
  <row r="1"><c r="A1" t="s"><v>0</v></c></row>
  <row r="5000"><c r="C5000"><v>3.14</v></c></row>
</sheetData>
```

### Cell Value Types

| `t` | Meaning | Content of `<v>` |
|---|---|---|
| Omitted | Number | Numeric literal |
| `s` | Shared string | Index into `sharedStrings.xml` |
| `str` | Formula string result | String |
| `inlineStr` | Inline string | `<is><t>…</t></is>` |
| `b` | Boolean | `0` / `1` |
| `e` | Error | Such as `#DIV/0!` |

**The shared-string table is referenced by multiple cells in the workbook**, and its indices start at zero. Deleting an entry shifts subsequent indices. Write-back should therefore append entries or rebuild the table while updating every reference. Removing an entry from the middle without updating references is unsafe.

### Implementation Risks and Verification

| Pitfall | Symptom | Verification |
|---|---|---|
| Store the worksheet as a dense two-dimensional array | Large worksheets cause out-of-memory failures | Use a sparse map |
| Treat `t="s"` as a number | The cell displays an index rather than text | XLSX unit tests |
| Treat merged-region interiors as independent cells | Duplicate values appear after export | `penpilot-xlsx-merge-interior-lines` |
| Ignore `dimension` | The reported scroll range is wrong | The implementation may calculate the actual range itself |

---

## 4.6 XLSX Styles and Formula Calculation {#ch-4-6}

> **Prerequisite:** [4.5](#ch-4-5)
> **Related:** [10.5 Colors]({{ '/en/office-kernel/part09-model.html#ch-10-5' | relative_url }}) · [5.3 XF Records in XLS]({{ '/en/office-kernel/part04-binary-office.html#ch-5-3' | relative_url }})

### Engineering Problem

A cell refers to a style definition by an integer index. The complete style is not stored inline in the cell node:

```xml
<c r="A1" s="7"><v>1</v></c>   →  cellXfs[7] in styles.xml
```

The `cellXfs[7]` entry in turn refers to `fonts[i]`, `fills[i]`, `borders[i]` and `numFmts[i]`. When changing a font property, reuse a compatible existing style entry or create a new one. Directly modifying a `cellXfs` entry referenced by multiple cells changes all of those cells.

### Formulas and Cached Results

```xml
<c r="B1"><f>A1*2</f><v>4</v></c>
```

- `<f>` contains the formula text, without the leading `=`.
- `<v>` stores the cached result of formula calculation. It may be omitted. If no cached value is present, a reader that does not recalculate formulas may be unable to display a result. If the cached value disagrees with the formula, a reader that does not recalculate may display a stale or incorrect value.

The project therefore preserves existing formulas and cached results by default. It recalculates and updates the cache only when a user explicitly changes a formula and the calculation engine supports that formula. For formulas that are not supported, the implementation should not generate a plausible-looking but inaccurate cached result.

Shared formulas and array formulas introduce two additional structures:

| Type | Marker | Consideration |
|---|---|---|
| Shared formula | `t="shared" si="0"`; the anchor cell contains `<f>`, dependent cells contain only `si` | Changing the anchor affects the entire group |
| Array formula | `<f t="array" ref="A1:A3">` | Do not change the `ref` range arbitrarily |
| Dynamic array | `_xlfn.` prefix | Preserve the prefix; do not discard the function as unknown |

### Implementation Risks and Verification

| Pitfall | Symptom | Verification |
|---|---|---|
| Modify `cellXfs[i]` directly | Every cell using that style changes | Create a new style entry |
| Discard an existing `<v>` without reason | Readers relying on the cached value may not display a result | Preserve the cache; recalculate after formula changes only when supported |
| Rewrite an array formula as an ordinary formula | Excel reports that part of an array cannot be changed | Check `t="array"` |
| Strip the `_xlfn.` prefix | The function becomes `#NAME?` | Preserve it unchanged |

### Engineering Analysis: Anchors and Dependent Cells in Shared Formulas

As noted above, the anchor cell contains `<f>`, while dependent cells contain only `si`. The corresponding data structure is:

```go
// SharedFormulaOptions describes one cell in a shared formula group
// (ECMA-376 18.3.1.40: <f @t="shared"> / @ref / @si).
//
// A shared formula separates an expression into two parts: the anchor's
// <f> contains the range (@ref) and expression body; other cells in the
// group contain only the sequence number (@si), with no expression body.
// Group membership and numbering are not inferred here. The BIFF ShrFmla
// record (MS-XLS 2.5.198.141) already supplies the range and order.
type SharedFormulaOptions struct {
    Si         int    // group index, written to @si
    Reference  string // A1 range; meaningful only on the anchor, written to @ref
    Anchor     bool   // true = this cell is the anchor; write body and @ref
    AlwaysCalc bool   // true = write ca="1"
}
```

Three implementation constraints follow from this comment.

**1. “Group membership and numbering are not inferred here.”** The writer copies the supplied `Si` and `Reference`; it does not infer group membership from cell contents. The original shared-formula group often comes from a BIFF `ShrFmla` record; see [5.3, XF Records in XLS]({{ '/en/office-kernel/part04-binary-office.html#ch-5-3' | relative_url }}). Inferring the group independently could produce a structure that differs from the source.

**2. An anchor without an expression body must not be written.**

```go
if formula == "" {
    // Without a formula body, the anchor cannot form a valid shared group.
    // Return an error so the caller can fall back to an ordinary value.
    return ErrParameterRequired
}
```

If the anchor has no formula body, return an error and let the caller decide whether to use an ordinary formula representation. Do not emit an incomplete shared-formula structure. This reflects a basic implementation principle: **prefer a simple, verifiable representation over an incomplete or non-conforming structure**.

**3. The formula passed to a dependent cell is not written.** In OOXML, dependent cells contain only the sequence number; the expression exists only once, at the anchor. If the writer also inserts the expression into dependent cells, Excel may treat the group as inconsistent and report an error when recalculating it.

---

## 4.7 XLSX Drawing Objects and Chart Structures {#ch-4-7}

> **Prerequisite:** [4.5](#ch-4-5)
> **Related:** [4.8 PPTX Inheritance](#ch-4-8) · [12.1 Display Lists and Drawing Instructions]({{ '/en/office-kernel/part11-render.html#ch-12-1' | relative_url }})

### Engineering Problem

Excel supports **three generations of image mechanisms**, and a workbook may contain more than one of them:

| Mechanism | Introduced | Structure | Identifying evidence |
|---|---|---|---|
| `drawing.xml` (standard DrawingML) | Excel 2007 onward | `xl/drawings/drawing1.xml` plus relationships to media | Standard DrawingML structure |
| `DISPIMG` | Introduced by WPS | A cell contains `=_xlfn.DISPIMG("ID_xxx",1)`; image data is in `cellimages.xml` | Formula prefix |
| `richValue` / `cellImages` | Newer images in Excel 365 | `metadata.xml` plus `richValueRel.xml` | Inspect relationships in `metadata` |

These mechanisms differ in both package structure and resource references. A parser that supports only one may fail to display images in some workbooks. See the related records `penpilot-xlsx-dispimg` and `penpilot-xlsx-cell-images`.

### Anchors

Images in `drawing.xml` use three anchor types:

- `twoCellAnchor`: position and extent are determined by start and end anchors. By default, changes to the corresponding row and column dimensions affect object size; the exact behavior also depends on `editAs`.
- `oneCellAnchor`: position is anchored to one cell, while explicit dimensions determine object size.
- `absoluteAnchor`: position and dimensions use absolute coordinates and do not depend on cell anchors.

Rendering must consider both the anchor type and `editAs` when calculating position and size. Scaling behavior cannot be inferred from the number of anchors alone.

### Implementation Risks and Verification

| Pitfall | Symptom | Verification |
|---|---|---|
| Recognize only `drawing.xml` | Images in WPS spreadsheets disappear | Probe all three mechanisms |
| Conflate anchor types | Images jump or resize incorrectly | Calculate according to anchor type |
| Fail to synchronize image rIds and drawing data | Images appear as red crosses | [4.9](#ch-4-9) |

---

## 4.8 PPTX Style Inheritance and Property Resolution {#ch-4-8}

> **Prerequisite:** [4.1](#ch-4-1)
> **Related:** [11.12 Canvas Layout]({{ '/en/office-kernel/part10-layout.html#ch-11-12' | relative_url }}) · [12.2 Glyphs and Paths]({{ '/en/office-kernel/part11-render.html#ch-12-2' | relative_url }})

### Engineering Problem

The final font size in a slide's text box may be determined by five layers:

```
presentation.xml
  → slide1.xml
     → slideLayout2.xml
        → slideMaster1.xml
           → theme1.xml
```

Each layer may define only some properties. The final value must be resolved according to the relevant inheritance rules. Ignoring the layout, master or theme layer prevents the parser from reconstructing the text box's complete font and formatting properties.

### The Order of spTree Is the z-Order

```xml
<p:spTree>
  <p:nvGrpSpPr/> <p:grpSpPr/>
  <p:sp>…</p:sp>     <!-- drawn earlier, therefore behind -->
  <p:pic>…</p:pic>
  <p:graphicFrame>…</p:graphicFrame>
</p:spTree>
```

The order of elements in `spTree` determines drawing order and z-order. Parsing and write-back must preserve this order; do not use a data structure that discards ordering semantics.

### Placeholders

```
<p:ph type="title"/> on slide
    → matching placeholder on layout
        → matching placeholder on master
```

Both `idx` and `type` must match. Matching only `type` can associate the wrong placeholder when, for example, a slide contains two body placeholders.

### Implementation Risks and Verification

| Pitfall | Symptom | Verification |
|---|---|---|
| Read only the slide part | Fonts and colors are missing | Resolve all five inheritance layers |
| Reorder `spTree` | z-order changes | Preserve array order |
| Match placeholders by type alone | Content in two body placeholders is swapped | Match `idx` as well |
| Ignore `p:bg` | Slide background becomes white | Background may be defined on the master or layout |

---

## 4.9 OOXML Relationship Management and Document Write-Back {#ch-4-9}

> **Prerequisite:** [4.1](#ch-4-1) · [3.4 XML Parsing]({{ '/en/office-kernel/part02-foundation.html#ch-3-4' | relative_url }})
> **Related:** [13.2 OOXML Modification and Write-Back]({{ '/en/office-kernel/part12-edit-product.html#ch-13-2' | relative_url }}) · [14.1 Document-Fidelity Testing]({{ '/en/office-kernel/part13-methodology.html#ch-14-1' | relative_url }})

### Engineering Problem

Write-back must maintain four categories of information to preserve package integrity and relationship consistency:

1. **Part content** — the data being modified.
2. **Relationships in `_rels`** — must be updated when parts are added or deleted.
3. **`[Content_Types].xml`** — new parts must be declared.
4. **Unknown nodes** — preserve their content and structure when their semantics are not understood; report fidelity loss explicitly if safe preservation is not possible.

An error in any one of these areas may prevent Word from opening the generated file.

### Algorithm: Minimal-Change Write-Back

```
1. Open the original package; do not rebuild it from scratch.
2. Replace only the bytes of modified parts.
3. For a new part: write its bytes → add a relationship → ensure that an applicable content-type declaration exists in `[Content_Types].xml` (add a `Default` or `Override` when necessary).
4. For a deleted part: remove its bytes → remove relationships → remove
   the Override when appropriate.
5. Retain all other unmodified parts, including media. For unknown XML that must be reserialized, preserve nodes, attributes and values as far as possible.
6. Repackage. The original compression method may be reused; all parts
   do not need to be recompressed.
```

### Equivalence Criteria for a Round Trip

Byte-for-byte equality is not an appropriate universal criterion for a document after a parse-and-write round trip. The following differences may be acceptable under the stated conditions:

| Difference | Acceptable? |
|---|---|
| Self-closing `<a/>` versus `<a></a>` | Yes; semantics are equivalent |
| Attribute order changes | Yes; XML attribute order has no semantic significance |
| Namespace-prefix changes | Semantically possible, but should be minimized |
| Indentation or line-ending changes | Yes, except in regions governed by `xml:space="preserve"` |
| Removal of an unused part | **No**; some applications depend on it |

Tests should therefore use **structural comparison**: parse the result into a DOM and compare element and attribute names, attribute values and text, without treating attribute order as significant. They should not compare raw bytes. The repository's `catalog_both_test.go` and `pdf_fidelity_test.go` should be understood according to the objects they actually compare; they do not establish that XML attributes are ordered.

### Implementation Risks and Verification

| Pitfall | Symptom | Verification |
|---|---|---|
| Rebuild the entire package | Unknown parts disappear and the file becomes smaller | Compare the part inventories |
| Fail to register a new part's content type | Word reports corruption | Assert the `[Content_Types]` entry |
| Delete a relationship but not its target | Orphaned part remains; Word may tolerate it, but package size is wasted | Cleanup and validation |
| Use byte equality for tests | Frequent false failures | Structural comparison |
| Reorder `w:sectPr` during save | Section layout becomes incorrect | Modify only necessary nodes |

### Engineering Analysis: Synchronizing the OPC Index and DOM View

The four categories of information described above are not maintained as four independent mapping tables. The implementation organizes them into two related views:

| View | Actual field | Consumers |
|---|---|---|
| OPC index | `d.opcPkg` (`ContentTypes` + `Parts` + `Rels`) | Packaging, write-back and content-type registration |
| DOM view | `d.files` (parsed representations of `word/document.xml`, `*.rels` and `[Content_Types].xml`) | Layout, editing and serialization |

The two views do not stay synchronized automatically. The following functions in `docx/opc_bridge.go` perform the required synchronization:

```go
// syncOPCRelationships copies a .rels part from the OPC index into d.files.
func (d *File) syncOPCRelationships(relsPath string) error

// syncOPCContentTypes copies [Content_Types].xml from the OPC index into d.files.
func (d *File) syncOPCContentTypes() error
```

A typical call sequence occurs when a hyperlink is added in `docx/ce_hooks.go`:

```go
rid, err := rm.AddExternal("word/document.xml", opc.RelTypeHyperlink, url)
if err != nil { return nil, err }
if err := d.syncOPCRelationships("word/_rels/document.xml.rels"); err != nil {
    return nil, err
}
```

The correct order is to update the OPC index first, synchronize the relationship data into the DOM, and then write `r:id="rId7"` into the DOM. If the synchronization step is omitted, the DOM may contain an ID that points to no relationship. This error may not appear during serialization, but Word may report a content error when opening the file.

#### Cleaning Up References When a Part Is Deleted

The part-deletion operation in `cmd/editor_ooxml_mem.go` performs three steps:

```go
next, err := editorOoxmlMemRebuildRemove(pkg, name)
next, rels := editorOoxmlMemDropRelsTo(next, name)
next, droppedOverride := editorOoxmlMemDropContentTypeOverride(next, name)
```

Each line handles a distinct task. Omitting any one of them can leave a dangling reference in the package. Each operation also has a condition that must be considered before modifying the package.

**1. Collect relationship edits before rebuilding the archive.**

```go
// Collect all .rels files that need modification before rebuilding them.
// Rebuilding returns a new slice; replacing the package while iterating
// could otherwise cause later reads to access data outside the old reader.
type relsEdit struct{ name, text string }
var edits []relsEdit
```

Go's standard `zip.Reader` reads archive entries but does not modify them in place. The archive generally has to be rebuilt. If the underlying data is replaced while the old reader is still being traversed, subsequent reads may access invalid data regions. The failure can depend on entry order and data size, so the implementation must manage data lifetimes explicitly.

**2. Do not write a modification that fails validation.**

```go
if msg := editorOoxmlMemCheckXML(out); msg != "" {
    // Skip this edit if it would produce invalid XML.
    // Preserve a diagnosable relationship state rather than writing
    // malformed XML into the package.
    continue
}
```

For the exceptional cases handled by this code, if an XML modification cannot be completed safely, the implementation avoids writing malformed XML and retains a diagnosable relationship state. The trade-off must still be considered in the context of the caller's error-handling policy; a dangling relationship is not generally acceptable.

**3. Retain valid `<Default>` declarations when deleting a part.**

```go
// Every Override must correspond to an existing part. Leaving an Override
// after deleting its part can cause strict consumers to reject the package.
// Return (new package, whether anything changed).
//
// Do not remove a <Default> declaration based on extension: another part
// with the same extension may still use it, and unused Default entries
// are permitted by the specification.
```

The distinction is that an `Override` declares the content type of a specific part, whereas a `Default` declares the default type for a file extension. When a part is deleted, remove an Override that no longer applies. A Default may still be used by other parts with the same extension and must not be removed merely because one part was deleted.

#### Critical Parts That Must Not Be Deleted

Before deletion, the same handler rejects attempts to remove three categories of critical parts:

```go
case "[content_types].xml":
    http.Error(w, "Cannot delete [Content_Types].xml: required OPC package structure.", ...)
case "_rels/.rels":
    http.Error(w, "Cannot delete _rels/.rels: required package-root relationships.", ...)
}
if main := editorOoxmlMemPickMain(editorOoxmlMemFormatOf(sess), parts); strings.EqualFold(main, name) {
    http.Error(w, fmt.Sprintf("Cannot delete main part %s: it is the document itself.", main), ...)
}
```

The response shown to the user should also state what was removed:

> The part has been removed from the in-memory package. The corresponding `<Override>` in `[Content_Types].xml` and the `<Relationship>` entries in the affected `.rels` files have also been removed. Otherwise, the package would contain dangling references and Word could report that the content has a problem.

Error messages and operation results should identify the affected relationship parts and the actual cleanup performed. [Case 4: A Residual Image]({{ '/en/office-kernel/postmortems.html#pm-4' | relative_url }}) demonstrates the failure caused by deleting resource data without synchronizing its declarations and relationships.

---

## Chapter Summary

1. An OPC package locates its main document through the package-root relationship part and validates part types against the content-type table.
2. DOCX parsing involves more than reading `w:p`: it also requires **four-layer style inheritance, three-state toggle semantics and the two-level numbering reference structure**.
3. Block-level objects are referenced, not necessarily inline. Write-back must preserve relationship integrity, including paired SVG/PNG image resources.
4. XLSX uses sparse storage, indexed styles and cached formula values; it also has three historical image mechanisms.
5. PPTX uses five layers of inheritance, and the element array determines z-order.
6. The minimal-change write-back strategy is to **replace only modified parts and copy the rest unchanged**. Tests should use structural comparison.

The next chapter turns to Office binary formats that do not use XML as their primary storage representation: [Chapter 5]({{ '/en/office-kernel/part04-binary-office.html' | relative_url }}).
