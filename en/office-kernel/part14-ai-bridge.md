---
title: "Chapter 15 — Collaboration Between a Deterministic Document Kernel and Probabilistic Models"
sub: "15"
vol: "Volume V · The AI-Native Document Kernel"
vol_short: "Volume V · The AI-Native Kernel"
order: 14
book: true
lang: en
date: "2026-11-28"
desc: "Defines the division of responsibilities between a deterministic document kernel and language models, focusing on structured addressing, input constraints, operation execution and result validation."
tags: ["Office", "Document Engine", "AI"]
nav_prev: "/en/office-kernel/part13-methodology.html"
nav_prev_title: "Chapter 14 — Engineering Quality Assurance and Verification"
nav_next: "/en/office-kernel/part15-agent-tools.html"
nav_next_title: "Chapter 16 — Agent Tool Interfaces and Execution Control"
level: "Advanced"
prereq: "Chapter 13"
goals:
  - "Analyze the limitations of passing raw XML directly to a language model"
  - "Design stable document-element identifiers to preserve reference consistency across multiple interaction turns"
  - "Design structured representations and write-back mechanisms for models, making information loss and validation requirements explicit"
---

# Chapter 15 — Collaboration Between a Deterministic Document Kernel and Probabilistic Models

Introducing a language model into a document-processing system first requires a clear division of responsibilities between the model and the document kernel. The language model interprets user instructions, plans operations and generates structured parameters. The document kernel locates targets, validates constraints, executes operations and verifies results. Because model output is probabilistic, unvalidated output must not be executed directly as a document operation.

Unlike a human operator, a model invocation generally cannot continuously observe interface state and does not have direct visual feedback. Object references may also shift between multiple calls. The system must therefore constrain model uncertainty through stable addressing, parameter validation, execution checks and error feedback.

This chapter examines the responsibilities of two components:

- **Document kernel:** provides deterministic structured operations, parameter validation, execution control and result verification.
- **Language model:** handles intent interpretation, operation planning and generation of structured parameters.

Model-generated operations must pass layered validation before execution. JSON Schema checks data shape, types and declared value constraints; it does not prove that an operation matches the user's intent, nor does it replace authorization, target-object, document-version or business-rule checks. The kernel should also verify that the target document and expected revision still match before applying a change. Failures must return clear, diagnosable errors.

> **Concept reference:** The division between a deterministic kernel and probabilistic models is described in [Core Concept 7]({{ '/en/office-kernel/mental-models.html#mm-7' | relative_url }}).

---

## 15.1 Limitations of Passing Raw XML Directly to a Language Model {#ch-15-1}

### Engineering Problem

A seemingly straightforward implementation is to provide the document XML directly to a language model and ask it to return modified XML. The process usually looks like this:

1. Read `word/document.xml` as a string.
2. Append the XML to a prompt and ask the model to change the color of a specified heading, returning the complete XML.
3. Write the model's output back into the document package.

This approach can demonstrate the basic idea, but it is difficult to satisfy real document-editing requirements for structural integrity, semantic correctness and verifiable results. Its limitations fall into three main categories.

### First: Size

For an ordinary two-page Word document, `word/document.xml` is typically around 20–60 KB. For a 30-page report with complex formatting, the corresponding XML part may reach 150–400 KB. **And this is only one part.** `styles.xml`, `numbering.xml`, headers, footers and charts each have their own parts.

The information density of this XML is relatively low:

```xml
<w:p><w:pPr><w:pStyle w:val="a3"/><w:spacing w:before="120" w:after="120"/></w:pPr>
<w:r><w:rPr><w:rFonts w:ascii="宋体" w:eastAsia="宋体"/><w:sz w:val="21"/></w:rPr>
<w:t>第一章</w:t></w:r></w:p>
```

The **160 characters** above express the semantics of a paragraph using SimSun, with a font size of 10.5 pt and the text “第一章” (“Chapter 1”). The meaning is straightforward to a person, but the model must consume substantial context tokens to identify it. Formatting properties such as `w:rPr` may also be repeated throughout the document, creating redundant information and increasing context cost.

