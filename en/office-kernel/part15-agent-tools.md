---
title: "Chapter 16 — Agent Tool Interfaces and Execution Control"
sub: "16"
vol: "Volume V · The AI-Native Document Kernel"
vol_short: "Volume V · The AI-Native Kernel"
order: 15
book: true
lang: en
date: "2026-11-28"
desc: "Covers tool-interface contracts for language models, parameter design, call control, idempotence and execution safety."
tags: ["Office", "Document Engine", "AI", "Agent"]
nav_prev: "/en/office-kernel/part14-ai-bridge.html"
nav_prev_title: "Chapter 15 — Collaboration Between a Deterministic Document Kernel and Probabilistic Models"
nav_next: "/office-kernel/part16-sandbox-diff.html"
nav_next_title: "Chapter 17 — Document Transactions, Diffs and Human–Machine Collaboration (Chinese source)"
level: "Advanced"
prereq: "Chapter 15"
goals:
  - "Control tool execution through round and call limits, stall detection and transaction boundaries"
  - "Define tool contracts for inputs, outputs, error handling, idempotence and resource cost"
  - "Separate tool invocation from document modification and define the responsibilities and boundaries of each stage"
---

# Chapter 16 — Agent Tool Interfaces and Execution Control

The preceding chapter discussed how a language model's intent is converted into structured operation parameters. This chapter examines tool-interface definitions, invocation workflows and execution-control mechanisms, with particular attention to the boundary between tool calls and document modification.

A language model may repeatedly issue ineffective calls or continue performing similar operations without obtaining new information. Such stalls increase computational and time costs and may also reduce task quality. A tool system therefore needs limits on call count and rounds, stall-detection mechanisms and explicit termination conditions. The reason for stopping must be communicated to the caller.

> **Core concept:** The language model generates operation proposals; the document kernel validates and executes them. Tool interfaces reduce the risk of incorrect operations through parameter constraints, call control and execution boundaries. See [Core Concept 7]({{ '/en/office-kernel/mental-models.html#mm-7' | relative_url }}).

---

## 16.1 Controlling and Terminating the Agent Tool-Call Loop {#ch-16-1}

![Figure 16-1]({{ '/office-kernel/assets/fig-16-1-three-gates.svg' | relative_url }})

*Figure 16-1. Tool-execution controls: round and call limits, stall detection and transaction boundaries.*

### Failure Case: A Stalled Tool-Call Sequence

> A user asks which font is used by a paragraph on page 2 of a PDF.
> Actual result: the system makes repeated tool calls for an extended period and still fails to return the font name.

A review of the tool-call trace found **eight calls**, in this order:

```
get_pdf_info             Retrieved page count and metadata
get_pdf_page_text        Retrieved text from page 2
                         ← The text needed to answer the question was already available.
write_file               Blocked by a safety gate (the model tried to write a script
                         to decode the font name itself)
run_command              Blocked by a safety gate
get_pdf_info             Retrieved the same information again
list_directory           Unrelated to the request
get_environment          Unrelated to the request
get_pdf_page_text        Retrieved page 2 again
```

Except for the two calls blocked by the safety mechanism, the remaining calls returned normally. Therefore:

- The round limit (10,000) was nowhere near being reached.
- The call-count limit (10,000) was nowhere near being reached.
- The log contained no recorded exception.
- The user saw “the AI thought for a long time and then said something unhelpful.”

The root cause was not the number of calls but their quality: **subsequent calls did not provide new, useful information**.

### Limitations of Count-Based Limits

Loop limits (maximum rounds and maximum calls) constrain the scale of execution. Model stagnation does not necessarily involve a large number of calls. A model may perform only a few repeated or ineffective operations and then stop, or even generate an answer without sufficient evidence.

An independent criterion is therefore needed to determine whether each round produces new, useful information.

### Limit 1: Count Limits (Rounds and Total Calls)

```go
// Dual limits: rounds + total calls
aiToolLoopMaxRounds = aiDefaultMaxSteps   // 10000; overridable by ai.max_steps in config.yaml
aiToolLoopMaxCalls  = aiDefaultMaxSteps
```

