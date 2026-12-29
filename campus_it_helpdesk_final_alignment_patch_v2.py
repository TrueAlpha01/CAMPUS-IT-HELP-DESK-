#!/usr/bin/env python3
"""Final alignment patch for the Campus IT Helpdesk project.

Run from ~/campus-it-helpdesk inside the activated rasa-env:
    python campus_it_helpdesk_final_alignment_patch.py

Backs up every modified file, fixes the audit's quick-reply assertion,
adds targeted AV-intake examples, gives issue resolution its own response,
adds an end-to-end regression test for the user's exact AV wording, then
runs the existing full audit/repair script once.
"""
from __future__ import annotations

import json
import re
import shutil
import subprocess
import sys
from datetime import datetime
from pathlib import Path

import yaml

ROOT = Path.cwd().resolve()
STAMP = datetime.now().strftime("%Y%m%d-%H%M%S")
BACKUP_DIR = ROOT / "backups" / f"final-alignment-patch-{STAMP}"
BACKUP_DIR.mkdir(parents=True, exist_ok=True)

REQUIRED = [
    ROOT / "data" / "nlu.yml",
    ROOT / "tests" / "nlu_test.yml",
    ROOT / "domain.yml",
    ROOT / "data" / "rules.yml",
    ROOT / "data" / "stories.yml",
    ROOT / "tests" / "test_stories.yml",
    ROOT / "campus_it_helpdesk_full_audit_repair.py",
]
missing = [p for p in REQUIRED if not p.exists()]
if missing:
    raise SystemExit("Run this from ~/campus-it-helpdesk. Missing: " + ", ".join(str(p) for p in missing))


def backup(path: Path) -> None:
    dst = BACKUP_DIR / path.relative_to(ROOT)
    dst.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(path, dst)


def norm_example(value: str) -> str:
    value = re.sub(r"\[([^\]]+)\]\([^)]+\)", r"\1", value)
    return " ".join(value.casefold().split())


def examples_from(block: str) -> set[str]:
    return {
        norm_example(line.strip()[2:].strip())
        for line in block.splitlines()
        if line.strip().startswith("- ")
    }

# ---------------------------------------------------------------------
# 1. Add targeted AV service-intake utterances, never duplicating held-out data.
# ---------------------------------------------------------------------
nlu_path = ROOT / "data" / "nlu.yml"
test_path = ROOT / "tests" / "nlu_test.yml"
nlu = yaml.safe_load(nlu_path.read_text(encoding="utf-8"))
test_nlu = yaml.safe_load(test_path.read_text(encoding="utf-8"))

intent_map = {
    item.get("intent"): item
    for item in nlu.get("nlu", [])
    if isinstance(item, dict) and item.get("intent")
}
if "av_issue" not in intent_map:
    raise SystemExit("av_issue intent missing from data/nlu.yml")

heldout = set()
for item in test_nlu.get("nlu", []):
    if isinstance(item, dict):
        heldout.update(examples_from(item.get("examples", "")))

av_candidates = [
    "I have an audio or video issue",
    "I am having an audio or video problem",
    "I need help with an audio or video problem",
    "My audio or video is not working",
    "I have a problem with meeting audio or video",
    "Something is wrong with the classroom audio or video",
    "Audio or video is not working during my lecture",
    "Can you help with a sound or camera problem",
]

av_block = intent_map["av_issue"]
av_existing = examples_from(av_block.get("examples", ""))
av_additions = []
for example in av_candidates:
    key = norm_example(example)
    if key in av_existing or key in heldout:
        continue
    av_additions.append(example)
    av_existing.add(key)

if av_additions:
    backup(nlu_path)
    av_block["examples"] = av_block.get("examples", "").rstrip() + "\n" + "\n".join(f"- {x}" for x in av_additions) + "\n"

