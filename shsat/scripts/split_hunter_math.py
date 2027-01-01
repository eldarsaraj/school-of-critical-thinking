"""
One-time script: trim Hunter math sections to 30 questions each,
merge QR + MA into a single 'mathematics' section, and write
leftover questions as practice-set YAMLs.

Selection priority:
  1. Keep all 'hard' questions
  2. Keep all questions with visuals ([VISUAL in question_text or choices)
  3. Fill remaining slots to 30 with 'medium' questions (balanced QR/MA)
  4. Extras go to practice set

Usage:
    .venv/bin/python shsat/scripts/split_hunter_math.py
"""

import re
import yaml
from pathlib import Path

BASE = Path(__file__).resolve().parent.parent / "tests" / "hunter"
DRILLS = BASE / "drills"
DRILLS.mkdir(exist_ok=True)

KEEP = 30
MATH_SECTIONS = {"quantitative_reasoning", "math_achievement"}


def has_visual(item):
    """Check if question_text or any choice contains a visual marker."""
    fields = [
        item.get("question_text") or "",
        item.get("choice_a") or "",
        item.get("choice_b") or "",
        item.get("choice_c") or "",
        item.get("choice_d") or "",
        item.get("choice_e") or "",
    ]
    return any("[VISUAL" in str(f) for f in fields)


def select_questions(math_items):
    """Return (keep_list, practice_list) — each a list of item dicts."""
    keep = []
    pool = []

    for item in math_items:
        diff = (item.get("difficulty") or "medium").lower()
        visual = has_visual(item)
        if diff == "hard" or visual:
            keep.append(item)
        else:
            pool.append(item)

    if len(keep) > KEEP:
        # More hard+visual than 30 — keep all hard first, then visual
        hard = [i for i in keep if (i.get("difficulty") or "").lower() == "hard"]
        visual_only = [i for i in keep if (i.get("difficulty") or "").lower() != "hard"]
        keep = hard[:KEEP]
        pool = hard[KEEP:] + visual_only + pool
        if len(keep) < KEEP:
            keep += visual_only[: KEEP - len(keep)]
            pool = visual_only[KEEP - len(keep) :] + pool

    remaining = KEEP - len(keep)
    if remaining > 0:
        # Fill with medium, trying to balance QR/MA
        qr_pool = [i for i in pool if i.get("section") == "quantitative_reasoning"]
        ma_pool = [i for i in pool if i.get("section") == "math_achievement"]
        other_pool = [i for i in pool if i.get("section") not in MATH_SECTIONS]

        fill = []
        qr_i, ma_i = 0, 0
        while len(fill) < remaining and (qr_i < len(qr_pool) or ma_i < len(ma_pool)):
            if qr_i < len(qr_pool):
                fill.append(qr_pool[qr_i])
                qr_i += 1
                if len(fill) >= remaining:
                    break
            if ma_i < len(ma_pool):
                fill.append(ma_pool[ma_i])
                ma_i += 1

        # Add any remaining from other
        if len(fill) < remaining:
            fill += other_pool[: remaining - len(fill)]

        keep += fill
        used = set(id(i) for i in keep)
        pool = [i for i in math_items if id(i) not in used]
    else:
        used = set(id(i) for i in keep)
        pool = [i for i in math_items if id(i) not in used]

    return keep, pool


def renumber(items, section_name="mathematics"):
    """Renumber items 1..N and set section to section_name."""
    for i, item in enumerate(items, 1):
        item["section"] = section_name
        item["question_number"] = i
    return items


def write_drill_yaml(items, path):
    """Write a flat-list drill YAML."""
    # Strip fields not used by import_drill
    clean = []
    for item in items:
        entry = {
            "section": item.get("section", "mathematics"),
            "stage": item.get("stage", "routing"),
            "question_number": item["question_number"],
            "question_type": "multiple_choice",
            "skill": item.get("skill", ""),
            "difficulty": item.get("difficulty", "medium"),
            "topic": item.get("topic", ""),
            "passage_group_id": "",
            "passage_title": "",
            "passage_text": "",
            "question_text": item.get("question_text", ""),
            "choice_a": item.get("choice_a", ""),
            "choice_b": item.get("choice_b", ""),
            "choice_c": item.get("choice_c", ""),
            "choice_d": item.get("choice_d", ""),
            "choice_e": item.get("choice_e", ""),
            "correct_answer": item.get("correct_answer", ""),
            "explanation": item.get("explanation", ""),
        }
        dt = item.get("distractor_types")
        if dt and isinstance(dt, dict):
            entry["distractor_types"] = dt
        clean.append(entry)

    with open(path, "w", encoding="utf-8") as f:
        yaml.dump(clean, f, default_flow_style=False, allow_unicode=True, sort_keys=False, width=120)
    print(f"  Wrote {len(clean)} questions → {path}")


