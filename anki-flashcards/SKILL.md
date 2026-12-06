---
name: anki-flashcards
description: >-
  Create, audit, and improve atomic Anki flashcards grounded in Dr. Piotr Wozniak's
  SuperMemo Twenty Rules of Formulating Knowledge and tailored to the user's custom
  `.Basic Type` and `.Cloze Type` typed-answer templates (TSV import & AnkiConnect API).
  Use whenever the user asks to generate flashcards from lectures/notes/PDFs, refactor
  wordy or hard-to-remember cards, fix Anki leeches, or export/push decks to Anki.
---

# Anki Flashcards — Creation & Optimization Skill

This skill enforces **Dr. Piotr Wozniak's Twenty Rules of Formulating Knowledge** (SuperMemo) combined with the user's exact typed-answer Anki templates (`.Basic Type` and `.Cloze Type`).

## Reference Files & Tools

- **Twenty Rules Detailed Guide & Before/After Patterns**: [twenty_rules_reference.md](./references/twenty_rules_reference.md)
- **Exact Note Types, Field Names & Import Schemas**: [note_types_import_guide.md](./references/note_types_import_guide.md)
- **Validator, Leech Puller & AnkiConnect Sync Script**: [anki_tool.py](./scripts/anki_tool.py)

Read the relevant reference file before authoring or auditing cards if you need exact field names, `mungeCloze` rules, or anti-pattern transformations.

---

## Core Authoring Principles (Wozniak's 20 Rules Distilled for Typed Anki)

1. **Understand & Build the Whole First (Rules 1–3)**: Never turn incomprehensible raw text into cards, and **never jump straight into niche formulas or numerical edge cases before covering core mental models**. Always start every new deck with a **`00 - Core Concepts`** subdeck (tagged `core-concept high-yield`) containing crisp *"What is X physically?"*, *"How does X work?"*, and *"Why do we do X?"* foundation cards before adding specific numbers, equations, or legal limits. Aim for **~20–30% foundational conceptual cards**. **Never make cards whose answer is the numerical result of a worked example/exercise (`Ex 02 -> 1.60 m`)**, and omit low-yield raw script lookup numbers/tables — extract only the general **formula** or missing **concept** so the learner comprehends mechanisms instead of memorizing every number in the script.
2. **Minimum Information Principle (Rule 4)**: One card = one atomic retrieval path. Keep questions crisp and **typed answers ultra-short (1–3 words or a single value/symbol)**. Complex multi-fact cards force the entire card to reset to the schedule of its hardest sub-fact.
3. **Choose the Right Note Type (Rules 5 & 8)**:
   - Use **`.Basic Type`** for direct crisp Q→A prompts where a single unambiguous target string is typed (`{{type:Answer}}`).
   - Use **`.Cloze Type`** for contextual statements, equations, and rapid textbook conversion (`{{c1::short target}}`). Never put HTML tags or `<`/`>` inside `{{cN::...}}`. Keep cloze targets short because `mungeCloze` renders an `11ch` inline `<input>`. For **multi-case, comparison, or semicolon-separated cloze cards** (2+ parallel branches/items), format vertically with a crisp header + centered left-aligned `<ul>` (`Header:<ul style="display:table;text-align:left;margin:0.45em auto 0;padding-left:1.25em;"> <li>Case A: {{c1::...}}</li> <li>Case B: {{c2::...}}</li> </ul>`); the `.Cloze Type` template auto-shuffles `<ul>` bullets (use `<ol>` or `class="no-shuffle"` for fixed sequences), so always keep distinct `cN` per bullet (`c4::Key: c1::Value` bidirectional pairs supported).
   - Use **Imagery & Graphic Deletion (Rules 6 & 8)** whenever spatial, anatomical, process-flow, or chart knowledge is involved. Reference media by bare filename (`<img src="file.png">`), never filesystem paths.
4. **Destroy Sets & Tame Enumerations (Rules 9–10)**:
   - **Never ask for unordered sets** of >3 items (e.g., *"List all EU members"*). Split into historical/causal/functional sub-items or convert into an ordered enumeration.
   - Convert unavoidable **ordered enumerations / sequences / steps** into **overlapping cloze deletions** (e.g., testing 1–3 steps at a time with neighboring steps visible as anchors).
