import json

from actions import actions


class MockDispatcher:
    def __init__(self):
        self.messages = []
        self.buttons = []

    def utter_message(self, text=None, **kwargs):
        self.messages.append(text)
        self.buttons.append(kwargs.get("buttons", []))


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


def test_load_knowledge_base_rejects_malformed_records(monkeypatch, tmp_path):
    kb_file = tmp_path / "knowledge_base.json"
    kb_file.write_text(
        json.dumps([
            {"id": "missing-required-fields"},
            {"id": "bad-steps", "title": "Bad", "category": "wifi",
             "device": "Any", "error_type": "connection failure",
             "keywords": ["wifi"], "steps": [None],
             "source": "Test", "last_reviewed": "2026-12-28"}
        ]),
        encoding="utf-8"
    )
    monkeypatch.setattr(actions, "KNOWLEDGE_BASE_FILE", kb_file)

    assert actions.load_knowledge_base() == []


def test_find_best_article(monkeypatch):
    monkeypatch.setattr(
        actions,
        "load_knowledge_base",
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
        actions,
        "load_knowledge_base",
        lambda: []
    )

    assert actions.find_best_article(
        "wifi",
        "Windows",
        "unknown"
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
        dispatcher,
        tracker,
        {}
    )

    assert "relevant guide" in dispatcher.messages[0].lower()

    slots = get_slot_events(result)
    followups = [
        event for event in result
        if isinstance(event, dict)
        and event.get("event") == "followup"
    ]

    assert slots["kb_steps"] == sample_article()["steps"]
    assert slots["clarification_pending"] is False
    assert slots["kb_found"] is True
    assert slots["step_index"] == 0.0
    assert slots["attempted_steps"] == []
    assert len(followups) == 1
    assert followups[0]["name"] == "action_run_next_step"


def test_search_knowledge_base_no_match(monkeypatch):
    monkeypatch.setattr(
        actions,
        "find_best_article",
        lambda *args: None
    )

    dispatcher = MockDispatcher()
    tracker = MockTracker()

    result = actions.ActionSearchKnowledgeBase().run(
        dispatcher,
        tracker,
        {}
    )

    assert "one more detail" in dispatcher.messages[0].lower()

    slots = get_slot_events(result)

    assert slots["clarification_pending"] is True
    assert slots["kb_found"] is False
    assert slots["kb_steps"] is None
    assert slots["step_index"] == 0.0
    assert len(dispatcher.buttons[0]) == 4
    assert dispatcher.buttons[0][0]["payload"] == (
        '/inform{"error_type":"connection failure"}'
    )


def test_search_knowledge_base_shows_lms_clarification(monkeypatch):
    monkeypatch.setattr(
        actions,
        "find_best_article",
        lambda *args: None
    )

    dispatcher = MockDispatcher()
    tracker = MockTracker(
        slots={
            "service": "lms",
            "device": "Android phone",
            "error_type": None,
            "original_issue": "The learning platform is not working"
        },
        intent="lms_issue"
    )

    result = actions.ActionSearchKnowledgeBase().run(
        dispatcher,
        tracker,
        {}
    )

    slots = get_slot_events(result)
    titles = [button["title"] for button in dispatcher.buttons[0]]

    assert slots["clarification_pending"] is True
    assert "Unable to log in or access the platform" in titles
    assert "Course page or materials will not load" in titles


def test_tolerant_fallback_recognises_all_three_categories():
    cases = [
        ("my wifi is not wroking", "wifi"),
        ("my lerning platform wont loade", "lms"),
        ("my micophone is not woking", "av"),
        ("LMS NOT WORKING", "lms"),
        ("my student portal not working", "lms"),
    ]

    for text, expected in cases:
        dispatcher = MockDispatcher()
        tracker = MockTracker(text=text, intent="nlu_fallback")
        result = actions.ActionHandleFallback().run(
            dispatcher, tracker, {}
        )
        slots = get_slot_events(result)
        assert slots["service"] == expected
        assert len(dispatcher.buttons[-1]) == 4