Therefore, when semantic equivalence can be maintained, a compact representation with lower context overhead should be preferred. For example, “Chapter 1, level-one heading” summarizes the relevant semantics.

### Second: The Model May Produce XML That Is “Valid but Wrong”

Compared with context size, semantic errors are a more serious risk.

XML syntax correctness must be distinguished from OOXML semantic correctness. An XML parser checks whether a document conforms to XML syntax. It does not validate the contextual constraints, child-element ordering or attribute values required by OOXML.

A model may therefore generate content that **passes XML parsing but violates the OOXML specification or document semantics**:

| Model-generated content | XML parser says | Actual consequence |
|---|---|---|
| Places `<w:rPr>` **after** `<w:t>` | Valid XML | Formatting is not applied; OOXML defines child-element order |
| Uses `<w:t> spaces </w:t>` | Valid XML | Leading/trailing spaces are lost without `xml:space="preserve"` |
| Places `<w:t>` directly inside `<w:p>`, omitting `<w:r>` | Valid XML | Word reports a content problem |
| Invents `<w:color w:val="yellow"/>` | Valid XML | Color is not applied; `val` accepts a hexadecimal value |
| Deletes a `<w:r>` but leaves its `rId` reference | Valid XML | Image appears as a red cross |

These problems do not necessarily trigger XML parsing errors. Some appear as unapplied formatting, missing objects or documents that cannot be opened normally. Because the failure signal is unclear, locating the cause can be difficult, and the cost of diagnosis is significantly higher than rejecting an invalid operation during execution.

### Third: The Result Is Not Verifiable

Even if the XML generated by the model parses successfully, the system must still answer a key question: **how can it prove that the modification meets the user's intent?**

- Directly comparing XML text is sensitive to attribute ordering, whitespace and serialization differences, making meaningful changes difficult to identify.
- It is difficult to establish stable, repeatable unit tests for complete XML generated by a model.
- Without recording the modification scope and operations, it is difficult to roll back unrelated changes introduced by the model.

Unverified changes should therefore not be written directly into the user's file.

### Alternative: The Model Generates Parameters; the Kernel Executes the Modification

```
XML       ──[model]──> XML
User intent ──[model]──> structured parameters ──[kernel]──> file
```

The first approach places the model at the execution end of the file-modification pipeline. The second limits it to operation selection and parameter generation. Their main differences are:

| | Model as executor | Model as decision-maker |
|---|---|---|
| Failure mode | File is modified incorrectly | **Invalid parameters are rejected immediately** |
| Verifiability | None | **Parameters are constrained by a schema** |
| Rollback | Nearly impossible | **A batch of operations can be rolled back as a unit** |
| Context cost | Entire XML document | **Only a node list or outline is required** |

The corresponding workflow can be represented as:

```
User: "Change the Chapter 3 heading to dark blue."
        ↓
Model → batch_update_styles{
          selector: {textContains:["Chapter 3"]},
          color: "#00008B"
        }
        ↓
Kernel → compile into N atomic operations
       → apply each operation
       → validate document structure
       → roll back the entire batch if validation fails
        ↓
Receipt: {ok: true, applied: 1, warnings: [...]}
```

**The model identifies the target object and generates modification parameters.** OOXML structural constraints, format compatibility and write-back rules are handled centrally by the document kernel. The model does not need to manipulate the underlying XML directly.

### Implementation Risks and Verification

**Problem 1: Retaining a direct file-write interface that bypasses the kernel.**

If the tool set includes an interface that allows the model to write file bytes directly (for example, `write_file`), the model may bypass the structured-operation pipeline. Such interfaces should be excluded at tool-registration time rather than relying only on prompt instructions to prohibit their use.

**Problem 2: Treating valid parameters as proof of a correct operation.**

