"""S1 closed-book and S2 single-shot RAG share the final-answer contract."""

from time import perf_counter

from adalat_agent.agent.loop import Episode
from adalat_agent.tools.schemas import SearchJudgments


def run_system(task_id, system_id, question, client, corpus, config, trace):
    if system_id == "S1":
        return Episode(
            task_id, system_id, question, client, corpus, config.agent, trace, kind="closed_book"
        ).run()
    if system_id == "S2":
        # Exactly one retrieval and one model call. Full retrieved paragraphs,
        # rather than snippets, provide the baseline's supplied evidence.
        started = perf_counter()
        hits = corpus.retriever.search(
            SearchJudgments(query=question, k=config.retrieval.top_k), "hybrid"
        )
        trace.write(
            "baseline_retrieval",
            {
                "query": question,
                "k": config.retrieval.top_k,
                "latency_seconds": perf_counter() - started,
                "para_ids": [hit.para_id for hit in hits],
            },
        )
        evidence = {
            "paragraphs": [
                {
                    "para_id": hit.para_id,
                    "doc_id": hit.doc_id,
                    "case_name": hit.case_name,
                    "year": hit.year,
                    "text": hit.text,
                }
                for hit in hits
            ]
        }
        return Episode(
            task_id,
            system_id,
            question,
            client,
            corpus,
            config.agent,
            trace,
            kind="single_shot_rag",
        ).run(evidence, started_at=started)
    disabled = set(config.eval.systems[system_id].disabled_tools)
    return Episode(
        task_id, system_id, question, client, corpus, config.agent, trace, disabled=disabled
    ).run()
