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
Do not create empty completed files to bypass the checkpoints.

## Owner-authorised AI review

Palak has explicitly delegated the current test-set review to AI. AI evidence
confirmations are recorded as `yes` with `review_method=ai` and an AI reviewer
name. They are not Palak's attestations. `not_applicable` marks unused fields.
Preserve the original review and evidence-analysis artifacts for comparison.

```sh
uv run --locked adalat-agent import-testset-review --review-method ai
```

The importer requires the selected method to match each retained CSV row.
Every imported item records its verification method; the manifest records
human checkpoint 1 as `replaced_by_ai_review`, not completed. AI review can
share errors with question generation or judging, so eventual findings must
describe the benchmark as AI-reviewed. The original human-verification
requirement is not met by this alternative. Human judge calibration remains
required and has not been delegated.

## Test-set review procedure

Generation and independent model screening produce unverified candidates, never
final evaluation items. The Markdown export includes full gold paragraphs,
their case names and PDF page ranges. For unanswerable items it also shows the
seed context and full retrieved counter-evidence candidates. A retrieval miss
does not prove that the corpus lacks an answer.

Review every CSV row:

1. Set `decision` to `accept`, `edit`, or `reject`.
2. For answerable items, check the named cases, question, every answer point,
   and paragraph IDs against the full text. Set `support_confirmed=yes` only
   after confirming them. Distinguish holdings from quoted submissions.
3. For unanswerable items, search the corpus and check the full named case.
   Set `unanswerable_confirmed=yes` only after confirming the missing evidence.
   Reject a question if the corpus can answer it, or its premise is unclear.
4. Add your name in `reviewer` for accepted/edited items. If you change a
   question, answer points or support, use `edit` and explain in `review_notes`.
   Flagged drafts also require `edit` and notes explaining how the flags were
   addressed or why the full paragraphs resolve an automatic-check mistake.
5. Keep JSON arrays valid in `gold_answer_points` and `gold_support`, for
   example `["First point", "Second point"]`. Keep the ID, type, and proposed
   split unchanged. Preserve all rows, marking unwanted ones `reject`.
6. Save the completed copy as `review/testset_review_done.csv`.

The importer checks completeness, confirmations, source separation, artifact
hashes, and sufficient verified items in every split/type. It selects balanced
splits with the fixed seed and freezes the test hash only after these checks.
If too few good candidates remain, it stops without freezing; request more
candidates instead of accepting weak ones to fill a quota.

```sh
uv run --locked adalat-agent import-testset-review
```

Generation can be resumed after a quota interruption using the saved run ID:

```sh
uv run --locked adalat-agent draft-testset --resume RUN_ID --env-file .env --confirm
```

The generator preserves review edits on resumption and refuses to overwrite a
completed review file. A partial generation is not ready for final import.

For rejected JSON or an explicit temporary over-capacity response, the driver permits
only one additional attempt per failed stage and keeps the same cumulative
spending cap. It does not retry quota failures:

```sh
uv run --locked python scripts/resume_testset.py RUN_ID --env-file .env --confirm
```
