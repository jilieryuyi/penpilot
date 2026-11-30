---
title: "Chapter 17 — Document Transactions, Diffs and Human–Machine Collaboration"
sub: "17"
vol: "Volume V · The AI-Native Document Kernel"
vol_short: "Volume V · The AI-Native Kernel"
order: 16
book: true
lang: en
date: "2026-11-28"
desc: "Covers transaction boundaries, rollback scope, byte-, structure- and pixel-level comparison, and reviewable human–machine editing workflows."
tags: ["Office", "Document Engine", "AI", "Transactions"]
nav_prev: "/en/office-kernel/part15-agent-tools.html"
nav_prev_title: "Chapter 16 — Agent Tool Interfaces and Execution Control"
nav_next: "/en/office-kernel/part17-architecture-perf.html"
nav_next_title: "Chapter 18 — Architecture Evolution and Performance Optimization"
level: "Advanced"
prereq: "Chapter 16"
goals:
  - "Define transaction boundaries and the coverage of rollback mechanisms for batch editing"
  - "Establish byte-, structure- and pixel-level comparison methods and their appropriate uses"
  - "Design proposal review, operation authorization and proposal-expiration mechanisms for auditable human–machine collaboration"
---

# Chapter 17 — Document Transactions, Diffs and Human–Machine Collaboration

The preceding chapter introduced execution constraints during model invocation. This chapter turns to the execution of document modifications and discusses transaction control, result verification and user-confirmation mechanisms. It focuses on three areas:

1. **Atomicity of modifications:** define transaction boundaries, commit conditions and the scope covered by rollback.
2. **Verification of modification results:** use byte-, structure- and pixel-level comparison to examine package data, document structure and visual output separately.
3. **Human–machine collaboration:** manage modification proposals, user authorization and proposal validity so that document changes remain reviewable and confirmable.

These mechanisms must be verified against concrete data structures and failure scenarios. Transaction rollback is constrained by the scope of its compensating actions; byte differences do not directly represent document semantics; and pixel differences may be affected by fonts, rendering engines and runtime environments.

> **Concept reference:** The scope of transaction boundaries is described in [Core Concept 8]({{ '/en/office-kernel/mental-models.html#mm-8' | relative_url }}). Rollback can cover only the state within its compensation boundary; acceptance criteria likewise cover only the properties that are measured.

---

## 17.1 Transaction Boundaries and Atomicity for Batch Editing {#ch-17-1}

![Figure 17-1]({{ '/en/office-kernel/assets/fig-17-1-landing-gates.svg' | relative_url }})

*Figure 17-1. Execution controls for document modification: capability checks, exclusivity checks, revision validation, operation application and whole-batch rollback.*

### Engineering Problem: Exclusive Execution for Revision-Acceptance Operations

Consider a batch containing both “accept revisions for characters 3 through 9” and “center-align paragraph 40,” submitted in one request.

The request may succeed at the execution level, but the operation semantics are unsafe and the problem may not be detected by ordinary error handling:

> **Accepting revisions** is not simply a matter of deleting several `w:ins` tags. It reconstructs the `body` Element tree from the revision tree. This changes block indexes, run indexes and the length of the CE character stream. A subsequent `splice` operation in the same batch may therefore use character indexes that now point to different content.

The underlying issue is that **one operation can change the addressing basis on which another operation depends**.

Atomicity alone cannot solve this problem. Atomicity guarantees that all operations in a batch succeed or that the batch is rolled back. Here, every operation may execute successfully while a later operation modifies the wrong location.

The system therefore enforces an exclusivity rule:

```go
// If a document-level operation is mixed with other operations,
// reject the entire batch.
func editorEditCheckExclusive(ops []editorEditOp) error {
    if len(ops) < 2 { return nil } // A single operation needs no batch-exclusivity check.
    ...
}
```

### Three Categories of Exclusivity Constraints

The ten conditions in `editorEditCheckExclusive` can be grouped into three categories:

| Category | Criterion | Operations |
|---|---|---|
| **A. Changes the addressing basis** | Later operation indexes, page numbers or slide numbers may shift | `revision`, `reorderBlocks`, `pageDelete`, `pageSize`, `slideAdd`, `slideDelete`, `slideMove` |
| **B. Modifies parts outside rollback coverage** | The compensation mechanism cannot restore the modified parts | `sectionHF`, `comment` |
| **C. Order changes the result** | Operations may overwrite one another, and the receipt cannot explain which operation determined the final state | `themePalette` |