def test_tolerant_fallback_recognises_general_greeting():
    dispatcher = MockDispatcher()
    tracker = MockTracker(text="helo", intent="nlu_fallback")

    result = actions.ActionHandleFallback().run(
        dispatcher, tracker, {}
    )

    assert any("Hello!" in message for message in dispatcher.messages if message)
    assert get_slot_events(result)["clarification_pending"] is True


def test_tolerant_fallback_recognises_restart_typo():
    dispatcher = MockDispatcher()
    tracker = MockTracker(text="restar this chat", intent="nlu_fallback")

    result = actions.ActionHandleFallback().run(
        dispatcher, tracker, {}
    )

    assert any("start again" in message.lower()
               for message in dispatcher.messages if message)
    slots = get_slot_events(result)
    assert slots["service"] is None
    assert slots["device"] is None


def test_run_next_step_does_not_advance_without_confirmation():
    dispatcher = MockDispatcher()

    tracker = MockTracker({
        "kb_found": True,
        "kb_steps": sample_article()["steps"],
        "step_index": 0,
        "attempted_steps": [],
        "kb_source": "Campus IT"
    })

    result = actions.ActionRunNextStep().run(
        dispatcher,
        tracker,
        {}
    )

    assert "Step 1:" in dispatcher.messages[0]
    assert any("completed the step" in message.lower()
               for message in dispatcher.messages if message)

    slots = get_slot_events(result)

    assert slots["step_index"] == 0.0
    assert slots["attempted_steps"] == []


def test_run_next_step_advances_after_confirmation():
    dispatcher = MockDispatcher()
    steps = sample_article()["steps"]

    tracker = MockTracker(
        slots={
            "kb_found": True,
            "kb_steps": steps,
            "step_index": 0,
            "attempted_steps": [],
            "kb_source": "Campus IT"
        },
        intent="step_completed"
    )

    result = actions.ActionRunNextStep().run(
        dispatcher,
        tracker,
        {}
    )

    assert "Step 2:" in dispatcher.messages[0]

    slots = get_slot_events(result)

    assert slots["step_index"] == 1.0
    assert slots["attempted_steps"] == [steps[0]]


def test_run_next_step_without_steps():
    dispatcher = MockDispatcher()

    tracker = MockTracker({
        "kb_found": False,
        "kb_steps": None
    })

    actions.ActionRunNextStep().run(
        dispatcher,
        tracker,
        {}
    )

    assert "confirmed troubleshooting guide" in dispatcher.messages[0]


def test_run_next_step_at_end():
    dispatcher = MockDispatcher()
    steps = sample_article()["steps"]

    tracker = MockTracker({
        "kb_found": True,
        "kb_steps": steps,
        "step_index": len(steps),
        "attempted_steps": steps
    })

    actions.ActionRunNextStep().run(
        dispatcher,
        tracker,
        {}
    )

    assert any(
        "completed the available troubleshooting steps" in message.lower()
        for message in dispatcher.messages
        if message
    )
    assert any(
        "resolve your issue" in message.lower()
        for message in dispatcher.messages
        if message
    )


def test_ask_ticket_consent_sets_pending_slot():
    dispatcher = MockDispatcher()
    tracker = MockTracker()

    result = actions.ActionAskTicketConsent().run(
        dispatcher, tracker, {}
    )

    slots = get_slot_events(result)
    assert slots["ticket_consent_pending"] is True
    assert slots["ticket_consent"] is False
    assert any("reply yes or no" in message.lower()
               for message in dispatcher.messages if message)


def test_decline_ticket_does_not_create_ticket():
    dispatcher = MockDispatcher()
    tracker = MockTracker(
        slots={"ticket_consent_pending": True},
        intent="deny"
    )

    result = actions.ActionDeclineSupportTicket().run(
        dispatcher, tracker, {}
    )

    slots = get_slot_events(result)
    assert slots["ticket_consent_pending"] is False
    assert slots["ticket_consent"] is False


def test_create_support_ticket_requires_explicit_request(
    monkeypatch,
    tmp_path
):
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
        "device": "Windows laptop"
    })

    result = actions.ActionCreateSupportTicket().run(
        dispatcher,
        tracker,
        {}
    )

    assert result == []
    assert any(
        "without your explicit permission" in message.lower()
        for message in dispatcher.messages
        if message
    )
    assert not actions.TICKETS_FILE.exists()


