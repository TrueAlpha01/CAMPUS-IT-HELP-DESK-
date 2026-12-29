import json
import uuid
import re
from pathlib import Path
from datetime import datetime, timezone
from difflib import SequenceMatcher

from rasa_sdk import Action, Tracker
from rasa_sdk.events import SlotSet, FollowupAction


DATA_DIR = Path(__file__).resolve().parent.parent / "data"
KNOWLEDGE_BASE_FILE = DATA_DIR / "knowledge_base.json"
TICKETS_FILE = DATA_DIR / "support_tickets.json"


def load_knowledge_base():
    """Load active and structurally valid local knowledge records."""
    if not KNOWLEDGE_BASE_FILE.exists():
        return []

    try:
        with open(KNOWLEDGE_BASE_FILE, "r", encoding="utf-8") as file:
            data = json.load(file)
    except (json.JSONDecodeError, OSError):
        return []

    if not isinstance(data, list):
        return []

    required = (
        "id", "title", "category", "device", "error_type",
        "keywords", "steps", "source", "last_reviewed"
    )

    valid_records = []

    for record in data:
        if not isinstance(record, dict):
            continue

        if any(not record.get(field) for field in required):
            continue

        if record.get("status", "active") != "active":
            continue

        if record.get("category") not in {"wifi", "lms", "av"}:
            continue

        if not isinstance(record.get("steps"), list):
            continue

        if not all(isinstance(step, str) and step.strip()
                   for step in record["steps"]):
            continue

        if not isinstance(record.get("keywords"), list):
            continue

        valid_records.append(record)

    return valid_records


def normalise(value):
    """Normalise text for comparison."""
    value = str(value or "").lower().strip()
    value = value.replace("wi-fi", "wifi").replace("wi fi", "wifi")
    value = re.sub(r"[^a-z0-9\s]", " ", value)
    return re.sub(r"\s+", " ", value).strip()


def redact_sensitive_text(value):
    """Redact credentials and common personal identifiers before local storage."""
    text = str(value or "")

    patterns = [
        r"(?i)\b[A-Z0-9._%+-]+@[A-Z0-9.-]+\.[A-Z]{2,}\b",
        r"(?i)\b(?:student(?:\s*(?:id|number))?|university\s*id|campus\s*id|"
        r"registration\s*number)\s*(?:is|:|=|#)?\s*[A-Z0-9][A-Z0-9-]{3,}\b",
        r"(?i)\b(?:STU|STUDENT|S)[- ]?\d{5,12}\b",
        r"(?i)\b(password|passcode|one[- ]time code|verification code|"
        r"authentication code|security code|access token|api key)\b"
        r"(?:\s*(?:is|:|=)\s*|\s+)[^\s,;]+",
        r"\b\d{6,12}\b",
    ]

    for pattern in patterns:
        text = re.sub(pattern, "[REDACTED]", text)

    return text[:1000]


def get_original_issue(tracker):
    """Return the saved issue, not an unrelated latest confirmation."""
    saved_issue = tracker.get_slot("original_issue")
    if saved_issue:
        return str(saved_issue)

    latest = getattr(tracker, "latest_message", {}) or {}
    return str(latest.get("text") or "").strip()


def detect_tolerant_category(original_issue):
    """Route common misspellings and case variants before generic fallback."""
    text = normalise(original_issue)
    words = set(text.split())
    fuzzy_words = {
        "wifi": ["wifi", "wifi", "wifi", "wi fi", "wify", "wfi", "wifie"],
        "lms": ["lms", "learning", "learning", "platform", "platfrom", "portal", "student portal", "assignment", "coures", "course"],
        "av": ["audio", "video", "microphone", "micophone", "mircophone", "camera", "camra", "projector", "projector"],
    }

    for category, variants in fuzzy_words.items():
        for variant in variants:
            if variant in text:
                return category

    for word in words:
        if SequenceMatcher(None, word, "wifi").ratio() >= 0.72:
            return "wifi"
        if SequenceMatcher(None, word, "network").ratio() >= 0.72:
            return "wifi"
        if SequenceMatcher(None, word, "internet").ratio() >= 0.72:
            return "wifi"
        if SequenceMatcher(None, word, "learning").ratio() >= 0.72:
            return "lms"
        if SequenceMatcher(None, word, "platform").ratio() >= 0.72:
            return "lms"
        if SequenceMatcher(None, word, "microphone").ratio() >= 0.72:
            return "av"
        if SequenceMatcher(None, word, "camera").ratio() >= 0.72:
            return "av"
        if SequenceMatcher(None, word, "projector").ratio() >= 0.72:
            return "av"

    return None


