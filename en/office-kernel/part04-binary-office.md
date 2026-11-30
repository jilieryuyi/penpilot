---
title: "Chapter 5 — Parsing Binary Office Formats"
sub: "5"
vol: "Volume II · Document Format Parsing"
vol_short: "Volume II · Format Parsing"
order: 4
book: true
lang: en
date: "2026-11-28"
desc: "Examines OLE2/CFB compound-file structures and the principal data organizations used by the binary DOC, XLS and PPT formats."
tags: ["Office", "Document Engine", "Binary Formats"]
nav_prev: "/en/office-kernel/part03-ooxml.html"
nav_prev_title: "Chapter 4 — OOXML Formats and Parsing"
nav_next: "/en/office-kernel/part05-pdf.html"
nav_next_title: "Chapter 6 — PDF Structure and Content Parsing"
level: "Advanced"
prereq: "Chapters 3 and 4"
goals:
  - "Parse CFB directories and streams, and reconstruct document text using the FIB and piece table"
  - "Extract structured content from legacy DOC, XLS and PPT files"
  - "Analyze information loss and its limits when converting legacy Office documents to OOXML"
---

# Chapter 5 — Parsing and Compatibility of Binary Office Formats

DOC, XLS and PPT all use the OLE2/CFB compound-file container, but their internal data structures differ. Each format uses its own directory streams, indexes and record organization. This chapter introduces their principal structures and parsing methods.

