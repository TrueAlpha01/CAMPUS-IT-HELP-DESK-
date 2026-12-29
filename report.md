# Campus IT Helpdesk Assistant: Design, Implementation and Evaluation

## Abstract

This report presents the design and implementation of a context-aware, offline conversational support prototype for Northbridge University, a fictional campus used only for demonstration. The system uses Rasa Open Source, Rasa SDK custom actions, a versioned JSON knowledge base and an accessible HTML/CSS/JavaScript interface. It supports Wi-Fi, learning-platform and classroom audio/video problems, ordered troubleshooting, slot correction, safe fallback and consent-based local ticket creation. The implementation also avoids requests for passwords or authentication codes and does not claim to contact real staff.

An evaluation used 449 training examples, 63 held-out classifiable NLU utterances and 3 separate fallback cases, 22 dialogue stories and 23 action tests. The current held-out NLU run reported 90.48% intent accuracy and 90.69% intent macro F1; the dialogue run completed 22/22 conversations and 69/69 actions correctly. NLU and dialogue tests revealed that confidence and extraction remain imperfect, particularly for affirmation/denial and entity-rich phrases, so the application uses clarification rather than unsupported inference.

## 1. Problem and Scope

Campus technology problems can interrupt teaching, study and assessment. Students and staff may not know whether a fault concerns Wi-Fi, a learning platform or classroom equipment, and remote support channels may require several handovers. A conversational assistant can provide an accessible first point of contact, collect essential context and present traceable self-help without replacing specialist support.

The prototype addresses initial troubleshooting only. It is not connected to university authentication, network infrastructure or a real ticket system. Guidance is stored as fictional demonstration content and is labelled with a local source and review date. The project has three complete categories: Wi-Fi, LMS and AV. These boundaries allow the system to acknowledge uncertainty and avoid inventing campus policies.

## 2. Research and Interaction Approaches

Task-oriented dialogue systems combine natural-language understanding, dialogue state and application actions to complete bounded tasks (Jurafsky and Martin, 2025). Rasa separates intent and entity recognition from dialogue policy, allowing a dialogue to be predicted from conversation state and rules to enforce privacy and consent transitions. This is appropriate for troubleshooting, where predictable sequences such as symptom clarification and resolution confirmation must remain controllable.

Form-led interfaces reduce ambiguity by asking a limited set of required questions. Open-ended question-answering can feel natural but may produce unsupported responses when evidence is missing. For this project, a hybrid model was selected: open-ended text is accepted for intent recognition, while structured slots collect service, device and symptom. Quick replies make common answers easy to select, and free text remains available for corrections.

The choice follows conversational design research that identifies feedback, progress and recovery as essential to trust (Bickmore and Cassell, 2001). NLU confidence cannot itself prove factual correctness, so zero-match and multiple-match states require explicit recovery. The system should say "I cannot verify this" rather than generate advice.

Accessibility influenced the interface: buttons use text labels, the input supports keyboard operation, responses are exposed in a live conversation log and category cards provide visible alternative entry points. WCAG 2.2 recommends perceivable, operable and understandable interfaces and visible keyboard focus (W3C, 2023). These principles are addressed through semantic HTML, focus styles, clear status text and user-controlled actions.

Privacy is also a design requirement. The brief prohibits passwords and authentication codes. The action server therefore includes a privacy notice and redaction patterns for password-like phrases and six-digit codes before local storage. GDPR principles such as data minimisation, purpose limitation and access/deletion are reflected through minimal fields and a reset/delete utility, although this local prototype does not establish regulatory compliance (European Commission, 2018).

## 3. Requirements and Acceptance Criteria

The functional requirements include support-request intake, context capture, knowledge-grounded retrieval, stepwise troubleshooting and simulated escalation. The prototype recognises 21 ordinary intents and uses the system-level fallback for low-confidence messages. The original examples exceed 12 per intent. Three entities capture service, device and error category.

The minimum and current requirements are measured as follows:

| Area | Acceptance criterion | Evidence |
|---|---|---|
| Intents | At least 10 intents with at least 12 examples | 21 intents; 449 examples; 63 classifiable holdout examples plus 3 fallback cases; no exact held-out overlap |
| Knowledge | At least 30 records in three categories | 40 active records: 13 Wi-Fi, 15 LMS, 12 AV |
| Context | Collect and correct service, device and symptom | Text slots, custom actions and correction flows |
| Steps | Ordered help and confirmation after each step | `kb_steps`, `step_index` and `attempted_steps` |
| Escalation | Consent, summary and local reference | Review text, Yes/No buttons and CIT- record |
| Privacy | No passwords or verification codes | Visible notice and ticket redaction |
| Dialogue | Clarification, restart, fallback and resolution | Rules, stories and action tests |
| Performance | Median REST response 3 seconds or less | 25-request benchmark; observed median 67.26 ms and p95 88.20 ms |

