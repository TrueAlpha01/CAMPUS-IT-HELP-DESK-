#!/usr/bin/env python3
"""One-run audit and repair for the Campus IT Helpdesk Rasa project.

Run from the project root inside the project's activated rasa-env:
    python campus_it_helpdesk_full_audit_repair.py

The script backs up edited files, repairs known cross-file alignment issues,
expands only generic device-neutral KB coverage, validates, trains, evaluates,
restarts the three local services, runs REST journey tests and writes an audit.
"""
from __future__ import annotations

import json
import os
import re
import shutil
import statistics
import subprocess
import sys
import time
import urllib.error
import urllib.request
import uuid
from collections import Counter
from datetime import datetime
from pathlib import Path
from typing import Any

import yaml

ROOT = Path.cwd().resolve()
STAMP = datetime.now().strftime("%Y%m%d-%H%M%S")
BACKUP_DIR = ROOT / "backups" / f"full-project-repair-{STAMP}"
RESULTS_DIR = ROOT / "results" / f"full-project-audit-{STAMP}"
REPORTS_DIR = ROOT / "reports"
REPORTS_DIR.mkdir(exist_ok=True)
RESULTS_DIR.mkdir(parents=True, exist_ok=True)
BACKUP_DIR.mkdir(parents=True, exist_ok=True)

REQUIRED = [
    ROOT / "config.yml",
    ROOT / "domain.yml",
    ROOT / "actions" / "actions.py",
    ROOT / "data" / "rules.yml",
    ROOT / "data" / "stories.yml",
    ROOT / "data" / "nlu.yml",
    ROOT / "data" / "knowledge_base.json",
    ROOT / "data" / "support_tickets.json",
    ROOT / "frontend" / "index.html",
    ROOT / "frontend" / "app.js",
    ROOT / "frontend" / "style.css",
    ROOT / "tests" / "test_actions.py",
    ROOT / "tests" / "nlu_test.yml",
    ROOT / "tests" / "test_stories.yml",
    ROOT / "requirements.txt",
    ROOT / "endpoints.yml",
    ROOT / "README.md",
]
missing = [str(p.relative_to(ROOT)) for p in REQUIRED if not p.exists()]
if missing:
    raise SystemExit(
        "Run this script from ~/campus-it-helpdesk. Missing: " + ", ".join(missing)
    )

CHANGES: list[str] = []
WARNINGS: list[str] = []
CHECKS: dict[str, Any] = {}
E2E: list[dict[str, Any]] = []


def backup(path: Path) -> None:
    rel = path.relative_to(ROOT)
    dest = BACKUP_DIR / rel
    dest.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(path, dest)


def run_cmd(args: list[str], label: str, timeout: int = 900,
            check: bool = True) -> subprocess.CompletedProcess:
    print(f"\n===== {label} =====", flush=True)
    proc = subprocess.run(
        args, cwd=ROOT, text=True, stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT, timeout=timeout,
        env=os.environ.copy()
    )
    log = RESULTS_DIR / (re.sub(r"[^a-z0-9]+", "_", label.lower()).strip("_") + ".log")
    log.write_text(proc.stdout or "", encoding="utf-8")
    tail = (proc.stdout or "").splitlines()[-22:]
    for line in tail:
        print(line)
    print(f"Exit code: {proc.returncode}; log: {log.relative_to(ROOT)}", flush=True)
    if check and proc.returncode != 0:
        raise RuntimeError(f"{label} failed; see {log}")
    return proc


def replace_class(source: str, class_name: str, next_class: str, body: str) -> str:
    start = source.find(f"class {class_name}(Action):")
    end = source.find(f"class {next_class}(Action):", start + 1)
    if start < 0 or end < 0:
        raise RuntimeError(f"Could not locate class boundaries: {class_name}/{next_class}")
    return source[:start] + body.rstrip() + "\n\n\n" + source[end:]


# ---------------------------------------------------------------------------
# 1. Repair action routing, consent preview, and reset state.
# ---------------------------------------------------------------------------
actions_path = ROOT / "actions" / "actions.py"
actions_src = actions_path.read_text(encoding="utf-8")
original_actions = actions_src

# The Wi-Fi branch must not intercept LMS and AV clarification.
wrong_branch = 'if category in ("wifi", "lms", "av") and not symptom:'
right_branch = 'if category == "wifi" and not symptom:'
if actions_src.count(wrong_branch) == 1:
    actions_src = actions_src.replace(wrong_branch, right_branch, 1)
    CHANGES.append("Separated Wi-Fi symptom menu from LMS/AV symptom menus.")
elif actions_src.count(right_branch) >= 1:
    CHANGES.append("Wi-Fi/LMS/AV clarification branches were already separated.")
else:
    raise RuntimeError("Could not safely identify the category-specific clarification branch in actions.py")

# A recognised symptom must match the article symptom; do not return an article
# for a different fault merely because its device or title is similar.
match_anchor = '''        if not device_matches:
            continue

        score = 5 if category else 0
'''
match_replacement = '''        if not device_matches:
            continue

        if symptom and article_error != symptom:
            continue

        score = 5 if category else 0
'''
if match_anchor in actions_src:
    actions_src = actions_src.replace(match_anchor, match_replacement, 1)
    CHANGES.append("Enforced exact symptom matching to prevent cross-fault KB retrieval.")
elif match_replacement in actions_src:
    CHANGES.append("Exact symptom matching was already enabled in the KB matcher.")
else:
    raise RuntimeError("Could not safely add strict symptom matching to find_best_article")

# Exact device-specific articles must outrank generic "Any device" articles.
# This prevents generic keyword/title overlap from overriding a verified device match.
score_pattern = re.compile(
    r"if normal_device and article_device == normal_device:\s*"
    r"score \+= 4\s*"
    r"elif device_is_generic:\s*"
    r"score \+= 2"
)
actions_src, score_changes = score_pattern.subn(
    "if normal_device and article_device == normal_device:\n            score += 8\n        elif device_is_generic:\n            score += 1",
    actions_src,
    count=1,
)
if score_changes:
    CHANGES.append("Prioritised exact device-specific KB records over generic fallback records.")
elif "score += 8" not in actions_src:
    raise RuntimeError("Could not safely align device-specific KB ranking")

# The clarification slot must remain pending for all three services after the device prompt.
wrong_pending = 'category == "wifi" and not symptom'
right_pending = 'category in ("wifi", "lms", "av") and not symptom'
if wrong_pending in actions_src:
    actions_src = actions_src.replace(wrong_pending, right_pending, 1)
if right_pending not in actions_src:
    raise RuntimeError("clarification_pending does not cover Wi-Fi, LMS and AV")

# Make the clarification prompt category-neutral. The button menus themselves remain category-specific.
actions_src = actions_src.replace(
    "the correct Wi-Fi troubleshooting guide.",
    "the correct troubleshooting guide.",
    1
)

# Ensure a service-specific LMS/AV menu exists after the Wi-Fi menu.
lms_av_branch = 'elif category in ("lms", "av") and not symptom:'
if lms_av_branch not in actions_src:
    generic_no_match = '            elif category in ("wifi", "lms", "av"):\n'
    if generic_no_match not in actions_src:
        raise RuntimeError("Cannot safely insert the LMS/AV clarification branch")
    lms_av_code = """            elif category in ("lms", "av") and not symptom:
                options = {
                    "lms": [
                        ("Unable to log in or access the platform", "access failure"),
                        ("Course page or materials will not load", "page loading failure"),
                        ("The platform keeps returning to login", "login loop"),
                        ("Unable to upload an assignment", "upload failure"),
                    ],
                    "av": [
                        ("Microphone is not working", "microphone failure"),
                        ("Camera is not detected", "camera not detected"),
                        ("No sound in the meeting", "no audio"),
                        ("Projector is not displaying", "projector display failure"),
                    ],
                }[category]
                dispatcher.utter_message(
                    text=(
                        "I need one more detail to find the correct guide. "
                        "Which symptom best describes your problem? "
                        "Do not share passwords or authentication codes."
                    ),
                    buttons=[
                        {"title": title, "payload": f'/inform{{"error_type":"{value}"}}'}
                        for title, value in options
                    ],
                )
"""
    actions_src = actions_src.replace(generic_no_match, lms_av_code + generic_no_match, 1)
    CHANGES.append("Restored missing LMS/AV-specific symptom menus.")
if actions_src.find(right_branch) > actions_src.find(lms_av_branch):
    raise RuntimeError("LMS/AV symptom branch is ordered before the Wi-Fi branch")

# Ensure the new-issue action clears the prior journey instead of retaining old slots.
cap_start = actions_src.find("class ActionCaptureOriginalIssue(Action):")
cap_end = actions_src.find("class ActionSearchKnowledgeBase(Action):", cap_start + 1)
if cap_start < 0 or cap_end < 0:
    raise RuntimeError("ActionCaptureOriginalIssue class not found")
cap_block = actions_src[cap_start:cap_end]
required_reset_slots = [
    'SlotSet("service", category)',
    'SlotSet("device", None)',
    'SlotSet("error_type", None)',
    'SlotSet("kb_found", False)',
    'SlotSet("clarification_pending", False)',
    'SlotSet("ticket_consent_pending", False)',
]
if not all(x in cap_block for x in required_reset_slots):
    raise RuntimeError(
        "ActionCaptureOriginalIssue does not clear the previous service/device/symptom/ticket context; "
        "refusing to replace it blindly."
    )

# Replace the ticket-consent action with a reviewable summary before the yes/no choice.
consent_body = '''class ActionAskTicketConsent(Action):
    """Show a reviewable support summary and obtain consent before storage."""

    def name(self):
        return "action_ask_ticket_consent"

    def run(self, dispatcher, tracker, domain):
        issue = redact_sensitive_text(get_original_issue(tracker) or "Campus IT issue")
        service = redact_sensitive_text(tracker.get_slot("service") or "Not specified")
        device = redact_sensitive_text(tracker.get_slot("device") or "Not specified")
        symptom = redact_sensitive_text(tracker.get_slot("error_type") or "Not specified")
        guide = redact_sensitive_text(tracker.get_slot("kb_title") or "No verified guide")
        attempted_steps = tracker.get_slot("attempted_steps") or []
        safe_steps = [
            redact_sensitive_text(step)
            for step in attempted_steps
            if isinstance(step, str)
        ]

        lines = [
            "SUPPORT SUMMARY — PLEASE REVIEW BEFORE CONSENT",
            f"Issue: {issue}",
            f"Category: {service}",
            f"Device: {device}",
            f"Symptom: {symptom}",
            f"Knowledge-base guide: {guide}",
            "Steps attempted:",
        ]
        if safe_steps:
            lines.extend(f"- {step}" for step in safe_steps)
        else:
            lines.append("- No troubleshooting steps recorded")
        lines.extend([
            "Outcome: Unresolved — simulated support handover requested",
            "Privacy: Only this summary will be stored locally. No real IT staff will be notified.",
        ])
        dispatcher.utter_message(text="\\n".join(lines))
        dispatcher.utter_message(
            text=(
                "Do you consent to creating this simulated local support record? "
                "Please reply yes or no using the buttons below. No record will be created unless you agree."
            ),
            buttons=[
                {"title": "Yes, create this simulated record", "payload": "/affirm"},
                {"title": "No, do not create a record", "payload": "/deny"},
            ],
        )
        return [
            SlotSet("ticket_consent_pending", True),
            SlotSet("ticket_consent", False),
        ]
'''
actions_src = replace_class(
    actions_src, "ActionAskTicketConsent", "ActionDeclineSupportTicket", consent_body
)

