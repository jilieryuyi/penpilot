---
title: "Chapter 8 — Comic-Book Documents and Graphics Metafiles"
sub: "8"
vol: "Volume II · Document Format Parsing"
vol_short: "Volume II · Format Parsing"
order: 7
book: true
lang: en
date: "2026-11-28"
desc: "Covers CBZ/CBR comic archives, PDG and DjVu image documents, and the structures and parsing methods of EMF/WMF graphics metafiles."
tags: ["Office", "Document Engine", "Graphics"]
nav_prev: "/en/office-kernel/part06-ebook.html"
nav_prev_title: "Chapter 7 — E-book and Help-Document Formats"
nav_next: "/en/office-kernel/part08-lightweight-text.html"
nav_next_title: "Chapter 9 — Structured Text and Lightweight Document Formats"
level: "Intermediate"
prereq: "Chapter 3"
goals:
  - "Parse CBZ/CBR files and handle page ordering and filename conventions correctly"
  - "Understand PDG archive structures and the layered encoding mechanism used by DjVu"
  - "Parse EMF/WMF record structures and graphics coordinate systems"
---

# Chapter 8 — Comic-Book Documents and Graphics Metafiles

This chapter introduces two groups of document formats. CBZ, CBR, PDG and DjVu are primarily used to organize comic-book images or scanned pages. Their parsing focuses on container structures, page ordering and image data. EMF and WMF are graphics metafiles; parsing them requires handling record types, record lengths, graphics objects and coordinate transformations.

---

## 8.1 CBZ / CBR Comic-Book File Structures {#ch-8-1}

