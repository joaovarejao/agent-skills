#!/usr/bin/env python3
"""
anki_difficulty_podcast.py — Extract Anki card statistics, compute per-card
Difficulty Factors (1.00–10.00), export a difficulty-annotated Markdown dossier,
and optionally orchestrate NotebookLM Audio Overview (podcast) generation
combined with original lecture documents.

Subcommands:
  list-decks      List Anki decks via AnkiConnect with reviewed/new/due counts.
  list-docs       Discover NotebookLM-supported lecture documents in a folder.
  export-dossier  Compute card difficulty factors and write Markdown/JSON reports.
  create-podcast  Run export-dossier + NotebookLM upload & Audio Overview creation.
"""

import argparse
import datetime as dt
import html
import json
import os
import re
import shutil
import subprocess
import sys
import time
import urllib.error
import urllib.request
from collections import defaultdict

ANKI_URL = os.environ.get("ANKICONNECT_URL", "http://127.0.0.1:8765")
DEFAULT_STORAGE_DIR = os.path.expanduser("~/.notebooklm")
LOCAL_OPENER = urllib.request.build_opener(urllib.request.ProxyHandler({}))

# Official local file extensions supported by NotebookLM source_add
ADMITTED_DOC_EXTS = {
    ".pdf", ".md", ".txt", ".docx", ".pptx", ".csv", ".epub",
}
IGNORED_DIR_NAMES = {
    ".git", "node_modules", "__pycache__", ".obsidian", ".venv", "venv",
    ".trash", ".system_generated", "dist", "build", "css", "js", "media",
}

CLOZE_RE = re.compile(r"\{\{c\d+::([^:}]+)(?:::([^}]+))?\}\}")


def invoke_anki(action: str, **params):
    """Call AnkiConnect HTTP API on localhost without proxy interference."""
    payload = json.dumps({"action": action, "version": 6, "params": params}).encode("utf-8")
    req = urllib.request.Request(ANKI_URL, payload, {"Content-Type": "application/json"})
    try:
        with LOCAL_OPENER.open(req, timeout=60) as resp:
            res = json.loads(resp.read().decode("utf-8"))
    except urllib.error.URLError as exc:
        raise RuntimeError(
            f"Cannot reach AnkiConnect at {ANKI_URL} ({exc}). Open Anki Desktop with AnkiConnect enabled."
        ) from exc
    if res.get("error"):
        raise RuntimeError(f"AnkiConnect '{action}' failed: {res['error']}")
    return res.get("result")


def clean_anki_html(raw: str, strip_cloze_markup: bool = True) -> str:
    """Convert Anki field HTML/clozes into clean readable Markdown-friendly text."""
    if not raw:
        return ""
    text = raw
    # Replace media tags with short readable markers
    text = re.sub(r'<img[^>]*src=["\']([^"\']+)["\'][^>]*>', r' [Image: \1] ', text, flags=re.I)
    # Convert HTML list items & breaks cleanly before stripping tags
    text = re.sub(r"<li[^>]*>", "\n  - ", text, flags=re.I)
    text = re.sub(r"</li>", "", text, flags=re.I)
    text = re.sub(r"<ul[^>]*>|</ul>|<ol[^>]*>|</ol>|<div[^>]*>|</div>", "\n", text, flags=re.I)
    text = re.sub(r"<br\s*/?>", "\n", text, flags=re.I)
    # Keep bold/italic readability
    text = re.sub(r"<b[^>]*>(.*?)</b>", r"**\1**", text, flags=re.I | re.S)
    text = re.sub(r"<strong[^>]*>(.*?)</strong>", r"**\1**", text, flags=re.I | re.S)
    text = re.sub(r"<i[^>]*>(.*?)</i>", r"*\1*", text, flags=re.I | re.S)
    text = re.sub(r"<em[^>]*>(.*?)</em>", r"*\1*", text, flags=re.I | re.S)
    # Strip remaining tags
    text = re.sub(r"<[^>]+>", "", text)
    text = html.unescape(text)
    if strip_cloze_markup:
        text = CLOZE_RE.sub(lambda m: f"[{m.group(1)}]", text)
    # Clean Anki MathJax \( ... \) -> $...$ for clean Markdown/LLM legibility
    text = text.replace(r"\(", "$").replace(r"\)", "$")
    text = text.replace(r"\[", "$$").replace(r"\]", "$$")
    lines = [re.sub(r"[ \t]+", " ", ln).rstrip() for ln in text.splitlines()]
    cleaned = "\n".join(ln for ln in lines if ln.strip())
    return cleaned.strip()


