"""Prepare the offline documentation review; no inference or test investigation."""

from pathlib import Path

from adalat_agent.reporting.documentation_audit import prepare

if __name__ == "__main__":
    result = prepare(Path.cwd())
    print("Presentation facts and dev-only timing projection saved; no model calls.")
    print(f"Agent/RAG API cost ratio: {result['agent_to_rag_api_cost_ratio']:.6f}")