def detect_tolerant_intent(text):
    """Recognize ordinary words and common typos in fallback text."""
    normalized = normalise(text)
    words = set(normalized.split())

    variants = {
        "greet": ("hello", "hi", "hey", "good morning", "good afternoon", "good evening", "greetings"),
        "goodbye": ("goodbye", "bye", "see you", "talk later", "signing off"),
        "request_human": (
            "human", "person", "it team", "real staff", "someone",
            "human handover", "speak to it support", "speak to it",
            "talk to it support", "contact it support",
        ),
        "create_ticket": (
            "create ticket", "open ticket", "support record",
            "raise a ticket", "support ticket",
        ),
        "help": ("help", "support", "what can you", "what can i", "how do i"),
        "restart": ("restart", "restar", "re start", "start again", "reset", "begin again", "start over"),
        "issue_resolved": ("resolved", "fixed", "working now", "solved", "all good"),
        "issue_not_resolved": ("still not", "not fixed", "unresolved", "still broken", "not working"),
        "provide_feedback": ("thank", "thanks", "useful", "helpful", "great"),
    }

    for intent, phrases in variants.items():
        for phrase in phrases:
            if intent == "greet" and phrase == "hi":
                if normalized == "hi" or normalized.startswith("hi "):
                    return intent
            elif intent == "issue_not_resolved" and phrase == "not working":
                if not detect_tolerant_category(normalized):
                    if phrase in normalized:
                        return intent
            elif phrase in normalized:
                return intent

    for word in words:
        if SequenceMatcher(None, word, "restart").ratio() >= 0.72:
            return "restart"
        if SequenceMatcher(None, word, "hello").ratio() >= 0.78:
            return "greet"
        if SequenceMatcher(None, word, "goodbye").ratio() >= 0.78:
            return "goodbye"
        if SequenceMatcher(None, word, "thank").ratio() >= 0.78:
            return "provide_feedback"

    return "out_of_scope"


def detect_category(service, original_issue, intent):
    """Identify the service from the issue or intent."""
    text = normalise(original_issue)

    if any(word in text for word in [
        "wifi", "wireless", "internet", "network", "eduroam"
    ]):
        return "wifi"

    if any(word in text for word in [
        "lms", "learning", "course", "assignment",
        "student portal", "online classroom", "lecture material"
    ]):
        return "lms"

    if any(word in text for word in [
        "audio", "sound", "microphone", "mic", "camera",
        "webcam", "speaker", "headset", "projector", "video", "meeting"
    ]):
        return "av"

    intent_categories = {
        "wifi_issue": "wifi",
        "lms_issue": "lms",
        "av_issue": "av",
    }

    if intent in intent_categories:
        return intent_categories[intent]

    return normalise(service)


def normalise_device(device, original_issue):
    """Recognise common devices and operating systems."""
    text = normalise(device if device else original_issue)

    if "iphone" in text or "ios" in text:
        return "iphone"

    if "android" in text:
        return "android phone"

    if any(word in text for word in ["macbook", "macos", "mac os", "imac"]):
        return "mac"

    if "windows" in text or "win 11" in text or "win 10" in text:
        return "windows desktop" if "desktop" in text else "windows laptop"

    if "laptop" in text:
        return "laptop"

    return normalise(device)