Reliability is supported by JSON parsing guards, required-record validation, exact symptom matching, modular actions and unit tests. Missing files return an empty list or a clear recovery message rather than a crash. Device selection prevents an exact guide from being replaced by an unrelated generic result.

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

## 5. Interface and Conversation Design

The frontend is a two-column information and chat layout on larger screens and collapses for smaller screens. It includes category cards, a typed input, Send and Restart controls, bot/user message styles and quick-reply buttons. A current-issue panel displays service, device, symptom, guide, progress and escalation status.

The chat presents one troubleshooting step at a time. The next-step action shows a title, progress count and source, then asks for completion feedback. Resolution is confirmed with explicit Yes/No choices. This prevents a long instruction list from overwhelming the user and makes progress observable.

Three complete journeys were implemented:

- **Wi-Fi:** the assistant captures the device and may clarify a connection, internet, disconnection or authentication symptom. It retrieves a device-specific guide.
- **LMS:** the assistant captures a login, loading, login-loop or assignment symptom. A phone or laptop can be selected and a context-specific article retrieved.
- **AV:** the assistant offers microphone, camera, audio or projector options and can remain unresolved. A reviewable summary is then shown before the local ticket action.

At least one mid-conversation correction is supported. A user may change "Windows laptop" to "Mac", and a subsequent search uses the corrected slot. Ambiguous LMS requests receive category-specific choices rather than an invented guide.

## 6. Implementation and Safety

The knowledge base stores an ID, title, category, device, error type, keywords, ordered steps, source and last-reviewed date. Only active, structurally valid records are loaded. The `status` field permits records to be retired while preserving them in version control.

The retrieval action is deliberately conservative. It will return no article when the category, device or symptom cannot be matched reliably. It may ask for a symptom, identify that a guide is not suitable for the selected device, or request further detail. It never claims that a procedure is institutionally verified unless the source field confirms it is a local demonstration source.

Ticket creation has two valid consent paths: an explicit create-ticket request or an affirmative response to the consent prompt. Any other request is rejected without file changes. The ticket summary contains issue category, selected device, symptom, guide, attempted steps and outcome. Sensitive text is redacted and the status is `"Simulated - not sent to IT staff"`.

Availability and file failures have visible fallbacks. The frontend reports connection errors. The action server handles malformed JSON and unwritable ticket storage. Invalid slot values are converted to safe defaults rather than used to create a ticket.

## 7. Testing Strategy

Action tests cover knowledge-base loading, missing and malformed files, article matching, no-match clarification (including the LMS-specific options), step progression, consent, redaction, reset behaviour, ticket creation and typo-tolerant category/general-intent recovery. The final unit run passed 23/23 tests. `rasa data validate`, Python compilation and the frontend JavaScript syntax check also completed successfully. Core and NLU tests are separate, preventing a unit test from masking a dialogue or classification defect.

The held-out NLU set contains 63 classifiable examples with no exact overlap with training data and covers 21 trainable intents. Three additional gibberish or out-of-domain cases are kept separately because FallbackClassifier is confidence-based rather than a supervised intent. Rasa test NLU generated intent and entity reports and confusion matrices. The latest model run produced intent accuracy 0.904762, macro precision 0.929365, macro recall 0.904762 and macro F1 0.906916.

Entity evaluation covered 15 manually labelled spans and reported an overall span accuracy of 95.69%, but macro F1 was only 62.30%. Class-level F1 was 26.67% for `error_type`, 72.73% for `device` and 87.50% for `service`; the low `error_type` precision (18.18%) is the clearest weakness. These small per-class supports limit generalisation. The results support keeping user confirmation and clarification in the retrieval path rather than trusting a predicted entity as fact.

Dialogue testing used 22 stories. The latest Rasa core run reported 22/22 correct conversations and 69/69 correct actions, with no story warnings. A repeatable live REST audit also passed 16/16 cases: six standard resolutions, generic AV intake, Wi-Fi and LMS ambiguity, correction, interruption, unresolved AV consent, ticket decline, security-sensitive input, restart and unknown-symptom fallback. This evidence is stored in `results/current-rest-e2e.json` and should be reproduced on the recorded hardware and model version for a final demonstration.

The complete REST audit should cover Wi-Fi, LMS, AV, clarification, correction, interruption, resolution, consent, decline, security fallback and restart. The current latency benchmark recorded 25 successful requests with median 67.26 ms and p95 88.20 ms, below the 3-second target on this local run. It does not guarantee production performance or document the full hardware yet.

### 7.1 NLU Quality and Retrieval Traceability

Intent metrics are useful, but task completion is the more important outcome for this application. A message can have a high-confidence intent and still be under-specified for retrieval. The prototype therefore treats an intent as a starting state, not as proof that the exact article is known. Each search uses service, device, symptom and original text, and it rejects a zero-match or conflicting candidate set.

Entity extraction should be reviewed with real examples rather than only aggregate scores. The project stores entity values only as short slot labels. Because service and device terms overlap with ordinary nouns, a user may say "I use campus Wi-Fi on my Mac" in a way that the classifier assigns only part of the useful context. The application therefore asks for missing values and allows correction.