The two limits constrain different quantities. The round limit restricts the number of model/tool interaction rounds; the call limit restricts the total number of tool invocations. A single round may launch multiple tool calls in parallel. If only the round limit is enforced, the number of calls within one round may still become excessive.

**When a limit is reached, execution must stop and the reason must be stated explicitly.**

```go
// When Stop is non-empty, the handler records it in plan.Warnings.
out.Stop = "The model requested tools too many times; execution has been stopped."
```

A run that stops because it reached a limit may look similar in the interface to a task that completed normally. For example, the step indicator may remain in an intermediate state in both cases. Without an explicit reason, the user may assume that the task did not complete normally and submit it again, creating additional cost.

### Limit 2: Stall Circuit Breaker

Stall detection uses two consecutive-round counters, both with a threshold of 3:

```go
// aiToolStallRounds: trigger a circuit breaker when several consecutive
// rounds of tool calls produce no new information.
aiToolStallRounds = 3
```

- `failStreak`: the number of consecutive rounds in which tool calls fail, including repeated occurrences of the same error.
- `dupStreak`: the number of consecutive rounds that produce duplicate results, including results detected as duplicate calls or served from a cache.

> **Why is the threshold 3 rather than 2?** Two consecutive rounds without progress may still represent a reasonable retry, such as a temporary network problem or a file that has just been modified externally. Three consecutive rounds in the same state provide a more useful threshold for detecting persistent stagnation.

Another case must also be handled:

```go
// The queue is incomplete, but the model only responds with text and
// makes no tool calls: nudge it at most three times, then stop.
aiToolTranslateIdleNudges = 3
```

The prompt should state the incomplete task and the required tool calls explicitly. A vague instruction such as “please continue” is insufficient:

> “The translation queue is not complete (`percent` has not reached 100). Do not summarize and do not merely say ‘continue’. Call `get_translation_chunk` immediately, then call `apply_chunk_translation` after translating it.”

The model may interpret “please continue” as a request to generate more text rather than continue the tool-execution workflow.

### Limit 3: Maximum Operations per Step

After a tool determines the modification scope, it compiles the requested changes into a set of atomic operations (`op`). This operation set also requires a count limit:

```go
// aiLoopMaxOpsPerStep is the maximum number of operations in one step.
// Exceeding it may indicate that the operation scope is unreasonable
// for the current task.
aiLoopMaxOpsPerStep = 20000
```

When the limit is reached, skip the operation and explain the reason. Do not truncate the operation set or silently reduce the modification scope:

> “This step would modify 38,291 locations, exceeding the per-step limit of 20,000. The operation has been skipped. Narrow the scope and try again.”

Truncation is not used because it would apply only the first 20,000 operations, leaving the document partially modified. The resulting document would be neither the original version nor the intended final result. Such operations should preserve batch integrity: either apply the complete batch or skip it entirely.

### Principles for Error Messages

The following principle is easy to overlook, but it directly affects the quality of the model's subsequent decisions:

> **When a tool fails, its error message should not prescribe an unrelated next tool call.**

A counterexample (a form that appeared in an earlier implementation):

```
"Unable to read this file. Use list_directory to inspect the directory."
```

The model may then make an additional call to retrieve unrelated information and still repeat the original failed operation.

A better response is:

```
"No content containing 'Chapter 3' was found.
The current document's top-level headings are:
Chapter 1 — Overview of Document-Processing Engines /
Chapter 2 — Document Format Families and Classification /
Chapter 3 — File Containers, Compression and Encoding /
Chapter 4 — OOXML Formats and Parsing."
```

The difference is that the first response provides an action instruction, while the second provides facts that can be evaluated. Error messages should state the known state and constraints, leaving the next decision to the model in the context of the complete interaction.

In one special case, the tool **can** provide an enumeration, and should do so. For example, if a color value must use `#RRGGBB`, an error that says only “invalid parameter” may lead the model to retry with `yellow`, `#ff0`, `#FFFF00` and other representations. An explicit message that the parameter must be a six-digit hexadecimal color reduces ineffective retries.

### Implementation Risks and Verification

