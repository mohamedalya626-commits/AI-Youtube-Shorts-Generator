"""
Mobile-friendly web UI for AutoShorts AI.

Starts generation jobs, streams their log, and lists the finished videos for
download — so a short can be produced and saved from a phone.

    python webapp.py --host 0.0.0.0 --port 8000

Set APP_PASSWORD to expose it beyond localhost. Without it the server refuses
any host but 127.0.0.1. A public instance can expose private workflows, media,
and access to your self-hosted GPU workers.
"""
import argparse
import json
import os
from pathlib import Path, PurePosixPath
import secrets
import subprocess
import sys
import threading
from datetime import datetime
from functools import wraps

from dotenv import load_dotenv
from flask import (Flask, Response, abort, redirect, render_template, request,
                   send_file, session, stream_with_context, url_for)

from modules.studio_service import StudioService, StudioValidationError
from modules.editors import MakeMyClipEditor
from modules.providers.ollama import OllamaClient

load_dotenv()

PROJECT_ROOT = os.path.dirname(os.path.abspath(__file__))
FINAL_DIR = os.path.join(PROJECT_ROOT, "assets", "final")

VOICES = [
    ("en-US-AvaNeural", "Ava — US female"),
    ("en-US-AndrewNeural", "Andrew — US male"),
    ("en-GB-SoniaNeural", "Sonia — UK female"),
    ("en-GB-RyanNeural", "Ryan — UK male"),
    ("en-AU-NatashaNeural", "Natasha — AU female"),
    ("pt-BR-FranciscaNeural", "Francisca — BR female"),
    ("pt-BR-AntonioNeural", "Antonio — BR male"),
    ("ar-SA-HamedNeural", "Hamed — Arabic male (MSA)"),
    ("ar-SA-ZariyahNeural", "Zariyah — Arabic female (MSA)"),
    ("ar-TN-HediNeural", "Hedi — Tunisian Arabic male"),
    ("ar-TN-ReemNeural", "Reem — Tunisian Arabic female"),
]

app = Flask(__name__)
app.secret_key = os.getenv("FLASK_SECRET_KEY") or secrets.token_hex(32)


class Job:
    """
    Tracks the one generation run allowed at a time. Rendering saturates the
    CPU, so a second concurrent run would only make both slower.
    """

    def __init__(self):
        self.lock = threading.Lock()
        self.process = None
        self.lines = []
        self.started_at = None
        self.finished_at = None
        self.returncode = None
        self.command = None

    @property
    def running(self):
        return self.process is not None and self.process.poll() is None

    def start(self, argv):
        with self.lock:
            if self.running:
                return False
            self.lines = []
            self.started_at = datetime.now()
            self.finished_at = None
            self.returncode = None
            self.command = " ".join(argv[1:])
            self.process = subprocess.Popen(
                argv,
                cwd=PROJECT_ROOT,
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                text=True,
                bufsize=1,
                # Unbuffered child output, otherwise the log only appears at the end.
                env={**os.environ, "PYTHONUNBUFFERED": "1"},
            )

        threading.Thread(target=self._drain, daemon=True).start()
        return True

    def _drain(self):
        process = self.process
        for line in process.stdout:
            line = line.rstrip()
            # ffmpeg's progress carriage-returns would flood the log.
            if not line or line.startswith("frame=") or line.startswith("["):
                continue
            self.lines.append(line)
            # Keep memory bounded on long batches.
            if len(self.lines) > 2000:
                del self.lines[:500]
        process.wait()
        self.returncode = process.returncode
        self.finished_at = datetime.now()

    def stop(self):
        with self.lock:
            if self.running:
                self.process.terminate()
                self.lines.append("🛑 Stopped by user.")
                return True
        return False

    def snapshot(self):
        return {
            "running": self.running,
            "lines": list(self.lines),
            "returncode": self.returncode,
            "command": self.command,
            "started_at": self.started_at.strftime("%H:%M:%S") if self.started_at else None,
        }


job = Job()
studio = StudioService(os.getenv("STUDIO_DATA_DIR", os.path.join(PROJECT_ROOT, "data", "studio")))
editor = MakeMyClipEditor(
    os.getenv("MAKEMYCLIP_WORKSPACE", os.path.join(PROJECT_ROOT, "data", "studio", "editor-workspace")),
    import_root=os.getenv("MAKEMYCLIP_IMPORT_ROOT", os.path.join(PROJECT_ROOT, "assets", "final")),
)


