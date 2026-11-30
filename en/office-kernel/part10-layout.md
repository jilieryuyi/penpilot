---
title: "Chapter 11 — Document Layout Engine Design and Implementation"
sub: "11"
vol: "Volume III · Unified Models, Layout and Rendering"
vol_short: "Volume III · Models and Layout"
order: 10
book: true
lang: en
date: "2026-11-28"
desc: "Covers font metrics, text line breaking, inline layout, paragraph and table layout, floating objects, pagination, sections and incremental reflow."
tags: ["Office", "Document Engine", "Layout"]
nav_prev: "/en/office-kernel/part09-model.html"
nav_prev_title: "Chapter 10 — Unified Document Model Design and Implementation"
nav_next: "/en/office-kernel/part11-render.html"
nav_next_title: "Chapter 12 — Document Graphics Rendering and Output Backends"
level: "Advanced"
prereq: "Chapter 10"
goals:
  - "Understand the principal stages of layout processing, their data dependencies and caching strategies"
  - "Understand font metrics and text line-breaking algorithms, including Chinese line-breaking rules, mixed CJK/Latin text and long-text handling"
  - "Understand the dependencies involved in table layout, floating objects, pagination, sections and incremental reflow"
---

# Chapter 11 — Document Layout Engine Design and Implementation

> **Concept reference:** The relationship between font metrics and line breaking is introduced in [Core Concept 3: Font Metrics and Text Line-Breaking]({{ '/en/office-kernel/mental-models.html#mm-3' | relative_url }}). Many layout failures originate in inconsistent measurement conventions: a difference of 1.7 pt in one space can be enough to move a word to the next line. See [Case 1: A Half-Character Width Overlaps an Icon]({{ '/en/office-kernel/postmortems.html#pm-1' | relative_url }}).

The layout system calculates the geometric positions of text and objects from document semantics, font information and page parameters. It is a central stage in document presentation. Its implementation involves font metrics, text line breaking, inline positioning, paragraph and table layout, floating-object wrapping, pagination, sections, columns, headers and footers.

This chapter follows the layout-processing sequence. It discusses font metrics, line breaking, inline layout, paragraph layout, table layout, floating objects, pagination and sections, columns, and headers and footers. Later sections introduce incremental layout, layout mechanisms for grid- and canvas-based documents, and performance evaluation.

---

## 11.1 Layout Pipeline and Overall Architecture {#ch-11-1}