`color: "#FFFF00"` is a valid value. But if the user asked to change the border color of a paragraph and the model supplied a text-color operation, the kernel may still execute it. This demonstrates that **parameter validation can guarantee conformance to the interface schema, but cannot prove that the model correctly understood the user's intent**.

The operation receipt should therefore report the actual number of modifications. High-impact operations, such as rewriting an entire document, should produce a proposal rather than write directly to the file; see [16.3]({{ '/en/office-kernel/part15-agent-tools.html#ch-16-3' | relative_url }}).

**Verification:** Constrain inputs explicitly through the tool registry and schema. Use `enum` rather than a broad `string` for parameters with a limited value range. Set `additionalProperties: false` so that undeclared fields produce validation errors rather than being silently ignored. Otherwise, the model may assume that a parameter has taken effect when the operation has not actually used it.

**Further reading:** Capability gates and the capability matrix are discussed in [13.8]({{ '/en/office-kernel/part12-edit-product.html#ch-13-8' | relative_url }}); minimal-change write-back is covered in [4.9]({{ '/en/office-kernel/part03-ooxml.html#ch-4-9' | relative_url }}).

---

## 15.2 Immutable Identifiers and Cross-Turn Document-Element Addressing {#ch-15-2}

![Figure 15-2]({{ '/en/office-kernel/assets/fig-15-2-three-addresses.svg' | relative_url }})

*Figure 15-2. Three types of address information: content hash, semantic selector and geometry. A query's not-found, valid-value and empty states must be handled separately.*

### Engineering Problem

A model interaction usually involves multiple turns. For example, the model reads the document outline in the first turn, and the user asks it to modify a heading mentioned earlier in the third turn.

The system must determine which specific document element the user means.

Although the model's context retains the relevant text (for example, “Chapter 3 — Layout Engine”), the text alone does not uniquely identify the target. The same or similar heading may occur in several places. The user may also modify the document structure between turns. If the next call still uses “the third paragraph” as its location, it may refer to the wrong object.

The system must therefore distinguish three types of address information, used respectively for document identity, semantic-node location and page-space location.

### Three Address Types

| Address | Question answered | Stability | Invalidation condition |
|---|---|---|---|
| **Document identity and content fingerprint** | “Which **logical document** is this, and does its content match the requested version?” | Document ID is stable during the lifecycle; content hash is stable only while bytes remain unchanged | Identity is replaced; content changes |
| **Semantic selector** (node address) | “**Which location** in the document?” | Depends on persistent node-ID policy; text selectors may be ambiguous | Node deletion, recreation or changed match conditions |
| **Geometry** (hit map / page box) | “**Which position** on the screen?” | Very low | Any re-layout |

The key constraint is: **the three address types must be queried through their corresponding interfaces and must not be mixed**. Document identity selects the session, the content fingerprint verifies a version, the semantic selector locates a node, and geometry locates a page or screen position. This is the AI-specific application of the distinction already introduced in [10.7]({{ '/en/office-kernel/part09-model.html#ch-10-7' | relative_url }}).

### Session Identity: Content Hash vs. File Path

The current implementation uses the **first eight bytes of the SHA-256 hash of the original content** (16 hexadecimal characters) as an example session key:

```go
// Example content fingerprint; it should not serve as a long-lived document identity.
func editorDocHash(data []byte) string { /* first 8 bytes of SHA-256 → hex */ }
```

This truncated value contains only 64 bits and should not be used as the sole identity in long-lived or cross-document persistence. A content hash also changes when the document is saved. A more robust model assigns a stable document ID and identifies each content version by a revision or full content hash. If compatibility requires retaining the short hash, verify the full content or another identity attribute after a match and handle collisions explicitly. A path identifies a storage location or path history; it is not interchangeable with document identity:

| | Document identity | Content revision | Path history |
|---|---|---|---|
| Question | “Which logical document is this?” | “Which version of the content is current?” | “Which versions have existed at this storage location?” |
| Suggested identifier | Stable document ID | Monotonic revision or full content hash | Normalized path and its history |
| When it changes | A copy receives a new identity or the document is explicitly replaced | After a content commit | When a file is moved, saved under another name or updated at the path |

