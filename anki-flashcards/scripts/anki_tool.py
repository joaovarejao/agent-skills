#!/usr/bin/env python3
"""
anki_tool.py — Validator, Wozniak 20-Rules Linter, and AnkiConnect Sync Utility
for `.Basic Type` and `.Cloze Type` flashcards.

Subcommands:
  validate  Validate TSV/JSON files against schema rules + Wozniak 20-rules heuristics.
  push      Create subdecks, upload referenced media, and addNotes via AnkiConnect.
  pull      Query AnkiConnect (e.g. tag:leech or deck:...) and export notes + lapse stats.
  update    Push updated note fields/tags back to existing Anki note IDs via AnkiConnect.
"""

import argparse
import base64
import json
import os
import re
import sys
import urllib.request

ANKI_URL = "http://127.0.0.1:8765"

BASIC_FIELDS = [
    "Theme",
    "Question",
    "Question image",
    "Answer",
    "Answer Image",
    "Answer Hint/Etimology/Examples",
    "Link to Notes, extra materials",
]

CLOZE_FIELDS = [
    "Theme",
    "Question",
    "Question Image",
    "Answer",
    "Answer Image",
    "Answer Hint/Etimology",
    "Links to notes / extra materials",
]


_LOCAL_OPENER = urllib.request.build_opener(urllib.request.ProxyHandler({}))


def invoke(action, **params):
    payload = json.dumps({"action": action, "version": 6, "params": params}).encode("utf-8")
    req = urllib.request.Request(ANKI_URL, payload, {"Content-Type": "application/json"})
    with _LOCAL_OPENER.open(req, timeout=15) as resp:
        res = json.loads(resp.read().decode("utf-8"))
    if res.get("error"):
        raise RuntimeError(f"AnkiConnect {action} error: {res['error']}")
    return res.get("result")


def strip_latex_and_html(text):
    t = re.sub(r"<[^>]+>", " ", text)
    t = re.sub(r"\\\(.*?\\\)|\\\[.*?\\\]", " MATH ", t)
    return re.sub(r"\s+", " ", t).strip()


SLIDE_IMG_RE = re.compile(r"(?:_p\d+|slide\d*|page\d*)", re.IGNORECASE)


