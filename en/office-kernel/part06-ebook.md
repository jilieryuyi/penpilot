---
title: "Chapter 7 — E-book and Help-Document Formats"
sub: "7"
vol: "Volume II · Document Format Parsing"
vol_short: "Volume II · Format Parsing"
order: 6
book: true
lang: en
date: "2026-11-28"
desc: "Covers EPUB, MOBI/KF8 e-books and CHM help documents, including their container structures, content organization and navigation mechanisms."
tags: ["Office", "Document Engine", "E-books"]
nav_prev: "/en/office-kernel/part05-pdf.html"
nav_prev_title: "Chapter 6 — PDF Structure and Content Parsing"
nav_next: "/en/office-kernel/part07-comic-metafile.html"
nav_next_title: "Chapter 8 — Comic-Book Documents and Graphics Metafiles"
level: "Intermediate"
prereq: "Chapter 3; Chapter 6 is also useful because its treatment of PDF objects and streams is applicable"
goals:
  - "Parse the EPUB OCF container, OPF package document and navigation structures"
  - "Identify MOBI7 and KF8/AZW3 formats and understand their text-data organization"
  - "Parse CHM/HTML Help directory indexes and compressed data streams"
---

# Chapter 7 — E-book and Help-Document Formats

E-books are a typical application of reflowable layout. Unlike fixed-layout documents, reflowable e-books consist primarily of structured content, style rules and resource references. Their page count and page boundaries change with the display area, fonts and layout parameters. Page boundaries are calculated by the layout engine for the current display conditions; they are not fixed in advance in the file. See [11.8]({{ '/en/office-kernel/part10-layout.html#ch-11-8' | relative_url }}).

---

## 7.1 EPUB File Structure and Content Organization {#ch-7-1}

> **Prerequisite:** [3.1 ZIP and OPC]({{ '/en/office-kernel/part02-foundation.html#ch-3-1' | relative_url }}) · [9.2 HTML Document Structure and Parsing]({{ '/en/office-kernel/part08-lightweight-text.html#ch-9-2' | relative_url }})
> **Related:** [9.3 Markdown Syntax and Parsing]({{ '/en/office-kernel/part08-lightweight-text.html#ch-9-3' | relative_url }}) · [13.3 Editor Kernel]({{ '/en/office-kernel/part12-edit-product.html#ch-13-3' | relative_url }})

### Engineering Problem

EPUB uses a ZIP container, but its internal organization follows the Open Container Format (OCF), not the OPC package specification used by OOXML:

```
mimetype                      ← must be first; stored, not compressed;
                                  content exactly application/epub+zip
META-INF/container.xml        ← points to the OPF package document
OEBPS/content.opf             ← manifest + reading order + metadata
OEBPS/nav.xhtml               ← EPUB 3 table of contents
OEBPS/toc.ncx                 ← EPUB 2 table of contents (may coexist)
OEBPS/*.xhtml                 ← reading content
```

**Two hard requirements apply:** `mimetype` must be the first member and use STORE compression; see [3.1]({{ '/en/office-kernel/part02-foundation.html#ch-3-1' | relative_url }}). Also, `container.xml` is the **only entry point**; the OPF path is not fixed.

### Four OPF Substructures

| Structure | Purpose | Common pitfall |
|---|---|---|
| `<metadata>` | Title, author, language and identifier | If there are multiple `dc:identifier` elements, use `<meta refines>` to identify the primary one. |
| `<manifest>` | Maps id → href → media type | `href` is a **URL reference relative to the OPF Package Document**. Resolve it using URL/IRI base-resolution rules, then map the resolved path to a ZIP member; `path.Join` is not a substitute. |
| `<spine>` | Reading order (list of idref values) | An item with `linear="no"` is not part of the main reading sequence. |
| `<guide>` | Navigation entry points in older publications | Deprecated, but still present in some publications. |

### Navigation in EPUB 2 and EPUB 3

EPUB 2 uses `toc.ncx` (`navMap` containing nested `navPoint` elements). EPUB 3 uses `nav.xhtml` (an `<ol>` inside `<nav epub:type="toc">`).

```
EPUB 2: the spine's toc attribute identifies the NCX document.
EPUB 3: the manifest item with properties="nav" identifies the navigation document.
The spine defines reading order; nav/NCX describes the table-of-contents hierarchy.
```

