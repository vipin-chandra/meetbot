from __future__ import annotations

from pathlib import Path

from meetbot.transcript import TranscriptStore


def transcribe_audio_file(
    audio_path: Path,
    model_size: str = "base",
    language: str | None = None,
) -> TranscriptStore:
    """
    Transcribe a recorded meeting (WAV/MP3/M4A) using faster-whisper.
    Speaker diarization is not included; use live Zoom captions for who-said-what.
    """
    from faster_whisper import WhisperModel

    model = WhisperModel(model_size, device="cpu", compute_type="int8")
    segments, _info = model.transcribe(
        str(audio_path),
        language=language,
        vad_filter=True,
        word_timestamps=False,
    )

    store = TranscriptStore()
    for seg in segments:
        store.add("Speaker", seg.text.strip())
    return store
