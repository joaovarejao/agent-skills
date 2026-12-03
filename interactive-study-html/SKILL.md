---
name: interactive-study-html
description: >-
  Convert lecture slides, PDFs, or course notes (including German or other non-English
  materials) into a self-contained interactive English HTML study application with
  KaTeX math, extracted slide figures, domain simulators/calculators, searchable formula
  sheet and bilingual glossary, flashcard trainer, and persistent KaTeX-safe text
  highlighting with a collapsible side-margin notes panel. Use when the user asks to
  turn slides or course materials into an HTML study guide or browser learning app.
---

# Interactive Study HTML App Skill

Build a clean, browser-ready English study application from lecture PDFs/slides.

## 1. Source Ingestion & Figure Extraction
1. Inspect all PDFs/documents in the target folder completely.
2. On Linux, extract PDF text with Python `pypdf` (avoid assuming `fitz`/PyMuPDF is installed) and render key figure/diagram pages as PNGs via `pdftoppm -png -r 150 -f <page> -l <page> input.pdf prefix` into `<output>/media/`.
3. Translate non-English materials into clear, natural English while preserving original technical terms in a searchable bilingual glossary.
4. Structure every module **concepts-first**: explain physical/conceptual intuition ("What is X?", "Why does it happen?") before equations, tables, or edge cases.

## 2. Core App Architecture (`<output>/`)
Organize cleanly into modular static files that open directly in any browser:
- `index.html`: Shell with sidebar module navigation, search, KaTeX auto-render, and toggleable Study Margin drawer.
- `css/styles.css`: Clean readable typography, responsive layout, highlight color tokens, and side-panel styling.
- `js/content_data.js`: Structured modules, conceptual callouts, slide figure references, searchable formula sheet, and bilingual glossary.
- `js/calculators.js`: 3–6 interactive domain calculators/simulators (sliders/inputs with live outputs) for key course equations and trade-offs.
- `js/flashcards_data.js` & `js/app.js`: Built-in flashcard trainer + navigation, search, and KaTeX rendering (`\(...\)` / `\[...\]` or `$...$` configured consistently).
- `js/annotations.js`: Persistent highlighting & side-notes engine (see Section 3).

## 3. Mandatory Highlighting & Side-Notes System (`js/annotations.js`)
Every generated HTML study app MUST include:
1. **KaTeX-Safe Text Highlighting**: Walk DOM text nodes inside article content while explicitly skipping `.katex`, `.katex-display`, `code`, `pre`, `button`, and `input` subtrees so math rendering and interactive controls never break.
2. **Floating Selection Popover**: Appears near text selection with 4 highlight colors (e.g., yellow, green, blue, pink), an **Add Note** action, and a **Remove Highlight** option when clicking an existing highlight.
3. **Collapsible Right-Hand Study Margin Panel**: Lists highlights and freeform side notes grouped by current module (with click-to-scroll-and-flash jump to source text, inline note editing, and deletion).
4. **Persistence & Portability**: Auto-save all highlights and notes to `localStorage` namespaced by course/app key, plus one-click **Export Markdown**, **Export JSON**, and **Import JSON** backup buttons.

## 4. Verification Before Finishing
1. Run `node --check` on every generated `.js` file to verify zero syntax errors.
2. Verify all `<img src="media/...">` references exist on disk.
3. Confirm KaTeX delimiters are balanced and no raw unrendered LaTeX leaks into static UI strings.