def password_required(view):
    @wraps(view)
    def wrapper(*args, **kwargs):
        if not os.getenv("APP_PASSWORD") or session.get("authed"):
            return view(*args, **kwargs)
        return redirect(url_for("login", next=request.path))
    return wrapper


def list_videos():
    if not os.path.isdir(FINAL_DIR):
        return []

    videos = []
    for name in os.listdir(FINAL_DIR):
        if not name.endswith(".mp4"):
            continue
        path = os.path.join(FINAL_DIR, name)
        stat = os.stat(path)
        videos.append({
            "name": name,
            "size_mb": round(stat.st_size / (1024 * 1024), 1),
            "created": datetime.fromtimestamp(stat.st_mtime).strftime("%d/%m %H:%M"),
            "mtime": stat.st_mtime,
        })

    videos.sort(key=lambda v: v["mtime"], reverse=True)
    return videos


def safe_video_path(name):
    """
    Resolves name inside FINAL_DIR, refusing anything that escapes it.
    """
    path = os.path.abspath(os.path.join(FINAL_DIR, name))
    if os.path.dirname(path) != os.path.abspath(FINAL_DIR) or not os.path.exists(path):
        abort(404)
    return path


@app.route("/login", methods=["GET", "POST"])
def login():
    expected = os.getenv("APP_PASSWORD")
    if not expected:
        return redirect(url_for("index"))

    error = None
    if request.method == "POST":
        # Constant-time compare so the password cannot be guessed by timing.
        if secrets.compare_digest(request.form.get("password", ""), expected):
            session["authed"] = True
            return redirect(request.args.get("next") or url_for("index"))
        error = "Wrong password."

    return render_template("login.html", error=error)


@app.route("/logout")
def logout():
    session.clear()
    return redirect(url_for("login"))


@app.route("/")
@password_required
def index():
    return render_template(
        "index.html",
        voices=VOICES,
        videos=list_videos(),
        protected=bool(os.getenv("APP_PASSWORD")),
    )


@app.route("/generate", methods=["POST"])
@password_required
def generate():
    if job.running:
        return {"ok": False, "error": "A run is already in progress."}, 409

    argv = [sys.executable, "main.py"]

    topic = (request.form.get("topic") or "").strip()
    if topic:
        argv += ["--topic", topic]

    lang = request.form.get("lang") or "en"
    if lang not in {"en", "pt-BR", "ar", "ar-TN"}:
        return {"ok": False, "error": "Unknown language."}, 400
    argv += ["--lang", lang]

    default_voices = {
        "en": "en-US-AvaNeural",
        "pt-BR": "pt-BR-FranciscaNeural",
        "ar": "ar-SA-HamedNeural",
        "ar-TN": "ar-TN-HediNeural",
    }
    voice = request.form.get("voice") or default_voices[lang]
    if voice not in dict(VOICES):
        return {"ok": False, "error": "Unknown voice."}, 400
    # Avoid an English voice when a language was changed in the UI.
    language_voice_prefix = {"en": "en-", "pt-BR": "pt-BR-", "ar": "ar-SA-", "ar-TN": "ar-TN-"}[lang]
    if not voice.startswith(language_voice_prefix):
        voice = default_voices[lang]
    argv += ["--voice", voice]

    try:
        runs = max(1, min(10, int(request.form.get("runs", 1))))
    except ValueError:
        runs = 1
    argv += ["--runs", str(runs)]

    if not job.start(argv):
        return {"ok": False, "error": "A run is already in progress."}, 409
    return {"ok": True}


@app.route("/stop", methods=["POST"])
@password_required
def stop():
    return {"ok": job.stop()}


@app.route("/api/status")
@password_required
def status():
    payload = job.snapshot()
    payload["videos"] = list_videos()
    return payload



@app.route("/studio")
@password_required
def studio_page():
    return render_template("studio.html")



@app.route("/api/studio/editor/health")
@password_required
def studio_editor_health():
    return editor.health()


@app.route("/api/studio/editor/doctor", methods=["POST"])
@password_required
def studio_editor_doctor():
    return editor.doctor()


