#!/usr/bin/env python3
"""
YouTube transcriber for the youtube-qa skill.

Turns a YouTube link into a timestamped markdown transcript that can be read
and queried later.

Source order:
    1. Captions uploaded by the creator (fast, accurate, no audio download).
    2. Local Whisper transcription of the audio:
         - Apple Silicon Macs: mlx-whisper
         - everything else: faster-whisper
       YouTube auto-captions are skipped by default because they have no
       punctuation and mangle names; use --prefer-auto-captions to allow them.

Requirements:
    yt-dlp on PATH, always.
    uv (which provides uvx) for the Whisper path. The Whisper package is
    pulled in on demand, so nothing extra installs unless Whisper is needed.
    ffmpeg on PATH for the Apple Silicon Whisper path (mlx-whisper decodes
    audio with it; faster-whisper bundles its own decoder).

Usage:
    python3 yt_transcribe.py <youtube-url> [--out DIR] [--force]
    python3 yt_transcribe.py <youtube-url> --force-whisper
    python3 yt_transcribe.py <youtube-url> --cookies-from-browser chrome

The only line written to stdout is the transcript path; progress goes to stderr.
Exit code 3 means YouTube blocked the request (bot check, age or member gate).
"""

import argparse
import json
import platform
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import List, Optional, Tuple

DEFAULT_OUT_DIR = Path.home() / ".cache" / "youtube-qa"
MLX_MODEL = "mlx-community/whisper-large-v3-turbo"
FASTER_WHISPER_MODEL = "large-v3-turbo"
PARAGRAPH_SECONDS = 30
EXIT_BLOCKED = 3

# Phrases yt-dlp relays from YouTube when the request needs a signed-in session.
# Retrying without cookies will not help, so these are reported, never retried.
BLOCK_MARKERS = (
    "confirm you're not a bot",
    "confirm you’re not a bot",
    "sign in to confirm",
    "age-restricted",
    "inappropriate for some users",
    "members-only",
    "join this channel",
    "private video",
)

# Runs inside `uv run --with faster-whisper`, so the package never touches the
# user's own Python environment.
FASTER_WHISPER_CODE = """
import json, sys
from faster_whisper import WhisperModel
audio, model_name, lang, out = sys.argv[1:5]
model = WhisperModel(model_name, device="auto", compute_type="auto")
segments, _ = model.transcribe(audio, language=lang or None, vad_filter=True)
with open(out, "w") as f:
    json.dump({"segments": [{"start": s.start, "text": s.text} for s in segments]}, f)
"""

Segment = Tuple[float, str]


def log(msg: str) -> None:
    print(msg, file=sys.stderr, flush=True)


def blocked_exit(err: str) -> None:
    log(
        "BLOCKED: YouTube refused this request without a signed-in session "
        "(bot check, age gate, members-only or private video).\n"
        f"{err}\n\n"
        "Options:\n"
        "  - Paste the transcript instead: on the video page, open the description, "
        "click 'Show transcript', copy the panel text.\n"
        "  - Only if the user explicitly asks to use their browser cookies, re-run with "
        "--cookies-from-browser <browser> (chrome, firefox, safari, edge, brave)."
    )
    sys.exit(EXIT_BLOCKED)


def run(cmd: List[str], capture: bool = True) -> str:
    # Uncaptured children write their stdout to our stderr, so stdout stays a
    # single machine-readable line (the transcript path).
    result = subprocess.run(
        cmd,
        stdout=subprocess.PIPE if capture else sys.stderr,
        stderr=subprocess.PIPE if capture else None,
        text=True,
    )
    if result.returncode != 0:
        err = (result.stderr or "").strip() if capture else ""
        if any(marker in err.lower() for marker in BLOCK_MARKERS):
            blocked_exit(err)
        raise SystemExit(f"Command failed: {' '.join(cmd[:3])} ...\n{err}")
    return result.stdout if capture else ""


def yt_dlp_base(args: argparse.Namespace) -> List[str]:
    cmd = ["yt-dlp", "--no-playlist"]
    if args.cookies_from_browser:
        cmd += ["--cookies-from-browser", args.cookies_from_browser]
    return cmd


def video_id_from_url(url: str) -> Optional[str]:
    match = re.search(r"(?:[?&]v=|youtu\.be/|/shorts/|/embed/|/live/)([A-Za-z0-9_-]{11})", url)
    return match.group(1) if match else None


def fetch_metadata(args: argparse.Namespace) -> dict:
    log("Fetching video metadata...")
    return json.loads(run(yt_dlp_base(args) + ["-J", "--skip-download", args.url]))


