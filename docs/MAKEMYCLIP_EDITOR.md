# Optional MakeMyClip editing backend

MakeMyClip Editor is integrated as an optional local timeline editor. It is **not** the generative video engine: ComfyUI/Wan generate shots; MakeMyClip/FFmpeg arrange and finish them.

## Install

Requires Node.js 24+ and an FFmpeg installation that supports the filters you need.

```bash
npm install -g @makemyclip/editor
clip doctor --json
clip ui
```

The editor's source is MIT. Its default `ffmpeg-static` builds are GPLv3 on Windows, Linux and Intel macOS; for a commercial distribution with different licensing needs, install your own FFmpeg build and set `MAKEMYCLIP_FFMPEG_PATH`. The app does not bundle or silently download MakeMyClip or FFmpeg.

## Connect to this app

Set these optional values in `.env`:

```dotenv
MAKEMYCLIP_CLIP_BIN=clip
MAKEMYCLIP_WORKSPACE=data/studio/editor-workspace
MAKEMYCLIP_EDITOR_URL=http://127.0.0.1:5573
```

The Studio page can check whether `clip` is installed, run its `doctor --json` setup check, import the latest rendered MP4 into a new timeline project, and start `clip ui`. If the main app runs on a remote GPU machine, expose the editor only through an authenticated private tunnel/reverse proxy and set `MAKEMYCLIP_EDITOR_URL` to that reachable URL. Do not expose the editor port publicly without authentication.

The adapter uses argument arrays with `shell=False`; it does not accept arbitrary shell commands. Media and timeline operations stay in the configured workspace.

## Supported role

Use it for deterministic editing: trim/split/concat, transitions, captions, silence removal, reframing, audio, timeline snapshots/undo/redo and export. It does not generate new video frames from text prompts. For more advanced color grading or finishing, export to a dedicated editor such as DaVinci Resolve.
