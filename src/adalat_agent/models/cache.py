"""Content-addressed responses; credentials never enter cache keys or files."""

import hashlib
import json
from pathlib import Path

from adalat_agent.data.io import json_text
from adalat_agent.schemas import ModelResponse


class ResponseCache:
    def __init__(self, directory: Path):
        self.directory = directory

    @staticmethod
    def key(identity: dict, request: dict) -> str:
        return hashlib.sha256(
            json_text({"identity": identity, "request": request}).encode()
        ).hexdigest()

    def get(self, key: str) -> tuple[ModelResponse, dict] | None:
        path = self.directory / f"{key}.json"
        if not path.exists():
            return None
        record = json.loads(path.read_text(encoding="utf-8"))
        if record["key"] != key:
            raise ValueError("Response-cache key mismatch")
        return ModelResponse.model_validate(record["response"]), record["raw_response"]

    def put_error(self, identity: dict, request: dict, status: int, raw_response) -> str:
        """Archive failed requests privately for diagnosis, never as cache hits.

        The request body has no authentication headers. Negative responses are
        not replayed and their missing token usage is never imputed.
        """
        record = {
            "identity": identity,
            "request": request,
            "http_status": status,
            "raw_response": raw_response,
        }
        key = "error-" + hashlib.sha256(json_text(record).encode()).hexdigest()
        self.directory.mkdir(parents=True, exist_ok=True)
        try:
            with (self.directory / f"{key}.json").open("x", encoding="utf-8") as handle:
                handle.write(json_text(record) + "\n")
        except FileExistsError:
            pass
        return key

    def put(self, key: str, response: ModelResponse, raw: dict) -> ModelResponse:
        self.directory.mkdir(parents=True, exist_ok=True)
        # Never replace an existing response: an identical request may still
        # produce a different sample or use a changed provider deployment.
        path = self.directory / f"{key}.json"
        if path.exists():
            existing = json.loads(path.read_text(encoding="utf-8"))
            if existing["raw_response"] != raw:
                key = hashlib.sha256(
                    json_text({"request_key": key, "raw_response": raw}).encode()
                ).hexdigest()
                path = self.directory / f"{key}.json"
                response = response.model_copy(update={"cache_key": key})
        record = {"key": key, "response": response.model_dump(mode="json"), "raw_response": raw}
        try:
            with path.open("x", encoding="utf-8") as handle:
                handle.write(json_text(record) + "\n")
        except FileExistsError:
            pass
        return response