**Category A may fail silently.** The error message should explain that the page and text may still exist and the request may return success, even though the actual modification has shifted away from its intended target. Merely saying “split this into two requests” does not explain why the constraint exists.

**Category B is determined by the coverage of the rollback function, not by the perceived risk of the operation.**

For example, `sectionHF` may create, rewrite or delete `word/headerN.xml`, `footerN.xml`, `[Content_Types].xml` and `document.xml.rels`. However, `RollbackBatch` compensates only for the body block tree and character-stream mapping. The other parts may remain in the package as orphaned resources, potentially causing Word to report that the file is damaged.

Comments have a similar constraint:

> A comment modifies both the body anchor and `word/comments.xml`. If another operation in the batch fails, `RollbackBatch` can restore the anchor but cannot remove the corresponding entry from the comments part. A comment operation must therefore be submitted as its own batch.

**Category C concerns whether the final state can be explained.**

Changing a theme palette modifies `a:clrScheme`, affecting every `schemeClr` reference in the document. If the same batch also contains a color change through `shapeStyle` or another `themePalette` operation, the final color depends on execution order. If the receipt does not preserve enough information to explain that order, the operations should not be combined.

### Execution Sequence: Atomic Batch, Exclusivity and Pre-Commit Validation

The complete execution path has four gates, in this order:

```
1. Capability gate:
   A batch without permission must be rejected before partial application.

2. Exclusivity declaration:
   editorEditCheckExclusive (a batch with fewer than two operations passes).

3. Revision validation:
   If the document changed after target resolution, the indexes used by
   the batch are invalid. Do not apply the batch.

4. ApplyEditOps:
   Apply atomically and use RollbackBatch for compensation on failure.
```

Step 3 is critical. If the document changes after target resolution, the operation indexes may no longer refer to the intended content. The conflict should be returned to the logic layer, which can resolve the targets again and retry once.

Without this check, a serious failure can occur: **the request returns HTTP 200, the revision number increases normally, but the actual modification affects text that was not the intended target.**

This demonstrates why a successful HTTP status is not sufficient evidence that a document modification is correct. Version consistency and result verification are also required.

### Snapshot Granularity Must Match the Scope of an Operation

The spreadsheet snapshot strategy illustrates the principle of matching snapshot granularity to the affected state:

```go
// Cell values/styles       → per-cell snapshot (before []CellEditSnapshot)
// Row heights/column widths → snapshot the affected dimensions (dimBefore)
// Merges/filters             → snapshot the relevant table-level structure
// Row/column insert/delete,
// sort and conditional formats → snapshot the whole worksheet
```

**Row or column insertion and deletion require a snapshot of the entire worksheet.** These operations change the coordinate mapping for the entire sheet. A per-cell snapshot records content at original coordinates, but those coordinates may refer to different cells after the structural change. Restoring values by the old coordinates may overwrite unrelated content and create the appearance of a partially successful rollback.

Sorting also requires a whole-sheet snapshot. Although cell coordinates remain unchanged, row-level properties move with the row:

> `@ht`, `@hidden` and `@outlineLevel` move together with row content. `SortRange` has whole-row movement semantics. Restoring only the `<c>` cell elements leaves row properties at their new positions, so after undo the content returns but the row heights do not.

Conditional-formatting changes should also use snapshots rather than attempting to delete only newly added rules. `AddConditionalFormat` may allocate a new `Priority`, merge a rule into an existing node with the same `sqref`, or append a style entry to `dxfs`. Reconstructing all three original states is more complex than restoring a snapshot.

> **General principle:** Undo can be implemented by replaying inverse operations or restoring a complete snapshot. When one operation causes multiple internal state changes that callers cannot directly observe, snapshot restoration should be considered first.

### Implementation Risks and Verification

**Problem 1: Detecting a conflict during execution and then attempting rollback.** Some modifications may already have been written, including changes to parts outside rollback coverage. Exclusivity constraints must therefore be declared and checked before operation application.

**Problem 2: Removing the `len(ops) < 2` early return.** The check allows a valid standalone operation, such as `pageDelete`, to execute without being rejected simply because it is an exclusive operation.

**Verification:** For every exclusivity condition, write tests for both mixed-batch rejection and standalone-operation acceptance. Without both cases, a test may fail to distinguish correct exclusivity enforcement from unconditional rejection.

---

