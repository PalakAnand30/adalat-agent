# Design decisions

Adalat Agent was built by Palak Anand with AI-assisted coding using OpenAI Codex.
This log records the choices needed to understand the current implementation.
Run identities, frozen datasets and measurements are recorded in the saved
artifacts; [README.md](README.md#evaluation-provenance) explains evaluation provenance.

## Focused judgment corpus

Choose bail/personal liberty and motor accident compensation rather than the full
Supreme Court collection. A focused corpus makes source inspection and citation
linking feasible while retaining connected cases. The selection window, keywords
and quality filters are explicit in `configs/data.yaml`. The resulting findings
are about this corpus, not Indian law as a whole.

## Paragraph evidence and stable identifiers

Use judgment-body paragraphs as retrieval and citation units. Stable `doc_id#pN`
identifiers connect retrieval, tool exposure, final answers and gold support.
This is more auditable than citations to opaque fixed-length chunks, although PDF
extraction/numbering errors and long paragraphs remain limitations. Editorial
headnotes are not treated as judgment-body evidence.

## Hybrid retrieval

Combine BM25 and sentence-transformer/FAISS rankings with reciprocal rank fusion.
RRF avoids assuming that sparse and dense scores share a scale. Dense retrieval
uses token windows to avoid silently discarding long paragraphs. The saved lexical
lookup diagnostic does not establish hybrid superiority; its rankings and report
are retained so that this design choice can be challenged with evidence.

## Custom agent loop and bounded tools

Implement planning/tool execution directly instead of using an agent framework.
The five tools expose search, bounded reading, citation links, case lookup and a
structured finish. Pydantic validation, bounded repair, explicit truncation and
step/token budgets make malformed calls and budget exits observable. Tool result
visibility is tracked separately from unexposed raw retrieval hits.

## Shared model interface and fair comparisons

Use one model interface for API and local backends. Baselines and agents share the
corpus, output contract and scoring definitions. The closed-book condition has no
retrieval; the citation-tool ablation changes only the configured tool availability
within its intended comparison. The local/API experiment changes several model and
backend properties together, so it does not isolate model size.

## Frozen questions and traceable attempts

Use dev for prompt/settings decisions and freeze test bytes before evaluation.
Keep append-only prediction histories rather than replacing failed attempts with
successes. Exact model IDs, prompt versions, seeds, dataset hashes and original
trace hashes remain available in the publication inputs and recorded metadata.
Alternative gold and benchmark ambiguities are flagged without rewriting scores.

## Cost reservations and response caching

Reserve a conservative request cost before sending it, then settle known usage or
retain uncertain liability when billing is unresolved. Include retry charges in
measured generation cost. Cache responses for resumption; keep raw provider caches
and credentials local. Local API cost excludes hardware/electricity, and measured
active latency excludes idle waits between attempts.

## Automated grading and statistical reporting

Use a fixed point-coverage rubric and factual-claim support decisions. Compare the
judge with a separately authored automated reference on dev; retain provenance
instead of describing it as independent human validation. Bootstrap questions,
not individual claims, and use paired draws for system comparisons. Faithfulness
excludes answers without factual claims; exact gold-overlap citation metrics can
penalize valid alternatives. Type-level comparisons remain exploratory.

## Diagnostic failure labels

Apply explicit trace rules first, then semantic adjudication for residual cases.
Use one primary label with documented precedence to support counts and examples.
These are diagnostic hypotheses, not established causes. Expose benchmark/judge
issue flags and verbatim evidence while preserving the original measurement.

## Saved-results release

Ship the current source, tests, settings, report, figures and the minimal
checksummed reproduction inputs. Keep operational logs, rejected settings,
old worker snapshots, duplicate source archives and model caches local. A scripted
regression fixture remains under `tests/fixtures/`, separate from measured results.

The public replay demo uses saved dev answers and makes no model calls. Actual
browser screenshots show an answer and abstention. A separate clean-clone check
validates the locked environment and report arithmetic without new inference.
Human review and broader experiments remain future work, not completed claims.

## v1.1 summary

- Investigated retrieval using development questions only; the test set stayed frozen.
- Compared sparse, dense and hybrid retrieval with separate lexical and paraphrased diagnostics.
- Audited prefixes, paragraph windows, vector normalization and index similarity.
- Retained the original balanced MiniLM hybrid after the development comparison.
- Completed one pre-registered post-hoc replication with unchanged scientific settings.
- Preserved original results and recorded the unscored answer without imputing a score.
- Added optional blinded author spot-check tooling; no human validation is claimed without labels.
- Generated reports, figures and CV claims from saved results with paired confidence intervals.
- Verified offline reproduction and isolated clean-clone checks without new inference.
- Detailed execution history is preserved in [the operational log](docs/RUN_LOG.md).
