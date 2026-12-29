# Campus IT Helpdesk Assistant

## Project Overview

The Campus IT Helpdesk Assistant is an offline-capable conversational support prototype built using Rasa Open Source 3.6.21.

It helps students and university staff troubleshoot:
- Campus Wi-Fi and wireless connectivity.
- Learning Management System (LMS) problems.
- Classroom audio-visual (AV) equipment.

The system uses natural language understanding, dialogue management and a local knowledge base to provide guided troubleshooting.

It supports feedback, clarification, correction, resolution confirmation and simulated support-ticket creation. Tickets are stored locally and are not sent to IT staff.

## Technology Stack

- Python 3.10
- Rasa Open Source 3.6.21
- Rasa SDK 3.6.2
- DIETClassifier
- HTML, CSS and JavaScript
- Local JSON knowledge base
- pytest

## Main Features

- Intent classification and entity extraction.
- Context-aware troubleshooting.
- Device and error-category identification.
- Local knowledge-base search.
- Step-by-step troubleshooting.
- User feedback and resolution confirmation.
- Clarification and correction handling.
- Safe fallback and human-support guidance.
- Explicitly requested simulated support tickets.
- Sensitive-information redaction.

The assistant must not request passwords, authentication codes or other sensitive credentials.


## Project Structure

| Directory or file | Purpose |
|---|---|
| actions/actions.py | Custom Rasa actions |
| data/nlu.yml | Training examples |
| data/rules.yml | Dialogue rules |
| data/stories.yml | Training conversations |
| data/knowledge_base.json | 32 troubleshooting records |
| data/support_tickets.json | Local simulated tickets |
| frontend/ | HTML, CSS and JavaScript interface |
| tests/ | Unit, NLU and dialogue tests |
| models/ | Trained Rasa models |
| results/ | Evaluation reports and benchmark results |
| domain.yml | Intents, entities, slots and responses |
| config.yml | NLU and dialogue configuration |
| endpoints.yml | Action server connection |
| requirements.txt | Pinned Python dependencies |

## Knowledge Base

The local knowledge base contains 32 troubleshooting records:

- Wi-Fi: 10 records.
- LMS: 11 records.
- AV: 11 records.

Each record includes an identifier, title, category, device, error type, keywords, troubleshooting steps, source and last-reviewed metadata.

## NLU and Dialogue Design

The assistant defines 22 intents and three entities: `service`, `device` and `error_type`.

The NLU pipeline uses DIETClassifier and EntitySynonymMapper, with FallbackClassifier for uncertain predictions. Dialogue management uses MemoizationPolicy, RulePolicy and TEDPolicy.

## Installation

Developed using Python 3.10 and Rasa 3.6.21.

Create and activate the environment with `python3 -m venv rasa-env` and `source rasa-env/bin/activate`. Install dependencies using `pip install -r requirements.txt`. Check the installation using `rasa --version` and `pip check`.

## Running the Application

Run the custom action server in Terminal 1 using `rasa run actions --port 5055`.

Run the Rasa server in Terminal 2 using `rasa run --enable-api --cors "*" --port 5005`.

Run the frontend in Terminal 3 using `python3 -m http.server 8000 --directory frontend`.

Open `http://localhost:8000` in a browser. The frontend communicates with `http://localhost:5005/webhooks/rest/webhook`. The Rasa status endpoint is `http://localhost:5005/status`. The action server endpoint is configured in `endpoints.yml` and uses port 5055.

These settings are for local development. Production deployments should restrict CORS origins and apply appropriate security controls.

## Model Training

After changing training data or configuration, train a new model using `rasa train`. Trained models are saved in the `models/` directory.

## Testing and Evaluation

### Unit Tests

Run the custom action unit tests using `python -m pytest -q tests/test_actions.py`.

The recorded result was 14 passed tests.

### NLU Evaluation

The held-out dataset is `tests/nlu_test.yml`. It contains 66 examples across 22 intent labels, with three examples per label.

Run evaluation using:

`rasa test nlu --model models/20261225-142942-tangy-balustrade.tar.gz --nlu tests/nlu_test.yml --out results/nlu-final-model`

Recorded intent results:

- Accuracy: 78.79%.
- Macro precision: 79.39%.
- Macro recall: 78.79%.
- Macro F1: 75.53%.

Recorded entity results:

- Token accuracy: 96.03%.
- Macro precision: 47.41%.
- Macro recall: 83.33%.
- Macro F1: 59.93%.
- Weighted F1: 64.41%.

The difference between entity token accuracy and entity F1 shows that entity extraction needs further improvement.

### Dialogue Policy Tests

Run dialogue tests using:

`rasa test core --stories tests/test_stories.yml --model models/20261225-142942-tangy-balustrade.tar.gz --out results/e2e-after-fix`

The recorded result was 22 of 22 stories correct and 63 of 63 action predictions correct. These are dialogue-policy prediction results; they do not prove that every custom action or external integration has executed successfully.

### Latency Benchmark

The recorded benchmark used 25 requests, with 25 successful responses:

- Median: 67.26 ms.
- Mean: 102.69 ms.
- 95th percentile: 88.20 ms.
- Minimum: 48.22 ms.
- Maximum: 967.59 ms.

The measurements are retained in `results/latency_benchmark.json`.

## Privacy and Safety

The assistant is a local academic prototype. Simulated ticket creation requires an explicit user request. Generated ticket references and troubleshooting details are stored locally in `data/support_tickets.json`. Sensitive information is redacted before storage. Tickets are not transmitted to university IT staff, and the prototype does not provide a real human handover integration.

The assistant should never request passwords, authentication codes or other sensitive credentials. Users should be directed to official university support channels when an issue requires human assistance.

## Limitations

- The knowledge base is limited to its 32 included records.
- Intent classification and entity extraction are not perfect.
- Entity macro F1 indicates scope for further NLU improvement.
- The held-out NLU evaluation contains 66 examples and should be expanded for stronger generalisation evidence.
- Ticket creation is simulated and local rather than connected to a real ticketing system.
- The prototype has not been validated against a live university IT infrastructure.
- Latency measurements reflect the tested local environment and may differ on other machines.

## Reproducibility and Evidence

The `results/` directory contains evaluation reports, confusion matrices, classification reports, error records, dialogue-policy test outputs and latency measurements. The `tests/` directory contains the held-out NLU dataset, dialogue stories and unit tests.

Use the pinned dependencies in `requirements.txt` and the documented commands to reproduce the environment and tests. Train a new model with `rasa train` when the training data or configuration changes.

## Academic Use

This project demonstrates conversational AI, natural language understanding, dialogue management, local knowledge retrieval, privacy-aware ticket simulation and software evaluation. It is an academic prototype and does not claim institutional approval, production readiness or formal regulatory compliance. Institutional policies and support procedures should be verified against official university documentation before deployment.


## Local Support-Record Deletion

Simulated tickets are stored only in `data/support_tickets.json`. To delete these local demonstration records, run `python scripts/reset_support_records.py` from the project root and type `DELETE` at the confirmation prompt. The script creates a dated backup before clearing the active JSON list. This does not contact or notify real IT staff.
