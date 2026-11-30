---
title: "Chapter 2 — Document Format Families and Classification"
sub: "2"
vol: "Volume I · Document Formats and Fundamentals"
vol_short: "Volume I · Fundamentals"
order: 1
book: true
lang: en
date: "2026-11-28"
desc: "Introduces the fundamental storage forms of document files, format classification, relevant specifications and the decision process used to identify file formats."
tags: ["Office", "Document Engine"]
nav_prev: "/en/office-kernel/part00-intro.html"
nav_prev_title: "Chapter 1 — Overview of Document-Processing Engines"
nav_next: "/en/office-kernel/part02-foundation.html"
nav_next_title: "Chapter 3 — File Containers, Compression and Encoding"
level: "Introductory"
prereq: "Chapter 1; familiarity with command-line inspection of file headers"
goals:
  - "Classify common document formats into three categories according to their byte organization"
  - "Build a format-identification matrix covering file signatures, containers, layout models, parsing complexity and write-back capability"
  - "Understand the evidence used at each stage of format detection and verify it against real files"
---

# Chapter 2 — Document Format Families and Classification: From Byte Streams to Structured Documents

This chapter classifies files by their byte-level organization into three fundamental storage forms: containers, record streams and text. It surveys the specifications and identifying characteristics of common document formats. For formats without a complete public specification, it identifies available technical references and explains their limitations. The chapter concludes with a format-identification matrix covering file signatures, container types, layout models, parsing complexity and write-back capability. The matrix serves as an index to the format-specific chapters that follow.

---

## 2.1 Fundamental Storage Forms of Document Files {#ch-2-1}

When examining an unknown file, the first task is to determine how its bytes are organized.

![Figure 2-1]({{ '/en/office-kernel/assets/fig-02-1-three-byte-forms.svg' | relative_url }})

*Figure 2-1. Three fundamental storage forms: containers, record streams and text.*

> **What is the outermost organization of the file: a container, a record stream or text?**

This decision directly affects the reading strategy, the parsing tools to use and the methods available for validating the structure.

### Form A: Container

A container generally does not define the document semantics of the data it holds. Its primary purpose is to organize and store multiple independent parts.

| Container | Representative formats | Structural reading cost |
|---|---|---|
| ZIP | DOCX / XLSX / PPTX / EPUB / ODT / CBZ / PDG / encrypted OOXML packages | Low (the central directory enumerates members; reading member contents requires on-demand decompression) |
| CFB (OLE2 Compound File) | DOC / XLS / PPT / encrypted OOXML | Moderate (FAT / MiniFAT / directory tree) |
| PalmDB | MOBI / AZW / PRC / AZW3 | Low (record table) |
| ITSF | CHM / CHW | Low |
| ITOLITLS | LIT | Low |
| IFF FORM | DjVu | Low |

**Reading a container's structure is not the same as parsing document semantics.** If `unzip -l book.docx` succeeds, it proves only that the file has a readable ZIP archive structure. It does not establish that the file is a Word document. CBZ, ODT and an XLSX file with a misleading extension can also be listed by ZIP utilities.

### Form B: Record Stream

A record-oriented format usually consists of consecutive records. Each record has a self-describing header—typically a type and a length—that identifies its boundary. Records may be nested. A format may have no separate index, or it may encode the index itself as a record.

| Format | Record unit | Characteristics |
|---|---|---|
| `.xls` (BIFF8) | `Record{id uint16, len uint16, data}` | Can be read sequentially; the shared-string table appears near the beginning |
| `.ppt` | Persist objects and Escher containers | Objects refer to one another by offsets; an object table is required |
| EMF | `EMR_*` (type and size) | Playback-oriented; unknown records can be skipped using their sizes |
| WMF | 16-bit records | Similar to EMF, but with half-width fields |
| RTF | Control words and groups, such as `\\controlword` and `{group}` | A record stream represented as text; suitable for streaming parsing |

Record-oriented formats commonly use offsets and length fields to locate data. If a boundary is decoded incorrectly, subsequent reads may become misaligned and the remaining data may no longer be interpreted correctly. A parser should therefore validate record boundaries first and define an explicit policy for skipping or preserving unknown records.

### Form C: Text

The content of a text-oriented file is primarily character data. Its syntax and structure are defined by the relevant specification. The reader must still determine the character encoding from the file declaration or surrounding context.