# Make common acknowledgements less likely to be interpreted as feedback.
affirm_additions = []
if "affirm" in intent_map:
    affirm_block = intent_map["affirm"]
    affirm_existing = examples_from(affirm_block.get("examples", ""))
    for example in ["ok", "okay", "alright"]:
        key = norm_example(example)
        if key not in affirm_existing and key not in heldout:
            affirm_additions.append(example)
            affirm_existing.add(key)
    if affirm_additions:
        if nlu_path not in [ROOT / p for p in []]:
            pass
        if not any(p == nlu_path for p in BACKUP_DIR.rglob("nlu.yml")):
            backup(nlu_path)
        affirm_block["examples"] = affirm_block.get("examples", "").rstrip() + "\n" + "\n".join(f"- {x}" for x in affirm_additions) + "\n"

if av_additions or affirm_additions:
    nlu_path.write_text(
        yaml.safe_dump(nlu, sort_keys=False, allow_unicode=True, width=1000),
        encoding="utf-8",
    )

# Ensure held-out examples remain disjoint after the update.
train_examples = set()
for item in nlu.get("nlu", []):
    if isinstance(item, dict):
        train_examples.update(examples_from(item.get("examples", "")))
overlap = train_examples.intersection(heldout)
if overlap:
    raise SystemExit("Training/held-out overlap detected after patch: " + repr(sorted(overlap)[:10]))

# ---------------------------------------------------------------------
# 2. Give successful resolution a semantically correct response.
# ---------------------------------------------------------------------
domain_path = ROOT / "domain.yml"
domain = yaml.safe_load(domain_path.read_text(encoding="utf-8"))
responses = domain.setdefault("responses", {})

resolved_response = [{
    "text": (
        "Thank you for confirming. I'm glad the troubleshooting resolved your issue. "
        "You can choose another campus IT service or restart the conversation if you need further help."
    ),
    "buttons": [
        {"title": "Wi-Fi and network", "payload": "/wifi_issue"},
        {"title": "Learning platform", "payload": "/lms_issue"},
        {"title": "Audio and video", "payload": "/av_issue"},
        {"title": "Restart conversation", "payload": "/restart"},
    ],
}]

if responses.get("utter_issue_resolved") != resolved_response:
    backup(domain_path)
    responses["utter_issue_resolved"] = resolved_response
    domain_path.write_text(
        yaml.safe_dump(domain, sort_keys=False, allow_unicode=True, width=1000),
        encoding="utf-8",
    )

rules_path = ROOT / "data" / "rules.yml"
rules_doc = yaml.safe_load(rules_path.read_text(encoding="utf-8"))
resolution_rules = [
    rule for rule in rules_doc.get("rules", [])
    if rule.get("rule") == "Handle successful issue resolution"
]
if len(resolution_rules) != 1:
    raise SystemExit(f"Expected one successful-resolution rule; found {len(resolution_rules)}")
backup(rules_path)
resolution_rules[0]["steps"] = [
    {"intent": "issue_resolved"},
    {"action": "utter_issue_resolved"},
]
rules_path.write_text(
    yaml.safe_dump(rules_doc, sort_keys=False, allow_unicode=True, width=1000),
    encoding="utf-8",
)

# Align training and held-out dialogue stories with the corrected resolution reply.
for story_path in (ROOT / "data" / "stories.yml", ROOT / "tests" / "test_stories.yml"):
    story_doc = yaml.safe_load(story_path.read_text(encoding="utf-8"))
    root_key = "stories" if "stories" in story_doc else "stories"
    stories = story_doc.get(root_key, [])
    story_changed = False
    for story in stories:
        steps = story.get("steps", [])
        resolution_context = any(
            step.get("action") == "utter_ask_resolution"
            for step in steps
        )
        if not resolution_context:
            continue
        for index, step in enumerate(steps[:-1]):
            is_resolution_reply = (
                step.get("intent") in ("issue_resolved", "affirm")
            )
            if is_resolution_reply and steps[index + 1].get("action") == "utter_feedback":
                steps[index + 1]["action"] = "utter_issue_resolved"
                story_changed = True
    if story_changed:
        backup(story_path)
        story_path.write_text(
            yaml.safe_dump(story_doc, sort_keys=False, allow_unicode=True, width=1000),
            encoding="utf-8",
        )

