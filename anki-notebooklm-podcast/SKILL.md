---
name: anki-notebooklm-podcast
description: >-
  Extract per-card review statistics from an Anki deck via AnkiConnect, compute an
  explicit Difficulty Factor (1.00-10.00) for every card, generate a difficulty-annotated
  study dossier Markdown document, and use NotebookLM (combined with original lecture
  PDFs/notes) to produce either a full difficulty-weighted podcast emphasizing hard
  cards or a targeted podcast explaining only struggled/misunderstood cards. Use whenever
  the user asks for an Anki difficulty report, stats-driven NotebookLM podcast, or audio
  explanation of difficult/missed flashcards.
---

# Anki Difficulty Dossier & NotebookLM Podcast Skill

Build a personalized, stats-driven study podcast from your live Anki review history and original lecture documents.

## Resources in This Skill
- **Automation Script**: [anki_difficulty_podcast.py](./scripts/anki_difficulty_podcast.py)
- **Difficulty Formula & Prompt Templates**: [difficulty_scoring.md](./references/difficulty_scoring.md)

---

## Step 1: Discover Inputs & Ask Before Assuming

Never guess the target deck, original lecture folder, or podcast preferences silently. Gather candidates first, then confirm with the user (`ask_question` when choices are structured).

### 1.1 Discover Matching Anki Decks via AnkiConnect
Run `list-decks` (pass `--match <keyword>` if the user hinted a subject/course):
```bash
python3 ~/.gemini/config/skills/anki-notebooklm-podcast/scripts/anki_difficulty_podcast.py \
  list-decks --match "<optional keyword>"
```
- If AnkiConnect (`http://127.0.0.1:8765`) is unreachable, tell the user to open Anki Desktop with AnkiConnect running and stop.
- If the user did not specify an exact deck name (or multiple subdecks/matches exist), present the matching decks with their card counts (`Total`, `Reviewed`, `New`, `Learn`, `Due`) and let the user pick the exact deck.

### 1.2 Locate Original Lecture Documents
- If the user has not explicitly given the folder containing the original lecture files (PDF slides, notes, transcripts), **ask where that folder is located** (or offer to proceed with Anki cards only).
- Once given a folder path, scan for NotebookLM-admitted files (`.pdf`, `.md`, `.txt`, `.docx`, `.pptx`, `.csv`, `.epub`):
```bash
python3 ~/.gemini/config/skills/anki-notebooklm-podcast/scripts/anki_difficulty_podcast.py \
  list-docs --docs-dir "<folder>" --recursive
```
- NotebookLM supports up to ~50 sources per notebook (1 slot is reserved for the Anki Difficulty Dossier). If more than 45 files are found, show the discovered list and ask the user which files/lectures to prioritize or allow the script's `--max-docs` cap.

### 1.3 Confirm Podcast Preferences
Before generating audio, ask the user cleanly for:
1. **Podcast Mode**:
   - `full-weighted` *(Recommended)*: Explains the deck systematically while weighting depth and analogies heavily toward high `difficulty_factor` cards (`Hard` / `Critical`) and skimming mastered `Easy` cards.
   - `troubled-only`: Focuses **only** on cards/topics the user struggled with or missed (`difficulty_factor >= threshold`, `Again >= 1`, `lapses >= 1`, `Hard`, or `leech`).
2. **Unseen Cards (`reps == 0`)** *(when present in `full-weighted` mode)*: Include unseen foundational/new cards for completeness, or restrict strictly to reviewed cards?
3. **NotebookLM Audio Options**:
   - **Format**: `deep_dive` *(Recommended)*, `brief`, `critique`, or `debate`.
   - **Length**: `short`, `default`, or `long` (supports extended multi-source sessions up to ~45–55 min when source depth allows; include explicit time-allocation pacing inside `--focus` when requested).
   - **Language**: BCP-47 code (`en` default — ideal for translating/explaining German/Portuguese slides into English — or `de`, `pt`, etc.).
4. **Notebook & Output Destination**:
   - Create a fresh NotebookLM notebook vs. reuse an existing notebook (`notebook_list`), and confirm where to save the Dossier `.md` and audio `.m4a`.

