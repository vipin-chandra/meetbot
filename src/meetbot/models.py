from __future__ import annotations

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field


class TranscriptSegment(BaseModel):
    speaker: str = "Unknown"
    text: str
    timestamp: datetime | None = None


class ActionItem(BaseModel):
    description: str
    owner: str | None = None
    due_date: str | None = None
    priority: Literal["low", "medium", "high"] = "medium"


class EmailDraft(BaseModel):
    subject: str
    to: list[str] = Field(default_factory=list)
    cc: list[str] = Field(default_factory=list)
    body: str
    purpose: str = ""


class Reminder(BaseModel):
    title: str
    description: str
    due_at: str
    related_action: str | None = None


class FollowUpMeeting(BaseModel):
    title: str
    purpose: str
    suggested_duration_minutes: int = 30
    suggested_attendees: list[str] = Field(default_factory=list)
    suggested_time_notes: str = ""
    agenda: list[str] = Field(default_factory=list)


class SpeakerHighlight(BaseModel):
    speaker: str
    key_points: list[str] = Field(default_factory=list)


class MeetingAnalysis(BaseModel):
    title: str
    meeting_date: str | None = None
    executive_summary: str
    detailed_summary: str
    topics_discussed: list[str] = Field(default_factory=list)
    speaker_highlights: list[SpeakerHighlight] = Field(default_factory=list)
    decisions: list[str] = Field(default_factory=list)
    action_items: list[ActionItem] = Field(default_factory=list)
    email_drafts: list[EmailDraft] = Field(default_factory=list)
    reminders: list[Reminder] = Field(default_factory=list)
    follow_up_meetings: list[FollowUpMeeting] = Field(default_factory=list)
    open_questions: list[str] = Field(default_factory=list)
