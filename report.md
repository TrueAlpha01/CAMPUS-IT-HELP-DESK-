# Campus IT Helpdesk Assistant: Design, Implementation and Evaluation

## Abstract

This report documents an offline helpdesk prototype built with Rasa Open Source, SDK actions, a local JSON knowledge base and a web interface. It supports Wi-Fi, LMS and classroom AV issues through troubleshooting steps, context correction, fallback and consent-based simulated tickets. Northbridge University and its support data are fictional; the prototype neither contacts real IT staff nor asks for passwords or authentication codes.

Evaluation on 29 December 2026 used model `20261229-133006-grim-minute.tar.gz`. The 453 training examples and 64 held-out utterances had zero exact normalized text-and-intent overlaps; three separate out-of-domain strings were not scored. Intent accuracy was 95.31% and macro F1 95.19%; entity macro F1 was 66.67% over 15 spans. All 31 action tests and all 22 dialogue stories (74/74 actions) passed after device, symptom, consent and escalation corrections.

## 1. Problem and Scope

Campus technology problems can interrupt teaching, study and assessment. Students and staff may not know whether a fault concerns Wi-Fi, a learning platform or classroom equipment, and remote support channels may require several handovers. A conversational assistant can provide an accessible first point of contact, collect essential context and present traceable self-help without replacing specialist support.

The prototype addresses initial troubleshooting only. It is not connected to university authentication, network infrastructure or a real ticket system. Guidance is stored as fictional demonstration content and is labelled with a local source and review date. The project has three complete categories: Wi-Fi, LMS and AV. These boundaries allow the system to acknowledge uncertainty and avoid inventing campus policies.

Password-related input is treated as sensitive. The assistant tells users to navigate independently to their institution's official site and verified reset page, warns not to enter secrets in chat, and offers a consented simulated handover. It cannot verify an approved campus reset procedure, provide a campus URL or change an account. Meeting support covers microphone, camera and audio faults, not joining or controlling a live meeting.

## 2. Research and Interaction Approaches

Task-oriented dialogue systems combine natural-language understanding, dialogue state and application actions to complete bounded tasks (Jurafsky and Martin, 2025). Rasa separates intent and entity recognition from dialogue policy, allowing a dialogue to be predicted from conversation state and rules to enforce privacy and consent transitions. This is appropriate for troubleshooting, where predictable sequences such as symptom clarification and resolution confirmation must remain controllable. Luger and Sellen (2016) found that users may hold unrealistic expectations of conversational systems and need clear capability boundaries; this prototype therefore describes itself as an academic simulation and avoids autonomous claims about campus services.

Form-led interfaces reduce ambiguity by asking a limited set of required questions. Open-ended question-answering can feel natural but may produce unsupported responses when evidence is missing. For this project, a hybrid model was selected: open-ended text is accepted for intent recognition, while structured slots collect service, device and symptom. Quick replies make common answers easy to select, and free text remains available for corrections.

This choice differs from a pure form in two ways: ordinary text can initiate a journey, and category/device/symptom choices can appear as quick replies during the journey. It differs from free-answer chat by rejecting an unsupported knowledge match and requiring slot confirmation. The comparison makes form-led recovery the control mechanism while retaining natural typed entry. It is evidence-led: a valid source-labelled record is required before ordered steps are shown.

The choice follows conversational design research that identifies feedback, progress and recovery as essential to trust (Bickmore and Cassell, 2001). NLU confidence cannot itself prove factual correctness, so zero-match and multiple-match states require explicit recovery. The system should say "I cannot verify this" rather than generate advice.

Accessibility influenced the interface: buttons use text labels, the input supports keyboard operation, responses are exposed in a live conversation log and category cards provide visible alternative entry points. WCAG 2.2 recommends perceivable, operable and understandable interfaces and visible keyboard focus (W3C, 2023). These principles are addressed through semantic HTML, focus styles, clear status text and user-controlled actions.

Privacy is also a design requirement. The brief prohibits passwords and authentication codes. The action server therefore includes a privacy notice and redaction patterns for password-like phrases and six-digit codes before local storage. It is important to distinguish overconfident privacy presentation from actual compliance: pattern redaction may miss sensitive forms, and local JSON storage does not provide institutional access control or encrypted audit trails. GDPR principles such as data minimisation, purpose limitation and deletion are reflected through minimal fields and a reset utility, although this local prototype does not establish regulatory compliance (European Commission, 2018).

## 3. Requirements and Acceptance Criteria

The functional requirements include support-request intake, context capture, knowledge-grounded retrieval, stepwise troubleshooting and simulated escalation. The prototype recognises 21 ordinary intents and uses the system-level fallback for low-confidence messages. Each intent has at least 12 training examples (minimum: 12). Three entities capture service, device and error category.

