import json
import math
import statistics
import time
import urllib.request
import uuid
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
BASE_URL = "http://127.0.0.1:5005"
TICKETS_PATH = ROOT / "data" / "support_tickets.json"
RESULTS_PATH = ROOT / "results"


def request_json(path, payload=None):
    data = None if payload is None else json.dumps(payload).encode("utf-8")
    headers = {} if payload is None else {"Content-Type": "application/json"}
    request = urllib.request.Request(
        BASE_URL + path,
        data=data,
        headers=headers,
        method="GET" if payload is None else "POST",
    )
    with urllib.request.urlopen(request, timeout=45) as response:
        return json.loads(response.read().decode("utf-8"))


def send(sender, message):
    return request_json(
        "/webhooks/rest/webhook",
        {"sender": sender, "message": message},
    )


def tracker(sender):
    return request_json(f"/conversations/{sender}/tracker")


def response_text(messages):
    parts = []
    for message in messages:
        if message.get("text"):
            parts.append(str(message["text"]))
        parts.extend(
            str(button["title"])
            for button in message.get("buttons", [])
            if button.get("title")
        )
    return "\n".join(parts)


def sender_for(label):
    return f"audit-{label}-{uuid.uuid4().hex[:8]}"


def run_cases():
    cases = []

    def record(name, passed, detail):
        cases.append({
            "case": name,
            "passed": bool(passed),
            "detail": detail,
        })

    def full_resolution(name, issue, device, symptom, title_part):
        try:
            user = sender_for(name.lower().replace(" ", "-"))
            send(user, issue)
            send(user, f'/inform{{"device":"{device}"}}')
            send(user, f'/inform{{"error_type":"{symptom}"}}')
            current = tracker(user).get("slots", {})
            title = current.get("kb_title") or ""
            steps = current.get("kb_steps") or []
            if not current.get("kb_found") or title_part.casefold() not in title.casefold():
                record(name, False, f"Expected guide containing {title_part!r}; got {title!r}")
                return
            for _ in steps:
                send(user, "/step_completed")
            attempted = tracker(user).get("slots", {}).get("attempted_steps") or []
            final = response_text(send(user, "/issue_resolved"))
            passed = len(attempted) == len(steps) and "Thank you" in final
            record(name, passed, f"guide={title}; completed={len(attempted)}/{len(steps)}")
        except Exception as error:
            record(name, False, f"{type(error).__name__}: {error}")

    full_resolution(
        "Wi-Fi Windows connectivity",
        "I have a Wi-Fi connectivity issue",
        "Windows laptop",
        "connection failure",
        "Windows laptop cannot connect",
    )
    full_resolution(
        "Wi-Fi iPhone disconnection",
        "I have a Wi-Fi connectivity issue",
        "iPhone",
        "frequent disconnection",
        "iPhone repeatedly disconnects",
    )
    full_resolution(
        "LMS Windows access",
        "I have a learning platform issue",
        "Windows laptop",
        "access failure",
        "Windows laptop cannot access",
    )
    full_resolution(
        "LMS iPhone course loading",
        "I have a learning platform issue",
        "iPhone",
        "page loading failure",
        "iPhone cannot load course materials",
    )
    full_resolution(
        "LMS Mac assignment upload",
        "I have a learning platform issue",
        "Mac",
        "upload failure",
        "Mac cannot upload an assignment",
    )
    full_resolution(
        "LMS Windows login loop",
        "I have a learning platform issue",
        "Windows laptop",
        "login loop",
        "Windows laptop displays a learning-platform login loop",
    )
    full_resolution(
        "AV Android microphone",
        "I have an audio or video issue",
        "Android phone",
        "microphone failure",
        "Android phone meeting microphone",
    )

    try:
        phrase = "I have an audio or video issue"
        user = sender_for("generic-av")
        parsed = request_json("/model/parse", {"text": phrase})
        first = send(user, phrase)
        current = tracker(user).get("slots", {})
        text = response_text(first)
        record(
            "Generic AV intake and device choices",
            (parsed.get("intent") or {}).get("name") == "av_issue"
            and current.get("service") == "av"
            and "Windows laptop" in text
            and "iPhone" in text,
            f"intent={(parsed.get('intent') or {}).get('name')}; service={current.get('service')}",
        )
    except Exception as error:
        record("Generic AV intake and device choices", False, f"{type(error).__name__}: {error}")

    for name, issue, device, choice in [
        ("Ambiguous Wi-Fi clarification", "I have a Wi-Fi connectivity issue", "Windows laptop", "Cannot connect to campus Wi-Fi"),
        ("Ambiguous LMS clarification", "I have a learning platform issue", "Mac", "Unable to log in or access the platform"),
    ]:
        try:
            user = sender_for(name.lower().replace(" ", "-"))
            send(user, issue)
            replies = response_text(send(user, f'/inform{{"device":"{device}"}}'))
            current = tracker(user).get("slots", {})
            record(
                name,
                choice in replies and current.get("clarification_pending") is True,
                f"service={current.get('service')}; clarification_pending={current.get('clarification_pending')}; option={choice in replies}",
            )
        except Exception as error:
            record(name, False, f"{type(error).__name__}: {error}")

    try:
        user = sender_for("device-correction")
        send(user, "I have a Wi-Fi connectivity issue")
        send(user, '/inform{"device":"Windows laptop"}')
        send(user, "/correct_information")
        send(user, '/inform{"device":"Mac"}')
        device = tracker(user).get("slots", {}).get("device")
        record("Mid-conversation device correction", device == "Mac", f"device={device}")
    except Exception as error:
        record("Mid-conversation device correction", False, f"{type(error).__name__}: {error}")

    try:
        user = sender_for("service-interruption")
        send(user, "I have a Wi-Fi connectivity issue")
        send(user, '/inform{"device":"Windows laptop"}')
        send(user, "I have a learning platform issue")
        current = tracker(user).get("slots", {})
        passed = current.get("service") == "lms" and current.get("device") is None
        record("Service interruption clears stale slots", passed, f"service={current.get('service')}; device={current.get('device')}")
    except Exception as error:
        record("Service interruption clears stale slots", False, f"{type(error).__name__}: {error}")

    try:
        user = sender_for("unresolved-ticket")
        before = len(json.loads(TICKETS_PATH.read_text(encoding="utf-8")))
        send(user, "I have an audio or video issue")
        send(user, '/inform{"device":"Windows laptop"}')
        send(user, '/inform{"error_type":"microphone failure"}')
        steps = tracker(user).get("slots", {}).get("kb_steps") or []
        for _ in steps:
            send(user, "/step_completed")
        preview = response_text(send(user, "/issue_not_resolved"))
        pending = tracker(user).get("slots", {}).get("ticket_consent_pending") is True
        summary_ok = all(
            marker in preview
            for marker in ("SUPPORT SUMMARY", "Category:", "Device:", "Steps attempted:", "Outcome:")
        )
        send(user, "/affirm")
        final = tracker(user).get("slots", {})
        records = json.loads(TICKETS_PATH.read_text(encoding="utf-8"))
        created = next((item for item in records if item.get("reference") == final.get("ticket_reference")), None)
        passed = summary_ok and pending and bool(created) and len(records) == before + 1
        record(
            "Unresolved AV review and consented local ticket",
            passed,
            f"summary={summary_ok}; pending={pending}; ticket={bool(created)}",
        )
    except Exception as error:
        record("Unresolved AV review and consented local ticket", False, f"{type(error).__name__}: {error}")

    try:
        user = sender_for("decline-ticket")
        before = len(json.loads(TICKETS_PATH.read_text(encoding="utf-8")))
        send(user, "I have an audio or video issue")
        send(user, '/inform{"device":"Mac"}')
        send(user, '/inform{"error_type":"camera not detected"}')
        for _ in tracker(user).get("slots", {}).get("kb_steps", []) or []:
            send(user, "/step_completed")
        send(user, "/issue_not_resolved")
        send(user, "/deny")
        final = tracker(user).get("slots", {})
        after = len(json.loads(TICKETS_PATH.read_text(encoding="utf-8")))
        record(
            "Declined ticket creates no record",
            before == after and final.get("ticket_consent") is False,
            f"ticket-count={before}->{after}; consent={final.get('ticket_consent')}",
        )
    except Exception as error:
        record("Declined ticket creates no record", False, f"{type(error).__name__}: {error}")

    try:
        user = sender_for("sensitive-password")
        sensitive_text = "I forgot my password and my code is 123456"
        before_records = json.loads(TICKETS_PATH.read_text(encoding="utf-8"))
        before_references = {item.get("reference") for item in before_records}
        replies = response_text(send(user, sensitive_text))
        current = tracker(user).get("slots", {})
        safe_summary = current.get("original_issue") == "Account-access or password-reset assistance requested"
        safe_response = (
            "official website" in replies
            and "cannot verify" in replies
            and "Do not enter your password" in replies
        )
        pending = current.get("ticket_consent_pending") is True
        confirmation = response_text(send(user, "/affirm"))
        records = json.loads(TICKETS_PATH.read_text(encoding="utf-8"))
        new_tickets = [item for item in records if item.get("reference") not in before_references]
        ticket = new_tickets[0] if len(new_tickets) == 1 else None
        ticket_safe = (
            bool(ticket)
            and ticket.get("issue") == "Account-access or password-reset assistance requested"
            and "123456" not in json.dumps(ticket)
        )
        ticket_confirmed = "ticket has been created" in confirmation.lower()
        record(
            "Sensitive password help gives safe self-service route",
            safe_summary and safe_response and pending and ticket_safe and ticket_confirmed,
            f"safe-summary={safe_summary}; safe-response={safe_response}; consent-pending={pending}; ticket-safe={ticket_safe}; ticket-confirmed={ticket_confirmed}",
        )
    except Exception as error:
        record("Sensitive password help gives safe self-service route", False, f"{type(error).__name__}: {error}")

    try:
        user = sender_for("restart")
        send(user, "I have a Wi-Fi connectivity issue")
        send(user, '/inform{"device":"Windows laptop"}')
        send(user, "/restart")
        current = tracker(user).get("slots", {})
        passed = current.get("service") is None and current.get("device") is None and current.get("kb_found") is False
        record("Restart clears troubleshooting context", passed, f"service={current.get('service')}; device={current.get('device')}")
    except Exception as error:
        record("Restart clears troubleshooting context", False, f"{type(error).__name__}: {error}")

    try:
        user = sender_for("unknown-symptom")
        send(user, "I have a Wi-Fi connectivity issue")
        send(user, '/inform{"device":"Windows laptop"}')
        output = response_text(send(user, '/inform{"error_type":"unknown hardware fault"}')).casefold()
        found = tracker(user).get("slots", {}).get("kb_found")
        safe_message = any(text in output for text in ("cannot verify", "could not find", "could not verify"))
        record("Unknown symptom safe no-match", not found and safe_message, f"kb_found={found}; safe-message={safe_message}")
    except Exception as error:
        record("Unknown symptom safe no-match", False, f"{type(error).__name__}: {error}")

    return cases


