from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path

from meetbot.models import TranscriptSegment


class TranscriptStore:
    """Accumulates transcript segments and persists them."""

    def __init__(self) -> None:
        self.segments: list[TranscriptSegment] = []
        self._last_text_by_speaker: dict[str, str] = {}

    def add(self, speaker: str, text: str, timestamp: datetime | None = None) -> None:
        text = text.strip()
        if not text:
            return
        speaker = speaker.strip() or "Unknown"
        prev = self._last_text_by_speaker.get(speaker, "")
        if text == prev or (prev and text.startswith(prev) and len(text) - len(prev) < 3):
            return
        self._last_text_by_speaker[speaker] = text
        self.segments.append(
            TranscriptSegment(
                speaker=speaker,
                text=text,
                timestamp=timestamp or datetime.now(timezone.utc),
            )
        )

    def merge_adjacent(self) -> list[TranscriptSegment]:
        if not self.segments:
            return []
        merged: list[TranscriptSegment] = [self.segments[0].model_copy()]
        for seg in self.segments[1:]:
            last = merged[-1]
            if seg.speaker == last.speaker:
                last.text = f"{last.text} {seg.text}".strip()
            else:
                merged.append(seg.model_copy())
        return merged

    def to_plain_text(self) -> str:
        lines = []
        for seg in self.merge_adjacent():
            ts = ""
            if seg.timestamp:
                ts = seg.timestamp.strftime("%H:%M:%S")
                ts = f"[{ts}] "
            lines.append(f"{ts}{seg.speaker}: {seg.text}")
        return "\n".join(lines)

    def save(self, path: Path) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        data = [s.model_dump(mode="json") for s in self.merge_adjacent()]
        path.write_text(json.dumps(data, indent=2), encoding="utf-8")

    @classmethod
    def load(cls, path: Path) -> TranscriptStore:
        store = cls()
        raw = json.loads(path.read_text(encoding="utf-8"))
        for item in raw:
            ts = item.get("timestamp")
            timestamp = datetime.fromisoformat(ts) if ts else None
            store.segments.append(
                TranscriptSegment(
                    speaker=item.get("speaker", "Unknown"),
                    text=item["text"],
                    timestamp=timestamp,
                )
            )
        return store