def extract_fields_summary(card_info: dict, note_info: dict | None) -> dict:
    """Extract standardized Theme, Question, Answer, Hint, Source across note types."""
    fields = card_info.get("fields", {})
    if not fields and note_info:
        fields = note_info.get("fields", {})

    def val(*keys: str) -> str:
        for k in keys:
            if k in fields and fields[k].get("value"):
                return fields[k]["value"]
        # Case-insensitive fallback for arbitrary user note types
        lower_map = {fk.lower(): fv.get("value", "") for fk, fv in fields.items()}
        for k in keys:
            if k.lower() in lower_map and lower_map[k.lower()]:
                return lower_map[k.lower()]
        return ""

    # Fallback positional fields only if note type uses non-standard field names (neither Question/Front nor Answer/Back exist)
    ordered = [v.get("value", "") for _, v in sorted(fields.items(), key=lambda kv: kv[1].get("order", 0))]
    theme = clean_anki_html(val("Theme", "Topic", "Subject", "Deck"))
    raw_q = val("Question", "Front", "Text", "Prompt")
    raw_a = val("Answer", "Back", "Back Extra", "Extra")
    if not raw_q and ordered:
        raw_q = ordered[0]
        if not raw_a and len(ordered) > 1:
            raw_a = ordered[1]
    raw_h = val("Answer Hint/Etimology/Examples", "Answer Hint/Etimology", "Hint", "Notes", "Mnemonic")
    raw_s = val("Link to Notes, extra materials", "Links to notes / extra materials", "Source", "Sources", "Reference")

    # For cloze cards with active card ord, highlight which cN target this card tests
    model = card_info.get("modelName", "")
    ord_idx = card_info.get("ord", 0)
    tested_targets = []
    if "cloze" in model.lower() or "{{c" in raw_q:
        target_num = str(ord_idx + 1)
        tested_targets = [
            m.group(2)
            for m in re.finditer(r"\{\{c(\d+)::([^:}]+)(?:::[^}]+)?\}\}", raw_q)
            if m.group(1) == target_num
        ]

    q_clean = clean_anki_html(raw_q, strip_cloze_markup=True)
    a_clean = clean_anki_html(raw_a, strip_cloze_markup=True)
    if not a_clean and tested_targets:
        a_clean = ", ".join(tested_targets)

    return {
        "theme": theme or card_info.get("deckName", "").split("::")[-1],
        "question": q_clean,
        "answer": a_clean,
        "tested_cloze": f"c{ord_idx + 1}: {', '.join(tested_targets)}" if tested_targets else "",
        "hint": clean_anki_html(raw_h, strip_cloze_markup=True),
        "source": clean_anki_html(raw_s, strip_cloze_markup=True),
    }


def compute_difficulty_factor(card_info: dict, reviews: list[dict], tags: list[str]) -> dict:
    """
    Compute transparent Difficulty Factor (1.00–10.00) from Anki review history & scheduler state.
    Returns None for difficulty_factor on unseen cards (reps == 0 and no review logs).
    """
    reps = int(card_info.get("reps", 0) or 0)
    lapses = int(card_info.get("lapses", 0) or 0)
    card_factor = int(card_info.get("factor", 0) or 0)
    interval_days = int(card_info.get("interval", 0) or 0)
    lower_tags = {t.lower() for t in tags}
    is_leech = "leech" in lower_tags

    total_revs = len(reviews)
    if total_revs == 0 and reps == 0:
        return {
            "difficulty_factor": None,
            "tier": "Unseen",
            "is_troubled": False,
            "reps": 0,
            "total_revs": 0,
            "lapses": lapses,
            "again_count": 0,
            "hard_count": 0,
            "good_count": 0,
            "easy_count": 0,
            "fail_rate": 0.0,
            "avg_time_s": 0.0,
            "scheduler_mode": "unreviewed",
            "raw_scheduler_factor": card_factor,
            "reasons": ["unseen"],
        }

    again_count = sum(1 for r in reviews if r.get("ease") == 1)
    hard_count = sum(1 for r in reviews if r.get("ease") == 2)
    good_count = sum(1 for r in reviews if r.get("ease") == 3)
    easy_count = sum(1 for r in reviews if r.get("ease") == 4)

    rev_denom = total_revs if total_revs > 0 else max(reps, 1)
    fail_rate = min(1.0, (again_count + 0.5 * hard_count) / rev_denom)

    # Cap per-review latency at 120s so idle tabs don't distort difficulty
    capped_secs = [min(float(r.get("time", 0) or 0) / 1000.0, 120.0) for r in reviews]
    avg_time_s = round(sum(capped_secs) / len(capped_secs), 1) if capped_secs else 0.0

    # Scheduler difficulty detection: FSRS revlog.factor (~100..1200) vs SM-2 ease (1300..3500)
    latest_rev_factor = int(reviews[-1].get("factor", 0) or 0) if reviews else 0
    if 100 <= latest_rev_factor <= 1250:
        sched_mode = "FSRS"
        sched_d = max(0.0, min(1.0, (latest_rev_factor - 100.0) / 1000.0))
        eff_sched_val = latest_rev_factor
    else:
        sched_mode = "SM-2"
        ease_ref = latest_rev_factor if latest_rev_factor >= 1300 else (card_factor if card_factor >= 1300 else 2500)
        sched_d = max(0.0, min(1.0, (2800.0 - ease_ref) / 1500.0))
        eff_sched_val = ease_ref

    lapse_burden = min(1.0, (2.0 * lapses + again_count) / 8.0)
    latency_effort = min(1.0, max(0.0, avg_time_s - 4.0) / 20.0)

    raw_blend = (
        0.40 * fail_rate
        + 0.30 * sched_d
        + 0.20 * lapse_burden
        + 0.10 * latency_effort
    )
    score = 1.0 + 9.0 * raw_blend + (1.0 if is_leech else 0.0)
    difficulty_factor = round(min(10.0, max(1.0, score)), 2)

    if difficulty_factor >= 7.0:
        tier = "Critical"
    elif difficulty_factor >= 5.0:
        tier = "Hard"
    elif difficulty_factor >= 3.0:
        tier = "Moderate"
    else:
        tier = "Easy"

    reasons = []
    if is_leech:
        reasons.append("leech")
    if lapses > 0:
        reasons.append(f"{lapses} lapse(s)")
    if again_count > 0:
        reasons.append(f"Again {again_count}/{rev_denom}")
    if hard_count > 0:
        reasons.append(f"Hard {hard_count}/{rev_denom}")
    if avg_time_s >= 14.0:
        reasons.append(f"slow {avg_time_s:.1f}s avg")
    if sched_mode == "FSRS" and eff_sched_val >= 800:
        reasons.append(f"FSRS factor {eff_sched_val}")
    elif sched_mode == "SM-2" and eff_sched_val <= 2000:
        reasons.append(f"low ease {eff_sched_val / 10:.0f}%")
    if not reasons:
        reasons.append("solid recall" if tier == "Easy" else "moderate recall")

    # Troubled = struggled on recall/understanding (not purely slow on a first Good)
    is_troubled = (
        difficulty_factor >= 5.0
        or is_leech
        or lapses >= 1
        or again_count >= 1
        or (hard_count >= 1 and fail_rate >= 0.35)
    )

    return {
        "difficulty_factor": difficulty_factor,
        "tier": tier,
        "is_troubled": is_troubled,
        "reps": reps,
        "total_revs": total_revs,
        "lapses": lapses,
        "again_count": again_count,
        "hard_count": hard_count,
        "good_count": good_count,
        "easy_count": easy_count,
        "fail_rate": round(fail_rate, 3),
        "avg_time_s": avg_time_s,
        "interval_days": interval_days,
        "scheduler_mode": sched_mode,
        "raw_scheduler_factor": eff_sched_val,
        "is_leech": is_leech,
        "reasons": reasons,
    }