> **Prerequisite:** [10.1 Layered Sources of Truth]({{ '/en/office-kernel/part09-model.html#ch-10-1' | relative_url }}) · [10.4 Measurement Units]({{ '/en/office-kernel/part09-model.html#ch-10-4' | relative_url }})
> **Related:** [12.1 Display Lists and Drawing Instructions]({{ '/en/office-kernel/part11-render.html#ch-12-1' | relative_url }}) · [11.11 Incremental Layout](#ch-11-11)

![Figure 11-1]({{ '/en/office-kernel/assets/fig-11-1-five-stages.svg' | relative_url }})

*Figure 11-1. Five stages of layout processing and their caching characteristics. Each stage has different input dependencies and invalidation conditions.*

### Engineering Problem

The layout pipeline can be divided into several relatively independent stages. Defining the inputs, outputs and dependencies of each stage makes it possible to determine the scope of recalculation from the extent of a document modification and avoid unnecessary repeated computation.

### Five Stages

```
1. Font-metric extraction:
   font + size → metrics (globally cacheable; very high hit rate)

2. Line breaking:
   paragraph text + width → lines
   (each line: character range + width)

3. Inline positioning:
   positions of runs within each line, including ruby and bidi

4. Block layout:
   paragraphs, tables and floating objects → rectangles on pages

5. Pagination:
   split lines/tables across pages; place headers, footers and page numbers
```

In this repository, the relevant implementation is primarily in `docx/layout_*.go`. Layout-result data structures are defined in `display/types.go`.

### Output: Structured Page Geometry

The output of layout is not an image. It is a set of **structured boxes**:

```go
type Page struct {
    Index  int
    Rect   Rect
    Lines  []Line
    Boxes  []Box     // images, tables and floating objects
    Header, Footer []Line
}
type Line struct {
    Rect     Rect
    Runs     []LineRun   // each has a semantic address, rectangle and baseline
    Baseline float64
}
```

Every `LineRun` is associated with a semantic address; see [10.7]({{ '/en/office-kernel/part09-model.html#ch-10-7' | relative_url }}). This allows hit testing and selection drawing to locate the corresponding document content directly.

### Implementation Risks and Verification

| Pitfall | Symptom | Verification |
|---|---|---|
| Calculate everything in one stage | Changing one character reflows the entire document | Separate stages and cache results |
| Store only pixels | Carets and selections cannot be drawn | Store structured boxes |
| Omit semantic addresses | Hit testing must infer them in reverse | Attach an address to every run |

---

## 11.2 Font Metrics and Text-Size Calculation {#ch-11-2}

> **Prerequisite:** [3.6 Font Containers]({{ '/en/office-kernel/part02-foundation.html#ch-3-6' | relative_url }})
> **Related:** [11.3 Text Line Breaking]({{ '/en/office-kernel/part10-layout.html#ch-11-3' | relative_url }}) · [12.2 Glyphs]({{ '/en/office-kernel/part11-render.html#ch-12-2' | relative_url }})

### Engineering Problem

Layout calculation requires several types of metrics extracted from font files:

1. **Advance width** for each character or glyph.
2. **Ascent / descent / lineGap**, used to calculate line-box height.
3. **Kerning**, which adjusts spacing between glyph pairs; whether it is applied depends on the layout implementation and font characteristics.

### Cache Design

```
key   = (fontFile, sizeScaled)
value = { advanceTable, ascent, descent, lineGap }
```

The corresponding implementation in this repository is under `docx/glyphcache/`. The cache design considers the following:

- **Use an integer size in 1/100 pt as the key**, avoiding floating-point cache keys.
- **Separate metrics from glyph data:** obtain the metrics needed for layout first and load glyph data on demand.
- **Record the font-fallback chain:** for example, `"SimSun" → SimSun → fallback`. Otherwise, it is difficult to trace which font a text segment ultimately uses and why fallback occurred.

### Divergent Metrics in Chinese Fonts

A single font file may contain different values in these tables:

```
hhea.ascent / hhea.descent
    ← used for line height

OS/2.sTypoAscender / Descender
    ← used for typographic line height by some implementations

OS/2.usWinAscent / usWinDescent
    ← used by Windows GDI
```

The three metric sets may differ. If an implementation mixes ascent and descent values from different sources, line-box height may develop a systematic offset. This often affects multiple lines and can be mistaken for an abnormal paragraph line-spacing setting.

The repository selects a metric policy that matches the behavior of the target reference software and fixes that behavior through tests in `metric_*_test.go`.

### Three Special Cases in Character Width

| Case | Handling |
|---|---|
| Mixed full-width and half-width text | Use advance metrics supplied by the font; do not assume every character is exactly `1em` or `0.5em`. |
| **Leading spaces** | Some text-processing pipelines may discard leading spaces. Layout must preserve them according to document semantics and include their widths in the calculation; see `ce_space_advance_test.go`. |
| Surrogate pairs (emoji) | A Unicode surrogate pair consists of two UTF-16 code units. Display width must be based on the actual glyph and its metrics, not on each code unit independently. |

### Implementation Risks and Verification

| Pitfall | Symptom | Verification |
|---|---|---|
| Mix the three metric sets | Systematic line-spacing differences | Select one policy and test it |
| Use floating-point size as a cache key | Very low cache-hit rate | Use an integer key |
| Estimate all character widths from em size | Width errors in mixed Chinese/Latin text | Use the font's glyph-metric table |
| Discard leading spaces | First-line indentation is short by one space | Preserve them |

### Engineering Analysis: Context-Sensitive Handling of Space Width

The U+0020 space requires different width rules depending on its textual context:

| Measurement | Value at 10.5 pt | Use |
|---|---:|---|
| Actual advance from the font's `hmtx` table | About 3.55 pt | Word spacing, such as the space in “2000 and” |
| Half-em balancing | 5.25 pt | **Alignment padding** spaces adjacent to Chinese characters or numbers |

A test comment in `docx/layout_balancesbcs_digit_space_test.go` records the corresponding sample and measurements:

```go
// Measured in GPS 侦查法制之研究.doc, page 13:
// in the phrase following "315", the space is 3.55 pt in WPS (= hmtx),
// and the following character is tightly adjacent. If the space is
// expanded to 1/2 em, the line gains about 5 pt and the final character
// "然" moves to the next line, unlike WPS.
```

A difference of about 1.7 pt in one space can accumulate to approximately 5 pt across a line, changing the line break at the end. Font-metric errors therefore affect not only local alignment but potentially pagination as well.

#### Effects of Another Space-Classification Error

`docx/layout_005_contact_pad_spaces_test.go` records the opposite extreme. The document aligns several information fields using text and consecutive spaces, while icons use absolute positioning:

```
Location  57.90 + 13.30 = 71.20
Phone    169.50 + 10.80 = 180.30
Email    276.90 + 13.30 = 290.20
```

```go
// The text lands to the right of the icons only when every padding space
// is balanced to 1/2 em. If cross-run lookahead (added to fix Latin word
// spacing in GPS Abstract) also classifies consecutive padding spaces
// as hmtx, the phone number shifts left by about 26 pt and the email
// address by about 43 pt, placing both underneath their icons.
// This matches the user's screenshot.
```

This case shows that correcting space width for one document may affect other documents that use a different layout technique. To distinguish word spaces from padding spaces, the implementation must consider characters in adjacent runs. Incomplete classification conditions may shift field positions and cause text to overlap icons.

The final implementation combines two predicates:

```go
balanceSBCSAppliesToSpace(prev rune, hasPrev bool, rest string, ps *paraStyle) bool
balanceSBCSAppliesToSpaceLook(prev rune, hasPrev bool, rest string, across rune, hasAcross bool, ps *paraStyle) bool
```

The `Look` version adds the `across` and `hasAcross` parameters. When a space is in a separate run, the current run cannot provide the following character. The caller therefore supplies the first character of the next run and a flag indicating whether it is valid. When `hasAcross == false`, the function retains the original decision logic.

Three implementation requirements follow:

1. **Font metrics must be evaluated against the target compatibility behavior.** If the reference application handles a particular space differently from the `hmtx` value, a compatibility implementation must reproduce that behavior explicitly rather than treating one metric source as universally authoritative; see [14.1, Reference-Implementation Fidelity]({{ '/en/office-kernel/part13-methodology.html#ch-14-1' | relative_url }}).
2. **Cross-run context must be passed explicitly.** The layout engine should not rely on implicit access to a later run that has not yet been processed. Required lookahead information should be supplied by the caller.
3. **Regression tests must cover opposite cases.** Verify both that word spaces are not expanded improperly and that consecutive alignment spaces are not narrowed incorrectly.

---

## 11.3 Text Line Breaking and Wrapping Algorithms {#ch-11-3}

> **Prerequisite:** [11.2](#ch-11-2) · [Lessons from 9.3 Markdown Parsing]({{ '/en/office-kernel/part08-lightweight-text.html#ch-9-3' | relative_url }})
> **Related:** [11.5 Paragraph Layout](#ch-11-5) · [14.1 Fidelity]({{ '/en/office-kernel/part13-methodology.html#ch-14-1' | relative_url }})

![Figure 11-3]({{ '/en/office-kernel/assets/shot-11-3-breaklines.png' | relative_url }})

*Figure 11-3. Actual output from the engine, without secondary re-typesetting: Chinese line breaking, punctuation restrictions, mixed CJK/Latin text and unbroken Western words.*

### Engineering Problem

Line breaking divides text into lines subject to an available-width constraint. Western text is generally wrapped at break opportunities such as spaces and hyphens. Chinese text permits breaks at more character boundaries, but must still follow punctuation restrictions and other line-breaking constraints.

### Three Rule Layers

| Layer | Rules |
|---|---|
| **Basic break opportunities** | Spaces, hyphens, zero-width spaces and boundaries between CJK characters |
| **Prohibited breaks** | A line must not begin with punctuation such as `，。、；：？！）》」』`; it must not end with opening punctuation such as `（《「『`. |
| **Hanging punctuation** | Punctuation may extend slightly beyond the right boundary. |

The repository's `docx/docs/` contains a requirements document for punctuation restrictions. The relevant rules involve the Unicode Line Breaking Algorithm (UAX #14) and constraints specific to the target document format.

### Algorithm

```
Greedy line breaking:
  for each candidate break point p, from left to right:
      if width(start..p) > available width:
          break at the last **legal** break point before p
          if no legal break point exists:
              force a break (overflow)
```

The algorithm selects the last legal break point before the position where the line exceeds its available width. Candidate points are filtered by punctuation restrictions. If no legal point remains, the implementation must apply its defined overflow or forced-break policy.

### Algorithm Selection and Complexity Boundaries

Greedy line breaking is not optimal for every document layout. It prioritizes local line-width constraints and is usually inexpensive, but may produce uneven spacing between lines. For more balanced paragraphs, a system may use dynamic programming or a global line-breaking method such as Knuth–Plass.

| Method | Optimization objective | Typical complexity | Conditions and limitations |
|---|---|---|---|
| Greedy line breaking | Fit as much content as possible on the current line | Usually O(n) when candidate points and prefix widths are precomputed | Fast and simple; does not optimize spacing across the paragraph |
| Simplified dynamic programming | Minimize the sum of line looseness costs | Naive implementation with m candidate break points is O(m²) | Controls paragraph-wide appearance; requires a cost function and infeasible-break rules |
| Knuth–Plass | Minimize paragraph-wide line-breaking demerits | Naive candidate-state search can be O(m²) in the worst case; active-node pruning can reduce practical search | Suitable for high-quality typesetting; more complex, with break classes, glue flexibility and penalties |

Here, n is the number of text-processing units and m is the number of legal candidate break points. Complexity depends on whether width queries are O(1), how sparse candidate points are and whether pruning is used. A complexity figure should not be presented as universal without these assumptions.

A simplified dynamic program can treat each legal break point as a graph state. If the text between break points i and j fits within the line width, a candidate edge is created and assigned a line-looseness cost:

~~~text
cost[j] = min(cost[i] + line_demerit(i, j))
           i < j and width(i, j) <= line_width
~~~

Prefix sums of glyph advances can avoid repeatedly calculating interval widths. This addresses width-query cost, but does not by itself solve shaping context, ligatures across candidate breaks, punctuation restrictions or paragraph-level constraints. Once a break is selected, the shaping result should still be verified against the final line boundaries.

The Knuth–Plass method organizes break points into different classes and calculates paragraph demerits using line looseness, visual state across consecutive lines and explicit penalties. It is not simply equivalent to running an independent shortest-path calculation for each line: the state of one line can affect the cost of later lines. The algorithm therefore retains relevant line fitness or state information. An implementation should make explicit which constraints are part of the state and which contribute only to edge costs.

**Engineering choices should reflect target quality, document size and latency budget.** Interactive editing may use greedy line breaking for low latency and apply a higher-quality paragraph algorithm during printing or export. Different strategies may also be used for headings, short paragraphs and complex layout regions. If the system implements only greedy line breaking, its quality boundary should be stated accurately; it should not be described as globally optimal.

### Dependency Between Line Breaking and Shaping

Unicode UAX #14 supplies candidate line-break opportunities; the paragraph layout algorithm selects break points from those candidates; font shaping provides glyph sequences and metrics. These mechanisms cooperate rather than replace one another.

For context-sensitive scripts, a candidate line boundary may change glyph joining around adjacent characters. An implementation may first use shaping metrics to estimate candidate line widths, then reshape the final line fragments after selecting breaks. If the resulting width changes beyond a defined tolerance, the break may need to be reconsidered. Such an iterative strategy should define a maximum iteration count and a convergence criterion so that unusual fonts or text sequences cannot cause an unbounded layout loop.

### Hanging Punctuation and `fitprefix`

When a line is “almost able to fit” the next character, two approaches are available:

1. **Hanging punctuation:** allow punctuation at the end of the line to extend beyond the boundary.
2. **Compression:** treat the punctuation width as zero and use `fitprefix` with binary search to find the maximum number of characters that can fit.

`fitprefix` uses binary search to determine the longest prefix that fits. This requires the measured width of candidate prefixes to be monotonic. If the width is recalculated from scratch for every candidate prefix, long paragraphs may incur substantial repeated computation.

### Implementation Risks and Verification

| Pitfall | Symptom | Verification |
|---|---|---|
| Do not apply punctuation restrictions | A line begins with a comma | Prohibition table |
| Break only at spaces | A long Chinese paragraph never wraps | Allow CJK character boundaries |
| Scan `fitprefix` linearly | Layout of large documents becomes too slow | Binary search |
| Do not handle long Western words | Text extends beyond the line box | Apply the product's forced-break or hyphenation policy |

---

## 11.4 Inline Element Layout {#ch-11-4}

> **Prerequisite:** [11.3](#ch-11-3)
> **Related:** [12.2 Glyphs]({{ '/en/office-kernel/part11-render.html#ch-12-2' | relative_url }}) · [11.5 Paragraph Layout](#ch-11-5)

### Engineering Problem

Inline layout must handle more than ordinary text. It also needs to account for the following elements and typographic features:

| Element | Layout challenge |
|---|---|
| **Ruby (phonetic annotations)** | Both the base text and annotation occupy vertical space; their horizontal alignment must be calculated. |
| **Bidi (bidirectional text)** | Resolve embedding levels and directions using the Unicode Bidirectional Algorithm, then reorder the display sequence by those levels; handle mixed Arabic, Hebrew, numeric and Western text. |
| **Superscripts and subscripts** | Baseline offset plus font-size scaling; simply reducing the font size is insufficient. |
| **Inline images** | Align to the baseline; image height affects line height. |
| **Tab stops** | Support multiple types: left, right, center and decimal alignment. |

### What Determines Line Height?

Line-box height must account for the ascent, descent and line gap of each inline run, together with the effects of ruby, superscripts, subscripts and inline images on the upper and lower boundaries.

An inline image has its own dimensions and baseline-alignment parameters and may enlarge the line box. If line-height calculation considers only text metrics, the image may extend beyond the line box or overlap an adjacent line.

### Implementation Risks and Verification

| Pitfall | Symptom | Verification |
|---|---|---|
| Calculate line height from text only | Image overflows | Take the maximum |
| Do not include ruby height | Annotation is clipped | Include both upper and lower extents |
| Reverse an entire bidi paragraph | Numbers and nested directional segments appear in the wrong order | Resolve levels and perform visual reordering under UAX #9 while preserving logical-text mappings for shaping |
| Reduce only the font size for superscripts/subscripts | Position is incorrect | Apply baseline offset |

---

## 11.5 Paragraph Layout and Line-Box Calculation {#ch-11-5}

> **Prerequisite:** [11.3](#ch-11-3) · [11.4](#ch-11-4) · [4.3 Styles]({{ '/en/office-kernel/part03-ooxml.html#ch-4-3' | relative_url }})
> **Related:** [10.5 Styles]({{ '/en/office-kernel/part09-model.html#ch-10-5' | relative_url }}) · [10.6 Numbering]({{ '/en/office-kernel/part09-model.html#ch-10-6' | relative_url }})

### Engineering Problem

Paragraph layout is primarily affected by indentation, line spacing and alignment. These properties have different value types and calculation rules and must be handled separately.

### Three Groups of Three

**1. Three indentation forms**

| Type | Effect |
|---|---|
| Left/right indentation | Indents the entire paragraph |
| **First-line indentation** | Indents the first line further |
| **Hanging indentation** | Indents subsequent lines more than the first line |

`firstLine` and `hanging` represent different indentation modes. If both are present, they must be resolved according to the OOXML definitions and applicable precedence. The current implementation gives `hanging` priority. Incorrect resolution can confuse first-line and hanging indentation.

**An explicit `indent == 0` must override an inherited nonzero value**; see `penpilot-docx-indent-zero.md`. Explicitly setting a value to zero is different from leaving it unset, and the parser must preserve that distinction.

**2. Three line-spacing modes**

| Type | Calculation |
|---|---|
| Automatic (`lineRule=auto` or omitted) | `line` is measured in 1/240ths of a single line; for example, `240` means 1.0 and `276` means 1.15 |
| Minimum (`atLeast`) | `line` is measured in twips (1/20 pt); use the greater of the content-required height and the specified value |
| Exact (`exact`) | `line` is measured in twips (1/20 pt); use the specified line height exactly, even if taller content must be clipped |

Exact line spacing (`exact`) may be smaller than the height required by the content. WordprocessingML positions the content within the specified line height, and oversized content may be clipped from the top. By contrast, `atLeast` permits the line height to expand to fit the content. Both rules must be tested separately for compatibility with the target application.

**3. Five alignment modes:** left, center, right, justified and distributed.

For justified alignment, the final line is handled separately and is not stretched. Chinese punctuation compression also requires separate treatment.

### Document Grid

Chinese documents may use `docGrid` to define a document grid, such as the number of lines per page and characters per line. When a document grid is enabled, line positions may be constrained by grid parameters and cannot be calculated from paragraph line spacing alone. Ignoring this setting can produce line spacing or baseline positions that differ from the reference application; see `penpilot-docx-nogrid-halflead.md`.

### Implementation Risks and Verification

| Pitfall | Symptom | Verification |
|---|---|---|
| Apply both `firstLine` and `hanging` | Indentation is doubled | Give `hanging` priority |
| Treat `indent=0` as unset | Inherited indentation cannot be cleared | Preserve three states |
| Do not constrain fixed line spacing | Result differs from Word | Apply the specified clipping behavior |
| Ignore `docGrid` | Line spacing cannot be explained | Give the grid priority |
| Stretch the final justified line | Character spacing becomes excessive | Do not stretch the final line |

---

## 11.6 Table Layout Algorithms and Dimension Calculation {#ch-11-6}

> **Prerequisite:** [11.5](#ch-11-5) · [4.4 Block-Level Objects]({{ '/en/office-kernel/part03-ooxml.html#ch-4-4' | relative_url }})
> **Related:** [13.5 Spreadsheet Editing and Interaction]({{ '/en/office-kernel/part12-edit-product.html#ch-13-5' | relative_url }}) · [9.2 HTML Tables]({{ '/en/office-kernel/part08-lightweight-text.html#ch-9-2' | relative_url }})

### Engineering Problem

Table layout must coordinate column-width determination with the measurement of cell content. Column widths affect text wrapping, while the minimum and preferred widths of cell content affect the result of automatic layout.

### Two Modes

| Mode | Source of column widths |
|---|---|
| **fixed** (`tblLayout=fixed`) | Build the shared grid from `tblGrid` and determine final dimensions using preferred widths such as `tblW`, `gridCol` and cell `tcW`; cell content normally does not expand the table |
| **auto** | Calculate from content, then constrain by available width |

### Two-Pass Algorithm for Auto Layout

The following is a simplified implementation heuristic, not the complete OOXML algorithm for automatic table layout. A conforming implementation must also account for table width, the shared grid, preferred cell widths, percentage widths, `noWrap` and other constraints:

```
Pass 1:
  Estimate each column's minimum and preferred widths from cell content,
  break opportunities and width constraints.

Pass 2:
  Reconcile column widths within the available table width,
  prioritizing mandatory constraints and preferred widths.
  If the constraints cannot all be satisfied, apply and record
  the implementation's overflow or compression policy.
```

Vertical merging through `vMerge` affects row-height allocation. For a merged cell spanning multiple rows, the final height must be calculated from the content and constraints across the merged range. Row-height calculation should therefore establish base row heights first, then handle adjustments caused by cross-row merges. See `penpilot-docx-table-rowheight.md` and `penpilot-docx-vmerge-span-pagination.md`.

### Splitting Rows Across Pages

When a table spans pages:

```
1. Split rows at page boundaries.
2. Avoid splitting through an intermediate row of a vMerge region;
   a single merge must not be divided in half.
3. Repeat table headers (tblHeader) on the new page.
4. Redraw borders for split rows to avoid incomplete border segments.
```

Pagination must also check vertical-merge relationships and avoid page boundaries inside merged regions where they violate the implementation's constraints. The exact restrictions depend on the pagination policy for merged cells.

### Layout Inside Cells

A cell may contain multiple block-level objects, including paragraphs, lists and nested tables. Cell content should therefore reuse block-layout logic. The available width must account for cell margins and border occupancy.

### Implementation Risks and Verification

| Pitfall | Symptom | Verification |
|---|---|---|
| Calculate column widths in one pass | Column widths fluctuate | Use two passes |
| Split through the middle of a `vMerge` region | Merged cell is broken | Avoid merge boundaries |
| Remove repeated headers | Second page has no table header | Handle `tblHeader` |
| Fail to subtract cell borders/padding from cell width | Content overflows by a small amount | Subtract padding |

---

## 11.7 Floating-Object Positioning and Text Wrapping {#ch-11-7}

> **Prerequisite:** [11.6](#ch-11-6) · [4.4 Images]({{ '/en/office-kernel/part03-ooxml.html#ch-4-4' | relative_url }})
> **Related:** [12.1 Display Lists and Drawing Instructions]({{ '/en/office-kernel/part11-render.html#ch-12-1' | relative_url }})

### Engineering Problem

The position of a floating object is determined by its anchor, reference container and positioning offsets. Its wrapping region may also change the available width of surrounding text. Object positioning and text line breaking therefore often need to be coordinated.

### Six Wrapping Modes

| Mode | Behavior |
|---|---|
| `square` | Rectangular wrapping; text flows on the left and right |
| `tight` | Text follows the shape contour |
| `through` | Text can flow through the shape |
| `topAndBottom` | Text flows above and below, not on the sides |
| `wrapNone` | Does not cause text wrapping based on the object's position |
| `square` | Wrap around a rectangular boundary |
| `tight` | Wrap around the object's contour |
| `through` | Wrap around the contour, allowing text through its interior |
| `topAndBottom` | Text flows only above and below the object |

`behindDoc` and `inFrontOfDoc` control the object's stacking order relative to document text; they are not wrapping modes. Whether an object changes the available text area is determined by its wrapping element (`wrapNone`, `wrapSquare`, `wrapTight`, `wrapThrough` or `wrapTopAndBottom`). The `behindDoc` attribute alone does not establish that an object is excluded from wrapping.

### `distT/B/L/R` and Positioning

```
Horizontal reference:
  page / margin / column / character (character anchor)

Vertical reference:
  page / margin / paragraph / line
```

`relativeFrom="character"` and `relativeFrom="line"` bind positioning to a character or line. If the anchor line moves because of pagination, the floating object's position must also be updated. The layout process must therefore retain the relationship between the anchor and the final line position.

### Iteration Between Floating Objects and Text Layout

```
Initial stage:
  perform basic text layout from paragraph content

Object-positioning stage:
  calculate floating-object rectangles from anchors and reference containers

Re-layout when necessary:
  use the object's wrapping region to recalculate available text width
  and line-breaking results for affected text
```

In a `floatOnly` case—a paragraph containing a floating image but no ordinary text—the paragraph's occupied height may be determined by the floating object and its positioning rules. It cannot simply be calculated from text line height; see `penpilot-docx-floatonly-drops-inline-image.md`.

### Implementation Risks and Verification

| Pitfall | Symptom | Verification |
|---|---|---|
| Infer wrapping behavior from `behindDoc` alone | Text overlaps the object or available width is wrong | Parse stacking and wrapping properties separately |
| Calculate wrapping in one pass | Text overlaps the image | Use two passes |
| Ignore `dist*` | Text touches the image | Apply distances |
| Treat `floatOnly` as an empty paragraph | Image disappears | Derive height from the image |

---

## 11.8 Pagination Algorithms and Section Handling {#ch-11-8}

> **Prerequisite:** [11.5](#ch-11-5) · [11.6](#ch-11-6) · [11.7](#ch-11-7)
> **Related:** [11.9 Multi-Column Layout](#ch-11-9) · [11.10 Headers and Footers](#ch-11-10)

### Engineering Problem

In a flow layout, the page count is generally determined by the result of content layout. In a fixed-page layout, page boundaries and page count are defined by the source-document structure or page definitions. If a system supports both types, their pagination behavior should be encapsulated in different strategies.

### Flow Pagination

```
Lay out blocks in sequence and check whether each new block exceeds
the available page height.

  If it exceeds the height:
    if the block can be split:
      put the first part on the current page and the remainder on the next.
    if it cannot be split:
      move the entire block to the next page.
    if the block is taller than a page:
      allow splitting (tables/long paragraphs) or force overflow (images).
```

Common pagination constraints include:

1. `keepNext`: keep with the following paragraph.
2. `keepLines`: do not split within the paragraph.
3. `pageBreakBefore`: insert a page break before the paragraph.

**Widow/orphan control** limits cases in which the first or last line of a paragraph appears alone at a page boundary. Whether it is enabled and the exact rules applied should follow the document properties and target-application behavior.

### Sections

A section can define paper size, orientation, margins, page-number format and header/footer references. In WordprocessingML, section properties may be attached to the final paragraph of a section or appear at the end of `body`; see [4.2]({{ '/en/office-kernel/part03-ooxml.html#ch-4-2' | relative_url }}).

```
A new section may force a start on:
  a new page, a new column, an odd-numbered page or an even-numbered page.
```

If a new section requires an odd-numbered (`oddPage`) or even-numbered (`evenPage`) page but the previous section ends at a position that does not satisfy the requirement, pagination must insert the corresponding blank page to satisfy the requested page sequence.

### Implementation Risks and Verification

| Pitfall | Symptom | Verification |
|---|---|---|
| Ignore `keepNext` | Heading is stranded at the bottom of a page | Implement the three non-splitting constraints |
| Omit widow/orphan control | A single line appears at the top or bottom of a page | Implement widow/orphan handling |
| Do not insert a blank page for odd-page section starts | Duplex printing is misaligned | Insert a blank page |
| Recognize section properties in only one location | Margins are wrong in multi-section documents | Handle both locations |

---

## 11.9 Multi-Column Layout and Column Flow {#ch-11-9}

> **Prerequisite:** [11.8](#ch-11-8)
> **Related:** [11.5 Paragraph Layout](#ch-11-5)

### Engineering Problem

Multi-column layout involves more than calculating column widths. It must also handle:

1. **Column balancing:** whether content fills columns sequentially or balances their heights depends on section properties and the selected layout strategy.
2. **Column separator lines.**
3. **Elements spanning columns:** full-width images or tables require an explicit spanning strategy, such as switching to a single-column region through continuous section breaks. Do not assume that WordprocessingML provides a generic `columnSpan` property.

### Algorithm

```
column width = (available width - column gap × (N - 1)) / N

Flow:
  fill the left column, then the right column;
  apply this sequential flow except where balancing is required.

For a section configured for column balancing:
  lay out its content first, then redistribute the columns
  at the section boundary to achieve a balanced result.
```

A specific issue occurs when DOCX combines multiple columns with tables: a table inside a multi-column region must use the available width of the current column; see `penpilot-docx-multicol-table.md`. The reason is that the table's available width is the **column width**, not the page width.

### Implementation Risks and Verification

| Pitfall | Symptom | Verification |
|---|---|---|
| Use page width for a table | Table extends beyond the column | Use column width |
| Calculate column gaps incorrectly | Last column overflows | Verify the formula |
| Ignore column separator lines | Visual separator is missing | Draw the separator |

---

## 11.10 Headers, Footers and Field-Code Processing {#ch-11-10}

> **Prerequisite:** [11.8](#ch-11-8) · [4.4 Fields]({{ '/en/office-kernel/part03-ooxml.html#ch-4-4' | relative_url }})
> **Related:** [10.6 Numbering]({{ '/en/office-kernel/part09-model.html#ch-10-6' | relative_url }})

### Engineering Problem

Headers and footers have two important characteristics:

1. **Their definitions are section-specific.** Pages in the same section select the applicable header or footer according to first-page and odd/even-page settings.
2. **They may contain fields that depend on pagination.** Values such as `PAGE` and `NUMPAGES` are not available until the page count and page sequence have been determined.

### Three Header/Footer Variants

```
default  (odd pages or all pages)
first    (first page; requires the titlePg setting)
even     (even pages; requires evenAndOddHeaders)
```

If a document does not provide a dedicated even-page header or footer, determine whether the default content should be used according to the format rules and section properties. Do not always treat the missing even-page content as empty.

### Two-Pass Field Evaluation

```
Pass 1:
  Lay out using placeholder values (for example, page number = 1)
  and determine the page count N.

Pass 2:
  Set NUMPAGES = N and PAGE = the actual page number,
  then lay out again.
```

If a field value in a header or footer changes its own dimensions and thereby changes pagination, an iterative dependency may arise. The current implementation limits this process to at most three rounds. When the limit is reached, it retains the result from the previous round to avoid an infinite iteration. This limit is an implementation strategy, not a requirement of the format specification.

The format of `PAGE` (Roman numerals, “Page X”, etc.) is determined by the `instr` attribute of `w:fldSimple` or by `pgNumType`.

### Implementation Risks and Verification

| Pitfall | Symptom | Verification |
|---|---|---|
| Do not fall back when even-page content is absent | Even pages are blank | Fall back to default |
| Evaluate fields only once | Page number displays as `{ PAGE }` or total page count is wrong | Use two passes |
| Fail to calculate header positioning separately from the body area | Header overlaps body text | Derive the body area from page margins and position headers/footers using their own offsets |
| Ignore page-number format | Roman numerals become Arabic numbers | Read `pgNumType` |

---

## 11.11 Incremental and Non-Interactive Layout {#ch-11-11}

> **Prerequisite:** [11.9](#ch-11-9) · [10.7 Index Spaces]({{ '/en/office-kernel/part09-model.html#ch-10-7' | relative_url }})
> **Related:** [13.4 Hit Testing]({{ '/en/office-kernel/part12-edit-product.html#ch-13-4' | relative_url }}) · [14.3 Benchmarks]({{ '/en/office-kernel/part13-methodology.html#ch-14-3' | relative_url }})

![Figure 11-11]({{ '/en/office-kernel/assets/fig-11-11-dirty-propagation.svg' | relative_url }})

*Figure 11-11. Operations declare their own invalidation scope: lookup → `DirtyImpact` → `DirtyState` → invalidate four cache levels in sequence.*

### Engineering Problem

For large documents, re-running layout for the entire document after every character input can impose substantial computational cost and cause interaction latency. The layout system therefore needs incremental reflow based on the scope of each editing operation.

### Dirty Regions and Invalidation Scope

```
Modify one run → mark its paragraph as dirty.

Reflow scope = that paragraph + subsequent paragraphs,
because pagination may change.

When dependencies permit, invalidation can stop propagating if
the paragraph's layout dimensions and subsequent flow conditions
remain unchanged. Whether only the current page needs reflow also
depends on pagination, floating objects and other cross-block dependencies.
```

A change in height can be one criterion for deciding whether invalidation should propagate, but it cannot by itself guarantee that subsequent layout is unchanged. Paragraph width, pagination constraints, floating objects and other dependencies must also be checked.

The implementation must define who determines the invalidation origin and granularity. In the current design, editing operations declare their expected impact, and the layout system propagates invalidation accordingly. The operation type is an important input, but the actual recalculation scope must still account for layout dependencies.

```go
// ast/dirty.go:3
// NodeID is a stable identifier for AST nodes (Layer 3 incremental layout).
type NodeID uint64

// ast/dirty.go:14
// DirtyKind describes what needs re-layout after a mutation.
type DirtyKind int

const (
    DirtyNone DirtyKind = iota
    DirtyParagraph
    DirtyTable
    DirtyBody
)

// ast/dirty.go:24
// DirtyState tracks incremental layout invalidation on the document AST.
type DirtyState struct {
    Rev       int64
    Kind      DirtyKind
    BlockPath []int   // body block path; empty means whole body
}
```

The three fields have distinct responsibilities:

| Field | Purpose | Consequence if omitted |
|---|---|---|
| `Rev` | Monotonically increasing revision number | The front end cannot tell whether a page is new or stale |
| `Kind` | **Granularity** of invalidation | Even changing bold on one character triggers a full-document reflow |
| `BlockPath` | **Origin** of invalidation | Reflow can start only at the first block |

Before editing, `PrepareEdit` assigns stable `NodeID` values to top-level blocks (the comment describes “Layer 3 ↔ Layer 4”). This is necessary because a `[]int` path depends on array indexes, which may change after insertion or deletion. Stable IDs allow existing nodes to be identified after structural changes.

The current implementation uses operation-type branches in `edit/dirty.go` to determine the invalidation scope. For example:

```go
case InsertTable:
    // Inserting a table is a block-level operation: all body content
    // after the insertion point must be reflowed. Only a layout pass
    // can determine the table's height and whether it moves to the next page.
    return blockDirty(o.Path, ast.DirtyBody)

case *ReorderBlocks:
    // The order of the entire body has changed, so reflow from block 0.
    // Use []int{0}, not nil: markDirty interprets nil as "no affected block".
    // The result would be no reflow at all, leaving the old layout visible
    // after the document's block order has changed.
    return DirtyImpact{Path: []int{0}, Kind: ast.DirtyBody}
```

The costs of incorrect invalidation decisions are asymmetric:

| Error | Consequence | User-visible effect |
|---|---|---|
| A required reflow is not marked dirty | The page continues to display old content | **The edit is not reflected in the display layer** |
| An unnecessary reflow is marked dirty | Extra computation is performed | Increased latency, but usually no content error |

The current implementation therefore marks `SetTableBlock` as `DirtyBody` in all cases. The operation may change table structure and height, or may change only column widths or borders. Using a broader invalidation scope reduces the risk of failing to recalculate subsequent layout, at the cost of extra reflow for some appearance-only changes.

The complete invalidation rules, including cases in which `nil` or `-1` default values cause invalidation logic not to run as expected, are discussed in [18.3, Incremental Recalculation]({{ '/en/office-kernel/part17-architecture-perf.html#ch-18-3' | relative_url }}).

### Silent Layout

“Silent layout” here means a fast layout mode that does not calculate final page numbers or perform complete header/footer layout. It is mainly used for:

- Immediate feedback during typing, when only line positions are needed.
- Pre-layout of nearby pages during scrolling.

The corresponding code in this repository is `display/silent_wire.go` and a group of `silent_*` tests.

Silent-layout results are temporary display or precomputation results for the interaction stage. They are not final page results. Complete layout must be used for final display and export.

Two types of silent-layout result must be distinguished:

- Results containing display content for the first screen or additional viewport pages use `applySilentLayout` or `mergeSilentDisplay`.
- Partial results used only to estimate total document height, with no display data, update only the container height. They must not call `ensureSilentFirstPaint` again, or the first screen may be drawn repeatedly.

See [18.2]({{ '/en/office-kernel/part17-architecture-perf.html#ch-18-2' | relative_url }}).

### Cache Levels

| Cache | Invalidation condition |
|---|---|
| Font metrics | Rarely invalidated; global |
| Line-breaking results | Paragraph text or width changes |
| Paragraph layout | Line-breaking result or paragraph properties change |
| Page layout | Any paragraph layout changes |

Cache-hit rates affect editing responsiveness. Cache keys must cover every input that affects the result, such as available width and the font-fallback chain. If a dependency is omitted, old results may be reused incorrectly after the input changes.

### Implementation Risks and Verification

| Pitfall | Symptom | Verification |
|---|---|---|
| Reflow the entire document on every keystroke | Typing becomes sluggish | Propagate dirty regions |
| Do not use a height-based stopping criterion | Full-document reflow occurs every time | Stop when height and other dependencies remain unchanged |
| Omit dependencies from cache keys | Old line breaks are reused after font metrics change | Include every input that affects the result |
| Treat silent results as final truth | Page numbers are wrong | Keep the two paths separate |
| Use a valid default value for invalidation (`nil` / `-1`) | No reflow occurs although logs show no error | See [18.3]({{ '/en/office-kernel/part17-architecture-perf.html#ch-18-3' | relative_url }}) |
| Draw page content while only extending estimated height | Page 1 is repeatedly redrawn | Do not call `ensureSilentFirstPaint` in the height-estimation path |

---

## 11.12 Grid Layout and Canvas Layout Mechanisms {#ch-11-12}

> **Prerequisite:** [11.6 Tables](#ch-11-6) · [2.2 Four Layout Models]({{ '/en/office-kernel/ch01-format-map.html#ch-2-2' | relative_url }})
> **Related:** [4.5 XLSX]({{ '/en/office-kernel/part03-ooxml.html#ch-4-5' | relative_url }}) · [4.8 PPTX]({{ '/en/office-kernel/part03-ooxml.html#ch-4-8' | relative_url }})

### Engineering Problem

Flow, grid and canvas layouts have different constraints and cannot directly use the same block-placement rules. However, lower-level capabilities such as font metrics, text line breaking and graphics-resource handling can be shared to reduce duplicated implementation.

### Layout Differences Among the Three Models

| Model | Layout unit | Source of dimensions | Pagination |
|---|---|---|---|
| Flow | Paragraphs and tables | Determined by content | Automatic |
| **Grid** | Cells | Row- and column-dimension tables | Virtual; physical pagination occurs during printing |
| **Canvas** | Shapes | Absolute coordinates plus inheritance | One page per slide |

### Grid Layout

```
Column-width table + row-height table
  (sparse: rows without explicit values use defaults)

Cell → rectangle
  (sum the dimensions of preceding rows and columns)

Merged region → rectangle spanning multiple rows and columns
```

The main performance objective is to limit the area that must be laid out. For large worksheets, the implementation can prioritize the visible region and a necessary buffer. Fast positioning requires finding the first visible row from the scroll position. Prefix sums and binary search are possible data structures and algorithms for this task.

### Canvas Layout

```
Absolute shape coordinates come from xfrm (EMU),
but may be inherited from layout/master (see 4.8).

z-order = element order in the spTree array
```

Canvas layout generally does not use flow pagination, but it must handle rotation, flipping, group transformations and inherited placeholder properties from layouts and masters.

### Shared Capabilities

The three layout models can reuse some lower-level capabilities, including font metrics, text line breaking, inline positioning, color resolution and image decoding. Their main differences lie in how layout units are positioned and placed. Interface boundaries should reflect actual reuse; all differences should not be reduced to a single “place block” operation.

### Implementation Risks and Verification

| Pitfall | Symptom | Verification |
|---|---|---|
| Lay out an entire grid | Large worksheets hang on opening | Lay out only the visible region |
| Use flow pagination for a grid | Spreadsheet content is split like a document | Use virtual pagination |
| Ignore inheritance in canvas layout | Fonts or positions are wrong | Resolve all five inheritance layers |
| Maintain three completely independent engines | A fix must be repeated three times | Share lower-level capabilities |

---

## 11.13 Performance Optimization of the Layout Engine {#ch-11-13}

> **Prerequisite:** [11.11](#ch-11-11) · [11.12](#ch-11-12)
> **Related:** [14.3 Benchmarks]({{ '/en/office-kernel/part13-methodology.html#ch-14-3' | relative_url }}) · [18.2 Segmented Parsing and Progressive Layout for Large Documents]({{ '/en/office-kernel/part17-architecture-perf.html#ch-18-2' | relative_url }})

### Engineering Problem

Layout performance problems sometimes arise from repeated computation, turning an apparently linear pipeline into one with quadratic cost. Common causes include:

| Quadratic operation | Cause | Remedy |
|---|---|---|
| Recalculate string width for every line | Repeated prefix calculations | Calculate prefix sums once and use binary search for widths |
| Search styles from the beginning for every paragraph | Repeated traversal of style-inheritance chains | Cache resolved styles |
| Reflow the entire document after every edit | No dirty-region tracking | See [11.11](#ch-11-11) |
| Reread image dimensions every time | Width and height are available without full decoding | Read only the image header |

### Performance Inflection Points in Large Documents

The project encountered cases in which documents within a certain character-count range were processed normally, but processing time increased sharply after that range was exceeded. In addition to algorithmic complexity, such behavior may be related to:

- **Building the entire document object at once**, which increases peak memory allocation.
- **Repeated string concatenation**, which increases cumulative copying cost.
- **Coupling XML parsing and layout calculation**, making data reading and page calculation difficult to schedule independently; see [18.2, Segmented Parsing and Progressive Layout for Large Documents]({{ '/en/office-kernel/part17-architecture-perf.html#ch-18-2' | relative_url }}).

### Measurement Procedure

```
1. Establish a baseline with go test -bench before optimizing.
2. Use pprof (CPU and alloc profiles) to locate hot spots.
3. Double the input size and observe how much execution time changes.
4. Modify only with a baseline in place, then measure again immediately.
```

The `*_perf_report.md` files in the repository root (`docx`, `pdf`, `office` and `xlsx_formula`) are outputs of this process.

### Measurements: Four Benchmark Groups

Performance conclusions must be tied to reproducible benchmark data. The following figures are taken from the repository's performance reports. The full profiling discussion is in [Chapter 18]({{ '/en/office-kernel/part17-architecture-perf.html' | relative_url }}), covering memory usage, pathological baselines and an 8.8× difference caused by a one-character change.

**1. Parsing and rendering only (`office_perf_report.md`, Go 1.25.0)**

| Package | Sample bytes | wall_ms, before → after | alloc_mb, before → after | mallocs, before → after |
|---|---:|---|---|---|
| `pptx` | 27,324,659 | 29,979 → **247** (≈121×) | 1,331 → **92.8** (−93.0%) | 25,245,275 → **189,690** |
| `ppt` | 25,340,416 | 534 → **41.0** (13×) | 1,473.8 → **32.2** (−97.8%) | 62,254 → **35,934** |
| `xls` | 2,889,728 | 2,824.1 → **99.7** (28×) | 81.9 → 76.8 (−6.2%) | 1,871,072 → **1,206,275** |
| `doc` | 3,140,389 | 1,266.8 → **933.3** (−26.3%) | 373.9 → 302.9 | 1,789,485 → 1,714,241 |

For `xls`, for example, execution time fell to approximately 1/28 of its original value, while memory allocation decreased by only about 6.2%.

The report attributes the improvement primarily to changes in the I/O path: replacing per-record creation of `*bytes.Reader` with a single 256 KB `bufio` buffer. The reduction in time was not accompanied by a comparable reduction in allocation, indicating that the main gain came from fewer object and call overheads rather than a substantial decrease in allocated memory.

**2. DOCX memory optimization (`docx_perf_report.md`, 121-page real-world document)**

| Metric | Baseline | Final | Change |
|---|---:|---:|---|
| `total_alloc_mb` | 505.4 | **261.1** | −48.3% |
| `mallocs` | 3,677,272 | **2,892,651** | −21.3% |
| `peak_mb` | 434 | **273** | −37.1% |
| `pages` | 121 | **121** | Must remain unchanged |

The final row is a correctness constraint, not a performance metric. If the page count changes after optimization, the layout result may also have changed. The content and rendering results must therefore be checked to confirm fidelity.

**3. Formula engine (`xlsx_formula_perf_report.md`)**

| Workload | Shape | Median wall time | Allocation |
|---|---|---:|---:|
| `range` | `=SUM($A$1:$A$2000)` | 1,162.7 ms | 818.35 MB |
| `rangesheet` | `=SUM(Data!$A$1:$A$2000)` | **17.35 ms** | **4.14 MB** |

In this test group, both workloads use the same range; only the reference form differs. The form with the `Data!` worksheet prefix takes about 1/67 as long and allocates about 1/198 as much memory.

The report shows that the worksheet-qualified range uses an index cache, while the local-reference range repeatedly scans. The implementation difference between the two paths causes the large performance gap. Local micro-optimizations alone are unlikely to compensate for it.

### Measurement Discipline: Check Metric Variability Before Claiming Gains

Performance reports should record not only measurements but also their variability and the conditions under which results are not comparable.

| Discipline | Evidence | Consequence |
|---|---|---|
| Treat `alloc` / `mallocs` as stable metrics | Three `lookup` runs: 1740.10 / 1740.11 / 1740.12 MB | Highly stable; variation is 0.001% |
| Wall time has ±10% noise | Three `range` runs: 1,111.3 / 1,162.7 / 1,177.6 ms | Variation is 6%, larger than many claimed “gains” |
| Do not compare `_ms` across different rounds | DOCX single-run times vary from 784 to 1713 ms | Explicitly state that they are not evidence of improvement |
| Do not include table construction in the timed region | Write first, then enable `DisableFormula(true)` | Otherwise the benchmark measures XML writing |
| Create a new file for every round | `calcResults` is a document-level cache | Reuse makes later rounds hit the cache |

If metric variation is greater than the observed performance gain, that metric cannot support a conclusion that the optimization is effective. Add repeated measurements or use a metric with lower variability.

For the `range` workload, the report bases its conclusion only on an approximately 6.9% reduction in memory allocation. It does not claim a time improvement. This conclusion matches the reliability of the measured data.

### Three Sources of Performance Gains and How to Distinguish Them

If improvements caused by different factors are combined into one multiplier, it becomes difficult to determine which component should be optimized next. Record the problem type, optimization and effects on time and memory separately:

| Category | Allocation | Time | Example |
|---|---|---|---|
| Correct an abnormal data path | Large reduction | Large reduction | A 25 MB PPT input caused 1.44 GB of allocation |
| Remove redundant data conversions | Large reduction | Large reduction | PPTX images passed through repeated `Decode → png.Encode → base64` conversions |
| Change the data-access architecture | Small reduction | Large reduction | XLS replaced repeated `binary.Read` calls with one `bufio` layer |

`alloc / input bytes` can be used as a diagnostic clue. If the ratio is unusually high, inspect intermediate buffers, object copies and data expansion before analyzing algorithmic complexity. This ratio is an empirical diagnostic, not a universal performance threshold.

The 25 MB PPT input that caused 1.44 GB of allocation represents 58× expansion. The 27 MB PPTX input that caused 1.3 GB represents 49× expansion. Both exhibit the problem.

### Implementation Risks and Verification

| Pitfall | Symptom | Verification |
|---|---|---|
| Optimize without a baseline | It is impossible to tell whether the change is faster | Benchmark first |
| Inspect CPU but not allocation | Garbage-collection pauses dominate | Inspect allocation profiles |
| Judge by average time alone | Long-tail latency is hidden | Inspect P99 |
| Test only on a development machine | User machines are slower | Use real document samples |
| Metric variation exceeds the gain | Conclusions are dominated by noise | Measure variability first |
| Combine different gain categories | It is unclear where to optimize next | Record the three categories separately |

---

## 11.14 Unicode Line Breaking, Grapheme Boundaries and Shaping {#ch-11-14}

Text layout involves three boundaries that are easy to conflate: user-perceived character boundaries, Unicode line-break opportunities and glyph-cluster boundaries produced by font shaping. They are not equivalent. Splitting strings directly by UTF-8 bytes, Unicode code points or simple character arrays can break combining sequences, emoji sequences, cursive scripts and shaping results.

### What the Three Mechanisms Define

| Mechanism | Main question | Relevant specification or component |
|---|---|---|
| Grapheme segmentation | Which code points form one user-perceived character unit? | Unicode UAX #29 |
| Line-break opportunities | At which positions may a line break be considered? | Unicode UAX #14 |
| Glyph shaping | How does a character sequence map to glyphs, positions and cluster information? | OpenType shaping; commonly implemented with HarfBuzz |

UAX #14 defines line-break opportunities; it does not select the final break for a particular line width. The actual break also depends on font metrics, paragraph constraints, punctuation rules and the layout algorithm. Grapheme boundaries from UAX #29 cannot replace line-break rules either: a grapheme cluster should generally remain intact, but whether a break is permitted between adjacent clusters is still determined by line-breaking rules.

### Connecting Shaping Results to Line Layout

For Arabic, Indic scripts and Latin text containing ligatures, the mapping from characters to glyphs is not one-to-one. Shaping may change glyph count, glyph widths and positioning relationships. A line-breaking algorithm must therefore not assume that every Unicode code point corresponds to an independent drawing unit with a fixed width.

A robust conceptual pipeline is:

1. Determine paragraph direction and language context required for bidirectional processing.
2. Organize text runs by grapheme clusters and script boundaries, avoiding splits inside combining sequences.
3. Invoke font shaping to obtain glyph sequences, cluster mappings and metrics.
4. Generate candidate break opportunities using UAX #14 and format-specific tailoring.
5. Map candidate breaks to safe cluster boundaries and calculate line capacity using actual glyph advances.
6. After selecting a break, reshape affected fragments with the correct context rather than reusing glyph connections that crossed the break.

This is a conceptual separation of responsibilities. Implementations may cache shaping results, but cache keys should account for the text run, font, size, language, script, direction, OpenType features and relevant context. Caching glyph widths by text alone can produce incorrect hits after font substitution, direction changes or feature changes.

### Chinese Typography and Unicode Rules

Chinese typography also requires punctuation constraints, hanging punctuation, compression and line-head/line-end rules. These are generally layout policies applied on top of Unicode line-break opportunities. An implementation should distinguish:

- Candidate breaks supplied by Unicode rules;
- Prohibited breaks imposed by the document format or typography specification;
- Product policies for hanging, compression and overflow;
- The final break determined by line width and glyph metrics.

It is incorrect to describe “a break is allowed between any two Han characters” as an unconditional rule. Punctuation, non-breaking spaces, combining sequences, inline objects and language-specific rules can all change the candidate set.

### Verification Corpus

A line-breaking test corpus should include combining marks, variation selectors, regional-indicator flags, ZWJ emoji sequences, Arabic joining, Indic scripts, mixed-direction text, mixed Chinese and Western punctuation, and long unbreakable runs. Tests should verify at least three properties: no break falls inside a prohibited cluster; line-width calculation uses metrics consistent with final rendering; and logical text extraction order is not confused with visual display order.


## 11.15 Pagination Constraints, Layout Dependencies and Convergence Control {#ch-11-15}

Pagination is not simply a matter of moving subsequent content to the next page when the remaining page height is insufficient. Keep-with-next rules, widow/orphan control, table-row splitting restrictions, floating-object anchors, section properties, and header/footer fields can jointly affect page boundaries. A local adjustment may therefore change the distribution of content on later pages and trigger further layout work.

### Categories of Pagination Constraints

| Constraint | Scope | Possible adjustment |
|---|---|---|
| Page break before/after a paragraph | Paragraph boundary | Forces a different page boundary |
| Keep with next; keep lines together | Adjacent paragraphs or paragraph body | Moves content as a unit to the next page |
| Widow/orphan control | First and last lines of a paragraph | Changes paragraph distribution across pages |
| Table-row splitting policy | Table rows and cells | Moves a whole row or permits splitting |
| Floating objects and text wrapping | Layout region near an anchor | Changes available line width and body height |
| Headers, footers and page fields | Page-level content | May trigger relayout if field results affect dimensions |

These constraints do not all have equal priority. An implementation should distinguish explicit format requirements, user settings and fallback policies adopted by the layout engine to prevent overflow. If constraints conflict, the conflict and the selected degradation rule should be recorded rather than repeatedly moving content without a termination condition.

### Constraint-Resolution Pipeline

One practical implementation separates pagination into candidate-boundary generation, constraint checking and boundary selection:

1. Generate initial pagination candidates from paragraph line boxes, table row boxes and available page regions.
2. Check each candidate against keep rules, widow/orphan control and table-splitting constraints.
3. Adjust boundaries that violate constraints and update page assignments for affected objects.
4. Recompute layout invalidated by changes to floating objects, wrapping regions or field results.
5. Stop when constraints are satisfied, an explicit degradation condition is reached, or an iteration limit is triggered.

A candidate boundary is not the final pagination result. The paginator must account for page capacity and constraints spanning multiple objects; it cannot simply accumulate paragraph heights independently.

### Dependency Graphs and Invalidation Propagation

Layout dependencies can be represented as a directed graph. For example, fonts and paragraph properties affect line boxes; line boxes determine paragraph height; paragraph height participates in pagination; and pagination affects page-number fields and headers or footers. The anchor position of a floating object may also affect the available width of nearby text.

When an input changes, affected nodes should be marked through this dependency graph. The engine should neither recompute the entire document unconditionally nor restrict recalculation to the paragraph directly edited. Dependency edges must carry relevant context, such as page width, font metrics, section properties, wrapping mode and field values. If dependency information is incomplete, the invalidation range should be widened in favor of correctness.

### Convergence and Degradation

Layout involving pagination and floating objects can contain feedback relationships. To prevent malformed documents or conflicting constraints from causing unbounded iteration, the layout engine should define:

- A maximum iteration count or computation budget;
- A state summary for each iteration to detect repeated states;
- Constraint priorities and deterministic conflict-resolution policies;
- Diagnostic information and reproducible inputs when limits are exceeded.

A repeated state can indicate that the current strategy has failed to converge. When the computation budget is exhausted, the engine should return an explicit incomplete-layout status rather than label an intermediate result as final. Degradation policies should be deterministic so that identical inputs under the same environment do not produce arbitrary pagination choices.

### Verification

Tests should cover combinations of constraints, not merely each property in isolation:

- Keep rules combined with widow/orphan control;
- Tables spanning pages with vertically merged cells;
- Floating-object wrapping adjacent to a page boundary;
- Page-field changes that alter header or footer dimensions;
- Font substitution that changes line counts and propagates to later pages;
- Mutually unsatisfiable constraint combinations and their deterministic degradation.

Each test case should record the input document, font environment, page parameters, constraint set, final page boundaries and degradation records. In addition to visual output, verify text order, object assignment, table structure and relayout stability.

This section describes a constraint-handling and verification framework for a paginator. It does not claim that the current implementation already uses a particular global constraint-solving algorithm.

## Chapter Summary

1. The layout pipeline consists of multiple stages, each with different input dependencies and cache-invalidation conditions.
2. Font metrics require an explicit policy. Values from `hhea` and `OS/2` must not be mixed without coordination.
3. Line breaking must consider candidate break points, punctuation restrictions and hanging punctuation. `fitprefix` can use binary search to determine the longest prefix that fits.
4. Paragraph layout must handle indentation, line spacing and alignment separately, and distinguish an explicit zero value from an unset property.
5. Automatic table layout coordinates column widths and content dimensions. Pagination must preserve the structural integrity of vertically merged cells.
6. Floating-object positioning and text wrapping may require iterative calculation. Object stacking order and wrapping mode are separate properties and must be parsed independently.
7. Pagination must handle paragraph-keep constraints, widow/orphan control and the different locations in which section properties may be stored.
8. Page-number fields in headers and footers depend on pagination. If field dimensions affect pagination, the implementation may require a limited number of iterations.
9. Incremental layout must determine invalidation propagation from the complete layout dependency graph. Silent-layout results are for interaction only and cannot replace final layout.
10. Grid layout can prioritize visible regions. Different layout models can share lower-level capabilities, but their layout rules still require separate implementations.
11. Performance analysis should distinguish algorithmic or data-path defects, redundant data conversions and architectural overhead. Measurement variability must be checked before performance gains are claimed.

12. Pagination is governed by interacting paragraph, table, floating-object and page-field constraints. A layout engine should track dependency invalidation and define explicit iteration limits and conflict-degradation behavior.

The next chapter turns structured boxes into pixels: [Chapter 12 — Document Graphics Rendering and Output Backends]({{ '/en/office-kernel/part11-render.html' | relative_url }}).