**Common problem: the circuit breaker silently returns an empty result.**

The model may interpret an empty result as a successful query that found no content, then generate an unsupported conclusion. A circuit-breaker event must therefore use `Stop` to communicate the termination state and reason explicitly.

**Verification:** Unit tests for the loop layer should not depend on a mock gateway. Otherwise, the tests focus on HTTP interaction rather than loop-control logic.

Extract model invocation into a function type:

```go
type aiToolModelCaller func(ctx context.Context, msgs []editorAIChatMessage) (editorAIChatResult, bool)
```

The test can then execute complete scenarios involving multiple rounds, failures, limit exhaustion and idle loops. Each control mechanism should have a test that fails when its expected behavior is violated.

---

## 16.2 Tool-Interface Definitions and Key Parameter Design {#ch-16-2}

### Tool Definition Structure

```go
type aiToolFunc struct {
    Name        string                    // name exposed to the model
    Description string                    // instructions for the model
    Properties  map[string]aiToolParam    // JSON Schema properties
    Required    []string
    ReadOnly    bool                      // read-only: allowed even for read-only documents
    ReadPath    bool                      // supports an optional path to read another, unopened file
    Run         func(env *aiToolEnv, args json.RawMessage) aiToolOutcome
}
```

### Field 1: `Name` (Freeze After Release)

> **A tool name should remain stable after release. Renaming it should be treated as introducing a new tool, not merely renaming the old one.**

This is not only a code-compatibility issue. Models also develop semantic associations with tool names.

For example, after a model has established an association with `get_document_outline`, changing the name to `doc_outline` means that the original name-to-meaning association no longer applies.

There is also a practical issue: historical traces, logs, test assertions and user screenshots all contain the old name.

Therefore, **prefer adding a new tool to extend capabilities rather than changing the name of an already released tool**.

### Field 2: `Description` (Tool Description as Model Prompt)

The source comment states:

> **A tool description is part of the model prompt.** Explicitly explaining when a tool is applicable is more useful than merely listing its functions.

This principle has a concrete engineering application. For example, `get_sheet_meta` may appear in a DOCX session because it supports reading by path. “How many sheets does the XLSX file next to this DOCX contain?” is a reasonable question.

If the description says only “returns worksheet metadata,” the model may call it against the current DOCX. Adding the condition “**when the current document is not a spreadsheet, call this tool only if the user explicitly provides a path to another file**” (that is, `aiToolCrossWorldNote` from [15.3]({{ '/en/office-kernel/part14-ai-bridge.html#ch-15-3' | relative_url }})) immediately reduces this type of incorrect call.

**Applicability boundary:** This restrictive note should be appended only when a tool is retained for cross-format access. It should not be written into the tool's general description.

Otherwise, `get_document_outline`—a primary tool in a DOCX session—would always carry the warning “call only when the user provides a path.” The model might then avoid calling it during a normal DOCX session, creating a new tool-selection problem.

### Field 3: `ReadOnly` (“Reading” Does Not Require Edit Permission)

> Read-only tools should remain available in read-only mode. Reading does not require editing permission; modification requires the corresponding authorization.

This permission distinction allows the system to answer questions about document content even in read-only mode, such as how many images a document contains. If all tools are disabled in this mode, the system cannot provide any document-reading capability.

### Field 4: `ReadPath` (Explicitly Distinguish the Semantics of Path Parameters)

This field illustrates an important interface-design principle: do not infer business semantics from a parameter name.

An inappropriate implementation would be:

```go
if _, ok := fn.Properties["path"]; ok {
    // Treat as path-based document reading.
}
```

This can cause the following problem:

> Several tools have their own `path` parameter, but that path does **not** mean “read this document.” `reload_document`, `read_file`, `write_file`, `list_directory`, `walk_directory` and `create_directory` all use a disk path. If the presence of a map entry is used as the criterion, all these tools may be incorrectly routed through document-path reading:
>
> - `read_file` tries to parse a `.py` file as a document and returns “this format is not yet supported by the engine.”
> - `write_file` and `reload_document` may be rejected because the write tools do not accept a document path.
> - Three otherwise valid tools stop working.

