# CV bullets

Generated from results/v1_1/publication/metrics.json. Intervals are 95% paired bootstrap intervals. The later comparison is post-hoc; missing judge scores are excluded only from affected metrics. See [evaluation provenance](README.md#evaluation-provenance).

- Built a custom legal research agent over 420 judgments and 11,267 paragraphs; compared 5 systems on 60 frozen questions using automated evaluation. <!-- source: results/v1_1/publication/metrics.json::benchmark.documents; benchmark.paragraphs; benchmark.systems; benchmark.test_questions -->
- Measured RAG at $0.001578/task versus $0.010839 for the API agent (6.9×); paired agent-minus-RAG correctness +2.5 [-6.0, +10.2] pp (n=59), CI includes zero. <!-- source: results/v1_1/publication/metrics.json::comparison.rag_cost_usd; comparison.agent_cost_usd; comparison.agent_to_rag_cost_ratio; comparison.paired_agent_minus_rag -->
- Compared 7 retrieval configurations on 15 answerable dev and 100 paraphrased queries; no simple setup bug found, retained original hybrid; post-hoc agent change -3.4 [-9.3, +0.8] pp (n=59). <!-- source: results/v1_1/publication/metrics.json::retrieval.configurations; retrieval.answerable_dev_questions; retrieval.paraphrased_queries; retrieval.simple_setup_bug_found; comparison.retrieval_changed; comparison.paired_agent_change -->