The reference implementation in this book does not perform native editing directly on the legacy binary formats. It first extracts document content and converts it into an internal OOXML representation, allowing the common document-processing pipeline to be reused; see [5.5](#ch-5-5). This normalization strategy reduces the implementation complexity of supporting multiple formats, but it may lose format-specific information. The conversion scope must be explicit, and content that cannot be preserved must be reported.

> **Concept reference:** The relationship between a container and its document content is described in [Core Concept 1: OPC Package Structure and Part Relationships]({{ '/en/office-kernel/mental-models.html#mm-1' | relative_url }}). CFB uses FAT chains to manage data sectors. Within DOC, the FIB, piece table and directory streams have distinct addressing responsibilities. The container layer and the document-format layer must be parsed separately.

---

## 5.1 Overview of the DOC File Structure {#ch-5-1}

> **Prerequisite:** [3.2 OLE2 Compound Files]({{ '/en/office-kernel/part02-foundation.html#ch-3-2' | relative_url }})
> **Related:** [5.2 Document Body](#ch-5-2) · [5.5 Format Normalization](#ch-5-5)

### Engineering Problem

The entry point for a `.doc` file is the **FIB** (File Information Block) at the beginning of the `WordDocument` stream. The FIB consists of multiple version-dependent field groups; its total length is not fixed at 512 bytes. FIB versions—Word 6, 95, 97, 2000, 2002 and 2003—differ in field layout. Before parsing the body or other structures, validate the base fields, identify the version and read subsequent fields using the corresponding layout.

### Three Streams

```
WordDocument   ← FIB at the beginning; also contains the "fragment pool"
0Table / 1Table ← one of the two, selected by the FIB fWhichTblStm bit
                 (0 → 0Table, 1 → 1Table)
Data           ← optional
```

The `fWhichTblStm` flag is in the FIB base area and selects the appropriate table stream. If the wrong stream is selected, subsequent structure offsets and content parsing will be incorrect; the result may resemble a character-encoding failure.

### FIB Fields to Read First

| Field | Purpose |
|---|---|
| `nFib` | Version identifier (`0x00C1` = Word 97) |
| `fWhichTblStm` | Selects `0Table` or `1Table` |
| `fcMin` / `ccpText` | Range of the document body in the `WordDocument` stream |
| `fcClx` / `lcbClx` | Location of the CLX (piece table) in the table stream |
| `fEncrypted` / `fObfuscated` | Indicates encryption or obfuscation; see [3.3]({{ '/en/office-kernel/part02-foundation.html#ch-3-3' | relative_url }}) |

### Implementation Risks and Verification

| Pitfall | Symptom | Verification |
|---|---|---|
| Hard-code `1Table` | Content in many documents is corrupted | Read `fWhichTblStm` |
| Parse every FIB using the Word 2003 layout | Fields in older versions are misaligned | Branch on `nFib` first |
| Hard-code the FIB length or body start as 512 bytes | Body and subsequent structure offsets are incorrect | Parse the version-dependent field groups and use the stream offsets defined by the format |

---

## 5.2 DOC Body Structure and Text Parsing {#ch-5-2}

> **Prerequisite:** [5.1](#ch-5-1) · [3.5 `fcCompressed`]({{ '/en/office-kernel/part02-foundation.html#ch-3-5' | relative_url }})
> **Related:** [4.2 DOCX Body Structure]({{ '/en/office-kernel/part03-ooxml.html#ch-4-2' | relative_url }}) · [10.3 Bidirectional Conversion]({{ '/en/office-kernel/part09-model.html#ch-10-3' | relative_url }})

### Engineering Problem

The body of a `.doc` file is not stored as one continuous sequence in logical reading order. Instead, it consists of multiple pieces. Each piece records a physical location in the file stream and a character range in the logical document. The CLX structure describes these pieces through `PlcPcd`, commonly known as the **piece table**.

### Structure

```
CLX
 ├─ Prc[]                     property modifiers (optional; may be skipped initially)
 └─ Pcdt
     ├─ lcb
     └─ PlcPcd
         ├─ CPs[]   ← logical character positions (n + 1 entries)
         └─ Pcd[]   ← n entries, each with fc (physical offset) + fCompressed
```

The `fc` field contains flag bits. Extract the physical offset using `fc & 0x3FFFFFFF`. When `fCompressed` is 1, the piece uses 8-bit character encoding; when it is 0, the piece uses UTF-16LE. The conversion between character count and bytes read must follow the corresponding flag and offset rules.

### Parsing Algorithm

```
for i in 0..n-1:
    cpStart, cpEnd = CPs[i], CPs[i+1]
    charCount = cpEnd - cpStart
    fcRaw = Pcd[i].fc
    isCompressed = (fcRaw & 0x40000000) != 0
    fc = fcRaw & 0x3FFFFFFF
    if isCompressed:
        byteOffset = fc / 2
        bytes = WordDocument[byteOffset : byteOffset + charCount]
        text = decode_using_document_code_page(bytes)
    else:
        bytes = WordDocument[fc : fc + charCount*2]
        text = utf16le_decode(bytes)
```

For a compressed piece, first separate the compression flag from the raw `fc` value, then divide the low 30-bit offset by two. Do not divide the raw value, which still contains the flag bit. The 8-bit text must also be decoded using the document's applicable code page; do not infer CP1252 or GBK solely from the host locale.

### Properties: CHPX, PAPX and STSH

- **CHPX** (character properties): in an FKP page, binary-search by `fc` to obtain `grpprl`, a sequence of property-modification opcodes.
- **PAPX** (paragraph properties): similar structure, with an additional `istd` style index.
- **STSH** (style sheet): an array of `std` records and `lpstd`; `basedOn` forms an inheritance chain, as in [4.3]({{ '/en/office-kernel/part03-ooxml.html#ch-4-3' | relative_url }}).

These properties are represented as opcode sequences composed of `sprm` operations and operands, not as directly addressable structured fields. The parser must interpret each operation using the opcode definition table.

### Implementation Risks and Verification

| Pitfall | Symptom | Verification |
|---|---|---|
| Fail to apply `fc & 0x3FFFFFFF` | Offset is enormous; reads fail | Mask the flag bits |
| Do not divide the 8-bit piece offset by 2 | Text fragments jump to the wrong positions | Apply `fc/2` as required by this implementation |
| Treat `fCompressed` as a compression flag | Text is garbled while layout appears correct | [3.5]({{ '/en/office-kernel/part02-foundation.html#ch-3-5' | relative_url }}) |
| Read pieces in physical order rather than CP order | Text appears in the wrong sequence | Order by CP |

### Engineering Analysis: Style Inheritance Requires a Visited Set

As described above, styles may inherit from other styles through `basedOn`. The implementation resolves the base style recursively and uses a `seen` set to detect cycles:

```go
func (ss *docStylesheet) resolvePara(stds []stdRec, istd int, seen map[int]bool) ParaProps {
    if istd < 0 || istd >= len(stds) || seen[istd] {
        return defaultParaProps()
    }
    seen[istd] = true
    pp := defaultParaProps()
    if stds[istd].istdBase != nilStyle && stds[istd].istdBase != istd {
        pp = ss.resolvePara(stds, stds[istd].istdBase, seen)
    }
    if len(stds[istd].papx) > 2 {
        prls := parseGrpprl(stds[istd].papx, 2)
        applyGrpprlPara(&pp, prls)
    }
    return pp
}
```

`resolveRun` follows the same pattern: it uses the same `seen` set and checks `istdBase != istd`.

The implementation includes four boundary checks and safeguards:

| Safeguard | Failure if omitted |
|---|---|
| Return when `seen[istd]` is already true | A cycle such as **Style A → B → A** causes unbounded recursion and stack overflow (Case 9). |
| Check `istd < 0 || istd >= len(stds)` | An `istdBase` reference to a nonexistent style causes a panic. |
| Check `istdBase != istd` | A direct self-reference causes immediate infinite recursion. |
| Recurse first, then apply the current style's `papx` | A child style should **override** its parent; reversing the order makes the parent override the child. |

The first and third checks address different cases. `istdBase != istd` detects only a direct self-reference; it cannot detect a multi-node cycle such as A → B → A. The `seen` set detects a repeated node along the current recursion path and must therefore be updated before recursion continues.

For recursive references driven by file data—such as `basedOn`, parent-node indexes or successor offsets—the implementation should detect cycles with a visited set and validate index ranges at the recursion boundary. Such cycles may be introduced by incomplete template modifications or file-generation processes; they are not necessarily the result of malicious input.

When `resolvePara` stops early, it returns `defaultParaProps()` rather than a zero-value struct. For paragraph properties, zero values may represent unintended layout settings, such as zero line spacing or an uninitialized alignment state.

> This is the same failure described in [Case 9: A Cyclic Style Inheritance Chain]({{ '/en/office-kernel/postmortems.html#pm-9' | relative_url }}). The DOCX `basedOn` chain in [4.3]({{ '/en/office-kernel/part03-ooxml.html#ch-4-3' | relative_url }}) presents the same problem in another implementation.

---

## 5.3 XLS Workbook Structure and BIFF8 Parsing {#ch-5-3}

> **Prerequisite:** [3.2 OLE2 Compound Files]({{ '/en/office-kernel/part02-foundation.html#ch-3-2' | relative_url }}) · [4.6 XLSX Styles]({{ '/en/office-kernel/part03-ooxml.html#ch-4-6' | relative_url }})
> **Related:** [5.5 Format Normalization](#ch-5-5) · [13.5 Spreadsheet Editing and Interaction]({{ '/en/office-kernel/part12-edit-product.html#ch-13-5' | relative_url }})

### Engineering Problem

BIFF8 organizes workbook data as a linear record stream. Each record contains an identifier, a length and a payload:

```
Record{id uint16, len uint16, payload}
```

Before processing the records that follow, the parser must build and resolve several index structures that later records reference.

### Three Principal Tables

| Structure | Purpose | Common pitfall |
|---|---|---|
| **SST** (Shared String Table) | Stores strings centrally; cells refer to them by index | `CONTINUE` records extend the table. Strings spanning records must be concatenated, and a continuation may repeat the character-width flag. |
| **XF** (Extended Format) | Style index for cells | Indexes 0–14 are built-in styles and must not be overwritten. |
| **XFExt** | Extensions to XF, including exact RGB colors and gradients | Older versions may omit it; fall back to the palette when absent. |

### Colors: Palette and RGB

```
BIFF8 color = palette index (0–55)
  → default 56-color palette
  → may be replaced by a PALETTE record
  → exact color may be supplied by RGB in XFExt, if present
```

If the parser reads only palette indexes and ignores exact RGB values in XFExt, the reconstructed colors may differ from the source. The repository has dedicated handling for this case (`penpilot-xls-xfext-colors`).

### Preserving Formulas and Cached Results

```go
type Formula struct {
    Text   string   // formula decompiled from rgce
    Cached Value    // cached value in the same record
}
```

This is similar to the relationship between `<f>` and `<v>` in XLSX; see [4.6]({{ '/en/office-kernel/part03-ooxml.html#ch-4-6' | relative_url }}). When formulas are not recalculated, applications commonly rely on cached values to display results. If formula decompilation is not supported, preserve the cached value and avoid damaging the original record.

### Drawings: `msoDrawingGroup`

Images and shapes in `.xls` use MS-ODRAW (OfficeArt). They are distributed across `MSODRAWINGGROUP` and multiple `MSODRAWING` records. Each shape is located through an `FSPA` structure in `cObj` (with coordinate units such as 1/65536 pt).

### Implementation Risks and Verification

| Pitfall | Symptom | Verification |
|---|---|---|
| Fail to concatenate SST `CONTINUE` records | Long strings are truncated | XLS unit tests |
| Read the palette but not XFExt | Color mismatch | `penpilot-xls-xfext-colors` |
| Overwrite built-in XF entries | Formatting across the worksheet is corrupted | Treat indexes 0–14 as read-only |
| Write formula text without its cached value | The workbook opens with `#VALUE!` | Preserve both formula and cache |

---

## 5.4 PPT Structure and Content Parsing {#ch-5-4}

> **Prerequisite:** [3.2 OLE2 Compound Files]({{ '/en/office-kernel/part02-foundation.html#ch-3-2' | relative_url }})
> **Related:** [4.8 PPTX Inheritance]({{ '/en/office-kernel/part03-ooxml.html#ch-4-8' | relative_url }}) · [11.12 Canvas Layout]({{ '/en/office-kernel/part10-layout.html#ch-11-12' | relative_url }})

### Engineering Problem

The principal data organization in `.ppt` is a network of references among persistent objects, not a simple sequential record stream. Persistent objects are located through in-stream offsets and instance identifiers. The parser must therefore build a persistent-object directory before resolving individual objects.

### Entry Chain

```
Current User stream
 ├─ UserEditAtom (last editing position)
 │    → lastSlideID, docPersistIdRef, ...
 └─ follow offsetToPersistDirectory to locate the persist directory
      → offsets of individual objects
```

The `PowerPoint Document` stream contains the objects themselves:

```
Document → SlideListWithText → Slide → Shape
```

### Text Is Stored in Atoms

Slide text is stored in **TextAtom** records: `TextCharsAtom` uses UTF-16, while `TextBytesAtom` uses 8-bit text. The `StyleTextPropAtom` records before and after each text block provide character and paragraph properties. Text is paired with a sequence of formatting runs.

The text and formatting runs correspond by character count. If the text length changes but the formatting runs are not adjusted, the two structures become misaligned. Parsing should therefore split text according to run lengths rather than treating each paragraph as one indivisible unit.

### Scope of Native `.ppt` Write-Back

- Rewriting the object graph requires recalculating many offsets and references.
- The `Current User` chain has three layers; changing one location requires synchronizing all three.
- Even official tools commonly use “Save As” for these files rather than modifying them in place.

The project therefore uses a read-only parsing strategy and exports content to PPTX through `--cmd=export.pptx`. The original PPT file remains unchanged. This makes the current editing boundary explicit.

### Implementation Risks and Verification

| Pitfall | Symptom | Verification |
|---|---|---|
| Parse records sequentially without resolving references | Object references are incorrect | Build the persist table first |
| Split text by paragraph rather than run | Formatting shifts into the next paragraph | Split according to run lengths |
| Treat `TextBytesAtom` as UTF-8 | Chinese text becomes garbled | The atom uses CP1252 or a local code page |
| Claim that PPT can be saved natively | PowerPoint reports that the output is corrupted | State explicitly that native write-back is unsupported |

---

## 5.5 A Unified Mapping Strategy for Multiple Document Models {#ch-5-5}

> **Prerequisite:** [5.2](#ch-5-2) · [5.3](#ch-5-3) · [5.4](#ch-5-4) · [4.9 Write-Back]({{ '/en/office-kernel/part03-ooxml.html#ch-4-9' | relative_url }})
> **Related:** [10.1 Semantic Source of Truth]({{ '/en/office-kernel/part09-model.html#ch-10-1' | relative_url }}) · [1.3 Unified Abstract Model]({{ '/en/office-kernel/part00-intro.html#ch-1-3' | relative_url }})

![Figure 5-5]({{ '/en/office-kernel/assets/fig-05-1-normalize.svg' | relative_url }})

*Figure 5-5. Three binary readers (DOC, XLS and PPT) parse their respective formats and feed a shared semantic model, which is then used by rendering and export.*

### Engineering Problem

Implementing a separate layout engine for DOC, XLS and PPT would duplicate substantial functionality and create long-term maintenance costs. The reference implementation adopts format normalization: each legacy format is parsed independently and mapped to the corresponding internal OOXML model, allowing subsequent processing stages to be reused.

### Normalization Paths for the Three Formats

| Input | Intermediate representation | Output |
|---|---|---|
| `.doc` | DOCX AST (the `Paragraph`/`Run` structures described in [4.2]({{ '/en/office-kernel/part03-ooxml.html#ch-4-2' | relative_url }})) | Rendering, PDF export or DOCX export |
| `.xls` | XLSX model (worksheets, sparse cells and style indexes) | Rendering or XLSX export |
| `.ppt` | PPTX model (slides, `spTree` and five-layer inheritance) | Rendering or PPTX export |

The corresponding methods are `ExportDocx`, `ExportXLSX` and `ExportPPTX`. They are deliberately **not** part of `document.Office`; see [1.3]({{ '/en/office-kernel/part00-intro.html#ch-1-3' | relative_url }}).

### Recording and Explaining Information Loss

Format normalization may lose information. The relevant limitations must be stated explicitly in the conversion result.

| Information loss | Example |
|---|---|
| Structural degradation | A complex field in DOC becomes static text in the DOCX representation |
| Formula degradation | An XLS formula cannot be decompiled, so only its cached value is retained |
| Feature loss | PPT animations and transitions are not written to the PPTX output |

The conversion result should list the content that could not be preserved and explain its impact. Information must not be silently discarded.

### Implementation Risks and Verification

| Pitfall | Symptom | Verification |
|---|---|---|
| “Improve” the data during normalization | Source-format behavior is flattened and cannot be reproduced | Preserve original values where possible |
| Fail to report information loss | Users assume a 100% conversion | Emit an explicit loss report |
| Reimplement downstream processing for each format | The same defect must be fixed in multiple pipelines | Reuse the unified model and downstream processing where semantics can be mapped safely |

---

## Chapter Summary

1. **DOC:** Read the FIB first (`nFib` and `fWhichTblStm`), then decode the piece table, including the `fc` mask and the `fc/2` conversion.
2. **XLS:** Handle SST (including `CONTINUE`), XF/XFExt (palette and exact RGB), and cached formula values.
3. **PPT:** Build the persistent-object table first; split text by runs within atoms. **Native in-place write-back is not implemented; export to PPTX instead.**
4. For systems that support multiple input and output formats, a unified intermediate model can reduce pairwise conversion paths and allow rendering and export capabilities to be reused. Whether this strategy is appropriate depends on semantic differences among formats and the cost of conversion. Information that cannot be preserved must be reported explicitly.

The next chapter examines PDF structure and content parsing: [Chapter 6]({{ '/en/office-kernel/part05-pdf.html' | relative_url }}).
