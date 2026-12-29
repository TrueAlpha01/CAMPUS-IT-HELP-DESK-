#!/usr/bin/env python3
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
tickets.write_text("[]\n", encoding="utf-8")
print("Local support records deleted. A dated backup was retained.")