- XML-based formats: individual DOCX parts, ODT `content.xml`, FB2 and SVG
- Markup languages: HTML and Markdown
- Tabular text: CSV
- Control-word formats: RTF, which overlaps with both record-stream and text forms

Text formats are often relatively easy to inspect, but parsing and write-back still require care:

- XML attribute order is not significant at the specification level. Some toolchains nevertheless compare serialized output byte for byte. If maximum preservation of the original file is required, record and retain the original attribute order.
- Unknown elements and attributes may carry extension features. An editor should preserve content it does not understand whenever possible, rather than silently discarding information during write-back.
- Namespace prefixes may change, but the namespace URI bound to each prefix must remain consistent.
- A self-closing element and an explicit start/end-tag pair are semantically equivalent when the element name, attributes and namespace are the same. Whether whitespace is significant depends on the element's content model and rules such as `xml:space`.

The default parsing and serialization behavior of a general-purpose XML library may therefore be insufficient for lossless document write-back. See [3.4, XML Parsing and Implementation Choices]({{ '/en/office-kernel/part02-foundation.html#ch-3-4' | relative_url }}).

### Storage Forms Can Be Combined

A real file may combine several of these organization patterns:

```
PDF  = text syntax (objects and dictionaries) + binary streams
       (Flate / DCT / JBIG2)
CHM  = container (ITSF) + records (directory area) + compressed blocks
       (LZX) + HTML text
EPUB = container (ZIP) + XML (OPF/NAV) + HTML/CSS text + binary images
DOCX = container (ZIP) + XML + binary images
```

A parser should therefore use a layered architecture. Each layer identifies and processes the data structures for which it is responsible, then exposes a consistent view to the layer above.

---

## 2.2 Document Layout Models and Organization {#ch-2-2}

A file format specifies how data is encoded and organized. A **layout model** describes how content is organized on pages and which semantic operations are supported by the document data model.

The reference project classifies document layout in the `capability` package into four categories. Layout models and file-format families are independent dimensions and should be analyzed separately.

![Figure 2-2]({{ '/en/office-kernel/assets/fig-02-2-four-worlds.svg' | relative_url }})

*Figure 2-2. Four document layout models: fixed page, canvas, grid and flow.*

| Layout model | How pages are formed | Smallest editing unit | Common misconception |
|---|---|---|---|
| **flow** | Generated by a layout engine from content and layout parameters | Paragraph / run | Assuming a local text change affects only the current line |
| **grid** | A fixed worksheet area browsed by scrolling | Cell | Treating a worksheet as a continuously paginated document |
| **canvas** | Pages consist of fixed-size canvases | Object (shape, image or text block) | Assuming objects automatically avoid one another |
| **fixed** | Page layout is defined by the source file and is not reflowed | Comment / annotation | Assuming body text can be edited as if it were flow content |

The layout model should be identified before parsing and editing begin because it determines three aspects of the implementation:

1. **Engine.** Flow documents require a layout engine; grid documents require cell-oriented drawing; canvas documents use absolute positioning; fixed documents use page images and content-stream interpretation.
2. **Editing boundaries.** A fixed-layout document is not reflowed like a flow document, but that does not mean it is limited to read-only access or annotations. Depending on the format and implementation, PDF workflows may support form filling, annotations, page operations or edits to content objects. Incremental updates can append objects and use a new cross-reference structure to supersede earlier objects. Whether existing content can be modified, and what the visual result will be, depends on the object structure and editing implementation. Canvas documents commonly support object editing; grid documents support cell editing; flow documents generally support broader content and layout editing. Actual capabilities must be stated in terms of the format and implementation.
3. **Operation-set inclusion.** `cellEdit` and `objectEdit` are incomparable, but both are strict subsets of `fullEdit`. The front end should use the `allowedOps` list to control available actions rather than independently deriving permissions from a capability tier.

**Layout model and file-format family are separate classification axes.** For example:

- Both DOCX and PDF can contain text, but DOCX is flow-based (pages are layout results), whereas PDF is fixed-layout (pages are defined by the file).
- A table inside DOCX does **not** make the document a grid-layout file. The table is a block-level object within a flow document.
- XLSX can contain pictures and text boxes, but it remains a grid-layout format because **the cell is the primary coordinate reference**.

---

## 2.3 Format Families and Their Evolution {#ch-2-3}