# ---------------------------------------------------------------------
# 3. Fix audit helper: quick-reply labels live in buttons[], not text.
# ---------------------------------------------------------------------
audit_path = ROOT / "campus_it_helpdesk_full_audit_repair.py"
audit_src = audit_path.read_text(encoding="utf-8")
old_helper = '''def response_text(items: list[dict]) -> str:
    return "\\n".join(str(x.get("text", "")) for x in items)
'''
new_helper = '''def response_text(items: list[dict]) -> str:
    """Flatten bot text and quick-reply labels for dialogue assertions."""
    parts = []
    for item in items:
        if item.get("text"):
            parts.append(str(item["text"]))
        for button in item.get("buttons", []) or []:
            if button.get("title"):
                parts.append(str(button["title"]))
    return "\\n".join(parts)
'''
if old_helper in audit_src:
    backup(audit_path)
    audit_src = audit_src.replace(old_helper, new_helper, 1)
elif new_helper in audit_src:
    print("Audit response_text helper already includes button titles.")
else:
    raise SystemExit("Could not safely locate response_text() in the full audit script")

# Add a regression test for the exact generic AV wording reported in the browser.
marker = "# Regression: generic AV category wording must enter the AV intake route."
if marker not in audit_src:
    # The current audit file may phrase its AV full-resolution case differently.
    # Find the AV case by its test name rather than matching its exact wording.
    av_case_matches = list(re.finditer(
        r'^full_resolution_case\(\s*["\']AV[^\n]*\)\s*$',
        audit_src,
        flags=re.MULTILINE,
    ))
    if len(av_case_matches) != 1:
        raise SystemExit(
            "Could not uniquely locate an AV full-resolution test case. "
            f"Found {len(av_case_matches)} matching lines; no audit-script changes were written."
        )
    anchor_match = av_case_matches[0]
    anchor = anchor_match.group(0) + "\n"
    av_test = '''

# Regression: generic AV category wording must enter the AV intake route.
try:
    av_phrase = "I have an audio or video issue"
    av_parse = api_post("/model/parse", {"text": av_phrase})
    av_intent = (av_parse.get("intent") or {}).get("name")
    av_confidence = (av_parse.get("intent") or {}).get("confidence")
    av_sender = f"repair-generic-av-{uuid.uuid4().hex[:8]}"
    av_first = send(av_sender, av_phrase)
    av_slots = get_tracker(av_sender).get("slots", {})
    av_text = response_text(av_first)
    av_pass = (
        av_intent == "av_issue"
        and av_slots.get("service") == "av"
        and "Windows laptop" in av_text
        and "iPhone" in av_text
    )
    record_case(
        "Generic audio/video issue enters AV intake",
        av_pass,
        f"intent={av_intent}; confidence={av_confidence}; service={av_slots.get('service')}; device_options_present={'Windows laptop' in av_text and 'iPhone' in av_text}"
    )
except Exception as exc:
    record_case("Generic audio/video issue enters AV intake", False, f"Exception: {type(exc).__name__}: {exc}")
'''
    insert_at = anchor_match.end()
    audit_src = audit_src[:insert_at] + "\n" + av_test.lstrip("\n") + audit_src[insert_at:]

backup(audit_path)
audit_path.write_text(audit_src, encoding="utf-8")

# ---------------------------------------------------------------------
# 4. Validate patch and invoke the consolidated audit once.
# ---------------------------------------------------------------------
for path in (domain_path, rules_path, nlu_path):
    yaml.safe_load(path.read_text(encoding="utf-8"))

print("\nFINAL ALIGNMENT PATCH APPLIED")
print("AV training examples added:", len(av_additions), av_additions)
print("Affirmation examples added:", len(affirm_additions), affirm_additions)
print("Held-out overlap:", len(overlap))
print("Resolution response: utter_issue_resolved; stories aligned")
print("Audit quick-reply assertions: text + button labels")
print("Added exact AV-intake regression test")
print("Backups:", BACKUP_DIR.relative_to(ROOT))

# Let the single consolidated audit perform data validation, training,
# NLU/core evaluation, service restart, REST tests and report generation.
cmd = [sys.executable, str(audit_path)]
print("\nRUNNING THE COMPLETE PROJECT AUDIT ONCE...", flush=True)
proc = subprocess.run(cmd, cwd=ROOT, check=False)
raise SystemExit(proc.returncode)
