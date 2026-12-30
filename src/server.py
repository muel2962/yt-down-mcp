"""
YouTube MCP Server for OpenCode.

Exposes tools that let an LLM download YouTube videos (full or clipped time
ranges), extract audio/frames, fetch subtitles/transcripts, and inspect
metadata. All tools return local file paths so they can be chained together
(e.g. download_clip -> extract_frames -> analyze).

Run:
    python server.py
"""
import json
import os
import re
import shutil
import subprocess
import sys
import time
from pathlib import Path
from typing import Optional, List

from fastmcp import FastMCP

mcp = FastMCP("youtube-mcp")

DEFAULT_OUT = os.environ.get(
    "YOUTUBE_DOWNLOAD_DIR",
    os.path.join(os.path.expanduser("~"), "youtube-mcp-downloads"),
)


def _ensure_dir(d: str) -> str:
    os.makedirs(d, exist_ok=True)
    return d


def _yt_dlp() -> str:
    # prefer venv binary, then PATH
    for cand in [
        os.path.join(os.path.dirname(sys.executable), "yt-dlp.exe"),
        os.path.join(os.path.dirname(sys.executable), "yt-dlp"),
        "yt-dlp",
    ]:
        if shutil.which(cand) or os.path.exists(cand):
            return cand
    raise RuntimeError("yt-dlp not found; install with: pip install yt-dlp")


def _ffmpeg() -> str:
    p = shutil.which("ffmpeg")
    if not p:
        raise RuntimeError("ffmpeg not found on PATH")
    return p


def _run(cmd: List[str], timeout: int = 600) -> dict:
    proc = subprocess.run(
        cmd, capture_output=True, text=True, timeout=timeout, encoding="utf-8", errors="replace"
    )
    return {"code": proc.returncode, "stdout": proc.stdout, "stderr": proc.stderr}


def _safe_name(s: str) -> str:
    return re.sub(r"[^A-Za-z0-9._-]+", "_", s)[:80]


def _parse_time(t) -> str:
    """Accept seconds (int/float) or 'MM:SS'/'HH:MM:SS' string; return 'HH:MM:SS' or seconds."""
    if isinstance(t, (int, float)):
        sec = int(t)
        h, m, s = sec // 3600, (sec % 3600) // 60, sec % 60
        return f"{h:02d}:{m:02d}:{s:02d}"
    s = str(t).strip()
    if ":" in s:
        parts = s.split(":")
        # pad to 3
        while len(parts) < 3:
            parts.insert(0, "0")
        h, m, sec = parts[-3], parts[-2], parts[-1]
        return f"{int(h):02d}:{int(m):02d}:{int(sec):02d}" if False else f"{h}:{m}:{sec}"
    # numeric string seconds
    try:
        return _parse_time(float(s))
    except ValueError:
        return s


def _info(url: str) -> dict:
    cmd = [_yt_dlp(), "--dump-json", "--no-download", url]
    r = _run(cmd, timeout=120)
    if r["code"] != 0:
        return {"error": r["stderr"] or r["stdout"]}
    try:
        data = json.loads(r["stdout"])
    except json.JSONDecodeError:
        # maybe multiple lines
        lines = [l for l in r["stdout"].splitlines() if l.strip()]
        data = json.loads(lines[-1]) if lines else {}
    return {
        "id": data.get("id"),
        "title": data.get("title"),
        "duration": data.get("duration"),
        "duration_string": data.get("duration_string"),
        "uploader": data.get("uploader"),
        "channel": data.get("channel"),
        "upload_date": data.get("upload_date"),
        "view_count": data.get("view_count"),
        "description": (data.get("description") or "")[:500],
        "thumbnail": data.get("thumbnail"),
        "webpage_url": data.get("webpage_url"),
        "formats_count": len(data.get("formats") or []),
    }


@mcp.tool()
def youtube_video_info(url: str) -> str:
    """Get metadata about a YouTube video without downloading it.

    Args:
        url: YouTube video URL.
    Returns:
        JSON string with id, title, duration, uploader, etc.
    """
    return json.dumps(_info(url), ensure_ascii=False, indent=2)


