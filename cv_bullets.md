# CV bullets

Generated from results/metrics.json. Brackets contain bootstrap intervals. See [evaluation provenance](README.md#evaluation-provenance).

- Built a legal research benchmark comparing 5 systems on 60 frozen test questions using automated evaluation. <!-- source: results/metrics.json::systems (count); systems.S4.n_questions -->
- Implemented a tool-using API agent achieving 51.7 [39.2, 64.2]% gold-point coverage under provisional automated calibration. <!-- source: results/metrics.json::systems.S4.answer_correctness -->
- Evaluated the agent against single-shot RAG: +5.8 [-1.7, +14.2] percentage-point correctness difference; the confidence interval includes zero. <!-- source: results/metrics.json::paired_differences.S4_minus_S2.answer_correctness -->
- Measured API generation cost of $0.011536/task for the agent versus $0.001575/task for RAG, including recorded retries. <!-- source: results/metrics.json::systems.S4.cost_usd_per_task; systems.S2.cost_usd_per_task -->