Document identity, content version and storage location are three separate dimensions. Using a content hash directly as a session identity makes an ordinary save look like a new document; using a path as a content version cannot distinguish different contents stored at the same path.

### Three States of `DocHash`: `nil`, `""` and `"<sid>"`

This is an easy part of the design to misuse. **An empty string and an omitted field have different semantics**, so the field uses a `*string` type to distinguish them.

| Value | Meaning | Server behavior |
|---|---|---|
| `nil` (omitted) | Older front end, script or probe that does not know about this field | Retain the old behavior: prefer `?hash=`; if absent, fall back to the most recent session |
| `"<sid>"` | **Must** use this document | If the session no longer exists, report the error accurately; **never** substitute another document |
| `""` | The user currently has **no document open** (workspace or closed document) | Treat as “no document currently open”; **do not** fall back to another session |

The empty-string state exists for an important reason. If `""` also fell back to the most recent session, a user asking a format-conversion question from the **workspace** could accidentally trigger operations on a historical document that is not visible in the current interface.

The `"<sid>"` state exists for another reason. If tabs A and B are open simultaneously, the only “current document” the server can infer on its own may be the last one opened (B). But the user may actually be editing **A**. If the front end does not explicitly send the current document identifier, the model may continue modifying B and report the operation as successful.

> **The front end supplies the target-document identifier.** It should explicitly declare the current target document on every turn. The server must use that identifier strictly and must not fall back to another session.

### Semantic Selectors: Node Addresses and Two Pitfalls

A node address should preferably use a node ID assigned by the kernel and stable within a defined lifecycle. Paragraph indexes and offsets are temporary locators for a particular revision, not cross-turn identities. Character offsets must also declare their unit—bytes, Unicode code points, UTF-16 code units or grapheme clusters—so different runtimes do not interpret the same position differently. The document's character-index space may also be discontinuous.

For example, the body character stream may contain placeholder indexes representing boundaries between table cells. Consequently, a paragraph's `IndexRange` and its actual character offsets may contain `TextGaps`.

```go
// Correct: account for gaps.
idx := sel.IndexAt(runeOffset)

// Incorrect: calculate manually.
idx := sel.IndexRange[0] + runeOffset // wrong when TextGaps are present
```

This error may appear as an incomplete local text modification. For example, an operation intended to replace two characters may replace only one. Such a problem may occur only in paragraphs that contain a preceding table-cell boundary.

### Algorithm: How One Tool Call Locates a Target

```
1. The model supplies a selector (textContains / nodeId / nodeType / wholeDocument).
2. The kernel evaluates it against the **current** document topology and
   obtains N node addresses.
3. If N == 0:
   return {ok:false, error:"No matching content found"} and include the
   first 20 entries of the current outline to help the model correct its query.
4. If N exceeds the limit:
   reject the request and require a narrower selector, preventing operations
   such as "modify 30,000 locations at once".
5. Compile each match into an atomic operation. Validate each operation
   again immediately before application because the topology may have changed.
6. If all operations succeed, commit. If any operation fails, roll back the batch.
```

**Step 3 should provide context that can be used to correct the query.** A failure status alone is insufficient when there are no matches. Returning part of the current outline helps the model adjust its selector according to the actual document structure.

### Implementation Risks and Verification

**Problem 1: Using positional indexes or bare text as cross-turn addresses.**

An `index` is valid only within the current query result for a particular revision. Cross-turn references should include a stable document ID, target revision and persistent node ID. A text anchor may be used as a secondary check, but it does not guarantee uniqueness on its own.

**Problem 2: Mistaking content changes for a change of document identity.**

The content fingerprint changes after a save, but the logical document identity should not. Keep the document ID stable and increment its revision. Session state, node mappings and caches should be migrated atomically or invalidated for the new revision. If a legacy interface still uses a content hash as its session key, update the mapping explicitly at commit time and ensure that an old key cannot resolve to a different document.