def run_latency_benchmark(request_count=20):
    measurements = []
    failures = []
    for index in range(request_count):
        user = sender_for(f"latency-{index}")
        started = time.perf_counter()
        try:
            send(user, "Hello")
            measurements.append((time.perf_counter() - started) * 1000)
        except Exception as error:
            failures.append(f"{type(error).__name__}: {error}")

    ordered = sorted(measurements)
    p95 = ordered[max(0, math.ceil(0.95 * len(ordered)) - 1)] if ordered else None
    result = {
        "successful_requests": len(measurements),
        "failed_requests": len(failures),
        "median_ms": round(statistics.median(measurements), 2) if measurements else None,
        "mean_ms": round(statistics.mean(measurements), 2) if measurements else None,
        "p95_ms": round(p95, 2) if p95 is not None else None,
        "minimum_ms": round(min(measurements), 2) if measurements else None,
        "maximum_ms": round(max(measurements), 2) if measurements else None,
        "individual_times_ms": [round(value, 2) for value in measurements],
        "failures": failures,
    }
    return result


def main():
    RESULTS_PATH.mkdir(parents=True, exist_ok=True)
    ticket_file_existed = TICKETS_PATH.exists()
    original_ticket_data = TICKETS_PATH.read_bytes() if ticket_file_existed else None

    try:
        status = request_json("/status")
        cases = run_cases()
        latency = run_latency_benchmark()
    finally:
        if ticket_file_existed:
            TICKETS_PATH.write_bytes(original_ticket_data)
        elif TICKETS_PATH.exists():
            TICKETS_PATH.unlink()

    audit = {
        "model_file": status["model_file"],
        "total": len(cases),
        "passed": sum(1 for case in cases if case["passed"]),
        "failed": sum(1 for case in cases if not case["passed"]),
        "cases": cases,
    }
    (RESULTS_PATH / "current-rest-e2e.json").write_text(
        json.dumps(audit, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )
    (RESULTS_PATH / "latency_benchmark.json").write_text(
        json.dumps(latency, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )
    print(json.dumps({"rest_audit": audit, "latency": latency}, indent=2, ensure_ascii=False))

    if audit["failed"] or latency["failed_requests"]:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