# Store symptom and a compact reviewable summary alongside the consented ticket fields.
if '"summary": {' not in actions_src:
    service_line = '            "service": tracker.get_slot("service"),\n'
    if actions_src.count(service_line) != 1:
        raise RuntimeError("Could not safely insert ticket summary fields")
    addition = service_line + '''            "error_type": tracker.get_slot("error_type"),
            "summary": {
                "issue": issue,
                "service": tracker.get_slot("service"),
                "device": device,
                "symptom": redact_sensitive_text(tracker.get_slot("error_type") or ""),
                "article": redact_sensitive_text(tracker.get_slot("kb_title") or ""),
                "steps_attempted": safe_steps,
                "outcome": "Unresolved - simulated handover requested",
            },
'''
    actions_src = actions_src.replace(service_line, addition, 1)

# Custom reset also clears the clarification state.
reset_start = actions_src.find("class ActionResetConversation(Action):")
if reset_start >= 0:
    reset_block = actions_src[reset_start:]
    if 'SlotSet("clarification_pending", False)' not in reset_block:
        marker = '            SlotSet("kb_found", False),\n'
        if marker not in reset_block:
            raise RuntimeError("Cannot add clarification reset to ActionResetConversation")
        reset_block = reset_block.replace(
            marker, marker + '            SlotSet("clarification_pending", False),\n', 1
        )
        actions_src = actions_src[:reset_start] + reset_block


# Permanent final guard: Wi-Fi must not intercept LMS or AV menus.
_guard_start = actions_src.find("class ActionSearchKnowledgeBase(Action):")
_guard_end = actions_src.find("class ActionRunNextStep(Action):", _guard_start + 1)

if _guard_start < 0 or _guard_end < 0:
    raise RuntimeError("Final routing guard could not locate the action class.")

_guard_block = actions_src[_guard_start:_guard_end]
_guard_wrong = 'if category in ("wifi", "lms", "av") and not symptom:'
_guard_right = 'if category == "wifi" and not symptom:'
_guard_lms = 'elif category in ("lms", "av") and not symptom:'

if _guard_wrong in _guard_block:
    _guard_block = _guard_block.replace(_guard_wrong, _guard_right, 1)

if _guard_block.count(_guard_right) != 1 or _guard_lms not in _guard_block:
    raise RuntimeError("Final LMS routing safeguard failed.")

if _guard_block.find(_guard_right) > _guard_block.find(_guard_lms):
    raise RuntimeError("Final LMS/AV branch order is invalid.")

actions_src = (
    actions_src[:_guard_start]
    + _guard_block
    + actions_src[_guard_end:]
)

if actions_src != original_actions:
    backup(actions_path)
    actions_path.write_text(actions_src, encoding="utf-8")
    CHANGES.append("Updated action-side ticket preview, ticket summary storage and reset state.")
else:
    CHANGES.append("Action file required no additional edits beyond verified alignment.")


# ---------------------------------------------------------------------------
# 2. Complete device-neutral knowledge-base coverage without replacing records.
# ---------------------------------------------------------------------------
kb_path = ROOT / "data" / "knowledge_base.json"
kb = json.loads(kb_path.read_text(encoding="utf-8"))
if not isinstance(kb, list):
    raise RuntimeError("knowledge_base.json must contain a list")

new_articles = [
    {
        "id": "WIFI011", "title": "Any device connected to campus Wi-Fi but without internet",
        "category": "wifi", "device": "Any", "error_type": "no internet",
        "keywords": ["wifi", "internet", "connected", "offline", "mobile"],
        "steps": [
            "Open a second, unrelated website to check whether the problem affects all internet access.",
            "Disconnect from the campus Wi-Fi network and reconnect using the device's normal authorised sign-in process.",
            "Turn Wi-Fi off and back on, then retry the same website.",
            "If other devices in the same area have the same problem, note the location and report it to the campus IT helpdesk."
        ],
        "source": "Northbridge University IT Helpdesk - General Connectivity Guide (fictional demonstration data)",
        "last_reviewed": "2026-12-28", "status": "active"
    },
    {
        "id": "WIFI012", "title": "Any device repeatedly disconnects from campus Wi-Fi",
        "category": "wifi", "device": "Any", "error_type": "frequent disconnection",
        "keywords": ["wifi", "disconnect", "dropping", "unstable", "wireless"],
        "steps": [
            "Check whether the device is in an area with a stable campus Wi-Fi signal.",
            "Turn Wi-Fi off and back on, then reconnect to the campus network.",
            "If the network is saved, remove that saved network and reconnect through the normal authorised sign-in process.",
            "If disconnections continue, note the approximate location and frequency so campus IT can investigate."
        ],
        "source": "Northbridge University IT Helpdesk - General Wi-Fi Stability Guide (fictional demonstration data)",
        "last_reviewed": "2026-12-28", "status": "active"
    },
    {
        "id": "WIFI013", "title": "Any device reports campus Wi-Fi authentication failure",
        "category": "wifi", "device": "Any", "error_type": "authentication failure",
        "keywords": ["wifi", "authentication", "credentials", "login", "password"],
        "steps": [
            "Confirm that the selected network is the official campus Wi-Fi network.",
            "Use the authorised campus account only in the device's normal network sign-in prompt; never enter credentials in this chat.",
            "Remove the saved campus network and reconnect through the normal sign-in process.",
            "If authentication is still rejected, contact the campus IT helpdesk. Do not share passwords or authentication codes."
        ],
        "source": "Northbridge University IT Helpdesk - General Wi-Fi Authentication Guide (fictional demonstration data)",
        "last_reviewed": "2026-12-28", "status": "active"
    },
    {
        "id": "LMS011", "title": "Any device cannot load the learning platform or course page",
        "category": "lms", "device": "Any", "error_type": "page loading failure",
        "keywords": ["lms", "learning platform", "course", "page", "loading", "browser"],
        "steps": [
            "Open another website to check that the device has a working internet connection.",
            "Reload the official university learning-platform page.",
            "Close and reopen the browser, then sign in through the official university portal.",
            "Try a supported alternate browser or private window. If the issue remains, record the visible error without sharing account credentials."
        ],
        "source": "Northbridge University IT Helpdesk - General LMS Loading Guide (fictional demonstration data)",
        "last_reviewed": "2026-12-28", "status": "active"
    },
    {
        "id": "LMS012", "title": "Any device returns repeatedly to the learning-platform login page",
        "category": "lms", "device": "Any", "error_type": "login loop",
        "keywords": ["lms", "login", "loop", "session", "redirect", "sign in"],
        "steps": [
            "Close duplicate learning-platform tabs and keep one browser tab open.",
            "Open the official learning-platform address and sign in through the university's normal authentication page.",
            "Try a private browsing window to check whether the current browser session is causing the loop.",
            "If the loop continues, clear site-specific browser data for the university platform and try again. Never share passwords or codes."
        ],
        "source": "Northbridge University IT Helpdesk - General LMS Session Guide (fictional demonstration data)",
        "last_reviewed": "2026-12-28", "status": "active"
    },
    {
        "id": "LMS013", "title": "Any device cannot upload an assignment to the learning platform",
        "category": "lms", "device": "Any", "error_type": "upload failure",
        "keywords": ["lms", "assignment", "upload", "submission", "file"],
        "steps": [
            "Check that the assignment submission link is available and note the displayed deadline.",
            "Check the displayed file type and file-size requirements before retrying.",
            "Use a stable internet connection and retry the upload once; avoid repeatedly submitting the same file while a request is processing.",
            "Wait for a submission receipt or confirmation. If none appears, save the visible error message and contact the course support team."
        ],
        "source": "Northbridge University IT Helpdesk - General Assignment Upload Guide (fictional demonstration data)",
        "last_reviewed": "2026-12-28", "status": "active"
    },
    {
        "id": "LMS014", "title": "Any device displays a blank learning-platform page",
        "category": "lms", "device": "Any", "error_type": "blank page",
        "keywords": ["lms", "blank", "white screen", "empty page", "browser"],
        "steps": [
            "Refresh the official learning-platform page once and check whether the content appears.",
            "Close and reopen the browser, then sign in through the official university portal.",
            "Try a supported private browsing window or another supported browser.",
            "If the page remains blank, note the browser and device type and contact campus IT without sharing credentials."
        ],
        "source": "Northbridge University IT Helpdesk - General LMS Display Guide (fictional demonstration data)",
        "last_reviewed": "2026-12-28", "status": "active"
    },
    {
        "id": "AV011", "title": "Any device has no audio during an online meeting",
        "category": "av", "device": "Any", "error_type": "no audio",
        "keywords": ["audio", "sound", "speaker", "meeting", "headset", "output"],
        "steps": [
            "Check the device's volume and confirm that mute is switched off.",
            "Check the selected sound-output device in the operating system's sound settings.",
            "Check the speaker or headset selected inside the meeting application.",
            "Leave and rejoin the meeting to test audio again. If it remains unavailable, note the meeting application and selected output device."
        ],
        "source": "Northbridge University IT Helpdesk - General Meeting Audio Guide (fictional demonstration data)",
        "last_reviewed": "2026-12-28", "status": "active"
    },
]

# Older project snapshots may predate the explicit status field. Treat records
# with valid content as active rather than silently excluding them.
status_defaults = 0
for record in kb:
    if not record.get("status") and record.get("steps") and record.get("source"):
        record["status"] = "active"
        status_defaults += 1
if status_defaults:
    backup(kb_path)
    CHANGES.append(f"Normalised {status_defaults} legacy KB records to explicit active status.")

existing_ids = [str(x.get("id", "")) for x in kb]
if len(existing_ids) != len(set(existing_ids)):
    raise RuntimeError("Existing knowledge base contains duplicate IDs; refusing to append")
added_ids = []
for article in new_articles:
    if article["id"] not in existing_ids:
        kb.append(article)
        existing_ids.append(article["id"])
        added_ids.append(article["id"])

if added_ids:
    CHANGES.append(f"Added {len(added_ids)} generic device-neutral fallback KB records: {', '.join(added_ids)}.")
else:
    CHANGES.append("All eight generic fallback KB records were already present.")