def collect_deck_cards(deck_name: str, include_suspended: bool = False) -> tuple[list[dict], dict]:
    """Fetch cards, notes, and review logs for a deck from AnkiConnect."""
    susp_filter = "" if include_suspended else " -is:suspended"
    query = f'deck:"{deck_name}" -tag:split-archived{susp_filter}'
    card_ids = invoke_anki("findCards", query=query) or []
    if not card_ids:
        return [], {"deck_name": deck_name, "total_cards": 0}

    # Batch requests to keep AnkiConnect snappy on large decks
    cards_info = []
    for i in range(0, len(card_ids), 250):
        cards_info.extend(invoke_anki("cardsInfo", cards=card_ids[i:i + 250]))

    note_ids = sorted({c["note"] for c in cards_info if c.get("note")})
    notes_map = {}
    for i in range(0, len(note_ids), 250):
        for n in invoke_anki("notesInfo", notes=note_ids[i:i + 250]):
            notes_map[n["noteId"]] = n

    reviews_map = {}
    for i in range(0, len(card_ids), 250):
        chunk = card_ids[i:i + 250]
        res = invoke_anki("getReviewsOfCards", cards=chunk) or {}
        reviews_map.update(res)

    deck_cfg = {}
    try:
        deck_cfg = invoke_anki("getDeckConfig", deck=deck_name) or {}
    except Exception:
        deck_cfg = {}

    enriched = []
    for c in cards_info:
        cid = c["cardId"]
        nid = c.get("note")
        note = notes_map.get(nid, {})
        tags = note.get("tags", [])
        rlist = reviews_map.get(str(cid), reviews_map.get(cid, [])) or []
        fields = extract_fields_summary(c, note)
        stats = compute_difficulty_factor(c, rlist, tags)
        enriched.append({
            "card_id": cid,
            "note_id": nid,
            "deck_name": c.get("deckName", deck_name),
            "subdeck": c.get("deckName", deck_name).split("::")[-1],
            "model_name": c.get("modelName", ""),
            "tags": tags,
            **fields,
            **stats,
        })

    # Sort: highest difficulty_factor first, then unseen, easiest last
    enriched.sort(
        key=lambda x: (
            1 if x["difficulty_factor"] is not None else 0,
            x["difficulty_factor"] if x["difficulty_factor"] is not None else -1.0,
            x["again_count"],
            x["lapses"],
            x["avg_time_s"],
        ),
        reverse=True,
    )

    reviewed = [c for c in enriched if c["difficulty_factor"] is not None]
    meta = {
        "deck_name": deck_name,
        "generated_at": dt.datetime.now().isoformat(timespec="seconds"),
        "total_cards": len(enriched),
        "reviewed_cards": len(reviewed),
        "unseen_cards": len(enriched) - len(reviewed),
        "critical_count": sum(1 for c in reviewed if c["tier"] == "Critical"),
        "hard_count": sum(1 for c in reviewed if c["tier"] == "Hard"),
        "moderate_count": sum(1 for c in reviewed if c["tier"] == "Moderate"),
        "easy_count": sum(1 for c in reviewed if c["tier"] == "Easy"),
        "troubled_count": sum(1 for c in reviewed if c["is_troubled"]),
        "avg_difficulty": round(
            sum(c["difficulty_factor"] for c in reviewed) / len(reviewed), 2
        ) if reviewed else None,
        "fsrs_enabled_in_config": bool(deck_cfg.get("fsrsWeights") or deck_cfg.get("fsrsParams5") or deck_cfg.get("fsrsParams6")),
    }
    return enriched, meta


def aggregate_themes(cards: list[dict]) -> list[dict]:
    """Group cards by Theme to identify topic-level difficulty hotspots."""
    groups = defaultdict(list)
    for c in cards:
        groups[c["theme"] or c["subdeck"]].append(c)

    rows = []
    for theme, items in groups.items():
        rev = [x for x in items if x["difficulty_factor"] is not None]
        avg_d = round(sum(x["difficulty_factor"] for x in rev) / len(rev), 2) if rev else None
        max_d = round(max(x["difficulty_factor"] for x in rev), 2) if rev else None
        rows.append({
            "theme": theme,
            "total": len(items),
            "reviewed": len(rev),
            "troubled": sum(1 for x in rev if x["is_troubled"]),
            "again_sum": sum(x["again_count"] for x in rev),
            "lapses_sum": sum(x["lapses"] for x in rev),
            "avg_difficulty": avg_d,
            "max_difficulty": max_d,
        })

    rows.sort(
        key=lambda r: (
            r["avg_difficulty"] if r["avg_difficulty"] is not None else -1.0,
            r["troubled"],
            r["again_sum"],
        ),
        reverse=True,
    )
    return rows


