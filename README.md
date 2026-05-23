# MeetBot

AI meeting assistant that joins your **Zoom** meetings, captures what is discussed (with speaker attribution when live captions are enabled), and produces:

- Meeting summary (executive + detailed)
- **Who said what** (speaker highlights)
- **Action items** with owners and due dates
- **Email drafts** (recap, follow-ups)
- **Reminders** (`.ics` calendar files)
- **Follow-up meeting** suggestions with agendas

## How it works

```mermaid
flowchart LR
    A[Zoom URL] --> B[Playwright joins web client]
    B --> C[Live captions / transcript]
    C --> D[OpenAI analysis]
    D --> E[summary.md + emails + reminders + ICS]
```

1. **Join** — Opens Zoom in Chromium, joins as a muted participant named e.g. `MeetBot Notetaker`.
2. **Capture** — Polls live transcription / closed captions (host must enable **Live Transcription** in Zoom).
3. **Analyze** — Sends the transcript to OpenAI with a structured prompt.
4. **Deliver** — Writes artifacts under `output/<timestamp>/`.

## Prerequisites

- **Python 3.10+**
- **OpenAI API key** (for summaries, actions, emails)
- **Zoom**: Host should allow guests and enable **Live Transcription** (Account Settings → Meeting → Automated captions / Live transcription)

## Quick start (Windows)

```powershell
cd C:\Users\VipinChandra\Documents\meetbot
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -e ".[google]"
playwright install chromium
copy .env.example .env
# Edit .env and set OPENAI_API_KEY=sk-...
```

### Join a live Zoom meeting

```powershell
meetbot join "https://zoom.us/j/1234567890?pwd=YOUR_PASSWORD" --title "Sprint Planning"
```

- Press **Ctrl+C** when the meeting ends to analyze and generate outputs.
- Optional: `--duration 3600` to auto-leave after 1 hour.

### Process a recording instead

If captions are unavailable, record the meeting (Zoom local record or OBS) and run:

```powershell
meetbot process-audio "C:\path\to\recording.wav" --title "Client Call"
```

> Note: Offline Whisper transcription does not separate speakers by default. Use live Zoom captions for best **who said what** accuracy.

### Analyze an existing transcript

```powershell
meetbot analyze output\20250523_143022\transcript.json
```

## Output layout

```
output/
  20250523_143022/
    transcript.json      # Raw capture
    summary.md           # Full report
    analysis.json        # Structured data
    action_items.md
    follow_up_meetings.md
    email_drafts/        # Ready-to-send text files
    reminders/           # .ics files for Outlook/Google Calendar
```

## Optional: Gmail drafts & Google Calendar

1. Create a Google Cloud project, enable **Gmail API** and **Calendar API**.
2. Download OAuth client JSON to `credentials/google_oauth.json`.
3. In `.env`:

```env
ENABLE_GMAIL_DRAFTS=true
ENABLE_GOOGLE_CALENDAR=true
GOOGLE_CREDENTIALS_FILE=credentials/google_oauth.json
```

On first run, a browser opens for OAuth; drafts and tentative follow-up events are created automatically.

## Configuration

| File | Purpose |
|------|---------|
| `.env` | API keys, bot name, Google flags |
| `config.yaml` | Poll interval, model, output options |

## Important notes

