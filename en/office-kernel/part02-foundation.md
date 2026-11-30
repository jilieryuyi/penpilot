---
title: "Chapter 3 — File Containers, Compression and Encoding"
sub: "3"
vol: "Volume I · Document Formats and Fundamentals"
vol_short: "Volume I · Fundamentals"
order: 2
book: true
lang: en
date: "2026-11-28"
desc: "Covers ZIP/OPC and OLE2/CFB containers, Office encryption, compression and character encodings, XML parsing strategies, document measurement units and font-file structures."
tags: ["Office", "Document Engine"]
nav_prev: "/en/office-kernel/ch01-format-map.html"
nav_prev_title: "Chapter 2 — Document Format Families and Classification"
nav_next: "/en/office-kernel/part03-ooxml.html"
nav_next_title: "Chapter 4 — OOXML Formats and Parsing"
level: "Intermediate"
prereq: "Chapter 2"
goals:
  - "Understand the internal structures and parsing methods of ZIP/OPC and OLE2/CFB containers"
  - "Understand document encryption, compression and character encoding, including the defaults and limitations of relevant libraries"
  - "Understand document measurement-unit conversions and the basic organization of font files"
---

# Chapter 3 — File Containers, Compression and Encoding: ZIP, OPC and OLE2/CFB

This chapter introduces foundational technologies shared by multiple document formats: ZIP/OPC and OLE2/CFB containers, compression and encryption mechanisms, XML parsing strategies, document measurement units and font-file structures. DOCX, XLSX, PPTX, EPUB, ODT, CBZ and PDG all involve ZIP containers or related package structures. Their parsing pipelines depend on the mechanisms described here. Incorrect handling of container structures or relationship data can make several formats fail at once. Such failures should first be investigated at the container level, including the central directory, relationship files and content-type declarations.

> **Concept reference:** The relationships between containers and document parts are described in [Core Concept 1: OPC Package Structure and Part Relationships]({{ '/en/office-kernel/mental-models.html#mm-1' | relative_url }}). Container organization, compression and XML parsing have distinct responsibilities; the following sections examine them separately.

---

## 3.1 ZIP Containers and OPC Package Structure {#ch-3-1}

![Figure 3-1]({{ '/en/office-kernel/assets/fig-03-1-opc-package.svg' | relative_url }})

*Figure 3-1. OPC package structure and parsing sequence: read content-type declarations, parse relationships and locate target parts.*

### Engineering Problem

Listing members with `unzip -l book.docx` is not sufficient to establish that a DOCX package is valid. Three additional conditions must be checked:

1. A part whose content type is not declared in `[Content_Types].xml` may cause Word to reject the file.
2. `_rels/.rels` identifies the main document part. Its path must not be assumed to be `word/document.xml`.
3. ZIP supports both DEFLATE and STORE. Under the OCF specification, the `mimetype` member must be the **first member and must be stored without compression**.

### Data Structures

The three main ZIP structures (already implemented by `archive/zip`; an overview is sufficient here) are:

```
[Local file header + data]*   Each entry includes signature 50 4B 03 04,
                              compression method, CRC, sizes and filename
[Central directory]*          Each entry has signature 50 4B 01 02 and
                              repeats the metadata above, including offset
[End of central directory]    Signature 50 4B 05 06; stores directory offset
                              and entry count
```

The OPC layer has three corresponding components:

```go
// docx/opc_parse.go (conceptual signatures)
type OpcPackage struct {
    ContentTypes map[string]string // part name → content type
    Rels         []Relationship    // Id / Type / Target / TargetMode
    Parts        map[string][]byte
}
type Relationship struct{ ID, Type, Target string; External bool }
```

Three invariants must hold:

1. **Every referenced part must have a content type in `[Content_Types].xml`.** A declaration may use `Default` (by extension) or `Override` (by path).
2. **Relationship files are themselves package members:** `_rels/.rels` is package-level; `word/_rels/document.xml.rels` is part-level.
3. **A relationship with `TargetMode="External"` does not point to a package part.** Do not search for it inside the ZIP archive; hyperlinks are a common example.