def build_focus_prompt(meta: dict, theme_rows: list[dict], selected_cards: list[dict], mode: str) -> str:
    """Create a tailored NotebookLM Audio Overview focus prompt driven by card statistics."""
    hard_themes = [r["theme"] for r in theme_rows if r["troubled"] > 0][:5]
    themes_str = ", ".join(hard_themes) if hard_themes else meta["deck_name"].split("::")[-1]
    top_cards = [c for c in selected_cards if c["difficulty_factor"] is not None][:6]
    card_snippets = "; ".join(
        f"{c['theme']}: {c['question'].splitlines()[0][:70]} (D={c['difficulty_factor']:.1f}/10)"
        for c in top_cards
    )

    if mode == "troubled-only":
        return (
            f"Create an engaging remedial study episode covering ONLY the concepts in the "
            f"Anki Difficulty Dossier where the learner struggled most (Critical/Hard/Again cards). "
            f"Skip easy mastered material. Prioritize these weak topics: {themes_str}. "
            f"Specifically unpack high-difficulty items such as: {card_snippets}. "
            f"Use the original lecture slides to rebuild physical intuition from first principles, "
            f"contrast look-alike terms that cause confusion, and reinforce why each mechanism works."
        )
    return (
        f"Teach the full deck '{meta['deck_name']}' using the Anki Difficulty Dossier alongside "
        f"the original lecture documents. Allocate ~70% of explanation time to high Difficulty Factor "
        f"concepts (Critical >= 7.0 and Hard >= 5.0), especially: {themes_str}. "
        f"Slow down with concrete analogies and causal intuition on the hardest cards ({card_snippets}), "
        f"and move briskly through Moderate/Easy cards as connecting context."
    )


def format_card_block(card: dict, rank: int) -> str:
    """Render one card entry for the difficulty dossier Markdown document."""
    d = card["difficulty_factor"]
    d_label = f"{d:.2f}/10 ({card['tier']})" if d is not None else "Unseen (N/A)"
    reason_str = ", ".join(card["reasons"])
    lines = [
        f"### #{rank} · [{card['theme']}] — Difficulty Factor: {d_label}",
        f"- **Stats:** `reps={card['total_revs']}` | `Again={card['again_count']}` | `Hard={card['hard_count']}` | `lapses={card['lapses']}` | `avg_time={card['avg_time_s']}s` | `scheduler={card['scheduler_mode']}({card['raw_scheduler_factor']})` | `reason={reason_str}`",
    ]
    if card.get("tested_cloze"):
        lines.append(f"- **Tested Blank:** `{card['tested_cloze']}`")
    lines.append(f"- **Question:** {card['question']}")
    lines.append(f"- **Answer:** {card['answer']}")
    if card.get("hint"):
        lines.append(f"- **Hint / Intuition:** {card['hint']}")
    if card.get("source"):
        lines.append(f"- **Source:** {card['source']}")
    lines.append("")
    return "\n".join(lines)


def render_dossier_markdown(
    cards: list[dict],
    meta: dict,
    theme_rows: list[dict],
    mode: str,
    min_difficulty: float,
    include_unseen: bool,
    focus_prompt: str,
) -> tuple[str, list[dict]]:
    """Build the Markdown Difficulty Dossier and return (markdown_text, included_cards)."""
    troubled = [
        c for c in cards
        if c["difficulty_factor"] is not None and (c["difficulty_factor"] >= min_difficulty or c["is_troubled"])
    ]
    moderate_easy = [
        c for c in cards
        if c["difficulty_factor"] is not None and c not in troubled
    ]
    unseen = [c for c in cards if c["difficulty_factor"] is None]

    if mode == "troubled-only":
        included = troubled
    else:
        included = troubled + moderate_easy + (unseen if include_unseen else [])

    out = [
        f"# Anki Difficulty Dossier — {meta['deck_name']}",
        "",
        f"- **Generated:** {meta['generated_at']}",
        f"- **Podcast Mode:** `{mode}` (`min_difficulty={min_difficulty}`)",
        f"- **Deck Coverage:** {meta['reviewed_cards']} reviewed / {meta['total_cards']} active cards ({meta['unseen_cards']} unseen)",
        f"- **Difficulty Distribution:** Critical (`>=7.0`): **{meta['critical_count']}** | Hard (`5.0–6.9`): **{meta['hard_count']}** | Moderate (`3.0–4.9`): **{meta['moderate_count']}** | Easy (`<3.0`): **{meta['easy_count']}**",
        f"- **Mean Reviewed Difficulty Factor:** `{meta['avg_difficulty'] if meta['avg_difficulty'] is not None else 'N/A'}/10`",
        "",
        "## Instructions for NotebookLM Hosts",
        "",
        "Each card below includes an explicit **Difficulty Factor (`1.00–10.00`)** derived from recall failures (`Again`/`Hard`), scheduler difficulty (FSRS/SM-2), lapses, and response latency:",
        f"> {focus_prompt}",
        "",
        "## Topic / Theme Difficulty Heatmap",
        "",
        "| Theme / Subtopic | Cards | Reviewed | Troubled | Total Again | Lapses | Avg Difficulty | Max Difficulty |",
        "|---|---:|---:|---:|---:|---:|---:|---:|",
    ]
    for r in theme_rows:
        avg_s = f"{r['avg_difficulty']:.2f}" if r["avg_difficulty"] is not None else "—"
        max_s = f"{r['max_difficulty']:.2f}" if r["max_difficulty"] is not None else "—"
        out.append(
            f"| {r['theme']} | {r['total']} | {r['reviewed']} | {r['troubled']} | {r['again_sum']} | {r['lapses_sum']} | {avg_s} | {max_s} |"
        )
    out.append("")

    rank = 1
    out.append("## Priority 1 — High-Difficulty & Troubled Cards (Deep Emphasis)")
    out.append("")
    if troubled:
        for c in troubled:
            out.append(format_card_block(c, rank))
            rank += 1
    else:
        out.append("_No cards met the troubled threshold yet in this deck._\n")

    if mode != "troubled-only":
        if moderate_easy:
            out.append("## Priority 2 — Moderate & Easy Reviewed Cards (Concise Synthesis)")
            out.append("")
            for c in moderate_easy:
                out.append(format_card_block(c, rank))
                rank += 1
        if include_unseen and unseen:
            out.append("## Priority 3 — Unseen Cards (Not Yet Reviewed in Anki)")
            out.append("")
            for c in unseen:
                out.append(format_card_block(c, rank))
                rank += 1

    return "\n".join(out).strip() + "\n", included