def lint_card(model, fields, idx_label, media_dir, errors, warnings, stats=None):
    expected = BASIC_FIELDS if model == ".Basic Type" else CLOZE_FIELDS
    for f in expected:
        if f not in fields:
            errors.append(f"[{idx_label}] Missing exact field '{f}' for {model}")

    theme = fields.get("Theme", "").strip()
    question = fields.get("Question", "").strip()
    answer = fields.get("Answer", "").strip()
    source_key = expected[6]
    source = fields.get(source_key, "").strip()

    if not question:
        errors.append(f"[{idx_label}] Empty required Question field")
    if not theme:
        warnings.append(f"[{idx_label}] Rule 16: Empty Theme (missing context cue)")
    if not source:
        warnings.append(f"[{idx_label}] Rule 18: Empty source field ('{source_key}')")

    # Wordiness check (Rule 12)
    q_words = len(strip_latex_and_html(question).split())
    if stats is not None:
        stats["basic_words" if model == ".Basic Type" else "cloze_words"].append(q_words)
    max_q_words = 16 if model == ".Basic Type" else 22
    if q_words > max_q_words:
        warnings.append(f"[{idx_label}] Rule 12: Prompt is wordy ({q_words} words > {max_q_words}w target) — trim filler words")

    # Card-front image hygiene check (Rules 6 & 12)
    q_img_key = expected[2]
    q_img_val = str(fields.get(q_img_key, ""))
    for src in re.findall(r'src="([^"]+)"', q_img_val):
        if SLIDE_IMG_RE.search(src):
            warnings.append(
                f"[{idx_label}] Rules 6/12: Front image '{src}' looks like a full slide page — move full slides to 'Answer Image' (back) and only put clean cropped/occluded visuals in '{q_img_key}'"
            )

    if model == ".Basic Type":
        if not answer:
            errors.append(f"[{idx_label}] Empty required Answer field on .Basic Type")
        if "<" in answer or ">" in answer:
            errors.append(f"[{idx_label}] HTML or '<'/'>' inside .Basic Type typed Answer: '{answer}'")
        if answer != fields.get("Answer", ""):
            warnings.append(f"[{idx_label}] Trailing/leading whitespace in Answer: '{fields.get('Answer')}'")
        ans_words = len(answer.split())
        if ans_words > 4:
            warnings.append(f"[{idx_label}] Rule 4: Typed Answer has {ans_words} words ('{answer}') — aim for 1–3 words")
        if answer.count(",") >= 2:
            warnings.append(f"[{idx_label}] Rule 9: Answer contains multiple commas ('{answer}') — possible set/list violation")
    else:
        clozes = re.findall(r"\{\{c(\d+)::([^}]+)\}\}", question)
        if not clozes:
            errors.append(f"[{idx_label}] .Cloze Type Question has no {{{{c1::...}}}} deletions")
        distinct_c = {c[0] for c in clozes}
        max_c = 8 if "<ul" in question else 4
        if len(distinct_c) > max_c:
            warnings.append(f"[{idx_label}] Rule 4: Cloze note has {len(distinct_c)} distinct cloze numbers — consider splitting")
        if "<ul" in question and "no-shuffle" not in question:
            li_items = re.findall(r"<li[^>]*>(.*?)</li>", question, flags=re.I | re.S)
            seen_c_in_li = {}
            for li_idx, li_html in enumerate(li_items):
                for cn in set(re.findall(r"\{\{c(\d+)::", li_html)):
                    if cn in seen_c_in_li and seen_c_in_li[cn] != li_idx:
                        errors.append(
                            f"[{idx_label}] Auto-shuffled <ul> reuses {{{{c{cn}::...}}}} across multiple bullets (breaks type:cloze order); use distinct cN or class=\"no-shuffle\""
                        )
                    seen_c_in_li[cn] = li_idx
        if "<ul" not in question:
            inline_fracs = [seg for seg in re.findall(r"\\\(.*?\\\)", question) if r"\frac" in seg]
            if inline_fracs and r"\[" not in question:
                warnings.append(
                    f"[{idx_label}] Formula card uses inline \\(\\frac...\\) — prefer centered display MathJax \\[...\\] with math clozes"
                )
        for c_num, body in clozes:
            target = body.split("::")[0]
            if "<" in target or ">" in target:
                errors.append(f"[{idx_label}] HTML or '<'/'>' inside {{{{c{c_num}::{target}}}}}")
            t_words = len(target.strip().split())
            if t_words > 4:
                warnings.append(f"[{idx_label}] Rule 4/5: Cloze target {{{{c{c_num}::{target}}}}} has {t_words} words — keep 1–3 words for inline input")
            if target.count(",") >= 2:
                warnings.append(f"[{idx_label}] Rule 9: Cloze target '{target}' looks like a list/set")

    # Worked-example numerical answer check (comprehension & general formulas over exercise numbers)
    if re.search(r"\b(?:Ex|Exercise|Übung|Beispiel)\s*\d+\b", question, re.I):
        has_num_target = (
            bool(re.search(r"\d", answer))
            if model == ".Basic Type"
            else any(re.search(r"\d", body.split("::")[0]) for _, body in re.findall(r"\{\{c(\d+)::([^}]+)\}\}", question))
        )
        if has_num_target:
            warnings.append(
                f"[{idx_label}] Worked-example numerical answer detected — convert to general formula or concept instead"
            )

    # Media checks (Rules 6 & 8) & Anki MathJax / HTML syntax checks
    for k, v in fields.items():
        val = str(v)
        for src in re.findall(r'src="([^"]+)"', val):
            if "/" in src or "\\" in src:
                errors.append(f"[{idx_label}] Image src must be bare filename (not path): '{src}'")
            elif media_dir and not os.path.exists(os.path.join(media_dir, src)):
                errors.append(f"[{idx_label}] Referenced image missing from media dir: '{src}'")

        # Anki MathJax requires \( ... \) / \[ ... \], NEVER Markdown $...$
        if k in ("Question", "Answer", "Answer Hint/Etimology/Examples", "Answer Hint/Etimology"):
            dollar_math = re.findall(r"\$[^$\n\t]+\$", val)
            if dollar_math:
                errors.append(f"[{idx_label}] Field '{k}' uses Markdown $...$ instead of Anki MathJax \\(...\\): {dollar_math[0][:40]}")
            outside_math = re.sub(r"\\\(.*?\\\)|\\\[.*?\\\]", "", val)
            md_italics = re.findall(r"(?<![A-Za-z0-9\\^])\*[^*\n\t<>]+?\*(?![A-Za-z0-9])", outside_math)
            if md_italics:
                warnings.append(f"[{idx_label}] Field '{k}' uses Markdown *italic* instead of HTML <i>...</i>: {md_italics[0]}")
            for math_seg in re.findall(r"\\\(.*?\\\)|\\\[.*?\\\]", val):
                if re.search(r"\{\{c\d+::[^}]+\}\}\}", math_seg):
                    warnings.append(f"[{idx_label}] Field '{k}' has cloze '}}}}' touching TeX brace '}}' inside MathJax (use '{{ {{c1::...}} }}'): {math_seg[:40]}")
                cloze_stripped = re.sub(r"\{\{c\d+::[^}]+\}\}", " ", math_seg)
                if "}}" in cloze_stripped:
                    warnings.append(f"[{idx_label}] Field '{k}' has '}}' inside MathJax (use '}} }}' to avoid Anki cloze parser conflict)")
                if re.search(r"<(?=[A-Za-z0-9\\])", math_seg):
                    errors.append(f"[{idx_label}] Field '{k}' has unescaped '<' next to token inside MathJax (use \\lt): {math_seg[:40]}")