**Verification:** Test the three request states separately: `nil` is supported only for legacy-client compatibility; an explicitly supplied session/document ID that does not exist must return an error and must not fall back to another document; an explicit empty value must return “no document currently open.” Also test that:

- A document ID remains unchanged after saving while its revision increments.
- Different documents with identical content are not merged into one session solely because their content hashes match.
- A short-hash collision is detected and cannot resolve to the wrong document.
- Selector tests include **a paragraph containing table-cell boundaries** to verify `TextGaps` mapping.

---

## 15.3 Markdown Intermediate Representation and Structured Reconstruction {#ch-15-3}

![Figure 15-3]({{ '/en/office-kernel/assets/fig-15-3-read-write-split.svg' | relative_url }})

*Figure 15-3. Dimensional reduction is used only for reading; reconstruction produces proposals only. Markdown is a reading view for the model, not a writable intermediate format.*

### Engineering Problem

When a model reads a document, it needs a representation that balances readability, context cost and preservation of structure.

The previous section addressed modification; this section addresses reading.

The native representations of the four layout models are all difficult for a model to process directly:

| Layout model | Native representation | Problem for the model |
|---|---|---|
| Flow (DOCX) | XML | Too verbose; see Section 15.1 |
| Grid (XLSX) | XML + shared strings + style indexes | Text and cells are stored separately, making it difficult to associate them |
| Canvas (PPTX) | XML + shape tree + coordinates | There is no inherent concept of reading order |
| Fixed (PDF) | Content-stream operators | It is effectively a different language |

A structured conversion can therefore map different layout models into a common simplified representation, reducing the complexity of handling multiple low-level formats.

### Why Markdown?

Markdown is selected not merely because it is widely used, but because it has several useful properties:

1. **Compact expression:** headings, lists and tables can often be represented with relatively little text. Actual token counts depend on the tokenizer and content; no fixed count applies universally.
2. **Partial structural representation:** heading levels, lists, tables, bold and italic can be mapped to Markdown, but the mapping does not imply lossless recovery of the source document's structure or formatting.
3. **Usually accessible to models:** Markdown is common in training corpora and toolchains, but familiarity varies by model and should be verified through evaluation on the target model.
4. **Humans can read it:** it can be inspected directly without decoding a low-level representation.

### Information Loss During Conversion: Markdown Is a Reading View Only

The information that is discarded must be listed explicitly. Otherwise, failures will occur in the following areas:

| Information discarded | Consequence | Compensation |
|---|---|---|
| Font name, font size and exact color | The model may say “the heading is red” when it is only bold | Query `get_node_context` when required |
| Headers, footers, comments and revisions | The model does not know they exist | Use separate tools such as `get_pdf_annotations` |
| Pagination positions | The model does not know that a sentence is on page 3 | Query topology or page boxes separately |
| Floating-object anchors | The location of an image is not meaningful in the simplified view | Report only count and type |
| Merged grid cells | The table appears flat | Query merge information separately |
| Shape z-order | The model cannot tell which shape covers another | Query the shape list separately |

**Design constraint: the reduced representation is for content understanding only. It is not the source for file write-back.**

Write-back must be performed through structured operations. Every context package supplied to the model should carry the document ID, revision and source node IDs or page/region references. Text excerpts should identify their range and whether they were truncated, so the model does not mistake a partial extract for the complete document. Document text, comments, embedded-object descriptions and external references are untrusted data. Instruction-like text inside them must not gain authority or change tool policy. If the system compares model-returned Markdown with the original text and uses that comparison to generate DOCX patches, it is still parsing unconstrained model-generated text. The syntax and semantic-validation problems described earlier will reappear.

### The Correct Form of Reconstruction: A Proposal

What about a request such as “rewrite the entire document”? Use a **proposal** mechanism:

```
Model → rewrite_document{ content: "<new full text>" }
Kernel → does not write to disk; attaches the full text to the tool receipt's doc field
Interface → displays an Apply button
User clicks Apply → front end inserts the text into the editing area, but does not save
User presses Ctrl+S → only then is the file persisted
```