```mermaid
graph LR
  A[Bytes] --> B{Outermost form}
  B -->|ZIP| C["OCF / OPC packages<br/>DOCX · XLSX · PPTX · EPUB<br/>ODT · OTT · CBZ · PDG"]
  B -->|CFB| D["OLE2 containers<br/>DOC · DOT · XLS · PPT<br/>Encrypted OOXML"]
  B -->|PalmDB| E["Kindle formats<br/>MOBI · AZW · PRC · AZW3 / KF8"]
  B -->|ITSF / ITOLITLS| F["Windows Help and Reader<br/>CHM · CHW · LIT"]
  B -->|IFF FORM| G["DjVu"]
  B -->|Record stream| H["BIFF / Escher / EMF / WMF"]
  B -->|Text| I["XML · HTML · Markdown<br/>CSV · RTF · FB2"]
```

### Three Common Relationships Between Formats

**1. The same semantics in different containers: legacy and modern formats**

| Semantics | Modern container (ZIP + XML) | Legacy container (CFB + binary) |
|---|---|---|
| Word processing | DOCX / DOTX / DOCM | DOC / DOT |
| Spreadsheet | XLSX / XLSM / XLTX | XLS |
| Presentation | PPTX / POTX / PPSX | PPT |

When conversion conditions permit, a legacy format can first be converted to its modern counterpart, after which the subsequent processing pipeline can be reused. See [5.5, Unified Mapping Strategies for Multiple Document Models]({{ '/en/office-kernel/part04-binary-office.html#ch-5-5' | relative_url }}).

**2. Different document types can use the same container**

DOCX, XLSX, PPTX, EPUB, ODT, CBZ and PDG may all use ZIP. A ZIP signature alone cannot distinguish them. Inspect member names, directory structure and identifiers such as `mimetype`:

- `word/` → DOCX; `xl/` → XLSX; `ppt/` → PPTX
- `META-INF/container.xml` or `mimetype = application/epub+zip` → EPUB
- A first member named `mimetype` whose content begins with `application/vnd.oasis.opendocument.text` → ODT
- A package in which PDG files make up at least as many members as the other images → PDG
- **If none of these conditions is met**, the file may be identified as CBZ using its extension. CBZ has no single reliable internal signature.

**3. Variants within the same container family**

| Format pair | Identifying signal | Handling |
|---|---|---|
| ODT / OTT | `mimetype` ends in `-template` | Use the same parsing and write-back pipeline; do not downgrade the format |
| CHM / CHW | Both use the `ITSF` signature | CHW lacks a content area and should return the corresponding error |
| MOBI7 / KF8 | `FileVersion=8`, a `BOUNDARY` record or the value of `EXTH 121` | Dispatch to the appropriate engine |
| `.azw` / `.prc` | The same extension may represent different containers | Determine the format from content; do not require users to rename files |

---

## 2.4 Document-Format Specifications and Standards {#ch-2-4}

This section lists the principal specifications and technical references used in the book, together with their scope and recommended areas of study.

