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
