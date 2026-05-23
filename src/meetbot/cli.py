from __future__ import annotations

import asyncio
from datetime import datetime
from pathlib import Path

import typer
from rich.console import Console
from rich.panel import Panel
from rich.table import Table

from meetbot.analysis.analyzer import MeetingAnalyzer
from meetbot.audio.transcriber import transcribe_audio_file
from meetbot.config import get_settings, load_yaml_config
from meetbot.outputs.writer import write_meeting_outputs
from meetbot.transcript import TranscriptStore
from meetbot.zoom.joiner import ZoomMeetingBot

app = typer.Typer(
    name="meetbot",
    help="AI meeting bot: join Zoom, capture discussion, summarize & plan follow-ups.",
)
console = Console()


@app.command("join")
def join_zoom(
    url: str = typer.Argument(..., help="Zoom meeting URL"),
    duration: int = typer.Option(
        0,
        "--duration",
        "-d",
        help="Auto-leave after N seconds (0 = until Ctrl+C)",
    ),
    title: str = typer.Option("Meeting", "--title", "-t", help="Meeting title for outputs"),
    analyze: bool = typer.Option(True, "--analyze/--no-analyze", help="Run AI analysis after"),
) -> None:
    """Join a Zoom meeting and capture live captions."""
    settings = get_settings()
    yaml_cfg = load_yaml_config()
    bot_cfg = yaml_cfg.get("bot", {})
    display_name = bot_cfg.get("display_name", settings.bot_display_name)
    poll = yaml_cfg.get("transcription", {}).get("caption_poll_interval", 1.0)

    store_holder: list[TranscriptStore] = []

    def on_segment(speaker: str, text: str) -> None:
        console.print(f"[cyan]{speaker}[/cyan]: {text}")

    bot = ZoomMeetingBot(
        display_name=display_name,
        poll_interval=poll,
        on_segment=on_segment,
    )

    console.print(Panel(f"Joining Zoom as [bold]{display_name}[/bold]\n{url}"))
    console.print(
        "[yellow]Tip:[/yellow] Enable Live Transcription in Zoom (host). Press Ctrl+C to end."
    )

    async def run() -> TranscriptStore:
        dur = duration if duration > 0 else None
        return await bot.join_and_capture(url, duration_seconds=dur)

    try:
        store = asyncio.run(run())
    except KeyboardInterrupt:
        bot.stop()
        store = bot.store
        console.print("\n[green]Meeting ended by user.[/green]")

    if not store.segments:
        console.print("[red]No transcript captured. Enable captions or try process-audio.[/red]")
        raise typer.Exit(1)

    slug = _save_and_maybe_analyze(store, settings, yaml_cfg, title, analyze)


@app.command("process-audio")
def process_audio(
    audio: Path = typer.Argument(..., help="Path to meeting recording (wav/mp3/m4a)"),
    title: str = typer.Option("Meeting", "--title", "-t"),
    language: str = typer.Option("", "--lang", help="Language code, e.g. en"),
) -> None:
    """Transcribe a recording and analyze (no Zoom join)."""
    settings = get_settings()
    yaml_cfg = load_yaml_config()
    console.print(f"[bold]Transcribing[/bold] {audio} ...")
    store = transcribe_audio_file(
        audio,
        model_size=settings.whisper_model,
        language=language or None,
    )
    _save_and_maybe_analyze(store, settings, yaml_cfg, title, analyze=True)


@app.command("analyze")
def analyze_transcript(
    transcript: Path = typer.Argument(..., help="Saved transcript JSON"),
    title: str = typer.Option("Meeting", "--title", "-t"),
) -> None:
    """Re-run AI analysis on a saved transcript."""
    settings = get_settings()
    yaml_cfg = load_yaml_config()
    store = TranscriptStore.load(transcript)
    _run_analysis(store, settings, yaml_cfg, title)


@app.command("process-transcript")
def process_text(
    file: Path = typer.Argument(..., help="Plain-text transcript file"),
    title: str = typer.Option("Meeting", "--title", "-t"),
) -> None:
    """Analyze a plain-text transcript (Speaker: line format)."""
    settings = get_settings()
    yaml_cfg = load_yaml_config()
    store = TranscriptStore()
    for line in file.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line:
            continue
        if ":" in line:
            speaker, text = line.split(":", 1)
            store.add(speaker.strip(), text.strip())
        else:
            store.add("Unknown", line)
    _save_and_maybe_analyze(store, settings, yaml_cfg, title, analyze=True)


def _save_and_maybe_analyze(
    store: TranscriptStore,
    settings,
    yaml_cfg: dict,
    title: str,
    analyze: bool,
) -> str:
    out = settings.ensure_output_dir()
    slug = datetime.now().strftime("%Y%m%d_%H%M%S")
    meeting_dir = out / slug
    meeting_dir.mkdir(parents=True, exist_ok=True)
    transcript_path = meeting_dir / "transcript.json"
    store.save(transcript_path)
    console.print(f"[green]Transcript saved:[/green] {transcript_path}")

    if analyze:
        _run_analysis(store, settings, yaml_cfg, title, meeting_dir)
    return slug


def _run_analysis(store, settings, yaml_cfg, title: str, meeting_dir: Path | None = None) -> None:
    analysis_cfg = yaml_cfg.get("analysis", {})
    model = analysis_cfg.get("model", settings.openai_model)
    temp = analysis_cfg.get("temperature", 0.2)

    console.print("[bold]Analyzing with AI...[/bold]")
    analyzer = MeetingAnalyzer(
        api_key=settings.openai_api_key,
        model=model,
        temperature=temp,
    )
    analysis = analyzer.analyze(store, title_hint=title)

    out_dir = meeting_dir or settings.ensure_output_dir()
    paths = write_meeting_outputs(analysis, out_dir.parent if meeting_dir else out_dir, meeting_dir.name if meeting_dir else None)

    _print_summary_table(analysis)
    console.print("\n[bold green]Outputs written:[/bold green]")
    for name, path in paths.items():
        console.print(f"  {name}: {path}")

    if settings.enable_gmail_drafts and settings.google_credentials_file:
        try:
            from meetbot.integrations.google_ops import create_gmail_drafts

            ids = create_gmail_drafts(
                analysis.email_drafts,
                settings.google_credentials_file,
                settings.google_token_file or Path("credentials/google_token.json"),
            )
            console.print(f"[green]Gmail drafts created:[/green] {len(ids)}")
        except Exception as e:
            console.print(f"[yellow]Gmail skipped:[/yellow] {e}")

    if settings.enable_google_calendar and settings.google_credentials_file:
        try:
            from meetbot.integrations.google_ops import create_calendar_events

            ids = create_calendar_events(
                analysis.follow_up_meetings,
                settings.google_credentials_file,
                settings.google_token_file or Path("credentials/google_token.json"),
            )
            console.print(f"[green]Calendar events created:[/green] {len(ids)}")
        except Exception as e:
            console.print(f"[yellow]Calendar skipped:[/yellow] {e}")


def _print_summary_table(analysis) -> None:
    table = Table(title=analysis.title)
    table.add_column("Section", style="cyan")
    table.add_column("Count", justify="right")
    table.add_row("Action items", str(len(analysis.action_items)))
    table.add_row("Email drafts", str(len(analysis.email_drafts)))
    table.add_row("Reminders", str(len(analysis.reminders)))
    table.add_row("Follow-up meetings", str(len(analysis.follow_up_meetings)))
    console.print(table)
    console.print(Panel(analysis.executive_summary, title="Executive Summary"))


def main() -> None:
    app()


if __name__ == "__main__":
    main()