The word `path` has different meanings in these two contexts, even though the field name is the same. When a field name carries different semantics, behavior must be distinguished through an explicit flag rather than inferred from whether the field exists.

The corresponding interface constraint is: **`ReadPath` and `ReadOnly` must both be true**.

Path-based reading is read-only; it does not modify anything. Otherwise, a path-based modification could be lost because the file is never saved. A comment alone is insufficient to enforce this constraint. Tests should verify that a write tool with `ReadPath` enabled fails.

### Field 5: `Run` (Validate in the Tool, Not in the Protocol Layer)

```go
// args is the raw JSON supplied by the model (already confirmed to be valid JSON).
// Field validation is delegated to Run so each tool can decide whether
// unknown fields are hard errors or should be ignored.
Run func(env *aiToolEnv, args json.RawMessage) aiToolOutcome
```

The default policy for unknown fields should be strict: use `DisallowUnknownFields` to treat them as errors.

The reason is that silently ignoring unknown fields can cause parameters not to take effect while the caller believes the operation succeeded.

For example, the model sends `{text:"Chapter 3", color:"#FF0000"}`, while the tool accepts only `selector` and `color`. If `text` is ignored, the call may succeed but change the color of the **entire document**, while the model believes it changed only the heading.

Compared with an explicit failure, this kind of apparent success with an unintended result is more difficult to diagnose.

### Exposure and Authorization of High-Risk Tools

High-risk operations such as command execution, arbitrary file writes and deletion should not be exposed to the model by default. A two-layer control mechanism can be used.

**Layer 1: Do not expose high-risk tools to the model by default.**

```go
func aiToolSpecsDropDanger(specs []aiToolSpec) []aiToolSpec // drop all entries marked Danger
```

**Layer 2: Expose the corresponding capability only when the user explicitly authorizes the current operation. The authorization decision should be based on the user's original input in the current turn.**

```go
allowDanger: allowAll || aiToolDangerAuthorized(userText)
```

`aiToolDangerAuthorized` should be verified with both positive and negative test examples:

| User statement | Authorization result |
|---|---|
| “Delete the chapter about commands.” | **Not authorized**; “commands” refers to document content, not command execution |
| “Change the heading in the command-line interface section.” | **Not authorized** |
| “Please execute this script.” | Authorized |

The engineering value of this function is that it turns the conditions for explicit authorization into executable regression assertions. Without it, authorization decisions can degrade into inconsistent manual judgments.

A further test can assert that a critical security condition remains in the source code:

```go
require.Contains(t, src, "setup.AllowAll || aiToolDangerAuthorized(userText)")
```

This is a direct check intended to ensure that a critical authorization condition has not been accidentally bypassed. For such security constraints, source assertions can supplement behavioral tests by checking that the key decision expression remains present.

### Two Protocol Details for Input Arguments

**Detail 1: In streaming responses, `arguments` arrives in fragments.**

```
Fragment 1: {"sel
Fragment 2: ector":
Fragment 3: {...}}
```

Fragments should first be grouped by `index`, then concatenated in arrival order. Do not overwrite the accumulated string with each subsequent fragment.

If overwrite behavior is used, the tool may receive incomplete JSON and report a parameter-format error even though the model sent the correct data. Diagnosis may then incorrectly focus on the tool's parameter parser.

**Detail 2: `tool_calls` in a request body and `tool_calls` in streaming deltas have different structures.**

A streaming delta includes `index`; the request body sent back must not include it.

A single type with an `omitempty` field cannot safely represent both structures: `index == 0` would be omitted, while a nonzero value would be sent. Therefore, the implementation uses two types: `aiToolCall` and `aiToolCallDelta`.

> General principle: **When the same field has different semantics or constraints at different protocol stages, express those stages using different data types.**

---

## 16.3 Decoupling Tool Invocation from Document Modification {#ch-16-3}

![Figure 16-3]({{ '/office-kernel/assets/fig-16-3-reason-act-split.svg' | relative_url }})