def detect_symptom(error_type, original_issue):
    """Map everyday descriptions to knowledge-base symptoms."""
    text = normalise(error_type if error_type else original_issue)

    patterns = {
        "connection failure": [
            "cannot connect", "cant connect", "unable to connect",
            "not connecting", "connection failed", "connection failure",
            "cannot join wifi", "cant join wifi", "wifi unavailable",
            "wifi not working", "wifi isn t working",
            "wifi is not working", "my wifi is not working",
            "wireless not working", "cannot get online",
            "cant get online", "unable to get online"
        ],
        "no internet": [
            "no internet", "internet not working",
            "internet isn t working", "connected but no internet",
            "no network access", "internet is down",
            "cannot access the internet", "cant access the internet"
        ],
        "frequent disconnection": [
            "internet keeps cutting out", "internet keeps disconnecting", "connection keeps cutting out",
            "keeps disconnecting", "frequently disconnects",
            "keeps dropping", "unstable connection",
            "connection keeps dropping", "internet cuts out",
            "wifi keeps cutting out", "wifi keeps disconnecting"
        ],
        "authentication failure": [
            "authentication failure", "incorrect wifi password",
            "wrong password", "password rejected",
            "authentication error", "credentials rejected",
            "password is incorrect", "wifi password is incorrect",
            "password incorrect", "incorrect password",
            "password is wrong", "wifi password is wrong",
            "says the password is incorrect"
        ],
        "login loop": [
            "login loop", "keeps logging in",
            "redirected to login", "repeated login",
            "keeps asking me to log in", "sends me back to login"
        ],
        "upload failure": [
            "cannot submit my assignment", "cant submit my assignment", "unable to submit assignment", "file will not upload",
            "cannot upload", "cant upload", "upload failed",
            "assignment submission failed", "file will not upload",
            "file won t upload", "unable to submit",
            "cannot submit assignment", "cant submit assignment"
        ],
        "blank page": [
            "blank page", "white screen", "empty page",
            "page is blank", "screen is blank"
        ],
        "access failure": [
            "access denied", "cannot access", "cant access",
            "unable to access", "login failed", "cannot log in",
            "cant log in", "account locked", "locked out",
            "cannot sign in", "cant sign in"
        ],
        "page loading failure": [
            "not loading", "cannot load", "cant load",
            "page will not load", "page not opening",
            "my lms page will not open", "lms page will not open", "learning platform will not open",
            "website will not open", "site is down",
            "platform will not open", "page won t open",
            "platform isn t opening", "website isn t opening"
        ],
        "microphone failure": [
            "microphone not working", "mic not working",
            "cannot use microphone", "microphone problem",
            "mic isn t working", "microphone isn t working",
            "mic is not picking up", "microphone not detected",
            "people cannot hear me", "nobody can hear me",
            "my voice is not detected"
        ],
        "camera not detected": [
            "camera not detected", "webcam not detected",
            "camera not recognised", "camera not working",
            "my camera is not working", "the camera is not working",
            "webcam not working", "camera is black",
            "camera is not showing", "no camera detected",
            "camera isn t working", "webcam isn t working"
        ],
        "no audio": [
            "no audio", "no sound", "cannot hear",
            "cant hear", "speakers not working",
            "no sound from speakers", "audio is not working",
            "meeting has no sound", "cannot hear the lecturer",
            "audio isn t working", "sound isn t working"
        ],
        "projector display failure": [
            "projector not displaying", "projector is not displaying",
            "projector blank", "projector is blank",
            "not displaying anything", "no picture", "no display",
            "display is not working", "projector not working",
            "nothing appears on projector"
        ],
    }

    for symptom, phrases in patterns.items():
        if any(phrase in text for phrase in phrases):
            return symptom

    return normalise(error_type)


def similarity(a, b):
    """Return fuzzy text similarity."""
    if not a or not b:
        return 0

    return SequenceMatcher(None, a, b).ratio()