> **Prerequisite:** [3.1 ZIP]({{ '/en/office-kernel/part02-foundation.html#ch-3-1' | relative_url }}) · [2.6 Format Sniffing]({{ '/en/office-kernel/ch01-format-map.html#ch-2-6' | relative_url }})
> **Related:** [8.2 PDG File Structures and Image Resources](#ch-8-2) · [12.3 Graphics Rasterization]({{ '/en/office-kernel/part11-render.html#ch-12-3' | relative_url }})

### Format Characteristics and Parsing Requirements

CBZ usually stores page images in a ZIP archive; CBR usually stores them in a RAR archive. In addition to reading archive members, the parser must handle page ordering, solid compression, encrypted archives and multipart volumes.

### Natural Sorting

```
p1.jpg  p2.jpg  p10.jpg  p11.jpg

Lexicographic order: p1, p10, p11, p2   ← incorrect
Natural order:       p1, p2, p10, p11   ← correct
```

Natural sorting can split a filename into numeric and non-numeric segments, comparing numeric segments by value and text segments by character rules. The implementation must define how full-width digits are normalized and how leading zeros are handled. For example, `001` and `1` may be treated as numerically equal. When numeric values are equal, the original strings can be used as a secondary key to ensure stable ordering.

For archives containing subdirectories, the directory path must be included in the sort key. The comparison order between directory levels and filenames must be explicit. Whether digits in directory names participate in natural sorting should also be determined by a consistent rule.

### Special Cases in RAR Archives

| Condition | Problem | Handling |
|---|---|---|
| **Solid compression** | Decompression of a later file depends on the decompression state of earlier files; independent random access is generally unavailable | Decompress sequentially up to the target member and cache decompressed data when necessary |
| **Encrypted headers**, such as archives created with `-hp` | Header information, including filenames, may also be encrypted | Require a password; report the encrypted state when no password is supplied or the password is incorrect |
| **Multipart archives**, such as `.part1.rar` | The archive is incomplete | Notify the user that one or more volumes are missing |

These cases affect the access model for CBR. With solid compression, the target member usually requires sequential decompression of preceding data. The project uses a pre-scan to build a member index, then performs sequential decompression on demand when a target page is read. The caching strategy depends on resource constraints.

### Format-Detection Considerations

The position of `IsCBR` in `sniffType` must be coordinated with the detection rules for other archive formats; see [2.6]({{ '/en/office-kernel/ch01-format-map.html#ch-2-6' | relative_url }}). For ambiguous files, inspect the archive header and container structure rather than relying only on the extension or a partial signature.

### Implementation Risks and Verification

| Pitfall | Symptom | Verification |
|---|---|---|
| Use lexicographic sorting | Page 10 appears before page 2 | Natural sorting |
| Treat solid RAR as random-access storage | Images are corrupted after jumping to another page | Sequential decompression and caching |
| Ignore multipart archives | Later pages are missing without an error | Detect `.part` volumes |
| Handle filename encoding incorrectly | Non-ASCII filenames are displayed incorrectly | Interpret encoding according to archive rules and flags; use an explicit compatibility fallback when necessary |

---

## 8.2 PDG File Structures and Image-Resource Parsing {#ch-8-2}

> **Prerequisite:** [3.1 ZIP]({{ '/en/office-kernel/part02-foundation.html#ch-3-1' | relative_url }}) · [8.1 CBZ](#ch-8-1)
> **Related:** [7.6 CHM]({{ '/en/office-kernel/part06-ebook.html#ch-7-6' | relative_url }})

### Format Characteristics and Parsing Requirements

PDG is a document format used by the Founder Apabi digital-library system. Different pages may use different data organizations, including direct image storage, mixed data composed of a low-resolution image and high-resolution image blocks, or page content that is primarily text. The reading order may also depend on filename prefixes and their categories. Pages must not be sorted uniformly by number or lexicographic order.

### Three Page-Data Forms

| Form | Evidence | Meaning |
|---|---|---|
| Image only | First bytes match a JPEG/PNG/GIF signature | Treat the data as an image |
| **Mixed (low- and high-resolution)** | A specific header containing a low-resolution full-page image and multiple high-resolution blocks | Draw the low-resolution page first, then overlay the high-resolution blocks |
| No image (text page) | OCR text | Text layer only |

A mixed page uses a low-resolution image as a complete background, then overlays high-resolution blocks to restore local detail. Rendering must draw the background first and then place the high-resolution regions using their positions and dimensions.

### Reading Order: Prefix-Based Ordering

```
cov  → cover
bok  → title page
leg  → copyright page
fow  → foreword
dir  → contents
body → numbered pages (numeric order)
att  → appendices
bac  → back cover
```

Page ordering should first use the prefix category to determine the order of page groups, then sort by page number or numeric filename segment within each category. Ignoring category priority can place the cover, copyright page or contents in the wrong position relative to the main body.

### Page-Level Error Handling

Older or poorly preserved PDG files may contain pages that cannot be read. The following behavior is recommended:

- Retain a placeholder for an unreadable page so that subsequent page numbers do not shift.
- Mark the page explicitly in the interface as unreadable.
- Keep the total page count and page indexes consistent with the document's directory information, and provide diagnostic information when they disagree.

The current implementation supports only clear-version PDG. For fast-version files that use a different encoding structure, the version-detection stage should report the unsupported format explicitly rather than continuing to parse the data as clear-version PDG.

### Implementation Risks and Verification

| Pitfall | Symptom | Verification |
|---|---|---|
| Sort only by filename | The cover appears in the middle | Prefix-priority table |
| Render only part of a mixed page | Page is blurry or detail blocks are missing | Low-resolution background plus high-resolution overlays |
| Silently skip damaged pages | Page numbers become misaligned | Retain a placeholder |
| Parse fast-version PDG as clear-version | Image data appears as noise | Version-specific evidence |

---

## 8.3 DjVu Page Structures and Image Encoding {#ch-8-3}

> **Prerequisite:** [3.5 BZZ / IW44]({{ '/en/office-kernel/part02-foundation.html#ch-3-5' | relative_url }})
> **Related:** [6.4 Image Filters]({{ '/en/office-kernel/part05-pdf.html#ch-6-4' | relative_url }}) · [12.3 Graphics Rasterization]({{ '/en/office-kernel/part11-render.html#ch-12-3' | relative_url }})

![Figure 8-3]({{ '/en/office-kernel/assets/fig-08-1-djvu-layers.svg' | relative_url }})

*Figure 8-3. DjVu block tree and three-layer composition: background, foreground and hidden text.*

### Format Characteristics and Layered Representation

DjVu is designed for storing and transmitting scanned documents. It represents page content in layers. A typical page may contain:

```
Background layer (IW44, lossy wavelet; often color or texture)
  +
Foreground layer (JB2, binary bitmap and symbol dictionary; text appears here)
  +
Hidden text layer (OCR text for search and copying)
```

Page display generally requires combining the layers actually present in the document. Decoding only one layer may not reconstruct the complete page. The hidden text layer is primarily used for text search and copying; it does not directly draw the page image.

### Container Structure

```
"AT&T" + "FORM:DJVM"       ← multi-page document
  ├─ "FORM:DJVU" (one per page)
  │    ├─ INFO   ← width, height, version and DPI
  │    ├─ INCL   ← included subchunks (shared dictionaries)
  │    ├─ Sjbz   ← JB2 foreground
  │    ├─ BG44   ← IW44 background (may have multiple progressive chunks)
  │    └─ TXTz   ← hidden text
  ├─ "FORM:DIRM" ← directory: page names and offsets (direct addressing flag)
  └─ "FORM:NAVM" ← navigation (contents and bookmarks)
```

The `DIRM` directory may provide page names and location information for related data chunks. The exact addressing method depends on its flags and directory content. If the file does not contain usable directory information, the parser must scan the document structure to locate individual `FORM:DJVU` page chunks.

### JB2 Encoding and Symbol Dictionaries

JB2 does not simply store an independent binary bitmap for every page. It uses a symbol dictionary and symbol instances to describe page content. The relevant parsing requirements include:

- A multi-page document may use `INCL` to reference content defined in another page or shared data chunk. Load the required dictionary by following these references.
- Page decoding depends on the corresponding symbol dictionary and instance data. If the dictionary is missing, page content may not be reconstructed correctly.

`Sjbz` contains JB2-encoded page data, while `Djbz` stores the symbol dictionary. Reconstructing the page also requires placing each symbol instance according to the position information in the encoded data.

### IW44

IW44 uses progressive wavelet encoding to represent image data. A page may contain multiple `BG44` chunks that progressively add image detail. An implementation can decode all data before displaying the image, or show an initial image and refine it as additional data arrives. The latter approach requires the rendering pipeline to support partial updates; see [11.11, Incremental Layout]({{ '/en/office-kernel/part10-layout.html#ch-11-11' | relative_url }}).

### Implementation Risks and Verification

| Pitfall | Symptom | Verification |
|---|---|---|
| Decode only the background | Colored blocks appear, but text is missing | Composite foreground and background |
| Do not build the JB2 dictionary | Blank pages | Decode `Djbz` first |
| Ignore `INCL` | Later pages are blank | Resolve inherited dictionaries |
| Read only the first `BG44` chunk | Image remains blurry | Combine all progressive chunks |

---

## 8.4 EMF Drawing Instructions and Object Parsing {#ch-8-4}

> **Prerequisite:** [3.6 Measurement Units]({{ '/en/office-kernel/part02-foundation.html#ch-3-6' | relative_url }}) · [12.1 Display Lists and Drawing Instructions]({{ '/en/office-kernel/part11-render.html#ch-12-1' | relative_url }})
> **Related:** [8.5 WMF Records and Graphics Parsing](#ch-8-5) · [4.4 DOCX Images]({{ '/en/office-kernel/part03-ooxml.html#ch-4-4' | relative_url }})

### Format Structure and Parsing Requirements

EMF is a record-oriented graphics metafile format. It can contain vector drawing instructions, bitmap data and text-output operations. A file consists of a sequence of `EMR_*` records. Each record includes fields such as type and length; the parser must read and interpret parameters within the record boundary.

### Structure

```
EMR_HEADER              ← bounds, device units and reference device
EMR_*                   ← drawing records
EMR_EOF
```

The identifier field in the file header can be used to recognize EMF. The current implementation checks whether `data[40:44]` equals `" EMF"`, including the leading space. The related format-sniffing logic is described in [2.6]({{ '/en/office-kernel/ch01-format-map.html#ch-2-6' | relative_url }}).

### Record Types That Require Correct Handling

| Category | Records | Considerations |
|---|---|---|
| Coordinates | `EMR_SETWINDOWEXTEX` / `SETVIEWPORTEXTEX` / `SETMAPMODE` | The combination of world and page transformations determines final scaling. |
| Pens | `EMR_CREATEPEN` / `EXTCREATEPEN` | `PS_NULL` means **do not draw a line**, not draw a black line. |
| Brushes | `EMR_CREATEBRUSHINDIRECT` / `EXTCREATEBRUSH` | `BS_NULL` means **do not fill**, not fill with black. |
| Bitmaps | `EMR_STRETCHDIBITS` / `EMR_BITBLT` / `SETDIBITSTODEVICE` | Supports 1/4/8/16/24/32 bpp and palettes. |
| Paths | `EMR_BEGINPATH` / `ENDPATH` / `FILLPATH` | Path-closing semantics matter. |
| Text | `EMR_EXTTEXTOUTW` | Requires fonts and metrics; with `ETO_GLYPH_INDEX`, the text data contains glyph indexes, not characters. |
| Regions | `EMR_EXTSELECTCLIPRGN` | Clipping must be included in the state stack. |

`BS_NULL` and `PS_NULL` respectively mean that no brush fill is applied and no pen outline is drawn. If a null brush is incorrectly interpreted as a black brush, an area that should remain transparent or unfilled may be drawn in black. The project test case `penpilot-wmf-bsnull-black-background` covers this problem.

### Bitmap Rasterization

An EMF bitmap record may specify source-image dimensions that differ from the target drawing area. Rendering must therefore scale the image to the target region. Different interpolation algorithms affect edges and detail:

- Nearest-neighbor interpolation produces jagged text edges.
- Bilinear interpolation produces blur.
- The current implementation uses proportional fitting: it preserves the aspect ratio and centers the image, leaving blank margins when necessary. The behavior is covered by `penpilot-wmf-raster-fit`.

### Implementation Risks and Verification

| Pitfall | Symptom | Verification |
|---|---|---|
| Treat `BS_NULL` as a black brush | A large area becomes black | Check `BS_NULL` |
| Ignore map mode | Graphics are scaled by tens of times | Combine the transformations |
| Fail to preserve bitmap aspect ratio | Image is stretched | Use proportional fitting |
| Treat `ETO_GLYPH_INDEX` data as characters | Text is garbled | Resolve through the glyph table |
| Interpret palette-based bitmaps directly as RGB | Colors are incorrect | Resolve colors through palette indexes |

---

## 8.5 WMF Metafile Records and Graphics Parsing {#ch-8-5}

> **Prerequisite:** [8.4 EMF Drawing Instructions and Object Parsing](#ch-8-4) · [3.6 Measurement Units]({{ '/en/office-kernel/part02-foundation.html#ch-3-6' | relative_url }})
> **Related:** [2.7 Magic Numbers]({{ '/en/office-kernel/ch01-format-map.html#ch-2-7' | relative_url }})

### Format Characteristics and Parsing Requirements

WMF is an earlier Windows metafile format that records GDI graphics operations. Two common header forms exist: the standard header and the Aldus placeable header. The standard WMF header does not provide the same page-bounds information as the Aldus placeable header. Some files may also lack sufficient record-boundary or window-range information to determine the final display area directly. The renderer may therefore need to calculate or infer the drawing bounds from the records.

### Two Header Forms

| Type | Evidence | Structure |
|---|---|---|
| **Standard WMF** | First four bytes are `01 00 09 00` (type=1, headerSize=9) | 18-byte header, including `inch` |
| **Aldus placeable** | `D7 CD C6 9A` (`0x9AC6CDD7`) | 22-byte header, including `left/top/right/bottom` and `inch` |

The Aldus placeable header provides drawing bounds and logical-unit information, which can be used to determine the display area. The standard WMF header does not contain the same bounds fields. `sniffType` uses `D7 CD C6 9A` as one identifying signature; its priority must be considered alongside the signatures of other formats; see [2.7]({{ '/en/office-kernel/ch01-format-map.html#ch-2-7' | relative_url }}).

### Differences from EMF

| Aspect | WMF | EMF |
|---|---|---|
| Records | `META_*` | `EMR_*` |
| Record header | 6 bytes (size DWORD + function WORD; size is measured in WORDs) | 8 bytes (type DWORD + size DWORD) |
| Missing bounds information | Common | Bounds are available |
| Coordinates | 16-bit | 32-bit, with a 16-bit compatibility mode |

A WMF record header is 6 bytes: a DWORD record-size field followed by a WORD function identifier. The size value is measured in WORDs. The parser must convert it to a byte length according to the format definition and validate the record boundary. Large image data may be represented by multiple records or related structures; the size field of a single record is not sufficient to infer the complete image-data length.

### Handling Degenerate Bounding Boxes

If a file has no Aldus placeable header, or its bounds information is unavailable, the drawing range can be estimated as follows:

```
1. Scan the coordinates in the records and calculate a bounding box.
2. Use the inch field to convert logical units to points.
3. If the bounding box degenerates to zero (all coordinates are at the origin),
   fall back to the image's display dimensions in the containing document.
```

In the DOCX image pipeline, the `wp:extent` property described in [4.4]({{ '/en/office-kernel/part03-ooxml.html#ch-4-4' | relative_url }}) can also provide the target display dimensions. These dimensions are expressed in EMU and can serve as an external layout constraint when WMF does not provide reliable bounds.

### Implementation Risks and Verification

| Pitfall | Symptom | Verification |
|---|---|---|
| Support only one header form | Half of WMF files cannot be opened | Recognize both forms |
| Interpret record size as DWORDs | Record boundaries become misaligned | WMF uses WORDs |
| Fail to handle a zero-size bounding box | Blank page or rendering error | Apply the defined three-stage fallback |
| Ignore `META_SETWINDOWORG` | Graphics are drawn outside the canvas | Track the origin |

### Engineering Analysis: GDI Handling of Null Brushes and Null Pens

`wmf/raster_device.go` contains explicit handling for several drawing states that are easy to confuse. The type and style of a GDI object are determined by their corresponding property fields; an object must not be judged solely by its color value. A null brush or null pen has different drawing semantics from a black brush or black pen.

#### 1. A `BS_NULL` Brush Must Not Fill

```go
// dc.brushColor() returns opaque black for a zero-value ColorRef.
// That turns "no brush" into "black brush".
// Guarded call sites: fillWithBrush, drawPolygon, drawPolypolygon and patBlt.
```

It is therefore unsafe to change `brushColor()` so that it returns a transparent color for a zero value. The function must also represent a valid black brush. A safer approach is to check the brush style before filling and skip the fill operation when the style is `BS_NULL`.

#### 2. Polygon Filling Must Follow Path-Filling Rules

An earlier implementation used a triangle fan around the first vertex. This method does not correctly fill arbitrary concave polygons. Decorative graphics in some XLS/DOCX files may originate from flattened EPS data and contain concave regions or multiple subpaths. A path-filling algorithm is therefore required.

> Applying a triangle fan to a concave polygon may introduce extra filled regions, turning thin-line or hollow graphics into solid shapes.

The current implementation uses `fillPolygons(w, polys, color, evenOdd)` for path filling. It collects intersections and direction information along scan lines, then determines the intervals to fill according to the selected fill rule. The `ALTERNATE` mode uses the even-odd rule; the `WINDING` mode determines interior regions using the non-zero winding number.

#### 3. Treat `META_POLYPOLYGON` as a Single Operation

A `META_POLYPOLYGON` record contains multiple polygons. Its fill result is governed by the record-level fill mode. It must not be implemented by drawing each sub-polygon independently and then compositing them transparently. Under the even-odd rule, the interior of overlapping regions must be calculated across the complete set of contours.

#### 4. Handle Hollow Rectangles That Cover the Canvas

The first drawing record in some flattened EPS conversions may contain a rectangle similar to:

```
RECTANGLE 133,1650,-133,-1650     ; brush = BS_NULL, pen = 1px black
```

This rectangle may coincide with the entire canvas boundary. If its brush is `BS_NULL` and the rectangle is used only to describe an outline or clipping extent, it should not be treated as a substantive filled graphic. The current implementation checks the brush state and the rectangle's coverage of the canvas:

> If `brush == BS_NULL` and the rectangle covers the entire canvas within the specified tolerance, skip drawing the rectangle.

#### Consistency Between the Two Rendering Backends

The `wmf` package has two rendering paths:

- `wmf/device_render.go` + `wmf/device_svg.go`, which use `render.Device` and serve as the **reference-correct implementation**.
- `wmf/raster_device.go`, used by `RenderToImage` and `ooxml.DecodeBlipImage`.

The four issues described above occurred in the raster backend.

When a format has multiple rendering backends, the reference implementation must be explicit, and shared test cases should verify that all backends follow the same drawing semantics. When outputs differ, compare how the two implementations interpret records and graphics state rather than relying only on the final pixels. `wmf/raster_device_bsnull_test.go` and `wmf/raster_device_fill_test.go` primarily verify semantic behavior, such as whether a fill operation is performed.

---

## Chapter Summary

1. CBZ page ordering requires an explicit natural-sort rule. With solid compression, CBR generally requires sequential decompression, which limits random access.
2. PDG pages may use different data forms. Their order depends on filename prefixes and page numbers; unreadable pages should retain placeholders and diagnostic information.
3. DjVu can combine an IW44 background, a JB2 foreground and a hidden text layer. JB2 decoding requires correct handling of symbol dictionaries and references.
4. EMF/WMF parsing must correctly handle null brushes and pens, mapping modes, coordinate transformations and WMF record lengths.

The next chapter returns to text, but in its lightest forms: [Chapter 9]({{ '/en/office-kernel/part08-lightweight-text.html' | relative_url }}).
