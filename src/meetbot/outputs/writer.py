from __future__ import annotations

import json
from datetime import datetime, timedelta
from pathlib import Path
from textwrap import dedent

from meetbot.models import MeetingAnalysis


def write_meeting_outputs(
    analysis: MeetingAnalysis,
    output_dir: Path,
    meeting_slug: str | None = None,
) -> dict[str, Path]:
    slug = meeting_slug or _slugify(analysis.title)
    base = output_dir / slug
    base.mkdir(parents=True, exist_ok=True)

    paths: dict[str, Path] = {}

    md_path = base / "summary.md"
    md_path.write_text(_render_markdown(analysis), encoding="utf-8")
    paths["summary"] = md_path

    json_path = base / "analysis.json"
    json_path.write_text(
        analysis.model_dump_json(indent=2),
        encoding="utf-8",
    )
    paths["analysis"] = json_path

    emails_dir = base / "email_drafts"
    emails_dir.mkdir(exist_ok=True)
    for i, draft in enumerate(analysis.email_drafts, 1):
        eml = emails_dir / f"{i:02d}_{_slugify(draft.subject)[:40]}.txt"
        eml.write_text(
            dedent(
                f"""\
                To: {', '.join(draft.to) or '(fill in)'}
                CC: {', '.join(draft.cc) or ''}
                Subject: {draft.subject}
                Purpose: {draft.purpose}

                {draft.body}
                """
            ),
            encoding="utf-8",
        )
    paths["emails"] = emails_dir

    reminders_dir = base / "reminders"
    reminders_dir.mkdir(exist_ok=True)
    for i, rem in enumerate(analysis.reminders, 1):
        ics = reminders_dir / f"{i:02d}_{_slugify(rem.title)[:40]}.ics"
        ics.write_text(_ics_event(rem.title, rem.description, rem.due_at), encoding="utf-8")
    paths["reminders"] = reminders_dir

    followups_path = base / "follow_up_meetings.md"
    followups_path.write_text(_render_followups(analysis), encoding="utf-8")
    paths["follow_ups"] = followups_path

    actions_path = base / "action_items.md"
    actions_path.write_text(_render_actions(analysis), encoding="utf-8")
    paths["actions"] = actions_path

    return paths


def _slugify(text: str) -> str:
    safe = "".join(c if c.isalnum() else "_" for c in text.lower())
    return "_".join(filter(None, safe.split("_")))[:60] or "meeting"


def _render_markdown(a: MeetingAnalysis) -> str:
    lines = [
        f"# {a.title}",
        "",
        f"**Date:** {a.meeting_date or 'N/A'}",
        "",
        "## Executive Summary",
        a.executive_summary,
        "",
        "## Detailed Summary",
        a.detailed_summary,
        "",
        "## Topics Discussed",
    ]
    lines.extend(f"- {t}" for t in a.topics_discussed)
    lines.extend(["", "## Who Said What"])
    for sh in a.speaker_highlights:
        lines.append(f"### {sh.speaker}")
        for pt in sh.key_points:
            lines.append(f"- {pt}")
    lines.extend(["", "## Decisions"])
    lines.extend(f"- {d}" for d in a.decisions)
    lines.extend(["", "## Action Items"])
    for item in a.action_items:
        owner = f" ({item.owner})" if item.owner else ""
        due = f" — due {item.due_date}" if item.due_date else ""
        lines.append(f"- [{item.priority}] {item.description}{owner}{due}")
    lines.extend(["", "## Open Questions"])
    lines.extend(f"- {q}" for q in a.open_questions)
    return "\n".join(lines)


def _render_actions(a: MeetingAnalysis) -> str:
    lines = ["# Action Items", ""]
    for i, item in enumerate(a.action_items, 1):
        lines.append(f"## {i}. {item.description}")
        if item.owner:
            lines.append(f"- **Owner:** {item.owner}")
        if item.due_date:
            lines.append(f"- **Due:** {item.due_date}")
        lines.append(f"- **Priority:** {item.priority}")
        lines.append("")
    return "\n".join(lines)


def _render_followups(a: MeetingAnalysis) -> str:
    lines = ["# Suggested Follow-Up Meetings", ""]
    for m in a.follow_up_meetings:
        lines.append(f"## {m.title}")
        lines.append(m.purpose)
        lines.append(f"- **Duration:** {m.suggested_duration_minutes} min")
        if m.suggested_attendees:
            lines.append(f"- **Attendees:** {', '.join(m.suggested_attendees)}")
        if m.suggested_time_notes:
            lines.append(f"- **Scheduling notes:** {m.suggested_time_notes}")
        if m.agenda:
            lines.append("- **Agenda:**")
            lines.extend(f"  - {x}" for x in m.agenda)
        lines.append("")
    return "\n".join(lines)


def _ics_event(title: str, description: str, due_at: str) -> str:
    start = datetime.utcnow() + timedelta(days=1)
    try:
        start = datetime.fromisoformat(due_at.replace("Z", "+00:00"))
    except ValueError:
        pass
    end = start + timedelta(minutes=30)
    fmt = "%Y%m%dT%H%M%SZ"

    return dedent(
        f"""\
        BEGIN:VCALENDAR
        VERSION:2.0
        PRODID:-//MeetBot//EN
        BEGIN:VEVENT
        UID:{_slugify(title)}@meetbot
        DTSTAMP:{datetime.utcnow().strftime(fmt)}
        DTSTART:{start.strftime(fmt)}
        DTEND:{end.strftime(fmt)}
        SUMMARY:{title}
        DESCRIPTION:{description.replace(chr(10), '\\n')}
        END:VEVENT
        END:VCALENDAR
        """
    )
