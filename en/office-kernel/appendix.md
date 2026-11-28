---
title: "Appendices A–F: Terminology, Specifications and Technical Index"
sub: "Appendices A–F"
vol: "Appendices"
vol_short: "Appendices"
order: 18
book: true
lang: en
date: "2026-11-28"
desc: "Consolidates the terminology, measurement units, file-format identification methods, typical failures and source-code structure index used throughout the book."
tags: ["Office", "Document Engine"]
nav_prev: "/en/office-kernel/part17-architecture-perf.html"
nav_prev_title: "Chapter 18 — Architecture Evolution and Performance Optimization"
nav_next: "/en/office-kernel/lab.html"
nav_next_title: "Appendix G — Experiments and Practical Exercises"
level: "Reference"
prereq: "None"
goals:
  - "Use the terminology, unit conversions, format-identification and failure indexes to locate technical information as needed"
---

# Appendices

> **Navigation:** [Contents]({{ '/en/catalog.html' | relative_url }})
> **Previous:** [Chapter 18 — Architecture Evolution and Performance Optimization](part17-architecture-perf.html)

These appendices consist of six parts: technical terminology, measurement-unit conversion, file-format identification, typical failures, package-structure reference and a failure-diagnosis index. Each part identifies the related sections in the main text to support topic-based lookup.

