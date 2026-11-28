---
layout: default
lang: en
title: "Document Engine"
permalink: /en/
---
<section class="hero cover">
  <div class="hero-main">
    <h1>Document Engine</h1>
    <p class="subtitle">From File Parsing to Layout, Rendering and Intelligent Editing</p>
    <p class="tagline">A Technical Guide to Office, PDF and E-book Formats</p>
    <p class="muted">An engineering-oriented treatment of document formats, semantic models, typesetting, rendering and structured editing.</p>
  </div>
  <figure class="cover-art">
    <a href="{{ '/assets/img/cover.png' | relative_url }}" target="_blank" rel="noopener">
      <img class="cover-img" src="{{ '/assets/img/cover.png' | relative_url }}" width="1024" height="1536" alt="Cover of Document Engine">
    </a>
  </figure>
</section>
<div class="prose overview">
  <h2>About This Book</h2>
  <p>Document-processing systems bring together file-format parsing, document-structure modeling, page-layout computation, graphics rendering, content editing and persistence. File formats differ substantially in their data organization, semantic models and layout mechanisms. Cross-format processing therefore requires more than format-specific parsers: it requires a common document representation, reliable layout behavior, high-fidelity editing and robust data-integrity controls.</p>
  <p>This book examines the design and implementation of document-processing engines. It covers the internal structures and parsing techniques of ZIP, OLE2, OOXML, PDF, EPUB and related formats, followed by unified document models, font metrics, line breaking, paragraph and table layout, pagination and multi-backend rendering. It then addresses structured editing, document write-back, differential comparison, transaction management and fidelity verification.</p>
  <p>For intelligent document processing, the book distinguishes the responsibilities of a deterministic document kernel from those of probabilistic language models, and discusses structured addressing, tool invocation, transaction control and human–machine collaboration.</p>
  <p>Explanations are grounded in implementation code, technical specifications, test cases and engineering incidents. The intended result is a practical reference for engineers building document engines, Office-compatible systems and intelligent document applications.</p>
  <h2>Technical Scope</h2>
  <p>The material is organized in six volumes, progressing from file containers and data formats through parsing, a unified document model, layout computation, graphics rendering, structured editing and write-back, and finally AI integration, system architecture and performance optimization.</p>
  <h2>Suggested Reading Paths</h2>
  <ul class="vol-list">
    <li><strong>Foundations:</strong> Study common document formats, file containers, encodings and structural parsing.</li>
    <li><strong>Implementation:</strong> Focus on format parsing, the unified document model, layout, rendering and editing pipelines.</li>
    <li><strong>System design:</strong> Focus on model architecture, layout constraints, quality verification, AI integration and performance engineering.</li>
  </ul>
  <h2>Intended Readers</h2>
  <p>This book is intended for engineers working on document-processing engines, Office-compatible systems, e-book readers and intelligent document applications. Readers should have basic programming experience. Go is used in the reference implementation; the underlying principles are language-independent, although familiarity with Go will make the code easier to follow. Prior knowledge of Office file internals is not required.</p>
  <h2>Volumes</h2>
  <ol class="vol-list">
    <li><strong>Volume I — Document Formats and Fundamentals:</strong> bytes, containers, encodings, units and measurement.</li>
    <li><strong>Volume II — Document Format Parsing:</strong> OOXML, binary Office, PDF, e-books and lightweight formats.</li>
    <li><strong>Volume III — Unified Models, Layout and Rendering:</strong> intermediate representations, semantic sources of truth, fonts, line breaking, layout and display lists.</li>
    <li><strong>Volume IV — Document Editing and Engineering Quality:</strong> structured editing, transactions, diffs, fidelity and testing.</li>
    <li><strong>Volume V — The AI-Native Document Kernel:</strong> deterministic kernels, probabilistic models, stable addressing, agent tools, transactions and human review.</li>
    <li><strong>Volume VI — System Architecture and Performance:</strong> engineering evolution, performance baselines, incremental computation and optimization.</li>
  </ol>
  <p>See the <a href="{{ '/en/catalog.html' | relative_url }}">complete contents</a> for the chapter list. The Chinese edition remains the source text; the English edition is maintained as a separate translation.</p>
</div>