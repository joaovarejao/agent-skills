# Anki Note Types & Card Import Specification

Reference guide for generating, validating, and importing cards into **`.Basic Type`** and **`.Cloze Type`** (via Anki Desktop TSV import or AnkiConnect JSON API at `http://127.0.0.1:8765`).

> **Critical:** Field names and note type names are **case-sensitive**, including leading dots (`.Basic Type`, `.Cloze Type`), spelling (`Etimology`), capitalization (`Question image` vs `Question Image`), and punctuation.

---

## 1. `.Basic Type`

- **Note Type Name:** `.Basic Type`
- **Card Template:** `Card 1`
- **Behavior:** Standard front/back card with a full-width typed-answer box (`{{type:Answer}}`). No cloze processing.

### Exact Fields (in Positional Order)

| # | Exact Field Name | Required | Rendered On | Content Rules |
|---|---|---|---|---|
| 1 | `Theme` | No | Front & Back (header) | Short topic/concept heading (plain text, e.g. `Cellular Respiration`). Acts as Rule 16 context cue. |
| 2 | `Question` | **Yes** | Front & Back (`1.5rem` serif) | Main prompt/question. HTML allowed (`<br>`, `<b>`, `<code>`, LaTeX `\( ... \)`). |
| 3 | `Question image` *(lowercase `i`)* | No | Front & Back | Optional visual prompt: `<img src="filename.png">` (file stored in Anki `collection.media`). |
| 4 | `Answer` | **Yes** | Front (`{{type:Answer}}` input) & Back (diff) | **Keep short (1–3 words) and plain text** — exact string the user must type. No HTML tags, no `<`/`>`, no trailing whitespace. |
| 5 | `Answer Image` *(capital `I`)* | No | Back | Optional diagram/image shown after reveal: `<img src="filename.png">`. |
| 6 | `Answer Hint/Etimology/Examples` | No | Back (below `. . .` separator) | Mnemonics, etymology, explanations, contrast notes, nuance, and example sentences. HTML allowed. |
| 7 | `Link to Notes, extra materials` | No | *(Not displayed on card)* | Source citations (slide page, textbook, URL, Obsidian link) & date stamps. |

---

## 2. `.Cloze Type`

- **Note Type Name:** `.Cloze Type`
- **Card Template:** `Cloze`
- **Behavior:** Cloze deletion card (`{{cloze:Question}}`) with inline text input(s) injected directly into the sentence (`{{type:cloze:Question}}` + `mungeCloze`).

### Exact Fields (in Positional Order)

| # | Exact Field Name | Required | Rendered On | Content Rules |
|---|---|---|---|---|
| 1 | `Theme` | No | Front & Back (header) | Short topic/concept heading (plain text). Acts as Rule 16 context cue. |
| 2 | `Question` | **Yes** | Front (clozed + inline input) & Back (revealed) | Must contain at least one `{{c1::answer}}` or `{{c1::answer::hint}}`. |
| 3 | `Question Image` *(capital `I`)* | No | Front & Back | Optional visual prompt: `<img src="filename.png">`. |
| 4 | `Answer` | No | Back (below `<hr>`, if non-empty) | Optional extra takeaway/clarification; **leave empty** if the cloze sentence is self-contained. |
| 5 | `Answer Image` *(capital `I`)* | No | Back | Optional diagram/image shown on Back: `<img src="filename.png">`. |
| 6 | `Answer Hint/Etimology` | No | Back (below `. . .` separator) | Mnemonics, etymology, contrast notes, extra context. HTML allowed. |
| 7 | `Links to notes / extra materials` | No | *(Not displayed on card)* | Source citations & date stamps. |

### Cloze-Specific Rules (`mungeCloze`)

- **Keep cloze targets short (1–3 words):** Inline `<input>` boxes render at `width: 11ch; min-width: 96px;`. Long phrases inside `{{c1::...}}` are frustrating to type and diff.
- **No HTML tags or `<`/`>` inside `{{cN::...}}`:** Put formatting and inequality signs *outside* the cloze braces (e.g. `<b>{{c1::ATP}}</b>`, `< {{c1::0.05}}`), because `{{type:cloze:Question}}` compares plain typed characters and `<` can be parsed as HTML.
- **Multiple blanks with the same `cN` number:** Supported. Typing into inline inputs joins distinct values with `", "` (e.g., `alpha, beta`) and skips consecutive identical values.
- **Hints (`::hint`):** Optional inside `{{c1::mitochondria::organelle}}`. Because `mungeCloze` replaces the cloze span with an inline `<input>`, place essential context in the surrounding sentence rather than relying solely on `::hint`.
- **Vertical Layout & Auto-Shuffling for Multi-Branch Cloze Cards:** Format multi-case / comparison / parallel-item cloze cards vertically with a short header + centered left-aligned `<ul>`: `Header:<ul class="shuffle-list" style="display:table;text-align:left;margin:0.45em auto 0;padding-left:1.25em;"> <li>Case A: {{c1::...}}</li> <li>Case B: {{c2::...}}</li> </ul>`. The `.Cloze Type` template automatically shuffles every `<ul>` (unless `<ol>` or `class="no-shuffle"` is used for sequential steps) and preserves the shuffled order on Back. Always use **distinct `cN` numbers across separate bullets** so `type:cloze` diff order never mismatches; bidirectional key↔value pairs (`{{c4::Key}}: {{c1::Value}}`) work cleanly inside `<ul>`.

---

## 3. Field Name Differences Quick-Check

