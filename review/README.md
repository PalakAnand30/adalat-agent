# Human checkpoints

Phase 4 exports `testset_review.csv` and a readable `testset_review.md` here.
Palak must review every candidate, accept/edit/reject it, correct answer points,
and confirm the support paragraphs. Processing must stop until her completed
`testset_review_done.csv` exists and validates. Only verified items enter the
final splits; freeze the test file and record its SHA-256 before evaluation.

Phase 6 exports `judge_calibration.csv`. Palak must score every sampled answer
with the supplied rubric and save `judge_calibration_done.csv`. Scores remain
untrusted until agreement is computed. If kappa is below the configured
threshold, revise only on dev answers and calibrate on fresh items.

Review files are ignored by default to avoid leaking the held-out test set.
These instructions are scaffolding; checkpoint import/export is implemented
in its corresponding phase. Do not create empty completed files to bypass it.