| Specification or reference | Scope | Corresponding repository module | Recommended focus |
|---|---|---|---|
| **ECMA-376 / ISO/IEC 29500** | OOXML: Word, Excel, PowerPoint and DrawingML | `docx`, `xlsx`, `pptx`, `ooxml` | Start with Part 1 (Fundamentals) and Part 2 (OPC). Consult Part 4 (Transitional) when encountering legacy `wps:` or `v:` elements. |
| **ECMA-376 Part 2 (OPC)** | Packages, parts, relationships and content types | `opc`, `opc_parse.go` | Understand how relationship parts reference target parts before examining individual document parts. |
| **ISO/IEC 26300 (ODF) and ODF Packages** | ODT / OTT XML and containers | `odt` | Check the location and storage method of the `mimetype` member: it must be first and stored without compression. |
| **W3C EPUB 3.3 and OCF** | EPUB containers, OPF and NAV | `epub` | Study OCF requirements for ZIP, `mimetype` and `container.xml`; distinguish them from ODF package requirements. |
| **ISO 32000-1:2008 / ISO 32000-2:2020** | PDF 1.7 / 2.0 | `pdf` | Consult by topic, especially objects, streams, fonts and content streams. |
| **[MS-CFB]** | OLE2 Compound File | `ole2` | Understand the relationships among the file header, FAT and directory structure. |
| **[MS-ODRAW]** | OfficeArt shape and image containers | `pptx` and XLS drawing groups | Consult when reading legacy-format drawing data. |
| **[MS-DOC]** | Word 97–2003 binary format | `doc` | Focus on the FIB and piece-table structures and their relationship. |
| **[MS-XLS]** | BIFF8 | `xls` | Consult record-ID definitions as needed. |
| **[MS-PPT]** | PowerPoint 97–2003 binary format | `ppt` | Understand persist objects and their references. |
| **[MS-EMF] / [MS-WMF]** | Metafile record streams | `emf`, `wmf` | Treat the record table as a dictionary; focus on coordinates and the state stack. |
| **[MS-CAB]** | CAB archives and related compression | `chm`, `lit` | Understand LZX in the context of the CHM and LIT container structures. |
| **PKWARE APPNOTE** | ZIP | Standard library and `archive/zip` | Understand the central directory and data descriptors. |
| **RFC 4180** | CSV | `csv` | Focus on quoting and escaping. |
| **CommonMark 0.31.2 and GFM** | Markdown | `markdown` | Start with the two-stage model: block parsing first, inline parsing second. |
| **WHATWG HTML** | HTML | `html` | Focus on tokenizer error recovery. |
| **RTF 1.9.1** | RTF | `rtf` | Study the control-word table and destination semantics (`\\*`). |
| **UAX #14** | Line breaking | DOCX layout | Focus on CJK and punctuation-related rules. |
| **OpenType specification** | Font table structures | `freetype`, `fontapi` | Study the `head`, `hhea`, `hmtx`, `OS/2` and `cmap` tables. |

### Formats Without Public Specifications

The following formats do not have a complete public specification that can be adopted directly. Analysis generally requires cross-checking reverse-engineering materials, open-source implementations and real-world samples.

| Format | Practical reference |
|---|---|
| MOBI7 | PalmDOC documentation and the KindleUnpack implementation |
| KF8 / AZW3 | KindleUnpack; `EXTH 121`, `BOUNDARY` and the Fragment table are based on community reverse engineering |
| LIT | `convertlit` and `liblit` |
| CHM | `chmlib` and reverse-engineering notes on ITSF/ITSP |
| PDG (Founder Apabi) | Empirical findings based on page-byte patterns |

---

## 2.5 Format Characteristics and Identification Evidence {#ch-2-5}

The following matrix summarizes the principal technical characteristics of the formats covered in this book and maps them to the basic parsing stages (L0/L1) discussed later.

> Complexity is estimated from a ground-up implementation through L3 capability. The L3 column indicates whether the format can be written back to its original container.

