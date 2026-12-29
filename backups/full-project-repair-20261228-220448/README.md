# Campus IT Helpdesk Assistant

## Project overview

A local academic prototype using Rasa Open Source, Rasa SDK custom actions, a local JSON knowledge base and an HTML/CSS/JavaScript frontend. It supports Wi-Fi, learning-platform and audio/video troubleshooting, context capture, stepwise help, safe fallback and consented simulated ticket creation.

**Dataset notice:** all Northbridge University entries and source labels in this project are fictional demonstration data constructed for this assignment. They are not official university policies or verified live support instructions. The prototype does not contact real IT staff.

## Current implementation

- NLU training intents: 21; training examples: 429; minimum examples per intent: 12.
- Held-out NLU examples: 66; training/test overlap: 0.
- Local KB records: 40 — Wi-Fi 13, LMS 15, AV 12.
- Device/symptom retrieval matrix: 52/52 passed.
- Action unit tests: 18 passed.
- REST end-to-end cases: 15/16 passed.
- NLU accuracy: 0.8939393939393939; macro precision: 0.8795454545454546; macro recall: 0.8939393939393938; macro F1: 0.8743506493506494.
- Response latency: median 22.79 ms; p95 24.48 ms over 20 successful requests.

## Architecture and files

- `config.yml`: tokenizer, word/character CountVectorsFeaturizers, DIETClassifier, EntitySynonymMapper, FallbackClassifier and dialogue policies.
- `domain.yml`, `data/rules.yml`, `data/stories.yml`: intents, slots, responses and dialogue routing.
- `actions/actions.py`: local retrieval, context handling, ordered troubleshooting, consent summary and local ticket persistence.
- `data/knowledge_base.json`: versioned local demonstration records with category, device, symptom, steps and source labels.
- `data/support_tickets.json`: synthetic support records only; no remote ticket submission.
- `frontend/`: local browser interface with human-readable quick replies and current-issue/escalation status.
- `tests/`: custom action tests, held-out NLU examples and dialogue stories.
- `docs/conversation_flow.mmd`: editable Mermaid conversation-flow source.
- `evaluation/heuristic_review_template.md`: blank evidence worksheet; it is not a completed usability study.

## Environment and installation

Use Python 3.10 and the pinned versions in `requirements.txt` (Rasa 3.6.21 and Rasa SDK 3.6.2). In Ubuntu/WSL from the project root:
```bash
python3.10 -m venv rasa-env
source rasa-env/bin/activate
python -m pip install -r requirements.txt
python -m pip check
rasa --version
```

## Run locally

```bash
source rasa-env/bin/activate
rasa train
rasa run actions --port 5055
```

In a second terminal:
```bash
source rasa-env/bin/activate
rasa run --enable-api --cors '*' --port 5005
```

In a third terminal:
```bash
python -m http.server 8000 --directory frontend
```

Open `http://localhost:8000`. Rasa REST is `http://localhost:5005/webhooks/rest/webhook`; status is `http://localhost:5005/status`; action endpoint is `http://localhost:5055/webhook`. Restrict CORS before any non-local deployment.

## Tests and evaluation

```bash
python -m pytest -q tests/test_actions.py
rasa data validate
rasa test nlu --nlu tests/nlu_test.yml
rasa test core --stories tests/test_stories.yml
```

This audit run generated detailed logs and metrics under `results/full-project-audit-20261228-214903`. The live REST evaluation includes service journeys, clarification, correction, interruption, ticket consent/decline, restart, security fallback, unknown-symptom fallback and a 20-request latency sample. Failed cases and warnings are listed in `full_project_audit.md`.

## Simulated record privacy and deletion

Ticket creation requires explicit consent and displays a reviewable summary first. Tickets remain in `data/support_tickets.json`; they are labelled simulated and are never sent to staff. To delete the active local ticket list, run `python scripts/reset_support_records.py` and type `DELETE`. A dated backup is created before deletion.

## Remaining academic submission evidence

The software audit does not fabricate research or user-study evidence. Complete the 2,500–3,000-word Harvard-referenced report, three-persona expert heuristic review or volunteer-user evaluation, final screenshots, repository URL and critical discussion of observed failures before submission. Confirm that the current report word count and evidence links satisfy the assignment brief.
