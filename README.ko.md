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
  <a href="./README.md">English</a> | <strong>한국어</strong>
</p>

<p align="center">
  <strong>OpenCode용 YouTube 다운로더 &amp; 분석기.</strong><br>
  전체 영상 또는 특정 시간 구간만 다운로드하고, 프레임/오디오/자막을 추출한다.
  LLM이 단계별로 체이닝할 수 있다.
</p>

---

yt-down-mcp는 OpenCode용 Model Context Protocol(MCP) 서버이다. `yt-dlp`와
`ffmpeg`를 감싸서 LLM이 YouTube 영상을 다운로드(또는 클립만)하고, 자막을
가져오며, 프레임/오디오를 추출하고, 클립을 연결할 수 있게 한다. 모든 도구는
로컬 파일 경로를 JSON으로 반환하므로 LLM이 자연스럽게 체이닝할 수 있다.

가장 중요한 점은 다운로드와 분석을 하나의 흐름으로 묶는다는 것이다. 이는
구간 지정 다운로드를 통해 쉽게 확인할 수 있다. 전체 영상을 받을 필요 없이
필요한 구간만 잘라내면 대역폭과 시간을 모두 절약할 수 있다.

## 주요 기능

- 전체 영상 또는 오디오만(mp3) 다운로드
- **특정 시간 구간만** 다운로드 (대역폭/시간 절약)
- 간격 또는 특정 타임스탬프로 프레임 추출
- 로컬 영상에서 오디오 추출 (구간 트림 가능)
- 자막/트랜스크립트 가져오기 (자동 자막 지원)
- 여러 클립을 하나의 영상으로 연결
- 이전에 다운로드한 파일 목록 조회
- 모든 도구가 JSON으로 로컬 경로 반환 → LLM 체이닝 가능

## 설치 방법

### 사전 요구 사항

- Python 3.10 이상
- `ffmpeg` (프레임/오디오 도구 사용 시 필요)
- OpenCode

### 소스에서 설치

```bash
git clone https://github.com/muel2962/yt-down-mcp.git
cd yt-down-mcp

# 원스텝 설치 (venv 생성, 의존성 설치, MCP 설정 출력)
python install.py
```

이 스크립트는 `.venv`를 생성하고 `yt-dlp`, `fastmcp`를 설치하며,
`ffmpeg` 설치 여부를 확인하고 OpenCode MCP 설정 JSON을 출력한다.

### ffmpeg 설치

```bash
# Windows
winget install Gyan.FFmpeg

# macOS
brew install ffmpeg

# Linux
sudo apt install ffmpeg
```

### OpenCode에 MCP 서버 등록

`install.py` 출력의 JSON을 프로젝트의 `.opencode/opencode.json` 또는
전역 설정(`~/.config/opencode/opencode.json`)의 `mcp.servers`에 추가한다.

예시:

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

Windows에서는 경로 구분자를 `\\`로 이스케이프한다.

### OpenCode 재시작

```bash
opencode service restart
```

또는 OpenCode를 다시 실행한다. 다음 명령으로 연결을 확인한다.

```bash
opencode mcp list
# youtube  connected
```

## 빠른 시작

OpenCode 채팅에서 자연어로 요청하면 LLM이 적절한 도구를 호출한다.

```text
"이 영상 정보 알려줘: https://www.youtube.com/watch?v=..."
"00:01:30부터 00:02:10 구간만 다운받아줘"
"다운받은 클립에서 2초마다 프레임 추출해서 분석해줘"
"이 영상 자막(한국어/영어) 가져와줘"
"클립 오디오를 mp3로 추출해줘"
```

### 시간 형식

- 초 단위: `90`
- `MM:SS`: `01:30`
- `HH:MM:SS`: `00:01:30`

### 출력 경로

기본 저장 위치는 `~/youtube-mcp-downloads`이다.
환경변수 `YOUTUBE_DOWNLOAD_DIR` 또는 `output_dir` 인자로 변경할 수 있다.

## 도구 목록

| 도구 | 설명 |
|------|------|
| `youtube_video_info` | 다운로드 없이 메타데이터 조회 |
| `youtube_download` | 전체 영상 또는 오디오만(mp3) |
| `youtube_download_clip` | 시간 구간만 다운로드 |
| `youtube_subtitles` | 자막/트랜스크립트 텍스트 |
| `youtube_extract_audio` | 로컬 영상에서 오디오 추출 (트림 가능) |
| `youtube_extract_frames` | 프레임 이미지 추출 (간격/타임스탬프) |
| `youtube_video_concat` | 클립 연결 |
| `youtube_list_downloads` | 저장된 파일 목록 |

## 수동 실행

MCP 서버를 직접 실행하여 동작을 확인할 수 있다.

```bash
# Linux / macOS
.venv/bin/python src/server.py

# Windows
.venv\Scripts\python.exe src\server.py
```

## 문제 해결

설치가 무조건적으로 성공하는 것은 아니다. `ffmpeg`가 빠져 있거나 경로가
잘못되면 도구가 동작하지 않는다. 이는 다음과 같이 확인할 수 있다.

- **`ffmpeg not found`** — ffmpeg를 설치하고 PATH에 추가한 뒤 OpenCode를
  재시작한다.
- **다운로드 실패** — 네트워크 연결과 영상 URL을 확인한다.
- **MCP 미연결** — `opencode mcp list`와
  `~/.local/share/opencode/log/opencode.log`를 확인한다.

따라서 설치 환경을 점검함에 따라 안정적인 동작을 만들어 나가야 한다.
이 프로젝트에서 진정 필요한 것은 도구를 무조건적으로 실행하려는 것이
아니라, 자국의 환경과 시스템의 안정을 함께 지켜내는 것이다.

## 라이선스

Apache License 2.0