def validate_tsv(path, expected_model, media_dir, errors, warnings, stats=None):
    with open(path, encoding="utf-8") as f:
        raw_lines = [l.rstrip("\r\n") for l in f if l.strip()]

    headers = [l for l in raw_lines if l.startswith("#")]
    rows = [l for l in raw_lines if not l.startswith("#")]
    if not any(f"#notetype:{expected_model}" in h for h in headers):
        errors.append(f"[{os.path.basename(path)}] Missing header '#notetype:{expected_model}'")
    if not rows:
        errors.append(f"[{os.path.basename(path)}] No data rows found")
        return 0

    col_names = rows[0].split("\t")
    expected_cols = (BASIC_FIELDS if expected_model == ".Basic Type" else CLOZE_FIELDS) + ["Tags"]
    if col_names != expected_cols:
        errors.append(f"[{os.path.basename(path)}] Header mismatch.\n  Expected: {expected_cols}\n  Actual:   {col_names}")
        return 0

    count = 0
    for idx, line in enumerate(rows[1:], start=2):
        cols = line.split("\t")
        if len(cols) != 8:
            errors.append(f"[{os.path.basename(path)}:L{idx}] Expected 8 tab-separated columns, found {len(cols)}")
            continue
        fields = dict(zip(expected_cols[:7], cols[:7]))
        lint_card(expected_model, fields, f"{os.path.basename(path)}:L{idx}", media_dir, errors, warnings, stats=stats)
        count += 1
    return count


