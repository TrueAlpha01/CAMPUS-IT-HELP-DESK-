# Campus IT Helpdesk — Full Project Audit and Repair

Generated: 2026-12-28T20:51:39
Project root: `/home/sanju/campus-it-helpdesk`
Model: `models/20261228-204230-freezing-bean.tar.gz`

## Applied repairs
- Separated Wi-Fi symptom menu from LMS/AV symptom menus.
- Exact symptom matching was already enabled in the KB matcher.
- Action file required no additional edits beyond verified alignment.
- All eight generic fallback KB records were already present.
- Aligned domain responses with category, device, correction and outcome quick replies.
- Aligned restart with Rasa's built-in action_restart mapping.
- Deduplicated rules and aligned Wi-Fi/LMS/AV starts, clarification and correction routing.
- Validated 52 service/device/symptom article alignments against the live matcher.
- Regenerated README with current project counts, ports, commands, measured results and dataset provenance.

## Data and alignment audit
- Training: 21 intents; 419 examples; minimum per intent 12.
- Held-out NLU set: 66 examples; training overlap: 0.
- Knowledge base: 40 records; category counts `{'wifi': 13, 'lms': 15, 'av': 12}`.
- Device/symptom retrieval matrix: 52/52 passed.
- Service-start rules: `['av_issue', 'lms_issue', 'wifi_issue']`.
- Local ticket records preserved before evaluation: 5.

## Evaluation
- Action unit tests: see `results/full-project-audit-20261228-204209` logs.
- NLU evaluation exit code: 0; accuracy: 0.8939393939393939; macro-precision: 0.8803030303030305; macro-recall: 0.893939393939394; macro-F1: 0.8764069264069264.
- Core dialogue evaluation exit code: 0.
- REST end-to-end scenarios: 13/15 passed.
- Latency: median 22.58 ms; p95 27.97 ms over 20 requests.
- Academic report word count: 3436 (assignment target: 2,500–3,000).

## Failed end-to-end cases
- **Ambiguous Wi-Fi clarification**: service=wifi; clarification_pending=True; expected option present=False
- **Ambiguous LMS clarification**: service=lms; clarification_pending=True; expected option present=False

## Warnings / remaining work
- Academic report is 3436 words; assignment target is 2,500-3,000 words.

## Runtime endpoints
- Frontend: http://localhost:8000
- Rasa REST/API: http://localhost:5005
- Action server: http://localhost:5055

The KB source labels identify locally constructed fictional Northbridge demonstration records; they are not claims about an actual university policy. The local support tickets are simulated and are not sent to real staff.