The mere presence of `nav.xhtml` or `toc.ncx` does not establish which navigation document is active. EPUB 2 associates the NCX through the spine's `toc` attribute; EPUB 3 identifies the navigation document through a manifest item with `properties="nav"`. The spine defines linear reading order, while the navigation document describes the table-of-contents hierarchy. If they differ, the spine must not be used as a substitute for reconstructing the TOC hierarchy.

### Rendering Pipeline

EPUB body content is generally organized as XHTML or constrained HTML. The rendering pipeline parses the document structure and styles, then converts them into an internal flow-document model. This model allows pagination, page numbering, headers and footers to follow a common layout pipeline; see [11.8]({{ '/en/office-kernel/part10-layout.html#ch-11-8' | relative_url }}).

### Implementation Risks and Verification

| Pitfall | Symptom | Verification |
|---|---|---|
| `mimetype` is compressed | The file is not recognized as EPUB | `epub.IsEpub` reads the first member |
| Hard-code `OEBPS/content.opf` | Some books cannot be opened | Resolve the OPF through `container.xml` |
| Read only `nav.xhtml` | Older books have no table of contents | Read both navigation formats and apply a priority rule |
| Ignore `linear="no"` | Cover or preface is mixed into the main body | Read the `linear` attribute in the spine |
| Parse XHTML as permissive HTML | Namespaces are wrong and SVG is lost | EPUB content is XML and must be parsed strictly |

---

## 7.2 Parsing OpenDocument Text (ODT) {#ch-7-2}

> **Prerequisite:** [3.1 ZIP and OPC]({{ '/en/office-kernel/part02-foundation.html#ch-3-1' | relative_url }})
> **Related:** [4.2 DOCX Body Structure]({{ '/en/office-kernel/part03-ooxml.html#ch-4-2' | relative_url }}) · [10.3 Bidirectional Conversion]({{ '/en/office-kernel/part09-model.html#ch-10-3' | relative_url }})

### Engineering Problem

ODT and DOCX both use ZIP containers and XML parts to organize body content and style information. However, they follow different document-format specifications. Their elements, namespaces and style-inheritance mechanisms are not the same. A parser may reuse general XML-processing and document-model components, but it must not treat the two formats as structurally equivalent.

### Correspondence with DOCX

| DOCX | ODT | Difference |
|---|---|---|
| `word/document.xml` | `content.xml` (`office:body/office:text`) | ODT body content may contain automatic style definitions; complete style information may also reside in a separate `styles.xml` part. |
| `w:p` | `text:p` | — |
| `w:r` | `text:span` | A run without attributes may omit the span. |
| `w:tbl` | `table:table` | `table:table-column` defines columns separately. |
| `styles.xml` | `styles.xml` | ODT has two levels: `automatic-styles` (local) and `styles.xml` (global). |
| `numbering.xml` | `text:list-style` | ODF defines list styles within its style-related structures. |

### The `mimetype` Member and Format Detection

`odt.IsOdtData` must not identify ODT from the ZIP signature alone. It must also inspect the content and storage method of the `mimetype` member. For ODT, `mimetype` must declare the appropriate OpenDocument text media type. This test distinguishes the specific document format after the ZIP container has been recognized. The detection order is described in [2.6]({{ '/en/office-kernel/ch01-format-map.html#ch-2-6' | relative_url }}).

### Outline Levels

An ODT heading element does not necessarily contain a `text:outline-level` attribute directly:

```xml
<text:h text:style-name="Heading_20_1">Chapter 1</text:h>  <!-- no outline-level -->
```

In this case, the outline level must be resolved from the referenced style and its inheritance definitions. A parser that reads only the element's own attributes may miss heading-level information supplied by the style.

### Implementation Risks and Verification

| Pitfall | Symptom | Verification |
|---|---|---|
| Identify ODT by extension alone | Another ZIP file is treated as ODT | Read `mimetype` |
| Read only `text:outline-level` | Table of contents is empty | Fall back to the style name |
| Ignore `automatic-styles` | Local formatting is lost | Merge both style sources |
| Treat column width as a table property | Table columns have incorrect widths | Read `table:table-column` |

---

## 7.3 PalmDB Database Structure {#ch-7-3}

