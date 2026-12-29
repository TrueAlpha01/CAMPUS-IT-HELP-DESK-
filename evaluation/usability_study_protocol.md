# Volunteer Usability Study Protocol

## Purpose

This protocol assesses whether representative users can understand and complete the Campus IT Helpdesk Assistant's Wi-Fi, LMS and AV journeys. It does not recruit or observe participants in the current project; it provides the evidence plan required for a future consented study.

## Research framing

- This is a small formative usability study, not a clinical trial or statistical validation.
- The prototype is fictional and local. It does not contact real IT staff or university systems.
- Do not collect passwords, authentication codes, student IDs, email addresses or other personal identifiers.
- Participation is voluntary. Participants may stop at any time and request deletion of their session record.

## Participant information and consent

Give participants the participant information sheet and obtain affirmative consent before beginning. Record only:

- participant code (for example, P01);
- consent timestamp;
- study mode (in-person or supervised remote);
- device category used for the task (optional);
- task observations and anonymised ratings.

Use this consent statement:

"I have received the study information, understand that participation is voluntary and can be stopped at any time, and consent to an anonymised session record containing task outcomes, observation notes and ratings. I understand that no password or account credential should be entered."

## Procedure

1. Explain the scenario and ask the participant to use the assistant only as a helpdesk prototype.
2. Remind them not to enter a password, authentication code or personal identifier.
3. Assign one or more tasks from the task script.
4. Observe the participant without coaching unless they need a safety or stopping instruction.
5. Record completion, error/recovery events, turn count and observed confusion.
6. Invite the participant to complete the post-task questions.
7. Confirm that the session record contains no personal identifiers.
8. Retain the anonymised record only for the approved academic submission period.

## Task script

### Wi-Fi task

"You are using a Windows laptop and cannot connect to campus Wi-Fi. Use the assistant to find a relevant guide, complete the available steps and say whether the issue is resolved. Stop if you would not normally continue."

### LMS task

"You are using an Android phone and cannot open a course page. Use the assistant to find a relevant guide, complete the available steps and indicate that the issue remains unresolved. Decline any simulated support record."

### AV task

"You are using a Windows laptop and the classroom projector does not display. Use the assistant to find a relevant guide, complete the available steps and indicate whether the issue is resolved."

## Completion rules

- **Complete:** participant reaches the intended outcome without researcher intervention.
- **Partial:** participant reaches a usable guide or outcome with one or more researcher prompts.
- **Failed:** participant abandons the task or cannot reach the intended outcome.
- Record the first point of confusion and whether recovery was successful.

## Measures

For each task, record:

- participant code;
- scenario;
- consent status;
- start/end time;
- complete, partial or failed outcome;
- turn count;
- number of researcher prompts;
- confusion or recovery event;
- whether the privacy reminder was noticed;
- whether the ticket consent boundary was understood;
- whether keyboard-only operation was possible;
- post-task difficulty rating (1 = very difficult, 5 = very easy);
- task-confidence rating (1 = not confident, 5 = very confident).

## Post-task questions

1. Was the assistant's purpose clear?
2. Could you tell what information was being requested?
3. Were the troubleshooting steps understandable?
4. Did you understand when a simulated support record would be created?
5. Which point, if any, caused confusion or required a restart?
6. Did you encounter any keyboard, focus or screen-reading difficulty?
7. What one change would make the assistant easier to use?

## Evidence and reporting

Store completed observations in `evaluation/usability_results_template.csv` or a separate approved spreadsheet. Report participant count, task outcomes, median turns, completion rate, common failure points and anonymised observations. Do not report an individual as "passed" or "failed" based on inferred ability.

No live participant data are claimed in this project. The existing REST persona retest remains heuristic evidence.
