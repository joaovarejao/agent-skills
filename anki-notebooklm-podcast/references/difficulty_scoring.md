# Anki Difficulty Scoring & NotebookLM Prompting Specification

## 1. Per-Card Statistics Collected (via AnkiConnect)
For every active card (`-is:suspended`, `-tag:split-archived`) in the selected deck:
- **Card metadata (`cardsInfo`)**: `cardId`, `note`, `deckName`, `modelName`, `ord`, `type` (0=new, 1=learn, 2=review, 3=relearn), `interval`, `factor` (SM-2 ease x10), `reps`, `lapses`.
- **Note metadata (`notesInfo`)**: `tags` (including `leech`), `Theme`, `Question`, `Answer`, `Hint`, `Source`.
- **Review history (`getReviewsOfCards`)**:
  - `ease`: `1` = Again, `2` = Hard, `3` = Good, `4` = Easy.
  - `time`: response time in ms (capped at `120s` per review to avoid AFK skew).
  - `factor`: per-review scheduler factor (`100..1200` under Anki FSRS; `1300..3500` under SM-2).

---

## 2. Difficulty Factor (`1.00` – `10.00`)
Unreviewed cards (`reps == 0` and empty review log) are marked **`Unseen` (`None`)** rather than guessing difficulty.

For reviewed cards, four normalized signals `[0.0, 1.0]` are blended:

| Weight | Component | Formula | Meaning |
|---|---|---|---|
| **40%** | `fail_rate` | `(again_count + 0.5 * hard_count) / total_reviews` | Fraction of attempts forgotten or rated Hard |
| **30%** | `sched_d` | **FSRS** (`100 <= rf <= 1200`): `clamp((rf - 100) / 1000, 0, 1)`<br>**SM-2** (`1300 <= f <= 3500`): `clamp((2800 - f) / 1500, 0, 1)` | Native Anki FSRS difficulty or inverse SM-2 ease |
| **20%** | `lapse_burden` | `min(1.0, (2 * lapses + again_count) / 8.0)` | Repeated lapses and relearning loops |
| **10%** | `latency_effort` | `min(1.0, max(0.0, avg_time_s - 4.0) / 20.0)` | Cognitive hesitation time above 4s |

- **Score**: `difficulty_factor = min(10.0, round(1.0 + 9.0 * raw_blend + (1.0 if 'leech' in tags else 0.0), 2))`
- **Tiers**:
  - `Critical` (`>= 7.00`): Severe comprehension/recall bottleneck
  - `Hard` (`5.00 – 6.99`): Persistent struggle / repeated `Again`
  - `Moderate` (`3.00 – 4.99`): Partly learned, minor hesitation
  - `Easy` (`1.00 – 2.99`): Smoothly recalled / low effort
  - `Unseen` (`reps == 0`): Not reviewed yet

*(A card is also eligible for `troubled-only` focus if `difficulty_factor >= threshold`, OR `lapses >= 1`, OR `again_count >= 1`, OR tagged `leech` — controllable via `--min-difficulty`.)*

---

## 3. NotebookLM Audio Overview Options & Emphasis Prompts

Supported `nlm audio create` / MCP `studio_create` options:
- **Formats**: `deep_dive` (default), `brief`, `critique`, `debate`
- **Lengths**: `short`, `default`, `long`
- **Source limit**: ~50 sources max per notebook; reserve slot #1 for the generated Difficulty Dossier `.md`.

### Focus Prompt Strategy
- **`full-weighted` mode**:
  > Base your episode on the Anki Difficulty Dossier and the original lecture documents. Each card has an explicit Difficulty Factor (1.00-10.00). Spend 65-75% of the episode deeply unpacking Critical and Hard topics (especially [top struggled themes]) with clear physical intuition, step-by-step mechanisms, analogies, and memory hooks grounded in the lecture slides; summarize Moderate/Easy topics briskly for narrative glue.
- **`troubled-only` mode**:
  > Focus strictly on explaining the concepts the learner struggled with in the Troubled Cards section of the Anki Difficulty Dossier (high Difficulty Factor, repeated Again/lapses). Skip easy mastered cards. Use the original lecture slides to rebuild each struggled concept from first principles: explain what it physically means, why it works that way, contrast commonly confused terms, and tie back to the exact exam/slide context.