def find_best_article(
    service,
    device,
    error_type,
    original_issue="",
    intent=""
):
    """Find the best matching article without crossing device types."""
    articles = load_knowledge_base()

    if not articles:
        return None

    category = detect_category(service, original_issue, intent)
    normal_device = normalise_device(device, original_issue)
    symptom = detect_symptom(error_type, original_issue)
    issue_text = normalise(original_issue)

    candidates = []

    for article in articles:
        if normalise(article.get("status", "active")) != "active":
            continue

        article_category = normalise(article.get("category"))
        article_device = normalise(article.get("device"))
        article_error = normalise(article.get("error_type"))

        if category and category != article_category:
            continue

        device_is_generic = article_device in (
            "any", "all", "any device", "all devices"
        )

        device_matches = (
            not normal_device
            or normal_device == article_device
            or (
                normal_device == "laptop"
                and article_device == "windows laptop"
            )
            or device_is_generic
        )

        if not device_matches:
            continue

        if symptom and article_error != symptom:
            continue

        score = 5 if category else 0

        if normal_device and article_device == normal_device:
            score += 8
        elif device_is_generic:
            score += 1
        elif normal_device == "laptop":
            score += 2

        if symptom and symptom == article_error:
            score += 5
        elif symptom and similarity(symptom, article_error) >= 0.8:
            score += 2

        keywords = [
            normalise(keyword)
            for keyword in article.get("keywords", [])
        ]

        for keyword in keywords:
            if keyword and keyword in issue_text:
                score += 1

        title = normalise(article.get("title"))
        if title and issue_text:
            overlap = set(title.split()).intersection(issue_text.split())
            score += min(len(overlap), 4) * 0.5

        candidates.append((score, article))

    candidates.sort(key=lambda item: item[0], reverse=True)

    if not candidates or candidates[0][0] < 6:
        return None

    best_score, best_article = candidates[0]

    if len(candidates) > 1:
        if best_score - candidates[1][0] < 1:
            return None

    return best_article