> **Prerequisite:** [3.5 Compression]({{ '/en/office-kernel/part02-foundation.html#ch-3-5' | relative_url }})
> **Related:** [7.4 MOBI7 Structure and Content Parsing](#ch-7-4) · [7.5 KF8/AZW3](#ch-7-5)

### Engineering Problem

MOBI, AZW, AZW3 and some PRC files use the Palm Database (PalmDB) record container. The database header, record directory and record-reading logic can be encapsulated in a common parsing layer. Higher-level format parsers then handle the content structures specific to each format.

### Structure

```
PalmDBHeader (78 B)
 ├─ name[32]                  database name
 ├─ type[4] / creator[4]      ← "BOOK" / "MOBI" are identified here
 ├─ numRecords uint16
 └─ ...
RecordInfoList                each entry is 8 bytes:
                              offset uint32 + attr uint8 + uniqueID 3 B
Record[0]                     PalmDOC header (compression, text length,
                              record count)
Record[1..]                   text records (each commonly ≤ 4096 bytes)
```

### Evidence for Container and Content Identification

| Evidence | Interpretation |
|---|---|
| `creator == "MOBI"` at offset 64 | MOBI format |
| `dat[60:68] == "BOOKMOBI"` | MOBI format; the most common signature |
| `compression` field in `Record[0]` | 1 = uncompressed, 2 = PalmDOC, 17480 = HUFF/CDIC |
| `"TEXtREAd"` near offset `0xF2` | **PalmDOC** without a MOBI header |

These fields help identify MOBI-related data within a PalmDB container. The final determination must also consider the record directory and MOBI header structure; a single field is not sufficient to establish the complete version.

### Implementation Risks and Verification

| Pitfall | Symptom | Verification |
|---|---|---|
| Treat record offsets as relative | All records are misread | Offsets are **absolute within the file**, not relative to the table |
| Ignore a mismatch between `numRecords` and the actual number of records | Out-of-range reads | Use `min(numRecords, readable record count)` |
| Treat PalmDOC as an archive | Text appears but images do not | PalmDOC is a plain-text e-book representation |

---

## 7.4 MOBI7 Structure and Content Parsing {#ch-7-4}

> **Prerequisite:** [7.3](#ch-7-3) · [3.5 PalmDOC / HUFF]({{ '/en/office-kernel/part02-foundation.html#ch-3-5' | relative_url }})
> **Related:** [7.5 KF8/AZW3](#ch-7-5)

### Engineering Problem

MOBI7 uses text records as its primary content representation. Separate records or index structures organize images, navigation and other resources. Different generators and versions may use different structural variants. Parsing must use header fields and record indexes to locate each structure.

### Key Structures

| Structure | Location | Purpose |
|---|---|---|
| **PalmDOC header** | Record[0] | `compression`, `textLength`, `textRecordCount`, `recordSize` |
| **MOBI header** | Record[0], beginning at offset 16 | `headerLength`, `textEncoding` (1252 or 65001), `firstImageIndex`, `firstNonBookIndex`, `fullNameOffset/Length` |
| **EXTH** | After the MOBI header | Key-value records for author, publisher, ISBN, cover index and other metadata |
| **INDX** | Separate record | Index header; used for both NCX navigation and image/location mappings |
| **FDST / FLIS / FCIS** | In records | Streaming-fragment information for progressive reading |

### Text Decoding

```
Decompress Record[1 .. textRecordCount] in sequence → concatenate
→ truncate to textLength
→ decode according to textEncoding
   (1252 = CP1252; 65001 = UTF-8)
```

After decompressing and concatenating the text records, validate the effective text length against `textLength`. This prevents record padding from being treated as body text. If the lengths do not match, record the anomaly and apply the established recovery policy.

### Image Addressing

Images in MOBI7 body content commonly refer to separate image-data records through record indexes:

```
<IMG recindex="00001">  →  record = firstImageIndex + recindex - 1
```

The starting value of `recindex` and its relationship to image records must be interpreted according to the MOBI format. The parser must identify image references in the body and resolve them to the corresponding records. If these references are not handled, the body may display text but omit images.

### Implementation Risks and Verification

| Pitfall | Symptom | Verification |
|---|---|---|
| Do not truncate to `textLength` | Garbled text at the end | Truncate to the declared length |
| Calculate `recindex` from zero | Every image is shifted by one | Start from 1 |
| Assume `textEncoding` is UTF-8 | Western text is garbled | Read the field |
| Misread EXTH length or trailing padding | Subsequent fields are misaligned | Read records by their declared lengths; apply four-byte alignment only to the EXTH block's trailing padding |

### Engineering Analysis: Record-Level Error Isolation

PalmDOC decompression handles literal data, short-distance copies and back-reference copies. In some malformed-input branches, `mobi/palmdoc.go` uses a tolerant strategy. The following code shows how truncated data is handled:

```go
case c >= 0x01 && c <= 0x08:
    n := int(c)
    if i+n > len(src) {
        // Tolerate truncated trailing literals (common when trailing-entry
        // stripping is imperfect) instead of failing the whole book.
        if i < len(src) {
            out = append(out, src[i:]...)
        }
        return out, nil          // return decoded content without an error
    }
```

```go
case c >= 0x80 && c <= 0xbf:
    ...
    if distance == 0 || distance > len(out) {
        // Trailing garbage / imperfect strip: stop this record, keep what we have.
        return out, nil
    }
```

This implementation reflects two tolerance strategies.

**1. For some truncated data, the function may return the decoded content without returning an error.** This can improve content availability, but it also makes it harder for the caller to detect an anomaly. If this strategy is used, the implementation should also expose a truncation state, diagnostic information or a log entry so that the upper layer does not mistake partial output for complete content.

**2. The comments identify imperfect trimming of trailing record data as a possible cause.** If an incomplete compression instruction remains at the end of a record, the decompressor may encounter truncation while processing the final record. Whether this is tolerable trailing data must be determined from the format rules, record length and decoding context; it must not automatically be treated as valid input.

This handling can be contrasted with the CFB stream-boundary checks in [3.2]({{ '/en/office-kernel/part02-foundation.html#ch-3-2' | relative_url }}):

| Situation | Appropriate response |
|---|---|
| Structural layer (container or index) is wrong | First suspect that the parser has read beyond the valid boundary; see the layered responsibilities in Section 3.2. |
| Content layer (text stream) is truncated at the end | Retain the portion already decoded and continue, as described in this section. |

Tolerance must be selected according to the data structure and the scope of the error. A container or index anomaly may affect the location of subsequent objects and should not simply be ignored. A truncated content record may allow the decoded portion to be retained, provided the incomplete state is explicitly marked.

Together with `textLength` validation, this approach reduces the chance that padding bytes enter the body and allows controlled handling of remaining truncated instructions. Diagnostic information should be retained so that normal record-tail handling can be distinguished from actual data corruption.

---

## 7.5 KF8 / AZW3 Structure and Content Parsing {#ch-7-5}

> **Prerequisite:** [7.4](#ch-7-4) · [9.2 HTML Document Structure and Parsing]({{ '/en/office-kernel/part08-lightweight-text.html#ch-9-2' | relative_url }})
> **Related:** [2.4 Detection Order]({{ '/en/office-kernel/ch01-format-map.html#ch-2-4' | relative_url }}) · [7.6 LIT/CHM](#ch-7-6)

![Figure 7-5]({{ '/en/office-kernel/assets/fig-07-1-kf8-combo.svg' | relative_url }})

*Figure 7-5. The dual-section layout of a KF8 file and the three conditions used together to identify a combo file.*

### Engineering Problem

Some AZW3 files use a compatibility layout with two sections: MOBI7 and KF8 content are stored in the same PalmDB container. The parser must identify the KF8 section boundary and its index information so that legacy-format data is not mistaken for KF8 content.

### Three Conditions to Consider Together

```
1. FileVersion at offset 0xF8 == 8
2. A "BOUNDARY" record exists (a field in Record[0] points to it)
3. EXTH record 121 (KF8 Boundary) is not 0xFFFFFFFF,
   and the target offset actually contains a KF8 section header
```

The value of EXTH record 121 must be interpreted according to the field definition. A value of `0xFFFFFFFF` indicates that the corresponding boundary information is not supplied. The `FileVersion` field alone does not prove that a parseable KF8 section exists. Identification must also validate the boundary record and the data structure at the target location.

### KF8 Section Structure

```
BOUNDARY record → start of KF8 section
KF8 section = FDST header + FDST record + skeleton + fragments
each fragment entry = insertOffset + fragData → reconstruct complete XHTML
```

The Frag/Skeleton mechanism splits the body into skeleton content and fragments, then reconstructs XHTML using the insertion positions. The parser must validate fragment offsets, lengths and concatenation order to avoid incomplete or misordered content.

### Relationship to EPUB

KF8 body content uses HTML/XHTML-based structures and supports a corresponding CSS subset and some proprietary markers. The parser should preserve the original semantics while handling proprietary elements, then map the content into the internal flow-document model. The HTML parsing foundations are discussed in [9.2]({{ '/en/office-kernel/part08-lightweight-text.html#ch-9-2' | relative_url }}).

### Implementation Risks and Verification

| Pitfall | Symptom | Verification |
|---|---|---|
| Check only `FileVersion` | A pure MOBI7 file is treated as KF8 and displays blank pages | Require all three conditions |
| Treat `0xFFFFFFFF` as a valid offset | Out-of-range read or panic | Check the sentinel first |
| Concatenate fragments in record order rather than by `insertOffset` | Chapters appear out of order | Insert according to offsets |
| Discard `mbp:` tags as unknown elements | Page breaks disappear | Convert or handle them before mapping |

---

## 7.6 Parsing LIT and CHM Formats {#ch-7-6}

> **Prerequisite:** [3.5 LZX]({{ '/en/office-kernel/part02-foundation.html#ch-3-5' | relative_url }})
> **Related:** [9.2 HTML Document Structure and Parsing]({{ '/en/office-kernel/part08-lightweight-text.html#ch-9-2' | relative_url }}) · [8.4 WMF/EMF]({{ '/en/office-kernel/part07-comic-metafile.html#ch-8-4' | relative_url }})

### Engineering Problem

LIT and CHM belong to different file-format families. Their internal structures and compression mechanisms are not the same. They are discussed together here because both involve container parsing, directory or index lookup, and the retrieval of HTML content and resources.

### LIT

```
ITOLITLS header
 └─ a CAB (Microsoft Cabinet) container
     ├─ LZX compression (see Section 3.5)
     └─ after extraction, an internal LIT file system:
          /manifest       ← file manifest
          /piece table    ← addressing table split into 512-byte units
          /*.htm, etc.
```

Unpacking LIT requires handling the CAB container structure and LZX-compressed data. The parser must correctly process compression block types, window parameters and compressed-unit boundaries. Incorrect interpretation of these parameters can prevent subsequent data from being decoded.

Some LIT files may also involve additional data transformations or encryption. The exact handling must be determined from the file version and relevant structural fields; it should not be generalized into a mandatory fixed step for every LIT file.

### CHM

```
ITSF header (version 2 or 3)
 ├─ ITSP header              ← directory/content namespaces
 ├─ directory area (PMGL)   ← B-tree index of filenames
 └─ content area (PMGI)
```

The basic reading sequence is to parse the ITSF header, locate the ITSP directory structure, traverse PMGL pages to find the target file entry, and then read and decode the content using the data location and compression information in that entry.

During format sniffing, check the CHM ITSF signature before testing for ordinary HTML text; see [2.6]({{ '/en/office-kernel/ch01-format-map.html#ch-2-6' | relative_url }}). This prevents a binary file containing HTML fragments or related byte sequences from being misclassified as HTML.

### `.chw` Files

A `.chw` file is commonly used as a merged index file associated with CHM help files. It does not contain a complete set of help-topic content. When such a file is encountered, the user should be directed to the corresponding CHM file rather than being told that the file is an ordinary content document.

### Implementation Risks and Verification

| Pitfall | Symptom | Verification |
|---|---|---|
| Check `ITSF` after `IsHtml` | Some CHM files are classified as HTML | Follow the order in [2.6]({{ '/en/office-kernel/ch01-format-map.html#ch-2-6' | relative_url }}) |
| Read the LZX window size incorrectly | Later portions of the book are garbled | CHM unit tests |
| Parse only one ITSP structure | Directory can be read, but content cannot be accessed | Parse directory- and content-related structures separately |
| Report `.chw` as simply “unsupported” | Users assume the file is damaged | Provide the correct guidance |

---

## Chapter Summary

1. EPUB uses an OCF container to organize resources. Its OPF package document describes metadata, the resource manifest and reading order; navigation must be parsed according to the EPUB version and package configuration.
2. ODT and DOCX can reuse some XML-processing and document-model components, but require separate format mappings. ODT heading levels may be supplied through style inheritance.
3. Some MOBI and AZW-family files use PalmDB record containers. PalmDOC text compression, MOBI7 and KF8 content structures must be distinguished.
4. KF8 detection requires checking the version field, boundary record and information such as EXTH 121, then validating the corresponding data structures.
5. LIT and CHM both involve containers, indexes and HTML content, but their container structures and compression mechanisms differ. Their extraction pipelines must be implemented separately.

The next chapter turns from text to comic-book documents and graphics metafiles: [Chapter 8]({{ '/en/office-kernel/part07-comic-metafile.html' | relative_url }}).
