---
title: "Chapter 9 — Structured Text and Lightweight Document Formats"
sub: "9"
vol: "Volume II · Document Format Parsing"
vol_short: "Volume II · Format Parsing"
order: 8
book: true
lang: en
date: "2026-11-28"
desc: "Examines the syntax structures, parsing strategies and compatibility issues of RTF, HTML, Markdown and plain-text formats."
tags: ["Office", "Document Engine", "Text Formats"]
nav_prev: "/en/office-kernel/part07-comic-metafile.html"
nav_prev_title: "Chapter 8 — Comic-Book Documents and Graphics Metafiles"
nav_next: "/en/office-kernel/part09-model.html"
nav_next_title: "Chapter 10 — Unified Document Model Design and Implementation"
level: "Intermediate"
prereq: "Chapter 3"
goals:
  - "Understand RTF grouping, control words and parser-state management"
  - "Understand the principal syntax structures and parsing boundaries of HTML and Markdown"
  - "Establish testable rules for malformed input handling and error recovery"
---

# Chapter 9 — Structured Text and Lightweight Document Formats

The preceding chapters focused primarily on file-format identification and container parsing. This chapter discusses formats whose primary organization is based on text syntax, including RTF, HTML, Markdown, CSV and plain text. Such formats can often be parsed from a character stream, but still require handling character encoding, nested syntax, format extensions and incomplete input.

Real-world files may contain structures that do not conform to the specification, or syntax that is not yet supported by the target parser. A parser should distinguish syntax errors, unsupported features and recoverable input anomalies, then define a compatibility strategy according to the application's requirements.

---

## 9.1 RTF Structure and Control-Word Parsing {#ch-9-1}

> **Prerequisite:** [3.5 Character Encoding]({{ '/en/office-kernel/part02-foundation.html#ch-3-5' | relative_url }})
> **Related:** [10.3 Bidirectional Conversion]({{ '/en/office-kernel/part09-model.html#ch-10-3' | relative_url }}) · [11.5 Paragraph Layout and Line-Box Calculation]({{ '/en/office-kernel/part10-layout.html#ch-11-5' | relative_url }})

### Format Structure and Parsing Requirements

RTF describes text and formatting properties through control words, control symbols and groups. A parser must maintain group state and correctly handle character encoding, code pages and Unicode fallback behavior.

```
{\\rtf1\\ansi\\deff0
 {\\fonttbl{\\f0\\froman Times New Roman;}}
 \\f0\\fs24 Hello \\b world\\b0\\par
}
```

The principal RTF syntax elements are:

| Element | Form | Description |
|---|---|---|
| Control word | `\\word` | May be followed by a numeric parameter, such as `\\fs24` |
| Control symbol | `\\\\`, `\\{`, `\\}`, `\\'hh` | `\\'hh` represents a **single byte**, decoded using the current code page |
| Group | `{ ... }` | Defines the scope in which group formatting applies |
| Destination | `{\\*\\xxx ...}` | `\\*` indicates that a reader that does not support the destination may ignore the entire destination group |

### The `\\uN` Fallback Mechanism

```
\\u20320?     ← 20320 is a decimal Unicode code point; "?" is the fallback
                 character for readers that do not support \\u
```

A `\\uN` control word may optionally be followed by one fallback character.

Negative values require special handling: **when N is negative, add 65536**. This is because the relevant legacy representation uses a signed 16-bit value.

The `\\ucN` control word specifies the number of fallback characters (default 1; `\\uc1` is common in Chinese RTF). `\\upr` and `\\ud` are used to provide alternate text for readers using a code-page-based interpretation.

### Code Pages

`\\ansicpg936` indicates GBK. Single-byte values represented by `\\'hh` must be accumulated and decoded using the current code page. **Do not interpret UTF-8 data byte by byte as Latin-1**; doing so converts the multiple bytes of a Chinese character into several unrelated characters.

### `\\pict` and Embedded Objects

```
{\\pict\\pngblip\\picw100\\pich100 <hexadecimal data>}
```

