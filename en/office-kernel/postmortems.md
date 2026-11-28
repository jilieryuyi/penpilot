---
title: "Typical Failure Analyses"
sub: "Case Studies"
vol: "Preface"
vol_short: "Preface"
order: -1
book: true
lang: en
level: "Advanced"
date: "2026-11-27"
desc: "Nine case studies examining symptoms, diagnostic procedures, root causes, corrective actions and verification evidence."
tags: ["Office", "Document Engine"]
prereq: "Chapters 1–3"
goals:
  - "Learn a systematic method for diagnosing failures, from observed symptoms and cause analysis to corrective action and verification"
  - "Understand the causes of common misdiagnoses and how they affect fault localization"
---

# Typical Failure Analyses

> **Navigation:** [English contents]({{ '/en/catalog.html' | relative_url }}) · [Core Concepts]({{ '/en/office-kernel/mental-models.html' | relative_url }})
> **About these cases:** Each case presents the symptom, initial diagnosis, key evidence, root cause, corrective action and verification basis. The cases use actual diagnostic processes to explain how to narrow the scope of a problem, test initial assumptions and establish reproducible verification methods.

Markers:

- **Observed case:** A failure that actually occurred in this repository and was investigated. The file names, constants or test names can be checked against the source code.
- **Reasoned case:** The relevant mechanism and implementation exist, but the specific failure scenario is a constructed example based on that mechanism.

**Failure-analysis method:**

1. **Quantify the symptom before proposing a cause.** For example, changing “slightly misaligned” to “shifted 26 pt to the left” narrows the investigation from the overall layout pipeline to a specific character-width calculation.
2. **Pay attention to counterexamples and unexpected behavior.** For example, “existing cells are not affected” helps distinguish the normal path from the abnormal path.
3. **Choose a diagnostic criterion based on the mechanism being tested, not on a name or superficial characteristic** ([14.2]({{ '/en/office-kernel/part13-methodology.html#ch-14-2' | relative_url }})).
4. **Verify the fix with a test that reproduces the original failure.** The test should fail before the fix and pass afterward. Only then does it demonstrate coverage of the corresponding problem.

---

## Case 1. Character-Spacing Error Causes Inline Elements to Shift {#pm-1}

**Symptom:** A contact-information line in a promotional flyer contains icons, a phone number, spacing, another icon and an email address. After a change, the phone number and email address shift to the left and overlap the preceding icons.

**Initial diagnostic directions:**

- First inspect the floating position of wp:anchor. Its position is determined by properties such as positionH relativeFrom="column" and posOffset; it is absolutely positioned and does not participate in text-flow layout. The object coordinates were found to be correct.
- Then inspect image dimensions. No anomaly was found.

**Key evidence:** Accumulate the widths of each run in the line and compare them with the engine's calculated x coordinates. The difference is **0**. This indicates that the layout calculation is internally consistent. The next question is whether the character metrics used by that calculation are correct.

**Root cause** (a combination of the following factors):

1. The line uses multiple U+0020 spaces for alignment: 10 spaces, 9 spaces, and the text "13500135000" followed by eight spaces.
2. ECMA-376 17.15.3.3, balanceSingleByteDoubleByteWidth, specifies that a U+0020 space **immediately adjacent to a CJK character** is balanced to half an em.
3. To address a different spacing problem in an English abstract (the space in “2000 and”), cross-run lookahead had been introduced. It used the “next non-space character” to determine whether the current space was adjacent to CJK text.
4. The character following the padding run happened to be s or a digit. The calculation therefore entered the Latin-character branch and incorrectly concluded that the half-em rule did not apply. It then used the hmtx metric of 3.11 pt, whereas the correct value was 5.25 pt. The difference accumulated across the spaces, shifting the phone number approximately 26 pt to the left and the email address approximately 43 pt to the left.

**Corrective action** (an early-return condition in balanceSBCSAppliesToSpaceLook in docx/render_font.go):

~~~go
// For a run of consecutive padding spaces, if either adjacent side is
// another space, always use the "trailing glue, half-em" branch.
// Do not perform cross-run lookahead.
if (hasPrev && prev == ' ') || strings.HasPrefix(rest, " ") {
    return balanceSBCSAppliesToSpace(prev, hasPrev, "", ps)
}
~~~