| Appendix | Contents | When to use it |
|---|---|---|
| [A. Terminology](#app-a) | Terms and abbreviations used throughout the book | Look up technical terms and abbreviations |
| [B. Unit Conversion](#app-b) | twip / EMU / pt / px / mm | Verify length units and coordinate conversions |
| [C. Format-Identification Decision Tree](#app-c) | Identify formats from file characteristics | Diagnose incorrect format detection |
| [D. Failure Quick Reference](#app-d) | Common failures grouped by category | Look up typical symptoms and their causes |
| [E. Package-Structure Index](#app-e) | Mapping between repository directories and chapters | Locate source code by functional area |
| [F. Failure-Diagnosis Index](#app-f) | Common symptoms and diagnostic directions | Find relevant chapters from a reported symptom |

---

## Appendix A. Technical Terminology {#app-a}

### Containers and Packaging Formats

| Term | Meaning |
|---|---|
| **OPC** | Open Packaging Conventions. Based on ZIP; `[Content_Types].xml` and `_rels/` describe content types and relationships between package parts. |
| **part** | A member file inside a package, such as `word/document.xml`. |
| **relationship** | A directed reference between parts, with `Id`, `Type` and `Target`. `TargetMode="External"` indicates a target outside the package. |
| **OLE2 / CFB** | Compound File Binary. A compound-file container organized into sectors and used as the underlying packaging format for `.doc`, `.xls`, `.ppt`, `.msi` and other formats. |
| **stream / storage** | Objects in CFB used respectively to store data streams and organize hierarchical structures. |
| **SectorShift** | The exponent used to determine sector size: 9 means 512 bytes; 12 means 4,096 bytes. |
| **PalmDB / PDB** | A record-oriented container used as the underlying packaging format for `.mobi`, `.azw3`, `.prc` and related formats. |
| **Persist object** | A persistent object in `.ppt`, located through the persist-object directory. |

### Document Structure

| Term | Meaning |
|---|---|
| **run** | A continuous text fragment with the same character-format properties; a common minimum unit for text editing. |
| **FIB** | File Information Block. The information block in a `.doc` file, containing fields such as `nFib`, `fcMin` and `fcClx`. |
| **CLX / PlcPcd** | Text-fragment addressing structures in `.doc`, used to map CP (character positions) to FC (file offsets). |
| **CHPX / PAPX / STSH** | Structures in `.doc` describing character properties, paragraph properties and style definitions, respectively. |
| **SST** | Shared String Table. A structure used to store shared strings in `.xlsx` and `.xls`. |
| **XF / XFExt** | Cell-format and extended-format records in `.xls`. Exact RGB color information is stored in XFExt. |
| **xfrm** | DrawingML transformation properties describing an object's position, dimensions, rotation and flipping. Lengths use EMU. |
| **spTree** | The shape tree in `.pptx`. The order of its child elements determines drawing order (z-order). |
| **placeholder** | A mechanism in `.pptx` for inheriting layout properties, usually matched using both `idx` and `type`. |
| **sectPr** | The section-properties element in `.docx`. It may appear in paragraph properties or at the end of `body`. |
| **three-state toggle** | A Boolean-style property with three states: unset, enabled and disabled. An unset value generally follows style inheritance rules. |
| **domain / field** | A document field, such as `PAGE` or `NUMPAGES`, whose displayed result must be calculated or updated. |
| **SDT** | Structured Document Tag (`w:sdt`), a wrapper-style content control. |

### PDF

| Term | Meaning |
|---|---|
| **Indirect object** | `N G obj … endobj`, addressed by the pair `(N, G)`. |
| **xref** | Cross-reference table (or xref stream), recording byte offsets for objects. |
| **trailer** | Contains references such as `/Root`; incremental updates are linked through `/Prev`. |
| **CTM** | Current Transformation Matrix. |
| **CID / GID** | Character ID / glyph ID. `code → CID → GID` represents three distinct mappings. |
| **ToUnicode** | A mapping from PDF character codes to Unicode characters, used by text extraction, search and copying. |
| **JBIG2 / JPX** | Compression formats for binary images and JPEG 2000 images, respectively. |
| **Incremental update** | Retains existing file content and appends new cross-reference and object data at the end. In digital-signature scenarios, this mechanism is commonly used to preserve the previously signed byte range. |

### E-books

| Term | Meaning |
|---|---|
| **MOBI7 / KF8** | The earlier MOBI format and its later format, KF8 (commonly using the AZW3 extension). Some files contain data for both formats. |
| **EXTH** | The MOBI extended header, containing metadata records. |
| **Frag / Skeleton** | The KF8 body-fragment structure. Fragments are combined into a complete body according to `insertOffset`. |
| **INDX / TAGX** | MOBI index structures. |
| **NAVM / DIRM** | DjVu navigation and directory chunks. |
| **IW44 / JB2** | The DjVu background layer (wavelet) and foreground layer (binary image), respectively. |
| **LIT / CHM** | Microsoft Reader e-book format and Compiled HTML Help format. They use their respective container structures and LZX compression. |

### Typesetting

| Term | Meaning |
|---|---|
| **advance** | The distance by which the text cursor moves in the writing direction during layout. |
| **ascent / descent / lineGap** | Measurements above the baseline, below the baseline and the additional line gap. Together they contribute to line-height calculation. |
| **hhea vs. OS/2** | Two different sets of vertical metrics in font files. They should be selected according to the applicable layout rules and should not be mixed indiscriminately. |
| **line breaking / prohibited breaks / hanging punctuation** | Rules for determining line-break positions, restricting certain characters from appearing at the start or end of a line, and allowing punctuation to extend beyond the text boundary. |
| **widow/orphan control** | Controls isolated lines at page boundaries, avoiding a single line appearing alone at the top or bottom of a page. |
| **wrapping** | The way text flows around a floating object; the available modes are defined by the document format and layout rules. |
| **Display List** | A sequence of drawing commands between layout and output backends. |
| **hit testing** | Determining the corresponding text position or document object from page coordinates. |
| **semantic address / hit map** | Index systems for semantic positions in a document and hit regions on a page. Their semantic boundaries must remain distinct. |
| **dirty region** | The region that must be re-laid out or redrawn after content changes. |

### Engineering

| Term | Meaning |
|---|---|
| **Idempotence** | `f(f(x)) == f(x)`. |
| **Structural equality** | Comparing parsed document structures rather than file bytes directly; used to verify structural consistency before and after write-back. |
| **Round trip** | Read → write → read again. |
| **Loss record** | An explicit record of information that cannot be preserved during a lossy conversion, including a description of each loss. |
| **Silent layout** | A fast layout result that does not calculate complete pagination information such as page numbers, headers and footers. It must not be used as the final layout result. |
| **Gate** | A capability decision mechanism that determines whether a format supports a particular operation. Whether a file can be opened should be determined by `Openable()`, not `Integrated()`. |

---

## Appendix B. Document Measurement-Unit Conversion {#app-b}

### Length-Unit Conversion

| From | To pt | Notes |
|---|---|---|
| **twip** | `/ 20` | Common Word unit; 20 twips = 1 pt |
| **EMU** | `/ 12700` | DrawingML unit; 12,700 EMU = 1 pt |
| **px (96 DPI)** | `× 72 / 96 = × 0.75` | CSS pixels converted at 96 DPI |
| **mm** | `× 72 / 25.4 ≈ × 2.8346` | Common paper-size unit |
| **cm** | `× 72 / 2.54 ≈ × 28.3465` | |
| **inch** | `× 72` | |
| **Half-point** (`w:sz`) | `/ 2` | The value of `w:sz` is in half-points: `w:sz w:val="24"` represents 12 pt. |

### Common Fixed Values

| Quantity | Value |
|---|---|
| A4 | 210 × 297 mm = 595.28 × 841.89 pt |
| Letter | 8.5 × 11 in = 612 × 792 pt |
| Word default margins | 1 in top and bottom; 1.25 in left and right in some older templates, or 1 in in some newer templates |
| Common Latin line height | Approximately 1.15–1.2 times the font size, depending on font metrics and layout settings |
| Common Chinese line height | Approximately 1.3–1.5 times the font size, depending on font metrics and layout settings |

### Zoom and DPI Conversion

```
At 300 DPI, 1 pt = 300/72 ≈ 4.1667 px
Raster dimensions = DPI × physical size (inches)
Screen resolution = devicePixelRatio × zoom × pt × 96/72
```

### Color-Modulation Parameters

| Property | Meaning |
|---|---|
| `lumMod` / `lumOff` | Luminance multiply / offset (HSL space) |
| `w:themeTint` | **Not** a “brightness percentage”; uses hexadecimal channel mixing (see the OOXML specification for the formula) |
| `w:themeShade` | Similarly, a darkening operation |

The two properties use different calculation formulas. Confusing them can produce incorrect lightness or darkness. See [10.5]({{ '/en/office-kernel/part09-model.html#ch-10-5' | relative_url }}).

> Color values use the six-digit hexadecimal format `#RRGGBB`. The tools do not accept color names in Chinese.

---

## Appendix C. File-Format Identification Decision Tree {#app-c}

**The order of checks affects the identification result.** Inspect file characteristics in the order shown in the decision tree; see [2.6]({{ '/en/office-kernel/ch01-format-map.html#ch-2-6' | relative_url }}).

```mermaid
graph TD
  S[Read first N bytes] --> A{RAR signature?}
  A -->|Yes| A1{PDG archive?}
  A1 -->|Yes| PDG[DocPDG]
  A1 -->|No| CBR[DocCBR]
  A -->|No| B{"%PDF- ?"}
  B -->|Yes| PDF[DocPDF]
  B -->|No| C{"FORM + AT&T ?"}
  C -->|Yes| DJVU[DocDjVu]
  C -->|No| D{"{\rtf ?"}
  D -->|Yes| RTF[DocRTF]
  D -->|No| E{FB2 signature?}
  E -->|Yes| FB2[DocFB2]
  E -->|No| F{"BOOK@60 / MOBI@64?"}
  F -->|Yes| MOBI{FileVersion==8<br/>or BOUNDARY<br/>or EXTH121 → KF8}
  MOBI -->|Yes| AZW3[DocAZW3]
  MOBI -->|No| MOBI7[DocMOBI]
  F -->|No| G{"ITOLITLS ?"}
  G -->|Yes| LIT[DocLIT]
  G -->|No| H{"ITSF ?"}
  H -->|Yes| CHM[DocCHM]
  H -->|No| I{"<html / <!DOCTYPE ?"}
  I -->|Yes| HTML[DocHTML]
  I -->|No| J{"data[40:44]==' EMF' ?"}
  J -->|Yes| EMF[DocEMF]
  J -->|No| K{"D0CF11E0A1B11AE1 ?"}
  K -->|Yes| OLE2[DocUnknown<br/>inspect streams for doc/xls/ppt]
  K -->|No| L{"504B0304 ?"}
  L -->|Yes| M{epub?}
  M -->|Yes| EPUB[DocEPUB]
  M -->|No| N{odt?}
  N -->|Yes| ODT[DocODT]
  N -->|No| O[DocUnknown<br/>inspect OOXML content]
  L -->|No| P{"D7CDC69A ?"}
  P -->|Yes| WMF[DocWMF]
  P -->|No| Q{CSV sniffing passes?}
  Q -->|Yes| CSV[DocCSV]
  Q -->|No| R{Markdown features?}
  R -->|Yes| MD[DocMD]
  R -->|No| T[DocText]
```

### File Signatures and Identification Evidence

| Format | Criterion |
|---|---|
| ZIP | `50 4B 03/05/07` |
| OLE2 | `D0 CF 11 E0 A1 B1 1A E1` |
| PDF | `%PDF-` (allowing `\012` and a UTF-8 BOM prefix) |
| DjVu | `AT&T` followed by `FORM` |
| RTF | `{\rtf` |
| LIT | `ITOLITLS` |
| CHM | `ITSF` |
| EMF | `data[40:44] == " EMF"` |
| WMF (placeable) | `D7 CD C6 9A` (`0x9AC6CDD7`) |
| PDB/MOBI | `BOOK` at offset 60 or `MOBI` at offset 64 |
| FB2 | XML content characteristics (**must be checked before IsText**) |

### Three Constraints on Identification Order

1. Check FB2 before `IsText` to avoid identifying XML-based FB2 files as plain text.
2. Check CHM before `IsHtml` to avoid misclassifying HTML content inside a CHM container.
3. Check CSV after `IsMarkdown` to avoid misclassifying Markdown tables as CSV.

