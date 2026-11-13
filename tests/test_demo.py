"""Construct the demo and render an episode without credentials or network calls."""

import asyncio
import json

from test_agent import Scripted, action, corpus, project, run_episode  # noqa: F401 - share synthetic pytest fixtures

from adalat_agent.demo.app import build_demo, display_result


def test_demo_build_and_render(tmp_path, project, corpus, monkeypatch):  # noqa: F811
    monkeypatch.setenv("GRADIO_ANALYTICS_ENABLED", "False")
    client = Scripted(
        project.models.large,
        [
            action("read_document", doc_id="a", start_para=1, end_para=1),
            action(
                "finish",
                answer="Delay justified bail. [a#p1]",
                citations=["a#p1"],
                abstain=False,
                abstain_reason=None,
            ),
        ],
    )
    prediction = run_episode(tmp_path, project, corpus, client)
    rendered = display_result(tmp_path, prediction, corpus)
    assert rendered[2][0][0] == "a#p1" and rendered[1]

    async def check():
        import gradio as gr
        from fastapi.testclient import TestClient

        # Gradio's sync construction creates orphan event loops for its locks.
        # Build inside one running loop so asyncio.run owns their lifecycle.
        app = build_demo(tmp_path, project, runner=lambda *args, **kwargs: (prediction, corpus))
        app.theme = gr.themes.Default()  # launch() normally sets the theme.
        config = app.get_config_file()
        app.config = config  # launch() normally prepares this before serving routes.
        assert "not legal advice" in json.dumps(config)
        assert config["dependencies"][0]["api_name"] == "research"
        with TestClient(gr.routes.App.create_app(app)) as browser:
            response = browser.get("/")
            assert response.status_code == 200 and "Adalat Agent" in response.text
        app.close()

    asyncio.run(check())