The minimum and current requirements are measured as follows:

| Area | Acceptance criterion | Evidence |
|---|---|---|
| Intents | At least 10 intents with at least 12 examples | 21 intents; 453 training examples; 64 classifiable held-out examples plus 3 separately stored fallback strings; 0 exact normalized text-and-intent overlaps |
| Knowledge | At least 30 records in three categories | 40 active records: 13 Wi-Fi, 15 LMS, 12 AV |
| Context | Collect and correct service, device and symptom | Text slots, custom actions and correction flows |
| Steps | Ordered help and confirmation after each step | `kb_steps`, `step_index` and `attempted_steps` |
| Escalation | Consent, summary and local reference | Review text, Yes/No buttons and CIT- record |
| Privacy | No passwords or verification codes | Visible notice and ticket redaction |
| Dialogue | Clarification, restart, fallback and resolution | Rules, stories and action tests |
| Performance | Median REST response 3 seconds or less | Live 20-request benchmark: median 55.05 ms, p95 60.46 ms |

Reliability is supported by JSON parsing guards, required-record validation, exact symptom matching, modular actions and unit tests. Missing files return an empty list or a clear recovery message rather than a crash. Device selection prevents an exact guide from being replaced by an unrelated generic result.

### 3.1 Learning-Outcome and Assessment Alignment

LO1 is evidenced by the mixed text/button interface, slot capture and clarification. LO2 is addressed through the form-led/open-text comparison, privacy and advice risks, and measured NLU weaknesses. LO3 is evidenced by the prototype, technical rationale and evaluation. The requirements table, flow source, tests and README map to the assessment criteria; they do not prove institutional readiness.

## 4. Architecture

The architecture has five parts:

1. A browser interface sends REST messages and renders quick replies.
2. The Rasa server performs NLU and selects rules or policies.
3. The Rasa SDK action server searches the knowledge base and manages tickets.
4. JSON files hold versioned articles and synthetic records.
5. Tests and audit scripts generate repeatable evidence.

The NLU pipeline uses whitespace tokenisation, regex features, word and character CountVectorsFeaturizers, DIETClassifier and FallbackClassifier. Rasa rules control greetings, service intake, fallback, restart and consent. Memoization and TED policies support learned multi-turn paths. A RulePolicy handles deterministic transitions.

The knowledge matcher derives a category from the service, text or intent. It normalises common device and symptom descriptions, filters by category and device, and requires an exact symptom match for safe retrieval. Candidates are ranked, but ambiguous ties are rejected rather than selecting a potentially incorrect article.

Slots preserve `service`, `device`, `error_type`, `original_issue`, knowledge-base steps, progress and ticket state. Custom capture action resets stale context when a new issue begins. The correction action updates only relevant values, avoiding an unnecessary restart.

![Figure 1. System architecture of the Campus IT Helpdesk Assistant](docs/system_architecture.svg)

*Figure 1. System architecture. Source: Author's own implementation (2026).*

## 5. Interface and Conversation Design

The responsive frontend has category cards, typed input, Send and Restart controls, quick replies and a current-issue panel for service, device, guide, progress and escalation status. The assistant presents one source-labelled troubleshooting step at a time and confirms whether the issue is resolved.

Wi-Fi, LMS and AV paths capture device and symptom, retrieve only a suitable local guide, support corrections and clarify ambiguous requests. An unresolved journey shows a reviewable summary and requires explicit consent before a simulated local record is written.

![Figure 2. Conversation flow including clarification and consent branches](docs/conversation_flow.svg)

*Figure 2. Conversation flow. Source: Author's own implementation (2026).*

The editable Mermaid source is `docs/conversation_flow.mmd`.

