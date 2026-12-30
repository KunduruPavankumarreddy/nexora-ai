# 0002 — Keep candidate admission separate from answer approval

Accepted for local verification. The literal overlap score rejected a development duration paraphrase even though the embedding and normalized relation agreed. Credit full relation coverage only after literal floors and exact anchors; retain the pilot default and the 0.70 cutoff. Require the same selector, provenance check, full-snapshot contradiction review and final permission/revision check. Never substitute an answer from a rejected selection.

The original internal release CLI (not distributed) observed one candidate list and selection in memory, then applies unchanged scoring after inference. Report aggregate refusal stages, not text or citations. The CLI is serial; do not install its temporary observers in the serving process. No labels enter ranking or selection. Development controls are not evidence of generalization.

Rejected alternatives: a second model call to rewrite unsupported spans and shorter explanation prompts performed worse on independent development contrasts. Keep one selection and the classic explanation prompt. More recall remains desirable, but not at the cost of fabricated answers.