def cmd_validate(args):
    errors, warnings = [], []
    stats = {"basic_words": [], "cloze_words": []}
    total = 0
    json_total = 0
    json_core_count = 0
    has_core_subdeck = False

    if args.basic:
        total += validate_tsv(args.basic, ".Basic Type", args.media, errors, warnings, stats=stats)
    if args.cloze:
        total += validate_tsv(args.cloze, ".Cloze Type", args.media, errors, warnings, stats=stats)
    if args.json:
        with open(args.json, encoding="utf-8") as f:
            data = json.load(f)
        notes = data.get("params", {}).get("notes", data if isinstance(data, list) else [])
        for i, n in enumerate(notes, start=1):
            model = n.get("modelName", "")
            if model not in (".Basic Type", ".Cloze Type"):
                errors.append(f"[JSON #{i}] Unknown modelName '{model}'")
                continue
            deck_name = str(n.get("deckName", ""))
            tags = {t.lower() for t in n.get("tags", [])}
            if "00 - core concepts" in deck_name.lower():
                has_core_subdeck = True
            if "core-concept" in tags or "00 - core concepts" in deck_name.lower():
                json_core_count += 1
            lint_card(model, n.get("fields", {}), f"JSON #{i}", args.media, errors, warnings, stats=stats)
            total += 1
            json_total += 1

        if json_total >= 15 and not (has_core_subdeck or json_core_count > 0):
            warnings.append(
                "[JSON deck] Rules 1-3: No '00 - Core Concepts' subdeck or 'core-concept' tags found — add ~20-30% foundational conceptual cards first"
            )

    print(f"Validated {total} note(s): {len(errors)} error(s), {len(warnings)} Wozniak heuristic warning(s).")
    stat_parts = []
    if stats["basic_words"]:
        avg_b = sum(stats["basic_words"]) / len(stats["basic_words"])
        stat_parts.append(f"avg Basic prompt={avg_b:.1f}w")
    if stats["cloze_words"]:
        avg_c = sum(stats["cloze_words"]) / len(stats["cloze_words"])
        stat_parts.append(f"avg Cloze prompt={avg_c:.1f}w")
    if json_total:
        pct = 100.0 * json_core_count / json_total
        stat_parts.append(f"core-concept={json_core_count}/{json_total} ({pct:.1f}%)")
    if stat_parts:
        print("  Stats: " + " | ".join(stat_parts))
    for e in errors[:50]:
        print("  ERROR:", e)
    for w in warnings[:50]:
        print("  WARN: ", w)
    if len(warnings) > 50:
        print(f"  ... ({len(warnings) - 50} more warnings omitted)")
    sys.exit(1 if errors else 0)


def cmd_push(args):
    with open(args.json, encoding="utf-8") as f:
        data = json.load(f)
    notes = data.get("params", {}).get("notes", data if isinstance(data, list) else [])

    decks = sorted({n["deckName"] for n in notes if n.get("deckName")})

    # Deduplicate by (modelName, Question) against existing notes in target decks.
    # Because Theme is Field #1, allowDuplicate=True is required for notes sharing a Theme.
    existing_keys = set()
    if not args.force_duplicate:
        for d in decks:
            nids = invoke("findNotes", query=f'deck:"{d}"') or []
            if nids:
                for info in invoke("notesInfo", notes=nids):
                    q = info.get("fields", {}).get("Question", {}).get("value", "").strip()
                    existing_keys.add((info.get("modelName", ""), q))

    to_add = []
    skipped = 0
    for n in notes:
        key = (n.get("modelName", ""), n.get("fields", {}).get("Question", "").strip())
        if not args.force_duplicate and key in existing_keys:
            skipped += 1
            continue
        note_copy = dict(n)
        opts = dict(note_copy.get("options", {}))
        opts["allowDuplicate"] = True
        note_copy["options"] = opts
        to_add.append(note_copy)
        existing_keys.add(key)

    if args.dry_run:
        print(f"[DRY RUN] Decks: {len(decks)} | Would add {len(to_add)} new note(s), skip {skipped} existing.")
        return

    for d in decks:
        invoke("createDeck", deck=d)
    print(f"Ensured {len(decks)} deck(s) exist.")

    if args.media and os.path.isdir(args.media):
        imgs = set()
        for n in to_add:
            for v in n.get("fields", {}).values():
                imgs.update(re.findall(r'src="([^"]+)"', str(v)))
        uploaded = 0
        for img in sorted(imgs):
            p = os.path.join(args.media, img)
            if os.path.exists(p):
                with open(p, "rb") as bf:
                    b64 = base64.b64encode(bf.read()).decode("ascii")
                invoke("storeMediaFile", filename=img, data=b64)
                uploaded += 1
        print(f"Uploaded {uploaded} media file(s) to Anki collection.media.")

    if not to_add:
        print(f"Added 0/{len(notes)} note(s) to Anki ({skipped} already present, skipped).")
        return

    res = invoke("addNotes", notes=to_add)
    added = sum(1 for r in res if r is not None)
    print(f"Added {added}/{len(to_add)} new note(s) to Anki ({skipped} existing skipped).")


