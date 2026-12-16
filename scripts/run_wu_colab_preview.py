#!/usr/bin/env python3
"""Run and validate the Wu Zetian Colab GPU preview with readable diagnostics."""
from pathlib import Path
import json
import os
import shutil
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
os.chdir(ROOT)
OUT = ROOT / "outputs" / "wu_zetian_episode01_preview"
OUT.mkdir(parents=True, exist_ok=True)
VIDEO = OUT / "wu_zetian_colab_gpu_preview.mp4"
STILL = OUT / "tang_palace_environment.png"

def run_logged(label, command, env=None):
    print(f"\\n===== {label} =====", flush=True)
    print("COMMAND:", " ".join(map(str, command)), flush=True)
    p = subprocess.run(
        list(map(str, command)), cwd=ROOT, env=env,
        text=True, stdout=subprocess.PIPE, stderr=subprocess.STDOUT
    )
    if p.stdout:
        print(p.stdout[-30000:], flush=True)
    print(f"{label} EXIT CODE: {p.returncode}", flush=True)
    if p.returncode:
        raise RuntimeError(f"{label} failed with exit code {p.returncode}; inspect the log immediately above.")
    # Blender can print a Python traceback yet still exit with status 0.
    if label == "BLENDER_RENDER" and ("Traceback (most recent call last)" in (p.stdout or "")):
        raise RuntimeError("Blender's embedded Python script raised an exception despite exit code 0. The traceback is printed above.")
    if label == "BLENDER_RENDER" and "STILL_RENDER_OK" not in (p.stdout or ""):
        raise RuntimeError("Blender did not confirm that the palace still image was written. See render log above.")
    if label == "BLENDER_RENDER" and "ANIMATION_FRAMES_OK" not in (p.stdout or ""):
        raise RuntimeError("Blender did not confirm that all animation frames were rendered. See render log above.")
    return p

for tool in ("blender", "ffmpeg", "ffprobe"):
    if shutil.which(tool) is None:
        raise RuntimeError(f"Required program '{tool}' is not installed. Run the setup cells first.")

assets = ROOT / "assets" / "characters" / "wu_zetian_episode01"
glbs = sorted(p for p in assets.rglob("*.glb") if p.is_file()) if assets.exists() else []
if not glbs:
    raise RuntimeError(f"No Ara3D GLB found in {assets}. Run the character-generation cell successfully first.")
CHARACTER_GLB = glbs[0]
if CHARACTER_GLB.stat().st_size < 1024:
    raise RuntimeError(f"Character GLB is unexpectedly small: {CHARACTER_GLB.stat().st_size} bytes")

print("PROJECT ROOT:", ROOT)
print("CHARACTER GLB:", CHARACTER_GLB, f"({CHARACTER_GLB.stat().st_size:,} bytes)")
print("GPU RUNTIME CHECK:", flush=True)
nvidia_smi = shutil.which("nvidia-smi")
allow_cpu = os.environ.get("WU_ALLOW_CPU", "0") == "1"
if nvidia_smi is None:
    if not allow_cpu:
        raise RuntimeError("NO NVIDIA GPU DETECTED. Set WU_ALLOW_CPU=1 for the reduced CPU fallback preview.")
    print("No NVIDIA GPU detected; using the explicit CPU fallback.", flush=True)
else:
    smi = subprocess.run([nvidia_smi], text=True, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    print(smi.stdout[-8000:] if smi.stdout else "nvidia-smi returned no output", flush=True)
    if smi.returncode != 0 and not allow_cpu:
        raise RuntimeError("NVIDIA GPU utility exists but could not query the GPU. Reconnect a GPU runtime or enable CPU fallback.")
    if smi.returncode != 0:
        print("GPU query failed; CPU fallback is enabled.", flush=True)

env = os.environ.copy()
cpu_mode = allow_cpu or os.environ.get("WU_RENDER_DEVICE", "GPU").upper() == "CPU"
env.update({
    "WU_RENDER_ENGINE": "CYCLES",
    "WU_RENDER_DEVICE": "CPU" if cpu_mode else "GPU",
    "WU_CYCLES_SAMPLES": "4" if cpu_mode else "16",
    "WU_WIDTH": "320" if cpu_mode else "960",
    "WU_HEIGHT": "180" if cpu_mode else "540",
    "WU_FRAME_END": "144",
})
print("RENDER MODE:", "CPU LOW-RES FALLBACK" if cpu_mode else "CYCLES GPU", flush=True)
if VIDEO.exists():
    VIDEO.unlink()
if STILL.exists():
    STILL.unlink()

command = [
    "blender", "--background", "--factory-startup",
    "--python", str(ROOT / "modules" / "three_d" / "palace_scene.py"),
    "--", str(CHARACTER_GLB), str(VIDEO), str(STILL)
]
run_logged("BLENDER_RENDER", command, env=env)

for output in (STILL, VIDEO):
    if not output.is_file() or output.stat().st_size == 0:
        raise RuntimeError(f"Blender returned success but output is missing/empty: {output}")
    print("OUTPUT_FILE:", output, f"{output.stat().st_size:,} bytes")

probe = run_logged("FFPROBE_VALIDATE", [
    "ffprobe", "-v", "error", "-select_streams", "v:0",
    "-show_entries", "stream=codec_name,width,height,pix_fmt",
    "-show_entries", "format=duration", "-of", "json", str(VIDEO)
])
meta = json.loads(probe.stdout)
if not meta.get("streams"):
    raise RuntimeError(f"ffprobe found no video stream: {meta}")
stream = meta["streams"][0]
duration = float(meta["format"]["duration"])
if stream.get("codec_name") != "h264" or stream.get("pix_fmt") != "yuv420p":
    raise RuntimeError(f"Unexpected MP4 encoding: {stream}")
if stream.get("width", 0) % 2 or stream.get("height", 0) % 2:
    raise RuntimeError(f"Video dimensions are not even: {stream}")
if not 5.8 <= duration <= 6.2:
    raise RuntimeError(f"Expected 6-second preview; got {duration:.3f}s")
print("\\nPREVIEW_VALIDATED", json.dumps({
    "duration_seconds": duration, "stream": stream,
    "video_bytes": VIDEO.stat().st_size, "still_bytes": STILL.stat().st_size
}, indent=2))
print("NEXT: run the preview display cell and inspect the actual image/video.")