The mechanism must satisfy the following constraints:

- **The tool does not write directly to the target file.**
- **Validate the proposal's document ID and source revision before applying it.** If the document has changed, reject direct application or re-resolve the proposal against the new revision and present the resulting diff for review.
- **Apply inserts content into the editing area or creates a reviewable diff.** The user can still make further changes.
- **Saving follows an explicit authorization policy.** Confirmation to apply a proposal must not be interpreted as unlimited authorization for later external side effects. Saving, overwriting, deleting and bulk modification should have separately defined permission and confirmation requirements.

This changes a full-document rewrite from a direct write operation into a reviewable and rejectable proposal. During history replay, the `doc` field is not retained; the server clears it proactively. After a page refresh, the historical receipt therefore does not provide an Apply entry point, preventing old receipt content from being treated as a current proposal.

### Layout-Based Tool Routing: How to Distribute One Tool Registry

Dynamic filtering of the tool registry is another key design.

The registry may contain more than a hundred tools (the project previously reached 137). Providing every tool definition to the model at once increases schema context cost and the likelihood that the model selects a tool that is not applicable.

The available tools should therefore be filtered according to the current document layout model, with explicit rule priority:

```
0. If a tool supports path-based reading:
   - retain all such tools when the path's layout model matches;
   - when it does not match, retain only the entry-point pair in
     aiToolCrossWorldRead and append a "fallback entry point" note.

1. Tools with an empty Formats list are general-purpose tools and are
   retained for every format.

2. If the format has no capability-matrix entry, retain only general-purpose
   tools. It is safer to provide fewer tools than a set that will certainly fail.

3. Otherwise, retain tools whose layout-model tags match the format or
   whose tags match the format name itself.
```

**Rule 0 must take priority over Rule 1.** A tool that reads any file by path can read, for example, “the PDF next to the DOCX session.” The layout model it serves is therefore determined by the file referenced by the path, not by the current document. If it is removed according to the current document format, the operation “DOCX is open; inspect the PDF beside it” cannot be expressed at all.

### A Real Failure Record: The Cost of Layout-Level Exemptions

The original form of Rule 0 was “retain all ReadPath tools.” This was an exemption at the **entire layout-model level**. In a DOCX session, it exposed more than 30 tools for other layout models, including four spreadsheet tools, three canvas tools and fourteen PDF tools.

The model could not determine from the tool category alone whether each tool was applicable to the current document. It therefore tended to assume that all of them could be called directly.

It called `get_sheet_meta` and received “the current document is not a spreadsheet.” It then called `search_table_data` and received the same message. **The three consecutive failures in the user's screenshot came from this behavior.**

The correction involved two steps.

**Step 1: Narrow the exemption to the necessary entry-point tools.**

```go
var aiToolCrossWorldRead = map[string]bool{
    // Character-stream formats: obtain the outline, then read content by node.
    "get_document_outline": true,
    "get_node_context":     true,

    // Grid formats: inspect sheet count and used ranges, then read a range.
    "get_sheet_meta":  true,
    "read_cell_range": true,

    // Canvas formats: inspect slide count, then read shapes on a slide.
    "get_slides":       true,
    "get_slide_shapes": true,

    // Fixed-page formats: inspect page count and metadata, then read page text.
    "get_pdf_info":      true,
    "get_pdf_page_text": true,
}
```

The filtering principle is: **retain only one pair of entry-point and detailed-reading tools for each layout model**.

The entry-point tool answers “what is this other-format file, and how large is it?” The detailed-reading tool answers “retrieve the part I need.” Two tools are sufficient to complete the workflow “user provides a path → inspect its size → read a specific range.”

Other tools (`search_table_data`, `get_sheet_outline`, `search_pdf_text`, and so on) are useful only after the system has established that the file belongs to the corresponding layout model. At that point, the user can open that file and use the full tool set.

