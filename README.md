# Agent Skills

Modular AI coding & study-workflow skills (`SKILL.md` + scripts + references) compatible with Google Antigravity (`~/.gemini/config/skills/`), Claude Code, and `.agents/skills/` conventions.

## Included Skills

| Skill | Purpose | Scripts & References |
|---|---|---|
| [`anki-notebooklm-podcast`](./anki-notebooklm-podcast/) | Extract Anki card review statistics via AnkiConnect, compute per-card Difficulty Factors (`1.00–10.00`), generate a difficulty-annotated Markdown dossier, and create difficulty-weighted or struggled-only **NotebookLM** podcasts alongside original lecture documents. | `scripts/anki_difficulty_podcast.py`, `references/difficulty_scoring.md` |
| [`anki-flashcards`](./anki-flashcards/) | Author, lint, and sync atomic Anki flashcards grounded in Dr. Piotr Wozniak's *Twenty Rules of Formulating Knowledge* for custom `.Basic Type` and `.Cloze Type` typed-answer templates (TSV + AnkiConnect). | `scripts/anki_tool.py`, `references/twenty_rules_reference.md`, `references/note_types_import_guide.md` |
| [`interactive-study-html`](./interactive-study-html/) | Convert lecture slides and PDFs into an interactive English browser study app with KaTeX math, live domain calculators, flashcard trainer, and persistent KaTeX-safe multi-color highlighting with a collapsible side-margin notes panel. | `SKILL.md` |

## Installation

Clone the repository and copy (or symlink) any skill subfolder into your agent's skills directory:

```bash
git clone https://github.com/joaovarejao/agent-skills.git
cp -r agent-skills/anki-notebooklm-podcast ~/.gemini/config/skills/
cp -r agent-skills/anki-flashcards ~/.gemini/config/skills/
cp -r agent-skills/interactive-study-html ~/.gemini/config/skills/
```

Or install into a specific project workspace under `.agents/skills/`:

```bash
mkdir -p .agents/skills
cp -r agent-skills/anki-notebooklm-podcast .agents/skills/
```

## Prerequisites (for Scripted Skills)

- **Anki Desktop + AnkiConnect** running locally (`http://127.0.0.1:8765`) for Anki stats extraction, card validation, and live pushes.
- **NotebookLM CLI (`notebooklm-mcp-cli`)** authenticated via `nlm login` (run locally; no credentials or API keys are stored in this repository).
- **Python 3.10+** and **`uvx`** (standard library HTTP/JSON used for AnkiConnect; `pypdf` and `pdftoppm` recommended for PDF slide extraction in `interactive-study-html`).