class ActionHandleFallback(Action):
    """Recover a supported category from typo-tolerant fallback text."""

    def name(self):
        return "action_handle_fallback"

    def run(self, dispatcher, tracker, domain):
        issue = get_original_issue(tracker)
        category = detect_tolerant_category(issue)

        if category is not None:
            labels = {
                "wifi": "Wi-Fi",
                "lms": "learning platform",
                "av": "audio/video",
            }
            dispatcher.utter_message(
                text=(
                    f"I recognised a possible {labels[category]} issue "
                    "and will help you troubleshoot it."
                )
            )
            dispatcher.utter_message(
                text="Please do not share passwords or authentication codes."
            )
            dispatcher.utter_message(
                text="Which device are you using?",
                buttons=[
                    {"title": "Windows laptop", "payload": '/inform{"device":"Windows laptop"}'},
                    {"title": "Mac", "payload": '/inform{"device":"Mac"}'},
                    {"title": "Android phone", "payload": '/inform{"device":"Android phone"}'},
                    {"title": "iPhone", "payload": '/inform{"device":"iPhone"}'},
                ],
            )
            return [
                SlotSet("service", category),
                SlotSet("original_issue", issue),
                SlotSet("device", None),
                SlotSet("error_type", None),
                SlotSet("clarification_pending", False),
            ]

        tolerant_intent = detect_tolerant_intent(issue)

        if tolerant_intent == "greet":
            dispatcher.utter_message(
                text="Hello! I'm your Campus IT Helpdesk Assistant. What IT issue can I help you with?"
            )
        elif tolerant_intent == "goodbye":
            dispatcher.utter_message(
                text="Goodbye! If you need further IT assistance, you can return to this helpdesk."
            )
        elif tolerant_intent == "help":
            dispatcher.utter_message(
                text="I can help with campus Wi-Fi, learning-platform access, and meeting audio or video problems."
            )
            dispatcher.utter_message(
                text="Which campus IT service are you having trouble with?",
                buttons=[
                    {"title": "Wi-Fi and network", "payload": "/wifi_issue"},
                    {"title": "Learning platform", "payload": "/lms_issue"},
                    {"title": "Audio and video", "payload": "/av_issue"},
                ],
            )
        elif tolerant_intent == "restart":
            dispatcher.utter_message(
                text="Let's start again. What campus IT issue would you like help with?"
            )
            return [
                SlotSet("service", None),
                SlotSet("device", None),
                SlotSet("error_type", None),
                SlotSet("original_issue", None),
                SlotSet("kb_found", False),
                SlotSet("kb_steps", None),
                SlotSet("step_index", 0.0),
                SlotSet("attempted_steps", []),
                SlotSet("ticket_reference", None),
                SlotSet("ticket_consent", False),
                SlotSet("ticket_consent_pending", False),
            ]
        elif tolerant_intent == "issue_resolved":
            dispatcher.utter_message(
                text="Thank you for confirming. I'm glad the troubleshooting resolved your issue."
            )
        elif tolerant_intent == "issue_not_resolved":
            dispatcher.utter_message(
                text="I am sorry it is still unresolved. I can prepare a simulated support summary for review."
            )
            return [FollowupAction("action_ask_ticket_consent")]
        elif tolerant_intent == "request_human":
            dispatcher.utter_message(
                text="I can prepare a simulated support handover summary. This prototype does not contact real IT staff."
            )
            return [FollowupAction("action_ask_ticket_consent")]
        elif tolerant_intent == "create_ticket":
            dispatcher.utter_message(
                text="I can prepare a reviewable simulated support summary before creating a local record."
            )
            return [FollowupAction("action_ask_ticket_consent")]
        elif tolerant_intent == "provide_feedback":
            dispatcher.utter_message(
                text="Thank you for your feedback. It will help improve this helpdesk prototype."
            )
        else:
            dispatcher.utter_message(
                text="I'm not confident I understood that. Could you rephrase your IT issue?"
            )
            dispatcher.utter_message(
                text="You can also choose Wi-Fi, Learning Platform or Audio/Video below.",
                buttons=[
                    {"title": "Wi-Fi and network", "payload": "/wifi_issue"},
                    {"title": "Learning platform", "payload": "/lms_issue"},
                    {"title": "Audio and video", "payload": "/av_issue"},
                ],
            )

        return [SlotSet("clarification_pending", True)]


class ActionCaptureOriginalIssue(Action):
    """Capture a new service request and clear stale context."""

    def name(self):
        return "action_capture_original_issue"

    def run(self, dispatcher, tracker, domain):
        latest = getattr(tracker, "latest_message", {}) or {}
        intent = (latest.get("intent") or {}).get("name", "")
        if intent == "request_sensitive_help":
            issue = "Account-access or password-reset assistance requested"
        else:
            issue = redact_sensitive_text(
                latest.get("text") or ""
            ).strip()

        categories = {
            "wifi_issue": "wifi",
            "lms_issue": "lms",
            "av_issue": "av",
            "request_sensitive_help": "account access",
        }

        category = categories.get(intent)

        if not category or not issue:
            return []

        entities = latest.get("entities") or []
        entity_values = {
            entity.get("entity"): entity.get("value")
            for entity in entities
            if isinstance(entity, dict)
        }
        raw_device = entity_values.get("device")
        supported_devices = {
            "windows laptop",
            "windows desktop",
            "mac",
            "iphone",
            "android phone",
            "laptop",
        }
        captured_device = normalise_device(raw_device, "") if raw_device else None
        if captured_device not in supported_devices:
            captured_device = None
        captured_symptom = entity_values.get("error_type")
        if captured_symptom is not None:
            captured_symptom = redact_sensitive_text(captured_symptom).strip() or None

        # A new service request starts a new troubleshooting journey.
        return [
            SlotSet("service", category),
            SlotSet("original_issue", issue),
            SlotSet("device", captured_device),
            SlotSet("error_type", captured_symptom),
            SlotSet("kb_found", False),
            SlotSet("kb_steps", None),
            SlotSet("step_index", 0.0),
            SlotSet("attempted_steps", []),
            SlotSet("kb_source", None),
            SlotSet("kb_title", None),
            SlotSet("clarification_pending", False),
            SlotSet("ticket_reference", None),
            SlotSet("ticket_consent", False),
            SlotSet("ticket_consent_pending", False),
        ]


