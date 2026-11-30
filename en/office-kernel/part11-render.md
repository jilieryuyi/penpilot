---
title: "Chapter 12 — Document Graphics Rendering and Output Backends"
sub: "12"
vol: "Volume III · Unified Models, Layout and Rendering"
vol_short: "Volume III · Models and Layout"
order: 11
book: true
lang: en
date: "2026-11-28"
desc: "Covers display lists, glyph handling, graphics rasterization and the implementation of Canvas, SVG, bitmap, PDF and print output backends."
tags: ["Office", "Document Engine", "Rendering"]
nav_prev: "/en/office-kernel/part10-layout.html"
nav_prev_title: "Chapter 11 — Document Layout Engine Design and Implementation"
nav_next: "/en/office-kernel/part12-edit-product.html"
nav_next_title: "Chapter 13 — Document Editing System Design and Implementation"
level: "Advanced"
prereq: "Chapter 11"
goals:
  - "Define the display-list data contract and clarify the boundary between drawing instructions and layout calculation"
  - "Implement Canvas, SVG, bitmap and PDF output backends, and establish consistency-verification methods"
  - "Handle text selection, graphics hit testing and clipping boundaries for interaction and drawing"
---

# Chapter 12 — Document Graphics Rendering and Output Backends

The layout stage determines the positions, dimensions and related layout properties of text and graphics objects. The rendering stage uses those results to generate drawing output for a specific device or file format. This chapter introduces the **Display List** mechanism: drawing operations are organized into a unified instruction sequence to isolate layout calculation from backend output.

Canvas, SVG, bitmap, PDF and print backends can share the drawing descriptions in a display list. Each backend must still handle font availability and embedding, device-pixel mapping, color management and output precision. A shared display list reduces duplicated implementations of drawing semantics; it does not guarantee pixel-for-pixel identical output across different backends.

> **Concept reference:** The responsibility of a display list is described in [Core Concept 5: Display Lists and Multi-Backend Rendering]({{ '/en/office-kernel/mental-models.html#mm-5' | relative_url }}). Screen display, PDF export and printing can share the same drawing instructions, but each output backend must still handle its own format requirements and rendering differences.

---

## 12.1 Display Lists and Their Instruction Model {#ch-12-1}