def cmd_pull(args):
    note_ids = invoke("findNotes", query=args.query)
    if not note_ids:
        print(f"No notes found for query: {args.query}")
        return
    if args.limit and len(note_ids) > args.limit:
        note_ids = note_ids[: args.limit]
    notes_info = invoke("notesInfo", notes=note_ids)

    all_card_ids = [cid for n in notes_info for cid in n.get("cards", [])]
    cards_info = invoke("cardsInfo", cards=all_card_ids) if all_card_ids else []
    lapses_by_note = {}
    for c in cards_info:
        nid = c.get("note")
        lapses_by_note[nid] = max(lapses_by_note.get(nid, 0), c.get("lapses", 0))

    exported = []
    for n in notes_info:
        nid = n["noteId"]
        exported.append({
            "noteId": nid,
            "modelName": n.get("modelName"),
            "tags": n.get("tags", []),
            "maxLapses": lapses_by_note.get(nid, 0),
            "fields": {k: v.get("value", "") for k, v in n.get("fields", {}).items()},
        })
    exported.sort(key=lambda x: x["maxLapses"], reverse=True)

    with open(args.out, "w", encoding="utf-8") as f:
        json.dump(exported, f, ensure_ascii=False, indent=2)
    print(f"Exported {len(exported)} note(s) for query '{args.query}' to {args.out}")


def cmd_update(args):
    """Apply in-place updates from JSON array: [{"noteId": 123, "fields": {...}, "addTags": [...], "removeTags": [...]}]."""
    with open(args.json, encoding="utf-8") as f:
        updates = json.load(f)
    for item in updates:
        nid = item["noteId"]
        if item.get("fields"):
            invoke("updateNoteFields", note={"id": nid, "fields": item["fields"]})
        for tag in item.get("addTags", []):
            invoke("addTags", notes=[nid], tags=tag)
        for tag in item.get("removeTags", []):
            invoke("removeTags", notes=[nid], tags=tag)
    print(f"Updated {len(updates)} note(s) in Anki.")


def main():
    p = argparse.ArgumentParser(description="Anki Flashcards Validator & AnkiConnect Sync Tool")
    sub = p.add_subparsers(dest="cmd", required=True)

    pv = sub.add_parser("validate", help="Validate TSV/JSON schema and Wozniak 20-rules heuristics")
    pv.add_argument("--basic", help="Path to .Basic Type TSV")
    pv.add_argument("--cloze", help="Path to .Cloze Type TSV")
    pv.add_argument("--json", help="Path to AnkiConnect JSON")
    pv.add_argument("--media", help="Path to media folder to verify referenced images")
    pv.set_defaults(func=cmd_validate)

    pp = sub.add_parser("push", help="Push decks, media, and notes to AnkiConnect (auto-deduplicates by model+Question)")
    pp.add_argument("--json", required=True, help="Path to AnkiConnect JSON")
    pp.add_argument("--media", help="Path to media folder")
    pp.add_argument("--dry-run", action="store_true", help="Preview new vs. skipped notes without modifying Anki")
    pp.add_argument("--force-duplicate", action="store_true", help="Skip (modelName, Question) dedup and push all notes")
    pp.add_argument("--allow-duplicate", action="store_true", help="Deprecated no-op (shared Theme allowDuplicate is now automatic)")
    pp.set_defaults(func=cmd_push)

    pl = sub.add_parser("pull", help="Pull notes & lapse stats from AnkiConnect for auditing")
    pl.add_argument("--query", default="tag:leech", help="Anki search query (default: tag:leech)")
    pl.add_argument("--limit", type=int, default=200, help="Max notes to pull")
    pl.add_argument("--out", required=True, help="Output JSON path")
    pl.set_defaults(func=cmd_pull)

    pu = sub.add_parser("update", help="Update existing notes in AnkiConnect")
    pu.add_argument("--json", required=True, help="Path to updates JSON")
    pu.set_defaults(func=cmd_update)

    args = p.parse_args()
    args.func(args)


if __name__ == "__main__":
    main()