@app.route("/api/studio/editor/import-latest", methods=["POST"])
@password_required
def studio_editor_import_latest():
    output_dir = os.path.join(PROJECT_ROOT, "assets", "final")
    candidates = [
        path for path in Path(output_dir).glob("*.mp4")
        if path.is_file() and path.stat().st_size > 0
    ]
    if not candidates:
        return {"ok": False, "error": "No rendered MP4 files are available in assets/final yet."}, 404
    latest = max(candidates, key=lambda path: path.stat().st_mtime)
    result = editor.import_media([str(latest)])
    if not result.get("ok"):
        return result, 400
    return result, 201


@app.route("/api/studio/editor/start", methods=["POST"])
@password_required
def studio_editor_start():
    result = editor.start_ui()
    if not result.get("ok"):
        return result, 400
    return result


@app.route("/api/studio/models")
@password_required
def studio_models():
    catalog_path = os.path.join(PROJECT_ROOT, "models", "catalog.json")
    try:
        with open(catalog_path, "r", encoding="utf-8") as handle:
            catalog = json.load(handle)
        return {"models": catalog.get("models", [])}
    except (OSError, ValueError) as exc:
        return {"ok": False, "error": str(exc)}, 500


@app.route("/api/studio/llm/health")
@password_required
def studio_llm_health():
    return OllamaClient().health()


@app.route("/api/studio/health")
@password_required
def studio_health():
    return studio.client.health()


@app.route("/api/studio/workflows", methods=["GET", "POST"])
@password_required
def studio_workflows():
    if request.method == "GET":
        return {"workflows": studio.list_workflows()}
    payload = request.get_json(silent=True) or {}
    try:
        saved = studio.save_workflow(payload.get("name", ""), payload.get("workflow"))
    except StudioValidationError as exc:
        return {"ok": False, "error": str(exc)}, 400
    return {"ok": True, "workflow": saved}, 201



@app.route("/api/studio/upload-image", methods=["POST"])
@password_required
def studio_upload_image():
    uploaded = request.files.get("image")
    if uploaded is None or not uploaded.filename:
        return {"ok": False, "error": "Choose an image file first."}, 400
    try:
        content = uploaded.stream.read(50 * 1024 * 1024 + 1)
        if len(content) > 50 * 1024 * 1024:
            return {"ok": False, "error": "Image exceeds the 50 MB upload limit."}, 413
        result = studio.client.upload_image(uploaded.filename, content)
    except ValueError as exc:
        return {"ok": False, "error": str(exc)}, 400
    except Exception as exc:
        return {"ok": False, "error": f"ComfyUI image upload failed: {exc}"}, 502
    return {"ok": True, "image": result}, 201


@app.route("/api/studio/workflows/<workflow_id>")
@password_required
def studio_workflow_details(workflow_id):
    try:
        return studio.workflow_details(workflow_id)
    except KeyError:
        abort(404)
    except StudioValidationError as exc:
        return {"ok": False, "error": str(exc)}, 400


@app.route("/api/studio/scene-generation", methods=["GET", "POST"])
@password_required
def studio_scene_generation():
    if request.method == "GET":
        return {"settings": studio.scene_generation_settings()}
    payload = request.get_json(silent=True) or {}
    try:
        settings = studio.set_scene_generation(
            payload.get("workflow_id", ""),
            payload.get("prompt_node_id", ""),
            payload.get("prompt_input", "text"),
            bool(payload.get("prefer_ai", False)),
        )
    except KeyError:
        return {"ok": False, "error": "Saved workflow not found."}, 404
    except StudioValidationError as exc:
        return {"ok": False, "error": str(exc)}, 400
    return {"ok": True, "settings": settings}


@app.route("/api/studio/jobs", methods=["GET", "POST"])
@password_required
def studio_jobs():
    if request.method == "GET":
        return {"jobs": studio.list_jobs()}
    payload = request.get_json(silent=True) or {}
    workflow_id = payload.get("workflow_id")
    if not isinstance(workflow_id, str) or not workflow_id.strip():
        return {"ok": False, "error": "Choose a saved workflow first."}, 400
    try:
        result = studio.submit(workflow_id)
    except KeyError:
        return {"ok": False, "error": "Saved workflow not found."}, 404
    except StudioValidationError as exc:
        return {"ok": False, "error": str(exc)}, 400
    except Exception as exc:
        return {"ok": False, "error": f"ComfyUI submission failed: {exc}"}, 502
    return {"ok": True, "job": result}, 202


@app.route("/api/studio/jobs/<prompt_id>")
@password_required
def studio_job(prompt_id):
    try:
        return studio.get_job(prompt_id)
    except KeyError:
        abort(404)
    except Exception as exc:
        return {"ok": False, "error": str(exc)}, 502