5. **Combat Memory Interference (Rules 11–16)**:
   - **Optimize wording (Rule 12)**: Keep prompts razor-sharp — target **5–14 words** for `.Basic Type` (1 line!) and **8–20 words** for `.Cloze Type`. Cut filler ("What is the name of...", "Which ... is preferred over..."). Put optional nuance, full definitions, mnemonics, and etymology in the Hint field (`Answer Hint/Etimology/Examples` or `Answer Hint/Etimology`), never in the typed target.
   - **Clean card fronts (Rules 6 & 12)**: **Never put full text-heavy lecture slide screenshots in `Question image` / `Question Image` (front)** — they flood the front with visual noise and leak answers. Put full slide references in `Answer Image` (back), and only put clean, text-free cropped diagrams or graphic occlusions on the front.
   - **Context cues (Rule 16)**: Always populate the `Theme` field and use clean hierarchical decks (`Subject::Topic::Subtopic`) so the brain immediately enters the right semantic namespace before reading the question.
   - **Contrast & anchor similar items (Rules 7, 13–15)**: When two items interfere (e.g., similar terms, numbers, or mechanisms), anchor them to known memories, concrete/vivid/emotional examples, mnemonics (pegs, etymology), or explicit contrast notes in the hint field.
6. **Planned Redundancy (Rule 17)**: Redundancy in *separate* simple cards does not violate Rule 4. For high-value concepts, create multiple angles: active & passive pairs (term ↔ definition), derivation steps of key equations, and visual + conceptual cards.
7. **Sources, Date Stamping & Prioritization (Rules 18–20)**:
   - Always populate the metadata source field (`Link to Notes, extra materials` / `Links to notes / extra materials`) with slide page, textbook chapter, or note link.
   - Stamp volatile facts (regulations, statistics, software versions, limit values) with the year/version (e.g., `17. BImSchV (2024)`).
   - Tag priority clearly (e.g., `high-yield`, domain tags) so exam-critical fundamentals can be prioritized.

---

## Workflow A: Creating New Atomic Flashcards

1. **Comprehension & Coverage Map (Rules 1–3, 20)**:
   - Read all source materials (slides, notes, PDFs) completely.
   - Extract key figures/diagrams as PNGs if visual concepts exist (when a `.docx` accompanies a `.pdf`, extract original images directly from `word/media/*` inside the `.docx` zip; otherwise render PDF pages or crop schematics into a `media/` folder).
   - Map all distinct concepts, formulas, quantitative benchmarks, mechanisms, and comparisons so nothing important is missed.
2. **Draft Atomic Cards (Rules 4–19)**:
   - Split every compound fact, list, or multi-step process into atomic `.Basic Type` and `.Cloze Type` cards.
   - Check every **`.Basic Type`** card: `Answer` is plain text (1–3 words/numbers, no HTML, no trailing spaces); field names use exact casing (`Question image`, `Answer Hint/Etimology/Examples`, `Link to Notes, extra materials`).
   - Check every **`.Cloze Type`** card: `Question` has `{{c1::...}}` with plain-text 1–3 word targets; put formatting outside braces (`<b>{{c1::ATP}}</b>`); leave `Answer` empty unless an extra takeaway is needed; field names use exact casing (`Question Image`, `Answer Hint/Etimology`, `Links to notes / extra materials`).
   - Populate `Theme`, `Hint` (etymology, contrast, mnemonic, derivation), `Source`, and space-separated lowercase `Tags` on every note.
   - **Anki MathJax & HTML strictly**: Use `\(...\)` for inline symbols and **centered display blocks `\[...\]` on formula cards** (putting MathJax cloze closures directly inside `\[...\]`, e.g. `Title:\[ X = {{c1::0.622}} \cdot \frac{a}{b} \]`, with a space `{ {{c1::...}} }` whenever a cloze sits inside TeX braces) — NEVER `$...$`, and ALWAYS HTML `<i>`/`<b>`/`<br>` instead of Markdown `*...*`. Avoid bare `}}` and raw `<` inside MathJax (`} }`, `\lt`).