if added_ids or status_defaults:
    # Persist both newly appended articles and legacy status-field normalisation.
    backup(kb_path)
    kb_path.write_text(json.dumps(kb, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


# ---------------------------------------------------------------------------
# 3. Align domain responses, category choices, correction guidance and actions.
# ---------------------------------------------------------------------------
domain_path = ROOT / "domain.yml"
domain = yaml.safe_load(domain_path.read_text(encoding="utf-8"))
responses = domain.setdefault("responses", {})


def set_response(name: str, text: str, buttons: list[dict] | None = None) -> None:
    current = responses.get(name)
    if not isinstance(current, list) or not current:
        current = [{"text": text}]
        responses[name] = current
    if not isinstance(current[0], dict):
        current[0] = {"text": text}
    current[0]["text"] = text
    if buttons is not None:
        current[0]["buttons"] = buttons


set_response(
    "utter_ask_service",
    "Which campus IT service are you having trouble with?",
    [
        {"title": "Wi-Fi and network", "payload": "/wifi_issue"},
        {"title": "Learning platform", "payload": "/lms_issue"},
        {"title": "Audio and video", "payload": "/av_issue"},
    ],
)
set_response(
    "utter_clarify",
    "You can correct the current issue without restarting. Tell me the corrected device (Windows laptop, Mac, Android phone or iPhone) or the corrected symptom, and I will update the existing troubleshooting context.",
)
set_response(
    "utter_ask_error_type",
    "What symptom or error are you seeing? Describe what happens, but do not include passwords or authentication codes.",
)
set_response(
    "utter_ask_resolution",
    "Have the troubleshooting steps resolved the issue?",
    [
        {"title": "Yes, the issue is resolved", "payload": "/issue_resolved"},
        {"title": "No, it is still unresolved", "payload": "/issue_not_resolved"},
    ],
)

# The device payloads in domain response templates require doubled braces for Rasa interpolation.
ask_device = responses.get("utter_ask_device", [])
if ask_device and isinstance(ask_device[0], dict):
    for button in ask_device[0].get("buttons", []):
        payload = button.get("payload", "")
        if payload.startswith('/inform{"'):
            button["payload"] = payload.replace('/inform{"', '/inform{{"', 1)
            if payload.endswith('"}'):
                button["payload"] = button["payload"][:-2] + '"}}'

# Register custom reset action if it exists in actions.py.
if "class ActionResetConversation(Action):" in actions_src:
    action_list = domain.setdefault("actions", [])
    if "action_reset_conversation" not in action_list:
        action_list.append("action_reset_conversation")

backup(domain_path)
domain_path.write_text(
    yaml.safe_dump(domain, sort_keys=False, allow_unicode=True, width=1000),
    encoding="utf-8"
)
CHANGES.append("Aligned domain responses with category, device, correction and outcome quick replies.")


# ---------------------------------------------------------------------------
# 4. Align rules: exactly one start route per service and a correction route.
# ---------------------------------------------------------------------------
rules_path = ROOT / "data" / "rules.yml"
rules_doc = yaml.safe_load(rules_path.read_text(encoding="utf-8"))
rules = rules_doc.setdefault("rules", [])

# Drop only exact duplicate named rules; preserve the first definition.
seen_names = set()
clean_rules = []
for rule in rules:
    name = rule.get("rule")
    signature = json.dumps(rule, sort_keys=True, ensure_ascii=False)
    if name and name in seen_names:
        # Multiple copies of a service-start rule were created in earlier patches.
        continue
    if name:
        seen_names.add(name)
    clean_rules.append(rule)
rules_doc["rules"] = clean_rules
rules = rules_doc["rules"]


def has_rule(name: str) -> bool:
    return any(r.get("rule") == name for r in rules)

service_start = {
    "Start Wi-Fi troubleshooting": "wifi_issue",
    "Start learning-platform troubleshooting": "lms_issue",
    "Start audio video troubleshooting": "av_issue",
}
for rule_name, intent_name in service_start.items():
    if not has_rule(rule_name):
        rules.append({
            "rule": rule_name,
            "steps": [
                {"intent": intent_name},
                {"action": "utter_privacy_notice"},
                {"action": "action_capture_original_issue"},
                {"action": "utter_ask_device"},
            ],
        })

if not has_rule("Correct information without restarting"):
    rules.append({
        "rule": "Correct information without restarting",
        "steps": [
            {"intent": "correct_information"},
            {"action": "utter_clarify"},
        ],
    })

# Ensure a single clarification route handles device/symptom follow-up for all service categories.
# Keep existing service-specific continuation rules; this is the shared rule for clarification_pending=true.
if not any(
    r.get("condition") == [{"slot_was_set": [{"clarification_pending": True}]}]
    and r.get("steps", [{}])[0].get("intent") == "inform"
    for r in rules
):
    rules.append({
        "rule": "Search knowledge base after service clarification",
        "condition": [{"slot_was_set": [{"clarification_pending": True}]}],
        "steps": [
            {"intent": "inform"},
            {"action": "action_search_knowledge_base"},
        ],
    })

# Rasa 3.6 RulePolicy has a default mapping:
# intent restart -> action_restart.
# Keep the explicit rule consistent with that built-in mapping.
restart_rule = next(
    (r for r in rules if r.get("rule") == "Restart the conversation"),
    None
)

if restart_rule is None:
    rules.append({
        "rule": "Restart the conversation",
        "steps": [
            {"intent": "restart"},
            {"action": "action_restart"},
            {"action": "utter_restart"},
        ],
    })
else:
    restart_rule["steps"] = [
        {"intent": "restart"},
        {"action": "action_restart"},
        {"action": "utter_restart"},
    ]

CHANGES.append(
    "Aligned restart with Rasa's built-in action_restart mapping."
)

# Verify one start route for each service.
for rule_name in service_start:
    count = sum(1 for r in rules if r.get("rule") == rule_name)
    if count != 1:
        raise RuntimeError(f"Expected one rule {rule_name}, found {count}")

backup(rules_path)
rules_path.write_text(
    yaml.safe_dump(rules_doc, sort_keys=False, allow_unicode=True, width=1000),
    encoding="utf-8"
)
CHANGES.append("Deduplicated rules and aligned Wi-Fi/LMS/AV starts, clarification and correction routing.")


# ---------------------------------------------------------------------------
# 5. Add a visible current-issue/escalation summary panel and harden quick replies.
# ---------------------------------------------------------------------------
index_path = ROOT / "frontend" / "index.html"
index_html = index_path.read_text(encoding="utf-8")
if 'id="currentIssueSummary"' not in index_html:
    anchor = '        <main class="main-content">'
    panel = '''        <main class="main-content">

            <section class="summary-panel" aria-live="polite" aria-atomic="true">
                <h3>Current issue and support status</h3>
                <p id="currentIssueSummary">No active troubleshooting request. Select a support category to begin.</p>
            </section>
'''
    if anchor not in index_html:
        raise RuntimeError("Could not locate main-content insertion point in frontend/index.html")
    backup(index_path)
    index_html = index_html.replace(anchor, panel, 1)
    index_path.write_text(index_html, encoding="utf-8")
    CHANGES.append("Added an accessible current-issue and escalation status panel to the frontend.")

css_path = ROOT / "frontend" / "style.css"
css = css_path.read_text(encoding="utf-8")
if ".summary-panel" not in css:
    backup(css_path)
    css += '''

/* Current issue summary and simulated escalation status */
.summary-panel {
    margin: 0 0 22px;
    padding: 16px 18px;
    border: 1px solid #dbe3ee;
    border-left: 4px solid #2563eb;
    border-radius: 10px;
    background: #f8fafc;
}
.summary-panel h3 {
    margin-bottom: 7px;
    color: #12345a;
    font-size: 15px;
}
.summary-panel p {
    color: #334155;
    line-height: 1.6;
    font-size: 13px;
    white-space: pre-wrap;
    overflow-wrap: anywhere;
}
.category-card:focus-visible,
.restart-button:focus-visible,
.quick-reply-button:focus-visible,
.input-area button:focus-visible,
.input-area input:focus-visible {
    outline: 3px solid #f59e0b;
    outline-offset: 2px;
}
.quick-reply-button:disabled {
    opacity: 0.55;
    cursor: not-allowed;
}
'''
    css_path.write_text(css, encoding="utf-8")
    CHANGES.append("Added accessible styling for the current-issue summary and keyboard focus.")

js_path = ROOT / "frontend" / "app.js"
js = js_path.read_text(encoding="utf-8")
if "const RASA_TRACKER_BASE" not in js:
    marker = 'const RASA_STATUS = "http://localhost:5005/status";'
    if marker not in js:
        raise RuntimeError("Could not locate RASA_STATUS in frontend/app.js")
    backup(js_path)
    js = js.replace(
        marker,
        marker + '\nconst RASA_TRACKER_BASE = "http://localhost:5005/conversations/";',
        1,
    )

if 'document.getElementById("currentIssueSummary")' not in js:
    marker = 'const connectionStatus = document.getElementById("connectionStatus");'
    if marker not in js:
        raise RuntimeError("Could not locate connectionStatus in frontend/app.js")
    js = js.replace(
        marker,
        marker + '\nconst currentIssueSummary = document.getElementById("currentIssueSummary");',
        1,
    )

# Ensure quick replies show their human-readable labels and remain enabled after a bot response.
js = js.replace("reply.disabled = isSending;", "reply.disabled = false;")
js = js.replace("replyButton.disabled = isSending;", "replyButton.disabled = false;")
if "sendMessage(button.payload, button.title)" not in js and "sendMessage(button.payload || button.title, button.title || button.payload)" not in js:
    # Older project revisions sent only the raw payload and displayed it as the user bubble.
    js = re.sub(
        r"sendMessage\(\s*button\.payload\s*\);?",
        "sendMessage(button.payload || button.title, button.title || button.payload);",
        js,
        count=1,
    )

# Ensure sendMessage supports a separate display label and uses it for the user bubble.
sig = re.search(r"async\s+function\s+sendMessage\s*\(([^)]*)\)", js)
if not sig:
    raise RuntimeError("sendMessage() function not found in frontend/app.js")
params = sig.group(1).strip()
if "visibleMessage" not in params:
    first_param = params.split(",")[0].strip()
    if not first_param:
        raise RuntimeError("sendMessage() has no message argument")
    js = js[:sig.start(1)] + f"{first_param}, visibleMessage = {first_param}" + js[sig.end(1):]
if 'addMessage(String(visibleMessage || request), "user");' not in js:
    if 'addMessage(userMessage, "user");' in js:
        js = js.replace(
            'addMessage(userMessage, "user");',
            'addMessage(String(visibleMessage || request), "user");',
            1,
        )
    elif 'addMessage(request, "user");' in js:
        js = js.replace(
            'addMessage(request, "user");',
            'addMessage(String(visibleMessage || request), "user");',
            1,
        )

# Add a slot-driven issue/status panel refresh.
if "async function refreshCurrentIssueSummary()" not in js:
    refresh_fn = '''
async function refreshCurrentIssueSummary() {
    if (!currentIssueSummary) return;

    try {
        const response = await fetch(
            `${RASA_TRACKER_BASE}${encodeURIComponent(SENDER_ID)}/tracker`
        );
        if (!response.ok) return;

        const tracker = await response.json();
        const slots = tracker.slots || {};
        const labels = {
            wifi: "Wi-Fi and network",
            lms: "Learning platform",
            av: "Audio and video"
        };
        const lines = [];

        if (slots.service) lines.push(`Service: ${labels[slots.service] || slots.service}`);
        if (slots.device) lines.push(`Device: ${slots.device}`);
        if (slots.error_type) lines.push(`Symptom: ${slots.error_type}`);
        if (slots.kb_title) lines.push(`Verified guide: ${slots.kb_title}`);

        const steps = Array.isArray(slots.kb_steps) ? slots.kb_steps : [];
        if (slots.kb_found && steps.length) {
            const completed = Array.isArray(slots.attempted_steps) ? slots.attempted_steps.length : 0;
            lines.push(`Troubleshooting progress: ${completed} of ${steps.length} steps completed`);
        }

        if (slots.ticket_consent_pending) {
            lines.push("Escalation status: awaiting your consent. Review the support summary in the chat.");
        }
        if (slots.ticket_reference) {
            lines.push(`Escalation status: simulated record created locally (${slots.ticket_reference}); no real staff were notified.`);
        }

        currentIssueSummary.textContent = lines.length
            ? lines.join("\\n")
            : "No active troubleshooting request. Select a support category to begin.";
    } catch (error) {
        // The chat remains usable if the tracker summary endpoint is temporarily unavailable.
        console.warn("Could not refresh issue summary:", error);
    }
}
'''
    insert_at = js.find("sendButton.addEventListener")
    if insert_at < 0:
        raise RuntimeError("Could not locate sendButton listener insertion point")
    js = js[:insert_at] + refresh_fn + "\n" + js[insert_at:]

# Refresh summary after Rasa returns and once when the frontend loads.
if "await refreshCurrentIssueSummary();" not in js:
    # Place after the response rendering and before the connected status message.
    m = re.search(r"(?m)^\s*connectionStatus\.textContent\s*=\s*\n\s*[\"']Connected", js)
    if m:
        js = js[:m.start()] + "        await refreshCurrentIssueSummary();\n\n" + js[m.start():]
    else:
        # Fallback: refresh after parsing the REST response.
        marker = "const responses = await response.json();"
        if marker in js:
            js = js.replace(marker, marker + "\n\n        await refreshCurrentIssueSummary();", 1)
        else:
            raise RuntimeError("Could not place current-issue refresh in sendMessage()")
if "refreshCurrentIssueSummary();\n" not in js[js.find("checkConnection();"):]:
    js = js.replace("checkConnection();", "checkConnection();\nrefreshCurrentIssueSummary();", 1)

if js != js_path.read_text(encoding="utf-8"):
    if js_path not in []:
        # It may already have a backup from this run; backup() is safe to repeat.
        if not any(js_path.relative_to(ROOT) == p.relative_to(BACKUP_DIR) for p in BACKUP_DIR.rglob(js_path.name)):
            backup(js_path)
    js_path.write_text(js, encoding="utf-8")
    CHANGES.append("Aligned frontend quick-reply labels and added live issue/escalation summary refresh.")


# ---------------------------------------------------------------------------
# 6. Add safe local deletion utility and document it.
# ---------------------------------------------------------------------------
scripts_dir = ROOT / "scripts"
scripts_dir.mkdir(exist_ok=True)
reset_script = scripts_dir / "reset_support_records.py"
if not reset_script.exists():
    reset_script.write_text('''#!/usr/bin/env python3
"""Explicitly delete local simulated support-ticket records after confirmation."""
import json
import shutil
from pathlib import Path
from datetime import datetime

root = Path(__file__).resolve().parents[1]
tickets = root / "data" / "support_tickets.json"
tickets.parent.mkdir(parents=True, exist_ok=True)
try:
    current = json.loads(tickets.read_text(encoding="utf-8")) if tickets.exists() else []
except (OSError, json.JSONDecodeError) as exc:
    raise SystemExit(f"Cannot read local ticket store safely: {exc}")
if not isinstance(current, list):
    raise SystemExit("Ticket store is not a JSON list; no deletion performed.")
print(f"This will permanently remove {len(current)} local simulated support record(s).")
answer = input("Type DELETE to confirm: ").strip()
if answer != "DELETE":
    print("Cancelled. No records were changed.")
    raise SystemExit(0)
if tickets.exists():
    backup = tickets.with_name(
        f"support_tickets.before-delete-{datetime.now().strftime('%Y%m%d-%H%M%S')}.json"
    )
    shutil.copy2(tickets, backup)
tickets.write_text("[]\\n", encoding="utf-8")
print("Local support records deleted. A dated backup was retained.")
''', encoding="utf-8")
    CHANGES.append("Added an explicit, confirmed local support-record deletion utility.")

readme_path = ROOT / "README.md"
if readme_path.exists():
    readme = readme_path.read_text(encoding="utf-8")
    if "scripts/reset_support_records.py" not in readme:
        backup(readme_path)
        readme += '''

## Local Support-Record Deletion

Simulated tickets are stored only in `data/support_tickets.json`. To delete these local demonstration records, run `python scripts/reset_support_records.py` from the project root and type `DELETE` at the confirmation prompt. The script creates a dated backup before clearing the active JSON list. This does not contact or notify real IT staff.
'''
        readme_path.write_text(readme, encoding="utf-8")
        CHANGES.append("Documented the explicit local support-record deletion process in README.")


# Create a traceable source diagram and a clearly labelled heuristic-review worksheet.
docs_dir = ROOT / "docs"
docs_dir.mkdir(exist_ok=True)
flow_path = docs_dir / "conversation_flow.mmd"
if not flow_path.exists():
    flow_path.write_text("""flowchart TD
    A[Greeting or support request] --> B{Supported service?}
    B -->|Wi-Fi| C[Capture issue and privacy notice]
    B -->|LMS| C
    B -->|Audio / video| C
    B -->|Out of scope| Z[Safe fallback]
    C --> D[Capture or correct device]
    D --> E[Capture or clarify symptom]
    E --> F{Verified local KB match?}
    F -->|No| G[Explain cannot verify; clarify or request support]
    F -->|Yes| H[Show source-labelled guide and ordered step]
    H --> I{Step completed?}
    I -->|No / unclear| E
    I -->|Yes| J[Record step and show next step]
    J --> K{Steps remaining?}
    K -->|Yes| H
    K -->|No| L{Issue resolved?}
    L -->|Yes| M[Record positive outcome]
    L -->|No| N[Show reviewable support summary]
    N --> O{Explicit consent?}
    O -->|Yes| P[Create local simulated ticket and reference]
    O -->|No| Q[No ticket created]
    D --> R[Correction without restart]
    R --> E
    C --> S[Restart clears slots]
""", encoding="utf-8")
    CHANGES.append("Generated docs/conversation_flow.mmd for the report and diagram editor.")

heuristic_dir = ROOT / "evaluation"
heuristic_dir.mkdir(exist_ok=True)
heuristic_path = heuristic_dir / "heuristic_review_template.md"
if not heuristic_path.exists():
    heuristic_path.write_text("""# Expert Heuristic Review — Complete Before Submission

This is a blank evidence template, not a completed user study. Complete three independent persona reviews or replace with documented volunteer-user sessions. Do not report uncollected feedback as findings.

| Persona | Goal and scenario | Navigation / turns | Clarity and trust | Accessibility | Issues observed | Revision made |
|---|---|---|---|---|---|---|
| New student with a Windows laptop | Wi-Fi cannot connect; correct a device if needed | [record] | [record] | [record] | [record] | [record] |
| Returning student using a phone | LMS page does not load; use clarification | [record] | [record] | [record] | [record] | [record] |
| Lecturer / classroom user | AV fault remains unresolved; review ticket consent | [record] | [record] | [record] | [record] | [record] |

Record the date, review method, version tested, anonymised observations and resulting design revision. No real credentials or personal identifiers should be collected.
""", encoding="utf-8")
    CHANGES.append("Added an explicitly uncompleted three-persona heuristic-review evidence template.")

# ---------------------------------------------------------------------------
# 7. Static audit: all data, domain, rules, frontend IDs and KB/device matrix.
# ---------------------------------------------------------------------------

def strip_entity_markup(s: str) -> str:
    s = re.sub(r"\[([^\]]+)\]\([^)]+\)", r"\1", s)
    return " ".join(s.casefold().split())


def examples_for(path: Path) -> tuple[dict[str, int], set[str]]:
    doc = yaml.safe_load(path.read_text(encoding="utf-8"))
    counts: dict[str, int] = {}
    texts: set[str] = set()
    for item in doc.get("nlu", []):
        intent = item.get("intent")
        lines = [
            line.strip()[2:].strip()
            for line in (item.get("examples") or "").splitlines()
            if line.strip().startswith("- ")
        ]
        if intent:
            counts[intent] = counts.get(intent, 0) + len(lines)
            texts.update(strip_entity_markup(x) for x in lines)
    return counts, texts


train_counts, train_texts = examples_for(ROOT / "data" / "nlu.yml")
test_counts, test_texts = examples_for(ROOT / "tests" / "nlu_test.yml")
overlap = sorted(train_texts.intersection(test_texts))

kb = json.loads(kb_path.read_text(encoding="utf-8"))
ids = [str(a.get("id", "")) for a in kb]
category_counts = Counter(a.get("category") for a in kb)
required_fields = ["id", "title", "category", "device", "error_type", "keywords", "steps", "source", "status"]
invalid_articles = []
for a in kb:
    missing_fields = [f for f in required_fields if f not in a]
    if missing_fields or not a.get("keywords") or not a.get("steps") or not a.get("source"):
        invalid_articles.append({"id": a.get("id"), "missing": missing_fields})

# Import the actual project matcher after repairing the local JSON.
sys.path.insert(0, str(ROOT))
from actions.actions import find_best_article

matrix_cases = [
    # Wi-Fi
    ("wifi", "Windows laptop", "connection failure", "wifi_issue", "WIFI001"),
    ("wifi", "Mac", "connection failure", "wifi_issue", "WIFI002"),
    ("wifi", "Android phone", "connection failure", "wifi_issue", "WIFI003"),
    ("wifi", "iPhone", "connection failure", "wifi_issue", "WIFI004"),
    ("wifi", "Windows laptop", "no internet", "wifi_issue", "WIFI005"),
    ("wifi", "Mac", "no internet", "wifi_issue", "WIFI006"),
    ("wifi", "Android phone", "no internet", "wifi_issue", "WIFI011"),
    ("wifi", "iPhone", "no internet", "wifi_issue", "WIFI011"),
    ("wifi", "Windows laptop", "frequent disconnection", "wifi_issue", "WIFI012"),
    ("wifi", "Mac", "frequent disconnection", "wifi_issue", "WIFI012"),
    ("wifi", "Android phone", "frequent disconnection", "wifi_issue", "WIFI007"),
    ("wifi", "iPhone", "frequent disconnection", "wifi_issue", "WIFI008"),
    ("wifi", "Windows laptop", "authentication failure", "wifi_issue", "WIFI009"),
    ("wifi", "Mac", "authentication failure", "wifi_issue", "WIFI010"),
    ("wifi", "Android phone", "authentication failure", "wifi_issue", "WIFI013"),
    ("wifi", "iPhone", "authentication failure", "wifi_issue", "WIFI013"),
    # LMS
    ("lms", "Windows laptop", "access failure", "lms_issue", "LMS001"),
    ("lms", "Mac", "access failure", "lms_issue", "LMS002"),
    ("lms", "Android phone", "access failure", "lms_issue", "lms-general-login"),
    ("lms", "iPhone", "access failure", "lms_issue", "lms-general-login"),
    ("lms", "Windows laptop", "page loading failure", "lms_issue", "LMS011"),
    ("lms", "Mac", "page loading failure", "lms_issue", "LMS011"),
    ("lms", "Android phone", "page loading failure", "lms_issue", "LMS003"),
    ("lms", "iPhone", "page loading failure", "lms_issue", "LMS004"),
    ("lms", "Windows laptop", "login loop", "lms_issue", "LMS005"),
    ("lms", "Mac", "login loop", "lms_issue", "LMS006"),
    ("lms", "Android phone", "login loop", "lms_issue", "LMS012"),
    ("lms", "iPhone", "login loop", "lms_issue", "LMS012"),
    ("lms", "Windows laptop", "upload failure", "lms_issue", "LMS007"),
    ("lms", "Mac", "upload failure", "lms_issue", "LMS008"),
    ("lms", "Android phone", "upload failure", "lms_issue", "LMS013"),
    ("lms", "iPhone", "upload failure", "lms_issue", "LMS013"),
    ("lms", "Windows laptop", "blank page", "lms_issue", "LMS014"),
    ("lms", "Mac", "blank page", "lms_issue", "LMS014"),
    ("lms", "Android phone", "blank page", "lms_issue", "LMS009"),
    ("lms", "iPhone", "blank page", "lms_issue", "LMS010"),
    # AV
    ("av", "Windows laptop", "microphone failure", "av_issue", "AV001"),
    ("av", "Mac", "microphone failure", "av_issue", "AV002"),
    ("av", "Android phone", "microphone failure", "av_issue", "AV007"),
    ("av", "iPhone", "microphone failure", "av_issue", "AV008"),
    ("av", "Windows laptop", "camera not detected", "av_issue", "AV003"),
    ("av", "Mac", "camera not detected", "av_issue", "AV004"),
    ("av", "Android phone", "camera not detected", "av_issue", "AV009"),
    ("av", "iPhone", "camera not detected", "av_issue", "AV010"),
    ("av", "Windows laptop", "no audio", "av_issue", "AV005"),
    ("av", "Mac", "no audio", "av_issue", "AV006"),
    ("av", "Android phone", "no audio", "av_issue", "AV011"),
    ("av", "iPhone", "no audio", "av_issue", "AV011"),
    ("av", "Windows laptop", "projector display failure", "av_issue", "av-projector-display"),
    ("av", "Mac", "projector display failure", "av_issue", "av-projector-display"),
    ("av", "Android phone", "projector display failure", "av_issue", "av-projector-display"),
    ("av", "iPhone", "projector display failure", "av_issue", "av-projector-display"),
]

matrix_results = []
for service, device, symptom, intent, expected_id in matrix_cases:
    issue = {"wifi": "campus Wi-Fi issue", "lms": "learning platform issue", "av": "meeting audio video issue"}[service]
    article = find_best_article(service, device, symptom, issue, intent)
    actual_id = article.get("id") if article else None
    matrix_results.append({
        "service": service, "device": device, "symptom": symptom,
        "expected": expected_id, "actual": actual_id,
        "passed": actual_id == expected_id,
    })

rules_doc = yaml.safe_load(rules_path.read_text(encoding="utf-8"))
rule_names = [r.get("rule") for r in rules_doc.get("rules", [])]
duplicate_rule_names = [k for k, v in Counter(rule_names).items() if k and v > 1]
start_rule_intents = {
    r.get("steps", [{}])[0].get("intent")
    for r in rules_doc.get("rules", [])
    if r.get("steps") and r["steps"][0].get("intent") in ("wifi_issue", "lms_issue", "av_issue")
    and any(s.get("action") == "action_capture_original_issue" for s in r.get("steps", []))
}

# Response references in rules/stories must exist in domain.
utterances = set(domain.get("responses", {}).keys())
missing_responses = []
for source_path in [rules_path, ROOT / "data" / "stories.yml", ROOT / "tests" / "test_stories.yml"]:
    doc = yaml.safe_load(source_path.read_text(encoding="utf-8"))
    blocks = doc.get("rules", []) + doc.get("stories", [])
    for block in blocks:
        for step in block.get("steps", []):
            action = step.get("action")
            if action and action.startswith("utter_") and action not in utterances:
                missing_responses.append({"file": str(source_path.relative_to(ROOT)), "rule_or_story": block.get("rule") or block.get("story"), "response": action})

# Pipeline, dependency and reply-payload alignment.
config_doc = yaml.safe_load((ROOT / "config.yml").read_text(encoding="utf-8"))
pipeline_names = [item.get("name") for item in config_doc.get("pipeline", [])]
required_pipeline = {"CountVectorsFeaturizer", "DIETClassifier", "FallbackClassifier"}
CHECKS["pipeline_components"] = pipeline_names
CHECKS["missing_pipeline_components"] = sorted(required_pipeline - set(pipeline_names))
if CHECKS["missing_pipeline_components"]:
    raise RuntimeError("Required Rasa NLU pipeline components are missing")

requirements_text = (ROOT / "requirements.txt").read_text(encoding="utf-8")
for package, expected in (("rasa", "3.6.21"), ("rasa-sdk", "3.6.2")):
    match = re.search(rf"(?im)^\s*{re.escape(package)}==([^\s#]+)", requirements_text)
    CHECKS[f"{package.replace('-', '_')}_pin"] = match.group(1) if match else None
    if not match or match.group(1) != expected:
        raise RuntimeError(f"requirements.txt must pin {package}=={expected}")

intent_names = {item.get("name") for item in domain.get("intents", []) if isinstance(item, dict)} | set(domain.get("intents", []))
invalid_button_payloads = []
for response_name, variants in domain.get("responses", {}).items():
    if not isinstance(variants, list):
        continue
    for variant in variants:
        if not isinstance(variant, dict):
            continue
        for button in variant.get("buttons", []):
            payload = str(button.get("payload", ""))
            if payload.startswith("/"):
                payload_intent = payload[1:].split("{", 1)[0].split()[0]
                if payload_intent not in intent_names:
                    invalid_button_payloads.append({"response": response_name, "payload": payload})
CHECKS["invalid_domain_button_payloads"] = invalid_button_payloads
if invalid_button_payloads:
    raise RuntimeError("A domain quick-reply payload targets an undeclared intent")

# Frontend DOM ID alignment.
html = index_path.read_text(encoding="utf-8")
js_now = js_path.read_text(encoding="utf-8")
html_ids = set(re.findall(r'\bid=["\']([^"\']+)', html))
js_ids = set(re.findall(r'getElementById\(["\']([^"\']+)', js_now))
missing_dom_ids = sorted(js_ids - html_ids)

# Ticket store must remain a JSON list; never clear existing records during repair.
tickets_path = ROOT / "data" / "support_tickets.json"
tickets = json.loads(tickets_path.read_text(encoding="utf-8"))
if not isinstance(tickets, list):
    raise RuntimeError("support_tickets.json must be a JSON list")

CHECKS.update({
    "training_intent_count": len(train_counts),
    "training_examples": sum(train_counts.values()),
    "minimum_examples_per_intent": min(train_counts.values()) if train_counts else 0,
    "training_examples_per_intent": train_counts,
    "heldout_examples": sum(test_counts.values()),
    "heldout_intent_count": len(test_counts),
    "heldout_train_overlap_count": len(overlap),
    "heldout_train_overlaps": overlap[:25],
    "knowledge_base_total": len(kb),
    "knowledge_base_category_counts": dict(category_counts),
    "knowledge_base_duplicate_ids": len(ids) - len(set(ids)),
    "knowledge_base_invalid_articles": invalid_articles,
    "knowledge_base_matrix_total": len(matrix_results),
    "knowledge_base_matrix_passed": sum(1 for x in matrix_results if x["passed"]),
    "knowledge_base_matrix_failed": [x for x in matrix_results if not x["passed"]],
    "rules_duplicate_names": duplicate_rule_names,
    "service_start_intents": sorted(x for x in start_rule_intents if x),
    "missing_domain_responses": missing_responses,
    "frontend_missing_dom_ids": missing_dom_ids,
    "support_ticket_records_before_evaluation": len(tickets),
})

if len(kb) < 30 or len(set(ids)) != len(ids) or invalid_articles:
    raise RuntimeError("Knowledge-base integrity validation failed")
if category_counts.get("wifi", 0) < 1 or category_counts.get("lms", 0) < 1 or category_counts.get("av", 0) < 1:
    raise RuntimeError("Knowledge-base categories do not cover all three required services")
if len(train_counts) < 10 or min(train_counts.values()) < 12:
    raise RuntimeError("NLU training data fails the minimum intent/example requirement")
if sum(test_counts.values()) < 50:
    WARNINGS.append("Held-out NLU set has fewer than 50 examples; assignment threshold not met.")
missing_test_intents = sorted(set(train_counts) - set(test_counts))
CHECKS["heldout_missing_intents"] = missing_test_intents
if missing_test_intents:
    WARNINGS.append("Held-out NLU set does not cover these training intents: " + ", ".join(missing_test_intents))
if overlap:
    raise RuntimeError("Held-out NLU examples overlap with training examples")
if duplicate_rule_names or missing_responses or missing_dom_ids:
    raise RuntimeError("Rules/domain/frontend reference alignment validation failed")
if sorted(x for x in start_rule_intents if x) != ["av_issue", "lms_issue", "wifi_issue"]:
    raise RuntimeError(f"Service start-rule coverage incomplete: {start_rule_intents}")
if CHECKS["knowledge_base_matrix_failed"]:
    raise RuntimeError("Knowledge-base device/symptom matrix failed; see matrix output")
CHANGES.append(f"Validated {len(matrix_results)} service/device/symptom article alignments against the live matcher.")


# ---------------------------------------------------------------------------
# 8. Syntax and unit tests before training.
# ---------------------------------------------------------------------------
py_compile = run_cmd([sys.executable, "-m", "py_compile", "actions/actions.py"], "Python syntax check")
node = shutil.which("node")
if not node:
    raise RuntimeError("Node.js is not installed or not on PATH")
run_cmd([node, "--check", "frontend/app.js"], "Frontend JavaScript syntax check")
unit_proc = run_cmd([sys.executable, "-m", "pytest", "-q", "tests/test_actions.py"], "Action unit tests", timeout=300)
unit_match = re.search(r"(\d+)\s+passed", unit_proc.stdout or "")
CHECKS["action_unit_tests_passed"] = int(unit_match.group(1)) if unit_match else None
run_cmd([shutil.which("rasa") or "rasa", "data", "validate"], "Rasa data validation", timeout=300)


# ---------------------------------------------------------------------------
# 9. Train a complete Rasa model and run held-out evaluation.
# ---------------------------------------------------------------------------
rasa_bin = shutil.which("rasa")
if not rasa_bin:
    raise RuntimeError("rasa executable not found; activate rasa-env first")

models = sorted(
    [p for p in (ROOT / "models").glob("*.tar.gz") if not p.name.startswith("nlu-")],
    key=lambda p: p.stat().st_mtime,
    reverse=True,
)

training_inputs = [ROOT / "config.yml", ROOT / "domain.yml"]
training_inputs.extend(
    p for p in (ROOT / "data").rglob("*")
    if p.is_file() and p.suffix.lower() in (".yml", ".yaml")
)

newest_input = max(
    (p.stat().st_mtime for p in training_inputs if p.exists()),
    default=0
)

if models and newest_input <= models[0].stat().st_mtime:
    MODEL = models[0]
    print(
        f"Reusing existing trained model: {MODEL.name}",
        flush=True
    )
else:
    run_cmd(
        [rasa_bin, "train"],
        "Complete Rasa model training",
        timeout=1800
    )

    models = sorted(
        [p for p in (ROOT / "models").glob("*.tar.gz")
         if not p.name.startswith("nlu-")],
        key=lambda p: p.stat().st_mtime,
        reverse=True,
    )

    if not models:
        raise RuntimeError("No complete Rasa model archive found after training")

    MODEL = models[0]

CHECKS["trained_model"] = str(MODEL.relative_to(ROOT))

nlu_out = RESULTS_DIR / "nlu"
nlu_proc = run_cmd(
    [rasa_bin, "test", "nlu", "--model", str(MODEL), "--nlu", "tests/nlu_test.yml", "--out", str(nlu_out)],
    "Held-out NLU evaluation", timeout=1800, check=False
)
CHECKS["nlu_evaluation_exit_code"] = nlu_proc.returncode
if nlu_proc.returncode != 0:
    WARNINGS.append("Rasa held-out NLU evaluation returned a non-zero exit code; inspect its log.")

core_out = RESULTS_DIR / "core"
core_proc = run_cmd(
    [rasa_bin, "test", "core", "--stories", "tests/test_stories.yml", "--model", str(MODEL), "--out", str(core_out)],
    "Rasa dialogue story evaluation", timeout=1800, check=False
)
CHECKS["core_evaluation_exit_code"] = core_proc.returncode
if core_proc.returncode != 0:
    WARNINGS.append("Rasa core story evaluation returned a non-zero exit code; inspect its log and failed stories.")

# Parse available NLU metrics.
metric_candidates = [
    nlu_out / "intent_report.json",
    nlu_out / "DIETClassifier_report.json",
]
for metric_path in metric_candidates:
    if metric_path.exists():
        try:
            metrics = json.loads(metric_path.read_text(encoding="utf-8"))
            if "macro avg" in metrics:
                CHECKS["nlu_macro_precision"] = metrics["macro avg"].get("precision")
                CHECKS["nlu_macro_recall"] = metrics["macro avg"].get("recall")
                CHECKS["nlu_macro_f1"] = metrics["macro avg"].get("f1-score")
                CHECKS["nlu_accuracy"] = metrics.get("accuracy")
                break
        except (ValueError, OSError):
            pass

for candidate in [nlu_out / "entity_report.json", nlu_out / "entity_report.txt"]:
    if candidate.exists():
        CHECKS["entity_report"] = str(candidate.relative_to(ROOT))
        break
for candidate in [nlu_out / "confusion_matrix.png", nlu_out / "confusion_matrix.pdf"]:
    if candidate.exists():
        CHECKS["nlu_confusion_matrix"] = str(candidate.relative_to(ROOT))
        break


# ---------------------------------------------------------------------------
# 10. Restart all three project services in the background.
# ---------------------------------------------------------------------------
def kill_port(port: int) -> None:
    lsof = shutil.which("lsof")
    if not lsof:
        raise RuntimeError("lsof is required to restart the project services safely")
    p = subprocess.run(
        [lsof, f"-tiTCP:{port}", "-sTCP:LISTEN"],
        cwd=ROOT, capture_output=True, text=True
    )
    pids = [x.strip() for x in p.stdout.splitlines() if x.strip().isdigit()]
    for pid in pids:
        try:
            os.kill(int(pid), 15)
        except ProcessLookupError:
            pass
    deadline = time.time() + 8
    while time.time() < deadline:
        check = subprocess.run(
            [lsof, f"-tiTCP:{port}", "-sTCP:LISTEN"],
            cwd=ROOT, capture_output=True, text=True
        )
        if not check.stdout.strip():
            return
        time.sleep(0.4)
    # Last resort: stop only listeners on the three local project ports.
    check = subprocess.run(
        [lsof, f"-tiTCP:{port}", "-sTCP:LISTEN"],
        cwd=ROOT, capture_output=True, text=True
    )
    for pid in check.stdout.split():
        if pid.isdigit():
            try:
                os.kill(int(pid), 9)
            except ProcessLookupError:
                pass


for port in (5005, 5055, 8000):
    kill_port(port)
time.sleep(1)


def start_service(name: str, args: list[str], logfile: Path) -> subprocess.Popen:
    log = open(logfile, "w", encoding="utf-8")
    proc = subprocess.Popen(
        args, cwd=ROOT, env=os.environ.copy(),
        stdin=subprocess.DEVNULL, stdout=log, stderr=subprocess.STDOUT,
        start_new_session=True,
    )
    CHECKS[f"{name}_pid"] = proc.pid
    return proc


proc_actions = start_service(
    "actions_server", [rasa_bin, "run", "actions", "--port", "5055"], ROOT / "actions-server.log"
)

def wait_url(
    url: str,
    timeout: int = 240,
    process: subprocess.Popen | None = None,
    log_path: Path | None = None
) -> bytes:
    candidates = [url]

    if "://localhost:" in url:
        candidates.insert(
            0,
            url.replace("://localhost:", "://127.0.0.1:", 1)
        )

    deadline = time.monotonic() + timeout
    last_error = None

    while time.monotonic() < deadline:

        if process is not None and process.poll() is not None:
            tail = ""

            if log_path and log_path.exists():
                tail = "\\n".join(
                    log_path.read_text(
                        encoding="utf-8",
                        errors="replace"
                    ).splitlines()[-30:]
                )

            raise RuntimeError(
                f"Service exited with code {process.returncode}: {url}\\n{tail}"
            )

        for candidate in candidates:
            try:
                with urllib.request.urlopen(candidate, timeout=5) as response:
                    return response.read()
            except Exception as exc:
                last_error = exc

        time.sleep(1)

    tail = ""

    if log_path and log_path.exists():
        tail = "\\n".join(
            log_path.read_text(
                encoding="utf-8",
                errors="replace"
            ).splitlines()[-30:]
        )

    raise RuntimeError(
        f"Service did not become ready: {url}; "
        f"last error: {last_error}\\n{tail}"
    )


wait_url("http://localhost:5055/health", 90, proc_actions, ROOT / "actions-server.log")
proc_rasa = start_service(
    "rasa_server",
    [rasa_bin, "run", "--model", str(MODEL), "--enable-api", "--cors", "*", "--port", "5005"],
    ROOT / "rasa-server.log",
)
status_bytes = wait_url("http://127.0.0.1:5005/status", 240, proc_rasa, ROOT / "rasa-server.log")
status = json.loads(status_bytes.decode("utf-8"))
if status.get("model_file") != MODEL.name:
    raise RuntimeError(f"Wrong model loaded: {status.get('model_file')} expected {MODEL.name}")
CHECKS["loaded_model"] = status.get("model_file")
proc_frontend = start_service(
    "frontend_server",
    [sys.executable, "-m", "http.server", "8000", "--directory", "frontend"],
    ROOT / "frontend-server.log",
)
wait_url("http://localhost:8000/", 60, proc_frontend, ROOT / "frontend-server.log")
CHECKS["three_services_healthy"] = True


# ---------------------------------------------------------------------------
# 11. Live REST end-to-end tests (six completed resolutions plus recovery cases).
# ---------------------------------------------------------------------------
BASE = "http://127.0.0.1:5005"

def api_post(path: str, payload: dict) -> list[dict]:
    body = json.dumps(payload).encode("utf-8")
    req = urllib.request.Request(
        BASE + path, data=body,
        headers={"Content-Type": "application/json"}, method="POST"
    )
    with urllib.request.urlopen(req, timeout=45) as response:
        raw = response.read().decode("utf-8")
    return json.loads(raw)


def send(sender: str, message: str) -> list[dict]:
    return api_post("/webhooks/rest/webhook", {"sender": sender, "message": message})


def get_tracker(sender: str) -> dict:
    req = urllib.request.Request(BASE + f"/conversations/{sender}/tracker")
    with urllib.request.urlopen(req, timeout=30) as response:
        return json.loads(response.read().decode("utf-8"))


def response_text(items: list[dict]) -> str:
    """Flatten bot text and quick-reply labels for dialogue assertions."""
    parts = []
    for item in items:
        if item.get("text"):
            parts.append(str(item["text"]))
        for button in item.get("buttons", []) or []:
            if button.get("title"):
                parts.append(str(button["title"]))
    return "\n".join(parts)


def record_case(name: str, passed: bool, detail: str) -> None:
    E2E.append({"case": name, "passed": bool(passed), "detail": detail})
    print(f"{'PASS' if passed else 'FAIL'} - {name}: {detail}", flush=True)


def full_resolution_case(name: str, issue: str, device: str, symptom: str, expected_title_part: str) -> None:
    sender = f"repair-{name.lower().replace(' ', '-')}-{uuid.uuid4().hex[:8]}"
    try:
        first = send(sender, issue)
        send(sender, f'/inform{{"device":"{device}"}}')
        chosen = send(sender, f'/inform{{"error_type":"{symptom}"}}')
        t = get_tracker(sender)
        slots = t.get("slots", {})
        title = slots.get("kb_title") or ""
        if not slots.get("kb_found") or expected_title_part.casefold() not in title.casefold():
            record_case(name, False, f"Expected guide containing {expected_title_part!r}; got {title!r}")
            return
        steps = slots.get("kb_steps") or []
        for _ in range(len(steps)):
            send(sender, "/step_completed")
        t = get_tracker(sender)
        slots = t.get("slots", {})
        attempted = slots.get("attempted_steps") or []
        final_reply = send(sender, "/issue_resolved")
        passed = len(attempted) == len(steps) and any("Thank you" in str(x.get("text", "")) for x in final_reply)
        record_case(name, passed, f"Guide={title}; completed={len(attempted)}/{len(steps)}")
    except Exception as exc:
        record_case(name, False, f"Exception: {type(exc).__name__}: {exc}")


# Six complete self-service journeys across all services and device types.
full_resolution_case("Wi-Fi Windows connection failure", "I have a Wi-Fi connectivity issue", "Windows laptop", "connection failure", "Windows laptop cannot connect")
full_resolution_case("Wi-Fi iPhone repeated disconnection", "I have a Wi-Fi connectivity issue", "iPhone", "frequent disconnection", "iPhone repeatedly disconnects")
full_resolution_case("LMS Windows access", "I have a learning platform issue", "Windows laptop", "access failure", "Windows laptop cannot access")
full_resolution_case("LMS iPhone course loading", "I have a learning platform issue", "iPhone", "page loading failure", "iPhone cannot load course materials")
full_resolution_case("LMS Mac assignment upload", "I have a learning platform issue", "Mac", "upload failure", "Mac cannot upload an assignment")
full_resolution_case("AV Android microphone", "I have an audio or video issue", "Android phone", "microphone failure", "Android phone meeting microphone")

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

# Ambiguous/incomplete requests: Wi-Fi and LMS must show their own menus.
for service, issue, device, expected_menu, label in [
    ("wifi", "I have a Wi-Fi connectivity issue", "Windows laptop", "Cannot connect to campus Wi-Fi", "Ambiguous Wi-Fi clarification"),
    ("lms", "I have a learning platform issue", "Mac", "Unable to log in or access the platform", "Ambiguous LMS clarification"),
]:
    sender = f"repair-ambiguous-{uuid.uuid4().hex[:8]}"
    try:
        send(sender, issue)
        replies = send(sender, f'/inform{{"device":"{device}"}}')
        menu = response_text(replies)
        slots = get_tracker(sender).get("slots", {})
        ok = expected_menu in menu and slots.get("clarification_pending") is True
        record_case(label, ok, f"service={slots.get('service')}; clarification_pending={slots.get('clarification_pending')}; expected option present={expected_menu in menu}")
    except Exception as exc:
        record_case(label, False, f"Exception: {exc}")

# Mid-conversation device correction must replace the previous device without a restart.
try:
    sender = f"repair-correction-{uuid.uuid4().hex[:8]}"
    send(sender, "I have a Wi-Fi connectivity issue")
    send(sender, '/inform{"device":"Windows laptop"}')
    send(sender, "/correct_information")
    correction = send(sender, '/inform{"device":"Mac"}')
    slots = get_tracker(sender).get("slots", {})
    record_case("Mid-conversation device correction", slots.get("device") == "Mac", f"device after correction={slots.get('device')}")
except Exception as exc:
    record_case("Mid-conversation device correction", False, f"Exception: {exc}")

# Switching service mid-flow must clear the old device and symptom.
try:
    sender = f"repair-interrupt-{uuid.uuid4().hex[:8]}"
    send(sender, "I have a Wi-Fi connectivity issue")
    send(sender, '/inform{"device":"Windows laptop"}')
    send(sender, "I have a learning platform issue")
    slots = get_tracker(sender).get("slots", {})
    passed = slots.get("service") == "lms" and slots.get("device") is None and slots.get("error_type") is None
    record_case("Service interruption clears stale slots", passed, f"service={slots.get('service')}, device={slots.get('device')}, symptom={slots.get('error_type')}")
except Exception as exc:
    record_case("Service interruption clears stale slots", False, f"Exception: {exc}")

# Unresolved AV flow must show a reviewable summary and create only after consent.
try:
    sender = f"repair-ticket-{uuid.uuid4().hex[:8]}"
    before = len(json.loads(tickets_path.read_text(encoding="utf-8")))
    send(sender, "I have an audio or video issue")
    send(sender, '/inform{"device":"Windows laptop"}')
    send(sender, '/inform{"error_type":"microphone failure"}')
    slots = get_tracker(sender).get("slots", {})
    steps = slots.get("kb_steps") or []
    for _ in range(len(steps)):
        send(sender, "/step_completed")
    preview = send(sender, "/issue_not_resolved")
    preview_text = response_text(preview)
    review_ok = all(x in preview_text for x in ["SUPPORT SUMMARY", "Category:", "Device:", "Steps attempted:", "Outcome:"])
    pending = get_tracker(sender).get("slots", {}).get("ticket_consent_pending") is True
    created = send(sender, "/affirm")
    final_slots = get_tracker(sender).get("slots", {})
    saved_tickets = json.loads(tickets_path.read_text(encoding="utf-8"))
    after = len(saved_tickets)
    test_reference = final_slots.get("ticket_reference")
    ticket_ok = bool(test_reference) and final_slots.get("ticket_consent") is True and after == before + 1
    # Remove only the synthetic ticket created by this automated test; preserve all pre-existing user records.
    if test_reference:
        retained = [item for item in saved_tickets if item.get("reference") != test_reference]
        if len(retained) != len(saved_tickets):
            tickets_path.write_text(json.dumps(retained, indent=4, ensure_ascii=False) + "\n", encoding="utf-8")
    record_case("AV unresolved, review summary and consented ticket", review_ok and pending and ticket_ok, f"preview={review_ok}; pending={pending}; reference={test_reference}; test ticket verified then removed; existing records preserved")
except Exception as exc:
    record_case("AV unresolved, review summary and consented ticket", False, f"Exception: {exc}")

# Declining consent must not create a ticket.
try:
    sender = f"repair-decline-{uuid.uuid4().hex[:8]}"
    before = len(json.loads(tickets_path.read_text(encoding="utf-8")))
    send(sender, "I have an audio or video issue")
    send(sender, '/inform{"device":"Mac"}')
    send(sender, '/inform{"error_type":"camera not detected"}')
    slots = get_tracker(sender).get("slots", {})
    steps = slots.get("kb_steps") or []
    for _ in range(len(steps)):
        send(sender, "/step_completed")
    send(sender, "/issue_not_resolved")
    send(sender, "/deny")
    after = len(json.loads(tickets_path.read_text(encoding="utf-8")))
    slots = get_tracker(sender).get("slots", {})
    record_case("Declined ticket creates no record", before == after and slots.get("ticket_consent") is False, f"tickets {before}->{after}; consent={slots.get('ticket_consent')}")
except Exception as exc:
    record_case("Declined ticket creates no record", False, f"Exception: {exc}")

# Security-sensitive input receives the privacy response and is not written to ticket storage.
try:
    sender = f"repair-security-{uuid.uuid4().hex[:8]}"
    before = tickets_path.read_text(encoding="utf-8")
    result = send(sender, "/request_sensitive_help")
    text_out = response_text(result).casefold()
    after = tickets_path.read_text(encoding="utf-8")
    record_case("Security-sensitive input safeguard", "do not share" in text_out and before == after, "Sensitive-help response returned; ticket store unchanged")
except Exception as exc:
    record_case("Security-sensitive input safeguard", False, f"Exception: {exc}")

# Restart must clear current troubleshooting slots.
try:
    sender = f"repair-restart-{uuid.uuid4().hex[:8]}"
    send(sender, "I have a Wi-Fi connectivity issue")
    send(sender, '/inform{"device":"Windows laptop"}')
    send(sender, "/restart")
    slots = get_tracker(sender).get("slots", {})
    passed = slots.get("service") is None and slots.get("device") is None and slots.get("kb_found") is False
    record_case("Restart clears troubleshooting context", passed, f"service={slots.get('service')}; device={slots.get('device')}; kb_found={slots.get('kb_found')}")
except Exception as exc:
    record_case("Restart clears troubleshooting context", False, f"Exception: {exc}")

# Unknown symptom must produce a safe no-match, never a fabricated guide.
try:
    sender = f"repair-nomatch-{uuid.uuid4().hex[:8]}"
    send(sender, "I have a Wi-Fi connectivity issue")
    send(sender, '/inform{"device":"Windows laptop"}')
    result = send(sender, '/inform{"error_type":"unknown hardware fault"}')
    out = response_text(result).casefold()
    slots = get_tracker(sender).get("slots", {})
    passed = not slots.get("kb_found") and ("could not verify" in out or "could not find" in out or "cannot verify" in out)
    record_case("Unknown symptom safe no-match", passed, f"kb_found={slots.get('kb_found')}; response={out[:180]}")
except Exception as exc:
    record_case("Unknown symptom safe no-match", False, f"Exception: {exc}")

CHECKS["end_to_end_total"] = len(E2E)
CHECKS["end_to_end_passed"] = sum(1 for x in E2E if x["passed"])
CHECKS["end_to_end_failed"] = [x for x in E2E if not x["passed"]]

# 20-request median and p95 latency benchmark against the initialized NLU endpoint.
latencies = []
for i in range(20):
    start = time.perf_counter()
    try:
        api_post("/model/parse", {"text": "I have a Wi-Fi connectivity issue"})
        latencies.append((time.perf_counter() - start) * 1000)
    except Exception as exc:
        WARNINGS.append(f"Latency request {i+1} failed: {exc}")
if latencies:
    ordered = sorted(latencies)
    p95_index = min(len(ordered) - 1, int(round(0.95 * (len(ordered) - 1))))
    CHECKS["latency_requests_successful"] = len(latencies)
    CHECKS["latency_median_ms"] = round(statistics.median(latencies), 2)
    CHECKS["latency_p95_ms"] = round(ordered[p95_index], 2)
else:
    WARNINGS.append("No latency requests completed successfully.")


# Regenerate README from the measured project state, replacing stale counts/results.
readme_lines = [
    "# Campus IT Helpdesk Assistant", "",
    "## Project overview", "",
    "A local academic prototype using Rasa Open Source, Rasa SDK custom actions, a local JSON knowledge base and an HTML/CSS/JavaScript frontend. It supports Wi-Fi, learning-platform and audio/video troubleshooting, context capture, stepwise help, safe fallback and consented simulated ticket creation.", "",
    "**Dataset notice:** all Northbridge University entries and source labels in this project are fictional demonstration data constructed for this assignment. They are not official university policies or verified live support instructions. The prototype does not contact real IT staff.", "",
    "## Current implementation", "",
    f"- NLU training intents: {len(train_counts)}; training examples: {sum(train_counts.values())}; minimum examples per intent: {min(train_counts.values()) if train_counts else 0}.",
    f"- Held-out NLU examples: {sum(test_counts.values())}; training/test overlap: {len(overlap)}.",
    f"- Local KB records: {len(kb)} — Wi-Fi {category_counts.get('wifi', 0)}, LMS {category_counts.get('lms', 0)}, AV {category_counts.get('av', 0)}.",
    f"- Device/symptom retrieval matrix: {CHECKS.get('knowledge_base_matrix_passed')}/{CHECKS.get('knowledge_base_matrix_total')} passed.",
    f"- Action unit tests: {CHECKS.get('action_unit_tests_passed', 'see test log')} passed.",
    f"- REST end-to-end cases: {CHECKS.get('end_to_end_passed', 'not run')}/{CHECKS.get('end_to_end_total', 'not run')} passed.",
    f"- NLU accuracy: {CHECKS.get('nlu_accuracy', 'see NLU evaluation output')}; macro precision: {CHECKS.get('nlu_macro_precision', 'see NLU evaluation output')}; macro recall: {CHECKS.get('nlu_macro_recall', 'see NLU evaluation output')}; macro F1: {CHECKS.get('nlu_macro_f1', 'see NLU evaluation output')}.",
    f"- Response latency: median {CHECKS.get('latency_median_ms', 'n/a')} ms; p95 {CHECKS.get('latency_p95_ms', 'n/a')} ms over {CHECKS.get('latency_requests_successful', 0)} successful requests.",
    "",
    "## Architecture and files", "",
    "- `config.yml`: tokenizer, word/character CountVectorsFeaturizers, DIETClassifier, EntitySynonymMapper, FallbackClassifier and dialogue policies.",
    "- `domain.yml`, `data/rules.yml`, `data/stories.yml`: intents, slots, responses and dialogue routing.",
    "- `actions/actions.py`: local retrieval, context handling, ordered troubleshooting, consent summary and local ticket persistence.",
    "- `data/knowledge_base.json`: versioned local demonstration records with category, device, symptom, steps and source labels.",
    "- `data/support_tickets.json`: synthetic support records only; no remote ticket submission.",
    "- `frontend/`: local browser interface with human-readable quick replies and current-issue/escalation status.",
    "- `tests/`: custom action tests, held-out NLU examples and dialogue stories.",
    "- `docs/conversation_flow.mmd`: editable Mermaid conversation-flow source.",
    "- `evaluation/heuristic_review_template.md`: blank evidence worksheet; it is not a completed usability study.",
    "",
    "## Environment and installation", "",
    "Use Python 3.10 and the pinned versions in `requirements.txt` (Rasa 3.6.21 and Rasa SDK 3.6.2). In Ubuntu/WSL from the project root:",
    "```bash", "python3.10 -m venv rasa-env", "source rasa-env/bin/activate", "python -m pip install -r requirements.txt", "python -m pip check", "rasa --version", "```", "",
    "## Run locally", "",
    "```bash", "source rasa-env/bin/activate", "rasa train", "rasa run actions --port 5055", "```", "",
    "In a second terminal:", "```bash", "source rasa-env/bin/activate", "rasa run --enable-api --cors '*' --port 5005", "```", "",
    "In a third terminal:", "```bash", "python -m http.server 8000 --directory frontend", "```", "",
    "Open `http://localhost:8000`. Rasa REST is `http://localhost:5005/webhooks/rest/webhook`; status is `http://localhost:5005/status`; action endpoint is `http://localhost:5055/webhook`. Restrict CORS before any non-local deployment.",
    "",
    "## Tests and evaluation", "",
    "```bash", "python -m pytest -q tests/test_actions.py", "rasa data validate", "rasa test nlu --nlu tests/nlu_test.yml", "rasa test core --stories tests/test_stories.yml", "```", "",
    f"This audit run generated detailed logs and metrics under `{RESULTS_DIR.relative_to(ROOT)}`. The live REST evaluation includes service journeys, clarification, correction, interruption, ticket consent/decline, restart, security fallback, unknown-symptom fallback and a 20-request latency sample. Failed cases and warnings are listed in `full_project_audit.md`.",
    "",
    "## Simulated record privacy and deletion", "",
    "Ticket creation requires explicit consent and displays a reviewable summary first. Tickets remain in `data/support_tickets.json`; they are labelled simulated and are never sent to staff. To delete the active local ticket list, run `python scripts/reset_support_records.py` and type `DELETE`. A dated backup is created before deletion.",
    "",
    "## Remaining academic submission evidence", "",
    "The software audit does not fabricate research or user-study evidence. Complete the 2,500–3,000-word Harvard-referenced report, three-persona expert heuristic review or volunteer-user evaluation, final screenshots, repository URL and critical discussion of observed failures before submission. Confirm that the current report word count and evidence links satisfy the assignment brief.",
    "",
]
readme_path = ROOT / "README.md"
backup(readme_path)
readme_path.write_text("\n".join(readme_lines), encoding="utf-8")
CHANGES.append("Regenerated README with current project counts, ports, commands, measured results and dataset provenance.")

# ---------------------------------------------------------------------------
# 12. Final report, including report word-count compliance and logs.
# ---------------------------------------------------------------------------
report_path = ROOT / "report.md"
if report_path.exists():
    words = len(re.findall(r"\b[\w'-]+\b", report_path.read_text(encoding="utf-8")))
    CHECKS["academic_report_word_count"] = words
    if not 2500 <= words <= 3000:
        WARNINGS.append(f"Academic report is {words} words; assignment target is 2,500-3,000 words.")
else:
    CHECKS["academic_report_present"] = False
    WARNINGS.append("report.md is missing.")

CHECKS["changes_applied"] = CHANGES
CHECKS["warnings"] = WARNINGS
CHECKS["end_to_end_cases"] = E2E
CHECKS["matrix_results"] = matrix_results
CHECKS["backup_directory"] = str(BACKUP_DIR.relative_to(ROOT))
CHECKS["result_directory"] = str(RESULTS_DIR.relative_to(ROOT))

json_report = RESULTS_DIR / "full_project_audit.json"
json_report.write_text(json.dumps(CHECKS, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

lines = [
    "# Campus IT Helpdesk — Full Project Audit and Repair",
    "",
    f"Generated: {datetime.now().isoformat(timespec='seconds')}",
    f"Project root: `{ROOT}`",
    f"Model: `{CHECKS.get('trained_model', 'not trained')}`",
    "",
    "## Applied repairs",
]
lines.extend(f"- {x}" for x in CHANGES)
lines += [
    "",
    "## Data and alignment audit",
    f"- Training: {CHECKS.get('training_intent_count')} intents; {CHECKS.get('training_examples')} examples; minimum per intent {CHECKS.get('minimum_examples_per_intent')}.",
    f"- Held-out NLU set: {CHECKS.get('heldout_examples')} examples; training overlap: {CHECKS.get('heldout_train_overlap_count')}.",
    f"- Knowledge base: {CHECKS.get('knowledge_base_total')} records; category counts `{CHECKS.get('knowledge_base_category_counts')}`.",
    f"- Device/symptom retrieval matrix: {CHECKS.get('knowledge_base_matrix_passed')}/{CHECKS.get('knowledge_base_matrix_total')} passed.",
    f"- Service-start rules: `{CHECKS.get('service_start_intents')}`.",
    f"- Local ticket records preserved before evaluation: {CHECKS.get('support_ticket_records_before_evaluation')}.",
    "",
    "## Evaluation",
    f"- Action unit tests: see `{RESULTS_DIR.relative_to(ROOT)}` logs.",
    f"- NLU evaluation exit code: {CHECKS.get('nlu_evaluation_exit_code')}; accuracy: {CHECKS.get('nlu_accuracy', 'see report')}; macro-precision: {CHECKS.get('nlu_macro_precision', 'see report')}; macro-recall: {CHECKS.get('nlu_macro_recall', 'see report')}; macro-F1: {CHECKS.get('nlu_macro_f1', 'see report')}.",
    f"- Core dialogue evaluation exit code: {CHECKS.get('core_evaluation_exit_code')}.",
    f"- REST end-to-end scenarios: {CHECKS.get('end_to_end_passed')}/{CHECKS.get('end_to_end_total')} passed.",
    f"- Latency: median {CHECKS.get('latency_median_ms', 'n/a')} ms; p95 {CHECKS.get('latency_p95_ms', 'n/a')} ms over {CHECKS.get('latency_requests_successful', 0)} requests.",
    f"- Academic report word count: {CHECKS.get('academic_report_word_count', 'missing')} (assignment target: 2,500–3,000).",
    "",
    "## Failed end-to-end cases",
]
failed = CHECKS.get("end_to_end_failed", [])
if failed:
    lines.extend(f"- **{x['case']}**: {x['detail']}" for x in failed)
else:
    lines.append("- None.")
lines += ["", "## Warnings / remaining work"]
if WARNINGS:
    lines.extend(f"- {x}" for x in WARNINGS)
else:
    lines.append("- None detected by this run.")
lines += [
    "",
    "## Runtime endpoints",
    "- Frontend: http://localhost:8000",
    "- Rasa REST/API: http://localhost:5005",
    "- Action server: http://localhost:5055",
    "",
    "The KB source labels identify locally constructed fictional Northbridge demonstration records; they are not claims about an actual university policy. The local support tickets are simulated and are not sent to real staff.",
]
md_report = RESULTS_DIR / "full_project_audit.md"
md_report.write_text("\n".join(lines) + "\n", encoding="utf-8")

print("\n" + "=" * 72)
print("FULL PROJECT AUDIT AND REPAIR FINISHED")
print("=" * 72)
print("Model:", MODEL.name)
print("Knowledge base:", len(kb), "records |", dict(category_counts))
print("Retrieval matrix:", CHECKS["knowledge_base_matrix_passed"], "/", CHECKS["knowledge_base_matrix_total"])
print("REST E2E:", CHECKS["end_to_end_passed"], "/", CHECKS["end_to_end_total"])
print("Latency median/p95:", CHECKS.get("latency_median_ms"), "/", CHECKS.get("latency_p95_ms"), "ms")
print("Frontend: http://localhost:8000")
print("Audit report:", md_report.relative_to(ROOT))
print("Machine report:", json_report.relative_to(ROOT))
print("Backups:", BACKUP_DIR.relative_to(ROOT))
if WARNINGS or CHECKS.get("end_to_end_failed"):
    print("STATUS: REPAIRS APPLIED; REVIEW WARNINGS/FAILED CASES IN REPORT.")
else:
    print("STATUS: ALL AUTOMATED CHECKS PASSED.")
