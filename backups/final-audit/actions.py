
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
    """Load the local knowledge base safely."""
    if not KNOWLEDGE_BASE_FILE.exists():
        return []

    try:
        with open(KNOWLEDGE_BASE_FILE, "r", encoding="utf-8") as file:
            data = json.load(file)
        return data if isinstance(data, list) else []
    except (json.JSONDecodeError, OSError):
        return []


def normalise(value):
    """Normalise text for comparison."""
    value = str(value or "").lower().strip()
    value = value.replace("wi-fi", "wifi")
    value = value.replace("wi fi", "wifi")
    value = re.sub(r"[^a-z0-9\s]", " ", value)
    return re.sub(r"\s+", " ", value).strip()


def get_original_issue(tracker):
    """Use the latest user message rather than a stale saved issue."""
    latest = getattr(tracker, "latest_message", {}) or {}
    latest_text = latest.get("text", "").strip()

    if latest_text:
        return latest_text

    saved_issue = tracker.get_slot("original_issue")
    if saved_issue:
        return str(saved_issue)

    return ""

def detect_category(service, original_issue, intent):
    """Prioritise the current issue over previously stored service slots."""
    text = normalise(original_issue)

    if any(word in text for word in [
        "wifi", "wireless", "internet", "network", "eduroam"
    ]):
        return "wifi"

    if any(word in text for word in [
        "lms", "learning", "course", "assignment",
        "student portal", "online classroom"
    ]):
        return "lms"

    if any(word in text for word in [
        "audio", "sound", "microphone", "mic",
        "camera", "webcam", "speaker", "headset",
        "projector", "video", "meeting"
    ]):
        return "av"

    if intent in ("wifi_issue", "lms_issue", "av_issue"):
        return {
            "wifi_issue": "wifi",
            "lms_issue": "lms",
            "av_issue": "av"
        }[intent]

    return normalise(service)

def normalise_device(device, original_issue):
    """Recognise common device and operating-system descriptions."""
    text = normalise(f"{device or ''} {original_issue or ''}")

    if "iphone" in text or "ios" in text:
        return "iphone"

    if "android" in text:
        return "android phone"

    if any(word in text for word in [
        "macbook", "macos", "mac os", "imac"
    ]):
        return "mac"

    if "windows" in text or "win 11" in text or "win 10" in text:
        if "laptop" in text:
            return "windows laptop"
        return "windows"

    if "laptop" in text:
        return "laptop"

    return normalise(device)


def detect_symptom(error_type, original_issue):
    """Map common user descriptions to knowledge-base symptoms."""
    text = normalise(f"{error_type or ''} {original_issue or ''}")

    patterns = {
        "connection failure": [
            "cannot connect", "cant connect", "unable to connect",
            "not connecting", "connection failed", "connection failure"
        ],
        "no internet": [
            "no internet", "internet not working",
            "connected but no internet", "no network access"
        ],
        "frequent disconnection": [
            "keeps disconnecting", "frequently disconnects",
            "keeps dropping", "unstable connection"
        ],
        "authentication failure": [
            "authentication failure", "incorrect wifi password",
            "wrong password", "password rejected", "authentication error"
        ],
        "access failure": [
            "access denied", "cannot access", "cant access",
            "unable to access", "login failed", "cannot log in"
        ],
        "page loading failure": [
            "not loading", "cannot load", "cant load",
            "page will not load", "page not opening"
        ],
        "login loop": [
            "login loop", "keeps logging in",
            "redirected to login", "repeated login"
        ],
        "upload failure": [
            "cannot upload", "cant upload", "upload failed",
            "assignment submission failed"
        ],
        "blank page": [
            "blank page", "white screen", "empty page"
        ],
        "microphone failure": [
            "microphone not working", "mic not working",
            "cannot use microphone", "microphone problem"
        ],
        "camera not detected": [
            "camera not detected", "webcam not detected",
            "camera not recognised", "camera not working"
        ],
        "no audio": [
            "no audio", "no sound", "cannot hear",
            "cant hear", "speakers not working"
        ]
    }

    for symptom, phrases in patterns.items():
        if any(phrase in text for phrase in phrases):
            return symptom

    return normalise(error_type)


def similarity(a, b):
    """Return a fuzzy text similarity score."""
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
    """Find the most relevant article using several evidence sources."""
    articles = load_knowledge_base()

    if not articles:
        return None

    category = detect_category(service, original_issue, intent)
    device = normalise_device(device, original_issue)
    symptom = detect_symptom(error_type, original_issue)
    issue_text = normalise(original_issue)

    candidates = []

    for article in articles:
        score = 0

        article_category = normalise(article.get("category"))
        article_device = normalise(article.get("device"))
        article_error = normalise(article.get("error_type"))
        title = normalise(article.get("title"))

        keywords = [
            normalise(keyword)
            for keyword in article.get("keywords", [])
        ]

        if category and category == article_category:
            score += 5
        elif category:
            continue

        if device and device in article_device:
            score += 4
        elif device == "laptop" and "laptop" in article_device:
            score += 2

        if symptom and symptom == article_error:
            score += 5
        elif symptom and similarity(symptom, article_error) >= 0.8:
            score += 2

        for keyword in keywords:
            if keyword and keyword in issue_text:
                score += 1

        if title and issue_text:
            title_words = set(title.split())
            issue_words = set(issue_text.split())
            overlap = title_words.intersection(issue_words)
            score += min(len(overlap), 4) * 0.5

        candidates.append((score, article))

    candidates.sort(key=lambda item: item[0], reverse=True)

    if not candidates or candidates[0][0] < 6:
        return None

    best_score, best_article = candidates[0]

    if len(candidates) > 1:
        second_score = candidates[1][0]

        if best_score - second_score < 1:
            return None

    return best_article


