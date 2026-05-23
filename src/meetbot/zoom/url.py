from __future__ import annotations

import re
from dataclasses import dataclass
from urllib.parse import parse_qs, urlparse


@dataclass
class ZoomMeetingInfo:
    meeting_id: str
    password: str | None = None
    web_client_url: str = ""

    def build_web_client_url(self) -> str:
        base = f"https://app.zoom.us/wc/join/{self.meeting_id}"
        if self.password:
            return f"{base}?pwd={self.password}"
        return base


def parse_zoom_url(url: str) -> ZoomMeetingInfo:
    """Parse Zoom join links into meeting ID and password."""
    url = url.strip()
    parsed = urlparse(url)
    query = parse_qs(parsed.query)

    password = None
    if "pwd" in query:
        password = query["pwd"][0]
    elif "password" in query:
        password = query["password"][0]

    meeting_id = ""
    path = parsed.path.rstrip("/")

    # https://zoom.us/j/1234567890
    m = re.search(r"/j/(\d+)", path)
    if m:
        meeting_id = m.group(1)
    # https://app.zoom.us/wc/join/1234567890
    m = re.search(r"/join/(\d+)", path)
    if m:
        meeting_id = m.group(1)

    if not meeting_id:
        digits = re.sub(r"\D", "", path.split("/")[-1] or url)
        if len(digits) >= 9:
            meeting_id = digits

    if not meeting_id:
        raise ValueError(f"Could not parse Zoom meeting ID from: {url}")

    info = ZoomMeetingInfo(meeting_id=meeting_id, password=password)
    info.web_client_url = info.build_web_client_url()
    return info