def cmd_list_decks(args):
    names = invoke_anki("deckNames") or []
    match_kw = (args.match or "").strip().lower()
    if match_kw:
        matched = [d for d in names if match_kw in d.lower()]
        if not matched:
            # Word-token fallback
            tokens = [t for t in re.split(r"[\s:/_-]+", match_kw) if t]
            matched = [d for d in names if any(t in d.lower() for t in tokens)]
    else:
        matched = names

    rows = []
    for d in sorted(matched):
        cids = invoke_anki("findCards", query=f'deck:"{d}" -tag:split-archived -is:suspended') or []
        rev_cids = invoke_anki("findCards", query=f'deck:"{d}" -tag:split-archived -is:suspended prop:reps>0') or []
        lapse_cids = invoke_anki("findCards", query=f'deck:"{d}" -tag:split-archived -is:suspended prop:lapses>0') or []
        try:
            stats_map = invoke_anki("getDeckStats", decks=[d]) or {}
            st = next(iter(stats_map.values()), {})
        except Exception:
            st = {}
        rows.append({
            "deck": d,
            "total": len(cids),
            "reviewed": len(rev_cids),
            "with_lapses": len(lapse_cids),
            "due_new": st.get("new_count", 0),
            "due_learn": st.get("learn_count", 0),
            "due_review": st.get("review_count", 0),
        })

    if args.json:
        print(json.dumps(rows, ensure_ascii=False, indent=2))
        return

    if not rows:
        print(f"No decks matched '{args.match}'. Available top-level decks:")
        for d in sorted(n for n in names if "::" not in n):
            print(f"  - {d}")
        return

    print(f"Found {len(rows)} matching deck(s):")
    for idx, r in enumerate(rows, 1):
        print(
            f"  [{idx}] {r['deck']}  (total={r['total']}, reviewed={r['reviewed']}, "
            f"lapsed={r['with_lapses']}, due={r['due_new']}N/{r['due_learn']}L/{r['due_review']}R)"
        )


def discover_docs(docs_dir: str, recursive: bool = True) -> list[dict]:
    """Find NotebookLM-supported lecture documents under docs_dir."""
    root_abs = os.path.abspath(docs_dir)
    if not os.path.isdir(root_abs):
        raise FileNotFoundError(f"Lecture documents folder not found: {root_abs}")

    found = []
    if recursive:
        for cur_root, dirnames, filenames in os.walk(root_abs):
            dirnames[:] = sorted(d for d in dirnames if not d.startswith(".") and d not in IGNORED_DIR_NAMES)
            for fn in sorted(filenames):
                ext = os.path.splitext(fn)[1].lower()
                if ext in ADMITTED_DOC_EXTS:
                    full = os.path.join(cur_root, fn)
                    found.append({
                        "path": full,
                        "rel_path": os.path.relpath(full, root_abs),
                        "ext": ext,
                        "size_bytes": os.path.getsize(full),
                    })
    else:
        for fn in sorted(os.listdir(root_abs)):
            full = os.path.join(root_abs, fn)
            ext = os.path.splitext(fn)[1].lower()
            if os.path.isfile(full) and ext in ADMITTED_DOC_EXTS:
                found.append({
                    "path": full,
                    "rel_path": fn,
                    "ext": ext,
                    "size_bytes": os.path.getsize(full),
                })

    # Prefer primary PDFs/lectures first, then Markdown/DOCX/PPTX
    ext_prio = {".pdf": 0, ".pptx": 1, ".docx": 2, ".md": 3, ".txt": 4, ".epub": 5, ".csv": 6}
    found.sort(key=lambda d: (ext_prio.get(d["ext"], 9), d["rel_path"].lower()))
    return found


def cmd_list_docs(args):
    docs = discover_docs(args.docs_dir, recursive=args.recursive)
    if args.json:
        print(json.dumps(docs, ensure_ascii=False, indent=2))
        return
    print(f"Found {len(docs)} NotebookLM-compatible document(s) in {os.path.abspath(args.docs_dir)}:")
    for i, d in enumerate(docs, 1):
        kb = d["size_bytes"] / 1024.0
        print(f"  [{i}] {d['rel_path']} ({kb:.1f} KB)")
    if len(docs) > 48:
        print(f"  WARN: NotebookLM supports ~50 sources/notebook (1 reserved for dossier); pass --max-docs 45 or select specific files.")


