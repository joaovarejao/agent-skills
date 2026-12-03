# SuperMemo Twenty Rules of Formulating Knowledge — Anki Operational Reference

Source: Dr. Piotr Wozniak, *"Effective learning: Twenty rules of formulating knowledge"* (SuperMemo, 1999, updated).

The 20 rules are ordered by importance (Rules 1–16 focus on making memories simple, unambiguous, and interference-free; Rules 17–20 cover productive redundancy, provenance, staleness, and prioritization).

---

## Tier 1 — Comprehension & Foundations (Rules 1–3)

### Rule 1: Do not learn if you do not understand
- Memorizing words or formulas without comprehension ("blind learning") takes astronomically longer and yields inert knowledge.
- **Action**: Never generate flashcards from opaque text before explaining the underlying mechanism. If a card fails repeatedly, check whether the learner actually understands the concept first.

### Rule 2: Learn before you memorize
- Build a coherent mental model of the whole chapter/system *before* breaking it into individual flashcards. Isolated facts without a global framework behave like foreign words memorized in a vacuum.
- **Action**: Create a brief big-picture summary or study overview first, then extract atomic cards that slot into that framework.

### Rule 3: Build upon the basics
- Start with simple models and never skip "obvious" fundamentals.
- In spaced repetition, you spend ~50% of review time on the hardest 3–5% of cards. Basic cards have tiny review cost, yet forgetting a basic fact destabilizes advanced material built on it.
- **Action**: Always include foundational definition, unit, and mechanism cards before edge-case or numerical detail cards.

---

## Tier 2 — Atomicity, Cloze & Visuals (Rules 4–8)

### Rule 4: Stick to the minimum information principle
- **Simple is easy**: A single unambiguous cue activates the exact same neural pathway on every repetition, strengthening one clean trace instead of competing traces.
- **Optimal scheduling**: A card combining an easy fact and a hard fact must be repeated at the short interval of the hard fact. Splitting 1 complex card into 5–10 atomic cards dramatically reduces total long-term review time.
- **Bad**:
  - *Q*: What are the characteristics of the Dead Sea?
  - *A*: Salt lake on the Israel-Jordan border, lowest point on Earth (-396 m), 74 km long, 7x saltier (30%), keeps swimmers afloat, only simple organisms survive.
- **Good (Atomic split)**:
  - *Q*: Where is the Dead Sea located? → *A*: `Israel-Jordan border`
  - *Q*: What is the lowest point on Earth's surface? → *A*: `Dead Sea shoreline`
  - *Q*: How much saltier is the Dead Sea than the oceans? → *A*: `7 times`
  - *Q*: What is the salt volume content of the Dead Sea? → *A*: `30%`
  - *Q*: Why can only simple organisms live in the Dead Sea? → *A*: `High salt content`

### Rule 5: Cloze deletion is easy and effective
- Replace 1–3 key words in a concise factual sentence with a blank (`{{c1::target}}`).
- Ideal for converting lecture/textbook prose quickly while obeying Rule 4.
- **Bad**: *Q*: What was the history of the Kaleida company? → *A*: [4-sentence paragraph]
- **Good**:
  - `Kaleida was funded with {{c1::$40 million}} by Apple and IBM in 1991.`
  - `Kaleida's mission was to create a multimedia language called {{c1::Script X}}.`
  - `Kaleida closed in {{c1::1995}}.`
- **Typed-Anki caution (`mungeCloze`)**: Because the inline input box is `11ch` wide and diffs plain characters, keep every `{{cN::...}}` to **1–3 plain-text words** and put essential context in the sentence itself rather than relying only on `::hint`.

### Rule 6: Use imagery
- Human visual cortex processing and memory retention vastly outperform purely verbal memory ("one picture is worth a thousand words").
- High ROI in anatomy, process flowsheets, chemical structures, maps, charts, and apparatus cutaways.
- **Bad**: *Q*: What African country is located between Kenya, Zambia, and Mozambique? → *A*: `Tanzania`
- **Good**: *Q*: What African country is highlighted on the map? + `<img src="map_tanzania.png">` → *A*: `Tanzania`

### Rule 7: Use mnemonic techniques
- Peg lists, mind maps, vivid mental imagery, acronyms, and Greek/Latin etymology make hard arbitrary facts (numbers, names, sequences) stick quickly.
- Mnemonics only accelerate *initial* encoding; spaced repetition maintains lifetime retention. You typically need conscious mnemonics on only **1–5%** of items (especially persistent leeches).
- **Action**: Place mnemonics and etymologies in `Answer Hint/Etimology/Examples` (`.Basic Type`) or `Answer Hint/Etimology` (`.Cloze Type`).

### Rule 8: Graphic deletion (Image Occlusion) is as good as cloze deletion
- Mask a single label or region on a complex diagram and ask the learner to identify it. One diagram can generate 5–20 ultra-fast, low-interference cards while reusing a single image file.
- **Action**: For labeled diagrams (e.g., equipment cutaways, pathways, anatomy), place clean cropped or occluded visuals in `Question image` (front), and put full text-heavy lecture slide screenshots strictly in `Answer Image` (back) so card fronts stay uncluttered and never leak answers.

---

## Tier 3 — Sets, Enumerations & Interference Control (Rules 9–16)