### Algorithm: Locating the Main Document

```
1. Read _rels/.rels. Find the relationship whose Type ends in
   /officeDocument; its Target identifies the main part (often word/document.xml).
2. Read that part's relationships as needed to locate styles, numbering,
   theme, settings, headers, footers and media.
3. Each Target is relative to the source part. Resolve it with path.Join
   and handle ../ segments correctly.
4. Validate the part's content type against [Content_Types].xml.
   If the declaration is missing, report a package-structure error;
   do not silently infer it.
```

The initial scan is O(number of parts), because the package metadata must be read. Once the package object is cached, retrieving an individual part is O(1).

### Degraded and Malformed Inputs

| Condition | Handling |
|---|---|
| Missing central directory or incorrect offset (possibly caused by an incomplete write, truncation or corruption) | A sequential recovery attempt may scan local headers, but it must handle data descriptors, ZIP64 and related cases. Treat the result as tolerant recovery, not proof of package integrity; report an error when entry boundaries cannot be established reliably. See [14.2, Probes]({{ '/en/office-kernel/part13-methodology.html#ch-14-2' | relative_url }}). |
| Data descriptor present (bit 3 set) | The size follows the data; the central directory is authoritative. |
| Member name contains `../` or is an absolute path | Reject it to prevent ZIP Slip. |
| Inconsistent capitalization, such as `Word/Document.xml` | OPC paths are **case-sensitive**; do not normalize them to accommodate the input. |
| Empty directory entry | Ignore it; do not create a zero-byte part. |

### Implementation Risks and Verification

| Pitfall | Symptom | Verification |
|---|---|---|
| Hard-code `word/document.xml` | Some documents with a different main-part name cannot be opened | Locate the part through `.rels` |
| Omit a declaration in `[Content_Types].xml` | Word reports that the file is corrupted after write-back | [4.9, Relationships and Write-Back]({{ '/en/office-kernel/part03-ooxml.html#ch-4-9' | relative_url }}) |
| Compress the `mimetype` member | EPUB/ODT detection fails; `odt.IsOdtData` reads the first member as raw data | [7.2, ODT]({{ '/en/office-kernel/part06-ebook.html#ch-7-2' | relative_url }}) |
| Identify a ZIP container only by extension | A file named `.docx` may actually be CBZ | [2.6, Detection Order]({{ '/en/office-kernel/ch01-format-map.html#ch-2-6' | relative_url }}) |

---

## 3.2 OLE2 Compound File Structure {#ch-3-2}

![Figure 3-2]({{ '/en/office-kernel/assets/fig-03-2-cfb-layers.svg' | relative_url }})

*Figure 3-2. Principal CFB addressing structures: Header, FAT, Directory and MiniFAT/Stream. The signature identifies an OLE2 container, not the specific Office format stored inside it.*

### Engineering Problem

DOC, XLS and PPT use the same container and therefore have the **same magic number**:

```
D0 CF 11 E0 A1 B1 1A E1
```

The lightweight sniffing stage can therefore return only `DocUnknown`; see [2.6]({{ '/en/office-kernel/ch01-format-map.html#ch-2-6' | relative_url }}). Further identification requires opening the container and inspecting its stream names.

### Data Structures

```
Header (512 B) → SectorShift (9 = 512 B / 12 = 4096 B),
                 MiniSectorShift, FAT sector count, first directory sector
FAT             → uint32 array; each sector points to its successor
                 (0xFFFFFFFE = end of chain)
MiniFAT          → streams smaller than 4096 B reside in the mini stream
                 and use a separate sector-numbering scheme
Directory        → red-black-tree entries: name (UTF-16LE, 64 B),
                 type, starting sector and length
```

The key streams for the three Office formats are:

| Format | Key streams |
|---|---|
| `.doc` | `WordDocument` plus `0Table` or `1Table`, selected by FIB flag `fWhichTblStm` |
| `.xls` | `Workbook` (BIFF8) or `Book` (BIFF5) |
| `.ppt` | `Current User`, `PowerPoint Document` and `Pictures` |