Image data is represented as **hexadecimal ASCII**. `\\wmetafile` indicates WMF, `\\pngblip` PNG and `\\jpegblip` JPEG.

For an `\\object` (OLE object), the current implementation does not yet support parsing. Such an object is skipped and the relevant information is recorded.

### Tables

`\\trowd` together with `\\cellx` defines row and column boundaries. `\\cell` ends a cell, and `\\row` ends a row.

**Column boundaries are cumulative values.** For example, `\\cellx1000\\cellx2000` defines two columns, with boundaries at 1000 and 2000 twips. These values are not individual column widths.

### Implementation Risks and Verification

| Pitfall | Symptom | Verification |
|---|---|---|
| Fail to add 65536 to a negative `\\uN` value | Less common characters become garbled | Add 65536 |
| Decode each `\\'hh` byte independently | A Chinese character becomes two unrelated symbols | Accumulate bytes by code page |
| Fail to skip a `{\\*` group as a whole | An unsupported destination is treated as body text | Skip the entire group |
| Treat `\\cellx` as a width | Table columns become progressively wider | Interpret as cumulative boundaries |
| Ignore binary data after `\\bin` | Binary data is parsed as text | Read the declared length and skip the bytes |

---

## 9.2 HTML Document Structure and Content Parsing {#ch-9-2}