### Rule 9: Avoid sets
- An unordered collection (*set*) of >3–5 items (e.g., *"List the 15 EU member states"*) is catastrophic for memory because recalling members in varying order creates conflicting neural traces on every review.
- **Action**: Break sets into meaningful subgroups, chronological/causal stories, or functional roles (e.g., splitting EU membership into accession waves: 1951 France → 1952 Germany/Italy/Benelux → 1973 UK/Ireland/Denmark → 1981 Greece → 1986 Spain/Portugal → 1995 Austria/Sweden/Finland). If a list is unavoidable, convert it into a fixed **enumeration** (Rule 10).

### Rule 10: Avoid enumerations (or use overlapping cloze deletions)
- Ordered sequences (*enumerations*: steps of a pathway, legal hierarchies, poems) are easier than sets because order is fixed, yet still hard as a single card.
- **Action**: Split into **overlapping cloze deletions** where adjacent elements cue the next 1–3 elements:
  - `A {{c1::B, C, D}} E`
  - `B {{c1::C, D, E}} F`
  - `C {{c1::D, E, F}} G`
- Overlapping redundancy across *separate* cards strengthens sequential transitions without violating Rule 4.

### Rule 11: Combat interference
- **Memory interference** is the #1 cause of unexpected forgetting in mature collections: learning a new similar item (e.g., *historic* vs. *historical*, *inept* vs. *inapt*, similar regulatory limits or dosages) degrades recall of an item you previously knew cold.
- Interference is often unpredictable until review begins — the only hermetic cure is **detect and eliminate** (regularly auditing `tag:leech` and high-lapse cards).
- **Action**:
  1. Make prompts maximally unambiguous.
  2. Add explicit contrast notes in the Hint field (*"Contrast with X, which means Y"*).
  3. Add distinguishing context cues, vivid examples, or mnemonics as soon as interference appears.

### Rule 12: Optimize wording
- Strip every unnecessary word from the prompt so the right memory lights up in minimum milliseconds.
- **Bad**: `Aldus invented desktop publishing in 1985 with PageMaker. Aldus had little competition for years, and so failed to improve. Then Denver-based {{c1::Quark}} blew past. PageMaker, now owned by Adobe, remains No. 2.`
- **Good**: `PageMaker lost ground to {{c1::Quark}}.`
- Never leave trailing trivia in a prompt hoping it will "trickle in" passively — either make a separate card for it or move it to the Hint field.

### Rule 13: Refer to other memories
- Anchor new concepts to already-mastered words/concepts to compress wording and block interference between near-synonyms.
- **Bad**: `derog: adj: shamelessly conscious of one's failings and asking in a begging way` → `cringing`
- **Good**: `derog: adj: shamelessly humble and supplicant` → `cringing` (using *humble* and *supplicant* directly prevents interference *with* them while sharpening focus on *shamelessly*).

### Rule 14: Personalize and provide examples
- Linking an abstract concept to a concrete personal memory, real lab experiment, or familiar object makes it vastly more resistant to interference than a dry dictionary definition.
- **Example**: `What is a soft bed without arms or back? (like at Robert's parents)` → `divan`.
- **Action**: When auditing user leeches, ask for or inject concrete domain/lab/real-world examples in the Hint field.

### Rule 15: Rely on emotional states
- Vivid, surprising, humorous, or emotionally salient examples dramatically boost recall (up to 25× fewer lapses over long horizons) provided they remain semantically tied to the concept and are not overused across different cards (which would cause interference).

### Rule 16: Context cues simplify wording
- Putting the domain/topic prefix *first* activates the correct semantic network before the brain even parses the question, preventing false-start interference (e.g., reading `bioch: GRE` prevents flashing *Graduate Record Examination* before recalling *glucocorticoid response element*).
- **Action**: Always populate the `Theme` field cleanly and use hierarchical decks (`Course::Module::Topic`) so the card header provides immediate context.

---

## Tier 4 — Productive Redundancy, Provenance & Prioritization (Rules 17–20)

### Rule 17: Redundancy does not contradict the minimum information principle
- Minimum information means **minimal complexity per card**, NOT minimal total cards in a deck.
- Productive forms of redundancy:
  1. **Active & passive pairs**: Testing both `Term → Meaning` and `Meaning → Term` (or `L1 → L2` and `L2 → L1`).
  2. **Reasoning cues & derivation steps**: Memorizing individual steps of a mathematical derivation or engineering calculation trains rapid problem-solving rather than rote blind recall.
  3. **Multiple semantic angles**: High-value facts viewed from equation, graph, and conceptual angles achieve higher recall reliability.
  4. **Flexible equivalence**: For synonym-rich prompts, accept one crisp canonical answer and list valid equivalents in the Hint field.

### Rule 18: Provide sources
- Reputable sources frequently contradict each other on figures, limits, and definitions. Recording the exact source lets you verify challenges and resolve conflicts later.
- **Action**: Always store the lecture slide number, textbook page, paper DOI, or Obsidian note link in `Link to Notes, extra materials` / `Links to notes / extra materials` (hidden metadata — never part of the memorized prompt unless the source itself is tested).

### Rule 19: Provide date stamping
- Separate stable knowledge (thermodynamics, anatomy, basic math) from volatile knowledge (emission limits, epidemiological statistics, software APIs, guidelines).
- **Action**: Stamp volatile cards with the year or regulation version (e.g., `17. BImSchV (2024)`, `EEA 2022 data`, `IED 2.0 (2024/1785/EU)`) so outdated cards can be identified and updated later.

### Rule 20: Prioritize
- There is always more knowledge than review bandwidth. Focus formulation effort on high-yield exam/practical concepts first.
- Keep optional explanations out of the core typed answer (place them in the Hint field or parentheses to read *after* recall).
- Continuously prune, split, suspend, or re-memorize cards whose priority or content changes (especially leeches).
