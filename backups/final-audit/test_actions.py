
import json

from actions import actions


class MockDispatcher:
    def __init__(self):
        self.messages = []

    def utter_message(self, text=None, **kwargs):
        self.messages.append(text)


class MockTracker:
    def __init__(self, slots=None, text="", intent="wifi_issue"):
        self.slots = slots or {}
        self.events = []
        self.latest_message = {
            "text": text,
            "intent": {"name": intent}
        }

    def get_slot(self, key):
        return self.slots.get(key)


def get_slot_events(result):
    return {
        event["name"]: event["value"]
        for event in result
        if isinstance(event, dict) and event.get("event") == "slot"
    }


def sample_article():
    return {
        "id": "wifi001",
        "title": "Fix Wi-Fi connection",
        "category": "wifi",
        "device": "windows laptop",
        "error_type": "connection failure",
        "keywords": ["wifi", "connection"],
        "steps": [
            "Check Wi-Fi is enabled.",
            "Restart the device.",
            "Reconnect to campus Wi-Fi."
        ],
        "source": "Campus IT"
    }


def test_load_knowledge_base():
    assert isinstance(actions.load_knowledge_base(), list)


def test_load_knowledge_base_missing_file(monkeypatch, tmp_path):
    monkeypatch.setattr(
        actions,
        "KNOWLEDGE_BASE_FILE",
        tmp_path / "missing.json"
    )
    assert actions.load_knowledge_base() == []


def test_find_best_article(monkeypatch):
    monkeypatch.setattr(
        actions, "load_knowledge_base",
        lambda: [sample_article()]
    )

    result = actions.find_best_article(
        "wifi",
        "Windows laptop",
        "connection failure",
        "Wi-Fi connection failure",
        "wifi_issue"
    )

    assert result["id"] == "wifi001"


def test_find_best_article_no_match(monkeypatch):
    monkeypatch.setattr(
        actions, "load_knowledge_base",
        lambda: []
    )

    assert actions.find_best_article(
        "wifi", "Windows", "unknown"
    ) is None


def test_search_knowledge_base_success(monkeypatch):
    monkeypatch.setattr(
        actions,
        "find_best_article",
        lambda *args: sample_article()
    )

    dispatcher = MockDispatcher()
    tracker = MockTracker({
        "service": "wifi",
        "device": "Windows laptop",
        "error_type": "connection failure"
    })

    result = actions.ActionSearchKnowledgeBase().run(
        dispatcher, tracker, {}
    )

    assert "relevant guide" in dispatcher.messages[0].lower()

    slots = get_slot_events(result)
    followups = [
        event for event in result
        if isinstance(event, dict)
        and event.get("event") == "followup"
    ]

    assert slots["kb_steps"] == sample_article()["steps"]
    assert slots["kb_found"] is True
    assert slots["step_index"] == 0.0
    assert len(followups) == 1
    assert followups[0]["name"] == "action_run_next_step"


def test_search_knowledge_base_no_match(monkeypatch):
    monkeypatch.setattr(
        actions, "find_best_article",
        lambda *args: None
    )

    dispatcher = MockDispatcher()
    tracker = MockTracker()

    result = actions.ActionSearchKnowledgeBase().run(
        dispatcher, tracker, {}
    )

    assert "could not identify" in dispatcher.messages[0].lower()

    slots = get_slot_events(result)

    assert slots["kb_found"] is False
    assert slots["kb_steps"] is None


def test_run_next_step():
    dispatcher = MockDispatcher()

    tracker = MockTracker({
        "kb_found": True,
        "kb_steps": sample_article()["steps"],
        "step_index": 0,
        "kb_source": "Campus IT"
    })

    result = actions.ActionRunNextStep().run(
        dispatcher, tracker, {}
    )

    assert "Step 1:" in dispatcher.messages[0]

    slots = get_slot_events(result)
    assert slots["step_index"] == 1.0


def test_run_next_step_without_steps():
    dispatcher = MockDispatcher()

    tracker = MockTracker({
        "kb_found": False,
        "kb_steps": None
    })

    actions.ActionRunNextStep().run(
        dispatcher, tracker, {}
    )

    assert "confirmed troubleshooting guide" in dispatcher.messages[0]


def test_run_next_step_at_end():
    dispatcher = MockDispatcher()
    steps = sample_article()["steps"]

    tracker = MockTracker({
        "kb_found": True,
        "kb_steps": steps,
        "step_index": len(steps)
    })

    actions.ActionRunNextStep().run(
        dispatcher, tracker, {}
    )

    assert "end" in dispatcher.messages[0].lower()


def test_create_support_ticket(monkeypatch, tmp_path):
    monkeypatch.setattr(actions, "DATA_DIR", tmp_path)
    monkeypatch.setattr(
        actions,
        "TICKETS_FILE",
        tmp_path / "support_tickets.json"
    )

    dispatcher = MockDispatcher()

    tracker = MockTracker({
        "original_issue": "Wi-Fi not working",
        "service": "wifi",
        "device": "Windows laptop",
        "kb_title": "Fix Wi-Fi",
        "attempted_steps": ["Restarted Wi-Fi"]
    })

    result = actions.ActionCreateSupportTicket().run(
        dispatcher, tracker, {}
    )

    slots = get_slot_events(result)

    assert "ticket_reference" in slots

    with open(actions.TICKETS_FILE, encoding="utf-8") as file:
        tickets = json.load(file)

    assert len(tickets) == 1
    assert tickets[0]["status"] == "Simulated - not sent to IT staff"


def test_reset_conversation():
    dispatcher = MockDispatcher()
    tracker = MockTracker()

    result = actions.ActionResetConversation().run(
        dispatcher, tracker, {}
    )

    slots = get_slot_events(result)

    assert slots["kb_found"] is False
    assert slots["service"] is None
    assert slots["ticket_reference"] is None
