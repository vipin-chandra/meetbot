from __future__ import annotations

from pathlib import Path

from meetbot.models import EmailDraft, FollowUpMeeting


def create_gmail_drafts(
    drafts: list[EmailDraft],
    credentials_file: Path,
    token_file: Path,
) -> list[str]:
    """Create Gmail drafts (requires OAuth setup). Returns draft IDs."""
    from google.auth.transport.requests import Request
    from google.oauth2.credentials import Credentials
    from google_auth_oauthlib.flow import InstalledAppFlow
    from googleapiclient.discovery import build

    SCOPES = ["https://www.googleapis.com/auth/gmail.compose"]
    creds = None
    if token_file.exists():
        creds = Credentials.from_authorized_user_file(str(token_file), SCOPES)
    if not creds or not creds.valid:
        if creds and creds.expired and creds.refresh_token:
            creds.refresh(Request())
        else:
            flow = InstalledAppFlow.from_client_secrets_file(str(credentials_file), SCOPES)
            creds = flow.run_local_server(port=0)
        token_file.parent.mkdir(parents=True, exist_ok=True)
        token_file.write_text(creds.to_json(), encoding="utf-8")

    service = build("gmail", "v1", credentials=creds)
    ids: list[str] = []
    for d in drafts:
        import base64
        from email.mime.text import MIMEText

        msg = MIMEText(d.body)
        msg["to"] = ", ".join(d.to) if d.to else ""
        msg["subject"] = d.subject
        if d.cc:
            msg["cc"] = ", ".join(d.cc)
        raw = base64.urlsafe_b64encode(msg.as_bytes()).decode()
        created = (
            service.users()
            .drafts()
            .create(body={"message": {"raw": raw}}, userId="me")
            .execute()
        )
        ids.append(created["id"])
    return ids


def create_calendar_events(
    meetings: list[FollowUpMeeting],
    credentials_file: Path,
    token_file: Path,
) -> list[str]:
    """Create tentative Google Calendar events. Returns event IDs."""
    from google.auth.transport.requests import Request
    from google.oauth2.credentials import Credentials
    from google_auth_oauthlib.flow import InstalledAppFlow
    from googleapiclient.discovery import build

    SCOPES = ["https://www.googleapis.com/auth/calendar.events"]
    creds = None
    if token_file.exists():
        creds = Credentials.from_authorized_user_file(str(token_file), SCOPES)
    if not creds or not creds.valid:
        if creds and creds.expired and creds.refresh_token:
            creds.refresh(Request())
        else:
            flow = InstalledAppFlow.from_client_secrets_file(str(credentials_file), SCOPES)
            creds = flow.run_local_server(port=0)
        token_file.parent.mkdir(parents=True, exist_ok=True)
        token_file.write_text(creds.to_json(), encoding="utf-8")

    service = build("calendar", "v3", credentials=creds)
    ids: list[str] = []
    for m in meetings:
        body = {
            "summary": m.title,
            "description": m.purpose + "\n\nAgenda:\n" + "\n".join(f"- {a}" for a in m.agenda),
            "attendees": [{"email": e} for e in m.suggested_attendees if "@" in e],
            "reminders": {"useDefault": True},
        }
        ev = service.events().insert(calendarId="primary", body=body).execute()
        ids.append(ev["id"])
    return ids
