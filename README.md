# Campus IT Helpdesk Assistant

## Project overview

A local academic prototype using Rasa Open Source, Rasa SDK custom actions, a local JSON knowledge base and an HTML/CSS/JavaScript frontend. It supports Wi-Fi, learning-platform and audio/video troubleshooting, context capture, stepwise help, safe fallback and consented simulated ticket creation.

**Dataset notice:** all Northbridge University entries and source labels in this project are fictional demonstration data constructed for this assignment. They are not official university policies or verified live support instructions. The prototype does not contact real IT staff.

## Current implementation

- NLU training intents: 21; training examples: 453; minimum examples per intent: 12.
- Held-out NLU examples: 64 labeled utterances plus 3 separate out-of-domain strings; exact normalized text-and-intent overlap: 0.
- Local KB records: 40 — Wi-Fi 13, LMS 15, AV 12.
- Device/symptom retrieval matrix: 52/52 passed.
- Action unit tests: 31 passed.
- Latest Core evaluation (`20261229-133006-grim-minute.tar.gz`): 22/22 conversations correct; 74/74 actions correct.
- Latest live REST audit: 17/17 cases passed in `results/current-rest-e2e.json`.
- Current held-out NLU (64 examples): accuracy 95.3125%; macro precision 95.6349%; macro recall 95.2381%; macro F1 95.1927%.
- Current entity report: macro F1 66.6667% across 15 labeled spans.
- Live latency benchmark (20 requests): median 55.05 ms; p95 60.46 ms.

## Architecture and files

- `config.yml`: tokenizer, word/character CountVectorsFeaturizers, DIETClassifier, EntitySynonymMapper, FallbackClassifier and dialogue policies.
- `domain.yml`, `data/rules.yml`, `data/stories.yml`: intents, slots, responses and dialogue routing.
- `actions/actions.py`: local retrieval, context handling, ordered troubleshooting, consent summary and local ticket persistence.
- `data/knowledge_base.json`: versioned local demonstration records with category, device, symptom, steps and source labels.
- `data/support_tickets.example.json`: empty JSON seed for the local ticket file. If `data/support_tickets.json` is absent, the action server starts with an empty list and creates the file only after explicit consent.
- `data/support_tickets.json`: ignored runtime data; synthetic support records only, with no remote ticket submission.
- `frontend/`: local browser interface with human-readable quick replies and current-issue/escalation status.
- `tests/`: custom action tests, held-out NLU examples and dialogue stories.
- `docs/system_architecture.mmd` and `docs/conversation_flow.mmd`: editable Mermaid diagram sources; matching SVG renderings are in `docs/`.
- `evaluation/heuristic_review_template.md` and `results/persona_review_final_20261229.json`: desk-review method and final-model prompt results, not a volunteer-user study.
- `evaluation/usability_study_protocol.md`, `evaluation/participant_information_sheet.md` and `evaluation/usability_results_template.csv`: consented volunteer-testing protocol and anonymised results template. No participant data are claimed.

## Final model and evaluation environment

- Final evaluated model: `models/20261229-133006-grim-minute.tar.gz` (33,139,805 bytes; SHA-256 `73985197abf51755803d4e01533c47909e95853a3bf6e2d1d2c61d40b8013abd`). It is included in `campus-it-helpdesk-project.zip`; the running server can also load it directly with `--model`.
- The latest evaluation results and their plots are in `results/nlu-current-20261229-1330/` and `results/core-current-20261229-1330/`.
- Evaluation host: Ubuntu 22.04.5 LTS under WSL2, Linux kernel `6.18.58.1-microsoft-standard-WSL2`, x86_64; AMD Ryzen 5 5500U with Radeon Graphics (6 cores / 12 threads), 7.4 GiB guest-visible memory; Python 3.10.12, Rasa 3.6.21 and Rasa SDK 3.6.2.
- A reproducibility training log is stored at `results/training-evidence-20261229/rasa-train.log`. It is a rerun with the project sources, not the original console log for the evaluated archive.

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

The 29 Dec held-out NLU and dialogue reports are in `results/nlu-current-20261229-1330/` and `results/core-current-20261229-1330/`. Earlier audit snapshots are retained under `results/full-project-audit-*`; their figures are historical and should not be treated as results for the current model.

## Simulated record privacy and deletion

Ticket creation requires explicit consent and displays a reviewable summary first. Tickets remain in `data/support_tickets.json`; they are labelled simulated and are never sent to staff. To delete the active local ticket list, run `python scripts/reset_support_records.py` and type `DELETE`. A dated backup is created before deletion.

## Submission evidence status

The report uses the latest 453-example training set, 64-example held-out NLU set and 31 action tests. It records the 22/22 story result, fresh 17-case REST audit, 20-request latency benchmark, final-model heuristic retest, saved evaluation plots and a genuine screenshot of one live LMS exchange. Volunteer usability testing is provided as a consented protocol/template; no participant evidence is claimed. Final submission still requires real volunteer data if required by the assessment, student declarations, the BSBI/Canvas template, additional scenario screenshots and a GitHub repository link.