Macro averaging is appropriate because it gives each intent equal weight, but a single aggregate can conceal failures in rare intents. The confusion matrix and intent-error file should be inspected during revision. Future work should add negative examples for ambiguous words such as "platform," "camera," "network" and "work," plus different sentence orders and mobile-device terms.

Entity F1 should be analysed at the span level. A device label is only useful if both the value and boundaries are stable. For example, "Windows laptop" should remain a complete device value rather than being split into an operating-system fragment and an unrelated word. Lookup or regex patterns may supplement DIET for small, closed vocabularies, but they should not bypass slot confirmation.

The result is a controlled classification architecture rather than an end-to-end generative system. It is possible to explain which record was selected and why. This traceability is valuable for an academic helpdesk and supports both maintainability and the prohibition on unsupported advice.

## 8. Expert Heuristic Review

Recruitment was not feasible in the available implementation cycle, so the project includes a documented three-persona expert heuristic desk review in `evaluation/heuristic_review_template.md`. It is not a volunteer-user study and must not be reported as one. The personas are: (1) a new student with Wi-Fi on Windows, (2) a returning student using a phone for LMS access and (3) a lecturer using classroom AV equipment. The recorded review identified sensitive ticket-field leakage and informed the full-field redaction revision, along with category-specific clarification and visible escalation status.

The review should record navigation, turn count, trust, clarity, accessibility and any revision. One design revision already evidenced in the interface is the separation of category-specific clarification menus. This prevents an LMS question from receiving Wi-Fi-only choices and directly addresses an ambiguous-request failure.

To keep evidence honest, each persona review should include the date, model version, scenario, observations and resulting change. No real credentials or personal identifiers should be collected.

## 9. Deployment and Reproducibility

The project is designed for Python 3.10 with Rasa 3.6.21 and Rasa SDK 3.6.2. Installation, Rasa training, action/API/frontend startup and tests are documented in the README. The local endpoints are port 5055 for actions, 5005 for REST and 8000 for the frontend.

The recommended startup sequence is:

```bash
source rasa-env/bin/activate
python -m pip install -r requirements.txt
rasa train
rasa run actions --port 5055
rasa run --enable-api --cors '*' --port 5005
python -m http.server 8000 --directory frontend
```

The project should be demonstrated from localhost. CORS is intentionally permissive for local use and must be restricted for deployment. The local record reset utility requires confirmation and can preserve a dated backup.

## 10. Critical Discussion

The strongest aspect of the implementation is separation of factual support content from conversational logic. This makes the source traceable and prevents every answer from becoming an uncontrolled language-model response. Rule-based consent and fallback are also safer than relying on one probabilistic policy to decide whether to store personal information.

Limitations remain. Intent accuracy is below a production target, and entity errors can reduce retrieval quality. Some articles contain future demonstration dates relative to the current local environment and must not be interpreted as actual university evidence. The knowledge base is static, so it cannot report live outages or authentication status.

Usability was not established through recruited testing, and the observed latency is local-only. The interface can be improved with visible step cards, stronger contrast in edge states and an explicit correction confirmation. The action server is a prototype; it has no authentication, encryption-at-rest or audit trail suitable for institutional deployment.

Privacy controls are useful but incomplete. Redaction is pattern-based and may miss sensitive forms. Chat tracker state is transient in this demonstration, but a real system would require retention controls, access control and deletion policies. GDPR is a useful design lens, not proof of compliance.

## 11. Conclusions

The project demonstrates a working Rasa conversational assistant that meets the core functional and technical scope. It has 40 source-labelled records, three service categories, context retention, ordered steps, correction, safe fallback and consent-based local escalation. Unit tests, core stories and a held-out NLU set provide repeatable evidence, while the local frontend makes the behavior observable.

The implementation should not be presented as a real IT service or evidence of institutional policy. Its principal contribution is a traceable, controlled design: users receive local guidance, ambiguous cases ask for clarification and unresolved issues require explicit consent. Future work should improve entity extraction, conduct genuine volunteer or documented persona evaluations, secure the action endpoint and integrate only with approved university systems.

## References

Bickmore, T. and Cassell, J. (2001) 'Relational agents: a model and implementation of building user trust', *Proceedings of the SIGCHI Conference on Human Factors in Computing Systems*, pp. 396-403.

European Commission (2018) *What is GDPR, the EU's new data protection law?* Brussels: European Commission.

Jurafsky, D. and Martin, J.H. (2025) *Speech and Language Processing: An Introduction to Natural Language Processing, Computational Linguistics, and Speech Recognition*. 3rd edn. Draft.

Rasa (2024) *Rasa Open Source Documentation*. Available at: https://rasa.com/docs/rasa/ (Accessed: 28 December 2026).

W3C (2023) *Web Content Accessibility Guidelines (WCAG) 2.2*. Available at: https://www.w3.org/TR/WCAG22/ (Accessed: 28 December 2026).