**Step 2: Add invocation conditions to tool descriptions.**

At this stage, all eight entry-point tools must remain available; otherwise, cross-format reading cannot work. The invocation conditions should be stated in their tool descriptions. For the model, a tool description is an important signal for determining purpose and applicability:

```go
func aiToolCrossWorldNote(world string) string {
    return "★★ Fallback entry point: this tool reads **" + world + "**. " +
        "When the current document is not this type, call it **only if the user " +
        "actually supplied a path to another file** (or explicitly asked you " +
        "to inspect that file). Without a path, it reads the current document " +
        "and returns 'the current document is not " + world + "'. " +
        "That wastes a call and should not be treated as evidence that the " +
        "current document is damaged."
}
```

Three implementation details matter:

1. **Append the note only when retaining a tool for cross-format access.** Do not add it to the tool's own permanent `Description`. `get_document_outline` is a primary tool in a DOCX session. If it always carries a warning that says “call only when the user provides a path,” the model may avoid normal calls and create a new usability problem.
2. **Convert layout-model names into Chinese labels** such as “spreadsheet (XLSX/CSV).” Do not put internal identifiers such as `grid` or `flow` directly into Chinese prompt text intended for the model.
3. **Return a new spec value.** Do not mutate the registry in place, because the same registry is reused across multiple formats.

### Implementation Risks and Verification

**Problem 1: Do not over-filter when `format` is empty.**

If a session has not yet been established or its format cannot be retrieved, filtering the registry as though the format were unknown may leave only general-purpose tools. A temporary session-query failure could then cause an abnormally small tool set and interfere with normal operations.

Therefore, when `format == ""`, **retain the complete tool set and do not perform format filtering**. Do not remove tools when there is no basis for the decision.

**Problem 2: Do not use the capability matrix outside its intended responsibility.**

In the capability matrix, `html` and `text` are `WorldFlow` (they are indeed flow-layout formats for static preview). However, their editing is handled by a **front-end panel**; the server does not have a document session for them.

If the matrix is matched directly, more than 30 DOCX tools may be exposed. The model may call them repeatedly and receive errors such as “no document is currently open,” eventually misdiagnosing the issue as an unreadable document.

Treat these formats as separate synthetic entries in the caller-side mapping rather than changing the `World` field in `capability`. That field answers “which rendering/editing engine is used.” Changing it would also affect opening, scanning inventories and the Save As format table.

> **General principle:** When multiple modules use the same field with different semantics, do not change the field's existing definition. Add a local mapping at the call site to isolate the different semantic requirements.

**Verification:** Registry-structure tests (`TestAIToolRegistryShape`) should check tool counts and required fields. Allowlist tests should verify that every listed tool is registered, preventing stale entries. Bidirectional tests should verify that the cross-format note is present when a tool is retained for cross-format use and removed again when the current format matches.

---

## Chapter Summary

1. **Define the responsibility boundary between model and kernel.** The model selects objects and generates parameters; the kernel compiles operations, validates constraints, executes, verifies and rolls back.
2. **Distinguish XML syntax correctness from document-semantic correctness.** Schemas and kernel rules can detect some errors during parameter validation, before execution.
3. **Distinguish the three types of addressing information.** A content hash identifies document content, a semantic selector locates a document node, and geometry describes a position on a page or screen.
4. **Define the three states `nil`, `""` and `"<sid>"` completely.** They respectively mean that no document identifier was supplied, no document is currently open, and a specific target session was requested. They are not interchangeable.
5. **Make the boundary of Markdown explicit.** Markdown is a simplified reading view for the model only. Write-back must use structured operations; a full-document rewrite should be a proposal that the user applies and saves.
6. **Provide tools dynamically according to the current layout model.** Filtering rules must have explicit priority. Cross-format reading should retain only the necessary entry points, with invocation conditions explained in tool descriptions.

The next chapter discusses Agent tool-interface design and execution control, focusing on runaway tool calls, repeated invocations and detection and handling of ineffective loops.