class ActionSearchKnowledgeBase(Action):
    """Search the local campus IT knowledge base."""

    def name(self):
        return "action_search_knowledge_base"

    def run(self, dispatcher, tracker, domain):
        service = tracker.get_slot("service")
        device = tracker.get_slot("device")
        error_type = tracker.get_slot("error_type")
        original_issue = get_original_issue(tracker)

        latest = getattr(tracker, "latest_message", {}) or {}
        intent = (latest.get("intent") or {}).get("name", "")

        article = find_best_article(
            service,
            device,
            error_type,
            original_issue,
            intent
        )

        if article is None:
            category = detect_category(
                service, original_issue, intent
            )
            symptom = detect_symptom(error_type, original_issue)

            if category == "wifi" and not symptom:
                dispatcher.utter_message(
                    text=(
                        "I need one more detail to find the correct "
                        "Wi-Fi troubleshooting guide. Which symptom "
                        "best describes your problem? Do not share "
                        "passwords or authentication codes."
                    ),
                    buttons=[
                        {
                            "title": "Cannot connect to campus Wi-Fi",
                            "payload": '/inform{"error_type":"connection failure"}'
                        },
                        {
                            "title": "Connected but no internet",
                            "payload": '/inform{"error_type":"no internet"}'
                        },
                        {
                            "title": "Wi-Fi keeps disconnecting",
                            "payload": '/inform{"error_type":"frequent disconnection"}'
                        },
                        {
                            "title": "Password or authentication rejected",
                            "payload": '/inform{"error_type":"authentication failure"}'
                        },
                    ],
                )
            elif category in ("lms", "av") and not symptom:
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
                        {
                            "title": title,
                            "payload": f'/inform{{"error_type":"{value}"}}'
                        }
                        for title, value in options
                    ],
                )

            elif category in ("wifi", "lms", "av"):
                service_name = {
                    "wifi": "Wi-Fi",
                    "lms": "learning-platform",
                    "av": "audio/video",
                }.get(category, "IT")

                dispatcher.utter_message(
                    text=(
                        f"I recognised your {service_name} issue, but "
                        f"I cannot verify this guidance in the local "
                        f"knowledge base for "
                        f"{device or 'this device'} and the selected "
                        f"symptom. "
                        "I will not provide instructions for a different "
                        "device. You can clarify the symptom or request "
                        "simulated human support."
                    )
                )
            else:
                dispatcher.utter_message(
                    text=(
                        "I cannot verify this guidance in the local "
                        "knowledge base. Please describe the exact "
                        "symptom or error message. Do not include passwords "
                        "or authentication codes."
                    )
                )

            return [
                SlotSet("original_issue", original_issue),
                SlotSet(
                    "clarification_pending",
                    category in ("wifi", "lms", "av") and not symptom
                ),
                SlotSet("kb_found", False),
                SlotSet("kb_steps", None),
                SlotSet("step_index", 0.0),
                SlotSet("kb_source", None),
                SlotSet("kb_title", None),
                SlotSet("attempted_steps", []),
                FollowupAction("action_listen"),
            ]

        steps = article.get("steps", [])

        if not isinstance(steps, list) or not steps:
            dispatcher.utter_message(
                text="The matching article currently has no troubleshooting steps."
            )
            return [
                SlotSet("kb_found", False),
                SlotSet("kb_steps", None),
            ]

        dispatcher.utter_message(
            text=f"I found a relevant guide: {article.get('title', 'Campus IT guide')}."
        )

        return [
            SlotSet("original_issue", original_issue),
            SlotSet("clarification_pending", False),
            SlotSet("kb_found", True),
            SlotSet("kb_steps", steps),
            SlotSet("step_index", 0.0),
            SlotSet("attempted_steps", []),
            SlotSet("kb_source", article.get(
                "source", "Local campus IT knowledge base"
            )),
            SlotSet("kb_title", article.get("title", "Campus IT guide")),
            FollowupAction("action_run_next_step"),
        ]