@mcp.tool()
def youtube_download(
    url: str,
    output_dir: Optional[str] = None,
    quality: str = "best",
    audio_only: bool = False,
) -> str:
    """Download a full YouTube video (or audio only) to a local file.

    Args:
        url: YouTube video URL.
        output_dir: Where to save. Defaults to ~/youtube-mcp-downloads.
        quality: 'best' (default), '1080', '720', '480', '360' etc. (height).
        audio_only: If true, download audio only as mp3.
    Returns:
        JSON with 'path' (local file) and 'title'.
    """
    out_dir = _ensure_dir(output_dir or DEFAULT_OUT)
    info = _info(url)
    title = info.get("title") or "video"
    base = _safe_name(title) + "_" + str(info.get("id") or int(time.time()))
    if audio_only:
        outtmpl = os.path.join(out_dir, base + ".%(ext)s")
        cmd = [_yt_dlp(), "-x", "--audio-format", "mp3", "-o", outtmpl, url]
    else:
        outtmpl = os.path.join(out_dir, base + ".%(ext)s")
        if quality and quality != "best":
            fmt = f"bestvideo[height<={quality}]+bestaudio/best[height<={quality}]/best"
        else:
            fmt = "bestvideo+bestaudio/best"
        cmd = [_yt_dlp(), "-f", fmt, "--merge-output-format", "mp4", "-o", outtmpl, url]
    r = _run(cmd, timeout=1200)
    if r["code"] != 0:
        return json.dumps({"error": r["stderr"] or r["stdout"]}, ensure_ascii=False)
    # find produced file
    files = sorted(
        [p for p in Path(out_dir).glob(base + "*") if p.is_file()],
        key=lambda p: p.stat().st_mtime,
        reverse=True,
    )
    media = [p for p in files if p.suffix.lower() in (".mp4", ".mkv", ".webm", ".mp3", ".m4a", ".wav")]
    if media:
        files = media
    path = str(files[0]) if files else None
    return json.dumps({"path": path, "title": title, "id": info.get("id")}, ensure_ascii=False)


@mcp.tool()
def youtube_download_clip(
    url: str,
    start: str,
    end: str,
    output_dir: Optional[str] = None,
    quality: str = "best",
) -> str:
    """Download ONLY a time range (clip) of a YouTube video.

    Args:
        url: YouTube video URL.
        start: Start time, e.g. '00:01:30' or seconds 90.
        end: End time, e.g. '00:02:10' or seconds 130.
        output_dir: Where to save. Defaults to ~/youtube-mcp-downloads.
        quality: 'best' or height like '720'.
    Returns:
        JSON with 'path' to the clipped mp4.
    """
    out_dir = _ensure_dir(output_dir or DEFAULT_OUT)
    info = _info(url)
    title = info.get("title") or "clip"
    vid = info.get("id") or str(int(time.time()))
    base = _safe_name(title) + "_" + str(vid) + f"_{_safe_name(start)}-{_safe_name(end)}"
    outtmpl = os.path.join(out_dir, base + ".%(ext)s")
    section = f"*{_parse_time(start)}-{_parse_time(end)}"
    if quality and quality != "best":
        fmt = f"bestvideo[height<={quality}]+bestaudio/best[height<={quality}]/best"
    else:
        fmt = "bestvideo+bestaudio/best"
    cmd = [
        _yt_dlp(),
        "--download-sections", section,
        "-f", fmt,
        "--merge-output-format", "mp4",
        "-o", outtmpl,
        url,
    ]
    r = _run(cmd, timeout=1200)
    if r["code"] != 0:
        return json.dumps({"error": r["stderr"] or r["stdout"], "section": section}, ensure_ascii=False)
    files = sorted(
        [p for p in Path(out_dir).glob(base + "*") if p.is_file()],
        key=lambda p: p.stat().st_mtime,
        reverse=True,
    )
    media = [p for p in files if p.suffix.lower() in (".mp4", ".mkv", ".webm", ".mp3", ".m4a", ".wav")]
    if media:
        files = media
    path = str(files[0]) if files else None
    return json.dumps(
        {"path": path, "title": title, "id": vid, "start": start, "end": end, "section": section},
        ensure_ascii=False,
    )


