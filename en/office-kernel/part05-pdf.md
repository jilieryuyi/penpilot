---
title: "Chapter 6 — PDF Structure and Content Parsing"
sub: "6"
vol: "Volume II · Document Format Parsing"
vol_short: "Volume II · Format Parsing"
order: 5
book: true
lang: en
date: "2026-11-28"
desc: "Covers PDF object structures, cross-reference tables, object streams, content streams, font encoding and incremental updates."
tags: ["Office", "Document Engine", "PDF"]
nav_prev: "/en/office-kernel/part04-binary-office.html"
nav_prev_title: "Chapter 5 — Parsing Binary Office Formats"
nav_next: "/en/office-kernel/part06-ebook.html"
nav_next_title: "Chapter 7 — E-book and Help-Document Formats"
level: "Advanced"
prereq: "Chapter 3; familiarity with basic PostScript concepts is helpful"
goals:
  - "Understand the PDF object model and the relationship among cross-reference tables, object streams and incremental updates"
  - "Parse page content streams, font encodings and ToUnicode mappings, and diagnose text-extraction anomalies"
  - "Understand filter and image-data processing, together with recovery strategies for malformed files"
---

# Chapter 6 — PDF Structure and Content Parsing

PDF uses a relatively small set of basic object types, but complete parsing also involves object location, font and character mapping, content-stream interpretation, filter decoding, optional content, incremental updates and linearization. Real-world files may contain incorrect cross-reference offsets, missing objects or truncated content streams. A parser must therefore implement the processing rules defined by the specification while also providing controlled recovery mechanisms for detectable structural anomalies. The scope in which each recovery mechanism is applicable must be explicit.

---

## 6.1 PDF Object Model and Cross-Reference Structures {#ch-6-1}