- **Compliance**: Inform participants that an AI notetaker is present. Follow your company recording policies.
- **Zoom UI changes**: Caption selectors may need updates if Zoom changes their web client.
- **Production scale**: For enterprise use, consider [Zoom RTMS](https://developers.zoom.us/docs/rtms/) (official real-time streams + transcripts via webhook) instead of browser automation.

## Commands

| Command | Description |
|---------|-------------|
| `meetbot join <url>` | Join Zoom and capture live |
| `meetbot process-audio <file>` | Transcribe recording + analyze |
| `meetbot process-transcript <file>` | Analyze plain-text transcript |
| `meetbot analyze <transcript.json>` | Re-run AI on saved transcript |

## License

MIT — use responsibly.
-----------------------------------------------------------------------------------


Here’s what you need to configure manually and how to run MeetBot on your machine.

## One-time setup (on your PC)

### 1. Python environment (already partly done)

If you haven’t activated the venv yet:

```powershell
cd C:\Users\VipinChandra\Documents\meetbot
.\.venv\Scripts\Activate.ps1
```

If `.venv` doesn’t exist:

```powershell
cd C:\Users\VipinChandra\Documents\meetbot
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -e .
playwright install chromium
```

`playwright install chromium` is required once so the bot can open Zoom in a browser.

### 2. `.env` file (required)

```powershell
copy .env.example .env
```

Edit `.env` and set at minimum:

| Setting | Required? | What to do |
|--------|-----------|------------|
| `OPENAI_API_KEY` | **Yes** | Your key from [platform.openai.com](https://platform.openai.com/api-keys) |
| `OPENAI_MODEL` | No | Default `gpt-4o-mini` is fine |
| `BOT_DISPLAY_NAME` | No | Name shown when joining Zoom (default: MeetBot Notetaker) |
| `OUTPUT_DIR` | No | Where reports are saved (default: `./output`) |

Google settings (`ENABLE_GMAIL_DRAFTS`, `ENABLE_GOOGLE_CALENDAR`, OAuth files) are **optional** — skip them unless you want drafts/events created in Gmail/Calendar automatically.

### 3. Zoom settings (required for live join)

These are done in Zoom, not in this repo:

1. **Live Transcription** — Host enables it during the meeting (or in Zoom web portal: Account Settings → Meeting → Live transcription / automated captions).
2. **Allow guests** — The meeting must let your bot join (no “only authenticated users” blocking guests, unless you use a signed-in flow).
3. **Inform participants** — Your org may require telling people a bot is recording/summarizing.

Without live transcription, the bot may join but capture little or no text. Use `process-audio` with a recording as a fallback.

### 4. Optional: `config.yaml`

You can tweak bot name, caption poll interval, and model in `config.yaml`. Defaults work; editing is optional.

### 5. Optional: Google (Gmail + Calendar)

Only if you want drafts/events created in Google automatically:

1. Create a Google Cloud project.
2. Enable **Gmail API** and **Calendar API**.
3. Create OAuth desktop credentials → save as `credentials/google_oauth.json`.
4. In `.env`: set `ENABLE_GMAIL_DRAFTS=true` and/or `ENABLE_GOOGLE_CALENDAR=true`.

On first use, a browser opens for Google sign-in. Otherwise, outputs are still written as files under `output/`.

---

## How to run the app

Always activate the venv first:

```powershell
cd C:\Users\VipinChandra\Documents\meetbot
.\.venv\Scripts\Activate.ps1
```

### Main mode — join a live Zoom meeting

```powershell
meetbot join "https://zoom.us/j/MEETING_ID?pwd=YOUR_PASSWORD" --title "My Meeting Name"
```

What happens:

1. A Chromium window opens and joins Zoom as the bot.
2. Captions appear in the terminal as they’re captured.
3. When the meeting ends, press **Ctrl+C** → transcript is saved and AI analysis runs.
4. Results appear under `output\<timestamp>\`.

Optional flags:

```powershell
meetbot join "https://zoom.us/j/..." --title "Standup" --duration 3600
```

(`--duration 3600` = leave after 1 hour)

### Alternative — analyze a recording (no Zoom join)

```powershell
meetbot process-audio "C:\path\to\recording.wav" --title "Client Call"
```

### Re-analyze a saved transcript

```powershell
meetbot analyze output\20250523_143022\transcript.json --title "Sprint Planning"
```

### Help

```powershell
meetbot --help
meetbot join --help
```

---

## Checklist before your first real meeting

- [ ] `.env` has a valid `OPENAI_API_KEY`
- [ ] `playwright install chromium` was run
- [ ] Venv activated (`meetbot` command works)
- [ ] Zoom host will enable **Live Transcription**
- [ ] You have the full join URL (including `?pwd=...` if password-protected)

---

## Where outputs go

After a successful run:

```
C:\Users\VipinChandra\Documents\meetbot\output\<timestamp>\
  summary.md
  action_items.md
  email_drafts\
  reminders\          (.ics files)
  follow_up_meetings.md
  transcript.json
```

If something fails (no transcript, API error), say what command you ran and the error message and we can troubleshoot.
