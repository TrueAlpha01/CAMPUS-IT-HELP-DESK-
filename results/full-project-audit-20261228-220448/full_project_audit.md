# Campus IT Helpdesk — Full Project Audit and Repair

Generated: 2026-12-28T22:11:26
Project root: `/home/sanju/campus-it-helpdesk`
Model: `models/20261228-220513-icy-rotor.tar.gz`

## Applied repairs
- Wi-Fi/LMS/AV clarification branches were already separated.
- Exact symptom matching was already enabled in the KB matcher.
- Updated action-side ticket preview, ticket summary storage and reset state.
- All eight generic fallback KB records were already present.
- Aligned domain responses with category, device, correction and outcome quick replies.
- Aligned restart with Rasa's built-in action_restart mapping.
- Deduplicated rules and aligned Wi-Fi/LMS/AV starts, clarification and correction routing.
- Validated 52 service/device/symptom article alignments against the live matcher.
- Regenerated README with current project counts, ports, commands, measured results and dataset provenance.

## Data and alignment audit
- Training: 21 intents; 429 examples; minimum per intent 12.
- Held-out NLU set: 66 examples; training overlap: 0.
- Knowledge base: 40 records; category counts `{'wifi': 13, 'lms': 15, 'av': 12}`.
- Device/symptom retrieval matrix: 52/52 passed.
- Service-start rules: `['av_issue', 'lms_issue', 'wifi_issue']`.
- Local ticket records preserved before evaluation: 5.

## Evaluation
- Action unit tests: see `results/full-project-audit-20261228-220448` logs.
- NLU evaluation exit code: 0; accuracy: 0.8939393939393939; macro-precision: 0.8795454545454546; macro-recall: 0.893939393939394; macro-F1: 0.8743506493506494.
- Core dialogue evaluation exit code: 0.
- REST end-to-end scenarios: 15/16 passed.
- Latency: median 15.57 ms; p95 17.57 ms over 20 requests.
- Academic report word count: 3436 (assignment target: 2,500–3,000).

## Failed end-to-end cases
- **Ambiguous LMS clarification**: service=lms; clarification_pending=True; expected option present=False

## Warnings / remaining work
- Academic report is 3436 words; assignment target is 2,500-3,000 words.

## Runtime endpoints
- Frontend: http://localhost:8000
- Rasa REST/API: http://localhost:5005
- Action server: http://localhost:5055

The KB source labels identify locally constructed fictional Northbridge demonstration records; they are not claims about an actual university policy. The local support tickets are simulated and are not sent to real staff.
