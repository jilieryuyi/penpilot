---
title: "Chapter 14 — Engineering Quality Assurance and Verification"
sub: "14"
vol: "Volume IV · Document Editing and Engineering Quality"
vol_short: "Volume IV · Editing and Quality"
order: 13
book: true
lang: en
date: "2026-11-28"
desc: "Covers document-fidelity testing, diagnostic probes, performance benchmarks, regression testing, memory management and failure analysis."
tags: ["Office", "Document Engine", "Quality Assurance"]
nav_prev: "/en/office-kernel/part12-edit-product.html"
nav_prev_title: "Chapter 13 — Document Editing System Design and Implementation"
nav_next: "/en/office-kernel/part14-ai-bridge.html"
nav_next_title: "Chapter 15 — Collaboration Between a Deterministic Document Kernel and Probabilistic Models"
level: "Advanced"
prereq: "Chapter 11 is recommended as prior reading; this chapter can also be revisited alongside it."
goals:
  - "Turn quality requirements into repeatable metrics through assertions, diagnostic probes and performance benchmarks"
  - "Establish document-fidelity tests and visual-difference analysis"
  - "Define performance budgets and control regressions through automated checks"
---

# Chapter 14 — Engineering Quality Assurance and Verification

The preceding chapters described methods for designing and implementing the system. This chapter discusses how to verify that the implementation meets its requirements through testing, measurement and failure analysis.

For a document-processing kernel, the correctness of layout and file write-back generally cannot be established through code review alone. Verification requires repeatable tests and measurements. This chapter introduces assertions, diagnostic probes and performance benchmarks, turning quality requirements that once depended on manual observation into metrics that can be recorded, compared and used in regression checks.

---

## 14.1 Document-Fidelity Testing Methods {#ch-14-1}

