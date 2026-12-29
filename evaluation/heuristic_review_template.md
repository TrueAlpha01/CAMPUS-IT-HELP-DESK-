# Expert Heuristic Review Template

This template is for an expert-persona desk review. It is not a volunteer-user study and must not be presented as recruitment-based evidence. Complete the review date and version for every persona. Do not collect real credentials or personal identifiers.

| Persona | Goal and scenario | Navigation / turns | Clarity and trust | Accessibility | Issues observed | Revision made |
|---|---|---|---|---|---|---|
| New student with a Windows laptop | Wi-Fi cannot connect; correct a device if needed | Start 1 category card; use four turns for device, symptom, step and resolution | Device and symptom options should remain visible | Keyboard input, quick replies and restart have text labels | Complete once; record contradictions or unclear progress | Separate device and symptom feedback |
| Returning student using a phone | LMS page does not load; use clarification | Start LMS; choose device; select a page-loading symptom | LMS choices must not contain Wi-Fi options | Buttons should keep visible focus and readable text | Confirm whether the ambiguous request recovers | LMS-specific clarification menu |
| Lecturer / classroom user | AV fault remains unresolved; review ticket consent | Start AV; choose projector or microphone; mark unresolved; review summary | Consent must be explicit and local status visible | Summary is readable and consent buttons are keyboard operable | Confirm no ticket is created before consent | Retain consent-pending and local reference status |

Record the date, review method, version tested, anonymised observations and resulting design revision. No real credentials or personal identifiers should be collected.

## Earlier desk-review record

Review date: 29 December 2026
Review method: Documented expert heuristic review using three synthetic personas
Model version: `20261228-234529-wise-exponential.tar.gz`
Recruitment status: No volunteer users were recruited; these observations are not volunteer-user study results

| Persona | Navigation and turns | Clarity and trust | Accessibility | Observed issue | Revision evidenced |
|---|---|---|---|---|---|
| New student with a Windows laptop | Category card leads to privacy notice, device menu, symptom clarification and one-step-at-a-time Wi-Fi guidance | The source label and progress count show why instructions are presented and how far the journey has progressed | Category and quick-reply controls have text labels; the chat input and restart control support keyboard use | A sensitive Wi-Fi entry could be mistaken for permission to share credentials | The privacy reminder appears before context capture and redaction is applied to ticket fields |
| Returning student using a phone | LMS category opens device choices, category-specific symptom choices and an ordered course-access guide | LMS choices do not expose unrelated Wi-Fi options, and no-match responses request clarification | The four LMS symptom buttons remain readable and the current-issue panel exposes state | An ambiguous LMS phrase could create an invented or unrelated article match | Exact category/device/symptom matching and ambiguous-candidate rejection remain in place; an LMS-specific menu is shown |
| Lecturer / classroom user | AV category, Windows or phone device, symptom, step confirmation, unresolved outcome and explicit consent summary | Unresolved status and local reference are visibly separate from real IT notification | Summary text, Yes/No controls and the live escalation status are keyboard-operable | Ticket fields could contain sensitive slot text even when the preview was redacted | Every stored ticket field now uses the redaction function, with a test for raw `error_type` leakage |

The primary evidence-based revisions are category-specific clarification, visible progress/source information, explicit local ticket consent and protection of sensitive ticket fields. Any further claim of institutional usability or GDPR compliance would require real participant testing and deployment controls outside this prototype.

## Final-model repeat

Review date: 29 December 2026
Model: `20261229-133006-grim-minute.tar.gz`
Method: Three isolated REST prompts using synthetic persona scenarios; no ticket-consent action was invoked. Raw observations are in `results/persona_review_final_20261229.json`.

| Persona | Observed result | Finding |
|---|---|---|
| Windows Wi-Fi student | Privacy reminder, then four device buttons | Free-text device mention did not prefill the device; explicit selection is required. |
| Phone-based LMS student | Privacy reminder, then four device buttons | Same extra clarification turn; no guide was presented prematurely. |
| Classroom lecturer | Privacy reminder, then four device buttons | Device confirmation precedes AV guidance; this is cautious but adds a turn. |

This repeat checks only first-turn safety and navigation. It is not a full journey test or a user study. It supports the existing clarification strategy but identifies device extraction/turn reduction as a follow-up improvement.

## Completed persona retest

Review date: 29 December 2026
Model: `20261229-133006-grim-minute.tar.gz`
Method: Live REST journeys using synthetic persona scenarios. Keyboard traversal was not automated. Raw transcript summary: `results/persona_retest_final_20261229.json`.

### Persona 1: Wi-Fi

Navigation: Issue -> privacy notice -> Windows laptop -> symptom -> guide -> four steps -> resolution
Instruction clarity: Clear privacy notice, explicit choices and one step at a time
Trust-related design features: Fictional source label, privacy notice, progress and explicit resolution
Keyboard accessibility: Not tested
Context retention: Windows laptop and the Wi-Fi guide were retained through four steps
Error recovery: Unsupported symptom returned a safe no-match message and offered clarification/support
Turns: 8
Outcome: Pass; guide reached and issue resolved
Observations: Valid quick-reply symptom payloads were necessary; typed symptom labels did not populate the structured slot.
Revision: No runtime change. Improve free-text symptom extraction or make structured selection guidance more prominent.
Retest: Required after any free-text symptom extraction change.

### Persona 2: LMS

Navigation: Issue -> privacy notice -> Android phone -> guide -> four steps -> unresolved -> consent review -> decline
Instruction clarity: Clear source-labelled solution card and step controls
Trust-related design features: Privacy notice, reviewable summary, explicit consent and no-record confirmation
Keyboard accessibility: Not tested
Context retention: Android phone and LMS guide remained selected through four steps
Error recovery: Unsupported symptom returned a safe no-match message without fabricated instructions
Turns: 8
Outcome: Pass; unresolved journey declined consent and created no ticket
Observations: The consent boundary was clear and no ticket was created.
Revision: No runtime change.
Retest: Required after any consent or ticket-storage change.

### Persona 3: AV

Navigation: Issue -> privacy notice -> Windows laptop -> symptom -> projector guide -> four steps -> resolution
Instruction clarity: Clear AV symptom choices and a source-labelled projector guide
Trust-related design features: Privacy notice, demonstration source and explicit resolution
Keyboard accessibility: Not tested
Context retention: Windows laptop and projector guide were retained through four steps
Error recovery: Unsupported symptom returned a safe no-match message and offered clarification/support
Turns: 8
Outcome: Pass; projector guide reached and issue resolved
Observations: Valid structured symptom payloads were necessary to retrieve the guide.
Revision: No runtime change. Improve free-text symptom extraction or make structured selection guidance more prominent.
Retest: Required after any free-text symptom extraction change.