3. **Export Deliverables**:
   - Generate separate TSV files for `.Basic Type` (`#notetype:.Basic Type`) and `.Cloze Type` (`#notetype:.Cloze Type`) with Anki 2.1.54+ headers (`#separator:Tab`, `#html:true`, `#deck:...`, `#tags column:8`).
   - Generate an AnkiConnect JSON batch (`addNotes` payload) when pushing to Anki Desktop.
4. **Validate & Push**:
   - Run the validator before finishing:
     ```bash
     python3 ~/.gemini/config/skills/anki-flashcards/scripts/anki_tool.py validate \
       --basic path/to/basic.tsv --cloze path/to/cloze.tsv --media path/to/media
     ```
   - Fix any schema errors and review any Wozniak heuristic warnings (long answers, set-like comma lists, wordy prompts, missing sources).
   - If Anki Desktop with AnkiConnect (`http://127.0.0.1:8765`) is running and the user wants direct import, push decks, media, and notes (`push` automatically deduplicates by `(modelName, Question)` and sets `allowDuplicate: true` so shared `Theme` values never cause false-positive rejections; pass `--dry-run` to preview first):
     ```bash
     python3 ~/.gemini/config/skills/anki-flashcards/scripts/anki_tool.py push \
       --json path/to/ankiconnect.json --media path/to/media
     ```

---

## Workflow B: Auditing & Improving Existing Flashcards (Including Leeches)

Use this workflow when the user asks to review, optimize, split, or fix existing cards, decks, TSV files, or Anki leeches.

1. **Acquire Cards to Audit**:
   - From local files: read the user's `.tsv`, `.csv`, `.json`, or `.md` flashcard files.
   - From live Anki (via AnkiConnect): pull leeches, high-lapse cards, or a specific deck:
     ```bash
     python3 ~/.gemini/config/skills/anki-flashcards/scripts/anki_tool.py pull \
       --query "tag:leech" --out leeches_dump.json
     ```
     *(Or use `--query 'deck:"Deck Name" prop:lapses>=3'` to find struggling cards before they become leeches.)*
2. **Diagnose Violations Against the 20 Rules**:
   For each flagged card, classify the failure mode:
   - **Rule 1–2 (Comprehension gap)**: Card asks for jargon or detail without conceptual grounding → add a brief intuitive explanation/analogy in the Hint field or create a prerequisite basic card.
   - **Rule 4 (Bloated / multi-fact)**: Prompt or answer tests multiple facts → split into 2+ atomic cards (1–3 word typed targets).
   - **Rule 6/8 (Missing visual)**: Spatial/structural/chart card relies on clumsy verbal description → attach diagram or recommend graphic deletion / image occlusion.
   - **Rule 9–10 (Set / Enumeration trap)**: Card asks to list 4+ unordered items → decompose into causal/grouped sub-cards or overlapping clozes.
   - **Rule 11 (Memory interference)**: Card gets confused with a sibling card → sharpen prompt wording, add explicit disambiguating context in `Theme`/`Question`, and add a **"Contrast with X"** note + mnemonic/vivid example in the Hint field.
   - **Rule 12 (Wordy / ambiguous)**: Trim filler words so the cue hits instantaneously; move secondary details to the Hint field.
   - **Rule 18–19 (Stale / unsourced)**: Add source reference and year/version date stamp.
3. **Apply & Verify Improvements**:
   - Present a concise diagnostic summary (counts of split, tightened, de-interfered, and enriched cards) and before/after examples for major rewrites.
   - Re-run `anki_tool.py validate` on updated exports.
   - For live Anki edits (only after confirming destructive/in-place updates or when explicitly asked by the user):
     - Use `anki_tool.py update --json updates.json` to update existing note fields in place (preserving review history for minor wording/hint/interference fixes).
     - When splitting 1 bloated card into N atomic cards, add the new atomic notes via `push` and suspend or tag the old bloated note (e.g., `split-archived`) rather than silently deleting without consent.