> **Prerequisite:** [10.3 Three Levels of Equivalence]({{ '/en/office-kernel/part09-model.html#ch-10-3' | relative_url }}) · [11.3 Text Line Breaking]({{ '/en/office-kernel/part10-layout.html#ch-11-3' | relative_url }})
> **Related:** [14.3 Benchmarks](#ch-14-3) · [14.4 Failure Reference](#ch-14-4)

![Figure 14-1]({{ '/en/office-kernel/assets/fig-14-1-fidelity-ladder.svg' | relative_url }})

*Figure 14-1. Levels of fidelity verification, from structural assertions to visual-result evaluation.*

### Engineering Problem

The correctness of rendered output requires appropriate verification metrics. Screenshot comparison can reflect the final visual result, but it has limitations as the primary criterion for automated tests:

- Changes in font files or rendering environments can produce widespread differences.
- Pixel-level differences may result from anti-aliasing or environment changes and do not necessarily indicate a document-semantic or layout error.
- A difference image alone often makes it difficult to locate the layout stage responsible for a deviation.

### Assertion Strategy: Prefer Structural and Layout Metrics

| Assertion target | Stability | Example |
|---|---|---|
| **Y coordinate** | High | The Y coordinate of line 3 should be `72 + 3 × 14.4` |
| Line count | High | This paragraph should occupy four lines |
| Pagination boundary | High | Page 2 should begin with paragraph 15 |
| Character width | Medium | “中” in 12 pt SimSun should be approximately 12 pt wide |
| Pixels | Low | Use primarily for visual regression |

The companion document-engine codebase uses `*_test.go` tests with numeric assertions such as `wantY: 123.45`, rather than treating whether an individual pixel is colored as the primary criterion. The present manuscript repository does not contain those Go source files or tests; test names, assertion values and coverage must be checked against a pinned version of the companion codebase.

### Tolerance

Floating-point coordinates require a tolerance:

```
abs(got - want) <= max(absTol, relTol * max(abs(got), abs(want)))
// Choose absTol and relTol for this metric and test environment
```

Do not compare floating-point values using exact equality. A single value such as `0.01 pt` should not be treated as a universal tolerance for every metric. Choose tolerances according to coordinate units, the algorithm's error budget, output precision and test environment. An absolute and a relative tolerance can be combined: the absolute tolerance dominates near zero, while the relative tolerance prevents the threshold from becoming disconnected from the magnitude of larger values. For discrete assertions such as page-boundary decisions or object intersection, widening a floating-point tolerance must not conceal a logical error.

### Appropriate Use of Visual Regression

Visual regression is useful for checking overall presentation. The test environment should be kept as consistent as possible:

```
1. Fix the fonts (include font files in the repository or pin their versions).
2. Fix DPI and zoom.
3. Allow small differences using a perceptual-diff threshold rather than exact equality.
4. When a test fails, output side-by-side images for human review.
```

### Dimensions of Structural Comparison

Structural comparison cannot be reduced to comparing node strings one by one. Different formats have different ordering semantics, default-value rules and relationship references. A comparator that does not account for these rules may report harmless representation changes as errors while missing changes that affect document content.

A structural comparison can be divided into four dimensions:

| Dimension | Objects being compared | Rules that must be defined |
|---|---|---|
| Content | Text, field values, formulas and comment content | Whether formatting whitespace is ignored; whether an empty string differs from a missing value |
| Structure | Paragraphs, tables, cells, pages and object hierarchy | Which node orders are significant; which containers permit reordering |
| Properties | Styles, dimensions, colors, numbering and visibility | Default-value expansion, inherited properties and numeric tolerances |
| Relationships | Images, charts, hyperlinks, comment anchors and resource references | Relationship-target resolution and the distinction between internal and external relationships |

The normalization boundary must be defined before comparison. Normalization should remove representation differences that do not affect the target semantics; it should not force different content into the same result. For example, XML attribute order generally does not affect element semantics, while paragraph order, table-row order and relationship targets may directly affect document meaning.

A comparator must also distinguish **missing values**, **explicit default values** and **effective values obtained through inheritance**. A paragraph without a directly specified font does not necessarily have an empty font setting; it may inherit the font from a style chain. A comparator that checks only direct node properties can therefore reach an incorrect conclusion about the final presentation.

### Mapping Test Samples to Acceptance Criteria

Each test sample should declare its verification purpose rather than merely record a filename. A sample manifest should include at least:

- Sample identifier, format, file size and SHA-256 digest.
- Source, authorization status and any required anonymization notes.
- Relevant format features, such as revisions, comments, floating objects, embedded fonts or complex tables.
- Semantic properties under test and expected results.
- Applicable comparison level, tolerances and environmental factors excluded from the decision.

One sample may support several test purposes, but each purpose needs its own acceptance criteria. For example, a DOCX file containing a floating image can test relationship integrity, anchor-property write-back and page-geometry stability separately. Successfully opening the file is not evidence that all three checks have passed.

Keep an immutable copy of each original real-world document. Intermediate files, conversion outputs and screenshots generated during testing should be stored separately from the original sample. Record the program version, font environment and runtime parameters in the test report. For commercial or personal documents, use authorized samples and avoid placing sensitive content in a public repository.

### Implementation Risks and Verification

| Pitfall | Symptom | Verification |
|---|---|---|
| Use screenshots as the only criterion | Environment differences cause many false positives | Prefer structural and layout assertions |
| Compare floating-point values directly with `==` | Intermittent failures | Use a tolerance |
| Assert only the total number of colored pixels | Content or position errors may still pass | Add structural assertions |
| Do not pin fonts | Tests fail on another machine | Pin font versions |

---

## 14.2 Runtime Observability and Diagnostic Mechanisms {#ch-14-2}

> **Prerequisite:** [12.7 Front-End Interaction]({{ '/en/office-kernel/part11-render.html#ch-12-7' | relative_url }}) · [13.4 Hit Testing]({{ '/en/office-kernel/part12-edit-product.html#ch-13-4' | relative_url }})
> **Related:** [14.4 Failure Reference](#ch-14-4)

### Engineering Problem

Some runtime problems are difficult to locate through static code review alone. Examples include:

- The caret is offset by half a pixel.
- The scroll position changes unexpectedly.
- The page becomes unresponsive without reporting an error.
- The page is blank because an error has been swallowed.

These problems require runtime state and event information collected in the target browser environment. This section introduces corresponding observability methods.

### In-Page Self-Check Script

It is unwise to rely entirely on an automation driver repeatedly calling `evaluate` to read page state. If the browser's main thread is blocked, evaluation requests may also fail to complete promptly. The external monitor may then be unable to distinguish a blocked page from a communication failure.

One approach is to inject the self-check logic into the page. The page samples and reports its own state when the main thread is able to execute:

```js
// Inject with addInitScript; report once without blocking.
setInterval(() => { if (!window.__probe) start(); }, 10);

function start() {
  window.__probe = 1;
  // 1. Wait for readiness (the condition must use fields that actually exist).
  // 2. Perform the operation.
  // 3. Collect samples.
  console.log('PROBE ' + JSON.stringify(out));
}
```

The external automation program collects the result through `page.on("console")`. A periodic heartbeat can also be used to observe whether the page continues to execute scripts. A missing heartbeat indicates only that the page has not reported as expected; it does not, by itself, prove that the main thread is frozen.

### Structurally Verify Runtime Conditions

If a readiness condition references a field that does not exist, its polling loop may never complete. The probe may continue waiting without an obvious error. Before writing the condition, inspect the actual structure of the state object.

A practical sequence is:

```
1. Inspect Object.keys(state()) and the actual values of relevant fields.
2. Confirm which fields exist and which change when the target state is reached.
3. Write the polling condition. When necessary, combine multiple
   independent state fields.
```

### Binary Search with Progress Files

When a probe produces no output or exception but the external process is still running, use staged progress records to locate the point at which execution stops:

```
Write each key step to a progress file, not only to the console.
After injection, perform one lightweight page evaluation
(such as evaluate('1+1')) to check whether the main thread still responds.
Use the final progress-file entry to narrow the failure region.
```

`wait_for_timeout` means only that the automation-side wait has ended. It does not prove that the page's main thread can still execute scripts. A successful page evaluation is evidence that the main thread is responsive, but it does not replace a complete page-health check.

### Constraints on Test Doubles

| Discipline | Reason |
|---|---|
| Asynchronous interfaces must retain their Promise contract | If a caller invokes `.catch` but receives `undefined`, initialization may fail |
| A proxy must replace the reference actually used by the page | Returning a proxy without updating the object's reference held by the page means the proxy logic never runs |
| Make the execution timing of initialization scripts explicit | `addInitScript` runs again on page navigation; persistent data must not be cleared unconditionally inside it |

### Distinguishing Application Scrolling from Browser Scrolling

```
Instrument scrollTop getters/setters (while forwarding the native descriptor).
Instrument focus / scrollIntoView / scrollTo / scrollBy and record a stack for each.
Listen for scroll events and record activeElement.
```

If `scrollTop` changes but there is no corresponding application-level setter or scrolling API call in the trace, investigate native browser behavior, such as scrolling triggered by focus or scroll anchoring. This is a diagnostic clue, not sufficient proof on its own that the browser caused the scroll.

`focus({ preventScroll: true })` prevents browser scrolling triggered by the focus operation. It does not prevent application code from calling a scrolling API. Diagnosis must therefore observe both browser behavior and the application's own scrolling logic.

### Implementation Risks and Verification

| Pitfall | Symptom | Verification |
|---|---|---|
| Read state through an outer polling loop | Complete loss of contact when the page freezes | In-page self-check plus console reporting |
| Readiness condition references a nonexistent field | Probe waits silently forever | Dump state first |
| Instrument only `scrollTop` | Application calls to `scroll()` are missed | Instrument all relevant APIs |
| Test double returns a non-Promise | Entire page becomes blank | Always return a Promise |
| Initialization script clears storage | User preferences are erased | Do not clear persistent data there |

---

## 14.3 Performance Benchmarks and Regression Verification {#ch-14-3}

> **Prerequisite:** [11.13 Layout Performance]({{ '/en/office-kernel/part10-layout.html#ch-11-13' | relative_url }})
> **Related:** [14.1 Fidelity Testing](#ch-14-1)

### Engineering Problem

Without a comparable performance baseline, it is impossible to determine whether an optimization is effective. A reduction in the execution time of one local operation does not imply that total processing time or resource usage has improved by the same amount.

### Procedure

```
1. Establish a baseline with `go test -bench . -benchmem`. Record
   `ns/op`, `B/op` and `allocs/op`; use `-count` for repeated runs.
2. Use pprof to analyze CPU and memory-allocation hot spots.
3. Change one principal factor per iteration.
4. Re-run tests with the same environment and sample conditions. Use
   `benchstat` to compare repeated results where appropriate, and record
   the Go version, build flags, `GOMAXPROCS`, concurrent load and cache state.
5. Record test conditions and results in *_perf_report.md.
```

Project records refer to four performance reports: `docx_perf_report.md`, `pdf_perf_report.md`, `office_perf_report.md` and `xlsx_formula_perf_report.md`. These files are not included in the present manuscript repository. Any data cited from them should be accompanied by an accessible archive location, together with the test environment, sample size and measurement definitions, so that readers can verify and compare the results.

### A Quick Check of Algorithmic Complexity

```
If the input size doubles and execution time also roughly doubles,
growth may be linear.

If execution time grows by roughly four times, inspect for quadratic work.

If execution time remains almost unchanged, check whether caching is
hiding the actual computation cost.
```

These relationships are preliminary diagnostic indicators, not substitutes for measurements across multiple input sizes.

### Regression Guards

```
1. Include large-document samples in the test set. Execution frequency
   may be adjusted according to cost, but verification should be
   completed before release.
2. Set a generous time threshold to detect obvious performance regressions.
3. Monitor peak memory as well. The bottleneck in large-document processing
   may be memory pressure rather than CPU computation.
```

### Implementation Risks and Verification

| Pitfall | Symptom | Verification |
|---|---|---|
| Optimize without a baseline | It is impossible to tell whether performance improved | Benchmark first |
| Inspect only `ns/op` | Averages hide tail latency or allocation pressure | Inspect `B/op`, `allocs/op` and GC metrics; use a separate latency sampler or histogram when P95/P99 is required |
| Extrapolate from small samples | Large documents remain slow | Use realistic large samples |
| Omit numeric results from reports | The same work must be repeated later | Maintain `*_perf_report.md` |

---

## 14.4 Index of Typical Failures and Diagnostic Approaches {#ch-14-4}

> **Prerequisite:** All preceding chapters
> **Related:** [Appendix D: Complete Failure Table]({{ '/en/office-kernel/appendix.html#app-d' | relative_url }}) · [Appendix F: Index of Failure Symptoms and Diagnostic Methods]({{ '/en/office-kernel/appendix.html#app-f' | relative_url }})

### Engineering Problem

Different failures may share the same underlying cause. This section groups common problems by mechanism, making it easier to trace a specific symptom to a reusable diagnostic approach.

### Seven Common Failure Mechanisms

| Category | Shared characteristic | Typical manifestation |
|---|---|---|
| **1. Three-state values** | “Unset” is not the same as “set to zero/empty” | Toggle unset/on/off; inherited formatting overrides `indent=0` |
| **2. Encoding switches** | A flag specifies how subsequent data is decoded, not whether it has been compressed | `fcCompressed`; code page for `\'hh` |
| **3. Index spaces** | Two coordinate systems are mixed | Semantic addresses versus hit maps; see [10.7]({{ '/en/office-kernel/part09-model.html#ch-10-7' | relative_url }}) |
| **4. Lifecycles** | Cache or object lifetimes are inconsistent | Layout cache is not invalidated in sync; see [11.11]({{ '/en/office-kernel/part10-layout.html#ch-11-11' | relative_url }}) |
| **5. Asynchronous contracts** | The calling convention does not match the actual implementation | IPC bridge must return a Promise; see [13.9]({{ '/en/office-kernel/part12-edit-product.html#ch-13-9' | relative_url }}) |
| **6. Boundary sentinels** | A special value means “not present” | `0xFFFFFFFF` means “no KF8 section”; see [7.5]({{ '/en/office-kernel/part06-ebook.html#ch-7-5' | relative_url }}) |
| **7. Recursive state** | Mutable state is reused across recursive calls | Global regular-expression `lastIndex` is reset; see [9.3]({{ '/en/office-kernel/part08-lightweight-text.html#ch-9-3' | relative_url }}) |

### General Diagnostic Procedure

```
1. Check whether a special value also has a valid business meaning.
   Distinguish unset values, defaults and sentinel values.
2. Confirm whether the indexes and coordinates used in an operation
   belong to the same coordinate space.
3. Check whether recursive calls, caches and global objects reuse
   mutable state.
```

### Implementation Risks and Verification

| Pitfall | Symptom | Verification |
|---|---|---|
| Record individual cases without recording categories | The same type of problem recurs | Group by mechanism |
| Inspect symptoms without examining the mechanism | The root cause remains after the symptom is fixed | Trace to the mechanism |
| Do not document the findings | The same failure recurs months later | Maintain a complete table and Appendix D |

---

## 14.5 Memory-Management Optimization: Zero-Copy, Object Pools and Cache Budgets {#ch-14-5}

> **Prerequisite:** [3.1 ZIP/OPC]({{ '/en/office-kernel/part02-foundation.html#ch-3-1' | relative_url }}) · [11.11 Cache Invalidation]({{ '/en/office-kernel/part10-layout.html#ch-11-11' | relative_url }}) · [12.1 Rasterization and Display Lists]({{ '/en/office-kernel/part11-render.html#ch-12-1' | relative_url }})
> **Related:** [17.2 Rollback Boundaries]({{ '/en/office-kernel/part16-sandbox-diff.html#ch-17-2' | relative_url }})

### Engineering Problem

Consider a DOCX file that is 200 MB in size, of which approximately 190 MB consists of image data. The user changes only the alignment of one paragraph.

If the write-back strategy preserves compressed data for unchanged ZIP entries, saving can regenerate only the affected XML part without decompressing and recompressing the remaining image entries. The compressed data of unchanged entries can remain unchanged, although the ZIP central directory and package-level metadata may still change. If every entry is decompressed and recompressed uniformly, CPU and memory costs increase, and the compressed byte representation may change.

Unnecessary recompression can therefore:

- Increase CPU consumption.
- Change the compressed data of unchanged entries, undermining byte-difference checks such as those in [17.3]({{ '/en/office-kernel/part16-sandbox-diff.html#ch-17-3' | relative_url }}).
- Produce different output when the compressor implementation or version changes, potentially causing inconsistencies in downstream tools.

Preserving the original compressed data of unchanged entries reduces processing overhead and helps meet the requirements for local modification and byte-level preservation.

### Algorithm 1: Raw-Byte Pass-Through

```go
// Copy an unchanged entry using CreateRaw + OpenRaw, preserving its
// compressed data without decompression and recompression.
func editorOoxmlMemCopyOne(zw *zip.Writer, f *zip.File) error {
    h := f.FileHeader
    raw, err := f.OpenRaw()          // obtain the original compressed data
    ...
    fw, err := zw.CreateRaw(&h)      // write using the original FileHeader
    ...
    io.Copy(fw, raw)
}
```

The modified part follows a different path and **must** be recompressed:

```go
h.Method = zip.Deflate
// The ZIP writer recalculates size and CRC from the actual data on Close.
// CreateHeader initializes these fields.
fw, err := zw.CreateHeader(&h)
```

Three details deserve separate attention.

**Detail 1: Why is copying one entry extracted into a function?**

The source comment explains:

> Rebuilding the package with changed content and inserting a new entry both require copying a large number of unchanged entries. If the copying logic exists in two places, it is easy to change one to `CreateRaw` while the other still uses `CreateHeader`. The difference is invisible at the functional level; it appears only as unnecessary CPU consumption on every save and changes to the package bytes.

**Detail 2: Where should a new entry be written?**

> OPC packages should not depend on a particular ordering of ZIP entries. Copying the compressed data of unchanged entries and writing new entries at new positions is the strategy used here to preserve unchanged compressed data. It does not mean that the complete ZIP file remains byte-for-byte identical.

**Detail 3: Duplicate entry names must be rejected.**

> The semantics of insertion are “add a new entry.” A name collision indicates that the caller's generated name did not work. Silently overwriting an existing entry is precisely the kind of corruption that is difficult to diagnose.

**Run an integrity check after writing.** Each rebuilt package should be passed to `editorOoxmlMemCheckPackage(out)`. If validation fails, the save operation should be treated as failed rather than delivering a package with an incomplete structure or one that cannot be opened correctly.

**Enforce size limits.** `editorOoxmlMaxPart` should apply to new content, complete package request data and individual parts after decompression. To defend against decompression bombs, combine a pre-check using `UncompressedSize64` with an actual read limit such as `io.LimitReader(rc, max+1)`. Do not rely only on the size declared in the file header.

#### The Same Principle Applied to Images: Preserve Original Bytes

At package level, the rule is “unchanged part bytes should remain unchanged.” At the resource level, the corresponding question is: **can image data be passed through without transcoding?**

```go
// display/assets.go:204
// PassthroughEncoded determines whether the input is in an image format
// that browsers can display directly.
// If so, register the original bytes as an asset; otherwise, the caller
// falls back to the normal encoding path.
func PassthroughEncoded(raw []byte) (mime string, ok bool)
```

A historical test record for one PPTX sample reported that the pass-through path took approximately 1/121 of the baseline time. Because the corresponding raw performance report is not archived with this manuscript, the figures below are historical observations, not performance guarantees for other documents, machines or versions:

| Metric | Transcoding path (baseline) | Pass-through path | Change |
|---|---:|---:|---:|
| `wall_ms` | 29,979 | **247** | −99.2% |
| `total_alloc_mb` | 1,331 | **92.8** | −93.0% |

The historical pprof record attributed substantial costs to `image/png.(*Encoder).Encode` (**1,383.19 MB** cumulative), `base64.EncodeToString` (**511.28 MB**) and `flate.findMatch` (**12.53 s**). These values must be interpreted using the original profile's sample type, cumulative-versus-self metric and capture interval. Without the report, they should not be used to calculate the precise end-to-end contribution of each call.

The main overhead came from unnecessary image decoding, resampling, re-encoding and Base64 conversion:

> The only consumer of the image is the browser display, yet the server performs a complete `Decode → resample → png.Encode → base64` pipeline.

**Pass-through must have explicit applicability conditions. It must not bypass processing unconditionally.** The following cases still require conversion or dimension control:

| Must fall back | Reason |
|---|---|
| Rasterized chart output | The source consists of vector instructions; the generated bitmap does not exist in the original file |
| EMF / WMF / SVG | The browser does not support these formats in the required path; rasterization must be performed on the Go side |
| Extremely large images exceeding the absolute pixel limit | Dimensions must be limited first, or decoding may cause out-of-memory failure |

The project uses `imageFormatByContent` (`docx/image_format.go:17`) to identify image formats. The function was changed from full decoding to a combination of `bytes.TrimSpace` and `image.DecodeConfig`, which reads format information without allocating the complete pixel buffer merely to identify the format. The following figures come from historical records. Until the raw report, sample and runtime environment are archived, they should be treated as observations requiring verification:

```
image.NewYCbCr   317.69 MB → 10.57 MB   (−96.7%)
image.NewNRGBA    44.62 MB → 21.55 MB
```

This demonstrates that full decoding creates unnecessary allocations when only format identification is required. See [18.5]({{ '/en/office-kernel/part17-architecture-perf.html#ch-18-5' | relative_url }}).

### Algorithm 2: Object Pools and Reference Release

```go
var paintCmdSlicePool = sync.Pool{ New: func() any {
    s := make([]PaintCmd, 0, 32); return &s } }

func releasePaintCmds(p *[]PaintCmd) {
    var zero PaintCmd
    for i := range *p { (*p)[i] = zero } // clear references held by each element
    *p = (*p)[:0]
    paintCmdSlicePool.Put(p)
}
```

Compare this with another pool in the same file:

```go
func releaseLayoutRuns(p *[]layoutRun) {
    *p = (*p)[:0]        // no element clearing
    layoutRunSlicePool.Put(p)
}
```

The two pools use different release strategies because their slice elements have different reference characteristics:

- `PaintCmd` may contain references to images, fonts or resource tables. If the backing array retains those references, an object in the pool may extend the lifetime of the referenced resources before it is reused or collected. Assigning the zero value works for any Go element type; assigning `nil` directly is valid only for nil-able types such as pointers, interfaces, slices, maps, functions and channels.
- If `layoutRun` is confirmed to be a value type without references, clearing every element generally does not release other objects.

> **Decision criterion:** Inspect whether pooled elements or their fields contain pointers, slices, interfaces or other references. If the backing array may retain references to large objects, clear the relevant elements before returning it to the pool. If the elements contain no such references, per-element clearing is unnecessary for object release.

When retrieving a slice from an object pool, reset its length according to its intended use and explicitly handle existing elements. `sync.Pool` does not guarantee that a new object will be returned or that an object will be retained. Callers must not assume that a retrieved slice is empty or initialized.

### Algorithm 3: Cache Budgets — Three Different Limits

The implementation in this section contains three page-related caches, each controlled by a different capacity metric:

| Layer | Constant | Limit | Policy when full |
|---|---|---|---|
| Single export operation | `editorCBZExportBudgetMs = 250` | **Time** | Export at least one page, then stop according to the remaining budget |
| Per-source page cache | `editorCBZPageCacheMax = 8` | **Entry count** | FIFO |
| Session page blocks | `editorPageCacheMaxBytes = 96 << 20` | **Bytes** | Evict the page farthest from the most recent viewport |

**Why is the first limit based on time rather than count?**

> `ExportRange` is called while holding `s.mu`. Decoding and encoding a single bitmap page may take hundreds of milliseconds for a large scanned page. If a batch of eight pages all contains expensive pages, it can block scrolling requests to `/pages`. Export at least one page to guarantee progress, then stop early according to the remaining time budget and return the lock to the session layer.

This design treats lock-hold time as a resource to control. Limiting the amount of work in a single export operation reduces the effect of long lock holds on other session requests.

**The second layer uses a fixed-entry FIFO cache rather than LRU:**

> A page display record is small (one `OpImage` plus a resource table), while the bitmap is attached to `Assets` as a data URL. A comic-book page encoded at its placed pixel dimensions (a 150-DPI page box) is usually a few hundred kilobytes. Eight pages occupy only a few megabytes, far below the session page-block cache limit of 96 MB. This cache therefore exists only to avoid repeated decoding during scrolling; it does not perform byte-level accounting. FIFO is used instead of LRU because viewport scrolling is inherently sequential.

The two caches serve different resource-management scopes. A small cache reduces repeated decoding when adjacent pages are accessed and can use a simple FIFO policy. The session-level cache tracks total usage in bytes and selects eviction candidates according to access patterns. Whether FIFO is better than LRU should be determined from actual access patterns and measurements.

**Why evict to 75% rather than exactly 100%?**

```go
target := editorPageCacheMaxBytes * 3 / 4
for _, c := range cands {
    if total <= target { break }
    delete(s.blocks, c.page)
    total -= c.size
}
```

If the cache is reduced to exactly 100% of the limit, opening one more page may immediately trigger another eviction pass. The cost of traversing the entire candidate list would then be paid on every page turn. Retaining headroom reduces repeated eviction when usage is near the limit.

**Eviction and invalidation are different operations and must not be conflated:**

```go
// invalidateFromLocked invalidates page blocks in [first, encodedTo)
// and moves the encoding frontier back.
func (s *editorSession) invalidateFromLocked(first int) { ... s.encodedTo = first }

// evictPageCacheLocked evicts the page blocks farthest from the latest
// viewport when the cache exceeds its limit.
func (s *editorSession) evictPageCacheLocked() { /* delete only; do not change encodedTo */ }
```

`invalidateFromLocked` updates `encodedTo` because a change in page geometry may invalidate later encoded page blocks. `evictPageCacheLocked` only releases cache capacity and does not change encoding progress; it primarily affects the computation cost of later access.

If cache eviction also moves `encodedTo` backward, resource reclamation is incorrectly treated as layout invalidation, causing completed encoding work to be repeated.

The invalidation operation itself has another hard constraint:

> When page-box geometry changes, invalidate subsequent page blocks starting at the first affected page. Do not unconditionally clear all progress. In a process that progressively refines page-height estimates, rolling back everything may repeatedly invalidate completed pages and prevent encoding progress.

This appears as stalled progress: every geometry-estimate update invalidates all pages again, so no page reaches a stable usable state. Strictly speaking, this is a progress stall, not necessarily a concurrency deadlock.

#### The Fourth Limit: A Byte Budget for Pixel Caches

Decoded image pixels also require a budget:

```go
// docx/layout_image_cache.go:40
const defaultDecodedImageCacheLimit = 64 << 20   // 64 MB, local to one File
```

Two factors determine whether this cache actually saves memory.

**1. Use the identity of the part containing the resource, such as `PartPath`, as the cache key. Do not use only the relationship ID (`rId`).**

In the 121-page sample, there were **103 `headerReference` entries and 118 `footerReference` entries**, but only 42 files under `word/media/`. A typical case was that **47 header/footer relationships all pointed to the same `word/media/image2.jpeg`**. If `rId` is used as the cache key, all 47 references may cache identical pixels separately. The cache may appear to have a high hit rate while memory usage increases by a factor of 47.

The cache key should therefore distinguish the actual cached resource and the parameters used to generate it. Bitmaps generated from the same source image at different dimensions are different cache results; the key should include dimensions and other parameters that affect output.

**2. Budget by bytes, not entry count.**

Entry count does not constrain memory. One entry may be a 4 KB icon or a 200 MB scanned page. A byte budget plus LRU provides an upper bound. The difference between a 63 MB image and a 65 MB image is small, but 1,000 icons and 1,000 scanned pages can differ by four orders of magnitude.

Page-block, glyph and decoded-pixel caches should select their capacity metrics according to object-size distribution, access pattern and resource cost. Entry count, number of fragments and bytes should not be applied uniformly to every cache.

### Algorithm 4: Sharing Font Bytes — Three Layers, Only One of Which Can Be Shared

```js
// When crossOriginIsolated, use SharedArrayBuffer so the main thread and
// WASM Worker can read the same SFNT data. This avoids detaching a
// Transferable and then creating a second copy with slice().
// When opened through file:// without COI, fall back to an independent
// ArrayBuffer. Go linear memory still receives its own pinned copy because
// the WASM heap cannot directly map SAB. Sharing occurs on the JS↔Worker channel.
```

The sharing boundaries among the three memory regions are:

| Layer | Can it be shared? | Reason |
|---|---|---|
| JS main thread ↔ Worker | Yes, when COI is enabled | `SharedArrayBuffer` |
| Go/WASM linear memory | No | The WASM heap cannot directly map SAB, so each side requires its own copy |
| Opened through `file://` without COI | No | The browser disables SAB in this environment |

The capability check handles the relevant states:

```js
function canShare() {
  if (typeof SharedArrayBuffer === 'undefined') return false;
  if (typeof crossOriginIsolated !== 'undefined' && !crossOriginIsolated) return false;
  return true;
}
```

If `crossOriginIsolated` is undefined, its absence alone does not prove that the current environment permits sharing. The decision should be based on whether `SharedArrayBuffer` exists and the actual security-context capabilities of the host. When the isolation state cannot be confirmed, use the conservative fallback path.

The first statement in `adopt()` reuses an existing entry with the same key. The key is `family + bold + italic`. This is a **slot key rather than a content key**: the same `embedRegular` resource can be referenced by both the Regular and Bold slots (ECMA-376 §18.8.3.10, where `w:embedRegular` may be the only embedded font).

### Implementation Risks and Verification

| Pitfall | Symptom | Verification |
|---|---|---|
| Use `CreateRaw` in only one code path | Functionality is correct, but every save wastes CPU and changes package bytes | Modify one small paragraph, save and compare CRCs of unchanged entries |
| Return pooled elements without clearing references | Memory usage does not decrease because page resources remain reachable | Repeatedly lay out the same document and inspect RSS/WASM heap |
| Move the encoding frontier backward during eviction | The frontier never advances and pages are never emitted | Assert that `encodedTo` is monotonic except during explicit invalidation |
| Treat the cache limit as an exact hard threshold | Every new page triggers a full eviction pass | Measure evictions per page |
| Enforce limits only on request-body size | A single decompressed part exhausts memory (ZIP bomb) | Construct an entry declaring a 1 GB uncompressed size |

---

## 14.6 Host Isolation Across Multiple Runtime Environments {#ch-14-6}

> **Prerequisite:** [13.9 Electron/VS Code Hosts]({{ '/en/office-kernel/part12-edit-product.html#ch-13-9' | relative_url }}) · [13.10 Build Layers]({{ '/en/office-kernel/part12-edit-product.html#ch-13-10' | relative_url }})
> **Related:** [16.2 Tool Contracts]({{ '/en/office-kernel/part15-agent-tools.html#ch-16-2' | relative_url }})

### Engineering Problem

The same kernel must be used by three hosts: a browser opened directly (`file://` or a local service), an Electron shell and a VS Code Webview. Their capability sets differ:

| Capability | Browser | Electron | VS Code Webview |
|---|---|---|---|
| `SharedArrayBuffer` | Requires COI | Usually available | Depends on configuration |
| Write to disk | Download/save dialog required | IPC | Extension API |
| Native menus and shortcuts | Not available | Available | Available |
| File paths | No real file path | Available | Available (virtual) |

The problem is not that capabilities differ—that is inevitable. The problem is that **when the same operation has three implementations, their decisions must remain consistent**.

Three implementations cannot remain consistent merely by “aligning” them. The stronger approach is to have **one point of entry**.

### Architecture: Unified Dispatch and Capability Decisions

```js
/**
 * In one sentence: the three interface layers and keyboard shortcuts
 * have one entry point, and that entry point contains no authorization logic.
 *
 * - Authorization always occurs in capability-gate.js, through guard(op, what).
 *   This module does not read allowedOps at all.
 * - Execution always uses an existing kernel command
 *   (bridge.execute(name, value)).
 *   This module does not access the editor model or implement actions such as bold.
 * - The same command therefore behaves consistently whether invoked from
 *   the ribbon, floating toolbar, properties panel or keyboard shortcut.
 *   This is not achieved by synchronizing four implementations; all four
 *   ultimately call the same invoke(id).
 */
```

The most important design statement is that **this module does not read `allowedOps` at all**.

This is not stylistic purity. It prevents a specific path of architectural drift:

```
Day 1: Add an if (allowedOps.includes(op)) check to the command bus
       as a seemingly harmless optimization.
Day 2: A panel reads allowedOps independently to disable a button early.
Day 3: The two checks diverge: one omits hasFeature, the other omits canWriteBack.
Result: A button appears enabled but is rejected when clicked, or a button
        appears disabled while the keyboard shortcut still works.
```

**Authorization must have one decision point.** A second check—even one intended only to provide an early indication—creates a maintenance risk.

Therefore, `guard(op, what)` is the only entry point. It is also responsible for providing the Chinese explanation, including why an operation is not allowed. The command bus does not add another message. If the explanation is maintained in two places, one will eventually be updated while the other is not.

### Why Keyboard Shortcuts Must Use the Unified Command Bus

The kernel's canvas-editor already has its own editing shortcuts (Ctrl+B/I/U/L/E/R/J, Ctrl+Z/Y, and others), and it executes them directly under the assumption that editing is permitted.

What happens if the application does not take control? Pressing Ctrl+S may open the browser's save dialog; pressing Ctrl+B may silently modify the document.

The value of this layer is **not to reimplement these actions**, but to insert a capability decision before the kernel receives them:

> If the current capability tier does not permit the operation, the kernel action must be intercepted **before it executes**, and the user must be given an explanation in Chinese.

This leads to three design trade-offs.

### Trade-off 1: After Allowing an Operation, Still Call `preventDefault + stopPropagation`

```js
if (ev.preventDefault) ev.preventDefault();
if (ev.stopPropagation) ev.stopPropagation();
```

The source comment explains:

> When the decision is **allow**, this layer executes the operation once itself (`invoke` → `run` → `bridge.execute`) and calls `preventDefault()` and `stopPropagation()`. It must not allow the kernel to execute the operation a second time. Applying bold twice cancels the effect.

This is easy to overlook. “Intercept a rejected operation” is intuitive; **intercepting an allowed operation after executing it** is the subtle source of bugs.

If a rejected operation is not executed, the user may simply see no response. If an allowed operation executes twice, pressing bold once may apply bold and then remove it again, making the shortcut appear broken.

The corresponding verification requires that the method referenced by `run` be **the same function** bound to the kernel shortcut (`executeBold` must be `executeBold`). The project checks this item by item in `tools/command_bus_smoke.cjs`.

### Trade-off 2: `bind: false` — Register Without Taking Control

```js
if (!c || !c.bind) return;              // register only; do not take control
```

This applies to keys already handled by the kernel, where this layer adds no value, such as Ctrl+F for search.

Why register them at all? For `list()` and discoverability in shortcut panels and help. **“This command exists” and “this layer owns the key binding” are different things.** The `bind` property makes the distinction explicit.

### Trade-off 3: Determine Shortcut Conflicts by Asking What the Kernel Key Does

> The criterion for a shortcut conflict is what the key **does in the kernel**, not whether the key is already occupied. Ctrl+J is used by the kernel for justified alignment. That is a real function, and this layer must not take the key away for a new feature.

The difference between the two criteria is:

- **“Is the key occupied?”** Any conflict causes the new feature to move to another key. Over time, the application may take away all of the kernel's editing shortcuts, invalidating the muscle memory users bring from Word.
- **“What does the key do?”** A key can be reused only when it has no real meaning in the product.

**General rule:** Keyboard shortcuts are a user asset, not an implementation detail. Taking a key away means asking users to relearn an established interaction.

### Implementation Risks and Verification

| Pitfall | Symptom | Verification |
|---|---|---|
| Do not call `stopPropagation` after allowing an operation | One bold shortcut appears to have no effect | Verify that `run` references the same function as the kernel binding |
| A panel reads `allowedOps` independently | Button appears enabled but is rejected, or disabled while the shortcut works | Search globally for `allowedOps`; allow it only in `capability-gate.js` |
| Determine conflicts by asking only whether a key is occupied | Kernel shortcuts are gradually taken over | Every conflict entry must state what the key actually does |
| Assume SAB is available under `file://` | Font pool enters the SAB branch and the entire page crashes | Check all states in `canShare()`; see [14.5](#ch-14-5) |
| Bridge method returns `undefined` | Initial page is blank because front-end `.catch()` fails | Every asynchronous bridge method must return a Promise |

---

## 14.7 Security Boundaries and Resource Limits for Document Inputs {#ch-14-7}

A document-processing engine should not assume that input files are trusted. Office documents, PDFs, ebooks and archive containers may contain malformed structures, oversized resources, recursive references or content that triggers parser defects. The objective of secure design is not to recover every malformed file. It is to bound input complexity and processing cost, isolate failures and prevent one task from damaging the host process or other tasks.

### Threat Surfaces and Defensive Layers

| Input or processing stage | Main risk | Recommended control |
|---|---|---|
| ZIP/OPC container | ZIP bombs, excessive entries, path traversal and duplicate entries | Bound entry count, per-entry and total decompressed size, and compression ratio; normalize paths and reject targets outside the package root |
| XML parsing | External entities, entity expansion, deep nesting and oversized text nodes | Disable external entities and network access; limit depth, node count and text length |
| PDF object graph | Cyclic references, object-stream expansion and recursive parsing | Set object-visit budgets, recursion limits and decoded-data limits |
| Images and fonts | Oversized dimensions and memory amplification during decoding | Validate dimensions, multiplication overflow and total byte budgets before allocating pixel buffers |
| External relationships and links | Unexpected network access and protocol abuse | Do not fetch external resources automatically; require explicit host authorization and target restrictions |
| Temporary files and export paths | Path traversal, symlink substitution and overwriting unintended files | Use controlled temporary directories, path normalization and safe file-creation semantics |

Compression ratio alone is not a sufficient ZIP-bomb detector. An attacker may use many small files, nested containers or expensive parsing structures to evade a single threshold. Bound compressed input size, total decompressed size, entry count, individual entry size, nesting depth and parsing time together. Check for integer overflow before every cumulative addition or multiplication.

### Resource Budgets and Failure Isolation

Resource limits should cover the entire document task, not just individual parser functions. A unified task context should constrain at least:

- Input bytes and cumulative decompressed bytes;
- Container entries, XML nodes, PDF objects and recursion depth;
- Total image pixels, decoded font bytes and cache occupancy;
- Total time spent parsing, laying out, rendering and exporting;
- Temporary storage and concurrent task count.

Budget exhaustion should return a distinguishable error, such as input limit exceeded, decompression budget exhausted, recursion limit exceeded or task cancelled. Do not disguise a resource-limit error as “unsupported file format”; callers need to know whether to reject the input, adjust policy or retry later.

For untrusted documents, in-process timeouts and cancellation do not fully replace operating-system isolation. If the parser includes native libraries, complex decoders or legacy compatibility code, high-risk processing can run in a restricted child process with limits on memory, CPU, filesystem access and network permissions. After the child exits, the host must reclaim temporary resources and associate the failure with the specific task so that other sessions remain unaffected.

### Security Testing and Admission Criteria

Security tests should cover valid samples, boundary cases and deliberately malformed or hostile samples. In addition to format correctness, verify that resource limits are enforced:

1. For excessive entry counts, extreme compression ratios and nested archives, verify termination within the configured budget.
2. For package entries containing path-traversal segments, verify that output paths cannot escape the target directory.
3. For external entities, external relationships and malicious URLs, verify that parsing performs no unauthorized network access.
4. For extreme image dimensions and malformed font tables, verify that overflow checks occur before memory allocation.
5. For deeply nested structures, cyclic references and truncated files, verify diagnosable errors without loss of process control.
6. For cancelled and timed-out tasks, verify release of goroutines, file handles, temporary files and cache references.

Record sample hashes, construction methods, resource budgets, runtime environment and observed peaks. For hostile samples in a public repository, prefer storing generators or minimized reproductions, and assess the risks of distributing the original payload.


## 14.8 Evidence Chains and Release Gates for Experimental Claims {#ch-14-8}

Performance figures, fidelity conclusions and compatibility judgments are reproducible only when they can be traced to specific samples, runtime environments and code revisions. A single elapsed-time measurement or a pair of screenshots is not sufficient evidence for a general engineering claim. This section defines a minimum evidence chain so that one-off observations are not presented as stable properties.

### Minimum Experimental Record

Every experiment used to support a claim in the book should record at least:

| Record | Required information | Purpose |
|---|---|---|
| Sample identity | File name or sample ID, SHA-256, source and authorization status | Identify the input and establish lawful reuse |
| Runtime environment | OS, CPU, memory, Go version, dependency versions and relevant environment variables | Define the scope of the result |
| Code identity | Repository, commit, build flags and working-tree state | Identify the implementation under test |
| Workload | Key scale measures such as pages, object counts, image dimensions and formula counts | Explain input complexity |
| Measurement definition | Cold or warm run, timing boundaries, warm-up count, repetitions and statistical method | Keep metric semantics stable |
| Raw results | Per-run measurements, errors and anomalies, not only averages | Enable recalculation and outlier analysis |
| Correctness gate | Output structure, page count, key properties and fidelity assertions | Prevent performance gains obtained through regressions |
| Analysis | Control group, changed variable, attribution and known limitations | Distinguish correlation from causal explanation |

A sample hash identifies bytes; it does not replace provenance, authorization or sensitive-data review. For restricted documents, a sanitized minimal sample or generator may be published while the original sample remains in a controlled environment.

### Measurement and Statistical Method

For elapsed time, memory and allocation metrics, retain individual run results and state whether the reported statistic is a mean, median, percentile or peak. Repetitions should be sufficient to identify environmental noise. If the sample size cannot support a stable percentile estimate, do not report a seemingly precise P95. Measure cold starts and warm runs separately rather than combining them into one average.

Performance comparisons should hold the workload and correctness gates constant while changing one principal factor at a time. If the algorithm, cache policy and input sample all change together, the benefit cannot be reliably attributed to one modification. Record machine load for shared environments. When noise is on the same scale as the expected gain, downgrade the conclusion to an observation.

### Evidence Levels and Release Gates

Experimental claims can be classified into three levels:

- **Reproducible result**: sample, code, environment and raw measurements are available, and independent repetitions remain within a predefined tolerance;
- **Observational result**: basic records exist, but repetitions, environmental controls or sample coverage are insufficient to support a general conclusion;
- **Design expectation**: derived from complexity analysis, architectural reasoning or a target, but not yet measured. It must not be presented as an achieved performance gain.

Before publication, inspect every percentage, speedup factor, elapsed-time figure and memory figure in the text and verify that it links to an experimental record. Remove figures without an evidence chain, replace them with qualitative descriptions, or explicitly label them as historical observations that cannot be reproduced. Performance gains must also pass correctness gates on the same inputs. If page count, structure or fidelity changes, explain the difference before treating the comparison as valid.

## Chapter Summary

1. Fidelity tests should **assert semantic and layout metrics** (Y coordinates, line counts and page boundaries). Screenshots are supplementary; floating-point values require tolerances.
2. Three probe principles: **in-page self-checks, inspect state before writing readiness conditions, and use progress files to narrow the failure location**.
3. Three rules for test instrumentation: **return Promises, replace the references actually held by the page, and account for `addInitScript` running again on every navigation**.
4. Benchmark procedure: **establish a baseline, use pprof, change one factor and measure again**. Use input-size doubling and time growth as an initial complexity diagnostic.
5. Common failures can be grouped into seven categories: three-state values, encoding switches, index spaces, lifecycles, asynchronous contracts, boundary sentinels and recursive state.
6. **Zero-copy is a correctness concern as well as a performance optimization.** Unmodified entries should retain their compressed bytes through `CreateRaw`/`OpenRaw`; otherwise, byte-level comparisons become unreliable.
7. **Whether pooled elements need clearing depends on whether they retain references to external objects.** Cache budgets may be based on time, entry count or bytes, and eviction is not the same as invalidation.
8. Multiple hosts should share a single command-dispatch and capability-decision entry point. The default behavior and propagation of keyboard events must follow the command execution policy explicitly.
9. Untrusted documents require resource budgets across parsing, decompression, rendering and export, together with tests for failure isolation and cleanup after cancellation.
10. Performance and fidelity claims should link to sample hashes, code revisions, runtime environments, measurement definitions and per-run raw data. When evidence is insufficient, downgrade the claim to an observation or design expectation.

Volume III concludes here. The next section begins **Volume IV: The AI-Native Document Kernel and Implementation Challenges**. [Chapter 15]({{ '/en/office-kernel/part14-ai-bridge.html' | relative_url }}) examines the bridge between a deterministic kernel and probabilistic models.