| Format | Signature or structural evidence | Container | Compression / encoding | Encryption | Text layer | Layout | Complexity | L3 |
|---|---|---|---|---|:--:|---|:--:|:--:|
| **DOCX** | ZIP + `word/` member (no magic number) | ZIP/OPC | DEFLATE | Standard / Agile |  | flow | ★★☆ |  |
| **DOC** | `D0 CF 11 E0 A1 B1 1A E1` | CFB | None (body not compressed) | RC4/XOR |  | flow | ★★★★ | →DOCX |
| **XLSX** | ZIP + `xl/` member | ZIP/OPC | DEFLATE | Agile |  | grid | ★★★ |  |
| **XLS** | CFB + `Workbook` / `Book` stream | CFB | None | RC4/XOR |  | grid | ★★★★ | Incremental |
| **PPTX** | ZIP + `ppt/` member | ZIP/OPC | DEFLATE | Agile |  | canvas | ★★★ |  |
| **PPT** | CFB + `PowerPoint Document` | CFB | None | RC4/XOR |  | canvas | ★★★★ | →PPTX |
| **PDF** | `%PDF-` header (some readers may tolerate leading bytes; this is not a normative format feature) | Native syntax | Flate/LZW/DCT/JPX/JBIG2/CCITT | RC4/AES |  | fixed | ★★★★★ | Incremental |
| **DjVu** | `AT&T` + `FORM` + `DJVU` / `DJVM` | IFF | BZZ/IW44/JB2 | — | Optional | fixed | ★★★★ |  |
| **CBZ** | ZIP + image members; extension is a useful hint (no dedicated mandatory magic number) | ZIP | DEFLATE | — |  | fixed | ★ |  |
| **CBR** | `Rar!\x1a\x07` | RAR | Proprietary RAR | `-hp` header encryption |  | fixed | ★★ |  |
| **PDG** | ZIP/RAR containing mostly `.pdg` files, or a single page image | ZIP/RAR | Standard image data per page | — |  | fixed | ★★ |  |
| **EPUB** | ZIP + `META-INF/container.xml`; a valid OCF package must also satisfy the `mimetype` requirements | ZIP/OCF | STORE (`mimetype`) + DEFLATE (other members may be compressed) | Font obfuscation |  | flow | ★★ |  |
| **ODT / OTT** | ZIP first member is `mimetype`, identifying the ODF text document or template | ZIP/OCF | STORE (`mimetype`) + DEFLATE (other members may be compressed) | — |  | flow | ★★ |  |
| **MOBI** | PDB: `BOOK` at offset 60 + `MOBI` at 64, and not KF8 | PalmDB | PalmDOC / HUFF-CDIC | DRM (unsupported) |  | flow | ★★★★ | →DOCX |
| **AZW3** | PDB + valid `FileVersion=8` / `BOUNDARY` / `EXTH 121` | PalmDB | MOBI + Fragment records | DRM (unsupported) |  | flow | ★★★★★ | →DOCX |
| **LIT** | `ITOLITLS` | ITOLITLS | LZX | DRM (unsupported) |  | flow | ★★★★ | →DOCX |
| **CHM** | `ITSF` | ITSF | LZX | — |  | flow | ★★★★ | →DOCX |
| **FB2** | XML root element `FictionBook` + namespace | XML | — | — |  | flow | ★ |  |
| **RTF** | `{\\rtf` | Text | — | — |  | flow | ★★ |  |
| **HTML** | `<html`, `<!doctype`, `<div`, etc. in first 16 bytes | Text | — | — |  | flow | ★★ |  |
| **Markdown** | Strong markers in first 8 KiB (headings, fences, tables or reference definitions) | Text | — | — |  | flow | ★ |  |
| **CSV** | RFC 4180 parse succeeds and yields more than one row | Text | — | — |  | grid | ★ |  |
| **Text** | Fallback: readable as UTF-8 or GBK | — | — | — |  | flow | ☆ |  |
| **EMF** | ` EMF` at offset 40 | Record stream | RLE | — | Extractable | fixed (CLI only) | ★★★ |  |
| **WMF** | `D7 CD C6 9A` (placeable) or standard header | Record stream | RLE | — | Extractable | fixed (CLI only) | ★★★ |  |

The identifiers in this matrix are signals used by this project for preliminary dispatch; they do not constitute complete format validation. Matching a ZIP signature, member name or text prefix establishes only a candidate type. The parser must still validate container boundaries, required parts, relationship targets and the relevant content structures. For formats that rely on filename extensions, the extension must not replace content inspection.

Two qualifications are important when reading this matrix:

1. **The absence of a dedicated magic number does not make a format unidentifiable.** DOCX has no magic number, but its ZIP member table provides the identifying evidence. CBZ is more difficult: like DOCX, it can use ZIP, so the outer byte structure is not fundamentally different. Identification usually requires both the extension and internal member characteristics.
2. **The star ratings are the author's estimates of the engineering effort required to implement the capabilities listed here. They are not defined by the file-format specifications and are not cross-project benchmarks.** An FB2 file may contain only 20 lines yet require L2 parsing. A single incorrect sentinel check for `EXTH 121` in AZW3 can cause a readable legacy book to be rejected as unopenable.

---

## 2.6 Format-Detection Order and Its Rationale {#ch-2-6}

The following excerpt from the repository's format-sniffing implementation (`cmd/detect.go::sniffType`) shows the current decision order and the priority of each test. Changing the order can change the result; the reasons are explained below.

![Figure 2-6]({{ '/en/office-kernel/assets/fig-02-6-sniff-order.svg' | relative_url }})

*Figure 2-6. Format-sniffing order and the priority of detection criteria.*