def export_dossier_core(args) -> dict:
    cards, meta = collect_deck_cards(args.deck, include_suspended=args.include_suspended)
    if not cards:
        raise RuntimeError(f"No active cards found in deck '{args.deck}'.")

    theme_rows = aggregate_themes(cards)
    troubled_preview = [
        c for c in cards
        if c["difficulty_factor"] is not None and (c["difficulty_factor"] >= args.min_difficulty or c["is_troubled"])
    ]
    focus_prompt = build_focus_prompt(meta, theme_rows, troubled_preview or cards, args.mode)
    md_text, included_cards = render_dossier_markdown(
        cards=cards,
        meta=meta,
        theme_rows=theme_rows,
        mode=args.mode,
        min_difficulty=args.min_difficulty,
        include_unseen=not args.no_unseen,
        focus_prompt=focus_prompt,
    )

    out_md = os.path.abspath(args.out_md)
    os.makedirs(os.path.dirname(out_md), exist_ok=True)
    with open(out_md, "w", encoding="utf-8") as f:
        f.write(md_text)

    summary = {
        "meta": meta,
        "mode": args.mode,
        "min_difficulty": args.min_difficulty,
        "included_card_count": len(included_cards),
        "out_md": out_md,
        "focus_prompt": focus_prompt,
        "theme_heatmap": theme_rows,
        "top_hardest_cards": [
            {
                "theme": c["theme"],
                "difficulty_factor": c["difficulty_factor"],
                "tier": c["tier"],
                "again_count": c["again_count"],
                "lapses": c["lapses"],
                "avg_time_s": c["avg_time_s"],
                "question": c["question"].splitlines()[0][:100],
            }
            for c in cards[:15]
            if c["difficulty_factor"] is not None
        ],
        "cards": cards,
    }
    if getattr(args, "out_json", None):
        out_json = os.path.abspath(args.out_json)
        os.makedirs(os.path.dirname(out_json), exist_ok=True)
        with open(out_json, "w", encoding="utf-8") as f:
            json.dump(summary, f, ensure_ascii=False, indent=2)
        summary["out_json"] = out_json

    return summary


def cmd_export_dossier(args):
    summary = export_dossier_core(args)
    meta = summary["meta"]
    print(f"Exported Difficulty Dossier -> {summary['out_md']}")
    if "out_json" in summary:
        print(f"Exported JSON stats        -> {summary['out_json']}")
    print(
        f"Deck stats: total={meta['total_cards']} | reviewed={meta['reviewed_cards']} | "
        f"troubled={meta['troubled_count']} (Critical={meta['critical_count']}, Hard={meta['hard_count']}) | "
        f"included_in_dossier={summary['included_card_count']}"
    )
    if summary["top_hardest_cards"]:
        print("Top hardest cards:")
        for c in summary["top_hardest_cards"][:5]:
            print(
                f"  - [{c['difficulty_factor']:.2f}/10 {c['tier']}] {c['theme']}: {c['question']} "
                f"(Again={c['again_count']}, Lapses={c['lapses']}, Avg={c['avg_time_s']}s)"
            )


def resolve_nlm_cmd() -> list[str]:
    """Return base CLI invocation for NotebookLM (`nlm` or `uvx --from notebooklm-mcp-cli nlm`)."""
    if shutil.which("nlm"):
        return ["nlm"]
    if shutil.which("uvx"):
        return ["uvx", "--from", "notebooklm-mcp-cli", "nlm"]
    raise RuntimeError("Neither `nlm` nor `uvx` is installed on PATH.")


def run_nlm(base_cmd: list[str], nlm_args: list[str], expect_json: bool = False):
    env = os.environ.copy()
    env.setdefault("NOTEBOOKLM_STORAGE_PATH", DEFAULT_STORAGE_DIR)
    cmd = base_cmd + nlm_args
    proc = subprocess.run(cmd, env=env, capture_output=True, text=True)
    if proc.returncode != 0:
        raise RuntimeError(
            f"Command failed ({' '.join(cmd)}):\n{proc.stderr.strip() or proc.stdout.strip()}"
        )
    if expect_json:
        raw = proc.stdout.strip()
        # Handle rich/status prefix lines if any before JSON object
        idx = raw.find("{")
        arr_idx = raw.find("[")
        start = min([x for x in (idx, arr_idx) if x != -1], default=-1)
        if start == -1:
            raise RuntimeError(f"Expected JSON output from `{' '.join(cmd)}`, got:\n{raw[:400]}")
        parsed = json.loads(raw[start:])
        if isinstance(parsed, dict) and parsed.get("status") == "error":
            raise RuntimeError(f"Command returned error ({' '.join(cmd)}): {parsed.get('error') or parsed}")
        return parsed
    return proc.stdout


def get_existing_source_titles(base_cmd: list[str], notebook_id: str, profile_flags: list[str]) -> set[str]:
    """Fetch existing source titles from a NotebookLM notebook for idempotent uploads."""
    try:
        nb = run_nlm(base_cmd, ["notebook", "get", notebook_id, "--json"] + profile_flags, expect_json=True)
        return {str(s.get("title", "")).strip() for s in nb.get("sources", []) if s.get("title")}
    except Exception:
        return set()


def upload_source_resilient(
    base_cmd: list[str],
    notebook_id: str,
    file_path: str,
    profile_flags: list[str],
    title: str | None = None,
    existing_titles: set[str] | None = None,
    max_attempts: int = 3,
) -> bool:
    """
    Upload a source file with idempotent skip and read-timeout recovery.
    If an HTTP read timeout happens, re-checks notebook sources before retrying so
    server-committed uploads are never duplicated.
    """
    expected_title = title or os.path.basename(file_path)
    if existing_titles is not None and (
        expected_title in existing_titles or os.path.basename(file_path) in existing_titles
    ):
        return False

    cmd = ["source", "add", notebook_id, "--file", file_path, "--wait", "--wait-timeout", "300", "--json"]
    if title:
        cmd.extend(["--title", title])
    cmd.extend(profile_flags)

    last_err = None
    for attempt in range(1, max_attempts + 1):
        try:
            run_nlm(base_cmd, cmd, expect_json=True)
            if existing_titles is not None:
                existing_titles.add(expected_title)
            return True
        except RuntimeError as exc:
            last_err = exc
            # Check if upload actually succeeded server-side despite HTTP read timeout
            time.sleep(3 * attempt)
            refreshed = get_existing_source_titles(base_cmd, notebook_id, profile_flags)
            if expected_title in refreshed or os.path.basename(file_path) in refreshed:
                if existing_titles is not None:
                    existing_titles.update(refreshed)
                return True
    raise last_err