@mcp.tool()
def youtube_subtitles(
    url: str,
    languages: str = "ko,en,ja",
    output_dir: Optional[str] = None,
    auto: bool = True,
) -> str:
    """Download subtitles/captions for a YouTube video and return the text.

    Args:
        url: YouTube video URL.
        languages: Comma-separated language codes, e.g. 'ko,en'.
        output_dir: Where to save. Defaults to ~/youtube-mcp-downloads.
        auto: Include auto-generated captions.
    Returns:
        JSON with 'files' (list of subtitle file paths) and 'text' (concatenated).
    """
    out_dir = _ensure_dir(output_dir or DEFAULT_OUT)
    info = _info(url)
    vid = info.get("id") or str(int(time.time()))
    outtmpl = os.path.join(out_dir, _safe_name(info.get("title") or "subs") + "_" + vid)
    cmd = [
        _yt_dlp(),
        "--write-subs",
        "--write-auto-subs" if auto else "--no-write-auto-subs",
        "--sub-langs", languages,
        "--sub-format", "vtt/srt/best",
        "--skip-download",
        "-o", outtmpl,
        url,
    ]
    r = _run(cmd, timeout=300)
    # collect subtitle files
    files = sorted([p for p in Path(out_dir).glob(f"*{vid}*") if p.is_file()], key=lambda p: p.stat().st_mtime, reverse=True)
    sub_files = [str(p) for p in files if p.suffix.lower() in (".vtt", ".srt", ".ass", ".json3")]
    # read text
    text_parts = []
    for f in sub_files:
        try:
            raw = Path(f).read_text(encoding="utf-8", errors="replace")
            # strip VTT timestamps/tags roughly
            lines = []
            for line in raw.splitlines():
                line = line.strip()
                if not line or line.startswith("WEBVTT") or "-->" in line:
                    continue
                # remove tags
                line = re.sub(r"<[^>]+>", "", line)
                if line and line not in lines[-1:]:
                    lines.append(line)
            text_parts.append("\n".join(lines))
        except Exception as e:
            text_parts.append(f"[read error {f}: {e}]")
    return json.dumps(
        {"files": sub_files, "text": "\n\n".join(text_parts)[:20000], "stderr": r["stderr"][:500]},
        ensure_ascii=False,
    )


@mcp.tool()
def youtube_extract_audio(
    input_path: str,
    output_dir: Optional[str] = None,
    start: Optional[str] = None,
    end: Optional[str] = None,
    format: str = "mp3",
) -> str:
    """Extract audio from a local video file (or re-encode). Optionally trim by time.

    Args:
        input_path: Local video file path (from a previous download).
        output_dir: Where to save. Defaults to same dir as input.
        start: Optional start time (seconds or HH:MM:SS).
        end: Optional end time.
        format: 'mp3' (default), 'wav', 'm4a'.
    Returns:
        JSON with 'path' to the audio file.
    """
    p = Path(input_path)
    if not p.exists():
        return json.dumps({"error": f"file not found: {input_path}"}, ensure_ascii=False)
    out_dir = _ensure_dir(output_dir or str(p.parent))
    base = p.stem
    out_path = os.path.join(out_dir, base + "." + format)
    cmd = [_ffmpeg(), "-y", "-i", str(p)]
    if start:
        cmd += ["-ss", _parse_time(start)]
    if end:
        cmd += ["-to", _parse_time(end)]
    cmd += ["-vn", "-acodec", "libmp3lame" if format == "mp3" else "pcm_s16le" if format == "wav" else "aac",
            "-ar", "16000", "-ac", "1", out_path]
    r = _run(cmd, timeout=600)
    if r["code"] != 0:
        return json.dumps({"error": r["stderr"] or r["stdout"]}, ensure_ascii=False)
    return json.dumps({"path": out_path, "input": str(p)}, ensure_ascii=False)