def test_create_support_ticket_after_explicit_request(
    monkeypatch,
    tmp_path
):
    monkeypatch.setattr(actions, "DATA_DIR", tmp_path)
    monkeypatch.setattr(
        actions,
        "TICKETS_FILE",
        tmp_path / "support_tickets.json"
    )

    dispatcher = MockDispatcher()

    tracker = MockTracker(
        slots={
            "original_issue": "Wi-Fi not working",
            "service": "wifi",
            "device": "Windows laptop",
            "kb_title": "Fix Wi-Fi",
            "attempted_steps": ["Restarted Wi-Fi"]
        },
        intent="create_ticket"
    )

    result = actions.ActionCreateSupportTicket().run(
        dispatcher,
        tracker,
        {}
    )

    slots = get_slot_events(result)

    assert "ticket_reference" in slots
    assert slots["ticket_consent"] is True

    with open(actions.TICKETS_FILE, encoding="utf-8") as file:
        tickets = json.load(file)

    assert len(tickets) == 1
    assert tickets[0]["status"] == "Simulated - not sent to IT staff"
    assert tickets[0]["reference"] == slots["ticket_reference"]
    assert tickets[0]["consent_obtained"] is True
    assert tickets[0]["consent_at"]
    assert tickets[0]["consent_method"] == "explicit_ticket_request"


def test_create_support_ticket_redacts_sensitive_information(
    monkeypatch,
    tmp_path
):
    monkeypatch.setattr(actions, "DATA_DIR", tmp_path)
    monkeypatch.setattr(
        actions,
        "TICKETS_FILE",
        tmp_path / "support_tickets.json"
    )

    dispatcher = MockDispatcher()

    tracker = MockTracker(
        slots={
            "original_issue": "Wi-Fi is unavailable",
            "service": "wifi",
            "device": "Windows laptop",
            "error_type": "password is Secret123",
            "kb_title": "Fix Wi-Fi",
            "attempted_steps": [
                "Enter verification code: 123456"
            ]
        },
        intent="create_ticket"
    )

    actions.ActionCreateSupportTicket().run(
        dispatcher,
        tracker,
        {}
    )

    with open(actions.TICKETS_FILE, encoding="utf-8") as file:
        tickets = json.load(file)

    saved_text = json.dumps(tickets)

    assert "Secret123" not in saved_text
    assert "123456" not in saved_text
    assert "[REDACTED]" in saved_text
    assert tickets[0]["error_type"] == "[REDACTED]"


def test_reset_conversation():
    dispatcher = MockDispatcher()
    tracker = MockTracker()

    result = actions.ActionResetConversation().run(
        dispatcher,
        tracker,
        {}
    )

    slots = get_slot_events(result)

    assert slots["kb_found"] is False
    assert slots["service"] is None
    assert slots["device"] is None
    assert slots["error_type"] is None
    assert slots["original_issue"] is None
    assert slots["ticket_reference"] is None
    assert slots["ticket_consent"] is False
    assert slots["attempted_steps"] == []
    assert slots["step_index"] == 0.0


def test_detect_projector_display_failure():
    result = actions.detect_symptom(
        "not displaying anything",
        "The classroom projector is not displaying anything"
    )

    assert result == "projector display failure"


def test_find_projector_article_for_windows_laptop(monkeypatch):
    projector_article = {
        "id": "av-projector-display",
        "title": "Projector not displaying anything",
        "category": "av",
        "device": "Any",
        "error_type": "projector display failure",
        "keywords": ["projector", "display", "screen", "blank"],
        "steps": ["Check that the projector is powered on."],
        "source": "Northbridge University IT Helpdesk - AV Guide"
    }

    monkeypatch.setattr(
        actions,
        "load_knowledge_base",
        lambda: [projector_article]
    )

    result = actions.find_best_article(
        None,
        "Windows laptop",
        "not displaying anything",
        "The classroom projector is not displaying anything",
        "av_issue"
    )

    assert result is not None
    assert result["id"] == "av-projector-display"