def cmd_create_podcast(args):
    summary = export_dossier_core(args)
    meta = summary["meta"]
    if args.mode == "troubled-only" and summary["included_card_count"] == 0:
        raise RuntimeError(
            f"No troubled cards met --min-difficulty {args.min_difficulty} in '{args.deck}'. "
            "Lower --min-difficulty (e.g. 3.0) or switch to --mode full-weighted."
        )

    docs = []
    if args.docs_dir:
        docs = discover_docs(args.docs_dir, recursive=not args.no_recursive_docs)
        if len(docs) > args.max_docs:
            docs = docs[: args.max_docs]

    focus = args.focus or summary["focus_prompt"]
    nb_title = args.title or f"{meta['deck_name'].split('::')[-1]} ({args.mode})"

    if args.dry_run or not args.confirm:
        mode_tag = "DRY RUN" if args.dry_run else "CONFIRMATION REQUIRED"
        print(f"[{mode_tag}] NotebookLM Podcast Plan:")
        print(f"  Deck:         {meta['deck_name']} ({summary['included_card_count']} cards in dossier)")
        print(f"  Dossier:      {summary['out_md']}")
        print(f"  Lecture Docs: {len(docs)} file(s)" + (f" from {args.docs_dir}" if args.docs_dir else " (none)"))
        for d in docs[:10]:
            print(f"    - {d['rel_path']}")
        if len(docs) > 10:
            print(f"    ... +{len(docs) - 10} more")
        print(f"  Notebook:     {args.notebook_id or f'NEW: {nb_title}'}")
        print(f"  Audio Spec:   format={args.format}, length={args.length}, language={args.language}")
        print(f"  Output Path:  {os.path.abspath(args.output)}")
        print(f"  Focus Prompt: {focus}")
        if not args.dry_run and not args.confirm:
            print("\nRe-run with --confirm after user approval to execute NotebookLM upload & audio generation.")
        return

    base_cmd = resolve_nlm_cmd()
    profile_flags = ["--profile", args.profile] if args.profile else []

    # 1. Check auth upfront
    try:
        run_nlm(base_cmd, ["login", "--check"] + profile_flags)
    except RuntimeError as exc:
        raise RuntimeError(
            f"NotebookLM authentication missing or expired.\n"
            f"Run: `{' '.join(base_cmd)} login`\nDetails: {exc}"
        ) from exc

    # 2. Create or reuse notebook
    notebook_id = args.notebook_id
    existing_titles: set[str] = set()
    if not notebook_id:
        nb_res = run_nlm(base_cmd, ["notebook", "create", nb_title, "--json"] + profile_flags, expect_json=True)
        notebook_id = nb_res.get("notebook_id") or nb_res.get("id")
        if not notebook_id:
            raise RuntimeError(f"Could not read notebook_id from response: {nb_res}")
        print(f"Created NotebookLM notebook: {nb_title} ({notebook_id})")
    else:
        print(f"Using existing NotebookLM notebook: {notebook_id}")
        existing_titles = get_existing_source_titles(base_cmd, notebook_id, profile_flags)

    # 3. Upload difficulty dossier first, then original lecture documents (idempotent + retry)
    dossier_title = f"Anki Difficulty Dossier ({args.mode})"
    if upload_source_resilient(
        base_cmd, notebook_id, summary["out_md"], profile_flags,
        title=dossier_title, existing_titles=existing_titles,
    ):
        print(f"Uploaded Anki Difficulty Dossier: {summary['out_md']}")
    else:
        print(f"Dossier already present in notebook, skipping: {dossier_title}")

    for idx, d in enumerate(docs, 1):
        uploaded = upload_source_resilient(
            base_cmd, notebook_id, d["path"], profile_flags,
            existing_titles=existing_titles,
        )
        action_verb = "Uploaded" if uploaded else "Already present, skipped"
        print(f"{action_verb} lecture doc [{idx}/{len(docs)}]: {d['rel_path']}")

    # Brief settle pause so all newly uploaded sources finish indexing before Audio Overview
    time.sleep(5)

    # 4. Trigger Audio Overview creation
    audio_cmd = [
        "audio", "create", notebook_id,
        "--format", args.format,
        "--length", args.length,
        "--language", args.language,
        "--focus", focus,
        "--confirm", "--json",
    ] + profile_flags
    audio_res = run_nlm(base_cmd, audio_cmd, expect_json=True)
    artifact_id = audio_res.get("artifact_id") or audio_res.get("id")
    print(f"Started NotebookLM Audio Overview (artifact_id={artifact_id}). Polling for completion...")

    # 5. Poll studio status until completed
    deadline = time.time() + args.poll_timeout
    while time.time() < deadline:
        st_args = ["studio", "status", notebook_id, "--mcp-compatible"] + profile_flags
        if artifact_id:
            st_args.extend(["--artifact-id", artifact_id])
        st_res = run_nlm(base_cmd, st_args, expect_json=True)
        arts = st_res.get("artifacts", [])
        target = next((a for a in arts if a.get("type") == "audio" or a.get("artifact_id") == artifact_id), arts[0] if arts else None)
        if target:
            status = target.get("status")
            if status == "completed":
                artifact_id = artifact_id or target.get("artifact_id")
                print(f"Audio Overview ready (artifact_id={artifact_id}).")
                break
            if status in ("failed", "error"):
                raise RuntimeError(f"NotebookLM audio generation failed: {target.get('error_reason') or target}")
        time.sleep(args.poll_interval)
    else:
        raise TimeoutError(f"Audio Overview timed out after {args.poll_timeout}s in notebook {notebook_id}.")

    # 6. Download final audio (retry cleanly across Google CDN 404 propagation window)
    out_audio = os.path.abspath(args.output)
    os.makedirs(os.path.dirname(out_audio), exist_ok=True)
    dl_cmd = ["download", "audio", notebook_id, "--output", out_audio] + profile_flags
    if artifact_id:
        dl_cmd.extend(["--id", artifact_id])
    dl_err = None
    for attempt in range(1, 7):
        try:
            run_nlm(base_cmd, dl_cmd)
            break
        except RuntimeError as exc:
            dl_err = exc
            if "404" in str(exc) or "propagating" in str(exc) or "failed" in str(exc).lower():
                wait_s = 15 * attempt
                print(f"Audio URL still propagating (attempt {attempt}/6); retrying in {wait_s}s...")
                time.sleep(wait_s)
            else:
                raise
    else:
        raise dl_err
    print(f"Saved podcast audio -> {out_audio}")