The glue handling for a single word-separating space is unaffected, and the 2000 and test continues to pass.

**Verification evidence** (docx/layout_005_contact_pad_spaces_test.go → TestContactPadSpaceRunKeepsTextRightOfIcons):

The test asserts the text start positions phone = 186.52pt and email = 296.25pt. Before the fix, the values were 160.3 pt and 253.2 pt, respectively.

**The test should fail before the fix and pass afterward**, confirming that it reproduces and verifies this failure.

**Engineering lesson:**

> **The width of a space may depend on adjacent characters and contextual rules.** Padding spaces used for alignment must not all be treated as having one fixed width.
>
> When cross-element lookahead is used to determine character width, handle special cases such as consecutive spaces separately so that the type of a later character does not interfere with the measurement of the current space.

---

## Case 2. PDF Font-Mapping Anomaly Causes Text Extraction to Fail {#pm-2}

**Symptom:** A PDF opens and its body text **looks completely correct**: glyphs and positions are right. However, every text-extraction function fails: copied text consists of a sequence of U+FFFD replacement characters, search finds nothing and AI cannot read the text. More strangely, **bookmark titles are normal**.

**Initial diagnostic directions:**

- Suspect a missing encoding table in the font subset. This can affect character mapping, but correctly rendered glyphs do not prove that text-extraction mappings are correct.
- Inspect CMap parsing and confirm that the relevant CMap has been parsed successfully.

**Key clue:** Bookmark titles and body text produce different results. They use different text-decoding paths. This indicates that the relevant decoding capability already exists, but the body-text extraction path does not use the same decoding logic.

**Root cause:** The file uses a custom character encoding. Glyph identifiers do not map one-to-one to Unicode characters. A ToUnicode CMap exists, but its data uses a UTF-16BE form with a BOM.

Bookmark titles use a “nine-step string probe”: check the BOM first, then test whether the data is valid UTF-8, then check whether it consists of printable Latin-1 characters, and so on. The body-text extraction path does not use that decoding logic. Instead, it converts the bytes directly as single-byte Latin-1, producing garbled text.

**Corrective action:**

1. Unify string decoding behind **one entry point**. Individual processing modules should not directly convert raw bytes using string(bytes).
2. Within that entry point, probe encodings in a fixed order: BOM (UTF-16BE/LE) → UTF-8 validity → PDFDocEncoding → Latin-1 → replacement fallback.
3. Clean font names separately: remove random six-letter subset prefixes such as ABCDEF+ and prefixes such as Adobe-; otherwise, users may see a name such as BAAAAA+SimSun.

**Engineering lesson:**

> **PDF text content must be interpreted according to its byte sequence and encoding information. Raw bytes must not be treated as a universal string representation.**
>
> Before converting raw data directly with string(raw), confirm its encoding semantics. Text decoding within the same file should use a unified entry point.
>
> This principle was later applied to deserialization of OOXML text nodes as well ([14.4]({{ '/en/office-kernel/part13-methodology.html#ch-14-4' | relative_url }})).

---

## Case 3. PDF Cross-Reference Parsing Failure Prevents File Reading {#pm-3}

**Symptom:** A PDF cannot be opened. The server returns HTTP 400, and the response body contains only EOF.

**Initial diagnostic directions:**

- Suspect a damaged or truncated file. However, the file ends with a %%EOF marker, and Size 8 agrees with the number of objects in the file.
- Check encryption and permission settings. No Encrypt entry is present.

**Root cause:** An empty incremental xref section has been appended to the end of the file. Such a structure may be generated by a tool that removes or erases content:

~~~text
xref
trailer
<</Root 1 0 R /Info 3 0 R /Size 8/Prev 692614>>
startxref
692831
%%EOF
~~~

After the xref keyword, a subsection header in the form start count should follow. Here, **there are no numbers at all**.

The parser's number-reading function skips non-numeric bytes to improve tolerance. As a result, it misreads the numbers 1, 0, 3, 0 and 8 in the dictionary after trailer as objId values. It continues reading until the end of the file and eventually encounters EOF.

**Corrective action:** Add a **non-consuming lookahead** at the beginning of the subsection loop in pdf/Xref.go:

~~~go
if pdf.reader.hasPrefixKeyword(trailerKeyword) { break }
~~~