*Figure 16-3. Separation of fast and slow paths: the left-hand loop produces data only; the right-hand path performs document changes. The two sides are connected through a single entry point.*

### Responsibility Boundaries of the Tool-Call Loop

This section focuses on two architectural constraints of the tool-call loop.

> **2. Tools generate operation plans; they do not modify the document directly.** The tool-call loop never writes to the document during its execution. Modification tools only register operation steps in `env.out.steps`. After the loop finishes, the system displays the operation list to the user and completes the subsequent application through `aiRunTaskPlanLoop → aiLoopSession.apply`. This constrains the risk during model invocation to the operation-plan generation stage and prevents the model from directly changing document content while the loop is running.

> **4. The loop layer does not parse tool arguments.** According to the protocol, `Arguments` is a JSON string and should be parsed and validated by the specific tool. If the loop layer parses it early, parameter errors such as unknown fields may be misclassified as transport-layer failures rather than tool-execution errors that can be returned to the model for correction.

Together, these constraints establish a fast/slow execution architecture:

| Stage | Fast/slow | Responsibility | Cost of failure |
|---|---|---|---|
| ReAct loop | Fast; disposable | Think, retrieve information and add steps to a plan | Produces a bad plan, which can be discarded |
| Plan application | Slow; requires care | Compile operations, apply, validate and roll back | The document may be modified incorrectly |

If tool invocation and document modification are combined in one execution path, the difference may not be obvious in a simple demonstration. But when the model repeats a call in a later round, modifications from earlier rounds may already have accumulated. The error becomes difficult to locate, and the execution boundary is no longer easy to restore.

### Controlling Tool-Trace Length While Preserving Information

Tool traces commonly record calls and result summaries in readable form, such as “`get_document_outline` → returned 6 headings.” Because traces are persisted and displayed to users, their storage size must be limited:

```go
aiTraceMaxTools        = 240       // maximum number of tool-trace entries
aiTraceToolHeadKeep    = 24        // always retain the first 24 entries
aiTraceToolsBudget     = 1 << 20   // separate tool-trace byte budget (1 MiB)
aiTraceToolFilesMax    = 200
aiTraceToolOutputRunes = 1200      // maximum output length per entry
```

`HeadKeep` is an important design decision.

Simply deleting the earliest records when the limit is exceeded may discard the most valuable context. Initial tool calls reveal how the model understood the task. If they are removed, the remaining trace may contain only later local operations, making it difficult to determine whether the deviation originated in the model's initial understanding.

A separate byte budget (`1 << 20`) is also used for tool traces to prevent them from competing with conversation text for the same storage allowance. If they share a budget, one excessively long tool output may consume the space needed for conversation history and deprive the model of necessary context.

The per-entry output limit of 1,200 runes controls the size of individual records and prevents verbose output from consuming too much trace space.

### Handling the `doc` Field During History Replay

During a live interaction, the “proposal” mechanism (see [15.3]({{ '/en/office-kernel/part14-ai-bridge.html#ch-15-3' | relative_url }})) stores the complete proposed text in the `doc` field of the receipt.

During persistence and history replay, however, the server proactively sets that field to `nil`:

```go
// History replay has no doc (server sets e.Doc = nil), so after refresh
// there is no Apply button. This is intentional.
```

There are two main reasons:

1. **Size:** ten proposals in one conversation would mean ten copies of the complete document. The trace budget would be exceeded.
2. **Correctness:** after a refresh, the document version referenced by the proposal may no longer be the same.

Providing an Apply button would allow a proposal based on an old document to overwrite a newer document.

> General principle: **A proposal's applicability is time-dependent.** Persisted history should retain the historical proposal itself, not assume that it remains applicable to the current document in a later session.

### After Saving: Metadata

Maintaining metadata after a document is saved is not part of model inference, but it is an important component of an AI-assisted editing workflow.

An OOXML package's `docProps/core.xml` contains fields describing who created or modified the document and when:

```xml
<cp:coreProperties ...>
  <dcterms:created>...</dcterms:created>
  <dc:creator>...</dc:creator>
  <cp:lastModifiedBy>...</cp:lastModifiedBy>
  <dcterms:modified>...</dcterms:modified>
</cp:coreProperties>
```