**Encrypted OOXML also uses CFB:** the container holds `EncryptionInfo` and `EncryptedPackage`; see [3.3](#ch-3-3).

### Parsing Algorithm

```
Open(r):
  readHeader
  validate SectorShift ∈ {9, 12} (both values must be supported)
  follow FAT chains to collect directory sectors
  traverse directory entries and build a name → entry table
  for each entry:
    read its declared length through the FAT or MiniFAT chain
    if the chain ends early, stop safely and report a recoverable read
```

The parser should also handle the following malformed or non-standard cases:

1. **The declared stream length exceeds the available bytes** (truncated file): return only the data that can actually be read and avoid panics.
2. **A zero-length stream:** valid; some generators create empty placeholder streams.
3. **A cycle in the directory tree:** use a visited set and stop when a node is encountered again.

### Implementation Risks and Verification

| Pitfall | Symptom | Verification |
|---|---|---|
| Support only 512-byte sectors | Large files using 4096-byte sectors are misread | Unit tests in `ole2` must cover both SectorShift values |
| Slice data without validating `length` | A truncated file may trigger a panic | The repository note `penpilot-ole2-stream-eof.md` documents this issue |
| Treat `Book` as an unknown stream | Legacy XLS files cannot be opened | Recognize both `Workbook` and `Book` |
| Decompress the entire CFB file into memory | Memory usage can double | Use streaming reads for large files; see `openInput` in [2.6]({{ '/en/office-kernel/ch01-format-map.html#ch-2-6' | relative_url }}) |

### Engineering Analysis: Stream Length Versus Sector Padding

To address truncated-file handling, `ole2/stream_reader.go` limits the requested read length at the beginning of `Read`, before invoking the underlying reader:

```go
// MS-CFB 2.6.1: StreamSize in the directory entry defines the stream length.
// Padding bytes at the end of the final sector are not part of the stream.
// The previous implementation stopped only when the FAT chain ended and
// could therefore expose padding as data when the final sector was partial.
//
// Observed impact (samples 179.xls / 191.xls): Workbook StreamSize values
// were 6748 / 21332, both exactly at BIFF record boundaries. The BIFF
// scanner then interpreted padding as another record header, obtained a
// false size such as 8704, and failed to read the record body. The whole
// file was rejected with unexpected EOF, although Excel and WPS opened it.
if r.size > 0 {
    rem := r.size - r.offset
    if rem <= 0 {
        return 0, io.EOF
    }
    if int64(len(p)) > rem {
        p = p[:rem]
    }
}
```

The diagnostic sequence recorded in the comment is instructive:

1. **The symptom is `unexpected EOF`.** The initial suspects are usually a truncated file or a broken FAT chain.
2. **The problem is not insufficient data, but reading beyond the stream's actual length.** CFB sector chains are aligned to 512-byte or 4-KB boundaries, whereas the directory entry's `StreamSize` defines the real stream length. When the two do not align, the final sector contains padding.
3. **The BIFF scanner interprets padding as a record header.** The lengths 6748 and 21332 fall exactly on record boundaries. Padding bytes are then misread as the length of another record (for example, 8704), and the record-body read fails.
4. **The strongest evidence is that another application can open the file.** If Excel and WPS both open it normally, the file itself is unlikely to be damaged. The parser is probably reading beyond the boundary defined by the specification.

When a parser reports EOF but another compatible implementation opens the same file, inspect read boundaries and stream-length handling before attributing the problem to file corruption.

A related performance trade-off is documented in the same source:

```go
// maxSectorBatch limits the number of sectors combined in one low-level read.
// 512 B * 128 = 64 KB; 4 KB * 128 = 512 KB.
// Combining reads turns one Seek+Read per sector into one ReadAt per
// 128 sectors, reducing the principal system-call cost of OLE2 stream reads.
const maxSectorBatch = int64(128)
```

A batch of 128 sectors represents 64 KB with 512-byte sectors or 512 KB with 4-KB sectors. This balances system-call overhead against the size of each read. Unlimited merging is undesirable because CFB allocation is **usually**, but not guaranteed to be, contiguous. Each successor sector must be checked; the larger the batch, the more pre-check work may be wasted when a chain is discontinuous.

---

## 3.3 Office Document Encryption {#ch-3-3}

### Engineering Problem

A document that cannot be opened has not necessarily failed format parsing. It may use an encryption mechanism that the current processing path has not handled. This section introduces the five encryption schemes relevant to the project and their identifying evidence.

### Five Encryption Schemes

| Scheme | Where it is used | Identifying evidence | Repository support |
|---|---|---|---|
| **Standard handler R2–R4** | Legacy OOXML / legacy Office | `EncryptionInfo` version 3 or 4 in CFB | Supported (RC4 / AES-128) |
| **Agile encryption** | Office 2010 and later | `EncryptionInfo` version 4.4 with XML descriptor | Supported (AES + HMAC verification) |
| **Extensible encryption** | A small number of third-party implementations | Version 3.2 | **Unsupported**; return an explicit error (`ole2/README.md`) |
| **PDF `/Encrypt`** | PDF | `trailer /Encrypt n 0 R`; `/Filter` identifies the algorithm | `pdf/decrypt_StdHandler.go`, `decrypt_filterAES*.go` |
| **DRM** (MOBI/AZW3/LIT) | E-books | EXTH / metadata markers | **Unsupported**; report the capability limitation rather than a checksum failure |

The PDF permissions field (`/P`) is a 32-bit integer. Its relevant bits declare permissions for printing, modification and content copying. **It is not a reliable security boundary**, because some readers and processing tools do not enforce these restrictions. Treat it as a declaration of document permissions.

### Agile Encryption Workflow

```
1. Read keyData from the EncryptionInfo XML:
   saltValue / hashAlgorithm / spinCount
2. Derive the key by iterating hash(spinCount).
3. Verify the password with encVerifierHash. Stop immediately if verification fails.
4. Decrypt EncryptedPackage in 4096-byte segments, each with its own IV.
```

**Error categories must remain distinct.** A failed password check should return a password error. An unimplemented encryption scheme or missing key material should return the corresponding unsupported-operation error. Continuing decryption with an incorrect password may ultimately produce a misleading file-corruption error, preventing users from distinguishing an incorrect password from an integrity problem in the file.

### Implementation Risks and Verification

| Pitfall | Symptom | Verification |
|---|---|---|
| Treat encryption as a parsing failure | “Unsupported format” is reported | Give `IsEncrypted()` its own decision path |
| Report an incorrect password as file corruption | Users are told to download the file again | Require a verifier check |
| Partially implement Extensible encryption | Part of the package is decrypted, then subsequent processing fails | Return `ErrUnsupportedEncryption` explicitly |
| Ignore 4096-byte segmentation | Only the first segment of a large Agile-encrypted file is correct | Add tests for segmented decryption |

---

## 3.4 XML Parsing and Implementation Choices {#ch-3-4}

![Figure 3-4]({{ '/en/office-kernel/assets/fig-03-3-dom-vs-encodingxml.svg' | relative_url }})

*Figure 3-4. DOM parsing and structured decoding with `encoding/xml`: differences and their effects on write-back.*

### Engineering Problem

Go's `encoding/xml` is suitable for decoding XML into Go data structures. OOXML editing, however, often requires local changes while preserving as much of the unmodified content as possible. The two approaches differ in several respects:

| # | Requirement | Behavior of `encoding/xml` |
|---|---|---|
| 1 | Preserve original namespace prefixes when byte-level fidelity is required | Re-serialization may use different prefixes. XML semantics are generally unchanged if the namespace URI is preserved. |
| 2 | Preserve original attribute order for byte-level fidelity or compatibility with a particular toolchain | XML semantics do not depend on attribute order, but structured serialization may reorder attributes. |
| 3 | Avoid discarding unknown elements and attributes that may carry extension data | Content not mapped to a Go struct is generally not retained automatically. |
| 4 | Honor the whitespace-preservation semantics of `xml:space="preserve"` | `encoding/xml` does not automatically enforce document-level whitespace-preservation rules. The application must inspect the attribute and retain character data, using custom decoding where necessary. |
| 5 | Preserve unmodified content during a round trip | Lexical details such as self-closing syntax, character escaping and the XML declaration may change. |

If these requirements cannot be met, serialization may lose document information or produce output that the original Office application cannot read correctly.

### Data Structure

The project uses a lightweight DOM implementation (see `docx/xml_dom.go`):

```go
type Node struct {
    Name     string            // preserve the original prefix
    Attrs    []Attr            // ordered slice, not a map
    Children []*Node
    Text     string
    // Optional original byte range for pass-through of unchanged content
}
```

Two design choices are central:

- **Ordered attributes:** use `[]Attr` rather than a map so that the original attribute order can be retained when required.
- **Preserve original byte ranges:** serialize modified nodes again, but retain the original bytes for nodes that have not changed. This is central to the round-trip consistency described in [4.9]({{ '/en/office-kernel/part03-ooxml.html#ch-4-9' | relative_url }}).

### Algorithm: Minimal Editing

For example, changing the font properties of one run:

```
1. Locate the run node; do not rebuild the entire tree.
2. Add, remove or update w:rFonts only within that run's rPr.
3. Mark that node as dirty.

Serialization:
  dirty node     → rebuild from the DOM
  unchanged node → emit its original byte slice
```

Node lookup is O(tree size), and serialization is O(total bytes). An index from node paths to node objects can be added if repeated lookup needs to be optimized.

### Implementation Risks and Verification

| Pitfall | Symptom | Verification |
|---|---|---|
| Store attributes in a map | Attribute order changes after write-back; some tools reject the result | `content_run_xml_equiv_test.go` |
| Discard unknown nodes | `w15:*` effects disappear after saving | `content_escape_idempotent_test.go` |
| Inconsistent escaping | `&amp;` becomes `&`, causing semantic changes on the next parse | Idempotence tests for `xml_dom` |
| Ignore `xml:space` | Leading spaces disappear after write-back | `ce_space_advance_test.go` |

---

## 3.5 Compression Algorithms and Character Encodings {#ch-3-5}

### Engineering Problem

Different document formats use different compression algorithms. These algorithms and their host formats must be handled separately so that the correct decoding path can be selected.

### Seven Common Algorithms

| Algorithm | Formats | Characteristics | Implementation |
|---|---|---|---|
| **DEFLATE** | ZIP-based formats (DOCX/XLSX/PPTX/EPUB/ODT/CBZ/PDG) | Supported by the standard library | `compress/flate` |
| **LZX** | CHM (ITSF) and LIT (ITOLITLS) | Sliding-window compression with several block types | `chm` / `lit` |
| **PalmDOC** | MOBI7 text | Minimal LZ77 with only two back-reference forms | `mobi/palmdoc.go` |
| **HUFF/CDIC** | Large MOBI text payloads | Two-level Huffman coding plus dictionary | `mobi/huff.go` |
| **BZZ** | DjVu text layer | Burrows–Wheeler transform + MTF + arithmetic coding | `djvu` |
| **IW44** | DjVu images | Lossy wavelet compression | `djvu` |
| **JB2** | DjVu bitmaps | Symbol dictionary and progressive refinement using ZP arithmetic coding | `djvu` |

PDF also requires support for `FlateDecode`, `LZWDecode`, `ASCII85Decode`, `ASCIIHexDecode` and `RunLengthDecode`, as well as image-specific filters: `DCTDecode` (JPEG), `JPXDecode` (JPEG 2000), `CCITTFaxDecode` and `JBIG2Decode`.

> **JB2 and JBIG2 require separate decoder implementations.** They share a lineage—JBIG2 evolved from DjVu's JB2—and both use a symbol dictionary, arithmetic coding and symbol composition. Their code paths are nevertheless independent. DjVu bitmap decoding resides in the `djvu` package (`jb2_decode.go` parses records, `zp.go` implements arithmetic coding, and `page.go` handles `Djbz`/`INCL` dictionary inheritance). PDF's `/JBIG2Decode` is implemented in `pdf/filter_JBIG2Decoder.go`, using `pdf/internal/jbig2`. Changing one path does not affect the other.

### Character Encoding: A More Common Source of Failure Than Compression

| Encoding | Where it occurs | Evidence |
|---|---|---|
| UTF-16LE | CFB directory names and some DOCX fields | BOM or surrounding context |
| **GBK / GB18030** | Legacy Chinese documents, CSV and TXT | Detection with fallback |
| `fcCompressed` | DOC body pieces | One bit selects 8-bit or 16-bit character units |
| Single-byte code pages | ANSI text in DOC; WinAnsi in PDF | Code-page identifier in font or document properties |

The `fcCompressed` flag in a DOC body indicates a switch in character width; it is not a general-purpose compression algorithm. When `fcCompressed = 1`, each character occupies one byte, using a code page such as CP1252 or GBK. When the flag is zero, the text uses UTF-16LE. Misinterpreting this flag may leave the document structure apparently valid while producing systematic corruption in the body text.

### Implementation Risks and Verification

| Pitfall | Symptom | Verification |
|---|---|---|
| Treat `fcCompressed` as a compression algorithm | Text is garbled although the layout is correct | [5.2]({{ '/en/office-kernel/part04-binary-office.html#ch-5-2' | relative_url }}) |
| Decode GBK as UTF-8 without fallback | Broken characters or replacement sequences such as `锟斤拷` | Encoding detection with fallback |
| Fail to implement LZX block type 3 | Only some CHM pages work | CHM tests covering all three block types |
| Omit the ASCII85 `z` shorthand | Corrupted images | `pdf/filter_ASCII85Decoder.go` |

---

## 3.6 Document Measurement Units and Font-File Structures {#ch-3-6}

### Engineering Problem

Office and related document formats use several length units. Their definitions and areas of application differ.

| Unit | Definition | Typical use |
|---|---|---|
| twip | 1/20 pt (1/1440 inch) | Most Word dimensions, except `w:sz` font size |
| half-point | 1/2 pt | Font size `w:sz` |
| eighth-point | 1/8 pt | Border width `w:sz` |
| EMU | 1/914400 inch | DrawingML / OOXML graphics |
| pt | 1/72 inch | PDF and some WMF/EMF fields |
| px | CSS pixel, based on 96 DPI | HTML and Canvas Editor |
| 1/100 mm | Metric unit | ODF and some PDF fields |
| 1/8 pt | Same numerical value as an eighth-point | Note that this may appear under a different name |

Unit-conversion errors can shift or scale page elements globally, producing symptoms that resemble layout-engine defects. Fidelity tests in [14.1]({{ '/en/office-kernel/part13-methodology.html#ch-14-1' | relative_url }}) should therefore verify unit definitions and conversions first.

### Font Containers

| Container | Description | Parsing considerations |
|---|---|---|
| TTF / OTF (sfnt) | Table directory followed by tables | `head` (unitsPerEm), `hhea` (ascent/descent/lineGap), `hmtx` (advance), `OS/2` and `cmap` |
| TTC | Multiple sfnt fonts sharing tables | Read the TTC header and offset array first |
| WOFF / WOFF2 | Web fonts with compressed tables | WOFF uses zlib per table; WOFF2 uses Brotli and transformations |
| Type 1 / CFF | Common in PDF | Glyphs use charstrings rather than `glyf` |

Three measurements are essential to typesetting:

```
Above baseline = ascent * fontSize / unitsPerEm
Below baseline = descent * fontSize / unitsPerEm
Default line height = (ascent + descent + lineGap) * fontSize / unitsPerEm
```

**Metric differences in Chinese fonts.** Some Chinese fonts provide different ascent/descent values in the `OS/2` and `hhea` tables. Choosing one set of metrics rather than the other directly affects line-height calculations; see [11.2]({{ '/en/office-kernel/part10-layout.html#ch-11-2' | relative_url }}). The repository therefore maintains a separate font-metrics cache in `docx/glyphcache/` to avoid mixing fonts that share a family name.

### Implementation Risks and Verification

| Pitfall | Symptom | Verification |
|---|---|---|
| Treat EMU as twips | Graphics are scaled down by a factor of 635 | `ooxml/units_test.go` |
| Use pixels directly in layout calculations | Layout shifts when DPI changes | Calculate in pt/EMU and convert to px only at the final stage |
| Round font sizes to integers | Line height collapses at small sizes | Retain half-point integer values; do not convert to floating-point pt and back |
| Mix `OS/2` and `hhea` metrics for Chinese fonts | Line spacing becomes unexpectedly large | `metric_font_yahei_latin_test.go` |
| Ignore CJK when selecting fallback fonts | Missing SimSun glyphs become tofu boxes | `docx/host_font.go` |

### Engineering Analysis: Numeric Types in Unit-Conversion Constants

The conversion constants and functions are centralized in `ooxml/units.go`:

```go
const (
    TwipsPerPt    = 20.0
    EmuPerPt      = 12700.0
    EmuPerPixel96 = 9525.0 // 914400/96
    PixelsPerPt   = 96.0 / 72.0
)

func TwipsToPt(t float64) float64 { return t / TwipsPerPt }
func EmuToPt(e float64) float64   { return e / EmuPerPt }
func PxToPt(px float64) float64   { return px * 72.0 / 96.0 }
func PtToPx(pt float64) float64   { return pt * PixelsPerPt }
```

**1. The parameter type determines the numeric type of the operation.** In Go, an untyped constant can participate in an expression according to the expression's context. With `t float64`, `t / 20` performs floating-point division even if the constant is written as `20`; it does not become integer division merely because the literal looks like an integer. Writing `20.0` may improve readability, but it is not required to prevent integer division in this expression.

**2. `EmuPerPixel96 = 9525.0` represents an exact unit ratio.** Since `914400 / 96 = 9525`, one pixel at 96 DPI corresponds to exactly 9525 EMU. Whether a converted value must be rounded still depends on the input and subsequent calculations.

**3. `PixelsPerPt = 96.0 / 72.0` is a repeating decimal.** Since $96/72 = 4/3 = 1.333\ldots$, `PxToPt` and `PtToPx` are **not exact inverse operations**. Therefore:

```go
// Avoid repeated conversion of the same value.
bad:  px → pt → px → layout
good: px → pt → keep using pt → convert to px only at the final step
```

This explains the recommendation to calculate consistently in pt/EMU and convert to px only at the end. The problem is not that px is inherently unsuitable; it is that **inexact conversion can introduce additional error on every round trip**.

**4. Why do the conversion functions use `float64` rather than `int64`?** Inputs may already be fractional—for example, `w:sz` may contain `21.5`, representing a 10.75 pt font size. The upstream `CeNum` layer in [10.4]({{ '/en/office-kernel/part09-model.html#ch-10-4' | relative_url }}) has already handled fractional values from the front end. Numeric handling should therefore be layered explicitly: validate range and legality at input, retain the required precision during internal calculations, and round only at output according to the target format.

---

## Chapter Summary

1. ZIP consists of local file headers, a central directory and the EOCD record. OPC organizes document packages through content-type declarations, relationship files and parts. Locate the main document through `.rels`; do not hard-code its path.
2. The stream names inside CFB distinguish DOC, XLS and PPT. Sector sizes of both 512 and 4096 bytes must be supported.
3. Formats use different encryption schemes. Error handling must distinguish an incorrect password, file corruption and an encryption scheme unsupported by the current implementation.
4. An XML editing layer should preserve attribute order, namespace prefixes and unknown nodes when required by the write-back fidelity target, and should test serialization consistency.
5. `fcCompressed` selects an encoding width; it is not compression. GBK must not be decoded as UTF-8 without a fallback strategy.
6. Document layout involves multiple measurement units and font containers. Normalize the unit system before performing size calculations and layout.

The next chapter examines OOXML formats and their document semantics: [Chapter 4 — OOXML Formats and Parsing](part03-ooxml.html).