def pick_lang(tracks: dict, lang: str) -> Optional[str]:
    if not tracks:
        return None
    if lang in tracks:
        return lang
    base = lang.split("-")[0]
    if base in tracks:
        return base
    # Accept regional variants like en-US / en-GB, but not auto-translated
    # tracks (e.g. "en-de"), which YouTube machine-translates from another language.
    for key in tracks:
        if re.fullmatch(rf"{re.escape(base)}(-[A-Z]{{2}}|-orig)?", key):
            return key
    return None


def download_captions(args: argparse.Namespace, lang_key: str, auto: bool, workdir: Path) -> List[Segment]:
    flag = "--write-auto-subs" if auto else "--write-subs"
    run(yt_dlp_base(args) + [
        "--skip-download", flag, "--sub-langs", lang_key, "--sub-format", "json3",
        "-o", str(workdir / "subs.%(ext)s"), args.url,
    ])
    files = list(workdir.glob("subs*.json3"))
    if not files:
        raise SystemExit("yt-dlp reported success but wrote no caption file")
    return parse_json3(json.loads(files[0].read_text()))


def parse_json3(data: dict) -> List[Segment]:
    segments: List[Segment] = []
    for event in data.get("events", []):
        # aAppend events re-emit text from the previous rolling cue; including
        # them duplicates every auto-caption line.
        if event.get("aAppend") or "segs" not in event:
            continue
        text = "".join(s.get("utf8", "") for s in event["segs"]).replace("\n", " ").strip()
        if not text:
            continue
        if segments and segments[-1][1] == text:
            continue
        segments.append((event.get("tStartMs", 0) / 1000.0, text))
    return segments


def use_mlx() -> bool:
    return sys.platform == "darwin" and platform.machine() == "arm64"


def whisper_transcribe(args: argparse.Namespace, workdir: Path) -> Tuple[List[Segment], str]:
    if not shutil.which("uv"):
        raise SystemExit("uv not found; install it (https://docs.astral.sh/uv/) to use the Whisper path")
    mlx = use_mlx()
    if mlx and not shutil.which("ffmpeg"):
        raise SystemExit("ffmpeg not found on PATH; install it (https://ffmpeg.org/download.html) to use the Whisper path")
    model = args.model or (MLX_MODEL if mlx else FASTER_WHISPER_MODEL)

    log("Downloading audio...")
    run(yt_dlp_base(args) + ["-f", "bestaudio", "-o", str(workdir / "audio.%(ext)s"), args.url])
    audio = next(workdir.glob("audio.*"), None)
    if audio is None:
        raise SystemExit("Audio download produced no file")

    out_json = workdir / "whisper.json"
    log(f"Transcribing with {model} (the first run downloads the model, about 1.5 GB)...")
    if mlx:
        cmd = [
            "uvx", "--from", "mlx-whisper", "mlx_whisper", str(audio),
            "--model", model, "--output-format", "json",
            "--output-dir", str(workdir), "--output-name", "whisper", "--verbose", "False",
        ]
        if args.lang:
            cmd += ["--language", args.lang]
        backend = "mlx-whisper"
    else:
        cmd = [
            "uv", "run", "--no-project", "--with", "faster-whisper",
            "python", "-c", FASTER_WHISPER_CODE, str(audio), model, args.lang or "", str(out_json),
        ]
        backend = "faster-whisper"
    run(cmd, capture=False)
    data = json.loads(out_json.read_text())
    segments = [(s["start"], s["text"].strip()) for s in data.get("segments", []) if s["text"].strip()]
    return segments, f"whisper:{backend}:{model}"


def fmt_ts(seconds: float) -> str:
    seconds = int(seconds)
    h, rem = divmod(seconds, 3600)
    m, s = divmod(rem, 60)
    return f"{h}:{m:02d}:{s:02d}" if h else f"{m:02d}:{s:02d}"


def to_paragraphs(segments: List[Segment]) -> str:
    paragraphs, current, para_start = [], [], None
    for start, text in segments:
        if para_start is None:
            para_start = start
        elif start - para_start >= PARAGRAPH_SECONDS:
            paragraphs.append(f"[{fmt_ts(para_start)}] {' '.join(current)}")
            current, para_start = [], start
        current.append(text)
    if current:
        paragraphs.append(f"[{fmt_ts(para_start)}] {' '.join(current)}")
    return "\n\n".join(paragraphs)