```go
if cbr.IsCBR(data) {                 // 1
    if pdg.IsPDGArchive(data) { return DocPDG }
    return DocCBR
}
if document.IsPdf(data) { ... }      // 2
if document.IsDjVu(data) { ... }
if document.IsRtf(data) { ... }
if fb2.IsFb2Data(data) { ... }       // 3
if document.IsAzw3(data) { ... }
if document.IsMobi(data) { ... }
if lit.IsLitData(data) { ... }      // 4
if chm.IsChmData(data) { ... }      // 5
if document.IsHtml(data) { ... }
if emf.IsEMF(data) { ... }
if document.IsOle2(data) { return DocUnknown } // 6
if document.IsZip(data) {            // 7
    if document.IsEpub(r) { ... }
    if odt.IsOdtData(data) { ... }
    if pdg.IsPDGArchive(data) { ... }
    return DocUnknown               // DOCX/XLSX/PPTX/CBZ use extension
}
if document.IsCsv(data) { ... }     // 8
if document.IsMarkdown(data) { ... }
if document.IsText(data) { ... }
// 9: placeable WMF is checked last
```

The sniffing order reflects the following constraints.

**1. Detect RAR containers first.**  
Files with a `.cbr` extension are often renamed to `.cbz`, `.zip` or even left without an extension. The RAR signature `Rar!\x1a\x07` is one of the most distinctive signatures in the set. Checking it first prevents these files from being dispatched to the wrong parser.

If a RAR archive contains only PDG pages, it must be routed to PDG immediately. Although both formats use RAR containers, their page-order semantics differ: comic-book pages are sorted by natural filename order, whereas PDG uses the reading sequence `cov → bok → leg → fow → dir → body → att → bac`.

**2. Check PDF, DjVu and RTF next.**  
These formats are self-identifying and do not depend on an outer container. RTF must be checked before generic text because a byte sequence beginning with `{\\rtf` can also be valid plain text.

**3. Check FB2 before `IsAzw3`, `IsMobi` and `IsText`.**  
FB2 is a single-file XML format and is therefore text at the byte level. If `IsText` runs first, an FB2 file may be classified as ordinary text. Reliable identification requires both the root element name and the FB2 namespace; using only one signal risks misclassifying ordinary XML.

**4. Check LIT and CHM before `IsHtml`, `IsOle2`, `IsZip` and `IsText`.**  
Container signatures should be tested before the content types found inside those containers. CHM help pages contain HTML bytes; running `IsHtml` first would misclassify a CHM file as a web page. The LIT signature occurs at offset zero, making it less likely to be confused with arbitrary binary data.

**5. An OLE2 header is insufficient to identify a specific Office format.**  
DOC, XLS and PPT share the same CFB container layout. **The magic number alone cannot distinguish them.** Further identification requires calling `ole2.Open` and inspecting stream names such as `WordDocument`, `Workbook` and `PowerPoint Document`. That work is outside the responsibility of lightweight sniffing. The lightweight stage therefore returns an unknown type; later processing can combine the extension with the internal stream names.

**6. The ZIP branch also has an explicit order: EPUB → ODT → PDG → unknown.**  
These formats are identified from their member tables and the tests do not overlap. If none matches, the detector falls back to the extension for DOCX, XLSX, PPTX and CBZ.

**7. CSV, Markdown and plain text should be tested in order of evidential strength.**  
For example, `a,b\n1,2` is valid text but also has a CSV structure. If it is classified as plain text first, its tabular organization will be lost.

### Two Deliberate Exceptions: Correcting an Extension Using File Content

The system generally gives priority to the file extension, but two cases require the content to override the format implied by that extension.

| Exception | Evidence | Handling |
|---|---|---|
| A file named `.xls`, `.doc` or `.ppt` is actually ZIP-based | ZIP signature | Route it to the corresponding OOXML counterpart. Only this direction is corrected because the mapping is unambiguous. |
| A file named `.azw` or `.prc` may contain KF8 | `FileVersion=8` and related evidence | Route it to the AZW3 parser without requiring the user to rename the file. |

The reverse case—for example, an `.xlsx` file that actually uses CFB—is not automatically corrected. An OLE2 signature cannot distinguish DOC, XLS and PPT. Guessing would introduce another possible misclassification.

### Engineering Analysis: Probe Size and Data-Source Management

The detection order and the two exceptions are implemented in `source.go`. Constants and comments in that file define how much data the format-sniffing stage is permitted to read.

```go
// fileHeadProbe is the maximum prefix length read by type sniffing.
//
// Most fixed signatures can be checked within the first 32 bytes. The PalmDB/PDB
// header check requires reading at least through offset 78. The 64 KiB limit leaves room for
// prefix-based checks such as FB2 and HTML. Full-file checks such as CSV
// column consistency and Markdown/Text encoding statistics use Bytes().
```