## 17.2 Rollback Scope and Consistency Constraints {#ch-17-2}

### Engineering Problem: What Does `RollbackBatch` Actually Restore?

A common misconception is that `RollbackBatch()` completely reverses every modification in the current batch. In the implementation described here, it covers only specific structures and document parts:

| Modified data | Covered by current compensation |
|---|---|
| Body block tree (Element tree for `document.xml`) | Yes |
| Character-stream mapping (CE indexes) | Yes |
| `word/headerN.xml` / `footerN.xml` | No |
| `[Content_Types].xml` | No |
| `document.xml.rels` | No |
| `word/comments.xml` | No |

This is the basis for Category B in [17.1](#ch-17-1). The corresponding operations require exclusive execution not necessarily because they are inherently high-risk, but because the current compensation mechanism cannot fully reverse their effects.

The comment-related case is particularly clear:

> A comment modifies both a body anchor and `word/comments.xml`. If another operation in the same batch fails, `RollbackBatch` can restore the anchor but cannot remove the entry from the comments part. A comment operation must therefore be submitted as its own batch.

A subtle failure state can result: the body comment anchor is rolled back, but the corresponding entry remains in `comments.xml`. Word may not report a file error, yet the package contains an orphaned comment record.

### Data Structures: Dedicated Snapshot Types

Destructive spreadsheet operations use dedicated snapshot types:

```go
structBefore map[int]xlsx.SheetStructSnapshot
condBefore   map[int]xlsx.ConditionalFormatSnapshot
filterBefore map[int]xlsx.FilterSnapshot
mergeBefore  ...
snap         *xlsx.SheetDeleteSnapshot
chartBefore  map[int]*xlsx.ChartInsertSnapshot
```

Their purposes are:

| Snapshot | Coverage |
|---|---|
| `SheetStructSnapshot` | Row/column insertion or deletion and sorting |
| `ConditionalFormatSnapshot` | Conditional-formatting rules, including Priority and dxfs |
| `FilterSnapshot` | Filter state, including which rows originally existed |
| Merge snapshot | Merged regions |
| `SheetDeleteSnapshot` | Sheet deletion, including parts, relationships and Content Types overrides |
| `ChartInsertSnapshot` | Chart insertion, including worksheet name and the number of anchors before insertion |

The corresponding presentation-side structure is `pptx.PictureSnapshot`, which stores the complete original bytes when an image is replaced.

Dedicated snapshot types are used instead of a generic `map[string][]byte` because a snapshot must express **state semantics**, not merely preserve bytes. For example, `ChartInsertSnapshot` records the number of anchors before insertion so that rollback can identify exactly which objects need to be removed.

### Execution Flow: Maintaining Session-State Consistency

Calling `RollbackBatch` is not sufficient by itself. The session must also update its derived state. The implementation uses the same cleanup sequence as a successful write-back through `commitDocumentLocked`:

- Rebuild the document source.
- Clear page blocks, page boxes, CE snapshots, topology caches and semantic indexes.
- Increment the revision.
- Broadcast a reset so that the front end retrieves the restored body again.

If any of these steps is omitted, the interface may continue to display the old document without reporting an explicit error.

This is a general problem in derived-state management: caches and indexes are not authoritative data sources. An inconsistent cache may not trigger an error, but it can cause the interface to display stale content.

Similarly, after a batch is applied, `settleEditLocked` performs six tasks:

```
Move page boxes
Invalidate page blocks
Rebuild page-height information
Invalidate CE snapshots
Advance the revision
Broadcast reset when geometry has changed
```

The `undo()` implementation has another constraint:

> Undo should call `UndoEdit`; it should not construct a new batch of inverse operations. The undo stack already stores the inverse operations recorded by the server. Constructing inverse operations again would require recalculating every index and could introduce addressing-offset errors.

### Baseline Copies During Persistence

A further constraint applies to save and snapshot paths:

> The writer directly modifies OPC parts in the baseline package. Copy the source data first so that the writer does not modify the original copy held by the session.

In-place OPC updates can avoid rebuilding the entire package, but they also mean that the writer changes the data supplied to it. If the write-back fails, the session's document copy may already be partially modified.

Use a copy such as `source = append([]byte(nil), source...)` and perform write-back on that copy. This isolates the session's original data from side effects caused by a failed write.

### Implementation Risks and Verification

**Problem 1: Treating a successful rollback return value as proof that the entire document state has been restored.** The body may be restored while related parts remain modified. Reopen and parse the package after rollback; use the package-integrity checks described in [14.2]({{ '/en/office-kernel/part13-methodology.html#ch-14-2' | relative_url }}), including `editorOoxmlMemCheckPackage`.

**Problem 2: Failing to update `revision` after undo.** `undo()` must also execute `settleEditLocked`. If the front end does not receive the new revision, it may continue displaying stale content. Because a failure-path message frame may not carry the revision, obtain the current value through `currentRevision()`.

**Problem 3: Relaxing authorization because an operation can be undone.** The undo stack has a length limit and does not persist across sessions. Reversibility is not a reason to relax authorization requirements; continue to follow [16.2](part15-agent-tools.html#ch-16-2).

**Verification:** For each snapshot type, test the complete sequence: modify, undo, reopen and parse the package, then compare every relevant field. A test that checks only whether undo returned without an error is insufficient.

---

## 17.3 Byte-, Structure- and Pixel-Level Difference Comparison {#ch-17-3}

Verification of modification results requires different levels of comparison. Each method examines a different object and supports a different conclusion. Byte-, structure- and pixel-level differences should therefore be recorded separately.

![Figure 17-3]({{ '/en/office-kernel/assets/fig-17-3-three-ledgers.svg' | relative_url }})

*Figure 17-3. Three levels of document comparison: bytes, structure and pixels.*

### Byte-Level Comparison: Changes to Package Parts

Purpose: determine whether the save operation changed only the expected package parts.

Three issues matter:

1. **ZIP timestamps change.** Repackaging identical content may still produce different bytes. Byte equality is therefore not the criterion; the relevant question is **which entries changed**.
2. **Compressed bytes are not generally comparable after recompression.** This is one reason for using raw-byte pass-through in [3.1]({{ '/en/office-kernel/part02-foundation.html#ch-3-1' | relative_url }}). Unchanged entries are copied with `OpenRaw` and `CreateRaw`, avoiding recompression and allowing their CRCs and compressed bytes to be compared directly.
3. **The order of entries in `[Content_Types].xml` may change without changing semantics.** To determine whether parts were added, compare the set of declarations rather than their textual order.

This level answers whether the package-level change scope is correct—for example, whether an unexpected header part was modified.

### Structure-Level Comparison: Element Trees and Cell JSON Patches

Purpose: determine whether document structure and content have the intended values.

A structure-level diff can identify the exact document element and property that changed:

```
Before: Paragraph 3 | Run | "Chapter 3 — Format Classification"
        Expected pPr/@jc = "center"

After:  Paragraph 3 | Run | "Chapter 3 — Format Classification"
        Actual pPr/@jc = "center"
```

Structural comparison can locate changes to paragraphs, text runs and their properties without being directly affected by font rasterization differences. AI execution receipts and user-facing change summaries should therefore provide structured modification information rather than requiring users to infer changes from bytes or screenshots.

### Pixel-Level Comparison: RasterDiff

Purpose: evaluate visual consistency between rendered output and a baseline image.

```go
const (
    FidelityPixelTolerance = 8      // A channel difference greater than 8 counts as a visibly incorrect pixel.
    FidelityMaxBadRatio    = 0.005  // Maximum ratio of visibly different pixels: 0.5%.
    FidelityMaxMeanDelta   = 2.0    // Maximum average per-channel deviation across the page.
)

type RasterDiff struct {
    Width, Height int
    Pixels        int
    BadPixels     int
    MaxDelta      int
    MeanDelta     float64
    BadRatio      float64
    SizeMismatch  bool
}
```

The three thresholds detect different types of visual differences:

| Threshold | Main purpose | Basis |
|---|---|---|
| `PixelTolerance = 8` | Minor anti-aliasing and path-flattening differences | Reconstructed display paths may differ slightly in flattened point sequences. Observed differences were in the range 1–6; differences above 8 are treated as rendering errors. |
| `MaxBadRatio = 0.5%` | Large contiguous differences, typically caused by font fallback | The replay environment may lack the original PDF font's CMap and have only the base font name. Above 0.5%, the page may look sufficiently different that raster fallback is preferable. |
| `MaxMeanDelta = 2.0` | A small number of pixels that are each slightly different, such as a persistent color or positional shift | The first two thresholds focus on pixels with large differences and may miss a widespread but subtle deviation. |

The third threshold is easy to overlook in simplified tests because it rarely triggers on a single-page sample. In real PDFs, however, it can identify an overall deviation that the first two metrics do not capture.

The fallback decision is:

```go
func (d RasterDiff) NeedsRasterFallback() bool {
    if d.SizeMismatch || d.Pixels == 0 { return true } // Different dimensions: comparison is not trustworthy.
    return d.BadRatio > FidelityMaxBadRatio || d.MeanDelta > FidelityMaxMeanDelta
}
```

A `SizeMismatch` must make the comparison invalid rather than being ignored. If the images have different dimensions, they are not directly comparable pixel by pixel and the result must not be treated as zero difference.

### Responsibilities of the Three Comparison Levels

| Comparison | Can answer | Cannot answer |
|---|---|---|
| Bytes | Was the change scope correct? Which package parts changed? | Was the content of the change correct? |
| Structure | Was the content correct? Which property of which paragraph changed? | Does the rendered result look the same? |
| Pixels | Does the page look the same? | **Where** is the semantic error, and why did it occur? |

The three comparison levels cannot replace one another. If `raster_diff` fails, a byte-level diff cannot locate the visual deviation. First identify the affected page, then compare its display list to narrow the problem.

### Implementation Risks and Verification

**Pitfall 1: Use byte diff to decide whether a document changed.** ZIP timestamps alone may make the bytes differ.

**Pitfall 2: Use pixel diff to decide whether a modification is semantically correct.** Font fallback may make an entire page appear different even when the semantic modification is correct.

**Pitfall 3: Test `BadRatio` but omit `MeanDelta`.** A small but widespread shift may not trigger the first metric.

**Verification:** When thresholds are changed, update the expected results in the PDF-fidelity test samples. These requirements must be enforced through automated tests, not only source comments.

---

## 17.4 Human–Machine Collaboration and Proposal-State Management {#ch-17-4}

### Engineering Problem: Managing the Application State of a Proposal

A proposal (see [15.3]({{ '/en/office-kernel/part14-ai-bridge.html#ch-15-3' | relative_url }})) is presented in the interface as proposed text and an Apply action. Its availability is not simply enabled or disabled; four states must be distinguished:

| State | Condition | Interface |
|---|---|---|
| Available | The document version referenced by the proposal is still current | Show Apply |
| **Expired** | The document has changed and its revision no longer matches | Disable or show “Document has changed” |
| **Unavailable after history replay** | The server sets `e.Doc = nil` | No Apply button after refresh; intentional |
| Dismissed | The user selects Ignore | Collapse the proposal |

The third state is intentional:

> Historical replay records do not contain `doc` because the server sets `e.Doc` to `nil`. Therefore, after a page refresh, the corresponding Apply button is not displayed.

The reason is the same as in [16.3](part15-agent-tools.html#ch-16-3): **a proposal's applicability is time-dependent**. Persisted history should retain the historical proposal content, but that does not mean the proposal is still valid for the current document version.

### Model Invocation and Exclusivity Constraints

The exclusivity checks in [17.1](#ch-17-1) have a direct consequence for AI operations: **exclusive operations must be submitted separately and must not be combined with other operations in one batch**.

If the model submits “accept all revisions” and “center-align the heading” in the same batch, the system returns a constraint such as:

```
accept_revision must be submitted as a separate batch.
Please split the request into two operations.
```

The error message explains the constraint and enables the model to adjust its next request. This follows the principle in [16.1](part15-agent-tools.html#ch-16-1): an error should provide facts and constraints rather than decide the next action for the caller.

If the error says only “invalid parameters,” the model lacks the information needed to correct the request and may repeat ineffective calls.

### What the User Reviews: The Operation List

One possible design is to ask the user to approve every tool call. However, a task may involve dozens of calls, most of which are read-only queries. Requesting confirmation for each call increases review overhead and makes it difficult to maintain a coherent workflow.

This design places human review **after the operation list has been generated but before modifications are applied**:

```
Model loop (many read-only calls; results can be discarded)
        ↓
Generate an operation list
        ↓
Human reviews the list: what will change, and to what?
        ↓
Apply
        ↓
Atomic batch + exclusivity checks + revision validation
        ↓
On failure: rollback and report accurately
```

This creates three distinct responsibilities:

- **Model invocation layer:** generates the operation list, which remains subject to review.
- **User:** reviews and confirms the operation list.
- **Execution layer:** applies the operations within the defined transaction boundary and performs compensation on failure.

### Implementation Risks and Verification

**Problem 1: Automatically applying an expired proposal to a newer version.** After document content changes, the same text or address may refer to a different location. Automatically reusing the old proposal may modify the wrong target.

**Problem 2: Showing an Apply button after history replay.** The front end may request a `doc` payload that no longer exists, making the operation impossible. Hiding an unavailable action is preferable to presenting a non-functional button.

**Problem 3: Requesting human confirmation for every tool call.** Frequent prompts increase interaction overhead and may encourage users to confirm mechanically, reducing the effectiveness of review.

**Verification:** Create tests for each proposal state. An expired-state test should construct a real content conflict—for example, modify the document after target resolution, then restore the text. If a revision-number change alone triggers expiration even though the relevant content has not conflicted, the expiration condition may be too coarse.

---

## 17.5 Concurrent Modifications, Revision Checks and Conflict Handling {#ch-17-5}

Atomicity of a batch edit defines the commit boundary within one batch. It does not, by itself, solve concurrent modifications by multiple callers. An editor, automation script and AI tool may read the same document revision and submit changes at different times. Without a version check at commit time, a later operation may overwrite an earlier result or continue using paragraph, character or object positions that are no longer valid.

### Optimistic Concurrency Control

A basic approach for document-editing APIs is optimistic concurrency control: return the document revision on read, require the caller to provide that revision on write, and apply the operation only if the current revision still matches the request's baseline.

The conceptual flow is:

~~~text
Read document → revision = 42
Caller prepares operations based on revision 42
Submit operations (expectedRevision = 42)
Server compares the current revision inside the commit lock
  Match: validate and apply the batch; on success revision = 43
  Mismatch: reject and return the conflict and current revision
~~~

The revision comparison and operation application must occur in the same critical section, or be protected by an equivalent atomic transaction mechanism. If the lock is released after checking the revision but before applying the operation, another caller may commit in between, creating a time-of-check/time-of-use race.

A revision should increase monotonically and be bound to a specific document session or document identity. Process start time or a client-local counter is not a sufficient version authority. The lifecycle of the revision must also be defined when a document is reopened, a session is switched or a snapshot is restored.

### Conflict Classes and Resolution Policies

Not every conflict is suitable for automatic merging. At minimum, distinguish the following cases:

| Conflict type | Example | Recommended handling |
|---|---|---|
| Stale position | One caller inserts a paragraph while another still uses an old block index | Reject the stale positional operation and relocate the target before resubmission |
| Property race | Two callers change alignment on the same paragraph | Return a property conflict for policy- or user-level resolution |
| Structural race | One caller deletes a table while another edits one of its cells | Do not replay automatically; require a fresh structural read |
| Resource race | Two callers replace the same image or chart | Compare resource versions and target-object identity |
| Commutative operations | Independent changes to distinct, stable-identity objects | Merge only when dependencies prove that the operations commute |

Automatic retry is not equivalent to conflict resolution. For position-based operations, the server must not apply old indices to a newer document after a revision mismatch. If relocation is supported, use stable object identity, structural paths and necessary context checks to resolve the target again. The result should be confirmed by the caller or applied under an explicit policy.

### The Separate Roles of Idempotency Keys and Revisions

A revision determines whether a request's document baseline is still current. An idempotency key determines whether the same logical request has already been executed. They solve different problems and cannot replace one another.

| Field | Question answered | Typical use |
|---|---|---|
| expectedRevision | Is the request based on the current document version? | Prevent stale operations from overwriting newer state |
| idempotencyKey | Has this request already been submitted? | Safe retry after a network timeout |
| operationId | What is the identity of an individual operation? | Diff records, undo and diagnostic tracing |

An idempotency record should be bound to caller identity, document session and request digest. Reusing the same key with different request content must return a conflict rather than replaying a previous result. The retention period and persistence scope must also be defined. Whether deduplication survives a process restart depends on the storage boundary implemented by the system.


## 17.6 Batch Atomicity, Compensating Rollback and Durable Commit {#ch-17-6}

“Batch atomicity,” “successful rollback” and “successful save” describe guarantees at different layers. They may be implemented by different components and may have different scopes. If an API returns only a generic success or failure, callers may incorrectly assume that the in-memory model, file package and external side effects have all committed together.

### Three Distinct Guarantee Levels

| Layer | Required guarantee | What must not be inferred |
|---|---|---|
| In-memory batch atomicity | All model operations take effect, or failure restores the state from before the batch | That the file has been written to disk |
| Compensating rollback | Reversible changes are undone through inverse operations or snapshot restoration | That every external side effect can be reversed |
| Durable commit | The output file or storage transaction reaches its defined commit state | That external notifications, indexes and caches are already synchronized |

Compensating rollback is not equivalent to a database transaction. If an operation has already sent a network request, written to external storage or invoked an irreversible callback, it can only be handled through a compensating action or manual recovery unless that side effect is part of the transaction protocol.

### Commit Boundaries for File Saving

File saving should distinguish at least three stages: generating a temporary result, validating it and replacing the target file. On file systems that support atomic replacement, a strategy may use a temporary file in the same directory, write it completely, flush required data and then atomically replace the target. The actual guarantee depends on the operating system, file system and open-handle semantics; it must not be described as an absolute guarantee across all platforms.

The save procedure should define behavior for these failure points:

1. If serialization or compression fails, the original target remains unchanged.
2. If writing or flushing the temporary file fails, an incomplete file must not become the final result.
3. If target replacement fails, retain a recoverable old version or report an explicit state.
4. If replacement succeeds but a later index, cache or notification step fails, report that persistence has committed while derived state requires repair. Do not report the entire save as failed and blindly retry it.

A database backend should use the transaction and commit semantics of that database. Ordinary file output should define its own temporary-file, flush and replacement strategy. The two must not share an undifferentiated definition of “transaction succeeded.”

### State and Recovery Records

A useful state model distinguishes at least **prepared**, **applied**, **persisted** and **published**. These indicate that an operation has been prepared, applied to the in-memory model, committed to persistent storage, and published to derived state or notification channels, respectively. Recovery should depend on the last confirmed stage: in-memory changes may be rolled back; a committed file cannot be described as undone merely by restoring an in-memory snapshot; and notification failures should enter a retryable publication queue or an explicit repair process.

If the process may crash at any stage, record enough information to identify the target document, revision, temporary file and commit stage. Recovery code must determine whether a temporary file is incomplete, a validated result awaiting commit, or an orphan with no remaining owner. Cleanup must not delete the only recoverable old version.

### Verification

- Inject failures at each save stage and verify target-file and in-memory revision state;
- Simulate process crashes during temporary-file writing, flushing and replacement;
- Verify that the old file remains readable after replacement failure and that temporary artifacts are identifiable;
- Verify that notification failure after durable commit does not cause document changes to be applied twice;
- For each external side effect, state whether it is reversible, supports idempotent retry or requires compensation.

The stage names in this section are a proposed state model. They do not imply that the repository already implements a persistence journal or crash-recovery protocol. Actual guarantees must be based on the target platform's file-system semantics and the concrete storage implementation.

## Chapter Summary

1. **Batch atomicity alone is insufficient.** Operations within a batch may change the addressing basis used by later operations. Certain document-level operations must therefore run exclusively.
2. Exclusivity constraints fall into three categories: changing the addressing basis, modifying parts outside rollback coverage, and producing order-dependent final states.
3. **Rollback coverage must be explicit.** The current compensation mechanism covers the body block tree and character-stream mapping, but not headers, footers, Content Types, relationship files or the comments part.
4. **Snapshot granularity should match the scope of an operation.** Per-cell snapshots are suitable for cell-value changes; operations that alter coordinates or overall ordering require a whole-sheet snapshot.
5. **A successful request does not prove that the modification is correct.** A request may return successfully and increment the revision while modifying the wrong text. Validate the revision before applying operations.
6. Derived state must also be kept consistent. Cache and index invalidation may not produce explicit errors, yet can cause stale content to remain visible. After modification or restoration, update the corresponding state and notify the front end.
7. The three comparison levels have distinct responsibilities: byte-level comparison checks which package parts changed, structure-level comparison checks content and properties, and pixel-level comparison evaluates visual consistency.
8. **Proposals have a limited validity period.** Expired proposals and historical replay records require different state handling. Do not expose an Apply action for a proposal that can no longer be executed.

The main chapters conclude here. The remaining material consists of the [appendices]({{ '/en/office-kernel/appendix.html' | relative_url }}) (terminology, measurement units, format-identification decision trees and failure-reference tables), together with the supplementary [Core Concepts]({{ '/en/office-kernel/mental-models.html' | relative_url }}) and [Failure Analyses]({{ '/en/office-kernel/postmortems.html' | relative_url }}) sections.