---

## Step 2: Export Statistics & Generate Difficulty Dossier

Run `export-dossier` to compute every card's `difficulty_factor` (`1.00–10.00`), aggregate per-Theme/subdeck weak spots, write the difficulty-annotated Markdown document, and generate a tailored NotebookLM `focus_prompt`:

```bash
python3 ~/.gemini/config/skills/anki-notebooklm-podcast/scripts/anki_difficulty_podcast.py \
  export-dossier \
  --deck "<Chosen Deck>" \
  --mode <full-weighted|troubled-only> \
  --min-difficulty 5.0 \
  --out-md "<path/to/deck_difficulty_dossier.md>" \
  --out-json "<path/to/deck_difficulty_summary.json>"
```

*(Pass `--no-unseen` to omit unreviewed `reps == 0` cards; read [difficulty_scoring.md](./references/difficulty_scoring.md) for how FSRS `revlog.factor`, SM-2 ease, `Again`/`Hard` ratios, lapses, and answer time are combined.)*

Show the user a brief summary right away:
- Overall deck breakdown (`Reviewed` vs `Unseen`, `Critical` / `Hard` / `Moderate` / `Easy` counts).
- Top 3–5 hardest Themes/Subdecks and top struggled cards with exact `difficulty_factor`.
- If `--mode troubled-only` yields 0 struggling cards at threshold `5.0`, tell the user clearly and offer lowering `--min-difficulty` (e.g., `3.0`) or switching to `full-weighted`.

---

## Step 3: Verify NotebookLM Auth & Generate Podcast

### Path A: End-to-End via Script (`create-podcast`)
Check NotebookLM credentials first (`server_info` MCP tool or `uvx --from notebooklm-mcp-cli nlm login --check`). If unauthenticated or stale, ask the user to run `uvx --from notebooklm-mcp-cli nlm login` in a terminal, then continue once authenticated.

Run `create-podcast` (only pass `--confirm` after user approval in Step 1):
```bash
python3 ~/.gemini/config/skills/anki-notebooklm-podcast/scripts/anki_difficulty_podcast.py \
  create-podcast \
  --deck "<Chosen Deck>" \
  --mode <full-weighted|troubled-only> \
  --docs-dir "<Original Lecture Folder>" \
  --format <deep_dive|brief|critique|debate> \
  --length <short|default|long> \
  --language <en> \
  --out-md "<path/to/deck_difficulty_dossier.md>" \
  --output "<path/to/podcast.m4a>" \
  --confirm
```
*(Omit `--confirm` or pass `--dry-run` to inspect the exact notebook plan, source list, and tailored `focus_prompt` before invoking NotebookLM. Pass `--notebook-id <uuid>` to resume/reuse an existing notebook safely — `create-podcast` skips already-uploaded sources via `nlm notebook get`, recovers from PDF HTTP read timeouts, and retries Google CDN `404` audio propagation windows automatically.)*

### Path B: Direct NotebookLM MCP Tools (Alternative / When Switching Profiles)
If using the `notebooklm` MCP server tools directly:
1. Check `server_info` (or switch account with `profile`).
2. `notebook_create(title=...)` (or reuse `notebook_id`).
3. Upload `<dossier.md>` first with `source_add(notebook_id=..., source_type="file", file_path=..., wait=True)`, then upload selected lecture files (`file_path=...`, `wait=True`).
4. Call `studio_create(notebook_id=..., artifact_type="audio", audio_format=..., audio_length=..., language=..., focus_prompt=<generated focus_prompt>, confirm=True)` only after user approval.
5. Poll `studio_status(notebook_id=..., artifact_id=...)` until `"status": "completed"`, then download with `download_artifact(notebook_id=..., artifact_type="audio", output_path=...)`.

---

## Step 4: Final Deliverable Summary
Provide clickable `file://` links to:
1. The **Difficulty-Annotated Card Dossier (`.md`)** showing every card's `difficulty_factor` and struggle stats.
2. The **Downloaded Podcast Audio (`.m4a`)** and NotebookLM notebook URL/ID (when generated).
3. Any extra lecture gaps identified in the hardest topics.
