# Campus IT Helpdesk — Full Audit Snapshot

## 1. Audit scope

Date: 29 December 2026; this snapshot was refreshed after current NLU/Core checks.

This audit assesses the project against the PDF requirements for the Campus IT Helpdesk Assistant:

- Rasa Open Source 3.6.21 and Rasa SDK 3.6.2
- 21 training intents and a held-out NLU set
- A 40-record local JSON knowledge base
- Wi-Fi, LMS and AV dialogues
- Device, symptom and service slots
- Ordered troubleshooting and resolution confirmation
- Consent-based simulated support records
- Privacy, redaction and local deletion
- Accessible HTML/CSS/JavaScript frontend
- Repeatable unit, dialogue and REST testing
- 2,500–3,000-word academic report

## 2. Implementation status

### Core implementation

- Rasa Open Source and Rasa SDK are pinned in `requirements.txt`.
- The project has 21 trainable intents.
- The training set contains 453 examples across 21 intents (minimum 12 examples per intent).
- The held-out set contains 64 labeled utterances with 0 exact normalized text-and-intent overlaps; 3 out-of-domain strings are stored separately and were not scored in the NLU evaluation.
- The knowledge base contains 40 active records: 13 Wi-Fi, 15 LMS and 12 AV.
- The knowledge matcher validates category, device and symptom before returning a guide.
- Slot correction, interruption handling, restart and resolution confirmation are implemented.
- Ticket creation requires explicit consent or an affirmative response to the consent prompt.
- Ticket fields are redacted before storage.
- Local ticket deletion is protected by a typed confirmation and creates a dated backup.

### Recent natural-language recovery work

The fallback path was expanded to recognize ordinary typed language and common spelling mistakes across the entire project rather than only Wi-Fi.

The implementation now handles:

- Wi-Fi, LMS and AV category terms and variants
- LMS terms such as learning platform, course, assignment and student portal
- AV terms such as audio, video, microphone, camera and projector
- Greetings and farewells
- Help requests
- Restart requests
- Resolution and unresolved outcomes
- Human-support requests
- Ticket requests
- Feedback
- Unsupported fallback text

## 3. Verified test evidence

### Unit tests

Latest verified action unit suite:

- 31 tests passed
- 0 tests failed

This includes:

- knowledge-base loading
- missing and malformed files
- article matching
- zero-match clarification
- LMS clarification
- ordered steps
- ticket consent and decline
- sensitive-text redaction
- conversation reset
- generalized category fallback
- generalized greeting fallback

### Rasa validation

`rasa data validate` completed with:

- no story structure conflicts
- no duplicate or missing story requirements reported

### Dialogue testing

Latest core test (`results/core-current-20261229-1330/`):

- 22/22 conversations correct (100%)
- 74/74 actions correct (100%)
- Direct ticket, human-support and consent stories are included and pass.

### Held-out NLU testing

Latest model `20261229-133006-grim-minute.tar.gz`, evaluated 29 December against 64 held-out utterances (`results/nlu-current-20261229-1330/`):

- Intent accuracy: 95.31% (61/64)
- Intent macro precision: 95.63%
- Intent macro recall: 95.24%
- Intent macro F1: 95.19%
- Entity report accuracy: 95.77%; macro F1: 66.67% across 15 annotated spans
- Entity F1: `error_type` 50.00%, `service` 70.00%, `device` 80.00%

Three intent examples were misclassified; the detailed predictions are in `results/nlu-current-20261229-1330/intent_errors.json`. The low entity precision and small class supports mean these results should not be generalized beyond this held-out sample. The project retains clarification and confirmation safeguards rather than presenting uncertain entities as factual matches.

Three gibberish/out-of-domain cases are tested separately because Rasa FallbackClassifier is confidence-driven rather than a supervised intent.

### Live REST audit

The live REST audit file (`results/current-rest-e2e.json`) passed 17/17 cases on 29 December against model `20261229-133006-grim-minute.tar.gz`. Its recorded cases were:

1. Wi-Fi on Windows
2. Wi-Fi on iPhone
3. LMS on Windows
4. LMS on iPhone
5. LMS assignment upload on Mac
6. AV microphone on Android
7. Generic AV intake
8. Ambiguous Wi-Fi clarification
9. Ambiguous LMS clarification
10. Mid-conversation device correction
11. Service interruption slot reset
12. Unresolved AV support summary and consent
13. Ticket decline
14. Security-sensitive input
15. Restart
16. Unknown-symptom no-match
17. Sensitive password/help safe escalation

The synthetic ticket generated in the unresolved-ticket test was removed after verification; existing ticket records were preserved.

### Latency

The latest benchmark recorded:

- 20 successful requests
- 0 failed requests
- Median: 55.05 ms
- P95: 60.46 ms

This result is below the assignment target of a 3-second median on this local run. It is not a production or guaranteed measure.

## 4. Frontend status

The frontend:

- uses HTML/CSS/JavaScript
- sends Rasa REST messages
- differentiates user and bot messages
- supports typed input and Enter/Send
- provides real quick-reply buttons
- shows current issue and support status
- exposes privacy reminders
- provides category selection and restart controls
- supports keyboard focus styles

The frontend was verified at HTTP 200 on `http://localhost:8000`.

## 5. Privacy and support status

The prototype is explicitly fictional and local.

- It does not contact real IT staff.
- It does not claim live university policy.
- It does not collect passwords or authentication codes.
- It stores only minimal synthetic or consented demonstration fields.
- It provides a user-visible privacy reminder.
- It offers consent review before ticket storage.
- It provides a local deletion/reset utility.

This project is a data-minimizing prototype, not proof of GDPR compliance or a production institutional system.

## 6. Report status

The academic report is currently within the 2,500–3,000-word limit.

Its evidence and limitations should be described honestly:

- current NLU metrics
- entity weakness
- 16-case REST evidence
- 22-story dialogue evidence
- completed three-persona expert heuristic desk review
- local-only simulated ticketing
- static knowledge base
- no real user recruitment
- no production security or live integration

The academic report was refreshed with the current evaluation figures. The final submission still needs:

- learner declaration and signature
- final UI screenshots
- BSBI/Canvas template formatting
- GitHub shared repository link
- any required PDF or DOC export

## 7. Recent live-chat issue

Live chat testing exposed that misspelled and mixed-case phrases could reach FallbackClassifier as “not understood.” The fallback implementation now uses category and general-intent recovery for:

- “my wifi is not wroking”
- “LMS NOT WORKING”
- “my student portal not working”
- “my micophone is not woking”
- common greetings and help phrases

The current model was evaluated on 29 December 2026. Its held-out NLU and Core results are recorded in `results/nlu-current-20261229-1330/` and `results/core-current-20261229-1330/`. The live REST and latency files use the same latest model.

## 8. Evidence locations

- `README.md` — deployment and current summary
- `report.md` — academic report
- `config.yml` — pipeline and policies
- `domain.yml` — intents, slots and responses
- `data/nlu.yml` — training data
- `data/rules.yml` — deterministic dialogue rules
- `data/stories.yml` — learned dialogue flows
- `data/knowledge_base.json` — 40 local articles
- `actions/actions.py` — retrieval, steps and ticket actions
- `tests/test_actions.py` — action unit tests
- `tests/test_stories.yml` — dialogue test stories
- `tests/nlu_test.yml` — held-out NLU data
- `evaluation/heuristic_review_template.md` — completed three-persona desk review
- `results/nlu-current-20261229-1330/intent_report.json` — latest intent evidence
- `results/nlu-current-20261229-1330/DIETClassifier_report.json` — latest entity evidence
- `results/core-current-20261229-1330/story_report.json` — latest dialogue evidence
- `results/current-rest-e2e.json` — latest 17/17 live REST evidence
- `results/latency_benchmark.json` — latest 20-request latency benchmark