> **Prerequisite:** [11.1 Layout Pipeline]({{ '/en/office-kernel/part10-layout.html#ch-11-1' | relative_url }})
> **Related:** [12.4 SVG](#ch-12-4) · [12.5 Bitmap Rendering](#ch-12-5) · [12.6 PDF](#ch-12-6)

![Figure 12-1]({{ '/en/office-kernel/assets/fig-12-1-display-list.svg' | relative_url }})

*Figure 12-1. DisplayList instructions, drawing layers and output backends. A display list describes drawing operations and geometric parameters; it does not perform device-specific output.*

### Engineering Problem

The same document may need to be output as a screen image (Canvas), SVG, PNG bitmap, PDF, print data or HTML. If each backend independently reads layout results and interprets text, graphics and object relationships, the corresponding conversion logic is duplicated across output modules.

### Structure

```go
type Op struct {
    Kind   string      // fill / stroke / text / image / clip / transform
    Rect   Rect
    Color  Color
    Text   string
    Font   FontRef
    Path   []Point
    Mat    Matrix       // current transformation
    Layer  int          // background / body / annotation / floating
}
type DisplayList struct {
    Ops []Op
    ExtGState []GState  // opacity and blend mode
}
```

When inputs and resources are fixed, layout results can be converted into a display list. The corresponding backend is responsible for encoding or drawing that list as pixels, PDF or SVG. If display-list generation depends on external state or caches, those dependencies must be explicit in the interface.

### Layers

```
The drawing order must be determined jointly by document stacking semantics and the interaction-layer policy; it should not be fixed solely by object type. For example:

- Page backgrounds and objects placed behind text;
- Text, borders and inline images in the document flow;
- Anchored floating objects positioned according to their anchors and wrapping rules, with `behindDoc` and `inFrontOfDoc` handled separately;
- Interaction overlays such as annotations, highlights, selections and handles.

The same object type may occur at different stacking levels. The display-list model must preserve source-document order and stacking relationships.
```

Layering helps control the scope of redraw operations. For example, if the page background and its transformation have not changed, the rendered background layer may be reused. Whether a layer can be redrawn independently also depends on occlusion, blending and clipping relationships between layers.

### Implementation Risks and Verification

| Pitfall | Symptom | Verification |
|---|---|---|
| Backend reads layout results directly | Adding a backend requires another interpretation of the layout model | Isolate the display list |
| Fixed layers based only on object type | Floating-object stacking order is wrong | Preserve source order and object stacking semantics |
| Store absolute pixels in each Op | Scaling causes blur | Store pt and transformation matrices |

### Engineering Analysis: What Does a Real Op Look Like?

The preceding `Op` structure is illustrative, not the actual definition in the repository. The current implementation is in `display/types.go`, with fields organized as follows:

```go
// Op is one drawing command. Fields depend on Op (see op constants).
type Op struct {
    Op string `json:"op"`

    X, Y, W, H             float64
    X1, Y1, X2, Y2         float64
    Width                  float64 // line width / stroke width
    Text, Font             string
    Size, Ascent, Spacing  float64
    Bold, Italic           bool
    Fill, Stroke, Color    string
    Gradient               []GradientStop
    ImageRef               string
    RotDeg                 float64
    FlipH, FlipV           bool
    Segments               []Segment
    UnderlineStyle         string
    EvenOdd, Blend, MaskRef …
    HeaderFooter           bool
}
```

**There is no `Kind` field.** The implementation uses a lowercase `Op` string with the JSON key `"op"`. Its values are defined by the operation constants in the same file (`fill`, `stroke`, `text`, `image`, `clipBegin`, etc.).

The struct uses sparse fields. A `fill` instruction generally uses only `X/Y/W/H` and `Fill`; a `text` instruction generally uses `Text/Font/Size/Fill`. Fields irrelevant to an instruction retain their zero values, and `omitempty` controls serialization.

This implementation uses one struct and string opcodes for dispatch. The front end can read instructions through `switch (op.op)` without parsing a nested union structure. The trade-off is that the struct grows as instruction types are added. Every new field should therefore have a clearly defined purpose, applicable instruction types and compatibility impact. Two fields illustrate this point.

#### Field 1: `FlipH` / `FlipV` Are Separate from Image Resources

```go
// Why these two flags belong on Op: bitmap resources are content-addressed
// original bytes (PDF scanned pages use display.EncodedAsset directly,
// without decoding). Mirroring must not be baked into the resource:
// doing so would require decoding and re-encoding the image.
// A full-page scan was measured at 2 ms before this change and
// 640 ms per page after decode/re-encode.
//
// Mirroring is therefore a drawing transformation on Op, like rotDeg.
// The playback backend can apply scale(-1, 1) around the placement-box center.
```

The repository's benchmark shows a substantial time difference between the two paths. Writing the flipped result back into the bitmap resource requires decoding, transforming pixels and re-encoding. For JPEG data that could otherwise be reused directly, this changes a resource-reference operation into a complete image-processing pipeline. Keeping the flip as a drawing-instruction parameter avoids modifying the original image resource.

The same code comment further defines the field's semantics:

```go
// Semantics (consistent with render.ImageFlipper):
// FlipV means "draw source bitmap row 0 at the bottom of the placement box".
//
// PDF content-stream image transformations follow ISO 32000 §9.9.5.4.
// In image space, row 0 is on the +v edge. A classic full-page scan uses
// "595.9 0 0 -842 0 842 cm /Im0 Do"; the negative d value flips it upright.
// DrawImage receives only a four-corner bounding box and loses the sign
// of the axis direction, so the caller must calculate and pass the mirror.
```

The important issue is the boundary at which transformation information is passed. If `DrawImage` receives only a four-corner bounding box, the sign information in the original transformation matrix cannot be recovered from that parameter. The PDF content-stream parser must therefore determine the mirror semantics while the transformation matrix is still available, then store the result in the display instruction.

#### Field 2: `UnderlineStyle` Represents the Underline Pattern

```go
// Why this must be a separate field rather than a bool:
// Underline answers "is there an underline?"; the style answers
// "what does it look like?". WPS renders \uldashdd (= dotDotDash) as
// "dot dash dot", a barely visible dotted line. A solid fillRect instead
// produces a solid bar. In 1.rtf, the header uses \uldashdd10 plus a space;
// the old rendering showed an unintended solid black bar, 5×1 px.
//
// Empty string = unspecified. The drawing backend uses a solid line,
// matching the old output pixel for pixel when Underline=true.
// This makes the field additive: old data does not change.
UnderlineStyle string `json:"ulStyle,omitempty"`
```

These two fields illustrate three data-model principles:

1. **Model a value domain, not only a Boolean switch.** `Underline` is a switch; `UnderlineStyle` is a value domain (using the OOXML `ST_Underline` name). Both are needed because older data contains only the switch.
2. **New fields should remain backward-compatible.** An empty string means unspecified and preserves the existing solid-line behavior. For persisted or cached old data, verify that the default value does not change the previous output.
3. **Record reproducible behavior.** Describe the concrete output difference, such as an unintended solid line in a header, rather than only stating that a line style is unsupported.

---

## 12.2 Glyph Outlines, Vector Paths and Font-Style Simulation {#ch-12-2}

> **Prerequisite:** [11.2 Font Metrics]({{ '/en/office-kernel/part10-layout.html#ch-11-2' | relative_url }})
> **Related:** [12.3 Graphics Rasterization](#ch-12-3) · [12.6 PDF Font Subsetting](#ch-12-6)

### Engineering Problem

Text can generally be output in two ways:

| Method | When to use |
|---|---|
| **Draw text using a font** (the backend calls a text API) | Screen display and PDF output that supports text objects |
| **Convert glyph outlines to paths** | Situations requiring fixed glyph appearance when the target format supports path drawing |

### When to Convert Text to Paths

- **PDF export:** when font licensing and output requirements permit, embed a font subset. If the font cannot be embedded, consider converting glyphs to paths or another alternative. Whether text can be searched and copied also depends on character mapping and text encoding.
- **SVG export:** the target environment may not have the source font. Specifying a font family, embedding a font or converting glyphs to paths can improve appearance consistency. Path conversion generally increases file size and removes native text semantics.
- **Bitmap output:** rasterize directly; path conversion is not required.

**Converting text to paths loses text semantics.** Glyph outlines no longer retain the original characters, font selection or text-editing information. The change in file size depends on the font, number of glyphs and path complexity.

### Simulated Bold and Italic (Fake Bold / Faux Italic)

When a document requires bold or italic but the available font does not provide the corresponding glyph style, the renderer may synthesize it:

```
Fake bold:
  simulate increased weight through stroke expansion or repeated offset drawing.

Faux italic:
  apply a horizontal shear (skew) transformation to the glyph outline.
```

Synthetic bold and italic only approximate real glyph styles. They do not automatically reproduce the glyph widths, details and metrics of a true font weight. Their results may therefore differ from a layout using a separate font file for that weight.

The repository prefers a real available weight. Synthetic styling is used only when the corresponding weight is unavailable, and the style actually used is recorded.

### Implementation Risks and Verification

| Pitfall | Symptom | Verification |
|---|---|---|
| Silently use a regular font when bold is unavailable | Bold formatting has no effect | Synthesize and record the fallback |
| Convert all PDF text to paths | File becomes large and unsearchable | Prefer font embedding |
| Use an inconsistent shear origin for italic | Glyph position or baseline shifts | Apply transformations from a consistent reference |
| Lose hinting after path conversion | Small text becomes blurry | Use the font directly for bitmap rendering |

---

## 12.3 Graphics Rasterization Algorithms {#ch-12-3}

> **Prerequisite:** [12.2](#ch-12-2)
> **Related:** [12.5 Bitmap Rendering and Pixel Processing](#ch-12-5) · [8.4 EMF Drawing Instructions]({{ '/en/office-kernel/part07-comic-metafile.html#ch-8-4' | relative_url }})

### Engineering Problem

Common visual defects in vector-graphics rasterization and their corresponding techniques include:

| Distortion | Technique |
|---|---|
| Jagged edges and corners | Anti-aliasing (AA) and supersampling |
| Thin lines disappear | **Pixel snapping**, aligning to integer device pixels |
| Grayscale banding | Dithering |

### Pixel Snapping

When a line is mapped to device pixels, it may fall between pixel boundaries, covering multiple pixels with different grayscale values. Pixel snapping can align suitable horizontal or vertical segments to the device-pixel grid and adjust line width according to the target device resolution. The number of device pixels corresponding to 1 pt depends on DPI and zoom; it must not be treated as a fixed 0.5 pixels.

Pixel snapping changes geometric positions or line widths. It may introduce subpixel deviations and affect spacing between adjacent lines. Whether snapping is appropriate must therefore depend on line width, zoom and the target device. It must not be applied by rounding every geometric object uniformly.

The repository has a group of `pixel_snap_*` tests to lock down this behavior.

### Anti-Aliasing Strategy

Anti-aliasing should be selected according to content type and output target. Text generally benefits from suitable edge smoothing. Thin lines and high-contrast geometric graphics require a strategy that considers line width, the device-pixel grid and zoom, avoiding excessive edge coverage that reduces visual sharpness.

### Scaling and Redrawing

The bitmap backend must determine **the resolution at which rendering occurs**:

```
Screen:  device pixels = logical size (pt) × 96/72 × zoom × devicePixelRatio
Export:  pixels = logical size (pt) × requested DPI / 72 (for example, 300 / 600 DPI)
Print:   convert using the output resolution exposed by the printer and driver
```

For high-resolution output, rasterize at the target resolution whenever possible. If only an existing bitmap can be enlarged, interpolation cannot recover details that were not retained during the original rendering.

### Implementation Risks and Verification

| Pitfall | Symptom | Verification |
|---|---|---|
| Do not apply pixel snapping | Thin table borders appear inconsistently | Pixel-snapping tests |
| Excessive AA on thin lines | Borders look gray | Use separate modes |
| Enlarge a low-resolution image | Export is blurry | Render at target DPI |
| Ignore `devicePixelRatio` | High-DPI display looks blurry or has incorrect dimensions | Distinguish CSS pixels from device pixels and size the drawing buffer according to DPR |

---

## 12.4 SVG Vector-Graphics Output {#ch-12-4}

> **Prerequisite:** [12.1](#ch-12-1) · [12.2](#ch-12-2)
> **Related:** [12.5 Bitmap Rendering](#ch-12-5) · [13.9 VS Code]({{ '/en/office-kernel/part12-edit-product.html#ch-13-9' | relative_url }})

### Engineering Problem

SVG is suitable for browser previews and delivery of vector files. It is scalable and can be parsed directly by browsers. Whether it is suitable as an intermediate representation also depends on document-object types, font handling and compatibility requirements of the target application.

### Three Decisions

| Decision | Choice | Rationale |
|---|---|---|
| Text or paths | Preserve text where possible; convert glyphs to paths when necessary | Text retains character semantics and supports search. Paths reduce dependence on target-environment fonts but lose text semantics. |
| Pagination | One `<svg>` per page, or one `page-N.svg` file | Supports lazy loading |
| Images | Inline base64 or external references | Use base64 for single-file delivery |

### Shared Components with Canvas

The `display` package provides the conversion from layout objects to drawing instructions. SVG and Canvas backends can reuse this instruction-generation process, then perform format encoding or device drawing separately. Shared conversion logic reduces differences in how the two backends interpret document structure, but cannot eliminate output differences caused by fonts, anti-aliasing and device-pixel mapping.

### Implementation Risks and Verification

| Pitfall | Symptom | Verification |
|---|---|---|
| Implement SVG and Canvas independently | The two outputs look different | Share the translation layer |
| Font is unavailable in the target environment | Text is garbled on another machine | Specify a `font-family` fallback chain and optionally convert to paths |
| One enormous SVG per document | Large documents become unresponsive | Paginate and lazy-load |

---

## 12.5 Bitmap Rendering and Pixel Processing {#ch-12-5}

> **Prerequisite:** [12.3](#ch-12-3)
> **Related:** [12.8 Printing and Output Control](#ch-12-8)

![Figure 12-5]({{ '/en/office-kernel/assets/shot-12-5-rendered-page.png' | relative_url }})

*Figure 12-5. A real page rendered by the same pipeline: heading hierarchy, bold and italic text, inline code, hanging list indentation, blockquote indentation, monospaced code blocks and three-line tables.*

### Engineering Problem

The bitmap backend is commonly used for long-image export (“AllInOne”) and thumbnail generation.

### Long-Image Export

```
1. Stack all pages vertically into one image:
   retain page width; height = page count × page height.

2. The maximum Canvas dimensions are constrained by the browser,
   device and graphics implementation. Limits vary across environments.

3. If the limit is exceeded, split the output into multiple images
   or reduce DPI.
```

When Canvas dimensions exceed implementation limits, creation may fail, drawing may behave abnormally or the export may be blank. The exact behavior varies by browser and device. The target environment's supported dimensions should therefore be detected, with tiling or reduced output dimensions used when the limit is exceeded.

### Thumbnails

Thumbnails can use a lower output resolution to reduce rasterization cost. Whether anti-aliasing should be disabled depends on zoom and graphic content. If a thumbnail must accurately reflect page breaks and object positions, it should still use the same layout results as formal output.

### Transparency, Blending and Color Spaces

Pixel compositing depends not only on color values but also on the alpha representation and color space. If an internal buffer uses premultiplied alpha, its color channels have already been multiplied by alpha. When it is combined with a non-premultiplied image, conversion must occur at a clearly defined boundary; otherwise, translucent edges may develop dark or bright fringes. Blending must also specify the color space in which it occurs. Encoded sRGB values must not be treated as equivalent to linear-light intensities.

PDF, SVG, Canvas and print devices do not provide identical support for color spaces, transparency groups and blend modes. Each output backend should define its policies for transparency flattening, color profiles and unsupported blend modes. Regression samples should include translucent overlays, soft masks and different background colors.

### Implementation Risks and Verification

| Pitfall | Symptom | Verification |
|---|---|---|
| Do not split an excessively tall image | Output is entirely black or blank | Detect maximum height |
| Skip layout when generating thumbnails | Page positions are wrong | Still run layout |
| Scale an already-rendered bitmap directly | Image becomes blurry | Render at the target dimensions |

---

## 12.6 PDF Generation and Object Serialization {#ch-12-6}

> **Prerequisite:** [6.1 PDF Objects]({{ '/en/office-kernel/part05-pdf.html#ch-6-1' | relative_url }}) · [12.2](#ch-12-2)
> **Related:** [6.6 Incremental Updates and Signatures]({{ '/en/office-kernel/part05-pdf.html#ch-6-6' | relative_url }}) · [4.9 Write-Back]({{ '/en/office-kernel/part03-ooxml.html#ch-4-9' | relative_url }})

### Engineering Problem

PDF export involves several stages, including object organization, cross-reference generation, font handling, text positioning and image encoding. Each stage has independent data constraints. An error in any one of them may affect file readability or output fidelity.

### Object Graph and xref

```
1. Allocate object numbers (1..N); the root object is /Catalog.
2. For each page: create the /Pages tree and the page's /Contents stream.
3. Fonts: organize /Font objects by font resource and glyph usage;
   embed full fonts or subsets as required.
4. Images: organize reusable Image XObjects by image data, color space and decoding parameters; page content streams reference them by resource name.
5. Write the xref table; offsets must be exact.
6. Write the trailer and startxref.
```

Object offsets recorded in xref must match their actual byte positions in the final file. Otherwise, readers may not be able to locate objects correctly. The implementation should record the actual byte offset as each object is written, then use those offsets to generate xref. It may write to a buffer first or use a streaming strategy that maintains offsets accurately.

### Font Subsetting

```
1. Collect the characters and corresponding glyphs actually used.
2. Organize font resources by font and encoding scheme; generate subsets
   where applicable.
3. Write the corresponding font objects according to font type and encoding,
   such as /Type0, /CIDFontType2 and the required mappings.
4. Write /ToUnicode where applicable to provide character-code-to-Unicode
   mappings.
```

A missing or incorrect `/ToUnicode` mapping may cause text extraction, search or copying to produce incorrect results. However, text extraction also depends on font encoding, character mappings, text operations in the content stream and reader implementation. The presence or absence of `/ToUnicode` alone is not sufficient to determine whether text extraction will work.

### Text Positioning

PDF page content streams primarily record drawing operations. They do not directly express paragraph structures in the same way as word-processing formats such as Word. Text is generally positioned and drawn through text objects, font settings, text matrices and text-showing operations. For example:

```
Text may use operators such as BT, Tf, Tm and Tj to set text state,
position text and output characters. The exact instruction sequence
depends on font encoding, spacing adjustments and text direction.
```

For text whose positions have already been determined by the upstream layout engine, positioning information can be emitted per run or smaller segment. A `TJ` array can express character-spacing adjustments, but it cannot replace complete complex-text shaping and bidirectional layout. The output strategy must remain consistent with the upstream glyph sequence and positioning results.

### Full Rewrite vs. Incremental Update

| Method | Use |
|---|---|
| **Full rewrite** | Export a new PDF from an Office document |
| **Incremental update** | Modify an existing PDF, such as removing a watermark, filling a form or adding a signature |

PDF incremental updates generally retain data from previous revisions and append new objects, xref information and a trailer to the end of the file; see [6.6]({{ '/en/office-kernel/part05-pdf.html#ch-6-6' | relative_url }}). A digital signature uses `/ByteRange` to specify the bytes it covers. Whether later appended content affects signature validity also depends on the signature's coverage, document permissions and validation policy.

### Implementation Risks and Verification

| Pitfall | Symptom | Verification |
|---|---|---|
| Calculate xref offsets incorrectly | The entire file cannot be opened | Buffer first, then write |
| Character mapping is missing or incorrect | Text extraction, search or copying fails | Build mappings according to font encoding and character set |
| Font resources are excessively large | File size increases | Use font subsets when licensing and compatibility permit |
| Use `TJ` to simulate all layout | Positioning is not precise enough | Position each run |

---

## 12.7 HTML/Canvas Rendering and Front-End Interaction {#ch-12-7}

> **Prerequisite:** [9.2 HTML Structure and Parsing]({{ '/en/office-kernel/part08-lightweight-text.html#ch-9-2' | relative_url }}) · [10.7 Index Spaces]({{ '/en/office-kernel/part09-model.html#ch-10-7' | relative_url }})
> **Related:** [13.3 Front-End Kernel]({{ '/en/office-kernel/part12-edit-product.html#ch-13-3' | relative_url }}) · [13.4 Hit Testing]({{ '/en/office-kernel/part12-edit-product.html#ch-13-4' | relative_url }})

![Figure 12-7]({{ '/en/office-kernel/assets/fig-12-7-canvas-hybrid.svg' | relative_url }})

*Figure 12-7. Canvas-first, DOM-assisted rendering: document text and graphics are drawn on Canvas, while a hidden textarea handles input-method interaction. Both use the same coordinate system.*

### Engineering Problem

Two common rendering approaches for browser-based document interfaces are DOM and Canvas. They differ in text semantics, interaction capabilities and drawing control:

| Approach | Advantages | Disadvantages |
|---|---|---|
| **DOM rendering** | Retains text semantics and supports native selection, caret, accessibility and input-method mechanisms | Complex layout and pagination for large documents may increase implementation cost |
| **Canvas rendering** | Provides drawing control and supports custom pagination and visual effects | Text selection, caret, hit testing and input-method coordination require additional implementation |

The front end in this repository combines Canvas with a DOM overlay. Document content is drawn primarily on Canvas. Input events are received by a hidden `textarea` to connect to the input method editor (IME). The application draws the caret and selection according to layout results.

### Four Additional Tasks for the Canvas Approach

```
1. Hit testing:
   coordinates → semantic offset, using the mapping in Section 10.7

2. Caret drawing:
   blinking timer + position obtained from hit testing

3. Selection drawing:
   multiple rectangles, including selections across lines and pages

4. IME support:
   position the textarea at the caret, or the candidate window may
   appear in the upper-left corner.
```

If the hidden `textarea` is not positioned at the current editing location, some input methods may not place the candidate window correctly. The input control's position must therefore be updated from the caret's page coordinates, with page scrolling and viewport transformations taken into account.

### Two Sources of Scrolling

Scrolling may originate from:

1. **Application code:** `scrollTop = x`, `scrollTo` or `scrollIntoView`.
2. **Native browser behavior:** automatic scrolling when an element receives focus, or scroll anchoring.

`focus({ preventScroll: true })` prevents browser scrolling triggered by the focus operation. It does not prevent application code from calling `scroll()`, `scrollTo()` or changing `scrollTop`.

The diagnostic method is described in the instrumentation criteria in [14.2]({{ '/en/office-kernel/part13-methodology.html#ch-14-2' | relative_url }}).

### Implementation Risks and Verification

| Pitfall | Symptom | Verification |
|---|---|---|
| Do not position the textarea in Canvas mode | IME candidate window drifts | Position it with the caret |
| Check only `preventScroll` | Caret jumps to another page | Inspect application-controlled scrolling |
| Calculate caret position independently | Caret does not align with text | Use the layout run rectangle |
| Do not fully redraw invalidated regions | Ghosting remains | Dirty regions and layers |

---

## 12.8 Document Printing and Output Control {#ch-12-8}

> **Prerequisite:** [12.6](#ch-12-6) · [11.8 Pagination]({{ '/en/office-kernel/part10-layout.html#ch-11-8' | relative_url }})
> **Related:** [13.10 Build and Release]({{ '/en/office-kernel/part12-edit-product.html#ch-13-10' | relative_url }})

### Engineering Problem

Print output must satisfy constraints involving paper size, physical units, resolution and printer capabilities. These requirements differ from those of screen display:

| Difference | Impact |
|---|---|
| Output resolution is generally higher than screen resolution | Rasterization of thin lines and small text depends on device resolution |
| No scrolling; the whole page is output at once | A complete page must be available |
| Paper size and margins are hard constraints | Layout must use physical dimensions |
| Color processing | Must account for the print driver, device color space and grayscale settings |
| **No interaction** | Headers, footers and page numbers must already be calculated |

### Practical Considerations

```
1. Determine rasterization resolution from the printer and output target.
2. Use explicit physical units for margins and other dimensions,
   such as conversion between mm and pt.
3. Check contrast after light shading, thin lines and grayscale conversion.
4. Reuse the layout results used for screen display where possible,
   and verify pagination and clipping for the print medium.
```

If the print path uses a separate simplified layout implementation, line breaks, pagination and object positions may differ from the screen preview. A more reliable approach is to reuse the same layout results or layout rules, then verify font substitution, printable area and pagination on different output devices.

### Implementation Risks and Verification

| Pitfall | Symptom | Verification |
|---|---|---|
| Use simplified layout for printing | Print differs from screen | Share layout |
| Enlarge low-DPI output | Blurry result | Render at printer DPI |
| Do not account for light-shading borders | Boundaries disappear after printing | Check contrast |
| Use screen dimensions for page margins | Content is clipped | Use physical dimensions |

---

## 12.9 Coordinate Spaces, Transform Chains and Clipping State {#ch-12-9}

Document rendering commonly involves document-logical, page, viewport, device and bitmap-pixel coordinates. Each space has a distinct responsibility: layout results describe document geometry, viewport transforms position pages in a window, and device transforms map logical dimensions to an output device. Implicitly mixing these spaces across modules often causes text, selections, hit regions and exported images to become misaligned.

### Coordinate Spaces and Transform Direction

Each coordinate space should define its unit, origin, axis direction and transform direction. A common mapping is:

```text
Document-logical coordinates
  → Page coordinates
  → Viewport coordinates
  → Device coordinates
  → Pixel coordinates
```

An implementation may combine some of these spaces, but every interface must identify the coordinate space of its inputs and outputs. A two-dimensional affine transform can be represented by a homogeneous matrix:

```text
| x' |   | a c e | | x |
| y' | = | b d f | | y |
|  1 |   | 0 0 1 | | 1 |
```

The order of matrix multiplication depends on the vector convention and library API. The implementation documentation must state whether row or column vectors are used and how composed transforms are applied. Translation, scaling, rotation and device-DPI conversion should belong to one traceable transform chain.

### Forward Drawing and Reverse Hit Testing

Drawing normally maps coordinates from logical space toward device space. Hit testing must map device input coordinates in the opposite direction, back to layout or semantic space. Reverse mapping requires an invertible transform. If a scale is zero or the matrix is singular, the operation must return an explicit non-invertible status rather than use an unreliable inverse.

A shared coordinate service should provide forward transforms, inverse transforms and visible-region calculations. Carets, selections, annotation anchors and object handles should reuse the same transform definitions instead of maintaining separate approximations.

### Clipping and Graphics State

A clipping region must identify its coordinate space and lifetime. Page clipping, viewport clipping and object-local clipping are different concepts. Nested clipping generally intersects successive regions and must be pushed and restored together with graphics state. APIs such as Canvas `save()` / `restore()` and PDF `q` / `Q` can delimit state scopes, but backend state models are not identical. If a drawing operation changes transforms, opacity, blend mode or clipping, it must restore that state at the operation boundary to prevent state leakage into subsequent instructions.

Off-screen cache keys should also include the clipping range, transform scale, color space, opacity/blend state and device-pixel ratio when these affect the result. If cached pixels use premultiplied alpha, the pixel format must also be part of the cache contract. An object ID alone is not sufficient to reuse rendered output across different zoom levels or output devices.

### Verification

- Test forward-and-inverse coordinate round trips for translation, scaling, rotation and combinations;
- Verify screen and export resolution conversions: pt to CSS px uses 96/72, while pt to target-DPI pixels uses DPI/72;
- Cover fractional scaling, different DPIs, page rotation and scroll offsets;
- Verify nested clipping intersections, state restoration and boundary pixels;
- Use the same transform parameters for selection rectangles, text baselines and hit points;
- Verify explicit failure behavior for singular matrices, empty clipping regions and excessively large coordinates.

## Chapter Summary

1. **The Display List isolates layout calculation from specific output backends.** Instructions must define geometric units, coordinate systems and transformations explicitly.
2. Converting glyphs to paths loses text semantics. Prefer an available real font weight and decide whether to convert glyphs to paths according to the target environment.
3. Rasterization must account for anti-aliasing, pixel snapping and target-device resolution. Enlarging an existing bitmap cannot recover missing detail.
4. PDF output must maintain correct object offsets and cross-references. Font encoding and Unicode mappings should be generated as required; font subsetting must consider licensing and compatibility.
5. A Canvas-based document interface must implement hit testing, caret and selection drawing, and coordinate the hidden input control with the IME candidate window.
6. Printing should reuse the layout rules or results used by screen preview whenever possible, and verify pagination, clipping and color output for the target printer.

7. Coordinate spaces must define their units, origins and transform directions. Drawing, hit testing, selections and clipping must use a consistent transform chain, with graphics state restored at operation boundaries.

The next chapter moves into editing and product engineering: [Chapter 13 — Document Editing System Design and Implementation]({{ '/en/office-kernel/part12-edit-product.html' | relative_url }}).
