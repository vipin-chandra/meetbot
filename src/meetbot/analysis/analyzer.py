from __future__ import annotations

import json
from datetime import datetime

from openai import OpenAI

from meetbot.analysis.prompts import SYSTEM_PROMPT, USER_PROMPT_TEMPLATE
from meetbot.models import MeetingAnalysis
from meetbot.transcript import TranscriptStore


class MeetingAnalyzer:
    def __init__(self, api_key: str, model: str = "gpt-4o-mini", temperature: float = 0.2) -> None:
        if not api_key:
            raise ValueError(
                "OPENAI_API_KEY is required. Set it in .env (see .env.example)."
            )
        self.client = OpenAI(api_key=api_key)
        self.model = model
        self.temperature = temperature

    def analyze(
        self,
        store: TranscriptStore,
        title_hint: str = "Meeting",
        date_hint: str | None = None,
    ) -> MeetingAnalysis:
        transcript = store.to_plain_text()
        if not transcript.strip():
            raise ValueError("Transcript is empty. Nothing to analyze.")

        date_hint = date_hint or datetime.now().strftime("%Y-%m-%d")
        user_prompt = USER_PROMPT_TEMPLATE.format(
            title_hint=title_hint,
            date_hint=date_hint,
            transcript=transcript,
        )

        response = self.client.chat.completions.create(
            model=self.model,
            temperature=self.temperature,
            response_format={"type": "json_object"},
            messages=[
                {"role": "system", "content": SYSTEM_PROMPT},
                {"role": "user", "content": user_prompt},
            ],
        )

        raw = response.choices[0].message.content or "{}"
        data = json.loads(raw)
        return MeetingAnalysis.model_validate(data)