def main():
    p = argparse.ArgumentParser(description="Anki Card Difficulty Stats + NotebookLM Podcast Generator")
    sub = p.add_subparsers(dest="cmd", required=True)

    pld = sub.add_parser("list-decks", help="List matching Anki decks via AnkiConnect")
    pld.add_argument("--match", default="", help="Optional case-insensitive deck name filter")
    pld.add_argument("--json", action="store_true", help="Output JSON")
    pld.set_defaults(func=cmd_list_decks)

    pdoc = sub.add_parser("list-docs", help="Discover lecture documents in a folder")
    pdoc.add_argument("--docs-dir", required=True, help="Folder containing original lecture slides/notes")
    pdoc.add_argument("--recursive", action="store_true", default=True, help="Search subfolders recursively")
    pdoc.add_argument("--no-recursive", dest="recursive", action="store_false", help="Top-level directory only")
    pdoc.add_argument("--json", action="store_true", help="Output JSON")
    pdoc.set_defaults(func=cmd_list_docs)

    pex = sub.add_parser("export-dossier", help="Export card statistics & Difficulty Factors to Markdown/JSON")
    pex.add_argument("--deck", required=True, help="Exact Anki deck name")
    pex.add_argument("--mode", choices=["full-weighted", "troubled-only"], default="full-weighted")
    pex.add_argument("--min-difficulty", type=float, default=5.0, help="Difficulty Factor threshold for Priority 1 / troubled-only (default: 5.0)")
    pex.add_argument("--no-unseen", action="store_true", help="Exclude unreviewed (reps=0) cards from dossier")
    pex.add_argument("--include-suspended", action="store_true", help="Include suspended cards")
    pex.add_argument("--out-md", required=True, help="Output Markdown dossier path")
    pex.add_argument("--out-json", help="Optional JSON stats output path")
    pex.set_defaults(func=cmd_export_dossier)

    pcp = sub.add_parser("create-podcast", help="Export dossier, upload lecture docs, and build NotebookLM podcast")
    pcp.add_argument("--deck", required=True, help="Exact Anki deck name")
    pcp.add_argument("--mode", choices=["full-weighted", "troubled-only"], default="full-weighted")
    pcp.add_argument("--min-difficulty", type=float, default=5.0, help="Difficulty threshold for Priority 1 / troubled-only")
    pcp.add_argument("--no-unseen", action="store_true", help="Exclude unseen cards")
    pcp.add_argument("--include-suspended", action="store_true", help="Include suspended cards")
    pcp.add_argument("--docs-dir", help="Optional folder of original lecture PDFs/notes")
    pcp.add_argument("--no-recursive-docs", action="store_true", help="Only read top-level files in --docs-dir")
    pcp.add_argument("--max-docs", type=int, default=45, help="Max lecture files to upload alongside dossier (default: 45)")
    pcp.add_argument("--out-md", default="anki_difficulty_dossier.md", help="Output Markdown dossier path")
    pcp.add_argument("--out-json", help="Optional JSON stats output path")
    pcp.add_argument("--notebook-id", help="Reuse existing NotebookLM notebook UUID instead of creating one")
    pcp.add_argument("--title", help="Custom NotebookLM notebook title")
    pcp.add_argument("--format", choices=["deep_dive", "brief", "critique", "debate"], default="deep_dive")
    pcp.add_argument("--length", choices=["short", "default", "long"], default="default")
    pcp.add_argument("--language", default="en", help="BCP-47 language code (default: en)")
    pcp.add_argument("--focus", help="Override auto-generated NotebookLM focus prompt")
    pcp.add_argument("--output", default="anki_podcast.m4a", help="Downloaded audio file path")
    pcp.add_argument("--profile", help="Optional nlm auth profile name")
    pcp.add_argument("--poll-interval", type=int, default=10, help="Seconds between studio status polls")
    pcp.add_argument("--poll-timeout", type=int, default=600, help="Max wait seconds for audio generation")
    pcp.add_argument("--dry-run", action="store_true", help="Export dossier and preview NotebookLM plan without uploading")
    pcp.add_argument("--confirm", action="store_true", help="Required flag to create NotebookLM notebook & generate audio")
    pcp.set_defaults(func=cmd_create_podcast)

    args = p.parse_args()
    args.func(args)


if __name__ == "__main__":
    main()