class ActionRunNextStep(Action):
    """Display one step and advance only after user confirmation."""

    def name(self):
        return "action_run_next_step"

    def run(self, dispatcher, tracker, domain):
        steps = tracker.get_slot("kb_steps") or []
        if not tracker.get_slot("kb_found") or not steps:
            dispatcher.utter_message(
                text=(
                    "I do not have a confirmed troubleshooting guide yet. "
                    "Please provide more details about the issue."
                )
            )
            return [FollowupAction("action_listen")]

        try:
            step_index = int(tracker.get_slot("step_index") or 0)
        except (TypeError, ValueError):
            step_index = 0

        attempted_steps = list(tracker.get_slot("attempted_steps") or [])

        latest = getattr(tracker, "latest_message", {}) or {}
        latest_intent = (latest.get("intent") or {}).get("name", "")

        # Only mark a step as attempted when the user confirms completion.
        if latest_intent == "step_completed":
            if 0 <= step_index < len(steps):
                completed_step = steps[step_index]
                if completed_step not in attempted_steps:
                    attempted_steps.append(completed_step)
                step_index += 1

        if step_index >= len(steps):
            dispatcher.utter_message(
                text=(
                    "You have completed the available troubleshooting "
                    "steps. Did these steps resolve your issue?"
                ),
                buttons=[
                    {
                        "title": "Yes, the issue is resolved",
                        "payload": "/issue_resolved"
                    },
                    {
                        "title": "No, the issue is still unresolved",
                        "payload": "/issue_not_resolved"
                    },
                ]
            )
            return [
                SlotSet("attempted_steps", attempted_steps),
                SlotSet("step_index", float(step_index)),
                FollowupAction("action_listen"),
            ]

        step = steps[step_index]
        source = tracker.get_slot("kb_source")
        title = tracker.get_slot("kb_title") or "Campus IT guide"
        dispatcher.utter_message(
            json_message={
                "type": "solution_card",
                "title": title,
                "source": source or "Local demonstration knowledge base",
                "step": step,
                "text": f"Step {step_index + 1}: {step}",
                "step_number": step_index + 1,
                "step_count": len(steps),
                "demonstration_data": True,
            },
        )

        dispatcher.utter_message(
            text="When you have tried this instruction, tell me that you completed the step.",
            buttons=[
                {
                    "title": "I completed this step",
                    "payload": "/step_completed"
                }
            ],
        )

        return [
            SlotSet("attempted_steps", attempted_steps),
            SlotSet("step_index", float(step_index)),
            FollowupAction("action_listen"),
        ]


class ActionAskTicketConsent(Action):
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
        dispatcher.utter_message(text="\n".join(lines))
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


class ActionDeclineSupportTicket(Action):
    """Record that the user declined simulated ticket creation."""

    def name(self):
        return "action_decline_support_ticket"

    def run(self, dispatcher, tracker, domain):
        dispatcher.utter_message(
            text="No support ticket has been created. You can continue troubleshooting whenever you wish."
        )
        return [
            SlotSet("ticket_consent_pending", False),
            SlotSet("ticket_consent", False),
        ]


