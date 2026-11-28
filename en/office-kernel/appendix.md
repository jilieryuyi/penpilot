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

## Appendix D. Typical Failures and Solutions {#app-d}

This appendix organizes common failures according to the seven categories introduced in [14.4]({{ '/en/office-kernel/part13-methodology.html#ch-14-4' | relative_url }}). Identify the category first, then use the corresponding symptom and diagnostic information.

### 1. Three-State Properties (Unset vs. Explicitly Set)

| Common problem | Possible symptom |
|---|---|
| A toggle property is represented only as a Boolean | An inherited value cannot be reliably retained or overridden |
| Treat `indent == 0` as unset | First-line indentation cannot be cleared; the inherited value remains active |
| Treat an explicitly empty style value as unset | An inherited style cannot be cleared |
| Confuse `nil` and `none` for table borders | An attempt to remove a border restores the default border instead |

### 2. Encoding and Compression-Flag Semantics

| Common problem | Possible symptom |
|---|---|
| Interpret `fcCompressed` as a compression-state flag | Text decoding in `.doc` fails and Chinese characters may become garbled |
| Do not apply the `fc/2` conversion to the FC value of an 8-bit piece | Incorrect file-offset calculation |
| Decode each `\\'hh` byte independently | One Chinese character becomes two unrelated symbols |
| Ignore `textEncoding` when choosing between 1252 and 65001 | MOBI body text is decoded incorrectly |
| Change the encoding when saving CSV | User scripts can no longer read the file |

### 3. Index Spaces and Coordinate Mapping

| Common problem | Possible symptom |
|---|---|
| Mix semantic addresses with hit-map indexes | The hit position does not correspond to the actual text position |
| Use a paragraph ordinal (such as “the third paragraph”) as a persistent address | Inserting content shifts the original selection |
| Implement `A1 ↔ (row, col)` conversion independently in multiple modules | Cell positions disagree during drag-to-fill |
| Omit row or column from a cell address | Selection across cells is calculated incorrectly |
| Use page width instead of column width for table autofit | A table extends beyond the available width in multi-column layout |

### 4. Lifecycle Management (Inconsistent Cache and Object Lifetimes)

| Common problem | Possible symptom |
|---|---|
| Do not invalidate dependent layout caches together | Hit testing continues to use outdated positions |
| Use a floating-point font size directly as a cache key | Cache keys become unstable and the hit rate falls |
| Omit available width or the font-fallback chain from the cache key | Old line breaks are reused after fonts or page width change |
| Do not compact collaboration logs | Logs accumulate and memory usage grows |
| Treat silent-layout output as final layout | Page numbers, headers and footers may be incorrect |

### 5. Asynchronous Call Contracts

| Common problem | Possible symptom |
|---|---|
| An IPC bridge method does not return a Promise | The caller's `.catch` call throws an exception, potentially leaving a blank page |
| Do not assign a fallback Proxy to the object reference actually held by the page | Fallback logic is not executed and a method-not-found error occurs |
| Do not set view bounds | Canvas dimensions are zero and the page cannot be drawn |
| Commit editing operations during IME composition | Chinese input is interrupted or text becomes corrupted |
| Call `focus()` directly after hit testing without controlling scrolling | The page scrolls unexpectedly |

### 6. Boundary Values and Sentinel Handling

| Common problem | Possible symptom |
|---|---|
| Treat `0xFFFFFFFF` as a valid KF8 section-header offset | AZW3 parsing fails |
| Identify KF8 using only one criterion | False positives or false negatives involving `FileVersion`, `BOUNDARY` and EXTH 121 |
| Read `mimetype` without verifying that it is the first ZIP member and stored without compression | EPUB or ODT cannot be opened correctly |
| Sort image filenames lexicographically | `10.jpg` appears before `2.jpg`, producing an incorrect comic-page order |
| Reuse a regular expression with mutable `lastIndex` inside recursive parsing | Match positions become inconsistent or the recursive process fails to terminate |

### 7. State Isolation During Recursive Processing

| Common problem | Possible symptom |
|---|---|
| Reuse a module-level global regular expression during recursion | The page may become unresponsive without a clear error |
| Fail to push the current style or CTM state before recursive processing | Formatting or transformation state becomes incorrect at deeper nesting levels |
| Do not push clipping state onto the stack | Subsequent content is clipped unexpectedly |
| Multiple concurrent tasks modify a singleton cache | Processing results become nondeterministic |

### Typical Problems by File Format