> **Prerequisite:** [9.3 Markdown Syntax and Parsing](#ch-9-3)
> **Related:** [7.1 EPUB Structure and Content Organization]({{ '/en/office-kernel/part06-ebook.html#ch-7-1' | relative_url }}) · [7.6 CHM]({{ '/en/office-kernel/part06-ebook.html#ch-7-6' | relative_url }}) · [12.7 HTML Backend]({{ '/en/office-kernel/part11-render.html#ch-12-7' | relative_url }})

### Parsing Goals and Workflow

HTML is a common representation for body content in EPUB and CHM. It is also used as an intermediate format in some document-import, preview and export pipelines. This section focuses on parsing HTML structure, calculating supported styles and mapping the result to the internal layout model.

### Common Conditions in Real-World HTML

| Condition | Example | Consequence |
|---|---|---|
| An end tag is omitted | `<p>a<p>b` | Apply HTML parsing rules for elements whose end tags may be omitted |
| An attribute value is unquoted | `<a href=/x>` | Parse according to HTML attribute syntax |
| Formatting elements are improperly nested | `<b><i></b></i>` | Use the HTML tree-construction algorithm for error recovery; a generic nearest-match rule is insufficient |
| Encoding declaration disagrees with actual data | The document declares UTF-8 but the bytes use another encoding | Apply the encoding-determination rules using byte markers, transport-layer information and the HTML declaration; record conflicts |

Some HTML elements allow their end tags to be omitted. The paragraph element `p` is one example. When the parser encounters a start tag that, under the HTML tree-construction rules, implicitly closes the current paragraph, it must perform the corresponding closure. Without these rules, the generated DOM may differ from the tree produced by a browser.

### From DOM to Layout Tree

```
Block-level:
  div p h1..h6 ul ol li table blockquote pre hr

Inline:
  span b i u s code a br img sub sup

Styles:
  CSS inside <style> elements (including selector matching and specificity)
```

The current implementation does not provide full CSS layout and cascading support. Instead, it uses a constrained style-processing pipeline:

```
1. Parse HTML → DOM
2. Collect CSS rules and calculate effective styles using supported
   selectors, cascade order and specificity (layout-related properties only)
3. Map the DOM into the internal block/inline model (see 10.2)
4. Pass the model to flow layout (see 11.5)
```

For CSS properties or selectors that are not implemented, the current implementation may ignore the rule and continue processing the document. Syntax errors and resource-loading failures should retain appropriate diagnostic information. An unsupported style must not cause the entire document to fail parsing.

### Automatic Table Layout

Automatic HTML table layout calculates column widths from cell content, column constraints and row/column spans. This is similar to DOCX table layout; see [11.6]({{ '/en/office-kernel/part10-layout.html#ch-11-6' | relative_url }}). Some width-allocation algorithms can be reused, but HTML `colspan` and `rowspan` are not structurally equivalent to OOXML `gridSpan` and `vMerge`.

### Implementation Risks and Verification

| Pitfall | Symptom | Verification |
|---|---|---|
| Do not implement implicit `<p>` closure | The entire document becomes one paragraph | Unit tests |
| Do not support `colspan` / `rowspan` | Table cells are misaligned | Reuse relevant tests from [11.6]({{ '/en/office-kernel/part10-layout.html#ch-11-6' | relative_url }}) |
| Return an error for unsupported CSS | Document cannot be opened | Ignore unsupported rules in a controlled manner |
| Do not preserve whitespace in `<pre>` | Code blocks collapse | Apply `white-space: pre` |
| Do not reserve space for an `<img>` without explicit dimensions | Layout shifts during loading | Reserve space using width and height when available |

---

## 9.3 Markdown Syntax and Parsing {#ch-9-3}

> **Prerequisite:** [9.2 HTML Document Structure and Parsing](#ch-9-2)
> **Related:** [13.3 Front-End Editor Kernel]({{ '/en/office-kernel/part12-edit-product.html#ch-13-3' | relative_url }}) · [8.5 WMF Metafile Records]({{ '/en/office-kernel/part07-comic-metafile.html#ch-8-5' | relative_url }})

![Figure 9-3]({{ '/en/office-kernel/assets/fig-09-1-md-two-pass.svg' | relative_url }})

*Figure 9-3. Two-stage Markdown parsing and a possible non-progress loop when a global regular expression with mutable `lastIndex` state is reused during recursive calls.*

### Parsing Workflow and Implementation Risks

Markdown parsing generally distinguishes block-level structure from inline structure. Block parsing identifies paragraphs, headings, lists and fenced code blocks. Inline parsing handles emphasis, links, images and code spans. These syntax classes have contextual constraints, so parsing order and state management affect the resulting syntax tree.

If an implementation uses a stateful global regular-expression object and shares its match position across recursive calls, the match position may be modified unexpectedly. This can cause repeated matches or an infinite loop.

### Two-Stage Parsing

```
1. Block parsing:
   Split lines into paragraphs, headings, lists, code fences,
   blockquotes, tables and horizontal rules.

2. Inline parsing:
   Process emphasis, code spans, links, images and autolinks
   within the text fragments of each block.
```

Block parsing uses multi-line context to determine list indentation, fenced-code boundaries and blockquote scope. Inline parsing then runs within the established block boundaries. For example, content inside a fenced code block must not be interpreted using ordinary inline syntax.

### Non-Progress Loops in Block Parsing

The project previously encountered a Markdown preview problem related to shared regular-expression state; see `penpilot-markdown-module.md`. The following code illustrates the cause:

```js
// Incorrect: module-level global regular expression
const RE = /`[^`]*`/g;
function inline(s) {
  let m;
  while ((m = RE.exec(s))) {
    // Recursively call inline(...) to process nested content.
    // The inner exec resets RE.lastIndex to 0.
    // The outer call then starts at 0 again and may match
    // the same token repeatedly, causing a non-progress loop
    // that keeps the browser's main thread busy.
  }
}
```

A safer implementation is:

```js
function inline(s) {
  const re = new RegExp(RE.source, 'g');   // new instance, independent lastIndex
  let m;
  while ((m = re.exec(s))) { ... }
}
```

This problem may not throw an exception; it can appear as an unresponsive page. React's repeated-render detection cannot identify an infinite loop that occurs entirely inside a computation, because the problem is not repeated component rendering. For diagnosis, progressively narrow the processing range and add observable progress markers at key stages. See [14.2]({{ '/en/office-kernel/part13-methodology.html#ch-14-2' | relative_url }}) for related diagnostic methods.

### Two Commonly Misunderstood CommonMark Rules

| Rule | Explanation |
|---|---|
| Left- and right-flanking rules for emphasis | Emphasis is not resolved simply by preferring the longest run of asterisks. The surrounding whitespace and punctuation determine whether the delimiters can open or close emphasis. |
| Lazy continuation lines in lists | An unindented line following a list item may still belong to that item. |

A constrained implementation may cover common documents, but it should explicitly record unsupported syntax and its effects. It must also ensure that generated HTML follows the expected output contract.

### Implementation Risks and Verification

| Pitfall | Symptom | Verification |
|---|---|---|
| Recursive use of a module-level global regular expression | Page becomes unresponsive without an error | Create a new `RegExp` instance for each invocation |
| Parse block and inline syntax in one pass | `*` inside a code block is treated as emphasis | Use two stages |
| Resolve emphasis only by delimiter count | `**a*b**` is parsed incorrectly | Apply left/right-flanking rules |
| Do not support lazy list continuation | Multi-paragraph list items are split | Implement lazy continuation |

### Engineering Analysis: Front-End and Back-End Markdown Pipelines

The non-progress loop described above occurs in the **front end**, in the browser's Markdown preview. The Go back end uses a completely different path. The type comment in `markdown/file.go` describes it:

```go
// File is a Markdown document (.md / .markdown / .mdown).
//
// Independent pipeline: CommonMark/GFM (goldmark AST) → ContentDoc
// → layout/Device; it does not pass through an HTML DOM.
// Implements document.Office.
type File struct {
    document.Office
    src string           // original Markdown source (UTF-8)
    cd  *docx.ContentDoc // parsed intermediate document, built by Parse
    ...
}
```

Three design points are important.

**1. Use `goldmark`.** The project uses a mature Markdown parser to generate an AST rather than relying on a large collection of regular expressions to recognize syntax independently. Markdown parsing is difficult not only because of basic markers, but also because of emphasis boundaries, lazy list continuation and fenced-code context. A parser that follows the relevant specification reduces the amount of syntax logic that must be reimplemented.

**2. Do not pass through an HTML DOM.** The back end uses `Markdown → ContentDoc → layout/Device`, rather than first converting Markdown to HTML and then parsing an HTML DOM. This removes an intermediate-format conversion and allows Markdown content to enter the internal document model directly.

This path avoids the HTML DOM parsing stage and allows nodes such as tables and images to map directly to `docx.ContentDoc`, reusing internal layout components. Its limitation is that HTML features not represented by Markdown cannot be fully preserved through this path. The parser and export interface should state the corresponding capability boundary.

**3. Preserve the original source.** The `src` field stores the original UTF-8 Markdown document. After parsing into `ContentDoc`, some source syntax and formatting details may not be representable in the internal model. Retaining the source supports source editing and preserves the original text when needed. This is related to the issue discussed in [10.3, Accounting for Lossy Conversion]({{ '/en/office-kernel/part09-model.html#ch-10-3' | relative_url }}).

> **The front end and back end should interpret syntax consistently.** If the front-end preview and back-end export interpret the same Markdown source differently, the preview may not match the exported document. The project uses `markdown/canvas_html_parity_test.go` and `markdown/docx_parity_test.go` to verify some key behaviors. Such consistency requirements should be implemented as automated tests.

---

## 9.4 CSV and Plain-Text Processing {#ch-9-4}

> **Prerequisite:** [3.5 Character Encoding]({{ '/en/office-kernel/part02-foundation.html#ch-3-5' | relative_url }}) · [2.6 Format Sniffing]({{ '/en/office-kernel/ch01-format-map.html#ch-2-6' | relative_url }})
> **Related:** [4.5 Sparse XLSX Storage]({{ '/en/office-kernel/part03-ooxml.html#ch-4-5' | relative_url }}) · [13.5 Spreadsheet Editing and Interaction]({{ '/en/office-kernel/part12-edit-product.html#ch-13-5' | relative_url }})

### Format Characteristics and Identification Requirements

CSV is a text format in which fields are organized by delimiters. RFC 4180 describes the common comma-separated form, but real-world files vary in delimiter, quoting rules, line endings and character encoding. Format detection should consider content characteristics rather than relying only on the filename extension.

### Four Common Dialects

| Delimiter | Common region or use |
|---|---|
| `,` | Standard comma-separated form |
| `;` | Used by some regional settings and applications |
| `\\t` | TSV, sometimes given a `.csv` extension |
| `|` | Legacy system exports |

Quoting rules: if a field contains a delimiter, quotation mark or line break, enclose it in double quotes. An internal double quote is escaped by doubling it (`""`).

### CSV Sniffing: The `IsCsv` Decision Process

The extension alone is not sufficient. A heuristic detection process can be used:

```
1. Read the first N lines (for example, 30).
2. For each candidate delimiter, use a record parser that recognizes quoted fields, doubled-quote escapes (`""`) and line breaks inside quoted fields. Count fields in logical records; do not simply count delimiter characters in raw lines.
3. If a delimiter produces at least two fields in multiple logical records and the field count is reasonably consistent across records, classify the file as a CSV candidate.
4. Plain text with no delimiter or only one column is not classified as CSV.
```

In the project's format-sniffing order, `IsCsv` should run after `IsMarkdown` and before `IsText`; see [2.6]({{ '/en/office-kernel/ch01-format-map.html#ch-2-6' | relative_url }}). Markdown tables may also contain pipe delimiters, so Markdown should be recognized first to avoid misclassification.

### Character Encoding

CSV files do not use one universal character encoding. Common cases include:

```
UTF-8 with BOM  → explicit encoding marker
UTF-8 without BOM → requires detection
GBK             → very common in Chinese-language environments
UTF-16LE        → "Unicode Text" exported by Excel
```

The current implementation should first check explicit markers such as a BOM, then use configuration, source information and text characteristics to assess the encoding. Failure to decode as UTF-8 does not establish that the data is GBK; a GBK decoder may also accept many arbitrary byte sequences. Therefore, “try UTF-8, then fall back to GBK” is not a reliable detection rule. If confidence is insufficient, preserve the original bytes and report the encoding as uncertain, or require the caller to specify it. Lossless round trips should retain the original bytes or an explicit encoding decision.

### Plain Text

Plain-text processing primarily involves three concerns:

1. **Encoding**, as described above.
2. **Line endings:** `\r\n`, `\n` or `\r`.
3. **Fixed-width layout:** monospaced fonts and tab characters may be significant.

When fixed-width or code-oriented layout is required, the renderer should use a monospaced font and preserve spaces and tabs. See the handling of `<pre>` content in [9.2](#ch-9-2).

### Implementation Risks and Verification

| Pitfall | Symptom | Verification |
|---|---|---|
| Check CSV before Markdown | Markdown tables are classified as CSV | Follow the order in [2.6]({{ '/en/office-kernel/ch01-format-map.html#ch-2-6' | relative_url }}) |
| Recognize only `,` | European CSV files become one column | Probe all four dialects |
| Decode GBK as UTF-8 | Replacement text such as `锟斤拷` | Detection, fallback and recording |
| Change encoding during save | User scripts can no longer read the file | Write using the original encoding |
| Ignore line breaks inside quoted fields | One record becomes two | Use an RFC 4180 state machine |

---

## Chapter Summary

1. **RTF:** handle the four principal syntax elements, Unicode fallback through `\\uN` (add 65536 for negative values), and decode `\\'hh` bytes cumulatively using the active code page.
2. **HTML:** apply HTML parsing rules for omitted end tags and malformed nesting. Define the supported scope of style calculation and use controlled degradation for unsupported CSS features.
3. **Markdown:** separate block-level and inline syntax, avoid recursive parsing errors caused by shared mutable regular-expression state, and prefer a mature parser for specification-defined syntax.
4. **CSV:** use delimiters, quoting rules and field structure for heuristic identification, and record the encoding decision. Plain-text processing must also preserve line endings and whitespace.

The reading-oriented format chapters are now complete. The next chapter begins the central model used by the rest of the book: [Chapter 10 — Unified Document Model Design and Implementation]({{ '/en/office-kernel/part09-model.html' | relative_url }}).