def slugify(title: str) -> str:
    slug = re.sub(r"[^a-z0-9]+", "-", title.lower()).strip("-")
    return slug[:60].rstrip("-") or "video"


def find_existing(out_dir: Path, video_id: str) -> Optional[Path]:
    for path in out_dir.glob("*.md"):
        if path.stem.endswith(f"_{video_id}"):
            return path
    return None


def write_transcript(out_dir: Path, meta: dict, source: str, segments: List[Segment]) -> Path:
    out_dir.mkdir(parents=True, exist_ok=True)
    path = out_dir / f"{slugify(meta.get('title', ''))}_{meta['id']}.md"
    upload = meta.get("upload_date") or ""
    if len(upload) == 8:
        upload = f"{upload[:4]}-{upload[4:6]}-{upload[6:]}"
    header = "\n".join([
        "---",
        f"title: {json.dumps(meta.get('title', ''))}",
        f"channel: {json.dumps(meta.get('channel') or meta.get('uploader') or '')}",
        f"url: {meta.get('webpage_url', '')}",
        f"video_id: {meta['id']}",
        f"duration: {fmt_ts(meta.get('duration') or 0)}",
        f"upload_date: {upload}",
        f"source: {source}",
        "---",
    ])
    body = to_paragraphs(segments)
    description = (meta.get("description") or "").strip()
    parts = [header, f"# {meta.get('title', '')}"]
    if description:
        parts.append("## Description\n\n" + description)
    parts.append("## Transcript\n\n" + body)
    path.write_text("\n\n".join(parts) + "\n")
    return path


def main() -> None:
    parser = argparse.ArgumentParser(description="Download and transcribe a YouTube video to timestamped markdown.")
    parser.add_argument("url")
    parser.add_argument("--out", type=Path, default=DEFAULT_OUT_DIR, help="output directory (default: ~/.cache/youtube-qa)")
    parser.add_argument("--lang", help="caption / transcription language code, e.g. en or es (default: the video's own language, else en; Whisper auto-detects)")
    parser.add_argument("--model", help=f"Whisper model (default: {MLX_MODEL} on Apple Silicon, {FASTER_WHISPER_MODEL} elsewhere)")
    parser.add_argument("--force", action="store_true", help="re-transcribe even if a transcript already exists")
    parser.add_argument("--force-whisper", action="store_true", help="skip captions and always run Whisper")
    parser.add_argument("--prefer-auto-captions", action="store_true", help="use YouTube auto-captions before falling back to Whisper")
    parser.add_argument("--cookies-from-browser", metavar="BROWSER", help="pass browser cookies to yt-dlp (e.g. chrome); only when the user explicitly asks")
    args = parser.parse_args()
    args.out = args.out.expanduser()

    # Reuse check before any network call, so follow-up questions work offline
    # and never hit YouTube again.
    url_id = video_id_from_url(args.url)
    if url_id and not args.force:
        existing = find_existing(args.out, url_id)
        if existing:
            log(f"Transcript already exists (use --force to redo): {existing}")
            print(existing)
            return

    if not shutil.which("yt-dlp"):
        raise SystemExit("yt-dlp not found on PATH; install it (https://github.com/yt-dlp/yt-dlp#installation)")

    meta = fetch_metadata(args)
    existing = find_existing(args.out, meta["id"])
    if existing and not args.force:
        log(f"Transcript already exists (use --force to redo): {existing}")
        print(existing)
        return

    lang = args.lang or meta.get("language") or "en"
    with tempfile.TemporaryDirectory(prefix="yt_transcribe_") as tmp:
        workdir = Path(tmp)
        segments, source = [], ""
        if not args.force_whisper:
            manual = pick_lang(meta.get("subtitles") or {}, lang)
            auto = pick_lang(meta.get("automatic_captions") or {}, lang) if args.prefer_auto_captions else None
            if manual:
                log(f"Using creator captions ({manual})...")
                segments, source = download_captions(args, manual, False, workdir), f"captions:{manual}"
            elif auto:
                log(f"Using YouTube auto-captions ({auto})...")
                segments, source = download_captions(args, auto, True, workdir), f"auto-captions:{auto}"
        if not segments:
            segments, source = whisper_transcribe(args, workdir)

    if not segments:
        raise SystemExit("Transcription produced no text")
    if existing and existing.exists():
        existing.unlink()
    path = write_transcript(args.out, meta, source, segments)
    log(f"Wrote {len(segments)} segments from {source}")
    print(path)


if __name__ == "__main__":
    main()