![Figure 3. Genuine screenshot of the running assistant's LMS intake](docs/screenshots/chatbot-interface.png)

*Figure 3. Live browser exchange showing the privacy reminder and device choices. No ticket-consent response was sent.*

## 6. Implementation and Safety

The knowledge base stores an ID, title, category, device, error type, keywords, ordered steps, source and last-reviewed date. Only active, structurally valid records are loaded. The `status` field permits records to be retired while preserving them in version control.

The retrieval action is deliberately conservative. It will return no article when the category, device or symptom cannot be matched reliably. It may ask for a symptom, identify that a guide is not suitable for the selected device, or request further detail. It never claims that a procedure is institutionally verified unless the source field confirms it is a local demonstration source.

Direct create-ticket or human-support requests first display a reviewable summary and set consent pending; they do not write a record immediately. Only an affirmative response to that prompt creates the record. Any other request is rejected without file changes. The ticket summary contains issue category, selected device, symptom, guide, attempted steps and outcome. Sensitive text is redacted and the status is `"Simulated - not sent to IT staff"`.

The tracked `data/support_tickets.example.json` is an empty seed. If the ignored runtime file is absent, the action starts from an empty list and creates it only on an explicitly consented write.

For sensitive-help requests the action stores only the generic issue label “Account-access or password-reset assistance requested,” never the user's raw wording. The response gives a safe route to the institution's verified self-service page but explicitly cannot verify campus-specific instructions. File and connection failures have recovery messages; malformed or unavailable records do not become fabricated advice.

## 7. Testing Strategy

The 31 action tests cover knowledge loading, matching, correction, clarification, steps, consent, redaction, reset, ticket creation and fallback recovery; all passed. `rasa data validate` found no story-structure conflicts. Current NLU and Core reports are in `results/nlu-current-20261229-1330/` and `results/core-current-20261229-1330/`.

### Model Evaluation Performance

| Measure | Result |
|---|---:|
| Intent accuracy | 95.3125% (61/64) |
| Intent macro precision | 95.6349% |
| Intent macro recall | 95.2381% |
| Intent macro F1 | 95.1927% |
| Entity accuracy | 95.7672% |
| Entity macro precision | 51.2821% |
| Entity macro recall | 100.0000% |
| Entity macro F1 | 66.6667% |
| Dialogue story accuracy | 22/22 (100.0000%) |
| Dialogue action accuracy | 74/74 (100.0000%) |

Source: latest NLU and Core evaluation reports, 29 December 2026.

![Figure 4. Intent classification confusion matrix](results/nlu-current-20261229-1330/intent_confusion_matrix.png)

*Figure 4. Held-out intent predictions. Source: Author's own Rasa evaluation (29 December 2026).*

![Figure 5. Entity recognition confusion matrix](results/nlu-current-20261229-1330/DIETClassifier_confusion_matrix.png)

*Figure 5. Entity recognition errors. Source: Author's own Rasa evaluation (29 December 2026).*

![Figure 6. Dialogue story confusion matrix](results/core-current-20261229-1330/story_confusion_matrix.png)

*Figure 6. Dialogue actions on the supplied story set. Source: Author's own Rasa evaluation (29 December 2026).*

The training YAML has 453 examples across 21 intents (minimum 12 per intent). The held-out set has 64 labeled examples: three per intent except `wifi_issue` (four). Exact normalized text-and-intent overlap is zero. Three strings in `tests/nlu_fallback_cases.json` are separate out-of-domain examples, not part of the supervised score.

On the held-out NLU test, the saved model produced accuracy 95.3125% (61/64), macro precision 95.6349%, recall 95.2381% and F1 95.1927%. Two semantic pairs, greet/goodbye and deny/affirm, account for small held-out confusions, while one request-human utterance was confused with ticket creation. With only three or four examples per intent, these are small-set results, not estimates of general-population accuracy.

For 15 annotated entity spans, entity accuracy was 95.7672%, macro precision 51.2821%, recall 100.0000% and F1 66.6667%. F1 was 50.00% for `error_type` (4 spans), 70.00% for `service` (7) and 80.00% for `device` (4). The small supports make these labels unsuitable as evidence for factual certainty; the system continues asking for missing context and confirmation.

The NLU evaluation used the saved model rather than retraining during the test command. Accuracy is the share of correct predictions; macro scores weight each intent equally, regardless of its support. Because each intent has only three or four held-out examples, one changed prediction can substantially alter a class score. The three out-of-domain examples are stored separately and were not submitted to this supervised evaluation, so this report makes no numerical claim about fallback accuracy. Results are reproducible from the named model and the included test YAML, but a broader, independently collected test set is needed before drawing general conclusions.

The latest model passed 22/22 Rasa Core stories and predicted 74/74 actions (100% on this story set). This measures story prediction on the supplied stories, not recruited-user task success.

| Live output | Saved value |
|---|---:|
| REST cases passed | 17/17 (0 failed) |
| Successful latency requests | 20/20 |
| Mean response latency | 55.66 ms |
| Median response latency | 55.05 ms |
| 95th-percentile latency | 60.46 ms |
| Minimum / maximum latency | 51.65 / 63.15 ms |

The REST audit and latency benchmark used model `20261229-133006-grim-minute.tar.gz`; these are local, repeatable measurements, not production guarantees.

### 7.1 NLU Quality and Retrieval Traceability

The 64-example set is too small to establish broad intent performance; its errors involve semantically close intents. Macro averages can conceal rare-case failures. Entity F1 is weak, especially for `error_type`, so retain confirmation and correction rather than treating extracted slots as facts.

The result is a controlled classification architecture rather than an end-to-end generative system. It is possible to explain which record was selected and why. This traceability is valuable for an academic helpdesk and supports both maintainability and the prohibition on unsupported advice.

## 8. Expert Heuristic Review

No volunteers were recruited. A 29 December REST retest used `20261229-133006-grim-minute.tar.gz` with Wi-Fi, LMS and AV personas. It tested heuristic navigation, context retention and safe recovery, but it is not usability evidence from users. A consented participant protocol, participant information sheet, task script and anonymised results template are included in `evaluation/`. They require participant recruitment, consent, task observation and reported completion/error data before a volunteer study can be claimed.

## 9. Deployment and Reproducibility

The evaluated model is `models/20261229-133006-grim-minute.tar.gz` (SHA-256 `73985197abf51755803d4e01533c47909e95853a3bf6e2d1d2c61d40b8013abd`), included in the ZIP. A reproducibility training log is in `results/training-evidence-20261229/`; it is not the evaluated archive. The project uses Python 3.10, Rasa 3.6.21 and Rasa SDK 3.6.2; services use ports 5055, 5005 and 8000.

Evaluation host: Ubuntu 22.04.5 LTS under WSL2, kernel `6.18.58.1-microsoft-standard-WSL2`, x86_64; AMD Ryzen 5 5500U with Radeon Graphics (6 cores / 12 threads) and 7.4 GiB guest-visible memory. Python 3.10.12.

Start each command in its own terminal:

```bash
source rasa-env/bin/activate && rasa train
source rasa-env/bin/activate && rasa run actions --port 5055
source rasa-env/bin/activate && rasa run --enable-api --cors '*' --port 5005
python -m http.server 8000 --directory frontend
```

The project should be demonstrated from localhost. CORS is permissive for local use and must be restricted for deployment. The reset utility requires confirmation and creates a dated backup.

## 10. Critical Discussion

The strongest aspect of the implementation is separation of factual support content from conversational logic. This makes the source traceable and prevents every answer from becoming an uncontrolled language-model response. Rule-based consent and fallback are also safer than relying on one probabilistic policy to decide whether to store personal information.

Limitations remain: the held-out score uses 64 examples and entity macro F1 is 66.67%. The scripted persona review also found that device information in free text was not used to skip device confirmation. Knowledge-base review dates are metadata, not proof of official guidance, and static content cannot report outages or authentication status.

Usability was not established through recruited testing, and latency is local-only. The action server has no authentication, encryption-at-rest or audit trail suitable for institutional deployment.

Redaction is pattern-based and may miss sensitive forms. A real service would need authenticated access, protected transport and storage, retention limits, access logging, deletion procedures and verified handover. GDPR is a design lens, not proof of compliance.

## 11. Conclusions

The project is a Rasa prototype with **453 NLU training examples across 21 intents** and a separate **40-record knowledge base** (13 Wi-Fi, 15 LMS, 12 AV). It implements context retention, ordered steps, correction, fallback and consent-based simulated escalation. All 31 action tests, 22 dialogue stories and 17 live REST cases pass, but the small held-out set prevents a claim of flawless performance.

The implementation should not be presented as a real IT service or evidence of institutional policy. Its principal contribution is a traceable, controlled design: users receive local guidance, ambiguous cases ask for clarification and unresolved issues require explicit consent. Future work should improve entity extraction, conduct genuine volunteer or documented persona evaluations, secure the action endpoint and integrate only with approved university systems.

## References

Bickmore, T. and Cassell, J. (2001) 'Relational agents: a model and implementation of building user trust', *Proceedings of the SIGCHI Conference on Human Factors in Computing Systems*, pp. 396-403.

Luger, E. and Sellen, A. (2016) '“Like having a really bad PA”: the gulf between user expectation and experience of conversational agents', *Proceedings of the 2016 CHI Conference on Human Factors in Computing Systems*, pp. 5286–5297. doi: 10.1145/2858036.2858288.

European Commission (2018) *What is GDPR, the EU's new data protection law?* Brussels: European Commission.

Jurafsky, D. and Martin, J.H. (2025) *Speech and Language Processing: An Introduction to Natural Language Processing, Computational Linguistics, and Speech Recognition*. 3rd edn. Draft.

Rasa (2024) *Rasa Open Source Documentation*. Available at: https://rasa.com/docs/rasa/ (Accessed: 28 December 2026).

W3C (2023) *Web Content Accessibility Guidelines (WCAG) 2.2*. Available at: https://www.w3.org/TR/WCAG22/ (Accessed: 28 December 2026).