class ActionSearchKnowledgeBase(Action):
    """Search the local campus IT knowledge base."""

    def name(self):
        return "action_search_knowledge_base"

    def run(self, dispatcher, tracker, domain):
        service = tracker.get_slot("service")
        device = tracker.get_slot("device")
        error_type = tracker.get_slot("error_type")
        original_issue = get_original_issue(tracker)

        intent = (
            tracker.latest_message.get("intent", {}).get("name", "")
        )

        if not original_issue:
            original_issue = tracker.latest_message.get("text", "")

        article = find_best_article(
            service,
            device,
            error_type,
            original_issue,
            intent
        )

        if article is None:
            dispatcher.utter_message(
                text=(
                    "I could not identify a sufficiently reliable "
                    "troubleshooting guide. Could you describe the "
                    "specific problem, such as the error message "
                    "or what happens when you try?"
                )
            )

            return [
                SlotSet("original_issue", original_issue),
                SlotSet("kb_found", False),
                SlotSet("kb_steps", None),
                SlotSet("step_index", 0.0),
                SlotSet("kb_source", None),
                SlotSet("kb_title", None),
                SlotSet("attempted_steps", [])
            ]

        steps = article.get("steps", [])

        if not isinstance(steps, list) or not steps:
            dispatcher.utter_message(
                text=(
                    "The matching article does not currently "
                    "contain troubleshooting steps."
                )
            )

            return [
                SlotSet("kb_found", False),
                SlotSet("kb_steps", None)
            ]

        dispatcher.utter_message(
            text=(
                f"I found a relevant guide: "
                f"{article.get('title', 'Campus IT guide')}."
            )
        )

        return [
            SlotSet("original_issue", original_issue),
            SlotSet("kb_found", True),
            SlotSet("kb_steps", steps),
            SlotSet("step_index", 0.0),
            SlotSet("attempted_steps", []),
            SlotSet(
                "kb_source",
                article.get(
                    "source",
                    "Local campus IT knowledge base"
                )
            ),
            SlotSet(
                "kb_title",
                article.get("title", "Campus IT guide")
            ),
            FollowupAction("action_run_next_step")
        ]


class ActionRunNextStep(Action):
    """Present troubleshooting steps one at a time."""

    def name(self):
        return "action_run_next_step"

    def run(self, dispatcher, tracker, domain):
        steps = tracker.get_slot("kb_steps") or []

        if not tracker.get_slot("kb_found") or not steps:
            dispatcher.utter_message(
                text=(
                    "I do not have a confirmed troubleshooting "
                    "guide yet. Please provide more details "
                    "about the issue."
                )
            )
            return []

        step_index = int(tracker.get_slot("step_index") or 0)

        if step_index >= len(steps):
            dispatcher.utter_message(
                text=(
                    "You have reached the end of the available "
                    "troubleshooting steps."
                )
            )
            return []

        step = steps[step_index]

        dispatcher.utter_message(
            text=f"Step {step_index + 1}: {step}"
        )

        source = tracker.get_slot("kb_source")

        if source:
            dispatcher.utter_message(text=f"Source: {source}")

        return [
            SlotSet("step_index", float(step_index + 1))
        ]


class ActionCreateSupportTicket(Action):
    """Create a simulated local support ticket."""

    def name(self):
        return "action_create_support_ticket"

    def run(self, dispatcher, tracker, domain):
        DATA_DIR.mkdir(parents=True, exist_ok=True)

        ticket_reference = "CIT-" + uuid.uuid4().hex[:8].upper()

        issue = (
            tracker.get_slot("original_issue")
            or tracker.get_slot("error_type")
            or tracker.get_slot("service")
            or "Campus IT issue"
        )

        device = tracker.get_slot("device") or "Not specified"
        attempted_steps = tracker.get_slot("attempted_steps") or []

        ticket = {
            "reference": ticket_reference,
            "created_at": datetime.now(timezone.utc).isoformat(),
            "issue": issue,
            "service": tracker.get_slot("service"),
            "device": device,
            "article": tracker.get_slot("kb_title"),
            "steps_attempted": attempted_steps,
            "outcome": "Unresolved - simulated handover requested",
            "status": "Simulated - not sent to IT staff"
        }

        tickets = []

        if TICKETS_FILE.exists():
            try:
                with open(
                    TICKETS_FILE, "r", encoding="utf-8"
                ) as file:
                    existing_data = json.load(file)

                if isinstance(existing_data, list):
                    tickets = existing_data

            except (json.JSONDecodeError, OSError):
                tickets = []

        tickets.append(ticket)

        try:
            with open(
                TICKETS_FILE, "w", encoding="utf-8"
            ) as file:
                json.dump(
                    tickets,
                    file,
                    indent=4,
                    ensure_ascii=False
                )

        except OSError:
            dispatcher.utter_message(
                text=(
                    "I could not save the simulated support "
                    "ticket locally."
                )
            )
            return []

        dispatcher.utter_message(
            text=(
                f"Your simulated support ticket has been created. "
                f"Reference: {ticket_reference}. "
                "It is stored locally and has NOT been sent "
                "to real IT staff."
            )
        )

        return [
            SlotSet("ticket_reference", ticket_reference)
        ]


class ActionResetConversation(Action):
    """Reset troubleshooting information."""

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
            SlotSet("ticket_reference", None)
        ]