This comment captures three design considerations.

**1. The 64 KiB limit is derived from the evidence required by the detectors.**  
The comment lists the probe lengths for each format. PDB, at 78 bytes, is the longest of the listed signatures. This makes it possible to review the limit against the actual requirements of the detectors.

**2. Tests requiring the complete file are explicitly separated.**  
CSV column consistency and Markdown/Text encoding statistics cannot be determined reliably from a prefix. Every row must be inspected to establish whether a CSV file has a consistent number of columns. Keeping full-file tests out of the magic-number path prevents the sniffing stage from reading large files unnecessarily.

**3. Read cost must be assessed together with identification reliability.**  
This is an implicit reason for the order in Section 2.6: high-priority tests are not only less ambiguous; they are generally inexpensive to perform.

The corresponding `fileSource` abstraction provides a common data source to all format parsers:

```go
// fileSource is the normalized representation of an original document.
// Normalize once and reuse it across parsers.
//
// When an *os.File is supplied, only io.ReaderAt and the file size are
// retained; the file is not copied during open. The head and all buffers
// are materialized lazily. Reader() provides an independent sequential
// cursor, allowing sniffing and construction to share the same source.
```

Its three design points address different problems:

| Mechanism | Problem addressed |
|---|---|
| `io.ReaderAt + size` | Opening a 1 GB PDF does not require copying 1 GB into memory; only two fields are retained. |
| Lazy materialization of `head` and `all` | Sniffing reads only 64 KiB. The complete file is materialized only when `Bytes()` is required, and only once. |
| An independent cursor from `Reader()` | After sniffing moves its cursor to the end, a subsequent call to `Reader()` still starts at the beginning. |

This design also reflects the common-entry principle described in [Core Concept 1: OPC Package Structure and Part Relationships]({{ '/en/office-kernel/mental-models.html#mm-1' | relative_url }}): **normalize the byte source once at the entry point; subsequent layers should not need to know where it came from.** Without this abstraction, each format parser would need to handle `io.Reader`, `[]byte` and file input separately, while encrypted files would add another layer of source-management logic.

---

## 2.7 Tools for Format Identification and Inspection {#ch-2-7}

When investigating a format-detection problem, inspect the file signature and container structure before examining the implementation. The following sequence is recommended:

```powershell
# 1. First 64 bytes: magic number, version and anomalous prefixes
#    (BOM, newline or leading garbage)
Format-Hex -Path .\sample.docx -Count 64

# 2. If the file is ZIP: list members without extracting them
tar -tf .\sample.docx

# 3. Unified entry point in this repository: format, MIME and encryption
.\penpilot.exe --input=.\sample.pdf --cmd=info

# 4. Fixed-layout formats (PDF/DjVu/CBZ/CBR/PDG): page table and bad pages
.\penpilot.exe --input=.\sample.pdg --cmd=meta
```

Two additional points matter when using these commands:

- On Windows, `tar -tf` is often convenient because `tar` is included with Windows. It also avoids output noise caused by path encoding or entries such as `__MACOSX`.
- **`decodable=false` in `--cmd=meta` means “recognized and openable, but not decodable.”** It does not mean that the format is unsupported. PDG 00H/02H encoding is a representative case: the container is recognized and the page count is valid, but decoding an individual page is explicitly rejected.

---

## 2.8 Chapter Summary {#ch-2-8}

1. Classify the outer **storage form** first—container, record stream or text—and then identify the format. These forms can be combined.
2. Determine the **layout model**—flow, grid, canvas or fixed—because it determines the engine, capability ceiling and operation set. Layout model and format family are independent dimensions.
3. Identify **format relationships**: the same semantics in different containers (DOC and DOCX), different formats in the same container family (the ZIP-based formats), and variants within one family (ODT and OTT).
4. **Consult specifications selectively.** Do not attempt to read every standard cover to cover. Five format families lack complete public specifications and must be cross-checked against reverse-engineered implementations.
5. The **detection order is part of the domain knowledge**, not merely an implementation detail: RAR is checked first; FB2 precedes generic text; LIT and CHM precede HTML; and the three OLE2 Office formats can be distinguished only by inspecting their internal streams.

The next chapter examines ZIP and OPC. These technologies are foundational to several container-based document formats, including DOCX, XLSX, PPTX, EPUB, ODT, CBZ and PDG.