hasPrefixKeyword checks the keyword one byte at a time using ReadByte, then restores the reading position with unread. It checks the input prefix without changing the subsequent parser position.

**A concurrent improvement:** Add a stage identifier to errors produced by each phase of Parse:

~~~text
pdf: parseVersion: ...
pdf: parseXref@692831: ...
pdf: parsePageTree: ...
~~~

When a similar problem occurs later, the error prefix identifies the failing stage, avoiding the need to inspect every layer starting from the Parse entry point.

**Engineering lesson:**

> **A tolerant reading strategy must not bypass structural termination conditions.**
>
> When reading structured data in a loop, first use a non-consuming lookahead to check the termination marker. Only then decide whether unrecognized bytes can be skipped.
>
> The same principle applies to OLE2 directory trees, PalmDB record tables and EMF record streams ([14.4]({{ '/en/office-kernel/part13-methodology.html#ch-14-4' | relative_url }})).

---

## Case 4. Resource Cleanup After Image Deletion and Changes in File Size {#pm-4}

**Symptom:** After a user deletes an image and saves the document, the file size does not decrease. In some environments, Word also reports that the file contains a problem.

**Initial diagnostic directions:**

- Suspect a stale cache or preview, but the problem remains after reopening the file.
- Inspect changes in ZIP compression ratio. The continued increase in file size cannot be explained reasonably by compression-ratio changes alone.

**Root cause:** Image resources in an OPC package involve four related pieces of information:

| Component | How it refers to the image |
|---|---|
| word/document.xml | a:blip r:embed="rId7" |
| word/_rels/document.xml.rels | Id="rId7" → media/image3.png |
| [Content_Types].xml | Default Extension="png" (by extension, not by individual file) |
| File-system layer | The actual word/media/image3.png file |

The deletion operation removed only the image reference in the first component. The remaining relationships and resource file were not updated. Consequently:

- The remaining package metadata still refers to the image, and the image file itself remains in the package, so the file size does not decrease.
- If only the image file is deleted while its relationship entry remains, the document contains an invalid reference. Word may report a problem with the file.

**Corrective action:** Perform package-consistency validation during saving, such as the final validation performed by editorOoxmlMemCheckPackage:

1. Parse all .rels files and build an Id → Target table.
2. Scan the document body for r:embed, r:id and r:link, marking the referenced resources.
3. A media/* file is an orphan only if **no .rels file references it**. Do not use “the body does not reference it” as the criterion: images may be referenced by headers, footers, comments, SmartArt, charts or indirectly through another relationship file.
4. When deleting an orphan, **remove the relationship entry as well as the file**. The order is “remove the entry first, then remove the file.”
5. Do not modify Default Extension entries in [Content_Types].xml. Removing one may invalidate other files with the same extension.

**Engineering lesson:**

> **Deleting a document resource requires updating all related references and content-type declarations.**
>
> To determine whether a deletion is complete, verify not only that the target resource has been removed but also that no valid reference still points to it.
>
> The same principle applies to DOCX images, XLSX charts, PPTX masters, EPUB manifests and CHM directories ([13.2]({{ '/en/office-kernel/part12-edit-product.html#ch-13-2' | relative_url }})).

---

## Case 5. Editing Changes Are Not Persisted, Causing Data Loss {#pm-5}

**Symptom:** In an XLSX worksheet, a user double-clicks a previously empty cell, enters 123 and confirms. The canvas displays the value correctly. When the user double-clicks the same cell again, however, the editor input is empty. Cells that already contained values are unaffected. PPTX shape text follows a similar data path.

**Initial diagnostic directions:**

- Suspect that the data was not saved. However, the canvas already displays the new value, indicating that the document kernel accepted the edit.
- Suspect an input-rendering problem. The input itself renders correctly; the problem is that its initial text value is empty.

**Key clue:** Existing cells do not exhibit the same problem. This counterexample narrows the investigation to differences between the data-synchronization paths for new cells and existing cells.

**Root cause** (a chain of seven factors):

1. The front-end “cell text query” reads a **sidecar data structure** (grid.cells[]), not the canvas.
2. The sidecar is refreshed only when resp.geometryChanged === true.
3. But geometryChanged is calculated using !gridGeomsEqual(...), which compares **only page count and page boxes; text is not included**. Therefore, a text edit always produces false.
4. The sidecar's cell entries are supplied by GridCellBox, which returns only cells that contain content. The newly entered cell therefore has no corresponding entry in the sidecar; it is not an entry whose text field is empty.
5. The query function falls back to { text: '' }, producing an empty string.
6. When the editor opens, it writes the empty string into the textarea. The textarea has an opaque white background and a higher drawing layer than the canvas, so it covers the 123 already visible on the canvas.
7. Existing cells already have text in the sidecar, so they are unaffected.

**Corrective action:** Do not “refetch whenever text changes.” There are two reasons: the sidecar may contain tens or hundreds of kilobytes, making a refetch on every keystroke unacceptable; and the refetch is asynchronous, so “submit and immediately reopen” may still read the old value due to a race.

Use an **in-place patch** instead:

- Add applyEditText(op) to the front end. For a cellSet operation, locate the target cell using colName(col)+row. If the cell exists, update its text while retaining its existing spans. If it does not exist, insert {ref, text, rowSpan:1, colSpan:1} in row/column order.
- Call this function in the **HTTP 200 branch of the submission receipt, after shareRevision and before consume**.
- Add a general refetch function, reloadSidecarFrom(from, why), used only in three cases: **undo or redo** (the front end does not hold the rollback value), **server-side text modification** (AI or external calls), and **geometry changes**.

The formula bar (cell-bar) uses the same data source, so it is fixed as well. The “unchanged” comparison during submission also uses the old sidecar value, so equality checks become correct after the patch.

**What was not changed:** The textarea retains its opaque white background. Once the data source is corrected, the input's initial value matches the canvas content and no longer obscures it. Making the background transparent could instead reduce the readability of the input text.

**Engineering lesson:**

> **A query for an object's property must define the correct semantics for the case in which the object does not exist.**
>
> Falling back to an empty string may appear safe, but it disguises “not present” as “present with an empty value” and **hides the upstream invalidation failure**.
>
> In addition, **asynchronous data refetching cannot guarantee immediate read-after-write consistency**, because a race may always occur between the request and the data update. For deterministic behavior, apply an in-place patch synchronously.

---

## Case 6. Locating and Handling an Unresponsive Page {#pm-6}

**Symptom:** After opening a Markdown file, the browser page becomes completely unresponsive. The console reports no JavaScript error, and the browser process has not crashed. The automation script's progress file stops at one record, and subsequent steps cannot continue.

**Initial diagnostic directions:**

- Suspect a memory leak or memory exhaustion, but observed memory usage does not increase significantly.
- Suspect that a particular character blocks font rendering, but the failure remains after changing fonts.
- Suspect that the file is too large, but a smaller file with the same structure reproduces the problem.

**Key method: use a progress file to locate the blocking stage** ([14.2]({{ '/en/office-kernel/part13-methodology.html#ch-14-2' | relative_url }})):

1. After each key step, write a progress record to a file. Do not rely only on print, because console output may not be flushed or retained promptly.
2. After each script injection, immediately run await page.evaluate('() => 1+1'). If the page main thread is frozen, this call will not return.
3. The last successful record in the progress file identifies the step after which execution stopped.

> ⚠ After a page freezes, page.wait_for_timeout() may still return because the timer runs on the CDP side. Therefore, it cannot be used alone to determine whether the page is still responsive. Use an operation that requires the page main thread to execute, such as page.evaluate('() => 1+1').

**Root cause:** The Markdown inline renderer uses a module-level global regular expression and recursively calls itself during matching:

~~~js
const RE = /(`[^`]+`|\*\*[^*]+\*\*|\[[^\]]+\]\([^)]+\))/g; // Module-level; has lastIndex.

function inlineNodes(src) {
  let m;
  while ((m = RE.exec(src))) {          // Outer call uses RE.
    ...
    inlineNodes(inner);                 // Inner call uses the same RE and resets RE.lastIndex to 0.
  }
}
~~~

The inner recursive call resets RE.lastIndex to 0. When the outer loop calls exec again, it matches the same token. Because the match position cannot advance, the process enters an infinite loop.

**Corrective action:** Reconstruct the regular expression with mutable lastIndex state **on every recursive invocation**:

~~~js
const re = new RegExp(RE.source, 'g');
~~~

**Why the problem was difficult to detect:**

- The production build does not trigger the protection mechanism used by React development mode to detect repeated rendering.
- The infinite loop performs no I/O, so it produces no corresponding error or log. The symptom is a page that remains unresponsive.

**Engineering lesson:**

> **Recursive calls must not share the same stateful global regular-expression instance.**
>
> For a while (re.exec(...)) loop, do not reuse the same regular-expression instance with mutable lastIndex state, directly or indirectly, inside recursive processing.

---

## Case 7. Table-Cell Hit Testing and Selection Calculation Errors {#pm-7}

**Symptom:** After double-clicking an XLSX cell to enter editing mode, blue selection highlights appear across multiple subsequent cells or even an entire row.

The problem became visible only after Case 5 was fixed. Previously, the input's initial value was empty, so the input obscured the selection drawing and the problem was not noticed.

**Initial diagnostic directions:**

- Suspect that the input's select() call selects the text. It is changed to setSelectionRange(len, len), moving the caret to the end of the text, but the blue selection remains.
- The selection spans multiple cells, while the textarea covers only one cell. This indicates that the problem comes from the independent selection-drawing layer (Canvas).

**Root cause** (two independent mechanisms):

1. In this grid layout, hasEditModel === false, so the event-handling path enters the read-only selection branch (setEnabled(true) and editable = false).
2. In the mousedown event's **detail === 2** branch, selection-core performs word selection and draws the selection.
3. The cell editor intercepts only the **dblclick** event. That event occurs after the second mousedown, so it cannot prevent the earlier selection drawing.
4. Both listeners are registered in the capture phase on document. Multiple capture listeners on the same node still execute in sequence. Therefore, stopPropagation() cannot prevent another listener on the same node from running.
5. getSelection().removeAllRanges() cannot clear the blue region either, because it operates on the browser's native text selection, whereas this blue region is drawn independently on Canvas.

**Corrective action:**

1. In the cell editor, register document.addEventListener('mousedown', onMouseDown, true). When detail >= 2 and “this point is actually editable” (using **the same criterion as openAt**, not a separately implemented condition), clear the selection inside setTimeout(0).
2. clearTextSelection() **must abort before clearing**: abort() resets pressing/armed/dragging and clears late replay registrations in the sidecar (waiting/pending). If only the visible selection is cleared, a later mousemove or mouseup may treat the operation as an active drag and recreate the highlight.
3. After dblclick successfully opens the editor, clear the selection again synchronously rather than waiting for the setTimeout callback.

**Engineering lesson:**

> **When diagnosing a selection-rendering problem, determine the actual drawing source from the region it covers.**
>
> A region confined to one cell may come from an overlay or input control. A region spanning multiple cells should lead to inspection of the independent drawing layer. A region covering the entire page should lead to inspection of the page or scroll container.
>
> In addition, stopPropagation does not prevent other listeners on the same node from executing. To change event-handling order, adjust the listener phase or node hierarchy.

---

## Case 8. Inconsistent File Copying and Cache Updates {#pm-8}

**Symptom:** After generating a new EXE or ZIP installer and deploying it to another computer, the program still displays the old interface. The new and old files have the same names and similar sizes, making them difficult to distinguish by appearance.

**Initial diagnostic directions:**

- Suspect that the build did not take effect, but the program running on the build machine displays the new version.
- Suspect a cache problem, but clearing caches and changing directories and computers does not resolve the issue.
- Suspect that a file was omitted during copying. However, the installer timestamp is newer, which does not prove that its contents are also new.

**Root cause** (a combination of three factors):

1. Artifact names use ${name}-${version}-${os}-${arch}.${ext}. The **version number was not incremented**, so every build used the same name, such as penpilot-ui-0.1.0-win-x64.zip.
2. When copying files into an existing directory, Explorer or WinRAR may ask whether to replace or skip them. If the user chooses Skip, or drags the file into an existing directory, the old file may remain.
3. As a result, the directory's modification time may be new while the executable inside it retains its old timestamp.

**Corrective action** (release-process management):

- The **single source of truth** for the version is version in package.json. It must be consistent in three places: package.json, the top level of package-lock.json, and packages[""].version in package-lock.json.
- All other version fields in package-lock.json belong to dependencies and **must not be changed**. Do not use a regular expression to replace every version; update the JSON structure.
- The build script should automatically increment the PATCH version once before packaging. A single build task should increment it only once.
- Increment the version whenever code included in the artifact changes (front-end source, back-end cmd/** or static resources included by go:embed). Documentation, comments and test fixtures alone do not require a version increment.

**Engineering lesson:**

> **Build artifacts should have distinguishable version identifiers.**
>
> For installers that are copied or redistributed manually, ensure that the filename reflects the version difference so that builds containing different content do not share the same identifier ([13.10]({{ '/en/office-kernel/part12-edit-product.html#ch-13-10' | relative_url }})).

---

## Case 9. Circular References in Style Inheritance {#pm-9}

**Symptom:** After a document is opened, it remains in the layout stage. No paragraphs are drawn, and no explicit error is reported.

**Related mechanism** (see docx/style_resolve.go):

basedOn forms a chain: Heading2 → Heading1 → Normal → docDefaults.

During resolution, the inheritance chain should first be collected, then styles should be applied from base to derived. However, the inheritance chain is **defined by file content**. A user or tool can therefore create A basedOn B and B basedOn A (which occasionally occurs during conversion between WPS and Word).

A correct implementation must use a **visited set**:

~~~go
func (r *styleResolver) styleChain(styleID string) []*base.Element {
    var chain []*base.Element
    seen := map[string]bool{}          // Cycle detection.
    for styleID != "" && !seen[styleID] {
        seen[styleID] = true
        el := r.byID[styleID]
        if el == nil { break }          // A broken chain must also terminate.
        chain = append([]*base.Element{el}, chain...)   // Prepend: base → derived.
        based := childNamed(el, "w:basedOn")
        if based == nil { break }
        styleID, _ = based.AttrValue("w:val")
    }
    return chain
}
~~~

Two implementation details are especially important:

- Check and register seen **before traversing the current node**; otherwise, a self-cycle such as A basedOn A cannot be detected promptly.
- The append operation **prepends** the element (append([]{el}, chain...)) because application order must be “base first, derived style overrides afterward.”

**Without the seen set**, A → B → A → B → … forms an infinite loop. The process may produce no explicit error and may not show a substantial increase in memory use, but the function never returns. Its behavior resembles the silent blocking in Case 6.

**Engineering lesson:**

> **When traversing a chain or tree defined by file content, use a visited set or a depth limit to detect cycles.**
>
> Structures that require this check include style basedOn, numbering numStyleLink, Content Types Override, relationship chains, PDF page trees, OLE2 directory trees, CHM directories and ZIP directories ([14.4]({{ '/en/office-kernel/part13-methodology.html#ch-14-4' | relative_url }})).
>
> Such failures may produce no exception or log; their primary symptom is a processing operation that remains blocked.

---

## Case Index {#pm-index}

| # | Case | One-line lesson |
|---|---|---|
| [1](#pm-1) | Character-spacing error shifts inline elements | Space width depends on adjacent characters and context |
| [2](#pm-2) | PDF font-mapping anomaly prevents text extraction | Text extraction must follow character-encoding mappings |
| [3](#pm-3) | PDF cross-reference parsing failure | Check structural termination markers before continuing a parse loop |
| [4](#pm-4) | Resource cleanup after image deletion | Update related references when deleting resources |
| [5](#pm-5) | Editing changes are not persisted | Distinguish a missing object from an empty property value |
| [6](#pm-6) | Locating an unresponsive page | Isolate regular-expression state during recursion |
| [7](#pm-7) | Table-cell hit testing and selection errors | Determine the actual drawing source from the selection region |
| [8](#pm-8) | Inconsistent file copying and cache updates | Give build artifacts distinguishable version identifiers |
| [9](#pm-9) | Circular references in style inheritance | Detect cycles when traversing file-defined relationships |

**Find content by symptom:** see the [Failure Symptoms and Diagnostic Index]({{ '/en/office-kernel/appendix.html#app-f' | relative_url }}).

**Find problems by file format:** see [Appendix D. Typical Failures and Solutions]({{ '/en/office-kernel/appendix.html#app-d' | relative_url }}).
