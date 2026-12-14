"""Render a cinematic 3D character video with a local Blender installation."""
import argparse, json
from pathlib import Path
from modules.three_d import BlenderRenderer

if __name__ == "__main__":
    parser=argparse.ArgumentParser(description="Render a reusable 3D character shot.")
    parser.add_argument("--config",required=True,help="Path to a JSON render configuration.")
    args=parser.parse_args()
    config=json.loads(Path(args.config).read_text(encoding="utf-8"))
    print("3D VIDEO READY:",BlenderRenderer().render(config))
