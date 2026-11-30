---
title: "Appendix H: References and Technical Specifications"
sub: "App. H"
vol: "Appendices"
vol_short: "Appendices"
order: 20
book: true
lang: en
date: "2026-11-28"
desc: "Principal technical specifications, open-source reference implementations, and experimental conditions cited throughout the book, together with conventions for references and version information."
tags: ["Office", "Document Engine", "References"]
level: "Reference"
prereq: "None"
goals:
  - "Distinguish conclusions derived from specifications, software implementation behavior, and experiments in this book"
  - "Locate the relevant standards and reproducible reference implementations for each file format"
  - "Prioritize standards texts, official technical documentation, and verifiable project materials"
nav_prev: "/en/office-kernel/lab.html"
nav_prev_title: "Appendix G: Laboratory Exercises"
---

# Appendix H: References and Technical Specifications

This appendix consolidates the principal technical specifications, reference implementations, and experimental materials cited throughout the book. It also defines conventions for citation markers and version information. Technical conclusions concerning normative requirements, software behavior, or experimental results should identify the type of source on which they are based so that readers can verify the original material.

## H.1 Citation and Versioning Conventions

For key technical conclusions that may affect a reader's interpretation, the book recommends classifying the source into three categories and marking it at first use or in the relevant table. The absence of a marker does not mean a conclusion has been verified; supporting evidence should still be traceable to a standards clause, implementation version or experimental record.

| Marker | Meaning | Interpretation |
|---|---|---|
| [SPEC] | Behavior explicitly required or permitted by a standards document | Indicates a normative requirement or permission; individual software implementations may still differ |
| [IMPLEMENTATION] | Observed behavior of mainstream software (such as Word, LibreOffice, or Acrobat) or an open-source library | Describes the behavior of a particular implementation and may change between software versions |
| [EXPERIMENT] | Results measured using the reference implementation in this book under controlled conditions | Valid only under the stated experimental conditions; results must be revalidated in a different environment |

For example, image resources are commonly stored in the `word/media/` directory. This is a common implementation convention. The OOXML specification governs the relationships between parts and the references to their targets; the conventional directory layout should not be misrepresented as a normative requirement.

## H.2 Office File-Format and Container Specifications

| Specification | Identifier | Coverage in this book |
|---|---|---|
| Office Open XML | ECMA-376; ISO/IEC 29500 | Chapter 4: OOXML (DOCX / XLSX / PPTX); Chapter 13: writing changes back |
| OPC (Open Packaging Conventions) | ECMA-376 Part 2 | Chapter 3: containers; Chapter 4: relationship graph |
| Strict and Transitional conformance classes | Relevant clauses of ISO/IEC 29500-1 | Chapter 4: compatibility |
| Markup Compatibility and Extensibility | ECMA-376 Part 3 | Chapter 4: handling extension elements |
| OpenDocument Format | ISO/IEC 26300 (ODF 1.2/1.3) | Chapter 7: conversion comparisons |
| OLE2 / Compound File Binary | MS-CFB | Chapter 5: legacy binary Office formats |
| Word 97–2003 binary formats | MS-DOC; MS-XLS; MS-PPT | Chapter 5 |
| RTF | MS-RTF specification | Chapter 9: lightweight text formats |

## H.3 PDF and Graphics-Format Specifications

| Specification | Identifier | Coverage in this book |
|---|---|---|
| PDF 1.7 | ISO 32000-1 | Chapter 6: objects, content streams, and fonts |
| PDF 2.0 | ISO 32000-2 | Chapter 6: incremental updates and object streams |
| PDF/A | ISO 19005 series | Format ecosystem: long-term archival |
| PDF/UA | ISO 14289 | Format ecosystem: accessibility and Tagged PDF |
| SVG | W3C SVG 1.1 / SVG 2 | Chapter 12: rendering backends |
| XPS | ECMA-388 | Format ecosystem: fixed pages and printing |
| EMF / WMF | MS-EMF; MS-WMF | Chapter 8: metafiles |
| DjVu | DjVuLibre documentation and format notes | Chapter 8: scanned documents |