> **Prerequisite:** [2.1 Combined Storage Forms]({{ '/en/office-kernel/ch01-format-map.html#ch-2-1' | relative_url }}) · [3.5 Filters]({{ '/en/office-kernel/part02-foundation.html#ch-3-5' | relative_url }})
> **Related:** [6.2 Content Streams](#ch-6-2) · [12.6 PDF Generation and Object Serialization]({{ '/en/office-kernel/part11-render.html#ch-12-6' | relative_url }})

### Engineering Problem

PDF has a limited set of basic object types, but locating objects involves several mechanisms. Files produced by different versions and generators may use different structures, and their index information may be malformed.

### Basic Object Types

```
boolean     true / false
numeric     integer or real
string      literal string (with escapes such as \n and \ddd) or <hex>
name        /Name (with #XX escapes)
array       [ ... ]
dictionary  << /Key value ... >>
stream      dictionary + "stream" + bytes + "endstream"
null        null
```

An indirect object is written as `n g obj … endobj`; an indirect reference is `n g R`, where `n` is the object number and `g` is the generation number.

### Object Location and File Index Structures

| Mechanism | Structure | Reliability and use |
|---|---|---|
| Classic xref table | `xref`, subsection entries and `trailer` | Common in traditional PDFs; entries record object offsets or free status |
| Xref stream | A stream object with `/Type /XRef`; `/W` specifies field widths | Supported since PDF 1.5; decode its filters before reading entries |
| Object stream (ObjStm) | Multiple indirect objects packed into one stream | Object indexes are generally supplied by an xref table or xref stream |
| **Linearization** | Linearization parameter dictionary and related hint information near the beginning of the file | Together with linearization hint tables, can support on-demand retrieval of page data |

### Detecting and Recovering from Cross-Reference Errors

```
1. Use /startxref in the trailer to locate the xref data.
2. Validate each offset: does it actually point to "n g obj"?
3. If validation fails, scan backward from the end of the file for "obj"
   markers and rebuild the xref.
4. If the result is still incomplete, traverse the page tree (/Pages)
   and fill in recoverable entries as they are encountered.
5. Use a visited set to detect cycles in the page tree and avoid
   repeated traversal.
```

Step 3 is intended for files whose cross-reference information is missing or damaged while some indirect objects remain identifiable. The recovery process should record which entries were rebuilt and which objects could not be confirmed. An incomplete index must not be presented as a complete recovery.

### Implementation Risks and Verification

| Pitfall | Symptom | Verification |
|---|---|---|
| Trust the xref table exclusively | Some PDF pages appear blank | Rebuild by scanning (`linearize_read.go` / degraded xref repair) |
| Do not detect page-tree cycles | Opening hangs or exhausts memory | `page_tree_cycle_test.go` |
| Fail to decode object streams | Fonts or pages cannot be found | Decode `/ObjStm` first |
| Ignore `/Length` when reading a stream | Too few bytes are read or the read exceeds the boundary | Compatibility path that scans for `endstream` |
| Ignore incremental updates | Only the content from the first save is displayed | A later object with the same number supersedes the earlier revision |

### Engineering Analysis: How the Recovery Mechanism Is Implemented

Step 2 above requires checking whether the object identifier at the referenced location matches the xref entry. The following code shows one such check:

```go
// Recovery path.
// See test sample:
// "D:/ooxml-test-files/pdf/resource/PDF_A-1a/564/resulticbe852e3-....pdf"
sObjectId := strconv.FormatInt(ref.ObjectId, 10)
if len(pos.Content) < len(sObjectId) || Bytes2Str(pos.Content[:len(sObjectId)]) != sObjectId {
    pdf.tryFixRefPosition(ref)
    return pdf._readObject(ref)
}
```

Three points are important:

1. **Check that the content matches the object number, not merely that the offset falls within the file.** An offset may be within the valid file range yet point to a different object or ordinary data. The object identifier must also be verified.
2. **Check the available content length first.** If `pos.Content` is shorter than the object-number string, slicing it directly would cause an out-of-range error. The recovery path itself must be boundary-safe.
3. **Retain a reproducible test sample.** The corresponding sample path should be managed as test data. Regression tests should be run after changes to xref-recovery logic so that behavioral changes are detected.

The following code shows the xref-rebuild entry point and its execution constraint:

```go
var findAllObjIndex, err = regexp.Compile(`[\d]{1,}[\s]{1,}[\d]{1,}[\s]{1,}obj`)

// Repair positions using a regular expression.
// This can be slow for large files.
func (pdf *Pdf) rebuildXref() {
    if pdf.rebuildRef {
        return
    }
    // Rebuild only once.
    pdf.rebuildRef = true
    ...
}
```

This implementation scans file content with a regular expression to locate indirect objects. Its cost grows with file size. For files of hundreds of megabytes, a full scan may introduce significant latency. It is therefore suitable as a recovery path when the index is damaged, not as a replacement for normal xref reading. Whether to enable it and how to limit the scan should depend on file size and the available resource budget.

The `pdf.rebuildRef` flag records whether rebuilding has already been attempted. It prevents repeated full-file scans whenever a later object lookup fails. On malformed files, repeated scans would substantially amplify parsing cost.

Two implementation requirements follow:

- Expensive recovery operations need explicit execution conditions and attempt limits so that an abnormal path cannot be triggered repeatedly.
- Code comments and technical documentation should state the cost and applicability of recovery strategies so that they are not mistaken for normal parsing paths.

---

## 6.2 PDF Content-Stream Parsing and Operator Interpretation {#ch-6-2}

> **Prerequisite:** [6.1](#ch-6-1) · [12.1 Display Lists and Drawing Instructions]({{ '/en/office-kernel/part11-render.html#ch-12-1' | relative_url }})
> **Related:** [12.3 Graphics Rasterization]({{ '/en/office-kernel/part11-render.html#ch-12-3' | relative_url }}) · [6.3 Fonts](#ch-6-3)

### Engineering Problem

A PDF page content stream consists of operands and operators, expressed in postfix form. The interpreter updates the graphics state, text state and current transformation matrix (CTM) according to each operator. Together, these states determine how page elements are drawn.

### Required State

```go
type GState struct {
    CTM         Matrix      // current transformation
    FillColor   Color       // fill color, including patterns and gradients
    StrokeColor Color
    LineWidth   float64
    LineCap, LineJoin, MiterLimit
    Dash        []float64
    ClipPath    *Path       // clipping region; fixed when bound to the CTM
    Font        *Font
    FontSize    float64
    TextMatrix  Matrix      // Tm
    TextLeading float64     // TL
    CharSpace, WordSpace   // Tc / Tw
    HScale      float64     // Tz
    Rise        float64     // Ts
    RenderMode  int         // Tr: fill/stroke/clip text
}
```

The `q` operator saves the current graphics state, while `Q` restores the previously saved state. The clipping region is part of the graphics state and must be restored with it. If the clipping path is stored separately and omitted from the state stack, the clipping region may incorrectly affect subsequent drawing operations.

### Two Matrices Used for Text Positioning

The page position of a glyph is determined by the text-space transformation together with the current transformation. Text-showing operations also update the text matrix according to glyph width, font size, horizontal scaling, character spacing and word spacing.

`Td` updates the text-line matrix using the supplied displacement. `TD` performs the corresponding movement and also sets the text leading `TL`. `T*` moves to the next text line using the current `TL`. An implementation must handle the effects of these three operators on the text matrix and leading separately.

### Handling Malformed Input

| Condition | Handling |
|---|---|
| Unknown operator | Discard the operands accumulated for the current operator and record the unknown operator; do not leave those operands for the next operator |
| Stack underflow (`Q` occurs more often than `q`) | Recovery policy: record the structural anomaly and ignore the excess `Q`; this is not a normative interpretation of a valid content stream |
| `BT` without a matching `ET` | Recovery policy: terminate the unclosed text object at end of stream and record the anomaly |
| Inline image `BI…ID…EI` | Scan for `EI` separately, because the same three bytes may occur in binary image data |
| Division by zero (`Tz` is zero) | Treat the result as zero; do not panic |

The malformed-input behaviors above are parser recovery policies and must not be confused with the normative semantics of a valid PDF content stream. For an unknown operator, the parser must consume and clear the operands accumulated for that operator so that the operand stack cannot contaminate subsequent instructions. Inline images use `BI`, `ID` and `EI` to delimit image data. However, the same byte sequence as `EI` may occur inside the binary data. The parser must therefore not assume that the first matching `EI` marks the end of the image.

### Implementation Risks and Verification

| Pitfall | Symptom | Verification |
|---|---|---|
| Do not include the clipping path in the state stack | Clipping leaks into subsequent drawing | `clip_test.go` in the display layer |
| Confuse `Tm` with `CTM` | Text rotation or scaling is incorrect | `display_xform_test.go` |
| Scan inline images naively for `EI` | An image is split in half | `inline_image.go` |
| Fail to clear operands for unknown operators | Subsequent instructions become misaligned | `content_unknown_ops.go` |

---

## 6.3 PDF Font Structures and Character Mapping {#ch-6-3}

> **Prerequisite:** [6.2](#ch-6-2) · [3.6 Font Containers]({{ '/en/office-kernel/part02-foundation.html#ch-3-6' | relative_url }})
> **Related:** [3.5 Character Encoding]({{ '/en/office-kernel/part02-foundation.html#ch-3-5' | relative_url }}) · [12.2 Glyphs]({{ '/en/office-kernel/part11-render.html#ch-12-2' | relative_url }})

![Figure 6-3]({{ '/en/office-kernel/assets/fig-06-1-font-cid.svg' | relative_url }})

*Figure 6-3. The PDF text-to-glyph path: bytes → CMap to CID → CIDToGIDMap to GID → glyph. ToUnicode provides a separate path to extractable text.*

### Engineering Problem

Anomalies in Chinese text extraction and anomalies in page display are different problems. They require separate inspection of character mappings and the resources used for glyph rendering.

| Symptom | Likely missing or incorrect component |
|---|---|
| Page displays correctly, but copied or extracted text is garbled | Missing or incorrect `ToUnicode` mapping, or incorrect interpretation of the character encoding |
| Text extraction works, but the page displays boxes | Font is not embedded and no usable substitute is available in the reading environment, or glyph mapping is incorrect |
| Both display and extraction are incorrect | Font resources, encoding mappings or Type 3 glyph handling may all be involved; inspect the file structure |

### Font Types

| Type | Description | Key points |
|---|---|---|
| Type 1 | PostScript font | May contain differences in `/Encoding`; the 14 standard fonts need not be embedded |
| TrueType | sfnt subset | `/Widths` and `/FontDescriptor /MissingWidth` |
| Type 3 | Glyphs are content streams | No conventional glyph outlines; glyphs are drawn as content, making text extraction difficult |
| Type 0 / CID | Composite font, commonly used for Chinese and Japanese | Two-level mapping: character code → CID → GID |
| MMType1 / CFF | Variants and compact font formats | CFF glyphs use charstrings |

### Character and Glyph Mapping in Type 0 Fonts

```
bytes → (CMap: code → CID) → (CIDToGIDMap or embedded CIDFont cmap) → glyph index
                                                                    ↘
                                                    ToUnicode: code → Unicode
```

- **Identity-H:** an identity mapping for horizontal writing. The character-code length and interpretation must still follow the referenced CMap.
- **Predefined CMaps**, such as `UniGB-UCS2-H`, map character codes to CIDs. The parser must support the corresponding mapping resources.
- **`ToUnicode`:** a CMap that maps character codes to Unicode. It is an important basis for text copying and extraction. Its absence does not necessarily make all text impossible to extract; the font encoding and other available mappings must also be considered.

### Font Substitution

When a PDF does not embed a required font, the renderer generally needs to select a substitute based on the font name, font category, character coverage and glyph metrics. The `Ascent`, `Descent` and `MissingWidth` values in `FontDescriptor` provide useful reference data. Comparisons with candidate fonts should also consider glyph widths and font-unit conversion. Differences in substitute-font metrics may change text positions, line breaks and page layout.

### Implementation Risks and Verification

| Pitfall | Symptom | Verification |
|---|---|---|
| Implement code-to-glyph mapping but omit ToUnicode | Copied text is garbled | `cid_to_unicode.go` and CMap tables |
| Treat Type 3 as an ordinary font | Text positions are incorrect | Apply the Type 3 `FontMatrix` |
| Substitute fonts by name alone | Text positions shift | Compare metrics |
| Ignore a non-default `FontMatrix` such as 0.001 | Glyphs are extremely large or small | Apply the matrix |

---

## 6.4 PDF Image Objects and Filter Decoding {#ch-6-4}

> **Prerequisite:** [3.5 Compression Algorithms]({{ '/en/office-kernel/part02-foundation.html#ch-3-5' | relative_url }})
> **Related:** [12.3 Graphics Rasterization]({{ '/en/office-kernel/part11-render.html#ch-12-3' | relative_url }}) · [8.3 DjVu Page Structures and Image Encoding]({{ '/en/office-kernel/part07-comic-metafile.html#ch-8-3' | relative_url }})

### Engineering Problem

PDF images are commonly represented by image XObjects. Their data may be encoded through one or more filters. During reading, filters must be decoded in the order declared by the `/Filter` array. Encoding applies the corresponding filters in the reverse order.

```
/Filter [/ASCII85Decode /FlateDecode]  → decode ASCII85 first, then Flate
```

### Filter Inventory

| Category | Filters |
|---|---|
| General lossless | `FlateDecode`, `LZWDecode`, `RunLengthDecode` |
| Text encoding | `ASCII85Decode`, `ASCIIHexDecode` |
| JPEG family | `DCTDecode`, `JPXDecode` |
| Binary images | `CCITTFaxDecode`, `JBIG2Decode` |
| Encryption | `Crypt` |

### Image Parameters

```go
type Image struct {
    Width, Height int
    BPC           int          // bits per component (1/2/4/8/16)
    ColorSpace    ColorSpace   // DeviceGray/RGB/CMYK/Indexed/ICCBased/Pattern
    Decode        []float64    // inversion/mapping; defaults to 0..1
    Mask          *Image       // /Mask (stencil mask) or /SMask (soft mask)
    Interpolate   bool
}
```

The `/Decode` array maps sample values to the target component range. For example, `/Decode [1 0]` on a grayscale image reverses the mapping. When handling `/SMask`, the soft mask must be applied to the corresponding image according to PDF transparency and color-space rules. The alpha channel must not simply be concatenated with data from an arbitrary color space.

### Predictors

For Flate- or LZW-encoded data that uses a predictor, predictor reconstruction must be performed after filter decoding. Common options include TIFF Predictor 2 and PNG Predictors 10 through 15. Omitting this step can cause row misalignment, striping or color corruption.

### Implementation Risks and Verification

| Pitfall | Symptom | Verification |
|---|---|---|
| Reverse the filter order | Image is black or corrupted | Decode in declared order |
| Ignore `/Decode` | Negative-image effect | Apply the mapping |
| Omit predictor reconstruction | Striped image | `predictor.go` |
| Treat JBIG2 as a single-page image | Only the first page of a multi-page image is displayed | Segmented handling in `filter_JBIG2Decoder.go` |
| Fail to convert CMYK to RGB | Dark or inverted colors | `icc.go` / `cie_colors.go` |

---

## 6.5 PDF Structure, Annotations and Accessibility {#ch-6-5}

> **Prerequisite:** [6.1](#ch-6-1)
> **Related:** [13.1 Structured Editing Models]({{ '/en/office-kernel/part12-edit-product.html#ch-13-1' | relative_url }}) · [6.6 Forms](#ch-6-6)

### Engineering Problem

PDF generally uses fixed layout. Its content streams primarily describe drawing operations and do not necessarily contain semantic information such as headings, paragraphs or tables. In a tagged PDF, semantic structures can be associated with marked content through a structure tree. An untagged PDF may not have a complete semantic structure.

### Four Optional Layers

| Layer | Keys | Purpose |
|---|---|---|
| Structure tree | `/StructTreeRoot` + `/ParentTree` | Semantic structure (H1/P/Table, etc.); foundational to PDF/UA |
| Marked content | `/BMC` / `/BDC` / `/EMC` + `/ActualText` | Associates content-stream fragments with structure elements |
| Optional content | `/OCProperties` + `/OC` | Layer visibility controls, common in CAD drawings |
| Output intent | `/OutputIntent` | Target color space, relevant to prepress checks |

`/ActualText` can provide replacement text for marked content, helping text extractors handle ligatures, special glyphs or fragmented text. Its presence depends on how the document was generated; it must not be assumed to exist in every PDF.

### Annotations

```
/Annots [ 12 0 R 13 0 R ]
  /Subtype /Highlight /Text /Square /FreeText /Widget /Link ...
  /Rect [x0 y0 x1 y1]
  /AP << /N 14 0 R >>     ← appearance stream (otherwise the viewer may draw it)
```

If an annotation has no appearance stream `/AP`, a reader may need to generate its appearance based on the annotation type and properties. The exact behavior depends on the reader implementation. For a text-highlight annotation, use the quadrilaterals described by `/QuadPoints` to draw the highlight. `/Rect` alone provides only the bounding rectangle and cannot accurately describe text-line regions.

### Implementation Risks and Verification

| Pitfall | Symptom | Verification |
|---|---|---|
| Use only `/Rect` for annotations | Highlight appears as one large box | Use `/QuadPoints` |
| Do not draw annotations without `/AP` | Annotation disappears | Generate an appearance |
| Ignore `/ActualText` | Extracted text is fragmented | Prefer `/ActualText` when present |
| Treat all `/OC` content as visible | Hidden layers are drawn | Read the default configuration in `/OCProperties` |

---

## 6.6 PDF Form Fields and Digital Signatures {#ch-6-6}

> **Prerequisite:** [6.5](#ch-6-5) · [3.3 Encryption]({{ '/en/office-kernel/part02-foundation.html#ch-3-3' | relative_url }})
> **Related:** [13.2 Write-Back]({{ '/en/office-kernel/part12-edit-product.html#ch-13-2' | relative_url }})

### Engineering Problem

AcroForm provides a structured interactive form model for PDF. Fields are generally organized as a tree, and some properties may be inherited from parent fields. The validity of a digital signature depends on the byte ranges covered by the signature, subsequent revisions and document-modification permissions. Not every incremental modification immediately invalidates a signature; validity must be determined from the signature-verification result and the applicable permission policy.

### Field Inheritance

```
/Fields [
  << /T (person) /Kids [ << /T (name) /V (Zhang San) /FT /Tx >> ] >>
]
```

- `/FT` (`/Tx`, `/Btn`, `/Ch`, `/Sig`), `/Ff` (flags), `/DA` (default appearance) and `/V` (value) **may be defined on a parent node** and inherited by children.
- `/T` is a **partial field name**. The fully qualified name is the path joined with periods, such as `person.name`.
- Checkboxes with the same name can be grouped using the same `/T` and different `/AP` states.

### Appearance Streams

After a form-field value is updated, check whether the corresponding appearance stream `/AP` is consistent with the new value. If the appearance stream is not updated, some readers may continue to display the old content or a blank field.

`/NeedAppearances` can request that a reader generate appearances, but readers do not handle this flag uniformly. When generating a file, explicitly updating `/AP` and retaining applicable default-appearance information in `/DA` generally provides more consistent display.

### Digital Signatures

| Concept | Description |
|---|---|
| `/ByteRange` | Byte ranges covered by the signature (two segments, with the `/Contents` value excluded) |
| `/Contents` | PKCS#7 signature value, represented as a hexadecimal string |
| `/SubFilter` | `adbe.pkcs7.detached` / `ETSI.CAdES.detached` |
| **Incremental update** | Appends new objects and cross-reference information while retaining earlier file content; modifications to signed content are also constrained by the signature's coverage |
| **MDP** | Document modification permissions (`/DocMDP`), which may prohibit subsequent modifications |
| **LTV** | Long-term validation: stores the certificate chain and CRL/OCSP data in `/DSS` |

Signature verification extracts the signed bytes specified by `/ByteRange` and performs cryptographic verification using the signature value in `/Contents` and the relevant certificate chain. Signature verification and file decryption are separate processing paths. The result must also be considered together with certificate validity, revocation status and signing time.

### PDF Incremental Updates and Their Modification Constraints

PDF supports incremental updates by appending new objects, cross-reference information and a trailer to form a new revision without rewriting all previous bytes. For a signed file, whether a later modification affects signature validity depends on the signed byte range and permission constraints such as DocMDP. Rewriting the original file in its entirety generally changes bytes covered by the signature and may therefore cause the original signature to fail validation. Incremental updates do not, by themselves, mean that PDF is limited to read-only access or annotations.

### Implementation Risks and Verification

| Pitfall | Symptom | Verification |
|---|---|---|
| Use only `/T` without the full field path | Fields with duplicate partial names overwrite one another | Construct fully qualified names |
| Set a field value without rebuilding `/AP` | The field remains blank on screen | Generate the appearance |
| Rewrite the file after signing | Signatures fail validation | Use incremental updates where appropriate |
| Calculate `/ByteRange` incorrectly | Signature verification always fails | Exclude the correct `/Contents` byte interval |

---

## Chapter Summary

1. Validate that xref entries point to the expected objects. Provide controlled index recovery when necessary, and detect cycles while traversing the page tree.
2. Content-stream interpretation depends on graphics state, text state and transformation matrices. The clipping region must be included in graphics-state save and restore.
3. `ToUnicode` is an important mapping for text extraction. Font substitution should consider both character coverage and glyph metrics.
4. Decode filters in the declared order, then perform predictor reconstruction and sample-value mapping as required.
5. The structure tree, `/ActualText`, `/QuadPoints` and optional-content configuration serve distinct roles: semantic association, replacement text, annotation-region description and layer visibility control.
6. Incremental updates append a new revision while retaining earlier bytes. Signature validity must be evaluated against `/ByteRange` and document-modification permissions.

The next chapter covers e-book formats: [Chapter 7]({{ '/en/office-kernel/part06-ebook.html' | relative_url }}).
