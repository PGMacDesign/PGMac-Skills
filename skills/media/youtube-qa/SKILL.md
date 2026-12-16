---
name: youtube-qa
description: "Answers questions about a YouTube video from its transcript, citing [mm:ss] timestamps that link straight to that moment in the video."
when_to_use: "Use when the user pastes a youtube.com or youtu.be link (Shorts, links with &t= or playlist params included) and wants it summarized, searched, fact-checked or asked about: \"what does this video say about X\", \"summarize this talk\", \"tldr this\", \"where do they mention Y\", \"pull the key points from this\", \"transcribe this\", or a bare link with a question attached. Also use for follow-up questions about a video already transcribed in the session, for comparing what two videos say, and when the user pastes text copied from YouTube's \"Show transcript\" panel. Not for downloading the video file to keep, not for audio or video files already on disk, and not for questions about YouTube the product (API, analytics, uploading)."
license: MIT
argument-hint: "<youtube-url> [question]"
metadata:
  version: "0.1.0"
  status: "beta"
  claude-app: "no"
---

# YouTube Q&A

Turn a YouTube video into a timestamped markdown transcript, then answer questions from it with `[mm:ss]` citations and links that open the video at that moment. The timestamps are the point: they let the user check every claim in seconds instead of rewatching.

> This skill uses yt-dlp, a third-party tool, to fetch captions or audio. Downloading from YouTube may violate YouTube's Terms of Service. You are responsible for complying with the terms of any site you use it with.

## 1. Get the transcript

Run the bundled script. `<skill-dir>` is this skill's base directory (the folder holding this file):

```bash
python3 "<skill-dir>/scripts/yt_transcribe.py" "<url>"
```

- stdout is exactly one line, the transcript path (default `~/.cache/youtube-qa/<slug>_<video_id>.md`). Progress goes to stderr.
- It tries the creator's own captions first (seconds, no audio download). Only when there are none does it download the audio and run Whisper locally.
- A transcript already on disk for that video is reused without touching the network, so re-running for a follow-up is free. Pass `--force` only when the user asks for a redo.
- Use a 600000 ms timeout. The Whisper path takes minutes, longer on the first run while the model downloads. For videos over about two hours, run it in the background.

Flags worth knowing:

- `--lang <code>`: pick the caption language (`es`, `de`). By default it uses the video's own language, and Whisper auto-detects.
- `--force-whisper`: when the user says the creator captions are wrong or incomplete.
- `--prefer-auto-captions`: only when the user wants speed over quality. Auto-captions have no punctuation and mangle names, which hurts answers.
- `--out <dir>`: write somewhere other than `~/.cache/youtube-qa`, for example when the user wants to keep the transcript with their notes.
- `--cookies-from-browser <browser>`: see the next section. Never add it on your own.

## 2. When YouTube blocks the request

Exit code 3 with a `BLOCKED:` message means YouTube wants a signed-in session: a "confirm you're not a bot" check, an age gate, a members-only or private video. Do not retry, and do not add `--cookies-from-browser` yourself. That flag hands the user's logged-in browser session to yt-dlp, which is their call to make, not yours.

Tell the user it was blocked, quote the one-line reason, and offer two ways forward:

1. **Paste the transcript.** On the video page, expand the description, click "Show transcript", select the panel text and paste it here. Then answer as in step 4.
2. **Use their browser cookies**, if they explicitly ask for it. Re-run once with `--cookies-from-browser <browser>` naming the browser they said (chrome, firefox, safari, edge, brave). If that also fails, report the error and stop.

If the user's original request already said to use their browser cookies, pass the flag on the first run.

## 3. Read the transcript

Read the whole file. The front matter has title, channel, url, duration, upload date and `source` (creator captions, auto-captions, or which Whisper model). The body has the video description (often with chapter markers and links), then paragraphs that each start with `[mm:ss]` or `[h:mm:ss]`, about every 30 seconds.

For multi-hour transcripts, grep for the question's key terms first, then read around the hits.

## 4. Answer

- Lead with the answer. Cite the paragraph timestamp behind each claim: "They recommend X [12:40]."
- Give clickable deep links where they help: take the `watch?v=<id>` URL and append `&t=<seconds>s`, so `[12:40]` becomes `https://www.youtube.com/watch?v=<id>&t=760s`. Use the `watch?v=` form even when the user pasted a youtu.be or Shorts link.
- Answer only from the transcript. If the video does not cover the question, say so instead of filling in from general knowledge. Label any outside context you add.
- Captions and Whisper both mishear names and jargon. If an answer hinges on a word that looks garbled, flag it.
- With only a link and no question, give a short summary (what it covers, key points with timestamps) plus the transcript path, then wait for questions.
- Keep the transcript path in mind for follow-ups instead of re-running the script.

**Pasted transcripts.** Text from YouTube's transcript panel comes as a timestamp line (`0:00`, `12:40`, `1:02:15`) followed by its text. Use those timestamps directly for citations. If you know the video URL, build deep links the same way; if not, cite timestamps only and mention that a link would make them clickable. No script run is needed.

## Dependencies

What the script needs, and what it fetches:

- **Python 3.8+**, to run the script.
- **yt-dlp** on PATH, always. It fetches metadata, captions and, when needed, audio from YouTube (network). Install it from https://github.com/yt-dlp/yt-dlp#installation (for example `brew install yt-dlp` or `pipx install yt-dlp`). Keep it updated: YouTube changes often and old versions break.
- **Deno** on PATH, recommended. Recent yt-dlp versions need a JavaScript runtime for full YouTube support and print a warning when none is found. Install from https://deno.com.
- **uv** (which also provides `uvx`), only for the Whisper path. The script runs Whisper through it in a throwaway environment, so nothing is installed into the user's own Python. Install from https://docs.astral.sh/uv/.
- **Whisper backend**, pulled on demand by uv the first time Whisper runs (network):
  - Apple Silicon Mac: `mlx-whisper` with the `mlx-community/whisper-large-v3-turbo` model.
  - Everything else: `faster-whisper` with the `large-v3-turbo` model. It uses an NVIDIA GPU if one is available, otherwise the CPU, which is much slower. On a slow machine, `--model small` trades accuracy for speed.
  - Either model is about 1.5 GB, downloaded once from Hugging Face into its cache under `~/.cache/huggingface`.
- **ffmpeg** on PATH, only for Whisper on Apple Silicon (mlx-whisper decodes audio with it). Install from https://ffmpeg.org/download.html or `brew install ffmpeg`.

The caption path needs only Python and yt-dlp. Audio is downloaded to a temporary folder and deleted after transcription; only the markdown transcript is kept.

If a tool is missing, the script exits with the install link. Tell the user what to install rather than installing it for them.