@app.route("/api/studio/jobs/<prompt_id>/cancel", methods=["POST"])
@password_required
def studio_cancel_job(prompt_id):
    try:
        return {"ok": studio.cancel(prompt_id)}
    except KeyError:
        abort(404)
    except Exception as exc:
        return {"ok": False, "error": str(exc)}, 502


@app.route("/api/studio/jobs/<prompt_id>/outputs/<int:output_index>")
@password_required
def studio_output(prompt_id, output_index):
    try:
        job_data = studio.get_job(prompt_id)
    except KeyError:
        abort(404)
    except Exception as exc:
        return {"ok": False, "error": str(exc)}, 502

    outputs = job_data.get("outputs", [])
    if output_index < 0 or output_index >= len(outputs):
        abort(404)
    item = outputs[output_index]
    filename = item.get("filename", "")
    if not filename or os.path.basename(filename) != filename:
        abort(404)
    subfolder = str(item.get("subfolder", "")).replace("\\", "/")
    subfolder_parts = PurePosixPath(subfolder).parts
    if subfolder.startswith("/") or any(part in ("..", ".") for part in subfolder_parts):
        abort(404)
    output_type = str(item.get("type", "output"))
    if output_type not in {"output", "temp"}:
        abort(404)
    if item.get("media_type") not in {"video", "image", "audio"}:
        abort(404)

    try:
        remote = studio.client.session.get(
            studio.client._url("/view"),
            params={
                "filename": filename,
                "subfolder": subfolder,
                "type": output_type,
            },
            timeout=(10, 120),
            stream=True,
        )
        remote.raise_for_status()
    except Exception:
        return {"ok": False, "error": "Could not retrieve the ComfyUI output."}, 502

    content_length = remote.headers.get("Content-Length")
    try:
        declared_size = int(content_length) if content_length else None
    except (TypeError, ValueError):
        remote.close()
        return {"ok": False, "error": "ComfyUI returned an invalid output size."}, 502
    if declared_size is not None and declared_size > 1024 * 1024 * 1024:
        remote.close()
        return {"ok": False, "error": "Output exceeds the 1 GB preview limit."}, 413

    def generate():
        total = 0
        try:
            for chunk in remote.iter_content(chunk_size=1024 * 1024):
                if not chunk:
                    continue
                total += len(chunk)
                if total > 1024 * 1024 * 1024:
                    break
                yield chunk
        finally:
            remote.close()

    mime = remote.headers.get("Content-Type", "application/octet-stream")
    if not (mime.startswith("video/") or mime.startswith("image/") or mime.startswith("audio/")):
        mime = "application/octet-stream"
    headers = {"Content-Length": str(declared_size)} if declared_size is not None else {}
    return Response(stream_with_context(generate()), mimetype=mime, headers=headers)


@app.route("/videos/<path:name>")
@password_required
def video(name):
    return send_file(safe_video_path(name), mimetype="video/mp4", conditional=True)


@app.route("/download/<path:name>")
@password_required
def download(name):
    return send_file(safe_video_path(name), as_attachment=True, download_name=name)


@app.route("/delete/<path:name>", methods=["POST"])
@password_required
def delete(name):
    os.remove(safe_video_path(name))
    return {"ok": True}


def main():
    parser = argparse.ArgumentParser(description="Web UI for AutoShorts AI.")
    parser.add_argument("--host", default="127.0.0.1", help="Bind address (default: 127.0.0.1).")
    parser.add_argument("--port", type=int, default=8000, help="Port (default: 8000).")
    parser.add_argument("--debug", action="store_true")
    args = parser.parse_args()

    if args.host != "127.0.0.1" and not os.getenv("APP_PASSWORD"):
        parser.error(
            "Refusing to listen on a public address without APP_PASSWORD set. "
            "Anyone who finds the URL could spend your Gemini and Pexels quota. "
            "Set APP_PASSWORD in your .env and try again."
        )

    if not os.getenv("FLASK_SECRET_KEY"):
        print("⚠️ FLASK_SECRET_KEY not set — using a random key, so logins drop on restart.")

    print(f"🌐 http://{args.host}:{args.port}")
    app.run(host=args.host, port=args.port, debug=args.debug, threaded=True)


if __name__ == "__main__":
    main()
