<p align="center">
  <h1 align="center">yt-down-mcp</h1>
</p>

<p align="center">
  <a href="https://github.com/muel2962/yt-down-mcp"><img src="https://img.shields.io/badge/GitHub-1a1a1a?style=for-the-badge&logo=github&logoColor=white" alt="GitHub" /></a>
  <a href="https://github.com/muel2962/yt-down-mcp/releases"><img src="https://img.shields.io/badge/Releases-1a1a1a?style=for-the-badge&logo=github&logoColor=white" alt="Releases" /></a>
  <img src="https://img.shields.io/badge/Python-3.10+-1a1a1a?style=for-the-badge&logo=python&logoColor=white" alt="Python" />
  <img src="https://img.shields.io/badge/OpenCode-MCP-1a1a1a?style=for-the-badge" alt="OpenCode MCP" />
</p>

<p align="center">
  <strong>English</strong> | <a href="./README.ko.md">한국어</a>
</p>

<p align="center">
  <strong>YouTube downloader &amp; analyzer for OpenCode.</strong><br>
  Download full videos or specific time ranges, extract frames, audio and
  subtitles - all chainable by the LLM.
</p>

---

yt-down-mcp is a Model Context Protocol (MCP) server for OpenCode. It wraps
`yt-dlp` and `ffmpeg` so an LLM can download YouTube videos (or just a
clip), pull subtitles, extract frames and audio, and concatenate clips -
returning local file paths that chain naturally into further analysis.

## Features

- Download full videos or audio-only (mp3)
- Download **only a time range** (clip) to save bandwidth and time
- Extract frames at an interval or at specific timestamps
- Extract audio from a local video, optionally trimmed
- Fetch subtitles / transcripts (auto-captions supported)
- Concatenate multiple clips into one video
- List previously downloaded files
- Every tool returns JSON with local paths - LLM-chainable

## Install

### Prerequisites

- Python 3.10+
- `ffmpeg` on PATH (for frame / audio tools)
- OpenCode

### From source

```bash
git clone https://github.com/muel2962/yt-down-mcp.git
cd yt-down-mcp

# One-shot install (creates venv, installs deps, prints MCP config)
python install.py
```

The script creates `.venv`, installs `yt-dlp` and `fastmcp`, checks for
`ffmpeg`, and prints the OpenCode MCP configuration snippet.

### ffmpeg

```bash
# Windows
winget install Gyan.FFmpeg

# macOS
brew install ffmpeg

# Linux
sudo apt install ffmpeg
```

### Register with OpenCode

Add the printed snippet to `.opencode/opencode.json` (project) or
`~/.config/opencode/opencode.json` (global):

```json
{
  "$schema": "https://opencode.ai/config.json",
  "mcp": {
    "servers": {
      "youtube": {
        "type": "local",
        "command": [
          "/path/to/yt-down-mcp/.venv/bin/python",
          "/path/to/yt-down-mcp/src/server.py"
        ]
      }
    }
  }
}
```

Then restart OpenCode:

```bash
opencode service restart
```

Verify with:

```bash
opencode mcp list
# youtube  connected
```

## Quick Start

Ask OpenCode in natural language; the LLM picks the right tools.

```text
"Video info: https://www.youtube.com/watch?v=..."
"Download only 00:01:30 to 00:02:10 of this video"
"Extract frames every 2s from the downloaded clip and analyze them"
"Get Korean/English subtitles for this video"
"Extract the clip's audio as mp3"
```

### Time formats

- Seconds: `90`
- `MM:SS`: `01:30`
- `HH:MM:SS`: `00:01:30`

### Output directory

Defaults to `~/youtube-mcp-downloads`. Override via the `YOUTUBE_DOWNLOAD_DIR`
environment variable or the `output_dir` argument.

## Tools

| Tool | Description |
|------|-------------|
| `youtube_video_info` | Metadata without downloading |
| `youtube_download` | Full video or audio-only (mp3) |
| `youtube_download_clip` | Download a time range only |
| `youtube_subtitles` | Subtitles / transcript text |
| `youtube_extract_audio` | Audio from a local video (trimmable) |
| `youtube_extract_frames` | Frames as images (interval or timestamps) |
| `youtube_video_concat` | Concatenate clips |
| `youtube_list_downloads` | List saved files |

## Manual run

```bash
# Linux / macOS
.venv/bin/python src/server.py

# Windows
.venv\Scripts\python.exe src\server.py
```

## Troubleshooting

- **`ffmpeg not found`** - install ffmpeg and add it to PATH, then restart
  OpenCode.
- **Download fails** - check network connectivity and the video URL.
- **MCP not connected** - run `opencode mcp list` and inspect
  `~/.local/share/opencode/log/opencode.log`.

## License

Apache License 2.0