| Concept | `.Basic Type` | `.Cloze Type` |
|---|---|---|
| Question Image | `Question image` | `Question Image` |
| Hint / Extra | `Answer Hint/Etimology/Examples` | `Answer Hint/Etimology` |
| Links / Sources | `Link to Notes, extra materials` | `Links to notes / extra materials` |

---

## 4. Deck, Tag & Media Conventions

- **Decks & Subdecks:** `{{Subdeck}}` renders in the card header (`Parent › Leaf`), so place notes in clean hierarchical decks (e.g. `BUT::5. Semester::VTA::Acid Gases`). Prefix the foundational mental-model subdeck with `00 - Core Concepts` so Anki sorts big-picture concepts before specific detail subdecks.
- **Tags:** Space-separated lowercase tags (e.g. `vta high-yield`). Any `leech` tag automatically receives highlighted warning styling.
- **Images:** Reference media by filename only (`<img src="diagram.png">`), never by local path, and store files in Anki `collection.media` (or upload via AnkiConnect `storeMediaFile`).
- **MathJax & HTML Formatting (All Fields):**
  - Always use Anki's native MathJax delimiters **`\(...\)`** (inline) and **`\[...\]`** (centered display equations) in `Question` AND Hint fields — **never** Markdown `$...$` or `$$...$$`, which Anki renders literally as raw text.
  - **Formula Cards:** Put equations in a centered **`\[ ... \]`** display block below a short label, with cloze closures inside MathJax when testing equation terms (`Title:\[ E = \frac{ {{c1::0.5}} }{d^{ {{c2::0.75}} } } \]`). Note Anki renders math-embedded clozes as `[...]` inside MathJax without breaking TeX.
  - Inside MathJax, write `\lt` instead of raw `<` before letters/numbers (so HTML parsing does not eat it), and add a space (`} }` or `{ {{c1::...}} }`) instead of touching `}}` / `}}}` to prevent Anki cloze parser collisions.
  - Always use HTML tags (`<i>...</i>`, `<b>...</b>`, `<br>`) instead of Markdown (`*...*`, `**...**`).

---

## 5. Import Templates

### A. `.Basic Type` TSV Template (Anki 2.1.54+)

```tsv
#separator:Tab
#html:true
#notetype:.Basic Type
#deck:Default
#tags column:8
Theme	Question	Question image	Answer	Answer Image	Answer Hint/Etimology/Examples	Link to Notes, extra materials	Tags
Cellular Respiration	Which organelle generates most of the cell's ATP via oxidative phosphorylation?		Mitochondria		Greek: <i>mitos</i> (thread) + <i>khondrion</i> (granule). Cristae host ATP synthase.	Lecture 01, p. 12	biology high-yield
```

### B. `.Cloze Type` TSV Template (Anki 2.1.54+)

```tsv
#separator:Tab
#html:true
#notetype:.Cloze Type
#deck:Default
#tags column:8
Theme	Question	Question Image	Answer	Answer Image	Answer Hint/Etimology	Links to notes / extra materials	Tags
Cellular Respiration	The {{c1::mitochondria}} generates most of the cell's {{c2::ATP}} via oxidative phosphorylation.				Inner membrane folds (cristae) maximize surface area for ATP synthase.	Lecture 01, p. 12	biology high-yield
```

*(Escape literal newlines inside HTML fields as `<br>` and avoid raw tabs inside cell values.)*

### C. AnkiConnect JSON (`http://127.0.0.1:8765`, `addNotes`)

```json
{
  "action": "addNotes",
  "version": 6,
  "params": {
    "notes": [
      {
        "deckName": "Biology::Cell Biology",
        "modelName": ".Basic Type",
        "fields": {
          "Theme": "Cellular Respiration",
          "Question": "Which organelle generates most of the cell's ATP via oxidative phosphorylation?",
          "Question image": "",
          "Answer": "Mitochondria",
          "Answer Image": "",
          "Answer Hint/Etimology/Examples": "Greek: <i>mitos</i> (thread) + <i>khondrion</i> (granule).",
          "Link to Notes, extra materials": "Lecture 01, p. 12"
        },
        "tags": ["biology", "high-yield"],
        "options": {
          "allowDuplicate": true
        }
      }
    ]
  }
}
```

> **AnkiConnect Duplicate Rule (`Theme` = Field #1):** Anki deduplicates on Field #1 (`Theme`), NOT `Question`. Multiple cards sharing the same `Theme` will be rejected by `addNotes` unless `"options": {"allowDuplicate": true}` is included. Always deduplicate by `(modelName, Question)` in code before pushing so you never create true duplicates.

---

## 6. Distributing `.apkg` + `.ankiaddon` for Fresh Installs

- **`.ankiaddon` Archive Structure:** Standard ZIP renamed `.ankiaddon` with `__init__.py`, `manifest.json`, `config.json`, and `web/` at the **ZIP root** (no wrapping package folder). Exclude `__pycache__/` and `*.pyc`.
- **`manifest.json` (Non-AnkiWeb Installs):** Must include `"package"` (target `addons21/` folder) and `"name"` (UI display name).
- **CSS `url(...)` Media Caveat in `.apkg`:** Anki `.apkg` exports bundle media referenced in note fields/HTML, but **omit** files referenced only via CSS `url(...)` (e.g., card `style.css` backgrounds). For standalone fresh-install sharing (`day_theme_chrome.ankiaddon` + `.apkg`), have the add-on inject `background-image` / `--bg-image` from `/_addons/<pkg>/web/...` rather than relying on `collection.media`.