| Format | Common problem | Possible symptom |
|---|---|---|
| DOCX | Process only one occurrence of `sectPr` | Page settings are not applied correctly in multi-section documents |
| DOCX | Fail to preserve `w:proofErr` | Spelling and grammar markers are displayed incorrectly |
| DOCX | Allow a page break inside an intermediate row of a `vMerge` region | A merged cell is split incorrectly across pages |
| DOCX | Treat a `floatOnly` paragraph as empty | Floating image is omitted |
| DOCX | Include a `behindDoc` object in text-wrapping calculations | Subsequent text is shifted unnecessarily |
| DOCX | Ignore `minorEastAsia` font settings | Chinese theme-font settings are not applied |
| DOCX | Use the `lumMod` formula to calculate `themeTint` | Theme colors have incorrect brightness |
| XLSX | Read sparse data as a dense matrix | Memory consumption increases substantially |
| XLSX | Overwrite built-in XF records 0–14 in an XLS file | Excel may fail to open the file |
| XLSX | Treat shared, array or dynamic-array formulas as ordinary formulas | Formula calculation or display is incorrect |
| XLS | Fail to concatenate `CONTINUE` records into the SST | Long shared strings are truncated |
| XLS | Read exact RGB colors only from XF records | Extended color information in XFExt is missed |
| PPTX | Fail to process the five-level property-inheritance chain | Font properties or object positions are incorrect |
| PPTX | Match placeholders using only `idx` or `type` | Placeholder inheritance is mismatched |
| PPT | Fail to split `TextAtom` according to run lengths | Multiple text fragments are merged into one block |
| PPT | Attempt to write back directly to the original format | File structure may be damaged; the current implementation supports Save As PPTX only |
| PDF | An xref offset is wrong by one byte | Cross-reference entries point to incorrect objects and the file may not open |
| PDF | Fail to generate a `/ToUnicode` mapping | Text cannot be searched or copied correctly |
| PDF | Fail to process the `Predictor` parameter in an image stream | Decoded image data is incorrect |
| PDF | Guess the end of inline image data (`EI`) heuristically | Image boundaries are misidentified, affecting subsequent content |
| MOBI | Fail to truncate the body according to `textLength` | Invalid characters appear at the end of the body |
| MOBI | Handle the starting index of `recindex` incorrectly | Image resources are mislocated, shifted or missing |
| KF8 | Fail to combine Frag and Skeleton according to `insertOffset` | Body fragments appear in the wrong order or are incomplete |
| DjVu | Fail to handle shared JB2 dictionaries (`Djbz` / `INCL`) | The foreground layer cannot be decoded correctly |
| PDG | Sort pages by filename rather than reading order | Pages appear in the wrong sequence |
| PDG | Skip a damaged page without retaining its position | Subsequent page numbers or indexes shift |
| CBR | Fail to handle solid compression, `-hp` encrypted headers or multipart archives | The archive cannot be decoded correctly |
| EMF | Interpret `PS_NULL` or `BS_NULL` as a black pen or brush | Large areas of a graphic are filled in black |
| WMF | Interpret record lengths as DWORD units | Record boundaries are calculated incorrectly and parsing may go out of range |
| RTF | Fail to add 65536 to a negative `\\uN` value | Less common characters become garbled |
| HTML | Do not implement implicit closure of `<p>` elements | Multiple paragraphs are parsed as one block |
| Markdown | Do not separate block-level and inline parsing | Characters such as `*` inside code blocks are interpreted as emphasis |

### Typical Engineering-Implementation Problems

| Common problem | Possible symptom |
|---|---|
| Use byte equality to verify write-back | False failures for files whose serialization differs but whose structure is equivalent |
| Conversion is not idempotent | File size increases after repeated conversions |
| A `go:embed` directive references an empty directory | Go compilation fails |
| Front-end assets change without rebuilding the Go program | Embedded assets remain at the old version |
| Release build does not update the version number | Installation packages from different versions may overwrite one another |
| AI modifies OOXML directly without using the document-editing interface | Document-model and UI state are not synchronized |
| Use `Integrated()` to decide whether a file can be opened | Markdown, HTML and TXT may be rejected incorrectly |
| Model format capabilities as one linear hierarchy | XLSX may be incorrectly classified as supporting object-level editing |
| A performance probe clears `localStorage` | User preferences may be erased because `initScript` runs again on each navigation |

---

## Appendix E. Package-Structure Reference {#app-e}

The repository root corresponds to the Go module `penpilot`. The tables below map principal directories to their responsibilities and the corresponding chapters.