class ActionCreateSupportTicket(Action):
    """Create a simulated ticket only after an explicit request."""

    def name(self):
        return "action_create_support_ticket"

    def run(self, dispatcher, tracker, domain):
        latest = getattr(tracker, "latest_message", {}) or {}
        latest_intent = (latest.get("intent") or {}).get("name", "")
        pending = tracker.get_slot("ticket_consent_pending") is True

        if latest_intent == "affirm" and pending:
            consent_method = "affirmative_response_to_consent_prompt"
        else:
            dispatcher.utter_message(
                text=(
                    "I will not create a support record without showing you "
                    "the summary first and receiving your consent."
                )
            )
            return []

        DATA_DIR.mkdir(parents=True, exist_ok=True)

        ticket_reference = "CIT-" + uuid.uuid4().hex[:8].upper()

        issue = (
            tracker.get_slot("original_issue")
            or tracker.get_slot("error_type")
            or tracker.get_slot("service")
            or "Campus IT issue"
        )

        issue = redact_sensitive_text(issue)
        device = redact_sensitive_text(
            tracker.get_slot("device") or "Not specified"
        )
        service_value = tracker.get_slot("service")
        service = (
            redact_sensitive_text(service_value)
            if service_value is not None
            else None
        )
        error_type_value = tracker.get_slot("error_type")
        error_type = (
            redact_sensitive_text(error_type_value)
            if error_type_value is not None
            else None
        )

        attempted_steps = tracker.get_slot("attempted_steps") or []
        safe_steps = [
            redact_sensitive_text(step)
            for step in attempted_steps
            if isinstance(step, str)
        ]

        consent_at = datetime.now(timezone.utc).isoformat()

        ticket = {
            "reference": ticket_reference,
            "created_at": consent_at,
            "consent_obtained": True,
            "consent_at": consent_at,
            "consent_method": consent_method,
            "issue": issue,
            "service": service,
            "error_type": error_type,
            "summary": {
                "issue": issue,
                "service": service,
                "device": device,
                "symptom": error_type or "",
                "article": redact_sensitive_text(tracker.get_slot("kb_title") or ""),
                "steps_attempted": safe_steps,
                "outcome": "Unresolved - simulated handover requested",
            },
            "device": device,
            "article": redact_sensitive_text(
                tracker.get_slot("kb_title") or ""
            ),
            "steps_attempted": safe_steps,
            "outcome": "Unresolved - simulated handover requested",
            "status": "Simulated - not sent to IT staff",
        }

        tickets = []

        if TICKETS_FILE.exists():
            try:
                with open(TICKETS_FILE, "r", encoding="utf-8") as file:
                    existing_data = json.load(file)
                if isinstance(existing_data, list):
                    tickets = existing_data
            except (json.JSONDecodeError, OSError):
                dispatcher.utter_message(
                    text=(
                        "The existing ticket file could not be read safely. "
                        "No ticket was created."
                    )
                )
                return []

        tickets.append(ticket)

        try:
            with open(TICKETS_FILE, "w", encoding="utf-8") as file:
                json.dump(tickets, file, indent=4, ensure_ascii=False)
        except OSError:
            dispatcher.utter_message(
                text="I could not save the simulated support ticket locally."
            )
            return []

        dispatcher.utter_message(
            text=(
                f"Your simulated support ticket has been created. "
                f"Reference: {ticket_reference}. Status: Simulated."
            )
        )

        return [
            SlotSet("ticket_reference", ticket_reference),
            SlotSet("ticket_consent", True),
            SlotSet("ticket_consent_pending", False),
        ]


class ActionResetConversation(Action):
    """Reset troubleshooting and ticket information."""

    def name(self):
        return "action_reset_conversation"

    def run(self, dispatcher, tracker, domain):
        return [
            SlotSet("service", None),
            SlotSet("device", None),
            SlotSet("error_type", None),
            SlotSet("original_issue", None),
            SlotSet("kb_steps", None),
            SlotSet("step_index", 0.0),
            SlotSet("attempted_steps", []),
            SlotSet("kb_source", None),
            SlotSet("kb_title", None),
            SlotSet("kb_found", False),
            SlotSet("clarification_pending", False),
            SlotSet("ticket_reference", None),
            SlotSet("ticket_consent", False),
            SlotSet("ticket_consent_pending", False),
        ]