Four engineering constraints matter.

**Fact 1: Element ordering has compatibility requirements.**

`created / creator / lastModifiedBy / modified` is the order used by WPS. Changing the order may cause some versions to treat the file as damaged. Therefore, do not simply append elements. Write or replace each element in its required position.

**Fact 2: Core properties and legacy properties have bidirectional mappings.**

`dc:title` maps to OLE2 `SummaryInformation` pid2; `cp:lastPrinted` maps to pid11.

When converting `.doc` to `.docx`, the title must therefore be read from the legacy property stream. When saving in the reverse direction, both property representations should be synchronized. Otherwise, the title may be lost after format conversion.

**Fact 3: `lastModifiedBy` should accurately identify the document modifier.**

If every AI-assisted modification sets `lastModifiedBy` to “PenPilot,” the user will see “Last modified by: PenPilot” when opening the document. In a workflow where the user confirms and saves the modification, that record is inaccurate. The modifier should be the user who actually performed the save.

The corresponding rules are:

- **Saved by the user:** set `lastModifiedBy` to the user.
- **AI generates a proposal, the user applies it and saves:** `lastModifiedBy` remains the user, because the AI only proposed the change and did not directly save the file.
- **AI writes the file directly:** if such a workflow is supported, define a separate modifier identity and provenance policy. That execution path is not part of the design described in this chapter.

**Fact 4: Update `modified`, but preserve `created`.**

`created` represents the document's creation time and should not be overwritten during subsequent saves.

For both Save As copies and saves to the original file, retain the original creation time and update the modification time. A copy should inherit the source file's `created` value while refreshing `modified`.

### Implementation Risks and Verification

**Pitfall 1: Combining the “trace limit” and “conversation-history limit” into one counter.**

They grow at different rates. One round may generate dozens of tool traces, while conversation history may gain only one message. If they share a budget, tool-intensive activity may consume space needed for conversation history.

**Problem 2: Calling `ApplyEditOps` directly inside a `Run` function.**

This appears to reduce intermediate steps, but if the model repeats a call, modifications from multiple rounds may be applied directly to the document. The batches can no longer be rolled back together as one unit.

**Pitfall 3: Forgetting `lastModifiedBy`.**

Even when editing itself works, incorrect modifier metadata can confuse users—for example, labeling a file saved by the user as modified by PenPilot.

**Verification:**

- **Loop layer:** use an injectable `aiToolModelCaller` to run scenarios for limit exhaustion, idle loops and text-only responses.
- **Tool layer:** registry-shape tests should pin the count, verify that allowlisted names exist and check the `ReadPath`/`ReadOnly` contract.
- **Metadata layer:** after saving, parse `core.xml` again and assert the **element order**, not merely the presence of the content.

---

## Chapter Summary

1. **Tool-call stagnation is caused by a lack of new, useful information, not necessarily by excessive call count.** Count limits cannot detect every such case; a stall circuit breaker is also needed (three consecutive rounds without new information).
2. **When a limit is reached, stop accurately and record a warning visible to the user.** Otherwise, a stopped run looks like a completed run.
3. **Errors should provide facts, not prescribe the next action.** “Use list_directory” may send the model down another incorrect path.
4. **Tool descriptions are part of the prompt.** Explaining when a tool should be used is more important than merely describing what it does. Restrictive notes should be attached only to the tool specification retained for cross-format access.
5. **`ReadPath` must be an explicit flag.** Do not infer it from the presence of a `path` parameter; the same field name can have different meanings in different contexts.
6. **Unknown input fields should produce hard errors.** Silently ignored fields are a common source of “the model thought it worked” failures.
7. **Separate fast and slow paths.** The loop generates steps that can be discarded; application follows a separate path that can be rolled back. Combining them means giving up the rollback boundary.
8. **Saving has another responsibility: metadata.** Preserve the required `core.xml` element order, synchronize bidirectional mappings and identify the correct `lastModifiedBy`.

The next chapter examines the execution stage of document modification, focusing on transaction boundaries, rollback scope and verification of modification results.