### Program Entry Points and Unified Abstractions

| Directory/file | Contents | Chapter |
|---|---|---|
| `office.go` | `document.Office` interface and implementation dispatch | [1.3](part00-intro.html#ch-1-3) |
| `source.go` | Data-source abstractions (file / memory / stream) | [3.1](part02-foundation.html#ch-3-1) |
| `types.go` | Public types | — |
| `capability/` | `World` / `Tier` / `Entry` / capability gates | [13.8](part12-edit-product.html#ch-13-8) |
| `cmd/` | CLI: `detect.go` (`sniffType`), `help.go` and command implementations | [2.6](ch01-format-map.html#ch-2-6) |
| `open/` | Open workflow and error normalization | [1.3](part00-intro.html#ch-1-3) |

### Containers, Compression and Encoding

| Directory | Contents | Chapter |
|---|---|---|
| `ooxml/` | OPC packages, relationships and `[Content_Types]` | [3.1](part02-foundation.html#ch-3-1) |
| `ole2/` | CFB container, sectors, FAT/MiniFAT and directory tree | [3.2](part02-foundation.html#ch-3-2) |
| `oleprops/` | OLE property streams (Summary Information) | [3.2](part02-foundation.html#ch-3-2) |
| `decrypt/` | Encryption detection and decryption (Agile, etc.) | [3.3](part02-foundation.html#ch-3-3) |
| `pkcs7/` | Signatures / PKCS#7 | [6.6](part05-pdf.html#ch-6-6) |
| `utils/` | Unit conversion and byte utilities | [3.6](part02-foundation.html#ch-3-6) |

### File-Format Implementations

| Directory | Format | Chapter |
|---|---|---|
| `docx/` | DOCX (including `glyphcache/` and `docs/` requirements) | [4.2](part03-ooxml.html#ch-4-2)–[4.4](part03-ooxml.html#ch-4-4) |
| `xlsx/` | XLSX | [4.5](part03-ooxml.html#ch-4-5)–[4.7](part03-ooxml.html#ch-4-7) |
| `pptx/` | PPTX | [4.8](part03-ooxml.html#ch-4-8) |
| `doc/` | Binary `.doc` | [5.1](part04-binary-office.html#ch-5-1)–[5.2](part04-binary-office.html#ch-5-2) |
| `xls/` | Binary `.xls` | [5.3](part04-binary-office.html#ch-5-3) |
| `ppt/` | Binary `.ppt` | [5.4](part04-binary-office.html#ch-5-4) |
| `pdf/` | PDF objects, fonts, filters and forms | [Chapter 6](part05-pdf.html) |
| `epub/`, `odt/`, `fb2/` | E-books | [7.1](part06-ebook.html#ch-7-1)–[7.2](part06-ebook.html#ch-7-2) |
| `mobi/`, `azw3/` | PalmDB family (including `palmdoc.go`, `huff.go`) | [7.3](part06-ebook.html#ch-7-3)–[7.5](part06-ebook.html#ch-7-5) |
| `lit/`, `chm/` | LIT / CHM | [7.6](part06-ebook.html#ch-7-6) |
| `cbz/`, `cbr/` | Comic-book archives | [8.1](part07-comic-metafile.html#ch-8-1) |
| `pdg/` | PDG scanned books | [8.2](part07-comic-metafile.html#ch-8-2) |
| `djvu/` | DjVu | [8.3](part07-comic-metafile.html#ch-8-3) |
| `emf/`, `wmf/` | Graphics metafiles | [8.4](part07-comic-metafile.html#ch-8-4)–[8.5](part07-comic-metafile.html#ch-8-5) |
| `rtf/`, `html/`, `markdown/`, `csv/`, `text/` | Lightweight text formats | [Chapter 9](part08-lightweight-text.html) |
| `comic/`, `ebook/`, `office/` (root `office.go`) | Format aggregation layer | — |

### Document Models, Layout and Rendering

| Directory | Contents | Chapter |
|---|---|---|
| `ast/` | Document AST, editing, comments, revisions and tables | [10.1](part09-model.html#ch-10-1) |
| `celement/` | Shared front-end/back-end model (`CeNum`, etc.) | [10.2](part09-model.html#ch-10-2) |
| `document/` | `Office` interface definition | [1.3](part00-intro.html#ch-1-3) |
| `display/` | Layout output, display lists and silent layout | [11.1](part10-layout.html#ch-11-1), [12.1](part11-render.html#ch-12-1) |
| `render/` | Rendering backends (bitmap, SVG, etc.) | [Chapter 12](part11-render.html) |
| `fontapi/`, `fontreq/`, `freetype/` | Font access and metrics | [11.2](part10-layout.html#ch-11-2) |
| `image/`, `imageapi/` | Image decoding (including SVG re-encoding) | [12.3](part11-render.html#ch-12-3) |
| `cssinline/` | CSS inlining (HTML export) | [9.2](part08-lightweight-text.html#ch-9-2) |
| `convert/` | Format conversion (unified conversion path) | [5.5](part04-binary-office.html#ch-5-5) |
| `edit/` | Editing operations and write-back | [13.1](part12-edit-product.html#ch-13-1) |
| `collab/` | Collaboration (OT) | [13.7](part12-edit-product.html#ch-13-7) |
| `resource/` | Resources, themes and language packs | [10.5](part09-model.html#ch-10-5) |
| `rag/` | Retrieval augmentation (text chunking and indexing) | — |
| `tools/`, `readerx/` | Supporting tools | — |

### Front-End and Host Integrations

| Directory | Contents | Chapter |
|---|---|---|
| `editor/core/` | Browser layout/editing kernel | [13.3](part12-edit-product.html#ch-13-3) |
| `editor/js/` | Front-end scripts | [12.7](part11-render.html#ch-12-7) |
| `ui/` | Vite + Electron desktop app (`ui/electron/`) | [13.9](part12-edit-product.html#ch-13-9) |
| `vscode/` | VS Code extension (custom editor) | [13.9](part12-edit-product.html#ch-13-9) |
| `dsh/` | Host adapter / plugin integration | [13.9](part12-edit-product.html#ch-13-9) |
| `examples/` | Examples | — |
| `openspec/`, `capability/` | Capabilities and requirements specifications | [13.8](part12-edit-product.html#ch-13-8) |

### Build Scripts and Performance Reports

| File | Contents |
|---|---|
| `build.sh` / `build.bat` | Build scripts (`--ui` updates the version first) |
| `ui/scripts/bump-version.mjs` | Synchronizes the three version fields |
| `*_perf_report.md` | Archived performance baselines (DOCX / PDF / Office / XLSX formula) |
| `LARGE_DOCX_STREAM_ARCHITECTURE.md` | Large-document streaming architecture |
| `*_test.go` | More than 800 tests; an important source of verification for the technical conclusions and behavior described in this book |

---

## Appendix F. Failure Symptoms and Diagnostic Index {#app-f}

Use this index to locate likely causes and the corresponding sections of the main text when a problem is reported.

| Symptom | Possible cause | Related section |
|---|---|---|
| File cannot be opened; format is reported as unsupported | Format-identification order or file-signature criteria are incorrect | [2.6](ch01-format-map.html#ch-2-6), [Appendix C](#app-c) |
| Chinese text is garbled after opening DOCX | Missing `minorEastAsia` font setting or incorrect character-encoding detection | [4.3](part03-ooxml.html#ch-4-3), [3.5](part02-foundation.html#ch-3-5) |
| HTML displays only the first paragraph, or the entire document is parsed as one paragraph | Implicit `<p>` closure is not implemented | [9.2](part08-lightweight-text.html#ch-9-2) |
| Line spacing differs from expectations | `docGrid` is mishandled, or font metrics from different sources are mixed | [11.5](part10-layout.html#ch-11-5), [11.2](part10-layout.html#ch-11-2) |
| First-line indentation cannot be cleared | `indent == 0` is incorrectly treated as unset | [11.5](part10-layout.html#ch-11-5) |
| A prohibited punctuation mark appears at the beginning of a line | Chinese line-breaking restrictions are not implemented correctly | [11.3](part10-layout.html#ch-11-3) |
| Thin table borders appear discontinuous | Pixel snapping is inconsistent | [12.3](part11-render.html#ch-12-3) |
| A merged table cell is split across pages | Pagination starts inside a `vMerge` region | [11.6](part10-layout.html#ch-11-6) |
| Floating image and text overlap or wrap incorrectly | A `behindDoc` object is incorrectly included in text-wrapping calculations | [11.7](part10-layout.html#ch-11-7) |
| Floating image is missing | A `floatOnly` paragraph is incorrectly treated as empty | [11.7](part10-layout.html#ch-11-7) |
| Header is missing on even pages | The default header is not used when an even-page header is absent | [11.10](part10-layout.html#ch-11-10) |
| Page number appears as field code such as `{ PAGE }` | Field results are not recalculated or updated when required | [11.10](part10-layout.html#ch-11-10) |
| Typing one character causes a noticeable delay | Local invalidation is not used, so the entire document is re-laid out | [11.11](part10-layout.html#ch-11-11) |
| A large document becomes unresponsive beyond a certain size | Excessive peak memory or an O(n²) operation in the processing pipeline | [11.13](part10-layout.html#ch-11-13) |
| Click position and caret position do not match | Hit testing does not use an appropriate search strategy, or coordinate conversion omits zoom | [13.4](part12-edit-product.html#ch-13-4), [10.4](part09-model.html#ch-10-4) |
| Clicking at the end of a line jumps to the next paragraph | Trailing whitespace is assigned to the wrong line | [13.4](part12-edit-product.html#ch-13-4) |
| Page scrolls unexpectedly | Application code calls `scroll`, or focus triggers scroll-into-view | [12.7](part11-render.html#ch-12-7), [14.2](part13-methodology.html#ch-14-2) |
| Dragging a selection to the page edge causes oscillating scroll | Auto-scroll and edge-bounce logic interfere with one another | [13.5](part12-edit-product.html#ch-13-5) |
| Drag-to-fill starts in an adjacent cell | Multiple implementations of `A1 ↔ (row, col)` disagree | [13.5](part12-edit-product.html#ch-13-5) |
| Word reports a damaged file after saving | The package was rebuilt in full or relationship IDs were reordered incompatibly | [13.2](part12-edit-product.html#ch-13-2), [4.9](part03-ooxml.html#ch-4-9) |
| Formatting drifts after saving | The front end treated layout results as the document source | [13.6](part12-edit-product.html#ch-13-6), [10.1](part09-model.html#ch-10-1) |
| File size increases after repeated saves | Conversion is not idempotent and existing content is written repeatedly | [10.3](part09-model.html#ch-10-3) |
| Text in exported PDF cannot be searched or copied | The `/ToUnicode` character mapping is missing | [12.6](part11-render.html#ch-12-6) |
| Exported PDF cannot be opened | xref offsets are calculated incorrectly | [12.6](part11-render.html#ch-12-6), [6.1](part05-pdf.html#ch-6-1) |
| Exported PDF differs from the screen display | Front end and back end use different layout results | [13.3](part12-edit-product.html#ch-13-3) |
| Printed output differs from the screen display | Print uses a simplified layout path | [12.8](part11-render.html#ch-12-8) |
| Entire page is blank without an error message | Bridge method does not return a Promise, or Proxy is not assigned to the reference actually used by the page | [13.9](part12-edit-product.html#ch-13-9), [14.2](part13-methodology.html#ch-14-2) |
| Canvas dimensions are zero | View bounds were not set | [13.9](part12-edit-product.html#ch-13-9) |
| IME candidate window is misplaced | Hidden textarea is not positioned with the text caret | [12.7](part11-render.html#ch-12-7) |
| Page becomes unresponsive without a clear error | Recursive parsing reuses a stateful global regular expression whose `lastIndex` affects subsequent matches | [9.3](part08-lightweight-text.html#ch-9-3) |
| Markdown, HTML or TXT cannot be opened | Openability gate incorrectly uses `Integrated()` | [13.8](part12-edit-product.html#ch-13-8) |
| XLSX chart-editing capability is incorrectly reported as available | Format capabilities are modeled using an inappropriate linear hierarchy | [13.8](part12-edit-product.html#ch-13-8) |
| Document content changes but the interface does not update | Modification bypasses the document-editing interface, so model and view state are not synchronized | [13.9](part12-edit-product.html#ch-13-9) |
| A new installer is deployed but the old version still runs | Version number was not updated, causing package-name collisions | [13.10](part12-edit-product.html#ch-13-10) |
| Front-end changes are not visible after editing | Go program was not rebuilt, so embedded assets remain unchanged | [13.10](part12-edit-product.html#ch-13-10) |
| Probe does not finish and produces no result file | A readiness field is missing or page script is stuck in a loop | [14.2](part13-methodology.html#ch-14-2) |
| Probe reads a file version older than the one on disk | Terminal environment variables still point to an old executable path | [14.2](part13-methodology.html#ch-14-2) |

---

## End of the Book's Main Index

Return to the [English contents]({{ '/en/catalog.html' | relative_url }}), or begin again with [2.1 Basic Storage Forms of Document Files]({{ '/en/office-kernel/ch01-format-map.html#ch-2-1' | relative_url }}).
