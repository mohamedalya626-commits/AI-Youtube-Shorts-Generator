"""Launch Blender in background mode to render a reusable 3D character scene."""
import json, os, shutil, subprocess
from pathlib import Path

class RenderConfigError(ValueError):
    pass

class BlenderRenderer:
    def __init__(self, blender_path=None):
        self.blender_path = blender_path or os.getenv("BLENDER_BIN") or shutil.which("blender")

    @staticmethod
    def validate(config):
        missing = [key for key in ("character", "output") if not config.get(key)]
        if missing:
            raise RenderConfigError("Missing required config field(s): " + ", ".join(missing))
        character = Path(config["character"]).expanduser()
        if not character.is_file():
            raise RenderConfigError(f"Character asset does not exist: {character}")
        if character.suffix.lower() not in {".glb", ".gltf", ".fbx", ".blend"}:
            raise RenderConfigError("Character must be a .glb, .gltf, .fbx, or .blend file.")
        output = Path(config["output"]).expanduser()
        if output.suffix.lower() not in {".mp4", ".mkv", ".mov"}:
            raise RenderConfigError("Output must be an MP4, MKV, or MOV video.")
        width, height = int(config.get("width",1080)), int(config.get("height",1920))
        fps, frames = int(config.get("fps",30)), int(config.get("frames",150))
        if not (256 <= width <= 3840 and 256 <= height <= 3840):
            raise RenderConfigError("Render dimensions must be between 256 and 3840 pixels.")
        if not (1 <= fps <= 60 and 2 <= frames <= 3600):
            raise RenderConfigError("FPS must be 1–60 and frames must be 2–3600.")
        return character, output

    def render(self, config):
        character, output = self.validate(config)
        if not self.blender_path:
            raise RuntimeError("Blender was not found. Install Blender or set BLENDER_BIN.")
        output.parent.mkdir(parents=True, exist_ok=True)
        root = Path(__file__).resolve().parents[2]
        script = root / "modules" / "three_d" / "blender_scene.py"
        payload = dict(config, character=str(character.resolve()), output=str(output.resolve()))
        config_path = output.with_suffix(".render.json")
        config_path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
        command = [self.blender_path,"--background","--factory-startup","--python",str(script),"--",str(config_path)]
        result = subprocess.run(command,capture_output=True,text=True,check=False)
        if result.returncode:
            detail = (result.stderr or result.stdout or "Unknown Blender error")[-6000:]
            raise RuntimeError(f"Blender render failed (exit {result.returncode}):\n{detail}")
        if not output.is_file() or output.stat().st_size == 0:
            raise RuntimeError("Blender exited successfully but did not create the requested video.")
        return str(output)