@mcp.tool()
def youtube_extract_frames(
    input_path: str,
    output_dir: Optional[str] = None,
    interval_seconds: float = 5.0,
    timestamps: Optional[str] = None,
    max_frames: int = 60,
    width: Optional[int] = None,
) -> str:
    """Extract frames (images) from a local video file.

    Args:
        input_path: Local video file path.
        output_dir: Where to save frames. Defaults to <input>_frames/.
        interval_seconds: Extract one frame every N seconds (default 5).
        timestamps: Optional comma-separated timestamps (seconds or HH:MM:SS) to
            extract specific frames instead of interval mode. E.g. '10,30,90'.
        max_frames: Safety cap on number of frames.
        width: Optional resize width (keeps aspect). E.g. 640.
    Returns:
        JSON with 'dir' and 'frames' (list of image paths).
    """
    p = Path(input_path)
    if not p.exists():
        return json.dumps({"error": f"file not found: {input_path}"}, ensure_ascii=False)
    out_dir = _ensure_dir(output_dir or str(p.parent / (p.stem + "_frames")))
    frames: List[str] = []
    if timestamps:
        for i, ts in enumerate(timestamps.split(",")):
            if len(frames) >= max_frames:
                break
            ts = ts.strip()
            if not ts:
                continue
            out = os.path.join(out_dir, f"frame_{i:04d}_{_safe_name(ts)}.jpg")
            cmd = [_ffmpeg(), "-y", "-ss", _parse_time(ts), "-i", str(p), "-frames:v", "1"]
            if width:
                cmd += ["-vf", f"scale={width}:-1"]
            cmd += ["-q:v", "2", out]
            r = _run(cmd, timeout=120)
            if r["code"] == 0 and os.path.exists(out):
                frames.append(out)
    else:
        out_pattern = os.path.join(out_dir, "frame_%04d.jpg")
        vf = f"fps=1/{interval_seconds}"
        if width:
            vf += f",scale={width}:-1"
        cmd = [_ffmpeg(), "-y", "-i", str(p), "-vf", vf, "-q:v", "2", out_pattern]
        r = _run(cmd, timeout=600)
        # collect
        for f in sorted(Path(out_dir).glob("frame_*.jpg")):
            frames.append(str(f))
            if len(frames) >= max_frames:
                break
    return json.dumps({"dir": out_dir, "frames": frames[:max_frames], "count": len(frames)}, ensure_ascii=False)


@mcp.tool()
def youtube_video_concat(
    inputs: str,
    output_path: Optional[str] = None,
) -> str:
    """Concatenate multiple local video files into one (for chained workflows).

    Args:
        inputs: Comma-separated list of local video file paths.
        output_path: Output mp4 path. Defaults to ~/youtube-mcp-downloads/concat.mp4.
    Returns:
        JSON with 'path'.
    """
    files = [x.strip() for x in inputs.split(",") if x.strip()]
    if not files:
        return json.dumps({"error": "no inputs"}, ensure_ascii=False)
    for f in files:
        if not os.path.exists(f):
            return json.dumps({"error": f"file not found: {f}"}, ensure_ascii=False)
    out_dir = _ensure_dir(os.path.dirname(output_path) if output_path and os.path.dirname(output_path) else DEFAULT_OUT)
    out = output_path or os.path.join(out_dir, f"concat_{int(time.time())}.mp4")
    # write concat list
    list_file = os.path.join(out_dir, f"concat_list_{int(time.time())}.txt")
    with open(list_file, "w", encoding="utf-8") as fh:
        for f in files:
            fh.write(f"file '{f.replace(chr(39), chr(39)+chr(92)+chr(39)+chr(39))}'\n")
    cmd = [_ffmpeg(), "-y", "-f", "concat", "-safe", "0", "-i", list_file, "-c", "copy", out]
    r = _run(cmd, timeout=600)
    if r["code"] != 0:
        # fallback re-encode
        cmd2 = [_ffmpeg(), "-y", "-f", "concat", "-safe", "0", "-i", list_file, "-c:v", "libx264", "-c:a", "aac", out]
        r2 = _run(cmd2, timeout=1200)
        if r2["code"] != 0:
            return json.dumps({"error": r2["stderr"] or r2["stdout"]}, ensure_ascii=False)
    return json.dumps({"path": out, "inputs": files}, ensure_ascii=False)


@mcp.tool()
def youtube_list_downloads(output_dir: Optional[str] = None) -> str:
    """List previously downloaded files in the download directory.

    Args:
        output_dir: Directory to list. Defaults to ~/youtube-mcp-downloads.
    Returns:
        JSON with 'dir' and 'files'.
    """
    d = output_dir or DEFAULT_OUT
    if not os.path.exists(d):
        return json.dumps({"dir": d, "files": []}, ensure_ascii=False)
    files = []
    for p in sorted(Path(d).iterdir()):
        if p.is_file():
            files.append({"name": p.name, "path": str(p), "size": p.stat().st_size})
    return json.dumps({"dir": d, "files": files}, ensure_ascii=False)


if __name__ == "__main__":
    mcp.run()