"""Minimal local Gradio research demo: question, visible actions, and cited paragraphs."""

from pathlib import Path

from adalat_agent.agent.workflow import research
from adalat_agent.data.validate import read_jsonl


def display_result(root, prediction, corpus):
    rows = []
    for para_id in prediction.final.citations:
        paragraph = corpus.paragraphs.get(para_id)
        if paragraph is not None:
            case_name = corpus.documents[paragraph.doc_id].metadata.case_name
            rows.append(
                [para_id, case_name, f"{paragraph.page_start}–{paragraph.page_end}", paragraph.text]
            )
    actions = []
    for event in read_jsonl(root / prediction.trace_path):
        data = event["data"]
        if event["kind"] == "model_request":
            data = {key: data[key] for key in ("max_output_tokens", "seed", "force_finish")}
        elif event["kind"] == "model_response":
            data = {key: data[key] for key in ("message", "usage", "cache_hit", "latency_seconds")}
        elif event["kind"] in ("metadata", "episode_end"):
            continue
        actions.append({"step": event["sequence"], "event": event["kind"], "detail": data})
    answer = prediction.final.answer
    if prediction.final.abstain:
        answer += "\n\nAbstention reason: " + prediction.final.abstain_reason
    status = f"Episode: {prediction.status}. "
    if prediction.usage_complete:
        status += (
            f"Recorded tokens: {prediction.input_tokens} input, {prediction.output_tokens} output. "
            f"Estimated new-call API cost: ${prediction.charged_cost_usd:.6f}."
        )
    else:
        status += "Provider usage is incomplete; see the trace for the failure."
    return answer, actions, rows, status


def build_demo(root: Path, config, *, env_file: Path | None = None, runner=research):
    import gradio as gr

    def answer_question(question, system):
        if not question.strip():
            return "Enter a research question.", [], [], ""
        try:
            prediction, corpus = runner(root, config, question, system, env_file=env_file)
            return display_result(root, prediction, corpus)
        except (OSError, ValueError) as exc:
            return "Research could not start.", [], [], str(exc)

    with gr.Blocks(title="Adalat Agent", analytics_enabled=False) as app:
        gr.Markdown("# Adalat Agent\n\n" + config.agent.disclaimer)
        question = gr.Textbox(label="Research question", lines=3)
        system = gr.Dropdown(
            label="System",
            value="S4",
            choices=[
                ("API agent", "S4"),
                ("Local agent", "S3"),
                ("API agent without citation following", "S5"),
                ("Single-shot RAG", "S2"),
                ("Closed-book API model", "S1"),
            ],
        )
        run = gr.Button("Research", variant="primary")
        answer = gr.Textbox(label="Answer", lines=8, interactive=False)
        status = gr.Textbox(label="Run status", interactive=False)
        trace = gr.JSON(label="Research actions and evidence")
        citations = gr.Dataframe(
            label="Cited paragraphs",
            headers=["Paragraph", "Case", "PDF pages", "Text"],
            datatype=["str", "str", "str", "str"],
            wrap=True,
            interactive=False,
        )
        run.click(
            answer_question,
            inputs=[question, system],
            outputs=[answer, trace, citations, status],
            concurrency_limit=1,
            api_name="research",
        )
    return app


def build_replay_demo(root, config):
    """Public saved dev episodes, with no clients, keys, full corpus or index."""
    import json

    import gradio as gr

    from adalat_agent.reporting.language import PROVENANCE_NOTE
    from adalat_agent.reporting.publication import load_release

    directory, rows, _, _, traces, _ = load_release(root)
    paragraphs = {r["para_id"]: r for r in read_jsonl(directory / "paragraphs.jsonl")}
    documents = {r["doc_id"]: r for r in json.loads((directory / "documents.json").read_text())}
    items = {item.id: item for item, _ in rows.values() if item.split == "dev"}
    default = "seed-006-single_document_fact-1"
    if default not in items:
        default = sorted(items)[0]

    def replay(task, system):
        item, p = rows[f"dev:{system}:{task}"]
        answer = p.final.answer
        if p.final.abstain:
            answer += "\n\nAbstention reason: " + p.final.abstain_reason
        evidence = []
        for pid in p.final.citations:
            if pid in paragraphs:
                para = paragraphs[pid]
                evidence.append(
                    f"**{pid}** — {documents[para['doc_id']]['case_name']}\n\n> "
                    + para["text"].replace("\n", "\n> ")
                )
        status = (
            f"SAVED DEV REPLAY · {p.system_id} · {p.status} · "
            f"Historical tokens: {p.input_tokens} in / {p.output_tokens} out. "
            f"Original attempt API charge: ${p.charged_cost_usd:.6f}. "
            "Replay makes no model calls."
        )
        return (
            item.question,
            answer,
            status,
            traces[f"dev:{system}:{task}"],
            "\n\n".join(evidence) or "No supporting citations: this saved answer abstains.",
        )

    initial = replay(default, "S4")
    with gr.Blocks(title="Adalat Agent — saved dev replay", analytics_enabled=False) as app:
        gr.Markdown(
            "# Adalat Agent\n\n**Saved dev replay** · "
            + config.agent.disclaimer
            + "\n\nAutomated evaluation. Explore recorded answers and evidence without API keys."
        )
        with gr.Accordion("Evaluation provenance", open=False):
            gr.Markdown(PROVENANCE_NOTE)
        with gr.Row():
            task = gr.Dropdown(
                label="Saved dev question",
                value=default,
                choices=[(item.question, key) for key, item in sorted(items.items())],
            )
            system = gr.Dropdown(
                label="System",
                value="S4",
                choices=[
                    ("API agent · S4", "S4"),
                    ("Single-shot RAG · S2", "S2"),
                    ("Local agent · S3", "S3"),
                    ("No citation tool · S5", "S5"),
                    ("Closed-book · S1", "S1"),
                ],
            )
        run = gr.Button("Replay saved answer", variant="primary")
        question = gr.Textbox(label="Research question", value=initial[0], interactive=False)
        answer = gr.Textbox(label="Recorded answer", value=initial[1], lines=7, interactive=False)
        status = gr.Textbox(label="Replay status", value=initial[2], interactive=False)
        citations = gr.Markdown(
            label="Cited paragraphs",
            value=initial[4],
        )
        trace = gr.JSON(label="Public tool actions (model messages omitted)", value=initial[3])
        run.click(
            replay,
            inputs=[task, system],
            outputs=[question, answer, status, trace, citations],
            api_name="replay",
            concurrency_limit=1,
        )
    return app
