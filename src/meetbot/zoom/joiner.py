from __future__ import annotations

import asyncio
import re
import time
from datetime import datetime, timezone
from typing import Callable

from meetbot.transcript import TranscriptStore
from meetbot.zoom.url import ZoomMeetingInfo, parse_zoom_url


class ZoomMeetingBot:
    """
    Joins a Zoom meeting via the web client and captures live captions.

    Requires: playwright install chromium
    Host should enable Live Transcription / closed captions in Zoom settings.
    """

    def __init__(
        self,
        display_name: str = "MeetBot Notetaker",
        poll_interval: float = 1.0,
        on_segment: Callable[[str, str], None] | None = None,
    ) -> None:
        self.display_name = display_name
        self.poll_interval = poll_interval
        self.on_segment = on_segment
        self.store = TranscriptStore()
        self._running = False
        self._seen_caption_keys: set[str] = set()

    async def join_and_capture(
        self,
        meeting_url: str,
        duration_seconds: int | None = None,
    ) -> TranscriptStore:
        from playwright.async_api import async_playwright

        info = parse_zoom_url(meeting_url)
        self._running = True

        async with async_playwright() as p:
            browser = await p.chromium.launch(
                headless=False,
                args=[
                    "--use-fake-ui-for-media-stream",
                    "--use-fake-device-for-media-stream",
                    "--autoplay-policy=no-user-gesture-required",
                ],
            )
            context = await browser.new_context(
                permissions=["microphone", "camera"],
                locale="en-US",
            )
            page = await context.new_page()

            await page.goto(info.web_client_url, wait_until="domcontentloaded", timeout=120_000)
            await self._handle_join_flow(page)
            await self._enable_captions(page)

            start = time.monotonic()
            try:
                while self._running:
                    await self._poll_captions(page)
                    if duration_seconds and (time.monotonic() - start) >= duration_seconds:
                        break
                    await asyncio.sleep(self.poll_interval)
            finally:
                self._running = False
                await browser.close()

        return self.store

    def stop(self) -> None:
        self._running = False

    async def _handle_join_flow(self, page) -> None:
        await page.wait_for_timeout(2000)
        name_selectors = [
            'input[id="input-for-name"]',
            'input[placeholder*="name" i]',
            "#inputname",
            'input[type="text"]',
        ]
        for sel in name_selectors:
            try:
                el = page.locator(sel).first
                if await el.count() > 0 and await el.is_visible():
                    await el.fill(self.display_name)
                    break
            except Exception:
                continue

        join_selectors = [
            'button:has-text("Join")',
            'a:has-text("Join")',
            "#join-btn",
            'button[type="submit"]',
        ]
        for sel in join_selectors:
            try:
                btn = page.locator(sel).first
                if await btn.count() > 0 and await btn.is_visible():
                    await btn.click()
                    break
            except Exception:
                continue

        await page.wait_for_timeout(3000)
        for text in ("Join Audio by Computer", "Join with Computer Audio", "Computer Audio"):
            try:
                btn = page.get_by_role("button", name=re.compile(text, re.I))
                if await btn.count() > 0:
                    await btn.first.click()
                    break
            except Exception:
                pass

        for text in ("Mute", "mute"):
            try:
                mute = page.locator('[aria-label*="mute" i], [title*="mute" i]').first
                if await mute.count() > 0:
                    await mute.click()
                    break
            except Exception:
                pass

        await page.wait_for_timeout(5000)

    async def _enable_captions(self, page) -> None:
        """Try to enable live transcription / closed captions."""
        caption_buttons = [
            "Live Transcript",
            "Show Captions",
            "Closed Caption",
            "CC",
            "Subtitles",
        ]
        for label in caption_buttons:
            try:
                btn = page.get_by_role("button", name=re.compile(label, re.I))
                if await btn.count() > 0:
                    await btn.first.click()
                    await page.wait_for_timeout(1000)
            except Exception:
                pass

        try:
            show = page.get_by_text(re.compile(r"show.*subtitle|enable.*caption", re.I))
            if await show.count() > 0:
                await show.first.click()
        except Exception:
            pass

    async def _poll_captions(self, page) -> None:
        """Scrape caption elements from the Zoom web UI."""
        selectors = [
            ".caption-text",
            ".live-transcription__paragraph",
            '[class*="caption"]',
            '[class*="transcript"]',
            '[aria-live="polite"]',
            ".live-transcription-subtitle__item",
        ]
        for sel in selectors:
            try:
                elements = page.locator(sel)
                count = await elements.count()
                for i in range(count):
                    el = elements.nth(i)
                    if not await el.is_visible():
                        continue
                    text = (await el.inner_text()).strip()
                    if not text or len(text) < 2:
                        continue
                    speaker = "Unknown"
                    if ":" in text[:80]:
                        parts = text.split(":", 1)
                        if len(parts[0].split()) <= 4:
                            speaker, text = parts[0].strip(), parts[1].strip()
                    key = f"{speaker}:{text}"
                    if key in self._seen_caption_keys:
                        continue
                    self._seen_caption_keys.add(key)
                    self._record(speaker, text)
            except Exception:
                continue

    def _record(self, speaker: str, text: str) -> None:
        self.store.add(speaker, text, datetime.now(timezone.utc))
        if self.on_segment:
            self.on_segment(speaker, text)
