"""One append-only JSONL trace per episode, with typed events and stable ordering."""

from pathlib import Path

from adalat_agent.schemas import TraceEvent


class TraceWriter:
    def __init__(self, path: Path, episode_id: str, metadata: dict, *, root: Path | None = None):
        path.parent.mkdir(parents=True, exist_ok=True)
        path.open("x", encoding="utf-8").close()
        self.path, self.episode_id, self.sequence = path, episode_id, 0
        self.label = str(path.relative_to(root)) if root else str(path)
        self.write("metadata", metadata)

    def write(self, kind: str, data: dict) -> None:
        event = TraceEvent(episode_id=self.episode_id, sequence=self.sequence, kind=kind, data=data)
        with self.path.open("a", encoding="utf-8") as handle:
            handle.write(event.model_dump_json() + "\n")
        self.sequence += 1