# ── T1 (dict format with passages + items) ──────────────────────────

def process_t1():
    path = BASE / "T1_complete.yaml"
    print(f"\n=== Processing {path.name} ===")

    with open(path, encoding="utf-8") as f:
        data = yaml.safe_load(f)

    items = data.get("items", [])
    math_items = [i for i in items if i.get("section") in MATH_SECTIONS]
    non_math = [i for i in items if i.get("section") not in MATH_SECTIONS]

    print(f"  Total items: {len(items)}, math: {len(math_items)}, non-math: {len(non_math)}")

    keep, practice = select_questions(math_items)
    print(f"  Keep: {len(keep)}, Practice: {len(practice)}")
    print(f"  Hard in keep: {sum(1 for i in keep if (i.get('difficulty') or '').lower() == 'hard')}")
    print(f"  Visual in keep: {sum(1 for i in keep if has_visual(i))}")

    keep = renumber(keep, "mathematics")
    practice = renumber(practice, "mathematics")

    # Rebuild items: non-math + kept math
    data["items"] = non_math + keep

    # Update form header
    form = data.get("form", {})
    form.pop("quantitative_reasoning", None)
    form.pop("mathematics_achievement", None)
    form["mathematics"] = {"items": 30, "choices": 4}
    rc_items = form.get("reading_comprehension", {}).get("items", 50)
    writing_items = form.get("writing_assignment", {}).get("items", 1)
    form["total_items"] = rc_items + 30 + writing_items
    data["form"] = form

    # Update skill_totals if present
    st = data.get("skill_totals", {})
    st.pop("quantitative_reasoning", None)
    st.pop("math_achievement", None)
    # Rebuild math skill totals from kept items
    math_skills = {}
    for item in keep:
        skill = item.get("skill", "unknown")
        math_skills[skill] = math_skills.get(skill, 0) + 1
    st["mathematics"] = math_skills
    data["skill_totals"] = st

    # Update answer_keys if present
    ak = data.get("answer_keys", {})
    ak.pop("quantitative_reasoning", None)
    ak.pop("math_achievement", None)
    math_answers = {}
    for item in keep:
        ans = (item.get("correct_answer") or "").upper()
        math_answers[ans] = math_answers.get(ans, 0) + 1
    ak["mathematics"] = math_answers
    data["answer_keys"] = ak

    with open(path, "w", encoding="utf-8") as f:
        yaml.dump(data, f, default_flow_style=False, allow_unicode=True, sort_keys=False, width=120)
    print(f"  Wrote trimmed test → {path}")

    write_drill_yaml(practice, DRILLS / "T1_math_practice.yaml")


# ── Benchmark tests (flat list format) ──────────────────────────────

def process_benchmark(filename, drill_name):
    path = BASE / filename
    print(f"\n=== Processing {path.name} ===")

    with open(path, encoding="utf-8") as f:
        rows = yaml.safe_load(f)

    math_items = [r for r in rows if r.get("section") in MATH_SECTIONS]
    non_math = [r for r in rows if r.get("section") not in MATH_SECTIONS]

    print(f"  Total rows: {len(rows)}, math: {len(math_items)}, non-math: {len(non_math)}")

    keep, practice = select_questions(math_items)
    print(f"  Keep: {len(keep)}, Practice: {len(practice)}")
    print(f"  Hard in keep: {sum(1 for i in keep if (i.get('difficulty') or '').lower() == 'hard')}")
    print(f"  Visual in keep: {sum(1 for i in keep if has_visual(i))}")

    keep = renumber(keep, "mathematics")
    practice = renumber(practice, "mathematics")

    # Write back: non-math + kept math
    output = non_math + keep
    with open(path, "w", encoding="utf-8") as f:
        yaml.dump(output, f, default_flow_style=False, allow_unicode=True, sort_keys=False, width=120)
    print(f"  Wrote trimmed test → {path}")

    write_drill_yaml(practice, DRILLS / drill_name)


if __name__ == "__main__":
    process_t1()
    process_benchmark("benchmark_test_1.yaml", "BM1_math_practice.yaml")
    process_benchmark("benchmark_test_2.yaml", "BM2_math_practice.yaml")
    print("\nDone! Review the output files before re-importing.")