## H.4 Text Encoding, Fonts, and Typesetting

| Specification / technology | Source | Coverage in this book |
|---|---|---|
| Unicode Line Breaking Algorithm | UAX #14 | Chapter 11: line breaking |
| Bidirectional Algorithm | UAX #9 | Chapter 11: mixed-direction text and BiDi |
| East Asian Width | UAX #11 | Chapter 11: CJK width |
| Text Segmentation | UAX #29 | Chapter 11: grapheme clusters |
| OpenType / TrueType | OpenType specification (Microsoft / Adobe) | Chapter 11: font metrics and glyphs |
| Text shaping | HarfBuzz documentation | Chapter 11: complex scripts |
| Font loading and rasterization | FreeType documentation | Chapter 12: rendering |
| Line-breaking algorithm | Knuth & Plass, *Breaking Paragraphs into Lines* (1981) | Chapter 11: optimal line breaking |

## H.5 Document Security and Encryption

| Topic | Source | Coverage in this book |
|---|---|---|
| XML External Entity attacks | OWASP XXE Prevention Cheat Sheet | Chapter 14: security testing |
| Decompression bombs | Resource limits and secure handling practices in decompression libraries | Chapter 14: security testing |
| Macros and embedded objects | MS-OFFMACRO and related specifications | Chapter 14: security testing |

## H.6 Open-Source Projects and Reference Implementations

The following projects provide comparative material for format processing, document models, and text layout. Readers can examine the relevant modules to compare architectural decisions and implementation strategies.

- **LibreOffice:** An open-source office suite supporting numerous office-document formats. It can be used to observe real-world format-handling behavior and as a reference for conclusions marked [IMPLEMENTATION].
- **Apache POI:** A Java library for processing Office documents. It covers OOXML and some legacy binary formats and can be used to verify part structures and field definitions.
- **pdf.js / PDFBox / MuPDF:** PDF parsing, processing, and rendering projects with different design goals and implementation trade-offs.
- **docx4j / python-docx:** Document-processing libraries that expose higher-level OOXML object models. They are useful for comparing abstraction strategies and coverage.
- **HarfBuzz / FreeType:** Foundational libraries for text shaping and font processing, respectively, and useful references for related algorithms and API design.

> **Note:** These projects are cited for technical comparison; the implementation described in this book was developed independently. Specific behavior observed in these projects should be marked [IMPLEMENTATION], with the corresponding software or library version identified.

## H.7 Experimental Environment and Reproducibility

Conclusions marked [EXPERIMENT] are valid only when the following conditions are satisfied:

1. **Consistent font environment:** Use the same font files and font-metrics implementation. Differences in font files or versions may change measured glyph widths.
2. **Consistent layout parameters:** Keep page dimensions, margins, line spacing, and zoom factors unchanged.
3. **Consistent rendering environment:** Use the same rendering backend and DPI. Pixel-level comparison is meaningful only when the rendering environment is consistent.
4. **Explicit software versions:** Record the exact versions of the tested software, such as Word, LibreOffice, and Acrobat.

5. **Experimental traceability:** Preserve raw measurements, sample SHA-256 values, code commit IDs, build flags, environment details and correctness assertions. Performance figures in the text should link to their records; summary numbers or screenshots alone do not constitute a complete evidence chain.
6. **Explicit statistical method:** Measure cold starts and warm runs separately, retain per-run data, and define whether a reported value is a mean, median, percentile or peak. Do not report percentiles with unjustified precision when the sample size is insufficient.
7. **Classify conclusions:** Distinguish reproducible results, observational results and design expectations. Results that have not been independently repeated must not be presented as stable performance gains.


If these conditions are not maintained, experimental results should be used at most to compare semantic and geometric consistency. They should not be used to claim pixel-level equivalence.
